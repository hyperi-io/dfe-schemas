#  Project:      dfe-schemas
#  File:         tests/test_field_maps.py
#  Purpose:      Every field-map target is a column the schema it maps onto defines
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""A field map names real columns, or its view does not exist.

dfe-engine renders a map as ``<target> AS <standard field>`` in one ``CREATE VIEW``,
and ClickHouse refuses the whole view when a single target is not a column
(code 47, UNKNOWN_IDENTIFIER). A map that also points at the wrong real column
creates fine and silently matches nothing, which is why the Sigma map has to name
``process_executable`` for ``Image`` rather than the basename in ``process_name``.
"""

import re
from collections.abc import Mapping
from pathlib import Path

import pytest
from sigma.pipelines.splunk import splunk_cim_data_model
from sigma.processing.transformations import FieldMappingTransformation

import dfe_schemas
from dfe_schemas.loader import compose, load_columns, load_profile, read_yaml

ROOT = dfe_schemas.schemas_root()
FIELD_MAPS = ROOT / "registries" / "field-maps"

# Every shipped map targets the ECS physical vocabulary under the default header.
HEADER_PROFILE = "timeseries"
VOCABULARY = "meta/elastic/ecs"


def _columns(ref: str) -> frozenset[str]:
    header = load_profile(HEADER_PROFILE, root=ROOT)
    meta = load_columns(ROOT / f"{ref}.yaml")
    return frozenset(column.name for column in compose(header, meta))


def _field_maps() -> list[Path]:
    return sorted(FIELD_MAPS.glob("*/*.yaml"))


@pytest.mark.parametrize("path", _field_maps(), ids=lambda path: f"{path.parent.name}/{path.name}")
def test_every_target_is_a_column_of_the_schema_it_maps_onto(path: Path):
    doc = read_yaml(path) or {}
    mappings = doc.get("mappings") or {}
    assert mappings, f"{path.relative_to(ROOT)} maps nothing"

    columns = _columns(VOCABULARY)
    missing = {field: target for field, target in mappings.items() if target not in columns}
    assert not missing, (
        f"{path.relative_to(ROOT)} targets columns {HEADER_PROFILE} + {VOCABULARY} does not "
        f"define: {missing}"
    )


@pytest.mark.parametrize(
    ("field", "column"),
    [
        # Sigma compares these against a full path, which a basename never equals.
        ("Image", "process_executable"),
        ("ParentImage", "process_parent_executable"),
        ("TargetFilename", "file_path"),
        ("ImageLoaded", "file_path"),
        # The Windows event number is event.code; event.id is a per-event identifier.
        ("EventID", "event_code"),
        # TargetObject carries the hive; registry.key drops it.
        ("TargetObject", "registry_path"),
    ],
)
def test_a_sigma_field_lands_on_the_column_pysigma_names_not_a_neighbour(field, column):
    """A neighbouring column exists, so the column check above cannot catch these."""
    doc = read_yaml(FIELD_MAPS / "sigma" / "_default.yaml")
    assert doc["mappings"][field] == column


# A target is a dotted name, with a position when it names one item of a list.
_TARGET = re.compile(r"@?[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)*(?:\[\d+\])?")

# The products SigmaHQ's core rules name, bar the cloud services.
_PRODUCTS = {
    "cim": {"windows", "*"},
    "ecs": {"windows", "linux", "macos", "kubernetes", "zeek"},
    "ocsf": set(),
    "sigma": {"*"},
}


def _step_faults(step: object) -> list[str]:
    if isinstance(step, str):
        return [] if re.fullmatch(r"[a-z][a-z0-9_]*", step) else [f"mapping name {step!r}"]
    if not isinstance(step, Mapping):
        return [f"step {step!r}"]
    faults = [f"key {key!r}" for key in step.keys() - {"fields", "prefixes", "category", "service"}]
    if ("fields" in step) == ("prefixes" in step):
        return [*faults, "takes one of fields and prefixes"]
    if "prefixes" in step:
        prefixes = step["prefixes"] or {"no prefixes": None}
        return faults + [f"{k}: {v!r}" for k, v in prefixes.items() if not isinstance(v, str)]
    for field, targets in (step["fields"] or {"no fields": ""}).items():
        names = targets if isinstance(targets, list) else [targets]
        faults += [f"{field}: {name!r}" for name in names or [""] if not _TARGET.fullmatch(name)]
    return faults


@pytest.mark.parametrize("standard", sorted(_PRODUCTS))
def test_a_sigma_block_names_its_products_and_well_formed_steps(standard: str):
    block = read_yaml(FIELD_MAPS / standard / "_default.yaml").get("sigma") or {}
    assert block.keys() == _PRODUCTS[standard]
    faults = {
        product: found
        for product, steps in block.items()
        if (found := [fault for step in steps for fault in _step_faults(step)])
    }
    assert not faults


@pytest.mark.parametrize(
    "step",
    [
        "Not A Name",
        ["ecs_windows"],
        {"service": "auditd"},
        {"fields": {}},
        {"prefixes": {}},
        {"prefixes": {"DNS.": None}},
        {"fields": {"a0": "process.args"}, "prefixes": {}},
        {"fields": {"a0": []}},
        {"fields": {"a0": "process.args[x]"}},
        {"fields": {"a0": "process.args"}, "servise": "auditd"},
    ],
)
def test_a_malformed_sigma_step_is_reported(step: object):
    assert _step_faults(step)


def _ecs_steps(product: str) -> list[Mapping]:
    steps = read_yaml(FIELD_MAPS / "ecs" / "_default.yaml")["sigma"][product]
    return [step for step in steps if isinstance(step, Mapping)]


def test_an_endpoint_rename_lands_on_the_column_the_sigma_map_names():
    mapped = read_yaml(FIELD_MAPS / "sigma" / "_default.yaml")["mappings"]
    # The sigma map has no default for these two.
    mapped |= {"CommandLine": "process_command_line", "User": "user_name"}
    for product in ("linux", "macos"):
        fields = _ecs_steps(product)[0]["fields"]
        assert {f: t.replace(".", "_") for f, t in fields.items()} == {f: mapped[f] for f in fields}


# The transform writes these with the rest of the record, and the schema gives them no column.
_AUDITD_WITHOUT_A_COLUMN = {
    *(f"auditd.log.a{n}" for n in range(4, 8)),
    "auditd.log.nametype",
}


def test_an_auditd_rename_lands_on_a_field_of_the_shipped_auditd_source():
    text = (ROOT / "additional" / "auditd" / "log.yaml").read_text(encoding="utf-8")
    known = set(re.findall(r"@source: (\S+?)'", text)) | _AUDITD_WITHOUT_A_COLUMN
    ecs = _columns(VOCABULARY)
    fields = next(step["fields"] for step in _ecs_steps("linux") if step.get("service"))
    names = {
        name
        for targets in fields.values()
        for name in (targets if isinstance(targets, list) else [targets])
    }
    missing = {
        name
        for name in names
        if name not in known and re.sub(r"\[\d+\]$", "", name).replace(".", "_") not in ecs
    }
    assert not missing
    # The number is in `syscall`. Rules name the call, which is in `SYSCALL`.
    assert fields["SYSCALL"] == "auditd.log.SYSCALL"
    # An existing `user.id` stops the transform's rename, and the record keeps `auditd.log.uid`.
    assert fields["uid"] == ["user.id", "auditd.log.uid"]


def _splunk_cim_names() -> dict[str, str]:
    """Return each Sigma field `splunk_cim` renames and the name it writes, dataset first."""
    return {
        field: target
        for item in splunk_cim_data_model().items
        if isinstance(item.transformation, FieldMappingTransformation)
        for field, targets in item.transformation.mapping.items()
        for target in ([targets] if isinstance(targets, str) else targets)
    }


@pytest.mark.parametrize("product", sorted(_PRODUCTS["cim"]))
def test_a_cim_rule_reads_the_name_splunk_cim_puts_the_dataset_before(product):
    *_, pipeline, strip = read_yaml(FIELD_MAPS / "cim" / "_default.yaml")["sigma"][product]
    datasets = {f"{name.partition('.')[0]}." for name in _splunk_cim_names().values()}

    assert pipeline == "splunk_cim"
    assert strip == {"prefixes": dict.fromkeys(datasets, "")}


def test_a_cim_name_reads_the_column_the_sigma_map_gives_its_field():
    cim, sigma = (
        read_yaml(FIELD_MAPS / name / "_default.yaml")["mappings"] for name in ("cim", "sigma")
    )
    named = {field: name.partition(".")[2] for field, name in _splunk_cim_names().items()}

    # ECS has no integrity level, and its own transaction_id is another number.
    assert set(named.values()) - cim.keys() == {"process_integrity_level", "transaction_id"}
    differ = {f for f, n in named.items() if n in cim and f in sigma and cim[n] != sigma[f]}
    # CIM keeps a URL's path apart, and puts host names and addresses alike under `src`.
    assert differ == {"c-uri-stem", "src_ip"}
