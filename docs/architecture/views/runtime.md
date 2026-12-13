# Runtime and integration views — proposed

Concern: retain native tools and reduce context overhead; allow intuitive control, exact evidence and native orchestration. Sources and candidate gaps: [upstream evidence](../../research/architecture-source-evidence.md). Runtime boxes denote responsibilities, not existing processes unless explicitly stated.

## C4 level 1 — system context

```mermaid
flowchart LR
  dev["Developer / Architect / Programmer"] --> hermes["Hermes + New ACE extension"]
  factory["External factory (later)"] -. "native worker interface" .-> hermes
  hermes --> repo["Authorized project worktree"]
  hermes --> model["Approved model provider route"]
  hermes --> tools["CodeGraph / Serena / RTK / Headroom"]
  eval["Harbor evaluator"] --> hermes
  eval --> evidence["Protected quality and usage evidence"]
  docs["Project documents / temporal memory (later)"] -.-> hermes
```

## C4 level 2 — containers / execution boundaries

```mermaid
flowchart TB
  ui["Hermes Desktop / CLI / chat"] --> runtime
  subgraph trusted["Trusted execution domain"]
    runtime["Hermes native agent loop + New ACE Python plugin"]
    native["Native profiles / Kanban / skills"]
    guard["Protected scoped workflow gate"]
    native --> runtime
    guard --> native
    runtime --> route["Existing approved model transport"]
  end
  subgraph work["Scoped workspace execution domain"]
    git["Git worktree + native terminal"]
    cg["CodeGraph MCP / native index"]
    lsp["Serena / LSP"]
    rtk["RTK command binary"]
    cg --> git
    lsp --> git
    rtk --> git
  end
  runtime <-->|"Native tool call / scoped result"| work
  route --> llm["Provider"]
  runtime --> result["Protected receipts / existing session store"]
  harbor["Harbor trusted runner"] --> runtime
  harbor --> work
```

Local interactive use can colocate processes under an authorized user; benchmark untrusted commands and graph/LSP access must share the exact task workspace view but not trusted credential access. The remote native MCP/terminal transport is a feasibility gate, not a claim that the upstream installer alone provides pod isolation.

## C4 level 3 — extension module view

```mermaid
flowchart LR
  hooks["Hermes native commands, tool hooks, skills"] --> ep["Execution policy"]
  hooks --> ce["Context & evidence"]
  hooks --> ew["Engineering workflow"]
  ep --> ce
  ep --> ew
  ce --> cg["Original CodeGraph MCP"]
  ce --> lsp["Targeted Serena checks"]
  ep --> rtk["Original RTK hook"]
  ep --> hr["Headroom library"]
  ew --> kanban["Native Kanban / protected legacy adapter"]
  ew --> os["Canonical OpenSpec artifacts"]
  ce --> ev["Evidence receipts"]
  ew --> ev
  ev --> er["Harbor evaluation / release evidence"]
```

Native hooks are actual seams; arrows to native tools indicate policy and observation, not a new general tool server or automatic search on every model request. RTK must execute in the task environment, not rewrite paths against the wrong host. Headroom is in-process; no proxy, protocol conversion or second provider route.

## Sequence — code investigation and high-risk change

```mermaid
sequenceDiagram
  participant A as Hermes agent
  participant G as CodeGraph MCP
  participant P as ACE evidence policy
  participant L as Serena / LSP
  participant W as Scoped worktree
  A->>G: Native explore (scope, query)
  G->>W: Native observe / retrieve
  G-->>A: Source ranges and flow, declared gaps
  A->>P: Observe result / proposed operation
  P->>W: Verify relevant identity and freshness
  alt high-risk operation or required missing semantic evidence
    P->>L: Verify relevant symbol(s) in same worktree
    L-->>P: Definitions / references / uncertainty
    P-->>A: Attributed evidence or explicit partial/denied
  else sufficient low-risk evidence
    P-->>A: Reuse scoped result; no forced duplicate lookup
  end
  A->>W: Native approved edit/test (if permitted)
```

Known high-risk intent includes rename/API change, interface dispatch, generic/overloaded symbol or cross-module write; classify before accepting such a change, independently of whether CG has a warning. A hook on edit intent alone cannot classify arbitrary shell writes: managed execution requires protected write-scope/acceptance and verification before completion; unqualified paths do not receive verified semantic status. Probe native CG result metadata; no invented machine-readable edge coverage flag. If LSP cannot verify, mark unresolved, use authorized compiler/runtime/test evidence where applicable or block high-risk acceptance. A read-only answer can report uncertainty.

## Role / mode / route switching

Use native profile identities for independent workers, personality for role instructions only, native capability controls for effective configuration. Three selectors in the same application; CLI slash commands `/architect`, `/programmer`, `/turbo`, `/max-intelligence`, SDLC routes/stages. Better Capabilities is a candidate preset UI, not presumed to support safe session-level switching. Existing Hermes `register_command` and between-turn MCP refresh are observed. Prefer native supported configuration/reload, not private global mutation. If changing plugins/tools requires restart, perform controlled checkpoint/resume in the same application; task, scope and approved artifact references survive, unrelated profile history/credentials never travel.

```mermaid
stateDiagram-v2
  [*] --> Effective
  Effective --> Pending: user selection
  Pending --> Applying: safe turn boundary
  Applying --> Effective: observed configuration matches
  Applying --> Checkpointed: native transition requires restart
  Checkpointed --> Applying: controlled resume
  Applying --> Rejected: invalid or unsafe
  Rejected --> Effective: prior state verified
  Rejected --> Unavailable: restoration cannot be verified
  Unavailable --> Applying: authorized recovery
```

Do not claim effective role/mode from a changed prompt alone. Use explicit requested/applied receipt with configuration fingerprint and actual active capabilities. Role default only at task start when no explicit mode. Turbo keeps ordinary tools and independently proven optimizers; Max Intelligence adds scoped checks rather than enabling every integration. No automatic external spend beyond authorized policy. Native context engine remains enabled; do not replace it just to use compression. Skill and profile controls apply only at safe boundary; native observer hooks that fail open are not security authorization.

## Deferred interfaces

External orchestrator boundary is a candidate based on inspected native lifecycle interfaces, detailed below; actual safe cancellation and version compatibility are pending F09. Adapter only if actual external factory needs it. Documents, temporal memory and diagnostic services remain optional future changes. No new public machine wire selected in A: TypeSpec N/A for foundation candidate; if a new versioned IPC or external API becomes necessary, return to A for contract decision. Existing native MCP and trusted Harbor IPC are inherited interfaces; pin and verify, do not duplicate schemas.

## Scoped evidence completeness and high-risk closure (H-01/H-02)

**QueryScope** is the authorized workspace, operation/query, relevant paths/symbols and required evidence classes/providers selected by deterministic operation policy before retrieval (e.g. original graph for exploration; graph + independently applicable language evidence for high-risk references). Scope may expand when discovered dependencies demand it, with a new observation identity. A native provider's declared coverage is evidence, not a way to shrink required sources after failure. The system never asserts absence throughout an entire repository merely because a search returned no matches.

**Observation contract:** bind evidence to workspace/root, query scope, relevant content or immutable manifest digest, provider/version, generation if exposed, and invocation/cancellation identity. For current verified results, obtain trustworthy scoped observation before retrieval and revalidate materialized ranges and required scope afterwards. Use provider-native refresh, Git/worktree checks and exact reads; do not hash the entire repo on every query. A HEAD, mtime or file size alone is insufficient, including untracked files. Where snapshot identity or generation is unavailable, qualify only the actually verified byte ranges; if membership/freshness cannot be proven, return Partial/Stale rather than fabricate completeness. VerifiedEmpty requires every required source/provider to return valid current empty for the declared scope, with scope membership established. CG and LSP must observe matching relevant bytes or results remain unresolved; mismatched generations/late callbacks cannot overwrite a newer observation. Recheck before high-risk acceptance. A pair of reads alone is not proof of no intervening change; use native generation/snapshot or protected immutable review candidate where needed. F01 starts with one local real source-backed explore, then scope/freshness/cancel negative tests; cross-pod and LSP completeness qualify in their own phases.

**Actual write closure:** edit-intent policy is only a prediction. Before managed high-risk acceptance, protected verifier compares baseline and actual candidate diff, including shell/script writes, renames, untracked files and changed public interfaces; reclassify actual scope. Independently run applicable LSP/compiler/behavior oracles on the exact candidate, not an earlier worktree. If unsupported or candidate changed, block high-risk acceptance or reverify. Never force LSP for every low-risk explore. See model's protected acceptance walkthrough. F06 owns semantic classification; F09 owns enforcement.

## Native worker boundary candidate (H-08)

At inspected Hermes fork `9527545eb284651cfa73297a1893a90a905c0d7c`, reuse the native Python lifecycle within a protected owner process, not expose database access to an external factory:

| Operation | Native seam (source inspected, runtime qualification pending) |
| --- | --- |
| Submit | `hermes_cli.kanban_db.create_task` with assignee, workspace_kind/path, branch_name, parents, idempotency_key, max_runtime_seconds and approved model/effort; returns native task ID. Park blocked until protected readiness. |
| Claim/dispatch | `claim_task(conn, task_id, ttl_seconds, claimer)` and `kanban_db_dispatch.dispatch_once`; native task and run identities, actual profile/worktree verified against phase assignment. |
| Observe | `get_task`, `list_runs`, `get_run`, `latest_run`; native status plus separately bound acceptance and protected usage receipt. |
| Complete | `complete_task(..., expected_run_id, metadata)` and native PR acceptance seam; worker cannot force completion or grant canonical acceptance. |
| Stop/recover | Native `block_task`, `unblock_task`, `release_stale_claims`, `archive_task` and worker termination lifecycle are candidate seams; qualify actual cancel, attempt fencing, recovery and no replay before exposing them as supported. Archive is not a synonym for cancellation. |

MVP contract version is the pinned native source/tree and actual native interface/schema fingerprint plus scoped assignment and receipt identity; reject incompatible version rather than normalize silently. Validate task/profile/workspace/lifecycle/usage and authorization under F09, with actual cancellation tests. Source-level availability alone does not establish a safe external API. Future factory adapter may translate its task ID to this native lifecycle, never bypass it or receive a database handle. Only if a new public versioned wire becomes necessary, return to A for ADR/TypeSpec. No speculative API today.
