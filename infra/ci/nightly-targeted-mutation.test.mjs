// @ts-check
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = dirname(dirname(dirname(fileURLToPath(import.meta.url))));
const driver = join(root, 'infra/ci/nightly-targeted-mutation.mjs');

/** @param {string} serialized @returns {unknown} */
const decodeJson = (serialized) => {
  /** @type {unknown} */
  const decoded = JSON.parse(serialized);
  return decoded;
};

test('nightly targeted mutation driver kills every configured regression', () => {
  const result = spawnSync(process.execPath, [driver], {
    cwd: root,
    encoding: 'utf8',
    env: { ...process.env, NODE_NO_WARNINGS: '1' },
    maxBuffer: 8 * 1024 * 1024,
  });
  assert.equal(result.status, 0, result.stdout + '\n' + result.stderr);
  assert.deepEqual(decodeJson(result.stdout), {
    schemaVersion: 'ace.targeted-mutation.v1',
    result: 'PASS',
    mutants: [
      {
        id: 'MUT-RELEASE-REJECTED-SOURCE',
        file: 'infra/deployment/deployment-release.mjs',
        test: 'infra/ci/deployment-release.contracts.test.mjs',
        killed: true,
        exitCode: 1,
      },
      {
        id: 'MUT-RELEASE-FAILED-STABLE',
        file: 'infra/deployment/deployment-release.mjs',
        test: 'infra/ci/deployment-release.contracts.test.mjs',
        killed: true,
        exitCode: 1,
      },
      {
        id: 'MUT-OCI-RETAIN-ACTIVE',
        file: 'infra/ci/ghcr-retention.mjs',
        test: 'infra/ci/ghcr-retention.contracts.test.mjs',
        killed: true,
        exitCode: 1,
      },
    ],
  });
});
