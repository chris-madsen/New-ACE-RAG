# GitOps boundary

Existing Flux, ESO, OpenBao and k3s are shared platform services. New ACE must use isolated namespaces, repository-scoped GitHub App credentials and immutable OCI digests. No Flux source or HelmRelease is activated here: F02/F10 must first qualify the trusted runner image, dedicated secret paths, authorization and exact deployed E2E. Do not copy Hybrid-RAG releases/state or apply this directory recursively. The task-policy overlay is a rendering candidate, not an installed namespace.


The existing release-qualification overlay is an exact historical rollback
receipt pinned to a pre-standalone Runner. Do not replace its endpoint or mutate
that immutable release. New run configurations use the standalone Runner,
omit legacy gateway options, and require a separately qualified image digest.
