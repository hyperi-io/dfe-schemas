# Kafka topics (`topics/kafka.yaml`)

`topics/kafka.yaml` is the one definition of the topic naming rule, the topic defaults and the bootstrap set. dfe-engine creates the bootstrap topics from it at boot (through the manifest) and nothing else creates them. When two components disagree about a topic, a tier ships without a topic its apps write to. The failure surfaces as produce errors on the DLQ path.

A source's records arrive on `<source>_land`, before any transform. A source with a transform has a `<source>_load` topic as well, which the transform writes and the loader reads. `main` is the `_source` label of the landing table.

A topic takes its partition count from its bootstrap entry, else `defaults`, and its replication factor from `defaults`. The renderer clamps the replication factor to the deployment's broker count, because a topic asking for more replicas than there are brokers never becomes ready. Kafka can raise a topic's partition count and never lower it.

`max_message_bytes` is 16 MiB. Filebeat truncates at 10 MiB, and an event enriched and written back to Kafka is larger than the source event. The broker's `message.max.bytes`, its `replica.fetch.max.bytes` and every topic's `max.message.bytes` must agree: raise one alone and a produce is rejected or a follower stalls.

Landing topics keep 24 hours: Kafka is the buffer in front of dfe-archiver, so time retention is how long a consumer may be down before events are lost. DLQ topics have one partition, because poison messages are few and a person reads them, and keep 7 days, because a dead-lettered record exists nowhere else once its source offset is committed.

`main_land` is created up front so a bare deploy comes up. dfe-loader discovers `*_land` topics and treats finding none as fatal, so without one it restarts until something publishes, and nothing can publish through a loader that is down.

The receiver, loader, archiver and fetcher each have a dead-letter topic (`dfe_receiver_dlq` and so on). dfe-transform-vrl and dfe-transform-vector share `dfe_transform_dlq`. dfe-transform-elastic writes its dead letters to files on its pod's volume.

The first four can't write a DLQ file because their charts set a read-only root filesystem. So on a deployment with Kafka each chart points its app at the matching topic. A deployment without Kafka creates none of these topics and dfe-infra turns all four DLQs off.

## State topics

A `state` topic holds an app's own state, keyed. The newest record of a key is its value. It is compacted and has no retention by time or size, because the newest record of a key has to outlive every reader. `load_topic_policy` rejects one that sets a retention, tiering or a `cleanup_policy` other than `compact`. It also rejects one with no segment size, a partition count other than 1, a name that isn't `dfe_<app>_<purpose>`, a repeated name or a bootstrap topic's name.

`dfe_receiver_wec_bookmarks` is the one there is. It holds how far dfe-receiver has read each Windows host's logs. It has 1 partition so every replica reads it in one order. Its segments are 64 MiB, because Kafka never compacts the segment it is writing.

The name is `dfe_<app>_<purpose>`, which no source topic can have because those end in `_land` or `_load`. A state topic isn't in the bootstrap set or the manifest: dfe-engine creates it when the feature that needs it is on and never deletes it.

## Tiered storage

Tiered storage is set per topic as well as per broker. With the broker-wide `remote.log.storage.system.enable` on and `remote.storage.enable` absent from a topic, every segment stays on local disk and the first symptom is a full volume.

The `tiered` block renders `remote.storage.enable` on the landing topics when the deployment's `kafka_tiered_storage` parameter says its brokers tier, and renders no key otherwise. An unconditional `false` would fight a broker-level setting on a cluster that does tier. A DLQ topic is never tiered: it is small, and a person reading one would wait on a remote fetch. A state topic is never tiered either: its app reads it whole at start.

## Deriving a deployment's topics

A deployment's full topic set is the bootstrap set plus the state topics of its enabled features, plus what dfe-engine derives from its sources. The sources give a landing topic for each source and a `_load` topic for each source with a transform in its deployed version. A source that lands on the default landing topic adds no landing topic of its own.

scalo's resolver drops `<base>_land` from an auto-discovered subscription when `<base>_load` exists. A `_load` topic nothing writes to therefore stops the loader reading that source.

## Topic permissions and deletion

dfe-infra grants the engine's Kafka user Create, Alter and Delete on every topic. Whoever holds its credential can delete any topic. Altering raises a partition count when a source's throughput grows and destroys no record.

`DFE_ENGINE_KAFKA_ENSURE_TOPICS` says whether the engine manages source topics. Unset, it does where the deployment has Kafka. Where it manages them, two things delete a topic:

- Deleting a source deletes the topics its deploys created and every record on them.
- Deploying a version with no transform deletes the source's `_load` topic, once no transform is writing to it and every record on it is read.
