#!/usr/bin/env node
/**
 * Regression tests for the 5 empirically calibrated Hero11 Rank 1-10 gates.
 * Proves historical losing patterns (from 2.65M real teams) are rejected while
 * verified Rank-1 patterns pass cleanly.
 */
import assert from 'node:assert/strict';
import { validateTeamGates, validatePortfolio } from './aws_agent_run.mjs';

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
  'Chloe Tryon':     { sel: 22.0, c: 0.50,  vc: 1.10,  role: 'AR' },
  'Eshan Malinga':   { sel: 26.4, c: 0.22,  vc: 0.51,  role: 'BOWL' },
  'Ben Dwarshuis':   { sel: 48.0, c: 3.30,  vc: 7.50,  role: 'BOWL' },
  'Mohammed Siraj':  { sel: 44.5, c: 2.30,  vc: 3.00,  role: 'BOWL' },
  'Gurnoor Brar':    { sel: 38.5, c: 1.50,  vc: 3.00,  role: 'BOWL' },
  'Punt A':          { sel: 5.0,  c: 0.10,  vc: 0.20,  role: 'BAT' },
  'Punt B':          { sel: 4.0,  c: 0.10,  vc: 0.20,  role: 'BOWL' },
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

// 2. Gate 1 MUST REJECT <1% Captain (Chloe Tryon 0.5% / Eshan Malinga 0.22%)
const lowCFail = validateTeamGates(
  { name: 'LOW_C', players: [...base11.slice(0, 10), 'Chloe Tryon'], captain: 'Chloe Tryon', vice_captain: 'Chris Green' },
  own,
);
assert.equal(lowCFail.passed, false);
assert.match(lowCFail.errors.join(' '), /Gate1/);

// 3. Gate 2 MUST REJECT >=20% VC
const highVCFail = validateTeamGates(
  { name: 'HIGH_VC', players: [...base11.slice(0, 10), 'High VC Star'], captain: 'Daniel Sams', vice_captain: 'High VC Star' },
  own,
);
assert.equal(highVCFail.passed, false);
assert.match(highVCFail.errors.join(' '), /Gate2/);

// 4. Gate 3 MUST REJECT 2+ sub-10% punts
const puntFail = validateTeamGates(
  { name: 'DOUBLE_PUNT', players: [...base11.slice(0, 9), 'Punt A', 'Punt B'], captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  own,
);
assert.equal(puntFail.passed, false);
assert.match(puntFail.errors.join(' '), /Gate3/);

// 5. Gate 4 MUST REJECT double pure-bowler C/VC (e.g. Siraj + Brar)
const dblBowlFail = validateTeamGates(
  { name: 'DBL_BOWL', players: [...base11.slice(0, 9), 'Mohammed Siraj', 'Gurnoor Brar'], captain: 'Mohammed Siraj', vice_captain: 'Gurnoor Brar' },
  own,
);
assert.equal(dblBowlFail.passed, false);
assert.match(dblBowlFail.errors.join(' '), /Gate4/);

// 6. Gate 5 MUST REJECT repeated C/VC across <=5-team portfolio
const portFail = validatePortfolio([
  { name: 'T1', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  { name: 'T2', players: base11, captain: 'David Warner', vice_captain: 'Chris Green' },
], {}, own);
assert.equal(portFail.all_gates_passed, false);
assert.match(portFail.portfolio_errors.join(' '), /Gate5/);

// 7. Portfolio with unique C/VC and R1 bands MUST PASS
const portPass = validatePortfolio([
  { name: 'T1', players: base11, captain: 'Daniel Sams', vice_captain: 'Chris Green' },
  { name: 'T2', players: base11, captain: 'David Warner', vice_captain: 'J Fraser-McGurk' },
], {}, own);
assert.equal(portPass.all_gates_passed, true, `Expected clean portfolio to pass, got: ${portPass.portfolio_errors.join('; ')}`);

console.log('ALL 7 RANK 1-10 GATE REGRESSION TESTS PASSED.');
