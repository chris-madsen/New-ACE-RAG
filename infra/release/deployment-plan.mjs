#!/usr/bin/env node
import { execFileSync } from 'node:child_process';
import { closeSync, constants, existsSync, fstatSync, openSync, readFileSync, realpathSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, isAbsolute, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
// @ts-check

/** @typedef {Readonly<Record<string, unknown>>} JsonObject */
/** @typedef {"codegraph" | "harbor-runner"} ImageComponent */
/** @type {readonly ImageComponent[]} */
const IMAGE_COMPONENTS = ['codegraph', 'harbor-runner'];
/** @typedef {{schemaVersion: 1, componentOrder: readonly ImageComponent[], nonImageInputs: readonly string[], images: Record<ImageComponent, readonly string[]>, imageExclusions: Record<ImageComponent, readonly string[]>}} ImageBuildInputs */
/** @typedef {{kind: "flux-kustomize"}} FluxKustomizeStrategy */
/** @typedef {{strategy: "flux-kustomize", digestFile: string, imageDigestVariables: Partial<Record<ImageComponent, string>>, releaseBundle: {stateFile: string, manifestDirectory: string, resultDirectory: string, bootstrapBaselineFile: string, versionPolicyFile: string, initialVersion: string, versionVariable: string, configurationPaths: readonly string[]}}} DeploymentTarget */
/** @typedef {DeploymentTarget & {targetKey: string, strategyKind: "flux-kustomize"}} ResolvedDeploymentTarget */
/** @typedef {{targetKey: string, image: string, digest: string, changed: boolean}} DigestUpdateResult */
/** @typedef {{schemaVersion: 1, strategies: Record<string, FluxKustomizeStrategy>, targets: Record<string, DeploymentTarget>}} DeploymentTargets */
/** @typedef {{kind: "valid", value: ImageBuildInputs} | {kind: "invalid", message: string}} ImageInputsDecode */
/** @typedef {{kind: "valid", value: DeploymentTargets} | {kind: "invalid", message: string}} DeploymentTargetsDecode */
/** @typedef {{command: "resolve-target", targetKey: string} | {command: "validate-images", targetKey: string} | {command: "update-image-digest", targetKey: string, image: string, digest: string, sourceSha?: string} | {command: "select-pending-images", images: ImageComponent[]} | {command: "select-images", changedPaths: string[]}} DeploymentPlanRequest */

/** @param {unknown} value @returns {value is JsonObject} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {value is string[]} */
const isStringArray = (value) => Array.isArray(value) && value.every((item) => typeof item === 'string');
/** @param {unknown} value @returns {value is ImageComponent} */
const isImageComponent = (value) => value === 'codegraph' || value === 'harbor-runner';
/** @param {JsonObject} value @param {string} key @returns {string} */
const requiredString = (value, key) => {
  const field = value[key];
  if (typeof field !== 'string' || field.length === 0) throw new TypeError(`missing or invalid ${key}`);
  return field;
};
/** @param {string} source @returns {unknown} */
const parseJson = (source) => JSON.parse(source);
/** @param {RegExpMatchArray} match @param {number} index @returns {string} */
const captureGroup = (match, index) => {
  const capture = match[index];
  if (capture === undefined) throw new Error('expected capture group is missing');
  return capture;
};
/** @param {string} path @returns {boolean} */
const isCanonicalRepositoryPath = (path) => path.length > 0 && !path.startsWith('/') && !path.includes('\\')
  && !/^[A-Za-z]:/u.test(path) && path.split('/').every((part) => part.length > 0 && part !== '.' && part !== '..');
/** @param {unknown} paths @returns {paths is string[]} */
const isPathPatternArray = (paths) => isStringArray(paths)
  && paths.every((path) => isCanonicalRepositoryPath(path.endsWith('/') ? path.slice(0, -1) : path));

/** @param {unknown} value @returns {ImageInputsDecode} */
const decodeImageBuildInputs = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isStringArray(value.componentOrder)
    || !value.componentOrder.every(isImageComponent)
    || new Set(value.componentOrder).size !== value.componentOrder.length
    || !value.componentOrder.includes('codegraph') || !value.componentOrder.includes('harbor-runner')
    || !isPathPatternArray(value.nonImageInputs)
    || !isRecord(value.images) || !isRecord(value.imageExclusions)) {
    return { kind: 'invalid', message: 'image build inputs have an invalid top-level schema' };
  }
  const componentOrder = value.componentOrder;
  /** @type {Record<ImageComponent, readonly string[]>} */
  const images = { codegraph: [], 'harbor-runner': [] };
  /** @type {Record<ImageComponent, readonly string[]>} */
  const imageExclusions = { codegraph: [], 'harbor-runner': [] };
  if (Object.keys(value.images).some((component) => !isImageComponent(component))
    || Object.keys(value.imageExclusions).some((component) => !isImageComponent(component))) {
    return { kind: 'invalid', message: 'image build inputs contain an unknown image component' };
  }
  for (const component of IMAGE_COMPONENTS) {
    const paths = value.images[component];
    const exclusions = value.imageExclusions[component];
    if (!isPathPatternArray(paths) || !isPathPatternArray(exclusions)) {
      return { kind: 'invalid', message: `image build inputs for ${component} are invalid` };
    }
    images[component] = paths;
    imageExclusions[component] = exclusions;
  }
  return { kind: 'valid', value: { schemaVersion: 1, componentOrder, nonImageInputs: value.nonImageInputs, images, imageExclusions } };
};

/** @param {unknown} value @returns {DeploymentTargetsDecode} */
const decodeDeploymentTargets = (value) => {
  if (!isRecord(value) || value.schemaVersion !== 1 || !isRecord(value.strategies) || !isRecord(value.targets)) {
    return { kind: 'invalid', message: 'deployment targets have an invalid top-level schema' };
  }
  /** @type {Record<string, FluxKustomizeStrategy>} */
  const strategies = {};
  for (const [name, raw] of Object.entries(value.strategies)) {
    if (!isRecord(raw) || raw.kind !== 'flux-kustomize') return { kind: 'invalid', message: `unsupported strategy ${name}` };
    strategies[name] = { kind: 'flux-kustomize' };
  }
  /** @type {Record<string, DeploymentTarget>} */
  const targets = {};
  for (const [name, raw] of Object.entries(value.targets)) {
    if (!isRecord(raw) || raw.strategy !== 'flux-kustomize' || !isRecord(raw.imageDigestVariables) || !isRecord(raw.releaseBundle)) {
      return { kind: 'invalid', message: `deployment target ${name} is invalid` };
    }
    /** @type {Partial<Record<ImageComponent, string>>} */
    const imageDigestVariables = {};
    for (const [component, variable] of Object.entries(raw.imageDigestVariables)) {
      if (!isImageComponent(component) || typeof variable !== 'string'
        || !/^[A-Z][A-Z0-9_]*_DIGEST$/u.test(variable)) return { kind: 'invalid', message: `invalid digest variable in target ${name}` };
      imageDigestVariables[component] = variable;
    }
    if (Object.keys(raw.imageDigestVariables).some((component) => !isImageComponent(component))
      || IMAGE_COMPONENTS.some((component) => imageDigestVariables[component] === undefined)) {
      return { kind: 'invalid', message: `deployment target ${name} is missing an image digest variable` };
    }
    const bundle = raw.releaseBundle;
    const fields = ['stateFile', 'manifestDirectory', 'resultDirectory', 'bootstrapBaselineFile', 'versionPolicyFile', 'initialVersion', 'versionVariable'];
    if (fields.some((field) => typeof bundle[field] !== 'string' || bundle[field].length === 0)
      || fields.filter((field) => field !== 'initialVersion' && field !== 'versionVariable')
        .some((field) => typeof bundle[field] !== 'string' || !isCanonicalRepositoryPath(bundle[field]))
      || !isPathPatternArray(bundle.configurationPaths)) {
      return { kind: 'invalid', message: `release bundle for target ${name} is invalid` };
    }
    if (typeof raw.digestFile !== 'string' || !isCanonicalRepositoryPath(raw.digestFile)) {
      return { kind: 'invalid', message: `deployment target ${name} is missing required paths or values` };
    }
    const stateFile = requiredString(bundle, 'stateFile');
    const manifestDirectory = requiredString(bundle, 'manifestDirectory');
    const resultDirectory = requiredString(bundle, 'resultDirectory');
    const bootstrapBaselineFile = requiredString(bundle, 'bootstrapBaselineFile');
    const versionPolicyFile = requiredString(bundle, 'versionPolicyFile');
    const initialVersion = requiredString(bundle, 'initialVersion');
    const versionVariable = requiredString(bundle, 'versionVariable');
    const digestFile = raw.digestFile;
    if (!Object.hasOwn(strategies, raw.strategy)) {
      return { kind: 'invalid', message: `deployment target ${name} references an unknown strategy` };
    }
    targets[name] = { strategy: 'flux-kustomize', digestFile, imageDigestVariables, releaseBundle: {
      stateFile, manifestDirectory, resultDirectory, bootstrapBaselineFile, versionPolicyFile,
      initialVersion, versionVariable, configurationPaths: bundle.configurationPaths,
    } };
  }
  return { kind: 'valid', value: { schemaVersion: 1, strategies, targets } };
};

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
/** @param {string} relativePath @returns {unknown} */
const readJson = (relativePath) => parseJson(readFileSync(resolve(root, relativePath), 'utf8'));
const decodedImageBuildInputs = decodeImageBuildInputs(readJson('infra/release/image-build-inputs.json'));
if (decodedImageBuildInputs.kind === 'invalid') throw new TypeError(decodedImageBuildInputs.message);
const imageBuildInputs = decodedImageBuildInputs.value;
const componentOrder = imageBuildInputs.componentOrder;
const imageInputs = imageBuildInputs.images;
const decodedDeploymentTargets = decodeDeploymentTargets(readJson('infra/release/deployment-targets.json'));
if (decodedDeploymentTargets.kind === 'invalid') throw new TypeError(decodedDeploymentTargets.message);
const deploymentTargets = decodedDeploymentTargets.value;

/** @param {string} path @param {string} input */
const matchesInput = (path, input) => input.endsWith('/')
  ? path.startsWith(input)
  : path === input;

/** @param {unknown} changedPaths @returns {ImageComponent[]} */
export const selectImageTargets = (changedPaths) => {
  if (!isStringArray(changedPaths)) {
    throw new TypeError('changed paths must be an array of strings');
  }
  if (!changedPaths.every(isCanonicalRepositoryPath)) throw new TypeError('changed paths must be canonical repository-relative paths');
  // Component exclusions are exact, reviewed host/CI-only files. Never use
  // a broad negative glob to hide an unclassified input or a shared dependency.
  const affects = (/** @type {ImageComponent} */ component, /** @type {string} */ path) => imageInputs[component].some((/** @type {string} */ input) => matchesInput(path, input))
    && !imageBuildInputs.imageExclusions[component].includes(path);
  const selected = componentOrder.filter((component) => changedPaths.some((path) => affects(component, path)));
  const unclassified = changedPaths.filter((path) => !componentOrder.some((component) => affects(component, path))
    && !imageBuildInputs.nonImageInputs.some((input) => matchesInput(path, input)));
  if (unclassified.length > 0) {
    throw new Error(`unclassified changed path(s): ${unclassified.join(', ')}`);
  }
  return selected;
};

/** @param {string} targetKey @returns {ResolvedDeploymentTarget} */
export const resolveDeploymentTarget = (targetKey) => {
  if (typeof targetKey !== 'string' || targetKey.trim().length === 0) {
    throw new TypeError('deployment target key is required');
  }
  const target = Object.hasOwn(deploymentTargets.targets, targetKey) ? deploymentTargets.targets[targetKey] : undefined;
  if (target === undefined) throw new Error(`unknown deployment target: ${targetKey}`);
  const strategy = Object.hasOwn(deploymentTargets.strategies, target.strategy) ? deploymentTargets.strategies[target.strategy] : undefined;
  if (strategy === undefined) throw new Error(`deployment target ${targetKey} references unknown strategy: ${target.strategy}`);
  return { targetKey, ...target, strategy: target.strategy, strategyKind: strategy.kind };
};

/** @param {string} source @param {string} variableName @param {string} digest @returns {string} */
export const updateDigestVariable = (source, variableName, digest) => {
  if (!/^sha256:[a-f0-9]{64}$/u.test(digest) || /^sha256:0{64}$/u.test(digest)) throw new TypeError('invalid image digest');
  if (!/^[A-Z][A-Z0-9_]*$/u.test(variableName)) throw new TypeError('invalid image digest variable');
  const marker = new RegExp(`^(\\s*${variableName}:\\s*)"sha256:[a-f0-9]{64}"(\\s*(?:#.*)?)$`, 'gmu');
  const matches = [...source.matchAll(marker)];
  if (matches.length !== 1) throw new Error(`expected exactly one image digest marker for ${variableName}; found ${matches.length}`);
  return source.replace(marker, `$1"${digest}"$2`);
};

/** @param {string} targetKey @param {string} source @returns {Record<string, string>} */
export const validateImageDigests = (targetKey, source) => {
  const target = resolveDeploymentTarget(targetKey);
  /** @type {Record<string, string>} */
  const imageDigests = {};
  for (const [image, variableName] of Object.entries(target.imageDigestVariables ?? {})) {
    const marker = new RegExp(`^\\s*${variableName}:\\s*"(sha256:[a-f0-9]{64})"\\s*$`, 'gmu');
    const matches = [...source.matchAll(marker)];
    if (matches.length !== 1) throw new Error(`expected exactly one image digest marker for ${variableName}; found ${matches.length}`);
    const first = matches[0];
    if (first === undefined) throw new Error('image digest match unexpectedly missing');
    const digest = captureGroup(first, 1);
    if (/^sha256:0{64}$/u.test(digest)) throw new Error(`${image.toUpperCase()} image digest is not publishable until its first GHCR promotion is merged`);
    imageDigests[image] = digest;
  }
  return imageDigests;
};

/** @param {string} targetKey @param {string} image @param {string} digest @param {string | undefined} sourceSha @returns {DigestUpdateResult} */
export const updateDeploymentImageDigest = (targetKey, image, digest, sourceSha) => {
  const target = resolveDeploymentTarget(targetKey);
  const variableName = isImageComponent(image) ? target.imageDigestVariables[image] : undefined;
  if (variableName === undefined) throw new Error(`unknown image for deployment target ${targetKey}: ${image}`);
  const digestPath = resolve(root, target.digestFile);
  const relativePath = relative(root, digestPath);
  if (relativePath.length === 0 || relativePath.startsWith('..') || isAbsolute(relativePath)) {
    throw new Error(`digest file escapes repository root: ${target.digestFile}`);
  }
  // The committed deployment map is read only in a trusted, clean checkout.
  // Read and inspect the same descriptor, never check a pathname then reopen it.
  if (realpathSync(dirname(digestPath)) !== resolve(realpathSync(root), dirname(target.digestFile))) {
    throw new Error('digest file has a symlinked parent');
  }
  const fd = openSync(digestPath, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  /** @type {string} */
  let source;
  /** @type {number} */
  let mode;
  try {
    const stat = fstatSync(fd);
    if (!stat.isFile()) throw new Error('digest file is not regular');
    mode = stat.mode & 0o777;
    source = readFileSync(fd, 'utf8');
  } finally {
    closeSync(fd);
  }
  let updated = updateDigestVariable(source, variableName, digest);
  if (sourceSha !== undefined) {
    updated = updateSourceVariable(updated, variableName.replace('_DIGEST', '_SOURCE_SHA'), sourceSha);
  }
  if (updated === source) return { targetKey, image, digest, changed: false };
  const temporary = `${digestPath}.${process.pid}.tmp`;
  writeFileSync(temporary, updated, { encoding: 'utf8', flag: 'wx', mode });
  try {
    renameSync(temporary, digestPath);
  } catch (error) {
    rmSync(temporary, { force: true });
    throw error;
  }
  return { targetKey, image, digest, changed: true };
};

/** @param {string} variableName @returns {RegExp} */
const sourceMarker = (variableName) => {
  if (!/^[A-Z][A-Z0-9_]*$/u.test(variableName)) throw new TypeError('invalid image source variable');
  return new RegExp('^([ \\t]*' + variableName + ':[ \\t]*)"([a-f0-9]{40})"([ \\t]*\\r?)$', 'gmu');
};

/** @param {string} source @param {string} variableName @param {string} sourceSha @returns {string} */
export const updateSourceVariable = (source, variableName, sourceSha) => {
  if (!/^[a-f0-9]{40}$/u.test(sourceSha) || /^0{40}$/u.test(sourceSha)) throw new Error('invalid image source SHA');
  const marker = sourceMarker(variableName);
  if ([...source.matchAll(marker)].length !== 1) throw new Error('missing or duplicate image source marker');
  return source.replace(marker, (match, prefix, previous, suffix) => {
    if (prefix === undefined || previous === undefined || suffix === undefined) throw new Error('invalid image source marker');
    return prefix + '"' + sourceSha + '"' + suffix;
  });
};

/** @param {unknown} value @returns {Record<string, string>} */
const decodeRejectedSources = (value) => {
  if (!isRecord(value)) throw new TypeError('rejected deployment sources must be an object');
  /** @type {Record<string, string>} */
  const sources = {};
  for (const [component, sha] of Object.entries(value)) {
    if (!isImageComponent(component) || typeof sha !== 'string' || !/^[a-f0-9]{40}$/u.test(sha) || /^0{40}$/u.test(sha)) {
      throw new TypeError(`invalid rejected deployment source for ${component}`);
    }
    sources[component] = sha;
  }
  return sources;
};

/** @param {string} targetKey @param {string} source @param {(sha: string) => string[]} pathsSince @param {unknown} rejectedSources @returns {ImageComponent[]} */
export const selectPendingImages = (targetKey, source, pathsSince, rejectedSources = {}) => {
  const decodedRejectedSources = decodeRejectedSources(rejectedSources);
  const target = resolveDeploymentTarget(targetKey);
  return componentOrder.filter((component) => {
    const digestVariable = target.imageDigestVariables[component];
    if (digestVariable === undefined) throw new Error(`missing digest variable for ${component} in target ${targetKey}`);
    const variable = digestVariable.replace('_DIGEST', '_SOURCE_SHA');
    const matches = [...source.matchAll(sourceMarker(variable))];
    if (matches.length !== 1) throw new Error('missing or duplicate source marker: ' + variable);
    const first = matches[0];
    if (first === undefined) throw new Error('image source match unexpectedly missing');
    const base = captureGroup(first, 2);
    const rejected = decodedRejectedSources[component];
    if (rejected !== undefined) {
      if (!/^[a-f0-9]{40}$/u.test(rejected) || /^0{40}$/u.test(rejected)) throw new TypeError(`invalid rejected source SHA for ${component}`);
      // Do not repeatedly republish a source that already failed live E2E.
      // A newer change to this component (or an explicit manual publication)
      // can supersede the rejection.
      if (!selectImageTargets(pathsSince(rejected)).includes(component)) return false;
    }
    return /^0{40}$/u.test(base) || selectImageTargets(pathsSince(base)).includes(component);
  });
};

/** @param {string} base @param {string} head @returns {string[]} */
const changedBetween = (base, head) => execFileSync('git', ['diff', '--no-renames', '--name-only', '-z', base, head, '--'], { cwd: root })
  .toString('utf8').split('\0').filter(Boolean);

/** @param {readonly string[]} args @returns {DeploymentPlanRequest} */
const parseArgs = (args) => {
  const [command, ...rest] = args;
  if (command === 'resolve-target' && rest.length === 1 && rest[0] !== undefined) return { command, targetKey: rest[0] };
  if (command === 'validate-images' && rest.length === 1 && rest[0] !== undefined) return { command, targetKey: rest[0] };
  if (command === 'update-image-digest' && (rest.length === 6 || (rest.length === 8 && rest[6] === '--source'))
    && rest[0] === '--target' && rest[1] !== undefined && rest[2] === '--image' && rest[3] !== undefined
    && rest[4] === '--digest' && rest[5] !== undefined && (rest.length === 6 || rest[7] !== undefined)) {
    const sourceSha = rest[7];
    return sourceSha === undefined
      ? { command, targetKey: rest[1], image: rest[3], digest: rest[5] }
      : { command, targetKey: rest[1], image: rest[3], digest: rest[5], sourceSha };
  }
  if (command === 'select-pending-images' && rest.length === 1 && rest[0] !== undefined && /^[a-f0-9]{40}$/u.test(rest[0])) {
    const head = rest[0];
    const target = resolveDeploymentTarget('local-k3s');
    const source = readFileSync(resolve(root, target.digestFile), 'utf8');
    const releaseTarget = resolveDeploymentTarget('local-k3s');
    const releaseStatePath = resolve(root, releaseTarget.releaseBundle.stateFile);
    const releaseState = existsSync(releaseStatePath) ? readJson(releaseTarget.releaseBundle.stateFile) : { rejectedSources: {} };
    const rejectedSources = isRecord(releaseState) && Object.hasOwn(releaseState, 'rejectedSources')
      ? decodeRejectedSources(releaseState.rejectedSources)
      : {};
    const images = selectPendingImages('local-k3s', source, (base) => {
      execFileSync('git', ['merge-base', '--is-ancestor', base, head], { cwd: root });
      return changedBetween(base, head);
    }, rejectedSources);
    return { command, images };
  }
  if (command === 'select-images') {
    const changedJsonIndex = rest.indexOf('--changed-paths-json');
    if (changedJsonIndex >= 0 && rest.length === changedJsonIndex + 2 && rest[changedJsonIndex + 1] !== undefined) {
      const encodedPaths = rest[changedJsonIndex + 1];
      if (encodedPaths === undefined) throw new TypeError('changed paths JSON is required');
      const changedPaths = parseJson(encodedPaths);
      if (!isStringArray(changedPaths)) throw new TypeError('changed paths JSON must be an array of strings');
      return { command, changedPaths };
    }
    const baseIndex = rest.indexOf('--base');
    const headIndex = rest.indexOf('--head');
    if (baseIndex >= 0 && headIndex >= 0 && rest.length === 4) {
      const base = rest[baseIndex + 1];
      const head = rest[headIndex + 1];
      if (base === undefined || head === undefined) throw new TypeError('base and head commit IDs are required');
      if (!/^[a-f0-9]{40,64}$/iu.test(base) || !/^[a-f0-9]{40,64}$/iu.test(head)) {
        throw new TypeError('base and head must be exact Git commit IDs');
      }
      return { command, changedPaths: changedBetween(base, head) };
    }
  }
  throw new Error('usage: deployment-plan.mjs resolve-target <target-key> | validate-images <target-key> | select-pending-images <sha> | select-images --base <sha> --head <sha> | select-images --changed-paths-json <json-array> | update-image-digest --target <key> --image <name> --digest sha256:<64-hex> [--source <sha>]');
};

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const request = parseArgs(process.argv.slice(2));
    const result = request.command === 'resolve-target'
      ? resolveDeploymentTarget(request.targetKey)
      : request.command === 'select-pending-images' ? { images: request.images }
      : request.command === 'validate-images'
        ? validateImageDigests(request.targetKey, readFileSync(resolve(root, resolveDeploymentTarget(request.targetKey).digestFile), 'utf8'))
      : request.command === 'update-image-digest'
        ? updateDeploymentImageDigest(request.targetKey, request.image, request.digest, request.sourceSha)
        : { images: selectImageTargets(request.changedPaths) };
    process.stdout.write(`${JSON.stringify(result)}\n`);
  } catch (error) {
    process.stderr.write(`${error instanceof Error ? error.message : 'deployment plan failed'}\n`);
    process.exitCode = error instanceof Error && (error.message.startsWith('unknown deployment target:')
      || error.message.startsWith('unknown image for deployment target')
      || error.message.startsWith('unclassified changed path')) ? 2 : 1;
  }
}
