import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import test from 'node:test';

const scriptPath = 'infra/worktrees/tests/riftri-portable-qualification.sh';

test('Riftri portable upstream control resolves the actual New ACE repository', () => {
  const script = readFileSync(scriptPath, 'utf8');
  // The script resides in infra/worktrees/tests; two levels only reach infra.
  assert.match(script, /ace="\$\(cd "\$\(dirname "\$\{BASH_SOURCE\[0\]\}"\)\/\.\.\/\.\.\/\.\." && pwd -P\)"/u);
  const root = resolve(dirname(scriptPath), '../../..');
  assert.equal(root, '.'.replace('.', resolve('.')));
  for (const required of [
    'infra/worktrees/git-worktree-lifecycle.mjs',
    'infra/worktrees/tests/riftri-portable-qualification.sh',
    'infra/worktrees/tests/riftri-hermes-hardening-probe.py',
  ]) {
    assert.equal(existsSync(resolve(root, required)), true, required);
    assert.ok(script.includes(`$ace/${required}`), required);
  }
  assert.doesNotMatch(script, /\$ace\/(?:scripts\/git-worktree-lifecycle|test\/riftri-hermes-hardening-probe)/u);
});
