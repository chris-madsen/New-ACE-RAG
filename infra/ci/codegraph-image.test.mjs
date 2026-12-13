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
