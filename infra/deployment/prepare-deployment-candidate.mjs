// Adapt the old ACE exact-bundle restore contract to a job-based Harbor runtime.
// Prepare a version-specific render, not an unconditional live Job creation.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { deploymentConfigDigestForFiles, normalizeDeploymentConfigBytes,
  validateDeploymentReleaseState, rollbackStateToStable } from './deployment-release.mjs';
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const git=(...args)=>execFileSync('git',args,{maxBuffer:32*1024*1024});
const sha=b=>createHash('sha256').update(b).digest('hex');
const isVersion=v=>typeof v==='string' && /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.test(v);
export function planDeployment(state,operation,version) {
  if (!validateDeploymentReleaseState(state)) throw Error('Invalid release state');
  if (operation==='rollback') {
    const next=rollbackStateToStable(state,state.activeVersion);
    if(version && version!==next.activeVersion)throw Error('Rollback must use recorded stable version');
    return {version:next.activeVersion,proposedState:next};
  }
  if(operation!=='promote'||!isVersion(version)||state.failedVersions.includes(version))throw Error('Invalid candidate version');
  return {version,proposedState:{...state,activeVersion:version}};
}
export function prepareCandidate(operation,version,out) {
  const base='infra/deployment/releases/local-k3s';
  const state=read(base+'/state.json');
  const plan=planDeployment(state,operation,version);
  const bundle=read(base+'/versions/'+plan.version+'.json');
  if(bundle.version!==plan.version||bundle.targetKey!==state.targetKey)throw Error('Bundle identity mismatch');
  const source=bundle.sourceMainSha;
  if(!/^[a-f0-9]{40}$/.test(source)||git('rev-parse','v'+bundle.version+'^{commit}').toString().trim()!==source)throw Error('Tag/source mismatch');
  git('merge-base','--is-ancestor',source,'HEAD');
  const target=read('infra/release/deployment-targets.json').targets[state.targetKey];
  const matches=path=>target.releaseBundle.configurationPaths.some(p=>p.endsWith('/')?path.startsWith(p):path===p);
  const files=bundle.configurationFiles;
  if(deploymentConfigDigestForFiles(files)!==bundle.gitopsConfigSha256)throw Error('Configuration manifest mismatch');
  const bytes=new Map();
  for(const file of files) {
    if(!matches(file.path)||file.path.split('/').some(s=>s==='..'||s==='')||file.path.includes('\\'))throw Error('Unapproved configuration path');
    const data=git('show',source+':'+file.path);
    if(sha(normalizeDeploymentConfigBytes(data))!==file.sha256)throw Error('Configuration bytes differ: '+file.path);
    bytes.set(file.path,data);
  }
  const images=Object.fromEntries(bundle.images.map(i=>[i.name,i]));
  for(const name of Object.keys(target.imageDigestVariables)) {
    const image=images[name];
    if(!image||!new RegExp('^ghcr.io/chris-madsen/new-ace-'+name+'@sha256:[a-f0-9]{64}$').test(image.reference)||image.sourceSha!==source||image.reference.endsWith(':'+ '0'.repeat(64)))throw Error('Unpublished image identity');
    if(state.rejectedSources?.[name]===image.sourceSha)throw Error('Rejected source cannot be promoted');
  }
  const chart=bundle.charts.find(c=>c.name==='app-template');
  if(!chart||chart.reference!==bytes.get('infra/helm/app-template.oci-ref')?.toString().trim())throw Error('Chart identity mismatch');
  if(existsSync(out))throw Error('Output must not exist');
  mkdirSync(out,{recursive:true});
  // Write only target rendering inputs, never restore old workflow code into main.
  for(const [path,data] of bytes) {
    if(!path.startsWith('infra/k8s/')&&!path.startsWith('infra/helm/'))continue;
    const dest=resolve(out,'configuration',path);mkdirSync(dirname(dest),{recursive:true});writeFileSync(dest,data,{flag:'wx'});
  }
  const values=bytes.get('infra/helm/runner-values.yaml').toString();
  if((values.match(/sha256:0{64}/g)||[]).length!==1)throw Error('Missing unpromoted Runner marker');
  writeFileSync(resolve(out,'runner-values.yaml'),values.replace(/sha256:0{64}/,images['harbor-runner'].reference.split('@')[1]),{flag:'wx'});
  const markers=Object.entries(target.imageDigestVariables).map(([name,v])=>v+': "'+images[name].reference.split('@')[1]+'"\n'+v.replace('_DIGEST','_SOURCE_SHA')+': "'+source+'"').join('\n')+'\n';
  writeFileSync(resolve(out,'candidate-digests.yaml'),markers,{flag:'wx'});
  writeFileSync(resolve(out,'plan.json'),JSON.stringify({schemaVersion:1,operation,version:bundle.version,sourceMainSha:source,images:bundle.images,chart:chart.reference,gitopsConfigSha256:bundle.gitopsConfigSha256,previousState:state,proposedState:plan.proposedState,status:'RENDER_CANDIDATE_ONLY',requires:'reviewed shared-platform admission and real Harbor task E2E; no live deployment'},null,2)+'\n',{flag:'wx'});
  return bundle;
}
if(process.argv[1] && pathToFileURL(resolve(process.argv[1])).href===import.meta.url) {
  const [operation,version,out]=process.argv.slice(2);
  if(!out)throw Error('Usage: prepare-deployment-candidate promote|rollback VERSION NEW_OUTPUT_DIRECTORY');
  prepareCandidate(operation,version,out);
}
