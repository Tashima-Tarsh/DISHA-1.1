import test from 'node:test';
import assert from 'node:assert/strict';
import { publishedFixture, sixRen20261222 } from '../src/fixtures/sixRen20261222.ts';

test('explicit fixture URL loads the saved pre-toss research only', () => {
 const saved = publishedFixture('?fixture=cricbuzz%3A167490');
 assert.ok(saved);
 const players = saved.pool.split('\n').map(row=>row.split(' | '));
 assert.equal(players.length, 28);
 assert.equal(players.filter(p=>p[2]==='A').length,14);
 assert.equal(players.filter(p=>p[2]==='B').length,14);
 assert.equal(players.filter(p=>p[0]).length,22);
 assert.equal(new Set(players.filter(p=>p[0]).map(p=>p[0])).size,22);
 assert.equal(players.filter(p=>Number(p[4])>0).length,28);
 assert.equal(players.filter(p=>Number(p[5])>0).length,28);
 assert.equal(saved.history.length,20);
 assert.ok(saved.history.every(h=>h.latest_date < saved.date && players.some(p=>p[0]===h.player_id)));
 assert.equal(saved.batFirst,'');
 assert.equal(saved.attested,false);
 assert.deepEqual(saved.xi,[]);
 assert.equal(saved.analysis,null);
 assert.equal(saved.glTail,null);
 assert.equal(saved.lineup,null);
 saved.xi.push('temporary');
 assert.deepEqual(sixRen20261222.xi,[]);
});

test('default or unknown URL remains an empty draft', () => {
 assert.equal(publishedFixture(''),null);
 assert.equal(publishedFixture('?fixture=other'),null);
});
