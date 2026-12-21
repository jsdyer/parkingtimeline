import {arrows,clock,evaluate,find,makeIndex,photoCodes,reminder,visit,wall} from './model.mjs';
import {attachLens} from './cc-lens/lens.mjs';
import {streetMap} from './street-map.mjs';

const $=id=>document.getElementById(id);
const fr=document.documentElement.lang==='fr-CA';
const t=(en,frText)=>fr?frText:en;
const locale=t('en-CA','fr-CA');
const count=x=>x.toLocaleString(locale);
const params=new URLSearchParams(location.search);
const asset=file=>new URL(file,import.meta.url);
const labels={
  stop:t('No stopping','Arrêt interdit'),
  park:t('No parking','Stationnement interdit'),
  permit:t('Permit only · S3R','Vignette seulement · SRRR'),
  unknown:t('Read on site','Vérifier sur place')
};
const directions={
  left:t('← Left','← Gauche'),right:t('→ Right','→ Droite'),
  none:t('No arrow','Sans flèche'),both:t('↔ Both','↔ Deux sens'),unknown:t('Unclear','Illisible')
};
const statuses={
  unknown:t('Manual check needed','Vérification nécessaire'),
  opposite:t('Other side of pole','Autre côté du poteau'),
  outside:t('Outside this window','En dehors de la visite'),
  permit:t('Permit exception selected','Exception avec vignette'),
  active:t('Applies in this scenario','Dans ce scénario')
};
let cfg,data,pole,index,matched,shown,activeExample=null,signals=[],loadID=0,calendar;
const nameOf=i=>data.names[i]?.[0] || t('No nearby street label','Nom de rue inconnu');
const label=p=>nameOf(p[3])+(p[4]<0?'':' / '+nameOf(p[4]));
const poleLabel=id=>t('Pole ','Poteau ')+id;
const element=(parent,tag,txt='',cls='')=>{
  const n=document.createElement(tag);if(cls)n.className=cls;n.textContent=txt;parent.append(n);return n;
};
async function getJSON(file){
  const response=await fetch(asset(file));
  if(!response.ok)throw Error('Snapshot unavailable');
  return response.json();
}
function status(text){$('status').textContent=text;$('status').hidden=!text}
function navigation(){
  const query=new URLSearchParams({pole:pole[0],edition:$('version').value});
  const link=new URL(location.pathname,location.origin);
  link.search=query;
  const lang=new URL(t('./fr/','../'),location.href);
  if (activeExample)query.set('example',pole[0]);
  lang.search=query;$('language').href=lang;
  return link.href;
}
function story(example) {
  const found=data.poles.find(p=>p[0]===example.pole);
  if(found)select(found,example);
}
function select(p,example=null) {
  const leavingSample=activeExample!==null;
  pole=p;
  activeExample=example;
  signals=p[5].map(([code,arrow,id])=>({
    code,arrow,id,...data.codes[code],direction:arrows[arrow]||'unknown'
  }));
  $('place').value='';$('matches').hidden=true;
  $('photo').open=false;$('reading').value='';$('suggestions').replaceChildren();
  $('copied').textContent='';
  $('permit').checked=$('confirmed').checked=$('temporary').checked=false;
  if(example||leavingSample||!$('when').value){
    $('when').value=example?.time||wall(Date.now());
    $('duration').value=example?.stay||120;
  }
  document.querySelector('input[name="side"][value="'+(example?.side||'left')+'"]').checked=true;
  $('pole-id').textContent=poleLabel(p[0]);
  $('name').textContent=nameOf(p[3]);
  $('cross').textContent=p[4]===-1?'':t('Near ','Près de ')+nameOf(p[4]);
  const lat=p[2]/1e6,lon=p[1]/1e6;
  $('coords').textContent=lat.toFixed(6)+', '+lon.toFixed(6);
  $('osm').href='https://www.openstreetmap.org/?mlat='+lat+'&mlon='+lon+'#map=19/'+lat+'/'+lon;
  $('namesake').href='/streetnamesakes/?'+new URLSearchParams({q:data.names[p[3]]?.[1]||'',borough:data.area});
  $('namesake').textContent=t('Explore the name ','Explorer le nom ')+(data.names[p[3]]?.[1]||'')+' →';
  const adjacent=streetMap($('map'),data,p);
  $('nearby').replaceChildren(new Option(t('Select a pole by distance','Choisir selon la distance'),''));
  for(const [dist,other] of adjacent.slice(0,14)){
    $('nearby').add(new Option(Math.round(dist)+' m · '+other[0]+' · '+nameOf(other[3]),other[0]));
  }
  $('nearby').onchange=()=>{
    const chosen=adjacent.find(([,q])=>q[0]===Number($('nearby').value));
    if(chosen)select(chosen[1]);
  };
  navigation();
  renderSigns();update();
}
function explain(rule) {
  if(!rule)return t('This code is outside the timed set.','Ce code ne fait pas partie des horaires traités.');
  const weekdays=t(['','Mon','Tue','Wed','Thu','Fri','Sat','Sun'],['','lun.','mar.','mer.','jeu.','ven.','sam.','dim.']);
  const days=rule.days==='1234567'?t('Daily','Tous les jours'):rule.days==='12345'?t('Mon–Fri','Du lundi au vendredi'):
    [...rule.days].map(n=>weekdays[n]).join(' + ');
  return days+' · '+rule.hours.map(([a,b])=>a===0&&b===1440?t('All day','Toute la journée'):clock(a)+'–'+clock(b)).join(' + ')+
    (rule.season?t(' · Apr 1–Dec 1',' · 1ᵉʳ avril au 1ᵉʳ déc.'):'');
}
function renderSigns() {
  $('stack').replaceChildren();
  signals.forEach((s,i)=>{
    const card=element($('stack'),'article','','plaque');
    card.id='panel-'+i;
    const line=element(card,'div','','line');
    element(line,'span',String(i+1),'num');
    element(line,'code',s.code);
    element(card,'h3',labels[s.rule?.kind||'unknown']);
    element(card,'p',explain(s.rule));
    element(card,'p',s.label,'original').lang='fr';
    element(card,'p',t('City panel #','Panneau nº ')+s.id+' · '+t('arrow code ','code flèche ')+s.arrow,'fine');
    const caption=element(card,'label',t('Arrow as seen','Flèche observée'));
    const menu=element(caption,'select');
    for(const [val,name] of Object.entries(directions))menu.add(new Option(name,val));
    menu.value=s.direction;
    menu.onchange=()=>{s.direction=menu.value;$('confirmed').checked=false;update()};
  });
}
function update() {
  const side=document.querySelector('input[name="side"]:checked').value;
  const plan=visit($('when').value,Number($('duration').value),cfg.maximumStayMinutes);
  const result=evaluate(signals,plan,side,$('permit').checked,$('temporary').checked,$('confirmed').checked);
  $('mode').textContent=(activeExample?t('Example visit','Visite fictive'):t('Your visit','Votre visite'))+' · '+poleLabel(pole[0])+' · '+directions[side];
  [...$('examples').children].forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===String(activeExample?.pole))));
  const box=$('result');box.replaceChildren();
  $('chart').hidden=!!result.error;
  $('alarm').hidden=true;
  if(calendar)URL.revokeObjectURL(calendar);
  $('alarm-hint').textContent='';
  if(result.error){
    box.className='flag';
    box.textContent=result.error==='dst'?t('This stay crosses a clock change or includes an ambiguous time. Check the signs and choose another interval.','Cette visite traverse un changement d’heure ou inclut une heure ambiguë. Vérifiez les panneaux et choisissez une autre période.'):
      t('Choose an arrival from 2020 to 2099 and a stay of 1 to ','Choisissez une arrivée de 2020 à 2099 et une durée de 1 à ')+cfg.maximumStayMinutes+' min.';
    return;
  }
  const format=offset=>wall(plan.start+offset*60000).slice(11);
  const range=(a,b)=>format(a)+'–'+format(b);
  const when=offset=>new Intl.DateTimeFormat(locale,{timeZone:'America/Toronto',weekday:'short',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(plan.start+offset*60000);
  const dayBreak=wall(plan.start).slice(0,10)!==wall(plan.end).slice(0,10);
  const summary=result.first===0?t('Restriction at arrival','Restriction dès l’arrivée'):
    result.first>0?t('First restriction at ','Première restriction à ')+format(result.first):
    t('No other timed window found','Aucune autre période repérée');
  const concerns={
    pending:t('Preview only. Verify the arrows and nearby signs below.','Aperçu seulement. Vérifiez les flèches et les panneaux voisins ci-dessous.'),
    unknown:t('Manual check needed. The timeline is incomplete.','Vérification nécessaire. La ligne du temps est incomplète.'),
    temporary:t('Temporary or unclear sign. Check on site before relying on any time.','Panneau temporaire ou incertain. Vérifiez sur place avant de vous fier aux heures.'),
    checked:t('Based on your choices. Other restrictions may apply.','Selon vos choix. D’autres restrictions peuvent s’appliquer.')
  };
  const warning=['temporary','unknown'].includes(result.review);
  box.className=warning?'flag':result.first===0?'blocked':'';
  element(box,'strong',warning?concerns[result.review]:summary);
  element(box,'p',warning?summary:concerns[result.review]);
  if(result.spans.length)element(box,'small',labels[result.rows[result.spans[0].i].rule.kind]+' · '+when(result.first));
  $('period').textContent=when(0)+' — '+(dayBreak?when(plan.stay):format(plan.stay));
  $('ticks').replaceChildren();
  for (let i=0;i<=4;i++)element($('ticks'),'span',format(Math.round(i*plan.stay/4)));
  $('bars').replaceChildren();
  result.rows.forEach((s,i)=>{
    const r=element($('bars'),'article','','timed '+s.status);
    const info=element(r,'div','','barline');
    const a=element(info,'a',(i+1)+' · '+labels[s.rule?.kind||'unknown']+' '+(s.direction==='left'?'←':s.direction==='right'?'→':''));a.href='#panel-'+i;
    element(info,'small',(s.status==='active'||s.status==='permit'&&s.intervals.length)?s.intervals.map(([a,b])=>range(a,b)).join(' / ')+(s.status==='permit'?' · '+statuses.permit:''):statuses[s.status]);
    const track=element(r,'div','','track');
    track.setAttribute('aria-hidden','true');
    for(const [a,b] of s.intervals){
      const bar=element(track,'i');
      bar.style.left=a*100/plan.stay+'%';bar.style.width=(b-a)*100/plan.stay+'%';
    }
    $('panel-'+i).dataset.status=s.status;
  });
  const file=reminder(plan,result,cfg.reminderMinutes,Date.now(),fr);
  if(file){
    calendar=URL.createObjectURL(new Blob([file],{type:'text/calendar;charset=utf-8'}));
    $('alarm').href=calendar;
    $('alarm').hidden=false;
  }
  $('alarm-hint').textContent=file?t('Alert requested at ','Rappel demandé à ')+when(result.first-cfg.reminderMinutes):
    t('A reminder is available after confirmation if the first restriction begins during the stay and is more than ','Un rappel est offert après vérification si la première restriction commence pendant la visite et dans plus de ')+cfg.reminderMinutes+t(' minutes away.',' minutes.');
}
function more() {
  for(const p of matched.slice(shown,shown+10)){
    const button=element($('choices'),'button','');
    element(button,'b',p[0]+' · '+label(p));
    element(button,'small',p[5].map(([code])=>code).join(' · '));
    button.onclick=()=>{select(p);$('pole-id').scrollIntoView({block:'nearest'});$('nearby').focus({preventScroll:true})};
  }
  shown+=10;$('more').hidden=shown>=matched.length;
}
function search() {
  const query=$('place').value.trim();
  $('matches').hidden=!query;
  if(!query)return;
  matched=find(index,query);shown=0;
  $('count').textContent=matched.length?count(matched.length)+t(' results · select a pole',' résultats · choisissez un poteau'):
    t('No match in this edition. Try part of a street name.','Aucun résultat. Essayez une partie du nom de rue.');
  $('choices').replaceChildren();more();
}
function suggestions(){
  $('suggestions').replaceChildren();
  const codes=photoCodes($('reading').value,data.codes);
  if(!codes.length){
    $('suggestions').textContent=t('No match. Check the hours or search by street.','Aucun résultat. Vérifiez les heures ou cherchez une rue.');return;
  }
  element($('suggestions'),'p',t('Similar wording only. Check the symbol and date before selecting.','Texte similaire seulement. Vérifiez le symbole et les dates avant de choisir.'));
  for(const code of codes.slice(0,6)){
    const item=element($('suggestions'),'button',code+' · '+data.codes[code].label);
    item.onclick=()=>{$('place').value=code;search();$('photo').open=false;$('place').focus()};
  }
}
async function edition(version,requested){
  const request=++loadID;
  $('tool').hidden=true;
  status(t('Reading city files…','Lecture des fichiers…'));
  const path='editions/'+version+'.json';
  const raw=await getJSON(path);
  if(request!==loadID)return;
  if(!raw.poles.length || raw.sources.signs.date!==version)throw Error('Invalid edition');
  data=raw;
  index=makeIndex(data);
  const records=data.poles.flatMap(p=>p[5]);
  const known=records.filter(([code])=>data.codes[code].rule).length;
  $('coverage').textContent=count(index.length)+t(' poles · ',' poteaux · ')+version;
  $('dataset').textContent=count(known)+t(' timed signs out of ',' horaires calculés sur ')+count(records.length)+t(' signs. Street network dated ',' panneaux. Réseau routier du ')+data.sources.streets.date+'.';
  $('csv').href=data.sources.signs.url;$('geo').href=data.sources.streets.url;$('extract').href=asset(path);
  $('examples').replaceChildren();
  const samples=cfg.examples.filter(ex=>data.poles.some(p=>p[0]===ex.pole));
  for(const sample of samples){
    const b=element($('examples'),'button',sample[t('en','fr')]);
    b.dataset.id=sample.pole;
    b.onclick=()=>story(sample);
  }
  const linked=data.poles.find(p=>p[0]===Number(requested));
  if(linked)select(linked,samples.find(x=>x.pole===linked[0] && x.pole===Number(params.get('example'))));
  else if(samples.length)story(samples[0]);else select(data.poles[0]);
  $('tool').hidden=false;
  status(requested&&!linked?t('That pole is missing from this edition. Showing an example.','Ce poteau manque dans cette édition. Exemple affiché.'):'');
}
const fail=()=>{status(t('The files could not be read. Check the city sources below.','Lecture impossible. Consultez les sources de la Ville ci-dessous.'));$('tool').hidden=true};
async function start(){
  cfg=await getJSON('settings.json');
  $('duration').max=cfg.maximumStayMinutes;
  for(const v of cfg.editions)$('version').add(new Option(v,v));
  if(cfg.editions.includes(params.get('edition')))$('version').value=params.get('edition');
  $('version').onchange=()=>edition($('version').value,pole?.[0]).catch(fail);
  $('place').oninput=search;$('more').onclick=more;
  $('reset').onclick=()=>{$('place').value='';search();$('place').focus()};
  $('print').onclick=()=>window.print();
  $('copy').onclick=async()=>{
    const href=navigation();
    try{await navigator.clipboard.writeText(href);$('copied').textContent=t('Pole link copied without visit details.','Lien copié sans les détails de la visite.')}
    catch{$('copied').textContent=href}
  };
  $('suggest').onclick=suggestions;
  $('reading').oninput=()=>$('suggestions').replaceChildren();
  attachLens($('lens'),{label:t('Read a photo','Lire une photo'),onText:text=>{$('reading').value=text.slice(0,180);suggestions()}});
  const change=()=>{activeExample=null;navigation();$('confirmed').checked=false;update()};
  $('now').onclick=()=>{$('when').value=wall(Date.now());change()};
  for(const btn of document.querySelectorAll('[data-min]'))btn.onclick=()=>{$('duration').value=btn.dataset.min;change()};
  for(const input of document.querySelectorAll('#when,#duration,input[name="side"],#permit,#temporary'))input.oninput=change;
  $('confirmed').oninput=update;
  await edition($('version').value,params.get('pole'));
  if(params.has('edition')&&params.get('edition')!==$('version').value)status(t('Requested edition unavailable. Showing the latest saved edition.','Édition demandée indisponible. Dernière édition enregistrée affichée.'));
}
start().catch(fail);
