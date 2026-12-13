import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('CodeGraph image declares writable home for its non-root runtime identity', () => {
  const dockerfile = readFileSync('infra/oci-images/Dockerfile.codegraph', 'utf8');
  assert.match(dockerfile, /^RUN install -d -o 10001 -g 10001 -m 0750 \/work$/m);
  assert.match(dockerfile, /^ENV .*\bHOME=\/work$/m);
  assert.match(dockerfile, /^USER 10001:10001$/m);
  assert.ok(dockerfile.indexOf('RUN install -d') < dockerfile.indexOf('USER 10001:10001'));
});

test('CodeGraph OCI starts as a Harbor task pod and still supports standalone use', () => {
  const dockerfile = readFileSync('infra/oci-images/Dockerfile.codegraph', 'utf8');
  // Harbor@33e3a17 src/harbor/environments/kubernetes_base.py:
  // container command is unspecified; pod args are ["sleep", "infinity"].
  // Therefore an image ENTRYPOINT would be prepended to those args.
  assert.doesNotMatch(dockerfile, /^\s*ENTRYPOINT\s/m);
  assert.match(dockerfile, /^CMD \["\/opt\/codegraph\/bin\/codegraph"\]$/m);
});
