"""The file that carries deals between Ichabod and a CRM, tested from its written format ("handoff/1"). No other plugin is needed."""
import csv, io, json, os, re, unittest
from datetime import datetime
from test_calls import C, Base, Cloud, FakeDb, read

EXAMPLE = {"format": "handoff/1", "from": "ichabod", "at": "2026-12-24T18:00:00Z", "deals": [{
    "link": "horseman:deal_7k2m9x4qa", "name": "Hartley fleet rollout", "account": "Hartley Haulage", "status": "open", "stage": "quoted", "amount": 41000, "currency": "USD", "close": "2027-01-29",
    "owner": "Sam Ortiz", "owner_email": "sam@example.com", "people": [{"name": "Dana Reyes", "email": "dana@example.com", "role": "Operations lead"}],
    "facts": {"problem": "Quotes take two days", "approver": "Lee Park, CFO"},
    "because": {"amount": {"text": "Let's do all 40 trucks, forty-one thousand is fine", "who": "Dana Reyes", "source": "ichabod:call_31"}},
    "log": [{"id": "ichabod:call_31", "kind": "call", "at": "2026-12-22T15:00:00Z", "text": "Agreed 40 trucks. CFO signs."}],
    "tasks": [{"id": "ichabod:call_31/1", "title": "Send the revised quote", "due": "2026-12-29", "owner": "Sam Ortiz"}]}]}
FIELDS = set(EXAMPLE["deals"][0]) | {"id"}
TALK = [("Sam Ortiz", 1, "Hi Dana. Shall we say the pilot is ten trucks?"), ("Dana Reyes", 5, "Finance has approved forty-one thousand for it."),
        ("Dana Reyes", 9, "We can sign on January 20th, not before."), ("Sam Ortiz", 14, "I'll send the contract and the terms on Thursday."), ("Dana Reyes", 19, "I'll get legal to look at it by Friday.")]
NOTE = {"deal": "Fleet rollout", "kind": "negotiation", "summary": "Money approved. Signing moves to 20 January.",
        "facts": [{"field": "money", "value": "41,000 approved", "quote": "Finance has approved forty-one thousand"}, {"field": "pain", "value": "Ten trucks", "quote": "the pilot is ten trucks"}],
        "next_steps": [{"who": "us", "what": "Send the contract", "due": "2026-12-24", "quote": "I'll send the contract"}, {"who": "them", "what": "Legal review", "due": "2026-12-25", "quote": "I'll get legal to look at it by Friday"}],
        "suggest": [{"set": "amount", "to": "41k", "quote": "approved forty-one thousand"}, {"set": "close", "to": "2027-01-20", "quote": "We can sign on January 20th, not before"}]}
CRM = {"link": "horseman:deal_1", "name": "Fleet rollout", "account": "Hartley Haulage", "status": "open", "stage": "quoted", "amount": 35000, "currency": "GBP", "close": "2026-12-31", "owner": "Sam Ortiz"}


class Hand(Base):
    def file(self, n, x):
        p = os.path.join(self.tmp, n)
        with open(p, "w", encoding="utf-8") as f:
            f.write(x if isinstance(x, str) else json.dumps(x))
        return p

    def load(self, *D, left=0, **top):
        code, o, e = self.run_("deals", "--load", self.file("in.json", {"format": "handoff/1", "from": "horseman", "at": "2026-12-22T10:00:00Z", "deals": list(D), **top}))
        self.assertEqual((code, f"{left} left out" in e), (left > 0,) * 2, e)
        return o + e

    def add(self, talk=TALK, source="fathom:8841", note=NOTE, **ch):
        o = self.ok("add", self.file("t.txt", "\n".join(f"{w}: {x}" for w, _, x in talk)), "--title", "Hartley", "--at", "2026-12-21T15:00:00+00:00", "--person", "Dana Reyes <dana@hartley.example>=them", *(["--source", source] if source else []))
        self.i = o.split("added ")[1].split(":")[0]
        self.note(note, **ch)

    def note(self, note=NOTE, **ch):
        self.ok("note", self.i, "-", stdin=json.dumps(dict(note, **ch)))

    def begin(self, **ch):
        self.start()
        self.load(CRM)
        self.add(**ch)

    def out(self, *a):
        code, o, self.said = self.run_("export", "handoff", *a)
        self.assertEqual(code, 0, self.said)
        x = json.loads(o)
        self.assertEqual((x["format"], x["from"]), ("handoff/1", "ichabod"))
        self.assertTrue(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", x["at"]))
        for d in x["deals"]:
            self.assertLessEqual(set(d), FIELDS)
            self.assertNotIn(None, d.values())
            self.assertTrue(all(re.search(r"(Z|[+-]\d\d:\d\d)$", l["at"]) for l in d.get("log", [])))
        return x["deals"]

    def ask(self, *a):
        return {r["set"]: r for r in json.loads(self.ok("export", "changes", *a))}

    def deals(self):
        return {d["name"]: d for d in json.loads(self.ok("export", "deals"))}


class Writes(Hand):
    def test_what_a_crm_gets(self):
        self.begin()
        d, = self.out()
        steps = [t.pop("id") for t in d["tasks"]]
        self.assertTrue(all(re.fullmatch(r"fathom:8841/\w{8}", s) for s in steps) and len(set(steps)) == 2)
        why = lambda text: {"text": text, "who": "Dana Reyes", "source": "fathom:8841"}
        self.assertEqual(d, {"id": "fleet-rollout", "link": "horseman:deal_1", "name": "Fleet rollout", "account": "Hartley Haulage", "amount": 41000, "currency": "GBP", "close": "2027-01-20",  # no stage, no status: those would be the CRM's own, perhaps out of date
                             "people": [{"name": "Dana Reyes", "email": "dana@hartley.example"}], "facts": {"money": "41,000 approved"},  # only we said the ten trucks
                             "because": {"facts.money": why("Finance has approved forty-one thousand"), "amount": why("approved forty-one thousand"), "close": why("We can sign on January 20th, not before")},
                             "log": [{"id": "fathom:8841", "kind": "call", "at": "2026-12-21T15:00:00+00:00", "text": NOTE["summary"]}],
                             "tasks": [{"title": "Send the contract", "due": "2026-12-24", "owner": "Sam Ortiz"}, {"title": "Check with Dana Reyes: Legal review", "due": "2026-12-25"}]})
        self.assertIn("£35,000", self.ok("deal", "Fleet"))  # proposing changes nothing here
        self.load(dict(CRM, amount=41000, close="2027-01-12"))  # yes to one, and to another day
        self.assertEqual({k for k in self.out()[0]} & {"amount", "close"}, set())
        self.assertEqual(self.out("--since", "2026-12-22"), [])
        self.no("export", "deals", "--since", "2026-12-22")

    def test_an_amount_has_its_currency(self):
        self.begin()
        self.load(dict(CRM, name="Vans", link="horseman:deal_2", currency=None, amount=None))
        self.ok("note", self.i, "-", stdin=json.dumps(dict(NOTE, deal="Vans")))
        d = next(d for d in self.out() if d["name"] == "Vans")
        self.assertEqual((d["amount"], d["currency"]), (41000, "USD"))

    def test_ids_never_change(self):
        two = [dict(NOTE["next_steps"][0], what=w) for w in ("Send the contract", "Send the terms")]
        self.begin(source=None, next_steps=two)
        ids = lambda: [t["id"] for t in self.out()[0]["tasks"]]
        was = ids()
        self.assertEqual({self.out()[0]["log"][0]["id"], was[0].split("/")[0]}, {"ichabod:" + self.i})
        self.note(next_steps=[two[1], two[0]])
        self.assertEqual(ids(), was[::-1])
        self.note(next_steps=two[:1])
        self.note(next_steps=[dict(two[0], what="Send Dana the contract", id="mine")])
        self.note(next_steps=[dict(two[0], what="The contract, to Dana")])
        self.assertEqual(ids(), was[:1])  # twice in other words, still the same promise
        o = self.ok("add", self.file("t2.txt", "Sam Ortiz: Hello.\n" + "\n".join(f"{w}: {x}" for w, _, x in TALK)), "--replace", self.i, "--person", "Dana Reyes=them")
        self.assertIn("added " + self.i, o)
        self.note(next_steps=two)
        self.assertEqual(ids(), was)

    def test_one_call_two_deals(self):
        for_ = lambda L, *D: [dict(x, deal=D[k % len(D)]) for k, x in enumerate(L)]
        split = {p: for_(NOTE[p], "Fleet rollout", "Vans") for p in ("facts", "next_steps", "suggest")}
        self.begin(deal=["Fleet rollout", "Vans"], **split)
        self.ok("deal", "Vans", "account=Other Ltd")
        a, b = self.out()
        self.assertEqual(a["log"], b["log"])
        self.assertEqual([len(x["tasks"]) for x in (a, b)], [1, 1])
        self.assertEqual((a.get("amount"), a.get("close"), b.get("amount"), b["close"]), (41000, None, None, "2027-01-20"))
        self.assertEqual((b.get("link"), b["status"], b["owner"], b["owner_email"]), (None, "open", "Sam Ortiz", "sam@acme.example"))
        self.assertNotIn("people", a)  # two customers on one call: nobody has said who is whose
        self.ok("deal", "Vans", "account=Hartley Haulage")
        self.assertEqual([len(x["people"]) for x in self.out()], [1, 1])

    def test_what_never_leaves(self):
        self.begin()
        us = [("Sam Ortiz", 1, "They are desperate, push them to fifty thousand then.")]
        self.one("Pipeline", talk=us, note=dict(deal="Fleet rollout", kind="internal", summary="SECRET", suggest=[{"set": "amount", "to": "50000", "quote": "push them to fifty thousand"}]))
        j = self.one("Pipeline two", talk=[(w, t, x + " Really.") for w, t, x in us], note=dict(deal="Fleet rollout", kind="other", summary="SECRET"))
        self.assertNotIn("SECRET", json.dumps(self.out()))
        self.assertIn(f"nobody from the customer is on it: {j}", self.said)
        self.assertEqual(self.ask()["amount"]["now"], 41000)
        self.assertIn("They carry fathom:8841", self.ok("forget", self.i, "--yes"))
        self.assertEqual(self.out(), [])

    def test_a_person_looks_first(self):
        self.begin()
        for to in ("41,000 a month", "€41,000", "41.000", "USD 41,000", "forty-one thousand", "10-41k"):
            self.note(suggest=[dict(NOTE["suggest"][0], to=to)])
            self.assertNotIn("amount", self.out()[0])
            self.assertIn("1 change left out", self.said)
            self.assertEqual((self.ask()["amount"]["now"], self.ask()["amount"]["ask"]), (to, "not a plain amount in GBP"))
        for to in ("£41,000", "GBP 41k", 41000):
            self.note(suggest=[dict(NOTE["suggest"][0], to=to)])
            self.assertEqual(self.out()[0]["amount"], 41000)
        self.note(suggest=[{"set": "amount", "to": "10000", "quote": "the pilot is ten trucks"}])
        self.assertNotIn("amount", self.out()[0])
        self.assertEqual((self.ask()["amount"]["who"], self.ask()["amount"]["ask"]), ("Sam Ortiz", "only we said this"))
        self.note()
        self.now("2026-12-28")
        self.load(dict(CRM, amount=39000))
        self.assertEqual({"amount", "close"} & set(self.out()[0]), {"close"})
        self.assertIn("changed on the deal after this call, 2026-12-28", self.ok("export", "changes", "--csv"))

    def test_no_means_no(self):
        self.begin()
        self.assertIn("point to £41,000", self.ok("deal", "Fleet"))
        self.ok("done", "Fleet", "amount", "--no")
        self.note()  # read again
        self.assertEqual((list(self.ask()), "amount" in self.out()[0]), (["close"], False))
        self.assertNotIn("point to £41,000", self.ok("deal", "Fleet"))
        self.assertIn("no call suggests", self.no("done", "Fleet", "amount", "--no"))
        self.note(suggest=[dict(NOTE["suggest"][0], to="42000")])  # another number is another question
        self.assertEqual(self.ask()["amount"]["now"], 42000)
        self.ok("deal", "Fleet", "status=won")
        self.assertEqual(self.ask(), {})

    def test_a_won_deal_for_a_project(self):
        self.begin()
        self.load(dict(CRM, status="won", close="2026-12-22", amount=41000), {"name": "Quiet one", "link": "horseman:deal_2", "status": "won", "close": "2026-12-20"}, {"name": "Open one", "link": "horseman:deal_3"})
        a, b = self.out()
        self.assertEqual((a["status"], a["close"], a["owner"], a.get("amount"), len(a["log"]), a["facts"]), ("won", "2026-12-22", "Sam Ortiz", None, 1, {"money": "41,000 approved"}))
        self.assertEqual(b, {"id": "quiet-one", "link": "horseman:deal_2", "name": "Quiet one", "status": "won", "close": "2026-12-20"})

    def test_somebody_who_asked_not_to_be_written_to(self):
        self.start()
        who = lambda **k: dict(CRM, people=[{"name": "Dana Reyes", **k}, {"name": "Lou Finch"}])
        self.assertIn("Fleet rollout: DO NOT CONTACT: Dana Reyes", self.load(who(do_not_contact=True)))
        self.add()
        self.assertIn("DO NOT CONTACT: Dana Reyes. They asked", self.ok("deal", "Fleet"))
        self.assertEqual(self.out()[0]["people"], [{"name": "Dana Reyes", "do_not_contact": True}])  # and no address
        self.load(CRM)  # nobody named: it stands
        self.assertIn("DO NOT CONTACT", self.ok("deal", "Fleet"))
        self.load(who(email="dana@hartley.example"))
        self.assertNotIn("DO NOT CONTACT", self.ok("deal", "Fleet"))
        self.load(who(do_not_contact=True))
        self.ok("forget", "Fleet", "--deal", "--yes")
        self.assertNotIn("Dana", read(os.path.join(self.d, "calls.json")))
        self.run_("deals", "--load", os.path.join(self.tmp, "in.json"))  # erased, so nothing of it comes back
        self.assertNotIn("Dana", read(os.path.join(self.d, "calls.json")))

    def test_a_dry_run_writes_nothing(self):
        self.begin()
        step = self.out()[0]["tasks"][0]["id"]
        files = lambda: [read(os.path.join(r, f)) for r, _, F in sorted(os.walk(self.d)) for f in sorted(F) if f.endswith((".json", ".jsonl"))]
        was, p = files(), self.file("dry.json", {"format": "handoff/1", "from": "horseman", "deals": [dict(CRM, amount=1, people=[{"name": "Dana Reyes", "do_not_contact": True}], tasks=[{"id": step, "title": "x", "done": "2026-12-22"}])]})
        self.assertIn("Nothing was saved", self.ok("deals", "--load", p, "--dry-run"))
        self.assertEqual(files(), was)

    def test_the_formats_own_word_for_what_is_wrong(self):
        self.begin(facts=[{"field": "pain", "value": "Slow", "quote": "not before"}], talk=TALK)
        d = self.out()[0]
        self.assertEqual((d["facts"], d["because"]["facts.problem"]["text"]), ({"problem": "Slow"}, "not before"))

    def test_only_a_day(self):
        self.begin()
        self.one("Later", at="2026-12-22", note=dict(deal="Fleet rollout", kind="other", summary="x"), talk=[("Sam Ortiz", 1, "Hello there"), ("Dana Reyes", 3, "Hello to you")])
        self.assertEqual(self.out()[0]["log"][1]["at"], datetime(2026, 12, 22, 12).astimezone().isoformat())
        self.ok("config", "timezone", "America/New_York")
        if C.zone("America/New_York"):  # Windows may not know it
            self.assertEqual(self.out()[0]["log"][1]["at"], "2026-12-22T12:00:00-05:00")


class Reads(Hand):
    def test_the_example(self):
        self.start()
        p = self.file("e.json", EXAMPLE)
        self.assertIn("1 deal added", self.ok("deals", "--load", p))
        self.assertIn("0 deals added, 0 changed, 1 as they were", self.ok("deals", "--load", p))
        d = self.deals()["Hartley fleet rollout"]
        self.assertEqual({k: d[k] for k in CRM}, {k: EXAMPLE["deals"][0][k] for k in CRM})
        self.ok("config", "crm", '{"stage": "status"}')  # said about another CRM
        self.assertIn("1 as they were", self.ok("deals", "--load", p))

    def test_a_crms_file(self):
        self.start()
        o = self.load(CRM, {"name": "Done", "status": "won", "close": "2026-11-03", "amount": 600.5, "currency": "EUR", "surprise": [1]}, {"name": "No day", "status": "won", "stage": "paid"}, {"name": "Bare", "stage": "Closed won"}, {"account": "No name"}, "what", left=2)
        self.assertIn("4 deals added", o)
        self.assertIn("in no quarter's total: No day", o)
        self.assertNotIn("Counted as open", o)
        D = self.deals()
        self.assertEqual((D["Done"]["status"], D["Done"]["close"], D["Done"]["amount"], D["Done"]["currency"]), ("won", "2026-11-03", 600.5, "EUR"))
        self.assertEqual((D["Bare"]["status"], D["Bare"]["stage"]), ("open", "Closed won"))  # status says it, not the stage's name
        self.load({"name": "Done", "status": None, "amount": "", "close": None})
        self.assertEqual(self.deals()["Done"], D["Done"])
        self.assertIn("reads handoff/1", self.no("deals", "--load", self.file("n.json", dict(EXAMPLE, format="handoff/2"))))
        self.assertIn("handoff out", self.no("deals", "--load", self.file("h.json", {"schema": {}, "records": []})))

    def test_which_deal(self):
        self.start()
        self.load(CRM)
        o = self.load({"name": "Fleet rollout", "account": "Other Ltd", "amount": 9}, left=1)
        self.assertIn("is Hartley Haulage's, not Other Ltd's", o)
        self.assertIn("£35,000", self.ok("deal", "Fleet"))
        self.load(dict(CRM, name="Renamed"))
        self.assertEqual([(d["link"], n) for n, d in self.deals().items()], [("horseman:deal_1", "Renamed")])
        self.load({"name": "Vans", "account": "A", "link": "horseman:deal_2"}, {"name": "Vans", "account": "B", "link": "horseman:deal_3"})
        self.load({"name": "Vans", "amount": 5}, left=1)
        self.load({"name": "Vans", "account": "B", "amount": 5})
        self.assertEqual([(d["account"], d["amount"]) for d in json.loads(self.ok("export", "deals"))[1:]], [("A", None), ("B", 5)])
        self.ok("deal", "Renamed", "link=deal_1")  # as an older export wrote it
        self.load(CRM)
        self.assertEqual(self.deals()["Fleet rollout"]["link"], "horseman:deal_1")
        for deals in (None, 7, [{"name": "Fleet rollout", "tasks": 7}], [{"name": "Fleet rollout", "tasks": [7, {"id": [1], "done": 1}]}]):
            self.run_("deals", "--load", self.file("odd.json", {"format": "handoff/1", "deals": deals}))  # odd, but no crash

    def test_whose_deal_by_id(self):
        self.begin()
        self.load({"id": "deal_1", "name": "Trucks", "amount": 36000, "currency": "GBP"})  # its own id, without the link
        self.assertEqual([(d["name"], d["link"], d["amount"]) for d in self.deals().values()], [("Trucks", "horseman:deal_1", 36000)])
        self.load(dict(CRM, link="hubspot:7", id="deal_1"))
        self.assertEqual(self.deals()["Fleet rollout"]["link"], "hubspot:7")
        self.load({"id": "p1", "name": "Fleet rollout", "account": "Hartley Haulage"}, **{"from": "tarry"})
        self.assertEqual(self.deals()["Fleet rollout"]["link"], "hubspot:7")  # an id of theirs never takes the place of the CRM's link
        self.ok("deal", "Vans", "account=Hartley Haulage")
        self.load({"link": "ichabod:vans", "name": "Ten vans", "stage": "quoted"}, **{"from": "tarry"})  # our id for it, sent back
        self.assertEqual((self.deals()["Ten vans"]["stage"], self.deals()["Ten vans"]["link"]), ("quoted", None))
        self.load(dict(CRM, id="deal_1", link=None, name="Ten vans", amount=5))  # the sender's id is no longer known here, and there is one of that name and customer
        self.assertEqual(self.deals()["Ten vans"]["link"], "horseman:deal_1")

    def test_a_move_from_another_crm(self):
        self.start()
        p = self.file("h.csv", "Deal Name,Company,Amount,Record ID\nFleet rollout,Hartley Haulage,5,501\nVans,Other,6,502\n")
        self.ok("deals", "--load", p)
        self.load(CRM, {"link": "horseman:deal_2", "name": "Vans", "account": "Third"})  # not the same customer
        self.assertEqual([(d["account"], d["link"]) for d in json.loads(self.ok("export", "deals"))], [("Hartley Haulage", "horseman:deal_1"), ("Other", "502"), ("Third", "horseman:deal_2")])
        self.assertIn("3 deals", self.ok("check"))
        self.ok("deals", "--load", p)
        self.assertEqual([d["link"] for d in json.loads(self.ok("export", "deals"))][0], "horseman:deal_1")
        self.ok("deals", "--load", self.file("n.csv", "Deal Name,Company,Record ID\nLoft,Ann Co,9\n"))
        self.assertIn("they don't both name the customer. If it is the same one: deal loft link=horseman:deal_9", self.load({"link": "horseman:deal_9", "name": "Loft"}, left=1))

    def test_dry_run(self):
        self.begin()
        x = {"format": "handoff/1", "from": "horseman", "deals": [dict(CRM, amount=41000, because={"amount": {"text": "forty-one is fine", "who": "Dana Reyes"}}, tasks=[dict(self.out()[0]["tasks"][0], done="2026-12-22")]), {"name": "Vans", "amount": 9, "currency": "EUR"}]}
        p, files = self.file("x.json", x), [os.path.join(self.d, n) for n in ("deals.jsonl", "notes/" + self.i + ".json")]
        was = [read(f) for f in files]
        o = self.ok("deals", "--load", p, "--dry-run")
        self.assertIn('Fleet rollout, amount: was £35,000, now £41,000. Because: "forty-one is fine" (Dana Reyes)', o)
        self.assertIn("New: Vans, amount €9", o)
        self.assertIn("1 deal added, 1 changed", o)
        self.assertEqual(was, [read(f) for f in files])
        self.assertIn("1 deal added, 1 changed", self.ok("deals", "--load", p))
        o = self.ok("deals", "--load", p, "--dry-run")
        self.assertIn("0 deals added, 0 changed, 2 as they were", o)
        self.assertNotIn("ticked", o)
        self.no("deals", "--dry-run")

    def test_the_same_promise_on_two_deals(self):
        step = lambda d: dict(NOTE["next_steps"][0], deal=d)
        self.begin(deal=["Fleet rollout", "Vans"], facts=[], suggest=[], next_steps=[step("Fleet rollout"), step("Vans")])
        self.ok("deal", "Vans", "account=Hartley Haulage")
        t = dict(self.out()[1]["tasks"][0], done="2026-12-22")
        self.load({"name": "Vans", "tasks": [t]})
        self.assertEqual([d["tasks"][0].get("done") for d in self.out()], [None, "2026-12-22"])

    def test_our_own_file_answers_nothing(self):
        self.begin()
        self.ok("deals", "--load", self.file("own.json", self.ok("export", "handoff")))
        self.assertIn("£35,000", self.ok("deal", "Fleet"))
        self.load(dict(CRM, amount=41000, because={"amount": {"text": "x", "who": "Dana Reyes", "source": "fathom:8841"}}))  # the CRM's yes, with our reason kept
        self.assertIn("£41,000", self.ok("deal", "Fleet"))

    def test_ticked_off_there(self):
        self.begin()
        t = [dict(x, done="2026-12-22T09:00:00Z") for x in self.out()[0]["tasks"][:1]]
        self.assertIn("1 step ticked off there", self.load(dict(CRM, tasks=t + [{"id": "horseman:task_1", "done": "2026-12-01"}, {"id": t[0]["id"], "done": "?"}])))
        self.assertNotIn("ticked", self.load(dict(CRM, tasks=t)))
        self.assertEqual([x.get("done") for x in self.out()[0]["tasks"]], ["2026-12-22", None])

    def test_other_crms_own_words(self):
        self.start()
        sf = [{"attributes": {"type": "Opportunity"}, "Id": i, "Name": n, "StageName": s, "IsWon": w, "IsClosed": c, "Amount": 5, "CloseDate": "2026-12-30", "Account": {"attributes": {}, "Name": "Hartley"}, "Owner": {"Name": "Sam Ortiz"}}
              for i, n, s, w, c in (("0065g00000AbCdEAAV", "One", "Signed", True, True), ("0065g00000AbCdFAAV", "Two", "Dead", False, True), ("0065g00000AbCdGAAV", "Three", "Won over", False, False))]
        self.assertNotIn("Counted as open", self.ok("deals", "--load", self.file("sf.json", json.dumps({"totalSize": 3, "done": True, "records": sf}))))
        got = lambda: {d["name"]: (d["status"], d["account"], d["link"]) for d in json.loads(self.ok("export", "deals"))}
        want = {"One": ("won", "Hartley", "0065g00000AbCdEAAV"), "Two": ("lost", "Hartley", "0065g00000AbCdFAAV"), "Three": ("open", "Hartley", "0065g00000AbCdGAAV")}
        self.assertEqual(got(), want)
        self.assertIn("0 deals added, 0 changed, 2 as they were", self.ok("deals", "--load", self.file("report.csv", "Opportunity ID,Opportunity Name,Close Date\n0065g00000AbCdE,One,2026-12-30\n0065g00000AbCdF,Two,2026-12-30\n")))
        self.assertEqual(got(), want)  # a report without the stage reopens nothing
        o = self.ok("deals", "--load", self.file("j.csv", "id,name,status,price\n1,Kitchen,quoted,42\n2,Loft,paid,6\n"))
        self.assertIn("No column was taken for amount, close. Not used: price", o)
        self.assertIn("Counted as open, by stage: quoted, paid", o)
        self.ok("config", "crm", '{"amount": "price"}')
        self.ok("config", "crm", '{"won": ["Paid"]}')
        self.assertIn("counted as today: Loft", self.ok("deals", "--load", self.file("j.csv", "id,name,status,price\n1,Kitchen,quoted,42\n2,Loft,paid,6\n")))
        self.now("2027-03-01")
        self.assertIn("2 as they were", self.ok("deals", "--load", os.path.join(self.tmp, "j.csv")))  # won once, not every day
        self.assertIn("crm says what", self.no("config", "crm", '{"colour": "x"}'))
        self.assertIn("that is One in the CRM", self.no("deal", "Kitchen", "link=0065g00000AbCdE"))

    def test_not_in_the_crms_own_folder(self):
        os.makedirs(self.d)
        self.file("calls/crm.json", "{}")
        self.assertIn("a folder beside it", self.no("init", "--team", "Sam"))
        self.file("calls/calls.json", "[]")
        self.assertIn("a folder beside it", self.no("list"))


class OnThePage(Hand):
    up, down = Cloud.up, Cloud.down

    def test_two_sessions(self):
        self.begin()
        db, home, other = FakeDb(), self.d, os.path.join(self.tmp, "other")
        self.up(db)
        self.down(db, other)
        self.ok("done", "Fleet", "amount", "--no")
        self.up(db)
        self.d = home
        self.ok("done", "Fleet", "legal review")  # both have changed
        self.assertNotIn("changed in both places", self.down(db))
        self.assertEqual(list(self.ask()), ["close"])
        self.assertEqual(sum("done" in t for t in self.out()[0]["tasks"]), 1)


if __name__ == "__main__":
    unittest.main()
