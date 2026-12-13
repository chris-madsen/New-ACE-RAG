import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { calculateNextDeploymentVersion, classifyDeploymentImpact } from './deployment-release.mjs';
const prefix='infra/deployment/releases/local-k3s/requests/';
const versionPattern=/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;
const git=(...args)=>execFileSync('git',args,{encoding:'utf8'}).trim();
export function selectRequest(paths, requestedVersion='') {
  if (requestedVersion) {
    if (!versionPattern.test(requestedVersion)) throw Error('Invalid release version');
    return prefix+requestedVersion+'.json';
  }
  const matches=paths.filter(p=>p.startsWith(prefix)&&p.endsWith('.json')&&versionPattern.test(p.slice(prefix.length,-5)));
  if(matches.length!==1) throw Error('Exactly one new version request required');
  return matches[0];
}
export function validateRequest(request, state, policy, changedPaths) {
  if (request.schemaVersion!==1 || request.targetKey!==state.targetKey ||
      request.previousVersion!==state.highestAssignedVersion || request.major!==policy.major ||
      request.status!=='experimental-pre-release' || !versionPattern.test(request.version))
    throw Error('Request does not match release ledger/policy');
  const impact=classifyDeploymentImpact(changedPaths);
  if (impact!==request.impact || impact==='none') throw Error('Request impact differs from actual changes: '+impact);
  if(calculateNextDeploymentVersion(state.highestAssignedVersion,impact,policy.major)!==request.version)
    throw Error('Incorrect version increment');
}
if (process.argv[1]?.endsWith('/select-release-request.mjs') || process.argv[1]==='infra/deployment/select-release-request.mjs') {
  const [before='',version='']=process.argv.slice(2);
  const paths=version?[]:git('diff','--diff-filter=A','--name-only',before,'HEAD').split('\n');
  const path=selectRequest(paths,version);
  const request=JSON.parse(readFileSync(path,'utf8'));
  if(path!==prefix+request.version+'.json')throw Error('Request filename/version mismatch');
  const state=JSON.parse(readFileSync('infra/deployment/releases/local-k3s/state.json','utf8'));
  const policy=JSON.parse(readFileSync('infra/deployment/releases/local-k3s/version-policy.json','utf8'));
  validateRequest(request,state,policy,git('diff','--name-only',state.lastSourceSha,'HEAD').split('\n').filter(Boolean));
  console.log(path);
}
