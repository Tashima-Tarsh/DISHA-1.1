#!/usr/bin/env node
/**
 * Regression tests for the 5 empirically calibrated Hero11 Rank 1-10 gates
 * and the simulation role-bias diagnostic (4,087,638 real teams across 17 contests:
 * 16 full PDFs + HUR vs STA 2026-12-29).
 */
import assert from 'node:assert/strict';
import { validateTeamGates, validatePortfolio, checkRoleBiasDiagnostic, hasFullPlayerQuantiles } from './aws_agent_run.mjs';

const own = {
  'Daniel Sams':     { sel: 88.6, c: 11.71, vc: 17.31, role: 'AR' },
  'Chris Green':     { sel: 80.0, c: 2.20,  vc: 4.96,  role: 'AR' },
  'David Warner':    { sel: 82.4, c: 12.40, vc: 8.45,  role: 'BAT' },
  'J Fraser-McGurk': { sel: 50.6, c: 10.50, vc: 8.19,  role: 'BAT' },
  'Will Sutherland': { sel: 60.2, c: 27.52, vc: 10.96, role: 'AR' },
  'Sam Billings':    { sel: 54.0, c: 1.21,  vc: 1.75,  role: 'WK' },
  'Tom Rogers':      { sel: 54.3, c: 1.10,  vc: 6.71,  role: 'BOWL' },
  'Trent Boult':     { sel: 35.1, c: 1.40,  vc: 2.11,  role: 'BOWL' },
  'Mustafizur':      { sel: 42.5, c: 1.53,  vc: 1.83,  role: 'BOWL' },
  'Michael Bracewell':{ sel: 45.0, c: 3.10, vc: 4.20,  role: 'AR' },
  'Cameron Bancroft':{ sel: 46.3, c: 2.44,  vc: 2.87,  role: 'BAT' },
  'Matthew Spoors':  { sel: 7.85, c: 0.33,  vc: 0.40,  role: 'BAT' },
  'Thomas F Rogers': { sel: 55.04,c: 2.96,  vc: 4.00,  role: 'BAT' },
  'Extreme Blind C': { sel: 2.0,  c: 0.10,  vc: 0.20,  role: 'BAT' },
  'Mohammed Siraj':  { sel: 44.5, c: 2.30,  vc: 3.00,  role: 'BOWL' },
  'Gurnoor Brar':    { sel: 38.5, c: 1.50,  vc: 3.00,  role: 'BOWL' },
  'Punt A':          { sel: 5.0,  c: 0.10,  vc: 0.20,  role: 'BAT' },
  'Punt B':          { sel: 4.0,  c: 0.10,  vc: 0.20,  role: 'BOWL' },
  'Punt C':          { sel: 3.0,  c: 0.10,  vc: 0.20,  role: 'BAT' },
  'High VC Star':    { sel: 86.0, c: 31.0,  vc: 22.5,  role: 'BAT' },
};

const base11 = [
  'Daniel Sams', 'Chris Green', 'David Warner', 'J Fraser-McGurk', 'Will Sutherland',
  'Sam Billings', 'Tom Rogers', 'Trent Boult', 'Mustafizur', 'Michael Bracewell', 'Cameron Bancroft',
];

// 1. Real THU vs REN Rank-1 pattern (Daniel Sams C 11.71% / Chris Green VC 4.96%) MUST PASS
const r1Pass = validateTeamGates(
  { name: 'R1_THU_REN', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  own,
);
assert.equal(r1Pass.passed, true, `Expected R1 pattern to pass, got: ${r1Pass.errors.join('; ')}`);

// 2. Real HUR vs STA Rank-1 pattern (Matthew Spoors C 0.33% / T Rogers VC 4.00%) MUST PASS WITH WARNING
const spoorR1 = validateTeamGates(
  { name: 'R1_HUR_STA', players: [...base11.slice(0, 9), 'Matthew Spoors', 'Thomas F Rogers'], captain: 'Matthew Spoors', vice_captain: 'Thomas F Rogers' },
  own,
);
assert.equal(spoorR1.passed, true, `Expected Spoors R1 to pass with warning, got: ${spoorR1.errors.join('; ')}`);
assert.match(spoorR1.warnings.join(' '), /Gate1/);

// 3. Gate 1 MUST REJECT extreme blind <0.25% Captain
const extremeCFail = validateTeamGates(
  { name: 'EXTREME_LOW_C', players: [...base11.slice(0, 10), 'Extreme Blind C'], captain: 'Extreme Blind C', vice_captain: 'Chris Green' },
  own,
);
assert.equal(extremeCFail.passed, false);
assert.match(extremeCFail.errors.join(' '), /Gate1/);

// 4. Gate 2 MUST REJECT >=20% VC, WARN on <0.7% VC
const highVCFail = validateTeamGates(
  { name: 'HIGH_VC', players: [...base11.slice(0, 10), 'High VC Star'], captain: 'Daniel Sams', vice_captain: 'High VC Star' },
  own,
);
assert.equal(highVCFail.passed, false);
assert.match(highVCFail.errors.join(' '), /Gate2/);

const lowVCWarn = validateTeamGates(
  { name: 'LOW_VC', players: [...base11.slice(0, 10), 'Matthew Spoors'], captain: 'Daniel Sams', vice_captain: 'Matthew Spoors' },
  own,
);
assert.equal(lowVCWarn.passed, true);
assert.match(lowVCWarn.warnings.join(' '), /Gate2/);

// 5. Gate 3 MUST ALLOW 2 sub-10% punts WITH WARNING (3/17 real R1 winners carried 2)
const twoPuntPass = validateTeamGates(
  { name: 'DOUBLE_PUNT', players: [...base11.slice(0, 9), 'Punt A', 'Punt B'], captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  own,
);
assert.equal(twoPuntPass.passed, true, `Expected 2 punts to pass with warning, got: ${twoPuntPass.errors.join('; ')}`);
assert.match(twoPuntPass.warnings.join(' '), /Gate3/);

// 6. Gate 3 MUST REJECT 3+ sub-10% punts (0/17 real R1 winners)
const threePuntFail = validateTeamGates(
  { name: 'TRIPLE_PUNT', players: [...base11.slice(0, 8), 'Punt A', 'Punt B', 'Punt C'], captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  own,
);
assert.equal(threePuntFail.passed, false);
assert.match(threePuntFail.errors.join(' '), /Gate3/);

// 7. Gate 4 MUST REJECT double pure-bowler C/VC (e.g. Siraj + Brar)
const dblBowlFail = validateTeamGates(
  { name: 'DBL_BOWL', players: [...base11.slice(0, 9), 'Mohammed Siraj', 'Gurnoor Brar'], captain: 'Mohammed Siraj', vice_captain: 'Gurnoor Brar' },
  own,
);
assert.equal(dblBowlFail.passed, false);
assert.match(dblBowlFail.errors.join(' '), /Gate4/);

// 8. Gate 5 MUST REJECT repeated C/VC across <=5-team portfolio
const portFail = validatePortfolio([
  { name: 'T1', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  { name: 'T2', players: base11, captain: 'David Warner', vice_captain: 'Chris Green' },
], {}, own);
assert.equal(portFail.all_gates_passed, false);
assert.match(portFail.portfolio_errors.join(' '), /Gate5/);

// 9. Portfolio with unique C/VC and R1 bands MUST PASS
const portPass = validatePortfolio([
  { name: 'T1', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  { name: 'T2', players: base11, captain: 'David Warner', vice_captain: 'J Fraser-McGurk' },
], {}, own);
assert.equal(portPass.all_gates_passed, true, `Expected clean portfolio to pass, got: ${portPass.portfolio_errors.join('; ')}`);

// 10. Role-bias detector MUST flag HUR vs STA (+27.48 gap) and stay clean on balanced slate (+6.1 gap)
const biased = checkRoleBiasDiagnostic([
  { role: 'BOWL', mean: 64.94 }, { role: 'BAT', mean: 37.46 }, { role: 'AR', mean: 64.46 },
]);
assert.equal(biased.warned, true);
assert.match(biased.warning, /ROLE_BIAS_WARNING/);

const balanced = checkRoleBiasDiagnostic([
  { role: 'BOWL', mean: 51.9 }, { role: 'BAT', mean: 45.8 }, { role: 'AR', mean: 71.3 },
]);
assert.equal(balanced.warned, false);
assert.equal(checkRoleBiasDiagnostic([{ role: "BOWL", mean: 51.9 }]).bowl_minus_bat_gap, null);
assert.equal(checkRoleBiasDiagnostic([{ role: "BOWL", mean: Infinity }, { role: "BAT", mean: 5 }]).bowl_minus_bat_gap, null);

// 11. hasFullPlayerQuantiles blocks team-only prelock files missing >=11 [p10, p90]
assert.equal(hasFullPlayerQuantiles({ teams: [{ players: ['a'] }] }), false);
assert.equal(hasFullPlayerQuantiles({ player_rankings: Array.from({ length: 11 }, (_, i) => ({ name: `P${i}`, p10: 5, p90: 95 })) }), true);
assert.equal(hasFullPlayerQuantiles({ players: Array.from({ length: 12 }, (_, i) => ({ name: `P${i}`, quantiles: [2, 30, 90] })) }), true);
// 12. Portfolio exposure warning fires when a player appears in >80% of a >=3-team pack
const overExp = validatePortfolio([
  { name: 'T1', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  { name: 'T2', players: base11, captain: 'David Warner', vice_captain: 'J Fraser-McGurk' },
  { name: 'T3', players: base11, captain: 'Will Sutherland', vice_captain: 'Sam Billings' },
], {}, own);
assert.equal(overExp.all_gates_passed, true);
assert.match(overExp.portfolio_warnings.join(' '), /Single-player exposure >80%/);
console.log('ALL 12 RANK 1-10 GATE, ROLE-BIAS, EXPOSURE & PRELOCK-QUANTILE TESTS PASSED.');
