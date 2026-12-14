# Type-safety quality gate

The existing unconditional PR verification job runs this suite inside the locked lean Nix shell (generated version receipts under infra/nix). The Python language floor is 3.12. The root pyproject/uv.lock own runtime and dev dependencies; the native compiler and ESLint reuse the existing Node locks. The lean shell additionally locks the actual Harbor source revision used by the Runner. Dependency setup verifies the revision against the image inputs and links its source under the excluded virtual environment for import resolution. No Harbor runtime dependencies are installed in the quality environment; its real class signatures are checked without local stubs or diagnostic suppressions. The quality setup also reuses the exact Runner Hermes source checkout (verified by the existing native-runtime verifier). It exports an analysis-only view and applies the two annotation-only declarations in `hermes-interface-annotations.patch`: the documented provider factory returns an object, and the base environment constructor accepts a typed environment mapping. Neither the actual checkout nor the runtime image is patched. No runtime Hermes dependencies are installed. The Dispatch vendor adaptation is checked like first-party code; the upstream commit and original blobs remain recorded in its UPSTREAM.md.

## Reproduce

From the repository root, enter `nix develop ./infra/nix#ci --no-write-lock-file` for the pinned Node, Python and uv tools:

```sh
bash infra/ci/install-quality-deps.sh
npm run check
npm run lint
export PYTHONPATH=src:infra/ci/type-safety
.venv/bin/python infra/ci/type-safety/gate.py
.venv/bin/python -m unittest discover -s infra/ci/type-safety/tests
.venv/bin/lint-imports pyproject.toml --no-cache
.venv/bin/python infra/ci/type-safety/negative_probes.py
```

For PR verification, pass the exact base SHA to gate.py. CI fetches the base tree and fails when the baseline expands or covers a new file, or when new unchecked suppression comments appear. Run gate.py --prune after fixing legacy diagnostics; this refuses new diagnostics and removes only resolved allowances. The initial --initialize is not a normal workflow and refuses to overwrite an existing baseline. Every newly created file and all src/ plus quality code and the migrated GitHub App adapter have zero legacy allowance. Upstream third-party skills and installed dependencies are excluded, not first-party source.

To inspect full diagnostic text:

```sh
.venv/bin/basedpyright --project pyproject.toml --pythonpath "$PWD/.venv/bin/python"
.venv/bin/ruff check .
node node_modules/typescript-native/bin/tsc -p infra/ci/type-safety/tsconfig.json --pretty false
node node_modules/eslint/bin/eslint.js --config infra/ci/type-safety/eslint.config.mjs '**/*.{mjs,js,ts,cjs,mts,cts,tsx,jsx}'
```

The debt ledger fingerprints normalized diagnostic messages and rules per file (with occurrence counts). It is not proof that legacy code is type safe, and does not recognize semantic substitutions with identical diagnostics in the same file. Review still matters. For new Python code use frozen slotted dataclasses, closed unions, assert_never, typed protocols and validated boundary models; the Harbor usage reader is an actual receipt-validation seam, not a fully qualified benchmark implementation. For new Node modules use strict TS, typed lint and exhaustive tagged unions; existing JS may be migrated through JSDoc and checked unknown data. No separate schema language or runtime service is added.

Negative probes create and remove disposable first-party files. They require real diagnostic codes/rule IDs and a broken import contract; they do not accept a generic checker startup failure. Run them in an isolated worktree.
