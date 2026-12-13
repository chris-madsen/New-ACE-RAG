# Infrastructure reuse inventory

Source: Hybrid-RAG at 4e0c679771435643697cbdcf24d8e20f60dc4df1 (Apache-2.0). See the source repository for original licenses. Imported/adapted:

| Old path | New path / adaptation |
| --- | --- |
| flake.nix, flake.lock | nix/flake.nix, flake.lock — retain nixpkgs lock; remove CBM, Bifröst and unrelated pins; no systemd host definitions |
| infra/k8s/app-template.oci-ref | helm/app-template.oci-ref — exact |
| infra/k8s/harbor-sandbox/buildkit-values.yaml, buildkit-image.ref | helm/buildkit-values.yaml, images/buildkit-image.ref — rename builder and pin digest |
| infra/k8s/harbor-sandbox/runner-image-inputs.json | images/runner-image-inputs.json — exact candidate upstream source/base pins |
| infra/k8s/harbor-sandbox/candidate-namespace-resources.yaml | k8s/harbor/task-policy.yaml — new namespace names, no legacy pull secret |
| scripts/fetch-{hermes-runtime,harbor-kubernetes}-source.sh | scripts/ — relocated path, exact pinned sources |
| infra/deployment/protected-pr-contract.mjs | release/protected-pr-contract.mjs — exact |
| .github/workflows/ace-openspec.yml | PR verification — reuse pinned actions and strict validation; drop old phase names |

Not copied: legacy runner Dockerfile depends on CBM binary, activation hooks and old transport tests. The standalone CodeGraph image is new. F02 must adapt runner, OAuth and task transport as a complete tested unit; F10 must adapt release publisher, ESO and Flux ownership. Do not claim those pieces are deployed or copy old release artifacts. Shared host services remain owned by existing platform. No secrets transferred.

Also reused the pinned legacy Nix bootstrap (not executed here). The local OCI build script targets an explicitly provisioned BuildKit and emits an archive only. No automatic publishing, live provider action, or deployment is enabled.
