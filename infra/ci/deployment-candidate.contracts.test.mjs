// @ts-check
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { planDeployment, prepareCandidate } from '../deployment/prepare-deployment-candidate.mjs';

/** @typedef {{schemaVersion: 1, targetKey: string, highestAssignedVersion: string, activeVersion: string | null, stableVersion: string | null, failedVersions: string[], rejectedSources: Record<string, string>}} ReleaseStateFixture */
/** @type {ReleaseStateFixture} */
const state = {
  schemaVersion: 1, targetKey: 'local-k3s', highestAssignedVersion: '0.2.1', activeVersion: '0.2.1',
  stableVersion: '0.1.1', failedVersions: ['0.2.1'], rejectedSources: {},
};

test('release plan validates unknown state and canonical version counters', () => {
  assert.throws(() => planDeployment(null, 'promote', '0.3.0'), /invalid deployment release state/);
  assert.throws(() => planDeployment({ ...state, failedVersions: [1] }, 'promote', '0.3.0'), /failed deployment version/);
  assert.throws(() => planDeployment(state, 'promote', '00.3.0'), /Invalid candidate version/);
  assert.throws(() => planDeployment(state, 'unknown', '0.3.0'), /Invalid candidate version/);
});

test('candidate preparation rejects missing or malformed releases before creating output', async () => {
  const parent = await mkdtemp(join(tmpdir(), 'ace-deployment-candidate-contract-'));
  const missingVersionOutput = join(parent, 'missing-version');
  const malformedVersionOutput = join(parent, 'malformed-version');
  try {
    assert.throws(() => prepareCandidate('promote', '0.9.9', missingVersionOutput), /activeVersion exceeds the highest assigned deployment version/);
    assert.throws(() => prepareCandidate('promote', '0.1.0', missingVersionOutput), /ENOENT|no such file/);
    assert.throws(() => prepareCandidate('promote', '00.2.1', malformedVersionOutput), /Invalid candidate version/);
    assert.equal(existsSync(missingVersionOutput), false);
    assert.equal(existsSync(malformedVersionOutput), false);
  } finally {
    await rm(parent, { recursive: true, force: true });
  }
});
