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
from ruamel.yaml import YAML

import dfe_schemas
from dfe_schemas.loader import SchemaError
from dfe_schemas.topics import load_topic_policy

ROOT = dfe_schemas.schemas_root()
KAFKA = (ROOT / "topics" / "kafka.yaml").read_text(encoding="utf-8")
DLQS = ("receiver", "loader", "archiver", "fetcher", "transform")
# Partitions, replicas and config per kind, as each entry was published.
_SIZE = {"max.message.bytes": "16777216"}
_DLQ = (1, 3, {**_SIZE, "retention.ms": "604800000"})
_LAND = (12, 3, {**_SIZE, "retention.ms": "86400000"})
_LAND_TIERED = (12, 3, {**_LAND[2], "remote.storage.enable": "true"})
PUBLISHED = {
    "1.0.0": (_LAND, _DLQ),
    "1.1.0": (_LAND_TIERED, _DLQ),
    "1.1.1": (_LAND_TIERED, _DLQ),
}
ENTRY_DIGESTS = {
    "1.0.0": "e6b28b6b455b61e0aaf91ed4d252591d4a0f4c00811b3701511344e9a7291db0",
    "1.1.0": "19bfe7b7dfcc3c94258b3f439f7ebc739599afae88c35acdccaf2f056053b263",
    "1.1.1": "62b7a4a2d68fa0e3e5bdd617d549eca9ed7b7e687fd3768483b22f8cbc55f5a2",
}


@pytest.fixture(scope="module")
def policy():
    return load_topic_policy(root=ROOT)


def test_a_source_lands_on_its_own_topic(policy):
    assert policy.landing_topic("okta") == "okta_land"


def test_a_transformed_source_writes_a_second_topic(policy):
    assert policy.transformed_topic("okta") == "okta_load"


def test_the_default_landing_label_matches_the_landing_table(policy):
    """The topic derives from the table name, so they cannot be two names."""
    assert policy.default_landing_label == "main"
    assert policy.landing_topic(policy.default_landing_label) == "main_land"


def test_the_bootstrap_set_is_the_landing_topic_plus_five_dlqs(policy):
    specs = policy.bootstrap_specs(broker_count=3)
    assert [spec.name for spec in specs] == [
        "main_land",
        "dfe_receiver_dlq",
        "dfe_loader_dlq",
        "dfe_archiver_dlq",
        "dfe_fetcher_dlq",
        "dfe_transform_dlq",
    ]


def test_a_dlq_gets_one_partition(policy):
    """Poison messages are read by a human, not by a consumer group."""
    dlq = policy.spec("dlq", "dfe_loader_dlq", broker_count=3)
    assert dlq.partitions == 1


def test_no_published_entry_changes_or_leaves_the_file():
    """A consumer pins an entry by version, so a change goes in a new one."""
    entries = YAML(typ="safe").load(KAFKA)["versions"]
    digests = {
        version: hashlib.sha256(json.dumps(entry, sort_keys=True).encode("utf-8")).hexdigest()
        for version, entry in entries.items()
    }
    assert digests == ENTRY_DIGESTS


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

    landing, dlq = PUBLISHED[version]
    assert {s.name: (s.partitions, s.replication_factor, s.config) for s in specs} == {
        "main_land": landing,
        **{f"dfe_{app}_dlq": dlq for app in DLQS},
    }


def test_an_unknown_topic_is_an_error(policy):
    with pytest.raises(SchemaError, match="no topic"):
        policy.spec("dlq", "dfe_nope_dlq")


def test_the_describe_form_is_deterministic(policy):
    landing = policy.spec("landing", "main_land", broker_count=3)
    assert landing.describe() == (
        "kafka-topic main_land partitions=12 replication_factor=3 "
        "max.message.bytes=16777216 retention.ms=86400000"
    )


def test_the_landing_topic_tiers_where_the_deployment_does(policy):
    """Without the per-topic key the broker holds the plugin and moves nothing."""
    landing = policy.spec("landing", "main_land", broker_count=3, kafka_tiered_storage=True)
    assert landing.config["remote.storage.enable"] == "true"


def test_no_tiering_key_is_rendered_where_the_deployment_does_not_tier(policy):
    """Absent, not "false" -- a false would fight a broker that does tier."""
    landing = policy.spec("landing", "main_land", broker_count=3, kafka_tiered_storage=False)
    assert "remote.storage.enable" not in landing.config


def test_a_dlq_is_never_tiered(policy):
    """A DLQ is small and read by a human, so tiering costs a remote fetch."""
    dlq = policy.spec("dlq", "dfe_loader_dlq", broker_count=3, kafka_tiered_storage=True)
    assert "remote.storage.enable" not in dlq.config


def test_tiering_rides_the_landing_topic_and_not_every_topic(policy):
    tiered = {
        spec.name
        for spec in policy.bootstrap_specs(broker_count=3, kafka_tiered_storage=True)
        if "remote.storage.enable" in spec.config
    }
    assert tiered == {"main_land"}
