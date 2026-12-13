#!/usr/bin/env node
import { readdir, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);
/** @param {unknown} value @returns {Record<string, unknown>} */
const record = (value) => isRecord(value) ? value : {};
/** @param {unknown} value @returns {unknown[]} */
const array = (value) => Array.isArray(value) ? value : [];
/** @param {unknown} value @param {string} fallback */
const string = (value, fallback) => typeof value === 'string' ? value : fallback;
/** @param {unknown} value @returns {number|null} */
const parseSeverity = value => {
  if (typeof value !== 'number' && (typeof value !== 'string' || !/^[0-9]+(?:\.[0-9]+)?$/u.test(value))) return null;
  const number = Number(value);
  return Number.isFinite(number) && number >= 0 && number <= 10 ? number : null;
};
const args = process.argv.slice(2);
const dirIndex = args.indexOf('--dir');
const root = resolve((dirIndex >= 0 ? args[dirIndex + 1] : undefined) ?? process.env.CODEQL_SARIF_DIR ?? 'codeql-results');

/** @type {string[]} */
const files = [];
/** @param {string} directory @returns {Promise<void>} */
const walk = async (directory) => {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const full = resolve(directory, entry.name);
    if (entry.isDirectory()) await walk(full);
    else if (entry.isFile() && entry.name.endsWith('.sarif')) files.push(full);
  }
};

try {
  await walk(root);
} catch {
  process.stderr.write(`[codeql-gate] SARIF directory is missing: ${root}\n`);
  process.exit(2);
}
if (files.length === 0) {
  process.stderr.write(`[codeql-gate] no SARIF files under ${root}\n`);
  process.exit(2);
}

const findings = [];
const extractionErrors = [];
const malformedSarif = [];
const unclassifiedFindings = [];
let codeqlRuns = 0;
for (const file of files) {
  /** @type {unknown} */
  let sarif;
  try {
    sarif = JSON.parse(await readFile(file, 'utf8'));
  } catch (error) {
    malformedSarif.push({ file, message: error instanceof Error ? error.message : String(error) });
    continue;
  }
  if (!isRecord(sarif) || sarif.version !== '2.1.0' || !Array.isArray(sarif.runs) || sarif.runs.length === 0) {
    malformedSarif.push({ file, message: 'expected SARIF 2.1.0 with at least one analysis run' });
    continue;
  }
  for (const rawRun of array(sarif.runs)) {
    const run = record(rawRun);
    const tool = record(run.tool);
    const driver = record(tool.driver);
    const driverName = driver.name;
    if (typeof driverName !== 'string' || !/codeql/iu.test(driverName)) {
      malformedSarif.push({ file, message: 'unexpected or missing analysis driver' });
      continue;
    }
    if (run.results !== undefined && !Array.isArray(run.results)) {
      malformedSarif.push({ file, message: 'analysis results must be an array' });
      continue;
    }
    if (tool.extensions !== undefined && !Array.isArray(tool.extensions)) {
      malformedSarif.push({ file, message: 'tool extensions must be an array' });
      continue;
    }
    const ruleComponents = [driver, ...array(tool.extensions)];
    if (ruleComponents.some(component => !isRecord(component)
        || (component.rules !== undefined && !Array.isArray(component.rules))
        || array(component.rules).some(rule => !isRecord(rule) || typeof rule.id !== 'string'))) {
      malformedSarif.push({ file, message: 'malformed analysis rule component' });
      continue;
    }
    codeqlRuns += 1;
    const rules = ruleComponents.flatMap(component => array(record(component).rules).map(record));
    for (const rawResult of array(run.results)) {
      if (!isRecord(rawResult) || typeof rawResult.ruleId !== 'string' || !rawResult.ruleId) {
        malformedSarif.push({ file, message: 'malformed analysis result or missing rule identifier' });
        continue;
      }
      const result = rawResult;
      const ruleId = rawResult.ruleId;
      const location = record(record(array(result.locations)[0]).physicalLocation);
      const uri = string(record(location.artifactLocation).uri, 'unknown');
      const startLine = record(location.region).startLine;
      const line = typeof startLine === 'number' && Number.isInteger(startLine) ? startLine : null;
      const message = string(record(result.message).text, '');
      if (ruleId.includes('diagnostics/extraction-errors')) {
        extractionErrors.push({ ruleId, uri, line, message });
        continue;
      }
      const matchingRules = rules.filter((rule) => rule.id === ruleId);
      const sources = [result, ...matchingRules];
      const invalidProperties = sources.some(source => source.properties !== undefined && !isRecord(source.properties));
      const rawSeverities = sources
        .map(source => record(source.properties))
        .filter(properties => Object.hasOwn(properties, 'security-severity'))
        .map(properties => properties['security-severity']);
      const severities = rawSeverities.map(parseSeverity);
      const securitySeverity = severities[0];
      // Never let a result-level score downgrade a conflicting rule score.
      if (invalidProperties || securitySeverity == null || !severities.every(value => value === securitySeverity)) {
        unclassifiedFindings.push({ ruleId, uri, line, message, rawSeverity: rawSeverities[0] ?? null, rawSeverities });
        continue;
      }
      findings.push({ ruleId, securitySeverity, uri, line, message });
    }
  }
}

const high = findings.filter(({ securitySeverity }) => securitySeverity >= 7);
const invalidAnalysis = malformedSarif.length > 0 || codeqlRuns === 0;
const summary = {
  schemaVersion: 'ace.codeql-gate.v1',
  sarifFiles: files.length,
  codeqlRuns,
  extractionErrors,
  malformedSarif,
  unclassifiedFindings,
  highOrCritical: high,
  lowerSeveritySignal: findings.filter(({ securitySeverity }) => securitySeverity < 7),
  verdict: extractionErrors.length > 0
    ? 'EXTRACTION_FAILED'
    : invalidAnalysis
      ? 'INVALID_ANALYSIS'
      : unclassifiedFindings.length > 0
        ? 'UNCLASSIFIED_FINDINGS'
        : high.length > 0
          ? 'HIGH_SECURITY_FINDINGS'
          : 'PASS',
};
process.stdout.write(JSON.stringify(summary, null, 2) + '\n');

if (extractionErrors.length > 0 || invalidAnalysis || unclassifiedFindings.length > 0) process.exitCode = 2;
else if (high.length > 0) process.exitCode = 1;
