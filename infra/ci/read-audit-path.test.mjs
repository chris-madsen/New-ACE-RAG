// @ts-check
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { isAdvisoryDocumentation, isOrdinaryDocumentationPath, readAuditPathBytes } from '../../scripts/read-audit-path.mjs';

test('isOrdinaryDocumentationPath rejects traversal, backslashes, and noncanonical segments', () => {
  assert.equal(isOrdinaryDocumentationPath('docs/README.md'), true);
  assert.equal(isOrdinaryDocumentationPath('README.md'), true);
  assert.equal(isOrdinaryDocumentationPath('docs/../openspec/changes/x/proposal.md'), false);
  assert.equal(isOrdinaryDocumentationPath('docs/./guide.md'), false);
  assert.equal(isOrdinaryDocumentationPath('docs//guide.md'), false);
  assert.equal(isOrdinaryDocumentationPath('docs\\guide.md'), false);
  assert.equal(isOrdinaryDocumentationPath('docs/AGENTS.md'), false);
});

test('readAuditPathBytes and isAdvisoryDocumentation refuse intermediate directory symlinks', () => {
  const previous = process.cwd();
  const root = mkdtempSync(join(tmpdir(), 'ace-audit-path-'));
  const outside = mkdtempSync(join(tmpdir(), 'ace-audit-outside-'));
  try {
    mkdirSync(join(root, 'docs'), { recursive: true });
    writeFileSync(join(outside, 'secret.md'), 'outside-secret\n');
    symlinkSync(outside, join(root, 'docs', 'escape'), 'dir');
    process.chdir(root);
    assert.equal(readAuditPathBytes('docs/escape/secret.md'), null);
    assert.equal(isAdvisoryDocumentation('docs/escape/secret.md'), false);
  } finally {
    process.chdir(previous);
    rmSync(root, { recursive: true, force: true });
    rmSync(outside, { recursive: true, force: true });
  }
});

test('readAuditPathBytes refuses dot-dot traversal and absolute paths', () => {
  const previous = process.cwd();
  const root = mkdtempSync(join(tmpdir(), 'ace-audit-trav-'));
  const outside = mkdtempSync(join(tmpdir(), 'ace-audit-abs-'));
  try {
    mkdirSync(join(root, 'docs'), { recursive: true });
    writeFileSync(join(root, 'top.txt'), 'top\n');
    writeFileSync(join(outside, 'abs.txt'), 'abs\n');
    process.chdir(root);
    assert.equal(readAuditPathBytes('docs/../top.txt'), null);
    assert.equal(readAuditPathBytes(join(outside, 'abs.txt')), null);
  } finally {
    process.chdir(previous);
    rmSync(root, { recursive: true, force: true });
    rmSync(outside, { recursive: true, force: true });
  }
});
