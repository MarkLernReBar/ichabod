"""A target for the quarter, and what changed since an earlier day."""
import json, os, re, shutil, subprocess, unittest
import test_calls
from test_calls import NOTE, TALK, Base, C, read
import page

SAY = TALK + [("Dana Reyes", 40, "The budget is approved, forty-one thousand."), ("Dana Reyes", 50, "We must be live by the first of February or we renew with the old system. Send it on Thursday, please.")]
BACKED = [NOTE["facts"][0], {"field": "money", "value": "41k", "quote": "The budget is approved"}, {"field": "timing", "value": "Feb 1", "quote": "live by the first of February"}]


class Target(Base):
    def cfg(self, **ch):
        p = os.path.join(self.d, "calls.json")
        x = json.loads(read(p))
        if ch:
            C.save(p, dict(x, **ch))
        return x

    def quarter(self):
        """In the first quarter of 2027: one deal backed, one won, one won in euros, one with no amount."""
        self.start()
        self.one(talk=SAY, facts=BACKED, next_steps=[dict(NOTE["next_steps"][0], quote="Send it on Thursday")])  # a step the buyer spoke of
        self.ok("deal", "Hartley", "amount=41000", "close=2027-01-20", "owner=Sam Ortiz")
        self.now("2027-01-02")
        for x in (["Brava", "amount=100000", "owner=Lee Park"], ["Eltra", "amount=20000", "currency=EUR"], ["Fenn", "close=2027-02-01"]):
            self.ok("deal", *x)
        self.ok("deal", "Brava", "status=won")
        self.ok("deal", "Eltra", "status=won")
        self.now("2026-12-23")

    def test_the_gap(self):
        self.quarter()
        self.ok("target", "500k", "--by", "2027-03-31")
        o = self.ok("forecast", "--by", "2027-03-31")
        self.assertIn("From 2027-01-01 to 2027-03-31", o)
        self.assertIn("Target for 2027-01-01 to 2027-03-31: $500,000", o)
        self.assertIn("Still to win: $400,000. In deals the buyers back: $41,000. Gap: $359,000. Not in that, being in another currency: €20,000 won", o)
        self.assertIn("No amount, so in none of these sums: Fenn", o)
        self.ok("target", "120000", "--by", "2027-03-31")
        self.assertIn("In deals the buyers back: $41,000, enough if every one of those deals closes in time and for that much", self.ok("forecast", "--by", "2027-03-31"))
        self.ok("target", "90000", "--by", "2027-03-31")
        self.assertIn("Reached, $10,000 over", self.ok("forecast", "--by", "2027-03-31"))

    def test_a_deal_due_before_the_period_is_not_in_it(self):
        self.quarter()
        self.ok("deal", "Gale", "amount=7000", "close=2026-12-30")
        self.ok("target", "500000", "--by", "2027-03-31")
        o = self.ok("forecast", "--by", "2027-03-31")
        self.assertIn("Left out, due before 2027-01-01: Gale", o)
        self.assertNotIn("Gale, $7,000", o)
        self.assertIn("Gale, $7,000", self.ok("forecast"))

    def test_one_persons_target(self):
        self.quarter()
        self.ok("target", "50000", "--for", "sam", "--by", "2027-03-31")
        o = self.ok("forecast", "--by", "2027-03-31")
        self.assertIn("No target for the team", o)  # never added up from the people
        self.assertIn("Sam Ortiz: target $50,000. Still to win: $50,000. In deals the buyers back: $41,000. Gap: $9,000", o)
        self.ok("deal", "Hartley", "owner=sam@acme.example")  # as some CRMs give it
        self.assertIn("Gap: $9,000", self.ok("forecast", "--by", "2027-03-31"))
        self.assertIn("Lee Park, 2027-01-01", self.ok("target", "9", "--for", "Lee", "--by", "2027-03-31"))  # owns a deal, not on the team
        self.assertIn("nobody here is called 'Bo'", self.no("target", "9", "--for", "Bo"))
        self.ok("config", "team", '[{"name": "Sam Ortiz", "email": "sam@acme.example"}, {"name": "Sam Bell"}]')
        self.assertIn("fits 2 people", self.no("target", "9", "--for", "Sam"))

    def test_none_changed_and_taken_away(self):
        self.start()
        self.assertIn("No target for the team to 2026-12-31. Set one: target 500000", self.ok("forecast"))
        self.assertIn("No target set", self.ok("target"))
        self.ok("target", "500000")
        self.assertIn("Nothing changed", self.ok("target", "$500,000"))
        self.assertIn("$600,000, was $500,000", self.ok("target", "600", "000"))
        self.assertIn("$600,000", self.ok("target"))
        self.assertIn("was $600,000", self.ok("target", "none"))
        self.assertIn("No target for the team", self.ok("forecast"))

    def test_bad_input_changes_nothing(self):
        self.start()
        was = read(os.path.join(self.d, "calls.json"))
        for x in ("lots", "0", "-5", "10.000", "500 thousand", "500k-600k", "€500", "500 EUR", "1e9", "NaN", "9" * 20):
            self.no("target", x)
        self.assertIn("Add --from", self.no("target", "5", "--by", "2027-01-31"))
        self.assertIn("is after", self.no("target", "5", "--by", "2027-01-31", "--from", "2027-02-01"))
        self.no("target", "5", "--from", "2027-02-01")
        self.no("target", "5", "--by", "soon")
        self.assertEqual(read(os.path.join(self.d, "calls.json")), was)

    def test_a_quarter_of_their_own(self):
        self.start()
        self.ok("target", "500000", "--by", "2027-01-31", "--from", "2026-11-01")
        self.assertIn("Target for 2026-11-01 to 2027-01-31: $500,000", self.ok("forecast"))
        self.assertIn("was $500,000", self.ok("target", "700000"))
        self.ok("target", "9000000", "--by", "2027-12-31", "--from", "2026-01-01")  # a longer one doesn't take its place
        self.assertIn("$700,000", self.ok("forecast"))
        self.ok("target", "8", "--by", "2027-01-31", "--from", "2027-01-01")
        self.assertIn("Which one? --from 2026-11-01 --by 2027-01-31 or --from 2027-01-01", self.no("forecast", "--by", "2027-01-31"))
        self.assertIn(": $8", self.ok("forecast", "--from", "2027-01-01", "--by", "2027-01-31"))

    def test_an_old_folder_and_a_damaged_target(self):
        self.start()
        self.one()
        self.assertNotIn("targets", self.cfg())
        self.ok("forecast"), self.ok("view")
        for bad in ("x", 5, {"a": 1}, [1, None, {"at": "2026-12-01", "from": "x", "to": "y", "amount": 5, "currency": "USD"}, {"at": "2026-12-01", "from": "2026-10-01", "to": "2026-12-31", "amount": True, "currency": "USD"}]):
            self.cfg(targets=bad)
            code, o, e = self.run_("forecast")
            self.assertEqual((code, "No target for the team" in o, "damaged" in e), (0, True, True), bad)
            self.ok("view")
        self.ok("target", "500000")
        self.assertIn("$500,000", self.ok("forecast"))

    def test_the_page_is_told(self):
        self.quarter()
        self.now("2027-01-03")
        self.ok("target", "500000")
        self.ok("target", "50000", "--for", "Sam")
        x = page.gather(C, C.Book(self.d), 90)
        self.assertEqual([(t["who"], t["amount"], t["won"], len(t["backed"])) for t in x["targets"]], [(None, 500000, {"USD": 100000, "EUR": 20000}, 0), ("Sam Ortiz", 50000, {}, 0)])
        self.assertEqual(x["won"][:2], [2, 100000])  # euros were once added to dollars here
        self.assertIn("500,000", self.ok("target"))

    def test_what_the_buyer_named_is_shown_beside_what_they_back(self):
        self.start()
        more = [{"field": "process", "value": "CFO", "quote": "signs anything"}, {"field": "paper", "value": "none", "quote": "We must be live"}]
        self.one(talk=SAY, facts=BACKED + more, topics=[], suggest=[{"set": "amount", "to": "41000", "quote": "The budget is approved, forty-one thousand"}])
        self.ok("deal", "Hartley", "amount=90000", "close=2026-12-31")
        o = self.ok("forecast")
        self.assertIn(" backed: $90,000", o)
        self.assertIn("The buyer's words point to $41,000, but the deal says $90,000", o)
        self.ok("view")
        self.assertRegex(read(os.path.join(self.d, "calls.html")), r'"theirs": ?41000')

    def test_a_win_with_an_old_date_is_said(self):
        self.start()
        self.now("2026-09-01")
        self.ok("deal", "Slip", "amount=60000", "close=2026-09-30")
        self.now("2026-12-22")
        code, o, e = self.run_("deal", "Slip", "status=won")
        self.assertIn("Counted as closed on 2026-09-30, the date it had. If it was another day", e)
        self.assertIn("Won, but dated outside these days: Slip, $60,000, 2026-09-30", self.ok("forecast", "--since", "1w"))

    def test_an_old_win_in_a_crm_is_not_todays(self):
        """Each load once dated it today again, so it moved into every new quarter."""
        self.start()
        p = os.path.join(self.tmp, "d.csv")
        with open(p, "w") as f:
            f.write("Name,Amount,Stage,Id,Currency\nOld,70000,Closed Won,1,usd\n")
        self.assertIn("Won with no close date", self.ok("deals", "--load", p))
        self.ok("deal", "Old", "close=2026-11-01")
        self.ok("target", "100000")
        self.assertIn("Still to win: $30,000", self.ok("forecast"))  # and usd is USD
        self.now("2027-01-10")
        self.assertIn("1 as they were", self.ok("deals", "--load", p))
        self.assertNotIn("Already won", self.ok("forecast"))

    def test_the_same_last_day_is_the_same_quarter(self):
        self.start()
        self.ok("deal", "W", "amount=5", "close=2026-11-01")
        self.ok("deal", "W", "status=won")
        for x in ([], ["--by", "2026-12-31"]):
            self.assertIn("Already won: $5 (1)", self.ok("forecast", *x))

    def test_the_quarter_after_their_own(self):
        self.start()
        self.ok("target", "500000", "--from", "2026-11-01", "--by", "2027-01-31")
        self.now("2027-02-02")
        self.assertIn("2027-02-01 to 2027-04-30: $600,000", self.ok("target", "600k"))
        self.now("2027-11-30")
        self.assertIn("To 2028-01-31", self.ok("forecast"))

    def test_no_owner(self):
        self.start()
        self.ok("target", "9", "--for", "Sam")
        self.ok("deal", "U", "amount=10", "close=2026-12-20")
        self.ok("deal", "U", "status=won")
        self.assertIn("No owner, so toward nobody's own target: U", self.ok("forecast"))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_page_says_what_the_command_says(self):
        src = page.part("page.js").split("const cite=")[0].replace("undefined,{style", "'en-US',{style")
        T = []
        for amount, won, back in ((.3, [.1, .2], []), (1000.4, [1000], []), (500, [], [499.99]), (500, [], [500]), (500, [600.5], []), (500000, [100000], [41000])):
            b = type("b", (), {"cur": "USD", "deals": {str(i): {"id": str(i), "amount": v} for i, v in enumerate(back)}})
            w = dict(C.sums(b, [{"amount": v} for v in won]))
            T.append((C.gap(b, {"currency": "USD", "amount": amount, "won": w, "backed": list(b.deals)}), {"amount": amount, "currency": "USD", "won": w, "backed": list(b.deals)}, b.deals))
        js = src + "\nfor(const [,t,d] of " + json.dumps(T) + "){D={cur:'USD'};by=Object.fromEntries(Object.entries(d).map(([i,x])=>[i,{deal:x}]));console.log(goal(t))}"
        out = subprocess.run(["node", "-"], input=js, stdout=subprocess.PIPE, universal_newlines=True, check=True).stdout.splitlines()
        # the page puts the gap first, so what is held together is each amount by what it is called
        said = lambda x, *P: [next((m[m.re.groups] for m in re.finditer(p, x)), None) for p in P]
        V = r"(\$[\d,.]*\d)"
        for (says, t, _), o in zip(T, out):
            o = re.sub("</?b>", "", o)
            self.assertEqual(said(o, V + " still to win", V + " in deals the buyers back", "Gap " + V, V + " over", "nough", "eached"), said(says, "Still to win: " + V, "buyers back: " + V, "Gap: " + V, V + " over", "nough", "eached"))
            self.assertIn(C.money(t["amount"], "USD"), o)
        out = subprocess.run(["node", "-"], input=src + "\nD={cur:'USD'};by={a:{deal:{id:'a',amount:72000},theirs:68000}};console.log(goal({currency:'USD',amount:250000,won:{},backed:['a']}))", stdout=subprocess.PIPE, universal_newlines=True, check=True).stdout
        self.assertIn("$72,000 in deals the buyers back, $68,000 at the amounts the buyers named", out)


class Since(Base):
    def test_what_moved(self):
        self.now("2026-11-20")
        self.start()
        self.ok("target", "100000")
        for n, v, c in (("Brava", 50000, "2026-12-20"), ("Corwin", 80000, "2026-12-10"), ("Delta", 60000, "2026-12-30"), ("Eltra", 9000, "2027-02-02"), ("Same", 1, "2026-12-30"), ("Dear", 10, "2026-12-30"), ("Slip", 2, "2026-12-01"), ("Far", 3, "2027-05-01")):
            self.ok("deal", n, f"amount={v}", f"close={c}")
        self.now("2026-12-15")
        for x in (["Brava", "status=won", "amount=45000"], ["Corwin", "close=2027-02-01"], ["Delta", "status=lost"], ["Eltra", "close=2026-12-29"], ["Fenn", "close=2026-12-28"], ["Dear", "amount=20"], ["Slip", "close=2026-12-31"], ["Far", "amount=4"]):
            self.ok("deal", *x)
        self.ok("target", "120000")
        self.now("2026-12-22")
        o = self.ok("forecast", "--since", "2026-12-15")
        for l in ("Target: $120,000, was $100,000", "Won: Brava, $45,000, was $50,000, 2026-12-15", "Lost: Delta, $60,000, 2026-12-15", "New: Fenn, no amount, closes 2026-12-28", "Moved in: Eltra, $9,000, closes 2026-12-29, was 2027-02-02",
                  "Moved out: Corwin, $80,000, closes 2027-02-01, was 2026-12-10", "Close date moved, still in it: Slip, $2, closes 2026-12-31, was 2026-12-01", "Amount changed: Dear, $20, was $10", "Outside these days, also new or changed: Far"):
            self.assertIn("  " + l + "\n", o)
        self.assertNotIn("Same", o.split("CHANGED")[1].split("BACKING AND WARNINGS")[0])
        self.assertIn("Same target, same deals", self.ok("forecast", "--since", "2026-12-16"))
        self.assertEqual(self.ok("forecast", "--since", "1w"), o)
        self.assertIn("nothing earlier to compare with: the first deal still here was written down on 2026-11-20", self.ok("forecast", "--since", "2026-11-20"))
        self.assertIn("hasn't come yet", self.no("forecast", "--since", "tomorrow"))
        self.no("forecast", "--since", "blah")

    def test_warnings_as_they_stood(self):
        self.now("2026-12-01")
        self.start()
        self.one(at="2026-12-01", next_steps=[dict(NOTE["next_steps"][0], due="2026-12-04")])
        self.ok("deal", "Hartley", "amount=41000", "close=2026-12-31")
        self.now("2026-12-12")
        self.ok("done", "Hartley", "contract")
        self.ok("done", "Hartley", "setup time")
        self.now("2026-12-22")
        w = self.ok("forecast", "--since", "2026-12-10").split("BACKING AND WARNINGS")[1]
        self.assertIn("new: Due to close 2026-12-31", w)
        self.assertNotIn("who signs", w)
        w = self.ok("forecast", "--since", "2026-12-13")  # both were settled by then
        self.assertNotIn("Left unanswered", w)
        self.assertIn("as they are read now", w)

    def test_a_missed_promise_does_not_look_kept(self):
        """A later call takes it off the warnings. Nobody has kept it."""
        self.now("2026-12-01")
        self.start()
        self.one(at="2026-12-01", next_steps=[dict(NOTE["next_steps"][0], due="2026-12-04")])
        self.ok("deal", "Hartley", "amount=41000", "close=2026-12-31")
        self.now("2026-12-12")
        self.one("Hartley: later", "2026-12-12", TALK + [("Dana Reyes", 60, "Bye then.")], topics=[], facts=[])
        o = self.ok("forecast", "--since", "2026-12-10")
        self.assertIn("new: Only Dana Reyes", o)
        self.assertNotIn("Send the contract", o)

    def test_a_new_owner_and_a_date_moved_out_and_back(self):
        self.now("2026-12-01")
        self.start()
        self.ok("deal", "A", "amount=10", "close=2026-12-31", "owner=Sam Ortiz")
        self.now("2026-12-15")
        self.ok("deal", "A", "close=2027-03-01")
        self.ok("deal", "A", "close=2026-12-31")
        self.assertIn("Same target, same deals, same amounts and dates as then", self.ok("forecast", "--since", "2026-12-10"))
        self.ok("deal", "A", "owner=Lee Park")
        self.assertIn("Owner changed: A, now Lee Park, was Sam Ortiz", self.ok("forecast", "--since", "2026-12-10"))

    def test_looking_back_changes_nothing(self):
        self.start()
        self.one()
        self.ok("done", "Hartley", "setup time")
        self.now("2026-12-28")
        b = C.Book(self.d)
        was = json.dumps([b.deals, b.notes, b.past], sort_keys=True)
        o = C.before(b, "2026-12-22")
        self.assertEqual((o.deals, len(o.notes)), ({}, 1))
        self.assertEqual(json.dumps([b.deals, b.notes, b.past], sort_keys=True), was)


class Sync(Base):
    up, down, there_and_back = test_calls.Cloud.up, test_calls.Cloud.down, test_calls.Cloud.there_and_back

    def both(self, here, there, *a):
        """Two copies in step, then each does its own thing. The other one gets to the page first."""
        self.there_and_back()
        self.down(self.db, self.other)
        self.now("2026-12-23")
        there()
        self.up(self.db)
        self.d = self.home
        self.now("2026-12-24")
        here()
        o = self.down(self.db)
        self.up(self.db)
        self.down(self.db, self.other)
        self.assertEqual(json.loads(read(os.path.join(self.home, "calls.json"))), json.loads(read(os.path.join(self.other, "calls.json"))))
        return o

    def test_two_targets(self):
        o = self.both(lambda: self.ok("target", "600000"), lambda: self.ok("target", "500000"))
        self.assertIn("was set in both places: $600,000 in this folder, $500,000 on the page. Kept the one set last, $600,000", o)
        self.assertNotIn("Kept this folder's", o)
        self.assertIn("$600,000", self.ok("forecast"))

    def test_targets_for_different_people_add_up(self):
        o = self.both(lambda: self.ok("target", "600000"), lambda: self.ok("target", "5000", "--for", "Sam"))
        self.assertNotIn("note:", o)
        self.assertEqual(self.ok("target").count("\n"), 2)

    def test_a_target_does_not_undo_a_colleagues_settings(self):
        o = self.both(lambda: self.ok("target", "600000"), lambda: self.ok("config", "quiet_days", "21"))
        self.assertNotIn("note:", o)
        self.assertIn('"quiet_days": 21', self.ok("config"))
        self.assertIn("$600,000", self.ok("target"))

    def test_other_settings_changed_in_both(self):
        o = self.both(lambda: self.ok("config", "quiet_days", "7"), lambda: (self.ok("config", "quiet_days", "21"), self.ok("target", "600000")))
        self.assertIn("book/settings changed in both places. Kept this folder's", o)
        self.assertIn('"quiet_days": 7', self.ok("config"))
        self.assertIn("$600,000", self.ok("target"))

    def test_a_target_taken_away_stays_away(self):
        self.both(lambda: self.ok("config", "quiet_days", "7"), lambda: (self.ok("target", "500000"), self.ok("target", "none")))
        self.assertIn("No target set", self.ok("target"))

    def test_an_older_version_does_not_lose_the_target(self):
        """0.5.3 knows no targets: when settings change on both sides it sends its own, without them."""
        def older():
            p = os.path.join(self.d, "calls.json")
            C.save(p, dict({k: v for k, v in json.loads(read(p)).items() if k != "targets"}, quiet_days=21))
        self.there_and_back()
        self.ok("target", "500000")
        self.up(self.db)
        self.down(self.db, self.other)
        older()
        self.up(self.db)
        o = self.down(self.db, self.home)
        self.assertNotIn("changed in both", o)
        self.assertIn("$500,000", self.ok("target"))
        self.assertIn('"quiet_days": 21', self.ok("config"))

    def test_a_win_on_the_page_counts_today(self):
        self.there_and_back()
        self.ok("deal", "Hartley", "amount=41000", "close=2027-02-15")
        self.db.page("p1", kind="deal", deal="hartley-fleet", set={"status": "won"})
        self.assertIn("close is now 2026-12-22", self.down(self.db))
        self.assertIn("Already won: $41,000", self.ok("forecast"))

    def test_no_on_both_sides(self):
        """A call said to be about one deal only, and its note changed in the other copy: this once stopped the sync."""
        self.there_and_back()
        self.down(self.db, self.other)
        i = os.listdir(os.path.join(self.d, "notes"))[0][:-5]
        self.ok("only", i)
        self.up(self.db)
        self.d = self.home
        self.ok("done", "Hartley", "contract")
        self.down(self.db)
        n = json.loads(read(os.path.join(self.d, "notes", i + ".json")))
        self.assertTrue(n["only"] and n["next_steps"][0]["done"])


if __name__ == "__main__":
    unittest.main()
