"""The page in a real browser, against a stand-in for its database. Needs node and Playwright with its Chromium; without them these are skipped.
The last class needs neither."""
import json, os, re, shutil, subprocess, sys, unittest
from test_calls import NOTE, ROOT, TALK, Base, C, read
import cloud

NODE = shutil.which("node")
SERVE = r"""
const{chromium}=require('playwright');
chromium.launchServer().then(s=>{console.log(s.wsEndpoint());process.stdin.resume();process.stdin.on('end',()=>s.close().then(()=>process.exit()))},e=>{console.log('no '+e);process.exit(1)});
"""
# what db.collection().onSnapshot and db.doc().get/set do, in memory. `mode` makes it fail the ways a connection fails
STAND_IN = r"""({docs,mode,latency})=>{
  if(mode=='none')return;
  const S=new Map(Object.entries(docs)),L=[],wait=ms=>new Promise(r=>setTimeout(r,ms)),copy=x=>JSON.parse(JSON.stringify(x));
  Object.assign(window,{mode,S,sent:[]});
  const snap=c=>({docs:[...S].filter(([p])=>p.startsWith(c+'/')).map(([p,d])=>({id:p.split('/')[1],data:()=>copy(d)})),metadata:{fromCache:false}});
  window.fire=c=>L.filter(l=>l.c==c).forEach(l=>l.f(snap(c)));
  window.lose=code=>L.forEach(l=>l.e({code}));
  const db={collection:c=>({onSnapshot(f,e){L.push({c,f,e});setTimeout(()=>f(snap(c)),5)}}),doc:p=>({
    async get(){if(window.mode=='hang')return new Promise(()=>{});if(window.mode=='offline')throw{code:'unavailable'};return{exists:S.has(p),data:()=>copy(S.get(p))}},
    async set(d){sent.push([p,d]);if(window.mode=='hang')return new Promise(()=>{});if(window.mode=='offline')throw{code:'unavailable'};
      S.set(p,copy(d));setTimeout(()=>fire(p.split('/')[0]),1);await wait(latency||30)}})};
  window.claude={use:async n=>{if(n!='db')throw new Error(n);if(mode=='refused')throw new Error('no');if(mode=='never')return new Promise(()=>{});return db}};
}"""
DRIVE = r"""
const{chromium}=require('playwright'),q=JSON.parse(require('fs').readFileSync(0,'utf8'));
(async()=>{
  const b=await chromium.connect(process.argv[1]),c=await b.newContext({viewport:{width:q.width,height:900},colorScheme:q.scheme||'light',locale:'en-US',timezoneId:'UTC'}),p=await c.newPage(),errors=[],until=ms=>p.waitForTimeout(ms);
  p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(4000);
  await p.clock.install({time:new Date('2026-12-22T12:00:00Z')});
  if(!q.file)await p.addInitScript('('+q.standin+')('+JSON.stringify({docs:q.docs,mode:q.mode,latency:q.latency}).replace(/</g,'\\u003c')+')');
  const url=q.url+(q.at?'#'+q.at:'');
  await p.goto(url);await until(120);
  const to=async h=>{await p.evaluate(h=>{location.hash=h},h);await until(60)},text=s=>p.locator(s||'main').innerText(),toast=()=>p.evaluate(()=>{const o=document.getElementById('said');return o.hidden?'':o.textContent}),sub=()=>text('#sub');
  const out=await(new(Object.getPrototypeOf(async()=>{}).constructor)('p','to','text','toast','sub','until','url',q.steps))(p,to,text,toast,sub,until,url);
  await c.close();await b.close();
  process.stdout.write(JSON.stringify({out,errors}));process.exit();
})().catch(e=>{console.error(e);process.exit(1)});
"""
EVIL = "\"'><img src=x onerror=alert(1)>"
PASTE = "Alex Reed: Last time this took us four months to do.\nSam Ortiz: I understand, and what did it cost you then?"
SENT = "await p.clock.fastForward(10100);await until(150);"  # a tick can be undone for ten seconds, and is sent then
FILL = "await p.fill('#p-title','One');await p.fill('#p-at','2026-12-21');await p.fill('#p-text',%s);" % json.dumps(PASTE)


class Page(Base):
    @classmethod
    def setUpClass(cls):
        if not NODE:
            raise unittest.SkipTest("node isn't here")
        cls.server = subprocess.Popen([NODE, "-e", SERVE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
        cls.ws = cls.server.stdout.readline().strip()
        if not cls.ws.startswith("ws"):
            cls.tearDownClass()
            raise unittest.SkipTest("Playwright or its browser isn't here")

    @classmethod
    def tearDownClass(cls):
        cls.server.stdin.close()
        cls.server.stdout.close()
        cls.server.wait(20)

    def docs(self, view=None):
        """What the page's database holds. `view` changes what the page is shown."""
        self.ok("cloud", "out", "--slug", "s1")
        out, D = os.path.join(self.d, "out"), {}
        for f in os.listdir(out):
            D[f[:-5].replace("__", "/", 1)] = json.loads(read(os.path.join(out, f)))
        if view:
            x = json.loads(D["view/main"]["j"])
            view(x)
            D["view/main"]["j"] = json.dumps(x)
        return D

    def see(self, steps, at="", docs=None, width=1280, **k):
        q = dict(k, steps=steps, at=at, width=width, standin=STAND_IN, docs=docs if docs is not None or k.get("file") else self.docs(), url="file://" + (k.get("file") or os.path.join(ROOT, "app", "index.html")))
        p = subprocess.run([NODE, "-e", DRIVE, self.ws], input=json.dumps(q), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8", timeout=60)
        if p.returncode:
            raise AssertionError(p.stderr[-1500:])
        r = json.loads(p.stdout)
        self.assertEqual(r["errors"], [])
        return r.get("out")

    def book(self):
        self.start()
        self.call = self.one()
        self.ok("deal", "Hartley fleet", "amount=41000", "close=2026-12-30", "stage=Proposal", "owner=Sam Ortiz")
        self.deal = "deal--hartley-fleet"

    # ---- safety
    def test_nothing_in_the_data_can_become_markup(self):
        """Anyone who may edit the page can write its data. Whatever they put in any one place, it is only ever text."""
        self.book()
        self.ok("deal", "Oxbow", "amount=500", "currency=EUR", "status=won", "close=2026-12-20")
        self.ok("target", "100k")
        self.ok("target", "50k", "--for", "Sam Ortiz")
        got = self.see(r"""return p.evaluate(evil=>{
          const whole=JSON.stringify(D),bad=[],pages=['deals','coaching','buyers','calls','add','deal--hartley-fleet','call--'+Object.keys(D.calls)[0]];
          const look=(what)=>{by=Object.assign(Object.create(null),Object.fromEntries(D.deals.map(s=>[s.deal.id,s])));
            for(const h of pages){const m=/^([a-z]+)(?:--(.+))?$/.exec(h);let r;try{r=P[m[1]](m[2])}catch(e){continue}
              const t=document.createElement('template');t.innerHTML=r[2];
              for(const e of t.content.querySelectorAll('*'))if(e.tagName=='IMG'||[...e.attributes].some(a=>/^(on|src)/.test(a.name)))bad.push(h+' '+what)}};
          const walk=(o,path)=>{for(const k of Object.keys(o)){const v=o[k],w=path+'.'+k;
            if(v&&typeof v=='object')walk(v,w);else{o[k]=evil;look(w);o[k]=v}
            if(!Array.isArray(o)&&!/^(deals|calls|buckets|names|fields|card)$/.test(k)){o[evil]=v;look('key beside '+w);delete o[evil]}}};
          D.calls[Object.keys(D.calls)[0]].turns=[['0:01','Dana','them','Hello',1]];D.deals[0].heard=[{on:'2026-12-01',who:'Dana',what:'x',by:'Marco',settles:'y'}];
          const n0=pages.map(h=>{const m=/^([a-z]+)(?:--(.+))?$/.exec(h);return P[m[1]](m[2])[2].length});walk(D,'');
          return[n0.every(n=>n>50),[...new Set(bad)].slice(0,9)]},""" + json.dumps(EVIL) + ")")
        self.assertEqual(got, [True, []])

    def test_a_currency_with_markup_in_it_stays_text(self):
        """0.5.3 printed the "Already won" amount as it came, currency and all."""
        self.book()
        self.ok("deal", "Oxbow", "amount=500", "status=won", "close=2026-12-20")

        def view(x):
            x["cur"] = EVIL
            x["won"][2:3] = [{EVIL: 500}]
        self.assertEqual(self.see("return[await p.locator('main img').count(),(await text('.sum')).includes('<img')]", docs=self.docs(view)), [0, True])

    # ---- what people type
    def test_an_amount_is_read_as_calls_py_reads_it_or_refused(self):
        """41k was saved as 41, "4 or 5" as 45, and "abc" took the amount away. All three said Saved."""
        self.book()
        sure = ["41k", "41K", "1.2m", "12.5k", "41000", "41,000", "41 000", "41'000", "$41,000", "41000.50", "41000 USD", "0", "41.000", "41.000,50", "41,5", "4 or 5", "-500", "abc", "1e6", "99999999999999", "41 000 000", "12345.678", "1234.5", "1,23"]
        want = []
        for v in sure:
            try:
                want.append(C.deal_value("amount", v))
            except C.Oops:
                want.append("refused")
        words = {"41 monthly": 41, "41 kr": 41, "41 k": 41000, "41k/yr": 41000, "2 million": 2000000, "41keur": 41000, "3 crore": "refused"}  # a letter only counts when the word ends there
        got = self.see("return p.evaluate(L=>L.map(v=>{const a=amount(v);return a===undefined?'refused':a})," + json.dumps(sure + list(words)) + ")")
        self.assertEqual(dict(zip(sure, got)), dict(zip(sure, want)))
        self.assertEqual(got[len(sure):], list(words.values()))
        self.assertEqual(self.see("""await p.click('summary');const r=[];
          for(const v of['4 or 5','abc','41k']){await p.fill('#f-amount',v);await p.click('.edit .go');await until(150);r.push([await p.inputValue('#f-amount'),(await text('.err')).includes('isn’t an amount'),await p.evaluate(()=>sent.map(x=>x[1].set.amount))])}
          return r""", self.deal), [["4 or 5", True, []], ["abc", True, []], ["41000", False, []]])  # 41k is what it already was
        self.assertEqual(self.see("await p.click('summary');await p.fill('#f-amount','42k');await p.click('.edit .go');await until(150);return[await p.evaluate(()=>sent[0][1].set),await toast()]", self.deal),
                         [{"amount": 42000}, "Saved. Risks and forecast catch up the next time Claude opens this."])
        self.assertEqual(self.see("await p.click('summary');await p.fill('#f-amount','');await p.click('.edit .go');await until(150);return p.evaluate(()=>sent[0][1].set)", self.deal), {"amount": None})

    def test_what_is_typed_outlives_another_tab_and_a_reload(self):
        self.book()
        got = self.see(FILL + """const r=[];await p.click('nav a >> text=Calls');await until(60);await p.click('nav a >> text=Add a call');await until(60);r.push(await p.inputValue('#p-text'));
          let asked=0;p.on('dialog',d=>{asked++;d.accept()});await p.reload();await until(150);r.push(asked,await p.inputValue('#p-text'),await p.inputValue('#p-title'));
          await to(%s);await p.click('summary');await p.fill('#f-stage','Legal');await p.selectOption('#f-call','likely');await to('deals');await to(%s);
          r.push(await p.inputValue('#f-stage'),await p.inputValue('#f-call'),(await text('.unsaved')).includes('Not saved yet'));
          await p.click('[data-undo]');await to('add');await p.click('[data-undo]');await p.reload();r.push(asked);return r""" % (json.dumps(self.deal), json.dumps(self.deal)), "add")
        self.assertEqual(got, [PASTE, 1, PASTE, "One", "Legal", "likely", True, 1])

    def test_a_call_is_added_once(self):
        """The database shows a write before it confirms it. The page drew itself again in between, with the old text and a live button."""
        self.book()
        got = self.see(FILL + "await p.click('.go');await until(60);const during=await p.inputValue('#p-text');await p.click('.go',{force:true});await until(500);return[during,await p.inputValue('#p-text'),await p.evaluate(()=>[sent.length,Object.keys(drafts).length]),await toast(),(await text('#wait')).includes('One')]", "add", latency=300)
        self.assertEqual(got, [PASTE, "", [1, 0], "Added. In Claude, say “read my new calls”.", True])
        self.assertIn("already waiting", self.see(FILL + "await p.click('.go');await until(120);" + FILL + "await p.click('.go');await until(120);return text('.err')", "add"))

    def test_no_answer_is_said_and_trying_again_files_it_once(self):
        self.book()
        got = self.see(FILL + """await p.evaluate(()=>{mode='hang'});await p.click('.go');await until(50);await p.clock.fastForward(21000);await until(50);const r=[await toast(),await p.inputValue('#p-text')];
          await p.evaluate(()=>{mode='ok'});await p.click('.go');await until(150);return[...r,await p.inputValue('#p-text'),await p.evaluate(()=>new Set(sent.map(x=>x[0])).size+' of '+sent.length)]""", "add")
        self.assertIn("No answer yet", got[0])
        self.assertEqual(got[1:], [PASTE, "", "1 of 2"])

    def test_news_from_elsewhere_leaves_a_changed_list_alone(self):
        self.book()
        self.assertEqual(self.see("await p.click('summary');await p.selectOption('#f-call','maybe');await p.evaluate(()=>{document.activeElement.blur();S.set('inbox/z',{k:'inbox',kind:'call',title:'Other',at:'2026-12-01',text:'x'});fire('inbox')});await until(400);return[await p.inputValue('#f-call'),await p.evaluate(()=>waiting.size)]", self.deal), ["maybe", 1])

    # ---- what it says
    def test_a_deal_won_here_waits_for_claude(self):
        self.book()
        self.ok("deal", "Oxbow", "amount=500", "currency=EUR", "status=won", "close=2026-12-20")
        self.ok("target", "100k")
        got = self.see("const r=[await text('h1')];await to(%s);await p.click('summary');await p.selectOption('#f-status','won');await p.click('.edit .go');await until(150);r.push((await sub()).split(',')[0]);await to('deals');return[...r,await text('h1'),await text('.row ul'),await text('.sum'),await text('.aim')]" % json.dumps(self.deal))
        self.assertEqual(got[:4], ["1 deal needs you", "Won", "No open deals", "Won, waiting for Claude"])
        self.assertRegex(" ".join(got[4].split()), r"^€500 \$41,000 Already won, 1 waiting for Claude \$0 Backed by the buyer, 0 deals ")
        self.assertIn("Gap $59,000 to the $100,000 target: $59,000 still to win", got[5])
        self.assertIn("Lost, waiting for Claude", self.see("await p.click('summary');await p.selectOption('#f-status','lost');await p.click('.edit .go');await until(150);await to('deals');return text()", self.deal))

    def test_currencies_are_never_added_up(self):
        self.start()
        for n, a, c in (("A", 5000, "EUR"), ("B", 1000000, "JPY"), ("C", 700, "USD")):
            self.ok("deal", n, f"amount={a}", f"currency={c}", "status=won", "close=2026-12-20")
        self.assertEqual(self.see("return p.locator('.sum div').first().locator('b').allInnerTexts()"), ["€5,000", "¥1,000,000", "$700"])

    def test_a_failed_connection_is_said(self):
        self.book()
        D = self.docs()
        self.assertIn("reload the page", self.see("return sub()", docs=D, mode="refused"))
        self.assertIn("Still trying", self.see("await p.clock.fastForward(11000);return sub()", docs=D, mode="never"))
        self.assertIn("Sign in", self.see("return sub()", docs=D, mode="none"))
        self.assertIn("no longer have access", self.see("await p.evaluate(()=>lose('revoked'));return text('#off')", docs=D))
        self.assertIn("stopped getting updates", self.see("await p.evaluate(()=>lose('unavailable'));return text('#off')", docs=D))
        self.assertIn("offline", self.see("await p.context().setOffline(true);await until(50);const a=await text('#off');await p.context().setOffline(false);await until(50);return a+await p.locator('#off').isVisible()", docs=D))
        got = self.see("await p.evaluate(()=>{mode='hang'});await to(%s);await p.clock.fastForward(21000);await until(50);const a=await text();await p.evaluate(()=>{mode='ok'});await p.click('[data-again]');await until(100);return[a.includes('can’t be reached'),await p.locator('.turn').count()]" % json.dumps("call--" + self.call), docs=D)
        self.assertEqual(got, [True, 3])

    def test_facts_against_and_words_without_a_recording(self):
        """What a newer script may send: a fact that speaks against the deal is a warning, and a change can rest on somebody's word."""
        self.book()

        def view(x):
            x["deals"][0]["facts"]["approver"]["against"] = True
            x["deals"][0]["heard"] = [{"on": "2026-12-20", "who": "Dana Reyes", "what": "Setup is fine now", "by": "Marco", "settles": "setup time"}]
        got = self.see("const s=await text('.row');await to(%s);return[s,await p.locator('.pips i.b').count(),await p.locator('dd .need').innerText(),await text()]" % json.dumps(self.deal), docs=self.docs(view))
        self.assertIn("0 of 9 told to us", got[0])
        self.assertEqual(got[1:3], [0, "Priya Nair, CFO"])
        self.assertRegex(got[3], r"Dana Reyes, Dec\s20: Setup is fine now \(about setup time\)\s+On Marco’s word, no recording")

    def test_a_late_promise_of_an_earlier_call_can_be_ticked_off(self):
        """It is in red with its button, once. Ticked, its warning goes everywhere on the page, and Claude is told which deal."""
        self.book()
        self.ok("deal", "Oxbow", "amount=500", "close=2026-12-30")

        def view(x):
            s = next(s for s in x["deals"] if s["deal"]["id"] == "hartley-fleet")
            o = next(o for o in x["deals"] if o is not s)
            step = {"who": "us", "what": "Send the contract", "due": "2026-12-04", "quote": "I'll send the contract", "who_said": "Sam Ortiz", "line": 4, "call": self.call, "on": "2026-12-01", "late": True}
            s["calls"].append("2026-12-20-later")
            for q in (s, o):  # said once in one breath, for each deal by itself
                q["steps"] = [dict(step, deal=[q["deal"]["id"]])]
                q["risks"] = [{"level": 2, "what": "We owe: Send the contract (due 2026-12-04)", "quote": step["quote"], "who": "Sam Ortiz", "call": self.call, "line": 4}]
        D = self.docs(view)
        got = self.see("""const r=[await text('h1'),await text(),await p.locator('li.need').count()];await p.click('li.need [data-done]');%s
          r.push(await text('#step-0'),await p.locator('ul .need').count(),await p.evaluate(()=>sent[0]));await to('deals');r.push(await text('h1'),await p.locator('ul .need').count());return r""" % SENT, self.deal, docs=D)
        self.assertEqual((got[0], got[2], got[4], got[6], got[7]), ("Hartley fleet", 1, 0, "1 deal needs you", 1))
        self.assertIn("We owe: Send the contract, due Dec\u00a04", got[1])
        self.assertNotIn("Wrong with it", got[1])
        self.assertIn("(done)", got[3])
        self.assertEqual({k: got[5][1][k] for k in ("kind", "deal", "call", "line")}, {"kind": "done", "deal": "hartley-fleet", "call": self.call, "line": 4})

    def test_what_is_ticked_here_is_filed_by_claude(self):
        self.book()
        D = self.docs()
        D.update([self.see("await p.click('[data-done]');" + SENT + "return p.evaluate(()=>sent[0])", self.deal, docs=D)])
        f = os.path.join(self.d, "all.json")
        with open(f, "w", encoding="utf-8") as g:
            json.dump([{"path": k, "data": v, "version": 1} for k, v in D.items()], g)
        self.assertIn("FROM THE PAGE: done: ", self.ok("cloud", "in", f, "--slug", "s1"))

    def test_a_tick_can_be_undone_until_it_is_sent(self):
        self.book()
        got = self.see("""const r=[],n=()=>p.evaluate(()=>sent.length),row=()=>text('#step-0');
          await p.dblclick('[data-done]');await until(100);r.push((await row()).includes('(done) Undo'),await n(),await toast());
          await until(700);await p.click('[data-not]');await until(60);r.push((await row()).includes('Mark done'),await toast());await p.clock.fastForward(20000);await until(60);r.push(await n());
          await p.click('[data-done]');await p.clock.fastForward(5000);await p.evaluate(()=>fire('view'));await until(60);r.push((await row()).includes('Undo'));await p.clock.fastForward(6000);await until(150);r.push((await row()).includes('(done)'),(await row()).includes('Undo'),await n(),await toast());return r""", self.deal)
        self.assertEqual(got, [True, 0, "Marked done. You can undo it for ten seconds.", True, "Undone. It is open again.", 0, True, True, False, 1, "Done. Claude updates the rest the next time you ask it something."])

    def test_a_tick_is_sent_when_the_page_is_left_and_comes_back_if_it_cannot_be(self):
        self.book()
        got = self.see("""const r=[],hide=()=>p.evaluate(()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))});
          await p.evaluate(()=>{mode='offline'});await p.click('[data-done]');await hide();await until(100);r.push((await text('#step-0')).includes('Mark done'),(await toast()).slice(0,9));
          await p.evaluate(()=>{mode='ok'});await p.click('[data-done]');await hide();await until(100);await p.clock.fastForward(11000);await until(60);r.push(await p.evaluate(()=>sent.length),await p.evaluate(()=>waiting.size),await p.evaluate(()=>held.size));return r""", self.deal)
        self.assertEqual(got, [True, "Not saved", 2, 1, 0])

    def test_promises_from_earlier_calls_stay_in_sight(self):
        """One of ours that isn't due yet, or has no date, was on no page once another call came."""
        self.start()
        step = NOTE["next_steps"][0]
        S = [dict({k: v for k, v in step.items() if k != "due"}, what=w, **({"due": d} if d else {})) for w, d in (("Send the contract", "2026-12-04"), ("Send the plan", "2027-01-15"), ("Find a trainer", None), ("Send the invoice", "2027-02-01"), ("Ask the board", None))]
        S[4]["who"] = "them"
        self.one(at="2026-12-01", note=dict(NOTE, next_steps=S))
        self.one(at="2026-12-20", note=dict(NOTE, next_steps=[dict(step, what="Send the invoice", due="2027-02-01")]), talk=TALK + [("Dana Reyes", 50, "And that is all for today.")])
        self.ok("deal", "Hartley fleet", "amount=41000", "close=2027-02-15", "stage=Proposal")
        old = self.ok("deal", "Hartley fleet").split("FROM EARLIER CALLS")[1].split("\n")[0]
        self.assertTrue("Send the plan" in old and "Find a trainer" in old and "invoice" not in old, old)
        for w in (1280, 375):
            got = self.see("""const r=[await p.locator('main ul.far:not(.still) li').allInnerTexts(),await p.locator('.still li').allInnerTexts(),await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)];
              await p.click('.still li:nth-child(2) [data-done]');await until(60);r.push(await text('.still li:nth-child(2)'));%s r.push(await p.evaluate(()=>sent.map(x=>x[1].what)));return r""" % SENT, "deal--hartley-fleet", width=w)
            told = [x for x in got[0] if x.startswith(("We owe: Send", "We: Send"))]
            self.assertEqual([x.split(",")[0] for x in told], ["We owe: Send the contract", "We: Send the invoice"])
            self.assertEqual([re.split("[“\n]", x)[0].strip().replace("\u00a0", " ").replace(" Mark done", "") for x in got[1]], ["We: Send the plan, Jan 15, 2027", "We: Find a trainer, no date"])
            self.assertTrue(got[2])
            self.assertIn("(done)", got[3])
            self.assertEqual(got[4], ["Find a trainer"])

    def test_a_new_close_date_moves_the_sums_at_once(self):
        self.book()
        got = self.see("""const r=[],all=async()=>r.push(await p.locator('.sum b').allInnerTexts(),(await text()).includes('Not counted, no close date: Hartley fleet'));await to('deals');await all();
          for(const v of['2027-02-10','','2026-12-29']){await to(%s);await p.click('summary');await p.fill('#f-close',v);await p.click('.edit .go');await until(150);await to('deals');await all()}return r""" % json.dumps(self.deal))
        self.assertEqual(got[1::2], [False, False, True, False])
        self.assertEqual(["$41,000" in (x or []) for x in got[::2]], [True, False, False, True])

    def test_news_is_shown_once_a_field_has_gone_away(self):
        self.book()
        got = self.see("""await p.focus('#p-title');await p.evaluate(()=>{const m=S.get('view/main'),d=JSON.parse(m.j);d.deals[0].deal.stage='Signed off';S.set('view/main',{...m,h:'x',j:JSON.stringify(d)});fire('view')});
          const a=await p.evaluate(()=>D.deals[0].deal.stage);await to('deals');await p.clock.runFor(400);await until(50);return[a,(await text()).includes('Signed off')]""", "add")
        self.assertEqual(got, ["Proposal", True])

    def test_the_rep_calls_it_and_the_buyer_does_not(self):
        self.book()
        self.ok("deal", "Hartley fleet", "call=commit")
        self.assertIn("Taken on trust, but the rep calls it commit", self.see("return text('.row')"))

    def test_an_empty_book_says_how_to_begin(self):
        self.start()
        got = self.see("return[await text('h1'),await text(),await p.locator('.sum').count()]")
        self.assertEqual((got[0], got[2]), ("No deals yet", 0))
        self.assertIn("Add a call", got[1])

    def test_an_address_that_means_nothing_opens_the_deals(self):
        self.book()
        for h in ("constructor", "%", "deal--constructor", "deal--nope", "toString--x"):
            self.assertEqual(self.see("return text('h1')", h), "1 deal needs you", h)
        self.assertEqual(self.see("return text('h1')", "call--constructor"), "Calls")

    def test_twelve_quotes_are_twelve_quotes(self):
        self.book()

        def view(x):
            x["topics"][0]["said"] = [dict(x["topics"][0]["said"][0], quote=f"words {n}", handled=n < 11) for n in range(12)]
        got = self.see("const a=await text('.said');await p.click('.said summary');return[a,await p.locator('.said a.q').count(),await p.locator('.said a.q:visible').count()]", "buyers", self.docs(view))
        self.assertIn("8 more of 12", got[0])
        self.assertIn("words 11", got[0])  # the one nobody has answered isn't among the hidden
        self.assertEqual(got[1:], [12, 12])

    def test_a_long_list_can_be_searched(self):
        self.start()
        self.assertEqual(self.see("return p.locator('#find').count()"), 0)
        for n in range(26):
            self.ok("deal", f"Customer {n}", "amount=5")
        got = self.see("await p.fill('#find','customer 25');const n=await p.locator('.row:visible').count(),t=await text('#found');await p.locator('.row a:visible').click();await until(60);await p.goBack();await until(60);return[n,t,await p.locator('.row:visible').count(),await p.evaluate(()=>document.activeElement.textContent)]")
        self.assertEqual(got, [1, "1 of 26", 1, "Customer 25"])

    # ---- keyboard, sizes, paper
    def test_the_keyboard_keeps_its_place(self):
        self.book()
        got = self.see("""const on=()=>p.evaluate(()=>{const e=document.activeElement;return e.id||e.textContent}),r=[await p.title()];
          await p.focus('.row a');await p.keyboard.press('Enter');await until(60);r.push(await on(),await p.title());
          await p.focus('[data-done]');await p.keyboard.press('Enter');await until(150);r.push(await on(),(await text('#step-0')).includes('(done)'));
          await p.goBack();await until(60);r.push(await on());await p.evaluate(()=>fire('inbox'));await until(60);r.push(await on(),(await text('.how')).replace(/\\s+/g,' '));return r""")
        self.assertEqual(got, ["Acme", "main", "Hartley fleet, Acme", "step-0", True, "Hartley fleet", "Hartley fleet", "1 of 9 told to us Taken on trust"])

    def test_long_words_and_large_sums_fit(self):
        self.start()
        long = "Donaudampfschifffahrtselektrizitaetenhauptbetriebswerkbauunterbeamtengesellschaft" * 2
        self.one(note=dict(NOTE, deal=long, summary=long, topics=[dict(NOTE["topics"][0], about=long)]))
        self.ok("deal", long, "amount=9999999999999", "currency=CHF", "close=2026-12-30", "stage=" + long)
        self.ok("deal", "Arabic", "amount=5")
        self.ok("deal", "Arabic", "name=مشروع أسطول الشحن")
        for w in (1280, 768, 375, 320):
            got = self.see("""const bad=[];for(const h of['deals','coaching','buyers','calls','add','deal--'+await p.evaluate(()=>D.deals[0].deal.id),'call--'+await p.evaluate(()=>Object.keys(D.calls)[0])]){await to(h);
              bad.push(...await p.evaluate(h=>[...document.querySelectorAll('header *,nav a,main *')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&!e.closest('.scroll')&&(r.right>innerWidth+1||e.clientWidth&&e.scrollWidth>e.clientWidth+1&&!/INPUT|TEXTAREA|SELECT/.test(e.tagName))}).map(e=>h.slice(0,8)+' '+e.tagName+'.'+e.className+' '+e.textContent.slice(0,20)),h))}return bad.slice(0,5)""", width=w)
            self.assertEqual(got, [], w)

    def test_a_thumb_can_hit_everything_on_a_phone(self):
        self.book()
        got = self.see("""const bad=[];for(const h of['deals','coaching','buyers','calls','add',%s]){await to(h);await p.evaluate(()=>document.querySelectorAll('details').forEach(d=>d.open=true));
          bad.push(...await p.evaluate(h=>[...document.querySelectorAll('a,button,summary,input,select')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.height<43||r.right>innerWidth}).map(e=>h+' '+e.tagName+' '+e.textContent.slice(0,20)),h))}return bad""" % json.dumps(self.deal), width=375)
        self.assertEqual(got, [])

    def test_paper_is_white_and_has_no_buttons(self):
        self.book()
        got = self.see("await p.emulateMedia({media:'print',colorScheme:'dark'});return p.evaluate(()=>[getComputedStyle(document.body).backgroundColor,getComputedStyle(document.body).color,...['nav','.edit','.tick'].map(s=>getComputedStyle(document.querySelector(s)).display)])", self.deal, scheme="dark")
        self.assertEqual(got, ["rgb(255, 255, 255)", "rgb(0, 0, 0)", "none", "none", "none"])

    def test_the_one_file_page_still_works(self):
        self.book()
        f = os.path.join(self.tmp, "page.html")
        self.ok("view", f)
        self.assertEqual(self.see("const r=[await text('h1'),await p.locator('nav a').count()];await to(%s);return[...r,await p.locator('.edit,.tick').count(),await p.title()]" % json.dumps(self.deal), file=f), ["1 deal needs you", 4, 0, "Hartley fleet, Acme"])


class Currency(Base):
    def test_euro_is_no_mystery(self):
        self.start()
        self.assertEqual((C.currency("Euro"), C.currency("euros"), C.currency("dollars")), ("EUR", "EUR", None))
        cfg = json.loads(read(self.d + "/calls.json"))
        C.save(self.d + "/calls.json", dict(cfg, currency="Dollars"))
        self.assertIn("needs a currency first", self.no("target", "500k"))

    def test_only_a_three_letter_code_gets_in(self):
        self.no("init", "--team", "Sam Ortiz", "--currency", EVIL)
        self.start()
        for bad in (EVIL, "Dollars", "US"):
            self.assertIn("three letters", self.no("config", "currency", bad))
            self.assertIn("three letters", self.no("deal", "Oxbow", "currency=" + bad))
        self.ok("config", "currency", "eur")
        self.ok("deal", "Oxbow", "amount=5", "currency=gbp")
        self.ok("deal", "Oxbow", "currency=")
        self.ok("deal", "Oxbow", "currency=€")
        self.assertEqual((C.Book(self.d).cur, C.Book(self.d).deals["oxbow"]["currency"]), ("EUR", "EUR"))

    def test_a_folder_that_already_holds_another_word_opens_and_says_so(self):
        """0.5.3 took anything. Such a folder still opens, but the word goes nowhere near a page."""
        self.start()
        self.ok("deal", "Oxbow", "amount=5")
        p, q = os.path.join(self.d, "calls.json"), os.path.join(self.d, "deals.jsonl")
        for was in (EVIL, "Dollars"):
            C.save(p, dict(json.loads(read(p)), currency=was))
            with open(q, "a", encoding="utf-8") as f:
                f.write(json.dumps({"at": "2026-12-22", "deal": "oxbow", "set": {"currency": was}}) + "\n")
            code, o, e = self.run_("deals")
            self.assertEqual((code, "config currency USD" in e, was in o), (0, True, False))
            self.assertIn("5 XXX", o)

    def test_a_page_cannot_bring_markup_down_as_a_currency(self):
        deals = lambda c: json.dumps({"at": "2026-12-22", "deal": "x", "set": {"currency": c}}) + "\n"
        settings = lambda c: json.dumps({"name": "Acme", "team": [{"name": "Sam"}], "currency": c})
        for c, fine in ((EVIL, False), ("<b>", False), ("USD", True), ("€", True), ("Euro", True)):  # a page made by 0.5.3 with "Euro" must not lock its owner out
            self.assertEqual(cloud.sound(C, "book", "deals", deals(c)) is not None, fine, c)
            self.assertEqual(cloud.sound(C, "book", "settings", settings(c)) is not None, fine, c)


if __name__ == "__main__":
    unittest.main()
