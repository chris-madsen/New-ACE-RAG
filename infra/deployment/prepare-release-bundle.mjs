#!/usr/bin/env node
// Adapt the old ACE configuration snapshot and immutable version-bundle layout.
// This is publication, not promotion: no active/stable deployment is claimed.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { resolve, basename } from 'node:path';
import {
  allocateDeploymentVersion, deploymentConfigDigestForFiles,
  normalizeDeploymentConfigBytes, validateDeploymentReleaseState,
} from './deployment-release.mjs';
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const read = path => JSON.parse(readFileSync(path, 'utf8'));
const git = (...args) => execFileSync('git', args, { maxBuffer: 16 * 1024 * 1024 });
const digest = value => /^sha256:[a-f0-9]{64}$/.test(value) && !/^sha256:0{64}$/.test(value);
export function createPublicationBundle(request, publications, lockFiles, source, output) {
  const targets = read('infra/release/deployment-targets.json');
  const target = targets.targets[request.targetKey];
  const state = read(target.releaseBundle.stateFile);
  const policy = read(target.releaseBundle.versionPolicyFile);
  if (!validateDeploymentReleaseState(state) || state.highestAssignedVersion !== request.previousVersion
      || request.major !== policy.major || request.status !== 'experimental-pre-release') throw Error('Release request does not match ledger');
  if (source !== git('rev-parse', 'HEAD').toString().trim()) throw Error('Release source differs from checkout');
  const images = publications.map(p => {
    const expected = 'ghcr.io/chris-madsen/new-ace-' + p.name;
    if (p.sourceSha !== source || p.repository !== expected || !digest(p.digest) || !/^[a-f0-9]{64}$/.test(p.archiveSha256))
      throw Error('Invalid published image: ' + p.name);
    const sbom = readFileSync(resolve(output, p.name + '.spdx.json'));
    return { name:p.name, reference:expected+'@'+p.digest, sourceSha:source,
      sbom:{path:p.name+'.spdx.json',sha256:sha256(sbom)}, archiveSha256:p.archiveSha256,
      provenance:'GitHub Actions build provenance attestation pushed to registry' };
  }).sort((a,b)=>a.name.localeCompare(b.name));
  if (JSON.stringify(images.map(p=>p.name)) !== JSON.stringify([...request.selectedImages].sort())
      || JSON.stringify(images.map(p=>p.name)) !== JSON.stringify(Object.keys(target.imageDigestVariables).sort())) throw Error('Incomplete image set');
  const allocation = allocateDeploymentVersion(state,request.impact,request.major,
    Object.fromEntries(images.map(p=>[p.name,p.sourceSha])),source);
  if (allocation.version !== request.version) throw Error('Version allocation mismatch');
  const paths = git('ls-files','-z','--',...target.releaseBundle.configurationPaths).toString().split('\0').filter(Boolean).sort();
  const configurationFiles = paths.map(path=>({path,sha256:sha256(normalizeDeploymentConfigBytes(git('show',source+':'+path)))}));
  const evidence = request.benchmarkEvidencePath ? read(request.benchmarkEvidencePath) : null;
  const chart = readFileSync('infra/helm/app-template.oci-ref','utf8').trim();
  if (!/^oci:\/\/.+@sha256:[a-f0-9]{64}$/.test(chart)) throw Error('Chart not pinned');
  const bundle = {
    schemaVersion:1,targetKey:request.targetKey,version:allocation.version,impact:request.impact,
    sourceMainSha:source,sourceMainTree:git('rev-parse','HEAD^{tree}').toString().trim(),
    selectedImages:images.map(p=>p.name),gitopsConfigSha256:deploymentConfigDigestForFiles(configurationFiles),
    configurationFiles,images,charts:[{name:'app-template',version:'4.5.0',reference:chart}],
    platform:{targetPlatform:'linux/amd64',nixFlakeLockSha256:sha256(readFileSync('infra/nix/flake.lock')),
      runtimeVersions:read('infra/deployment/platform-runtime.json'),role:'shared platform dependency; not installed by release'},
    dependencies:{runner:read('infra/oci-images/runner-image-inputs.json'),codegraph:read('infra/oci-images/codegraph-release.json'),
      lockFiles:lockFiles.map(path=>({path:basename(path),sha256:sha256(readFileSync(path))}))},
    benchmarkEvidence:evidence ? {path:'benchmark-evidence.json',sha256:sha256(readFileSync(request.benchmarkEvidencePath)),
      diagnosticOnly:true,publicationImagesUsed:false,variants:evidence.variants.map(v=>({variant:v.variant,savingsPercent:v.savingsPercent}))} : null,
    localControlArchive:request.localControlArchive ?? null,
    qualification:{status:'PUBLISHED_EXPERIMENTAL',deployment:'NOT_RUN',stable:false,
      qualityAndEconomics:'NOT_QUALIFIED',benchmarkArtifacts:request.localControlArchive ? 'retained separately on original server' : 'not included'}
  };
  // Publication consumes a version; deployment sets activeVersion separately.
  const publishedState={...allocation.state,activeVersion:state.activeVersion,stableVersion:state.stableVersion};
  return {bundle,publishedState};
}
if (process.argv[1] && resolve(process.argv[1])===resolve('infra/deployment/prepare-release-bundle.mjs')) {
  const [requestPath, source, output] = process.argv.slice(2);
  if (!requestPath || !output || !source) throw Error('Usage: prepare-release-bundle REQUEST SHA OUTPUT');
  const request=read(requestPath);
  const publications=request.selectedImages.map(name=>read(resolve(output,name+'-publication.json')));
  const locks=['hermes.uv.lock','harbor.uv.lock'].map(name=>resolve(output,name));
  const {bundle,publishedState}=createPublicationBundle(request,publications,locks,source,output);
  const out=resolve(output,request.version+'.json');
  if (existsSync(out)) throw Error('Immutable bundle already exists');
  writeFileSync(out,JSON.stringify(bundle,null,2)+'\n',{flag:'wx'});
  writeFileSync(resolve(output,'state.json'),JSON.stringify(publishedState,null,2)+'\n',{flag:'wx'});
  const runner=bundle.images.find(p=>p.name==='harbor-runner').reference.split('@')[1];
  const values=readFileSync('infra/helm/runner-values.yaml','utf8');
  if ((values.match(/sha256:0{64}/g)||[]).length!==1) throw Error('Expected one unpromoted Runner digest');
  writeFileSync(resolve(output,'runner-values.yaml'),values.replace(/sha256:0{64}/,runner),{flag:'wx'});
  const markers=bundle.images.map(p=>{
    const prefix=read('infra/release/deployment-targets.json').targets['local-k3s'].imageDigestVariables[p.name];
    return prefix+': "'+p.reference.split('@')[1]+'"\n'+prefix.replace('_DIGEST','_SOURCE_SHA')+': "'+source+'"';
  }).join('\n')+'\n';
  writeFileSync(resolve(output,'candidate-digests.yaml'),markers,{flag:'wx'});
  if (request.benchmarkEvidencePath) writeFileSync(resolve(output,'benchmark-evidence.json'),readFileSync(request.benchmarkEvidencePath),{flag:'wx'});
}
