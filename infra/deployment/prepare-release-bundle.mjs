#!/usr/bin/env node
// Adapt the old ACE configuration snapshot and immutable version-bundle layout.
// This is publication, not promotion: no active/stable deployment is claimed.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { resolve, basename, relative, isAbsolute } from 'node:path';
import {
  allocateDeploymentVersion, deploymentConfigDigestForFiles,
  normalizeDeploymentConfigBytes, validateDeploymentReleaseState,
} from './deployment-release.mjs';
/** @typedef {Readonly<Record<string, unknown>>} JsonObject */
/** @typedef {"codegraph" | "harbor-runner"} ImageName */
/** @typedef {"none" | "infrastructure" | "business-logic" | "both"} DeploymentImpact */
/** @typedef {{path: string, sha256: string}} LocalArchiveFile */
/** @typedef {{name: string, reference: string, sourceSha?: string}} LocalArchiveImage */
/** @typedef {{availability: string, sourceMainSha: string, files: LocalArchiveFile[], images?: LocalArchiveImage[]}} LocalControlArchive */
/** @typedef {{schemaVersion: 1, targetKey: string, version: string, impact: DeploymentImpact, major: number, previousVersion: string, status: "experimental-pre-release", selectedImages: ImageName[], benchmarkEvidencePath?: string, localControlArchive?: LocalControlArchive}} PublicationRequest */
/** @typedef {{name: ImageName, sourceSha: string, repository: string, digest: string, archiveSha256: string}} ImagePublication */
/** @typedef {{variant: string, savingsPercent: number}} BenchmarkVariant */
/** @typedef {{variants: BenchmarkVariant[]}} BenchmarkEvidence */
/** @typedef {{name: ImageName, reference: string, sourceSha: string, sbom: {path: string, sha256: string}, archiveSha256: string, provenance: string}} BundleImage */
/** @typedef {{path: string, sha256: string}} BundleConfigurationFile */
/** @typedef {{schemaVersion: 1, targetKey: string, version: string, impact: DeploymentImpact, sourceMainSha: string, sourceMainTree: string, selectedImages: ImageName[], gitopsConfigSha256: string, configurationFiles: BundleConfigurationFile[], images: BundleImage[], charts: {name: string, version: string, reference: string}[], platform: {targetPlatform: string, nixFlakeLockSha256: string, runtimeVersions: unknown, role: string}, dependencies: {runner: unknown, codegraph: unknown, lockFiles: {path: string, sha256: string}[]}, benchmarkEvidence: JsonObject | null, localControlArchive: LocalControlArchive | null, qualification: {status: string, deployment: string, stable: boolean, qualityAndEconomics: string, benchmarkArtifacts: string}}} PublicationBundle */
/** @typedef {{strategy: string, digestFile: string, imageDigestVariables: Record<ImageName, string>, releaseBundle: {stateFile: string, manifestDirectory: string, resultDirectory: string, bootstrapBaselineFile: string, versionPolicyFile: string, initialVersion: string, versionVariable: string, configurationPaths: string[]}}} ReleaseTarget */
/** @typedef {{bundle: PublicationBundle, publishedState: JsonObject}} PublicationBundleResult */

const root = resolve('.');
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
/** @param {unknown} value @returns {value is string} */
const isDigest = (value) => typeof value === 'string' && /^sha256:[a-f0-9]{64}$/u.test(value) && !/^sha256:0{64}$/u.test(value);
/** @param {string} source @returns {unknown} */
const parseJson = (source) => JSON.parse(source);
/** @param {JsonObject} value @param {string} key @returns {string} */
const requiredString = (value, key) => {
  const field = value[key];
  if (typeof field !== 'string' || field.length === 0) throw new TypeError(`missing or invalid ${key}`);
  return field;
};
/** @param {string} path @returns {unknown} */
const read = (path) => parseJson(readFileSync(resolve(root, path), 'utf8'));
/** @param {...string} args @returns {Buffer} */
const git = (...args) => execFileSync('git', args, { cwd: root, maxBuffer: 16 * 1024 * 1024 });
/** @param {Uint8Array} bytes @returns {string} */
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');

/** @param {unknown} value @returns {PublicationRequest} */
const decodeRequest = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || typeof value.targetKey !== 'string' || value.targetKey.length === 0
    || !isVersion(value.version)
    || (value.impact !== 'none' && value.impact !== 'infrastructure' && value.impact !== 'business-logic' && value.impact !== 'both')
    || typeof value.major !== 'number' || !Number.isSafeInteger(value.major) || value.major < 0
    || !isVersion(value.previousVersion)
    || value.status !== 'experimental-pre-release' || !Array.isArray(value.selectedImages)) {
    throw new TypeError('invalid experimental release request');
  }
  /** @type {ImageName[]} */
  const selectedImages = [];
  for (const image of value.selectedImages) {
    if (!isImageName(image) || selectedImages.includes(image)) throw new TypeError('invalid or duplicate selected image');
    selectedImages.push(image);
  }
  if (selectedImages.length === 0) throw new TypeError('release request selects no images');
  if (value.benchmarkEvidencePath !== undefined && (typeof value.benchmarkEvidencePath !== 'string'
    || value.benchmarkEvidencePath.length === 0 || value.benchmarkEvidencePath.startsWith('/')
    || value.benchmarkEvidencePath.includes('\\') || value.benchmarkEvidencePath.split('/').some((part) => part === '' || part === '.' || part === '..'))) {
    throw new TypeError('benchmark evidence path must be canonical and repository-relative');
  }
  let localControlArchive;
  if (value.localControlArchive !== undefined) {
    const archive = value.localControlArchive;
    if (!isRecord(archive) || typeof archive.availability !== 'string' || archive.availability.length === 0
      || !isSha(archive.sourceMainSha) || !Array.isArray(archive.files)) throw new TypeError('invalid local control archive metadata');
    /** @type {LocalArchiveFile[]} */
    const files = [];
    for (const entry of archive.files) {
      if (!isRecord(entry) || typeof entry.path !== 'string' || entry.path.length === 0 || entry.path.includes('/')
        || entry.path.includes('\\') || !isSha256(entry.sha256)) throw new TypeError('invalid local control archive file');
      files.push({ path: entry.path, sha256: entry.sha256 });
    }
    if (files.length === 0 || new Set(files.map((entry) => entry.path)).size !== files.length) throw new TypeError('local control archive file list is empty or duplicated');
    /** @type {LocalArchiveImage[] | undefined} */
    let images;
    if (archive.images !== undefined) {
      if (!Array.isArray(archive.images)) throw new TypeError('local control archive images must be an array');
      images = [];
      for (const entry of archive.images) {
        if (!isRecord(entry) || typeof entry.name !== 'string' || entry.name.length === 0
          || typeof entry.reference !== 'string' || !/^[^\s@]+@sha256:[a-f0-9]{64}$/u.test(entry.reference)
          || (entry.sourceSha !== undefined && !isSha(entry.sourceSha))) {
          throw new TypeError('invalid local control archive image');
        }
        images.push({
          name: entry.name,
          reference: entry.reference,
          ...(entry.sourceSha === undefined ? {} : { sourceSha: entry.sourceSha }),
        });
      }
      if (new Set(images.map((entry) => entry.name)).size !== images.length) {
        throw new TypeError('local control archive image list contains duplicates');
      }
    }
    localControlArchive = {
      availability: archive.availability,
      sourceMainSha: archive.sourceMainSha,
      files,
      ...(images === undefined ? {} : { images }),
    };
  }
  return {
    schemaVersion: 1, targetKey: value.targetKey, version: value.version, impact: value.impact,
    major: value.major, previousVersion: value.previousVersion, status: 'experimental-pre-release', selectedImages,
    ...(value.benchmarkEvidencePath === undefined ? {} : { benchmarkEvidencePath: value.benchmarkEvidencePath }),
    ...(localControlArchive === undefined ? {} : { localControlArchive }),
  };
};

/** @param {unknown} value @returns {ImagePublication} */
const decodePublication = (value) => {
  if (!isRecord(value) || !isImageName(value.name) || !isSha(value.sourceSha) || typeof value.repository !== 'string'
    || !isDigest(value.digest) || !isSha256(value.archiveSha256)) throw new TypeError('invalid published image metadata');
  return { name: value.name, sourceSha: value.sourceSha, repository: value.repository, digest: value.digest, archiveSha256: value.archiveSha256 };
};

/** @param {unknown} value @returns {ReleaseTarget} */
const decodeTarget = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isRecord(value.strategies)
    || !isRecord(value.targets) || !isRecord(value.targets['local-k3s'])) throw new TypeError('local-k3s target configuration is missing');
  const raw = value.targets['local-k3s'];
  if (typeof raw.strategy !== 'string' || !Object.hasOwn(value.strategies, raw.strategy)) throw new TypeError('local-k3s target strategy is invalid');
  const strategy = value.strategies[raw.strategy];
  if (!isRecord(strategy) || strategy.kind !== 'flux-kustomize'
    || typeof raw.digestFile !== 'string' || raw.digestFile.startsWith('/') || raw.digestFile.includes('\\')
    || raw.digestFile.split('/').some((part) => part === '' || part === '.' || part === '..') || !isRecord(raw.imageDigestVariables)
    || !isRecord(raw.releaseBundle)) throw new TypeError('local-k3s target configuration is invalid');
  const variables = raw.imageDigestVariables;
  if (typeof variables.codegraph !== 'string' || !/^[A-Z][A-Z0-9_]*_DIGEST$/u.test(variables.codegraph)
    || typeof variables['harbor-runner'] !== 'string' || !/^[A-Z][A-Z0-9_]*_DIGEST$/u.test(variables['harbor-runner'])
    || Object.keys(variables).some((name) => name !== 'codegraph' && name !== 'harbor-runner')) throw new TypeError('local-k3s image digest variables are incomplete');
  const rawBundle = raw.releaseBundle;
  const required = ['stateFile', 'manifestDirectory', 'resultDirectory', 'bootstrapBaselineFile', 'versionPolicyFile', 'initialVersion', 'versionVariable'];
  if (required.some((key) => typeof rawBundle[key] !== 'string' || rawBundle[key] === '')
    || !isVersion(rawBundle.initialVersion)
    || typeof rawBundle.versionVariable !== 'string' || !/^[A-Z][A-Z0-9_]*$/u.test(rawBundle.versionVariable)
    || !Array.isArray(rawBundle.configurationPaths) || rawBundle.configurationPaths.some((path) => typeof path !== 'string' || path.length === 0)) {
    throw new TypeError('local-k3s release bundle configuration is invalid');
  }
  /** @type {string[]} */
  const configurationPaths = [];
  for (const path of rawBundle.configurationPaths) {
    if (typeof path !== 'string') throw new TypeError('invalid deployment configuration path');
    const candidatePath = path.endsWith('/') ? path.slice(0, -1) : path;
    if (candidatePath.length === 0 || candidatePath.startsWith('/') || candidatePath.includes('\\')
      || candidatePath.split('/').some((part) => part === '' || part === '.' || part === '..')) throw new TypeError('invalid deployment configuration path');
    configurationPaths.push(path);
  }
  return { strategy: raw.strategy, digestFile: raw.digestFile, imageDigestVariables: { codegraph: variables.codegraph, 'harbor-runner': variables['harbor-runner'] },
    releaseBundle: {
      stateFile: requiredString(rawBundle, 'stateFile'), manifestDirectory: requiredString(rawBundle, 'manifestDirectory'), resultDirectory: requiredString(rawBundle, 'resultDirectory'),
      bootstrapBaselineFile: requiredString(rawBundle, 'bootstrapBaselineFile'), versionPolicyFile: requiredString(rawBundle, 'versionPolicyFile'),
      initialVersion: requiredString(rawBundle, 'initialVersion'), versionVariable: requiredString(rawBundle, 'versionVariable'), configurationPaths,
    } };
};

/** @param {unknown} value @returns {BenchmarkEvidence} */
const decodeBenchmarkEvidence = (value) => {
  if (!isRecord(value) || !Array.isArray(value.variants)) throw new TypeError('invalid benchmark evidence');
  const variants = value.variants.map((variant, index) => {
    if (!isRecord(variant) || typeof variant.variant !== 'string' || variant.variant.length === 0
      || typeof variant.savingsPercent !== 'number' || !Number.isFinite(variant.savingsPercent)) {
      throw new TypeError(`invalid benchmark evidence variant ${index + 1}`);
    }
    return { variant: variant.variant, savingsPercent: variant.savingsPercent };
  });
  return { variants };
};

/** @param {unknown} requestInput @param {unknown} publicationInput @param {unknown} lockFileInput @param {unknown} sourceInput @param {unknown} outputInput @returns {PublicationBundleResult} */
export function createPublicationBundle(requestInput, publicationInput, lockFileInput, sourceInput, outputInput) {
  const request = decodeRequest(requestInput);
  if (!isSha(sourceInput) || typeof outputInput !== 'string' || outputInput.length === 0) throw new TypeError('release source SHA and output directory are required');
  const source = sourceInput;
  const output = resolve(outputInput);
  if (!Array.isArray(publicationInput) || publicationInput.length === 0) throw new TypeError('image publications must be a non-empty array');
  const publications = publicationInput.map(decodePublication);
  if (new Set(publications.map((publication) => publication.name)).size !== publications.length) throw new TypeError('duplicate image publication');
  if (!Array.isArray(lockFileInput) || lockFileInput.length === 0) throw new TypeError('lock files must be a non-empty list of paths');
  /** @type {string[]} */
  const lockFiles = [];
  for (const path of lockFileInput) {
    if (typeof path !== 'string' || path.length === 0 || basename(path).length === 0) throw new TypeError('invalid lock file path');
    lockFiles.push(path);
  }
  if (new Set(lockFiles.map((path) => basename(path))).size !== lockFiles.length) throw new TypeError('lock file basenames must be unique');
  if (lockFiles.some((path) => {
    const relativePath = relative(output, resolve(root, path));
    return relativePath.length === 0 || relativePath.startsWith('..') || isAbsolute(relativePath);
  })) throw new TypeError('lock files must be inside the publication output directory');
  const target = decodeTarget(read('infra/release/deployment-targets.json'));
  if (request.targetKey !== 'local-k3s') throw new Error(`unknown deployment target: ${request.targetKey}`);
  const state = read(target.releaseBundle.stateFile);
  const policy = read(target.releaseBundle.versionPolicyFile);
  if (!validateDeploymentReleaseState(state) || !isRecord(state) || state.highestAssignedVersion !== request.previousVersion
      || !isRecord(policy) || typeof policy.major !== 'number' || request.major !== policy.major || request.status !== 'experimental-pre-release') throw Error('Release request does not match ledger');
  if (source !== git('rev-parse', 'HEAD').toString().trim()) throw Error('Release source differs from checkout');
  const images = publications.map((publication) => {
    const expected = `ghcr.io/chris-madsen/new-ace-${publication.name}`;
    if (publication.sourceSha !== source || publication.repository !== expected) throw new Error(`Invalid published image: ${publication.name}`);
    const sbom = readFileSync(resolve(output, `${publication.name}.spdx.json`));
    return { name: publication.name, reference: `${expected}@${publication.digest}`, sourceSha: source,
      sbom: { path: `${publication.name}.spdx.json`, sha256: sha256(sbom) }, archiveSha256: publication.archiveSha256,
      provenance: 'GitHub Actions build provenance attestation pushed to registry' };
  }).sort((left, right) => left.name.localeCompare(right.name));
  const publishedNames = images.map((publication) => publication.name);
  if (JSON.stringify(publishedNames) !== JSON.stringify([...request.selectedImages].sort())
      || JSON.stringify(publishedNames) !== JSON.stringify(Object.keys(target.imageDigestVariables).sort())) throw Error('Incomplete image set');
  const allocation = allocateDeploymentVersion(state, request.impact, request.major,
    Object.fromEntries(images.map((publication) => [publication.name, publication.sourceSha])), source);
  if (allocation.version !== request.version) throw Error('Version allocation mismatch');
  const paths = git('ls-files', '-z', '--', ...target.releaseBundle.configurationPaths).toString().split('\0').filter(Boolean).sort();
  if (paths.length === 0) throw new Error('deployment configuration file set is empty');
  const configurationFiles = paths.map((path) => ({ path, sha256: sha256(normalizeDeploymentConfigBytes(git('show', `${source}:${path}`))) }));
  const evidence = request.benchmarkEvidencePath ? decodeBenchmarkEvidence(read(request.benchmarkEvidencePath)) : null;
  const chart = readFileSync(resolve(root, 'infra/helm/app-template.oci-ref'), 'utf8').trim();
  if (!/^oci:\/\/.+@sha256:[a-f0-9]{64}$/u.test(chart)) throw Error('Chart not pinned');
  const benchmarkEvidence = evidence && request.benchmarkEvidencePath ? {
    path: 'benchmark-evidence.json', sha256: sha256(readFileSync(resolve(root, request.benchmarkEvidencePath))),
    diagnosticOnly: true, publicationImagesUsed: false, variants: evidence.variants,
  } : null;
  const localControlArchive = request.localControlArchive ?? null;
  /** @type {PublicationBundle} */
  const bundle = {
    schemaVersion: 1, targetKey: request.targetKey, version: allocation.version, impact: request.impact,
    sourceMainSha: source, sourceMainTree: git('rev-parse', 'HEAD^{tree}').toString().trim(),
    selectedImages: images.map((publication) => publication.name), gitopsConfigSha256: deploymentConfigDigestForFiles(configurationFiles),
    configurationFiles, images, charts: [{ name: 'app-template', version: '4.5.0', reference: chart }],
    platform: { targetPlatform: 'linux/amd64', nixFlakeLockSha256: sha256(readFileSync(resolve(root, 'infra/nix/flake.lock'))),
      runtimeVersions: read('infra/deployment/platform-runtime.json'), role: 'shared platform dependency; not installed by release' },
    dependencies: { runner: read('infra/oci-images/runner-image-inputs.json'), codegraph: read('infra/oci-images/codegraph-release.json'),
      lockFiles: lockFiles.map((path) => ({ path: basename(path), sha256: sha256(readFileSync(resolve(root, path))) })) },
    benchmarkEvidence, localControlArchive,
    qualification: { status: 'PUBLISHED_EXPERIMENTAL', deployment: 'NOT_RUN', stable: false,
      qualityAndEconomics: 'NOT_QUALIFIED', benchmarkArtifacts: localControlArchive ? 'retained separately on original server' : 'not included' },
  };
  const publishedState = { ...allocation.state, activeVersion: state.activeVersion, stableVersion: state.stableVersion };
  return { bundle, publishedState };
}

if (process.argv[1] !== undefined && resolve(process.argv[1]) === resolve('infra/deployment/prepare-release-bundle.mjs')) {
  const [requestPath, source, output] = process.argv.slice(2);
  if (requestPath === undefined || output === undefined || source === undefined) throw Error('Usage: prepare-release-bundle REQUEST SHA OUTPUT');
  const request = decodeRequest(read(requestPath));
  const rawTarget = decodeTarget(read('infra/release/deployment-targets.json'));
  if (request.targetKey !== 'local-k3s') throw new Error(`unknown deployment target: ${request.targetKey}`);
  const publications = request.selectedImages.map((name) => read(resolve(output, `${name}-publication.json`)));
  const locks = ['hermes.uv.lock', 'harbor.uv.lock'].map((name) => resolve(output, name));
  const { bundle, publishedState } = createPublicationBundle(request, publications, locks, source, output);
  const out = resolve(output, `${request.version}.json`);
  writeFileSync(out, JSON.stringify(bundle, null, 2) + '\n', { flag: 'wx' });
  writeFileSync(resolve(output, 'state.json'), JSON.stringify(publishedState, null, 2) + '\n', { flag: 'wx' });
  const runner = bundle.images.find((publication) => publication.name === 'harbor-runner')?.reference.split('@')[1];
  if (runner === undefined) throw new Error('Runner image publication is missing');
  const values = readFileSync(resolve(root, 'infra/helm/runner-values.yaml'), 'utf8');
  if ((values.match(/sha256:0{64}/gu) ?? []).length !== 1) throw Error('Expected one unpromoted Runner digest');
  writeFileSync(resolve(output, 'runner-values.yaml'), values.replace(/sha256:0{64}/u, runner), { flag: 'wx' });
  const target = rawTarget;
  const markers = bundle.images.map((publication) => {
    const prefix = target.imageDigestVariables[publication.name];
    if (prefix === undefined) throw new Error(`missing digest variable for ${publication.name}`);
    const imageDigest = publication.reference.split('@')[1];
    if (imageDigest === undefined) throw new Error(`missing digest in reference for ${publication.name}`);
    return `${prefix}: "${imageDigest}"\n${prefix.replace('_DIGEST', '_SOURCE_SHA')}: "${source}"`;
  }).join('\n') + '\n';
  writeFileSync(resolve(output, 'candidate-digests.yaml'), markers, { flag: 'wx' });
  if (request.benchmarkEvidencePath) writeFileSync(resolve(output, 'benchmark-evidence.json'), readFileSync(resolve(root, request.benchmarkEvidencePath)), { flag: 'wx' });
}
