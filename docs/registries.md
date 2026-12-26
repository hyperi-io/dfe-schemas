# Registries (`registries/`)

The fixed lists dfe-engine validates and renders against live in `registries/`, and nowhere else.

`engines.yaml` lists table engine variants a source may select. `arguments` is `none`, `optional` or `required`, and `argument_hint` is what goes inside the parentheses. dfe-engine reads it to validate a source on save and to serve `GET /api/v1/sources/engines`, the console's engine list.

`types.yaml` lists column primitives and their ClickHouse type, codec and nullability, plus use-case, attribute and `ch_override` rules, and the labels and override options a schema form offers. dfe-engine reads it to validate columns and to serve the schema form's vocabulary, and the renderer reads it for DDL.

`ddl.yaml` is the DDL catalogue: table defaults (index granularity, partition column and functions) and the index each use case renders. The renderer reads it.

`field-maps/<standard>/_default.yaml` lists the default field map for each view standard: `cim`, `ecs`, `ocsf` and `sigma`. dfe-engine seeds its field-map store from it.

Its `sigma` block says how a Sigma rule's fields are renamed to the standard's, so a hunt reads the names the source holds. It is keyed by the rule's `product`, with `"*"` for the products not listed. Each step is the name of a mapping an installed pySigma package holds, such as `ecs_windows`, or a `fields` table with an optional `category` or `service`. Steps apply in order. An empty list keeps the rule's names, and a product with no entry is rejected.

`catalogue-tags.yaml` lists the [catalogue](catalogue.md)'s folders, with the name and description the console shows. dfe-engine serves it at `GET /api/v1/sources/catalogue-tags`.

`elastic-variants.yaml` lists every variant dfe-transform-elastic registers, with the intakes each accepts. `tests/test_catalogue.py` checks the catalogue's elastic entries against it.

`make validate` checks every `engines.yaml` entry and loads `types.yaml` through dfe-engine's registry. `make test` checks the rest.

An entry in `ddl.yaml` renders as `INDEX <name> <expression> TYPE <type> GRANULARITY <n>`. `expression` defaults to `{col}`, the backticked column, `suffix` is appended to the index name for a use case that needs two indexes, and `{dims}` in `type` is the use case's argument, as in `similarity_search(768)`. `indexes` is a list, or `by_cardinality` with a list each for `low`, `high` and `unknown`. An entry's `when_nullable` gives the type and granularity for a Nullable column, because `set(0)` prunes nothing on a Nullable column.
