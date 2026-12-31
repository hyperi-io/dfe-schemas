# Changelog

Rendered by CI and committed back at the end of a release -- do not edit by
hand. Release notes also appear on the GitHub Releases page, one per tag.

## [0.2.40](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.39...v0.2.40) (2026-12-31)

### What's Changed
* fix(roles): let the hunt runner read the server's memory limit by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/172
* fix(licensing): ship every licence file in the wheel by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/173
* fix(tests): accept the compliance variant input by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/174
* chore(elastic-variants): sync from dfe-transform-elastic by @hypersec-ci-bot[bot] in https://github.com/hyperi-io/dfe-schemas/pull/166

### New Contributors
* @hypersec-ci-bot[bot] made their first contribution in https://github.com/hyperi-io/dfe-schemas/pull/166

## [0.2.39](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.38...v0.2.39) (2026-12-29)

### What's Changed
* docs: say the manifest lists core objects alone by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/170
* fix: keep a hunt alert that wasn't delivered on its run by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/171

## [0.2.38](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.37...v0.2.38) (2026-12-29)

### What's Changed
* fix: add the compliance table schemas by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/169

## [0.2.37](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.36...v0.2.37) (2026-12-28)

### What's Changed
* fix(schemas): add schemas and route endpoint logs from any shipper by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/167
* fix(schemas): leave the received time out of the detections table by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/168

## [0.2.36](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.35...v0.2.36) (2026-12-26)

### What's Changed
* fix: say which events each Sigma log source means by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/165

## [0.2.35](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.34...v0.2.35) (2026-12-26)

### What's Changed
* fix: drop the topic permissions block by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/156
* docs: align docs/ with code and consuming repos by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/157
* fix(test): test against ClickHouse 26.8 by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/155
* fix: omit the default codec from alias columns by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/158
* fix: reject keys and columns a schema can't use, match docs to code by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/159
* docs: put the licence badge before the Python badge by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/160
* fix: say how a Sigma rule's fields are renamed by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/161
* fix: correct Sigma field names and key checks by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/162
* fix: strip dataset prefixes from CIM field names by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/163
* fix: map the rest of the CIM names, correct the schema pages by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/164

## [0.2.34](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.33...v0.2.34) (2026-12-22)

### What's Changed
* fix(docs): set the house diagram frontmatter by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/145
* fix(clickhouse): keep fresh JSON table parts Compact by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/147
* fix(ci): check out dfe-engine with an App token by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/149
* fix(ci): grant id-token write for release signing by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/148
* fix(ci): read private sibling repos with the CI tools App by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/150
* fix(deps): move to Python 3.15 by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/151
* fix(ci): pick the schema validation runner from the org map by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/153
* fix(deps): update astral-sh/setup-uv action to v10.4.2 by @renovate[bot] in https://github.com/hyperi-io/dfe-schemas/pull/146
* fix(docs): clear the diagram-check and ty quality warnings by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/154

## [0.2.33](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.32...v0.2.33) (2026-11-27)

### What's Changed
* docs(roles): say merge_tree_settings has the columns of system.settings by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/132
* docs(diagrams): apply the house diagram style by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/133
* docs(architecture): reshape the architecture page and split its parts by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/134
* chore(ci): drop the unread license key by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/135
* fix(common-header): publish 1.0.4 with the event-time directive by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/136
* fix(ci): default main releases to candidates by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/137
* fix(catalogue): add EdgeStream Hub syslog by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/138
* fix(render): list known directives and reject unknown ones by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/141
* fix(meta): add Telegraf metric meta schema by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/142
* fix(meta): read the ECS syslog fields in meta/syslog by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/143
* fix(hunt_run): store a fire's error, duration and cost by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/144
* fix(catalogue): add NetFlow and sFlow sources by @catinspace-au in https://github.com/hyperi-io/dfe-schemas/pull/139

## [0.2.32](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.31...v0.2.32) (2026-11-16)

### Bug Fixes

* **manifest:** clarify changed view SELECT handling ([#130](https://github.com/hyperi-io/dfe-schemas/issues/130)) ([c14ceea](https://github.com/hyperi-io/dfe-schemas/commit/c14ceea436f77ff8d1185e2fc9ca956ebfe855fe))
* **roles:** grant the MergeTree settings tables HyperDX reads ([#131](https://github.com/hyperi-io/dfe-schemas/issues/131)) ([39ce638](https://github.com/hyperi-io/dfe-schemas/commit/39ce638f109d8a2f60ede2f354fdbe2aa9f084f5))

## [0.2.31](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.30...v0.2.31) (2026-11-16)

### Bug Fixes

* **query_log_archive:** cpu time and cpu wait per query ([3ca773d](https://github.com/hyperi-io/dfe-schemas/commit/3ca773d132a8321d1518ec383bca50839d4e690f)), closes [#70063](https://github.com/hyperi-io/dfe-schemas/issues/70063)

## [0.2.30](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.29...v0.2.30) (2026-11-16)

### Bug Fixes

* **hunt_state:** record when the runner auto-disabled a hunt and why ([b00fd9f](https://github.com/hyperi-io/dfe-schemas/commit/b00fd9f080d07afc70660c5d829c8d89b1808682))
* **registries:** label the cardinality values ([c622977](https://github.com/hyperi-io/dfe-schemas/commit/c62297777e7b76612987bfaf29de33580475b9fb))
* **registries:** limit lowcardinality to string and text ([#124](https://github.com/hyperi-io/dfe-schemas/issues/124)) ([ec8ebc5](https://github.com/hyperi-io/dfe-schemas/commit/ec8ebc549a866ec76061b559d638b573e0e8a7c1)), closes [#123](https://github.com/hyperi-io/dfe-schemas/issues/123)

## [0.2.29](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.28...v0.2.29) (2026-11-11)

### Bug Fixes

* **meta:** derive generator types from the registry ([68b6173](https://github.com/hyperi-io/dfe-schemas/commit/68b6173ad6a92ea1e127e98c98baacb31574d5bf))
* **schemas:** render tables and indexes from one DDL catalogue ([46c09ff](https://github.com/hyperi-io/dfe-schemas/commit/46c09ff90470451de1bff2dfbeaec63fad2d8cb1))

## [0.2.28](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.27...v0.2.28) (2026-11-11)

### Bug Fixes

* **catalogue:** carry elastic detection markers as catalogue data ([ab35988](https://github.com/hyperi-io/dfe-schemas/commit/ab35988c93133b40dd30cf3b9152ea83cb261aff))
* **registries:** label the type vocabulary ([a95ddaf](https://github.com/hyperi-io/dfe-schemas/commit/a95ddaf91fd476e945b5805fe1b5a88a823f3808))
* **security:** enforce query caps with profile constraints ([dfb0ea4](https://github.com/hyperi-io/dfe-schemas/commit/dfb0ea40ca9c85cc16f3b9e10bf924d7677989cb))

## [0.2.27](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.26...v0.2.27) (2026-11-11)

### Bug Fixes

* **docs:** call the search component dfe-hyperdx ([b287331](https://github.com/hyperi-io/dfe-schemas/commit/b287331d816a9be6fe62410034ed3c730b2e2cdb))
* **meta:** add Spamhaus DROP and Feodo Tracker meta schemas ([ec5234a](https://github.com/hyperi-io/dfe-schemas/commit/ec5234a0382073c04a2381858e4942848e2cef9b))

## [0.2.26](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.25...v0.2.26) (2026-11-10)

### Bug Fixes

* **cloudtrail:** keep service hostnames in events ([#103](https://github.com/hyperi-io/dfe-schemas/issues/103)) ([611870a](https://github.com/hyperi-io/dfe-schemas/commit/611870accbb47858a0bb7706a53aae68a3d8560e))

## [0.2.25](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.24...v0.2.25) (2026-11-10)

### Bug Fixes

* **schema:** add the dlq table for dead-letter entries ([#104](https://github.com/hyperi-io/dfe-schemas/issues/104)) ([586cc2c](https://github.com/hyperi-io/dfe-schemas/commit/586cc2c71899b9ef5e2cf5085a0f06823d7600bb))

## [0.2.24](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.23...v0.2.24) (2026-11-10)

### Bug Fixes

* **deps:** update astral-sh/setup-uv action to v10.3.3 ([#101](https://github.com/hyperi-io/dfe-schemas/issues/101)) ([5b4b4dd](https://github.com/hyperi-io/dfe-schemas/commit/5b4b4dd73d78e6186817cd675847b1a3a4a0e8b0))
* **schema_lock:** drop the TTL that fails every schema lease read after an idle week ([4da52ce](https://github.com/hyperi-io/dfe-schemas/commit/4da52ce17d64b1c3faf2247782e404dfb5de6c34))

## [0.2.23](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.22...v0.2.23) (2026-11-04)

### Bug Fixes

* check catalogue intakes against the elastic variants ([#92](https://github.com/hyperi-io/dfe-schemas/issues/92)) ([1b5ca3d](https://github.com/hyperi-io/dfe-schemas/commit/1b5ca3d09227da677056bbe5e511cd699dc2bc8f))
* **roles:** let the hunt runner read system.replicas ([#100](https://github.com/hyperi-io/dfe-schemas/issues/100)) ([c72547b](https://github.com/hyperi-io/dfe-schemas/commit/c72547b7cdcc1fa569e6c6fb474355b6cddd5642))
* **schemas:** use the engine's DFE_ENGINE_ prefix ([#98](https://github.com/hyperi-io/dfe-schemas/issues/98)) ([416d865](https://github.com/hyperi-io/dfe-schemas/commit/416d8650918da26519267a3b784e2a1a28a7087f))

## [0.2.22](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.21...v0.2.22) (2026-11-01)

### Bug Fixes

* manual remediation of LLM auto fixes -- count usage right, revoke stale role grants ([#97](https://github.com/hyperi-io/dfe-schemas/issues/97)) ([87fe57b](https://github.com/hyperi-io/dfe-schemas/commit/87fe57b3336feec687aa2f4bf4548da769d31c1d))

## [0.2.21](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.20...v0.2.21) (2026-10-31)

### Bug Fixes

* map CloudWatch account, escape DDL comments ([#94](https://github.com/hyperi-io/dfe-schemas/issues/94)) ([fde37b4](https://github.com/hyperi-io/dfe-schemas/commit/fde37b47f7031374d338e35dc4c6a9fe545e87d8)), closes [hyperi-io/dfe-fetcher#88](https://github.com/hyperi-io/dfe-fetcher/issues/88)

## [0.2.20](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.19...v0.2.20) (2026-10-29)

### Bug Fixes

* drop the mechanical use_case from the ECS meta schema ([#91](https://github.com/hyperi-io/dfe-schemas/issues/91)) ([e154ba1](https://github.com/hyperi-io/dfe-schemas/commit/e154ba16c916d7e2917dfb78853a2ea235d09454))
* file the catalogue under tag folders ([#93](https://github.com/hyperi-io/dfe-schemas/issues/93)) ([5a47023](https://github.com/hyperi-io/dfe-schemas/commit/5a4702340e2315dce7bf4ac22726c6482caf5b02))
* refuse a per-column index key and drop the ignored one from _raw ([#90](https://github.com/hyperi-io/dfe-schemas/issues/90)) ([3b2570c](https://github.com/hyperi-io/dfe-schemas/commit/3b2570c0d4d3844d6ec07c6ded9d9a0a9039e924))

## [0.2.19](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.18...v0.2.19) (2026-10-28)

### Bug Fixes

* list azure-identity-protection as a beats-only source ([#89](https://github.com/hyperi-io/dfe-schemas/issues/89)) ([8313739](https://github.com/hyperi-io/dfe-schemas/commit/8313739cba1fb17910d8d0e593ec2cc0aaa2d59e))
* read OTLP service name and host name from the resource attributes ([#88](https://github.com/hyperi-io/dfe-schemas/issues/88)) ([6b5640e](https://github.com/hyperi-io/dfe-schemas/commit/6b5640e5b27a5e815d58d832e06af7219ba719d0))
* read the OTLP keys dfe-receiver writes, and map the Entra directory audit fields ([#86](https://github.com/hyperi-io/dfe-schemas/issues/86)) ([a274c76](https://github.com/hyperi-io/dfe-schemas/commit/a274c761e2cade282f658b4c77c88ac4f04ad127))
* run the tests in parallel ([#87](https://github.com/hyperi-io/dfe-schemas/issues/87)) ([7369012](https://github.com/hyperi-io/dfe-schemas/commit/736901291902e3d35507289543a66f3cfc09d728))

## [0.2.18](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.17...v0.2.18) (2026-10-22)

### Bug Fixes

* ship the source catalogue as source bodies ([#79](https://github.com/hyperi-io/dfe-schemas/issues/79)) ([b42e1f9](https://github.com/hyperi-io/dfe-schemas/commit/b42e1f936f71c17db9babf4d95affe22593ec296))

## [0.2.17](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.16...v0.2.17) (2026-10-21)

### Bug Fixes

* **deps:** update astral-sh/setup-uv action to v10 ([#76](https://github.com/hyperi-io/dfe-schemas/issues/76)) ([0e34309](https://github.com/hyperi-io/dfe-schemas/commit/0e34309449d5dafa32c8109a3e7bf0a8f4150f24))
* read the tenant from _org_id and ship the compatibility profiles ([#78](https://github.com/hyperi-io/dfe-schemas/issues/78)) ([03b2c73](https://github.com/hyperi-io/dfe-schemas/commit/03b2c73c81bf099441961f68b0a85d8d210777db))

## [0.2.16](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.15...v0.2.16) (2026-10-19)

### Bug Fixes

* add the usage rollup tables and views ([#77](https://github.com/hyperi-io/dfe-schemas/issues/77)) ([1902f18](https://github.com/hyperi-io/dfe-schemas/commit/1902f185c7929d4eb9f939ac9c20f5e8624b875b))

## [0.2.15](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.14...v0.2.15) (2026-10-18)

### Bug Fixes

* count each replica once in the cluster probe ([#75](https://github.com/hyperi-io/dfe-schemas/issues/75)) ([b97eec4](https://github.com/hyperi-io/dfe-schemas/commit/b97eec4620aa8c42cca3a819bc51fe87968cd15d))

## [0.2.14](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.13...v0.2.14) (2026-10-18)

### Bug Fixes

* one DDL shape and a ClickHouse probe ([#74](https://github.com/hyperi-io/dfe-schemas/issues/74)) ([ea72fb0](https://github.com/hyperi-io/dfe-schemas/commit/ea72fb075bdea5e3c91baeb314d88b2c352da830))

## [0.2.13](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.12...v0.2.13) (2026-10-17)

### Bug Fixes

* **deps:** update actions/create-github-app-token action to v3.3.0 ([#70](https://github.com/hyperi-io/dfe-schemas/issues/70)) ([884c8e2](https://github.com/hyperi-io/dfe-schemas/commit/884c8e249a4a40466f75aabe1daec3bb61ae83e6))
* **security:** give each app its own CH role ([#73](https://github.com/hyperi-io/dfe-schemas/issues/73)) ([64316d9](https://github.com/hyperi-io/dfe-schemas/commit/64316d979a99d5f48e9171c0aff6595fc7269387))

## [0.2.12](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.11...v0.2.12) (2026-10-16)

### Bug Fixes

* system views measure the data database ([#72](https://github.com/hyperi-io/dfe-schemas/issues/72)) ([95a28bd](https://github.com/hyperi-io/dfe-schemas/commit/95a28bdb06d2649902593dd8e3bc189cc0b79a01))

## [0.2.11](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.10...v0.2.11) (2026-10-13)

### Bug Fixes

* promote data_stream.dataset in meta/beats/filebeat ([#69](https://github.com/hyperi-io/dfe-schemas/issues/69)) ([a0d62e0](https://github.com/hyperi-io/dfe-schemas/commit/a0d62e08b1654b5b5ef0b487cf8a5dd3428c179c))

## [0.2.10](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.9...v0.2.10) (2026-10-12)

### Bug Fixes

* cap the dynamic subcolumns a JSON table's merge writes ([#66](https://github.com/hyperi-io/dfe-schemas/issues/66)) ([1861555](https://github.com/hyperi-io/dfe-schemas/commit/186155502e30306f42ded558df2658d27bc625ad))

## [0.2.9](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.8...v0.2.9) (2026-10-06)

### Bug Fixes

* **ci:** rename the publish key to release, which is what hyperi-ci reads ([#42](https://github.com/hyperi-io/dfe-schemas/issues/42)) ([df58666](https://github.com/hyperi-io/dfe-schemas/commit/df586660a5a8276d4acf65f74e5e93d9c63c6fbe))
* clear the ruff S, ruff D and vulture findings on the package source ([#52](https://github.com/hyperi-io/dfe-schemas/issues/52)) ([5db7eb3](https://github.com/hyperi-io/dfe-schemas/commit/5db7eb3f27adea74737a0209eb1f0175e7d1b7e8))
* give the hunt runner a ClickHouse user of its own ([#54](https://github.com/hyperi-io/dfe-schemas/issues/54)) ([9f39032](https://github.com/hyperi-io/dfe-schemas/commit/9f39032440de3aaa2465708c603075d37847171f))
* keep ruff and ty out of .worktrees ([#62](https://github.com/hyperi-io/dfe-schemas/issues/62)) ([3d6428e](https://github.com/hyperi-io/dfe-schemas/commit/3d6428e8aabd130d7dcd07730065fa0c0bcca641))
* mark [@generated](https://github.com/generated) and [@config](https://github.com/config) as loader-descriptive, not parsed ([#51](https://github.com/hyperi-io/dfe-schemas/issues/51)) ([3212d18](https://github.com/hyperi-io/dfe-schemas/commit/3212d18528642d0dee12a36d94cdcac5ba2ec987))
* **meta:** add four Beats meta and hunt schemas ([#58](https://github.com/hyperi-io/dfe-schemas/issues/58)) ([462dba8](https://github.com/hyperi-io/dfe-schemas/commit/462dba8d207514a1563c713cb1270de3ed1a4885))
* **meta:** add the ECS 9.5.0 vocabulary as a pre-shipped meta schema ([fccd354](https://github.com/hyperi-io/dfe-schemas/commit/fccd3549cf117d0f1504ee31f77af17613366316))
* **meta:** add the missing cloud fetcher metas ([#56](https://github.com/hyperi-io/dfe-schemas/issues/56)) ([75b51ac](https://github.com/hyperi-io/dfe-schemas/commit/75b51ac6c83c50e8931b30ba70bf438523ef2cc5))
* **meta:** add winlogbeat meta and hunt schemas ([#48](https://github.com/hyperi-io/dfe-schemas/issues/48)) ([6bf2d86](https://github.com/hyperi-io/dfe-schemas/commit/6bf2d86fe917a6effc17725f86f697385cc0e4d1))
* **meta:** declare cardinality in the cloud metas ([#57](https://github.com/hyperi-io/dfe-schemas/issues/57)) ([32b9a75](https://github.com/hyperi-io/dfe-schemas/commit/32b9a75e8c6a7b2921d636e3f0ecc0728256983d))
* **meta:** fit four schemas to the rows DFE lands ([#60](https://github.com/hyperi-io/dfe-schemas/issues/60)) ([6633db4](https://github.com/hyperi-io/dfe-schemas/commit/6633db479c1f3bc271d5166f50151158428692c8)), closes [#55](https://github.com/hyperi-io/dfe-schemas/issues/55)
* point the field maps at real ECS columns ([#63](https://github.com/hyperi-io/dfe-schemas/issues/63)) ([c7428dc](https://github.com/hyperi-io/dfe-schemas/commit/c7428dc6dc3ba01a440a84cda11e43ed23580d1a))
* raise the Python floor to 3.14 ([#32](https://github.com/hyperi-io/dfe-schemas/issues/32)) ([74adcfd](https://github.com/hyperi-io/dfe-schemas/commit/74adcfd8601f7f94d8decc3005d86710a1313ee9))
* **render:** fail on an index use case nothing can render ([da528f0](https://github.com/hyperi-io/dfe-schemas/commit/da528f0f83b973a6d8c51c918c044b5407467951))
* say why dfe-schemas names its own coverage source ([#53](https://github.com/hyperi-io/dfe-schemas/issues/53)) ([a06aa4a](https://github.com/hyperi-io/dfe-schemas/commit/a06aa4a334817641387807f063ec1fd1f8c12eeb)), closes [#52](https://github.com/hyperi-io/dfe-schemas/issues/52)
* **schema:** declare a column's cardinality once, not in two places ([59ad28b](https://github.com/hyperi-io/dfe-schemas/commit/59ad28b13eb4ef36469ad99aca903d56a58a0884))
* **schemas:** ship the filebeat hunt schema, and validate derived schemas at all ([#47](https://github.com/hyperi-io/dfe-schemas/issues/47)) ([1de4218](https://github.com/hyperi-io/dfe-schemas/commit/1de421806dd90eba811509678339a097e617185b))
* **schemas:** ship the generated Elastic integration schemas ([#55](https://github.com/hyperi-io/dfe-schemas/issues/55)) ([672ab11](https://github.com/hyperi-io/dfe-schemas/commit/672ab11a14de372d3baa4a57a358af42cf69dca3))
* stop documenting [@captured](https://github.com/captured) as a loader directive ([#50](https://github.com/hyperi-io/dfe-schemas/issues/50)) ([2460a9d](https://github.com/hyperi-io/dfe-schemas/commit/2460a9dd3aac23a3517f1dcf7cd46e85e0163455))
* **validate:** parse a derived schema's base once per run ([#59](https://github.com/hyperi-io/dfe-schemas/issues/59)) ([fa2d1cb](https://github.com/hyperi-io/dfe-schemas/commit/fa2d1cb9f6593984d248277fce15f821a9c78089))

## [0.2.8](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.7...v0.2.8) (2026-09-21)

### Bug Fixes

* **docs:** add the README Context section and an architecture doc ([#38](https://github.com/hyperi-io/dfe-schemas/issues/38)) ([f7e4d14](https://github.com/hyperi-io/dfe-schemas/commit/f7e4d1419d1bcb0dd0c7c2f73497eab8d21ab754)), closes [#32](https://github.com/hyperi-io/dfe-schemas/issues/32)
* **make:** default PY to uv run python ([6c79570](https://github.com/hyperi-io/dfe-schemas/commit/6c795704f342a82d246039e18add68d52a5b98f6)), closes [#25](https://github.com/hyperi-io/dfe-schemas/issues/25)
* **schema:** name an index use case for the question, not the ClickHouse index ([#39](https://github.com/hyperi-io/dfe-schemas/issues/39)) ([c7ced12](https://github.com/hyperi-io/dfe-schemas/commit/c7ced120c8d4787031f2c3c72555850cf5e5c78e))

## [0.2.7](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.6...v0.2.7) (2026-09-17)

### Bug Fixes

* **header:** name the tokenizer ClickHouse actually has ([8934979](https://github.com/hyperi-io/dfe-schemas/commit/893497998a2674ae8f8a6a506fd7aaed91367ad5))
* **tests:** pass parametrize its argument names as a tuple ([754fdb8](https://github.com/hyperi-io/dfe-schemas/commit/754fdb82250b7a0b67bf0c74cb0f7816389da057))
* **topics:** the landing topic tiers where the deployment does ([1dd39b4](https://github.com/hyperi-io/dfe-schemas/commit/1dd39b4921d686124d16ab4d08a37d0695804549))

## [0.2.6](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.5...v0.2.6) (2026-09-16)

### Bug Fixes

* one apply manifest, and the package is the only schema source of truth ([cb091f5](https://github.com/hyperi-io/dfe-schemas/commit/cb091f504444320a80e6b0cd53a7067d493ba949))

## [0.2.5](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.4...v0.2.5) (2026-09-15)

### Bug Fixes

* **scripts:** an older engine skips the argument check ([c9e5810](https://github.com/hyperi-io/dfe-schemas/commit/c9e581068cf7af3998cc5aeed61c820ae07f1791))
* **scripts:** validate engine arguments on sources ([5f148cb](https://github.com/hyperi-io/dfe-schemas/commit/5f148cb720549df5719f3261f674811e0c4d094b))
* **sources:** main uses timeseries header 1.0.1 ([c8342b5](https://github.com/hyperi-io/dfe-schemas/commit/c8342b50fc8e4badfc6ac5550d64729d91d11bdb))

## [0.2.4](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.3...v0.2.4) (2026-09-15)

### Bug Fixes

* **registries:** schema allow-lists live here ([5bcd003](https://github.com/hyperi-io/dfe-schemas/commit/5bcd0030981a7daba1368b3561b5c33ffac161fe))

## [0.2.3](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.2...v0.2.3) (2026-09-14)

### Bug Fixes

* **meta:** add the runZero meta schemas and the snapshot envelope ([6d672c4](https://github.com/hyperi-io/dfe-schemas/commit/6d672c42b9c162eb9e05f24e0f18630500671605))

## [0.2.2](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.1...v0.2.2) (2026-09-11)

### Bug Fixes

* ship the landing source definition ([0ce2707](https://github.com/hyperi-io/dfe-schemas/commit/0ce2707ceb8d64faab45fe9986b547883688ee33))
* the core landing table is main ([2aaf05b](https://github.com/hyperi-io/dfe-schemas/commit/2aaf05bfa3ce7612bd72a9ef9f5fec84dcf42697))

## [0.2.1](https://github.com/hyperi-io/dfe-schemas/compare/v0.2.0...v0.2.1) (2026-09-08)

### Bug Fixes

* **tables:** time-series tables take the deployment default retention ([bcf64d2](https://github.com/hyperi-io/dfe-schemas/commit/bcf64d2264b136b08b10b5e02db70fc7e01e6038)), closes [#310](https://github.com/hyperi-io/dfe-schemas/issues/310)
