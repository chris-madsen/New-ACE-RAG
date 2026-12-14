// @ts-check
// Offline regression for the pnpm list optional-platform representation.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, linkSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

/** @typedef {{version?: string, integrity?: string, optional?: boolean, os?: string[]}} NpmLockEntry */
/** @typedef {{packages: Record<string, NpmLockEntry>}} NpmLockFixture */
/** @typedef {{resolution: {integrity: string}, os?: string[]}} PnpmLockEntry */
/** @typedef {{lockfileVersion: string, packages: Record<string, PnpmLockEntry>}} PnpmLockFixture */
/** @typedef {{from: string, version: string, path: string, dependencies?: Record<string, GraphDependency>}} GraphDependency */
/** @typedef {{dependencies: Record<string, GraphDependency>}} GraphProject */

const cli = fileURLToPath(new URL('../qualify-pnpm-layout.mjs', import.meta.url));

/** @param {string} path @param {unknown} value */
const writeJson = (path, value) => writeFileSync(path, JSON.stringify(value));

/** @template T @param {Record<string, T>} entries @param {string} key @returns {T} */
const requiredEntry = (entries, key) => {
  const entry = entries[key];
  if (entry === undefined) throw new Error(`fixture entry is missing: ${key}`);
  return entry;
};

test('only known optional absent package identities may be excluded', () => {
  const root = mkdtempSync(join(tmpdir(), 'ace-pnpm-layout-'));
  try {
    const a = join(root, 'a');
    const b = join(root, 'b');
    const store = join(root, 'store');
    const out = join(root, 'out');
    for (const directory of [a, b, store, out]) mkdirSync(directory);
    writeJson(join(a, 'package.json'), { dependencies: { main: '1.0.0' } });
    /** @type {NpmLockFixture} */
    const lock = { packages: {
      '': {},
      'node_modules/main': { version: '1.0.0', integrity: 'sha512-main' },
      'node_modules/platform-other': { version: '2.0.0', integrity: 'sha512-other', optional: true, os: ['darwin'] },
    } };
    writeJson(join(a, 'package-lock.json'), lock);
    /** @type {PnpmLockFixture} */
    const pnpmLock = { lockfileVersion: '9.0', packages: {
      'main@1.0.0': { resolution: { integrity: 'sha512-main' } },
      'platform-other@2.0.0': { resolution: { integrity: 'sha512-other' }, os: ['darwin'] },
    } };
    const nativeLock = join(out, 'pnpm-lock.json');
    writeJson(nativeLock, pnpmLock);
    /** @type {Array<{label: 'a' | 'b', checkout: string}>} */
    const checkouts = [{ label: 'a', checkout: a }, { label: 'b', checkout: b }];
    /** @type {Record<'a' | 'b', GraphProject[]>} */
    const graphs = { a: [], b: [] };
    for (const { label, checkout } of checkouts) {
      const directory = join(checkout, 'node_modules', 'main');
      mkdirSync(directory, { recursive: true });
      if (label === 'a') writeJson(join(directory, 'package.json'), { name: 'main', version: '1.0.0' });
      else linkSync(join(a, 'node_modules', 'main', 'package.json'), join(directory, 'package.json'));
      /** @type {GraphProject} */
      const graph = { dependencies: {
        main: { from: 'main', version: '1.0.0', path: directory, dependencies: {
          'platform-other': { from: 'platform-other', version: '2.0.0', path: join(checkout, 'node_modules', 'platform-other') },
        } },
      } };
      graphs[label] = [graph];
      writeJson(join(out, `graph-${label}.json`), graphs[label]);
    }
    const run = () => spawnSync(process.execPath, [cli, a, b, store, out, 'project', 'ext4'], { encoding: 'utf8' });
    let result = run();
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, /"absentOptional":\["platform-other@2\.0\.0"\]/u);

    // Same versions but different edge name: no longer equivalent.
    const graphB = requiredEntry(graphs, 'b');
    const projectB = graphB[0];
    assert.ok(projectB);
    const mainDependency = requiredEntry(projectB.dependencies, 'main');
    const dependencies = mainDependency.dependencies;
    assert.ok(dependencies);
    const optionalDependency = requiredEntry(dependencies, 'platform-other');
    dependencies['wrong-edge'] = optionalDependency;
    delete dependencies['platform-other'];
    writeJson(join(out, 'graph-b.json'), graphB);
    result = run();
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /native dependency edges differ/u);

    // Restore the original graph without parsing untrusted JSON back to a test fixture type.
    /** @type {GraphProject[]} */
    const expectedGraphB = [{ dependencies: {
      main: { from: 'main', version: '1.0.0', path: join(b, 'node_modules', 'main'), dependencies: {
        'platform-other': { from: 'platform-other', version: '2.0.0', path: join(b, 'node_modules', 'platform-other') },
      } },
    } }];
    graphs.b = expectedGraphB;
    writeJson(join(out, 'graph-b.json'), graphs.b);

    const mainLock = requiredEntry(pnpmLock.packages, 'main@1.0.0');
    mainLock.resolution.integrity = 'sha512-changed';
    writeJson(nativeLock, pnpmLock);
    result = run();
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /lock integrity drift/u);
    mainLock.resolution.integrity = 'sha512-main';
    const platformLock = requiredEntry(pnpmLock.packages, 'platform-other@2.0.0');
    platformLock.os = ['linux'];
    writeJson(nativeLock, pnpmLock);
    result = run();
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /platform metadata drift/u);
    platformLock.os = ['darwin'];
    writeJson(nativeLock, pnpmLock);

    const optionalLock = requiredEntry(lock.packages, 'node_modules/platform-other');
    optionalLock.optional = false;
    writeJson(join(a, 'package-lock.json'), lock);
    result = run();
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /ENOENT/u);
    delete lock.packages['node_modules/platform-other'];
    writeJson(join(a, 'package-lock.json'), lock);
    delete pnpmLock.packages['platform-other@2.0.0'];
    writeJson(nativeLock, pnpmLock);
    result = run();
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /ENOENT/u);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
