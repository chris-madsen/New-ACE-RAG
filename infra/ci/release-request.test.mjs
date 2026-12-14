import { test } from 'node:test';
import assert from 'node:assert/strict';
import { selectRequest, validateRequest } from '../deployment/select-release-request.mjs';
const prefix='infra/deployment/releases/local-k3s/requests/';
test('exactly one new release request; no arbitrary paths or malformed versions',()=>{
  assert.equal(selectRequest([prefix+'0.1.1.json']),prefix+'0.1.1.json');
  assert.equal(selectRequest([],'0.2.1'),prefix+'0.2.1.json');
  assert.throws(()=>selectRequest([prefix+'0.1.1.json',prefix+'0.2.1.json']));
  assert.throws(()=>selectRequest([],'../0.1.1'));
  assert.throws(()=>selectRequest([42]));
  assert.throws(()=>selectRequest(['../infra/deployment/releases/local-k3s/requests/0.1.1.json']));
  assert.throws(()=>selectRequest([],'999999999999999999999.0.0'));
});
test('release number is derived from actual infrastructure and logic impact',()=>{
  const state={schemaVersion:1,targetKey:'local-k3s',highestAssignedVersion:'0.1.1',activeVersion:'0.1.1',stableVersion:'0.1.1',failedVersions:[],rejectedSources:{},lastSourceSha:'a'.repeat(40)};
  const policy={schemaVersion:1,major:0,initialSourceSha:'b'.repeat(40)};
  const r={schemaVersion:1,targetKey:'local-k3s',previousVersion:'0.1.1',major:0,status:'experimental-pre-release',impact:'both',version:'0.2.2',selectedImages:['codegraph','harbor-runner']};
  assert.doesNotThrow(()=>validateRequest(r,state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest({...r,version:'0.3.2'},state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest(r,state,policy,['src/runtime.py']));
  assert.throws(()=>validateRequest({...r,major:'0'},state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest({...r,selectedImages:['codegraph']},state,policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest(r,{...state,lastSourceSha:null},policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest(r,{...state,targetKey:'other-target'},policy,['infra/nix/flake.lock','src/runtime.py']));
  assert.throws(()=>validateRequest(r,state,policy,['infra/../src/runtime.py']));
});
