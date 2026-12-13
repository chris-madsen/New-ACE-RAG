# Native CoW worktrees

Reused Hybrid-RAG's existing lifecycle and Riftri source qualification, not a new worktree manager. Pinned Riftri 0.7.1 upstream control and patched source at e9530ec24dbc513d6c617af4935a6f8195d98213; same Nix recipe, exact two Riftri patches and two historical Hermes compatibility patches. The latter target Hermes 5b147ab, not automatically the New ACE runtime 9527545.

Use `nix develop ./infra/nix`. Ordinary development allocation is explicit; CoW is opt-in via `ACE_TASK_WORKTREE_BACKEND=riftri node infra/worktrees/git-worktree-lifecycle.mjs start --task-id ID --path ABSOLUTE_PATH` from an authorized clean checkout. Use the same lifecycle for status/cleanup. It requires exact merged PR and clean state, never substitutes ordinary Git for a managed CoW view.

Observed on 2026-12-13: Nix resolves the already installed patched source output, Riftri 0.7.1. Host ext4 lacks mount permission outside a namespace. A disposable unprivileged user/mount namespace (`unshare --user --map-root-user --mount --propagation private`) supplies native OverlayFS; no setuid helper or host config change. The inherited exact-checkout readiness gate allocated a real CoW task from New ACE commit 0cc846d356df6605f6a6ba0254f508656217949c, verified HEAD, clean state and Riftri ownership, then performed protected cleanup using a synthetic merged-PR fixture. PASS. Two initial invocations lacked Node on PATH and one lacked jq; the successful run used explicit installed paths. This does not qualify Hermes 9527545 native subagent allocation or k3s mount visibility. Manual source qualification workflow preserves the legacy 5b147ab matrix and tests; no new automatic privileged host action. Do not silently downgrade to a shared checkout or ordinary Git.

```sh
nix develop ./infra/nix --command bash -c '
  volume=$(mktemp -d)
  unshare --user --map-root-user --mount --propagation private     bash infra/worktrees/tests/riftri-ace-checkout-readiness.sh "$volume"
  rmdir "$volume"
'
```

Run only in disposable test storage with the correct native filesystem. The test's fixture PR is not production acceptance.
