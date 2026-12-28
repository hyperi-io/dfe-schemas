#  Project:      dfe-schemas
#  File:         tests/test_catalogue_matches.py
#  Purpose:      Each shipped Windows, Linux and macOS match takes its own records and no others
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""Records run through every match dfe-engine keeps as written, under the receiver's rule engine."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from scalo.rules import CompileOptions, RuleSet

import dfe_schemas
from dfe_schemas.loader import read_yaml

CATALOGUE = Path(dfe_schemas.schemas_root()) / "catalogue"
# dfe-engine makes the match for every other intake itself.
OWN_MATCH_INTAKES = {"edge_integration_linux", "edge_integration_macos", "windows_event"}
_OPS = {"includes": "contains", "not_equals": "equals"}

ANY, LINUX, AUDIT_MAC, LOG_MAC = "windows-forwarded", "linux-endpoint", "macos-audit", "macos-log"
CHANNELS = {
    "system-application": "Application",
    "system-security": "Security",
    "system-system": "System",
    "windows-applocker-exe-and-dll": "Microsoft-Windows-AppLocker/EXE and DLL",
    "windows-applocker-msi-and-script": "Microsoft-Windows-AppLocker/MSI and Script",
    "windows-applocker-packaged-app-deploy": "Microsoft-Windows-AppLocker/Packaged app-Deployment",
    "windows-applocker-packaged-app-execution": (
        "Microsoft-Windows-AppLocker/Packaged app-Execution"
    ),
    "windows-powershell": "Windows PowerShell",
    "windows-powershell-operational": "Microsoft-Windows-PowerShell/Operational",
    "windows-sysmon-operational": "Microsoft-Windows-Sysmon/Operational",
    "windows-windows-defender": "Microsoft-Windows-Windows Defender/Operational",
}

AUDIT = "type=SYSCALL msg=audit(1700000000.123:45): arch=c000003e syscall=59"
NODE = f"node=web01 {AUDIT}"
_NS = "http://schemas.microsoft.com/win/2004/08/events/event"
WIN = f"<Event xmlns='{_NS}'><System><Provider Name='Microsoft-Windows-Eventlog'/>"
WIN_QUOTED = WIN.replace("'", '"')
SYSMON = '<Event><System><Provider Name="Linux-Sysmon" Guid="{ff032593}"/>'
SYSMON_NS = SYSMON.replace("<Event>", f'<Event xmlns="{_NS}">')
OTHER_XML = "<Event><Name>door opened</Name>"
OTLP = {"LogAttributes": {"log.file.name": "a"}}
FB = {"EventRecordID": 1, "Channel": "Security", "ProviderName": "p"}
OTEL = {"record_id": 1, "channel": "Security", "event_id": {"id": 4624}}
NXLOG = {"EventID": 1, "SourceName": "s", "Channel": "Security"}
HTTPS = {"Image": "/bin/ls", "event": "exec", "seq": 1, "schema_version": 1}
UNIFIED = {"key": "syslog", "pid": 1, "uid": 0}


def _text(**record: Any) -> str:
    return json.dumps(record, separators=(",", ":"))


def _agent(text: str, kind: str = "file") -> dict[str, Any]:
    """hyperi-agent's record as JSON text over syslog."""
    return {"appname": "hyperi-agent", "message": _text(message=text, source={"type": kind})}


def _without(record: dict[str, Any], key: str) -> dict[str, Any]:
    return {name: value for name, value in record.items() if name != key}


def _windows() -> Iterator[tuple[dict[str, Any], set[str]]]:
    for source, channel in CHANNELS.items():
        yield {"winlog": {"channel": channel, "event_id": 1}}, {source, ANY}
        yield {"winlog": {"channel": f"{channel}x", "event_id": 1}}, {ANY}
    yield {"winlog": {"channel": "Linux-Sysmon/Operational", "event_id": 1}}, {LINUX}
    for xml in (WIN, WIN_QUOTED):
        yield {"System": xml}, {ANY}
        yield {"body": {"System": xml}}, {ANY}
        yield {"body": xml}, {ANY}
        yield {"body": xml, "attributes": {"hyperi_dataset": "windows.forwarded"}}, set()
        yield {"Body": xml, **OTLP}, {ANY}
        yield {"Body": xml, "LogAttributes": {"hyperi_dataset": "windows.forwarded"}}, set()
        yield {"Body": xml}, set()
        yield {"EventXML": xml}, {ANY}
    for xml in (SYSMON_NS, OTHER_XML):
        yield {"System": xml}, set()
        yield {"body": {"System": xml}}, set()
        yield {"EventXML": xml}, set()
    yield {"body": OTHER_XML}, set()
    yield {"Body": OTHER_XML, **OTLP}, set()
    for event in (FB, OTEL):
        for key in event:
            yield {"body": _without(event, key)}, set()
            yield {"Body": _text(**_without(event, key)), **OTLP}, set()
        yield {"body": event}, {ANY}
        yield {"Body": _text(**event), **OTLP}, {ANY}
        yield {"Body": _text(**event)}, set()
        yield {"Body": _text(note=_text(**event)), **OTLP}, set()
    yield FB, {ANY}
    yield _without(FB, "ProviderName"), set()
    yield {"Body": _text(System=WIN), **OTLP}, {ANY}
    yield {"Body": _text(System=OTHER_XML), **OTLP}, set()
    yield {**NXLOG, "SourceModuleType": "im_msvistalog"}, {ANY}
    yield {**NXLOG, "SourceModuleType": "im_file"}, set()


def _linux() -> Iterator[tuple[dict[str, Any], set[str]]]:
    for text in (AUDIT, NODE, SYSMON, SYSMON_NS):
        yield {"message": text}, {LINUX}
        yield {"log": text}, {LINUX}
        yield {"body": text}, {LINUX}
        yield {"Body": text, **OTLP}, {LINUX}
        yield {"Body": text}, set()
        yield {"event": {"message": text}, "source": {"type": "file"}}, {LINUX}
        yield {"event": {"message": text}, "source": {"type": "journald"}}, set()
        yield _agent(text), {LINUX}
        yield _agent(text, "journald"), set()
        yield {**_agent(text), "appname": "app"}, set()
        for system, want in (("linux", {LINUX}), ("windows", set()), ("macos", set())):
            yield {"body": text, "attributes": {"hyperi_dataset": f"{system}.log"}}, want
            yield {"Body": text, "LogAttributes": {"hyperi_dataset": f"{system}.log"}}, want
        # Text another host's record quotes.
        yield {"message": text, "winlog": {"channel": "Acme", "event_id": 1}}, {ANY}
        yield {"message": text, "appname": "hyperi-audit", "facility": "local5"}, {LOG_MAC}
        yield {**UNIFIED, "message": text}, {LOG_MAC}
    yield {"message": f"auditd {AUDIT}"}, {LINUX}
    yield {"message": f"auditd {NODE}"}, {LINUX}
    for text in ("type=SYSCALL arch=c000003e", f"saw {AUDIT}", OTHER_XML):
        yield {"message": text}, set()
        yield {"log": text}, set()
        yield {"body": text}, set()
    headed = f"Dec 28 10:00:00 web01 sysmon: {SYSMON}"
    for path, want in (("/var/log/sysmon.log", {LINUX}), ("/var/log/app.log", set())):
        yield {"log": {"file": {"path": path}}, "message": headed}, want
        yield {"event": {"path": path, "message": headed}}, want
    yield {"event": {"_TRANSPORT": "audit"}}, {LINUX}
    yield {"event": {"_TRANSPORT": "syslog", "MESSAGE": SYSMON}}, {LINUX}
    yield {"event": {"_TRANSPORT": "syslog", "MESSAGE": OTHER_XML}}, set()
    yield {"auditd": {"log": {"record_type": "PATH"}}}, {LINUX}
    yield {"auditd": {"message_type": "syscall"}}, {LINUX}


def _macos() -> Iterator[tuple[dict[str, Any], set[str]]]:
    for facility, want in (("local6", {AUDIT_MAC}), ("local5", {LOG_MAC}), ("local4", set())):
        yield {"appname": "hyperi-audit", "facility": facility}, want
        yield {"appname": "app", "facility": facility}, set()
    yield HTTPS, {AUDIT_MAC}
    yield {**HTTPS, "Image": "C:\\a.exe"}, set()
    yield _without(HTTPS, "schema_version"), set()
    for key in ("hyperi_audit_gap", "hyperi_audit_restart", "hyperi_audit_status"):
        yield {"key": key}, {AUDIT_MAC}
    yield UNIFIED, {LOG_MAC}
    yield _without(UNIFIED, "uid"), set()
    yield {"key": "hyperi_syslog_loss"}, {LOG_MAC}


RECORDS = [*_windows(), *_linux(), *_macos()]


def _when(match: dict[str, Any]) -> dict[str, Any]:
    """The receiver's test for a match, an ``any`` as "not every part fails"."""
    negate = match.get("negate", False)
    if "any" in match:
        parts = [_when(part) for part in match["any"]]
        failing = [{**part, "negate": not part["negate"]} for part in parts]
        return {"all": failing, "negate": not negate}
    if "all" in match:
        return {"all": [_when(part) for part in match["all"]], "negate": negate}
    operator = match["operator"]
    test = {"field": match["field"], "op": _OPS.get(operator, operator)}
    if operator != "exists":
        test["value"] = match["value"]
    return {**test, "negate": negate != (operator == "not_equals")}


@pytest.fixture(scope="module")
def branches() -> list[tuple[str, RuleSet]]:
    """Each source with a branch of its match, or the whole match where it has one."""
    found = []
    for path in sorted(CATALOGUE.rglob("*.yaml")):
        doc = read_yaml(path)
        if OWN_MATCH_INTAKES & {*doc["catalogue"]["intakes"]}:
            for branch in doc["match"].get("any", [doc["match"]]):
                row = {"id": "row", "match": _when(branch), "set": {"taken": {"value": "yes"}}}
                config = {"targets": ["taken"], "rules": [row]}
                found.append((doc["source"], RuleSet.compile(config, CompileOptions())))
    return found


def _takes(rules: RuleSet, record: dict[str, Any]) -> bool:
    return rules.evaluate(record).get("taken") is not None


def test_a_record_goes_to_its_own_sources_and_no_others(branches):
    wrong = []
    for record, want in RECORDS:
        got = {source for source, rules in branches if _takes(rules, record)}
        if got != want:
            wrong.append((record, sorted(got), sorted(want)))
    assert wrong == []


def test_every_branch_of_every_match_takes_a_record(branches):
    idle = [
        (source, index)
        for index, (source, rules) in enumerate(branches)
        if not any(_takes(rules, record) for record, _ in RECORDS)
    ]
    assert idle == []
