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
from dfe_schemas.topics import load_topic_policy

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
