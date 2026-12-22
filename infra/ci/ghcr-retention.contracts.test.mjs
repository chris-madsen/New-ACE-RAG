import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { assertUnchangedInventory, decodeReleaseBundle, deletionOrder, planPackageRetention, protectedRegistryRoots } from './ghcr-retention.mjs';

/** @param {number} id @param {number} day @param {string[]} [tags] @returns {{id: number, name: string, created_at: string, updated_at?: string, metadata: {container: {tags: string[]}}}} */
const version = (id, day, tags = [`commit-${id}`]) => ({
  id,
  name: `sha256:${String(id).padStart(64, '0')}`,
  created_at: `2026-12-${String(day).padStart(2, '0')}T00:00:00Z`,
  metadata: { container: { tags } },
});

/** @param {Array<{id: string, digest: string, tags: string[], createdAt: string, active: boolean, newest: boolean, eligible: boolean}>} plan @param {string} id @returns {{id: string, digest: string, tags: string[], createdAt: string, active: boolean, newest: boolean, eligible: boolean}} */
const planEntry = (plan, id) => {
  const entry = plan.find((candidate) => candidate.id === id);
  if (!entry) throw new Error(`missing retention entry ${id}`);
  return entry;
};

/** @param {Array<{id: string, digest: string, tags: string[], createdAt: string, active: boolean, newest: boolean, eligible: boolean}>} plan @param {string} digest @returns {{id: string, digest: string, tags: string[], createdAt: string, active: boolean, newest: boolean, eligible: boolean}} */
const planEntryForDigest = (plan, digest) => {
  const entry = plan.find((candidate) => candidate.digest === digest);
  if (!entry) throw new Error(`missing retention entry for ${digest}`);
  return entry;
};

/** @param {string[]} values @param {number} index @returns {string} */
const digestAt = (values, index) => {
  const value = values[index];
  if (value === undefined) throw new Error(`missing fixture digest ${index}`);
  return value;
};

/** @param {Array<{id: number, name: string, created_at: string, updated_at?: string, metadata: {container: {tags: string[]}}}>} values @param {number} index @returns {{id: number, name: string, created_at: string, updated_at?: string, metadata: {container: {tags: string[]}}}} */
const versionAt = (values, index) => {
  const value = values[index];
  if (value === undefined) throw new Error(`missing fixture version ${index}`);
  return value;
};

test('retention keeps recent versions and every digest still deployed by any target', () => {
  const plan = planPackageRetention({
    versions: [version(1, 1), version(2, 2), version(3, 3), version(4, 4)],
    activeDigests: ['sha256:'.concat('0'.repeat(63), '1')],
    now: '2026-12-05T00:00:00Z',
  });
  assert.deepEqual(plan.map(({ id, eligible, active, newest }) => ({ id, eligible, active, newest })), [
    { id: '4', eligible: false, active: false, newest: true },
    { id: '3', eligible: false, active: false, newest: true },
    { id: '2', eligible: false, active: false, newest: true },
    { id: '1', eligible: false, active: true, newest: false },
  ]);
});

test('retention candidates must be older than the minimum age and outside the recent window', () => {
  const plan = planPackageRetention({
    versions: [version(1, 1), version(2, 2), version(3, 3), version(4, 4)],
    activeDigests: [],
    now: '2026-12-05T00:00:00Z',
  });
  assert.equal(planEntry(plan, '1').eligible, true);
  assert.equal(planEntry(plan, '4').eligible, false);
});

test('malformed package records fail closed', () => {
  assert.throws(() => planPackageRetention({
    versions: [{ id: 1, name: 'latest', created_at: 'yesterday', metadata: {} }],
    activeDigests: [],
    now: '2026-12-05T00:00:00Z',
  }), /malformed GHCR version record/u);
});


test('untagged platform manifests and attestations remain protected regardless of age', () => {
  const versions = [version(1, 1, []), version(2, 1), version(3, 2), version(4, 3), version(5, 4), version(6, 4, [])];
  const plan = planPackageRetention({ versions, activeDigests: [], now: '2026-12-05T00:00:00Z' });
  assert.equal(planEntry(plan, '1').eligible, false);
  assert.equal(planEntry(plan, '6').eligible, false);
  assert.equal(planEntry(plan, '2').eligible, true);
});

test('verified graph retains active and recent OCI descendants but collects orphan manifests', () => {
  const versions = [version(1, 1, []), version(2, 1), version(3, 1, []), version(4, 2),
    version(5, 3), version(6, 4), version(7, 1, [])];
  const digests = versions.map((item) => item.name);
  const child = digestAt(digests, 0);
  const old = digestAt(digests, 1);
  const orphan = digestAt(digests, 2);
  const recentA = digestAt(digests, 3);
  const attestation = digestAt(digests, 6);
  /** @type {Map<string, {children: string[], subject?: string}>} */
  const graph = new Map();
  for (const item of versions) graph.set(item.name, { children: [] });
  graph.set(recentA, { children: [child] });
  graph.set(old, { children: [orphan] });
  graph.set(attestation, { children: [], subject: recentA });
  const plan = planPackageRetention({ versions, activeDigests: [], now: '2026-12-05T00:00:00Z', manifestGraph: graph });
  assert.equal(planEntryForDigest(plan, child).eligible, false);
  assert.equal(planEntryForDigest(plan, attestation).eligible, false);
  assert.deepEqual(deletionOrder(plan, graph).map((entry) => entry.digest), [old, orphan]);
  graph.delete(child);
  assert.throws(() => planPackageRetention({ versions, activeDigests: [], now: '2026-12-05T00:00:00Z', manifestGraph: graph }), /incomplete OCI graph/u);
});

test('recently updated old image versions remain protected', () => {
  const old = { ...version(1, 1), updated_at: '2026-12-04T20:00:00Z' };
  const plan = planPackageRetention({ versions: [old, version(2, 2), version(3, 3), version(4, 4)], activeDigests: [], now: '2026-12-05T00:00:00Z' });
  assert.equal(planEntry(plan, '1').eligible, false);
});

test('retention aborts if another version or parent appears or changes before deletion', () => {
  const versions = [version(1, 1, []), version(2, 2), version(3, 3)];
  assert.doesNotThrow(() => assertUnchangedInventory(versions, [...versions].reverse()));
  assert.throws(() => assertUnchangedInventory(versions, [...versions, version(4, 4)]), /inventory changed/u);
  assert.throws(() => assertUnchangedInventory(versions, versions.slice(1)), /inventory changed/u);
  assert.throws(() => assertUnchangedInventory(versions, [versionAt(versions, 0), {...versionAt(versions, 1), updated_at: '2026-12-05T00:00:00Z'}, versionAt(versions, 2)]), /inventory changed/u);
  assert.throws(() => assertUnchangedInventory(versions, [versionAt(versions, 0), version(2, 2, ['new-tag']), versionAt(versions, 2)]), /inventory changed/u);
});

test('incomplete graph for even an unprotected candidate stops retention', () => {
  const versions = [version(1, 1, []), version(2, 2), version(3, 3), version(4, 4)];
  const graph = new Map(versions.slice(1).map((item) => [item.name, { children: [] }]));
  assert.throws(() => planPackageRetention({ versions, activeDigests: [], now: '2026-12-05T00:00:00Z', manifestGraph: graph }), /incomplete OCI graph/u);
  assert.throws(() => planPackageRetention({ versions: [...versions, versions[0]], activeDigests: [], now: '2026-12-05T00:00:00Z' }), /duplicate registry/u);
});

test('live retention protects all tagged releases, unknown experiments, attestation tags and archived roots',()=>{
  const versions=[version(1,1,['old-experiment']),version(2,1,['sha256-'+ 'a'.repeat(64)]),version(3,1,[]),version(4,1,[]),version(5,1,[])];
  const digests = versions.map((item) => item.name);
  const exp = digestAt(digests, 0);
  const attestation = digestAt(digests, 1);
  const archived = digestAt(digests, 2);
  const orphan = digestAt(digests, 3);
  const release = digestAt(digests, 4);
  /** @type {Map<string, {children: string[], subject?: string}>} */
  const graph = new Map();
  for (const item of versions) graph.set(item.name, { children: [] });
  const roots=protectedRegistryRoots(versions,[release],[archived,'sha256:'+'f'.repeat(64)]);
  assert.deepEqual(new Set(roots),new Set([exp,attestation,archived,release]));
  const plan=planPackageRetention({versions,activeDigests:roots,now:'2026-12-10T00:00:00Z',manifestGraph:graph});
  assert.deepEqual(deletionOrder(plan,graph).map(x=>x.digest),[orphan]);
});

test('decodeReleaseBundle accepts committed release manifests with null or object localControlArchive', () => {
  const dir = 'infra/deployment/releases/local-k3s/versions';
  const files = readdirSync(dir).filter((name) => name.endsWith('.json')).sort();
  assert.ok(files.length > 0);
  for (const file of files) {
    /** @type {unknown} */
    const parsed = JSON.parse(readFileSync(join(dir, file), 'utf8'));
    const bundle = decodeReleaseBundle(parsed);
    assert.ok(bundle.images.length > 0, file);
  }
  assert.throws(() => decodeReleaseBundle({ images: [], localControlArchive: 'bad' }), /local control archive must be an object/u);
});
