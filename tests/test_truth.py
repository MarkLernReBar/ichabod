"""What a forecast may rest on: the buyer's words, read the right way round, and nothing quietly forgotten."""
import json, os, unittest
from test_calls import NOTE, TALK, Base, C, FakeDb, read
import test_calls

SAM, DANA = "Sam Ortiz", "Dana Reyes"
GOOD = [(SAM, 1, "How would this get decided, and by when?"), (DANA, 6, "Priya Nair signs it. She approved the budget on Wednesday."), (DANA, 15, "We need it live by the first of February."), (SAM, 22, "I'll send the contract on Monday."), (DANA, 28, "Good, and we will sign on the sixth of January.")]
FACTS = [{"field": "approver", "value": "Priya Nair", "quote": "Priya Nair signs it"}, {"field": "money", "value": "Approved", "quote": "She approved the budget on Wednesday"}, {"field": "timing", "value": "Live by 1 February", "quote": "live by the first of February"}]
STEPS = [{"who": "us", "what": "Send the contract", "due": "2026-12-28", "quote": "I'll send the contract on Monday"}, {"who": "them", "what": "Sign", "due": "2027-01-06", "quote": "we will sign on the sixth of January"}]


class Truth(Base):
    def call(self, talk, title="Hartley one", at="2026-12-21", **n):
        """A call on Hartley fleet with only what is given in its note: (its id, what saving it said)."""
        i = self.ok("add", "-", "--title", title, "--at", at, stdin=test_calls.vtt(talk)).split("added ")[1].split(":")[0]
        note = dict({"deal": "Hartley fleet", "account": "Hartley", "kind": "demo", "summary": "x"}, **n)
        return i, self.ok("note", i, "-", stdin=json.dumps(note))

    def good(self, **ch):
        self.start()
        r = self.call(GOOD, **dict({"facts": FACTS, "next_steps": STEPS}, **ch))
        self.ok("deal", "Hartley", "amount=250000", "close=2027-01-29")
        return r

    forecast = lambda self: self.ok("forecast", "--by", "2027-03-31")
    deal = lambda self: self.ok("deal", "Hartley fleet")

    def try_quote(self, quote, *said):
        """Is this quote taken from what the buyer said? (yes or no, what was printed)"""
        if not hasattr(self, "ids"):
            self.start()
            self.ids = []
        talk = "\n".join(f"{w}: {x}" for w, x in [(SAM, f"Hello and welcome to call number {len(self.ids)}.")] + [t if isinstance(t, tuple) else (DANA, t) for t in said])
        self.ids.append(C.add(C.Book(self.d), talk, title=f"q {len(self.ids)}", at="2026-12-21")[0])
        code, o, e = self.run_("note", self.ids[-1], "-", stdin=json.dumps({"kind": "demo", "summary": "x", "facts": [{"field": "timing", "value": "v", "quote": quote}]}))
        return code == 0, o + e

    # A: what counts as backing
    def test_a_healthy_deal_is_backed_and_shows_the_words(self):
        self.good()
        o = self.forecast()
        self.assertIn("Backed by the buyer: $250,000", o)
        for w in ('who signs: "Priya Nair signs it" (Dana Reyes', 'the money: "She approved the budget on Wednesday"', 'when they need it: "live by the first of February"'):
            self.assertIn(w, o)
        self.assertNotIn("!!", self.ok("deals"))

    def test_words_against_the_deal_never_back_it(self):
        """Every box was filled, with "nobody knows who signs", "there is no budget" and "we might look in 2028", and it was forecast as backed."""
        self.start()
        talk = [(SAM, 1, "Who signs, and is there money?"), (DANA, 6, "Nobody knows who signs. There is no budget this year."), (DANA, 15, "We might look in 2028."), (SAM, 20, "I will call you on January 5.")]
        F = [{"field": f, "value": v, "quote": q, "against": True} for f, v, q in (("approver", "Nobody knows", "Nobody knows who signs"), ("money", "None this year", "There is no budget this year"), ("timing", "2028 perhaps", "We might look in 2028"))]
        self.call(talk, facts=F, next_steps=[{"who": "us", "what": "Call Dana", "due": "2027-01-05", "quote": "I will call you on January 5"}])
        self.ok("deal", "Hartley", "amount=250000", "close=2027-01-15", "call=commit")
        o = self.forecast()
        self.assertIn("Taken on trust: $250,000", o)
        self.assertIn("Against it (money): None this year", o)
        self.assertIn("THE REP CALLS THIS COMMIT", o)
        d = self.deal()
        self.assertIn('!! Against it (approver): Nobody knows. "Nobody knows who signs" (Dana Reyes', d)
        self.assertIn("3 of 9 things that matter, 3 of them against it", d)
        s = json.loads(self.ok("deal", "Hartley fleet", "--json"))
        self.assertEqual(s["against"], ["approver", "timing", "money"])

    def test_one_thing_against_it_is_enough(self):
        i, _ = self.good()
        self.assertIn("Backed", self.forecast())
        self.call([(SAM, 1, "Anything new since then?"), (DANA, 5, "I am leaving on the eighth. We will sign on the sixth of January.")], "Hartley two", "2026-12-22",
                  facts=[{"field": "champion", "value": "Dana, leaving 8 January", "quote": "I am leaving on the eighth", "against": True}], next_steps=[dict(STEPS[1], quote="We will sign on the sixth of January")])
        self.assertNotIn("Backed by the buyer", self.forecast())
        o = self.call([(SAM, 1, "Who takes over from Dana?"), ("Lee Park", 5, "I do, and I want this. We will sign on the sixth of January.")], "Hartley three", "2026-12-23",
                      facts=[{"field": "champion", "value": "Lee Park", "quote": "I do, and I want this"}], next_steps=[dict(STEPS[1], quote="We will sign on the sixth of January")])[1]
        self.assertIn('NO LONGER AGAINST IT on Hartley fleet: champion. It was "I am leaving on the eighth" (Dana Reyes, 2026-12-22). Now "I do, and I want this"', o)
        self.assertIn("Backed by the buyer: $250,000", self.forecast())

    def test_against_on_one_call_is_not_hidden_by_a_kinder_line_on_it(self):
        self.good(facts=[dict(FACTS[1], against=True, value="Only half"), *FACTS])
        self.assertIn("Against it (money): Only half", self.deal())

    def test_against_is_true_or_left_out(self):
        self.start()
        i = self.one(note=None)
        self.assertIn("facts 1: against is true, or left out", self.no("note", i, "-", stdin=json.dumps(dict(NOTE, facts=[dict(NOTE["facts"][0], against="yes")]))))
        self.ok("note", i, "-", stdin=json.dumps(dict(NOTE, facts=[dict(NOTE["facts"][0], against=False)])))
        self.assertNotIn("against", read(os.path.join(self.d, "notes", i + ".json")))

    def test_our_own_promise_does_not_back_a_deal(self):
        o = self.good(next_steps=STEPS[:1])[1]
        self.assertIn("in our words only", o)
        f = self.forecast()
        self.assertIn("Partly backed: $250,000", f)
        self.assertIn("no coming step with a date in the buyer's own words", f)

    # B: promises
    def test_a_late_promise_outlives_the_next_call(self):
        """It stays in sight, in the forecast too, until somebody ticks it. They have talked since and it may be kept, so it lowers nothing."""
        self.good()
        self.now("2026-12-30")
        self.assertIn("!! We owe: Send the contract (due 2026-12-28)", self.deal())
        self.call([(SAM, 1, "Just a short one today."), (DANA, 5, "Fine. We will sign on the sixth of January.")], "Hartley two", "2026-12-29", facts=[], next_steps=[dict(STEPS[1], quote="We will sign on the sixth of January")])
        d = self.deal()
        self.assertIn("!! We owe: Send the contract (due 2026-12-28)", d)
        self.assertIn("done 'Hartley fleet' '<what>' --on <day>", d)
        self.assertRegex(self.forecast(), "Backed by the buyer.*\n.*We owe: Send the contract")
        self.ok("done", "Hartley", "contract", "--on", "2026-12-28")
        self.assertNotIn("We owe", self.deal() + self.forecast())
        self.assertIn("Backed by the buyer", self.forecast())

    def test_a_meeting_that_was_held_is_not_owed(self):
        self.start()
        talk = [(SAM, 1, "Let me book the demo for the seventeenth, and I'll send the deck on the seventeenth."), (DANA, 6, "The seventeenth is good.")]
        q = "Let me book the demo for the seventeenth"
        self.call(talk, at="2026-12-10", next_steps=[{"who": "us", "what": w, "due": "2026-12-17", "quote": q} for w in ("Demo with Dana", "Call Dana", "Second demo on 17 December", "Send the demo video", "Call legal", "Bring our engineer to the demo")])
        late = lambda: [l.split("We owe: ")[1].split(" (")[0] for l in self.deal().splitlines() if "We owe" in l]
        self.assertEqual(len(late()), 6)
        self.call([(SAM, 1, "So this is the demo."), (DANA, 6, "It looks good.")], "Hartley two", "2026-12-18")
        self.assertEqual(late(), ["Send the demo video", "Bring our engineer to the demo"])

    def test_a_promise_made_again_is_one_promise(self):
        self.good()
        self.call([(SAM, 1, "I'll send the contract on the fourth instead."), (DANA, 5, "All right.")], "Hartley two", "2026-12-22", next_steps=[dict(STEPS[0], due="2027-01-04", quote="I'll send the contract on the fourth")])
        self.now("2026-12-30")
        self.assertNotIn("We owe", self.deal())
        self.now("2027-01-05")
        self.assertEqual(self.deal().count("We owe: Send the contract"), 1)

    # C: a worry without `handled`
    def test_a_worry_nobody_said_was_settled_is_open(self):
        o = self.good(topics=[{"type": "risk", "about": "audit in March", "quote": "live by the first of February"}, {"type": "price", "about": "budget year", "quote": "approved the budget"}])[1]
        self.assertIn("counted as open: audit in March", o)
        self.assertIn("Not counted as a worry: budget year", o)
        d = self.deal()
        self.assertIn("Left unanswered: audit in March", d)
        self.assertNotIn("Left unanswered: budget year", d)
        self.ok("done", "Hartley", "audit", "--worry")
        self.assertNotIn("Left unanswered", self.deal())

    # D: quotes that turn the meaning round
    def test_quotes_that_will_not_hold(self):
        for q, *said in (("promise January", "I don't think there is any way we could ever promise January"), ("we will sign in January", "If the board says yes, which I doubt, we will sign in January"),
                         ("We have the budget approved", "We have the budget approved? No."), ("we will buy from you", "It is unlikely we will buy from you"), ("sign in January", "We are unable to sign in January"),
                         ("approved the budget", "The board has not", "approved the budget"), ("approved the budget", "The board has not", (SAM, "Mm-hm."), "approved the budget"), ("we are ready", "I'm not sure we are ready")):
            taken, o = self.try_quote(q, *said)
            self.assertFalse(taken, q)
            self.assertIn("leaves out a word that turns it round", o)

    def test_words_that_both_sides_said(self):
        """ "And Priya signs it?" "Priya signs it." was put down as only our word."""
        self.start()
        talk = [(SAM, 1, "And Priya signs it?"), (DANA, 6, "Priya signs it. She likes the plan."), (SAM, 12, "I'll send the contract."), (DANA, 18, "I'll send the contract back on Friday.")]
        i, _ = self.call(talk, facts=[{"field": "approver", "value": "Priya", "quote": "Priya signs it"}], next_steps=[{"who": "us", "what": "Send the contract", "quote": "I'll send the contract"}, {"who": "them", "what": "Send it back", "quote": "I'll send the contract"}])
        n = C.Book(self.d).notes[i]
        self.assertEqual([(x["line"], x["side"]) for x in n["facts"] + n["next_steps"]], [(2, "them"), (3, "us"), (4, "them")])
        talk[1] = (DANA, 6, "I doubt Priya signs it.")  # their words turn it round: then it is still only ours
        i, _ = self.call(talk, title="Hartley two", facts=[{"field": "approver", "value": "Priya", "quote": "Priya signs it"}])
        self.assertEqual(C.Book(self.d).notes[i]["facts"][0]["side"], "us")

    def test_quotes_that_hold(self):
        for q, *said in (("we can meet on the sixth", "No, we can meet on the sixth."), ("Priya signs everything", "We don't need the board because Priya signs everything."), ("we will sign in January", "There's no doubt we will sign in January."),
                         ("sign in January", "I can't wait to sign in January."), ("we will sign in January", "That's not a problem, we will sign in January."), ("Priya signs anything", "I'm not sure about the date but Priya signs anything over twenty."),
                         ("The budget is approved", "No we can't", (SAM, "Mm-hm."), "The budget is approved"), ("we start on Monday", "I don't think so, we start on Monday"), ("Is there a budget? No", "Is there a budget? No."), ("wouldn't sign without Priya", "We wouldn't sign without Priya")):
            taken, o = self.try_quote(q, *said)
            self.assertTrue(taken, q + o)

    def test_a_condition_a_question_or_a_gap_is_shown(self):
        for q, said, why in (("We will sign ... in January", "We will sign with Samsara this week and maybe look at you in January", "words are left out of the middle"), ("we will sign in January", "Well, we will sign in January if legal is done.", 'add "against": true'),
                             ("could we sign in January", "So could we sign in January?", "it is a question"), ("The budget is approved", "The budget is approved. But not for this.", 'the next sentence starts with "but"')):
            taken, o = self.try_quote(q, said)
            self.assertTrue(taken)
            self.assertIn(why, o)
            self.assertIn(said, o)

    # E, F
    def test_saving_shows_each_claim_beside_its_words(self):
        o = self.good()[1]
        self.assertIn("facts 3, timing: Live by 1 February\n      Dana Reyes, line 2: Priya Nair signs it. She approved the budget on Wednesday. We need it live by the first of February.", o)
        self.assertIn("The words are there. Whether they mean what you wrote is for you to check", o)
        self.assertIn("next_steps 1, us: Send the contract, due 2026-12-28\n      Sam Ortiz, line 3: I'll send the contract on Monday.\n        then Dana Reyes: ", o)  # a day may be turned down in the next breath

    def test_the_second_look_stays_short(self):
        self.start()
        long = " ".join(f"and if thing {k} works we may carry on" for k in range(40))
        talk = [(SAM, 1, "Go on.")] + [(DANA, 9 + 9 * k, f"{long} point number {k} here if so {long}") for k in range(25)]
        P = [{"quote": f"point number {k} here"} for k in range(25)]
        o = self.call(talk, facts=[dict(x, field="pain", value=f"claim {k} " * 60) for k, x in enumerate(P[:9])], topics=[dict(x, type="risk", about=f"worry {k}", handled=False) for k, x in enumerate(P[9:17])], next_steps=[dict(x, who="them", what=f"step {k}") for k, x in enumerate(P[17:])])[1]
        self.assertLess(len(o), 13000)
        self.assertEqual(o.count("point number"), 17)  # the facts and the steps, not each worry with an "if" beside it

    def test_a_step_in_the_wrong_mouth(self):
        o = self.good(next_steps=[dict(STEPS[0], who="them"), dict(STEPS[1], who="us")])[1]
        self.assertIn("their step, but the words are ours", o)
        self.assertIn("our step, in the buyer's words", o)

    def test_a_settled_worry_is_shown_beside_what_closed_it(self):
        self.good(topics=[{"type": "objection", "about": "setup time", "quote": "We need it live by the first of February", "handled": False}])
        yes = {"type": "objection", "about": "setup time", "handled": True}
        talk = [(SAM, 1, "So setup is fine now."), (DANA, 5, "The weather is lovely here.")]
        self.assertIn("NOT SETTLED on Hartley fleet: setup time", self.call(talk, "Hartley two", "2026-12-22", topics=[dict(yes, quote="setup is fine now")])[1])
        o = self.call(talk + [(DANA, 9, "Bye.")], "Hartley three", "2026-12-22", topics=[dict(yes, quote="The weather is lovely")])[1]
        self.assertIn('SETTLED on Hartley fleet: setup time. It was "We need it live by the first of February" (Dana Reyes, 2026-12-21). Closed by "The weather is lovely" (Dana Reyes, line 2)', o)

    # G
    def test_a_score_without_a_quote_is_named(self):
        self.start()
        i = self.one(note=None)
        e = self.no("note", i, "-", stdin=json.dumps(dict(NOTE, scores=[{"key": "agenda", "score": 0, "why": "x"}, {"key": "objection", "score": 1, "why": "x"}])))
        self.assertIn("scores 2 (objection: Answered a worry by asking about it first): a 1 needs a quote. Only a 0 can go without", e)
        self.assertNotIn("scores 1", e)

    # H
    def test_said_counts_who_raised_it_not_who_settled_it(self):
        self.good(topics=[{"type": "objection", "about": "price too high", "quote": "approved the budget on Wednesday", "handled": False}])
        self.call([(SAM, 1, "And the price?"), (DANA, 5, "The price is fine by us.")], "Hartley two", "2026-12-22", topics=[{"type": "objection", "about": "price too high", "quote": "The price is fine by us", "handled": True}])
        self.assertIn("price too high. 1 call, 1 deal worth $250,000, settled on 1\n", self.ok("said"))

    # I
    def test_the_buyers_number_beside_the_crms(self):
        self.good(suggest=[{"set": "amount", "to": "68000", "quote": "She approved the budget on Wednesday"}, {"set": "close", "to": "2027-01-30", "quote": "live by the first of February"}])
        o = self.forecast()
        self.assertIn("Backed by the buyer: $250,000", o)
        self.assertIn('The buyer\'s words point to $68,000, but the deal says $250,000: "She approved the budget on Wednesday" (Dana Reyes)', o)
        self.assertIn("The buyer's words point to 2027-01-30, but the deal says 2027-01-29", o)
        self.ok("deal", "Hartley", "amount=68000", "close=2027-01-30")
        self.assertNotIn("words point to", self.forecast())

    def test_calls_waiting_are_not_no_calls(self):
        self.start()
        self.ok("deal", "Brava rollout", "account=Brava", "amount=9000", "close=2026-12-30")
        self.assertIn("No call has been read for it", self.ok("deals"))
        self.one("Brava: first call", note=None)
        self.assertIn("1 call waiting to be read, so nothing backs it yet", self.ok("deals"))
        o = self.ok("forecast", "--by", "2026-12-31")
        self.assertIn("      1 call waiting to be read", o)
        self.assertIn("1 call waiting to be read, and not in any of this", o)

    # J
    def test_coach_says_what_the_period_leaves_out(self):
        self.start()
        self.one(at="2026-12-21")
        self.assertNotIn("earlier call", self.ok("coach", "Sam"))
        self.one("Old", at="2026-10-01", talk=TALK + [(DANA, 50, "Bye.")])
        self.assertIn("1 earlier call not in this, back to 2026-10-01. For all of them: coach --days 82", self.ok("coach", "Sam"))
        self.assertNotIn("earlier call", self.ok("coach", "Sam", "--days", "82"))
        self.now("2027-03-01")
        self.assertIn("2 earlier calls not in this", self.ok("coach"))

    # K
    def test_what_somebody_heard(self):
        self.good(facts=[FACTS[0], FACTS[2], dict(FACTS[1], against=True, value="Not approved")], topics=[{"type": "objection", "about": "price too high", "quote": "approved the budget", "handled": False}])
        self.now("2027-01-08")
        self.assertIn("Quiet for 18 days", self.deal())
        self.assertIn("so nothing was saved", self.no("heard", "Hartley", "fine", "--who", "Helen Ward", "--settles", "weather"))
        self.assertIn("who heard it?", self.no("heard", "Hartley", "fine", "--who", "Helen Ward", "--by", "Nobody"))
        self.assertIn("hasn't come yet", self.no("heard", "Hartley", "fine", "--who", "Helen Ward", "--on", "2027-02-01"))
        self.ok("heard", "Hartley", "the price is fine", "--who", "Helen Ward", "--on", "2027-01-07", "--by", "sam", "--settles", "price")
        d = self.deal()
        self.assertIn("Helen Ward, 2027-01-07, on Sam Ortiz's word: the price is fine (about: price too high)", d)
        self.assertNotIn("Quiet for", d)
        self.assertNotIn("Left unanswered", d)
        self.assertIn("If you heard it settled: heard", self.no("done", "Hartley", "money"))
        self.ok("heard", "Hartley", "the money is approved now", "--who", "Helen Ward", "--settles", "money")
        d = self.deal()
        self.assertIn(" ! Against it (money): Not approved. Since then, on Sam Ortiz's word, no recording: the money is approved now", d)
        self.ok("done", "Hartley", "contract")
        self.assertNotIn("Backed by the buyer", self.forecast())  # one person's word backs nothing

    def test_what_was_heard_reaches_every_copy(self):
        self.good()
        db, home, other = FakeDb(), self.d, os.path.join(self.tmp, "other")
        up, down = lambda: test_calls.Cloud.up(self, db), lambda d: test_calls.Cloud.down(self, db, d)
        up()
        down(other)
        self.ok("heard", "Hartley", "all fine here", "--who", "Helen Ward")
        self.d = home
        self.ok("heard", "Hartley", "send it soon", "--who", "Lee Park")
        up()
        down(other)
        up()
        down(home)
        for self.d in (home, other):
            self.assertEqual(self.deal().count("on Sam Ortiz's word"), 2)
        for l in read(os.path.join(home, "deals.jsonl")).splitlines():  # 0.5.3 refuses the whole history over one field it doesn't know
            for k, v in json.loads(l)["set"].items():
                C.deal_value(k, v)

    # L
    def test_today(self):
        self.good(next_steps=STEPS + [{"who": "us", "what": "Demo with Priya", "due": "2026-12-23", "quote": "I'll send the contract on Monday"}, {"who": "us", "what": "Find a reference", "quote": "I'll send the contract on Monday"}])
        o = self.ok("today")
        self.assertIn("  Hartley fleet: Send the contract, due 2026-12-28. \"I'll send the contract on Monday\"", o)
        self.assertIn("Find a reference, no date, said 2026-12-21", o)
        self.assertIn("MEETINGS AGREED\n  Hartley fleet: Demo with Priya, due 2026-12-23", o)
        self.assertIn("CLOSING NEXT\n  Hartley fleet, $250,000, 2027-01-29", o)
        self.assertNotIn("LATE", o)
        self.assertNotIn("QUIET", o)
        self.now("2027-01-06")
        o = self.ok("today")
        self.assertIn("due 2026-12-28 LATE", o)
        self.assertIn("THEY OWE\n  Hartley fleet: Sign, due 2027-01-06 TODAY", o)
        self.assertIn("QUIET TOO LONG\n  Hartley fleet, $250,000: quiet for 16 days", o)
        self.ok("deal", "Hartley", "status=lost")
        self.assertIn("Nothing is waiting for anybody", self.ok("today"))

    def test_today_stays_short(self):
        self.start()
        b = C.Book(self.d)
        for k in range(30):
            b.new_deal(f"Deal number {k}", amount=1000, close="2026-12-30")
        self.assertLess(len(self.ok("today").splitlines()), 12)
        self.assertIn("and 22 more", self.ok("today"))


if __name__ == "__main__":
    unittest.main()
