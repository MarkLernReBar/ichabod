"""Random histories on two or three copies of one page, checked against a plain model of what the user did.
python3 tests/random_histories.py [--n 300] [--seed 0] [--without who,replace,only,same-title,twin-steps,same-deal,page-won,page-race,swap-items]
A history stops at the first thing that is wrong; what goes wrong is counted by kind, with a seed to replay. --only-seed 17 --log prints one."""
import argparse, collections, io, json, multiprocessing, os, random, re, shutil, sys, tempfile, time, traceback
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_calls import C, FakeDb, cloud, read

PERILS = "who replace only same-title twin-steps same-deal page-won page-race swap-items".split()
WORRY = {"price": ("price too high {}", "cost of it {}"), "setup": ("setup time {}", "slow start {}")}
STEP = {"quote": ("Send quote {}", "Mail the offer {}"), "training": ("Book training {}", "Plan the session {}")}
TYPE = {"price": "price", "setup": "objection"}


class Clock(datetime):
    t = None

    @classmethod
    def now(cls, tz=None):
        return cls.t.astimezone(tz)


class Wrong(Exception):
    pass


class History:
    def __init__(self, seed, without=(), log=False):
        self.r, self.seed, self.log = random.Random(seed), seed, log
        self.on = {p for p in PERILS if p not in without}
        self.tmp = tempfile.mkdtemp(prefix="hist")
        self.db, self.n = FakeDb(), 0
        self.calls = {}      # token: what we know of the call, told or not
        self.erased, self.gone_deals = set(), set()
        self.deal = {}       # (deal name, field): (when, value), the last thing the user said
        self.ticked = set()  # (token, step, deal name)
        self.settled = set()  # (token, worry, deal name), on the user's word or by a later call
        self.ops = collections.Counter()
        Clock.t = datetime(2026, 12, 22, 9, tzinfo=timezone.utc)

    # ---- running things
    def do(self, d, *a, stdin=None, fine=False):
        Clock.t += timedelta(seconds=1)
        o, e, was = io.StringIO(), io.StringIO(), sys.stdin
        sys.stdin = io.StringIO(stdin or "")
        try:
            with redirect_stdout(o), redirect_stderr(e):
                code = C.main(["--dir", d, *map(str, a)])
        except Exception as x:
            raise Wrong(f"crash: {type(x).__name__} in {a[0]} {a[1] if a[0] == 'cloud' else ''}", traceback.format_exc()[-300:])
        finally:
            sys.stdin = was
        if self.log:
            print(f"[{os.path.basename(d)}] {' '.join(map(str, a))[:150]}{'  < ' + stdin[:700] if stdin and a[0] == 'note' else ''}\n    " + (o.getvalue() + e.getvalue()).strip()[:300].replace("\n", "\n    "))
        if code and not fine:
            raise Wrong(f"refused: {a[0]}", e.getvalue()[:300])
        return o.getvalue() + e.getvalue()

    def look(self, d, f, **a):
        """A command that only reads, without the cost of its command line."""
        o = io.StringIO()
        try:
            with redirect_stdout(o), redirect_stderr(o):
                f(argparse.Namespace(**a), C.Book(d))
        except Exception as x:
            raise Wrong(f"crash: {type(x).__name__} in {f.__name__}", traceback.format_exc()[-300:])
        return o.getvalue()

    def down(self, d):
        return self.do(d, "cloud", "in", *self.db.dump(self.tmp), "--slug", "s1")

    def up(self, d, confirm=True):
        o = self.do(d, "cloud", "out", "--slug", "s1")
        x = json.loads(o[o.index("{"):])
        for b in x["write_files"] + x["then_delete"]:
            self.db.write(b)
        if confirm and (x["write_files"] or x["then_delete"]):
            self.do(d, "cloud", "sent")
        return sum(map(len, x["write_files"]))

    def book(self, d):
        with redirect_stderr(io.StringIO()):
            return C.Book(d)

    # ---- what the user does
    def here(self, d, noted=True):
        b, out = self.book(d), []
        at = {x["turns"][0]["text"].split()[-2]: i for i, x in b.calls.items()}  # two calls with one name are told apart in a sync, so an id can differ from copy to copy until then
        for k, c in self.calls.items():
            if k in self.erased or k not in at:
                continue
            c["id"] = at[k]
            if (c["id"] in b.notes) or not noted:
                out.append(k)
        return b, out

    def names(self, d):
        return [n for n in self.book(d).deals.values() if n["name"] not in self.gone_deals]

    def text(self, k, buyer="Lee Park"):
        c = self.calls[k]
        old = c.get("settles")
        L = [("Sam Ortiz", f"Hello, shall we go over the {k} project?"), (buyer, f"Honestly the {k} price is too high and the {k} setup took us months."),
             ("Sam Ortiz", f"I'll send the {k} quote and book the {k} training."), (buyer, f"Our finance team approved the {k} budget.")]
        if old:
            L.append((buyer, f"What we worried about on {old[0]} is fine for us now."))
        return "\n".join(f"{w}: {x}" for w, x in L)

    def op_add(self, d):
        self.n += 1
        k = f"k{self.n:04}"
        have = [x["name"] for x in self.names(d) if x.get("status") == "open"]
        fresh = [f"{x} {self.r.choice(('fleet', 'cards'))}" for x in ("Arbor", "Brava", "Corvid")]
        if "same-deal" in self.on:
            pool = have + fresh
        else:  # a new deal is made on one copy only, under a name of its own
            pool = have + [f"Deal {k}"]
        deals = list(dict.fromkeys(self.r.choice(pool) for _ in range(self.r.choice((1, 1, 2, 3)))))
        deals = [x for x in deals if x not in self.gone_deals] or [f"Deal {k}"]
        c = {"deals": deals, "readings": 0, "swapped": False, "worded": collections.defaultdict(set)}
        b, L = self.here(d)
        opened = [(o, w, x["about"], i) for o in L for w in WORRY for i in deals for x in b.notes[self.calls[o]["id"]]["topics"]
                  if i in self.calls[o]["deals"] and not self.calls[o]["swapped"] and x.get("handled") is False and x["about"] in [v.format(o) for v in WORRY[w]]]
        if opened and self.r.random() < .4:
            c["settles"] = self.r.choice(opened)
        self.calls[k] = c
        same = "same-title" in self.on and self.r.random() < .4
        c["id"] = ""
        o = self.do(d, "add", "-", "--title", "Intro call" if same else f"{k} call", "--at", f"2026-12-{min(22, 1 + self.n // 2):02}T{self.n % 24:02}:00:00", stdin=self.text(k))
        c["id"] = o.split("added ")[1].split(":")[0]
        self.read(d, k)

    def read(self, d, k):
        c, r = self.calls[k], self.r
        c["readings"] += 1
        N = c["deals"]
        both = "swap-items" not in self.on
        some = lambda L: L if both else r.sample(L, r.choice((1, 2)))  # another reading may pick out something else on the line
        on = lambda b: c.setdefault("of", {}).setdefault(b, sorted(r.sample(N, r.randint(1, len(N)))))
        put = lambda x, b: [dict(x, deal=i) for i in on(b)] if len(N) > 1 and "twin-steps" in self.on and c.setdefault("twin", r.random() < .4) else [dict(x, deal=on(b))] if len(N) > 1 else [x]
        S, T = [], []
        for s in some(list(STEP)):
            w = r.choice(STEP[s]).format(k)
            c["worded"][s].add(w)
            S += put({"who": "us", "what": w, "due": r.choice((None, "2026-12-28")), "quote": f"I'll send the {k} quote and book the {k} training"}, s)
        for s in some(list(WORRY)):
            w = r.choice(WORRY[s]).format(k)
            c["worded"][s].add(w)
            T += put({"type": TYPE[s], "about": w, "quote": f"the {k} price is too high" if s == "price" else f"the {k} setup took us months", "handled": False}, s)
        if c.get("settles"):
            o, w, about, i = c["settles"]
            T.append(dict({"type": TYPE[w], "about": about, "quote": "is fine for us now", "handled": True}, **({"deal": i} if len(N) > 1 else {})))
            self.settled.add((o, w, i))
        F = [dict({"field": "money", "value": f"budget {k}", "quote": f"approved the {k} budget"}, **({"deal": N} if len(N) > 1 else {}))]
        self.do(d, "note", c["id"], "-", stdin=json.dumps({"deal": N, "kind": "demo", "summary": f"About {k}", "facts": F, "topics": T, "next_steps": S}))

    def op_reread(self, d):
        _, L = self.here(d)
        L = [k for k in L if not set(self.calls[k]["deals"]) & self.gone_deals]
        if L:
            self.read(d, self.r.choice(L))

    def pick(self, d, part, w, words):
        """Something still open on this copy: (token, step or worry, its wording, a deal's name)"""
        b, L = self.here(d)
        out = []
        for k in L:
            n = b.notes[self.calls[k]["id"]]
            for x in n[part]:
                base = next((s for s in words if x[w] in [v.format(k) for v in words[s]]), None)
                if base and not x.get("done") and not self.calls[k]["swapped"]:
                    out += [(k, base, x[w], b.deals[i]["name"]) for i in x.get("deal") or C.deals_of(n) if i in b.deals and i not in (x.get("settled") or {})]
        return self.r.choice(out) if out else None

    def tick(self, k, s, deal):
        c = self.calls[k]
        self.ticked |= {(k, s, i) for i in ([deal] if c.get("twin") else c["of"].get(s, c["deals"]) if len(c["deals"]) > 1 else c["deals"])}

    def op_done(self, d):
        x = self.pick(d, "next_steps", "what", STEP)
        if x:
            self.do(d, "done", x[3], x[2], "--step", "--call", self.calls[x[0]]["id"])
            self.tick(x[0], x[1], x[3])

    def op_settle(self, d):
        x = self.pick(d, "topics", "about", WORRY)
        if x and "error" not in self.do(d, "done", x[3], x[2], "--worry", fine=True):
            self.settled.add((x[0], x[1], x[3]))

    def op_only(self, d):
        _, L = self.here(d)
        if L and "only" in self.on:
            self.do(d, "only", self.calls[self.r.choice(L)]["id"])

    def op_deal(self, d):
        L = self.names(d)
        if L:
            x, f = self.r.choice(L), self.r.choice(("amount", "stage", "amount", "status"))
            self.n += 1
            v = {"amount": 1000 + self.n, "stage": f"Stage {self.n}", "status": self.r.choice(("won", "lost"))}[f]
            if f == "status" and x.get("status") != "open":
                return
            self.do(d, "deal", x["name"], f"{f}={v}")
            self.deal[x["name"], f] = Clock.t, v

    def op_forget(self, d):
        _, L = self.here(d, noted=False)
        if L and self.r.random() < .5:
            k = self.r.choice(L)
            self.do(d, "forget", self.calls[k]["id"], "--yes")
            self.erased.add(k)
            self.calls[k]["gone"] = self.calls[k]["id"]

    def op_forget_deal(self, d):
        L = self.names(d)
        if L and self.r.random() < .25:
            (b, _), i = self.here(d, noted=False), self.r.choice(L)
            ids = {c["id"] for c, _ in C.deal_calls(b, i["id"])}
            self.do(d, "forget", i["name"], "--deal", "--yes")
            for k, c in self.calls.items():
                if c["id"] in ids and f"the {k} project" in b.calls[c["id"]]["turns"][0]["text"]:
                    self.erased.add(k)
                    c["gone"] = c["id"]
            self.gone_deals.add(i["name"])

    def op_who(self, d):
        _, L = self.here(d)
        if L and "who" in self.on and self.r.random() < .4:
            k = self.r.choice(L)
            self.do(d, "who", self.calls[k]["id"], "Lee Park", "Lee Park", "us", fine=True)
            self.calls[k]["swapped"] = True  # nobody on the call is a buyer now

    def op_replace(self, d):
        _, L = self.here(d)
        L = [k for k in L if not set(self.calls[k]["deals"]) & self.gone_deals]
        if L and "replace" in self.on and self.r.random() < .4:
            k = self.r.choice(L)
            c = self.calls[k]
            T = self.text(k).split("\n")
            T[3] = T[3].replace("Lee Park", "Sam Ortiz")  # it was us who said the budget was approved
            self.do(d, "add", "-", "--replace", c["id"], stdin="\n".join(T))
            c["swapped"] = True
            if self.r.random() < .5:
                self.read(d, k)

    def pid(self):
        """An id as the page makes it: the moment, then something random."""
        n, s = int(Clock.t.timestamp() * 1000), ""
        while n:
            n, k = divmod(n, 36)
            s = "0123456789abcdefghijklmnopqrstuvwxyz"[k] + s
        return f"p{s}{self.n:06}"

    def op_page(self, d):
        """Somebody uses the page. It knows what was last sent up."""
        self.n += 1
        Clock.t += timedelta(seconds=1)
        now = Clock.t
        docs = {p: json.loads(x["j"]) for p, (x, _) in self.db.d.items() if p.startswith("notes/") and x["of"] == 1}
        view = json.loads("".join(self.db.d[p][0]["j"] for p in sorted((p for p in self.db.d if p.startswith("view/")), key=lambda p: (len(p), p))))
        kind = self.r.choice(("deal", "done", "call"))
        D = [s["deal"] for s in view["deals"] if s["deal"]["name"] not in self.gone_deals]
        if kind == "deal" and D and self.on & {"page-race", "page-won"}:
            x = self.r.choice(D)
            f, v = ("status", "won") if "page-won" in self.on and (self.r.random() < .3 or "page-race" not in self.on) else ("amount", 1000 + self.n)
            self.db.page(self.pid(), kind="deal", deal=x["id"], set={f: v})
            self.deal[x["name"], f] = now, v
        elif kind == "done" and docs:
            p = self.r.choice(sorted(docs))
            for x in docs[p]["next_steps"]:
                k = x["what"][-5:]
                s = next((s for s in STEP if x["what"] in [v.format(k) for v in STEP[s]]), None)
                if s and not x.get("done") and k not in self.erased:
                    if sum((y["line"], y["what"]) == (x["line"], x["what"]) for y in docs[p]["next_steps"]) > 1:
                        continue  # the page can't say for which deal, so it is asked and not filed
                    self.db.page(self.pid(), kind="done", call=docs[p]["call"], line=x["line"], what=x["what"], on="2026-12-22")
                    nm = {s_["deal"]["id"]: s_["deal"]["name"] for s_ in view["deals"]}
                    self.tick(k, s, next((nm[i] for i in x.get("deal") or [docs[p]["deal"]] if i in nm), None))
                    break
        elif kind == "call":
            k = f"k{self.n:04}"
            self.calls[k] = {"deals": [f"Deal {k}"], "readings": 0, "swapped": False, "worded": collections.defaultdict(set)}
            self.db.page(self.pid(), kind="call", title=f"{k} call", at=f"2026-12-{min(22, 1 + self.n // 2):02}", text=self.text(k))
            self.calls[k]["id"] = f"2026-12-{min(22, 1 + self.n // 2):02}-{k}-call"

    def op_sync(self, d):
        self.down(d)
        self.right(d)
        if self.r.random() < .15:
            self.up(d, confirm=False)  # written, and the chat ended before it could say so
        elif self.r.random() < .85:
            self.up(d)
            self.clean(d)
            if self.up(d):
                raise Wrong("something is left to send straight after sending", "")

    # ---- what must always be so
    def clean(self, d):
        """Words of an erased call are nowhere: this folder, the page, an export."""
        pile = {p: json.dumps(x[0], ensure_ascii=False) for p, x in self.db.d.items() if not p.startswith("inbox/")}
        pile.update({os.path.join(p, f): read(os.path.join(p, f)) for p, _, F in os.walk(d) for f in F})
        pile["export"] = "".join(self.look(d, C.cmd_export, what=w, csv=False, since=None) for w in ("deals", "calls", "facts", "topics", "steps"))
        known = set(self.book(d).gone)
        for k in self.erased:
            if C.mark(self.calls[k]["gone"]) in known:
                for p, s in pile.items():
                    s = s.replace(f"Deal {k}", "").replace(f"deal-{k}", "")  # a deal outlives its call
                    if k in s and not self.said_elsewhere(k, s):
                        raise Wrong("erased words are still there", f"{k} in {p}")

    def said_elsewhere(self, k, s):
        """A later call that answered an erased one names it, and `forget` warns of that."""
        return any(c.get("settles") and c["settles"][0] == k for c in self.calls.values())

    def right(self, d):
        b = self.book(d)
        if b.bad:
            raise Wrong("damaged files", str(b.bad))
        self.here(d)
        for i, n in b.notes.items():
            if i not in b.calls:
                raise Wrong("a note without its call", i)
            c, S = b.calls[i], C.sides(b.calls[i])
            for p in C.PARTS:
                for x in n[p]:
                    hit = x.get("quote") and C.locate(c, x["quote"])
                    if x.get("quote") and (not hit or x["line"] > len(c["turns"]) or c["turns"][x["line"] - 1]["who"] != x["who_said"] or S[x["who_said"]] != x["side"]):
                        raise Wrong("a note says the buyer said it, the transcript says we did, or the other way round", f"{i} {p} {x['quote']}")
            for x in n["next_steps"]:
                k = x["what"][-5:]
                s = next((s for s in STEP if x["what"] in [v.format(k) for v in STEP[s]]), None)
                if x.get("done"):
                    for q in x.get("deal") or C.deals_of(n):
                        if s and (k, s, b.deals[q]["name"]) not in self.ticked:
                            raise Wrong("a promise counts as kept and nobody ticked it", f"{x['what']} on {q}, {i}")
        for D in b.deals.values():
            open_ = {w["about"] for w in C.worries(C.deal_calls(b, D["id"]), D["id"])}
            for c, n in C.deal_calls(b, D["id"]):
                for x in n["topics"]:
                    k = x["about"][-5:]
                    s = next((s for s in WORRY if x["about"] in [v.format(k) for v in WORRY[s]]), None)
                    if x.get("handled") is False and x["side"] == "them" and k in self.calls:
                        if x["about"] not in open_ and (k, s, D["name"]) not in self.settled:
                            raise Wrong("a worry vanished and nobody settled it", f"{x['about']} on {D['name']}")
        # the forecast against plain sums
        lo, hi, G, undated, won = C.forecast(b, type("a", (), {"by": None}))
        want = {x["id"] for x in b.deals.values() if x.get("status") == "won"}
        if {x["id"] for x in won} != want:
            raise Wrong("a deal won today isn't in the forecast's total", str(want - {x["id"] for x in won}))
        if sum(len(v) for v in G.values()) + len(undated) != sum(x.get("status") == "open" for x in b.deals.values()):
            raise Wrong("an open deal is in no part of the forecast", "")
        page = {p for p in self.db.d if p.startswith("calls/")}
        lost = {p for p in page if p[6:] not in b.calls and C.mark(p[6:]) not in b.gone}
        if lost:
            raise Wrong("a call on the page didn't come down", str(lost))
        o = self.look(d, C.cmd_check)
        if "problem" in o:
            raise Wrong("check finds problems", o[:300])
        self.look(d, C.cmd_deals, load=None, dry=False, owner=None, limit=30)
        self.look(d, C.cmd_forecast, by=None, since=None, **{"from": None})
        self.look(d, C.cmd_said, since=None, type=None, limit=30)

    def end(self, D):
        for n in range(3):
            for d in D:
                self.down(d)
                if n == 1:
                    self.right(d)
                self.up(d)
        B = []
        for d in D:
            self.down(d)
            self.clean(d)
            B.append(self.book(d))
        for b in B[1:]:
            for what in ("calls", "notes", "deals", "gone", "cfg"):
                if getattr(b, what) != getattr(B[0], what):
                    raise Wrong(f"copies differ after syncing: {what}", "")
        b, _ = self.here(D[0], noted=False)
        for k, c in self.calls.items():
            if k not in self.erased and not any(f"the {k} project" in x["turns"][0]["text"] for x in b.calls.values()):
                raise Wrong("a call vanished", f"{k} {c['id']}")
        by = {x["name"]: x for x in b.deals.values()}
        for (name, f), (_, v) in self.deal.items():
            if name not in self.gone_deals and name not in by:
                raise Wrong("a deal vanished", name)
            if name in by and name not in self.gone_deals and by[name].get(f) != v:
                raise Wrong(f"a deal's {f} isn't the last thing the user said", f"{name}: {by[name].get(f)}, not {v}")
        for kind, part, w, words in ((self.ticked, "next_steps", "what", STEP), (self.settled, "topics", "about", WORRY)):
            for k, s, name in kind:
                c = self.calls[k]
                n = b.notes.get(c["id"])
                if n and not c["swapped"] and name in by and c["readings"] == 1:
                    i = by[name]["id"]
                    for x in n[part]:
                        if x[w] in c["worded"][s] and i in (x.get("deal") or C.deals_of(n)):
                            if part == "topics" and x["about"] in {y["about"] for y in C.worries(C.deal_calls(b, i), i)} and not self.answered_and_gone(k, s, name):
                                raise Wrong("a settled worry is open again, and the call was read once", f"{x['about']} on {name}")
                            if part == "next_steps" and not x.get("done"):
                                raise Wrong("a tick was lost, and the call was read once", f"{x['what']} on {name}")

    def answered_and_gone(self, k, s, name):
        return any(c.get("settles") and c["settles"][:2] == (k, s) for c in self.calls.values())

    def run(self):
        r = self.r
        D = [os.path.join(self.tmp, n) for n in "ABC"[:r.choice((2, 2, 3))]]
        self.do(D[0], "init", "--name", "Acme", "--team", "Sam Ortiz <sam@acme.example>")
        self.op_add(D[0])
        self.up(D[0])
        for d in D[1:]:
            self.down(d)
        O = [o for o, w in dict(add=4, reread=3, done=4, settle=3, only=1, deal=4, forget=1, forget_deal=1, who=1, replace=1, page=4, sync=6).items() for _ in range(w)]
        for _ in range(r.randint(12, 30)):
            o = r.choice(O)
            self.ops[o] += 1
            getattr(self, "op_" + o)(r.choice(D))
        self.end(D)


def run(n=300, seed=0, without=(), log=False):
    """{kind: [(seed, detail)]}, and how often each thing was done."""
    was, C.datetime, cloud.datetime = C.datetime, Clock, Clock
    zone, C.ZONE = C.ZONE, timezone.utc
    os.environ.pop("CALLS_TODAY", None)
    slow = argparse._, shutil.get_terminal_size  # building the command line's parser was half the time
    argparse._, shutil.get_terminal_size = lambda s: s, lambda fallback=None: os.terminal_size((80, 24))
    found, ops, clean = collections.defaultdict(list), collections.Counter(), 0
    try:
        for s in range(seed, seed + n):
            h = History(s, without, log)
            try:
                h.run()
                clean += 1
            except Wrong as e:
                found[e.args[0]].append((s, e.args[1]))
            finally:
                shutil.rmtree(h.tmp, True)
            ops += h.ops
    finally:
        C.datetime, cloud.datetime, C.ZONE = was, was, zone
        argparse._, shutil.get_terminal_size = slow
    return found, ops, clean


if __name__ == "__main__":
    P = argparse.ArgumentParser()
    P.add_argument("--n", type=int, default=300)
    P.add_argument("--seed", type=int, default=0)
    P.add_argument("--only-seed", type=int)
    P.add_argument("--without", default="")
    P.add_argument("--log", action="store_true")
    P.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    a = P.parse_args()
    t = time.time()
    if a.only_seed is not None or a.jobs < 2:
        R = [run(1 if a.only_seed is not None else a.n, a.seed if a.only_seed is None else a.only_seed, a.without.split(","), a.log)]
    else:
        with multiprocessing.Pool(a.jobs) as pool:
            R = pool.starmap(run, [(min(10, a.n - k), a.seed + k, a.without.split(",")) for k in range(0, a.n, 10)])
    found, ops, clean = collections.defaultdict(list), sum((o for _, o, _ in R), collections.Counter()), sum(c for _, _, c in R)
    for F, _, _ in R:
        for k, L in F.items():
            found[k] += L
    print(f"{sum(map(len, found.values())) + clean} histories in {time.time() - t:.0f} s, {clean} with nothing wrong. Done: " + ", ".join(f"{k} {v}" for k, v in ops.most_common()))
    for k, L in sorted(found.items(), key=lambda x: -len(x[1])):
        print(f"{len(L):4} {k}. Seeds {', '.join(str(s) for s, _ in L[:5])}\n     {L[0][1]}")
    sys.exit(bool(found))
