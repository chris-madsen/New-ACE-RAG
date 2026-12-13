# OpenSpec

Canonical behavioral and acceptance artifacts for New ACE. [Foundation proposal](changes/new-ace-foundation/proposal.md) and [capability specifications](changes/new-ace-foundation/specs/) are the current S-stage change. A adds design.md and architecture/ADR references; P/X adds tasks.md and executable phase briefs. Do not archive before acceptance or create a second task ledger.

Use pinned OpenSpec 1.17.0, initialized locally without generating duplicate skills. Validate from the repository root:

```sh
OPENSPEC_TELEMETRY=0 OPENSPEC_NO_UPDATE_CHECK=1 npm exec --yes --package=@fission-ai/openspec@1.17.0 -- openspec validate --all --strict --no-interactive --report full
```

The CLI structural status is not implementation readiness, G02 approval, provider evidence or release approval. See [SDLC flow](../docs/sdlc/flow.md) and [documentation index](../docs/README.md). Historical Hybrid-RAG changes are not active New ACE deltas.
