let D=null;
const $=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';');
const M=(v,c)=>{if(v==null)return'';try{return new Intl.NumberFormat(undefined,{style:'currency',currency:c||D.cur,maximumFractionDigits:0}).format(v)}catch(e){return v+' '+(c||D.cur)}};
const day=s=>s?new Date(s+'T12:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:s.slice(0,4)==D.today.slice(0,4)?undefined:'numeric'}):'';
const dates=s=>String(s).replace(/\b\d{4}-\d\d-\d\d\b/g,day);
let by={};
const n1=(n,w)=>n+' '+w+(n==1?'':'s'),pc=v=>v==null?'':Math.round(v*100)+'%',U=encodeURIComponent;
const sum=L=>{const t={};L.forEach(i=>{const d=by[i].deal;if(d.amount!=null)t[d.currency||D.cur]=(t[d.currency||D.cur]||0)+d.amount});return Object.entries(t).map(([c,v])=>M(v,c)).join(' + ')||(L.length?'No amount':M(0))};
const cite=x=>`<a class="q" href="#call--${U(x.call)}--${x.line}">“${E(x.quote)}” ${E(x.who_said||x.who)}${D.calls[x.call]?', '+day(D.calls[x.call].on):''}</a>`;
const pips=s=>`<span class="pips" title="${s.said.length} of ${Object.keys(D.fields).length} told to us by the buyer">${Object.keys(D.fields).map(f=>`<i class="${s.said.includes(f)?'b':s.ours.includes(f)?'o':''}"></i>`).join('')}</span>`;
const P={
deals(){const L=[...D.deals].sort((a,b)=>b.risks.filter(r=>r.level==2).length-a.risks.filter(r=>r.level==2).length||(b.deal.amount||0)-(a.deal.amount||0)),bad=L.filter(s=>s.risks.some(r=>r.level==2)).length;
 return[bad?n1(bad,'deal')+(bad==1?' needs':' need')+' you':'Nothing is on fire',`${n1(L.length,'open deal')}, ${n1(Object.keys(D.calls).length,'call')}`,
 `<h2>To ${day(D.hi)}, by what buyers have said</h2><div class="sum">${Object.entries(D.names).filter(([k])=>k!='no calls'||D.buckets[k].length).map(([k,v])=>`<div><b>${E(sum(D.buckets[k]))}</b><span>${v}, ${n1(D.buckets[k].length,'deal')}</span></div>`).join('')}${D.won[0]?`<div><b>${M(D.won[1])}</b><span>Already won</span></div>`:''}</div>${D.undated.length?`<p class="dim">Not counted, no close date: ${D.undated.map(i=>E(by[i].deal.name)).join(', ')}</p>`:''}
 <h2>Open deals, the worst first</h2>${L.map(s=>{const d=s.deal;return`<div class="row"><p><a class="t" href="#deal--${U(d.id)}">${E(d.name)}</a><br><span class="dim">${E([d.stage,d.owner].filter(Boolean).join(', '))}</span></p><div><ul class="w">${s.risks.slice(0,3).map(r=>`<li class="${r.level==2?'need':'a'}">${E(dates(r.what))}</li>`).join('')||'<li class="a">Nothing wrong that the calls show</li>'}</ul><p style="margin-top:7px">${pips(s)}<span class="dim">${E(D.names[s.bucket])}</span></p></div><p class="num">${E(M(d.amount,d.currency))}<br><span class="dim">${d.close?day(d.close):'No date'}</span></p></div>`}).join('')||'<p class="empty">No deals yet. They appear as calls are read.</p>'}`]},
deal(i){const s=by[i];if(!s)return P.deals();const d=s.deal;return[d.name,[M(d.amount,d.currency),d.stage,d.close&&'closes '+day(d.close),d.owner].filter(Boolean).join(', '),
 `${editor(d)}${s.risks.length?`<h2>Wrong with it</h2><ul class="w">${s.risks.map(r=>`<li><span class="${r.level==2?'need':''}">${E(dates(r.what))}</span>${r.quote?cite(r):''}</li>`).join('')}</ul>`:''}
 <h2>What the buyer has told us</h2><dl class="f">${Object.entries(D.fields).map(([f,h])=>{const x=s.facts[f];return`<div><dt>${E(h)}</dt><dd>${x?E(x.value)+(x.side=='them'?'':'<span class="tag">Only we said this</span>')+cite(x):'<span class="dim">Not known</span>'}</dd></div>`}).join('')}</dl>
 <h2>Next steps</h2><ul class="w">${s.steps.filter(x=>x.call==s.calls.at(-1)).map(x=>`<li><span class="${x.late?'need':''}">${x.who=='us'?'We':'They'}: ${E(x.what)}${x.due?', '+day(x.due):', no date'}${x.done?' (done)':''}</span>${x.done?'':ticker(x)}${cite(x)}</li>`).join('')||'<li class="dim">None agreed on the last call</li>'}</ul>
 <h2>Heard from</h2><p>${Object.entries(s.buyers).map(([k,v])=>E(k)+' <span class="dim">'+day(v)+'</span>').join(', ')||'Nobody yet'}</p>
 <h2>Calls</h2>${list(s.calls.slice().reverse())}`]},
coaching(){const K=Object.keys(D.card).filter(k=>D.team.some(t=>t.scores[k]));return['Coaching','The last 30 days',D.team.length?`<div class="scroll"><table><thead><tr><th></th>${D.team.map(t=>`<th class="num">${E(t.name)}</th>`).join('')}</tr></thead><tbody>
 <tr><td>Calls</td>${D.team.map(t=>`<td class="num">${t.calls}</td>`).join('')}</tr><tr><td>Share of the talking</td>${D.team.map(t=>`<td class="num">${pc(t.talk)}</td>`).join('')}</tr><tr><td>Longest stretch without a pause</td>${D.team.map(t=>`<td class="num">${t.mono==null?'':Math.floor(t.mono/60)+':'+String(Math.round(t.mono%60)).padStart(2,0)}</td>`).join('')}</tr><tr><td>Questions asked an hour</td>${D.team.map(t=>`<td class="num">${t.asked==null?'':Math.round(t.asked)}</td>`).join('')}</tr><tr><td>Ended with a dated next step</td>${D.team.map(t=>`<td class="num">${t.next[1]?t.next[0]+' of '+t.next[1]:''}</td>`).join('')}</tr>
 ${K.map(k=>`<tr><td>${E(D.card[k])}</td>${D.team.map(t=>{const v=t.scores[k];return`<td class="num">${v?`<a href="#call--${U(v[2])}" style="color:inherit" title="Its weakest call">${v[1]<3?["Didn’t","Partly","Did"][Math.round(v[0]*2)]:pc(v[0])}</a>`:''}</td>`}).join('')}</tr>`).join('')}</tbody></table></div><p class="dim">Fewer than three calls is too few to call anything a pattern.</p>`:'<p class="empty">No calls in the last 30 days.</p>']},
buyers(){return['What buyers say','Counted once for each call',D.topics.map(t=>{const c=new Set(t.said.map(x=>x.call)).size,l=t.said.filter(x=>x.handled===false).length;return`<div class="row"><p><b>${E(t.about)}</b><br><span class="dim">${E(t.type)}</span></p><div>${t.said.slice(0,4).map(cite).join('')}</div><p class="num">${n1(c,'call')}${l?`<br><span class="need">${l} unanswered</span>`:''}</p></div>`}).join('')||'<p class="empty">Nothing noted yet.</p>']},
calls(){return['Calls',n1(Object.keys(D.calls).length,'call'),list(Object.keys(D.calls).sort((a,b)=>D.calls[b].on<D.calls[a].on?-1:1))]},
call(i,l){const c=D.calls[i];if(!c)return P.calls();const n=c.note||{},x=(n.scores||[]);return[c.title,[day(c.on),c.m.minutes+' min',c.deal,c.m.talk!=null&&'we talked '+pc(c.m.talk)+' of the time'].filter(Boolean).join(', '),
 `${n.summary?`<p style="max-width:72ch;margin-top:0">${E(n.summary)}</p>`:'<p class="empty">Not read yet.</p>'}${x.length?`<h2>How it went</h2><dl class="f">${x.map(q=>`<div><dt>${E(D.card[q.key]||q.key)}</dt><dd><b>${['Didn’t','Partly','Did'][q.score]}.</b> ${E(q.why)}${q.quote?cite({...q,call:i}):''}</dd></div>`).join('')}</dl>`:''}
 <h2>What was said</h2>${c.cut?`<p class="dim">Only the parts that are quoted, to keep this page light. Ask Claude for the rest of its ${c.cut} lines.</p>`:turns(i).length?'':'<p class="empty">'+(missing[i]||'Fetching the transcript.')+'</p>'}${turns(i).map((t,k)=>`<div class="turn ${t[2]||''}${(t[4]||k+1)==l?' on':''}" id="l${t[4]||k+1}"><small>${t[0]||t[4]||k+1}</small><b>${E(t[1])}</b><p>${E(t[3])}</p></div>`).join('')}`]}};
function list(L){return L.map(i=>{const c=D.calls[i];return c?`<div class="row"><p><a class="t" href="#call--${U(i)}">${E(c.title)}</a><br><span class="dim">${day(c.on)}${c.deal?', '+E(c.deal):''}</span></p><p>${E((c.note||{}).summary||'Not read yet')}</p><p class="num dim">${c.m.minutes} min</p></div>`:''}).join('')||'<p class="empty">No calls yet.</p>'}

const PAGES=[['deals','Deals'],['coaching','Coaching'],['buyers','What buyers say'],['calls','Calls']];
function go(){
  if(!D)return;
  const m=/^([a-z]+)(?:--(.+?))?(?:--(\d+))?$/.exec(decodeURIComponent(location.hash.slice(1)))||[];
  const p=P[m[1]]&&(m[1]!='add'||db)?m[1]:'deals',[h,s,b]=P[p](m[2],m[3]);
  $('head').textContent=h;$('sub').textContent=s+(stale()&&p!='add'?'. As of '+day(D.today):'');$('main').innerHTML=b;
  const t={deal:'deals',call:'calls'}[p]||p;
  $('nav').innerHTML=[...PAGES,...(db?[['add','Add a call']]:[])].map(([k,v])=>`<a href="#${k}"${k==t?' aria-current="page"':''}>${v}</a>`).join('');
  const on=$('nav').querySelector('[aria-current]');$('nav').scrollLeft=on.offsetLeft-60;
  const o=m[3]&&$('l'+m[3]);
  if(o)o.scrollIntoView({block:'center'});else if(at!=location.hash)scrollTo(0,0);
  at=location.hash;
}
let at=null;
addEventListener('hashchange',go);

// ---- the live page: everything comes from its database, and what is changed here waits in "inbox" until Claude picks it up
let db=null;
const waiting=new Map(),missing={},fetched={};
const stale=()=>{const n=new Date();return db&&D.today<[n.getFullYear(),String(n.getMonth()+1).padStart(2,0),String(n.getDate()).padStart(2,0)].join('-')};

function turns(i){
  const c=D.calls[i];
  if(!c.turns&&db&&!fetched[i]){fetched[i]=1;fetchCall(i)}
  return c.turns||[];
}
async function fetchCall(i){
  try{
    const first=await db.doc('calls/'+i).get(),docs=[first];
    if(first.exists)for(let n=2;n<=first.data().of;n++)docs.push(await db.doc('calls/'+i+'--'+n).get());
    const c=JSON.parse(join(docs.map(d=>d.exists?d.data():null))),S=Object.fromEntries(c.people.map(p=>[p.name,p.side]));
    D.calls[i].turns=c.turns.map(x=>[clock(x.t),x.who,S[x.who],x.text]);
  }catch(e){fetched[i]=0;missing[i]='The transcript can’t be reached right now. Open this call again in a moment.'}
  if(location.hash.includes(i)){go();if(missing[i])fetched[i]=0}
}
const clock=t=>{if(t==null)return'';t=Math.floor(t);const p=n=>String(n).padStart(2,0);return t>=3600?`${Math.floor(t/3600)}:${p(Math.floor(t%3600/60))}:${p(t%60)}`:`${Math.floor(t/60)}:${p(t%60)}`};
// a long text is kept in parts; they only count when all of them are from the same writing
function join(parts){
  if(!parts.length||parts.some(p=>!p||p.h!==parts[0].h||p.of!==parts.length))throw new Error('incomplete');
  return parts.map(p=>p.j).join('');
}

function editor(d){
  if(!db)return'';
  const opt=(L,v)=>[...new Set([v||'',...L])].map(x=>`<option value="${E(x)}"${x==(v||'')?' selected':''}>${E(x)||'Not said'}</option>`).join('');
  return`<details class="edit" id="edit"><summary>Change this deal</summary><form data-deal="${E(d.id)}">
<label>Amount<input name="amount" id="f-amount" inputmode="decimal" value="${E(d.amount)}"></label><label>Stage<input name="stage" id="f-stage" value="${E(d.stage)}"></label>
<label>Closes<input name="close" id="f-close" type="date" value="${E(d.close)}"></label><label>The rep calls it<select name="call" id="f-call">${opt(['commit','likely','maybe'],d.call)}</select></label>
<label>Status<select name="status" id="f-status">${opt(['open','won','lost'],d.status||'open')}</select></label><button class="go">Save</button></form></details>`;
}
const ticker=x=>db&&!D.calls[x.call]?.gone?` <button class="tick" data-done="${E(x.call)}" data-line="${x.line}" data-what="${E(x.what)}">Mark done</button>`:'';
P.add=()=>['Add a call','Paste a transcript from any recorder. Claude reads it the next time you ask.',
 `<form class="paste" id="paste"><label>What was the call?<input name="title" id="p-title" required maxlength="120" placeholder="Hartley: pilot review"></label>
<label>When<input name="at" id="p-at" type="date" required></label><label class="wide">The transcript<textarea name="text" id="p-text" rows="12" required placeholder="Alex Reed: Last time this took us four months."></textarea></label><button class="go">Add it</button></form>
${[...waiting.values()].some(w=>w.kind=='call')?`<h2>Waiting for Claude</h2><ul class="w">${[...waiting.values()].filter(w=>w.kind=='call').map(w=>`<li>${E(w.title)}, ${day(w.at)}</li>`).join('')}</ul><p class="dim">In Claude, say “read my new calls”.</p>`:''}`];

function overlay(){ // show what was changed here at once, though the risks and the forecast catch up when Claude does
  for(const w of waiting.values()){
    const s=by[w.deal];
    if(w.kind=='deal'&&s&&w.set)Object.assign(s.deal,w.set);
    if(w.kind=='done')for(const q of D.deals)for(const x of q.steps)if(x.call==w.call&&x.line==w.line&&x.what==w.what){x.done=w.on;x.late=false}
  }
}
let quiet;
function say(t){const o=$('said');o.textContent=t;o.hidden=false;clearTimeout(quiet);quiet=setTimeout(()=>o.hidden=true,6000)}
async function send(w){
  const id='p'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
  try{await db.doc('inbox/'+id).set({k:'inbox',...w});return true}
  catch(e){say(e&&e.code=='resource_exhausted'?'Too many changes at once. Try again in a minute.':'Not saved. Check your connection and that you may edit this page.');return false}
}
const local=()=>{const n=new Date();return[n.getFullYear(),String(n.getMonth()+1).padStart(2,0),String(n.getDate()).padStart(2,0)].join('-')};
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-done]');
  if(!b)return;
  b.disabled=true;
  if(await send({kind:'done',call:b.dataset.done,line:+b.dataset.line,what:b.dataset.what,on:local()}))say('Done. Claude updates the rest the next time you ask it something.');
  else b.disabled=false;
});
document.addEventListener('submit',async e=>{
  e.preventDefault();
  const f=e.target,b=f.querySelector('.go'),v=Object.fromEntries(new FormData(f));
  if(f.dataset.deal){
    const d=by[f.dataset.deal].deal,set={};
    v.amount=v.amount.replace(/[^\d.,-]/g,'').replace(/,(?=\d{3}(\D|$))/g,'');
    if(/^\d{1,3}\.\d{3}$/.test(v.amount))return say('Write the amount like 41000.');
    if(v.amount&&!(Number(v.amount)>=0&&Number(v.amount)<1e13))return say('That amount isn’t a number.');
    v.amount=v.amount===''?null:Number(v.amount);
    for(const k in v){const x=v[k]===''?null:v[k];if(x!==(d[k]??(k=='status'?'open':null)))set[k]=x}
    if(!Object.keys(set).length)return say('Nothing changed.');
    b.disabled=true;
    if(await send({kind:'deal',deal:d.id,set}))say('Saved. Risks and forecast catch up the next time Claude opens this.');
    b.disabled=false;
  }else{
    if(v.text.trim().split(/\s+/).length<8&&v.text.trim().length<60)return say('That is too short to be a transcript.');
    if(new Blob([JSON.stringify(v.text)]).size>230000)return say('That is too long for this page. Give the file to Claude instead.');
    b.disabled=true;
    if(await send({kind:'call',title:v.title.trim(),at:v.at,text:v.text})){f.reset();say('Added. In Claude, say “read my new calls”.')}
    b.disabled=false;
  }
});

async function live(){
  const msg=t=>{if(!D)$('sub').textContent=t};
  db=window.claude&&await window.claude.use('db');
  if(!db)return msg('Sign in to Claude to open this page.');
  const slow=setTimeout(()=>msg('Still trying to reach your calls. Check your connection.'),10000);
  const bad=e=>{clearTimeout(slow);msg(e&&e.code=='revoked'?'You no longer have access to these calls.':'Your calls can’t be opened right now. Ask the owner for edit access, or try again later.')};
  let fresh=null,ready=false;
  const show=()=>{
    if(!fresh||!ready)return;
    const f=document.activeElement;
    if(D&&f&&/INPUT|TEXTAREA|SELECT/.test(f.tagName)){f.addEventListener('blur',()=>setTimeout(show,300),{once:true});return} // never redraw under someone typing
    const typed=[...document.querySelectorAll('#main input,#main textarea,#main select')].map(x=>[x.id,x.value,x.defaultValue]),open=$('edit')?.open;
    const old=D;D=JSON.parse(fresh);by=Object.fromEntries(D.deals.map(s=>[s.deal.id,s]));
    if(old)for(const i in D.calls){const o=old.calls[i];if(o?.turns&&o.rev==D.calls[i].rev)D.calls[i].turns=o.turns;else fetched[i]=0}
    document.title=D.name;overlay();clearTimeout(slow);go();
    if(open&&$('edit'))$('edit').open=true;
    for(const[i,v]of typed.filter(x=>x[2]!==undefined&&x[1]!==x[2]))if($(i))$(i).value=v;
  };
  db.collection('view').onSnapshot(sn=>{
    const docs=Object.fromEntries(sn.docs.map(d=>[d.id,d.data()])),n=docs.main?.of;
    if(!n){if(!sn.metadata.fromCache){clearTimeout(slow);msg('Nothing here yet. Ask Claude to finish setting it up.')}return}
    try{const t=join(Array.from({length:n},(_,i)=>docs[i?'main--'+(i+1):'main']));if(t!==fresh){fresh=t;show()}}catch(e){} // the other parts are on their way
  },bad);
  db.collection('inbox').onSnapshot(sn=>{
    waiting.clear();
    for(const d of sn.docs)waiting.set(d.id,d.data());
    ready=true;show();
  },bad);
}
if(window.CALLS){D=window.CALLS;by=Object.fromEntries(D.deals.map(s=>[s.deal.id,s]));go()}else live();
