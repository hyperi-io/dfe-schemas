#  Project:      dfe-schemas
#  File:         tests/test_render.py
#  Purpose:      One DDL shape on every platform, and a platform-blind checksum
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""What breaks silently is the pair these tests pin.

A plain engine is accepted on a cluster and then splits data across replicas:
every query succeeds and the answer depends which node answered. So every table
renders the Replicated form with no ON CLUSTER, and only the CREATE DATABASE and
a JSON table's platform-only settings follow the platform.

The checksum has to do the opposite. If the platform token reached it, a server
swap between Cloud and self-hosted would read as drift on every object, and the
migration ledger would say the schema changed on a deploy that changed nothing.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import dfe_schemas
from dfe_schemas.clickhouse import Platform
from dfe_schemas.deploy_defaults import JSON_TABLE_SETTINGS
from dfe_schemas.loader import Column, SchemaError, load_columns
from dfe_schemas.manifest import load_manifest
from dfe_schemas.render import (
    Renderer,
    checksum,
    ddl_violations,
    one_ddl_violations,
    qualified_name,
    referenced_objects,
)

ROOT = dfe_schemas.schemas_root()
REPO = Path(__file__).resolve().parent.parent
PLATFORMS = tuple(Platform)

# The manifest tables that carry a JSON column; every other table carries none.
JSON_TABLES = {"data.main", "data.detection", "data.dlq", "data.otel_logs"}
# A Merge table stores no rows, so it takes no MergeTree SETTINGS at all.
DATALESS_TABLES = {"data.usage_events"}
MERGE_CAP = "merge_max_dynamic_subcolumns_in_wide_part"
WRITE_MARKS = "write_marks_for_substreams_in_compact_parts"


@pytest.fixture(scope="module")
def manifest():
    return load_manifest(root=ROOT)


def _render(manifest, platform, **kwargs):
    return {
        obj.id: Renderer(manifest, platform=platform, **kwargs).render(obj)
        for obj in manifest.objects
    }


@pytest.fixture(scope="module")
def rendered(manifest):
    return {platform: _render(manifest, platform) for platform in PLATFORMS}


def test_every_object_renders_for_every_platform(rendered, manifest):
    for platform in PLATFORMS:
        assert len(rendered[platform]) == len(manifest.objects)
        for obj in rendered[platform].values():
            assert obj.statements, f"{obj.id} rendered nothing"


def _run_render_script(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(repo / "scripts/render_manifest.py")],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )


def test_the_render_script_finds_no_problem():
    done = _run_render_script(REPO)

    assert done.returncode == 0, done.stdout + done.stderr


def test_the_render_script_fails_on_a_name_rendered_twice(tmp_path):
    """The script reads the tree beside it, so a broken copy of the manifest goes there."""
    for tree in ("scripts", "registries", "common-header", "tables", "views", "roles", "topics"):
        shutil.copytree(REPO / tree, tmp_path / tree)
    for tree in ("hunts", "dlq", "dfe_schemas"):
        shutil.copytree(REPO / tree, tmp_path / tree)
    manifest = (REPO / "manifest.yaml").read_text(encoding="utf-8")
    twice = "\n  - {id: db.data_again, kind: database, database: data, additive: true}\n"
    (tmp_path / "manifest.yaml").write_text(manifest + twice, encoding="utf-8")

    done = _run_render_script(tmp_path)

    assert done.returncode == 1
    assert "already rendered by db.data" in done.stdout


@pytest.mark.parametrize("platform", PLATFORMS)
def test_every_table_is_replicated_and_no_table_ddl_fans_out(rendered, platform):
    """The CI gate on the one DDL shape, over every object the manifest renders."""
    tables = [obj for obj in rendered[platform].values() if obj.kind == "table"]
    assert len(tables) >= 20
    problems = [
        f"{obj.id}: {problem}"
        for obj in rendered[platform].values()
        for problem in one_ddl_violations(obj)
    ]
    assert problems == []


def test_a_table_renders_the_argumentless_replicated_engine(rendered):
    for platform in PLATFORMS:
        sql = rendered[platform]["data.main"].statements[0]
        assert "ENGINE = ReplicatedMergeTree\n" in sql
        assert "ON CLUSTER" not in sql


def test_a_self_hosted_database_is_replicated_across_the_cluster(rendered):
    sql = rendered[Platform.SELF_HOSTED]["db.data"].statements[0]
    assert sql == (
        "CREATE DATABASE IF NOT EXISTS dfe ON CLUSTER '{cluster}'\n"
        "ENGINE = Replicated('/clickhouse/databases/dfe', '{shard}', '{replica}')"
    )


def test_the_meta_database_is_replicated_too(rendered):
    sql = rendered[Platform.SELF_HOSTED]["db.meta"].statements[0]
    assert "ENGINE = Replicated('/clickhouse/databases/dfe_meta'" in sql


def test_a_cloud_database_carries_no_engine_and_no_on_cluster(rendered):
    assert rendered[Platform.CLOUD]["db.data"].statements[0] == "CREATE DATABASE IF NOT EXISTS dfe"


def test_a_view_carries_no_on_cluster(rendered):
    sql = rendered[Platform.SELF_HOSTED]["view.dfe_v_system_health"].statements[0]
    assert sql.startswith("CREATE OR REPLACE VIEW dfe.dfe_v_system_health AS")


def test_a_materialised_view_carries_no_on_cluster(rendered):
    sql = rendered[Platform.SELF_HOSTED]["data.otel_traces_trace_id_ts_mv"].statements[0]
    assert "ON CLUSTER" not in sql
    assert " TO dfe." in sql


@pytest.mark.parametrize("view", ["view.dfe_v_system_health", "view.dfe_v_system_table_sizes"])
def test_the_system_views_measure_the_data_database_not_an_org(rendered, view):
    """An org id is a tenant id, never a database name."""
    sql = rendered[Platform.SELF_HOSTED][view].statements[0]
    assert "database = 'dfe'" in sql
    assert "org_id" not in sql


def test_engine_parameters_survive_replication(rendered):
    """Dropping a version column changes merge behaviour, silently."""
    sql = rendered[Platform.CLOUD]["data.alert_state"].statements[0]
    assert "ENGINE = ReplicatedReplacingMergeTree(last_fired_at)" in sql


def test_the_checksum_is_the_same_on_every_platform(rendered, manifest):
    for obj in manifest.objects:
        seen = {rendered[platform][obj.id].checksum for platform in PLATFORMS}
        assert len(seen) == 1, f"{obj.id} checksums differently per platform"


def test_the_checksum_matches_the_plain_engine_form():
    """A ledger row recorded for MergeTree() still reads as unchanged."""
    replicated = checksum(["CREATE TABLE a (x String)\nENGINE = ReplicatedMergeTree\nORDER BY x"])
    plain = checksum(["CREATE TABLE a (x String)\nENGINE = MergeTree()\nORDER BY x"])
    assert replicated == plain


@pytest.mark.parametrize(
    ("statement", "problem"),
    [
        ("CREATE TABLE d.t (x UInt8)\nENGINE = MergeTree()\nORDER BY x", "is not Replicated*"),
        ("CREATE TABLE d.t ON CLUSTER c (x UInt8)\nENGINE = ReplicatedMergeTree", "ON CLUSTER"),
        ("CREATE TABLE d.t (x UInt8)", "declares no ENGINE"),
        ("ALTER TABLE d.t ON CLUSTER '{cluster}' ADD COLUMN y String", "ON CLUSTER"),
        ("CREATE OR REPLACE VIEW d.v ON CLUSTER c AS SELECT 1", "ON CLUSTER"),
        ("CREATE DATABASE IF NOT EXISTS d ON CLUSTER c", "ON CLUSTER"),
        (
            "CREATE MATERIALIZED VIEW d.mv ENGINE = SummingMergeTree ORDER BY x AS SELECT 1",
            "inner engine SummingMergeTree",
        ),
        (
            "CREATE TABLE d.t (x UInt8)\n"
            "ENGINE = ReplicatedMergeTree('/clickhouse/tables/{shard}/t', '{replica}')\nORDER BY x",
            "names its own Keeper path",
        ),
        (
            "CREATE TABLE d.t (x UInt8, v UInt8)\n"
            "ENGINE = ReplicatedReplacingMergeTree( '/zk/t' , 'r1', v)\nORDER BY x",
            "names its own Keeper path",
        ),
        (
            "CREATE MATERIALIZED VIEW d.mv ENGINE = ReplicatedSummingMergeTree('/zk/mv', '{replica}') "
            "ORDER BY x AS SELECT 1",
            "names its own Keeper path",
        ),
    ],
)
def test_the_gate_names_every_way_off_the_one_shape(statement, problem):
    found = ddl_violations(statement)
    assert len(found) == 1
    assert problem in found[0]


@pytest.mark.parametrize(
    "statement",
    [
        "-- a header\nCREATE TABLE d.t (x UInt8 COMMENT 'ENGINE = MergeTree')\n"
        "ENGINE = ReplicatedMergeTree\nORDER BY x",
        "CREATE DATABASE IF NOT EXISTS d ON CLUSTER '{cluster}'\n"
        "ENGINE = Replicated('/clickhouse/databases/d', '{shard}', '{replica}')",
        "CREATE MATERIALIZED VIEW IF NOT EXISTS d.mv TO d.t AS\nSELECT 1",
        "GRANT SELECT ON d.v TO r",
        # One literal is a Graphite config section, not a Keeper path.
        "CREATE TABLE d.t (x UInt8)\nENGINE = ReplicatedGraphiteMergeTree('graphite_rollup')\n"
        "ORDER BY x",
        "CREATE TABLE d.t (x UInt8, v UInt8)\nENGINE = ReplicatedReplacingMergeTree(v)\nORDER BY x",
        # A Merge table stores no rows, so no replica can hold data another lacks.
        "CREATE TABLE IF NOT EXISTS d.t (x UInt8)\nENGINE = Merge(`d`, '^all_sources$')",
        "CREATE MATERIALIZED VIEW IF NOT EXISTS d.mv REFRESH EVERY 5 MINUTE APPEND TO d.t AS\n"
        "SELECT 1",
    ],
)
def test_the_gate_passes_the_one_shape(statement):
    assert ddl_violations(statement) == []


def test_the_checksum_moves_when_the_schema_does():
    one = checksum(["CREATE TABLE a (x String) ENGINE = MergeTree()"])
    two = checksum(["CREATE TABLE a (x Int64) ENGINE = MergeTree()"])
    assert one != two


@pytest.mark.parametrize(
    ("one", "two", "same"),
    [
        pytest.param("DROP TABLE a ON CLUSTER '{cluster}'", "DROP TABLE a", True, id="clause"),
        pytest.param(
            "COMMENT 'runs ON CLUSTER a'", "COMMENT 'runs ON CLUSTER b'", False, id="literal"
        ),
        pytest.param(
            "COMMENT 'it''s ON CLUSTER a'",
            "COMMENT 'it''s ON CLUSTER b'",
            False,
            id="after_a_quote",
        ),
        pytest.param(
            "DROP TABLE a -- it \nON CLUSTER c", "DROP TABLE a -- it", True, id="after_a_comment"
        ),
        pytest.param(
            "COMMENT 'ENGINE = ReplicatedMergeTree'",
            "COMMENT 'ENGINE = MergeTree'",
            False,
            id="engine_in_a_literal",
        ),
        pytest.param(
            "CREATE DATABASE d COMMENT ' ENGINE = Replicated(a)'",
            "CREATE DATABASE d COMMENT ' ENGINE = Replicated(b)'",
            False,
            id="database_engine_in_a_literal",
        ),
        pytest.param(
            f"COMMENT 'a, {WRITE_MARKS} = 0, b'",
            "COMMENT 'a, b'",
            False,
            id="platform_setting_in_a_literal",
        ),
        pytest.param(
            "SELECT `a ON CLUSTER b c`", "SELECT `a c`", False, id="clause_in_a_quoted_name"
        ),
        pytest.param(
            "SELECT 1 /* runs ON CLUSTER a */",
            "SELECT 1 /* runs ON CLUSTER b */",
            False,
            id="clause_in_a_comment",
        ),
    ],
)
def test_the_checksum_drops_the_platform_words_outside_a_literal(one, two, same):
    assert (checksum([one]) == checksum([two])) is same


def test_the_checksum_ignores_whitespace():
    assert checksum(["CREATE  TABLE a\n(x String)"]) == checksum(["CREATE TABLE a (x String)"])


@pytest.mark.parametrize(
    ("one", "two"),
    [
        pytest.param("WHERE x = 'a  b'", "WHERE x = 'a b'", id="string_literal"),
        pytest.param("WHERE x = 'a\nb'", "WHERE x = 'a b'", id="newline_in_literal"),
        pytest.param("SELECT 1 AS `a  b`", "SELECT 1 AS `a b`", id="backtick_identifier"),
        pytest.param('SELECT 1 AS "a  b"', 'SELECT 1 AS "a b"', id="quoted_identifier"),
        pytest.param("WHERE x = 'it''s  a'", "WHERE x = 'it''s a'", id="doubled_quote"),
        pytest.param(r"WHERE x = 'it\'s  a'", r"WHERE x = 'it\'s a'", id="escaped_quote"),
    ],
)
def test_the_checksum_moves_when_whitespace_inside_quotes_does(one, two):
    assert checksum([one]) != checksum([two])


@pytest.mark.parametrize(
    ("one", "two"),
    [
        pytest.param("SELECT 'a'  ,\n'b'", "SELECT 'a' , 'b'", id="between_literals"),
        pytest.param(
            "SELECT 1 -- the view's  window\nFROM t",
            "SELECT 1 -- the view's window FROM t",
            id="apostrophe_in_a_line_comment",
        ),
        pytest.param("SELECT /* it's */  1", "SELECT /* it's */ 1", id="block_comment"),
    ],
)
def test_whitespace_outside_quotes_still_collapses(one, two):
    assert checksum([one]) == checksum([two])


# ClickHouse stores each of these literals as the comment beside it. With a
# single backslash it rejects the trailing and quote rows and stores a tab for
# the escape row.
@pytest.mark.parametrize(
    ("comment", "literal"),
    [
        pytest.param("tenant's id", r"'tenant\'s id'", id="quote"),
        pytest.param("path C:\\temp\\", r"'path C:\\temp\\'", id="trailing_backslash"),
        pytest.param("regex \\d+ and \\t", r"'regex \\d+ and \\t'", id="escape_sequence"),
        pytest.param("it's a \\' quote", r"'it\'s a \\\' quote'", id="escaped_quote"),
    ],
)
def test_a_comment_reaches_clickhouse_as_written(manifest, comment, literal):
    column = Column(name="c", ch_override="String", comment=comment)
    assert Renderer(manifest).tables.column_def(column) == f"`c` String COMMENT {literal}"


@pytest.mark.parametrize(
    ("attribute", "clause", "codec"),
    [
        ((), "DEFAULT", True),
        (("materialized",), "MATERIALIZED", True),
        (("alias",), "ALIAS", False),
    ],
)
def test_an_alias_column_takes_no_codec_from_its_type(
    manifest, attribute: tuple[str, ...], clause: str, codec: bool
):
    column = Column(name="c", primitive="integer", attribute=attribute, default="a")

    rendered = Renderer(manifest).tables.column_def(column)

    assert f" {clause} a" in rendered
    assert ("CODEC(" in rendered) is codec


@pytest.mark.parametrize(
    ("attribute", "default", "codec", "match"),
    [
        ("alias", "a", "ZSTD(1)", "takes no codec"),
        ("alias", None, None, "needs its expression"),
        ("materialized", None, None, "needs its expression"),
        ("alias", "   ", None, "needs its expression"),
        ("materialized", "", None, "needs its expression"),
    ],
)
def test_a_computed_column_clickhouse_would_reject_is_refused(
    manifest, attribute: str, default: str | None, codec: str | None, match: str
):
    column = Column(
        name="c", primitive="integer", attribute=(attribute,), default=default, codec=codec
    )

    with pytest.raises(SchemaError, match=match):
        Renderer(manifest).tables.column_def(column)


def test_a_column_cannot_be_both_materialized_and_alias(manifest):
    column = Column(name="c", primitive="integer", attribute=("materialized", "alias"), default="a")

    with pytest.raises(SchemaError, match="not both"):
        Renderer(manifest).tables.column_def(column)


@pytest.mark.parametrize(
    ("column", "clause"),
    [
        pytest.param("{name: c, type: integer, default: 0}", " DEFAULT 0", id="zero"),
        pytest.param("{name: c, type: integer, default: false}", " DEFAULT False", id="false"),
        pytest.param("{name: c, ch_type: UInt8, materialized: 0}", " MATERIALIZED 0", id="exact"),
    ],
)
def test_an_unquoted_zero_in_a_file_is_an_expression(manifest, tmp_path, column, clause):
    path = tmp_path / "t.yaml"
    path.write_text(
        f'current: "1.0.0"\nversions:\n  "1.0.0":\n    columns:\n      - {column}\n',
        encoding="utf-8",
    )

    (loaded,) = load_columns(path)

    assert clause in Renderer(manifest).tables.column_def(loaded)


def _render_one(tmp_path: Path, block: str, *, kind: str = "table"):
    """Render the one object of a tree whose definition file holds *block*."""
    for tree in ("registries", "roles"):
        shutil.copytree(REPO / tree, tmp_path / tree)
    (tmp_path / "tables").mkdir()
    (tmp_path / "tables/t.yaml").write_text(
        f'current: "1.0.0"\nversions:\n  "1.0.0":\n    {block}\n'
        "    columns:\n"
        "      - {name: k, ch_type: UInt8, order: 0}\n"
        "      - {name: ts, ch_type: DateTime}\n"
        "      - {name: v, ch_type: UInt64}\n",
        encoding="utf-8",
    )
    (tmp_path / "manifest.yaml").write_text(
        "manifest_version: 1\n"
        "databases:\n  - {key: data, parameter: data_database}\n"
        f"objects:\n  - {{id: data.t, kind: {kind}, database: data, "
        "defines: tables/t, additive: true}\n",
        encoding="utf-8",
    )
    manifest = load_manifest(root=tmp_path)
    return Renderer(manifest).render(manifest.objects[0])


@pytest.mark.parametrize("key", ["ttl_day", "order_bye"])
def test_a_table_block_key_nothing_reads_is_refused_by_name(tmp_path, key):
    with pytest.raises(SchemaError, match=f"'{key}', which nothing reads"):
        _render_one(tmp_path, f"table: {{name: t, {key}: 7}}")


def test_every_documented_table_key_is_read(tmp_path):
    rendered = _render_one(
        tmp_path,
        'table: {name: t, engine: "ReplacingMergeTree(v)", partition_by: "toDate(ts)", '
        'partition_column: ts, partition_granularity: month, order_by: "k, ts", '
        "index_granularity: 4096, ttl_days: 7, ttl_columns: [ts], projection_order_by: ts, "
        'indexes: ["INDEX idx_v v TYPE minmax GRANULARITY 1"], reader_grant: true}',
    )

    create, grant = rendered.statements
    for clause in (
        "ENGINE = ReplicatedReplacingMergeTree(v)",
        "PARTITION BY toDate(ts)",
        "ORDER BY (k, ts)",
        "index_granularity = 4096",
        "INTERVAL 7 DAY",
        "PROJECTION ts_optimized",
        "INDEX idx_v v TYPE minmax",
    ):
        assert clause in create
    assert grant.startswith("GRANT SELECT ON dfe.t TO ")


@pytest.mark.parametrize(
    "key", ["index_granularity: 8192", "partition_column: ts", "partition_granularity: day"]
)
def test_a_merge_table_takes_no_clause_it_would_drop(tmp_path, key):
    block = f"table: {{name: t, engine: \"Merge({{db}}, '^x$')\", {key}}}"

    with pytest.raises(SchemaError, match="stores no rows"):
        _render_one(tmp_path, block)


def test_a_materialized_view_key_nothing_reads_is_refused_by_name(tmp_path):
    block = 'materialized_view: {name: mv, to: t, refesh: "EVERY 5 MINUTE", select: SELECT 1}'

    with pytest.raises(SchemaError, match="'refesh', which nothing reads"):
        _render_one(tmp_path, block, kind="materialized_view")


@pytest.mark.parametrize(
    ("expr", "renders"),
    [
        pytest.param("@source: host.name", True, id="loader-source"),
        pytest.param("@skip", True, id="loader-skip"),
        pytest.param("@coerce: string", True, id="loader-coerce"),
        pytest.param("@generated: now64(3)", True, id="descriptive-generated"),
        pytest.param("@captured: raw_payload", True, id="descriptive-captured"),
        pytest.param("plain text, no directive", True, id="no-directive"),
        pytest.param("@config: x", False, id="unknown-config"),
        pytest.param("@sourc: host.name", False, id="typo"),
        pytest.param("@", False, id="bare-at"),
    ],
)
def test_a_column_renders_only_known_directives(manifest, expr, renders):
    column = Column(name="c", ch_override="String", expr=expr)
    if renders:
        assert Renderer(manifest).tables.column_def(column).startswith("`c` String COMMENT")
    else:
        with pytest.raises(SchemaError, match="not a known directive"):
            Renderer(manifest).tables.column_def(column)


def test_the_directive_list_ships_in_the_package():
    assert {
        "skip",
        "default",
        "source",
        "renamed",
        "computed",
        "coerce",
    } == dfe_schemas.LOADER_DIRECTIVES


def test_the_landing_table_is_named_main(rendered):
    assert rendered[Platform.SELF_HOSTED]["data.main"].name == "main"
    assert "`dfe`.`main`" in rendered[Platform.SELF_HOSTED]["data.main"].statements[0]


def test_the_landing_table_takes_the_deployment_retention(manifest):
    """It declares ttl_columns and no ttl_days, so the deployment default applies."""
    sql = (
        Renderer(manifest, default_ttl_days=45)
        .render(next(obj for obj in manifest.objects if obj.id == "data.main"))
        .statements[0]
    )
    assert "TTL _timestamp_load + INTERVAL 45 DAY" in sql


def test_a_declared_retention_beats_the_deployment_default(manifest):
    sql = (
        Renderer(manifest, default_ttl_days=45)
        .render(next(obj for obj in manifest.objects if obj.id == "data.alert_state"))
        .statements[0]
    )
    assert "INTERVAL 30 DAY" in sql


def _settings_clause(sql: str) -> str:
    """The SETTINGS clause of a rendered CREATE TABLE, up to the table COMMENT."""
    _, sep, tail = sql.partition("\nSETTINGS\n")
    assert sep, f"no SETTINGS clause in:\n{sql}"
    return tail.split("\nCOMMENT ", 1)[0]


def test_a_json_table_caps_the_subcolumns_a_merge_writes(rendered):
    """Uncapped, a merge over map-shaped JSON keys writes a stream per key and runs out of memory."""
    for platform in PLATFORMS:
        for object_id in sorted(JSON_TABLES):
            clause = _settings_clause(rendered[platform][object_id].statements[0])
            assert f"{MERGE_CAP} = " in clause, f"{object_id} ({platform}) has no {MERGE_CAP}"
            for name, value in JSON_TABLE_SETTINGS.items():
                assert f"{name} = {value}" in clause, f"{object_id} ({platform}): {clause}"


def test_a_json_table_takes_write_marks_off_on_self_hosted_only(rendered):
    for object_id in sorted(JSON_TABLES):
        self_hosted = _settings_clause(rendered[Platform.SELF_HOSTED][object_id].statements[0])
        cloud = _settings_clause(rendered[Platform.CLOUD][object_id].statements[0])
        assert f"{WRITE_MARKS} = 0" in self_hosted, f"{object_id}: {self_hosted}"
        assert WRITE_MARKS not in cloud, f"{object_id}: {cloud}"


def test_an_inherited_json_limit_reads_the_header_of_the_root_rendered(tmp_path):
    """otel_logs' BodyJson inherits _json's limit from the root's header, not the package's."""
    root = tmp_path / "schemas"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".*", "tests", "*.py", "*.lock"))
    header = root / "common-header" / "timeseries.yaml"
    text = header.read_text(encoding="utf-8")
    header.write_text(
        text.replace("max_dynamic_paths: 2048", "max_dynamic_paths: 7"),
        encoding="utf-8",
        newline="\n",
    )
    custom = load_manifest(root=root)
    logs = next(obj for obj in custom.objects if obj.id == "data.otel_logs")
    (statement,) = Renderer(custom).render(logs).statements[:1]
    assert "`BodyJson` JSON(max_dynamic_paths=7)" in statement


def test_a_table_without_a_json_column_carries_no_json_setting(rendered, manifest):
    """The cap means nothing without a JSON column, so it stays off every other table."""
    tables = [
        obj.id for obj in manifest.objects if obj.kind == "table" and obj.id not in DATALESS_TABLES
    ]
    assert set(tables) > JSON_TABLES
    for object_id in tables:
        clause = _settings_clause(rendered[Platform.SELF_HOSTED][object_id].statements[0])
        assert (MERGE_CAP in clause) is (object_id in JSON_TABLES), f"{object_id}: {clause}"
        assert (WRITE_MARKS in clause) is (object_id in JSON_TABLES), f"{object_id}: {clause}"


@pytest.mark.parametrize(
    "object_id",
    [
        # A ledger that expires cannot answer which version an object came from.
        "data.schema_migrations",
        # A TTL that empties an idle lease table drops the last quorum part every
        # sequential lease read requires, so no applier can take the lease again.
        "data.schema_lock",
        "data.hunt_lease",
    ],
)
def test_ledgers_and_leases_carry_no_ttl(rendered, object_id):
    for platform in (Platform.SELF_HOSTED, Platform.CLOUD):
        assert "TTL " not in rendered[platform][object_id].statements[0], object_id


@pytest.mark.parametrize(
    "column",
    [
        "`error` String DEFAULT ''",
        "`duration_ms` Float64 DEFAULT 0",
        "`cost_window_minutes` UInt32 DEFAULT 0",
        "`cost_estimate` String DEFAULT ''",
        "`alert_status` String DEFAULT ''",
        "`alert_tries` UInt32 DEFAULT 0",
        "`alert_error` String DEFAULT ''",
        "`alert_owed` String DEFAULT ''",
    ],
)
def test_a_hunt_fire_stores_its_error_duration_cost_and_alert(rendered, column):
    """The hunt runner leaves a column out where a fire has nothing for it, so each needs a default."""
    for platform in PLATFORMS:
        assert column in rendered[platform]["data.hunt_run"].statements[0], platform


def test_the_waiting_alerts_of_hunt_run_are_indexed(rendered):
    for platform in PLATFORMS:
        create = rendered[platform]["data.hunt_run"].statements[0]
        assert "INDEX idx_alert_status alert_status TYPE set(0) GRANULARITY 1" in create, platform


def test_the_data_database_is_a_parameter(manifest):
    sql = (
        Renderer(manifest, data_database="warehouse")
        .render(next(obj for obj in manifest.objects if obj.id == "data.main"))
        .statements[0]
    )
    assert "`warehouse`.`main`" in sql


def test_the_meta_database_stays_fixed(manifest):
    sql = (
        Renderer(manifest, data_database="warehouse")
        .render(next(obj for obj in manifest.objects if obj.id == "meta.orgs"))
        .statements[0]
    )
    assert "`dfe_meta`.`orgs`" in sql


def test_a_view_grants_select_to_the_reader_role(rendered):
    statements = rendered[Platform.SELF_HOSTED]["view.dfe_v_system_health"].statements
    assert statements[-1] == "GRANT SELECT ON dfe.dfe_v_system_health TO dfe_query_reader_role"


def test_a_tier_creates_its_role_before_its_quota(rendered):
    """ClickHouse rejects a quota naming a role that does not exist yet."""
    statements = rendered[Platform.SELF_HOSTED]["role.analyst_tier_2"].statements
    role_at = next(i for i, s in enumerate(statements) if s.startswith("CREATE ROLE"))
    quota_at = next(i for i, s in enumerate(statements) if s.startswith("CREATE QUOTA"))
    assert role_at < quota_at


def test_a_role_grant_names_the_deployment_database(manifest):
    statements = (
        Renderer(manifest, data_database="warehouse")
        .render(next(obj for obj in manifest.objects if obj.id == "role.loader"))
        .statements
    )
    assert (
        "GRANT INSERT ON warehouse.*, SELECT ON system.columns, SELECT ON system.tables "
        "TO `dfe_loader_role` WITH REPLACE OPTION"
    ) in statements


def test_the_tenant_role_grants_only_the_six_system_tables(rendered):
    statements = rendered[Platform.SELF_HOSTED]["role.tenant"].statements
    (grant,) = [s for s in statements if s.startswith("GRANT")]
    granted = {target.split(" ")[0].rstrip(",") for target in grant.split("system.")[1:]}
    assert granted == {
        "columns",
        "merge_tree_settings",
        "settings",
        "shared_merge_tree_settings",
        "table_engines",
        "tables",
    }
    assert grant.endswith("WITH REPLACE OPTION")


@pytest.mark.parametrize("role", ["role.analyst_tier_2", "role.query_reader", "role.otel_writer"])
def test_a_role_carries_its_whole_grant_list_in_one_replacing_statement(rendered, role):
    """Several GRANTs each WITH REPLACE OPTION would leave only the last one."""
    grants = [s for s in rendered[Platform.SELF_HOSTED][role].statements if "GRANT" in s]
    assert len(grants) == 1
    assert grants[0].endswith("WITH REPLACE OPTION")


def test_a_topic_renders_its_admin_spec(rendered):
    landing = rendered[Platform.SELF_HOSTED]["topic.main_land"]
    assert landing.topic["name"] == "main_land"
    assert landing.topic["config"]["max.message.bytes"] == "16777216"
    assert "retention.ms" in landing.topic["config"]


def test_a_topic_replication_factor_is_clamped_to_the_brokers(manifest):
    """More replicas than brokers leaves a topic un-Ready forever."""
    obj = next(o for o in manifest.objects if o.id == "topic.dfe_loader_dlq")
    one = Renderer(manifest, broker_count=1).render(obj).topic
    three = Renderer(manifest, broker_count=3).render(obj).topic
    assert one is not None
    assert three is not None
    assert one["replication_factor"] == 1
    assert three["replication_factor"] == 3


def test_the_landing_topic_renders_its_tiering_key_only_when_asked(manifest):
    """A scale deploy with tiered storage on must still tier its landing topic."""
    obj = next(o for o in manifest.objects if o.id == "topic.main_land")
    off = Renderer(manifest).render(obj).topic
    on = Renderer(manifest, kafka_tiered_storage=True).render(obj).topic
    assert off is not None
    assert on is not None
    assert "remote.storage.enable" not in off["config"]
    assert on["config"]["remote.storage.enable"] == "true"


def test_a_dlq_keeps_a_poisoned_message_for_a_week(rendered):
    dlq = rendered[Platform.SELF_HOSTED]["topic.dfe_receiver_dlq"]
    assert dlq.topic["config"]["retention.ms"] == str(168 * 3_600_000)


@pytest.mark.parametrize("platform", PLATFORMS)
def test_every_object_a_statement_names_is_in_the_manifest(rendered, platform):
    names = [qualified_name(obj) for obj in rendered[platform].values()]
    declared = set(names)
    assert len(names) == len(declared), "two objects render to one name"
    for obj in rendered[platform].values():
        missing = referenced_objects(obj) - declared
        assert not missing, f"{obj.id} names {sorted(missing)}, which nothing declares"


def test_a_reference_to_an_undeclared_object_is_visible():
    from dfe_schemas.render import RenderedObject

    rendered = RenderedObject(
        id="view.x",
        kind="view",
        database="dfe",
        name="x",
        platform="self_hosted",
        additive=True,
        optional=False,
        statements=("CREATE OR REPLACE VIEW dfe.x AS SELECT * FROM dfe.gone",),
        checksum="",
    )
    assert referenced_objects(rendered) == {"dfe.gone"}


def test_a_grant_wildcard_names_no_object():
    from dfe_schemas.render import RenderedObject

    rendered = RenderedObject(
        id="role.x",
        kind="role",
        database="dfe",
        name="x",
        platform="self_hosted",
        additive=True,
        optional=False,
        statements=("GRANT INSERT ON dfe.otel_* TO `r`", "GRANT SELECT ON dfe.kept TO `r`"),
        checksum="",
    )
    assert referenced_objects(rendered) == {"dfe.kept"}


def test_an_unknown_kind_does_not_render(manifest):
    from dataclasses import replace

    obj = replace(manifest.objects[0], kind="sequence")
    with pytest.raises(SchemaError, match="nothing renders"):
        Renderer(manifest).render(obj)


@pytest.mark.parametrize("platform", PLATFORMS)
def test_the_dlq_table_is_replicated_with_thirty_day_retention(rendered, platform):
    sql = rendered[platform]["data.dlq"].statements[0]
    assert "ENGINE = ReplicatedMergeTree\n" in sql
    assert "PARTITION BY toYYYYMMDD(_timestamp_load)" in sql
    assert "INTERVAL 30 DAY" in sql
    for column in (
        "`service` LowCardinality(String)",
        "`attempts` UInt32",
        "`original_bytes` UInt64 DEFAULT 0",
        "`raw_encoding` LowCardinality(Nullable(String))",
        "COMMENT '@source: _json - ",
        "COMMENT '@source: source.topic - ",
    ):
        assert column in sql, column
