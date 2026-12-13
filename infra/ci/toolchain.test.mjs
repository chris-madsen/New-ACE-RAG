import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
test('CI and locked Nix use the same exact Node 24 release',()=>{
  const version=readFileSync('.node-version','utf8').trim();
  assert.match(version,/^24\.\d+\.\d+$/);
  assert.equal(readFileSync('infra/nix/node-version','utf8').trim(),version);
  /** @type {unknown} */
  const receipt=JSON.parse(readFileSync('infra/nix/toolchain-versions.json','utf8'));
  /** @type {unknown} */
  const lock=JSON.parse(readFileSync('infra/nix/flake.lock','utf8'));
  /** @type {unknown} */
  const manifest=JSON.parse(readFileSync('package.json','utf8'));
  assert.ok(typeof receipt==='object'&&receipt!==null&&'nixpkgs' in receipt&&'node' in receipt&&'python' in receipt&&'pnpm' in receipt&&'uv' in receipt);
  assert.ok(typeof lock==='object'&&lock!==null&&'nodes' in lock&&typeof lock.nodes==='object'&&lock.nodes!==null&&'nixpkgs' in lock.nodes);
  const nixpkgs=lock.nodes.nixpkgs;
  assert.ok(typeof nixpkgs==='object'&&nixpkgs!==null&&'locked' in nixpkgs&&typeof nixpkgs.locked==='object'&&nixpkgs.locked!==null&&'rev' in nixpkgs.locked);
  assert.ok(typeof manifest==='object'&&manifest!==null&&'packageManager' in manifest&&typeof manifest.packageManager==='string');
  assert.equal(receipt.nixpkgs,nixpkgs.locked.rev);
  assert.equal(receipt.node,version);
  assert.equal(receipt.python,readFileSync('infra/nix/python-version','utf8').trim());
  assert.equal(receipt.pnpm,manifest.packageManager.split('@')[1]);
  assert.ok(typeof receipt.python==='string'&&typeof receipt.uv==='string');
  assert.match(receipt.python,/^3\.14\.\d+$/);
  assert.match(receipt.uv,/^\d+\.\d+\.\d+$/);
  for (const file of readdirSync('.github/workflows').filter(f=>f.endsWith('.yml'))) {
    const source=readFileSync('.github/workflows/'+file,'utf8');
    if(source.includes('actions/setup-node@'))assert.match(source,/node-version-file: \.node-version/);
    if(source.includes('actions/setup-python@'))assert.match(source,/python-version-file: infra\/nix\/python-version/);
    if(source.includes('infra/ci/verify.sh'))assert.match(source,/nix[^\n]*develop[^\n]*\.\/infra\/nix#ci/);
    assert.doesNotMatch(source,/node-version:\s*['"]?2[02](?:\D|$)/);
  }
});
test('release uses verified Node 24 native Actions and provenance composite',()=>{
  const workflow=readFileSync('.github/workflows/oci-publish.yml','utf8');
  assert.doesNotMatch(workflow,/anchore\/sbom-action@f8bdd1d8ac5e901a77a92f111440fdb1b593736b/);
  assert.doesNotMatch(workflow,/actions\/attest-build-provenance@c074443f1aee8d4aeeae555aebba3282517141b2/);
  /** @type {unknown} */
  const registry=JSON.parse(readFileSync('infra/release/deployment-targets.json','utf8'));
  assert.ok(typeof registry==='object'&&registry!==null&&'targets' in registry&&typeof registry.targets==='object'&&registry.targets!==null&&'local-k3s' in registry.targets);
  const target=registry.targets['local-k3s'];
  assert.ok(typeof target==='object'&&target!==null&&'releaseBundle' in target&&typeof target.releaseBundle==='object'&&target.releaseBundle!==null&&'configurationPaths' in target.releaseBundle);
  const paths=target.releaseBundle.configurationPaths;
  assert.ok(Array.isArray(paths)&&paths.some((entry)=>entry==='.node-version'));
});
