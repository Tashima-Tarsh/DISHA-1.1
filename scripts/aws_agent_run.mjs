#!/usr/bin/env node
/**
 * DISHA-1.1 — One-command AWS-first runner & empirically calibrated Rank 1-10 gate validator.
 *
 * Subcommands:
 *   node scripts/aws_agent_run.mjs status
 *   node scripts/aws_agent_run.mjs resolve --cohort male_T20 "Player A,Player B"
 *   node scripts/aws_agent_run.mjs rank --fixture fixture.json [--teams teams.json] [--ownership ownership.json] [--sims 50] [--seed 20261227] [--out report.json]
 *   node scripts/aws_agent_run.mjs log --kind prelock|postmatch --slug my-match --date 2026-12-27 --file record.json
 *
 * Requires: Node 18+, AWS CLI v2 authenticated to ap-southeast-2.
 */
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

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

// Empirically calibrated from 4,087,638 real Hero11 entries across 17 contests (16 full PDFs + HUR vs STA 2026-12-29).
export const RANK1_10_GATES = {
  captainCBand: [3.5, 18.0],
  captainCWarnFloor: 1.0,
  captainCHardFloor: 0.25,
  vcBand: [0.7, 10.0],
  vcHardCeiling: 20.0,
  teamAvgSelBand: [32.0, 68.0],
  sub20Band: [0, 4],
  maxSub10Warn: 1,
  maxSub10: 2,
  smallPortfolioMaxTeams: 5,
  maxPlayerExposureWarn: 0.80,
  roleBiasWarnGapPts: 15.0,
};

/**
 * Detect systematic bowler-vs-batter skew in simulation means (apples-to-apples XI totals
 * under official_scoring.py dream11_published_2026_12_03, calibrated 2026-12-29):
 *   Real BBL 2023-26 (n=132): BOWL 56.38 - BAT 47.21 = +9.17 (AWS v149: +27.48 -> +18.31 skew)
 *   Real FM Women T20I 2023-26 (n=271): BOWL 50.42 - BAT 39.02 = +11.40 (AWS v149: +19.52 -> +8.12 skew)
 *   Real ALL Women T20I 2025-26 (n=860, associate-heavy): BOWL 54.68 - BAT 28.67 = +26.01
 */
export function checkRoleBiasDiagnostic(players = []) {
  const byRole = {};
  for (const p of players) {
    if (!p?.role || !Number.isFinite(p.mean)) continue;
    (byRole[p.role] ||= []).push(p.mean);
  }
  const avg = (arr) => (arr && arr.length ? +(arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(2) : null);
  const roleMeans = Object.fromEntries(Object.entries(byRole).map(([r, v]) => [r, avg(v)]));
  const gap = Number.isFinite(roleMeans.BOWL) && Number.isFinite(roleMeans.BAT) ? +(roleMeans.BOWL - roleMeans.BAT).toFixed(2) : null;
  const warned = gap !== null && Math.abs(gap) > RANK1_10_GATES.roleBiasWarnGapPts;
  return {
    role_means: roleMeans,
    bowl_minus_bat_gap: gap,
    warned,
    warning: warned
      ? `ROLE_BIAS_WARNING: BOWL-BAT mean gap is ${gap > 0 ? '+' : ''}${gap} pts (threshold ±${RANK1_10_GATES.roleBiasWarnGapPts}). Do NOT blindly stack BOWL/fade BAT; verify batting_order_mode='listed' and recent role scoring.`
      : null,
  };
}

/**
 * Validate one candidate lineup against all 5 empirically calibrated Rank 1-10 gates.
 * ownership: optional map { playerName: { sel: number, c: number, vc: number, role: 'WK'|'BAT'|'AR'|'BOWL' } }
 */
export function validateTeamGates(team, ownership = null, opts = {}) {
  const errors = [];
  const warnings = [];
  const ids = team.players || [];

  if (new Set(ids).size !== 11) {
    errors.push(`${team.name}: expected 11 unique players, got ${new Set(ids).size}`);
  }
  if (!ids.includes(team.captain) || !ids.includes(team.vice_captain) || team.captain === team.vice_captain) {
    errors.push(`${team.name}: invalid C/VC (${team.captain}, ${team.vice_captain})`);
  }

  let metrics = null;
  if (ownership) {
    const cInfo = ownership[team.captain];
    const vcInfo = ownership[team.vice_captain];
    const pInfos = ids.map((n) => ownership[n]).filter(Boolean);

    if (cInfo && typeof cInfo.c === 'number') {
      if (cInfo.c < RANK1_10_GATES.captainCHardFloor) {
        errors.push(`Gate1: Captain ${team.captain} C% (${cInfo.c}%) is below hard floor ${RANK1_10_GATES.captainCHardFloor}% (0/17 R1 winners were <0.25%).`);
      } else if (cInfo.c < RANK1_10_GATES.captainCWarnFloor) {
        warnings.push(`Gate1: Captain ${team.captain} C% (${cInfo.c}%) is a sub-1% slate-breaker (1/17 R1 winners: HUR vs STA M Spoors 0.33%). Require verified promotion/all-round upside.`);
      } else if (cInfo.c < RANK1_10_GATES.captainCBand[0] || cInfo.c > RANK1_10_GATES.captainCBand[1]) {
        warnings.push(`Gate1: Captain ${team.captain} C% (${cInfo.c}%) outside empirical sweet spot ${RANK1_10_GATES.captainCBand[0]}%-${RANK1_10_GATES.captainCBand[1]}%.`);
      }
    }

    if (vcInfo && typeof vcInfo.vc === 'number') {
      if (vcInfo.vc >= RANK1_10_GATES.vcHardCeiling) {
        errors.push(`Gate2: VC ${team.vice_captain} VC% (${vcInfo.vc}%) hits hard ceiling ${RANK1_10_GATES.vcHardCeiling}% (0/17 R1 winners had >=20% VC).`);
      } else if (vcInfo.vc < RANK1_10_GATES.vcBand[0] || vcInfo.vc > RANK1_10_GATES.vcBand[1]) {
        warnings.push(`Gate2: VC ${team.vice_captain} VC% (${vcInfo.vc}%) outside empirical sweet spot ${RANK1_10_GATES.vcBand[0]}%-${RANK1_10_GATES.vcBand[1]}%.`);
      }
    }

    if (cInfo && vcInfo && typeof cInfo.c === 'number' && typeof vcInfo.c === 'number' && cInfo.c < vcInfo.c * 0.5 && cInfo.c < 3.5) {
      warnings.push(`Gate2: Possible inverted C/VC (${team.captain} C%=${cInfo.c}% < ${team.vice_captain} C%=${vcInfo.c}%). Put the lower-owned leveraged leg at VC.`);
    }

    if (pInfos.length === 11 && pInfos.every((p) => typeof p.sel === 'number')) {
      const avgSel = pInfos.reduce((s, p) => s + p.sel, 0) / 11;
      const sub20 = pInfos.filter((p) => p.sel < 20.0).length;
      const sub10 = pInfos.filter((p) => p.sel < 10.0).length;
      metrics = {
        avg_sel_pct: +avgSel.toFixed(2),
        sub_20_picks: sub20,
        sub_10_picks: sub10,
        c_pct: cInfo?.c ?? null,
        vc_pct: vcInfo?.vc ?? null,
      };
      if (avgSel < RANK1_10_GATES.teamAvgSelBand[0] || avgSel > RANK1_10_GATES.teamAvgSelBand[1]) {
        warnings.push(`Gate3: Team avg Sel% (${avgSel.toFixed(1)}%) outside calibrated core band ${RANK1_10_GATES.teamAvgSelBand[0]}%-${RANK1_10_GATES.teamAvgSelBand[1]}%.`);
      }
      if (sub20 > RANK1_10_GATES.sub20Band[1]) {
        warnings.push(`Gate3: Too many <20% differentials (${sub20} > ${RANK1_10_GATES.sub20Band[1]}).`);
      }
      if (sub10 > RANK1_10_GATES.maxSub10) {
        errors.push(`Gate3: Too many <10% punts (${sub10} > ${RANK1_10_GATES.maxSub10}; 0/17 R1 winners carried >=3).`);
      } else if (sub10 > RANK1_10_GATES.maxSub10Warn) {
        warnings.push(`Gate3: Carrying ${sub10} <10% punts (3/17 real R1 winners carried 2: IND_vs_SL_3rd, SIX_vs_HEA, STA_vs_HEA). Confirm each punt has role/promotion upside.`);
      }
    }

    if (cInfo?.role && vcInfo?.role && !opts.allowDoubleBowlerCVC) {
      if (cInfo.role === 'BOWL' && vcInfo.role === 'BOWL') {
        errors.push(`Gate4: Double pure-bowler C/VC (${team.captain} + ${team.vice_captain}). Require >=1 BAT or AR in C/VC (13/16 R1 winners did; 14/16 avoided double pure-bowler C/VC).`);
      }
    }
  }

  return { passed: errors.length === 0, errors, warnings, metrics };
}

export function validatePortfolio(teams, byName = {}, ownership = null, opts = {}) {
  const errors = [];
  const warnings = [];
  const usedCVC = new Map();

  const scored = teams.map((t) => {
    const ids = t.players || [];
    usedCVC.set(t.captain, (usedCVC.get(t.captain) || 0) + 1);
    usedCVC.set(t.vice_captain, (usedCVC.get(t.vice_captain) || 0) + 1);

    const gate = validateTeamGates(t, ownership, opts);
    errors.push(...gate.errors.map((e) => `[${t.name}] ${e}`));
    warnings.push(...gate.warnings.map((w) => `[${t.name}] ${w}`));

    let awsMean = 0;
    let awsSumP50 = 0;
    let awsSumP90 = 0;
    const missing = [];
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
    if (Object.keys(byName).length && missing.length) {
      warnings.push(`[${t.name}] Unmatched AWS player names: ${missing.join(', ')}`);
    }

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
      gates_passed: gate.passed,
      ownership_metrics: gate.metrics,
    };
  });

  if (teams.length <= RANK1_10_GATES.smallPortfolioMaxTeams) {
    const repeated = [...usedCVC.entries()].filter(([, cnt]) => cnt > 1);
    if (repeated.length) {
      errors.push(`Gate5: Repeated C/VC across <=${RANK1_10_GATES.smallPortfolioMaxTeams} team portfolio: ${repeated.map(([p, c]) => `${p}(${c}x)`).join(', ')}`);
    }
  }

  if (teams.length >= 3) {
    const expCounts = new Map();
    for (const t of teams) {
      for (const pName of new Set(t.players || [])) {
        expCounts.set(pName, (expCounts.get(pName) || 0) + 1);
      }
    }
    const overExposed = [...expCounts.entries()]
      .filter(([, cnt]) => cnt / teams.length > RANK1_10_GATES.maxPlayerExposureWarn)
      .map(([p, cnt]) => `${p}(${cnt}/${teams.length})`);
    if (overExposed.length) {
      warnings.push(`Gate5: Single-player exposure >${Math.round(RANK1_10_GATES.maxPlayerExposureWarn * 100)}%: ${overExposed.join(', ')}`);
    }
  }

  scored.sort((a, b) => Number(b.gates_passed) - Number(a.gates_passed) || b.aws_sum_p90 - a.aws_sum_p90 || b.aws_mean - a.aws_mean);
  return {
    ranked_teams: scored.map((r, i) => ({ rank: i + 1, ...r })),
    unique_cvc_slots: usedCVC.size,
    total_cvc_slots: teams.length * 2,
    portfolio_errors: errors,
    portfolio_warnings: warnings,
    all_gates_passed: errors.length === 0,
  };
}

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
  return out.split(/\r?\n/).map((l) => l.trim().split(/\s+/).pop()).filter(Boolean);
}

function cmdStatus() {
  const models = invokeLambda('GET', 'models');
  const readiness = invokeLambda('GET', 'readiness');
  let heartbeat = null;
  try { heartbeat = readS3Json(DATA_BUCKET, HEARTBEAT_KEY); } catch { /* report unavailable, not healthy */ }
  const manifest = readS3Json(DATA_BUCKET, MANIFEST_KEY);
  const calibrationFiles = listCalibration();
  const age = (Date.now() - Date.parse(heartbeat?.updated_at)) / 1000;
  const ageSec = Number.isFinite(age) ? age : null;
  console.log(JSON.stringify({
    lambda: { function: LAMBDA_PROD, statusCode: models.statusCode, readinessCode: readiness.statusCode, models: Object.keys(models.body.models || {}) },
    full_fantasy_calibrated: Boolean(readiness.body.full_fantasy_calibrated),
    player_sim_walkforward_calibrated: Boolean(readiness.body.player_sim_walkforward_calibrated),
    historical_field_model_calibrated: Boolean(readiness.body.historical_field_model_calibrated),
    prospective_rank_certified: Boolean(readiness.body.prospective_rank_certified),
    prospective_prelock_pairs: Number(readiness.body.prospective_prelock_pairs || 0),
    actual_calibration_established: Boolean(readiness.body.contest_rank_calibration?.actual_calibration_established),
    lambda_data_bucket: ARCHIVE_BUCKET,
    calibration_upload_bucket: DATA_BUCKET,
    specialist_worker_heartbeat: { updated_at: heartbeat?.updated_at || null, age_seconds: ageSec, healthy: ageSec !== null && ageSec >= 0 && ageSec <= 45 },
    manifest_version: manifest.manifest_version,
    gates_loaded: Boolean(manifest.empirical_rank1_10_gates),
    calibration_files: calibrationFiles,
  }, null, 2));
}

function cmdResolve(flags) {
  const cohort = flags.cohort || 'male_T20';
  const raw = flags._.join(' ');
  if (!raw) throw new Error('Pass comma-separated player names to resolve.');
  const prefix = COHORTS[cohort];
  if (!prefix) throw new Error(`Unknown cohort "${cohort}".`);
  const ev = readS3Json(ARCHIVE_BUCKET, `${prefix}/evidence.json`);
  const aliases = ev.aliases || {};
  const players = ev.players || {};
  const results = raw.split(',').map((q) => {
    const ql = q.trim().toLowerCase();
    if (aliases[ql]?.length) return { query: q, match: ql, ids: aliases[ql], exact: true };
    const last = ql.split(/\s+/).pop();
    const stem = last.length > 5 ? last.slice(0, 5) : last;
    const candidates = Object.entries(aliases)
      .filter(([k]) => k.includes(last) || k.includes(stem))
      .map(([k, ids]) => ({ alias: k, ids: ids.filter((id) => Boolean(players[id])) }))
      .filter((c) => c.ids.length > 0)
      .slice(0, 10);
    return { query: q, exact: false, candidates };
  });
  console.log(JSON.stringify({ cohort, results }, null, 2));
}

function cmdRank(flags) {
  if (!flags.fixture) throw new Error('Missing --fixture <fixture.json>');
  const fixture = JSON.parse(fs.readFileSync(flags.fixture, 'utf8'));
  const sims = Number(flags.sims || 50);
  const seed = Number(flags.seed || 20261227);
  const allowPrior = !flags['no-prior'];
  const ownership = flags.ownership ? JSON.parse(fs.readFileSync(flags.ownership, 'utf8')) : null;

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
    id: p.id, name: p.name, side: p.side, role: p.role,
    mean: +Number(p.mean).toFixed(2),
    p10: p.quantiles?.[0] ?? null, p50: p.quantiles?.[1] ?? null, p90: p.quantiles?.[2] ?? null,
  })).sort((a, b) => b.mean - a.mean);

  const byName = Object.fromEntries((report.players || []).map((p) => [p.name, p]));
  const result = {
    source: 'AWS_LAMBDA_PROD',
    lambda: LAMBDA_PROD,
    storage: report.storage || null,
    match_id: report.match_id,
    n_sims: report.n_sims,
    seed: report.seed,
    full_fantasy_calibrated: Boolean(report.full_fantasy_calibrated),
    role_bias_diagnostic: checkRoleBiasDiagnostic(players),
    batting_order_note: "Verify caller passes listed batting order / Past Lineup #1 (BBL matchday defaults to 'historical' unless batting_order_mode='listed').",
    player_rankings: players,
  };
  if (flags.teams) {
    const teams = JSON.parse(fs.readFileSync(flags.teams, 'utf8'));
    result.portfolio = validatePortfolio(Array.isArray(teams) ? teams : teams.teams, byName, ownership, {
      allowDoubleBowlerCVC: Boolean(flags['allow-double-bowler-cvc']),
    });
  }
  const outJson = JSON.stringify(result, null, 2);
  if (flags.out) {
    fs.writeFileSync(flags.out, outJson, 'utf8');
    console.log(`Wrote AWS ranking report to ${flags.out}`);
  } else {
    console.log(outJson);
  }
}

export function hasFullPlayerQuantiles(record) {
  const arr = record?.player_rankings || record?.players || record?.rows || [];
  if (!Array.isArray(arr) || arr.length < 11) return false;
  const withQ = arr.filter((p) => {
    const hasPair = typeof p?.p10 === 'number' && typeof p?.p90 === 'number';
    const hasArr = Array.isArray(p?.quantiles) && p.quantiles.length >= 3;
    return hasPair || hasArr;
  });
  return withQ.length >= 11;
}

function cmdLog(flags) {
  if (!flags.kind || !['prelock', 'postmatch'].includes(flags.kind)) {
    throw new Error('Missing or invalid --kind prelock|postmatch');
  }
  if (!flags.slug || !flags.date || !flags.file) {
    throw new Error('Required: --slug <slug> --date <YYYY-MM-DD> --file <record.json>');
  }
  const parsed = JSON.parse(fs.readFileSync(flags.file, 'utf8'));
  if (flags.kind === 'prelock' && !flags['allow-team-only'] && !hasFullPlayerQuantiles(parsed)) {
    throw new Error('Prelock record missing >=11 per-player [p10, p90] quantiles (pass --allow-team-only to override).');
  }
  const key = `${CALIBRATION_PREFIX}${flags.kind}-${flags.date}-${flags.slug}.json`;
  const digest = createHash('sha256').update(fs.readFileSync(flags.file)).digest('hex');
  // An existing key must never be overwritten. Use a distinct slug for a new
  // forecast version, so later uploads cannot masquerade as pre-lock records.
  aws(['s3api','put-object','--bucket',DATA_BUCKET,'--key',key,'--body',flags.file,
    '--content-type','application/json','--metadata',`sha256=${digest}`,'--if-none-match','*']);
  console.log(JSON.stringify({ status: 'UPLOADED_IMMUTABLE', s3_uri: `s3://${DATA_BUCKET}/${key}`, sha256:digest, has_full_quantiles: hasFullPlayerQuantiles(parsed) }));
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

if (process.argv[1] && path.resolve(process.argv[1]).toLowerCase().endsWith('aws_agent_run.mjs')) {
  main();
}
