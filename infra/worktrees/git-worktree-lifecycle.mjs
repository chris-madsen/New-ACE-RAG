#!/usr/bin/env node
// @ts-check
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync, lstatSync, realpathSync } from 'node:fs';
import { mkdir, readFile, readdir, rename, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, dirname, isAbsolute, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * @typedef {"BRANCH_DELETE_FAILED" | "BRANCH_EXISTS" | "BRANCH_HEAD_MISMATCH" | "BRANCH_IN_USE"
 * | "COMMAND_FAILED" | "CURRENT_WORKTREE" | "CURRENT_WORKTREE_NOT_CLEAN" | "CURRENT_WORKTREE_UNAVAILABLE"
 * | "INVALID_ARGUMENT" | "INVALID_BASE" | "INVALID_COMMAND" | "INVALID_TASK_ID" | "INVALID_WORKTREE_BACKEND"
 * | "NESTED_WORKTREE_ACTIVE" | "OPEN_PR_EXISTS" | "PATH_EXISTS" | "PATH_REQUIRED" | "PR_BASE_MISMATCH"
 * | "PR_HEAD_MISMATCH" | "PR_LOOKUP_INVALID" | "PR_LOOKUP_UNAVAILABLE" | "PR_NOT_MERGED"
 * | "RECORD_NOT_FOUND" | "REGISTRY_ORPHAN" | "RIFTRI_ALLOCATION_UNPROVEN" | "RIFTRI_INVALID_REPORT"
 * | "RIFTRI_OWNERSHIP_CHANGED" | "RIFTRI_OWNERSHIP_UNKNOWN" | "RIFTRI_REMOVAL_UNPROVEN" | "RIFTRI_VERSION"
 * | "TASK_ID_COLLISION" | "TASK_ID_REQUIRED" | "UNEXPECTED_ERROR" | "UNRESOLVED_PATH" | "WORKTREE_BRANCH_MISMATCH"
 * | "WORKTREE_HEAD_UNKNOWN" | "WORKTREE_NOT_CLEAN" | "WORKTREE_NOT_FOUND" | "WORKTREE_VERIFY_FAILED"} LifecycleErrorCode
 * @typedef {Readonly<Record<string, unknown>>} ErrorDetails
 * @typedef {import("node:child_process").SpawnSyncReturns<string>} SpawnResult
 * @typedef {{cwd?: string, env?: NodeJS.ProcessEnv, allowFailure?: boolean}} CommandOptions
 * @typedef {{cwd: string, root: string, commonGitDirectory: string, stateDirectory: string}} RepositoryContext
 * @typedef {"MERGE_HEAD" | "CHERRY_PICK_HEAD" | "REBASE_HEAD"} OperationHead
 * @typedef {Record<OperationHead, boolean>} OperationHeadState
 * @typedef {{path: string, headSha?: string, branch?: string, detached?: boolean, locked?: string | true, prunable?: string | true}} WorktreeRef
 * @typedef {{path: string, missing: boolean, branch: string | null, headSha: string | null, dirty: boolean,
 * conflict: boolean, operationHeads: OperationHeadState, activeOperation: boolean, clean: boolean,
 * locked?: string | true, prunable?: string | true}} Worktree
 * @typedef {{branch: string | null, headSha: string | null, dirty: boolean, conflict: boolean}} PorcelainState
 * @typedef {"active" | "pr-open" | "merged-clean" | "merged-dirty" | "orphaned" | "conflict"} WorktreeStatus
 * @typedef {{dirty: boolean, conflict: boolean, activeOperation: boolean}} DirtySummary
 * @typedef {{schemaVersion: 1, repositoryRoot: string, taskId: string, branch: string, worktreePath: string, baseRef: string,
 * owner: string | null, sessionId: string | null, createdAt: string, lastSeenAt: string, status: WorktreeStatus,
 * prNumber: number | null, headSha: string | null, dirtySummary: DirtySummary | null,
 * riftriStateDirectory?: string | undefined, cleanupAt?: string | undefined,
 * cleanupWarning?: string | null | undefined}} WorktreeRecord
 * @typedef {{file: string, code: "INVALID_RECORD", message: string}} RegistryIssue
 * @typedef {{number: number, title: string, headRefName: string, baseRefName: string,
 * state: "OPEN" | "CLOSED" | "MERGED", mergedAt: string | null, headRefOid: string | null}} PullRequest
 * @typedef {{available: true, source: "fixture" | "gh", items: PullRequest[]}} PullRequestsAvailable
 * @typedef {{available: false, source: "gh", error: string, items: []}} PullRequestsUnavailable
 * @typedef {PullRequestsAvailable | PullRequestsUnavailable} PullRequestLookup
 * @typedef {"audit" | "preflight" | "start" | "status" | "cleanup"} LifecycleCommand
 * @typedef {{command: LifecycleCommand, json: boolean, taskId: string | null, path: string | null,
 * owner: string | null, sessionId: string | null, base: string, help?: boolean}} LifecycleOptions
 * @typedef {{schemaVersion: number, repositoryRoot: string, generatedAt: string,
 * prLookup: {available: boolean, source: string, error: string | null}, registryIssues: RegistryIssue[],
 * worktrees: Array<{path: string, branch: string | null, headSha: string | null, dirty: boolean,
 * conflict: boolean, activeOperation: boolean, missing: boolean, status: "legacy-unclassified" | WorktreeStatus, observedStatus: WorktreeStatus,
 * taskId: string | null, owner: string | null, sessionId: string | null, lastSeenAt: string | null,
 * pr: {number: number, state: PullRequest["state"], title: string, baseRefName: string,
 * mergedAt: string | null, headRefOid: string | null} | null, prLookup: string, recommendation: string}>}} AuditResult
 * @typedef {{ok: true, action: "create", taskId: string, branch: string, base: string, current: Worktree,
 * pr: null, record: null}} PreflightCreateResult
 * @typedef {{ok: true, action: "reuse", taskId: string, branch: string, worktreePath: string,
 * record: WorktreeRecord | null, worktree: Worktree, pr: PullRequest | null, warnings: string[]}} PreflightReuseResult
 * @typedef {PreflightCreateResult | PreflightReuseResult} PreflightResult
 * @typedef {Omit<PreflightCreateResult, "record"> & {worktree: Worktree, record: WorktreeRecord}
 * | PreflightReuseResult & {record: WorktreeRecord}} StartResult
 * @typedef {{record: WorktreeRecord, worktree: Worktree, pr: PullRequest | null, prLookup: string}} StatusResult
 * @typedef {{record: WorktreeRecord, removedWorktree: string, deletedLocalBranch: true, remoteBranchTouched: false}} CleanupResult
 * @typedef {AuditResult | PreflightResult | StartResult | StatusResult | CleanupResult | {help: string}} LifecycleResult
 */

/**
 * @template T
 * @typedef {{kind: "valid", value: T} | {kind: "invalid", message: string}} DecodeResult
 */

/** @type {1} */
const SCHEMA_VERSION = 1;
const DEFAULT_BASE = 'origin/main';
const STATE_DIRECTORY = 'ace-worktree-state';
/** @type {readonly OperationHead[]} */
const OPERATION_HEADS = ['MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REBASE_HEAD'];

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>}
 */
const isRecord = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);

/** @param {unknown} value @returns {value is string | null} */
const isNullableString = (value) => value === null || typeof value === 'string';

/** @param {unknown} value @returns {value is WorktreeStatus} */
const isWorktreeStatus = (value) => value === 'active' || value === 'pr-open' || value === 'merged-clean'
  || value === 'merged-dirty' || value === 'orphaned' || value === 'conflict';

/** @param {unknown} value @returns {value is DirtySummary | null} */
const isDirtySummary = (value) => value === null || (isRecord(value)
  && typeof value.dirty === 'boolean'
  && typeof value.conflict === 'boolean'
  && typeof value.activeOperation === 'boolean');

/**
 * @param {unknown} value
 * @returns {DecodeResult<WorktreeRecord>}
 */
const decodeWorktreeRecord = (value) => {
  if (!isRecord(value)) return { kind: 'invalid', message: 'record must be a JSON object' };
  const validDates = typeof value.createdAt === 'string' && Number.isFinite(Date.parse(value.createdAt))
    && typeof value.lastSeenAt === 'string' && Number.isFinite(Date.parse(value.lastSeenAt));
  const validOptionalFields = (value.riftriStateDirectory === undefined || typeof value.riftriStateDirectory === 'string')
    && (value.cleanupAt === undefined || (typeof value.cleanupAt === 'string' && Number.isFinite(Date.parse(value.cleanupAt))))
    && (value.cleanupWarning === undefined || isNullableString(value.cleanupWarning));
  if (value.schemaVersion !== SCHEMA_VERSION
    || typeof value.repositoryRoot !== 'string'
    || typeof value.taskId !== 'string' || value.taskId.trim() === ''
    || typeof value.branch !== 'string' || value.branch.trim() === ''
    || typeof value.worktreePath !== 'string' || value.worktreePath.trim() === ''
    || typeof value.baseRef !== 'string' || value.baseRef.trim() === ''
    || !isNullableString(value.owner) || !isNullableString(value.sessionId)
    || !validDates || !isWorktreeStatus(value.status)
    || !(value.prNumber === null || (typeof value.prNumber === 'number' && Number.isSafeInteger(value.prNumber) && value.prNumber > 0))
    || !isNullableString(value.headSha) || !isDirtySummary(value.dirtySummary) || !validOptionalFields) {
    return { kind: 'invalid', message: 'record schema or required fields are invalid' };
  }
  try {
    const taskId = value.taskId;
    if (typeof taskId !== 'string') return { kind: 'invalid', message: 'taskId must be a string' };
    taskSlug(taskId);
  } catch (error) {
    return { kind: 'invalid', message: errorMessage(error) };
  }
  const createdAt = value.createdAt;
  const lastSeenAt = value.lastSeenAt;
  if (typeof createdAt !== 'string' || typeof lastSeenAt !== 'string') {
    return { kind: 'invalid', message: 'record timestamps must be strings' };
  }
  return {
    kind: 'valid',
    value: {
      schemaVersion: SCHEMA_VERSION,
      repositoryRoot: value.repositoryRoot,
      taskId: value.taskId,
      branch: value.branch,
      worktreePath: value.worktreePath,
      baseRef: value.baseRef,
      owner: value.owner,
      sessionId: value.sessionId,
      createdAt,
      lastSeenAt,
      status: value.status,
      prNumber: value.prNumber,
      headSha: value.headSha,
      dirtySummary: value.dirtySummary,
      ...(typeof value.riftriStateDirectory === 'string' ? { riftriStateDirectory: value.riftriStateDirectory } : {}),
      ...(typeof value.cleanupAt === 'string' ? { cleanupAt: value.cleanupAt } : {}),
      ...(isNullableString(value.cleanupWarning) ? { cleanupWarning: value.cleanupWarning } : {}),
    },
  };
};

/**
 * @param {unknown} error
 * @returns {error is NodeJS.ErrnoException}
 */
const isNodeError = (error) => error instanceof Error && 'code' in error && typeof error.code === 'string';

/**
 * @param {unknown} error
 * @returns {string}
 */
const errorMessage = (error) => error instanceof Error ? error.message : String(error);

class LifecycleError extends Error {
  /**
   * @param {LifecycleErrorCode} code
   * @param {string} message
   * @param {ErrorDetails} [details]
   */
  constructor(code, message, details = {}) {
    super(message);
    this.name = 'LifecycleError';
    this.code = code;
    this.details = details;
  }
}

/**
 * @param {string} command
 * @param {string[]} args
 * @param {CommandOptions} [options]
 * @returns {SpawnResult}
 */
const commandResult = (command, args, options = {}) => {
  const result = spawnSync(command, args, {
    cwd: options.cwd,
    encoding: 'utf8',
    env: options.env ?? process.env,
    maxBuffer: 16 * 1024 * 1024,
  });
  if (result.error && !options.allowFailure) throw new LifecycleError('COMMAND_FAILED', `${command} could not start: ${result.error.message}`, { command, args });
  if (result.status !== 0 && !options.allowFailure) {
    throw new LifecycleError('COMMAND_FAILED', `${command} ${args.join(' ')} failed: ${(result.stderr ?? '').trim() || `exit ${result.status}`}`, {
      command,
      args,
      exitCode: result.status,
    });
  }
  return result;
};

/**
 * @param {string[]} args
 * @param {string} cwd
 * @param {CommandOptions} [options]
 * @returns {SpawnResult}
 */
const git = (args, cwd, options = {}) => commandResult('git', args, { ...options, cwd });

/**
 * @param {string[]} args
 * @param {string} cwd
 * @returns {string}
 */
const requireGit = (args, cwd) => git(args, cwd).stdout.trim();

// Resolve the nearest existing ancestor using Node's platform-native API.
// Do not silently downgrade an inaccessible or dangling symlink to a lexical path.
/**
 * @param {string} value
 * @returns {string}
 */
const canonicalPath = (value) => {
  let current = isAbsolute(value) ? value : process.cwd() + sep + value;
  const suffix = [];
  for (;;) {
    try {
      return join(realpathSync.native(current), ...suffix);
    } catch (error) {
      if (!isNodeError(error) || error.code !== 'ENOENT') throw error;
      try {
        lstatSync(current);
        throw new LifecycleError('UNRESOLVED_PATH', `cannot resolve existing path ${current}`);
      } catch (statError) {
        if (!isNodeError(statError) || statError.code !== 'ENOENT') throw statError;
      }
      const parent = dirname(current);
      if (parent === current) throw error;
      suffix.unshift(basename(current));
      current = parent;
    }
  }
};

// Native Riftri is the storage owner, not a second ACE worktree manager.
// Discover ownership with its pinned read-only API before destructive Git work.
/**
 * @param {string[]} args
 * @param {string} cwd
 * @returns {Record<string, unknown>}
 */
const riftriJson = (args, cwd) => {
  const version = commandResult('riftri', ['--version'], { cwd }).stdout.trim();
  if (version !== 'riftri 0.7.1') throw new LifecycleError('RIFTRI_VERSION', 'expected pinned Riftri 0.7.1');
  const output = commandResult('riftri', args, { cwd }).stdout;
  try {
    /** @type {unknown} */
    const value = JSON.parse(output);
    if (!isRecord(value) || value.schema_version !== 1) throw new Error('schema');
    return value;
  } catch {
    throw new LifecycleError('RIFTRI_INVALID_REPORT', 'Riftri did not return its documented schema v1');
  }
};

/**
 * @param {RepositoryContext} context
 * @param {string} path
 * @param {boolean} [required]
 * @returns {string | null}
 */
const riftriOwner = (context, path, required = false) => {
  const registration = git(['config', '--local', '--get-all', 'riftri.stateDirectory'], context.root, { allowFailure: true });
  if (registration.status !== 0 && registration.status !== 1) throw new LifecycleError('RIFTRI_OWNERSHIP_UNKNOWN', 'could not inspect Git storage registration');
  let defaultState = false;
  try {
    lstatSync(join(context.commonGitDirectory, 'riftri'));
    defaultState = true;
  } catch (error) {
    if (!isNodeError(error) || error.code !== 'ENOENT') throw error;
  }
  if (!required && !defaultState && registration.status !== 0) return null;
  const report = riftriJson(['worktree', 'owner', path, '--json'], context.root);
  if (report.state_directory === null) return null;
  if (typeof report.state_directory !== 'string' || !isAbsolute(report.state_directory)) {
    throw new LifecycleError('RIFTRI_OWNERSHIP_UNKNOWN', 'invalid Riftri state owner');
  }
  return canonicalPath(report.state_directory);
};

/** @returns {string} */
const now = () => new Date().toISOString();

/**
 * @param {string} taskId
 * @returns {{canonical: string, normalized: string}}
 */
const taskIdentity = (taskId) => {
  const canonical = taskId.trim().toLowerCase();
  const normalized = canonical
    .replace(/[^a-z0-9._/-]+/gu, '-')
    .replace(/\/+/gu, '/')
    .replace(/(^[./-]+|[./-]+$)/gu, '');
  if (!normalized) throw new LifecycleError('INVALID_TASK_ID', 'taskId must contain at least one alphanumeric character');
  if (normalized.includes('..')) throw new LifecycleError('INVALID_TASK_ID', 'taskId must not contain parent traversal');
  return { canonical, normalized };
};

/** @param {string} taskId @returns {string} */
const taskSlug = (taskId) => {
  const { canonical, normalized } = taskIdentity(taskId);
  const readable = normalized.replaceAll('/', '-');
  if (canonical === readable) return readable;
  const suffix = createHash('sha256').update(canonical).digest('hex').slice(0, 10);
  return `${readable}-${suffix}`;
};

/** @param {string} taskId @returns {string} */
const branchForTask = (taskId) => `codex/${taskSlug(taskId)}`;

/**
 * @param {string} value
 * @returns {LifecycleCommand}
 */
const parseCommand = (value) => {
  if (value === 'audit' || value === 'preflight' || value === 'start' || value === 'status' || value === 'cleanup') {
    return value;
  }
  throw new LifecycleError('INVALID_COMMAND', 'unsupported command: ' + value);
};

/**
 * @param {string[]} argv
 * @returns {LifecycleOptions}
 */
const parseArgs = (argv) => {
  if (argv[0] === '--help' || argv[0] === '-h') return { command: 'audit', json: false, taskId: null, path: null, owner: null, sessionId: null, base: DEFAULT_BASE, help: true };
  const [rawCommand = 'audit', ...rest] = argv;
  const command = parseCommand(rawCommand);
  /** @type {LifecycleOptions} */
  const options = { command, json: false, taskId: null, path: null, owner: null, sessionId: null, base: DEFAULT_BASE };
  /**
   * @param {string} flag
   * @param {number} index
   * @returns {string}
   */
  const valueAfter = (flag, index) => {
    const value = rest[index + 1];
    if (value === undefined || value.startsWith('--')) {
      throw new LifecycleError('INVALID_ARGUMENT', 'option requires a value: ' + flag);
    }
    return value;
  };
  for (let index = 0; index < rest.length; index += 1) {
    const arg = rest[index];
    if (arg === undefined) throw new LifecycleError('INVALID_ARGUMENT', 'argument list changed while parsing');
    if (arg === '--json') options.json = true;
    else if (arg === '--task-id') options.taskId = valueAfter(arg, index++);
    else if (arg.startsWith('--task-id=')) options.taskId = arg.slice('--task-id='.length);
    else if (arg === '--path') options.path = valueAfter(arg, index++);
    else if (arg.startsWith('--path=')) options.path = arg.slice('--path='.length);
    else if (arg === '--owner') options.owner = valueAfter(arg, index++);
    else if (arg.startsWith('--owner=')) options.owner = arg.slice('--owner='.length);
    else if (arg === '--session-id') options.sessionId = valueAfter(arg, index++);
    else if (arg.startsWith('--session-id=')) options.sessionId = arg.slice('--session-id='.length);
    else if (arg === '--base') options.base = valueAfter(arg, index++);
    else if (arg.startsWith('--base=')) options.base = arg.slice('--base='.length);
    else if (arg === '--help' || arg === '-h') options.help = true;
    else throw new LifecycleError('INVALID_ARGUMENT', 'unsupported argument: ' + arg);
  }
  return options;
};

const help = () => `Usage:
  node infra/worktrees/git-worktree-lifecycle.mjs audit [--json]
  node infra/worktrees/git-worktree-lifecycle.mjs preflight --task-id <id> [--base origin/main] [--json]
  node infra/worktrees/git-worktree-lifecycle.mjs start --task-id <id> --path <directory> [--owner <name>] [--json]
  node infra/worktrees/git-worktree-lifecycle.mjs status --task-id <id> [--owner <name>] [--json]
  node infra/worktrees/git-worktree-lifecycle.mjs cleanup --task-id <id> [--json]

The lifecycle state is stored under the repository's common Git directory at
${STATE_DIRECTORY}/. Pull-request data comes from gh or ACE_WORKTREE_LIFECYCLE_PR_JSON.
`;

/**
 * @param {string} [cwd]
 * @returns {RepositoryContext}
 */
const repositoryContext = (cwd = process.cwd()) => {
  const root = canonicalPath(requireGit(['rev-parse', '--show-toplevel'], cwd));
  const commonGitDirectoryRaw = requireGit(['rev-parse', '--git-common-dir'], cwd);
  const commonGitDirectory = canonicalPath(isAbsolute(commonGitDirectoryRaw) ? commonGitDirectoryRaw : resolve(cwd, commonGitDirectoryRaw));
  return {
    cwd: canonicalPath(cwd),
    root,
    commonGitDirectory,
    stateDirectory: join(commonGitDirectory, STATE_DIRECTORY),
  };
};

/**
 * @param {string} worktreePath
 * @returns {OperationHeadState}
 */
const operationHeads = (worktreePath) => {
  /** @type {OperationHeadState} */
  const heads = { MERGE_HEAD: false, CHERRY_PICK_HEAD: false, REBASE_HEAD: false };
  for (const name of OPERATION_HEADS) {
    const path = requireGit(['rev-parse', '--git-path', name], worktreePath);
    const resolved = canonicalPath(isAbsolute(path) ? path : resolve(worktreePath, path));
    heads[name] = existsSync(resolved);
  }
  return heads;
};

/**
 * @param {string[]} lines
 * @returns {PorcelainState}
 */
const parsePorcelainBranch = (lines) => {
  const branchLine = lines.find((line) => line.startsWith('# branch.head '));
  const oidLine = lines.find((line) => line.startsWith('# branch.oid '));
  const branch = branchLine?.slice('# branch.head '.length).trim() ?? null;
  return {
    branch: branch === '(detached)' ? null : branch,
    headSha: oidLine?.slice('# branch.oid '.length).trim() ?? null,
    dirty: lines.some((line) => line.length > 0 && !line.startsWith('#')),
    conflict: lines.some((line) => line.startsWith('u ')),
  };
};

/**
 * @param {WorktreeRef} worktree
 * @returns {Worktree}
 */
const inspectWorktree = (worktree) => {
  const path = canonicalPath(worktree.path);
  if (!existsSync(path)) return {
    ...worktree,
    path,
    missing: true,
    branch: worktree.branch ?? null,
    headSha: worktree.headSha ?? null,
    dirty: false,
    conflict: false,
    operationHeads: { MERGE_HEAD: false, CHERRY_PICK_HEAD: false, REBASE_HEAD: false },
    activeOperation: false,
    clean: false,
  };
  const status = git(['status', '--porcelain=v2', '--branch'], path).stdout.trim().split(/\r?\n/u).filter(Boolean);
  const porcelain = parsePorcelainBranch(status);
  const heads = operationHeads(path);
  const conflict = porcelain.conflict;
  const dirty = porcelain.dirty;
  const activeOperation = Object.values(heads).some(Boolean);
  return {
    path,
    missing: false,
    branch: porcelain.branch ?? worktree.branch ?? null,
    headSha: porcelain.headSha ?? worktree.headSha ?? null,
    dirty,
    conflict,
    operationHeads: heads,
    activeOperation,
    clean: !dirty && !conflict && !activeOperation,
  };
};

/**
 * @param {RepositoryContext} context
 * @returns {Worktree[]}
 */
const listWorktrees = (context) => {
  const output = requireGit(['worktree', 'list', '--porcelain'], context.root);
  /** @type {WorktreeRef[]} */
  const entries = [];
  /** @type {WorktreeRef | null} */
  let current = null;
  const flush = () => {
    if (current !== null) entries.push(current);
    current = null;
  };
  for (const line of output.split(/\r?\n/u)) {
    if (!line.trim()) {
      flush();
      continue;
    }
    const separator = line.indexOf(' ');
    const key = separator === -1 ? line : line.slice(0, separator);
    const value = separator === -1 ? '' : line.slice(separator + 1);
    if (key === 'worktree') {
      flush();
      current = { path: value };
    } else if (current) {
      if (key === 'HEAD') current.headSha = value;
      else if (key === 'branch') current.branch = value.replace(/^refs\/heads\//u, '');
      else if (key === 'detached') current.detached = true;
      else if (key === 'locked') current.locked = value || true;
      else if (key === 'prunable') current.prunable = value || true;
    }
  }
  flush();
  return entries.map((entry) => ({ ...entry, ...inspectWorktree(entry) }));
};

/** @param {RepositoryContext} context @returns {Promise<{records: WorktreeRecord[], issues: RegistryIssue[]}>} */
const readRecords = async (context) => {
  if (!existsSync(context.stateDirectory)) return { records: [], issues: [] };
  const names = (await readdir(context.stateDirectory)).filter((name) => name.endsWith('.json')).sort();
  /** @type {WorktreeRecord[]} */
  const records = [];
  /** @type {RegistryIssue[]} */
  const issues = [];
  for (const name of names) {
    try {
      /** @type {unknown} */
      const value = JSON.parse(await readFile(join(context.stateDirectory, name), 'utf8'));
      const decoded = decodeWorktreeRecord(value);
      if (decoded.kind === 'valid') records.push(decoded.value);
      else issues.push({ file: name, code: 'INVALID_RECORD', message: decoded.message });
    } catch (error) {
      issues.push({ file: name, code: 'INVALID_RECORD', message: errorMessage(error) });
    }
  }
  return { records, issues };
};

/** @param {RepositoryContext} context @param {WorktreeRecord} record @returns {Promise<void>} */
const writeRecord = async (context, record) => {
  await mkdir(context.stateDirectory, { recursive: true });
  const name = `${taskSlug(record.taskId)}.json`;
  const target = join(context.stateDirectory, name);
  const temporary = `${target}.${process.pid}.${Date.now()}.tmp`;
  await writeFile(temporary, `${JSON.stringify(record, null, 2)}\n`, { encoding: 'utf8', mode: 0o600 });
  await rename(temporary, target);
};

/** @param {unknown} value @returns {DecodeResult<PullRequest>} */
const decodePullRequest = (value) => {
  if (!isRecord(value)
    || typeof value.number !== 'number' || !Number.isSafeInteger(value.number) || value.number < 1
    || typeof value.title !== 'string'
    || typeof value.headRefName !== 'string' || value.headRefName.length === 0
    || typeof value.baseRefName !== 'string' || value.baseRefName.length === 0
    || (value.state !== 'OPEN' && value.state !== 'CLOSED' && value.state !== 'MERGED')
    || !isNullableString(value.mergedAt)
    || !isNullableString(value.headRefOid)) {
    return { kind: 'invalid', message: 'pull request entry does not match the GitHub CLI schema' };
  }
  return {
    kind: 'valid',
    value: {
      number: value.number,
      title: value.title,
      headRefName: value.headRefName,
      baseRefName: value.baseRefName,
      state: value.state,
      mergedAt: value.mergedAt,
      headRefOid: value.headRefOid,
    },
  };
};

/** @param {unknown} value @returns {PullRequest[]} */
const decodePullRequests = (value) => {
  if (!Array.isArray(value)) throw new Error('expected a pull request array');
  /** @type {PullRequest[]} */
  const items = [];
  for (const candidate of value) {
    const decoded = decodePullRequest(candidate);
    if (decoded.kind === 'invalid') throw new Error(decoded.message);
    items.push(decoded.value);
  }
  return items;
};

/** @param {RepositoryContext} context @returns {PullRequestLookup} */
const pullRequests = (context) => {
  const fixture = process.env.ACE_WORKTREE_LIFECYCLE_PR_JSON;
  if (fixture) {
    try {
      /** @type {unknown} */
      const parsed = JSON.parse(fixture);
      const values = Array.isArray(parsed) ? parsed : isRecord(parsed) ? parsed.items : undefined;
      return { available: true, source: 'fixture', items: decodePullRequests(values) };
    } catch (error) {
      throw new LifecycleError('PR_LOOKUP_INVALID', `ACE_WORKTREE_LIFECYCLE_PR_JSON is invalid: ${errorMessage(error)}`);
    }
  }
  const result = commandResult('gh', [
    'pr', 'list', '--state', 'all', '--limit', '1000',
    '--json', 'number,title,headRefName,baseRefName,state,mergedAt,headRefOid',
  ], { allowFailure: true, cwd: context.root });
  if (result.status !== 0) {
    return { available: false, source: 'gh', error: (result.stderr ?? '').trim() || `exit ${result.status}`, items: [] };
  }
  try {
    /** @type {unknown} */
    const values = JSON.parse(result.stdout);
    return { available: true, source: 'gh', items: decodePullRequests(values) };
  } catch (error) {
    return { available: false, source: 'gh', error: errorMessage(error), items: [] };
  }
};

/** @param {PullRequestLookup} prs @param {string | null} branch @returns {PullRequest[]} */
const pullRequestsForBranch = (prs, branch) => prs.items.filter((item) => item.headRefName === branch);

/** @param {PullRequestLookup} prs @param {string | null} branch @returns {PullRequest | null} */
const pullRequestForBranch = (prs, branch) => {
  const matches = pullRequestsForBranch(prs, branch);
  return matches.find((item) => item.state === 'OPEN')
    ?? matches.find((item) => item.state === 'MERGED' || item.mergedAt)
    ?? matches[0]
    ?? null;
};

/** @param {PullRequestLookup} prs @returns {string} */
const pullRequestLookupLabel = (prs) => {
  if ('error' in prs) return `unavailable: ${prs.error}`;
  return 'available';
};

/** @param {WorktreeRecord[]} records @param {Worktree} worktree @returns {WorktreeRecord | null} */
const recordForWorktree = (records, worktree) => records.find((record) => canonicalPath(record.worktreePath) === canonicalPath(worktree.path))
  ?? records.find((record) => record.branch === worktree.branch)
  ?? null;

/** @param {{worktree: Worktree, record: WorktreeRecord | null, pr: PullRequest | null}} input @returns {WorktreeStatus} */
const observedStatus = ({ worktree, record, pr }) => {
  if (worktree.missing) return 'orphaned';
  if (worktree.conflict || worktree.activeOperation) return 'conflict';
  if (pr?.state === 'MERGED' || pr?.mergedAt) return worktree.clean ? 'merged-clean' : 'merged-dirty';
  if (pr?.state === 'OPEN') return 'pr-open';
  if (worktree.dirty) return 'active';
  if (!pr && record?.status === 'pr-open') return 'pr-open';
  return 'active';
};

/** @param {{status: "legacy-unclassified" | WorktreeStatus, registered: boolean, pr: PullRequest | null}} input @returns {string} */
const recommendationFor = ({ status, registered, pr }) => {
  if (!registered) return 'owner-review; do-not-delete legacy worktree';
  if (status === 'merged-clean') return 'cleanup candidate';
  if (status === 'merged-dirty') return 'preserve dirty worktree and review local changes';
  if (status === 'conflict') return 'preserve conflict state; perform file-level recovery';
  if (status === 'pr-open' || pr?.state === 'OPEN') return 'retain for PR iteration';
  if (status === 'orphaned') return 'repair registry/path before any cleanup';
  return 'continue task or open focused PR';
};

/** @param {RepositoryContext} context @returns {Promise<AuditResult>} */
const audit = async (context) => {
  const [{ records, issues }, worktrees, prs] = await Promise.all([
    readRecords(context),
    Promise.resolve(listWorktrees(context)),
    Promise.resolve(pullRequests(context)),
  ]);
  const items = worktrees.map((worktree) => {
    const record = recordForWorktree(records, worktree);
    const pr = pullRequestForBranch(prs, worktree.branch);
    const registered = record !== null;
    const observed = observedStatus({ worktree, record, pr });
    /** @type {"legacy-unclassified" | WorktreeStatus} */
    const status = registered ? observed : 'legacy-unclassified';
    return {
      path: worktree.path,
      branch: worktree.branch,
      headSha: worktree.headSha,
      dirty: worktree.dirty ?? false,
      conflict: worktree.conflict ?? false,
      activeOperation: worktree.activeOperation ?? false,
      missing: worktree.missing ?? false,
      status,
      observedStatus: observed,
      taskId: record?.taskId ?? null,
      owner: record?.owner ?? null,
      sessionId: record?.sessionId ?? null,
      lastSeenAt: record?.lastSeenAt ?? null,
      pr: pr ? {
        number: pr.number,
        state: pr.state,
        title: pr.title,
        baseRefName: pr.baseRefName,
        mergedAt: pr.mergedAt,
        headRefOid: pr.headRefOid,
      } : null,
      prLookup: pullRequestLookupLabel(prs),
      recommendation: recommendationFor({ status, registered, pr }),
    };
  });
  return {
    schemaVersion: SCHEMA_VERSION,
    repositoryRoot: context.root,
    generatedAt: now(),
    prLookup: { available: prs.available, source: prs.source, error: 'error' in prs ? prs.error : null },
    registryIssues: issues,
    worktrees: items,
  };
};

/** @param {LifecycleOptions} options @returns {string} */
const requireTaskId = (options) => {
  if (!options.taskId?.trim()) throw new LifecycleError('TASK_ID_REQUIRED', '--task-id is required for this command');
  return options.taskId.trim();
};

/** @param {Worktree[]} worktrees @param {RepositoryContext} context @returns {Worktree | null} */
const currentWorktreeFor = (worktrees, context) => worktrees.find((worktree) => canonicalPath(worktree.path) === context.root) ?? null;

/** @param {RepositoryContext} context @param {LifecycleOptions} options @returns {Promise<PreflightResult>} */
const preflight = async (context, options) => {
  const taskId = requireTaskId(options);
  const branch = branchForTask(taskId);
  const worktrees = listWorktrees(context);
  const current = currentWorktreeFor(worktrees, context);
  const { records } = await readRecords(context);
  const prs = pullRequests(context);
  const existing = worktrees.find((item) => item.branch === branch) ?? null;
  const record = records.find((item) => item.taskId === taskId || item.branch === branch) ?? null;
  const pr = pullRequestForBranch(prs, branch);

  if (existing) {
    if (record !== null && taskSlug(record.taskId) !== taskSlug(taskId)) {
      throw new LifecycleError(
        'TASK_ID_COLLISION',
        `branch ${branch} is registered to a different task; refusing cross-task worktree reuse`,
        { requestedTaskId: taskId, registeredTaskId: record.taskId, branch },
      );
    }
    return {
      ok: true,
      action: 'reuse',
      taskId,
      branch,
      worktreePath: existing.path,
      record,
      worktree: existing,
      pr,
      warnings: existing.clean ? [] : ['existing worktree is not clean; continue there instead of creating another'],
    };
  }
  if (record && !existing) {
    throw new LifecycleError('REGISTRY_ORPHAN', `task ${taskId} has a registry record but no matching worktree`, { record });
  }
  if (pr && pr.state === 'OPEN') {
    throw new LifecycleError('OPEN_PR_EXISTS', `branch ${branch} already has open PR #${pr.number}; reuse its worktree`, { pr });
  }
  const branchExists = git(['show-ref', '--verify', '--quiet', `refs/heads/${branch}`], context.root, { allowFailure: true }).status === 0;
  if (branchExists) throw new LifecycleError('BRANCH_EXISTS', `branch ${branch} already exists without a registered worktree`, { branch });
  if (!prs.available) throw new LifecycleError('PR_LOOKUP_UNAVAILABLE', `cannot create a new worktree until PR lookup succeeds: ${prs.error}`, { source: prs.source });
  if (options.base !== DEFAULT_BASE) throw new LifecycleError('INVALID_BASE', `new worktrees must be based on ${DEFAULT_BASE}`);
  if (!current) throw new LifecycleError('CURRENT_WORKTREE_UNAVAILABLE', 'current Git worktree is not in git worktree list');
  if (!current.clean) {
    throw new LifecycleError('CURRENT_WORKTREE_NOT_CLEAN', 'current checkout is dirty, conflicted, or in an operation; do not create a sibling worktree from it', {
      dirty: current.dirty,
      conflict: current.conflict,
      activeOperation: current.activeOperation,
    });
  }
  return { ok: true, action: 'create', taskId, branch, base: options.base, current, pr: null, record: null };
};

/**
 * @param {{context: RepositoryContext, taskId: string, branch: string, worktreePath: string, baseRef: string,
 * owner: string | null, sessionId: string | null, status?: WorktreeStatus, prNumber?: number | null,
 * headSha?: string | null, dirtySummary?: DirtySummary | null}} input
 * @returns {WorktreeRecord}
 */
const recordFrom = ({ context, taskId, branch, worktreePath, baseRef, owner, sessionId, status = 'active', prNumber = null, headSha = null, dirtySummary = null }) => ({
  schemaVersion: SCHEMA_VERSION,
  repositoryRoot: context.root,
  taskId,
  branch,
  worktreePath: canonicalPath(worktreePath),
  baseRef,
  owner: owner ?? process.env.USER ?? null,
  sessionId: sessionId ?? process.env.ACE_SESSION_ID ?? null,
  createdAt: now(),
  lastSeenAt: now(),
  status,
  prNumber,
  headSha,
  dirtySummary,
});

/** @param {WorktreeRecord} record @param {Worktree} worktree @param {PullRequest | null} pr @returns {WorktreeRecord} */
const updateRecordFromInspection = (record, worktree, pr) => ({
  ...record,
  lastSeenAt: now(),
  status: observedStatus({ worktree, record, pr }),
  prNumber: pr?.number ?? record.prNumber ?? null,
  headSha: worktree.headSha ?? record.headSha ?? null,
  dirtySummary: worktree.clean ? null : {
    dirty: worktree.dirty,
    conflict: worktree.conflict,
    activeOperation: worktree.activeOperation,
  },
});

/** @param {RepositoryContext} context @param {LifecycleOptions} options @returns {Promise<StartResult>} */
const start = async (context, options) => {
  const result = await preflight(context, options);
  if (result.action === 'reuse') {
    /** @type {WorktreeRecord} */
    const record = result.record ?? recordFrom({
      context,
      taskId: result.taskId,
      branch: result.branch,
      worktreePath: result.worktreePath,
      baseRef: DEFAULT_BASE,
      owner: options.owner,
      sessionId: options.sessionId,
      status: result.pr?.state === 'OPEN' ? 'pr-open' : 'active',
      prNumber: result.pr?.number ?? null,
      headSha: result.worktree.headSha,
    });
    await writeRecord(context, updateRecordFromInspection(record, result.worktree, result.pr));
    return { ...result, record: updateRecordFromInspection(record, result.worktree, result.pr) };
  }
  if (!options.path) throw new LifecycleError('PATH_REQUIRED', '--path is required when creating a new worktree');
  const expandedPath = options.path === '~' ? homedir() : options.path.startsWith('~/') || options.path.startsWith('~\\') ? join(homedir(), options.path.slice(2)) : options.path;
  const worktreePath = canonicalPath(expandedPath);
  if (existsSync(worktreePath)) throw new LifecycleError('PATH_EXISTS', `target worktree path already exists: ${worktreePath}`);
  const backend = process.env.ACE_TASK_WORKTREE_BACKEND ?? 'git';
  if (!['git', 'riftri'].includes(backend)) throw new LifecycleError('INVALID_WORKTREE_BACKEND', 'expected git or riftri');
  const baseCommit = requireGit(['rev-parse', '--verify', result.base + '^{commit}'], context.root);
  if (backend === 'riftri') {
    const allocation = riftriJson(['worktree', 'add', worktreePath, '-b', result.branch, baseCommit, '--json'], context.root);
    if (allocation.destination !== worktreePath || allocation.commit !== baseCommit
        || (allocation.backend !== 'reflink' && allocation.backend !== 'apfs-clone' && allocation.backend !== 'overlay-fs')) {
      throw new LifecycleError('RIFTRI_ALLOCATION_UNPROVEN', 'preserve the allocation for operator recovery');
    }
  } else {
    await mkdir(dirname(worktreePath), { recursive: true });
    git(['worktree', 'add', '-b', result.branch, worktreePath, baseCommit], context.root);
  }
  const worktree = listWorktrees(context).find((item) => canonicalPath(item.path) === worktreePath);
  if (!worktree || worktree.branch !== result.branch || worktree.headSha !== baseCommit) throw new LifecycleError('WORKTREE_VERIFY_FAILED', `git worktree add succeeded but ${worktreePath} is not registered`);
  const record = recordFrom({
    context,
    taskId: result.taskId,
    branch: result.branch,
    worktreePath,
    baseRef: result.base,
    owner: options.owner,
    sessionId: options.sessionId,
    headSha: worktree.headSha,
  });
  const owner = riftriOwner(context, worktreePath, backend === 'riftri');
  if (backend === 'riftri' && !owner) throw new LifecycleError('RIFTRI_ALLOCATION_UNPROVEN', 'no Riftri storage owner was found');
  if (owner) record.riftriStateDirectory = owner;
  await writeRecord(context, record);
  return { ...result, worktree, record };
};

/** @param {RepositoryContext} context @param {LifecycleOptions} options @returns {Promise<StatusResult>} */
const status = async (context, options) => {
  const taskId = requireTaskId(options);
  const { records } = await readRecords(context);
  const record = records.find((item) => taskSlug(item.taskId) === taskSlug(taskId));
  if (!record) throw new LifecycleError('RECORD_NOT_FOUND', `no lifecycle record exists for task ${taskId}; run audit before registering legacy worktrees`);
  const worktree = listWorktrees(context).find((item) => canonicalPath(item.path) === canonicalPath(record.worktreePath));
  if (!worktree) throw new LifecycleError('WORKTREE_NOT_FOUND', `registered worktree does not exist: ${record.worktreePath}`);
  const prs = pullRequests(context);
  const pr = pullRequestForBranch(prs, record.branch);
  const updated = updateRecordFromInspection({ ...record, owner: options.owner ?? record.owner, sessionId: options.sessionId ?? record.sessionId }, worktree, pr);
  await writeRecord(context, updated);
  return { record: updated, worktree, pr, prLookup: pullRequestLookupLabel(prs) };
};

/** @param {RepositoryContext} context @param {LifecycleOptions} options @returns {Promise<CleanupResult>} */
const cleanup = async (context, options) => {
  const taskId = requireTaskId(options);
  const { records } = await readRecords(context);
  const record = records.find((item) => taskSlug(item.taskId) === taskSlug(taskId));
  if (!record) throw new LifecycleError('RECORD_NOT_FOUND', `no lifecycle record exists for task ${taskId}`);
  const prs = pullRequests(context);
  if (!prs.available) throw new LifecycleError('PR_LOOKUP_UNAVAILABLE', `cleanup requires PR lookup: ${prs.error}`);

  const worktrees = listWorktrees(context);
  const worktree = worktrees.find((item) => canonicalPath(item.path) === canonicalPath(record.worktreePath));
  const branchPrs = pullRequestsForBranch(prs, record.branch);
  if (!worktree) {
    const knownPr = pullRequestForBranch(prs, record.branch);
    /** @type {WorktreeRecord} */
    const updated = { ...record, status: 'orphaned', lastSeenAt: now(), prNumber: knownPr?.number ?? record.prNumber ?? null };
    await writeRecord(context, updated);
    throw new LifecycleError('WORKTREE_NOT_FOUND', `registered worktree does not exist: ${record.worktreePath}`);
  }

  const openPr = branchPrs.find((item) => item.state === 'OPEN');
  if (openPr) {
    throw new LifecycleError('PR_NOT_MERGED', `cleanup refuses branch ${record.branch} while PR #${openPr.number} is open`, { pr: openPr });
  }
  if (typeof worktree.headSha !== 'string' || worktree.headSha.length === 0) {
    throw new LifecycleError('WORKTREE_HEAD_UNKNOWN', `cannot prove HEAD identity for ${worktree.path}`);
  }
  const pr = branchPrs.find((item) =>
    (item.state === 'MERGED' || item.mergedAt)
    && typeof item.headRefOid === 'string'
    && item.headRefOid === worktree.headSha);
  if (!pr) {
    const merged = branchPrs.filter((item) => item.state === 'MERGED' || item.mergedAt);
    if (merged.length > 0) {
      throw new LifecycleError(
        'PR_HEAD_MISMATCH',
        `clean worktree HEAD ${worktree.headSha} is not the exact head of a merged PR for ${record.branch}`,
        { worktreeHead: worktree.headSha, mergedPrHeads: merged.map((item) => ({ number: item.number, headRefOid: item.headRefOid })) },
      );
    }
    throw new LifecycleError('PR_NOT_MERGED', `cleanup requires a merged PR for ${record.branch}`, { prs: branchPrs });
  }
  if (pr.baseRefName !== 'main') {
    throw new LifecycleError('PR_BASE_MISMATCH', `cleanup requires the merged PR to target main, got ${pr.baseRefName || 'unknown'}`, { pr });
  }
  if (!worktree.clean) {
    const updated = updateRecordFromInspection({ ...record, prNumber: pr.number }, worktree, pr);
    await writeRecord(context, updated);
    throw new LifecycleError('WORKTREE_NOT_CLEAN', `refusing to delete merged worktree with local changes: ${worktree.path}`, { status: updated.status });
  }
  if (canonicalPath(worktree.path) === context.root) throw new LifecycleError('CURRENT_WORKTREE', 'refusing to remove the current worktree');
  const nested = worktrees.find((item) => item.path !== worktree.path && item.path.startsWith(worktree.path + sep));
  if (nested) throw new LifecycleError('NESTED_WORKTREE_ACTIVE', 'refusing cleanup of a parent with a registered child', { child: nested.path });
  if (worktree.branch !== record.branch) {
    throw new LifecycleError(
      'WORKTREE_BRANCH_MISMATCH',
      `registered worktree is on ${worktree.branch ?? 'detached HEAD'}, not ${record.branch}`,
      { expectedBranch: record.branch, actualBranch: worktree.branch },
    );
  }
  if (worktrees.filter((item) => item.branch === record.branch).length !== 1) {
    throw new LifecycleError('BRANCH_IN_USE', `branch ${record.branch} is referenced by more than one worktree`);
  }

  const expectedHead = worktree.headSha;
  const branchRef = `refs/heads/${record.branch}`;
  const branchHead = requireGit(['rev-parse', branchRef], context.root);
  if (branchHead !== expectedHead) {
    throw new LifecycleError(
      'BRANCH_HEAD_MISMATCH',
      `branch ${record.branch} moved after worktree inspection; refusing cleanup`,
      { expectedHead, branchHead },
    );
  }

  const owner = riftriOwner(context, worktree.path, record.riftriStateDirectory !== undefined);
  if (record.riftriStateDirectory !== undefined && owner !== record.riftriStateDirectory) {
    throw new LifecycleError('RIFTRI_OWNERSHIP_CHANGED', 'refusing cleanup when recorded storage ownership is not proven');
  }
  if (owner) {
    const removal = riftriJson(['worktree', 'remove', worktree.path, '--state-dir', owner, '--json'], context.root);
    if (removal.destination !== worktree.path || removal.forced !== false
        || existsSync(worktree.path) || listWorktrees(context).some((item) => item.path === worktree.path)) {
      throw new LifecycleError('RIFTRI_REMOVAL_UNPROVEN', 'preserving branch until journaled removal is confirmed');
    }
  } else {
    // Only Git's submodule refusal requires force. Ordinary worktrees keep
    // Git's own final clean/locked check. Never let a submodule ignore setting
    // or ignored local artifacts turn a destructive operation into data loss.
    const gitlinks = git(['ls-files', '--stage', '-z'], worktree.path).stdout
      .split('\0').some((entry) => entry.startsWith('160000 '));
    if (gitlinks) {
      if (worktree.locked || requireGit(['rev-parse', 'HEAD'], worktree.path) !== expectedHead
        || requireGit(['status', '--porcelain=v1', '--untracked-files=all', '--ignored=matching', '--ignore-submodules=none'], worktree.path) !== '') {
        throw new LifecycleError('WORKTREE_NOT_CLEAN', 'refusing forced submodule worktree removal with unproven clean state');
      }
      const submoduleStatus = git(['submodule', 'foreach', '--quiet', '--recursive',
        'test -z "$(git status --porcelain=v1 --untracked-files=all --ignored=matching --ignore-submodules=none)" && git status --porcelain=v1 --ignore-submodules=none >/dev/null'],
        worktree.path, { allowFailure: true });
      if (submoduleStatus.status !== 0) {
        throw new LifecycleError('WORKTREE_NOT_CLEAN', 'refusing forced removal of submodule with local changes or ignored files');
      }
      // Git checks the lock again; --force is used once, never twice.
      git(['worktree', 'remove', '--force', worktree.path], context.root);
    } else {
      git(['worktree', 'remove', worktree.path], context.root);
    }
  }
  // A merged PR may have been squash-merged, so ancestry-based `git branch -d`
  // is not a valid deletion proof. Delete the local ref with an expected-old
  // value instead: Git refuses if another process moved the branch meanwhile.
  const branchDeletion = git(['update-ref', '-d', branchRef, expectedHead], context.root, { allowFailure: true });
  if (branchDeletion.status !== 0) {
      /** @type {WorktreeRecord} */
      const updated = {
      ...record,
      status: 'merged-clean',
      prNumber: pr.number,
      lastSeenAt: now(),
      headSha: expectedHead,
      cleanupAt: now(),
      cleanupWarning: (branchDeletion.stderr ?? '').trim() || `git update-ref exited ${branchDeletion.status}`,
    };
    await writeRecord(context, updated);
    throw new LifecycleError(
      'BRANCH_DELETE_FAILED',
      `worktree was removed but local branch ${record.branch} was preserved because its ref could not be deleted with the expected HEAD`,
      { expectedHead, warning: updated.cleanupWarning },
    );
  }
  const branchStillExists = git(['show-ref', '--verify', '--quiet', branchRef], context.root, { allowFailure: true }).status === 0;
  if (branchStillExists) {
    throw new LifecycleError('BRANCH_DELETE_FAILED', `local branch ${record.branch} still exists after guarded ref deletion`, { expectedHead });
  }
  /** @type {WorktreeRecord} */
  const updated = {
    ...record,
    status: 'merged-clean',
    prNumber: pr.number,
    lastSeenAt: now(),
    headSha: expectedHead,
    cleanupAt: now(),
    cleanupWarning: null,
  };
  await writeRecord(context, updated);
  return { record: updated, removedWorktree: worktree.path, deletedLocalBranch: true, remoteBranchTouched: false };
};

/** @param {LifecycleResult} value @returns {string} */
const textReport = (value) => {
  if ('repositoryRoot' in value) {
    const lines = [
      `Repository: ${value.repositoryRoot}`,
      `Generated: ${value.generatedAt}`,
      `PR lookup: ${value.prLookup.available ? `available (${value.prLookup.source})` : `unavailable (${value.prLookup.error})`}`,
      `Worktrees: ${value.worktrees.length}`,
    ];
    for (const item of value.worktrees) {
      const pr = item.pr ? `#${item.pr.number} ${item.pr.state}` : 'none';
      lines.push(`- ${item.branch ?? '(detached)'} @ ${item.path}`);
      lines.push(`  head=${item.headSha ?? 'unknown'} status=${item.status} observed=${item.observedStatus} dirty=${item.dirty} conflict=${item.conflict} pr=${pr}`);
      lines.push(`  task=${item.taskId ?? 'unregistered'} owner=${item.owner ?? 'unknown'} lastSeen=${item.lastSeenAt ?? 'unknown'}`);
      lines.push(`  action=${item.recommendation}`);
    }
    if (value.registryIssues?.length) lines.push(`Registry issues: ${value.registryIssues.length}`);
    return lines.join('\n');
  }
  if ('action' in value) {
    const worktreePath = 'worktree' in value && value.worktree ? value.worktree.path : 'worktreePath' in value ? value.worktreePath : value.current.path;
    const warnings = 'warnings' in value ? value.warnings : [];
    return [`Action: ${value.action}`, `Task: ${value.taskId}`, `Branch: ${value.branch}`, `Worktree: ${worktreePath}`, ...warnings].join('\n');
  }
  if ('removedWorktree' in value) return [`Removed worktree: ${value.removedWorktree}`, `Deleted local branch: ${value.deletedLocalBranch}`, `Remote branch touched: ${value.remoteBranchTouched}`].join('\n');
  if ('record' in value) return [`Task: ${value.record.taskId}`, `Status: ${value.record.status}`, `Branch: ${value.record.branch}`, `Worktree: ${value.record.worktreePath}`, `PR: ${('pr' in value ? value.pr?.number : null) ?? value.record.prNumber ?? 'none'}`].join('\n');
  return JSON.stringify(value, null, 2);
};

/** @param {string[]} [argv] @param {string} [cwd] @returns {Promise<LifecycleResult>} */
const run = async (argv = process.argv.slice(2), cwd = process.cwd()) => {
  const options = parseArgs(argv);
  if (options.help) return { help: help() };
  const context = repositoryContext(cwd);
  if (options.command === 'audit') return audit(context);
  if (options.command === 'preflight') return preflight(context, options);
  if (options.command === 'start') return start(context, options);
  if (options.command === 'status') return status(context, options);
  return cleanup(context, options);
};

/** @returns {Promise<void>} */
const main = async () => {
  const options = parseArgs(process.argv.slice(2));
  if (options.help) {
    process.stdout.write(help());
    return;
  }
  const result = await run(process.argv.slice(2));
  process.stdout.write(options.json ? `${JSON.stringify(result, null, 2)}\n` : `${textReport(result)}\n`);
};

if (process.argv[1] && canonicalPath(process.argv[1]) === canonicalPath(fileURLToPath(import.meta.url))) {
  main().catch((error) => {
    const lifecycleError = error instanceof LifecycleError
      ? error
      : new LifecycleError('UNEXPECTED_ERROR', error instanceof Error ? error.message : String(error));
    const json = process.argv.includes('--json');
    if (json) process.stderr.write(`${JSON.stringify({ ok: false, error: { code: lifecycleError.code, message: lifecycleError.message, details: lifecycleError.details } })}\n`);
    else process.stderr.write(`worktree lifecycle: ${lifecycleError.code}: ${lifecycleError.message}\n`);
    process.exitCode = 1;
  });
}

export {
  SCHEMA_VERSION,
  branchForTask,
  parseArgs,
  run,
  taskSlug,
};
