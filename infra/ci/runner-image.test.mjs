import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('Runner stages offline fixture files readable by UID 10001 despite private umask', () => {
  const builder = readFileSync('infra/scripts/build-harbor-runner-image.sh', 'utf8');
  assert.match(builder, /^umask 077$/m);
  assert.match(builder, /^  chmod 0444 "\$context\/harbor_native_\$\{name\}_test\.py"$/m);
  assert.match(builder, /install -m 0444 .*runner_profile_smoke\.py/);
  const dockerfile = readFileSync('infra/oci-images/Dockerfile.runner', 'utf8');
  assert.match(dockerfile, /^USER 10001:10001$/m);
  for (const fixture of ['harbor_native_prune_test.py', 'harbor_native_auxiliary_lineage_test.py', 'harbor_native_usage_test.py', 'harbor_native_direct_route_test.py', 'runner_profile_smoke.py']) {
    assert.ok(dockerfile.includes('source=' + fixture));
    assert.ok(dockerfile.includes('/tmp/' + fixture));
  }
});
