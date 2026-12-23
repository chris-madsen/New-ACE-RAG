#!/usr/bin/env node
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { basename, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/** @typedef {"codegraph" | "harbor-runner"} ImageName */
/** @typedef {string} OciDigest */
/** @typedef {{id: string, name: OciDigest, created_at: string, updated_at?: string, metadata: {container: {tags: string[]}}}} ContainerPackageVersion */
/** @typedef {Omit<ContainerPackageVersion, "id"> & {id: string | number}} PackageVersionInput */
/** @typedef {{children: OciDigest[], subject?: OciDigest}} OciManifest */
/** @typedef {Map<OciDigest, OciManifest>} OciManifestGraph */
/** @typedef {{id: string, digest: OciDigest, tags: string[], createdAt: string, active: boolean, newest: boolean, eligible: boolean}} RetentionEntry */
/** @typedef {{versions: unknown[], activeDigests: OciDigest[], now: string, keepLatest?: number, minimumAgeMs?: number, manifestGraph?: OciManifestGraph}} RetentionInput */
/** @typedef {{digestFile: string, imageDigestVariables: Partial<Record<ImageName, string>>}} DeploymentTarget */
/** @typedef {{tag_name: string}} PublishedRelease */
/** @typedef {{name: string, reference: string}} ReleaseImage */
/** @typedef {{images: ReleaseImage[], localControlArchive?: {images: ReleaseImage[]}}} ReleaseBundle */
/** @typedef {{fingerprint: string, protectedByImage: Map<ImageName, Set<OciDigest>>, localByImage: Map<ImageName, Set<OciDigest>>, pendingRequests: string[]}} ActiveDigestState */

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
/** @type {Record<ImageName, string>} */
const packages = { codegraph: 'new-ace-codegraph', 'harbor-runner': 'new-ace-harbor-runner' };
/** @type {readonly ImageName[]} */
const imageNames = ['codegraph', 'harbor-runner'];
const digestPattern = /^sha256:[a-f0-9]{64}$/u;
const repository = 'chris-madsen/New-ACE-RAG';

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);

/** @param {unknown} value @returns {value is OciDigest} */
const isDigest = (value) => typeof value === 'string' && digestPattern.test(value);

/** @param {unknown} value @returns {value is string} */
const isCommitSha = (value) => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);

/** @param {unknown} value @returns {value is string} */
const isTimestamp = (value) => typeof value === 'string' && Number.isFinite(Date.parse(value));

/** @param {unknown} value @returns {value is ImageName} */
const isImageName = (value) => value === 'codegraph' || value === 'harbor-runner';

/**
 * @param {unknown} value
 * @param {string} label
 * @returns {ContainerPackageVersion}
 */
const decodePackageVersion = (value, label) => {
  if (!isRecord(value) || !isRecord(value.metadata) || !isRecord(value.metadata.container)) {
    throw new TypeError(`${label} must contain a container version record`);
  }
  const rawId = value.id;
  const id = typeof rawId === 'number' && Number.isSafeInteger(rawId) && rawId > 0
    ? String(rawId)
    : typeof rawId === 'string' && /^[1-9][0-9]*$/u.test(rawId) ? rawId : null;
  const tags = value.metadata.container.tags;
  if (id === null || !isDigest(value.name) || !isTimestamp(value.created_at)
    || (value.updated_at !== undefined && !isTimestamp(value.updated_at))
    || !Array.isArray(tags)) {
    throw new TypeError(`${label} has an invalid id, digest, timestamp, or tag list`);
  }
  /** @type {string[]} */
  const validatedTags = [];
  for (const tag of tags) {
    if (typeof tag !== 'string') throw new TypeError(`${label} has a non-string tag`);
    validatedTags.push(tag);
  }
  return {
    id,
    name: value.name,
    created_at: value.created_at,
    ...(typeof value.updated_at === 'string' ? { updated_at: value.updated_at } : {}),
    metadata: { container: { tags: validatedTags } },
  };
};

/** @param {unknown} value @param {string} label @returns {ContainerPackageVersion[]} */
const decodePackageVersions = (value, label) => {
  if (!Array.isArray(value)) throw new TypeError(`${label} must be an array`);
  return value.map((entry, index) => decodePackageVersion(entry, `${label}[${index}]`));
};

/** @param {unknown} value @param {string} label @returns {ContainerPackageVersion[]} */
const decodePaginatedVersions = (value, label) => {
  if (!Array.isArray(value)) throw new TypeError(`${label} pages must be an array`);
  const versions = [];
  for (const [pageIndex, page] of value.entries()) {
    versions.push(...decodePackageVersions(page, `${label} page ${pageIndex + 1}`));
  }
  return versions;
};

/** @param {unknown} value @returns {PublishedRelease[]} */
const decodeReleases = (value) => {
  if (!Array.isArray(value)) throw new TypeError('published releases must be an array');
  return value.map((entry, index) => {
    if (!isRecord(entry) || typeof entry.tag_name !== 'string' || entry.tag_name.length === 0) {
      throw new TypeError(`release ${index + 1} has an invalid tag name`);
    }
    return { tag_name: entry.tag_name };
  });
};

/** @param {unknown} value @returns {PublishedRelease[]} */
const decodePaginatedReleases = (value) => {
  if (!Array.isArray(value)) throw new TypeError('published release pages must be an array');
  const releases = [];
  for (const [pageIndex, page] of value.entries()) {
    if (!Array.isArray(page)) throw new TypeError(`release page ${pageIndex + 1} must be an array`);
    releases.push(...decodeReleases(page));
  }
  return releases;
};

/** @param {unknown} value @returns {OciManifest} */
const decodeOciManifest = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 2) throw new TypeError('unsupported OCI manifest schema');
  const rawManifests = value.manifests === undefined ? [] : value.manifests;
  if (!Array.isArray(rawManifests)) throw new TypeError('OCI manifest children must be an array');
  const children = rawManifests.map((entry) => {
    if (!isRecord(entry) || !isDigest(entry.digest)) throw new TypeError('OCI child has an invalid digest');
    return entry.digest;
  });
  let subject;
  if (value.subject !== undefined) {
    if (!isRecord(value.subject) || !isDigest(value.subject.digest)) throw new TypeError('OCI subject has an invalid digest');
    subject = value.subject.digest;
  }
  return { children, ...(subject === undefined ? {} : { subject }) };
};

/** @param {RetentionInput} input @returns {RetentionEntry[]} */
export const planPackageRetention = ({ versions, activeDigests, now, keepLatest = 3, minimumAgeMs = 24 * 60 * 60 * 1000, manifestGraph } ) => {
  if (!Array.isArray(versions) || !Array.isArray(activeDigests) || !Number.isFinite(Date.parse(now))) {
    throw new TypeError('versions, activeDigests and a valid now timestamp are required');
  }
  /** @type {ContainerPackageVersion[]} */
  const inventory = [];
  for (const [index, version] of versions.entries()) {
    try {
      inventory.push(decodePackageVersion(version, `registry version ${index + 1}`));
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      throw new TypeError(`malformed GHCR version record: ${detail}`);
    }
  }
  if (!Number.isSafeInteger(keepLatest) || keepLatest < 1 || !Number.isSafeInteger(minimumAgeMs) || minimumAgeMs < 0) throw new TypeError('invalid retention bounds');
  if (activeDigests.some((digest) => typeof digest !== 'string' || !digestPattern.test(digest))) {
    throw new TypeError('invalid active OCI digest');
  }
  if (new Set(inventory.map((version) => version.id)).size !== inventory.length
      || new Set(inventory.map((version) => version.name)).size !== inventory.length) throw new Error('duplicate registry inventory identity');
  const timestamp = Date.parse(now);
  const ordered = [...inventory].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  // Keep the latest tagged release versions, not the latest platform children.
  const retainedIds = new Set(ordered.filter((version) => version.metadata.container.tags.length > 0).slice(0, keepLatest).map((version) => String(version.id)));
  /** @type {RetentionEntry[]} */
  const plan = ordered.map((version) => {
    const digest = version.name;
    const tags = version.metadata.container.tags;
    if (typeof digest !== 'string' || !/^sha256:[a-f0-9]{64}$/u.test(digest)
      || !Array.isArray(tags) || tags.some((tag) => typeof tag !== 'string') || !/^[1-9][0-9]*$/u.test(String(version.id)) || !Number.isFinite(Date.parse(version.created_at))) {
      throw new TypeError(`malformed GHCR version record: ${JSON.stringify(version)}`);
    }
    const lastChange = version.updated_at === undefined ? Date.parse(version.created_at) : Date.parse(version.updated_at);
    if (!Number.isFinite(lastChange)) throw new TypeError('malformed version update timestamp');
    const ageMs = timestamp - Math.max(Date.parse(version.created_at), lastChange);
    const protectedByAge = ageMs < minimumAgeMs;
    const active = activeDigests.includes(digest);
    const newest = retainedIds.has(String(version.id));
    const eligible = (manifestGraph !== undefined || tags.length > 0) && !active && !newest && !protectedByAge;
    return { id: String(version.id), digest, tags, createdAt: version.created_at, active, newest, eligible };
  });
  if (manifestGraph === undefined) return plan;
  for (const digest of [...plan.map((entry) => entry.digest), ...activeDigests]) {
    const manifest = manifestGraph.get(digest);
    if (!manifest || manifest.children.some((child) => !digestPattern.test(child) || !manifestGraph.has(child))
        || (manifest.subject !== undefined && (!digestPattern.test(manifest.subject) || !manifestGraph.has(manifest.subject)))) {
      throw new Error('incomplete OCI graph for ' + digest);
    }
  }
  // Protect all OCI children of every retained root, plus attestations
  // attached to a retained subject. Missing inventory is an error, not
  // permission to delete. Without a verified graph, callers only inventory.
  const protectedDigests = new Set([...activeDigests, ...plan.filter((entry) => !entry.eligible).map((entry) => entry.digest)]);
  const stack = [...protectedDigests];
  while (stack.length > 0) {
    const digest = stack.pop();
    if (digest === undefined) throw new Error('protection traversal stack changed unexpectedly');
    const manifest = manifestGraph.get(digest);
    if (!manifest) throw new Error('incomplete OCI graph for ' + digest);
    const referrers = [...manifestGraph].filter(([, value]) => value.subject === digest).map(([key]) => key);
    for (const reference of [...manifest.children, ...(manifest.subject ? [manifest.subject] : []), ...referrers]) {
      if (!protectedDigests.has(reference)) {
        protectedDigests.add(reference);
        stack.push(reference);
      }
    }
  }
  return plan.map((entry) => ({ ...entry, eligible: entry.eligible && !protectedDigests.has(entry.digest) }));
};

/** @param {PackageVersionInput[]} versions @param {OciDigest[]} releases @param {OciDigest[]} [localArchives] @returns {OciDigest[]} */
export const protectedRegistryRoots = (versions, releases, localArchives = []) => {
  const present = new Set(versions.map((version) => version.name));
  return [...new Set([...releases,
    ...localArchives.filter((digest) => present.has(digest)),
    ...versions.filter((version) => version.metadata.container.tags.length > 0).map((version) => version.name),
  ])];
};

/** @param {RetentionEntry[]} plan @param {OciManifestGraph} graph @returns {RetentionEntry[]} */
export const deletionOrder = (plan, graph) => {
  const candidates = new Map(plan.filter((entry) => entry.eligible).map((entry) => [entry.digest, entry]));
  const parents = new Map([...candidates.keys()].map((digest) => [digest, 0]));
  /** @param {OciDigest} digest @returns {OciDigest[]} */
  const references = (digest) => {
    const manifest = graph.get(digest);
    if (!manifest) throw new Error('missing OCI manifest for ' + digest);
    return [...new Set([...manifest.children, ...(manifest.subject ? [manifest.subject] : [])])].filter((child) => candidates.has(child));
  };
  for (const digest of candidates.keys()) for (const child of references(digest)) {
    const count = parents.get(child);
    if (count === undefined) throw new Error('incomplete candidate graph for ' + child);
    parents.set(child, count + 1);
  }
  /** @type {OciDigest[]} */
  const ready = [...parents].filter(([, count]) => count === 0).map(([digest]) => digest);
  /** @type {RetentionEntry[]} */
  const result = [];
  while (ready.length > 0) {
    const digest = ready.pop();
    if (digest === undefined) throw new Error('deletion ordering queue changed unexpectedly');
    const candidate = candidates.get(digest);
    if (!candidate) throw new Error('incomplete candidate graph for ' + digest);
    result.push(candidate);
    for (const child of references(digest)) {
      const count = parents.get(child);
      if (count === undefined) throw new Error('incomplete candidate graph for ' + child);
      const remaining = count - 1;
      parents.set(child, remaining);
      if (remaining === 0) ready.push(child);
    }
  }
  if (result.length !== candidates.size) throw new Error('cyclic OCI manifest graph');
  return result;
};

// Compare the entire remaining package inventory, not merely the version
// about to be deleted: a newly pushed or retagged parent can reference it.
/** @param {PackageVersionInput[]} versions @returns {string} */
export const inventoryFingerprint = (versions) => JSON.stringify(versions.map((version) => ({
  id: String(version.id), name: version.name, created: version.created_at,
  updated: version.updated_at ?? null, tags: [...version.metadata.container.tags].sort(),
})).sort((a, b) => a.id.localeCompare(b.id)));

/** @param {PackageVersionInput[]} expected @param {PackageVersionInput[]} observed @returns {void} */
export const assertUnchangedInventory = (expected, observed) => {
  if (inventoryFingerprint(expected) !== inventoryFingerprint(observed)) {
    throw new Error('registry inventory changed during retention; rerun');
  }
};

/** @param {unknown} value @returns {DeploymentTarget[]} */
const decodeDeploymentTargets = (value) => {
  if (!isRecord(value) || !isRecord(value.targets)) throw new TypeError('deployment targets must contain a targets object');
  return Object.entries(value.targets).map(([key, target]) => {
    if (!isRecord(target) || typeof target.digestFile !== 'string'
      || target.digestFile.length === 0 || target.digestFile.startsWith('/') || target.digestFile.split('/').includes('..')
      || !isRecord(target.imageDigestVariables)) {
      throw new TypeError(`deployment target ${key} is malformed`);
    }
    /** @type {Partial<Record<ImageName, string>>} */
    const imageDigestVariables = {};
    for (const [image, variable] of Object.entries(target.imageDigestVariables)) {
      if (!isImageName(image) || typeof variable !== 'string' || !/^[A-Z][A-Z0-9_]*$/u.test(variable)) {
        throw new TypeError(`deployment target ${key} has an invalid image digest variable`);
      }
      imageDigestVariables[image] = variable;
    }
    if (Object.keys(imageDigestVariables).length === 0) throw new TypeError(`deployment target ${key} has no image digest variables`);
    return { digestFile: target.digestFile, imageDigestVariables };
  });
};

/** @param {unknown} value @param {string} label @param {boolean} [requireKnownImage] @returns {ReleaseImage} */
const decodeReleaseImage = (value, label, requireKnownImage = false) => {
  if (!isRecord(value) || typeof value.name !== 'string' || value.name.length === 0
    || typeof value.reference !== 'string' || value.reference.length === 0
    || (requireKnownImage && !isImageName(value.name))) {
    throw new TypeError(`${label} has an invalid image identity`);
  }
  return { name: value.name, reference: value.reference };
};

/** @param {unknown} value @returns {ReleaseBundle} */
export const decodeReleaseBundle = (value) => {
  if (!isRecord(value) || !Array.isArray(value.images)) throw new TypeError('release bundle must contain an images array');
  const images = value.images.map((image, index) => decodeReleaseImage(image, `release image ${index + 1}`, true));
  let localControlArchive;
  if (value.localControlArchive !== undefined && value.localControlArchive !== null) {
    if (!isRecord(value.localControlArchive)) throw new TypeError('local control archive must be an object');
    const archiveImages = value.localControlArchive.images;
    if (archiveImages !== undefined && !Array.isArray(archiveImages)) throw new TypeError('local archive images must be an array');
    localControlArchive = {
      images: (archiveImages ?? []).map((image, index) => decodeReleaseImage(image, `local archive image ${index + 1}`)),
    };
  }
  return { images, ...(localControlArchive === undefined ? {} : { localControlArchive }) };
};

/** @param {string[]} args @param {string} token @returns {unknown} */
const gh = (args, token) => {
  const output = execFileSync('gh', ['api', ...args], {
  cwd: root,
  encoding: 'utf8',
  env: { ...process.env, GH_TOKEN: token },
  maxBuffer: 10 * 1024 * 1024,
  });
  /** @type {unknown} */
  const value = JSON.parse(output);
  return value;
};

/** @param {Map<ImageName, Set<OciDigest>>} roots @param {ImageName} image @returns {Set<OciDigest>} */
const requiredImageRoots = (roots, image) => {
  const found = roots.get(image);
  if (!found) throw new Error(`missing digest set for ${image}`);
  return found;
};

/** @param {string} token @param {string} main @returns {ActiveDigestState} */
const activeDigests = (token, main) => {
  /** @type {unknown} */
  const rawTargets = JSON.parse(readFileSync(resolve(root, 'infra/release/deployment-targets.json'), 'utf8'));
  const targets = decodeDeploymentTargets(rawTargets);
  /** @type {Map<ImageName, Set<OciDigest>>} */
  const protectedByImage = new Map();
  /** @type {Map<ImageName, Set<OciDigest>>} */
  const localByImage = new Map();
  for (const image of imageNames) {
    protectedByImage.set(image, new Set());
    localByImage.set(image, new Set());
  }
  // Protect all published releases, not only active/stable. Local-only pilot
  // identities are deliberately not passed to remote manifest inspection.
  const releases = decodePaginatedReleases(gh(['--paginate', '--slurp', '/repos/' + repository + '/releases?per_page=100'], token));
  const versionFiles = execFileSync('git', ['ls-files', 'infra/deployment/releases/local-k3s/versions/*.json'], { cwd: root, encoding: 'utf8' }).trim().split('\n').filter(Boolean);
  for (const file of versionFiles) {
    /** @type {unknown} */
    const rawBundle = JSON.parse(readFileSync(resolve(root, file), 'utf8'));
    const bundle = decodeReleaseBundle(rawBundle);
    for (const image of bundle.images) {
      if (!isImageName(image.name)) throw new Error('Invalid release image identity');
      const expectedPrefix = `ghcr.io/chris-madsen/${packages[image.name]}@`;
      if (!image.reference.startsWith(expectedPrefix)) throw new Error('Invalid release image identity');
      const digest = image.reference.slice(expectedPrefix.length);
      if (!isDigest(digest)) throw new Error('Invalid release image digest');
      requiredImageRoots(protectedByImage, image.name).add(digest);
    }
    // A formerly local pilot might later be uploaded without a tag.
    for (const entry of bundle.localControlArchive?.images ?? []) {
      for (const [image, packageName] of Object.entries(packages)) {
        if (!isImageName(image)) throw new Error('Invalid configured package identity');
        const prefix = 'ghcr.io/chris-madsen/' + packageName + '@';
        if (entry.reference.startsWith(prefix)) {
          const digest = entry.reference.slice(prefix.length);
          if (!isDigest(digest)) throw new Error('Invalid benchmark archive digest');
          requiredImageRoots(localByImage, image).add(digest);
        }
      }
    }
  }
  for (const release of releases) {
    if (!/^v[0-9]+\.[0-9]+\.[0-9]+$/u.test(release.tag_name)
      || !versionFiles.some((file) => file.endsWith('/' + release.tag_name.slice(1) + '.json'))) {
      throw new Error('Published release not recorded in ledger; retention deferred');
    }
  }
  for (const target of targets) {
    const raw = readFileSync(resolve(root, target.digestFile), 'utf8');
    for (const [image, variable] of Object.entries(target.imageDigestVariables)) {
      if (!isImageName(image)) throw new Error('Invalid configured package identity');
      if (!variable) continue;
      const match = raw.match(new RegExp(`^${variable}: ["']?(sha256:[a-f0-9]{64})`, 'm'));
      const digest = match?.[1];
      if (digest && !/^sha256:0{64}$/u.test(digest)) requiredImageRoots(protectedByImage, image).add(digest);
    }
  }
  const requests = execFileSync('git', ['ls-files', 'infra/deployment/releases/local-k3s/requests/*.json'], { cwd: root, encoding: 'utf8' }).trim().split('\n').filter(Boolean);
  const pendingRequests = requests.filter((request) => !versionFiles.some((file) => basename(file) === basename(request)));
  return { protectedByImage, localByImage, pendingRequests, fingerprint: JSON.stringify([main, releases.map((release) => release.tag_name).sort(), pendingRequests]) };
};

/** @param {string} packageName @param {OciDigest[]} roots @returns {OciManifestGraph} */
const loadManifestGraph = (packageName, roots) => {
  /** @type {OciManifestGraph} */
  const graph = new Map();
  /** @type {OciDigest[]} */
  const queue = [...roots];
  while (queue.length > 0) {
    const digest = queue.pop();
    if (digest === undefined) throw new Error('manifest traversal queue changed unexpectedly');
    if (graph.has(digest)) continue;
    if (!digestPattern.test(digest)) throw new Error('invalid OCI digest');
    const output = execFileSync('docker', ['buildx', 'imagetools', 'inspect', '--raw', 'ghcr.io/chris-madsen/' + packageName + '@' + digest], {
      encoding: 'utf8', maxBuffer: 8 * 1024 * 1024, timeout: 60_000,
    });
    /** @type {unknown} */
    const rawManifest = JSON.parse(output);
    const manifest = decodeOciManifest(rawManifest);
    graph.set(digest, manifest);
    queue.push(...manifest.children, ...(manifest.subject === undefined ? [] : [manifest.subject]));
  }
  return graph;
};

/** @param {string} token @returns {string} */
const currentMain = (token) => {
  const value = gh(['/repos/' + repository + '/git/ref/heads/main'], token);
  if (!isRecord(value) || !isRecord(value.object) || !isCommitSha(value.object.sha)) {
    throw new TypeError('GitHub main ref response has an invalid commit SHA');
  }
  return value.object.sha;
};

/** @returns {Promise<void>} */
const run = async () => {
  const apply = process.argv.includes('--apply');
  const fixtureIndex = process.argv.indexOf('--versions-json');
  if (apply && (fixtureIndex >= 0 || process.env.RETENTION_NOW !== undefined)) throw new Error('test inputs cannot authorize registry deletion');
  const now = process.env.RETENTION_NOW ?? new Date().toISOString();
  const token = process.env.GH_TOKEN;
  if (!token) throw new Error('GH_TOKEN is required to inspect GHCR package versions');
  const main = currentMain(token);
  const checkout = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
  if (checkout !== main) throw new Error('retention must use current protected main');
  const { protectedByImage, localByImage, pendingRequests, fingerprint } = activeDigests(token, main);
  if (apply && pendingRequests.length > 0) {
    console.log('Deletion deferred: publication requests not yet reconciled into ledger');
    return;
  }
  /** @type {Array<{endpoint: string, entries: RetentionEntry[], versions: ContainerPackageVersion[]}>} */
  const pending = [];
  for (const image of imageNames) {
    const packageName = packages[image];
    const endpoint = '/users/chris-madsen/packages/container/' + packageName + '/versions';
    /** @type {ContainerPackageVersion[]} */
    let versions = [];
    if (fixtureIndex >= 0) {
      const fixture = process.argv[fixtureIndex + 1];
      if (fixture === undefined) throw new Error('--versions-json requires a JSON value');
      /** @type {unknown} */
      const rawFixture = JSON.parse(fixture);
      versions = decodePackageVersions(rawFixture, `${packageName} fixture`);
    } else {
      versions = decodePaginatedVersions(gh(['--paginate', '--slurp', endpoint + '?per_page=100'], token), packageName);
    }
    const active = protectedRegistryRoots(
      versions,
      [...requiredImageRoots(protectedByImage, image)],
      [...requiredImageRoots(localByImage, image)],
    );
    // Validate inventory before querying manifests; no external fixture may authorize deletion.
    planPackageRetention({ versions, activeDigests: active, now });
    const graph = fixtureIndex >= 0 ? undefined : loadManifestGraph(packageName, [...versions.map((version) => version.name), ...active]);
    const plan = graph === undefined
      ? planPackageRetention({ versions, activeDigests: active, now })
      : planPackageRetention({ versions, activeDigests: active, now, manifestGraph: graph });
    process.stdout.write(packageName + ': ' + plan.filter((entry) => entry.eligible).length + ' candidate(s)' + (apply ? ' for deletion' : ' (dry-run)') + '\n');
    for (const entry of plan) {
      process.stdout.write('  ' + (entry.eligible ? 'CANDIDATE' : 'KEEP') + ' ' + entry.digest + ' tags=' + JSON.stringify(entry.tags) + ' created=' + entry.createdAt + '\n');
    }
    if (apply) {
      if (graph === undefined) throw new Error('deletion requires a verified OCI manifest graph');
      pending.push({ endpoint, entries: deletionOrder(plan, graph), versions });
    }
  }
  if (!apply) return;
  for (const { endpoint, entries, versions } of pending) {
    let remaining = versions;
    for (const entry of entries) {
      const inventory = decodePaginatedVersions(gh(['--paginate', '--slurp', endpoint + '?per_page=100'], token), endpoint);
      planPackageRetention({ versions: inventory, activeDigests: [], now });
      assertUnchangedInventory(remaining, inventory);
      const latest = currentMain(token);
      if (latest !== main || activeDigests(token, latest).fingerprint !== fingerprint) throw new Error('deployment or pending promotion changed; rerun retention');
      const current = decodePackageVersion(gh([endpoint + '/' + entry.id], token), `${endpoint}/${entry.id}`);
      const observed = versions.find((version) => String(version.id) === entry.id);
      if (!observed || current.name !== observed.name || current.updated_at !== observed.updated_at
          || JSON.stringify(current.metadata.container.tags) !== JSON.stringify(observed.metadata.container.tags)) {
        throw new Error('registry version changed during retention; rerun');
      }
      execFileSync('gh', ['api', '--method', 'DELETE', endpoint + '/' + entry.id], {
        cwd: root, env: { ...process.env, GH_TOKEN: token }, stdio: 'inherit',
      });
      remaining = remaining.filter((version) => String(version.id) !== entry.id);
      process.stdout.write('DELETED ' + entry.digest + '\n');
    }
  }
};

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  run().catch((error) => {
    process.stderr.write(`${error instanceof Error ? error.message : 'GHCR retention failed'}\n`);
    process.exitCode = 1;
  });
}
