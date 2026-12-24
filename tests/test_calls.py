"""python3 -m unittest discover -s tests"""
import io, json, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import calls as C
import cloud, transcripts

TALK = [("Sam Ortiz", 1, "Hi Dana, thanks for joining. How has the pilot gone?"), ("Dana Reyes", 7, "Good, but last time this took us four months to set up and that worries me."),
        ("Dana Reyes", 16, "Our CFO, Priya Nair, signs anything over twenty thousand."), ("Sam Ortiz", 23, "Understood. Finance on your side has approved forty-one thousand, right? I'll send the contract on Thursday.")]


def vtt(L=TALK):
    t = lambda s: "00:%02d:%02d.000" % (s // 60, s % 60)
    return "WEBVTT\n\n" + "\n".join("%s --> %s\n<v %s>%s</v>\n" % (t(s), t(s + 5), w, x) for w, s, x in L)


NOTE = {"deal": "Hartley fleet", "account": "Hartley", "kind": "proposal", "summary": "Setup time worries them.",
        "facts": [{"field": "approver", "value": "Priya Nair, CFO", "quote": "Our CFO, Priya Nair, signs anything over twenty thousand"}, {"field": "money", "value": "$41k", "quote": "approved forty-one thousand"}],
        "topics": [{"type": "objection", "about": "setup time", "quote": "last time this took us four months", "handled": False}],
        "next_steps": [{"who": "us", "what": "Send the contract", "due": "2026-12-24", "quote": "I'll send the contract on Thursday"}],
        "scores": [{"key": "agenda", "score": 0, "why": "Went straight in"}], "moments": [{"tag": "worth", "quote": "that worries me"}]}


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.d = os.path.join(self.tmp, "calls")
        self.now("2026-12-22")
        self.addCleanup(os.environ.pop, "CALLS_TODAY", None)

    def now(self, d):
        os.environ["CALLS_TODAY"] = d

    def run_(self, *a, stdin=None):
        o, e, was = io.StringIO(), io.StringIO(), sys.stdin
        sys.stdin = io.StringIO(stdin or "")
        try:
            with redirect_stdout(o), redirect_stderr(e):
                code = C.main(["--dir", self.d, *map(str, a)])
        finally:
            sys.stdin = was
        return code, o.getvalue(), e.getvalue()

    def ok(self, *a, **k):
        code, o, e = self.run_(*a, **k)
        self.assertEqual(code, 0, e)
        return o

    def no(self, *a, **k):
        code, o, e = self.run_(*a, **k)
        self.assertEqual(code, 1, o)
        return e

    def start(self):
        self.ok("init", "--name", "Acme", "--team", "Sam Ortiz <sam@acme.example>")

    def one(self, title="Hartley: pilot review", at="2026-12-21", talk=TALK, note=NOTE, **ch):
        o = self.ok("add", "-", "--title", title, "--at", at, stdin=vtt(talk))
        i = o.split("added ")[1].split(":")[0]
        if note:
            self.ok("note", i, "-", stdin=json.dumps(dict(note, **ch)))
        return i


class Transcripts(unittest.TestCase):
    """The shapes recorders hand over. Modelled on their documented formats, not on live accounts."""
    def same(self, raw, timed=True, who=("Sam Ortiz", "Dana Reyes")):
        c = transcripts.parse(raw if isinstance(raw, str) else json.dumps(raw))
        self.assertEqual([x["who"] for x in c["turns"]][:2], list(who))
        self.assertIn("four months", c["turns"][1]["text"])
        self.assertEqual(c["timed"], timed)
        return c

    def test_captions(self):
        self.same(vtt())
        self.same("\ufeff" + vtt().replace("\n", "\r\n"))
        self.same("WEBVTT\n\n" + "\n".join("%d\n00:00:%02d.000 --> 00:00:%02d.000\n%s: %s\n" % (n, s, s + 4, w, x) for n, (w, s, x) in enumerate(TALK)))  # Zoom
        self.same("\n".join("%d\n00:00:%02d,000 --> 00:00:%02d,000\n%s: %s\n" % (n, s, s + 4, w, x) for n, (w, s, x) in enumerate(TALK)))  # SRT

    def test_text(self):
        self.same("\n".join("%s: %s" % (w, x) for w, _, x in TALK), timed=False)
        self.same("\n".join("[00:00:%02d] %s: %s" % (s, w, x) for w, s, x in TALK))
        self.same("\n\n".join("%s  0:%02d\n%s" % (w, s, x) for w, s, x in TALK))  # Otter
        self.same("\n\n".join("**%s** (0:%02d): %s" % (w, s, x) for w, s, x in TALK).replace("(", "[").replace(")", "]"))
        self.same("\n".join("0:%02d - %s\n  %s" % (s, w, x) for w, s, x in TALK))  # Fathom, copied

    def test_json(self):
        self.same([{"speaker": {"display_name": w, "matched_calendar_invitee_email": None}, "text": x, "timestamp": "00:00:%02d" % s} for w, s, x in TALK])  # Fathom
        self.same({"data": {"transcript": {"title": "T", "sentences": [{"speaker_name": w, "text": x, "start_time": s, "end_time": s + 4} for w, s, x in TALK]}}})  # Fireflies
        self.same({"segments": [{"speaker": w, "text": x, "start": s * 1000, "end": s * 1000 + 4000} for w, s, x in TALK] + [{"speaker": "Sam Ortiz", "text": "Bye", "start": 50000000, "end": 50001000}]})
        g = {"callTranscripts": [{"transcript": [{"speakerId": "7" if w[0] == "S" else "8", "sentences": [{"start": s * 1000, "end": s * 1000 + 4000, "text": x}]} for w, s, x in TALK]}],
             "parties": [{"speakerId": "7", "name": "Sam Ortiz", "affiliation": "Internal"}, {"speakerId": "8", "name": "Dana Reyes", "affiliation": "External"}]}  # Gong
        self.assertEqual({p["name"]: p["side"] for p in self.same(g)["people"]}, {"Sam Ortiz": "us", "Dana Reyes": "them"})
        c = self.same({"id": "n", "title": "T", "transcript": [{"source": "microphone" if w[0] == "S" else "system", "text": x, "start_timestamp": "2026-12-21T15:00:%02dZ" % s, "end_timestamp": "2026-12-21T15:00:%02dZ" % (s + 4)} for w, s, x in TALK]}, who=("microphone", "system"))  # Granola
        self.assertEqual((c["start"][:10], [p["side"] for p in c["people"]]), ("2026-12-21", ["us", "them"]))
        self.same({"content": [{"type": "text", "text": "\n".join("%s: %s" % (w, x) for w, _, x in TALK)}]}, timed=False)  # a tool's answer

    def test_nothing_said(self):
        for raw in ("", "WEBVTT\n", "{}", "[]", '{"a": 1}', "hello"):
            with self.assertRaises(ValueError):
                transcripts.parse(raw)


class Calls(Base):
    def test_quotes_must_have_been_said(self):
        self.start()
        i = self.one(note=None)
        e = self.no("note", i, "-", stdin=json.dumps(dict(NOTE, topics=[{"type": "rival", "about": "Samsara", "quote": "we would never use Samsara"}])))
        self.assertIn("nobody said", e)
        self.assertFalse(os.path.exists(os.path.join(self.d, "notes", i + ".json")))
        self.assertIn("nobody said", self.no("note", i, "-", stdin=json.dumps(dict(NOTE, moments=[{"tag": "x", "quote": "How has the pilot gone ... Our CFO"}]))))  # two people
        self.assertIn("Only we said this, the buyer didn't: money", self.ok("note", i, "-", stdin=json.dumps(NOTE)))
        self.assertIn("Every quote is in its transcript", self.ok("check"))

    def test_a_note_says_all_that_is_wrong_at_once(self):
        self.start()
        i = self.one(note=None)
        e = self.no("note", i, "-", stdin=json.dumps({"kind": "chat", "facts": [{"field": "mood"}], "scores": [{"key": "agenda", "score": 5}], "extra": 1}))
        for w in ("unknown parts", "summary: missing", "kind: one of", "field is one of", "value missing", "score is 0", "why missing"):
            self.assertIn(w, e)

    def test_sides(self):
        self.start()
        o = self.ok("add", "-", "--at", "2026-12-21", stdin="Speaker 1: Hello there, shall we begin now?\nSpeaker 2: Yes, let us begin.\nSpeaker 1: Good.\nSpeaker 2: Fine.")
        self.assertIn("WHOSE SIDE?", o)
        i = o.split("added ")[1].split(":")[0]
        self.assertIn("whose side", self.no("note", i, "-", stdin=json.dumps(NOTE)))
        self.ok("who", i, "Speaker 1", "Sam Ortiz")
        self.ok("who", i, "Speaker 2", "Dana Reyes", "them")
        self.assertIn("Sam Ortiz (us)", self.ok("read", i))

    def test_changing_a_side_changes_the_evidence(self):
        self.start()
        i = self.one()
        self.assertIn("approver: Priya Nair, CFO\n", self.ok("deal", "Hartley"))
        self.ok("who", i, "Dana Reyes", "Dana Reyes", "us")
        self.assertIn("only we said this", self.ok("deal", "Hartley").split("approver")[1].split("process")[0])

    def test_same_call_once(self):
        self.start()
        i = self.one(note=None)
        self.assertIn("already have it: " + i, self.ok("add", "-", "--title", "Other", "--at", "2026-12-20", stdin=vtt()))
        self.assertIn("when was this call", self.no("add", "-", stdin=vtt(TALK[:2])))

    def test_deals_and_forecast(self):
        self.start()
        self.one()
        self.ok("deal", "Hartley", "amount=$41,000", "close=2026-12-31", "call=commit", "stage=Proposal")
        self.assertIn("isn't an amount", self.no("deal", "Hartley", "amount=lots"))
        o = self.ok("forecast")
        self.assertIn("Taken on trust: $41,000 (1)", o)
        self.assertIn("THE REP CALLS THIS COMMIT", o)
        self.ok("deal", "Hartley", "close=2027-01-31")
        self.assertIn("pushed back", self.ok("deal", "Hartley"))
        self.now("2026-12-26")
        self.assertIn("We owe: Send the contract", self.ok("deals"))
        self.ok("done", "Hartley", "contract")
        self.assertNotIn("We owe", self.ok("deals"))

    def test_a_deal_the_buyer_backs(self):
        self.start()
        say = TALK + [("Dana Reyes", 40, "The budget is approved, forty-one thousand."), ("Dana Reyes", 50, "We must be live by the first of February or we renew with the old system. Send it on Thursday, please.")]
        self.one(talk=say, next_steps=[dict(NOTE["next_steps"][0], quote="Send it on Thursday")], facts=[NOTE["facts"][0], {"field": "money", "value": "41k", "quote": "The budget is approved"}, {"field": "timing", "value": "Feb 1", "quote": "live by the first of February"}])
        self.ok("deal", "Hartley", "amount=41000", "close=2027-01-20")
        self.assertIn("Backed by the buyer: $41,000", self.ok("forecast", "--by", "2027-03-31"))

    def test_search_and_coaching(self):
        self.start()
        self.one()
        self.assertIn("1 lines on 1 of 1", self.ok("find", "four months", "--side", "them"))
        self.assertIn("0 lines", self.ok("find", "four months", "--side", "us"))
        self.assertIn("setup time. 1 call", self.ok("said"))
        self.assertIn("Sam Ortiz: 1 call", self.ok("coach", "Sam"))
        self.assertIn("1 moments kept", self.ok("moments"))

    def test_forgotten_stays_forgotten(self):
        self.start()
        i = self.ok("add", "-", "--title", "Hartley", "--at", "2026-12-21", "--source", "zoom:9", stdin=vtt()).split("added ")[1].split(":")[0]
        self.ok("view")
        self.assertIn("--yes", self.no("forget", i))
        self.ok("forget", i, "--yes")
        left = "".join(read(os.path.join(p, f)) for p, _, F in os.walk(self.d) for f in F)
        for w in ("Dana", "Priya", "hartley", "zoom:9"):
            self.assertNotIn(w, left)
        self.assertIn("erased", self.no("add", "-", "--title", "Hartley", "--at", "2026-12-21", stdin=vtt()))  # a daily run fetches it again
        self.assertIn("erased", self.no("add", "-", "--at", "2026-12-21", "--source", "zoom:9", stdin=vtt(TALK[:3])))
        self.assertIn("added", self.ok("add", "-", "--title", "Hartley", "--at", "2026-12-21", "--again", stdin=vtt()))

    def test_erasing_a_deal_takes_its_calls(self):
        self.start()
        i = self.one()
        self.assertIn("still here", self.ok("forget", self.one("Extra", talk=TALK[:3] + [("Sam Ortiz", 23, "I'll send the contract on Thursday")], facts=[]), "--yes"))
        self.assertIn(i, self.no("forget", "Hartley", "--deal"))
        self.ok("forget", "Hartley", "--deal", "--yes")
        self.assertNotIn("hartley", "".join(read(os.path.join(p, f)) for p, _, F in os.walk(self.d) for f in F).lower())
        self.ok("deal", "Hartley fleet", "amount=5")  # a new start is a new deal
        self.assertIn("1 open deal, $5", self.ok("deals"))

    def test_a_win_counts_when_it_was_won(self):
        self.start()
        self.one()
        self.ok("deal", "Hartley", "amount=30000", "close=2027-02-15")
        self.ok("deal", "Hartley", "amount=27000", "status=won")
        self.assertIn("Already won: $27,000", self.ok("forecast"))
        self.ok("deal", "Hartley", "status=won", "close=2026-12-01")
        self.assertIn("2026-12-01", self.ok("deal", "Hartley"))

    def test_dates_in_file_names(self):
        for n, d in (("oakmoor discovery 21 dec", "2026-12-21"), ("Dec 24th call", "2025-12-24"), ("GMT20261209-150000", "2026-12-09"), ("march 3 2026", "2026-03-03"), ("31 feb", None), ("Marco 12 vans", None), ("room 7", None)):
            self.assertEqual(transcripts.date_in(n, C.today()), d, n)

    def test_a_call_read_badly_can_be_put_right(self):
        self.start()
        o = self.ok("add", "-", "--title", "Colin", "--at", "2026-12-22", stdin="so hi colin thanks for joining and what would you need to see to say yes well i would need it under thirty five and the old records scanned in")
        self.assertIn("ONLY ONE VOICE", o)
        i = o.split("added ")[1].split(":")[0]
        self.ok("add", "-", "--replace", i, stdin="Sam Ortiz: what would you need to see to say yes\nColin Reeve: i would need it under thirty five")
        self.assertIn("Colin Reeve (them)", self.ok("read", i))
        self.assertIn("1 call\n", self.ok("list"))

    def test_typed_with_dashes_and_split_names(self):
        self.start()
        o = self.ok("add", "-", "--at", "2026-12-22", stdin="PS - hi colin thanks for joining\nCR - no problem - glad to\nPS - what do you need\nCR - we looked at Sam Sara last spring")
        self.assertIn("PS (WHOSE SIDE?), CR (WHOSE SIDE?)", o)
        self.assertIn("1 lines", self.ok("find", "samsara"))
        self.assertIn("0 lines", self.ok("find", "samsung"))

    def test_an_open_page_keeps_up(self):
        self.start()
        self.one()
        self.ok("view")
        self.ok("deal", "Hartley", "stage=Zebra")
        self.assertIn("Zebra", read(os.path.join(self.d, "calls.html")))

    def test_page_holds_hostile_words_safely(self):
        self.start()
        self.one(title="</script><img src=x onerror=alert(1)>", talk=TALK + [("Dana Reyes", 60, "</script><script>alert(1)</script>")])
        self.ok("view")
        h = read(os.path.join(self.d, "calls.html"))
        self.assertEqual(h.count("</script>"), 2)
        self.assertNotIn("<img", h)

    def test_page_names_no_other_host(self):
        self.start()
        self.ok("view")
        h = read(os.path.join(self.d, "calls.html"))
        self.assertNotRegex(h.replace("http://www.w3.org/2000/svg", ""), r"(src|href)=.?https?:|url\(.?https?:")

    def test_a_slip_changes_nothing(self):
        self.start()
        self.one("One")
        self.ok("deal", "Hartley", "link=501", "amount=38000")
        was = read(self.d + "/deals.jsonl")
        self.assertIn("nothing to give another name", self.no("deal", "Nobody", "name=X"))
        self.assertIn("in the CRM", self.no("deal", "Nobody", "link=501"))
        self.assertIn("no = in it", self.no("deal", "Hartley", "amount"))  # a question, not an order to empty it
        self.assertIn("hasn't come yet", self.no("deal", "Hartley", "touched=2030-01-01"))
        self.assertIn("hasn't come yet", self.no("done", "Hartley", "contract", "--on", "2030-01-01"))
        self.assertIn("on our side", self.no("heard", "Hartley", "fine", "--who", "sam ortiz", "--by", "Sam"))
        self.assertIn("missing", self.no("new", "fathom", ""))
        self.no("target", "5", "--for", "")
        self.assertIn("No open deal has 'Zoe' as its owner", self.ok("today", "--owner", "Zoe"))
        self.assertEqual(read(self.d + "/deals.jsonl"), was)
        i = os.listdir(self.d + "/calls")[0][:-5]
        self.assertEqual(self.ok("read", i, "--from", "-3", "--to", "2"), self.ok("read", i, "--to", "2"))
        self.assertIn("owner is now empty", self.ok("deal", "Hartley", "owner="))


class FakeDb:
    """The artifact database, as far as this needs it: versions, and refusal of a stale write."""
    def __init__(self):
        self.d = {}

    def write(self, ops):
        for x in ops:
            have = self.d.get(x["path"])
            if (have[1] if have else None) != x.get("ifVersion"):
                raise RuntimeError("conflict on " + x["path"])
        for x in ops:
            if x["op"] == "delete":
                self.d.pop(x["path"], None)
                continue
            with open(x["file_path"], encoding="utf-8") as f:
                data = json.load(f)
            assert len(json.dumps(data, ensure_ascii=False).encode()) < 256 * 1024, x["path"]
            self.d[x["path"]] = (data, x.get("ifVersion", 0) + 1)

    def page(self, i, **d):
        self.d["inbox/" + i] = (dict(d, k="inbox"), 1)

    def dump(self, tmp):
        out = []
        for c in ("book", "calls", "notes", "view", "inbox"):
            p = os.path.join(tmp, c + ".jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps({"count": 1}) + "\n")
                for k, (data, v) in self.d.items():
                    if k.startswith(c + "/"):
                        f.write(json.dumps({"id": k.split("/")[1], "data": data, "version": v}, ensure_ascii=False) + "\n")
            out.append(p)
        return out


class Cloud(Base):
    def up(self, db):
        x = json.loads(self.ok("cloud", "out", "--slug", "s1"))
        for b in x["write_files"] + x["then_delete"]:
            self.assertLessEqual(len(b), 50)
            db.write(b)
        if x["write_files"] or x["then_delete"]:
            self.ok("cloud", "sent")
        return sum(map(len, x["write_files"]))

    def down(self, db, where=None):
        self.d = where or self.d
        return self.ok("cloud", "in", *db.dump(self.tmp), "--slug", "s1")

    def there_and_back(self):
        self.start()
        self.one()
        self.db = FakeDb()
        self.up(self.db)
        self.home, self.other = self.d, os.path.join(self.tmp, "other")

    def test_a_new_session_gets_everything(self):
        self.there_and_back()
        want = [self.ok(x) for x in ("deals", "forecast", "coach", "check")]
        self.down(self.db, self.other)
        self.assertEqual([self.ok(x) for x in ("deals", "forecast", "coach", "check")], want)
        self.assertEqual(self.up(self.db), 0)  # and has nothing to send back

    def test_two_sessions(self):
        self.there_and_back()
        self.down(self.db, self.other)
        self.ok("deal", "Hartley", "amount=41000")
        self.d = self.home
        self.one("Brava intro", talk=[("Sam Ortiz", 1, "Hello Lee, what brings you here today?"), ("Lee Park", 5, "We lose two days a month to paperwork.")], note=None)
        self.ok("deal", "Hartley", "stage=Proposal")
        self.up(self.db)
        self.d = self.other
        with self.assertRaises(RuntimeError):  # somebody got there first
            self.up(self.db)
        self.down(self.db)
        self.up(self.db)
        self.down(self.db, self.home)
        for d in (self.home, self.other):
            self.d = d
            o = self.ok("deals") + self.ok("list")
            for w in ("$41,000", "Proposal", "brava"):
                self.assertIn(w, o)

    def test_what_people_do_on_the_page(self):
        self.there_and_back()
        n = json.loads(read(os.path.join(self.d, "notes", os.listdir(os.path.join(self.d, "notes"))[0])))
        s = n["next_steps"][0]
        self.db.page("p1", kind="deal", deal="hartley-fleet", set={"amount": 41000, "close": "2027-01-15"})
        self.db.page("p2", kind="done", call=n["call"], line=s["line"], what=s["what"], on="2026-12-22")
        self.db.page("p3", kind="call", title="Lee intro", at="2026-12-22", text="Sam Ortiz: Hello Lee, what brings you here?\nLee Park: We lose two days a month to paperwork.")
        self.db.page("p4", kind="call", title="Junk", at="2026-12-22", text="no speakers in this at all")
        self.db.page("p5", kind="deal", deal="hartley-fleet", set={"amount": "a lot"})
        self.db.page("p6", kind="deal", deal="hartley-fleet", set={"gone": True})
        self.db.page("p7", kind="nonsense")
        o = self.down(self.db)
        self.assertIn("amount is now $41,000", o)
        self.assertIn("done: Send the contract", o)
        self.assertIn("1 to read: 2026-12-22-lee-intro", o)
        self.assertIn("WAITING FOR YOU", o)
        self.assertEqual(o.count("couldn't be used"), 3)
        self.up(self.db)
        self.assertEqual([k for k in self.db.d if k.startswith("inbox/")], ["inbox/p4"])
        self.assertNotIn("couldn't be used", self.down(self.db))  # told once
        self.ok("add", "-", "--source", "page:p4", "--at", "2026-12-22", "--title", "Junk", stdin="Sam Ortiz: a longer thing said here\nBo Li: and an answer to it")
        self.up(self.db)
        self.assertFalse([k for k in self.db.d if k.startswith("inbox/")])

    def test_forget_reaches_the_page_and_every_copy(self):
        self.there_and_back()
        self.down(self.db, self.other)
        self.d = self.home
        i = os.listdir(os.path.join(self.d, "calls"))[0][:-5]
        self.assertIn("It is still on the live page", self.ok("forget", i, "--yes"))
        self.up(self.db)
        self.assertNotIn("Priya", json.dumps(self.db.d))
        self.down(self.db, self.other)
        self.assertIn("0 calls", self.ok("list"))

    def test_a_copy_that_has_not_heard_does_not_bring_it_back(self):
        self.there_and_back()
        self.down(self.db, self.other)
        self.ok("deal", "Hartley", "amount=5")
        self.d = self.home
        self.ok("forget", os.listdir(os.path.join(self.d, "calls"))[0][:-5], "--yes")
        self.up(self.db)
        self.d = self.other
        with self.assertRaises(RuntimeError):
            self.up(self.db)
        self.down(self.db)
        self.up(self.db)
        self.assertNotIn("Priya", json.dumps(self.db.d))

    def test_an_erased_deal_stays_erased_everywhere(self):
        self.there_and_back()
        self.down(self.db, self.other)
        self.ok("deal", "Hartley", "amount=9")
        self.one("Later", talk=TALK[:3] + [("Sam Ortiz", 23, "I'll send the contract on Thursday")], facts=[])
        self.d = self.home
        self.ok("forget", "Hartley", "--deal", "--yes")
        self.up(self.db)
        self.assertNotIn("hartley", json.dumps(self.db.d).lower())
        self.down(self.db, self.other)
        self.assertIn("0 open deals", self.ok("deals"))
        self.assertIn("Every quote", self.ok("check"))
        self.up(self.db)
        self.assertNotIn("hartley-fleet", json.dumps(self.db.d).lower())

    def test_long_calls_are_kept_in_parts(self):
        self.start()
        L = [(("Sam Ortiz", "Dana Reyes")[n % 2], n, "Zoë said \"%d\" \\ 漢字 ✓ " % n + "word " * 70) for n in range(1200)]
        self.one("Long", talk=[(w, s % 3600, x) for w, s, x in L], note=None)
        db = FakeDb()
        self.up(db)
        P = [k for k in db.d if k.startswith("calls/")]
        self.assertGreater(len(P), 1)
        want = self.ok("read", "Long")
        self.down(db, os.path.join(self.tmp, "other"))
        self.assertEqual(self.ok("read", "Long"), want)
        del db.d[P[1]]  # half of it hasn't arrived
        self.assertIn("only partly read", self.down(db, os.path.join(self.tmp, "third")))

    def test_the_page_cannot_plant_a_quote_or_a_path(self):
        self.there_and_back()
        k = next(k for k in self.db.d if k.startswith("notes/"))
        n = json.loads(self.db.d[k][0]["j"])
        n["facts"][0]["quote"] = "We will sign today for a million"
        s = cloud.dump(n)
        self.db.d[k] = ({"k": "notes", "of": 1, "h": cloud.digest(s), "j": s}, 9)
        for bad in ("..%2f..%2fx", "../../x", "..\\x", ".hidden"):
            self.db.d["calls/" + bad] = ({"k": "calls", "of": 1, "h": "h", "j": "{}"}, 1)
        self.db.d["book/deals"] = ({"k": "book", "of": 1, "h": "h", "j": '{"deal":"x","at":"y","set":{"amount":"NaN!"}}'}, 9)
        o = self.down(self.db, self.other)
        self.assertIn("aren't in its transcript", o)
        self.assertIn("damaged", o)
        self.assertEqual(sorted(os.listdir(self.tmp)), ["book.jsonl", "calls", "calls.jsonl", "inbox.jsonl", "notes.jsonl", "other", "view.jsonl"])

    def test_what_the_page_is_told(self):
        self.there_and_back()
        v = json.loads(self.db.d["view/main"][0]["j"])
        self.assertNotIn("turns", next(iter(v["calls"].values())))
        self.assertEqual(v["deals"][0]["deal"]["name"], "Hartley fleet")

    def test_needs_a_page(self):
        self.start()
        self.assertIn("which page?", self.no("cloud", "out"))
        self.d = os.path.join(self.tmp, "none")
        self.assertIn("no usable settings", self.no("cloud", "in", os.devnull))


if __name__ == "__main__":
    unittest.main()
