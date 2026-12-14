#!/usr/bin/env node
// @ts-check
import { cp, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

/** @typedef {import('node:child_process').SpawnSyncReturns<string>} SpawnResult */
/** @typedef {{id: string, file: string, test: string, before: string, after: string}} Mutation */
/** @typedef {{id: string, file: string, test: string, killed: boolean, exitCode: number | null}} MutationResult */

const root = process.cwd();
const sandbox = await mkdtemp(join(tmpdir(), 'ace-targeted-mutation-'));

/** @param {string} testFile @returns {SpawnResult} */
const runTest = (testFile) => {
  /** @type {NodeJS.ProcessEnv} */
  const env = { ...process.env, NODE_NO_WARNINGS: '1' };
  delete env.NODE_TEST_CONTEXT;
  return spawnSync(
    process.execPath,
    ['--test', testFile],
    {
      cwd: sandbox,
      encoding: 'utf8',
      env,
      maxBuffer: 8 * 1024 * 1024,
    },
  );
};

/**
 * @param {string} source
 * @param {string} before
 * @param {string} after
 * @param {string} label
 * @returns {string}
 */
const replaceExactlyOnce = (source, before, after, label) => {
  const first = source.indexOf(before);
  if (first < 0 || source.indexOf(before, first + before.length) >= 0) {
    throw new Error(label + ': expected mutation anchor exactly once');
  }
  return source.slice(0, first) + after + source.slice(first + before.length);
};

/** @type {Mutation[]} */
const mutations = [
  {
    id: 'MUT-RELEASE-REJECTED-SOURCE',
    file: 'infra/deployment/deployment-release.mjs',
    test: 'infra/ci/deployment-release.contracts.test.mjs',
    before: 'if (rejectedSources[component] === sourceSha) {',
    after: 'if (false) {',
  },
  {
    id: 'MUT-RELEASE-FAILED-STABLE',
    file: 'infra/deployment/deployment-release.mjs',
    test: 'infra/ci/deployment-release.contracts.test.mjs',
    before: "if (validatedState.failedVersions.includes(version)) throw new Error('failed deployment version cannot become stable; promote a new bundle');",
    after: "if (false) throw new Error('failed deployment version cannot become stable; promote a new bundle');",
  },
  {
    id: 'MUT-OCI-RETAIN-ACTIVE',
    file: 'infra/ci/ghcr-retention.mjs',
    test: 'infra/ci/ghcr-retention.contracts.test.mjs',
    before: '&& !active && !newest && !protectedByAge;',
    after: '&& !newest && !protectedByAge;',
  },
];

try {
  await cp(resolve(root, 'infra'), resolve(sandbox, 'infra'), { recursive: true });
  for (const args of [['init', '-q'], ['add', 'infra']]) {
    const result = spawnSync('git', args, { cwd: sandbox, encoding: 'utf8' });
    if (result.status !== 0) throw new Error(result.stderr);
  }
  const baselineTests = [...new Set(mutations.map(({ test }) => test))];
  let baselineFailed = false;
  for (const testFile of baselineTests) {
    const baseline = runTest(testFile);
    if (baseline.status !== 0) {
      process.stderr.write('[mutation] baseline failed for ' + testFile + '\n' + baseline.stdout + '\n' + baseline.stderr + '\n');
      process.exitCode = 2;
      baselineFailed = true;
      break;
    }
  }

  if (!baselineFailed) {
    /** @type {MutationResult[]} */
    const results = [];
    for (const mutation of mutations) {
      const target = resolve(sandbox, mutation.file);
      const original = await readFile(target, 'utf8');
      const mutated = replaceExactlyOnce(original, mutation.before, mutation.after, mutation.id);
      await writeFile(target, mutated, 'utf8');
      let run;
      try {
        run = runTest(mutation.test);
      } finally {
        await writeFile(target, original, 'utf8');
      }

      const killed = run.status !== null
        && run.status !== 0
        && run.error === undefined
        && /not ok|AssertionError|ERR_ASSERTION/u.test(run.stdout + '\n' + run.stderr);
      results.push({
        id: mutation.id,
        file: mutation.file,
        test: mutation.test,
        killed,
        exitCode: run.status,
      });
      if (!killed) {
        process.stderr.write('[mutation] SURVIVED ' + mutation.id + '\n' + run.stdout + '\n' + run.stderr + '\n');
      }
    }

    process.stdout.write(JSON.stringify({
      schemaVersion: 'ace.targeted-mutation.v1',
      result: results.every(({ killed }) => killed) ? 'PASS' : 'FAIL',
      mutants: results,
    }, null, 2) + '\n');

    if (results.some(({ killed }) => !killed)) process.exitCode = 1;
  }
} finally {
  await rm(sandbox, { recursive: true, force: true });
}
