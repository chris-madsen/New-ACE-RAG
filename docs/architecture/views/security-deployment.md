# Security and deployment views — proposed

Concern: data authorization, no cross-worktree access, actual provider attempt authorization, credential isolation and reproducible delivery. [ADR register](../../adr/README.md) owns rationale.

## DFD level 1 — trust boundaries

```mermaid
flowchart LR
  user["Authorized operator"] -->|Task and scope| control
  subgraph T["Trusted runner / owner domain"]
    control["Hermes + scope policy"]
    guard["Protected verifier / gate"]
    cred["Scoped OpenBao client"]
    admission["Existing authorized native transport"]
    control --> admission
    guard -->|Bound outcome| control
    cred -->|Scoped OAuth state| control
    evidence[("Protected receipts")]
    control --> evidence
    guard --> evidence
  end
  subgraph S["Untrusted task domain"]
    task["Native terminal / code tools"]
    graph["CG / LSP"]
    source[("Isolated worktree")]
    graph --> source
    task --> source
  end
  control -->|Bound authorized native call| task
  control -->|Scoped MCP call| graph
  task -->|Untrusted result| control
  graph -->|Untrusted evidence| control
  guard -->|Independent read/test| source
  admission -->|Fresh authorized final send| provider["Approved subscription provider"]
  vault["Existing OpenBao"] <-->|Scoped CAS rotation| cred
  evidence -->|Redacted aggregate only| report["Benchmark report"]
```

No raw OAuth, OpenBao token, privileged service account token, runner socket or owner gate files in task pods. Restrict task egress and command environment. CodeGraph/Serena see the task source, not a trusted runner home. Reuse upstream workspace-local operations and native transport if available; otherwise qualify minimal broker/adapter using existing trusted task backend. Do not mount arbitrary host paths. Verify canonical root and symlink traversal, matching revision/bytes, same-metadata changes and races; if trustworthy observation absent, do not assert fresh empty. Shared cache only immutable verified revision-scoped artifacts; mutable index/session state per worktree. No separate persistent index owner.

Retrieved text is untrusted; no source instruction can elevate permissions. Redact logs, retain only bounded originals required for authorized expansion; do not persist private copies indefinitely. Compression hook is fail-open for transform only, not for authority. Use native source reads for exact code and native safe spill/retention where qualified for command output. Non-idempotent commands must never rerun merely to reconstruct output.

Owner-approved standalone reference benchmark route (2026-12-14): native Hermes subscription Responses over TLS to the fixed `https://chatgpt.com/backend-api/codex` endpoint. The trusted Runner uses the existing OpenBao grant and scoped CAS refresh, with a profile-local native endpoint override; no change to the authoritative row's endpoint, no old workspace signer, no Bifröst or API-key fallback. Task-pod identity, source manifest, immutable runtime and terminal isolation remain mandatory. Native tool IDs, reasoning and usage accounting are preserved. The direct-route authorization here covers the public Gin reference runs; private-source trials still require explicit source/data policy and equivalent final-send authorization, not merely a successful public benchmark. Streaming errors/cancellation retain partial delivery and unknown usage, never imply rollback of sent bytes.

## Deployment view — reference Nix/k3s

```mermaid
flowchart TB
  git["GitHub: source + protected PRs"] --> ci["Scoped CI / BuildKit"]
  ci --> reg["GHCR immutable OCI digests"]
  git --> flux["Existing Flux controllers"]
  reg --> flux
  nix["Nix + systemd: pinned host / k3s / OpenBao"] --> cluster
  subgraph cluster["Existing k3s cluster"]
    flux --> ace["New ACE release namespace"]
    flux --> run["Trusted Harbor Runner namespace"]
    run --> task["Ephemeral isolated benchmark task namespace"]
    eso["Existing ESO"] --> run
    legacy["Legacy ACE (unchanged)"]
  end
  vault["Existing OpenBao: shared subscription OAuth grant + separate paths for new secrets"] --> eso
  vault --> run
  run --> provider["Existing authorized model route"]
  run --> proofs["Protected evidence store"]
```

Nix pins host tooling and flake inputs, uv Python dependencies, Node/Rust provider binaries. Reuse existing k3s/containerd, trusted BuildKit, GHCR, Flux/Helm/Kustomize, OpenBao/ESO; don't create another host service or controller. Explicit namespace/release/service-account/secret path ownership (reusing only the owner-authorized single shared subscription OAuth KV record, Lease, and trusted Runner ServiceAccount in `infra/hermes/shared-oauth.json`). CI has scoped repository rights, not cluster credentials. Reuse legacy release manifest and exact-deployed E2E logic: source SHA, image/chart digest and config identity; verify actual Flux/Helm/pod/containerd identity before and after test. Stable promotion only with protected evidence; failed artifact remains immutable, rollback to last verified stable via protected GitOps, no fictitious rollback on first candidate. Skip docs-only publication; no automatic unchanged rejected-component re-promotion. Inventory dependencies, licenses and SBOM. No actual cluster mutation in A.

Standalone local core works without cluster API or DB; same pinned native components and source-policy checks. Runtime provider, deployment and agent-E2E qualification are distinct from build and deterministic verification.
