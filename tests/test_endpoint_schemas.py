#  Project:      dfe-schemas
#  File:         tests/test_endpoint_schemas.py
#  Purpose:      The endpoint schemas build a table, and their computed columns read right
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""Each endpoint schema is composed as dfe-engine composes it and applied to a real ClickHouse."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from dfe_schemas.loader import (
    Column,
    TypeRegistry,
    compose,
    load_columns,
    load_profile,
    load_version_entry,
)
from dfe_schemas.render import TableDDL, TableSpec
from tests.clickhouse_server import ClickHouse

pytestmark = pytest.mark.xdist_group("clickhouse")

ROOT = Path(__file__).resolve().parents[1]
_STREAMS = ("linux", "macos", "windows", "compliance")


def _own_columns(stream: str) -> list[Column]:
    return load_columns(ROOT / f"additional/endpoint/{stream}.yaml")


def _endpoint_columns(stream: str) -> list[Column]:
    """The profile, then the chosen ECS columns with the additional file's replacing them."""
    ecs = {column.name: column for column in load_columns(ROOT / "meta/elastic/ecs.yaml")}
    select = load_version_entry(ROOT / f"derived/endpoint/{stream}.yaml", require_columns=False)
    chosen = [
        replace(
            ecs[entry["name"]],
            cardinality=entry.get("cardinality", ecs[entry["name"]].cardinality),
            use_case=entry.get("index", ecs[entry["name"]].use_case),
        )
        for entry in select["select"]
    ]
    source = {column.name: column for column in (*chosen, *_own_columns(stream))}
    return compose(load_profile("timeseries"), list(source.values()))


def _computed(stream: str) -> list[str]:
    computed = {"materialized", "alias"}
    return [column.name for column in _own_columns(stream) if computed & set(column.attribute)]


@pytest.fixture(scope="module")
def clickhouse(clickhouse_server: ClickHouse) -> ClickHouse:
    clickhouse_server.run(
        "CREATE DATABASE endpoint ENGINE = "
        "Replicated('/clickhouse/databases/endpoint', '{shard}', '{replica}')"
    )
    for stream in _STREAMS:
        spec = TableSpec("endpoint", stream, tuple(_endpoint_columns(stream)))
        clickhouse_server.run(TableDDL.load().create_table(spec))
    return clickhouse_server


def _read(
    clickhouse: ClickHouse, stream: str, row: dict[str, Any], names: list[str]
) -> dict[str, Any]:
    """Those columns of *row*, stored in an otherwise empty table."""
    clickhouse.run(f"TRUNCATE TABLE endpoint.{stream}")
    clickhouse.run(f"INSERT INTO endpoint.{stream} FORMAT JSONEachRow {json.dumps(row)}")
    listed = ", ".join(f"`{name}`" for name in names)
    (stored,) = clickhouse.rows(f"SELECT {listed} FROM endpoint.{stream}")
    return stored


@pytest.mark.parametrize("stream", _STREAMS)
def test_a_computed_column_of_an_empty_record_is_null(clickhouse, stream):
    names = [column.name for column in _endpoint_columns(stream)]
    stored = _read(clickhouse, stream, {"_json": {}}, names)

    assert {name: stored[name] for name in _computed(stream)} == dict.fromkeys(_computed(stream))


@pytest.mark.parametrize("stream", _STREAMS)
def test_an_additional_column_replaces_the_ecs_one(clickhouse, stream):
    # A column's comment starts with the expression dfe-loader fills it from.
    rows = clickhouse.rows(
        f"SELECT name, comment FROM system.columns WHERE database = 'endpoint' AND table = '{stream}'"
    )
    stored = {row["name"]: row["comment"] for row in rows}
    wrong = [c.name for c in _own_columns(stream) if not stored[c.name].startswith(c.expr or "")]
    assert wrong == []


def test_a_windows_process_id_comes_from_ecs_alone():
    # Windows writes some of its own process ids in hex, which an integer column can't hold.
    read = {column.name: column.expr for column in _endpoint_columns("windows")}
    assert read["process_pid"] == "@source: process.pid"
    assert read["process_parent_pid"] == "@source: process.parent.pid"


@pytest.mark.parametrize(
    ("stream", "column", "value", "want_type", "want_codec"),
    [
        ("linux", "auditd_log_sequence", 1234, "Nullable(Int64)", "ZSTD(1)"),
        ("linux", "auditd_log_names", ["/etc/shadow"], "Array(String)", "ZSTD(1)"),
        (
            "linux",
            "auditd_log_record_types",
            ["SYSCALL", "PATH"],
            "Array(LowCardinality(String))",
            "ZSTD(1)",
        ),
        ("linux", "process_args", ["curl", "-s"], "Array(String)", "ZSTD(1)"),
        ("linux", "user_id", "0", "Nullable(String)", "ZSTD(1)"),
        ("macos", "macos_target", "/etc/hosts", "Nullable(String)", "ZSTD(1)"),
        ("macos", "process_pid", 501, "Nullable(Int64)", "ZSTD(1)"),
        ("windows", "process_pid", 4242, "Nullable(Int64)", "ZSTD(1)"),
        ("windows", "source_ip", "2001:db8::7", "Nullable(IPv6)", "LZ4"),
        ("windows", "powershell_file_script_block_text", "ls", "Nullable(String)", "ZSTD(3)"),
        ("compliance", "compliance_status_id", 3, "Nullable(Int64)", "ZSTD(1)"),
        ("compliance", "compliance_report_checks", 40, "Nullable(UInt64)", "ZSTD(1)"),
        (
            "compliance",
            "compliance_standards",
            ["ASD ISM"],
            "Array(LowCardinality(String))",
            "ZSTD(1)",
        ),
    ],
)
def test_a_column_stores_its_type(clickhouse, stream, column, value, want_type, want_codec):
    (stored,) = clickhouse.rows(
        "SELECT type, compression_codec FROM system.columns "
        f"WHERE database = 'endpoint' AND table = '{stream}' AND name = '{column}'"
    )
    assert stored == {"type": want_type, "compression_codec": f"CODEC({want_codec})"}
    assert _read(clickhouse, stream, {column: value}, [column]) == {column: value}


def _event(**event_data: Any) -> dict[str, Any]:
    return {"_json": {"winlog": {"event_data": event_data}}}


_SECURITY = {"winlog_channel": "Security"}
_LOGON = {**_SECURITY, "event_code": "4624"}
_TAMPER = {
    "winlog_channel": "Microsoft-Windows-Sysmon/Operational",
    "event_code": "25",
    "_json": {"message": "Image is replaced"},
}
_BINDING = {"type": "ParameterBinding", "related_command": "ps", "name": "Name", "value": "lsass"}
_INVOCATION = {"powershell": {"command": {"invocation_details": [_BINDING, {"value": "done"}]}}}
_CONTEXT = {
    "log_level": "information",
    "process_title": "ConsoleHost",
    "powershell_process_executable_version": "5.1",
    "process_entity_id": "h-1",
    "process_command_line": "powershell.exe -nop",
    "powershell_engine_version": "5.2",
    "powershell_runspace_id": "r-1",
    "powershell_pipeline_id": "7",
    "powershell_command_name": "Get-Process",
    "powershell_command_type": "Cmdlet",
    "file_path": "C:\\a.ps1",
    "powershell_command_path": "C:\\m.dll",
    "event_sequence": 15,
}
_CONTEXT_INFO = "".join(
    f"\n        {label} = {value}"
    for label, value in zip(
        (
            "Severity",
            "Host Name",
            "Host Version",
            "Host ID",
            "Host Application",
            "Engine Version",
            "Runspace ID",
            "Pipeline ID",
            "Command Name",
            "Command Type",
            "Script Name",
            "Command Path",
            "Sequence Number",
        ),
        _CONTEXT.values(),
        strict=True,
    )
)
_CLASSIC = {
    "winlog_channel": "Windows PowerShell",
    "_json": {
        "powershell": {
            "provider": {"name": "Registry", "new_state": "Started"},
            "engine": {"version": "5.2", "new_state": "Available", "previous_state": "None"},
            "process": {"executable_version": "5.1"},
            "runspace_id": "r-1",
            "pipeline_id": "7",
            "command": {"name": "ls", "type": "Alias", "path": "C:\\m", "value": "ls -r"},
        },
        "process": {"title": "ConsoleHost", "entity_id": "h-1", "command_line": "powershell.exe"},
        "event": {"sequence": 15},
        "file": {"path": "C:\\a.ps1"},
    },
}
_CLASSIC_DATA = (
    "\n\tProviderName=Registry\n\tNewProviderState=Started\n\tNewEngineState=Available"
    "\n\tPreviousEngineState=None\n\tSequenceNumber=15\n\tHostName=ConsoleHost"
    "\n\tHostVersion=5.1\n\tHostId=h-1\n\tHostApplication=powershell.exe\n\tEngineVersion=5.2"
    "\n\tRunspaceId=r-1\n\tPipelineId=7\n\tCommandName=ls\n\tCommandType=Alias"
    "\n\tScriptName=C:\\a.ps1\n\tCommandPath=C:\\m\n\tCommandLine=ls -r"
)


def _registry(kind: str, value: str) -> dict[str, Any]:
    return {"registry_data_type": kind, "registry_data_strings": [value]}


def _installer(provider: str) -> dict[str, Any]:
    return {"winlog_provider_name": provider, "_json": {"message": "Installed"}}


# The column without its winlog_event_data_ prefix, the record and what the column reads.
_VALUES: list[tuple[str, dict[str, Any], str | None]] = [
    ("AccessList", _event(AccessList=["1537", "4416"]), "%%1537 %%4416"),
    ("AccessList", _event(AccessList="%%1537"), "%%1537"),
    ("AccessMask", _event(AccessMask=["0x1", "0x2"]), "0x1 0x2"),
    ("AccessMask", _event(AccessMask="0x1410"), "0x1410"),
    ("PrivilegeList", _event(PrivilegeList=["SeTcb", "SeDebug"]), "SeTcb SeDebug"),
    ("PrivilegeList", _event(PrivilegeList="SeTcb"), "SeTcb"),
    ("Type", _event(Type="SetValue"), "SetValue"),
    ("Type", _TAMPER, "Image is replaced"),
    ("Type", {**_TAMPER, "event_code": "1"}, None),
    ("Service", _event(Service="LSA"), "LSA"),
    ("Service", {**_SECURITY, "event_code": "4673"}, "-"),
    ("Service", _LOGON, None),
    ("User", _event(User="CORP\\ann"), "CORP\\ann"),
    ("User", {"user_domain": "CORP", "user_name": "ann"}, "CORP\\ann"),
    ("User", {"user_name": "ann"}, "ann"),
    ("Details", _registry("SZ_DWORD", "10"), "DWORD (0x0000000a)"),
    ("Details", _registry("SZ_QWORD", "4294967298"), "QWORD (0x00000001-0x00000002)"),
    ("Details", _registry("REG_SZ", "C:\\a.exe"), "C:\\a.exe"),
    ("Keywords", {**_SECURITY, "event_outcome": "success"}, "0x8020000000000000"),
    ("Keywords", {**_SECURITY, "event_outcome": "failure"}, "0x8010000000000000"),
    ("Keywords", {"winlog_channel": "System", "event_outcome": "success"}, None),
    ("Message", _installer("MsiInstaller"), "Installed"),
    ("Message", _installer("Other"), None),
    ("Message", {"winlog_provider_name": "MsiInstaller", "_json": {}}, None),
    (
        "Payload",
        {"event_code": "4103", "_json": _INVOCATION},
        "ParameterBinding(ps): name=Name; value=lsass\ndone",
    ),
    ("Payload", {"event_code": "4104", "_json": _INVOCATION}, None),
    ("ContextInfo", {**_CONTEXT, "event_code": "4103"}, _CONTEXT_INFO),
    ("ContextInfo", {**_CONTEXT, "event_code": "4104"}, None),
    ("Data", _CLASSIC, _CLASSIC_DATA),
    ("Data", _event(param1="a", param2="b"), "a\nb"),
    ("Data", _event(param1="", param2="", param3="c"), "c"),
    ("Data", _event(param10="j", param2="b", ServiceName="spooler"), "b\nj"),
    ("Data", _event(param1="", ServiceName="spooler"), None),
    ("Level", {"log_level": "error"}, "2"),
    ("Level", {"log_level": "other"}, None),
    ("IpAddress", _event(IpAddress="192.0.2.9"), "192.0.2.9"),
    ("IpAddress", {"source_ip": "::ffff:192.0.2.7"}, "192.0.2.7"),
    ("IpAddress", {"source_ip": "2001:db8::7"}, "2001:db8::7"),
    ("IpAddress", _LOGON, "-"),
    ("WorkstationName", _event(WorkstationName="WS1"), "WS1"),
    ("WorkstationName", {"source_domain": "ws2"}, "ws2"),
    ("WorkstationName", _LOGON, "-"),
    ("source_is_ipv6", {"source_ip": "::ffff:192.0.2.7"}, "false"),
    ("source_is_ipv6", {"source_ip": "2001:db8::7"}, "true"),
]


def _column_name(short: str) -> str:
    return short if short == "source_is_ipv6" else f"winlog_event_data_{short}"


@pytest.mark.parametrize(("short", "row", "want"), _VALUES)
def test_a_computed_windows_column_reads(clickhouse, short, row, want):
    name = _column_name(short)
    assert _read(clickhouse, "windows", row, [name]) == {name: want}


# The ECS name of every field a compliance record lands with, by the type of its column.
_COMPLIANCE_FIELDS = {
    "LowCardinality(String)": "compliance.control",
    "String": "compliance.finding_uid",
    "Array(String)": "event.category",
    "Array(LowCardinality(String))": "compliance.standards",
    "Nullable(Int64)": """event.severity compliance.class_uid compliance.activity_id
        compliance.status_id""",
    "Nullable(UInt64)": """compliance.report.interval_secs compliance.report.checks
        compliance.report.passed compliance.report.warned compliance.report.failed
        compliance.report.unreadable compliance.report.not_in_use""",
    "Nullable(String)": """message host.name host.id compliance.status_detail
        compliance.target.id compliance.target.version compliance.target.path
        compliance.check.found compliance.check.wanted compliance.check.outside
        compliance.check.until compliance.report.scan_uid""",
    "LowCardinality(Nullable(String))": """host.os.name host.os.type event.kind event.outcome
        agent.type agent.version compliance.activity_name compliance.status_code
        compliance.product.name compliance.product.version compliance.profile.name
        compliance.profile.version compliance.profile.hash compliance.target.name
        compliance.target.kind compliance.target.role compliance.check.method
        compliance.check.live compliance.report.reason compliance.report.checker_hash""",
}


def test_every_compliance_field_has_a_column_of_its_type():
    header = {column.name for column in load_profile("timeseries")}
    registry = TypeRegistry.load()
    built = {
        column.name: registry.resolve(column).ch_type
        for column in _endpoint_columns("compliance")
        if column.name not in header
    }
    want = {
        path.replace(".", "_"): ch_type
        for ch_type, paths in _COMPLIANCE_FIELDS.items()
        for path in paths.split()
    }
    assert built == want


def test_a_compliance_number_a_record_lacks_is_null(clickhouse):
    names = ["compliance_status_id", "compliance_report_interval_secs", "compliance_report_failed"]
    stored = _read(clickhouse, "compliance", {"compliance_class_uid": 6002}, names)
    assert stored == dict.fromkeys(names)


def test_every_computed_column_has_a_value_case():
    computed = {(stream, name) for stream in _STREAMS for name in _computed(stream)}
    assert computed == {
        ("windows", _column_name(short)) for short, _, want in _VALUES if want is not None
    }
