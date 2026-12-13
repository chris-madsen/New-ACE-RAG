#!/usr/bin/env node
// Version, impact, state and manifest hashing contracts reused from Hybrid-RAG 68bcf196bc39405dc650f9439625553476ec6a20.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const readJson = (relativePath) => JSON.parse(readFileSync(resolve(root, relativePath), 'utf8'));
const deploymentTargets = readJson('infra/release/deployment-targets.json');
const impactConfig = readJson('infra/release/deployment-impact.json');
const imageBuildInputs = readJson('infra/release/image-build-inputs.json');
const allowedImpacts = new Set(['none', 'infrastructure', 'business-logic', 'both']);
const resolveTarget = (targetKey) => {
  if (typeof targetKey !== 'string' || !Object.hasOwn(deploymentTargets.targets, targetKey)) throw new Error(`unknown deployment target: ${targetKey}`);
  const target = deploymentTargets.targets[targetKey];
  if (!Object.hasOwn(deploymentTargets.strategies, target.strategy)) throw new Error(`unknown deployment strategy for target: ${targetKey}`);
  return { targetKey, ...target };
};
const parseVersion = (value) => {
  if (typeof value !== 'string' || !/^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$/u.test(value)) {
    throw new TypeError('invalid deployment version; expected major.infra.logic');
  }
  const [major, infrastructure, logic] = value.split('.').map(Number);
  if (![major, infrastructure, logic].every(Number.isSafeInteger)) throw new TypeError('deployment version counter is out of range');
  return { major, infrastructure, logic };
};

const pathMatches = (path, rulePath) => rulePath.endsWith('/') ? path.startsWith(rulePath) : path === rulePath;
const explicitImpact = (path) => {
  const matches = impactConfig.rules.filter((rule) => pathMatches(path, rule.path));
  if (matches.length > 0) {
    const mostSpecific = Math.max(...matches.map((rule) => rule.path.length));
    const impacts = new Set(matches.filter((rule) => rule.path.length === mostSpecific).map((rule) => rule.impact));
    if (impacts.size !== 1) throw new Error(`ambiguous deployment impact rules for path: ${path}`);
    const [impact] = impacts;
    if (!allowedImpacts.has(impact)) throw new Error(`invalid deployment impact rule for path: ${path}`);
    return impact;
  }

  const componentInputs = Object.entries(imageBuildInputs.images).flatMap(([component, inputs]) => inputs
    .filter((input) => pathMatches(path, input) && !imageBuildInputs.imageExclusions[component].includes(path)));
  if (componentInputs.length > 0) return 'business-logic';
  if (imageBuildInputs.nonImageInputs.some((input) => pathMatches(path, input))) return 'none';
  throw new Error(`unclassified deployment impact path: ${path}`);
};

export const classifyDeploymentImpact = (changedPaths) => {
  if (!Array.isArray(changedPaths) || changedPaths.some((path) => typeof path !== 'string' || path.length === 0 || path.startsWith('/'))) {
    throw new TypeError('changed paths must be non-empty repository-relative strings');
  }
  const impacts = new Set(changedPaths.map(explicitImpact));
  const infrastructure = impacts.has('infrastructure');
  const logic = impacts.has('business-logic');
  if (infrastructure && logic) return 'both';
  if (infrastructure) return 'infrastructure';
  if (logic) return 'business-logic';
  return 'none';
};

export const calculateNextDeploymentVersion = (currentVersion, impact, requestedMajor = undefined) => {
  const current = parseVersion(currentVersion);
  if (!allowedImpacts.has(impact)) throw new TypeError('invalid deployment impact');
  if (requestedMajor !== undefined) {
    if (!Number.isSafeInteger(requestedMajor) || requestedMajor < current.major) throw new TypeError('major version must not decrease');
    if (requestedMajor > current.major) return `${requestedMajor}.0.0`;
  }
  if (impact === 'none') return currentVersion;
  const infrastructure = current.infrastructure + (impact === 'infrastructure' || impact === 'both' ? 1 : 0);
  const logic = current.logic + (impact === 'business-logic' || impact === 'both' ? 1 : 0);
  return `${current.major}.${infrastructure}.${logic}`;
};

const validateReleaseState = (state) => {
  if (state === null || typeof state !== 'object' || Array.isArray(state) || state.schemaVersion !== 1
    || typeof state.targetKey !== 'string' || !Array.isArray(state.failedVersions)) {
    throw new TypeError('invalid deployment release state');
  }
  const target = resolveTarget(state.targetKey);
  if (target.releaseBundle === undefined) {
    throw new Error(`unknown deployment release-state target: ${state.targetKey}`);
  }
  const highest = parseVersion(state.highestAssignedVersion);
  if (state.lastSourceSha !== null && state.lastSourceSha !== undefined && !isGitSha(state.lastSourceSha)) {
    throw new TypeError('deployment release state source SHA is invalid');
  }
  for (const field of ['activeVersion', 'stableVersion']) {
    if (state[field] !== null) {
      const current = parseVersion(state[field]);
      if (current.major > highest.major || (current.major === highest.major
        && (current.infrastructure > highest.infrastructure || (current.infrastructure === highest.infrastructure && current.logic > highest.logic)))) {
        throw new Error(`${field} exceeds the highest assigned deployment version`);
      }
    }
  }
  if (new Set(state.failedVersions).size !== state.failedVersions.length) throw new Error('failed deployment versions must be unique');
  for (const version of state.failedVersions) parseVersion(version);
  const rejectedSources = state.rejectedSources ?? {};
  if (rejectedSources === null || typeof rejectedSources !== 'object' || Array.isArray(rejectedSources)) throw new TypeError('rejected deployment sources are invalid');
  for (const [component, sourceSha] of Object.entries(rejectedSources)) {
    if (!Object.hasOwn(imageBuildInputs.images, component) || !isGitSha(sourceSha) || /^0{40}$/u.test(sourceSha)) {
      throw new TypeError(`rejected deployment source is invalid for ${component}`);
    }
  }
  return state;
};

export const validateDeploymentReleaseState = (state) => validateReleaseState(state) === state;

export const createInitialReleaseState = (targetKey) => {
  const target = resolveTarget(targetKey);
  const initialVersion = target.releaseBundle?.initialVersion;
  const policy = readJson(target.releaseBundle.versionPolicyFile);
  parseVersion(initialVersion);
  if (policy.schemaVersion !== 1 || !Number.isSafeInteger(policy.major) || policy.major < 0 || !isGitSha(policy.initialSourceSha)) {
    throw new Error('deployment version policy is invalid');
  }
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

export const allocateDeploymentVersion = (state, impact, requestedMajor = undefined, promotedSources = {}, sourceMainSha = undefined) => {
  validateReleaseState(state);
  if (impact === 'none') throw new Error('no deployment version is allocated for no-impact changes');
  if (sourceMainSha !== undefined && !isGitSha(sourceMainSha)) throw new TypeError('release source must be an exact Git SHA');
  const version = calculateNextDeploymentVersion(state.highestAssignedVersion, impact, requestedMajor);
  if (promotedSources === null || typeof promotedSources !== 'object' || Array.isArray(promotedSources)) {
    throw new TypeError('promoted source identities must be an object');
  }
  const rejectedSources = { ...(state.rejectedSources ?? {}) };
  for (const [component, sourceSha] of Object.entries(promotedSources)) {
    if (!Object.hasOwn(imageBuildInputs.images, component) || !isGitSha(sourceSha) || /^0{40}$/u.test(sourceSha)) {
      throw new TypeError(`promoted source SHA is invalid for ${component}`);
    }
    // A changed source can supersede an earlier failed candidate. Merely
    // assigning the same failed source a new release number cannot.
    if (rejectedSources[component] === sourceSha) {
      throw new Error(`promoted source for ${component} was rejected by an earlier E2E run; new source required`);
    }
    delete rejectedSources[component];
  }
  return {
    version,
    state: { ...state, highestAssignedVersion: version, activeVersion: version, rejectedSources, ...(sourceMainSha === undefined ? {} : { lastSourceSha: sourceMainSha }) },
  };
};

export const assertDeploymentEvidenceBase = (expected, observed) => {
  if (!isGitSha(expected) || observed !== expected) {
    throw new DeploymentInspectionBlocked('main advanced during E2E; refusing to publish stale evidence');
  }
};

export const recordDeploymentE2ePass = (state, version) => {
  validateReleaseState(state);
  parseVersion(version);
  if (state.activeVersion !== version) throw new Error('E2E result does not match the active deployment version');
  if (state.failedVersions.includes(version)) throw new Error('failed deployment version cannot become stable; promote a new bundle');
  return { ...state, stableVersion: version };
};

export const recordDeploymentE2eFailure = (state, version, failedSources = {}) => {
  validateReleaseState(state);
  parseVersion(version);
  if (state.activeVersion !== version) throw new Error('E2E result does not match the active deployment version');
  if (failedSources === null || typeof failedSources !== 'object' || Array.isArray(failedSources)) throw new TypeError('failed source identities are invalid');
  const rejectedSources = { ...(state.rejectedSources ?? {}) };
  for (const [component, sourceSha] of Object.entries(failedSources)) {
    if (!Object.hasOwn(imageBuildInputs.images, component) || !isGitSha(sourceSha) || /^0{40}$/u.test(sourceSha)) {
      throw new TypeError(`failed source SHA is invalid for ${component}`);
    }
    rejectedSources[component] = sourceSha;
  }
  if (state.failedVersions.includes(version)) return { ...state, rejectedSources };
  return { ...state, failedVersions: [...state.failedVersions, version], rejectedSources };
};

export const rollbackStateToStable = (state, failedVersion) => {
  validateReleaseState(state);
  if (state.activeVersion !== failedVersion || !state.failedVersions.includes(failedVersion)) {
    throw new Error('rollback requires the active failed deployment version');
  }
  if (state.stableVersion === null || state.failedVersions.includes(state.stableVersion)) {
    throw new Error('no stable deployment version exists that has not failed; refusing an unverified rollback');
  }
  return { ...state, activeVersion: state.stableVersion };
};

export const parseDeploymentImpactDeclaration = (body) => {
  if (typeof body !== 'string') throw new TypeError('pull request body is required');
  const impactLines = [...body.matchAll(/^Deployment impact: ([^\r\n]+)$/gmu)];
  const majorLines = [...body.matchAll(/^Major version: (unchanged|(?:0|[1-9][0-9]*))$/gmu)];
  if (impactLines.length !== 1) throw new Error('pull request body must declare exactly one Deployment impact');
  if (majorLines.length !== 1) throw new Error('pull request body must declare exactly one Major version field');
  const impact = impactLines[0][1];
  if (!new Set([...allowedImpacts, 'release-promotion', 'rollback']).has(impact)) throw new TypeError('invalid deployment impact');
  const majorVersion = majorLines[0][1] === 'unchanged' ? null : Number(majorLines[0][1]);
  if (majorVersion !== null && !Number.isSafeInteger(majorVersion)) throw new TypeError('major deployment version is out of range');
  return { impact, majorVersion };
};

export const validateDeploymentImpactDeclaration = (body, expectedImpact) => {
  if (!new Set([...allowedImpacts, 'release-promotion', 'rollback']).has(expectedImpact)) {
    throw new TypeError('invalid expected deployment impact');
  }
  const declaration = parseDeploymentImpactDeclaration(body);
  if (declaration.impact !== expectedImpact) {
    throw new Error(`declared deployment impact ${declaration.impact} does not match changed paths (${expectedImpact})`);
  }
  return declaration;
};

const isGitSha = (value) => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);

const sha256 = (value) => createHash('sha256').update(value).digest('hex');
export const normalizeDeploymentConfigBytes = (bytes) => Buffer.from(bytes.toString('utf8').replace(/\r\n/gu, '\n'), 'utf8');

export const deploymentConfigDigestForFiles = (files) => {
  if (!Array.isArray(files) || files.length === 0) throw new TypeError('deployment configuration file manifest is required');
  const sorted = [...files].sort((a, b) => a.path.localeCompare(b.path));
  if (new Set(sorted.map((file) => file.path)).size !== sorted.length) throw new Error('deployment configuration file manifest has duplicate paths');
  const hash = createHash('sha256');
  for (const file of sorted) {
    if (typeof file.path !== 'string' || file.path.startsWith('/') || file.path.split(/[\\/]/u).includes('..')
      || !/^[a-f0-9]{64}$/u.test(file.sha256 ?? '')) throw new TypeError('invalid deployment configuration file identity');
    hash.update(file.path);
    hash.update('\0');
    hash.update(file.sha256);
    hash.update('\0');
  }
  return hash.digest('hex');
};


export class DeploymentInspectionBlocked extends Error {
  constructor(message) {
    super(message);
    this.name = 'DeploymentInspectionBlocked';
  }
}
