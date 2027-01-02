# Native Hermes runtime reuse

The same reviewed fork as Hybrid-RAG is pinned in the runner inputs:
chris-madsen/hermes-agent at 9527545eb284651cfa73297a1893a90a905c0d7c.
The fork already contains the native improvements. Never reapply historical patch
receipts 0001–0008. The first two were historical worktree patches against an
earlier runtime; the selected fork must be qualified on its own merits.
native-runtime.json records exact fork tree, source hashes and historical patch
hashes, taken from the old builder and runtime checks.

Reused: native file search, evidence-preserving pruning, auxiliary usage lineage,
selective eager tool search, request component observations, eager MCP bridge
recovery, structured file reads and replay, shared native OAuth refresh. The
pinned fork is a runtime dependency, not a benchmark-only modification.

The Harbor candidate profile is a source-controlled common policy; it retains the
old native compression path and result budget, prevents external-login adoption
and unrelated title inference. The legacy compact CBM skill policy is not carried into the matched arms. Do not silently use the historical CBM-specific eager tool
list or alter the native comparison arm. The adapted Runner reads this profile during configuration.

## Shared subscription credentials

Owner-authorized reuse of the existing subscription, **not a second copy of the
refresh grant**. The nonsecret coordinates in shared-oauth.json correspond to the
existing OpenBao KV record, Kubernetes service account and refresh Lease.
The reused runner values reference these same coordinates. The existing Lease
and service account were observed on the cluster. Do not provision a second KV
record for the same grant, duplicate its Lease, or copy auth.json into source,
images, task pods or logs. Each trusted Runner stages its own auth.json in
memory and retains the original native CAS/refresh protocol. The old fork's
refresh transport requires /opt/ace/scripts/harbor_openbao_oauth.py and
/opt/harbor/bin/python; the runner build must stage the reused scripts at those
paths. The repository location is infra/scripts, not a new runtime protocol.

## Standalone native route

The December 14 owner decision removes the mandatory inherited Bifröst route
from new Runner images. The native subscription endpoint is fixed to
`https://chatgpt.com/backend-api/codex`; the native profile-scoped override
applies to main, auxiliary, rotation and quota routes without rewriting the
shared OAuth record. The original task-terminal plugin, UID-bound Kubernetes
exec, source manifest and existing refresh Lease remain. The old
workspace-routing signer is not packaged or loaded by the new Runner. The
source and old immutable rollback manifests are historical compatibility
material, not a current deployment requirement.

The matched profiles retain the native Responses transport and the default
Responses compaction setting. The app-server compaction setting returns to its
upstream default; a separate app-server transport is not enabled. Isolated
child worktrees are not yet qualified with the remote terminal's single
task-pod binding. Do not silently run a child against the parent's checkout.
The inherited legacy workspace and ContextEngine options are not part of the
new Runner interface. Public Gin live qualification uses the owner-approved
direct route with an explicit trusted manifest `egressScope: public-reference`; private-source final-send authorization is a separate gate.

## Host-native Harbor execution and k3s subagent isolation

For local development and benchmarking on Linux/WSL without running Hermes inside a Docker/OCI Runner container or requiring DinD:

- `infra/scripts/run-harbor-host-benchmark.sh` runs pinned Harbor (`33e3a17b`) and pinned Hermes (`9527545`) natively on the host (`ACE_HARBOR_HOST_MODE=1`) against isolated `k3s` task pods (`deny-all` NetworkPolicy, `automountServiceAccountToken: false`, digest-pinned task image).
- Host mode stages `HERMES_HOME`, `auth.json`, and the Unix exec broker socket only inside a private `0700` `tmpfs` directory (verified via `/proc/self/mountinfo`), authenticates to local OpenBao with a short-lived minted `ace-harbor-controller` SA JWT, and coordinates OAuth updates via the existing `ace-harbor-oauth-refresh` Kubernetes `Lease`.
- `harbor_kubernetes_exec_proxy.py` and `harbor_openbao_oauth.py` load `KUBECONFIG` when running outside a pod while retaining in-cluster config inside sealed containers.
- When `--delegation` (`delegation_enabled: true` / `subagent_pod_isolation: true`) is enabled, `integrations/hermes/harbor_task_terminal` gives each delegated Hermes subagent its own Dispatch sandbox ID and `infra/scripts/harbor_subagent_pods.py` provisions an isolated ephemeral `k3s` pod per subagent in the same `deny-all` task namespace (bounded by `max_subagent_pods`, deleted on sandbox teardown and broker close).

## Qualification

Run `bash infra/hermes/qualify.sh HERMES_CHECKOUT HERMES_PYTHON` with the exact
clean fork and a prepared dependency environment. This checks source hashes,
native pruning, auxiliary lineage, usage, profile settings, native refresh and
the existing routing signer. The normal deterministic CI runs portable tests
for the reused refresh Lease, OpenBao CAS, terminal transport and routing.
No live provider or real credentials are used by these fixtures.

## CodeGraph task index lifecycle

The cold task-pod probe on Gin (be25bc2, CodeGraph 1.6.7) showed that native MCP discovery alone does not initialize an index. The adapter now prepares the task index before starting Hermes: native `init --yes --local-only .` for an unindexed checkout, native `sync --quiet .` otherwise, followed by native JSON status. The existing UID-bound task execution path performs these operations in the actual worktree, before OAuth acquisition. `codegraph-index.json` records setup duration and observed index state; Native arm skips this preparation. No tool output rewrite or custom graph service.

Observed diagnostic: same digest-pinned Gin task image for both arms (`sha256:add55af93a5055616d03662dda578e2f407d4024fb611387397a9310a5a69e62`); 110 indexed files, 2669 nodes, 8074 edges, cold native index 3.7 s, warm sync/status 0.978 s, MCP discovery 1.851 s, explore 0.757 s, 326/326 displayed lines match pinned source. The remote diagnostic used local Hermes and kubectl stdio, not the actual trusted Runner proxy. No model or OAuth calls, no token savings claim. Full Runner build, exact-image integration and matched benchmark still pending.
