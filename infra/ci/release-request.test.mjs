import { test } from 'node:test';
import assert from 'node:assert/strict';
import { selectRequest, validateRequest } from '../deployment/select-release-request.mjs';
const prefix='infra/deployment/releases/local-k3s/requests/';
test('exactly one new release request; no arbitrary paths or malformed versions',()=>{
  assert.equal(selectRequest([prefix+'0.1.1.json']),prefix+'0.1.1.json');
  assert.equal(selectRequest([],'0.2.1'),prefix+'0.2.1.json');
  assert.throws(()=>selectRequest([prefix+'0.1.1.json',prefix+'0.2.1.json']));
  assert.throws(()=>selectRequest([],'../0.1.1'));
});
test('release number is derived from actual infrastructure and logic impact',()=>{
  const state={targetKey:'local-k3s',highestAssignedVersion:'0.1.1'},policy={major:0};
  const r={schemaVersion:1,targetKey:'local-k3s',previousVersion:'0.1.1',major:0,status:'experimental-pre-release',impact:'both',version:'0.2.2'};
  assert.doesNotThrow(()=>validateRequest(r,state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest({...r,version:'0.3.2'},state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest(r,state,policy,['src/runtime.py']));
});
