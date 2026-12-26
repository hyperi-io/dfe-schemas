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

The schema and DDL source of truth for the DFE suite - every table, view, TTL, ClickHouse role, grant and Kafka bootstrap topic, plus the renderer. It ships as the PyPI package `dfe-schemas`. dfe-engine reads the trees out of the installed wheel unless `DFE_ENGINE_SCHEMAS_DIR` points elsewhere. This repo writes nothing to a database: it supplies definitions and dfe-engine applies them. The platform probe reads system tables through a client the caller passes.

### Where things live

| Path | What it holds |
|------|---------------|
| `manifest.yaml` | Every object a deployment creates, in dependency order |
| `dfe_schemas/` | The package: manifest reader, renderer, loader, platform probe, `sql/platform.sql` |
| `tables/`, `views/`, `roles/`, `topics/` | Definitions in exact ClickHouse types, SQL, the role catalogue, the Kafka policy |
| `common-header/`, `meta/`, `additional/`, `hunts/`, `dlq/` | Definitions in DFE primitives, mapped through `registries/types.yaml` |
| `derived/` | Select lists over a base meta schema, by package and data stream |
| `compat-profiles/` | Compatibility profiles, their JSON schema, and rows in the scalo.rules format |
| `sources/` | The core sources dfe-engine owns, such as `main` |
| `catalogue/` | Sources shipped ready to create, one `POST /sources` body per file |
| `registries/` | The allow-lists dfe-engine validates against, and the DDL catalogue every table renders from |
| `docs/architecture.md` | The parts, how they fit, and why it is built this way |

The package modules, by the part on [docs/architecture.md](docs/architecture.md) they belong to. Manifest is `manifest.py`. Renderer is `render.py`, `clickhouse.py`, `variants.py`, `ddl_catalogue.py`, `deploy_defaults.py` and `_directives.py`. Definitions are read by `loader.py`, `compat.py`, `topics.py` and `usage.py`.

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

`make test` also starts ClickHouse in docker for `tests/test_usage_rollup.py`,
which applies the whole manifest and checks the usage numbers, and for
`tests/test_index_pruning.py`, which checks each documented query prunes.
Without docker those tests skip, and in CI they fail instead.

`make validate` is the only step needing another repo, which is why it runs from
`validate-schemas.yml` and not `ci.yml`
([docs/architecture.md](docs/architecture.md) has the reason).

### What tends to bite

| Don't | Do | Why |
|-------|----|-----|
| Trust `make render` to mean an index string is valid | Run `tests/test_tokenizers.py` | The renderer takes any tokenizer name. The test checks each against a list read off `system.tokenizers`, so read it again on a version bump |
| Edit a published version entry | Add a new entry, as a complete snapshot | Consumers pin versions independently, so an in-place edit changes what an already-pinned consumer resolves. `generate_meta_schemas.py` rejects it for a meta schema it generates, and review catches the rest |
| Merge a table and expect a deployment to get it | Release the wheel, raise the floor in dfe-engine, relock, release the engine | Nothing reads this repo directly. The engine image ships the wheel its lock pins, so the engine release is what puts an object in front of a deployment |
| Wrap an `ORDER BY` key in `Nullable` | Leave it bare, or mark it `not_null` | `_sorting_key` rejects a Nullable key rather than dropping it. A `Nullable(JSON)` column is fine on a current ClickHouse |
| Point `PY` at a bare `python` | Leave it at `uv run python`, or name an interpreter with dfe-engine installed | A bare `python` is absent on a stock Linux box |

The invariants below are checks, not conventions. Without each one, the failure looks like success.

- A duplicate object id is rejected: two definitions claiming one name means whichever applies second wins.
- A dependency that is unknown or declared later is rejected: a view over a table that doesn't exist yet fails on a fresh cluster and succeeds on every re-run, the worst failure a bootstrap can have.
- A Nullable `ORDER BY` key is rejected rather than dropped. ClickHouse rejects one unless `allow_nullable_key` is on.
- A TTL over an absent column is rejected, because the table would keep every row forever. `ttl_only_drop_parts` is 1 when every TTL column appears in the partition expression, else 0: it waits for every row in a part to expire, so an unaligned table takes the row-level delete instead.
- A refreshable materialised view renders `APPEND` and an `EVERY` or `AFTER` schedule, and nothing else. Without `APPEND` each refresh swaps the target for its result and drops every day the source no longer holds. A `SETTINGS all_replicas = 1` would run every refresh on every replica, where the Replicated database hands each one to a single replica.
- A `${name}` placeholder in a view with no value in `dfe_schemas.usage.SQL_VALUES` is rejected, so the names the usage views read can't drift from the ones the engine imports.
- A role is created before its quota, because ClickHouse rejects a quota naming a role that doesn't exist yet, and that shows up against a cluster where the role was not present.
- In a CREATE TABLE the database, table and column names, and the index names built from a column, go through `quote_ident`. It rejects a backtick, quote, parenthesis, semicolon, backslash or whitespace, because a backtick or semicolon ends the statement early and starts another one. The definition's raw clauses go in as written ([docs/architecture.md](docs/architecture.md#design-considerations) lists them).

Every rendered statement can run twice. An edit reaches a view, a role, a settings profile or a quota that exists, because those are replaced or altered. A table and a materialised view render as `CREATE ... IF NOT EXISTS`, which leaves one that exists alone. [docs/manifest.md](docs/manifest.md) says what dfe-engine changes on a live table.

### Where this sits

The edges below are the ones `dfe-infra/suite.yaml` declares (`dfe-stack suite --producer dfe-schemas`). Nothing in the suite feeds this repo: it declares no inbound edges and the package has one runtime dependency, `ruamel.yaml`.

| Repo | Kind | Mechanism, outbound |
|------|------|---------------------|
| dfe-engine | `python-dep`, potential | Declares `dfe-schemas` by range in `pyproject.toml`, below 1. The only applier |
| dfe-infra | `version-pin`, lockstep | `versions.yaml` records this wheel's version, tagged with the stack release |

dfe-deploy pins no dfe-schemas version: the wheel rides inside the engine image. `make validate` needing dfe-engine is deliberately not an edge: that cycle is why `dfe_schemas/loader.py` exists. dfe-loader reads the deployed ClickHouse schema from `system.columns`, never this YAML.
