# F01 local Hermes + CodeGraph diagnostic

Status: first local native tool proof, NOT full F01 acceptance. Stacked on architecture review 77df93c04fa69fdbcbdf2c5b8143962911dd8398. No model invocation, credentials, cluster deployment or change to legacy ACE. No claim of independent reviewer, G02 completion or measured token savings.

## Observed artifacts

- Hermes source checkout 9527545eb284651cfa73297a1893a90a905c0d7c, existing prepared Python 3.14.10 environment. Dependency lock/reproducible Nix environment for New ACE still to qualify.
- Official [CodeGraph v1.6.7 Linux x64 release](https://github.com/colbymchenry/codegraph/releases/tag/v1.6.7), archive SHA-256 `55910bef8053997c5ffd0224e87d6543a498f0ad7ac320458fb33df662217a16`, verified against GitHub release asset digest. Bundled Node v24.22.1, launcher SHA-256 `8b1aead316bcbeb8797f57239d304e3b12e7368319621a67c6611cf749300703`. Observed npm metadata for version 1.6.7 reports gitHead 1dd70eb2f9987e2110f8962557f467f6107a94ae; do not identify archive with previously inspected source 6b9839f or old diagnostic binary 1.5.0 without further provenance. Release package and upstream source declare MIT; release-level dependency inventory still pending.
- Disposable copy of [Gin at be25bc2](https://github.com/gin-gonic/gin/tree/be25bc22a6b1ac7a4567a049627923f00004909d), unchanged tracked source after first run. Original seven-question benchmark Gin prompt. Native CodeGraph installer configuration contract, explicit local cwd and project path; no platform toolset allowlist change. No extra MCP server or graph implementation.

## Repeat the local probe

With the verified upstream archive extracted into an isolated location and an existing pinned Hermes source checkout and prepared Python environment, set CODEGRAPH to its bin/codegraph launcher, WORKSPACE to an authorized disposable Gin checkout at the pinned revision, HERMES_SRC to the pinned Hermes source and HERMES_PYTHON to its prepared interpreter. Do not copy real profile credentials. The command below indexes only the disposable checkout and the probe uses a temporary HOME/HERMES_HOME, disables CodeGraph telemetry, and does not instantiate a model client or invoke inference.

```sh
CODEGRAPH_TELEMETRY=0 "$CODEGRAPH" init --yes --local-only "$WORKSPACE"
PYTHONPATH="$HERMES_SRC" "$HERMES_PYTHON" scripts/probe-native-codegraph.py \
  --codegraph "$CODEGRAPH" --workspace "$WORKSPACE"
sh scripts/verify-pr.sh
```

The Python diagnostic calls Hermes's original discovery and registry dispatch; it is not a production wrapper, scheduler or a test-only agent patch. It verifies the returned line-numbered snippets against source and requires ordinary native tool schemas. It does not certify byte-exact retention, concurrency freshness or whole-graph completeness. A scoped project path is configuration, not a sandbox: native explore supports projectPath overrides, so untrusted task containment and path escape denial require real platform/CE qualification in F01/F02. Do not expose this profile to untrusted agents as a security boundary.

## Observed results

| Measurement | First | Repeat via committed probe |
| --- | ---: | ---: |
| Initial indexing (110 files, 2669 nodes, 8074 edges) | 2.0 s | warm |
| Native MCP discovery | 1.864 s | 1.528 s |
| Actual original explore tool call | 0.557 s | 0.482 s |
| Result JSON bytes | 14665 | 14665 |
| Exact matching displayed source lines | 326/326 | 326/326 |
| Native read/search/terminal/patch/write schemas | present | present |
| Model calls | 0 | 0 |

Files: gin.go, ginS/gins.go, routergroup.go, tree.go. Independent direct source-line comparison passed; not an independent LLM response-quality judgment. Missing Nous authentication warnings in tool enumeration were expected with the isolated empty profile; no provider inference attempted. No token usage or quality savings claim. No p95 claim from two samples.

TDD configuration test: RED (missing profile), GREEN (one test executed); ordinary scoped offline command took about 0.055 s in this environment. This is not yet the complete deterministic PR gate. CodeGraph telemetry disabled. No install script executed.

## Remaining F01 / related qualification

Nix/uv pins, current dirty-tree and generation/race/cancel checks, scoped path and exact-byte evidence contracts, actual model-selected invocation and token receipts under existing authorized route, and F02 task boundary. Actual provider/agent evaluation, independent BUILD/ARCH/SEC/PLAN gates and formal F01 acceptance remain NOT-RUN. Keep F01 unchecked in canonical tasks. No fresh matched baseline yet; historical version/model/runtime changes prohibit reusing old numbers as current treatment evidence.

## Same-metadata dirty edit diagnostic

After infrastructure consolidation, the original Hermes native MCP server was exercised in a disposable one-file Go repository. Replace both `alphaValue` and `alpha_value` with equal-length alternatives, restore mtime, leave HEAD and size unchanged, then query the new symbol on the same live server. Two runs returned the new displayed source on the first subsequent call (0.167 s and 0.152 s; initial calls 0.675 s and 0.567 s). The old literal was absent. Reproduce with `PYTHONPATH="$HERMES_SRC" "$HERMES_PYTHON" scripts/probe-codegraph-freshness.py --codegraph "$CODEGRAPH"`. The script creates its own fixture and isolated profile; no real source edits or model calls. This proves displayed source freshness in this narrow case, not full index edge correctness, concurrent worktree isolation or cancellation guarantees. F01 remains unchecked.

## Real matched Gin diagnostic (2026-12-13)

Two paired runs completed through actual Harbor, shared OAuth, native Hermes and the original CodeGraph stdio transport. The [sanitized evidence record](../research/evidence/new-ace-gin-pilot-2026-12-13.json) pins images, source, prompts, model, round counts and receipt hashes. Original prompt: Native 4,691 vs CodeGraph 14,616 tokens (+211.6% overhead); Native did not inspect source. Separate source-grounded prompt: 49,234 vs 33,873 (31.2% fewer tokens), 5 vs 3 rounds and 9 vs 5 tools. Both Native answers misstated the effect of returning without `Context.Next()`; the actual loop continues unless aborted. CodeGraph answers avoid this error. Integrity checks passed, but no independent quality score or physical-send reconciliation. No MVP acceptance or production savings claim from one pair per variant.

Native `maxFiles` reduction was tested with the observed original model query; three files increased output, two omitted the `Next` implementation. Do not adopt that limit. Source-grounded treatment called Explore three times plus native search/read; 45 of 693 displayed source rows repeated verbatim from earlier Explore calls. Investigate duplicate retrieval and native context management on additional cases before introducing changes. The clean BuildKit Runner also completed all embedded tests and was imported locally; the measured runs used a separately identified diagnostic image with exact New ACE payload and verified pinned legacy native dependency layers.


## Post-refactor Gin regression (2026-12-14)

The clean pinned BuildKit Runner at New ACE revision
`1fc2ce6e89f1259bffa47c734f4d70cf00fe0bd1` ran two matched Gin diagnostic pairs.
In the first pair (`source-grounded-regression`, [release evidence](../research/evidence/new-ace-gin-regression-2026-12-14.json)),
observed total token expenditure was 39.19% lower on the CodeGraph arm, but
**both arms failed independent semantic review** (`semanticVerdict: "FAIL"`,
`acceptedTaskSavingsPercent: null`; both misstated `Context.Next()` behavior):

| Metric (`source-grounded-regression`, both FAIL) | Native Hermes | New ACE + CodeGraph |
| --- | ---: | ---: |
| Total tokens | 49,401 | 30,039 |
| Uncached input tokens | 15,556 | 15,015 |
| Cached input tokens | 32,927 | 14,473 |
| Output tokens | 918 | 551 |
| Main model rounds | 5 | 3 |
| Tool calls | 13 | 2 |
| Semantic verdict | FAIL | FAIL |

A follow-up pair with a neutral control-flow verification prompt
(`neutral-control-flow-check`, [control-flow evidence](../research/evidence/new-ace-gin-control-flow-2026-12-14.json))
passed independent semantic review on both arms (`PASS`), but recorded a
**+100.72% token overhead** (`-100.72%` savings, `promotionAllowed: false`):

| Metric (`neutral-control-flow-check`, both PASS) | Native Hermes | New ACE + CodeGraph |
| --- | ---: | ---: |
| Total tokens | 34,483 | 69,213 |
| Main model rounds | 4 | 5 |
| Tool calls | 9 (`search_files`: 2, `read_file`: 7) | 4 (`mcp__codegraph__codegraph_explore`: 4) |
| Semantic verdict | PASS | PASS |

Neither pair establishes savings per accepted task (`status:
COMPLETE_DIAGNOSTIC_QUALITY_PASS_ECONOMICS_REGRESSION`). SHA-256 receipt hashes
and semantic verdicts are recorded in the [control-flow evidence](../research/evidence/new-ace-gin-control-flow-2026-12-14.json);
raw traces stay outside the public repository. The experimental checkpoint is
not a stable deployment or production economics qualification.
