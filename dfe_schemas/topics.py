#  Project:      dfe-schemas
#  File:         dfe_schemas/topics.py
#  Purpose:      The Kafka topic naming rule and the bootstrap topic set
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""Topic names and the bootstrap set, from ``topics/kafka.yaml``.

The naming rule is shared with scalo-rs, which derives the same names on the
consumer side: a source's records arrive on ``<source>_land``, and a source
with a transform has the transform write ``<source>_load`` for the loader to
read. Two implementations of that rule is two answers about which topic a
message is on.

Replication factor is CLAMPED to the broker count here rather than at each call
site: asking for more replicas than there are brokers leaves a topic un-Ready
forever, and the single-broker tiers are the common case in dev.

Tiered storage is opted into per TOPIC as well as per broker, so a deployment
whose broker tiers renders ``remote.storage.enable`` on the landing topic. With
the broker-wide switch on and the topic key absent the broker moves nothing and
reports nothing, and the first symptom is a full volume.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dfe_schemas import schemas_root
from dfe_schemas.loader import SchemaError, load_version_entry, read_yaml, reject_unread_keys

__all__ = [
    "TopicPolicy",
    "TopicSpec",
    "load_topic_policy",
]

TOPICS_REF = "topics/kafka"
_MS_PER_HOUR = 3_600_000
_STATE_NAME = re.compile(r"dfe_[a-z0-9]+(_[a-z0-9]+)+")
_NAMING = ("land_suffix", "load_suffix", "default_landing_label")
_POLICY_BLOCKS = ("naming", "defaults", "tiered", "bootstrap", "state")
_TIMED = ("partitions", "replication_factor", "retention_hours")
_BOOTSTRAP_DEFAULTS = {"landing": _TIMED, "dlq": _TIMED}
# The keys each kind of topic takes its defaults from.
_DEFAULTS = {
    **_BOOTSTRAP_DEFAULTS,
    "state": ("partitions", "replication_factor", "cleanup_policy", "segment_bytes"),
}
# These two published entries never change, so each keeps keys nothing reads.
_OLD_ENTRIES = ("1.0.0", "1.1.0")
_OLD_BLOCKS = ("derivation", "permissions")
_OLD_TOPIC_KEYS = ("app", "kind")


@dataclass(frozen=True)
class TopicSpec:
    """One topic as the admin client wants it."""

    name: str
    partitions: int
    replication_factor: int
    config: dict[str, str]
    kind: str

    def describe(self) -> str:
        """The canonical one-line rendering, which is what gets checksummed.

        Not SQL and not Kafka wire syntax -- a topic has neither. It is a
        deterministic text form of the same fields the admin client is handed,
        so a topic's definition can be checksummed and recorded beside every
        other object.
        """
        settings = " ".join(f"{key}={value}" for key, value in sorted(self.config.items()))
        return (
            f"kafka-topic {self.name} partitions={self.partitions} "
            f"replication_factor={self.replication_factor} {settings}".rstrip()
        )


@dataclass(frozen=True, slots=True)
class TopicPolicy:
    """The declared naming rule, defaults and bootstrap set."""

    land_suffix: str
    load_suffix: str
    default_landing_label: str  # noqa: V107 - public API
    defaults: dict[str, Any]
    tiered: dict[str, Any]
    bootstrap: dict[str, list[dict[str, Any]]]
    state: list[dict[str, Any]] = field(default_factory=list)

    def landing_topic(self, source: str) -> str:  # noqa: V105 - public API
        """The topic a source's records arrive on, before any transform."""
        return f"{source}{self.land_suffix}"

    def transformed_topic(self, source: str) -> str:  # noqa: V105 - public API
        """The topic a source's transform writes, and the loader then reads."""
        return f"{source}{self.load_suffix}"

    def spec(
        self,
        section: str,
        key: str,
        *,
        broker_count: int = 1,
        kafka_tiered_storage: bool = False,
    ) -> TopicSpec:
        """One topic by its section and name: a bootstrap section, or ``state``."""
        entries = self.state if section == "state" else self.bootstrap.get(section)
        if entries is None:
            raise SchemaError(f"topics/kafka.yaml declares no bootstrap section {section!r}")
        for entry in entries:
            if entry.get("name") == key:
                return self._spec(
                    entry,
                    section,
                    broker_count=broker_count,
                    kafka_tiered_storage=kafka_tiered_storage,
                )
        known = ", ".join(str(entry.get("name")) for entry in entries)
        raise SchemaError(f"no topic {key!r} in {section}; declared: {known}")

    def bootstrap_specs(  # noqa: V105 - public API
        self, *, broker_count: int = 1, kafka_tiered_storage: bool = False
    ) -> list[TopicSpec]:
        """Every bootstrap topic, landing first then the dead-letter set."""
        specs: list[TopicSpec] = []
        for section in ("landing", "dlq"):
            for entry in self.bootstrap.get(section) or ():
                specs.append(
                    self._spec(
                        entry,
                        section,
                        broker_count=broker_count,
                        kafka_tiered_storage=kafka_tiered_storage,
                    )
                )
        return specs

    def _tiered_config(self, section: str, *, kafka_tiered_storage: bool) -> dict[str, str]:
        """The tiering keys this section carries, or nothing.

        Nothing is emitted where the deployment does not tier: an explicit
        "false" would override a broker-level setting on a cluster that does.
        """
        if not kafka_tiered_storage:
            return {}
        if section not in (self.tiered.get("sections") or ()):
            return {}
        return {str(k): str(v) for k, v in (self.tiered.get("config") or {}).items()}

    def _spec(
        self,
        entry: dict[str, Any],
        section: str,
        *,
        broker_count: int,
        kafka_tiered_storage: bool = False,
    ) -> TopicSpec:
        defaults = self.defaults.get(section) or {}
        replication = min(int(defaults["replication_factor"]), max(broker_count, 1))
        config = {"max.message.bytes": str(int(self.defaults["max_message_bytes"]))}
        if section == "state":
            config["cleanup.policy"] = str(defaults["cleanup_policy"])
            config["segment.bytes"] = str(int(defaults["segment_bytes"]))
        else:
            config["retention.ms"] = str(int(defaults["retention_hours"]) * _MS_PER_HOUR)
        config.update(self._tiered_config(section, kafka_tiered_storage=kafka_tiered_storage))
        return TopicSpec(
            name=str(entry["name"]),
            partitions=int((entry if "partitions" in entry else defaults)["partitions"]),
            replication_factor=replication,
            config=config,
            kind=section,
        )


def _check_topics(policy: TopicPolicy, *, topic_keys: tuple[str, ...]) -> None:
    """Reject a topic Kafka can't create, or one that sets a key nothing reads."""
    where = "topics/kafka.yaml"
    reject_unread_keys(policy.tiered, ("sections", "config"), what=f"{where} tiered")
    tiered: dict[str, None] = dict.fromkeys(policy.tiered.get("sections") or ())
    reject_unread_keys(tiered, _DEFAULTS, what=f"{where} tiered.sections")
    reject_unread_keys(policy.bootstrap, _BOOTSTRAP_DEFAULTS, what=f"{where} bootstrap")
    taken: set[str] = set()
    for section, keys in _DEFAULTS.items():
        reject_unread_keys(
            policy.defaults.get(section) or {}, keys, what=f"{where} defaults.{section}"
        )
        entries = policy.state if section == "state" else policy.bootstrap.get(section) or ()
        for entry in entries:
            reject_unread_keys(entry, topic_keys, what=f"a {section} topic")
            name = entry.get("name")
            if not name or name in taken:
                raise SchemaError(f"{section} topic {name!r} has no name of its own")
            taken.add(name)
            try:
                spec = policy.spec(section, name, kafka_tiered_storage=True)
            except (KeyError, TypeError, ValueError) as exc:
                raise SchemaError(f"{section} topic {name!r} has no usable {exc}") from exc
            if spec.replication_factor < 1 or spec.partitions < 1:
                raise SchemaError(
                    f"{section} topic {name!r} has {spec.partitions} partitions and "
                    f"replication_factor {spec.replication_factor}, and Kafka needs 1 of each"
                )
            if section == "state":
                _check_state(policy, spec)


def _check_state(policy: TopicPolicy, spec: TopicSpec) -> None:
    """Reject a ``state`` topic Kafka could drop a key from, or a source could take the name of."""
    suffixes = (policy.land_suffix, policy.load_suffix)
    if not _STATE_NAME.fullmatch(spec.name) or spec.name.endswith(suffixes):
        raise SchemaError(f"state topic {spec.name!r} is not a dfe_<app>_<purpose> of its own")
    # An app's replicas must all read its state in one order.
    if spec.partitions != 1:
        raise SchemaError(f"state topic {spec.name!r} has {spec.partitions} partitions, not 1")
    if int(spec.config["segment.bytes"]) <= 0:
        raise SchemaError(f"state topic {spec.name!r} has no usable segment_bytes")
    if lossy := [key for key in spec.config if key.startswith(("retention", "remote."))]:
        raise SchemaError(f"state topic {spec.name!r} sets {', '.join(lossy)}, which drops state")
    if (cleanup := spec.config["cleanup.policy"]) != "compact":
        raise SchemaError(
            f"state topic {spec.name!r} has cleanup_policy {cleanup!r}, not 'compact'"
        )


def load_topic_policy(*, root: Path | None = None) -> TopicPolicy:
    """Read the declared topic policy.

    Raises:
        SchemaError: The file can't be read, sets a key nothing reads, or declares a topic
            with a key missing, a count Kafka can't use or state it could lose.
    """
    path = (root or schemas_root()) / f"{TOPICS_REF}.yaml"
    entry = load_version_entry(path, require_columns=False)
    old = str(read_yaml(path)["current"]) in _OLD_ENTRIES
    blocks = ("date", "type", "summary", *_POLICY_BLOCKS, *(_OLD_BLOCKS if old else ()))
    reject_unread_keys(entry, blocks, what="topics/kafka.yaml")
    defaults = entry.get("defaults") or {}
    reject_unread_keys(
        defaults, ("max_message_bytes", *_DEFAULTS), what="topics/kafka.yaml defaults"
    )
    naming = entry.get("naming") or {}
    reject_unread_keys(naming, _NAMING, what="topics/kafka.yaml naming")
    if missing := [key for key in _NAMING if key not in naming]:
        raise SchemaError(f"topics/kafka.yaml naming has no {', '.join(missing)}")
    policy = TopicPolicy(
        **naming,
        defaults=defaults,
        tiered=entry.get("tiered") or {},
        bootstrap=entry.get("bootstrap") or {},
        state=entry.get("state") or [],
    )
    _check_topics(policy, topic_keys=("name", "partitions", *(_OLD_TOPIC_KEYS if old else ())))
    return policy
