#!/usr/bin/env node
// @ts-check
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { calculateNextDeploymentVersion, classifyDeploymentImpact, validateDeploymentReleaseState } from './deployment-release.mjs';

/** @typedef {Readonly<Record<string, unknown>>} JsonObject */
/** @typedef {"codegraph" | "harbor-runner"} ImageName */
/** @typedef {"infrastructure" | "business-logic" | "both" | "none"} DeploymentImpact */
/** @typedef {{schemaVersion: 1, targetKey: string, highestAssignedVersion: string, activeVersion: string | null, stableVersion: string | null, failedVersions: string[], rejectedSources: Partial<Record<ImageName, string>>, lastSourceSha: string}} ReleaseState */
/** @typedef {{schemaVersion: 1, major: number, initialSourceSha: string}} VersionPolicy */
/** @typedef {{schemaVersion: 1, targetKey: string, version: string, impact: DeploymentImpact, major: number, previousVersion: string, status: "experimental-pre-release", selectedImages: ImageName[], benchmarkEvidencePath?: string}} ReleaseRequest */

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const prefix = 'infra/deployment/releases/local-k3s/requests/';
/** @type {readonly ImageName[]} */
const imageNames = ['codegraph', 'harbor-runner'];

/** @param {unknown} value @returns {value is JsonObject} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {value is ImageName} */
const isImageName = (value) => value === 'codegraph' || value === 'harbor-runner';
/** @param {unknown} value @returns {value is DeploymentImpact} */
const isDeploymentImpact = (value) => value === 'infrastructure' || value === 'business-logic' || value === 'both' || value === 'none';
/** @param {unknown} value @returns {value is string} */
const isCommitSha = (value) => typeof value === 'string' && /^[a-f0-9]{40}$/u.test(value);
/** @param {unknown} value @returns {value is string} */
const isVersion = (value) => typeof value === 'string'
  && /^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$/u.test(value)
  && value.split('.').every((part) => Number.isSafeInteger(Number(part)));
/** @param {unknown} value @returns {value is string} */
const isRepositoryPath = (value) => typeof value === 'string' && value.length > 0 && !value.startsWith('/')
  && !value.includes('\\') && !/^[A-Za-z]:/u.test(value)
  && value.split('/').every((segment) => segment.length > 0 && segment !== '.' && segment !== '..');
/** @param {string} source @returns {unknown} */
const parseJson = (source) => JSON.parse(source);
/** @param {string} path @returns {unknown} */
const readJson = (path) => parseJson(readFileSync(resolve(root, path), 'utf8'));
/** @param {...string} args @returns {string} */
const git = (...args) => execFileSync('git', args, { cwd: root, encoding: 'utf8' }).trim();

/** @param {unknown} value @returns {ReleaseState} */
const decodeReleaseState = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.targetKey !== 'string' || value.targetKey.length === 0
    || !isVersion(value.highestAssignedVersion)
    || !(value.activeVersion === null || isVersion(value.activeVersion))
    || !(value.stableVersion === null || isVersion(value.stableVersion))
    || !Array.isArray(value.failedVersions) || !isRecord(value.rejectedSources) || !isCommitSha(value.lastSourceSha)) {
    throw new TypeError('deployment release state is malformed');
  }
  /** @type {string[]} */
  const failedVersions = [];
  for (const version of value.failedVersions) {
    if (!isVersion(version) || failedVersions.includes(version)) throw new TypeError('deployment release state has an invalid failed version');
    failedVersions.push(version);
  }
  /** @type {Partial<Record<ImageName, string>>} */
  const rejectedSources = {};
  for (const [image, source] of Object.entries(value.rejectedSources)) {
    if (!isImageName(image) || !isCommitSha(source)) throw new TypeError(`deployment release state has an invalid rejected source for ${image}`);
    rejectedSources[image] = source;
  }
  /** @type {ReleaseState} */
  const state = {
    schemaVersion: 1, targetKey: value.targetKey, highestAssignedVersion: value.highestAssignedVersion,
    activeVersion: value.activeVersion, stableVersion: value.stableVersion, failedVersions, rejectedSources,
    lastSourceSha: value.lastSourceSha,
  };
  validateDeploymentReleaseState(state);
  return state;
};

/** @param {unknown} value @returns {VersionPolicy} */
const decodeVersionPolicy = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.major !== 'number'
    || !Number.isSafeInteger(value.major) || value.major < 0 || !isCommitSha(value.initialSourceSha)) {
    throw new TypeError('deployment version policy is malformed');
  }
  return { schemaVersion: 1, major: value.major, initialSourceSha: value.initialSourceSha };
};

/** @param {unknown} value @returns {ReleaseRequest} */
const decodeReleaseRequest = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.targetKey !== 'string' || value.targetKey.length === 0
    || !isVersion(value.version) || !isDeploymentImpact(value.impact)
    || typeof value.major !== 'number' || !Number.isSafeInteger(value.major) || value.major < 0
    || !isVersion(value.previousVersion) || value.status !== 'experimental-pre-release' || !Array.isArray(value.selectedImages)) {
    throw new TypeError('experimental release request is malformed');
  }
  /** @type {ImageName[]} */
  const selectedImages = [];
  for (const image of value.selectedImages) {
    if (!isImageName(image) || selectedImages.includes(image)) throw new TypeError('release request has an invalid or duplicate image');
    selectedImages.push(image);
  }
  if (selectedImages.length !== imageNames.length || imageNames.some((name) => !selectedImages.includes(name))) {
    throw new TypeError('release request must select every published image exactly once');
  }
  if (value.benchmarkEvidencePath !== undefined && !isRepositoryPath(value.benchmarkEvidencePath)) {
    throw new TypeError('benchmark evidence path must be canonical and repository-relative');
  }
  return {
    schemaVersion: 1, targetKey: value.targetKey, version: value.version, impact: value.impact,
    major: value.major, previousVersion: value.previousVersion, status: 'experimental-pre-release', selectedImages,
    ...(typeof value.benchmarkEvidencePath === 'string' ? { benchmarkEvidencePath: value.benchmarkEvidencePath } : {}),
  };
};

/** @param {unknown} pathsInput @param {unknown} requestedVersionInput @returns {string} */
export function selectRequest(pathsInput, requestedVersionInput = '') {
  if (!Array.isArray(pathsInput)) throw new TypeError('changed paths must be an array');
  /** @type {string[]} */
  const paths = [];
  for (const path of pathsInput) {
    if (!isRepositoryPath(path)) throw new TypeError('changed paths must be canonical repository-relative paths');
    paths.push(path);
  }
  if (typeof requestedVersionInput !== 'string') throw new TypeError('requested release version must be a string');
  if (requestedVersionInput.length > 0) {
    if (!isVersion(requestedVersionInput)) throw new Error('Invalid release version');
    return `${prefix}${requestedVersionInput}.json`;
  }
  const matches = paths.filter((path) => path.startsWith(prefix) && path.endsWith('.json')
    && isVersion(path.slice(prefix.length, -5)));
  if (matches.length !== 1) throw Error('Exactly one new version request required');
  const selected = matches[0];
  if (selected === undefined) throw new Error('release request selection changed unexpectedly');
  return selected;
}

/** @param {unknown} requestInput @param {unknown} stateInput @param {unknown} policyInput @param {unknown} changedPathsInput @returns {void} */
export function validateRequest(requestInput, stateInput, policyInput, changedPathsInput) {
  const request = decodeReleaseRequest(requestInput);
  const state = decodeReleaseState(stateInput);
  const policy = decodeVersionPolicy(policyInput);
  if (!Array.isArray(changedPathsInput)) throw new TypeError('changed paths must be an array');
  /** @type {string[]} */
  const changedPaths = [];
  for (const path of changedPathsInput) {
    if (!isRepositoryPath(path)) throw new TypeError('changed paths must be canonical repository-relative paths');
    changedPaths.push(path);
  }
  if (request.targetKey !== 'local-k3s' || state.targetKey !== 'local-k3s'
    || request.targetKey !== state.targetKey || request.previousVersion !== state.highestAssignedVersion
    || request.major !== policy.major || request.status !== 'experimental-pre-release') {
    throw Error('Request does not match release ledger/policy');
  }
  const impact = classifyDeploymentImpact(changedPaths);
  if (impact !== request.impact || impact === 'none') throw Error('Request impact differs from actual changes: ' + impact);
  if (calculateNextDeploymentVersion(state.highestAssignedVersion, impact, policy.major) !== request.version) {
    throw Error('Incorrect version increment');
  }
}

if (process.argv[1] !== undefined && (process.argv[1].endsWith('/select-release-request.mjs')
  || process.argv[1] === 'infra/deployment/select-release-request.mjs')) {
  const args = process.argv.slice(2);
  if (args.length !== 2 || args[0] === undefined || args[1] === undefined) {
    throw new Error('Usage: select-release-request BEFORE_SHA REQUESTED_VERSION');
  }
  const [before, requestedVersion] = args;
  if (requestedVersion.length === 0 && !isCommitSha(before)) throw new TypeError('BEFORE_SHA must be an exact Git commit SHA');
  const paths = requestedVersion.length > 0 ? []
    : git('diff', '--diff-filter=A', '--name-only', before, 'HEAD').split('\n').filter(Boolean);
  const path = selectRequest(paths, requestedVersion);
  const request = decodeReleaseRequest(readJson(path));
  if (path !== `${prefix}${request.version}.json`) throw Error('Request filename/version mismatch');
  const state = decodeReleaseState(readJson('infra/deployment/releases/local-k3s/state.json'));
  const policy = decodeVersionPolicy(readJson('infra/deployment/releases/local-k3s/version-policy.json'));
  const changedPaths = git('diff', '--name-only', state.lastSourceSha, 'HEAD').split('\n').filter(Boolean);
  validateRequest(request, state, policy, changedPaths);
  console.log(path);
}
