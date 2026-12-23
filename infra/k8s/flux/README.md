# GitOps boundary

Existing Flux, ESO, OpenBao and k3s are shared platform services. New ACE must use isolated namespaces, repository-scoped GitHub App credentials and immutable OCI digests. No Flux source or HelmRelease is activated here: F02/F10 must first qualify the trusted runner image, secret ownership (reusing only the owner-authorized single shared subscription OAuth grant in `infra/hermes/shared-oauth.json` and keeping separate paths for non-shared secrets), authorization and exact deployed E2E. Do not copy Hybrid-RAG releases/state or apply this directory recursively. The task-policy overlay is a rendering candidate, not an installed namespace.


The existing release-qualification overlay is an exact historical rollback
receipt pinned to a pre-standalone Runner. Do not replace its endpoint or mutate
that immutable release. New run configurations use the standalone Runner,
omit legacy gateway options, and require a separately qualified image digest.

## CPU/RAM requests-only benchmark admission

New benchmark rendering inputs retain CPU/memory requests and storage ceilings
but do not set CPU/memory hard limits. The Harbor job configuration must select
its native `environment.cpu_enforcement_policy: request` and
`environment.memory_enforcement_policy: request` in both arms. The historical
release-qualification overlay and published release receipts remain immutable.

This change is render-only, not an installed platform policy. The existing shared
`ace-platform-security` Flux Kustomization currently requires CPU/memory limits
for Runner and candidate task Pods. Before queuing a new run, obtain separately
reviewed admission compatible with the exact New ACE job, task namespace and
immutable image digests. Do not weaken the shared policy globally or alter
Hybrid-RAG admission. Check server-side dry-run admission of the exact Runner
and task Pod specs; reject a run if either is denied or mutated to have CPU or
memory limits. Confirm both admitted Pods retain CPU/memory requests and storage
limits, then verify actual cgroup CPU and memory ceilings in the running
containers. A render, dry-run, or successful CI alone does not establish that
inference ran without ceilings. Keep all other isolation and identity controls.
