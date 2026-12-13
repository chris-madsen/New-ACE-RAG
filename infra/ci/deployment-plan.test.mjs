import { test } from 'node:test';
import assert from 'node:assert/strict';
import { selectImageTargets, selectPendingImages, validateImageDigests, updateDigestVariable } from '../release/deployment-plan.mjs';
import { readFileSync } from 'node:fs';
test('legacy change selector: docs skip; codegraph inputs select; unknown paths fail', () => {
  assert.deepEqual(selectImageTargets(['docs/README.md', 'infra/nix/pnpm.nix']), []);
  assert.deepEqual(selectImageTargets(['infra/oci-images/Dockerfile.codegraph']), ['codegraph']);
  assert.throws(() => selectImageTargets(['unknown-input']), /unclassified/);
});
test('unpromoted image not deployable; digest update and catch-up use legacy contract', () => {
  const marker = readFileSync('infra/release/candidate-digests.yaml', 'utf8');
  assert.throws(() => validateImageDigests('local-k3s', marker), /not publishable/);
  assert.deepEqual(selectPendingImages('local-k3s', marker, () => []), ['codegraph']);
  assert.throws(() => updateDigestVariable(marker, 'CODEGRAPH_IMAGE_DIGEST', 'sha256:' + '0'.repeat(64)));
  const digest = 'sha256:' + 'a'.repeat(64);
  assert.deepEqual(validateImageDigests('local-k3s', updateDigestVariable(marker, 'CODEGRAPH_IMAGE_DIGEST', digest)), {codegraph:digest});
});
