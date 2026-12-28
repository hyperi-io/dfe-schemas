# Contributing

This repository follows the [HyperI contributing guide](https://github.com/hyperi-io/.github/blob/main/.github/CONTRIBUTING.md).

## Versioning

This repo publishes the `dfe-schemas` wheel to PyPI, and semantic-release owns
its version. Land correctly-typed conventional commits and the CI derives the
bump - never hand-edit `CHANGELOG.md` or the version in `pyproject.toml`. The
tag follows [Semantic Versioning 2.0.0](https://semver.org/):

- MAJOR (X.0.0): breaking changes that require users to modify their code
- MINOR (0.X.0): new features that are backwards-compatible
- PATCH (0.0.X): bug fixes and minor improvements

Schema YAML files carry their own independent version trees, unrelated to the
package version - see [docs/meta-schema.md](docs/meta-schema.md).

## Context

### What this is

The schema and DDL source of truth for the DFE suite. It holds the core tables, views, TTLs, ClickHouse roles, grants and Kafka bootstrap topics. The renderer here also builds each source's table. It ships as the PyPI package `dfe-schemas`.

dfe-engine reads the trees out of the installed wheel. `DFE_ENGINE_SCHEMAS_DIR` replaces them with a whole tree or overrides the common-header profiles and registries a partial one holds. The package writes nothing to a database. dfe-engine applies what it renders. The platform probe reads system tables through a client the caller passes.

### Where things live

These paths are at the repo root. The wheel ships `manifest.yaml` and the definition trees under `dfe_schemas/data/`.

| Path | What it holds |
|------|---------------|
| `manifest.yaml` | The core objects, in dependency order |
| `dfe_schemas/` | The package: manifest reader, renderer, loader, platform probe, `sql/platform.sql` |
| `tables/`, `views/`, `roles/`, `topics/` | Definitions in exact ClickHouse types, SQL, the role catalogue, the Kafka policy |
| `common-header/`, `meta/`, `additional/`, `hunts/`, `dlq/` | Definitions in DFE primitives, mapped through `registries/types.yaml` |
| `derived/` | Select lists over a base meta schema, by package and data stream |
| `compat-profiles/` | Compatibility profiles, their JSON schema, and rows in the scalo.rules format |
| `sources/` | The core sources dfe-engine owns, such as `main` |
| `catalogue/` | Sources shipped ready to create, one `POST /sources` body per file |
| `registries/` | The allow-lists dfe-engine validates against, and the DDL catalogue every table renders from |
| `docs/architecture.md` | The parts, how they fit, and why it is built this way |

The package modules, by the part on [docs/architecture.md](docs/architecture.md) they belong to. Manifest is `manifest.py`. Renderer is `render.py`, `clickhouse.py`, `variants.py`, `ddl_catalogue.py`, `deploy_defaults.py` and `_directives.py`. Definitions are read by `loader.py`, `compat.py` and `topics.py`. `usage.py` holds the names the usage views' SQL is filled with.

| Module | What it owns |
|--------|--------------|
| `__init__.py` | `schemas_root()`, the one path resolution |
| `_directives.py` | The column comment directives the renderer accepts |
| `manifest.py` | Reads the manifest and rejects a bad one |
| `loader.py` | Version trees, the two ways to declare a column, composition, the type registry, `quote_ident` |
| `compat.py` | The compatibility profiles, each version handed out as a scalo.rules rule set |
| `clickhouse.py` | The platform probe, the Keeper check and the one `ENGINE` form |
| `variants.py` | Picks one platform's block out of `sql/platform.sql`, knowing nothing of ClickHouse |
| `ddl_catalogue.py` | Reads `registries/ddl.yaml`: the table defaults and the index each use case renders |
| `render.py` | One object to statements, for one platform, with a checksum, and the one-DDL gate |
| `topics.py` | The Kafka naming rule, defaults and bootstrap set |
| `usage.py` | The names the usage views read and write, filled into their SQL |
| `deploy_defaults.py` | The settings a table with a JSON column carries |

### Commands that prove a change

```bash
make render      # every object, every platform -- needs only this package
make test        # the pytest suite
make validate PY=../dfe-engine/.venv/bin/python   # the meta schemas
hyperi-ci check  # the quality gate CI runs
```

`make render` needs nothing but this package, and prints the objects it rendered
by kind for both platforms. Coverage is gated by `fail_under` in `pyproject.toml`.

`make test` also starts ClickHouse in docker for three test files. `tests/test_usage_rollup.py` applies the whole manifest and checks the usage numbers. `tests/test_index_pruning.py` checks each documented query prunes. `tests/test_endpoint_schemas.py` loads rows into the endpoint tables. Without docker those tests skip, and in CI they fail instead.

`make validate` is the only step needing another repo, which is why it runs from
`validate-schemas.yml` and not `ci.yml`. The reason is under
[Why it's built this way](docs/architecture.md#why-its-built-this-way).

### What tends to bite

Each row is a mistake, the fix and what it costs.

| Don't | Do | Why |
|-------|----|-----|
| Trust `make render` to mean an index string is valid | Run `tests/test_tokenizers.py` | The renderer takes any tokenizer name. The test has a `VALID` list from `system.tokenizers`: refresh it with the ClickHouse version |
| Edit a published version entry | Add a new entry, as a complete snapshot | An edit changes what a pinned consumer resolves. Review is the only check outside generated meta schemas and `topics/kafka.yaml` |
| Merge a table and expect a deployment to get it | Release the wheel, raise the floor in dfe-engine, relock, release the engine | The engine image ships the wheel its lock pins and nothing reads this repo directly |
| Wrap an `ORDER BY` key in `Nullable` | Leave it bare or mark it `not_null` | A key built from columns is rejected if Nullable. A raw `order_by` isn't checked |
| Point `PY` at a bare `python` | Leave it at `uv run python` or name an interpreter with dfe-engine installed | A bare `python` is absent on a stock Linux box |

The invariants below are checks, not conventions.

- A duplicate object id is rejected and `make render` rejects two objects that render one name.
- A dependency that is unknown or declared later is rejected. A view over a table that doesn't exist yet fails on a fresh cluster and succeeds on every re-run.
- A Nullable `ORDER BY` key built from columns is rejected rather than dropped. ClickHouse rejects one unless `allow_nullable_key` is on.
- A TTL over an absent column is rejected, because the table would keep every row forever. `ttl_only_drop_parts` is 1 when every TTL column appears in the partition expression, else 0: it waits for every row in a part to expire, so an unaligned table takes the row-level delete instead.
- A refreshable materialised view renders `APPEND` and an `EVERY` or `AFTER` schedule, and nothing else. Without `APPEND` each refresh swaps the target for its result and drops every day the source no longer holds. A `SETTINGS all_replicas = 1` would run every refresh on every replica, where the Replicated database hands each one to a single replica.
- A `${name}` placeholder in a view with no value in `dfe_schemas.usage.SQL_VALUES` is rejected. A name typed as a literal renders, so `tests/test_usage_render.py` checks the metric names.
- A role is created before its quota because ClickHouse rejects a quota naming a role that doesn't exist yet. A cluster that already has the role hides the mistake.
- In a CREATE TABLE the database, table, column and column-derived index names go through `quote_ident`. It rejects a backtick, quote, parenthesis, semicolon, backslash or whitespace, then wraps the name in backticks. A definition's raw clauses go in as written. They are listed under [Design considerations](docs/architecture.md#design-considerations).

Every ClickHouse statement rendered here can run twice. A topic renders a description for the checksum and a spec the caller applies.

- An edit reaches a live view, role, settings profile or quota, because each is replaced or altered.
- Taking `quota` or `settings` off a role leaves the live one in force. How to drop it is on the [ClickHouse roles](docs/roles.md#settings-profiles-and-caps) page.
- A database, table or materialised view renders as `CREATE ... IF NOT EXISTS`, which leaves a live one alone. What dfe-engine changes on a live table is under [Object keys](docs/manifest.md#object-keys). The JSON settings it realigns are on the [ClickHouse platforms](docs/clickhouse-platform.md) page.

### Where this sits

The edges below are the ones `dfe-infra/suite.yaml` declares (`dfe-stack suite --producer dfe-schemas`). `suite.yaml` declares no inbound edge, though dfe-transform-elastic's CI opens a PR here when `registries/elastic-variants.yaml` changes. That repo also builds its marker table from the catalogue in the release it pins. The package has one runtime dependency, `ruamel.yaml`.

| Repo | Kind | Mechanism, outbound |
|------|------|---------------------|
| dfe-engine | `python-dep`, potential | Declares `dfe-schemas` by range in `pyproject.toml`, below 1. The only applier |
| dfe-infra | `version-pin`, lockstep | `versions.yaml` records this wheel's version, tagged with the stack release |

dfe-deploy pins no dfe-schemas version: the wheel rides inside the engine image. `suite.yaml` leaves out `make validate`'s need for dfe-engine, because dfe-engine already depends on this package and the edge would make a cycle. `dfe_schemas/loader.py` lets everything else here load without dfe-engine. dfe-loader reads the deployed ClickHouse schema from `system.columns`, never this YAML.
