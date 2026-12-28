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
from sigma.pipelines.common import windows_logsource_mapping
from sigma.pipelines.splunk import splunk_cim_data_model
from sigma.pipelines.sysmon.sysmon import (
    sysmon_generic_logsource_additional_conditions,
    sysmon_generic_logsource_eventid_mapping,
)
from sigma.pipelines.windows.windows import (
    generic_logsource_to_windows_audit_event_mapping,
    windows_generic_category_channel_mapping,
)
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
    "sigma": {"*", "windows", "linux"},
}


def _step_faults(step: object) -> list[str]:
    if isinstance(step, str):
        return [] if re.fullmatch(r"[a-z][a-z0-9_]*", step) else [f"mapping name {step!r}"]
    if not isinstance(step, Mapping):
        return [f"step {step!r}"]
    if "log_sources" in step:
        faults = [f"key {key!r}" for key in step.keys() - {"log_sources"}]
        entries = step["log_sources"] or [{}]
        return faults + [fault for entry in entries for fault in _log_source_faults(entry)]
    if "values" in step or "refused" in step:
        known = {"values", "refused", "category", "service"}
        faults = [f"key {key!r}" for key in step.keys() - known]
        faults += _value_faults(step["values"]) if "values" in step else []
        return faults + (_refused_faults(step["refused"]) if "refused" in step else [])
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


def _value_faults(values: object) -> list[str]:
    if not isinstance(values, Mapping) or not values:
        return [f"values {values!r}"]
    faults = []
    for field, held in values.items():
        if not isinstance(held, Mapping) or not held:
            faults.append(f"{field}: {held!r}")
            continue
        # Unquoted, true and false reach the engine as booleans, which it rejects.
        faults += [
            f"{field}: {written!r}: {value!r}"
            for written, value in held.items()
            if not (isinstance(written, str) and isinstance(value, str) and value)
        ]
    return faults


def _refused_faults(refused: object) -> list[str]:
    if not isinstance(refused, Mapping) or not refused:
        return [f"refused {refused!r}"]
    return [
        f"{field}: {texts!r}"
        for field, texts in refused.items()
        if not (isinstance(texts, list) and texts and all(isinstance(t, str) for t in texts))
    ]


def _log_source_faults(entry: Mapping) -> list[str]:
    faults = [f"key {key!r}" for key in entry.keys() - {"category", "service", "where"}]
    if not (entry.get("category") or entry.get("service")):
        faults.append(f"neither category nor service: {entry!r}")
    where = entry.get("where")
    if not isinstance(where, list):
        return [*faults, f"where {where!r}"]
    for tests in where:
        if not isinstance(tests, Mapping) or not tests:
            faults.append(f"alternative {tests!r}")
            continue
        for field, value in tests.items():
            values = value if isinstance(value, list) else [value]
            if not _TARGET.fullmatch(field) or not values:
                faults.append(f"{field}: {value!r}")
            faults += [
                f"{field}: {v!r}"
                for v in values
                if isinstance(v, bool) or not isinstance(v, str | int)
            ]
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
        {"values": {}},
        {"refused": {}},
        {"refused": {"Details": []}},
        {"refused": {"Details": "DWORD"}},
        {"refused": {"Details": ["DWORD"]}, "fields": {"a": "b"}},
        {"values": {"Initiated": {}}},
        {"values": {"Initiated": "egress"}},
        {"values": {"Initiated": {True: "egress"}}},
        {"values": {"Initiated": {"true": "egress"}}, "fields": {"a": "b"}},
        {"log_sources": []},
        {"log_sources": [{"where": []}]},
        {"log_sources": [{"category": "x"}]},
        {"log_sources": [{"category": "x", "where": [{}]}]},
        {"log_sources": [{"category": "x", "where": [{"event.code": []}]}]},
        {"log_sources": [{"category": "x", "where": [{"event.code": {"a": 1}}]}]},
        {"log_sources": [{"category": "x", "wher": []}]},
        {"log_sources": [{"category": "x", "where": [{"Initiated": True}]}]},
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
        fields = next(step["fields"] for step in _ecs_steps(product) if "fields" in step)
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


def _splunk_cim_names() -> set[tuple[str, str]]:
    """Return each Sigma field `splunk_cim` renames with each name it writes, dataset first."""
    return {
        (field, target)
        for item in splunk_cim_data_model().items
        if isinstance(item.transformation, FieldMappingTransformation)
        for field, targets in item.transformation.mapping.items()
        for target in ([targets] if isinstance(targets, str) else targets)
    }


@pytest.mark.parametrize("product", sorted(_PRODUCTS["cim"]))
def test_a_cim_rule_reads_the_name_splunk_cim_puts_the_dataset_before(product):
    *_, pipeline, strip = read_yaml(FIELD_MAPS / "cim" / "_default.yaml")["sigma"][product]
    datasets = {f"{name.partition('.')[0]}." for _, name in _splunk_cim_names()}

    assert pipeline == "splunk_cim"
    assert strip == {"prefixes": dict.fromkeys(datasets, "")}


def test_a_cim_name_reads_the_column_the_sigma_map_gives_its_field():
    cim, sigma = (
        read_yaml(FIELD_MAPS / name / "_default.yaml")["mappings"] for name in ("cim", "sigma")
    )
    named = {(field, name.partition(".")[2]) for field, name in _splunk_cim_names()}

    # ECS has no integrity level, and its own transaction_id is another number.
    assert {n for _, n in named} - cim.keys() == {"process_integrity_level", "transaction_id"}
    differ = {f for f, n in named if n in cim and f in sigma and cim[n] != sigma[f]}
    # CIM keeps a URL's path apart, and puts host names and addresses alike under `src`.
    assert differ == {"c-uri-stem", "src_ip"}


# The event code and channel fields of each standard that binds Windows log sources.
_WINDOWS_FIELDS = {"ecs": ("winlog.channel", "event.code"), "sigma": ("Channel", "EventID")}


def _log_sources(standard: str, product: str) -> dict[tuple[str | None, str | None], list]:
    steps = read_yaml(FIELD_MAPS / standard / "_default.yaml")["sigma"][product]
    [entries] = [step["log_sources"] for step in steps if "log_sources" in step]
    keyed = {(e.get("category"), e.get("service")): e["where"] for e in entries}
    assert len(keyed) == len(entries), "a log source is listed twice"
    return keyed


def _listed(value: object) -> set:
    return set(value) if isinstance(value, list) else {value}


@pytest.mark.parametrize("standard", sorted(_WINDOWS_FIELDS))
def test_a_windows_service_reads_the_channels_pysigma_gives_it(standard: str):
    channel, _ = _WINDOWS_FIELDS[standard]
    entries = _log_sources(standard, "windows")
    wrong = {}
    for service, channels in windows_logsource_mapping.items():
        where = entries.get((None, service), [])
        read = [_listed(tests[channel]) for tests in where]
        if read != [_listed(channels)]:
            wrong[service] = read
    assert not wrong


@pytest.mark.parametrize("standard", sorted(_WINDOWS_FIELDS))
def test_a_category_reads_the_sysmon_event_pysigma_gives_it(standard: str):
    channel, code = _WINDOWS_FIELDS[standard]
    entries = _log_sources(standard, "windows")
    sysmon = windows_logsource_mapping["sysmon"]
    wrong = {}
    for category, event in sysmon_generic_logsource_eventid_mapping.items():
        found = [t for t in entries.get((category, None), []) if t[channel] == sysmon]
        added = sysmon_generic_logsource_additional_conditions.get(category, {})
        tested = {
            field.removeprefix("winlog.event_data."): value
            for t in found
            for field, value in t.items()
            if field not in (channel, code)
        }
        if len(found) != 1 or _listed(found[0][code]) != _listed(event) or tested != added:
            wrong[category] = found
    assert not wrong


@pytest.mark.parametrize("standard", sorted(_WINDOWS_FIELDS))
def test_a_powershell_or_audit_category_reads_the_event_pysigma_gives_it(standard: str):
    channel, code = _WINDOWS_FIELDS[standard]
    entries = _log_sources(standard, "windows")
    for category, event in windows_generic_category_channel_mapping.items():
        [tests] = entries[(category, None)]
        channels = _listed(windows_logsource_mapping[str(event["service"])])
        assert (_listed(tests[channel]), tests[code]) == (channels, event["EventID"]), category
    for category in ("process_creation", "process_termination"):
        event = generic_logsource_to_windows_audit_event_mapping[category]["EventID"]
        assert {channel: "Security", code: event} in entries[(category, None)], category


def test_a_process_rule_reads_sysmon_1_and_security_4688_alone():
    sysmon = "Microsoft-Windows-Sysmon/Operational"
    assert _log_sources("ecs", "windows")[("process_creation", None)] == [
        {"winlog.channel": sysmon, "event.code": 1},
        {"winlog.channel": "Security", "event.code": 4688},
    ]


def test_both_maps_refuse_the_same_windows_values():
    refused = [
        read_yaml(FIELD_MAPS / name / "_default.yaml")["sigma"]["windows"][0]["refused"]
        for name in ("cim", "ecs")
    ]
    assert refused[0] == refused[1]


def test_both_windows_log_source_tables_say_the_same():
    renames = {
        "Channel": "winlog.channel",
        "EventID": "event.code",
        "EventType": "winlog.event_data.EventType",
    }
    sigma = {
        key: [{renames.get(f, f): v for f, v in tests.items()} for tests in where]
        for key, where in _log_sources("sigma", "windows").items()
    }
    assert sigma == _log_sources("ecs", "windows")


@pytest.mark.parametrize("product", ["kubernetes", "linux", "macos", "zeek"])
def test_a_log_source_names_a_dataset_the_catalogue_ships(product: str):
    shipped = set()
    for path in (ROOT / "catalogue").rglob("*.yaml"):
        block = read_yaml(path)["catalogue"]
        default = f"{block.get('package')}.{block.get('data_stream')}"
        shipped.update(block.get("datasets") or [default])
    named = {
        value
        for where in _log_sources("ecs", product).values()
        for tests in where
        for field, values in tests.items()
        if field.endswith(".dataset")
        for value in _listed(values)
    }
    # zeek.conn follows Zeek's own name for that log, conn.log.
    assert named <= shipped | {"zeek.conn"}
