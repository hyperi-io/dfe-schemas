#  Project:      dfe-schemas
#  File:         tests/test_manifest.py
#  Purpose:      The apply manifest is the one list, and it checks itself
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""The manifest rejects a duplicate id and a dependency declared too late.

A duplicate id means the definition that applies second wins with no error. A
dependency declared LATER than its dependant fails on a fresh cluster and
succeeds on every re-run.
"""

import shutil

import pytest

import dfe_schemas
from dfe_schemas.manifest import KINDS, ManifestError, load_manifest

ROOT = dfe_schemas.schemas_root()


@pytest.fixture
def manifest():
    return load_manifest(root=ROOT)


def _write(tmp_path, body: str):
    """A schemas root carrying *body* as its manifest and the real trees beside it."""
    for tree in ("tables", "hunts", "common-header", "registries", "views", "roles", "topics"):
        shutil.copytree(ROOT / tree, tmp_path / tree)
    (tmp_path / "manifest.yaml").write_text(body, encoding="utf-8")
    return tmp_path


_MINIMAL = """
manifest_version: 1
databases:
  - key: data
    parameter: data_database
objects:
  - id: db.data
    kind: database
    database: data
    additive: false
    depends_on: []
  - id: data.alert_state
    kind: table
    database: data
    defines: tables/internal/alert_state
    additive: true
    depends_on: [db.data]
"""


def test_the_shipped_manifest_loads(manifest):
    assert manifest.manifest_version == 1
    assert manifest.objects
    assert {obj.kind for obj in manifest.objects} <= set(KINDS)


def test_the_migration_ledger_comes_first(manifest):
    """The applier records every other object into it, its own row included."""
    tables = [obj.id for obj in manifest.by_kind("table")]
    assert tables[0] == "data.schema_migrations"


def test_the_landing_table_is_main(manifest):
    landing = next(obj for obj in manifest.objects if obj.id == "data.main")
    assert landing.defines == "tables/core/main"
    assert landing.header == "timeseries"


def test_the_data_database_comes_from_a_parameter(manifest):
    """A literal here would create objects in a database the deployment renamed."""
    assert manifest.database_name("data", data_database="other") == "other"
    assert manifest.database_name("meta", data_database="other") == "dfe_meta"


def test_an_unknown_database_key_is_an_error(manifest):
    with pytest.raises(ManifestError):
        manifest.database_name("nope", data_database="dfe")


def test_a_duplicate_id_is_refused(tmp_path):
    body = (
        _MINIMAL
        + """
  - id: data.alert_state
    kind: table
    database: data
    defines: tables/internal/hunt_state
    additive: true
    depends_on: [db.data]
"""
    )
    with pytest.raises(ManifestError, match="declared twice"):
        load_manifest(root=_write(tmp_path, body))


def test_the_manifest_names_every_table_definition(manifest):
    """Nothing else builds a table from its file, so an unnamed one would ship unread."""
    shipped = {
        path.relative_to(ROOT).with_suffix("").as_posix()
        for path in (ROOT / "tables").rglob("*.yaml")
    }
    named = {obj.defines for obj in manifest.by_kind("table") if obj.defines}
    assert shipped == {name for name in named if name.startswith("tables/")}


def test_only_the_query_log_archive_is_optional(manifest):
    """A server with query logging off skips these two, and no other object may be skipped."""
    assert {obj.id for obj in manifest.objects if obj.optional} == {
        "data.query_log_archive",
        "data.query_log_archive_mv",
    }


@pytest.mark.parametrize(
    ("declared", "match"),
    [
        pytest.param("    nme: dfe_meta", "'nme', which nothing reads", id="typo"),
        pytest.param(
            "    name: dfe_meta\n  - key: meta\n    name: other",
            "database 'meta': declared twice",
            id="same-key-twice",
        ),
        pytest.param("", "one of 'parameter' and 'name'", id="neither"),
        pytest.param(
            "    name: dfe_meta\n    parameter: data_database",
            "one of 'parameter' and 'name'",
            id="both",
        ),
    ],
)
def test_a_database_that_would_land_in_the_wrong_place_is_refused(tmp_path, declared, match):
    body = _MINIMAL.replace("objects:", f"  - key: meta\n{declared}\nobjects:")
    with pytest.raises(ManifestError, match=match):
        load_manifest(root=_write(tmp_path, body))


def test_a_database_with_no_key_is_refused(tmp_path):
    body = _MINIMAL.replace("objects:", "  - name: dfe_meta\nobjects:")
    with pytest.raises(ManifestError, match="'dfe_meta' has no key"):
        load_manifest(root=_write(tmp_path, body))


def test_a_manifest_key_nothing_reads_is_refused_by_name(tmp_path):
    body = _MINIMAL.replace("additive: true", "additive: true\n    optonal: true", 1)
    with pytest.raises(ManifestError, match="'optonal', which nothing reads"):
        load_manifest(root=_write(tmp_path, body))


def test_a_forward_dependency_is_refused(tmp_path):
    body = _MINIMAL.replace("depends_on: [db.data]", "depends_on: [data.later]")
    with pytest.raises(ManifestError, match="not declared before it"):
        load_manifest(root=_write(tmp_path, body))


def test_a_definition_that_does_not_exist_is_refused(tmp_path):
    body = _MINIMAL.replace("tables/internal/alert_state", "tables/internal/nope")
    with pytest.raises(ManifestError, match="does not exist"):
        load_manifest(root=_write(tmp_path, body))


def test_an_undeclared_database_is_refused(tmp_path):
    body = _MINIMAL.replace("database: data\n    defines", "database: elsewhere\n    defines")
    with pytest.raises(ManifestError, match="is not declared"):
        load_manifest(root=_write(tmp_path, body))


def test_an_unsupported_manifest_version_is_refused(tmp_path):
    body = _MINIMAL.replace("manifest_version: 1", "manifest_version: 99")
    with pytest.raises(ManifestError, match="not supported"):
        load_manifest(root=_write(tmp_path, body))
