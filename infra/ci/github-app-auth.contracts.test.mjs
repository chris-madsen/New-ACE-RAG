// @ts-check
import assert from 'node:assert/strict';
import { createVerify, generateKeyPairSync } from 'node:crypto';
import { chmodSync, symlinkSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { createGitHubAppJwt, createInstallationToken, readGitHubAppPrivateKey } from '../release/github-app-auth.mjs';

/** @typedef {{url: string, init: RequestInit | undefined}} RecordedFetchCall */

/** @param {string} value @returns {unknown} */
const decodeJson = (value) => {
  /** @type {unknown} */
  const decoded = JSON.parse(value);
  return decoded;
};

/** @param {RecordedFetchCall[]} calls @param {number} index @returns {RecordedFetchCall} */
const requiredCall = (calls, index) => {
  const call = calls[index];
  if (call === undefined) throw new Error(`expected fetch call ${index}`);
  return call;
};

test('App JWT is a short-lived RS256 token scoped to the configured App ID', () => {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const nowSeconds = 1_800_000_000;
  const jwt = createGitHubAppJwt({ appId: 6073028, privateKey: privateKey.export({ type: 'pkcs8', format: 'pem' }), nowSeconds });
  const segments = jwt.split('.');
  const headerPart = segments[0];
  const payloadPart = segments[1];
  const signaturePart = segments[2];
  if (headerPart === undefined || payloadPart === undefined || signaturePart === undefined) {
    throw new Error('App JWT must contain three segments');
  }
  assert.deepEqual(decodeJson(Buffer.from(headerPart, 'base64url').toString('utf8')), { alg: 'RS256', typ: 'JWT' });
  assert.deepEqual(decodeJson(Buffer.from(payloadPart, 'base64url').toString('utf8')), {
    iat: nowSeconds - 60,
    exp: nowSeconds + 540,
    iss: '6073028',
  });
  const verifier = createVerify('RSA-SHA256');
  verifier.update(`${headerPart}.${payloadPart}`);
  verifier.end();
  assert.equal(verifier.verify(publicKey, Buffer.from(signaturePart, 'base64url')), true);
});

test('installation token request is repository-scoped and least privilege', async () => {
  const { privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  /** @type {RecordedFetchCall[]} */
  const calls = [];
  /** @type {typeof fetch} */
  const fetchImpl = async (url, init) => {
    calls.push({ url: String(url), init });
    if (calls.length === 1) return new Response(JSON.stringify({ id: 98765 }), { status: 200 });
    return new Response(JSON.stringify({ token: 'synthetic-installation-token', expires_at: '2027-01-01T00:00:00Z' }), { status: 201 });
  };
  const result = await createInstallationToken({
    appId: 6073028,
    privateKey: privateKey.export({ type: 'pkcs8', format: 'pem' }),
    owner: 'chris-madsen',
    repository: 'New-ACE-RAG',
    fetchImpl,
    nowSeconds: 1_800_000_000,
  });
  assert.equal(result.token, 'synthetic-installation-token');

  assert.equal(calls.length, 2);
  const installationCall = requiredCall(calls, 0);
  assert.equal(installationCall.url, 'https://api.github.com/repos/chris-madsen/New-ACE-RAG/installation');
  const installationInit = installationCall.init;
  if (installationInit === undefined) throw new Error('installation request omitted fetch options');
  const authorization = new Headers(installationInit.headers).get('authorization');
  if (authorization === null) throw new Error('installation request omitted authorization');
  assert.match(authorization, /^Bearer [A-Za-z0-9._-]+$/u);

  const tokenCall = requiredCall(calls, 1);
  assert.equal(tokenCall.url, 'https://api.github.com/app/installations/98765/access_tokens');
  const tokenInit = tokenCall.init;
  if (tokenInit === undefined || typeof tokenInit.body !== 'string') {
    throw new Error('installation token request body must be JSON text');
  }
  assert.deepEqual(decodeJson(tokenInit.body), {
    repositories: ['New-ACE-RAG'],
    permissions: { contents: 'write', pull_requests: 'write', checks: 'read' },
  });
  const recordedCalls = JSON.stringify(calls);
  if (recordedCalls === undefined) throw new Error('fetch call log could not be serialized');
  assert.doesNotMatch(recordedCalls, /synthetic-installation-token/u);
});

test('App auth rejects bad credentials and does not include key bytes in errors', async () => {
  const privateKey = 'synthetic-private-key-never-log';
  assert.throws(() => createGitHubAppJwt({ appId: 6073028, privateKey, nowSeconds: 1_800_000_000 }), /valid RSA private key/u);
  assert.throws(() => createGitHubAppJwt({ appId: 0, privateKey: 'unused', nowSeconds: 1_800_000_000 }), /positive numeric GitHub App ID/u);
  const { privateKey: validKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  await assert.rejects(createInstallationToken({
    appId: 6073028,
    privateKey: validKey.export({ type: 'pkcs8', format: 'pem' }),
    owner: 'chris-madsen',
    repository: 'New-ACE-RAG',
    fetchImpl: async () => new Response('untrusted response text', { status: 403 }),
    nowSeconds: 1_800_000_000,
  }), (error) => {
    if (!(error instanceof Error)) return false;
    assert.match(error.message, /installation API request failed with status 403/u);
    assert.doesNotMatch(error.message, /untrusted response text/u);
    return true;
  });
});

test('local App private-key reader accepts only an owner-private regular key file', (t) => {
  const { privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const keyBytes = privateKey.export({ type: 'pkcs8', format: 'pem' });
  const directory = mkdtempSync(join(tmpdir(), 'ace-release-app-key-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const keyPath = join(directory, 'release-app.pem');
  writeFileSync(keyPath, keyBytes, { mode: 0o600 });
  chmodSync(keyPath, 0o600);
  assert.equal(readGitHubAppPrivateKey(keyPath).asymmetricKeyType, 'rsa');
  if (process.platform !== 'win32') {
    const linkPath = join(directory, 'release-app-link.pem');
    symlinkSync(keyPath, linkPath);
    assert.throws(() => readGitHubAppPrivateKey(linkPath), /valid owner-private RSA key/u);
    chmodSync(keyPath, 0o644);
    assert.throws(() => readGitHubAppPrivateKey(keyPath), /mode 0600/u);
  }
});

test('installation token rejects dot-segment repository names', async () => {
  const { privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const pem = privateKey.export({ type: 'pkcs8', format: 'pem' });
  for (const repository of ['.', '..']) {
    await assert.rejects(createInstallationToken({
      appId: 6073028,
      privateKey: pem,
      owner: 'chris-madsen',
      repository,
      fetchImpl: async () => { throw new Error('must not issue HTTP request'); },
      nowSeconds: 1_800_000_000,
    }), /canonical GitHub owner and repository/u);
  }
});
