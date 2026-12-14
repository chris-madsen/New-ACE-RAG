import { test } from 'node:test';
import assert from 'node:assert/strict';
import { selectImageTargets, selectPendingImages, validateImageDigests, updateDigestVariable } from '../release/deployment-plan.mjs';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
test('legacy change selector: docs skip; codegraph inputs select; unknown paths fail', () => {
  assert.deepEqual(selectImageTargets(['docs/README.md', 'infra/nix/pnpm.nix']), []);
  assert.deepEqual(selectImageTargets(['infra/oci-images/Dockerfile.codegraph']), ['codegraph']);
  assert.throws(() => selectImageTargets(['unknown-input']), /unclassified/);
});
test('unpromoted image not deployable; digest update and catch-up use legacy contract', () => {
  const marker = readFileSync('infra/release/candidate-digests.yaml', 'utf8');
  assert.throws(() => validateImageDigests('local-k3s', marker), /not publishable/);
  assert.deepEqual(selectPendingImages('local-k3s', marker, () => []), ['codegraph', 'harbor-runner']);
  assert.throws(() => updateDigestVariable(marker, 'CODEGRAPH_IMAGE_DIGEST', 'sha256:' + '0'.repeat(64)));
  const digest = 'sha256:' + 'a'.repeat(64);
  assert.deepEqual(validateImageDigests('local-k3s', updateDigestVariable(updateDigestVariable(marker, 'CODEGRAPH_IMAGE_DIGEST', digest), 'HARBOR_RUNNER_IMAGE_DIGEST', digest)), {codegraph:digest, 'harbor-runner':digest});
});

test('all tracked repository files have an explicit image impact classification', () => {
  const paths = execFileSync('git', ['ls-files', '-z']).toString('utf8').split('\0').filter(Boolean);
  assert.deepEqual(selectImageTargets(paths), ['codegraph', 'harbor-runner']);
});

test('native Runner adapter inputs select only the Runner image', () => {
  assert.deepEqual(selectImageTargets(['infra/scripts/harbor_hermes_codex_oauth.py']), ['harbor-runner']);
});

test('changed paths must be canonical repository-relative names', () => {
  for (const path of ['../infra/oci-images/Dockerfile.codegraph', 'infra/oci-images/../README.md', '/infra/oci-images/Dockerfile.codegraph', 'infra\\oci-images\\Dockerfile.codegraph']) {
    assert.throws(() => selectImageTargets([path]), /canonical repository-relative/);
  }
});

test('rejected deployment sources are validated before image selection', () => {
  const marker = readFileSync('infra/release/candidate-digests.yaml', 'utf8');
  assert.throws(() => selectPendingImages('local-k3s', marker, () => [], { codegraph: 'not-a-commit' }), /invalid rejected deployment source/);
  assert.throws(() => selectPendingImages('local-k3s', marker, () => [], { unknown: 'a'.repeat(40) }), /invalid rejected deployment source/);
});
