"""Everything on one page: deals, the quarter, coaching, what buyers say, and the calls themselves. No outside requests."""
import json, os
from datetime import timedelta


def write(C, b, out, days):
    lo, hi, G, undated, won = C.forecast(b, type("a", (), {"by": None}))
    since = str(C.today() - timedelta(days))
    of = {}
    for d in b.deals.values():
        if C.OPEN(d):
            s = C.state(b, d)
            of[d["id"]] = dict(s, bucket=C.bucket(b, s))
    used = {x["call"] for s in of.values() for x in s["facts"].values()} | {c for s in of.values() for c in s["calls"]}
    calls = {}
    for i, c in b.calls.items():
        if C.ids_day(c) >= since or i in used:
            n = b.notes.get(i) or {}
            S = C.sides(c)
            calls[i] = {"title": c["title"], "on": C.ids_day(c), "m": C.measure(c), "people": c["people"], "note": n, "deal": b.deals.get(n.get("deal"), {}).get("name"), "turns": [[C.clock(x["t"]), x["who"], S.get(x["who"]), x["text"]] for x in c["turns"]]}
    now = C.coach(b, C.today() - timedelta(30), None)
    team = [{"name": w, "calls": len(r["calls"]), "talk": C.mean(r["talk"]), "mono": C.mean(r["monologue"]), "asked": C.mean(r["per_hour"]), "next": [sum(r["next"]), len(r["next"])], "scores": {k: [C.mean([x[0] for x in v]) / 2, len(v), min(v, key=lambda x: x[0])[1]] for k, v in r["scores"].items()}} for w, r in now.items()]
    topics = {}
    for i, n in b.notes.items():
        if i in calls:
            for x in n["topics"]:
                if x["side"] == "them":
                    t = topics.setdefault(x["type"] + C.norm(x["about"]), {"type": x["type"], "about": x["about"], "said": []})
                    t["said"].append({"call": i, "line": x["line"], "quote": x["quote"], "who": x["who_said"], "handled": x.get("handled")})
    data = {"name": b.cfg["name"], "cur": b.cur, "today": str(C.today()), "hi": str(hi), "deals": list(of.values()), "calls": calls, "team": team, "card": b.card, "fields": b.fields, "topics": sorted(topics.values(), key=lambda t: -len({x["call"] for x in t["said"]})),
            "won": [len(won), sum(d.get("amount") or 0 for d in won)], "undated": [s["deal"]["id"] for s in undated], "buckets": {k: [s["deal"]["id"] for s in v] for k, v in G.items()}, "names": C.BUCKETS}
    here = os.path.dirname(os.path.abspath(__file__))
    css = open(os.path.join(here, "look.css"), encoding="utf-8").read()
    j = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    esc = str(b.cfg["name"]).replace("&", "&amp;").replace("<", "&lt;")
    h = HTML.replace("%TITLE%", esc).replace("%CSS%", css + CSS).replace("%JS%", JS.replace("%DATA%", j))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(h)
    return len(h.encode())


HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%TITLE%</title><style>%CSS%</style></head>
<body><header class="band"><h1 id="head"></h1><p class="by" id="sub"></p></header><nav id="nav" aria-label="Pages"></nav><main id="main"></main><script>%JS%</script></body></html>
"""

CSS = """
.band{background:var(--night)}.band .by{margin:10px 0 0;font-size:17px}
nav{display:flex;gap:4px;padding:0 max(16px,(100% - 1200px)/2);border-bottom:1px solid var(--line);overflow-x:auto;position:sticky;top:0;background:var(--bg);z-index:2}
nav a{padding:14px 13px;color:var(--dim);text-decoration:none;font-weight:550;border-bottom:2px solid transparent;white-space:nowrap}nav a[aria-current]{color:var(--ink);border-color:var(--ink)}
main{max-width:1232px;margin:0 auto;padding:30px 16px 90px}main h2{margin:38px 0 12px}main h2:first-child{margin-top:0}
.sum{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);border-radius:var(--r);overflow:hidden}.sum div{background:var(--raise);padding:18px 20px}.sum b{display:block;font:500 34px/1.1 var(--display)}.sum span{color:var(--dim)}
.row{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,2fr) 125px;gap:6px 28px;padding:17px 0;border-bottom:1px solid var(--line);align-items:start}.row p{margin:0}.row a.t{font-weight:600;color:inherit;text-decoration-color:var(--edge);text-underline-offset:3px}.dim{color:var(--dim)}.num{text-align:right;font-variant-numeric:tabular-nums}
ul.w{margin:0;padding:0;list-style:none}ul.w li{padding:2px 0}ul.w li.a{color:var(--dim)}
.pips{display:inline-flex;gap:3px;vertical-align:.08em;margin-right:8px}.pips i{width:15px;height:6px;border-radius:2px;background:var(--line)}.pips i.b{background:var(--good)}.pips i.o{background:none;box-shadow:inset 0 0 0 1px var(--edge)}
dl.f{margin:0}dl.f>div{display:grid;grid-template-columns:minmax(0,250px) minmax(0,1fr);gap:4px 28px;padding:14px 0;border-bottom:1px solid var(--line)}dl.f dt{color:var(--dim)}dl.f dd{margin:0}
.q{display:block;margin-top:4px;color:var(--dim);text-decoration:none}.q:hover{color:var(--ink);text-decoration:underline}
.tag{font-size:14px;border:1px solid var(--edge);border-radius:4px;padding:1px 6px;margin-left:8px;color:var(--dim);white-space:nowrap}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:11px 14px 11px 0;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--dim);font-weight:500}td.num,th.num{text-align:right}.scroll{overflow-x:auto}
.turn{display:grid;grid-template-columns:44px 130px minmax(0,72ch);gap:4px 14px;padding:7px 10px;margin:0 -10px;border-radius:5px;scroll-margin-top:90px}.turn small{color:var(--dim);font-variant-numeric:tabular-nums;font-size:14px;padding-top:2px}.turn b{font-weight:600}.turn.us b{color:var(--dim);font-weight:500}.turn:target,.turn.on{background:color-mix(in srgb,var(--ember) 17%,transparent)}
.empty{color:var(--dim);max-width:60ch}
@media(max-width:760px){.row{grid-template-columns:minmax(0,1fr) auto}.row>:nth-child(2){grid-column:1/-1;order:3}dl.f>div{grid-template-columns:1fr}.turn{grid-template-columns:44px 1fr}.turn p{grid-column:1/-1}.band{padding-right:16px}}
.turn p{margin:0}
"""

JS = r"""
const D=%DATA%,$=i=>document.getElementById(i),E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt()+';');
const M=(v,c)=>{if(v==null)return'';try{return new Intl.NumberFormat(undefined,{style:'currency',currency:c||D.cur,maximumFractionDigits:0}).format(v)}catch(e){return v+' '+(c||D.cur)}};
const day=s=>s?new Date(s+'T12:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:s.slice(0,4)==D.today.slice(0,4)?undefined:'numeric'}):'';
const by=Object.fromEntries(D.deals.map(s=>[s.deal.id,s])),n1=(n,w)=>n+' '+w+(n==1?'':'s'),pc=v=>v==null?'':Math.round(v*100)+'%',U=encodeURIComponent;
const sum=L=>{const t={};L.forEach(i=>{const d=by[i].deal;if(d.amount!=null)t[d.currency||D.cur]=(t[d.currency||D.cur]||0)+d.amount});return Object.entries(t).map(([c,v])=>M(v,c)).join(' + ')||(L.length?'No amount':M(0))};
const cite=x=>`<a class="q" href="#call/${U(x.call)}/${x.line}">“${E(x.quote)}” ${E(x.who_said||x.who)}${D.calls[x.call]?', '+day(D.calls[x.call].on):''}</a>`;
const pips=s=>`<span class="pips" title="${s.said.length} of ${Object.keys(D.fields).length} told to us by the buyer">${Object.keys(D.fields).map(f=>`<i class="${s.said.includes(f)?'b':s.ours.includes(f)?'o':''}"></i>`).join('')}</span>`;
const P={
deals(){const L=[...D.deals].sort((a,b)=>b.risks.filter(r=>r.level==2).length-a.risks.filter(r=>r.level==2).length||(b.deal.amount||0)-(a.deal.amount||0)),bad=L.filter(s=>s.risks.some(r=>r.level==2)).length;
 return[bad?n1(bad,'deal')+(bad==1?' needs':' need')+' you':'Nothing is on fire',`${n1(L.length,'open deal')}, ${n1(Object.keys(D.calls).length,'call')}`,
 `<h2>To ${day(D.hi)}, by what buyers have said</h2><div class="sum">${Object.entries(D.names).filter(([k])=>k!='no calls'||D.buckets[k].length).map(([k,v])=>`<div><b>${E(sum(D.buckets[k]))}</b><span>${v}, ${n1(D.buckets[k].length,'deal')}</span></div>`).join('')}${D.won[0]?`<div><b>${M(D.won[1])}</b><span>Already won</span></div>`:''}</div>${D.undated.length?`<p class="dim">Not counted, no close date: ${D.undated.map(i=>E(by[i].deal.name)).join(', ')}</p>`:''}
 <h2>Open deals, the worst first</h2>${L.map(s=>{const d=s.deal;return`<div class="row"><p><a class="t" href="#deal/${U(d.id)}">${E(d.name)}</a><br><span class="dim">${E([d.stage,d.owner].filter(Boolean).join(', '))}</span></p><div><ul class="w">${s.risks.slice(0,3).map(r=>`<li class="${r.level==2?'need':'a'}">${E(r.what)}</li>`).join('')||'<li class="a">Nothing wrong that the calls show</li>'}</ul><p style="margin-top:7px">${pips(s)}<span class="dim">${E(D.names[s.bucket])}</span></p></div><p class="num">${E(M(d.amount,d.currency))}<br><span class="dim">${d.close?day(d.close):'No date'}</span></p></div>`}).join('')||'<p class="empty">No deals yet. They appear as calls are read.</p>'}`]},
deal(i){const s=by[i];if(!s)return P.deals();const d=s.deal;return[d.name,[M(d.amount,d.currency),d.stage,d.close&&'closes '+day(d.close),d.owner].filter(Boolean).join(', '),
 `${s.risks.length?`<h2>Wrong with it</h2><ul class="w">${s.risks.map(r=>`<li><span class="${r.level==2?'need':''}">${E(r.what)}</span>${r.quote?cite(r):''}</li>`).join('')}</ul>`:''}
 <h2>What the buyer has told us</h2><dl class="f">${Object.entries(D.fields).map(([f,h])=>{const x=s.facts[f];return`<div><dt>${E(h)}</dt><dd>${x?E(x.value)+(x.side=='them'?'':'<span class="tag">Only we said this</span>')+cite(x):'<span class="dim">Not known</span>'}</dd></div>`}).join('')}</dl>
 <h2>Next steps</h2><ul class="w">${s.steps.filter(x=>x.call==s.calls.at(-1)).map(x=>`<li><span class="${x.late?'need':''}">${x.who=='us'?'We':'They'}: ${E(x.what)}${x.due?', '+day(x.due):', no date'}${x.done?' (done)':''}</span>${cite(x)}</li>`).join('')||'<li class="dim">None agreed on the last call</li>'}</ul>
 <h2>Heard from</h2><p>${Object.entries(s.buyers).map(([k,v])=>E(k)+' <span class="dim">'+day(v)+'</span>').join(', ')||'Nobody yet'}</p>
 <h2>Calls</h2>${list(s.calls.slice().reverse())}`]},
coaching(){const K=Object.keys(D.card).filter(k=>D.team.some(t=>t.scores[k]));return['Coaching','The last 30 days',D.team.length?`<div class="scroll"><table><thead><tr><th></th>${D.team.map(t=>`<th class="num">${E(t.name)}</th>`).join('')}</tr></thead><tbody>
 <tr><td>Calls</td>${D.team.map(t=>`<td class="num">${t.calls}</td>`).join('')}</tr><tr><td>Share of the talking</td>${D.team.map(t=>`<td class="num">${pc(t.talk)}</td>`).join('')}</tr><tr><td>Longest stretch without a pause</td>${D.team.map(t=>`<td class="num">${t.mono==null?'':Math.floor(t.mono/60)+':'+String(Math.round(t.mono%60)).padStart(2,0)}</td>`).join('')}</tr><tr><td>Questions asked an hour</td>${D.team.map(t=>`<td class="num">${t.asked==null?'':Math.round(t.asked)}</td>`).join('')}</tr><tr><td>Ended with a dated next step</td>${D.team.map(t=>`<td class="num">${t.next[1]?t.next[0]+' of '+t.next[1]:''}</td>`).join('')}</tr>
 ${K.map(k=>`<tr><td>${E(D.card[k])}</td>${D.team.map(t=>{const v=t.scores[k];return`<td class="num">${v?`<a href="#call/${U(v[2])}" style="color:inherit" title="Its weakest call">${v[1]<3?["Didn’t","Partly","Did"][Math.round(v[0]*2)]:pc(v[0])}</a>`:''}</td>`}).join('')}</tr>`).join('')}</tbody></table></div><p class="dim">Fewer than three calls is too few to call anything a pattern.</p>`:'<p class="empty">No calls in the last 30 days.</p>']},
buyers(){return['What buyers say','Counted once for each call',D.topics.map(t=>{const c=new Set(t.said.map(x=>x.call)).size,l=t.said.filter(x=>x.handled===false).length;return`<div class="row"><p><b>${E(t.about)}</b><br><span class="dim">${E(t.type)}</span></p><div>${t.said.slice(0,4).map(cite).join('')}</div><p class="num">${n1(c,'call')}${l?`<br><span class="need">${l} unanswered</span>`:''}</p></div>`}).join('')||'<p class="empty">Nothing noted yet.</p>']},
calls(){return['Calls',n1(Object.keys(D.calls).length,'call'),list(Object.keys(D.calls).sort((a,b)=>D.calls[b].on<D.calls[a].on?-1:1))]},
call(i,l){const c=D.calls[i];if(!c)return P.calls();const n=c.note||{},x=(n.scores||[]);return[c.title,[day(c.on),c.m.minutes+' min',c.deal,c.m.talk!=null&&'we talked '+pc(c.m.talk)+' of the time'].filter(Boolean).join(', '),
 `${n.summary?`<p style="max-width:72ch;margin-top:0">${E(n.summary)}</p>`:'<p class="empty">Not read yet.</p>'}${x.length?`<h2>How it went</h2><dl class="f">${x.map(q=>`<div><dt>${E(D.card[q.key]||q.key)}</dt><dd><b>${['Didn’t','Partly','Did'][q.score]}.</b> ${E(q.why)}${q.quote?cite({...q,call:i}):''}</dd></div>`).join('')}</dl>`:''}
 <h2>What was said</h2>${c.turns.map((t,k)=>`<div class="turn ${t[2]||''}${k+1==l?' on':''}" id="l${k+1}"><small>${t[0]||k+1}</small><b>${E(t[1])}</b><p>${E(t[3])}</p></div>`).join('')}`]}};
function list(L){return L.map(i=>{const c=D.calls[i];return c?`<div class="row"><p><a class="t" href="#call/${U(i)}">${E(c.title)}</a><br><span class="dim">${day(c.on)}${c.deal?', '+E(c.deal):''}</span></p><p>${E((c.note||{}).summary||'Not read yet')}</p><p class="num dim">${c.m.minutes} min</p></div>`:''}).join('')||'<p class="empty">No calls yet.</p>'}
function go(){let[p,a,l]=location.hash.slice(1).split('/').map(decodeURIComponent);if(!P[p])p='deals';const[h,s,b]=P[p](a,l);$('head').textContent=h;$('sub').textContent=s;$('main').innerHTML=b;const t={deal:'deals',call:'calls'}[p]||p;
$('nav').innerHTML=[['deals','Deals'],['coaching','Coaching'],['buyers','What buyers say'],['calls','Calls']].map(([k,v])=>`<a href="#${k}"${k==t?' aria-current="page"':''}>${v}</a>`).join('');const o=l&&$('l'+l);o?o.scrollIntoView({block:'center'}):scrollTo(0,0)}
addEventListener('hashchange',go);go();
"""
