# Helm

Use the existing pinned upstream bjw-s-labs app-template OCI chart (app-template.oci-ref) and dedicated values. buildkit-values.yaml is adapted from the trusted legacy builder and uses its published digest; render before any deployment. It deliberately retains rootless BuildKit's Unconfined profiles only in a dedicated trusted build namespace, not task pods. Reuse an existing authorized builder instead of installing another by default. No Helm release is installed by this repository bootstrap.
