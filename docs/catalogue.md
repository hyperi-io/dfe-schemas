# The source catalogue (`catalogue/`)

`catalogue/` holds the sources DFE ships ready to create, one file per source, with the source's name. Each file is a `POST /api/v1/sources` write body, plus a `catalogue` block the write model ignores. dfe-engine reads the catalogue out of the installed wheel and compiles a body for the intake a create names.

```yaml
source: cisco-ios
display_name: cisco_ios.log
description: The log data stream of the Elastic cisco_ios integration.
match:
  field: _source
  operator: equals
  value: cisco-ios
schema:
  meta_schema: meta/elastic/ecs
  derived_schema: derived/cisco_ios/log
  additional_fields: additional/cisco_ios/log
transform:
  engine: elastic
  variant: filebeat.cisco_ios.default
catalogue:
  package: cisco_ios
  data_stream: log
  intakes: [beats, receiver]
  framing: line
  variants:
    - filebeat.cisco_ios.default
  detect:
    order: 100
    markers:
      - priority: 10
        any: ["%"]
        verify: ios_mnemonic
        note: "%FAC-n-MNEM: catch-all, below every other %-style source"
```

A file sits in the folder for the quick-add tag the console offers it under, `uncategorised` for a source with none. `registries/catalogue-tags.yaml` gives each folder the name and description the console shows, and dfe-engine serves them at `GET /api/v1/sources/catalogue-tags`. `tests/test_catalogue.py` rejects a file outside a listed folder, a listed folder with no file and a source name in two folders.

## The `catalogue` block

`package`, `data_stream`: The integration package and data stream the source reads.

`datasets`: The datasets one source takes from Beats and hyperi-agent, in place of `<package>.<data_stream>`.

`intakes`: The ways the source takes its data, which can be fewer than its variants accept: `beats`, `receiver`, `fetcher`, `hyperi_agent`, `edge_integration_linux`, `edge_integration_macos`, `windows_event`.

`framing`: Receiver intakes: `line` or `body`, whether the pipeline wants the syslog line or the body.

`beats`: The Beats module and fileset carrying the same source, where one does.

`variants`: Every compiled transform for the source, with the body's `transform.variant` first.

`detect`: An elastic entry with the receiver intake: the line markers dfe-transform-elastic's agentless mode identifies the source by.

`detect.markers` is a list. Each marker has a `priority` from 0 to 255 and exactly one of `any` (literals, any one on the line fires it), `all` (up to 8 literals that must all appear) or `cef` (a CEF or LEEF header's `vendor` and `product`, compared without regard to case). An `any` marker can name a `verify` check that dfe-transform-elastic runs on the bytes around the hit, and `note` says why the marker is there.

The highest priority wins. A tie between literal markers goes to the source with the lower `detect.order`, which every entry with an `any` or `all` marker declares and no two entries share. A CEF marker loses a tie to any literal marker, and CEF ties go by transform variant. dfe-transform-elastic generates its marker table from these blocks in the dfe-schemas release it pins.

## Variants, intakes and match

`registries/elastic-variants.yaml` lists every variant dfe-transform-elastic registers, with the intakes each accepts. That repo's CI generates it and opens a `chore(elastic-variants)` PR here when it changes. `tests/test_catalogue.py` rejects an elastic entry with a variant not listed there or one listing an intake that one of its variants doesn't accept.

An entry listing `windows_event` or an edge integration carries that sender's match in its body. Any other body is written for the first of `fetcher`, `receiver` and `beats` the entry lists, or for `hyperi_agent` where it lists none of them. A body has a `fetcher` block exactly when `fetcher` is an intake.

dfe-engine writes the match for the intake a create names. `beats` matches `data_stream.dataset` or `event.dataset`. `hyperi_agent` matches `_tags.hyperi.dataset`, `attributes.hyperi_dataset` or `LogAttributes.hyperi_dataset`, or the syslog `msgid` on a record with no tag. Both match `<package>.<data_stream>`, or each of `datasets` where the entry lists them. `receiver` matches `_source` equal to the source name. A create that names no intake takes every one the entry lists, or `fetcher` alone where it is one.

An entry whose sole intake is `receiver` keeps the `match` it is written with, which is one `equals` test on a field the shipper sends, such as `@edgestream.event.src_type` for `edgestream/edgestream-hub-syslog.yaml`. A `_source` match there must still name the source. An entry may carry no `transform`, and then lists no `variants`.

Schema layers name no version pin. dfe-engine binds no schema for a body without `schema`. `fetcher` is an intake on a body with a schema and never on one without, because dfe-engine rejects a fetcher source that has a dedicated topic and no schema.

## Events that name no dataset

`windows_event` and the edge integrations send no dataset so dfe-engine keeps the entry's `match` as written for them and derives the others. `windows_event` allows `beats` and `hyperi_agent` beside it. An edge integration allows `hyperi_agent` and the other edge integration. Any host that can reach the receiver can send the same fields so a match is for routing and never proves the origin. A dfe-engine that doesn't know an intake logs a warning and leaves that intake off the entry.

An entry for one Windows channel matches `winlog.channel`, which dfe-receiver's Windows event collection sends. `windows-forwarded` takes every channel, from that collection, Fluent Bit's `winevtlog` input, NXLog and an OpenTelemetry Collector.

`linux-endpoint` takes Linux audit and Sysmon records, as text or as an agent parsed them. Journal records reach it from hyperi-agent alone. Lines of Sysmon's own log file, syslog header and all, reach it from Filebeat and hyperi-agent alone, because those name the file.

A record goes to the first source that matches it. Put an entry for one channel or dataset ahead of `windows-forwarded` and `linux-endpoint` in the ingest order.

`tests/test_catalogue_matches.py` runs a record of each kind through every shipped Windows, Linux and macOS match.

`tests/test_catalogue.py` checks the format, and `make validate` builds every body as dfe-engine's `SourceWriteRequest`.
