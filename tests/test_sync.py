"""What two copies of a folder, a page and a second reading must never do to each other. python3 -m unittest tests/test_sync.py"""
import json, os, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import random_histories
from test_calls import C, Base, FakeDb, TALK, cloud, read, vtt
from test_calls import Cloud as OnThePage

S, D = "Sam Ortiz", "Dana Reyes"
turns = lambda *T: [(w, i * 8, x) for i, (w, x) in enumerate(T)]
LEE = turns((S, "Hello Lee, how are you?"), ("Lee Park", "We lose two days a month to paperwork."))


def page_id(ms, tail="abcdef"):
    s = ""
    while ms:
        ms, k = divmod(int(ms), 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[k] + s
    return "p" + s + tail


class Copies(Base):
    up, down = OnThePage.up, OnThePage.down

    def pair(self):
        self.db, self.a, self.b = FakeDb(), self.d, os.path.join(self.tmp, "b")
        self.up(self.db)
        self.down(self.db, self.b)  # and we are on b

    def note(self, i, **k):
        return self.run_("note", i, "-", stdin=json.dumps(dict({"kind": "demo", "summary": "x"}, **k)))

    def noted(self, i, **k):
        code, o, e = self.note(i, **k)
        self.assertEqual(code, 0, e)
        return o

    def saved(self, i):
        return json.loads(read(os.path.join(self.d, "notes", i + ".json")))

    def fact(self, f, name="Hartley"):
        return next(r for r in json.loads(self.ok("export", "deals")) if name in r["name"])[f]

    def same_everywhere(self):
        for d in (self.a, self.b, self.a, self.b):
            self.down(self.db, d)
            self.up(self.db)
        files = lambda d: {f"{p}/{f}": json.loads(read(os.path.join(d, p, f))) for p in ("calls", "notes") if os.path.isdir(os.path.join(d, p)) for f in os.listdir(os.path.join(d, p))}
        self.assertEqual(files(self.a), files(self.b))
        self.assertEqual(self.up(self.db), 0)
        self.assertIn("Every quote", self.ok("check"))


class Together(Copies):
    def test_no_to_other_deals_here_and_a_tick_there(self):
        """The sync crashed on every try from then on."""
        self.start()
        i = self.one()
        self.pair()
        self.ok("only", i)
        self.up(self.db)
        self.d = self.a
        self.ok("done", "Hartley", "contract")
        self.down(self.db)
        self.assertTrue(self.saved(i)["next_steps"][0]["done"])
        self.assertTrue(self.saved(i)["only"])

    def test_two_calls_with_one_title_on_one_day(self):
        """One of them, with its note, was lost everywhere. Now both stay, whichever copy goes up first."""
        for first in ("a", "b"):
            with self.subTest(first):
                self.setUp()
                self.start()
                self.ok("deal", "Zed", "amount=1")
                self.pair()
                i = self.one("Intro call", talk=LEE, note=None)
                self.noted(i, deal="Park", next_steps=[{"who": "them", "what": "Stop paperwork", "quote": "two days a month to paperwork"}])
                self.d = self.a
                self.assertEqual(self.one("Intro call"), i)
                self.d = getattr(self, first)
                self.up(self.db)
                self.d = self.b if first == "a" else self.a
                self.assertIn("two different calls", self.down(self.db))
                self.same_everywhere()
                self.assertIn("2 calls", self.ok("list"))
                self.assertIn("1 lines on 1 of 2", self.ok("find", "paperwork"))
                for name, words in (("Park", "two days a month"), ("Hartley fleet", "four months")):
                    self.assertIn(words, json.dumps([n for _, n in C.deal_calls(C.Book(self.d), C.Book(self.d).deal(name)["id"])]))

    def test_erasing_a_call_leaves_another_with_its_name(self):
        """Forgetting a call here also erased a different call there, because both had the same title and day."""
        for first in ("a", "b"):
            with self.subTest(first):
                self.setUp()
                self.start()
                self.pair()
                self.one("Intro call", talk=LEE, note=None)
                self.d = self.a
                self.ok("forget", self.one("Intro call"), "--yes")
                self.d = getattr(self, first)
                self.up(self.db)
                self.d = self.b if first == "a" else self.a
                self.down(self.db)
                self.same_everywhere()
                self.assertIn("1 lines on 1 of 1", self.ok("find", "paperwork"))
                self.assertNotIn("Priya", json.dumps([x for p, x in self.db.d.items() if not p.startswith("book")]))

    def test_a_call_that_053_put_over_another(self):
        """0.5.3 writes its call over the one on the page. The copy that has the lost one brings it back."""
        self.start()
        i = self.one("Intro call")
        self.pair()
        c = json.loads(read(os.path.join(self.d, "calls", i + ".json")))
        c.update(mark="0" * 12, turns=[dict(c["turns"][0], text="Hello Lee, how are you?"), dict(c["turns"][1], text="We lose two days a month to paperwork.")])
        s = cloud.dump(c)
        self.db.d["calls/" + i] = {"k": "calls", "of": 1, "h": cloud.digest(s), "j": s}, 5
        self.down(self.db)
        self.same_everywhere()
        self.assertIn("2 calls", self.ok("list"))
        self.assertIn("four months", self.ok("find", "four months"))

    def test_a_side_put_right_on_one_copy(self):
        """A colleague's words came back as the buyer's when the other copy had touched the note."""
        self.start()
        i = self.one(talk=turns((S, "Hello all of you today."), ("Lee Park", "Finance has approved forty thousand."), (S, "I'll send the contract tomorrow.")), note=None)
        self.noted(i, deal="Hartley", facts=[{"field": "money", "value": "40k", "quote": "Finance has approved forty thousand"}], next_steps=[{"who": "us", "what": "Send contract", "quote": "I'll send the contract tomorrow"}])
        self.pair()
        self.ok("done", "Hartley", "contract")
        self.d = self.a
        self.ok("who", i, "Lee Park", "Lee Park", "us")
        self.up(self.db)
        self.down(self.db, self.b)
        self.assertIsNone(self.fact("money"))
        self.same_everywhere()
        self.assertIsNone(self.fact("money"))
        self.assertTrue(self.saved(i)["next_steps"][0]["done"])

    def replaced(self):
        self.start()
        i = self.one(talk=turns((D, "Hello Sam. Finance approved forty thousand for this."), (S, "Fine by me then.")), note=None)
        self.noted(i, deal="Hartley", facts=[{"field": "money", "value": "40k", "quote": "Finance approved forty thousand"}])
        self.pair()
        self.d = self.a
        self.ok("add", "-", "--replace", i, stdin="Dana Reyes: Hello Sam.\nSam Ortiz: Finance approved forty thousand for this. Fine by me then.\n")
        return i

    def test_a_call_put_right_with_replace(self):
        """Its old note, which had our words as the buyer's, came back from the page or from the other copy."""
        self.replaced()
        self.down(self.db)
        self.assertIn("NOT READ YET", self.ok("list"))
        self.up(self.db)
        self.assertFalse([p for p in self.db.d if p.startswith("notes/")])
        self.assertIn("Read it again", self.down(self.db, self.b))
        self.same_everywhere()
        self.assertIn("NOT READ YET", self.ok("list"))

    def test_a_replaced_call_and_a_note_from_053(self):
        """The same, where the note was written by 0.5.3 and doesn't say which transcript it is from."""
        self.start()
        i = self.one(talk=turns((D, "Hello Sam. Finance approved forty thousand for this."), (S, "Fine by me then.")), note=None)
        self.noted(i, deal="Hartley", facts=[{"field": "money", "value": "40k", "quote": "Finance approved forty thousand"}])
        n = self.saved(i)
        del n["mark"]
        C.save(os.path.join(self.d, "notes", i + ".json"), n)
        self.pair()
        self.ok("add", "-", "--replace", i, stdin="Dana Reyes: Hello Sam.\nSam Ortiz: Finance approved forty thousand for this. Fine by me then.\n")
        self.down(self.db)
        self.assertIn("NOT READ YET", self.ok("list"))
        self.same_everywhere()
        self.assertIn("NOT READ YET", self.ok("list"))

    def test_a_replaced_call_read_again(self):
        i = self.replaced()
        self.noted(i, deal="Hartley", facts=[{"field": "money", "value": "40k", "quote": "Finance approved forty thousand"}])
        self.up(self.db)
        self.assertNotIn("Read it again", self.down(self.db, self.b))
        self.same_everywhere()
        self.assertEqual(self.saved(i)["facts"][0]["who_said"], S)

    def test_a_tick_here_and_a_new_reading_there(self):
        """Ticking a step here threw away the note that was written again there."""
        self.start()
        i = self.one()
        self.pair()
        n = {k: v for k, v in self.saved(i).items() if k not in ("call", "mark", "deal")}
        self.noted(i, **dict(n, deal="Hartley fleet", summary="Read again"))
        self.up(self.db)
        self.d = self.a
        self.ok("done", "Hartley", "contract")
        self.assertNotIn("changed in both", self.down(self.db))
        self.same_everywhere()
        self.assertEqual(self.saved(i)["summary"], "Read again")
        self.assertTrue(self.saved(i)["next_steps"][0]["done"])


    def test_a_damaged_file_does_not_stop_a_sync(self):
        self.start()
        self.one()
        self.pair()
        with open(os.path.join(self.d, "calls", "2026-12-01-cut.json"), "w") as f:
            f.write('{"id": "2026-12-0')
        self.assertIn("Folder updated", self.down(self.db))


class Names(Copies):
    def test_a_short_name_inside_another(self):
        """A note for Arc was filed under Search Co."""
        self.start()
        self.ok("deal", "Search Co rollout", "amount=1000")
        i = self.one(note=None)
        self.assertIn("New deal: Arc", self.noted(i, deal="Arc", account="Arc Ltd"))
        self.assertEqual(self.saved(i)["deal"], "arc")

    def test_which_deal_a_name_means(self):
        self.start()
        for x in ("Hartley fleet", "Arc Light fit-out", "Brava fuel", "Brava cards"):
            self.ok("deal", x, "account=" + " ".join(x.split()[:-1]))
        i = self.one(note=None)
        self.assertIn("could be Arc Light fit-out", self.note(i, deal="Arc")[2])
        for name, want in (("hartley  FLEET", "hartley-fleet"), ("The Hartley fleet deal", "hartley-fleet"), ("Hartley", "hartley-fleet"), ("arc-light-fit-out", "arc-light-fit-out")):
            o = self.noted(i, deal=name)
            self.assertEqual(self.saved(i)["deal"], want, name)
            self.assertNotIn("New deal", o)
        self.assertIn("Brava fuel or Brava cards", self.note(i, deal="Brava")[2])
        self.assertIn("4 open deals", self.ok("deals"))  # and nothing was made on the way
        self.assertIn("New deal", self.noted(i, deal="Arc", account="Arc Ltd"))  # another customer
        self.assertIn("New deal", self.noted(i, deal="Hartley fleet renewal", account="Hartley"))

    def test_words_that_say_nothing(self):
        """"?" matched whatever was the only one there, and ticked or erased it."""
        self.start()
        self.one(topics=[])
        self.assertIn("Nothing was changed", self.no("done", "Hartley", "?"))
        self.assertIn("no word or number", self.no("forget", "?", "--yes"))
        self.no("forget", "...", "--deal", "--yes")
        self.no("deal", "?", "amount=4")
        self.assertIn("1 call", self.ok("list"))
        self.ok("done", "Hartley", "contract?")


class Again(Copies):
    Q = "I'll send the contract and book the training"

    def first(self, **k):
        self.start()
        i = self.one(talk=turns((S, self.Q + "."), (D, "The price is too high and setup took four months.")), note=None)
        self.noted(i, **k)
        return i

    def step(self, what, **k):
        return dict({"who": "us", "what": what, "quote": self.Q}, **k)

    def worry(self, about, quote="The price is too high", **k):
        return dict({"type": "objection", "about": about, "quote": quote, "handled": False}, **k)

    def test_another_promise_on_the_same_line(self):
        """A tick for one promise moved to another that nobody had kept, and a settled worry hid a new one."""
        i = self.first(deal="Hartley", next_steps=[self.step("Send the contract")], topics=[self.worry("price")])
        self.ok("done", "Hartley", "contract")
        self.ok("done", "Hartley", "price")
        o = self.noted(i, deal="Hartley", next_steps=[self.step("Book the training")], topics=[self.worry("setup time", "setup took four months")])
        self.assertNotIn("done", self.saved(i)["next_steps"][0])
        self.assertIn("Left unanswered: setup time", self.ok("deal", "Hartley"))
        self.assertIn("ticked off or settled: Send the contract; price", o)

    def test_a_tick_survives_other_words_for_the_same_thing(self):
        for old, new, keeps in (("Send the contract", "Send contract to Dana", True), ("Send the signed contract today", "Send the contract", True), ("Send contract", "Send the signed contract", True),
                                ("Send contract", "Send contract and book training", False), ("Send contract", "Send invoice", False), ("Send price list for 10", "Send price list for 20", False), ("Send contract", "Do not send contract", False)):
            with self.subTest(new):
                self.setUp()
                i = self.first(deal="Hartley", next_steps=[self.step(old)])
                self.ok("done", "Hartley", old)
                o = self.noted(i, deal="Hartley", next_steps=[self.step(new)])
                self.assertEqual("done" in self.saved(i)["next_steps"][0], keeps)
                self.assertEqual("ticked off or settled: " + old in o, not keeps)

    def test_the_same_promise_on_two_deals(self):
        """Reading a call again ticked the promise to Brava because the one to Arbor was kept."""
        N = dict(deal=["Arbor", "Brava"], next_steps=[self.step("Send the contract", deal=d) for d in ("Arbor", "Brava")])
        i = self.first(**N)
        self.ok("done", "Arbor", "contract")
        done = lambda: [bool(x.get("done")) for x in self.saved(i)["next_steps"]]
        self.assertNotIn("NOT IN THIS READING", self.noted(i, **N))
        self.assertEqual(done(), [True, False])
        self.assertIn("ticked off or settled: Send the contract (Arbor)", self.noted(i, deal=N["deal"], next_steps=[self.step("Send the contract", deal=N["deal"])]))
        self.assertEqual(done(), [False])

    def test_two_deals_ticked_on_two_copies(self):
        N = dict(deal=["Arbor", "Brava", "Corvid"], next_steps=[self.step("Send the contract", deal=d) for d in ("Arbor", "Brava", "Corvid")])
        i = self.first(**N)
        self.pair()
        self.ok("done", "Arbor", "contract")
        self.up(self.db)
        self.d = self.a
        self.ok("done", "Brava", "contract")
        self.down(self.db)
        self.assertEqual([bool(x.get("done")) for x in self.saved(i)["next_steps"]], [True, True, False])

    def test_the_page_says_which_deal(self):
        i = self.first(deal=["Arbor", "Brava"], next_steps=[self.step("Send the contract", deal=d) for d in ("Arbor", "Brava")])
        self.pair()
        self.db.page("p1", kind="done", call=i, line=1, what="Send the contract", on="2026-12-22")
        o = self.down(self.db)  # it ticked Arbor's
        self.assertIn("promised on Arbor and Brava", o)
        self.assertFalse(any(x.get("done") for x in self.saved(i)["next_steps"]))
        self.db.page("p2", kind="done", call=i, line=1, what="Send the contract", on="2026-12-22", deal="brava")
        self.down(self.db)
        self.assertEqual([bool(x.get("done")) for x in self.saved(i)["next_steps"]], [False, True])

    def test_what_a_reading_drops_is_said(self):
        """A worry and a promise that were open vanished with a second reading, without a word."""
        self.start()
        i = self.one()
        o = self.noted(i, deal="Hartley fleet")
        self.assertIn("open promises: Send the contract", o)
        self.assertIn("open worries: setup time", o)
        i = self.one("Next", talk=TALK + [(S, 60, "Bye.")])
        n = {k: v for k, v in self.saved(i).items() if k not in ("call", "mark", "deal")}
        self.assertNotIn("NOT IN THIS READING", self.noted(i, deal="Hartley fleet", **n))
        self.assertIn("open worries: setup time", self.ok("add", "-", "--replace", i, stdin=vtt(TALK[:3])))


class Deals(Copies):
    def test_won_on_the_page(self):
        """Won there, it kept its old close date and was in no total. It counts on the day somebody pressed it."""
        self.start()
        self.one()
        self.ok("deal", "Hartley", "amount=100", "close=2027-02-15")
        self.pair()
        self.now("2026-12-24")
        self.db.page(page_id(1766404800000 + 365 * 86400000), kind="deal", deal="hartley-fleet", set={"status": "won"})  # 2026-12-22, noon
        was, cloud.datetime = cloud.datetime, type("Later", (cloud.datetime,), {"now": classmethod(lambda c, tz=None: c(2026, 12, 24, tzinfo=tz))})
        try:
            self.down(self.db)
        finally:
            cloud.datetime = was
        self.assertIn("Already won: $100", self.ok("forecast"))
        self.assertEqual(self.fact("close"), "2026-12-22")

    def test_won_when_first_written(self):
        self.start()
        self.ok("deal", "Hartley", "amount=100", "status=won")
        self.assertIn("Already won: $100", self.ok("forecast"))
        self.ok("deal", "Brava", "amount=100", "status=won", "close=2026-11-30")
        self.assertEqual(self.fact("close", "Brava"), "2026-11-30")

    def test_a_deal_first_heard_of_on_another_copy(self):
        """A note there that only mentioned the deal opened it again after it was won here. So did 0.5.3's."""
        for old in (False, True):
            with self.subTest(old):
                self.setUp()
                self.start()
                self.ok("deal", "Zed", "amount=1")
                self.pair()
                self.d = self.a
                self.now("2026-12-20")
                self.ok("deal", "Hartley fleet", "amount=100", "owner=Kim")
                self.ok("deal", "Hartley fleet", "status=won")
                self.up(self.db)
                self.now("2026-12-21")
                self.d = self.b
                self.one()
                if old:
                    p = os.path.join(self.d, "deals.jsonl")
                    L = [{k: v for k, v in json.loads(l).items() if k != "guess"} for l in read(p).splitlines()]
                    with open(p, "w") as f:
                        f.write("".join(json.dumps(x) + "\n" for x in L))
                self.down(self.db)
                self.assertEqual((self.fact("status"), self.fact("owner")), ("won", "Kim"))

    def test_an_old_change_on_the_page(self):
        """What was typed on the page two days ago replaced what was put right here yesterday."""
        self.start()
        self.one()
        self.pair()
        self.now("2026-12-24")
        self.ok("deal", "Hartley", "amount=45000")
        self.db.page(page_id(time.time() * 1000 - 40 * 86400000), kind="deal", deal="hartley-fleet", set={"amount": 41000, "stage": "Trial"})
        o = self.down(self.db)
        self.assertIn("stage is now Trial", o)
        self.assertIn("amount was changed after that, and stays 45000", o)
        self.assertEqual(self.fact("amount"), 45000)
        self.same_everywhere()
        self.assertEqual(self.fact("amount"), 45000)

    def test_a_clock_that_was_ahead(self):
        """A change made after the clock was put right must still be the last one."""
        self.start()
        self.now("2027-12-22")
        self.ok("deal", "Hartley", "amount=1")
        self.now("2026-12-22")
        self.ok("deal", "Hartley", "amount=2")
        self.assertEqual(self.fact("amount"), 2)


class Erased(Copies):
    def test_a_paste_on_the_other_copy(self):
        """The words of an erased call stayed in the other copy's from-page folder."""
        self.start()
        self.ok("deal", "Zed", "amount=1")
        self.pair()
        self.db.page("p4", kind="call", title="Junk", at="2026-12-22", text="Priya has a secret, no speakers")
        self.down(self.db)
        self.assertIn("secret", read(os.path.join(self.b, "from-page", "p4.txt")))
        self.down(self.db, self.a)
        i = self.ok("add", "-", "--source", "page:p4", "--at", "2026-12-22", "--title", "Junk", stdin="Sam Ortiz: a longer thing said here\nBo Li: Priya has a secret").split("added ")[1].split(":")[0]
        self.ok("forget", i, "--yes")
        self.up(self.db)
        self.down(self.db, self.b)
        self.db.page("p4", kind="call", title="Junk", at="2026-12-22", text="Priya has a secret, no speakers")  # a page left open puts it back
        self.down(self.db, os.path.join(self.tmp, "third"))
        for d in (self.b, self.d):
            self.assertNotIn("secret", "".join(read(os.path.join(p, f)) for p, _, F in os.walk(d) for f in F))

    def test_a_deal_that_had_been_renamed(self):
        """Erased here, it came straight back from the CRM, which knew it by its newer name."""
        self.start()
        p = os.path.join(self.tmp, "x.csv")

        def load(row, run):
            with open(p, "w") as f:
                f.write("Record ID,Name,Amount\n" + row + "\n")
            return run("deals", "--load", p)
        load("11,Hartley,100", self.ok)
        load("11,Hartley Haulage,100", self.ok)
        self.ok("forget", "Hartley", "--deal", "--yes")
        for row in ("11,Hartley Haulage,100", "11,Yet another name,100", ",Hartley Haulage,100", ",Hartley,100"):
            self.assertIn("erased here", load(row, self.no))
        self.ok("deal", "Hartley Haulage", "amount=5")  # a new start is a new deal
        self.assertIn("1 open deal", self.ok("deals"))

    def test_erasing_a_replaced_call_erases_both_transcripts(self):
        self.start()
        i = self.one()
        self.ok("add", "-", "--replace", i, stdin=vtt(TALK[:3]))
        self.ok("forget", i, "--yes")
        self.assertIn("erased", self.no("add", "-", "--title", "Hartley", "--at", "2026-12-21", stdin=vtt()))

    def test_other_calls_of_the_same_customer(self):
        """Erasing a customer's deal said nothing of the calls it left behind."""
        self.start()
        add = lambda t, who, say: self.ok("add", "-", "--title", t, "--at", "2026-12-20", "--person", who, stdin=f"Sam Ortiz: Hello, shall we begin with {say}?\n{who.split(' <')[0]}: Yes, let us begin with {say}.").split("added ")[1].split(":")[0]
        a = add("One", "Dana Reyes <dana@hartley.example>", "vans")
        unread = add("Two", "Bo Li <bo@Hartley.example>", "cards")
        titled = add("Hartley and the board", "Kim Ode <kim@gmail.com>", "prices")
        kin = add("Four", "Ann Oak <ann@gmail.com>", "tyres")
        other = add("Five", "Cy Dee <cy@gmail.com>", "boats")
        self.noted(a, deal="Hartley fleet", account="Hartley")
        self.noted(kin, deal="Hartley cards", account="Hartley")
        self.noted(other, deal="Brava", account="Brava")
        self.assertIn(unread, self.no("forget", "Hartley fleet", "--deal"))
        o = self.ok("forget", "Hartley fleet", "--deal", "--yes")
        line = next(l for l in o.splitlines() if "look like" in l)
        for i in (unread, titled, kin):
            self.assertIn(i, line)
        self.assertNotIn(other, line)
        self.assertIn("forget <call> --yes", line)
        self.assertIn("saved copies of the page", o)
        self.assertIn("4 calls", self.ok("list"))
        self.assertNotIn("look like", self.ok("forget", "Brava", "--deal", "--yes"))


class Random(unittest.TestCase):
    def test_a_sample_of_random_histories(self):
        """For many more: python3 tests/random_histories.py --n 1000"""
        found, _, clean = random_histories.run(25, seed=int(os.environ.get("HISTORIES", 0)))
        self.assertEqual((dict(found), clean), ({}, 25))


if __name__ == "__main__":
    unittest.main()
