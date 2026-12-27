#!/usr/bin/env node
/**
 * DISHA-1.1 — One-command AWS-first runner for ANY AI agent.
 *
 * Subcommands:
 *   node scripts/aws_agent_run.mjs status
 *   node scripts/aws_agent_run.mjs resolve --cohort male_T20 "Player A,Player B"
 *   node scripts/aws_agent_run.mjs rank --fixture fixture.json [--teams teams.json] [--sims 50] [--seed 20261227] [--out report.json]
 *   node scripts/aws_agent_run.mjs log --kind prelock|postmatch --slug my-match --date 2026-12-27 --file record.json
 *
 * Requires: Node 18+, AWS CLI v2 authenticated to ap-southeast-2.
 */
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const REGION = 'ap-southeast-2';
const LAMBDA_PROD = 'disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod';
const DATA_BUCKET = 'disha11-cricket-data-prod';
const ARCHIVE_BUCKET = 'disha-cricket-evidence-foundation-archive-wcey2ak5ftu1';
const MANIFEST_KEY = 'gl_research/AGENT_MANIFEST.json';
const CALIBRATION_PREFIX = 'gl_research/actual_contest_calibration/';
const HEARTBEAT_KEY =
  'gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/candidate-worker/live/heartbeat.json';

const COHORTS = {
  male_T20: 'models/v2/2026-12-26/all-t20-male',
  female_T20: 'models/v2/2026-12-26/all-t20-female',
  male_ODI: 'models/v2/2026-12-26/all-odi-male',
  female_ODI: 'models/v2/2026-12-26/all-odi-female',
};

function aws(args) {
  return execFileSync('aws', [...args, '--region', REGION], { encoding: 'utf8', maxBuffer: 25 * 1024 * 1024 });
}

function parseFlags(argv) {
  const flags = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      const next = argv[i + 1];
      if (next !== undefined && !next.startsWith('--')) {
        flags[k] = next;
        i++;
      } else {
        flags[k] = true;
      }
    } else {
      flags._.push(a);
    }
  }
  return flags;
}

function invokeLambda(httpMethod, proxy, bodyObj = null) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'disha-aws-'));
  const inFile = path.join(tmpDir, 'req.json');
  const outFile = path.join(tmpDir, 'res.json');
  try {
    const event = {
      httpMethod,
      pathParameters: { proxy },
      headers: bodyObj ? { 'Content-Type': 'application/json' } : {},
      queryStringParameters: null,
      ...(bodyObj ? { body: JSON.stringify(bodyObj) } : {}),
    };
    fs.writeFileSync(inFile, JSON.stringify(event), 'utf8');
    aws([
      'lambda', 'invoke',
      '--function-name', LAMBDA_PROD,
      '--cli-binary-format', 'raw-in-base64-out',
      '--payload', `fileb://${inFile}`,
      outFile,
    ]);
    const wrapped = JSON.parse(fs.readFileSync(outFile, 'utf8'));
    const parsed = typeof wrapped.body === 'string' ? JSON.parse(wrapped.body) : wrapped.body;
    return { statusCode: wrapped.statusCode, body: parsed };
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function readS3Json(bucket, key) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'disha-s3-'));
  const outFile = path.join(tmpDir, 'obj.json');
  try {
    aws(['s3', 'cp', `s3://${bucket}/${key}`, outFile, '--quiet']);
    return JSON.parse(fs.readFileSync(outFile, 'utf8'));
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function listCalibration() {
  const out = aws(['s3', 'ls', `s3://${DATA_BUCKET}/${CALIBRATION_PREFIX}`]);
  return out
    .split(/\r?\n/)
    .map((l) => l.trim().split(/\s+/).pop())
    .filter(Boolean);
}

function cmdStatus() {
  const models = invokeLambda('GET', 'models');
  const heartbeat = readS3Json(DATA_BUCKET, HEARTBEAT_KEY);
  const manifest = readS3Json(DATA_BUCKET, MANIFEST_KEY);
  const calibrationFiles = listCalibration();
  const receipt = calibrationFiles.includes('empirical-18-calibration-receipt.json')
    ? readS3Json(DATA_BUCKET, CALIBRATION_PREFIX + 'empirical-18-calibration-receipt.json')
    : null;
  const ageSec = Math.round((Date.now() - Date.parse(heartbeat.updated_at)) / 1000);
  console.log(JSON.stringify({
    lambda: { function: LAMBDA_PROD, statusCode: models.statusCode, models: Object.keys(models.body.models || {}) },
    full_fantasy_calibrated: Boolean(models.body.full_fantasy_calibrated),
    specialist_worker_heartbeat: { updated_at: heartbeat.updated_at, age_seconds: ageSec, healthy: ageSec < 120 },
    manifest_version: manifest.manifest_version,
    calibration_files: calibrationFiles,
    empirical_receipt_summary: receipt ? { contests: receipt.contest_count ?? receipt.contests, median_rank1: receipt.median_score ?? receipt.median } : null,
  }, null, 2));
}

function loadAliases(cohort) {
  const prefix = COHORTS[cohort];
  if (!prefix) throw new Error(`Unknown cohort "${cohort}". Expected one of: ${Object.keys(COHORTS).join(', ')}`);
  const ev = readS3Json(ARCHIVE_BUCKET, `${prefix}/evidence.json`);
  return { aliases: ev.aliases || {}, players: ev.players || {} };
}

function resolveName(query, aliases, players) {
  const ql = query.trim().toLowerCase();
  const exact = aliases[ql];
  if (exact && exact.length) return { query, match: ql, ids: exact, exact: true };
  const toks = ql.split(/\s+/);
  const last = toks[toks.length - 1];
  const stem = last.length > 5 ? last.slice(0, 5) : last;
  const candidates = Object.entries(aliases)
    .filter(([k]) => k.includes(last) || k.includes(stem))
    .map(([k, ids]) => ({ alias: k, ids: ids.filter((id) => Boolean(players[id])) }))
    .filter((c) => c.ids.length > 0)
    .slice(0, 10);
  return { query, exact: false, candidates };
}

function cmdResolve(flags) {
  const cohort = flags.cohort || 'male_T20';
  const raw = flags._.join(' ');
  if (!raw) throw new Error('Pass comma-separated player names to resolve.');
  const { aliases, players } = loadAliases(cohort);
  const results = raw.split(',').map((n) => resolveName(n, aliases, players));
  console.log(JSON.stringify({ cohort, results }, null, 2));
}

function validateAndAuditTeams(teams, byName) {
  const warnings = [];
  const usedCVC = new Map();
  const scored = teams.map((t) => {
    const ids = t.players || [];
    if (new Set(ids).size !== 11) {
      warnings.push(`${t.name}: expected 11 unique players, got ${new Set(ids).size}`);
    }
    if (!ids.includes(t.captain) || !ids.includes(t.vice_captain) || t.captain === t.vice_captain) {
      warnings.push(`${t.name}: invalid C/VC (${t.captain}, ${t.vice_captain})`);
    }
    usedCVC.set(t.captain, (usedCVC.get(t.captain) || 0) + 1);
    usedCVC.set(t.vice_captain, (usedCVC.get(t.vice_captain) || 0) + 1);

    let awsMean = 0;
    let awsSumP90 = 0;
    let awsSumP50 = 0;
    let missing = [];
    for (const pName of ids) {
      const p = byName[pName];
      if (!p) { missing.push(pName); continue; }
      awsMean += p.mean;
      awsSumP50 += p.quantiles?.[1] ?? 0;
      awsSumP90 += p.quantiles?.[2] ?? 0;
    }
    const cP = byName[t.captain];
    const vcP = byName[t.vice_captain];
    if (cP) { awsMean += cP.mean; awsSumP50 += cP.quantiles?.[1] ?? 0; awsSumP90 += cP.quantiles?.[2] ?? 0; }
    if (vcP) { awsMean += vcP.mean * 0.5; awsSumP50 += (vcP.quantiles?.[1] ?? 0) * 0.5; awsSumP90 += (vcP.quantiles?.[2] ?? 0) * 0.5; }
    if (missing.length) warnings.push(`${t.name}: unmatched AWS player names: ${missing.join(', ')}`);

    return {
      name: t.name,
      contest: t.contest || null,
      captain: t.captain,
      vice_captain: t.vice_captain,
      aws_mean: +awsMean.toFixed(1),
      aws_sum_p50: +awsSumP50.toFixed(1),
      aws_sum_p90: +awsSumP90.toFixed(1),
      credits: t.credits ?? null,
      split: t.split ?? null,
    };
  });

  if (teams.length <= 5) {
    const repeated = [...usedCVC.entries()].filter(([, cnt]) => cnt > 1);
    if (repeated.length) {
      warnings.push(`Single-point-of-failure C/VC overlap across portfolio: ${repeated.map(([p, c]) => `${p}(${c}x)`).join(', ')}`);
    }
  }

  scored.sort((a, b) => b.aws_sum_p90 - a.aws_sum_p90 || b.aws_mean - a.aws_mean);
  return {
    ranked_teams: scored.map((r, i) => ({ rank: i + 1, ...r })),
    unique_cvc_slots: usedCVC.size,
    total_cvc_slots: teams.length * 2,
    portfolio_warnings: warnings,
  };
}

function cmdRank(flags) {
  if (!flags.fixture) throw new Error('Missing --fixture <fixture.json>');
  const fixture = JSON.parse(fs.readFileSync(flags.fixture, 'utf8'));
  const sims = Number(flags.sims || 50);
  const seed = Number(flags.seed || 20261227);
  const allowPrior = flags['no-prior'] ? false : true;

  const analyzeRes = invokeLambda('POST', 'analyze', {
    research_only: true,
    simulations: sims,
    seed,
    allow_population_prior: allowPrior,
    fixture,
  });

  if (analyzeRes.statusCode !== 200) {
    throw new Error(`AWS analyze failed (${analyzeRes.statusCode}): ${JSON.stringify(analyzeRes.body)}`);
  }

  const report = analyzeRes.body;
  const players = (report.players || []).map((p) => ({
    id: p.id,
    name: p.name,
    side: p.side,
    role: p.role,
    mean: +Number(p.mean).toFixed(2),
    p10: p.quantiles?.[0] ?? null,
    p50: p.quantiles?.[1] ?? null,
    p90: p.quantiles?.[2] ?? null,
  })).sort((a, b) => b.mean - a.mean);

  const byName = Object.fromEntries((report.players || []).map((p) => [p.name, p]));
  const result = {
    source: 'AWS_LAMBDA_PROD',
    lambda: LAMBDA_PROD,
    storage: report.storage || null,
    match_id: report.match_id,
    model: report.model || null,
    n_sims: report.n_sims,
    seed: report.seed,
    full_fantasy_calibrated: Boolean(report.full_fantasy_calibrated),
    player_rankings: players,
  };

  if (flags.teams) {
    const teams = JSON.parse(fs.readFileSync(flags.teams, 'utf8'));
    result.portfolio = validateAndAuditTeams(Array.isArray(teams) ? teams : teams.teams, byName);
  }

  const outJson = JSON.stringify(result, null, 2);
  if (flags.out) {
    fs.writeFileSync(flags.out, outJson, 'utf8');
    console.log(`Wrote AWS ranking report to ${flags.out}`);
  } else {
    console.log(outJson);
  }
}

function cmdLog(flags) {
  if (!flags.kind || !['prelock', 'postmatch'].includes(flags.kind)) {
    throw new Error('Missing or invalid --kind prelock|postmatch');
  }
  if (!flags.slug || !flags.date || !flags.file) {
    throw new Error('Required: --slug <slug> --date <YYYY-MM-DD> --file <record.json>');
  }
  const key = `${CALIBRATION_PREFIX}${flags.kind}-${flags.date}-${flags.slug}.json`;
  JSON.parse(fs.readFileSync(flags.file, 'utf8')); // validate JSON before upload
  aws(['s3', 'cp', flags.file, `s3://${DATA_BUCKET}/${key}`]);
  console.log(JSON.stringify({ status: 'UPLOADED', s3_uri: `s3://${DATA_BUCKET}/${key}` }));
}

function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  const flags = parseFlags(rest);
  if (cmd === 'status') return cmdStatus();
  if (cmd === 'resolve') return cmdResolve(flags);
  if (cmd === 'rank') return cmdRank(flags);
  if (cmd === 'log') return cmdLog(flags);
  console.error('Usage: node scripts/aws_agent_run.mjs <status|resolve|rank|log> [options]');
  process.exit(1);
}

main();
