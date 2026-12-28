#  Project:      dfe-schemas
#  File:         tests/test_topics.py
#  Purpose:      The topic naming rule and the bootstrap set are one definition
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""scalo-rs derives the same names on the consumer side.

Two implementations of the naming rule is two answers about which topic a
message is on, and the failure shows up as a loader that reads an empty topic
while the receiver writes a full one.
"""

import hashlib
import json
import re

import pytest

import dfe_schemas
from dfe_schemas.loader import SchemaError, read_yaml
from dfe_schemas.manifest import load_manifest
from dfe_schemas.topics import TopicPolicy, load_topic_policy

ROOT = dfe_schemas.schemas_root()
KAFKA = (ROOT / "topics" / "kafka.yaml").read_text(encoding="utf-8")
DLQS = ("receiver", "loader", "archiver", "fetcher", "transform")
# Partitions, replicas and config per kind, as each entry was published.
_SIZE = {"max.message.bytes": "16777216"}
_DLQ = (1, 3, {**_SIZE, "retention.ms": "604800000"})
_LAND = (12, 3, {**_SIZE, "retention.ms": "86400000"})
_LAND_TIERED = (12, 3, {**_LAND[2], "remote.storage.enable": "true"})
# Each published version: the digest of its entry, then the landing and DLQ topics it renders.
PUBLISHED = {
    "1.0.0": (
        "e6b28b6b455b61e0aaf91ed4d252591d4a0f4c00811b3701511344e9a7291db0",
        _LAND,
        _DLQ,
    ),
    "1.1.0": (
        "19bfe7b7dfcc3c94258b3f439f7ebc739599afae88c35acdccaf2f056053b263",
        _LAND_TIERED,
        _DLQ,
    ),
    "1.1.1": (
        "007b2df588106f9d1f3ca497157a0aaa14a1246e1baf1e34bcc87349d5d4bf64",
        _LAND_TIERED,
        _DLQ,
    ),
    "1.1.2": (
        "4f599e34b8d91224e2f3fcf40911cc6dbb3eba60694b7d7934ffb75cb4aa3d32",
        _LAND_TIERED,
        _DLQ,
    ),
}


@pytest.fixture(scope="module")
def policy():
    return load_topic_policy(root=ROOT)


def test_no_published_entry_changes_or_leaves_the_file():
    """A consumer pins an entry by version, so a change goes in a new one."""
    entries = read_yaml(ROOT / "topics" / "kafka.yaml")["versions"]
    digests = {
        version: hashlib.sha256(json.dumps(entry, sort_keys=True).encode("utf-8")).hexdigest()
        for version, entry in entries.items()
    }
    assert digests == {version: digest for version, (digest, _, _) in PUBLISHED.items()}


@pytest.mark.parametrize("version", PUBLISHED)
def test_a_published_entry_renders_what_it_was_published_with(tmp_path, version):
    """An entry never changes, so an old one keeps keys the loader no longer reads."""
    (tmp_path / "topics").mkdir()
    pinned = re.sub(r"(?m)^current: .*$", f'current: "{version}"', KAFKA)
    (tmp_path / "topics" / "kafka.yaml").write_text(pinned, encoding="utf-8")

    policy = load_topic_policy(root=tmp_path)
    # More brokers than any entry's replication factor, so none is clamped.
    specs = policy.bootstrap_specs(broker_count=99, kafka_tiered_storage=True)

    names = (policy.landing_topic("okta"), policy.transformed_topic("okta"))
    assert names == ("okta_land", "okta_load")
    assert policy.default_landing_label == "main"

    assert [(s.name, s.kind) for s in specs] == [
        ("main_land", "landing"),
        *((f"dfe_{app}_dlq", "dlq") for app in DLQS),
    ]

    _, landing, dlq = PUBLISHED[version]
    assert {s.name: (s.partitions, s.replication_factor, s.config) for s in specs} == {
        "main_land": landing,
        **{f"dfe_{app}_dlq": dlq for app in DLQS},
    }


@pytest.mark.parametrize(
    ("brokers", "replicas"), [pytest.param(0, 1, id="unknown"), pytest.param(2, 2, id="two")]
)
def test_an_untiered_small_cluster_gets_no_tiering_and_fewer_replicas(policy, brokers, replicas):
    specs = policy.bootstrap_specs(broker_count=brokers, kafka_tiered_storage=False)

    assert {spec.replication_factor for spec in specs} == {replicas}
    assert not [spec.name for spec in specs if "remote.storage.enable" in spec.config]


def test_an_unknown_topic_is_an_error(policy):
    with pytest.raises(SchemaError, match="no topic"):
        policy.spec("dlq", "dfe_nope_dlq")


def test_the_describe_form_is_deterministic(policy):
    landing = policy.spec("landing", "main_land", broker_count=3)
    assert landing.describe() == (
        "kafka-topic main_land partitions=12 replication_factor=3 "
        "max.message.bytes=16777216 retention.ms=86400000"
    )


def test_the_state_topic_is_compacted_and_outside_the_bootstrap_set(policy):
    """Created at boot, it would be on every deployment that never uses it."""
    spec = policy.spec(
        "state", "dfe_receiver_wec_bookmarks", broker_count=3, kafka_tiered_storage=True
    )

    assert spec.describe() == (
        "kafka-topic dfe_receiver_wec_bookmarks partitions=1 replication_factor=3 "
        "cleanup.policy=compact max.message.bytes=16777216 segment.bytes=67108864"
    )
    assert spec.name not in {boot.name for boot in policy.bootstrap_specs()}
    assert "state" not in {item.section for item in load_manifest(root=ROOT).objects}


def _state(current: dict) -> dict:
    return current["defaults"]["state"]


@pytest.mark.parametrize(
    ("change", "error"),
    [
        pytest.param(
            lambda c: _state(c).update(retention_hours=24), "retention_hours", id="kept by time"
        ),
        pytest.param(
            lambda c: c["state"][0].update(retention_bytes=1),
            "retention_bytes",
            id="kept by size, on the topic",
        ),
        pytest.param(
            lambda c: _state(c).update(cleanup_policy="compact,delete"),
            "'compact,delete', not 'compact'",
            id="compacted and deleted",
        ),
        pytest.param(
            lambda c: c["state"][0].update(cleanup_policy="delete"),
            "'cleanup_policy', which nothing reads",
            id="deleted, on the topic",
        ),
        pytest.param(
            lambda c: _state(c).pop("cleanup_policy"), "usable 'cleanup_policy'", id="no policy"
        ),
        pytest.param(
            lambda c: _state(c).pop("segment_bytes"), "usable 'segment_bytes'", id="no segment"
        ),
        pytest.param(
            lambda c: c["tiered"]["sections"].append("state"), "remote.storage", id="tiered"
        ),
        pytest.param(
            lambda c: c["state"][0].update(name="wec_bookmarks"),
            "of its own",
            id="a name a source could have",
        ),
        pytest.param(
            lambda c: c["state"][0].update(name="dfe_receiver_land"),
            "of its own",
            id="a source's landing topic",
        ),
        pytest.param(
            lambda c: c["state"][0].update(name="dfe_receiver_load"),
            "of its own",
            id="a source's transformed topic",
        ),
        pytest.param(
            lambda c: c["state"][0].update(name="dfe_receiver"), "of its own", id="no purpose"
        ),
        pytest.param(
            lambda c: c["state"][0].update(name="dfe_receiver_dlq"),
            "of its own",
            id="an app's dead-letter topic",
        ),
        pytest.param(
            lambda c: c["state"].append(dict(c["state"][0], partitions=6)),
            "of its own",
            id="one name twice",
        ),
        pytest.param(
            lambda c: _state(c).update(segment_byte=1), "'segment_byte'", id="a misspelt key"
        ),
        pytest.param(lambda c: c.update(states=c.pop("state")), "'states'", id="a misspelt block"),
        pytest.param(
            lambda c: c["defaults"].update(states=_state(c)),
            "'states'",
            id="a misspelt defaults block",
        ),
        pytest.param(
            lambda c: c["state"][0].update(partitions=3), "3 partitions", id="many partitions"
        ),
        pytest.param(lambda c: _state(c).update(partitions=0), "0 partitions", id="no partition"),
        pytest.param(
            lambda c: _state(c).update(segment_bytes=0), "segment_bytes", id="an empty segment"
        ),
        pytest.param(
            lambda c: c["state"].append("dfe_receiver_other"),
            "which nothing reads",
            id="a bare name",
        ),
        pytest.param(
            lambda c: _state(c).update(replication_factor=0),
            "replication_factor 0",
            id="no replica",
        ),
        pytest.param(
            lambda c: c["defaults"]["dlq"].update(replication_factor=-1),
            "replication_factor -1",
            id="a negative replica count",
        ),
        pytest.param(
            lambda c: c["bootstrap"]["landing"][0].update(partitions=0),
            "0 partitions",
            id="a landing topic with no partition",
        ),
        pytest.param(
            lambda c: c["defaults"]["dlq"].pop("retention_hours"),
            "dlq topic 'dfe_receiver_dlq' has no usable 'retention_hours'",
            id="a dead-letter key missing",
        ),
        pytest.param(
            lambda c: c["bootstrap"]["landing"][0].pop("name"), "landing topic None", id="no name"
        ),
        pytest.param(
            lambda c: c["bootstrap"]["landing"][0].update(partition=48),
            "'partition'",
            id="a misspelt landing key",
        ),
        pytest.param(
            lambda c: c["defaults"]["landing"].update(retention_hour=1),
            "'retention_hour'",
            id="a misspelt landing default",
        ),
        pytest.param(
            lambda c: c["bootstrap"].update(dlqs=[]), "'dlqs'", id="a misspelt bootstrap section"
        ),
        pytest.param(
            lambda c: c["tiered"].update(section=[]), "'section'", id="a misspelt tiering key"
        ),
        pytest.param(
            lambda c: c["tiered"]["sections"].append("land"), "'land'", id="an unknown tiered kind"
        ),
        pytest.param(
            lambda c: c["naming"].pop("load_suffix"), "no load_suffix", id="a naming key missing"
        ),
        pytest.param(
            lambda c: c.update(permissions={"delete": False}), "'permissions'", id="a permission"
        ),
    ],
)
def test_a_policy_that_would_not_do_what_it_says_is_rejected(tmp_path, change, error):
    document = read_yaml(ROOT / "topics" / "kafka.yaml")
    change(document["versions"][document["current"]])
    (tmp_path / "topics").mkdir()
    # JSON is YAML too.
    (tmp_path / "topics" / "kafka.yaml").write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(SchemaError, match=error):
        load_topic_policy(root=tmp_path)


def test_a_state_topic_takes_its_own_partitions_and_the_cluster_size(policy):
    state = {key: value for key, value in policy.defaults["state"].items() if key != "partitions"}
    own = TopicPolicy(
        land_suffix="_land",
        load_suffix="_load",
        default_landing_label="main",
        defaults={**policy.defaults, "state": state},
        tiered={},
        bootstrap={},
        state=[{"name": "dfe_a_b", "partitions": 1}],
    )
    spec = own.spec("state", "dfe_a_b", broker_count=2)
    assert (spec.partitions, spec.replication_factor) == (1, 2)


def test_a_policy_built_without_state_topics_has_none():
    bare = TopicPolicy("_land", "_load", "main", defaults={}, tiered={}, bootstrap={})
    assert bare.state == []
