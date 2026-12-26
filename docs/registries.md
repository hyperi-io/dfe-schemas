# Registries (`registries/`)

The fixed lists dfe-engine validates and renders against live in `registries/`, and nowhere else.

`engines.yaml` lists table engine variants a source may select. `arguments` is `none`, `optional` or `required` and `argument_hint` is what goes inside the parentheses. dfe-engine reads it to validate a source on save and to serve `GET /api/v1/sources/engines`, the console's engine list.

`types.yaml` lists column primitives and their ClickHouse type, codec and nullability. It also has the use-case, attribute and `ch_override` rules and the labels and override options a schema form offers. dfe-engine reads it to validate columns and to serve the schema form's vocabulary. The renderer reads it for DDL.

`ddl.yaml` is the DDL catalogue: table defaults (index granularity, partition column and functions) and the index each use case renders. The renderer reads it.

`field-maps/<standard>/_default.yaml` lists the default field map for each view standard: `cim`, `ecs`, `ocsf` and `sigma`. dfe-engine seeds its field-map store from it. [The `sigma` block](#sigma-field-names) says how a Sigma rule's fields are renamed.

`catalogue-tags.yaml` lists the [catalogue](catalogue.md)'s folders, with the name and description the console shows. dfe-engine serves it at `GET /api/v1/sources/catalogue-tags`.

`elastic-variants.yaml` lists every variant dfe-transform-elastic registers, with the intakes each accepts. `tests/test_catalogue.py` checks the catalogue's elastic entries against it.

`make validate` checks every `engines.yaml` entry and loads `types.yaml` through dfe-engine's registry. `make test` checks the rest.

## Sigma field names

The `sigma` block in the `cim`, `ecs` and `sigma` maps says how a Sigma rule's fields are renamed so a hunt reads the names the source holds. OCSF has no such block so a hunt from a Sigma rule on an OCSF source is rejected. The block is keyed by the rule's `product`. A product with no entry takes `"*"` and so does a rule that names no product. The `ecs` map has no `"*"` and rejects both. An empty list keeps the rule's names.

Steps apply in order. A renaming step is one of three things:

- The name of a mapping an installed pySigma package holds, such as `ecs_windows`.
- A `fields` table, with an optional `category` or `service` that limits it to those rules. A target is a field name, `process.args[1]` for one item of a list (counted from 0) or a list of names. A rule matches when any name in the list does.
- A `prefixes` table, limited the same way: the start of a name and what replaces it.

The CIM map takes the dataset off the names `splunk_cim` writes so `Processes.user` reads `user`. `splunk_cim` rejects a rule type it has no data model for.

The ECS map's `auditd` step fits the records of Elastic's `auditd` integration, which the auditd parser in dfe-transform-elastic also writes. The `auditd_manager` integration joins an event's records into one so rules that test a single record's `type` don't match its data.

A `values` table, limited the same way, is for a field whose values the events hold under other words. It maps each value a rule writes to the one the events hold, and applies before any rename. A rule testing any other value is rejected. The `sigma` map and the `ecs` steps for Linux and macOS read Sysmon's `Initiated` as `egress` or `ingress` with one. The `ecs_windows` mapping does that itself.

```yaml
- values: {Initiated: {"true": egress, "false": ingress}}
```

The same step takes `refused`: a field, and the texts its values never hold. A rule looking for one of them is rejected, and an empty text is every value. The `ecs` map refuses a `DWORD` or `QWORD` in `Details`, a domain in `User` or `ParentUser` and both `IsIpv6` fields.

## Sigma log sources

A product's list in the `sigma` block can also hold a `log_sources` step, which renames nothing. It says which of a source's events each Sigma log source means, and dfe-engine ANDs that test into the compiled rule.

Each entry has a `category`, a `service` or both, and `where`, a list of alternatives. An alternative maps a field to one value or a list of values. An event matches when every field of any one alternative does, and an empty `where` matches every event.

```yaml
- log_sources:
    - category: process_creation
      where:
        - {winlog.channel: Microsoft-Windows-Sysmon/Operational, event.code: 1}
        - {winlog.channel: Security, event.code: 4688}
```

A rule naming a category and a service uses the entry holding both, and otherwise needs an entry for each. A rule is rejected when its log source has no entry, or when the source lacks a field the entry tests. A source's Sigma view can add or replace entries. The `cim` map lists none, so a CIM source declares its own.

## Index entries in `ddl.yaml`

An entry in `ddl.yaml` renders as `INDEX <name> <expression> TYPE <type> GRANULARITY <n>`. `expression` defaults to `{col}` (the backticked column). `suffix` is appended to the index name for a use case that needs two indexes. `{dims}` in `type` is the use case's argument, as in `similarity_search(768)`. `indexes` is a list or `by_cardinality` with a list each for `low`, `high` and `unknown`. An entry's `when_nullable` gives the type and granularity for a Nullable column, because `set(0)` prunes nothing on a Nullable column.
