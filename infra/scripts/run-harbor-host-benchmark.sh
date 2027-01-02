#!/usr/bin/env bash
# Run Harbor and pinned Hermes natively on the Linux host against isolated k3s task pods.
# No Docker daemon or DinD required; subagents optionally run in isolated ephemeral k3s pods.
set -euo pipefail
umask 077

usage() {
  cat >&2 <<'EOF'
Usage: run-harbor-host-benchmark.sh [OPTIONS]

Options:
  --arm native|codegraph|both   Benchmark arm(s) to run (default: both)
  --model MODEL                 Model name (default: openai-codex/gpt-6-luna)
  --reasoning-effort LEVEL      low|medium|high|xhigh (default: medium)
  --delegation                  Enable Hermes delegation with isolated k3s subagent pods
  --max-subagent-pods N         Max concurrent isolated subagent pods (1..16, default: 4)
  --task-dir DIR                Custom Harbor task directory (default: pinned Gin task)
  --task-image IMAGE@SHA256     Digest-pinned task pod image (default: published new-ace-codegraph)
  --repo-dir DIR                Local git repository to stage into task pods (default: pinned Gin)
  --workspace-root PATH         In-pod workspace root (default: /workspace/trpc)
  --source-commit SHA           Task source git commit (default: pinned Gin commit)
  --source-tree SHA             Task source git tree (default: pinned Gin tree)
  --instruction-file FILE       Override task instruction.md for the generated task
  --output-dir DIR              Host output directory (default: ~/.cache/ace-harbor-host-runs/<id>)
  --keep-namespace              Do not delete the disposable k3s task namespace on exit
  -h, --help                    Show this help message
EOF
}

arm="both"
model="openai-codex/gpt-6-luna"
reasoning_effort="medium"
delegation="false"
max_subagent_pods="4"
task_dir=""
task_image="ghcr.io/chris-madsen/new-ace-codegraph@sha256:35e8c0a21384eeeb7218951f51c579fe6090e4789a4449162f042518ae6fd03e"
repo_dir=""
workspace_root="/workspace/trpc"
source_commit="be25bc22a6b1ac7a4567a049627923f00004909d"
source_tree="9494a494e10c99354d59b1e91e10dca3648f5e63"
instruction_file=""
output_dir=""
keep_namespace="false"

while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --arm) arm="${2:?missing --arm value}"; shift 2 ;;
    --model) model="${2:?missing --model value}"; shift 2 ;;
    --reasoning-effort) reasoning_effort="${2:?missing --reasoning-effort value}"; shift 2 ;;
    --delegation) delegation="true"; shift ;;
    --max-subagent-pods) max_subagent_pods="${2:?missing --max-subagent-pods value}"; shift 2 ;;
    --task-dir) task_dir="${2:?missing --task-dir value}"; shift 2 ;;
    --task-image) task_image="${2:?missing --task-image value}"; shift 2 ;;
    --repo-dir) repo_dir="${2:?missing --repo-dir value}"; shift 2 ;;
    --workspace-root) workspace_root="${2:?missing --workspace-root value}"; shift 2 ;;
    --source-commit) source_commit="${2:?missing --source-commit value}"; shift 2 ;;
    --source-tree) source_tree="${2:?missing --source-tree value}"; shift 2 ;;
    --instruction-file) instruction_file="${2:?missing --instruction-file value}"; shift 2 ;;
    --output-dir) output_dir="${2:?missing --output-dir value}"; shift 2 ;;
    --keep-namespace) keep_namespace="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage; exit 2 ;;
  esac
done

case "$arm" in
  native|codegraph|both) ;;
  *) printf 'Unsupported --arm value: %s\n' "$arm" >&2; exit 2 ;;
esac
case "$reasoning_effort" in
  low|medium|high|xhigh) ;;
  *) printf 'Unsupported --reasoning-effort value: %s\n' "$reasoning_effort" >&2; exit 2 ;;
esac
if [[ ! "$max_subagent_pods" =~ ^[0-9]+$ || "$max_subagent_pods" -lt 1 || "$max_subagent_pods" -gt 16 ]]; then
  printf 'Invalid --max-subagent-pods value: %s\n' "$max_subagent_pods" >&2
  exit 2
fi
if [[ ! "$task_image" =~ ^.+@sha256:[a-f0-9]{64}$ ]]; then
  printf 'Task image must be digest-pinned (<repo>@sha256:<64hex>): %s\n' "$task_image" >&2
  exit 2
fi

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
readonly root

if [[ -z "${KUBECONFIG:-}" || ! -r "${KUBECONFIG:-}" ]]; then
  export KUBECONFIG="$HOME/.kube/config"
fi
[[ -r "$KUBECONFIG" ]] || { printf 'Readable KUBECONFIG is required (checked %s).\n' "$KUBECONFIG" >&2; exit 2; }

for tool in git jq kubectl uv python3; do
  command -v "$tool" >/dev/null || { printf 'Missing required host tool: %s\n' "$tool" >&2; exit 2; }
done

harbor_revision="$(jq -er .harborRevision "$root/infra/oci-images/runner-image-inputs.json")"
hermes_revision="$(jq -er .hermesRevision "$root/infra/oci-images/runner-image-inputs.json")"
python_version="$(jq -er .pythonVersion "$root/infra/oci-images/runner-image-inputs.json")"
openbao_addr="$(jq -er '.env.ACE_HARBOR_OPENBAO_ADDR' "$root/infra/hermes/shared-oauth.json")"
openbao_role="$(jq -er '.env.ACE_HARBOR_OPENBAO_ROLE' "$root/infra/hermes/shared-oauth.json")"
openbao_kv_path="$(jq -er '.env.ACE_HARBOR_OPENBAO_KV_PATH' "$root/infra/hermes/shared-oauth.json")"
trusted_namespace="$(jq -er '.env.ACE_HARBOR_TRUSTED_NAMESPACE' "$root/infra/hermes/shared-oauth.json")"
controller_sa="$(jq -er '.serviceAccount.name' "$root/infra/hermes/shared-oauth.json")"
readonly harbor_revision hermes_revision python_version openbao_addr openbao_role openbao_kv_path trusted_namespace controller_sa

harbor_source="${ACE_HARBOR_SOURCE:-$HOME/src/harbor-${harbor_revision:0:8}}"
if [[ ! -d "$harbor_source/.git" ]]; then
  mkdir -p "$(dirname -- "$harbor_source")"
  bash "$root/infra/scripts/fetch-harbor-kubernetes-source.sh" "$harbor_source"
fi
[[ "$(git -C "$harbor_source" rev-parse HEAD)" == "$harbor_revision" ]] \
  || { printf 'Harbor checkout at %s does not match pinned revision %s.\n' "$harbor_source" "$harbor_revision" >&2; exit 2; }

harbor_venv="${ACE_HARBOR_VENV:-$HOME/.cache/ace-harbor-host-venv}"
if [[ ! -x "$harbor_venv/bin/harbor" ]] || ! "$harbor_venv/bin/python" -c 'from harbor.environments.kubernetes import KubernetesEnvironment; assert KubernetesEnvironment.type().value == "kubernetes"' >/dev/null 2>&1; then
  printf 'Preparing pinned host Harbor environment at %s...\n' "$harbor_venv" >&2
  UV_PROJECT_ENVIRONMENT="$harbor_venv" uv sync --project "$harbor_source" --locked --no-dev --extra kubernetes --python "$python_version"
fi

hermes_source="${ACE_HERMES_SOURCE_ROOT:-}"
if [[ -z "$hermes_source" ]]; then
  for candidate in \
    "$HOME/.cache/ace-audit-verify/.venv/hermes-runtime-source" \
    "$HOME/src/hermes-${hermes_revision:0:8}"; do
    if [[ -d "$candidate/.git" && "$(git -C "$candidate" rev-parse HEAD 2>/dev/null || true)" == "$hermes_revision" ]]; then
      hermes_source="$candidate"
      break
    fi
  done
fi
if [[ -z "$hermes_source" ]]; then
  hermes_source="$HOME/src/hermes-${hermes_revision:0:8}"
  mkdir -p "$(dirname -- "$hermes_source")"
  bash "$root/infra/scripts/fetch-hermes-runtime-source.sh" "$hermes_source"
fi
python3 "$root/infra/hermes/verify-native-runtime.py" "$hermes_source"

hermes_venv="${ACE_HERMES_VENV:-$HOME/.cache/ace-hermes-qualify-venv}"
if [[ ! -x "$hermes_venv/bin/hermes" ]] || ! "$hermes_venv/bin/python" -c 'import hermes_cli.main, mcp' >/dev/null 2>&1; then
  printf 'Preparing pinned host Hermes environment at %s...\n' "$hermes_venv" >&2
  UV_PROJECT_ENVIRONMENT="$hermes_venv" uv sync --project "$hermes_source" --locked --no-dev --extra mcp --python "$python_version"
fi

run_id="host-$(date -u +%Y%m%d-%H%M%S)-$(python3 -c 'import secrets; print(secrets.token_hex(3))')"
task_namespace="ace-harbor-${run_id}"
if [[ -z "$output_dir" ]]; then
  output_dir="$HOME/.cache/ace-harbor-host-runs/$run_id"
fi
mkdir -p "$output_dir"

shm_dir="$(mktemp -d /dev/shm/ace-harbor-host-XXXXXX)"
chmod 0700 "$shm_dir"
cleanup() {
  rm -rf -- "$shm_dir"
  if [[ "$keep_namespace" != "true" ]]; then
    kubectl delete namespace "$task_namespace" --ignore-not-found=true --wait=false >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

sa_jwt="$shm_dir/sa.jwt"
kubectl -n "$trusted_namespace" create token "$controller_sa" --duration=2h >"$sa_jwt"
chmod 0600 "$sa_jwt"

pod_slots=1
if [[ "$delegation" == "true" ]]; then
  pod_slots=$((1 + max_subagent_pods))
fi
quota_cpu=$((pod_slots * 2))
quota_mem=$((pod_slots * 3))
quota_storage=$((pod_slots * 4))

kubectl apply -f - >/dev/null <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: ${task_namespace}
  labels:
    ace-harbor-host-run: "${run_id}"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: new-ace-harbor-task
  namespace: ${task_namespace}
automountServiceAccountToken: false
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: ${task_namespace}
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
---
apiVersion: v1
kind: LimitRange
metadata:
  name: new-ace-harbor-limits
  namespace: ${task_namespace}
spec:
  limits:
    - type: Container
      default:
        ephemeral-storage: 2Gi
      defaultRequest:
        cpu: 200m
        memory: 1Gi
        ephemeral-storage: 1Gi
      max:
        ephemeral-storage: 2Gi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: new-ace-harbor-budget
  namespace: ${task_namespace}
spec:
  hard:
    requests.cpu: "${quota_cpu}"
    requests.memory: "${quota_mem}Gi"
    requests.ephemeral-storage: "${quota_storage}Gi"
    limits.ephemeral-storage: "${quota_storage}Gi"
    persistentvolumeclaims: "0"
    services: "0"
EOF

pull_secret_arg=""
if kubectl -n "$trusted_namespace" get secret ace-harbor-pull >/dev/null 2>&1; then
  kubectl -n "$trusted_namespace" get secret ace-harbor-pull -o json \
    | jq --arg ns "$task_namespace" 'del(.metadata.uid, .metadata.resourceVersion, .metadata.creationTimestamp, .metadata.annotations, .metadata.ownerReferences) | .metadata.namespace = $ns' \
    | kubectl apply -f - >/dev/null
  pull_secret_arg="ace-harbor-pull"
fi

workspace_archive=""
expected_tree_digest=""
if [[ -z "$task_dir" ]]; then
  if [[ -z "$repo_dir" ]]; then
    repo_dir="$HOME/.cache/ace-harbor-repos/gin-${source_commit:0:8}"
    if [[ ! -d "$repo_dir/.git" ]]; then
      mkdir -p "$(dirname -- "$repo_dir")"
      git init -q "$repo_dir"
      git -C "$repo_dir" remote add origin https://github.com/gin-gonic/gin.git
      git -C "$repo_dir" fetch --depth 1 origin "$source_commit"
      git -C "$repo_dir" checkout -q --detach FETCH_HEAD
    fi
    [[ "$(git -C "$repo_dir" rev-parse HEAD)" == "$source_commit" ]] \
      || { printf 'Cached Gin repo HEAD does not match %s.\n' "$source_commit" >&2; exit 2; }
    [[ "$(git -C "$repo_dir" rev-parse HEAD^{tree})" == "$source_tree" ]] \
      || { printf 'Cached Gin repo tree does not match %s.\n' "$source_tree" >&2; exit 2; }
  else
    source_commit="$(git -C "$repo_dir" rev-parse HEAD)"
    source_tree="$(git -C "$repo_dir" rev-parse HEAD^{tree})"
  fi

  workspace_archive="$output_dir/workspace.tar"
  git -C "$repo_dir" archive --format=tar HEAD -o "$workspace_archive"
  chmod 0600 "$workspace_archive"
  expected_tree_digest="$(python3 - "$workspace_archive" <<'PYHASH'
import hashlib, sys, tarfile
h = hashlib.sha256()
with tarfile.open(sys.argv[1], "r") as tf:
    members = [m for m in tf.getmembers() if m.isfile() and m.name != "pax_global_header"]
    for m in sorted(members, key=lambda x: x.name.removeprefix("./")):
        f = tf.extractfile(m)
        assert f is not None
        h.update(m.name.removeprefix("./").encode("utf-8") + b"\0")
        h.update(hashlib.sha256(f.read()).hexdigest().encode("ascii") + b"\n")
print(h.hexdigest())
PYHASH
)"

  task_dir="$output_dir/task/trpc"
  mkdir -p "$task_dir/tests"
  if [[ -n "$instruction_file" ]]; then
    cp -- "$instruction_file" "$task_dir/instruction.md"
  else
    cat >"$task_dir/instruction.md" <<'EOF'
How does gin route requests through its middleware chain?

Base your answer on the actual repository source in the task workspace. Inspect the necessary implementation and cite source files and line numbers. Do not rely on memory alone.

Before finalizing, check any claim that a call or condition is required for subsequent execution by tracing the actual caller and control flow when it is omitted. Distinguish returning from one function from terminating an enclosing loop or chain. Cite the implementation that supports the conclusion.
EOF
  fi
  cat >"$task_dir/task.toml" <<EOF
schema_version = "1.4"
artifacts = []
[task]
name = "acelan/agent-codebase-bench-gin"
version = "1.0.0"
description = "Original agent-codebase-bench Gin middleware chain"
authors = []
keywords = ["linux", "agent-codebase-bench"]
[verifier]
timeout_sec = 300.0
collect = []
[agent]
timeout_sec = 600.0
[environment]
docker_image = "${task_image}"
network_mode = "public"
cpus = 1
memory_mb = 2048
storage_mb = 2048
build_timeout_sec = 300.0
os = "linux"
EOF
  cat >"$task_dir/tests/test.sh" <<EOF
#!/bin/bash
set -euo pipefail
root=${workspace_root}
if command -v git >/dev/null 2>&1 && test -d "\$root/.git"; then
  test "\$(git -C "\$root" rev-parse HEAD)" = "${source_commit}"
  test "\$(git -C "\$root" rev-parse HEAD^{tree})" = "${source_tree}"
  test -z "\$(git --no-optional-locks -C "\$root" status --porcelain=v1 --untracked-files=all)"
else
  python3 - "\$root" "${expected_tree_digest}" <<'PYVERIFY'
import hashlib, pathlib, sys
root = pathlib.Path(sys.argv[1])
expected = sys.argv[2]
h = hashlib.sha256()
files = sorted(
    (
        p for p in root.rglob("*")
        if p.is_file() and ".codegraph" not in p.relative_to(root).parts and ".git" not in p.relative_to(root).parts
    ),
    key=lambda p: p.relative_to(root).as_posix(),
)
for p in files:
    rel = p.relative_to(root).as_posix()
    h.update(rel.encode("utf-8") + b"\0")
    h.update(hashlib.sha256(p.read_bytes()).hexdigest().encode("ascii") + b"\n")
actual = h.hexdigest()
assert actual == expected, f"workspace modified: {actual} != {expected}"
PYVERIFY
fi
mkdir -p /logs/verifier
printf '{"artifact_integrity":1}\n' > /logs/verifier/reward.json
EOF
  chmod 0755 "$task_dir/tests/test.sh"
fi

run_manifest="$output_dir/run-manifest.json"
jq -n \
  --arg runId "$run_id" \
  --arg commit "$source_commit" \
  --arg tree "$source_tree" \
  --arg model "$model" \
  --arg effort "$reasoning_effort" \
  --arg ns "$task_namespace" \
  --arg hermesRev "$hermes_revision" \
  --arg harborRev "$harbor_revision" \
  --arg taskImage "$task_image" \
  '{
    egressScope: "public-reference",
    executionMode: "host-hermes-k3s-tasks",
    runId: $runId,
    taskImage: $taskImage,
    taskSourceRevision: $commit,
    taskSourceTree: $tree,
    model: $model,
    reasoningEffort: $effort,
    taskNamespace: $ns,
    hermesRevision: $hermesRev,
    harborRevision: $harborRev
  }' >"$run_manifest"
chmod 0600 "$run_manifest"

run_arm() {
  local current_arm="$1"
  local codegraph_flag="false"
  if [[ "$current_arm" == "codegraph" ]]; then
    codegraph_flag="true"
  fi
  local job_name="${run_id}-${current_arm}"
  local job_config="$output_dir/job-${current_arm}.json"
  local arm_shm="$shm_dir/runtime-${current_arm}"
  mkdir -p "$arm_shm"
  chmod 0700 "$arm_shm"

  jq -n \
    --arg job_name "$job_name" \
    --arg jobs_dir "$output_dir/jobs" \
    --arg task_path "$task_dir" \
    --arg model_name "$model" \
    --arg effort "$reasoning_effort" \
    --arg workspace_root "$workspace_root" \
    --arg namespace "$task_namespace" \
    --arg pull_secret "$pull_secret_arg" \
    --argjson codegraph "$codegraph_flag" \
    --argjson delegation "$delegation" \
    --argjson max_subagent_pods "$max_subagent_pods" \
    '{
      job_name: $job_name,
      jobs_dir: $jobs_dir,
      tasks: [{path: $task_path}],
      agents: [{
        import_path: "scripts.harbor_hermes_codex_oauth:HermesCodexOAuth",
        model_name: $model_name,
        kwargs: {
          version: "v0.22.4",
          reasoning_effort: $effort,
          ace_workspace_root: $workspace_root,
          tool_search_mode: "off",
          codegraph_enabled: $codegraph,
          delegation_enabled: $delegation,
          subagent_pod_isolation: $delegation,
          max_subagent_pods: $max_subagent_pods
        }
      }],
      n_attempts: 1,
      n_concurrent_trials: 1,
      skip_credential_checks: true,
      environment: {
        type: "kubernetes",
        force_build: false,
        delete: true,
        kwargs: ({
          namespace: $namespace,
          image_mode: "prebuilt",
          image_builder: "none",
          image_pull_policy: "IfNotPresent",
          compose_strategy: "pods",
          service_account: "new-ace-harbor-task",
          automount_service_account_token: false,
          pod_labels: {"ace-harbor-run": $job_name}
        } + (if $pull_secret != "" then {image_pull_secret: $pull_secret} else {} end))
      },
      quiet: false
    }' >"$job_config"

  printf '\n=== Running host Harbor benchmark arm=%s (namespace=%s, delegation=%s) ===\n' \
    "$current_arm" "$task_namespace" "$delegation" >&2

  local archive_env=()
  if [[ -n "$workspace_archive" ]]; then
    archive_env=(ACE_HARBOR_WORKSPACE_ARCHIVE="$workspace_archive")
  fi

  env \
    ACE_HARBOR_HOST_MODE=1 \
    ACE_HARBOR_PYTHON="$harbor_venv/bin/python" \
    ACE_HERMES_PYTHON="$hermes_venv/bin/python" \
    ACE_HERMES_BIN="$hermes_venv/bin/hermes" \
    ACE_HERMES_SOURCE_ROOT="$hermes_source" \
    ACE_HARBOR_RUNTIME_DIR="$arm_shm" \
    ACE_HARBOR_RUN_MANIFEST="$run_manifest" \
    ACE_HARBOR_OPENBAO_ADDR="$openbao_addr" \
    ACE_HARBOR_OPENBAO_ROLE="$openbao_role" \
    ACE_HARBOR_OPENBAO_KV_PATH="$openbao_kv_path" \
    ACE_HARBOR_TRUSTED_NAMESPACE="$trusted_namespace" \
    ACE_HARBOR_SERVICE_ACCOUNT_JWT="$sa_jwt" \
    "${archive_env[@]}" \
    KUBECONFIG="$KUBECONFIG" \
    PYTHONPATH="$root:$root/infra" \
    "$harbor_venv/bin/harbor" run --config "$job_config"
}

if [[ "$arm" == "both" ]]; then
  run_arm native
  run_arm codegraph
else
  run_arm "$arm"
fi

printf '\nHost Harbor benchmark finished. Outputs: %s\n' "$output_dir"
