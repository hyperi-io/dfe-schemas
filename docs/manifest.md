# Manifest

`manifest.yaml` names the core objects a DFE deployment creates in the order it creates them. It is one part of [dfe-schemas](architecture.md).

| Fact | Value |
|---|---|
| Repo | `hyperi-io/dfe-schemas`, file `manifest.yaml` |
| Package | the `dfe-schemas` wheel on PyPI |
| Config | the `parameters` block |
| Endpoints | none, it is a file |
| Metrics | none. `make render` prints the objects it rendered, by kind |

`dfe_schemas.manifest.load_manifest` reads it. A deployment may add objects of its own in an overlay manifest, a directory named by `DFE_ENGINE_SCHEMAS_OVERLAY_DIR`, which can't redefine a core object.

```mermaid
---
config:
  theme: base
  look: neo
  fontFamily: Inter, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif
  flowchart:
    curve: linear
    nodeSpacing: 40
    rankSpacing: 64
    padding: 18
    wrappingWidth: 280
    htmlLabels: true
  elk:
    preset: modelOrder
    nodePlacementStrategy: BRANDES_KOEPF
    nodePlacementAlignment: BALANCED
  themeVariables:
    fontSize: 15px
    lineColor: "#64748B"
    primaryTextColor: "#0F172A"
    nodeBorder: "#334155"
    clusterBorder: "#0072B2"
    edgeLabelBackground: "#FFFFFF"
  themeCSS: >-
    p{margin:0}
    .node[data-look] rect,.node[data-look] path,.node[data-look] polygon,.node[data-look] .outer-path{filter:drop-shadow(0 1px 2px rgba(15,23,42,.10)) drop-shadow(0 6px 14px rgba(15,23,42,.10))}
    .node rect{rx:10px;ry:10px}
    .cluster rect{rx:16px;ry:16px}
    .node .label div{min-width:150px}
    .node.decision .label div{min-width:0}
    .cluster[data-look] rect{filter:none}
    .nodeLabel{line-height:1.35}
    .nodeLabel b{font-weight:600;font-size:15px;letter-spacing:-0.01em}
    .nodeLabel span{font-size:12.5px;font-weight:400;color:#334155}
    .cluster-label span.nodeLabel{display:inline-block;background:#FFFFFF;color:#0B2A3F;border:1.5px solid #0072B2;border-radius:999px;padding:2px 12px;font-size:11.5px;font-weight:700;letter-spacing:.09em;text-transform:uppercase}
    .flowchart-link{stroke-width:1.75px}
    .labelBkg{background:transparent!important}
    span.edgeLabel{display:inline-block;background:#FFFFFF!important;color:#1E293B;border:1px solid #94A3B8;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:500}
    span.edgeLabel p{background:transparent!important}
    span.edgeLabel:empty{display:none}
    .label-icon{width:20px;height:20px;vertical-align:-4px;margin-right:6px}
    .icon-shape path[stroke-width="0"][fill="none"]{fill:#FFFFFF;stroke:#FFFFFF;stroke-width:12px;stroke-linejoin:round}
    .icon-shape p{background:transparent!important;color:#0F172A}
    .ingest .label-icon{color:#0E8A7D}
    .xform .label-icon{color:#7B4FB0}
    .load .label-icon{color:#0072B2}
    .bus .label-icon{color:#A8517F}
    .store .label-icon{color:#00785A}
    .ui .label-icon{color:#D9480F}
    .ext .label-icon{color:#64748B}
---
flowchart TB
  accTitle: L4 Detail -- Manifest
  accDescr: The manifest holds parameters, databases and an ordered object list. Each object names a definition. The renderer reads both, and dfe-engine applies the objects in manifest order.
  subgraph mf["Manifest"]
    direction LR
    params("<b>Parameters</b><br/><span>values a deployment supplies</span>")
    dbs("<b>Databases</b><br/><span>addressed by key</span>")
    objs("<b>Objects</b><br/><span>the ordered list</span>")
    params ~~~ dbs ~~~ objs
  end
  subgraph next["Renders and applies"]
    direction LR
    defs[["<b>Definitions</b><br/><span>one file per object</span>"]]
    renderer("<b>Renderer</b><br/><span>checksummed statements</span>")
    engine("<b>dfe-engine</b><br/><span>applies in this order</span>")
    defs --> renderer --> engine
  end
  mf -->|defines, depends_on| next
  class params,dbs,objs part
  class defs,renderer part
  class engine control
  classDef ext fill:#F4F6F8,stroke:#94A3B8,stroke-width:1.5px,stroke-dasharray:5 4,color:#0F172A
  classDef ingest fill:#FFFFFF,stroke:#0E8A7D,stroke-width:3px,color:#0F172A
  classDef xform fill:#FFFFFF,stroke:#7B4FB0,stroke-width:3px,color:#0F172A
  classDef load fill:#FFFFFF,stroke:#0072B2,stroke-width:3px,color:#0F172A
  classDef bus fill:#FFFFFF,stroke:#A8517F,stroke-width:3px,color:#0F172A
  classDef store fill:#FFFFFF,stroke:#00785A,stroke-width:3px,color:#0F172A
  classDef ui fill:#FFFFFF,stroke:#D9480F,stroke-width:3px,color:#0F172A
  classDef decision fill:#FFFFFF,stroke:#9A6700,stroke-width:3px,color:#0F172A
  classDef error fill:#FFFFFF,stroke:#C2410C,stroke-width:3px,color:#0F172A
  classDef control fill:#FFFFFF,stroke:#334155,stroke-width:3px,color:#0F172A
  classDef part fill:#FFFFFF,stroke:#94A3B8,stroke-width:1.5px,color:#0F172A
  style mf fill:none,stroke:#0072B2,stroke-width:1.5px,stroke-dasharray:6 4
  style next fill:none,stroke:#0072B2,stroke-width:1.5px,stroke-dasharray:6 4
```

*Figure 1. L4 Detail -- Manifest.* Up: [L3 Components -- dfe-schemas](architecture.md). Down: none.

## How it works

1. dfe-engine loads the manifest at boot and applies it, then the overlay manifest if the deployment has one.
2. Each object's `defines` names its definition file, and its `database` names a declared key.
3. The renderer substitutes the parameters and renders the objects in list order.
4. dfe-engine applies them in that order, so a `depends_on` always names something already created.

## Interfaces

The top-level keys:

`manifest_version`: The format this file is written in. The reader rejects a version it doesn't know rather than guessing at the fields.

`parameters`: The deployment values the renderer substitutes: the data database, the default retention, Kafka tiered storage. Each names the dfe-engine setting that supplies it and its default. The ClickHouse platform is not one of them: it is probed from the server.

`databases`: The databases objects land in, by KEY. An entry takes `key` and one of `parameter` (the deployment supplies the name) or `name` (fixed). Any other key is rejected.

`objects`: The list.

`default_ttl_days: 0` gives a table no default retention.

A database is addressed by key rather than by name because a deployment can rename its data database. A literal would create the object, grant on it and query it in a database that deployment doesn't have.

## Object keys

Each entry under `objects` takes these keys and rejects any other:

`id`: Unique across the manifest. The reader rejects a repeated `id`. Two ids can still render one object name, where whichever applies second is ignored or overwrites the first. `make render` and the test suite reject that.

`kind`: `database`, `table`, `materialized_view`, `view`, `role` or `topic`.

`database`: The declared database key. A topic names none.

`defines`: The definition file, relative to the schemas root, without a suffix. `.yaml` for everything but a view, which is `.sql`.

`section` / `key`: Where inside `defines` the entry is, for the files that hold several: a role's section in `roles/clickhouse.yaml`, a topic's section in `topics/kafka.yaml`, a materialised view's name in a table file's `materialized_views`.

`header`: The common-header profile to compose, for a table with columns from one.

`compose`: A second definition composed over the header (or used alone), such as `hunts/results` for the detection table.

`additive`: On a table, whether a new column may be added to the live one automatically. A changed column type or codec, ORDER BY, PARTITION BY or TTL is drift either way and is left as it is, with two ways round it. A new default retention moves the TTL of each table that follows it and `dfe schema apply --allow-drift` applies a column type or TTL change.

`optional`: The apply may skip this object without failing the pass.

`depends_on`: Ids declared EARLIER in the list.

Row policies are not manifest objects. dfe-engine's reconciler writes a RESTRICTIVE policy on every live table that has `_org_id`. A tenant-reachable table without one gets a `USING 0` policy. It takes the policy name from `naming.row_policy` and the tenant setting from `tenant.setting` in `roles/clickhouse.yaml`. The predicate is the engine's: nothing reads the catalogue's `tenant.predicate`.

Per-source tables are not manifest objects either. The manifest is the set a deployment creates before anything streams. A source's table is created when that source is deployed, through the same table renderer.

## Adding an object

1. Write the definition: a table in exact ClickHouse types under `tables/<area>/<name>.yaml` or a view under `views/<name>.sql`.
2. Add an entry to `manifest.yaml`, after everything it depends on. It needs `id`, `kind`, `database`, `defines` and `additive`. Add `depends_on` where it has a dependency. A view, or a table with `reader_grant`, also depends on `role.query_reader`.
3. Run `make render` and `make test`.
4. Merge and cut a release so the wheel reaches PyPI. Raise the `dfe-schemas` floor in dfe-engine, relock and release it: the engine image ships the wheel its `uv.lock` pins.

Changing a table is another version entry, never an edit. Each version is a complete column snapshot and a published one is immutable.

## Scaling and failure

`depends_on` is checked against what precedes it, not against everything that exists. A view over a table declared after it is an apply that fails on a fresh cluster and succeeds on every re-run afterwards, so it breaks for whoever stands one up and nobody else.

`make render` (`scripts/render_manifest.py`) renders every object for both ClickHouse platforms and fails on:

- a duplicate `id` or a `depends_on` that is unknown or declared later
- two objects rendering to the same qualified name
- a definition that will not render on some platform, such as a refreshable materialised view with a `refresh` that is not an `EVERY` or `AFTER` schedule
- a table that stores rows with an engine that is not `Replicated*` or one that writes a Keeper path and replica into its engine
- a statement other than the self-hosted CREATE DATABASE that has `ON CLUSTER`
- a statement naming a `<database>.<object>` the manifest doesn't declare
- a checksum that differs between platforms

The checksum and the one engine form are on the [Renderer](renderer.md) page.

## Related

- [Definitions](definitions.md), [Renderer](renderer.md), [ClickHouse platforms](clickhouse-platform.md)
