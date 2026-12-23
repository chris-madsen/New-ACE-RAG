// @ts-check
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { allocateDeploymentVersion } from '../deployment/deployment-release.mjs';
import { createPublicationBundle } from '../deployment/prepare-release-bundle.mjs';

const source = execFileSync('git', ['rev-parse', 'HEAD']).toString('utf8').trim();
/** @param {unknown} value @returns {value is {highestAssignedVersion: string, activeVersion: string | null, stableVersion: string | null}} */
const isStateView = (value) => typeof value === 'object' && value !== null && !Array.isArray(value)
  && 'highestAssignedVersion' in value && typeof value.highestAssignedVersion === 'string'
  && 'activeVersion' in value && (typeof value.activeVersion === 'string' || value.activeVersion === null)
  && 'stableVersion' in value && (typeof value.stableVersion === 'string' || value.stableVersion === null);
/** @type {unknown} */
const parsedState = JSON.parse(readFileSync('infra/deployment/releases/local-k3s/state.json', 'utf8'));
if (!isStateView(parsedState)) throw new TypeError('release state fixture is invalid');
const state = parsedState;
const impact = 'infrastructure';
const major = 0;
const allocation = allocateDeploymentVersion(state, impact, major, { codegraph: source, 'harbor-runner': source }, source);

test('publication bundle binds exact images and leaves active and stable releases unchanged', async () => {
  const output = await mkdtemp(join(tmpdir(), 'ace-release-bundle-contract-'));
  try {
    await writeFile(join(output, 'codegraph.spdx.json'), '{"spdxVersion":"SPDX-2.3"}\n');
    await writeFile(join(output, 'harbor-runner.spdx.json'), '{"spdxVersion":"SPDX-2.3"}\n');
    await writeFile(join(output, 'hermes.uv.lock'), 'fixture hermes lock\n');
    await writeFile(join(output, 'harbor.uv.lock'), 'fixture harbor lock\n');
    const request = {
      schemaVersion: 1,
      targetKey: 'local-k3s',
      version: allocation.version,
      impact,
      major,
      previousVersion: state.highestAssignedVersion,
      status: 'experimental-pre-release',
      selectedImages: ['codegraph', 'harbor-runner'],
    };
    const publications = [
      { name: 'codegraph', sourceSha: source, repository: 'ghcr.io/chris-madsen/new-ace-codegraph', digest: `sha256:${'a'.repeat(64)}`, archiveSha256: 'b'.repeat(64) },
      { name: 'harbor-runner', sourceSha: source, repository: 'ghcr.io/chris-madsen/new-ace-harbor-runner', digest: `sha256:${'c'.repeat(64)}`, archiveSha256: 'd'.repeat(64) },
    ];
    const result = createPublicationBundle(request, publications,
      [join(output, 'hermes.uv.lock'), join(output, 'harbor.uv.lock')], source, output);

    assert.equal(result.bundle.version, allocation.version);
    assert.deepEqual(result.bundle.selectedImages, ['codegraph', 'harbor-runner']);
    assert.equal(result.bundle.qualification.deployment, 'NOT_RUN');
    assert.equal(result.publishedState.highestAssignedVersion, allocation.version);
    assert.equal(result.publishedState.activeVersion, state.activeVersion);
    assert.equal(result.publishedState.stableVersion, state.stableVersion);
  } finally {
    await rm(output, { recursive: true, force: true });
  }
});

test('malformed publication requests and image sets fail closed', () => {
  assert.throws(() => createPublicationBundle({}, [], [], source, tmpdir()), /invalid experimental release request/);
  assert.throws(() => createPublicationBundle({
    schemaVersion: 1, targetKey: 'local-k3s', version: '0.3.0', impact, major,
    previousVersion: state.highestAssignedVersion, status: 'experimental-pre-release', selectedImages: ['codegraph', 'codegraph'],
  }, [], [], source, tmpdir()), /invalid or duplicate selected image/);
});

test('lock file reads stay inside the publication output directory', () => {
  const request = {
    schemaVersion: 1, targetKey: 'local-k3s', version: '0.3.0', impact, major,
    previousVersion: state.highestAssignedVersion, status: 'experimental-pre-release', selectedImages: ['codegraph'],
  };
  const publication = {
    name: 'codegraph', sourceSha: source, repository: 'ghcr.io/chris-madsen/new-ace-codegraph',
    digest: `sha256:${'a'.repeat(64)}`, archiveSha256: 'b'.repeat(64),
  };
  assert.throws(() => createPublicationBundle(request, [publication], ['/etc/passwd'], source, tmpdir()), /inside the publication output directory/);
});

test('localControlArchive.images is preserved and validated in publication bundles', async () => {
  const output = await mkdtemp(join(tmpdir(), 'ace-release-bundle-archive-'));
  try {
    await writeFile(join(output, 'codegraph.spdx.json'), '{"spdxVersion":"SPDX-2.3"}\n');
    await writeFile(join(output, 'harbor-runner.spdx.json'), '{"spdxVersion":"SPDX-2.3"}\n');
    await writeFile(join(output, 'hermes.uv.lock'), 'fixture hermes lock\n');
    await writeFile(join(output, 'harbor.uv.lock'), 'fixture harbor lock\n');
    const archiveImages = [
      {
        name: 'gin-task',
        reference: `ghcr.io/chris-madsen/new-ace-gin-task@sha256:${'e'.repeat(64)}`,
        sourceSha: source,
      },
    ];
    const request = {
      schemaVersion: 1,
      targetKey: 'local-k3s',
      version: allocation.version,
      impact,
      major,
      previousVersion: state.highestAssignedVersion,
      status: 'experimental-pre-release',
      selectedImages: ['codegraph', 'harbor-runner'],
      localControlArchive: {
        availability: 'local-archive',
        sourceMainSha: source,
        files: [{ path: 'manifest.json', sha256: 'f'.repeat(64) }],
        images: archiveImages,
      },
    };
    const publications = [
      { name: 'codegraph', sourceSha: source, repository: 'ghcr.io/chris-madsen/new-ace-codegraph', digest: `sha256:${'a'.repeat(64)}`, archiveSha256: 'b'.repeat(64) },
      { name: 'harbor-runner', sourceSha: source, repository: 'ghcr.io/chris-madsen/new-ace-harbor-runner', digest: `sha256:${'c'.repeat(64)}`, archiveSha256: 'd'.repeat(64) },
    ];
    const lockFiles = [join(output, 'hermes.uv.lock'), join(output, 'harbor.uv.lock')];
    const result = createPublicationBundle(request, publications, lockFiles, source, output);
    assert.deepEqual(result.bundle.localControlArchive?.images, archiveImages);
    assert.throws(() => createPublicationBundle({
      ...request,
      localControlArchive: { ...request.localControlArchive, images: [{ name: 'bad', reference: 'mutable:latest' }] },
    }, publications, lockFiles, source, output), /invalid local control archive image/u);
  } finally {
    await rm(output, { recursive: true, force: true });
  }
});
