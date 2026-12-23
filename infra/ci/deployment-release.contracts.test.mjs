// @ts-check
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { calculateNextDeploymentVersion, classifyDeploymentImpact, combineDeploymentImpacts, allocateDeploymentVersion,
  createInitialReleaseState, validateDeploymentReleaseState, normalizeDeploymentConfigBytes,
  recordDeploymentE2eFailure, recordDeploymentE2ePass, rollbackStateToStable,
  parseDeploymentImpactDeclaration, validateDeploymentImpactDeclaration } from '../deployment/deployment-release.mjs';

/** @typedef {{highestAssignedVersion: string, lastSourceSha: string | null | undefined}} ReleaseLedgerEvidence */

/** @param {string} character @returns {string} */
const sha = (character) => character.repeat(40);

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);

/** @param {string} serialized @returns {unknown} */
const decodeJson = (serialized) => {
  /** @type {unknown} */
  const decoded = JSON.parse(serialized);
  return decoded;
};

/** @param {unknown} value @returns {ReleaseLedgerEvidence} */
const validateReleaseLedger = (value) => {
  assert.equal(validateDeploymentReleaseState(value), true);
  if (!isRecord(value)) throw new Error('release ledger must be a JSON object');
  const highestAssignedVersion = value.highestAssignedVersion;
  const lastSourceSha = value.lastSourceSha;
  if (typeof highestAssignedVersion !== 'string'
    || (lastSourceSha !== undefined && lastSourceSha !== null && typeof lastSourceSha !== 'string')) {
    throw new Error('validated release ledger fields have invalid types');
  }
  return { highestAssignedVersion, lastSourceSha };
};

test('deployment impact derives all changed categories and treats docs/tests as no deployment impact', () => {
  assert.equal(classifyDeploymentImpact([]), 'none');
  assert.equal(classifyDeploymentImpact(['docs/operations/gitops-deployment.md', 'tests/test_example.py']), 'none');
  assert.equal(classifyDeploymentImpact(['src/application/ace-runtime.ts']), 'business-logic');
  assert.equal(classifyDeploymentImpact(['infra/k8s/flux/clusters/local-k3s/sources.yaml']), 'infrastructure');
  assert.equal(classifyDeploymentImpact(['src/application/ace-runtime.ts', 'infra/k8s/flux/clusters/local-k3s/sources.yaml']), 'both');
  assert.equal(classifyDeploymentImpact(['pnpm-workspace.yaml']), 'infrastructure');
  assert.equal(classifyDeploymentImpact(['infra/scripts/harbor_openbao_oauth.py']), 'infrastructure');
  assert.equal(classifyDeploymentImpact(['infra/nix/flake.nix']), 'infrastructure');
  assert.equal(classifyDeploymentImpact(['infra/helm/runner-values.yaml']), 'infrastructure');
});

test('unclassified paths fail closed instead of silently assigning a deployment impact', () => {
  assert.throws(() => classifyDeploymentImpact(['new-runtime-tree/entry.ts']), /unclassified deployment impact/u);
});

test('deployment impact rejects traversal and noncanonical repository paths', () => {
  assert.throws(() => classifyDeploymentImpact(['src/../docs/README.md']), /canonical repository-relative/u);
  assert.throws(() => classifyDeploymentImpact(['src\\..\\docs\\README.md']), /canonical repository-relative/u);
  assert.throws(() => classifyDeploymentImpact(['/src/application/entry.ts']), /canonical repository-relative/u);
});

test('every tracked repository path has an explicit deployment impact category', () => {
  const result = spawnSync('git', ['ls-files', '-z'], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  for (const path of result.stdout.split('\0').filter(Boolean)) {
    assert.doesNotThrow(() => classifyDeploymentImpact([path]), path);
  }
});

test('deployment version counters advance by impact, keep failed numbers consumed, and reset on major', () => {
  assert.equal(calculateNextDeploymentVersion('0.23.44', 'none'), '0.23.44');
  assert.equal(calculateNextDeploymentVersion('0.23.44', 'infrastructure'), '0.24.44');
  assert.equal(calculateNextDeploymentVersion('0.23.44', 'business-logic'), '0.23.45');
  assert.equal(calculateNextDeploymentVersion('0.23.44', 'both'), '0.24.45');
  assert.equal(calculateNextDeploymentVersion('0.0.0', 'infrastructure'), '0.1.0');
  assert.equal(calculateNextDeploymentVersion('0.23.44', 'business-logic', 1), '1.0.0');
  assert.equal(calculateNextDeploymentVersion('1.0.0', 'infrastructure', 1), '1.1.0');
  assert.throws(() => calculateNextDeploymentVersion('1.0.0', 'none', 0), /major version must not decrease/u);
  assert.throws(() => calculateNextDeploymentVersion('0.023.44', 'business-logic'), /invalid deployment version/u);
});

test('deployment configuration fingerprints are stable across Windows CRLF and Git LF checkout bytes', () => {
  assert.deepEqual(normalizeDeploymentConfigBytes(Buffer.from('apiVersion: v1\r\nkind: ConfigMap\r\n', 'utf8')), Buffer.from('apiVersion: v1\nkind: ConfigMap\n', 'utf8'));
});

test('release state advances stable only on E2E pass and never reuses a failed candidate', () => {
  const baseline = {
    schemaVersion: 1,
    targetKey: 'local-k3s',
    highestAssignedVersion: '0.23.43',
    activeVersion: '0.23.43',
    stableVersion: '0.23.43',
    failedVersions: [],
    rejectedSources: {},
  };
  const candidate = allocateDeploymentVersion(baseline, 'business-logic');
  assert.equal(candidate.version, '0.23.44');
  assert.equal(candidate.state.stableVersion, '0.23.43');

  const failed = recordDeploymentE2eFailure(candidate.state, candidate.version, { 'harbor-runner': sha('c') });
  assert.deepEqual(failed.failedVersions, ['0.23.44']);
  assert.deepEqual(failed.rejectedSources, { 'harbor-runner': sha('c') });
  assert.throws(() => recordDeploymentE2ePass(failed, candidate.version), /failed deployment version cannot become stable/u);
  const failedStable = recordDeploymentE2eFailure(baseline, baseline.activeVersion);
  assert.throws(() => rollbackStateToStable(failedStable, baseline.activeVersion), /no stable deployment version exists/u);
  const rolledBack = rollbackStateToStable(failed, '0.23.44');
  assert.equal(rolledBack.activeVersion, '0.23.43');
  assert.equal(rolledBack.highestAssignedVersion, '0.23.44');
  // Relabeling the same rejected source as a new version cannot erase its
  // E2E failure. Only an actually changed source can clear that rejection.
  assert.throws(
    () => allocateDeploymentVersion(rolledBack, 'business-logic', undefined, { 'harbor-runner': sha('c') }),
    /rejected by an earlier E2E run/u,
  );
  assert.deepEqual(rolledBack.rejectedSources, { 'harbor-runner': sha('c') });
  const fixed = allocateDeploymentVersion(rolledBack, 'business-logic', undefined, { 'harbor-runner': sha('d') });
  assert.equal(fixed.version, '0.23.45');
  assert.deepEqual(fixed.state.rejectedSources, {});

  const empty = { ...baseline, stableVersion: null, activeVersion: null };
  const firstCandidate = allocateDeploymentVersion(empty, 'infrastructure');
  const firstFailure = recordDeploymentE2eFailure(firstCandidate.state, firstCandidate.version, { codegraph: sha('e') });
  assert.throws(() => rollbackStateToStable(firstFailure, firstCandidate.version), /no stable deployment version/u);
  const passed = recordDeploymentE2ePass(candidate.state, candidate.version);
  assert.equal(passed.stableVersion, '0.23.44');
});

test('PR declaration is a single explicit impact plus an optional owner-set major', () => {
  assert.deepEqual(parseDeploymentImpactDeclaration('Deployment impact: business-logic\nMajor version: unchanged'), {
    impact: 'business-logic',
    majorVersion: null,
  });
  assert.deepEqual(parseDeploymentImpactDeclaration('Deployment impact: both\nMajor version: 1'), {
    impact: 'both',
    majorVersion: 1,
  });
  assert.throws(() => parseDeploymentImpactDeclaration('Deployment impact: none\nDeployment impact: both'), /exactly one/u);
  assert.throws(() => parseDeploymentImpactDeclaration('Deployment impact: vague\nMajor version: unchanged'), /invalid deployment impact/u);
  assert.throws(() => parseDeploymentImpactDeclaration('Deployment impact: none'), /Major version/u);
});

test('initial release state is independent of legacy product and no release is allocated', () => {
  const state = createInitialReleaseState('local-k3s');
  assert.equal(validateDeploymentReleaseState(state), true);
  const ledger = validateReleaseLedger(decodeJson(readFileSync('infra/deployment/releases/local-k3s/state.json', 'utf8')));
  if (ledger.highestAssignedVersion !== '0.0.0') {
    const bundlePath = 'infra/deployment/releases/local-k3s/versions/' + ledger.highestAssignedVersion + '.json';
    const bundleValue = decodeJson(readFileSync(bundlePath, 'utf8'));
    if (!isRecord(bundleValue)) throw new Error('release bundle must be a JSON object');
    const bundleVersion = bundleValue.version;
    const sourceMainSha = bundleValue.sourceMainSha;
    if (typeof bundleVersion !== 'string' || typeof sourceMainSha !== 'string') {
      throw new Error('validated release bundle fields have invalid types');
    }
    assert.equal(bundleVersion, ledger.highestAssignedVersion);
    assert.equal(sourceMainSha, ledger.lastSourceSha);
  }
  assert.equal(state.highestAssignedVersion, '0.0.0');
  assert.equal(state.activeVersion, null);
  assert.equal(state.stableVersion, null);
  assert.equal(allocateDeploymentVersion(state, 'both').version, '0.1.1');
});

test('runtime behavior and infrastructure changes advance independent counters', () => {
  assert.equal(classifyDeploymentImpact(['infra/scripts/harbor_hermes_codex_oauth.py']), 'business-logic');
  assert.equal(classifyDeploymentImpact(['infra/oci-images/Dockerfile.runner']), 'infrastructure');
  assert.equal(classifyDeploymentImpact(['infra/hermes/tests/runner_profile_smoke.py']), 'none');
  assert.equal(classifyDeploymentImpact(['infra/hermes/harbor-profile.json','infra/nix/flake.lock']), 'both');
  assert.equal(classifyDeploymentImpact(['infra/deployment/releases/local-k3s/versions/0.1.1.json']), 'none');
});

test('combineDeploymentImpacts preserves explicit both rules alone and alongside other categories', () => {
  assert.equal(combineDeploymentImpacts(['both']), 'both');
  assert.equal(combineDeploymentImpacts(['infrastructure', 'both']), 'both');
  assert.equal(combineDeploymentImpacts(['business-logic', 'both']), 'both');
  assert.equal(combineDeploymentImpacts(['none']), 'none');
});
