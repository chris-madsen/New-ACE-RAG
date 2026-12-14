#!/usr/bin/env node
// @ts-check
// Evidence-only dependency inventory and storage comparison; no resolver.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, realpathSync, statSync, writeFileSync, readdirSync } from 'node:fs';
import { join, sep } from 'node:path';

/** @typedef {Readonly<Record<string, unknown>>} JsonObject */
/** @typedef {Record<string, string>} StringMap */
/** @typedef {"project" | "global"} LayoutMode */
/** @typedef {{name?: string, version?: string, integrity?: string, optional?: boolean, os?: string[], cpu?: string[], libc?: string[]}} NpmLockEntry */
/** @typedef {{packages: Record<string, NpmLockEntry>}} NpmLock */
/** @typedef {{resolution?: {integrity?: string}, os?: string[], cpu?: string[], libc?: string[]}} PnpmLockEntry */
/** @typedef {{lockfileVersion: unknown, packages: Record<string, PnpmLockEntry>}} PnpmLock */
/** @typedef {{dependencies: StringMap, devDependencies: StringMap}} PackageManifest */
/** @typedef {{from?: string, version: string, path: string, dependencies?: Record<string, PnpmListDependency>, devDependencies?: Record<string, PnpmListDependency>, optionalDependencies?: Record<string, PnpmListDependency>}} PnpmListDependency */
/** @typedef {{dependencies?: Record<string, PnpmListDependency>, devDependencies?: Record<string, PnpmListDependency>, optionalDependencies?: Record<string, PnpmListDependency>}} PnpmListProject */
/** @typedef {{ids: Set<string>, absentOptional: Set<string>}} Inventory */
/** @typedef {{from: string, version: string, dependencies: Record<string, NormalizedDependency>, devDependencies: Record<string, NormalizedDependency>, optionalDependencies: Record<string, NormalizedDependency>}} NormalizedDependency */

/** @type {readonly ("dependencies" | "devDependencies" | "optionalDependencies")[]} */
const DEPENDENCY_GROUPS = ['dependencies', 'devDependencies', 'optionalDependencies'];
/** @type {readonly ("os" | "cpu")[]} */
const COMPARABLE_PLATFORM_FIELDS = ['os', 'cpu'];

/** @param {unknown} value @returns {value is JsonObject} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {value is string} */
const isString = (value) => typeof value === 'string';
/** @param {unknown} value @returns {value is StringMap} */
const isStringMap = (value) => isRecord(value) && Object.values(value).every(isString);
/** @param {unknown} value @returns {value is string[]} */
const isStringArray = (value) => Array.isArray(value) && value.every(isString);
/** @param {string} path @returns {unknown} */
const read = (path) => JSON.parse(readFileSync(path, 'utf8'));
/** @param {unknown} value @param {string} label @returns {StringMap} */
const stringMapOrEmpty = (value, label) => {
  if (value === undefined) return {};
  if (!isStringMap(value)) throw new TypeError(`${label} must map package names to version strings`);
  return value;
};
/** @param {unknown} value @returns {PackageManifest} */
const decodeManifest = (value) => {
  if (!isRecord(value)) throw new TypeError('package manifest must be an object');
  return {
    dependencies: stringMapOrEmpty(value.dependencies, 'dependencies'),
    devDependencies: stringMapOrEmpty(value.devDependencies, 'devDependencies'),
  };
};
/** @param {unknown} value @returns {NpmLockEntry} */
const decodeNpmEntry = (value) => {
  if (!isRecord(value)
    || (value.name !== undefined && !isString(value.name))
    || (value.version !== undefined && !isString(value.version))
    || (value.integrity !== undefined && !isString(value.integrity))
    || (value.optional !== undefined && typeof value.optional !== 'boolean')
    || (value.os !== undefined && !isStringArray(value.os))
    || (value.cpu !== undefined && !isStringArray(value.cpu))
    || (value.libc !== undefined && !isStringArray(value.libc))) throw new TypeError('invalid npm lock package entry');
  return {
    ...(isString(value.name) ? { name: value.name } : {}),
    ...(isString(value.version) ? { version: value.version } : {}),
    ...(isString(value.integrity) ? { integrity: value.integrity } : {}),
    ...(typeof value.optional === 'boolean' ? { optional: value.optional } : {}),
    ...(isStringArray(value.os) ? { os: value.os } : {}),
    ...(isStringArray(value.cpu) ? { cpu: value.cpu } : {}),
    ...(isStringArray(value.libc) ? { libc: value.libc } : {}),
  };
};
/** @param {unknown} value @returns {NpmLock} */
const decodeNpmLock = (value) => {
  if (!isRecord(value) || !isRecord(value.packages)) throw new TypeError('npm lock packages map is missing');
  /** @type {Record<string, NpmLockEntry>} */
  const packages = {};
  for (const [path, entry] of Object.entries(value.packages)) packages[path] = decodeNpmEntry(entry);
  return { packages };
};
/** @param {unknown} value @returns {PnpmLockEntry} */
const decodePnpmLockEntry = (value) => {
  if (!isRecord(value)) throw new TypeError('invalid pnpm lock package entry');
  let resolution;
  if (value.resolution !== undefined) {
    if (!isRecord(value.resolution) || (value.resolution.integrity !== undefined && !isString(value.resolution.integrity))) {
      throw new TypeError('invalid pnpm lock resolution metadata');
    }
    resolution = { ...(isString(value.resolution.integrity) ? { integrity: value.resolution.integrity } : {}) };
  }
  for (const field of ['os', 'cpu', 'libc']) {
    if (value[field] !== undefined && !isStringArray(value[field])) throw new TypeError(`invalid pnpm lock ${field} metadata`);
  }
  return {
    ...(resolution === undefined ? {} : { resolution }),
    ...(isStringArray(value.os) ? { os: value.os } : {}),
    ...(isStringArray(value.cpu) ? { cpu: value.cpu } : {}),
    ...(isStringArray(value.libc) ? { libc: value.libc } : {}),
  };
};
/** @param {unknown} value @returns {PnpmLock} */
const decodePnpmLock = (value) => {
  if (!isRecord(value) || !isRecord(value.packages)) throw new TypeError('pnpm lock packages map is missing');
  /** @type {Record<string, PnpmLockEntry>} */
  const packages = {};
  for (const [id, entry] of Object.entries(value.packages)) packages[id] = decodePnpmLockEntry(entry);
  return { lockfileVersion: value.lockfileVersion, packages };
};
/** @param {unknown} value @returns {PnpmListDependency} */
const decodePnpmDependency = (value) => {
  if (!isRecord(value) || !isString(value.version) || !isString(value.path)
    || (value.from !== undefined && !isString(value.from))) throw new TypeError('pnpm list dependency identity is invalid');
  /** @param {unknown} group @param {string} label @returns {Record<string, PnpmListDependency> | undefined} */
  const decodeGroup = (group, label) => {
    if (group === undefined) return undefined;
    if (!isRecord(group)) throw new TypeError(`pnpm list ${label} group is invalid`);
    /** @type {Record<string, PnpmListDependency>} */
    const dependencies = {};
    for (const [name, dependency] of Object.entries(group)) dependencies[name] = decodePnpmDependency(dependency);
    return dependencies;
  };
  const dependencies = decodeGroup(value.dependencies, 'dependencies');
  const devDependencies = decodeGroup(value.devDependencies, 'devDependencies');
  const optionalDependencies = decodeGroup(value.optionalDependencies, 'optionalDependencies');
  return {
    ...(isString(value.from) ? { from: value.from } : {}),
    version: value.version,
    path: value.path,
    ...(dependencies === undefined ? {} : { dependencies }),
    ...(devDependencies === undefined ? {} : { devDependencies }),
    ...(optionalDependencies === undefined ? {} : { optionalDependencies }),
  };
};
/** @param {unknown} value @returns {PnpmListProject[]} */
const decodePnpmProjects = (value) => {
  if (!Array.isArray(value)) throw new TypeError('pnpm list output must be an array');
  /** @param {unknown} group @param {string} label @returns {Record<string, PnpmListDependency> | undefined} */
  const decodeGroup = (group, label) => {
    if (group === undefined) return undefined;
    if (!isRecord(group)) throw new TypeError(`pnpm project ${label} group is invalid`);
    /** @type {Record<string, PnpmListDependency>} */
    const dependencies = {};
    for (const [name, dependency] of Object.entries(group)) dependencies[name] = decodePnpmDependency(dependency);
    return dependencies;
  };
  return value.map((project) => {
    if (!isRecord(project)) throw new TypeError('pnpm list project entry must be an object');
    const dependencies = decodeGroup(project.dependencies, 'dependencies');
    const devDependencies = decodeGroup(project.devDependencies, 'devDependencies');
    const optionalDependencies = decodeGroup(project.optionalDependencies, 'optionalDependencies');
    return {
      ...(dependencies === undefined ? {} : { dependencies }),
      ...(devDependencies === undefined ? {} : { devDependencies }),
      ...(optionalDependencies === undefined ? {} : { optionalDependencies }),
    };
  });
};
/** @param {unknown} error @returns {error is NodeJS.ErrnoException} */
const isErrnoError = (error) => error instanceof Error && 'code' in error;

const args = process.argv.slice(2);
/** @param {string | undefined} value @param {string} label @returns {string} */
const requiredArgument = (value, label) => {
  if (value === undefined || value.length === 0) throw new Error(`Usage: qualify-pnpm-layout requires ${label}`);
  return value;
};
if (args.length !== 6) throw new Error('Usage: qualify-pnpm-layout A B STORE OUTPUT project|global FSTYPE');
const a = requiredArgument(args[0], 'A');
const b = requiredArgument(args[1], 'B');
const store = requiredArgument(args[2], 'STORE');
const output = requiredArgument(args[3], 'OUTPUT');
const modeInput = requiredArgument(args[4], 'MODE');
const fstype = requiredArgument(args[5], 'FSTYPE');
if (modeInput !== 'global' && modeInput !== 'project') throw new Error('Invalid pnpm layout mode');
const mode = modeInput;

const manifest = decodeManifest(read(join(a, 'package.json')));
const locked = decodeNpmLock(read(join(a, 'package-lock.json')));
const lockEntries = Object.entries(locked.packages).flatMap(([path, entry]) => {
  if (path.length === 0 || entry.version === undefined) return [];
  const packageName = entry.name ?? path.split('node_modules/').at(-1);
  if (packageName === undefined || packageName.length === 0) throw new TypeError(`npm lock package name is missing for ${path}`);
  return [{ id: `${packageName}@${entry.version}`, entry }];
});
const lockVersions = new Set(lockEntries.map(({ id }) => id));
const optionalVersions = new Set(lockEntries.filter(({ entry }) => entry.optional === true).map(({ id }) => id));
const requiredVersions = new Set(lockEntries.filter(({ entry }) => entry.optional !== true).map(({ id }) => id));
// The native lockfile was decoded by pinned Nix yq, not a local resolver.
const pnpmLock = decodePnpmLock(read(join(output, 'pnpm-lock.json')));
/** @param {readonly string[] | undefined} value @returns {string[]} */
const platform = (value) => [...(value ?? [])].sort();
assert.equal(String(pnpmLock.lockfileVersion), '9.0', 'unexpected pnpm lock format');
assert.deepEqual(Object.keys(pnpmLock.packages).sort(), [...lockVersions].sort(),
  'pnpm and npm lock package identities differ');
const libcMetadataDifferences = [];
for (const { id, entry } of lockEntries) {
  const native = pnpmLock.packages[id];
  assert.ok(typeof entry.integrity === 'string' && entry.integrity.startsWith('sha512-'),
    'npm lock is missing SHA-512: ' + id);
  assert.equal(native?.resolution?.integrity, entry.integrity, 'lock integrity drift: ' + id);
  for (const field of COMPARABLE_PLATFORM_FIELDS) {
    assert.deepEqual(platform(native?.[field]), platform(entry[field]), 'platform metadata drift: ' + id + ' ' + field);
  }
  if (JSON.stringify(platform(native?.libc)) !== JSON.stringify(platform(entry.libc))) {
    // npm's historical lock omits libc for some platform packages. Report
    // this difference, never promote it to all-platform migration parity.
    libcMetadataDifferences.push(id);
  }
}
const direct = Object.entries({ ...manifest.dependencies, ...manifest.devDependencies });
const storeRoot = realpathSync(store) + sep;
/** @type {Record<"a" | "b", Record<string, string>>} */
const targets = { a: {}, b: {} };
/** @type {Array<{label: "a" | "b", root: string}>} */
const worktrees = [{ label: 'a', root: a }, { label: 'b', root: b }];
for (const { label, root } of worktrees) {
  const local = realpathSync(join(root, 'node_modules')) + sep;
  for (const [name, spec] of direct) {
    const target = realpathSync(join(root, 'node_modules', name));
    assert.ok(target.startsWith(mode === 'global' ? storeRoot : local), `unexpected ${mode} target: ${name}`);
    const pkg = decodeManifestPackage(read(join(target, 'package.json')));
    const expected = spec.startsWith('npm:') ? spec.slice(spec.lastIndexOf('@') + 1) : spec;
    assert.equal(pkg.version, expected, `direct version drift: ${name}`);
    targets[label][name] = target;
  }
}
assert.notEqual(realpathSync(join(a, 'node_modules')), realpathSync(join(b, 'node_modules')));
for (const [name] of direct) {
  if (mode === 'global') assert.equal(targets.a[name], targets.b[name], `not one shared global package: ${name}`);
  else assert.notEqual(targets.a[name], targets.b[name], `unexpected shared virtual directory: ${name}`);
}

/** @param {unknown} value @returns {{name: string, version: string}} */
function decodeManifestPackage(value) {
  if (!isRecord(value) || !isString(value.name) || !isString(value.version)) throw new TypeError('installed package manifest lacks name or version');
  return { name: value.name, version: value.version };
}

// Read pnpm's own graph, then the resolved package manifests for exact
// names/versions including aliases. A set comparison is not edge/integrity
// equivalence; platform-excluded lock entries are reported, not called losses.
/** @param {string} label @returns {Inventory} */
function inventory(label) {
  /** @type {Set<string>} */
  const ids = new Set();
  /** @type {Set<string>} */
  const absentOptional = new Set();
  /** @param {string} name @param {PnpmListDependency} dependency */
  const walkDependency = (name, dependency) => {
    assert.equal(typeof dependency.path, 'string', 'pnpm list dependency path is missing');
    // pnpm list includes optional platform variants that were never linked
    // on this host, even under a nested "dependencies" key. Only tolerate
    // ENOENT when the exact npm-lock identity is explicitly optional and
    // no required lock entry has that identity. Never swallow other errors.
    let pkg;
    try {
      pkg = decodeManifestPackage(read(join(dependency.path, 'package.json')));
    } catch (error) {
      const id = `${dependency.from ?? name}@${dependency.version}`;
      if (!isErrnoError(error) || error.code !== 'ENOENT' || !optionalVersions.has(id) || requiredVersions.has(id)) throw error;
      absentOptional.add(id);
      return;
    }
    ids.add(`${pkg.name}@${pkg.version}`);
    for (const group of DEPENDENCY_GROUPS) {
      for (const [childName, child] of Object.entries(dependency[group] ?? {})) walkDependency(childName, child);
    }
  };
  for (const project of decodePnpmProjects(read(join(output, `graph-${label}.json`)))) {
    for (const group of DEPENDENCY_GROUPS) {
      for (const [name, dependency] of Object.entries(project[group] ?? {})) walkDependency(name, dependency);
    }
  }
  assert.ok(ids.size >= direct.length, 'incomplete installed dependency inventory');
  return { ids, absentOptional };
}

// Compare the native list's complete logical tree, not just package IDs.
// Preserve dependency names, kinds, aliases, versions and nesting, including
// repeated/peer contexts. Only paths and presentation metadata are discarded.
/** @param {PnpmListProject | PnpmListDependency} item @returns {{dependencies: Record<string, NormalizedDependency>, devDependencies: Record<string, NormalizedDependency>, optionalDependencies: Record<string, NormalizedDependency>}} */
const normalizeGraph = (item) => {
  /** @param {Record<string, PnpmListDependency> | undefined} group @returns {Record<string, NormalizedDependency>} */
  const normalizeGroup = (group) => {
    /** @type {Record<string, NormalizedDependency>} */
    const normalizedGroup = {};
    for (const [name, dependency] of Object.entries(group ?? {}).sort(([left], [right]) => left.localeCompare(right))) {
      normalizedGroup[name] = { from: dependency.from ?? name, version: dependency.version, ...normalizeGraph(dependency) };
    }
    return normalizedGroup;
  };
  return {
    dependencies: normalizeGroup(item.dependencies),
    devDependencies: normalizeGroup(item.devDependencies),
    optionalDependencies: normalizeGroup(item.optionalDependencies),
  };
};
/** @param {string} label */
const normalized = (label) => decodePnpmProjects(read(join(output, `graph-${label}.json`))).map(normalizeGraph);
const graphA = normalized('a');
assert.deepEqual(graphA, normalized('b'), 'native dependency edges differ across linked worktrees');
writeFileSync(join(output, 'graph-normalized.json'), JSON.stringify(graphA, null, 2) + '\n');
const one = inventory('a'), two = inventory('b');
assert.deepEqual([...one.ids].sort(), [...two.ids].sort(), 'installed graph inventories differ');
assert.deepEqual([...one.absentOptional].sort(), [...two.absentOptional].sort(), 'optional inventory differs');
const introduced = [...one.ids].filter((id) => !lockVersions.has(id)).sort();
const notObserved = [...lockVersions].filter((id) => !one.ids.has(id)).sort();
const missingRequired = [...requiredVersions].filter((id) => !one.ids.has(id)).sort();

// Compare regular files in the direct package trees, without following
// directory symlinks or counting the same inode pair repeatedly.
const pairs = new Set();
let sameInodeFiles = 0, sameInodeBytes = 0, comparedFiles = 0;
/** @param {string} left @param {string} right */
function compareDirectories(left, right) {
  for (const entry of readdirSync(left, { withFileTypes: true })) {
    const x = join(left, entry.name), y = join(right, entry.name);
    if (entry.isDirectory()) compareDirectories(x, y);
    else if (entry.isFile()) {
      const first = statSync(x), second = statSync(y);
      comparedFiles++;
      if (first.dev === second.dev && first.ino === second.ino) {
        const key = `${first.dev}:${first.ino}`;
        if (!pairs.has(key)) {
          pairs.add(key);
          sameInodeFiles++;
          sameInodeBytes += first.size;
        }
      }
    }
  }
}
for (const [name] of direct) {
  const left = targets.a[name];
  const right = targets.b[name];
  if (left === undefined || right === undefined) throw new Error(`direct package target is missing: ${name}`);
  compareDirectories(left, right);
}
const report = { mode, fstype, lockIntegrity: { matched: lockVersions.size, sha512: true, osCpuMatched: true, libcMetadataDifferences: [...new Set(libcMetadataDifferences)].sort() }, nativeGraphEdgesMatched: true, packageVersionInventory: { installed: one.ids.size, npmLock: lockVersions.size, introduced, notObserved, missingRequired, absentOptional: [...one.absentOptional].sort() }, storage: {
  comparedFiles, sameInodeFiles, sameInodeLogicalBytes: sameInodeBytes,
  interpretation: 'same inode proves reuse; distinct inode may be CoW or a copy; this is not extent accounting',
}, migrationParity: introduced.length || missingRequired.length ? 'BLOCKED_VERSION_DRIFT' : 'NOT_CERTIFIED_NPM_EDGES_AND_ALL_PLATFORMS' };
writeFileSync(join(output, 'qualification-report.json'), JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report));
assert.equal(introduced.length, 0, 'pnpm installed versions absent from the source npm lock; review candidate, do not migrate');
assert.equal(missingRequired.length, 0, 'required npm lock versions not observed; review candidate, do not migrate');
if (mode === 'global' || fstype === 'ext4') assert.ok(sameInodeFiles > 0, 'physical file reuse not demonstrated');
