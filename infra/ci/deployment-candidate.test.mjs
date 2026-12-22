import { test } from 'node:test';
import assert from 'node:assert/strict';
import { planDeployment } from '../deployment/prepare-deployment-candidate.mjs';
const state={schemaVersion:1,targetKey:'local-k3s',highestAssignedVersion:'0.2.1',activeVersion:'0.2.1',stableVersion:'0.1.1',failedVersions:['0.2.1'],rejectedSources:{}};
test('rollback targets the exact recorded stable bundle and retains consumed number',()=>{
  const plan=planDeployment(state,'rollback','0.1.1');
  assert.equal(plan.version,'0.1.1');
  assert.equal(plan.proposedState.highestAssignedVersion,'0.2.1');
  assert.equal(plan.proposedState.activeVersion,'0.1.1');
  assert.throws(()=>planDeployment(state,'rollback','0.2.1'));
  assert.throws(()=>planDeployment({...state,stableVersion:null},'rollback',''));
});
test('candidate plan is pure and refuses a failed version',()=>{
  assert.throws(()=>planDeployment(state,'promote','0.2.1'));
  assert.equal(planDeployment(state,'promote','0.1.1').proposedState.activeVersion,'0.1.1');
  assert.equal(state.activeVersion,'0.2.1');
});

test('promote rejects versions greater than highestAssignedVersion', () => {
  assert.throws(() => planDeployment(state, 'promote', '0.9.9'), /activeVersion exceeds the highest assigned deployment version/u);
});
