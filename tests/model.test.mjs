import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {arrows, evaluate, find, makeIndex, photoCodes, reminder, visit, wall} from '../web/model.mjs';

const data=JSON.parse(readFileSync(new URL('../web/editions/2026-12-21.json',import.meta.url)));
const index=makeIndex(data);
const signs=id=>find(index,String(id))[0][5].map(([code,arrow])=>({
  code,direction:arrows[arrow],...data.codes[code]
}));
const plan=visit('2027-04-07T07:30',240);
const stack=signs(58613);
const check=(p=plan,side='left',permit=false)=>evaluate(stack,p,side,permit,false,true);

test('on the same pole, facing left and right gives different restrictions',()=>{
  assert.deepEqual(check().spans,[{a:30,b:90,i:2},{a:90,b:240,i:0}]);
  assert.equal(check(plan,'right').first,0);
  assert.equal(check(plan,'right').rows[0].status,'opposite');
  assert.equal(check(plan,'right').rows[1].rule.kind,'stop');
  assert.equal(check().rows[2].direction,'none');
  assert.equal(check().review,'checked');
});

test('permit exception does not cancel seasonal or no-stopping panels',()=>{
  assert.deepEqual(check(plan,'left',true).spans,[{a:30,b:90,i:2}]);
  assert.equal(check(plan,'right',true).first,0);
  const start=visit('2027-04-07T09:00',90);
  assert.equal(check(start,'left',true).first,undefined);
  assert.equal(check(start).first,0);
  assert.equal(check(visit('2027-04-07T07:30',30)).first,undefined);
});

test('season includes April 1 and December 1, and uses the posted weekday',()=>{
  const panel=[stack[2]];
  const applies=d=>evaluate(panel,visit(d+'T08:15',20),'left').first===0;
  assert.ok(applies('2026-04-01'));
  assert.ok(!applies('2026-03-25'));
  assert.ok(!applies('2026-04-02'));
  assert.ok(applies('2027-12-01'));
  assert.ok(!applies('2027-12-08'));
});

test('overnight stays include the next weekday and previous-day carry',()=>{
  const late=visit('2027-04-06T22:30',620);
  assert.deepEqual(evaluate(signs(14159),late,'right').spans,[{a:0,b:30,i:1},{a:570,b:620,i:0}]);
  const signal={direction:'both',rule:{kind:'park',days:'2',season:false,hours:[[1320,120]]}};
  assert.deepEqual(evaluate([signal],visit('2027-04-07T01:00',220),'left').spans,[{a:0,b:60,i:0}]);
});

test('the browser time zone cannot shift Montréal visits and clock changes require review',()=>{
  assert.equal(new Date(plan.start).toISOString(),'2027-04-07T11:30:00.000Z');
  assert.equal(wall(plan.start),'2027-04-07T07:30');
  for(const value of ['2027-03-14T02:30','2027-03-14T01:30','2027-11-07T01:30','2027-11-07T00:30'])
    assert.equal(visit(value,180).error,'dst');
  for(const value of ['','2027-02-30T15:30','2026-01-01T25:36','1999-01-01T12:30'])
    assert.equal(visit(value,60).error,'invalid');
  for(const len of [0,1.2,1441,NaN,-2])assert.equal(visit('2027-04-08T12:30',len).error,'invalid');
});

test('no calendar until verified, no reminders on unsupported signs, snow notices or unclear arrows',()=>{
  const issues=[
    [stack,false,false,'pending'],
    [signs(8814),false,true,'unknown'],
    [[{...stack[0],direction:'unknown'}],false,true,'unknown'],
    [[stack[1]],false,true,'unknown'],
    [stack,true,true,'temporary']
  ];
  for(const [rows,temp,ok,status] of issues){
    const outcome=evaluate(rows,plan,'left',false,temp,ok);
    assert.equal(outcome.review,status);
    assert.equal(reminder(plan,outcome,15,0),null);
  }
  assert.equal(reminder(plan,check(plan,'right'),15,0),null);
  assert.equal(reminder(plan,check(),15,plan.start+15*60_000),null);
  const text=reminder(plan,check(),15,plan.start,true);
  assert.match(text,/DTSTART:20270407T120000Z\r\n/);
  assert.match(text,/TRIGGER:-PT15M/);
  assert.match(text,/SUMMARY:Revoir les panneaux/);
  assert.doesNotMatch(text,/58613|Prince-Arthur|LOCATION|S3R/);
});

test('search matches exact poles and codes, partial streets and new records',()=>{
  assert.deepEqual(find(index,'58613').map(p=>p[0]),[58613]);
  assert.ok(find(index,'Prince Arthur').some(p=>p[0]===58613));
  const byCode=find(index,'r-pf');
  assert.ok(byCode.length>500);
  assert.ok(byCode.every(p=>p[5].some(([c])=>c==='R-PF')));
  const extended=makeIndex({poles:[...data.poles,[987654,0,0,data.names.length,-1,[['S-NEW',2,1]]]],
    names:[...data.names,['Rue des Étoiles','Étoiles']]});
  assert.equal(find(extended,'etoiles')[0][0],987654);
  assert.equal(find(extended,'S-NEW')[0][0],987654);
});

test('local sign text suggests codes without choosing a sign',()=>{
  assert.deepEqual(photoCodes('???',data.codes),[]);
  assert.ok(photoCodes('9h00–23h00',data.codes).includes('R-PF'));
  assert.equal(photoCodes('9h 23h EXCEPTE S3R',data.codes)[0],'R-PF');
  assert.ok(photoCodes('8h-9h MERCREDI',data.codes).slice(0,3).includes('SU-NA-A'));
});
