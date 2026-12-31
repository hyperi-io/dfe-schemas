#  Project:      dfe-schemas
#  File:         tests/test_catalogue.py
#  Purpose:      Every catalogue file is a source write body with a consistent catalogue block, in one vendor folder
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""The catalogue format, checked without dfe-engine (validate_schemas.py builds each body)."""

import copy
from collections import defaultdict
from pathlib import Path

import pytest

import dfe_schemas
from dfe_schemas.loader import SchemaError, read_yaml, resolve

ROOT = dfe_schemas.schemas_root()
CATALOGUE = ROOT / "catalogue"

# The quick-add tags the console offers, by folder name, plus uncategorised for the sources with none.
TAGS = read_yaml(path=ROOT / "registries" / "catalogue-tags.yaml")

# The folders a file sits in, one per tag.
VENDORS = tuple(TAGS)

# Every variant dfe-transform-elastic registers and the intakes it accepts, synced from that repo by its CI.
ELASTIC_VARIANTS = read_yaml(path=ROOT / "registries" / "elastic-variants.yaml")

TOP_LEVEL_KEYS = (
    "source",
    "display_name",
    "description",
    "match",
    "fetcher",
    "schema",
    "transform",
    "catalogue",
)

CATALOGUE_KEYS = (
    "package",
    "data_stream",
    "datasets",
    "intakes",
    "framing",
    "beats",
    "variants",
    "detect",
)

DETECT_KEYS = ("order", "markers")

# One marker is a literal list (any or all of it on the line) or a CEF vendor and product.
MARKER_KINDS = ("any", "all", "cef")

MARKER_KEYS = ("priority", "verify", "note", *MARKER_KINDS)

# dfe-transform-elastic holds a line's all-of matches in one byte of bits.
MAX_ALL_LITERALS = 8

# hyperi-agent's records name their dataset in `_tags`.
AGENT_INTAKE = "hyperi_agent"

# These senders name no dataset, so the body's match is on the fields they do send.
EDGE_INTAKES = ("edge_integration_linux", "edge_integration_macos")

# A Windows event from dfe-receiver's own listener, Fluent Bit, NXLog or an OpenTelemetry Collector.
WINDOWS_INTAKE = "windows_event"

INTAKES = ("beats", "receiver", "fetcher", AGENT_INTAKE, *EDGE_INTAKES, WINDOWS_INTAKE)

# A variant also takes compliance records, which come in through a source's own intakes.
VARIANT_INTAKES = (*INTAKES, "compliance")

FRAMINGS = ("line", "body")

# A source arrives by the first of these it lists, and its body carries that origin.
DEFAULT_ORIGIN_ORDER = ("fetcher", "receiver", "beats", AGENT_INTAKE)

# The record fields a match tests: Beats and hyperi-agent stamp the dataset, a pushed sender stamps the source name.
AGENT_DATASET_FIELD = "_tags.hyperi.dataset"
BEATS_DATASET_FIELD = "data_stream.dataset"
SOURCE_LABEL_FIELD = "_source"

SCHEMA_LAYERS = ("meta_schema", "derived_schema", "additional_fields")

WELL_FORMED_SCHEMA = {
    "meta_schema": "meta/elastic/ecs",
    "derived_schema": "derived/acme/log",
    "additional_fields": "additional/acme/log",
}

WELL_FORMED = {
    "source": "acme-log",
    "display_name": "acme.log",
    "description": "The log data stream of the Elastic acme integration.",
    "match": {"field": BEATS_DATASET_FIELD, "operator": "equals", "value": "acme.log"},
    "schema": WELL_FORMED_SCHEMA,
    "transform": {"engine": "elastic", "variant": "filebeat.acme_log.default"},
    "catalogue": {
        "package": "acme",
        "data_stream": "log",
        "intakes": ["beats"],
        "variants": ["filebeat.acme_log.default", "filebeat.acme_log.json"],
    },
}

_FETCHER = {"source_type": "acme", "topic": "own"}

_FETCHER_ORIGIN = {"match": None, "fetcher": _FETCHER}

# A pushed source with no transform, whose receiver match is on the shipper's field.
_SHIPPER_ONLY = {
    "catalogue.intakes": ["receiver"],
    "catalogue.variants": None,
    "transform": None,
    "match.field": SOURCE_LABEL_FIELD,
    "match.value": "acme-log",
}

_EDGE_MATCH = {
    "all": [
        {"field": "appname", "operator": "equals", "value": "acme-audit"},
        {"field": "facility", "operator": "equals", "value": "local6"},
    ]
}

_WINDOWS_MATCH = {"field": "winlog.channel", "operator": "equals", "value": "Acme/Operational"}

_CEF = {"priority": 60, "cef": {"vendor": "Acme", "product": "Widget"}}

_LINE = {"priority": 50, "any": ["acme: "]}


def _detect(*markers: dict, order: int | None = 10) -> dict:
    """Changes giving the well-formed body the receiver intake and a detect block of *markers*."""
    block: dict = {"markers": list(markers)}
    if order is not None:
        block["order"] = order
    return {
        "catalogue.intakes": ["beats", "receiver"],
        "match.field": SOURCE_LABEL_FIELD,
        "match.value": "acme-log",
        "catalogue.detect": block,
    }


WELL_FORMED_CASES = [
    pytest.param({}, id="beats"),
    pytest.param(
        {
            "catalogue.intakes": ["beats", "receiver"],
            "match.field": SOURCE_LABEL_FIELD,
            "match.value": "acme-log",
        },
        id="receiver",
    ),
    pytest.param({**_FETCHER_ORIGIN, "catalogue.intakes": ["beats", "fetcher"]}, id="fetcher"),
    pytest.param({"catalogue.intakes": ["beats", "hyperi_agent"]}, id="beats-and-an-agent"),
    pytest.param(
        {"catalogue.intakes": ["hyperi_agent"], "match.field": AGENT_DATASET_FIELD},
        id="hyperi-agent-alone",
    ),
    pytest.param(
        {"catalogue.intakes": ["edge_integration_macos", "hyperi_agent"], "match": _EDGE_MATCH},
        id="edge-integration-on-the-fields-it-sends",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "windows_event"], "match": _WINDOWS_MATCH},
        id="windows-event-beside-beats",
    ),
    pytest.param(
        {
            "catalogue.intakes": ["hyperi_agent"],
            "catalogue.datasets": ["acme.audit", "acme.log"],
            "match.field": AGENT_DATASET_FIELD,
            "match.value": "acme.audit",
        },
        id="one-source-for-two-datasets",
    ),
    pytest.param(
        {**_SHIPPER_ONLY, "match.field": "@acme.event.kind", "match.value": "acme_log"},
        id="receiver-only-on-a-shipper-field",
    ),
    pytest.param(_SHIPPER_ONLY, id="receiver-only-on-the-source-label"),
    pytest.param(
        {"catalogue.beats": {"module": "acme", "fileset": "log"}, "catalogue.framing": "line"},
        id="with-beats-and-framing",
    ),
    pytest.param(
        _detect(
            {"priority": 50, "any": ["acme: "], "note": "the syslog tag"},
            {"priority": 40, "all": ["acme_id=", " acme_type="]},
            {"priority": 30, "any": ["%ACME"], "verify": "acme_mnemonic"},
            _CEF,
        ),
        id="with-detect",
    ),
    pytest.param(_detect(_CEF, order=None), id="cef-only-detect-needs-no-order"),
]

MALFORMED_CASES = [
    pytest.param(
        {"source": "acme-other"}, "is not the file name", id="source-is-not-the-file-name"
    ),
    pytest.param({"catalogue.intakes": []}, "non-empty subset", id="no-intakes"),
    pytest.param(
        {"catalogue.intakes": ["beats", "email"]}, "non-empty subset", id="unknown-intake"
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "receiver"]},
        "default origin is 'receiver'",
        id="receiver-listed-but-beats-origin",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "fetcher"]},
        "exactly when fetcher is an intake",
        id="fetcher-listed-but-no-fetcher-body",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "fetcher"], "fetcher": _FETCHER},
        "default origin is 'fetcher'",
        id="fetcher-origin-also-carries-a-match",
    ),
    pytest.param(
        _FETCHER_ORIGIN, "exactly when fetcher is an intake", id="fetcher-body-but-not-listed"
    ),
    pytest.param(
        {**_FETCHER_ORIGIN, "catalogue.intakes": ["beats", "fetcher"], "schema": None},
        "only when the body has schema",
        id="fetcher-without-a-schema",
    ),
    pytest.param(
        {"match.value": "acme.other"},
        "default origin is 'beats'",
        id="beats-match-on-another-dataset",
    ),
    pytest.param(
        {"catalogue.intakes": ["hyperi_agent"]},
        "default origin is 'hyperi_agent'",
        id="agent-match-on-the-beats-field",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "windows_event"], "match": None},
        "carries a match",
        id="windows-event-without-a-match",
    ),
    pytest.param(
        {
            "catalogue.intakes": ["beats", "windows_event"],
            "match": _WINDOWS_MATCH,
            "fetcher": _FETCHER,
        },
        "exactly when fetcher is an intake",
        id="windows-event-with-a-stray-fetcher",
    ),
    pytest.param(
        {"catalogue.intakes": ["receiver", "windows_event"], "match": _WINDOWS_MATCH},
        "no intake beside it but beats or hyperi_agent",
        id="windows-event-beside-receiver",
    ),
    pytest.param(
        {"catalogue.intakes": ["edge_integration_macos"], "match": None},
        "carries a match",
        id="edge-integration-without-a-match",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "edge_integration_macos"], "match": _EDGE_MATCH},
        "no intake beside it but hyperi_agent",
        id="edge-integration-beside-beats",
    ),
    pytest.param(
        {"catalogue.intakes": ["beats", "receiver"], "match.field": SOURCE_LABEL_FIELD},
        "default origin is 'receiver'",
        id="receiver-match-on-the-dataset-not-the-source",
    ),
    pytest.param(
        {
            "catalogue.intakes": ["beats", "receiver"],
            "match.field": "@acme.event.kind",
            "match.value": "acme_log",
        },
        "default origin is 'receiver'",
        id="shipper-field-on-an-entry-with-another-intake",
    ),
    pytest.param(
        {**_SHIPPER_ONLY, "match.operator": "includes"},
        "must be one equals test",
        id="receiver-only-match-is-not-equals",
    ),
    pytest.param(
        {**_SHIPPER_ONLY, "match.value": "acme-other"},
        "must name the source",
        id="receiver-only-label-match-names-another-source",
    ),
    pytest.param({"catalogue.variants": []}, "variants", id="no-variants"),
    pytest.param(
        {"transform.variant": "filebeat.acme_log.json"}, "variants", id="variant-is-not-the-first"
    ),
    pytest.param(
        {"schema.additional_fields": "additional/acme/none"},
        "does not resolve",
        id="schema-layer-file-missing",
    ),
    pytest.param(
        {"shcema": WELL_FORMED_SCHEMA}, "unknown top-level keys", id="misspelt-top-level-key"
    ),
    pytest.param(
        {"catalogue.fetcher_source_type": "acme"},
        "unknown catalogue keys",
        id="unknown-catalogue-key",
    ),
    pytest.param(
        {"catalogue.dataset": "acme.log", "catalogue.datasets": ["acme.log"]},
        "unknown catalogue keys ['dataset']",
        id="a-dataset-beside-datasets",
    ),
    pytest.param({"catalogue.datasets": []}, "catalogue.datasets", id="no-datasets"),
    pytest.param(
        {"catalogue.datasets": "acme.log"}, "catalogue.datasets", id="datasets-as-a-string"
    ),
    pytest.param({"catalogue.datasets": [""]}, "catalogue.datasets", id="an-empty-dataset"),
    pytest.param({"catalogue.package": ""}, "catalogue.package", id="empty-package"),
    pytest.param(
        {"catalogue.data_stream": 7}, "catalogue.data_stream", id="data-stream-not-a-string"
    ),
    pytest.param({"catalogue.beats": ["acme"]}, "catalogue.beats", id="beats-not-a-mapping"),
    pytest.param(
        {"catalogue.beats": {"module": "acme", "fileset": 1}},
        "catalogue.beats",
        id="beats-value-not-a-string",
    ),
    pytest.param({"catalogue.framing": "frame"}, "catalogue.framing", id="unknown-framing"),
    pytest.param(
        {"catalogue.variants": ["filebeat.acme_log.default", 3]},
        "catalogue.variants",
        id="variant-not-a-string",
    ),
    pytest.param(
        {"catalogue.detect": {"order": 10, "markers": [_LINE]}},
        "only with the receiver intake",
        id="detect-without-receiver",
    ),
    pytest.param(
        {**_detect(_LINE), "transform.engine": "vector"},
        "only on an elastic entry",
        id="detect-on-another-engine",
    ),
    pytest.param(_detect(), "non-empty list", id="detect-no-markers"),
    pytest.param(_detect(_LINE, order=None), "needs an order", id="line-marker-without-order"),
    pytest.param(_detect(_LINE, order=0), "positive integer", id="order-not-positive"),
    pytest.param(
        {**_detect(_LINE), "catalogue.detect.rank": 1},
        "unknown detect keys",
        id="unknown-detect-key",
    ),
    pytest.param(
        _detect({"priority": 50, "any": ["a"], "all": ["b"]}),
        "exactly one of",
        id="marker-two-kinds",
    ),
    pytest.param(_detect({"priority": 50}), "exactly one of", id="marker-no-kind"),
    pytest.param(
        _detect({"priority": 256, "any": ["a"]}), "priority 256", id="priority-over-a-byte"
    ),
    pytest.param(_detect({"priority": 50, "any": [""]}), "non-empty strings", id="empty-literal"),
    pytest.param(
        _detect({"priority": 50, "all": [f"k{i}=" for i in range(9)]}),
        "at most 8",
        id="too-many-all-literals",
    ),
    pytest.param(
        _detect({"priority": 50, "all": ["a", "b"], "verify": "check"}),
        "verify only on an any marker",
        id="verify-on-all",
    ),
    pytest.param(
        _detect({"priority": 50, "any": ["a"], "verify": "Not-An-Ident"}),
        "verify",
        id="verify-not-an-identifier",
    ),
    pytest.param(
        _detect({"priority": 60, "cef": {"vendor": "Acme"}}),
        "vendor and product",
        id="cef-without-product",
    ),
    pytest.param(
        _detect({"priority": 50, "any": ["a"], "colour": "red"}),
        "unknown marker keys",
        id="unknown-marker-key",
    ),
]

WELL_FORMED_VARIANTS = {
    "filebeat.acme_log.default": ["beats"],
    "filebeat.acme_log.json": ["beats", "receiver"],
}

RUNNABLE_CASES = [
    pytest.param({}, id="registered"),
    pytest.param(
        {"catalogue.variants": ["vector.acme_log"], "transform.engine": "vector"},
        id="another-engine",
    ),
]

UNRUNNABLE_CASES = [
    pytest.param(
        {"catalogue.intakes": ["beats", "receiver"]},
        "'filebeat.acme_log.default' does not accept intakes ['receiver']",
        id="intake-the-variant-refuses",
    ),
    pytest.param(
        {"catalogue.variants": ["filebeat.acme_log.default", "filebeat.acme_log.nosuch"]},
        "'filebeat.acme_log.nosuch' is not registered",
        id="unregistered-variant",
    ),
]

MISPLACED_CASES = [
    pytest.param(["acme-log.yaml"], "sits in no vendor folder", id="top-level-file"),
    pytest.param(["aws/acme/acme-log.yaml"], "more than one folder deep", id="two-folders-deep"),
    pytest.param(["acme/acme-log.yaml"], "is not a vendor folder", id="unknown-folder"),
    pytest.param(
        ["aws/acme-log.yaml", "gcp/acme-log.yaml"],
        "is in more than one folder",
        id="source-in-two-folders",
    ),
]

MALFORMED_TAG_CASES = [
    pytest.param({"aws": "Amazon Web Services"}, "must be a mapping", id="entry-not-a-mapping"),
    pytest.param({"aws": {"description": "Logs."}}, "name None", id="no-name"),
    pytest.param(
        {"aws": {"description": "", "name": "Amazon Web Services"}},
        "description ''",
        id="empty-description",
    ),
    pytest.param({"aws": {"description": "Logs.", "name": 7}}, "name 7", id="name-not-a-string"),
]


def _marker_violations(*, marker: object) -> list[str]:
    """Every way one detect marker breaks the marker format."""
    if not (isinstance(marker, dict)):
        return [f"detect marker {marker!r} must be a mapping"]
    found = []
    unknown = sorted(set(marker) - set(MARKER_KEYS))
    if unknown:
        found.append(f"unknown marker keys {unknown!r}, allowed {MARKER_KEYS!r}")
    priority = marker.get("priority")
    if isinstance(priority, bool) or not (isinstance(priority, int)) or not (0 <= priority <= 255):
        found.append(f"detect marker priority {priority!r} must be an integer from 0 to 255")
    kinds = [kind for kind in MARKER_KINDS if kind in marker]
    if len(kinds) != 1:
        found.append(f"detect marker {marker!r} must carry exactly one of {MARKER_KINDS!r}")
        return found
    kind = kinds[0]
    value = marker[kind]
    if kind == "cef":
        if not (isinstance(value, dict)) or sorted(value) != ["product", "vendor"]:
            found.append(f"detect cef {value!r} must carry exactly vendor and product")
        elif not (all(isinstance(text, str) and text for text in value.values())):
            found.append(f"detect cef {value!r}: vendor and product must be non-empty strings")
    elif (
        not (isinstance(value, list))
        or not (value)
        or not (all(isinstance(text, str) and text for text in value))
    ):
        found.append(f"detect {kind} {value!r} must be a non-empty list of non-empty strings")
    elif kind == "all" and len(value) > MAX_ALL_LITERALS:
        found.append(f"detect all holds {len(value)} literals, at most {MAX_ALL_LITERALS}")
    verify = marker.get("verify")
    if verify is not None:
        if kind != "any":
            found.append("detect marker carries verify only on an any marker")
        if not (isinstance(verify, str)) or not (verify.isidentifier()) or not (verify.islower()):
            found.append(f"detect verify {verify!r} must name a lower-case check function")
    note = marker.get("note")
    if note is not None and (not (isinstance(note, str)) or not (note)):
        found.append(f"detect note {note!r} must be a non-empty string")
    return found


def _detect_violations(*, block: dict, doc: dict) -> list[str]:
    """Every way the entry's detect block breaks the detect format, empty when it has none."""
    detect = block.get("detect")
    if detect is None:
        return []
    if not (isinstance(detect, dict)):
        return [f"catalogue.detect {detect!r} must be a mapping"]
    found = []
    if (doc.get("transform") or {}).get("engine") != "elastic":
        found.append("catalogue.detect is allowed only on an elastic entry")
    if "receiver" not in (block.get("intakes") or []):
        found.append("catalogue.detect is allowed only with the receiver intake")
    unknown = sorted(set(detect) - set(DETECT_KEYS))
    if unknown:
        found.append(f"unknown detect keys {unknown!r}, allowed {DETECT_KEYS!r}")
    markers = detect.get("markers")
    if not (isinstance(markers, list)) or not (markers):
        found.append(f"catalogue.detect.markers {markers!r} must be a non-empty list")
        markers = []
    for marker in markers:
        found.extend(_marker_violations(marker=marker))
    order = detect.get("order")
    has_line = any(isinstance(marker, dict) and "cef" not in marker for marker in markers)
    if order is None:
        if has_line:
            found.append("catalogue.detect needs an order when it holds an any or all marker")
    elif isinstance(order, bool) or not (isinstance(order, int)) or order < 1:
        found.append(f"catalogue.detect.order {order!r} must be a positive integer")
    return found


def _elastic_violations(*, block: dict, doc: dict, registry: dict) -> list[str]:
    """Every variant of an elastic entry that *registry* does not list, or that refuses one of the entry's intakes."""
    engine = (doc.get("transform") or {}).get("engine")
    variants = block.get("variants")
    if (engine != "elastic") or not (isinstance(variants, list)):
        return []
    found = []
    intakes = block.get("intakes") or []
    for variant in variants:
        accepted = registry.get(variant)
        if accepted is None:
            found.append(f"variant {variant!r} is not registered in dfe-transform-elastic")
            continue
        refused = [intake for intake in intakes if intake not in accepted]
        if refused:
            found.append(
                f"variant {variant!r} does not accept intakes {refused!r}, only {accepted!r}"
            )
    return found


def _layout_violations(*, paths: list[Path]) -> list[str]:
    """Every file, given relative to the catalogue root, outside exactly one vendor folder, plus every source name in two."""
    found = []
    folders = defaultdict(list)
    for path in paths:
        if len(path.parts) == 1:
            found.append(f"{str(path)!r} sits in no vendor folder")
            continue
        if len(path.parts) > 2:
            found.append(f"{str(path)!r} is more than one folder deep")
            continue
        if path.parts[0] not in VENDORS:
            found.append(f"{path.parts[0]!r} is not a vendor folder, allowed {VENDORS!r}")
        folders[path.stem].append(path.parts[0])
    for stem, used in sorted(folders.items()):
        if len(used) > 1:
            found.append(f"source {stem!r} is in more than one folder: {', '.join(sorted(used))}")
    return found


def _mutated(*, changes: dict[str, object], doc: dict) -> dict:
    """A deep copy of *doc* with each dotted key set to its value, or removed where the value is None."""
    result = copy.deepcopy(doc)
    for dotted, value in changes.items():
        *parents, leaf = dotted.split(".")
        target = result
        for key in parents:
            target = target[key]
        if value is None:
            target.pop(leaf, None)
        else:
            target[leaf] = value
    return result


def _shipper_match_violations(*, doc: dict) -> list[str]:
    """Why a receiver-only body's match is not one equals test on a field the shipper sends.

    dfe-engine keeps this match as written, where it replaces the match of an entry with
    another intake. The ``_source`` label is the one field no shipper sends, so the value
    there is still the source's name.
    """
    match = doc.get("match")
    if not isinstance(match, dict) or doc.get("fetcher"):
        return ["a receiver-only body carries a match and no fetcher"]
    found = []
    if set(match) != {"field", "operator", "value"} or match.get("operator") != "equals":
        found.append(f"a receiver-only match {match!r} must be one equals test of field and value")
    elif not (match["field"] and match["value"]):
        found.append(f"a receiver-only match {match!r} must name a field and a value")
    elif match["field"] == SOURCE_LABEL_FIELD and match["value"] != doc.get("source"):
        found.append(f"a receiver-only match on {SOURCE_LABEL_FIELD} must name the source")
    return found


def _own_match_violations(*, doc: dict, intakes: list[str]) -> list[str]:
    """Why a body whose match dfe-engine keeps as written has a stray intake or no match.

    dfe-engine replaces that match for any other intake, so few can sit beside it.
    """
    found = []
    if {*EDGE_INTAKES} & {*intakes} and not {*intakes} <= {AGENT_INTAKE, *EDGE_INTAKES}:
        found.append("an edge integration takes no intake beside it but hyperi_agent")
    windows = {"beats", AGENT_INTAKE, WINDOWS_INTAKE}
    if WINDOWS_INTAKE in intakes and not {*intakes} <= windows:
        found.append(f"{WINDOWS_INTAKE} takes no intake beside it but beats or hyperi_agent")
    if not doc.get("match"):
        found.append("a body with no dataset intake carries a match on the fields sent")
    return found


def _origin_violations(*, block: dict, doc: dict, intakes: list[str]) -> list[str]:
    """Why the body's origin is not the one its preferred listed intake derives."""
    found = []
    if ("fetcher" in intakes) != ("fetcher" in doc):
        found.append("the body carries fetcher exactly when fetcher is an intake")
    # dfe-engine refuses a fetcher source on its own topic with no schema.
    if ("fetcher" in intakes) and (not (doc.get("schema"))):
        found.append("fetcher is an intake only when the body has schema")
    if {*EDGE_INTAKES, WINDOWS_INTAKE} & {*intakes}:
        return found + _own_match_violations(doc=doc, intakes=intakes)
    default = next(intake for intake in DEFAULT_ORIGIN_ORDER if intake in intakes)
    if default == "fetcher":
        if ("match" in doc) or (not (doc.get("fetcher"))):
            found.append(f"default origin is {default!r}, so the body carries fetcher and no match")
        return found
    if default == "receiver" and intakes == ["receiver"]:
        return found + _shipper_match_violations(doc=doc)
    if default in ("beats", AGENT_INTAKE):
        field = BEATS_DATASET_FIELD if default == "beats" else AGENT_DATASET_FIELD
        # The body's match is one test, on the first dataset where the block lists some.
        value = (block.get("datasets") or [f"{block.get('package')}.{block.get('data_stream')}"])[0]
    else:
        field = SOURCE_LABEL_FIELD
        value = doc.get("source")
    expected = {"field": field, "operator": "equals", "value": value}
    if ("fetcher" in doc) or (doc.get("match") != expected):
        found.append(f"default origin is {default!r}, so the body carries match {expected!r}")
    return found


def _schema_violations(*, doc: dict, root: Path) -> list[str]:
    """Every schema layer the body references that names no file under *root*."""
    found = []
    schema = doc.get("schema") or {}
    for layer in SCHEMA_LAYERS:
        reference = schema.get(layer)
        if reference is None:
            continue
        try:
            resolve(ref=reference, root=root)
        except SchemaError as exc:
            found.append(f"schema.{layer}: {exc}")
    return found


def _shape_violations(*, block: dict, doc: dict) -> list[str]:
    """Every key outside the format, and every catalogue value of the wrong type."""
    found = []
    unknown = sorted(set(doc) - set(TOP_LEVEL_KEYS))
    if unknown:
        found.append(f"unknown top-level keys {unknown!r}, allowed {TOP_LEVEL_KEYS!r}")
    unknown = sorted(set(block) - set(CATALOGUE_KEYS))
    if unknown:
        found.append(f"unknown catalogue keys {unknown!r}, allowed {CATALOGUE_KEYS!r}")
    for key in ("package", "data_stream"):
        value = block.get(key)
        if not (isinstance(value, str)) or not (value):
            found.append(f"catalogue.{key} {value!r} must be a non-empty string")
    datasets = block.get("datasets", ["unset"])
    if (
        not isinstance(datasets, list)
        or not datasets
        or not all(isinstance(dataset, str) and dataset for dataset in datasets)
    ):
        found.append(f"catalogue.datasets {datasets!r} must be a non-empty list of strings")
    beats = block.get("beats", {})
    beats_is_text = isinstance(beats, dict) and all(
        isinstance(name, str) and isinstance(text, str) for name, text in beats.items()
    )
    if not (beats_is_text):
        found.append(f"catalogue.beats {beats!r} must map strings to strings")
    framing = block.get("framing", FRAMINGS[0])
    if framing not in FRAMINGS:
        found.append(f"catalogue.framing {framing!r} must be one of {FRAMINGS!r}")
    # A body with no transform runs no compiled variant, so it lists none.
    runs_a_transform = "transform" in doc
    variants = block.get("variants", None if runs_a_transform else [])
    variants_are_text = isinstance(variants, list) and all(
        isinstance(variant, str) for variant in variants
    )
    if not (variants_are_text) or (runs_a_transform and not (variants)):
        found.append(f"catalogue.variants {variants!r} must be a non-empty list of strings")
    return found


def _tag_violations(*, tags: dict) -> list[str]:
    """Every catalogue tag entry without a non-empty string name and description."""
    found = []
    for tag, entry in tags.items():
        if not (isinstance(entry, dict)):
            found.append(f"tag {tag!r} {entry!r} must be a mapping")
            continue
        for key in ("description", "name"):
            value = entry.get(key)
            if not (isinstance(value, str)) or not (value):
                found.append(f"tag {tag!r}: {key} {value!r} must be a non-empty string")
    return found


def _variant_violations(*, block: dict, doc: dict) -> list[str]:
    """Why the body's transform variant is not the first of the entry's variants."""
    variants = block.get("variants") or []
    if "transform" not in doc and not variants:
        return []
    variant = (doc.get("transform") or {}).get("variant")
    if (variants) and (variant == variants[0]):
        return []
    return [f"transform.variant {variant!r} must be the first of variants {variants!r}"]


def _violations(*, doc: dict, root: Path, stem: str) -> list[str]:
    """Every way one catalogue file breaks the catalogue format, empty when it follows it."""
    found = []
    if doc.get("source") != stem:
        found.append(f"source {doc.get('source')!r} is not the file name {stem!r}")
    block = doc.get("catalogue")
    if not (isinstance(block, dict)):
        found.append(f"catalogue {block!r} must be a mapping")
        block = {}
    found.extend(_shape_violations(block=block, doc=doc))
    intakes = block.get("intakes")
    if isinstance(intakes, list) and (intakes) and (set(intakes) <= set(INTAKES)):
        found.extend(_origin_violations(block=block, doc=doc, intakes=intakes))
    else:
        found.append(f"intakes {intakes!r} must be a non-empty subset of {INTAKES!r}")
    found.extend(_schema_violations(doc=doc, root=root))
    found.extend(_variant_violations(block=block, doc=doc))
    found.extend(_detect_violations(block=block, doc=doc))
    return found


@pytest.fixture(scope="module")
def catalogue(catalogue_files) -> dict[Path, dict]:
    """Every shipped catalogue file, parsed, by its path relative to the catalogue root."""
    return {path: read_yaml(path=CATALOGUE / path) for path in catalogue_files}


@pytest.fixture(scope="module")
def catalogue_files() -> list[Path]:
    """Every shipped catalogue file, relative to the catalogue root."""
    return sorted(path.relative_to(CATALOGUE) for path in CATALOGUE.rglob("*.yaml"))


@pytest.fixture
def schema_tree(tmp_path: Path) -> Path:
    """A schemas root holding a file for each layer the well-formed body names."""
    for reference in WELL_FORMED_SCHEMA.values():
        path = tmp_path / f"{reference}.yaml"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text("current: '1.0.0'\n", encoding="utf-8")
    return tmp_path


def test_the_catalogue_ships_files(catalogue):
    assert catalogue, f"no catalogue file under {str(CATALOGUE)!r}"


def test_every_file_follows_the_catalogue_format(catalogue):
    found = []
    for path, doc in catalogue.items():
        violations = _violations(doc=doc, root=ROOT, stem=path.stem)
        found.extend(f"catalogue/{path}: {violation}" for violation in violations)
    assert not (found), "\n".join(found)


def test_no_two_entries_share_a_detect_order(catalogue):
    owners = defaultdict(list)
    for path, doc in catalogue.items():
        detect = (doc.get("catalogue") or {}).get("detect") or {}
        if "order" in detect:
            owners[detect["order"]].append(str(path))
    shared = {order: paths for order, paths in sorted(owners.items()) if len(paths) > 1}
    assert not (shared), f"detect orders held by more than one entry: {shared!r}"


def test_every_file_sits_in_one_vendor_folder(catalogue_files):
    found = _layout_violations(paths=catalogue_files)
    assert not (found), "\n".join(found)


def test_every_vendor_folder_holds_a_file(catalogue_files):
    empty = sorted(set(VENDORS) - {path.parts[0] for path in catalogue_files})
    assert not (empty), f"vendor folders with no file: {empty!r}"


def test_files_in_vendor_folders_have_no_violations():
    paths = [Path("aws/acme-log.yaml"), Path("uncategorised/acme-other.yaml")]
    assert _layout_violations(paths=paths) == []


@pytest.mark.parametrize(("paths", "expected"), MISPLACED_CASES)
def test_a_misplaced_file_is_refused(paths, expected):
    violations = _layout_violations(paths=[Path(path) for path in paths])
    assert any(expected in violation for violation in violations), violations


def test_every_tag_has_a_name_and_description():
    found = _tag_violations(tags=TAGS)
    assert not (found), "\n".join(found)


@pytest.mark.parametrize(("tags", "expected"), MALFORMED_TAG_CASES)
def test_a_malformed_tag_is_refused(tags, expected):
    violations = _tag_violations(tags=tags)
    assert any(expected in violation for violation in violations), violations


@pytest.mark.parametrize("changes", WELL_FORMED_CASES)
def test_a_well_formed_file_has_no_violations(schema_tree, changes):
    doc = _mutated(changes=changes, doc=WELL_FORMED)
    assert _violations(doc=doc, root=schema_tree, stem="acme-log") == []


@pytest.mark.parametrize(("changes", "expected"), MALFORMED_CASES)
def test_a_malformed_file_is_refused(schema_tree, changes, expected):
    doc = _mutated(changes=changes, doc=WELL_FORMED)
    violations = _violations(doc=doc, root=schema_tree, stem="acme-log")
    assert any(expected in violation for violation in violations), violations


def test_every_elastic_entry_runs_on_its_variants(catalogue):
    found = []
    for path, doc in catalogue.items():
        block = doc.get("catalogue") or {}
        violations = _elastic_violations(block=block, doc=doc, registry=ELASTIC_VARIANTS)
        found.extend(f"catalogue/{path}: {violation}" for violation in violations)
    assert not (found), "\n".join(found)


def test_every_elastic_variant_accepts_known_intakes():
    found = []
    for variant, intakes in ELASTIC_VARIANTS.items():
        if not isinstance(intakes, list) or not intakes or not set(intakes) <= set(VARIANT_INTAKES):
            found.append(
                f"variant {variant!r}: intakes {intakes!r} must be a non-empty subset of {VARIANT_INTAKES!r}"
            )
    assert not (found), "\n".join(found)


@pytest.mark.parametrize("changes", RUNNABLE_CASES)
def test_a_runnable_elastic_entry_has_no_violations(changes):
    doc = _mutated(changes=changes, doc=WELL_FORMED)
    violations = _elastic_violations(block=doc["catalogue"], doc=doc, registry=WELL_FORMED_VARIANTS)
    assert violations == []


@pytest.mark.parametrize(("changes", "expected"), UNRUNNABLE_CASES)
def test_an_unrunnable_elastic_entry_is_refused(changes, expected):
    doc = _mutated(changes=changes, doc=WELL_FORMED)
    violations = _elastic_violations(block=doc["catalogue"], doc=doc, registry=WELL_FORMED_VARIANTS)
    assert any(expected in violation for violation in violations), violations
