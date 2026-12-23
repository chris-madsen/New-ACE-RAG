// Adapt the old ACE exact-bundle restore contract to a job-based Harbor runtime.
// Prepare a version-specific render, not an unconditional live Job creation.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { deploymentConfigDigestForFiles, normalizeDeploymentConfigBytes,
  validateDeploymentReleaseState, rollbackStateToStable } from './deployment-release.mjs';
/** @typedef {Readonly<Record<string, unknown>>} JsonObject */
/** @typedef {"codegraph" | "harbor-runner"} ImageName */
/** @typedef {{schemaVersion: 1, targetKey: string, highestAssignedVersion: string, activeVersion: string | null, stableVersion: string | null, failedVersions: string[], rejectedSources: Partial<Record<ImageName, string>>, lastSourceSha?: string | null}} ReleaseState */
/** @typedef {{path: string, sha256: string}} ConfigFile */
/** @typedef {{name: ImageName, reference: string, sourceSha: string}} BundleImage */
/** @typedef {{schemaVersion: 1, version: string, targetKey: string, sourceMainSha: string, sourceMainTree: string, gitopsConfigSha256: string, configurationFiles: ConfigFile[], images: BundleImage[], charts: {name: string, version: string, reference: string}[]}} CandidateBundle */
/** @typedef {{strategy: string, imageDigestVariables: Record<ImageName, string>, releaseBundle: {configurationPaths: string[]}}} CandidateTarget */
/** @typedef {{operation: "promote" | "rollback", version: string, proposedState: ReleaseState}} DeploymentPlan */

const root = resolve('.');
/** @type {readonly ImageName[]} */
const imageNames = ['codegraph', 'harbor-runner'];
/** @param {unknown} value @returns {value is JsonObject} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {value is ImageName} */
const isImageName = (value) => value === 'codegraph' || value === 'harbor-runner';
/** @param {unknown} value @returns {value is string} */
const isSha = (value) => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);
/** @param {unknown} value @returns {value is string} */
const isSha256 = (value) => typeof value === 'string' && /^[a-f0-9]{64}$/u.test(value);
/** @param {unknown} value @returns {value is string} */
const isVersion = (value) => typeof value === 'string' && /^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$/u.test(value)
  && value.split('.').every((part) => Number.isSafeInteger(Number(part)));
/** @param {string} source @returns {unknown} */
const parseJson = (source) => JSON.parse(source);
/** @param {string} path @returns {unknown} */
const read = (path) => parseJson(readFileSync(resolve(root, path), 'utf8'));
/** @param {...string} args @returns {Buffer} */
const git = (...args) => execFileSync('git', args, { cwd: root, maxBuffer: 32 * 1024 * 1024 });
/** @param {Uint8Array} bytes @returns {string} */
const sha = (bytes) => createHash('sha256').update(bytes).digest('hex');

/** @param {unknown} value @returns {ReleaseState} */
const decodeReleaseState = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.targetKey !== 'string' || value.targetKey.length === 0
    || !isVersion(value.highestAssignedVersion)
    || !(value.activeVersion === null || isVersion(value.activeVersion))
    || !(value.stableVersion === null || isVersion(value.stableVersion)) || !Array.isArray(value.failedVersions)
    || !isRecord(value.rejectedSources)) throw new TypeError('invalid deployment release state');
  /** @type {string[]} */
  const failedVersions = [];
  for (const version of value.failedVersions) {
    if (!isVersion(version) || failedVersions.includes(version)) throw new TypeError('invalid or duplicate failed deployment version');
    failedVersions.push(version);
  }
  /** @type {Partial<Record<ImageName, string>>} */
  const rejectedSources = {};
  for (const [image, source] of Object.entries(value.rejectedSources)) {
    if (!isImageName(image) || !isSha(source)) throw new TypeError(`invalid rejected source for ${image}`);
    rejectedSources[image] = source;
  }
  const rawLastSourceSha = value.lastSourceSha;
  /** @type {string | null | undefined} */
  let lastSourceSha;
  if (rawLastSourceSha === null) lastSourceSha = null;
  else if (rawLastSourceSha === undefined) lastSourceSha = undefined;
  else if (isSha(rawLastSourceSha)) lastSourceSha = rawLastSourceSha;
  else throw new TypeError('invalid last deployment source SHA');
  /** @type {ReleaseState} */
  const state = {
    schemaVersion: 1, targetKey: value.targetKey, highestAssignedVersion: value.highestAssignedVersion,
    activeVersion: value.activeVersion, stableVersion: value.stableVersion, failedVersions, rejectedSources,
    ...(lastSourceSha === undefined ? {} : { lastSourceSha }),
  };
  validateDeploymentReleaseState(state);
  return state;
};

/** @param {unknown} value @returns {CandidateBundle} */
const decodeCandidateBundle = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isVersion(value.version)
    || typeof value.targetKey !== 'string' || !isSha(value.sourceMainSha) || !isSha(value.sourceMainTree)
    || !isSha256(value.gitopsConfigSha256) || !Array.isArray(value.configurationFiles)
    || !Array.isArray(value.images) || !Array.isArray(value.charts)) throw new TypeError('invalid deployment bundle schema');
  /** @type {ConfigFile[]} */
  const configurationFiles = [];
  for (const entry of value.configurationFiles) {
    if (!isRecord(entry) || typeof entry.path !== 'string' || entry.path.length === 0 || !isSha256(entry.sha256)) {
      throw new TypeError('invalid deployment bundle configuration file');
    }
    configurationFiles.push({ path: entry.path, sha256: entry.sha256 });
  }
  if (configurationFiles.length === 0) throw new TypeError('deployment bundle has no configuration files');
  /** @type {BundleImage[]} */
  const images = [];
  for (const entry of value.images) {
    if (!isRecord(entry) || !isImageName(entry.name) || typeof entry.reference !== 'string' || !isSha(entry.sourceSha)
      || images.some((image) => image.name === entry.name)) throw new TypeError('invalid or duplicate deployment bundle image');
    images.push({ name: entry.name, reference: entry.reference, sourceSha: entry.sourceSha });
  }
  if (images.length !== 2 || !images.some((image) => image.name === 'codegraph') || !images.some((image) => image.name === 'harbor-runner')) {
    throw new TypeError('deployment bundle image set is incomplete');
  }
  const charts = value.charts.map((entry) => {
    if (!isRecord(entry) || typeof entry.name !== 'string' || typeof entry.version !== 'string' || typeof entry.reference !== 'string') {
      throw new TypeError('invalid deployment bundle chart');
    }
    return { name: entry.name, version: entry.version, reference: entry.reference };
  });
  return { schemaVersion: 1, version: value.version, targetKey: value.targetKey, sourceMainSha: value.sourceMainSha,
    sourceMainTree: value.sourceMainTree, gitopsConfigSha256: value.gitopsConfigSha256, configurationFiles, images, charts };
};

/** @param {unknown} value @param {string} targetKey @returns {CandidateTarget} */
const decodeCandidateTarget = (value, targetKey) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isRecord(value.strategies) || !isRecord(value.targets)
    || !isRecord(value.targets[targetKey])) throw new TypeError(`deployment target ${targetKey} is missing`);
  const strategies = value.strategies;
  const raw = value.targets[targetKey];
  if (typeof raw.strategy !== 'string' || !Object.hasOwn(strategies, raw.strategy)) throw new TypeError(`deployment target ${targetKey} strategy is invalid`);
  const strategy = strategies[raw.strategy];
  if (!isRecord(strategy) || typeof strategy.kind !== 'string'
    || !isRecord(raw.releaseBundle) || !isRecord(raw.imageDigestVariables)) throw new TypeError(`deployment target ${targetKey} is invalid`);
  const variables = raw.imageDigestVariables;
  if (typeof variables.codegraph !== 'string' || !/^[A-Z][A-Z0-9_]*_DIGEST$/u.test(variables.codegraph)
    || typeof variables['harbor-runner'] !== 'string' || !/^[A-Z][A-Z0-9_]*_DIGEST$/u.test(variables['harbor-runner'])
    || Object.keys(variables).some((name) => name !== 'codegraph' && name !== 'harbor-runner')) {
    throw new TypeError(`deployment target ${targetKey} image variables are incomplete`);
  }
  if (!Array.isArray(raw.releaseBundle.configurationPaths)) throw new TypeError(`deployment target ${targetKey} configuration paths are invalid`);
  /** @type {string[]} */
  const configurationPaths = [];
  for (const path of raw.releaseBundle.configurationPaths) {
    if (typeof path !== 'string') throw new TypeError(`deployment target ${targetKey} has a noncanonical configuration path`);
    const candidatePath = path.endsWith('/') ? path.slice(0, -1) : path;
    if (candidatePath.length === 0 || candidatePath.startsWith('/') || candidatePath.includes('\\')
      || candidatePath.split('/').some((part) => part.length === 0 || part === '.' || part === '..')) {
      throw new TypeError(`deployment target ${targetKey} has a noncanonical configuration path`);
    }
    configurationPaths.push(path);
  }
  return { strategy: raw.strategy, imageDigestVariables: { codegraph: variables.codegraph, 'harbor-runner': variables['harbor-runner'] },
    releaseBundle: { configurationPaths } };
};

/** @param {unknown} stateInput @param {unknown} operationInput @param {unknown} versionInput @returns {DeploymentPlan} */
export function planDeployment(stateInput, operationInput, versionInput) {
  const state = decodeReleaseState(stateInput);
  if (operationInput === 'rollback') {
    if (versionInput !== undefined && typeof versionInput !== 'string') throw new TypeError('rollback version must be a string');
    const next = rollbackStateToStable(state, state.activeVersion);
    if (versionInput && versionInput !== next.activeVersion) throw Error('Rollback must use recorded stable version');
    if (next.activeVersion === null) throw new Error('rollback plan has no stable version');
    return { operation: 'rollback', version: next.activeVersion, proposedState: next };
  }
  if (operationInput !== 'promote' || !isVersion(versionInput) || state.failedVersions.includes(versionInput)) throw Error('Invalid candidate version');
  const proposedState = { ...state, activeVersion: versionInput };
  validateDeploymentReleaseState(proposedState);
  return { operation: 'promote', version: versionInput, proposedState };
}

/** @param {unknown} operationInput @param {unknown} versionInput @param {unknown} outputInput @returns {CandidateBundle} */
export function prepareCandidate(operationInput, versionInput, outputInput) {
  if ((operationInput !== 'promote' && operationInput !== 'rollback') || typeof outputInput !== 'string' || outputInput.length === 0) {
    throw new TypeError('invalid candidate operation or output path');
  }
  const operation = operationInput;
  const output = resolve(root, outputInput);
  const base = 'infra/deployment/releases/local-k3s';
  const state = decodeReleaseState(read(`${base}/state.json`));
  if (state.targetKey !== 'local-k3s') throw new Error('release state target does not match local-k3s');
  const plan = planDeployment(state, operation, versionInput);
  const bundle = decodeCandidateBundle(read(`${base}/versions/${plan.version}.json`));
  if (bundle.version !== plan.version || bundle.targetKey !== state.targetKey) throw Error('Bundle identity mismatch');
  const source = bundle.sourceMainSha;
  if (git('rev-parse', `v${bundle.version}^{commit}`).toString('utf8').trim() !== source) throw Error('Tag/source mismatch');
  git('merge-base', '--is-ancestor', source, 'HEAD');
  const target = decodeCandidateTarget(read('infra/release/deployment-targets.json'), state.targetKey);
  const matches = (/** @type {string} */ path) => target.releaseBundle.configurationPaths.some((pattern) => pattern.endsWith('/')
    ? path.startsWith(pattern) : path === pattern);
  const files = bundle.configurationFiles;
  if (deploymentConfigDigestForFiles(files) !== bundle.gitopsConfigSha256) throw Error('Configuration manifest mismatch');
  /** @type {Map<string, Buffer>} */
  const bytes = new Map();
  for (const file of files) {
    if (!matches(file.path) || file.path.startsWith('/') || file.path.split('/').some((part) => part === '..' || part === '' || part === '.')
      || file.path.includes('\\')) throw Error('Unapproved configuration path');
    const data = git('show', `${source}:${file.path}`);
    if (sha(normalizeDeploymentConfigBytes(data)) !== file.sha256) throw Error(`Configuration bytes differ: ${file.path}`);
    bytes.set(file.path, data);
  }
  /** @type {Map<ImageName, BundleImage>} */
  const images = new Map();
  for (const image of bundle.images) images.set(image.name, image);
  for (const name of imageNames) {
    const image = images.get(name);
    if (image === undefined || !new RegExp(`^ghcr\\.io/chris-madsen/new-ace-${name}@sha256:[a-f0-9]{64}$`, 'u').test(image.reference)
      || image.sourceSha !== source || image.reference.endsWith(`:${'0'.repeat(64)}`)) throw Error(`Unpublished image identity: ${name}`);
    if (state.rejectedSources[name] === image.sourceSha) throw Error('Rejected source cannot be promoted');
  }
  const chart = bundle.charts.find((entry) => entry.name === 'app-template');
  const chartSource = bytes.get('infra/helm/app-template.oci-ref');
  if (chart === undefined || chartSource === undefined || chart.reference !== chartSource.toString('utf8').trim()) throw Error('Chart identity mismatch');
  if (existsSync(output)) throw Error('Output must not exist');
  const runnerImage = images.get('harbor-runner');
  const runnerDigest = runnerImage?.reference.split('@')[1];
  const runnerValues = bytes.get('infra/helm/runner-values.yaml');
  if (runnerImage === undefined || runnerDigest === undefined || runnerValues === undefined) throw Error('Runner rendering inputs are missing');
  const values = runnerValues.toString('utf8');
  if ((values.match(/sha256:0{64}/gu) ?? []).length !== 1) throw Error('Missing unpromoted Runner marker');
  const markers = imageNames.map((name) => {
    const variable = target.imageDigestVariables[name];
    const image = images.get(name);
    const imageDigest = image?.reference.split('@')[1];
    if (image === undefined || imageDigest === undefined) throw Error(`Image render data is missing: ${name}`);
    return `${variable}: "${imageDigest}"\n${variable.replace('_DIGEST', '_SOURCE_SHA')}: "${source}"`;
  }).join('\n') + '\n';
  const planDocument = {
    schemaVersion: 1, operation, version: bundle.version, sourceMainSha: source, images: bundle.images,
    chart: chart.reference, gitopsConfigSha256: bundle.gitopsConfigSha256, previousState: state,
    proposedState: plan.proposedState, status: 'RENDER_CANDIDATE_ONLY',
    requires: 'reviewed shared-platform admission and real Harbor task E2E; no live deployment',
  };
  mkdirSync(output, { recursive: true });
  // Write only target rendering inputs, never restore old workflow code into main.
  for (const [path, data] of bytes) {
    if (!path.startsWith('infra/k8s/') && !path.startsWith('infra/helm/')) continue;
    const destination = resolve(output, 'configuration', path);
    mkdirSync(dirname(destination), { recursive: true });
    writeFileSync(destination, data, { flag: 'wx' });
  }
  writeFileSync(resolve(output, 'runner-values.yaml'), values.replace(/sha256:0{64}/u, runnerDigest), { flag: 'wx' });
  writeFileSync(resolve(output, 'candidate-digests.yaml'), markers, { flag: 'wx' });
  writeFileSync(resolve(output, 'plan.json'), JSON.stringify(planDocument, null, 2) + '\n', { flag: 'wx' });
  return bundle;
}
if(process.argv[1] && pathToFileURL(resolve(process.argv[1])).href===import.meta.url) {
  const [operation,version,out]=process.argv.slice(2);
  if(!out)throw Error('Usage: prepare-deployment-candidate promote|rollback VERSION NEW_OUTPUT_DIRECTORY');
  prepareCandidate(operation,version,out);
}
