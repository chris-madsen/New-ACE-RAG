#!/usr/bin/env node
// @ts-check
// Version, impact, state and manifest hashing contracts reused from Hybrid-RAG 68bcf196bc39405dc650f9439625553476ec6a20.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

/** @typedef {"codegraph" | "harbor-runner"} ImageName */
/** @typedef {"none" | "infrastructure" | "business-logic" | "both"} DeploymentImpact */
/** @typedef {DeploymentImpact | "release-promotion" | "rollback"} DeclaredDeploymentImpact */
/** @typedef {{major: number, infrastructure: number, logic: number}} DeploymentVersionCounters */
/** @typedef {{path: string, impact: DeploymentImpact}} ImpactRule */
/** @typedef {{schemaVersion: 1, rules: ImpactRule[]}} ImpactConfig */
/** @typedef {{kind: string}} DeploymentStrategy */
/** @typedef {{initialVersion: string, versionPolicyFile: string}} ReleaseBundleConfig */
/** @typedef {{strategy: string, releaseBundle?: ReleaseBundleConfig}} DeploymentTarget */
/** @typedef {{targetKey: string, strategy: string, releaseBundle?: ReleaseBundleConfig}} ResolvedDeploymentTarget */
/** @typedef {{schemaVersion: 1, strategies: Record<string, DeploymentStrategy>, targets: Record<string, DeploymentTarget>}} DeploymentTargets */
/** @typedef {{schemaVersion: 1, componentOrder: ImageName[], nonImageInputs: string[], images: Record<ImageName, string[]>, imageExclusions: Record<ImageName, string[]>}} ImageBuildInputs */
/** @typedef {{schemaVersion: 1, major: number, initialSourceSha: string}} VersionPolicy */
/** @typedef {{schemaVersion: 1, targetKey: string, highestAssignedVersion: string, activeVersion: string | null, stableVersion: string | null, failedVersions: string[], rejectedSources: Partial<Record<ImageName, string>>, lastSourceSha?: string | null}} DeploymentReleaseState */
/** @typedef {{path: string, sha256: string}} DeploymentConfigFile */

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
/** @type {readonly ImageName[]} */
const imageNames = ['codegraph', 'harbor-runner'];
/** @param {string} relativePath @returns {unknown} */
const readJson = (relativePath) => {
  /** @type {unknown} */
  const value = JSON.parse(readFileSync(resolve(root, relativePath), 'utf8'));
  return value;
};

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {value is ImageName} */
const isImageName = (value) => value === 'codegraph' || value === 'harbor-runner';
/** @param {unknown} value @returns {value is DeploymentImpact} */
const isDeploymentImpact = (value) => value === 'none' || value === 'infrastructure' || value === 'business-logic' || value === 'both';
/** @param {unknown} value @returns {value is DeclaredDeploymentImpact} */
const isDeclaredDeploymentImpact = (value) => isDeploymentImpact(value) || value === 'release-promotion' || value === 'rollback';
/** @param {unknown} value @returns {value is string} */
const isGitSha = (value) => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);
/** @param {unknown} value @returns {value is string} */
const isRelativeRepositoryPath = (value) => typeof value === 'string' && value.length > 0 && !value.startsWith('/')
  && !value.includes('\\') && value.split('/').every((part) => part !== '' && part !== '.' && part !== '..');
/** @param {unknown} value @returns {value is string} */
const isImpactRulePath = (value) => typeof value === 'string' && value.length > 0 && !value.startsWith('/')
  && !value.includes('\\') && value.split('/').every((part, index, parts) => part !== '.' && part !== '..'
    && (part !== '' || index === parts.length - 1));

/** @param {unknown} value @param {string} label @returns {string[]} */
const decodePathList = (value, label) => {
  if (!Array.isArray(value)) throw new TypeError(`${label} must be an array`);
  /** @type {string[]} */
  const paths = [];
  for (const path of value) {
    if (!isImpactRulePath(path)) throw new TypeError(`${label} contains an invalid repository path`);
    paths.push(path);
  }
  return paths;
};

/** @param {unknown} value @returns {ImpactConfig} */
const decodeImpactConfig = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !Array.isArray(value.rules)) throw new TypeError('invalid deployment impact configuration');
  /** @type {ImpactRule[]} */
  const rules = value.rules.map((entry, index) => {
    if (!isRecord(entry) || !isImpactRulePath(entry.path) || !isDeploymentImpact(entry.impact)) {
      throw new TypeError(`deployment impact rule ${index + 1} is invalid`);
    }
    return { path: entry.path, impact: entry.impact };
  });
  return { schemaVersion: 1, rules };
};

/** @param {unknown} value @returns {ImageBuildInputs} */
const decodeImageBuildInputs = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !Array.isArray(value.componentOrder)
    || !Array.isArray(value.nonImageInputs) || !isRecord(value.images) || !isRecord(value.imageExclusions)) {
    throw new TypeError('invalid image build input configuration');
  }
  /** @type {ImageName[]} */
  const componentOrder = [];
  for (const name of value.componentOrder) {
    if (!isImageName(name)) throw new TypeError('invalid image component order');
    componentOrder.push(name);
  }
  if (componentOrder.length !== imageNames.length || new Set(componentOrder).size !== componentOrder.length
    || imageNames.some((name) => !componentOrder.includes(name))) throw new TypeError('invalid image component order');
  const nonImageInputs = decodePathList(value.nonImageInputs, 'non-image inputs');
  /** @type {Record<ImageName, string[]>} */
  const images = { codegraph: [], 'harbor-runner': [] };
  /** @type {Record<ImageName, string[]>} */
  const imageExclusions = { codegraph: [], 'harbor-runner': [] };
  for (const image of componentOrder) {
    const inputs = value.images[image];
    const exclusions = value.imageExclusions[image];
    images[image] = decodePathList(inputs, `${image} image inputs`);
    imageExclusions[image] = decodePathList(exclusions, `${image} image exclusions`);
  }
  if (Object.keys(value.images).some((image) => !isImageName(image))
    || Object.keys(value.imageExclusions).some((image) => !isImageName(image))) {
    throw new TypeError('unknown image in build input configuration');
  }
  return { schemaVersion: 1, componentOrder: [...componentOrder], nonImageInputs: [...nonImageInputs], images, imageExclusions };
};

/** @param {unknown} value @returns {DeploymentTargets} */
const decodeDeploymentTargets = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isRecord(value.strategies) || !isRecord(value.targets)) {
    throw new TypeError('invalid deployment target configuration');
  }
  /** @type {Record<string, DeploymentStrategy>} */
  const strategies = {};
  for (const [name, rawStrategy] of Object.entries(value.strategies)) {
    if (!isRecord(rawStrategy) || typeof rawStrategy.kind !== 'string' || rawStrategy.kind.length === 0) {
      throw new TypeError(`invalid deployment strategy ${name}`);
    }
    strategies[name] = { kind: rawStrategy.kind };
  }
  /** @type {Record<string, DeploymentTarget>} */
  const targets = {};
  for (const [key, rawTarget] of Object.entries(value.targets)) {
    if (!isRecord(rawTarget) || typeof rawTarget.strategy !== 'string' || !Object.hasOwn(strategies, rawTarget.strategy)) {
      throw new TypeError(`invalid deployment target ${key}`);
    }
    /** @type {ReleaseBundleConfig | undefined} */
    let releaseBundle;
    if (rawTarget.releaseBundle !== undefined) {
      if (!isRecord(rawTarget.releaseBundle) || typeof rawTarget.releaseBundle.initialVersion !== 'string'
        || !isRelativeRepositoryPath(rawTarget.releaseBundle.versionPolicyFile)) {
        throw new TypeError(`invalid release bundle configuration for ${key}`);
      }
      releaseBundle = {
        initialVersion: rawTarget.releaseBundle.initialVersion,
        versionPolicyFile: rawTarget.releaseBundle.versionPolicyFile,
      };
    }
    targets[key] = { strategy: rawTarget.strategy, ...(releaseBundle === undefined ? {} : { releaseBundle }) };
  }
  return { schemaVersion: 1, strategies, targets };
};

/** @param {unknown} value @returns {VersionPolicy} */
const decodeVersionPolicy = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.major !== 'number'
    || !Number.isSafeInteger(value.major) || value.major < 0 || !isGitSha(value.initialSourceSha)) {
    throw new TypeError('deployment version policy is invalid');
  }
  return { schemaVersion: 1, major: value.major, initialSourceSha: value.initialSourceSha };
};

const deploymentTargets = decodeDeploymentTargets(readJson('infra/release/deployment-targets.json'));
const impactConfig = decodeImpactConfig(readJson('infra/release/deployment-impact.json'));
const imageBuildInputs = decodeImageBuildInputs(readJson('infra/release/image-build-inputs.json'));
/** @type {Set<DeploymentImpact>} */
const allowedImpacts = new Set(['none', 'infrastructure', 'business-logic', 'both']);
const declaredImpacts = new Set([...allowedImpacts, 'release-promotion', 'rollback']);
/** @param {string} targetKey @returns {DeploymentTarget} */
/** @param {string} targetKey @returns {ResolvedDeploymentTarget} */
const resolveTarget = (targetKey) => {
  if (typeof targetKey !== 'string' || !Object.hasOwn(deploymentTargets.targets, targetKey)) throw new Error(`unknown deployment target: ${targetKey}`);
  const target = deploymentTargets.targets[targetKey];
  if (!target) throw new Error(`unknown deployment target: ${targetKey}`);
  if (!Object.hasOwn(deploymentTargets.strategies, target.strategy)) throw new Error(`unknown deployment strategy for target: ${targetKey}`);
  return { targetKey, ...target };
};
/** @param {string} value @returns {DeploymentVersionCounters} */
const parseVersion = (value) => {
  if (typeof value !== 'string' || !/^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$/u.test(value)) {
    throw new TypeError('invalid deployment version; expected major.infra.logic');
  }
  const [majorText, infrastructureText, logicText] = value.split('.');
  if (majorText === undefined || infrastructureText === undefined || logicText === undefined) {
    throw new TypeError('invalid deployment version; expected three counters');
  }
  const counters = [Number(majorText), Number(infrastructureText), Number(logicText)];
  if (!counters.every(Number.isSafeInteger)) throw new TypeError('deployment version counter is out of range');
  const [major, infrastructure, logic] = counters;
  if (major === undefined || infrastructure === undefined || logic === undefined) throw new Error('deployment version parser invariant failed');
  return { major, infrastructure, logic };
};

/** @param {string} path @param {string} rulePath @returns {boolean} */
const pathMatches = (path, rulePath) => rulePath.endsWith('/') ? path.startsWith(rulePath) : path === rulePath;
/** @param {string} path @returns {DeploymentImpact} */
const explicitImpact = (path) => {
  const matches = impactConfig.rules.filter((rule) => pathMatches(path, rule.path));
  if (matches.length > 0) {
    const mostSpecific = Math.max(...matches.map((rule) => rule.path.length));
    const impacts = new Set(matches.filter((rule) => rule.path.length === mostSpecific).map((rule) => rule.impact));
    if (impacts.size !== 1) throw new Error(`ambiguous deployment impact rules for path: ${path}`);
    const impact = impacts.values().next().value;
    if (!isDeploymentImpact(impact)) throw new Error(`invalid deployment impact rule for path: ${path}`);
    return impact;
  }

  const componentInputs = imageNames.flatMap((component) => imageBuildInputs.images[component]
    .filter((input) => pathMatches(path, input) && !imageBuildInputs.imageExclusions[component].includes(path)));
  if (componentInputs.length > 0) return 'business-logic';
  if (imageBuildInputs.nonImageInputs.some((input) => pathMatches(path, input))) return 'none';
  throw new Error(`unclassified deployment impact path: ${path}`);
};

/** @param {readonly DeploymentImpact[]} values @returns {DeploymentImpact} */
export const combineDeploymentImpacts = (values) => {
  const impacts = new Set(values);
  if (impacts.has('both')) return 'both';
  const infrastructure = impacts.has('infrastructure');
  const logic = impacts.has('business-logic');
  if (infrastructure && logic) return 'both';
  if (infrastructure) return 'infrastructure';
  if (logic) return 'business-logic';
  return 'none';
};

/** @param {unknown} changedPaths @returns {DeploymentImpact} */
export const classifyDeploymentImpact = (changedPaths) => {
  if (!Array.isArray(changedPaths)) throw new TypeError('changed paths must be an array');
  /** @type {string[]} */
  const paths = [];
  for (const path of changedPaths) {
    if (!isRelativeRepositoryPath(path)) throw new TypeError('changed paths must be canonical repository-relative strings');
    paths.push(path);
  }
  return combineDeploymentImpacts(paths.map(explicitImpact));
};

/** @param {unknown} currentVersion @param {unknown} impact @param {unknown} [requestedMajor] @returns {string} */
export const calculateNextDeploymentVersion = (currentVersion, impact, requestedMajor = undefined) => {
  if (typeof currentVersion !== 'string') throw new TypeError('current deployment version must be a string');
  const current = parseVersion(currentVersion);
  if (!isDeploymentImpact(impact)) throw new TypeError('invalid deployment impact');
  if (requestedMajor !== undefined) {
    if (typeof requestedMajor !== 'number' || !Number.isSafeInteger(requestedMajor) || requestedMajor < current.major) throw new TypeError('major version must not decrease');
    if (requestedMajor > current.major) return `${requestedMajor}.0.0`;
  }
  if (impact === 'none') return currentVersion;
  const infrastructure = current.infrastructure + (impact === 'infrastructure' || impact === 'both' ? 1 : 0);
  const logic = current.logic + (impact === 'business-logic' || impact === 'both' ? 1 : 0);
  return `${current.major}.${infrastructure}.${logic}`;
};

/** @param {DeploymentVersionCounters} left @param {DeploymentVersionCounters} right @returns {number} */
const compareVersions = (left, right) => left.major - right.major
  || left.infrastructure - right.infrastructure
  || left.logic - right.logic;

/** @param {unknown} value @param {string} label @returns {string | null} */
const decodeNullableVersion = (value, label) => {
  if (value === null) return null;
  if (typeof value !== 'string') throw new TypeError(`${label} must be a version string or null`);
  parseVersion(value);
  return value;
};

/** @param {unknown} value @returns {Partial<Record<ImageName, string>>} */
const decodeRejectedSources = (value) => {
  if (!isRecord(value)) throw new TypeError('rejected deployment sources are invalid');
  /** @type {Partial<Record<ImageName, string>>} */
  const sources = {};
  for (const [component, sourceSha] of Object.entries(value)) {
    if (!isImageName(component) || !isGitSha(sourceSha) || /^0{40}$/u.test(sourceSha)) {
      throw new TypeError(`rejected deployment source is invalid for ${component}`);
    }
    sources[component] = sourceSha;
  }
  return sources;
};

/** @param {unknown} value @returns {DeploymentReleaseState} */
const validateReleaseState = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.targetKey !== 'string'
    || typeof value.highestAssignedVersion !== 'string' || !Array.isArray(value.failedVersions)) {
    throw new TypeError('invalid deployment release state');
  }
  const target = resolveTarget(value.targetKey);
  if (target.releaseBundle === undefined) throw new Error(`unknown deployment release-state target: ${value.targetKey}`);
  const highestAssignedVersion = value.highestAssignedVersion;
  const highest = parseVersion(highestAssignedVersion);
  const activeVersion = decodeNullableVersion(value.activeVersion, 'activeVersion');
  const stableVersion = decodeNullableVersion(value.stableVersion, 'stableVersion');
  if (activeVersion !== null && compareVersions(parseVersion(activeVersion), highest) > 0) {
    throw new Error('activeVersion exceeds the highest assigned deployment version');
  }
  if (stableVersion !== null && compareVersions(parseVersion(stableVersion), highest) > 0) {
    throw new Error('stableVersion exceeds the highest assigned deployment version');
  }
  /** @type {string[]} */
  const failedVersions = [];
  for (const version of value.failedVersions) {
    if (typeof version !== 'string') throw new TypeError('failed deployment versions must be strings');
    const parsed = parseVersion(version);
    if (compareVersions(parsed, highest) > 0) throw new Error('failed deployment version exceeds the highest assigned version');
    failedVersions.push(version);
  }
  if (new Set(failedVersions).size !== failedVersions.length) throw new Error('failed deployment versions must be unique');
  const rejectedSources = decodeRejectedSources(value.rejectedSources ?? {});
  const lastSourceSha = value.lastSourceSha;
  if (lastSourceSha !== undefined && lastSourceSha !== null && !isGitSha(lastSourceSha)) {
    throw new TypeError('deployment release state source SHA is invalid');
  }
  return {
    schemaVersion: 1,
    targetKey: value.targetKey,
    highestAssignedVersion,
    activeVersion,
    stableVersion,
    failedVersions,
    rejectedSources,
    ...(lastSourceSha === undefined ? {} : { lastSourceSha }),
  };
};

/** @param {unknown} state @returns {boolean} */
export const validateDeploymentReleaseState = (state) => {
  validateReleaseState(state);
  return true;
};

/** @param {string} targetKey @returns {DeploymentReleaseState} */
export const createInitialReleaseState = (targetKey) => {
  const target = resolveTarget(targetKey);
  const releaseBundle = target.releaseBundle;
  if (!releaseBundle) throw new Error(`target ${targetKey} has no release bundle configuration`);
  const initialVersion = releaseBundle.initialVersion;
  const initialCounters = parseVersion(initialVersion);
  const policy = decodeVersionPolicy(readJson(releaseBundle.versionPolicyFile));
  if (policy.major !== initialCounters.major) throw new Error('deployment major version does not match version policy');
  return {
    schemaVersion: 1,
    targetKey,
    highestAssignedVersion: initialVersion,
    activeVersion: null,
    stableVersion: null,
    failedVersions: [],
    rejectedSources: {},
    lastSourceSha: policy.initialSourceSha,
  };
};

/** @param {unknown} state @param {unknown} impact @param {unknown} [requestedMajor] @param {unknown} [promotedSources] @param {unknown} [sourceMainSha] @returns {{version: string, state: DeploymentReleaseState}} */
export const allocateDeploymentVersion = (state, impact, requestedMajor = undefined, promotedSources = {}, sourceMainSha = undefined) => {
  const validatedState = validateReleaseState(state);
  if (!isDeploymentImpact(impact)) throw new TypeError('invalid deployment impact');
  if (impact === 'none') throw new Error('no deployment version is allocated for no-impact changes');
  if (sourceMainSha !== undefined && !isGitSha(sourceMainSha)) throw new TypeError('release source must be an exact Git SHA');
  const version = calculateNextDeploymentVersion(validatedState.highestAssignedVersion, impact, requestedMajor);
  const sources = decodeRejectedSources(promotedSources);
  const rejectedSources = { ...validatedState.rejectedSources };
  for (const [component, sourceSha] of Object.entries(sources)) {
    if (!isImageName(component) || sourceSha === undefined) throw new TypeError(`promoted source SHA is invalid for ${component}`);
    // A changed source can supersede an earlier failed candidate. Merely
    // assigning the same failed source a new release number cannot.
    if (rejectedSources[component] === sourceSha) {
      throw new Error(`promoted source for ${component} was rejected by an earlier E2E run; new source required`);
    }
    delete rejectedSources[component];
  }
  return {
    version,
    state: { ...validatedState, highestAssignedVersion: version, activeVersion: version, rejectedSources, ...(sourceMainSha === undefined ? {} : { lastSourceSha: sourceMainSha }) },
  };
};

/** @param {unknown} expected @param {unknown} observed @returns {void} */
export const assertDeploymentEvidenceBase = (expected, observed) => {
  if (!isGitSha(expected) || observed !== expected) {
    throw new DeploymentInspectionBlocked('main advanced during E2E; refusing to publish stale evidence');
  }
};

/** @param {unknown} state @param {string} version @returns {DeploymentReleaseState} */
export const recordDeploymentE2ePass = (state, version) => {
  const validatedState = validateReleaseState(state);
  parseVersion(version);
  if (validatedState.activeVersion !== version) throw new Error('E2E result does not match the active deployment version');
  if (validatedState.failedVersions.includes(version)) throw new Error('failed deployment version cannot become stable; promote a new bundle');
  return { ...validatedState, stableVersion: version };
};

/** @param {unknown} state @param {string} version @param {unknown} [failedSources] @returns {DeploymentReleaseState} */
export const recordDeploymentE2eFailure = (state, version, failedSources = {}) => {
  const validatedState = validateReleaseState(state);
  parseVersion(version);
  if (validatedState.activeVersion !== version) throw new Error('E2E result does not match the active deployment version');
  const failed = decodeRejectedSources(failedSources);
  const rejectedSources = { ...validatedState.rejectedSources, ...failed };
  if (validatedState.failedVersions.includes(version)) return { ...validatedState, rejectedSources };
  return { ...validatedState, failedVersions: [...validatedState.failedVersions, version], rejectedSources };
};

/** @param {unknown} state @param {unknown} failedVersion @returns {DeploymentReleaseState} */
export const rollbackStateToStable = (state, failedVersion) => {
  const validatedState = validateReleaseState(state);
  if (typeof failedVersion !== 'string') throw new TypeError('failed deployment version must be a string');
  parseVersion(failedVersion);
  if (validatedState.activeVersion !== failedVersion || !validatedState.failedVersions.includes(failedVersion)) {
    throw new Error('rollback requires the active failed deployment version');
  }
  if (validatedState.stableVersion === null || validatedState.failedVersions.includes(validatedState.stableVersion)) {
    throw new Error('no stable deployment version exists that has not failed; refusing an unverified rollback');
  }
  return { ...validatedState, activeVersion: validatedState.stableVersion };
};

/** @param {unknown} body @returns {{impact: DeclaredDeploymentImpact, majorVersion: number | null}} */
export const parseDeploymentImpactDeclaration = (body) => {
  if (typeof body !== 'string') throw new TypeError('pull request body is required');
  const impactLines = [...body.matchAll(/^Deployment impact: ([^\r\n]+)$/gmu)];
  const majorLines = [...body.matchAll(/^Major version: (unchanged|(?:0|[1-9][0-9]*))$/gmu)];
  if (impactLines.length !== 1) throw new Error('pull request body must declare exactly one Deployment impact');
  if (majorLines.length !== 1) throw new Error('pull request body must declare exactly one Major version field');
  const impactLine = impactLines[0];
  const majorLine = majorLines[0];
  if (!impactLine || !majorLine) throw new Error('pull request declaration parser invariant failed');
  const impact = impactLine[1];
  const majorText = majorLine[1];
  if (!isDeclaredDeploymentImpact(impact)) throw new TypeError('invalid deployment impact');
  if (majorText === undefined) throw new Error('pull request Major version declaration is empty');
  const majorVersion = majorText === 'unchanged' ? null : Number(majorText);
  if (majorVersion !== null && !Number.isSafeInteger(majorVersion)) throw new TypeError('major deployment version is out of range');
  return { impact, majorVersion };
};

/** @param {unknown} body @param {unknown} expectedImpact @returns {{impact: DeclaredDeploymentImpact, majorVersion: number | null}} */
export const validateDeploymentImpactDeclaration = (body, expectedImpact) => {
  if (!isDeclaredDeploymentImpact(expectedImpact)) {
    throw new TypeError('invalid expected deployment impact');
  }
  const declaration = parseDeploymentImpactDeclaration(body);
  if (declaration.impact !== expectedImpact) {
    throw new Error(`declared deployment impact ${declaration.impact} does not match changed paths (${expectedImpact})`);
  }
  return declaration;
};

/** @param {string} value @returns {string} */
const sha256 = (value) => createHash('sha256').update(value).digest('hex');
/** @param {Uint8Array} bytes @returns {Buffer} */
export const normalizeDeploymentConfigBytes = (bytes) => Buffer.from(Buffer.from(bytes).toString('utf8').replace(/\r\n/gu, '\n'), 'utf8');

/** @param {unknown} files @returns {string} */
export const deploymentConfigDigestForFiles = (files) => {
  if (!Array.isArray(files) || files.length === 0) throw new TypeError('deployment configuration file manifest is required');
  /** @type {DeploymentConfigFile[]} */
  const decoded = [];
  for (const file of files) {
    if (!isRecord(file) || !isRelativeRepositoryPath(file.path) || typeof file.sha256 !== 'string'
      || !/^[a-f0-9]{64}$/u.test(file.sha256)) {
      throw new TypeError('invalid deployment configuration file identity');
    }
    decoded.push({ path: file.path, sha256: file.sha256 });
  }
  const sorted = [...decoded].sort((a, b) => a.path.localeCompare(b.path));
  if (new Set(sorted.map((file) => file.path)).size !== sorted.length) throw new Error('deployment configuration file manifest has duplicate paths');
  const hash = createHash('sha256');
  for (const file of sorted) {
    hash.update(file.path);
    hash.update('\0');
    hash.update(file.sha256);
    hash.update('\0');
  }
  return hash.digest('hex');
};


export class DeploymentInspectionBlocked extends Error {
  /** @param {string} message */
  constructor(message) {
    super(message);
    this.name = 'DeploymentInspectionBlocked';
  }
}
