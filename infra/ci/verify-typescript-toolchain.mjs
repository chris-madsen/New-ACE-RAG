import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isRecord = value => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {Record<string, unknown>} */
const object = value => {
  if (!isRecord(value)) throw new TypeError('Expected package metadata object');
  return value;
};
/** @param {string} path */
const read = path => object(JSON.parse(readFileSync(path,'utf8')));
const manifest=read('package.json');
const lock=read('package-lock.json');
const packages=object(lock.packages);
const compiler=object(packages['node_modules/typescript-native']);
assert.equal(compiler.name,'typescript');
assert.ok(typeof compiler.version === 'string');
assert.match(compiler.version,/^7\.\d+\.\d+$/);
assert.equal(object(manifest.devDependencies)['typescript-native'],'npm:typescript@'+compiler.version);
assert.equal(execFileSync(process.execPath,['node_modules/typescript-native/bin/tsc','--version'],{encoding:'utf8'}).trim(),'Version '+compiler.version);
assert.equal(ts.version,object(packages['node_modules/typescript']).version);
assert.equal(typeof ts.createSourceFile,'function');
assert.equal(typeof ts.SyntaxKind.AnyKeyword,'number');
console.log('Native compiler and JavaScript compiler API identities verified');
