import { test } from 'node:test';
import assert from 'node:assert/strict';
import { inspectProtectedPullRequest, assertRuntimeIdentityStable } from '../release/protected-pr-contract.mjs';
const head = 'a'.repeat(40), base = 'b'.repeat(40);
/** @type {Parameters<typeof inspectProtectedPullRequest>[0]} */
  const snapshot = { expectedHead: head, currentHead: head, expectedBase: base, currentBase: base, requiredChecks: ['verify'], checks: [{ name: 'verify', bucket: 'pass' }] };
test('exact head and base, observed required check', () => {
  assert.equal(inspectProtectedPullRequest(snapshot), true);
  assert.equal(inspectProtectedPullRequest({...snapshot, checks: []}), false);
  assert.throws(() => inspectProtectedPullRequest({...snapshot, currentHead: base}));
  assert.equal(inspectProtectedPullRequest({...snapshot, checks: [{name:'verify', bucket:'skipping'}]}), false);
  assert.throws(() => inspectProtectedPullRequest({...snapshot, checks: [{name:'verify', bucket:'fail'}]}));
});
test('runtime drift rejects release proof', () => {
  assert.equal(assertRuntimeIdentityStable({digest:'a'}, {digest:'a'}), true);
  assert.throws(() => assertRuntimeIdentityStable({digest:'a'}, {digest:'b'}));
});
