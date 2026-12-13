import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
test('CI and locked Nix use the same exact Node 24 release',()=>{
  const version=readFileSync('.node-version','utf8').trim();
  assert.match(version,/^24\.\d+\.\d+$/);
  assert.equal(readFileSync('infra/nix/node-version','utf8').trim(),version);
  assert.match(readFileSync('infra/nix/flake.nix','utf8'),/assert pkgs\.nodejs_24\.version == nodeVersion/);
  for (const file of readdirSync('.github/workflows').filter(f=>f.endsWith('.yml'))) {
    const source=readFileSync('.github/workflows/'+file,'utf8');
    if(source.includes('actions/setup-node@'))assert.match(source,/node-version-file: \.node-version/);
    assert.doesNotMatch(source,/node-version:\s*['"]?2[02](?:\D|$)/);
  }
});
test('release uses verified Node 24 native Actions and provenance composite',()=>{
  const workflow=readFileSync('.github/workflows/oci-publish.yml','utf8');
  assert.doesNotMatch(workflow,/anchore\/sbom-action@f8bdd1d8ac5e901a77a92f111440fdb1b593736b/);
  assert.doesNotMatch(workflow,/actions\/attest-build-provenance@c074443f1aee8d4aeeae555aebba3282517141b2/);
  const registry=JSON.parse(readFileSync('infra/release/deployment-targets.json','utf8'));
  assert.ok(registry.targets['local-k3s'].releaseBundle.configurationPaths.includes('.node-version'));
});
