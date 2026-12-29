"""What people really hand over: odd names, exports with many calls in one file, dates and money as spreadsheets write them."""
import json, os

from test_calls import C, TALK, Base, read, transcripts, vtt

LAYOUTS = {
    "Name: words": "{who}: {text}\n", "Otter": "{who}  0:{t:02}\n{text}\n\n", "Fathom": "0:{t:02} - {who}\n  {text}\n\n", "Fireflies": "[00:{t:02} - 00:59] {who}: {text}\n", "Zoom text": "[{who}] 10:00:{t:02}\n{text}\n\n",
    "captions": "00:00:{t:02}.000 --> 00:00:59.000\n{who}: {text}\n\n"}


def said(raw):
    c = transcripts.parse(raw if isinstance(raw, str) else json.dumps(raw))
    return [(x["who"], x["text"]) for x in c["turns"]]


def laid(kind, L):
    return ("WEBVTT\n\n" if kind == "captions" else "") + "".join(LAYOUTS[kind].format(who=w, t=5 * n + 1, text=x) for n, (w, x) in enumerate(L))


class Import(Base):
    def setUp(self):
        super().setUp()
        self.start()
        self.addCleanup(C.zone, None)

    def put(self, name, text):
        p = os.path.join(self.tmp, name)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return p

    def sheet(self, name, *rows):
        q = lambda v: '"' + str(v).replace('"', '""') + '"'
        return self.put(name, "\n".join(",".join(map(q, r)) for r in rows) + "\n")

    def calls(self):
        return sorted(C.Book(self.d).calls.values(), key=lambda c: c["id"])

    def deals(self):
        return {d["name"]: d for d in C.Book(self.d).deals.values()}

    # ---- who said it

    TURNS = [("Sam Ortiz", 3, "Hi Dana, thanks for making the time."), ("Dana Reyes", 9, "No problem. We have until half past."), ("Sam Ortiz", 15, "Where did you land on the rollout?"),
             ("Dana Reyes", 21, "Our CFO has to sign it: forty thousand - that's the ceiling."), ("Sam Ortiz", 70, "Who else?"), ("Dana Reyes", 3675, "Just Priya. She's back on Monday, 9:30 works.")]
    PASTED = {  # what people paste that no recorder's own export looks like
        "a line each": "{w}\n{c}\n{x}\n\n", "a line each, no gaps": "{w}\n{c}\n{x}\n", "time, name, words": "{c}\n{w}\n{x}\n", "time name - words": "{c} {w} - {x}\n", "time - name - words": "{c} - {w} - {x}\n",
        "tabs": "{c}\t{w}\t{x}\n", "tabs, name first": "{w}\t{c}\t{x}\n", "pipes": "{c} | {w} | {x}\n", "a table": "| {c} | {w} | {x} |\n", "name: time words": "{w}: {c} {x}\n",
        "minutes and seconds": "{w} {m}m {s}s\n{x}\n\n", "code": "**{w}** `{c}`\n{x}\n\n",
        "headings": "### {w}\n{x}\n\n", "tabs, no time": "{w}\t{x}\n", "a quotation": "> **{w}:** {x}\n>\n", "name (time) words": "{w} ({c}) {x}\n", "name [time] - words": "{w} [{c}] - {x}\n", "[name] words": "[{w}] {x}\n"}

    def test_layouts_that_no_recorder_writes(self):
        for kind, f in self.PASTED.items():
            for names in ({}, {"Sam Ortiz": "Sam", "Dana Reyes": "Dana"}, {"Sam Ortiz": "Speaker 1", "Dana Reyes": "Speaker 2"}):
                T = [(names.get(w, w), t, x) for w, t, x in self.TURNS]
                raw = "".join(f.format(w=w, x=x, m=t // 60, s=t % 60, c=f"{t // 3600}:{t // 60 % 60:02}:{t % 60:02}" if t > 3599 else f"{t // 60}:{t % 60:02}") for w, t, x in T)
                with self.subTest(kind, names=names):
                    c = transcripts.parse(("| Time | Speaker | Text |\n|---|---|---|\n" if kind == "a table" else "") + raw)
                    self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], [(w, x) for w, _, x in T])
                    self.assertEqual(c["timed"], "{c}" in f or "{m}" in f)
                    if c["timed"]:
                        self.assertEqual([x["t"] for x in c["turns"]], [t for _, t, _ in T])

    def test_words_that_run_on_stay_with_who_said_them(self):
        c = transcripts.parse("Sam\n0:03\nHi Dana.\nHow was it?\n\nDana\n0:09\nGood.\nMonday,\n9:30 works.\n\nSam\n0:20\nYes.\n\nDana\n0:25\nBye.\n")
        self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], [("Sam", "Hi Dana. How was it?"), ("Dana", "Good. Monday, 9:30 works."), ("Sam", "Yes."), ("Dana", "Bye.")])

    def test_a_plan_or_a_summary_is_no_call(self):
        for raw in ("9:00 Sam - Intro and goals\n9:30 Dana - Demo of the pilot\n10:00 Sam - Pricing\n10:30 Dana - Wrap up\n",
                    "| Owner | Task |\n|---|---|\n| Sam | Send the contract |\n| Dana | Ask the CFO |\n| Sam | Book the engineers |\n| Dana | Reply to legal |\n",
                    "### Pricing\nThey like it.\n### Setup\nFour months.\n### Pricing\nForty thousand.\n### Setup\nPhased.\n",
                    "0:00 - Intro - they greet\n3:10 - Pricing - forty thousand\n12:40 - Setup - four months\n20:00 - Pricing - agreed\n25:00 - Setup - phased\n",
                    "Pricing - forty thousand\nSetup - four months\nPricing - agreed on a cap\nSetup - phased\nRisks - the winter\n",
                    "Acme Corp - wants a pilot in March\nHartley Haulage - waiting on the CFO\nAcme Corp - legal has the paper\nNorth Freight - lost to a rival\nHartley Haulage - asked for references\n",
                    "Sam - send the contract\nDana - ask the CFO\nSam - book the engineers\nDana - reply to legal\n",
                    "12125550101 - left a message\nSales - call back Monday\n12125550101 - wants a demo\nSales - send the deck\n",
                    "Monday\t9:00\tDemo\nTuesday\t10:00\tReview\nMonday\t11:00\tCall\nTuesday\t12:00\tLunch\n"):
            with self.subTest(raw[:20]):
                try:
                    self.assertEqual({x["who"] for x in transcripts.parse(raw)["turns"]}, {"Unknown"})
                except ValueError:
                    pass

    def test_short_answers_without_punctuation_are_words(self):
        T = [("Sam Ortiz", "hi dana thanks for making the time today"), ("Dana Reyes", "sure"), ("Sam Ortiz", "who else is involved in the decision"), ("Dana Reyes", "okay"), ("Sam Ortiz", "great"),
             ("Dana Reyes", "we looked at a few others and it is $40000 - $45000 a year"), ("Sam Ortiz", "right"), ("Dana Reyes", "i think so"), ("Sam Ortiz", "can you send the contract by friday"), ("Dana Reyes", "yeah")]
        for f in ("{c}\n{w}\n{x}\n", "{c}\t{w}\t{x}\n", "{c} {w} - {x}\n", "### {w}\n{x}\n", "### {w}\n\n{x}\n\n", "**{w}**\n{x}\n\n"):
            for top in ("", "# Rollout call\n\n", "Attendees: Sam Ortiz, Dana Reyes, Priya Nair\n\n"):
                with self.subTest(f, top=top):
                    c = transcripts.parse(top + "".join(f.format(w=w, x=x, c=f"0:{5 + 5 * i:02}") for i, (w, x) in enumerate(T)))
                    self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], T)

    def test_a_caller_known_by_a_number_or_one_word(self):
        """On real calls pasted in these layouts, the words of "12125550101" went to whoever spoke before, without a warning."""
        said = ["hi thanks for making the time", "sure we looked at a few others", "who else is involved", "am not sure about that", "can you send it by friday", "yeah that works for us", "great thank you", "we have forty trucks in ohio", "ok and what does it cost"]
        for f in ("| {w} | {c} | {x} |\n", "{w}\t{x}\n", "{c}\n{w}\n{x}\n", "[{w}] {x}\n", "{w}: {c} {x}\n", "### {w}\n{x}\n\n", "**{w}**\n{x}\n\n", "{w}\n{x}\n\n", "{w}\n\n{x}\n\n", "{w} - {x}\n"):
            write = lambda T: "".join(f.format(w=w, x=x, c=f"0:{5 + 5 * i:02}") for i, (w, x) in enumerate(T))
            for who in ("12125550101", "+1 (212) 555-0101", "dana", "iPhone"):
                T = [(("Sam Ortiz", "Priya Nair", who)[i % 3], x) for i, x in enumerate(said)]
                with self.subTest(f, who=who):
                    self.assertEqual([(x["who"], x["text"]) for x in transcripts.parse(write(T))["turns"]], T)
            T = [(("Sam Ortiz", "Priya Nair")[i % 2], x) for i, x in enumerate(said)]
            T.insert(5, ("iPhone", "i can answer that for you"))
            with self.subTest(f, who="once"):  # kept apart, or named in a warning
                c = transcripts.parse(write(T))
                self.assertTrue([(x["who"], x["text"]) for x in c["turns"]] == T or "iPhone" in "".join(w for w in c["warn"] if w.startswith("May also")))
        c = transcripts.parse("Sam Ortiz: 0:03 hi dana\nDana Reyes: 0:09 am not sure i have long\n")
        self.assertEqual([(x["who"], x["t"], x["text"]) for x in c["turns"]], [("Sam Ortiz", 3, "hi dana"), ("Dana Reyes", 9, "am not sure i have long")])

    def test_a_name_between_empty_lines(self):
        """How some web pages paste. A short answer said again and again is no speaker, and neither is "Yeah, I"."""
        T = [("Sam Ortiz", "Yeah, I"), ("Dana Reyes", "great"), ("iPhone", "who else is involved in this"), ("Sam Ortiz", "great"), ("iPhone", "we have forty trucks"), ("Dana Reyes", "exactly"), ("Sam Ortiz", "Yeah, I"),
             ("iPhone", "what does it cost"), ("Dana Reyes", "great"), ("Sam Ortiz", "exactly"), ("iPhone", "it is slow. We load at night"), ("Dana Reyes", "i think so")]
        for gap in ("\n\n", "\n"):
            c = transcripts.parse("".join(f"{w}{gap}{x}\n\n" for w, x in T))
            self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], T)

    def test_notes_after_a_call_are_not_said_on_it(self):
        c = transcripts.parse("".join(f"### {w}\n{x}\n\n" for w, _, x in self.TURNS) + "### Action items\nSam sends the contract.\n")
        self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], [(w, x) for w, _, x in self.TURNS])

    def test_what_a_speech_service_answers(self):
        T, n = self.TURNS, lambda w: int(w[0] == "D")
        want = [x for _, _, x in T]
        shapes = {
            "Deepgram, utterances": {"results": {"channels": [{"alternatives": [{"transcript": " ".join(want), "words": []}]}], "utterances": [{"start": t, "end": t + 2, "channel": 0, "transcript": x, "speaker": n(w), "id": str(t)} for w, t, x in T]}},
            "Deepgram, words": {"results": {"channels": [{"alternatives": [{"transcript": " ".join(want), "words": [{"word": y.lower(), "punctuated_word": y, "start": t + i * .1, "end": t + i * .1 + .1, "speaker": n(w)} for w, t, x in T for i, y in enumerate(x.split())]}]}]}},
            "Avoma": {"transcript": [{"speaker_id": n(w), "transcript": x, "timestamps": [t, t + 1]} for w, t, x in T], "speakers": [{"id": 0, "name": "Sam Ortiz", "is_rep": True}, {"id": 1, "name": "Dana Reyes", "is_rep": False}]},
            "MeetGeek": {"meeting_id": "m", "pagination": {"next_cursor": None}, "sentences": [{"id": t, "speaker": w, "timestamp": f"2026-12-18T1{t // 3600}:{t // 60 % 60:02}:{t % 60:02}Z", "transcript": x} for w, t, x in T]},
            "Attio": {"data": {"transcript": [{"speech": x, "start_time": t, "end_time": t + 2, "speaker": {"name": w}} for w, t, x in T], "raw_transcript": ""}}}
        for kind, raw in shapes.items():
            with self.subTest(kind):
                c = transcripts.parse(json.dumps(raw))
                self.assertEqual([x["text"] for x in c["turns"]], want)
                self.assertEqual(len({x["who"] for x in c["turns"]}), 2)
                self.assertTrue(c["timed"])
        self.assertEqual({p["name"]: p["side"] for p in transcripts.parse(json.dumps(shapes["Avoma"]))["people"]}, {"Sam Ortiz": "us", "Dana Reyes": "them"})

    def test_a_speaker_with_an_odd_name_keeps_their_words(self):
        """The buyer's "no" was printed as the end of the seller's own sentence."""
        for who in ("Priya N.", "Robert Hale Jr.", "dana reyes", "dana@hartley.example", "+1 555-010-2233", "15550102233", "Dana | Hartley", "2nd floor room", "The Hartley Haulage Boardroom With Many People", "Dana Reyes, PhD", "田中"):
            L = [("Sam Ortiz", "Would you sign in January?"), (who, "No, we never agreed to that."), ("Sam Ortiz", "Understood, thanks."), (who, "Bye for now.")]
            for kind in LAYOUTS:
                with self.subTest(who=who, layout=kind):
                    self.assertEqual(said(laid(kind, L)), L)

    def test_what_stands_in_brackets_after_a_name(self):
        for who in ("Dana Reyes [Hartley]", "Dana Reyes (she/her) (Hartley)", "Dana (she/her) Reyes"):
            L = [("Sam Ortiz", "Would you sign?"), (who, "No, never."), ("Sam Ortiz", "Thanks.")]
            for kind in ("Otter", "Fathom", "Fireflies", "Zoom text"):
                with self.subTest(who=who, layout=kind):
                    self.assertEqual(said(laid(kind, L))[1], ("Dana Reyes", "No, never."))
        two = [("Chris Lee (Acme)", "Would you sign?"), ("Chris Lee (Hartley)", "No, never."), ("Chris Lee (Acme)", "Thanks.")]
        self.assertEqual(said(laid("Fathom", two)), two)

    def test_somebody_who_speaks_once(self):
        for who in ("Priya N.", "2nd floor room", "+1 555-010-2233"):
            L = [("Sam Ortiz", "Would you sign?"), ("Dana Reyes", "I would."), (who, "No, we have no budget."), ("Sam Ortiz", "Oh."), ("Dana Reyes", "Sorry.")]
            self.assertEqual(said(laid("Otter", L)), L)

    def test_host_and_guest(self):
        L = [("Host", "Would you sign?"), ("Guest", "No, never."), ("Host", "Fine."), ("Guest", "Bye.")]
        self.assertEqual(said(laid("Name: words", L)), L)
        self.assertEqual(said(laid("Name: words", L[:2])), L[:2])
        self.assertEqual(said("Host: Sam Ortiz\nGuest: Dana Reyes\n\nSam Ortiz: Would you?\nDana Reyes: No.\nSam Ortiz: Fine."), [("Sam Ortiz", "Would you?"), ("Dana Reyes", "No."), ("Sam Ortiz", "Fine.")])  # a heading

    def test_two_people_in_one_caption(self):
        srt = "1\n00:00:01,000 --> 00:00:04,000\n- Sam Ortiz: Would you sign?\n- Dana Reyes: No, never.\n\n2\n00:00:05,000 --> 00:00:08,000\nSam Ortiz: Fine.\n"
        self.assertEqual(said(srt), [("Sam Ortiz", "Would you sign?"), ("Dana Reyes", "No, never."), ("Sam Ortiz", "Fine.")])

    def test_a_time_somebody_mentions_is_not_a_speaker(self):
        for line in ("Let's say Thursday at 3:00", "Thursday 3:00", "So, 9:15"):
            with self.subTest(line):
                got = said(f"Sam Ortiz  0:01\nWhen can we meet?\n\nDana Reyes  0:05\nIt depends.\n{line}\nWe will bring the contract.\n\nSam Ortiz  0:12\nThanks.\n")
                self.assertEqual(got[1], ("Dana Reyes", f"It depends. {line} We will bring the contract."))

    def test_two_times_in_a_file_without_times(self):
        """Two lines that end in a time, and everybody's words were lost but what came after those."""
        L = [("Sam Ortiz", "When can we meet?\nLet's say Thursday at 3:00"), ("Dana Reyes", "No, never.\nGreat, talk Monday, 10:00")] + [("Sam Ortiz", "Would you sign?"), ("Dana Reyes", "No.")] * 3
        self.assertEqual(said("".join(f"{w}: {x}\n\n" for w, x in L)), [(w, x.replace("\n", " ")) for w, x in L])
        self.assertEqual(said("".join(f"{w}:\n{x}\n\n" for w, x in L)), [(w, x.replace("\n", " ")) for w, x in L])  # the name on a line of its own

    def test_a_stamp_with_the_day_in_it(self):
        self.assertEqual(transcripts.parse("[2026-12-21T15:00:10Z] Sam Ortiz: Would you?\n[2026-12-21T15:00:20Z] Dana Reyes: No.\n[2026-12-21T15:00:30Z] Sam Ortiz: Fine.")["start"], "2026-12-21T15:00:10+00:00")

    def test_a_very_long_line(self):
        """20,000 spaces in one line took minutes."""
        import time
        t = time.time()
        for x in (" " * 20000 + "x", "1" * 100000, "a: " * 33000, "[" * 100000):
            for kind in ("Otter", "captions", "Name: words"):
                transcripts.parse(laid(kind, [("Sam Ortiz", "Would you?"), ("Dana Reyes", "No " + x), ("Sam Ortiz", "Fine.")]))
                try:
                    transcripts.parse(x + "\n" + laid(kind, [("Sam Ortiz", "Would you?"), ("Dana Reyes", "No."), ("Sam Ortiz", "Fine.")]))
                except ValueError:
                    pass
        self.assertLess(time.time() - t, 20)

    def test_a_line_that_may_name_a_speaker_is_shown(self):
        o = self.ok("add", "-", "--at", "2026-12-01", stdin="Sam Ortiz: Will you?\nDana from Hartley: No, never.\nSam Ortiz: Fine.\nDana Reyes: Bye.\nSam Ortiz: Bye.")
        self.assertIn('may name a speaker', o)
        self.assertIn('"Dana from Hartley: No, never."', o)
        for kind in LAYOUTS:  # ordinary talk has colons and times in it too
            o = self.ok("add", "-", "--at", "2026-12-02", "--title", kind, "--again", stdin=laid(kind, [("Sam Ortiz", f"{kind}. Two things: price and time."), ("Dana Reyes", "The price: forty a month. We start at 10:30"), ("Sam Ortiz", "Fine: agreed."), ("Dana Reyes", "Bye.")]))
            self.assertNotIn("may name a speaker", o)

    def test_one_name_two_people(self):
        """Our Chris Lee and the buyer's Chris Lee became one, and the buyer's budget was something we had said."""
        L = {"parties": [{"speakerId": "1", "name": "Chris Lee", "affiliation": "Internal"}, {"speakerId": "2", "name": "Chris Lee", "affiliation": "External"}],
             "transcript": [{"speakerId": "1", "text": "Is it approved?", "start": 1}, {"speakerId": "2", "text": "The budget is approved.", "start": 5}]}
        self.ok("add", "-", "--at", "2026-12-01", stdin=json.dumps(L))
        c = self.calls()[0]
        side = {p["name"]: p["side"] for p in c["people"]}
        self.assertEqual([side[x["who"]] for x in c["turns"]], ["us", "them"])
        L["parties"][1]["affiliation"] = "Internal"  # one person, on a phone and a laptop
        self.assertEqual({w for w, _ in said(L)}, {"Chris Lee"})

    def test_a_silent_colleague_with_the_buyers_first_name(self):
        for i, who in enumerate((["sam@acme.example", "sam.keller@hartley.example"], ["sam@acme.example"])):
            self.ok("add", "-", "--at", f"2026-12-0{i + 1}", stdin=json.dumps({"participants": who + ["nina@acme.example"], "sentences": [{"speaker_name": "Nina Walsh", "text": f"Will you sign {i}?"}, {"speaker_name": "Sam Keller", "text": "The budget is approved."}]}))
            self.assertEqual({p["name"]: p["side"] for p in self.calls()[i]["people"]}["Sam Keller"], "them")
        self.ok("add", "-", "--at", "2026-12-03", stdin=json.dumps({"participants": ["sam@acme.example"], "sentences": [{"speaker_name": "Sam Ortiz", "text": "Will you sign?"}, {"speaker_name": "Dana Reyes", "text": "Yes, we will."}]}))
        self.assertEqual(self.calls()[2]["people"][0], {"name": "Sam Ortiz", "email": "sam@acme.example", "side": "us"})

    def test_every_sentence_of_every_speaker(self):
        got = said({"transcript": [{"speaker": "Sam Ortiz", "sentences": [{"text": "Would you sign?", "start": 1}]}, {"speaker": "Dana Reyes", "sentences": [{"text": "No, there is a freeze until spring.", "start": 5}]}]})
        self.assertEqual(got, [("Sam Ortiz", "Would you sign?"), ("Dana Reyes", "No, there is a freeze until spring.")])

    def test_what_was_written_about_a_call_was_not_said_on_it(self):
        note = "Dana was very positive about signing in January and will confirm the budget with finance next week."
        for extra in ({"comments": [{"author": "Sam Ortiz", "text": note}]}, {"chapters": [{"start": 0, "text": note}]}, {"summary": "Sam Ortiz: will send it\nDana Reyes: " + note}, {"action_items": note}):
            for t in ("Sam Ortiz: Would you sign this month?\nDana Reyes: No, never.", [{"speaker": "Sam Ortiz", "text": "Would you sign this month?", "start": 1}, {"speaker": "Dana Reyes", "text": "No, never.", "start": 4}]):
                self.assertEqual(said(dict(extra, title="H", transcript=t)), [("Sam Ortiz", "Would you sign this month?"), ("Dana Reyes", "No, never.")])

    # ---- one file, many calls
    def test_a_row_for_each_sentence_of_several_calls(self):
        """Two customers' calls became one: Lee's "never" was on Dana's deal."""
        f = self.put("export 2026-12-20.csv", "Call ID,Call Date,Speaker,Start,Text\n1,2026-12-01,Sam Ortiz,0:01,Hello Dana\n1,2026-12-01,Dana Reyes,0:05,We will sign\n2,2026-12-08,Sam Ortiz,0:01,Hello Lee\n2,2026-12-08,Lee Park,0:05,We never sign\n")
        self.ok("add", f)
        self.assertEqual([(C.ids_day(c), [x["who"] for x in c["turns"]]) for c in self.calls()], [("2026-12-01", ["Sam Ortiz", "Dana Reyes"]), ("2026-12-08", ["Sam Ortiz", "Lee Park"])])
        flat = [{"call_id": 1, "speaker": "Sam Ortiz", "text": "Hello Dana"}, {"call_id": 2, "speaker": "Lee Park", "text": "Never"}]
        self.assertEqual(len(transcripts.several(json.dumps(flat))), 2)
        self.assertEqual(len(transcripts.several(json.dumps([dict(x, call_id=1) for x in flat]))), 1)
        whole = [{"id": i, "title": w, "transcript": f"Sam Ortiz: Hello {w}\nDana Reyes: Good morning, {w}"} for i, w in enumerate(("one", "two"))]
        self.assertEqual(len(transcripts.several(json.dumps(whole))), 2)

    def test_a_name_and_a_whole_call_to_a_row(self):
        self.ok("add", self.sheet("calls 2026-12-20.csv", ["Name", "Date", "Transcript"], ["Hartley", "2026-12-01", "Sam Ortiz: Hello, one\nDana Reyes: We will"], ["Brava", "2026-12-02", "Sam Ortiz: Hello, two\nLee Park: We won't sign anything"]))
        self.assertEqual([c["id"] for c in self.calls()], ["2026-12-01-hartley", "2026-12-02-brava"])
        self.assertEqual(said("Name,Transcript\nSam Ortiz,Would you sign?\nDana Reyes,\"No, never.\"\n"), [("Sam Ortiz", "Would you sign?"), ("Dana Reyes", "No, never.")])

    def test_a_meeting_that_repeats_under_one_id(self):
        """Only the first week of a weekly call was kept, and nothing said so."""
        H = ["Meeting ID", "Topic", "Deal Name", "Start Time", "Transcript"]
        one, two = "Sam Ortiz: Hello, one\nDana Reyes: We will sign", "Sam Ortiz: Hello, two\nDana Reyes: The board said no"
        self.ok("add", self.sheet("z.csv", H, [811, "Weekly", "Fleet", "2026-12-01", one], [811, "Weekly", "Fleet", "2026-12-08", two], [811, "Weekly", "Vans", "2026-12-08", two]))
        self.assertEqual([(C.ids_day(c), [d["name"] for d in c["crm"]]) for c in self.calls()], [("2026-12-01", ["Fleet"]), ("2026-12-08", ["Fleet", "Vans"])])

    def test_a_call_split_over_rows(self):
        H = ["Call ID", "Part", "Date", "Transcript"]
        a, z = "Sam Ortiz: Hello there\nDana Reyes: We like it", "Sam Ortiz: Will you sign?\nDana Reyes: The board said no"
        o = self.ok("add", self.sheet("z.csv", H, [1, 2, "2026-12-01", z], [1, 1, "2026-12-01", a]))
        self.assertNotIn("MISSING", o)
        self.assertEqual([x["text"] for x in self.calls()[0]["turns"]], ["Hello there", "We like it", "Will you sign?", "The board said no"])
        self.assertIn("A PART OF IT IS MISSING", self.ok("add", self.sheet("y.csv", H, [2, 1, "2026-12-02", a + " so far"], [2, 3, "2026-12-02", z + " again"])))

    def test_a_cell_that_excel_cut(self):
        long = "\n".join(("Sam Ortiz: tell me more please %d" if i % 2 else "Dana Reyes: we think about it a lot %d") % i for i in range(2000))
        H = ["Call ID", "Title", "Start Time", "Transcript"]
        self.assertIn("CUT SHORT", self.ok("add", self.sheet("z.csv", H, [1, "Hartley", "2026-12-01", long[:32767]])))
        self.assertNotIn("CUT SHORT", self.ok("add", self.sheet("y.csv", H, [2, "Brava", "2026-12-01", long[:32700]])))

    # ---- when it was
    def test_a_date_is_read_or_asked_about(self):
        """An export of old calls was filed on the day it was exported, because its dates were American."""
        H, t = ["Call ID", "Title", "Call Date", "Transcript"], "Sam Ortiz: Hello, this is number %d\nDana Reyes: We will sign it"
        self.ok("add", self.sheet("export 2026-12-20.csv", H, [1, "A", "11/03/2026", t % 1], [2, "B", "12/14/2026 10:00", t % 2], [3, "C", "", t % 3]))
        self.assertEqual([c["id"] for c in self.calls()], ["2026-11-03-a", "2026-12-14-b", "2026-12-20-c"])
        self.assertIn("reads two ways: 2026-11-03 or 2026-03-11", self.no("add", self.sheet("export 2026-12-21.csv", H, [4, "D", "11/03/2026", t % 4])))
        self.assertIn("can't be read", self.no("add", self.sheet("export 2026-12-22.csv", H, [5, "E", "last week", t % 5])))
        self.assertEqual(len(self.calls()), 3)
        for v, day in (("14.12.2026", "2026-12-14"), ("Dec 14, 2026 10:00 AM", "2026-12-14T10:00"), ("2026-12-14 10:00 PST", "2026-12-14"), ("Mon, 14 Dec 2026 10:00:00 GMT", "2026-12-14T10:00"), ("12/14/26 3:30 PM", "2026-12-14T15:30"), ("2026-12-14T10:00:00Z", "2026-12-14T10:00")):
            self.assertEqual(transcripts.moment(v)[0][:16], day)

    def test_the_day_it_was_written_down_comes_last(self):
        row = ["1", "2026-12-20", "2026-12-01", "Sam Ortiz: Hello, one\nDana Reyes: We will sign"]
        self.ok("add", self.sheet("z.csv", ["Call ID", "Created At", "Call Date", "Transcript"], row))
        T = [{"speaker": "Sam", "text": "hello"}]
        self.assertEqual(self.calls()[0]["start"], "2026-12-01")
        self.assertEqual(transcripts.parse(json.dumps({"created_at": "2026-12-22T09:00:00Z", "meeting": {"start_time": "2026-12-15T10:00:00Z"}, "transcript": T}))["start"][:10], "2026-12-15")
        self.assertEqual(transcripts.parse(json.dumps({"created_at": "2026-12-22T09:00:00Z", "transcript": T}))["start"][:10], "2026-12-22")

    def test_one_day_is_not_for_several_calls(self):
        f = self.sheet("z.csv", ["Call ID", "Title", "Start Time", "Transcript"], [1, "A", "2026-12-01", "Sam Ortiz: Hello, one\nDana Reyes: Yes"], [2, "B", "2026-12-08", "Sam Ortiz: Hello, two\nDana Reyes: No"])
        self.assertIn("a file here holds several", self.no("add", f, "--at", "2026-12-20"))
        self.assertEqual(self.calls(), [])
        self.ok("add", self.put("a.vtt", vtt()), self.put("b.vtt", vtt(TALK[:2])), "--at", "2026-12-20")  # two calls of one day

    def days_of(self, zone, head, *stamps):
        """The days that calls land on, for a team in this zone."""
        if not C.zone(zone):
            self.skipTest("no time zone data here")
        self.ok("config", "timezone", zone)
        text = "id,deal_name," + head + ",transcript\n" + "".join(f'{i},Fleet,{s},"Sam Ortiz: Hello, this is number {zone} {head} {s}\nDana Reyes: We will sign it"\n' for i, s in enumerate(stamps))
        return [C.ids_day(transcripts.parse(c)) for c in transcripts.several(text)]

    def test_the_day_a_whole_column_of_times_means(self):
        """A warehouse's dates, written as midnight UTC, each came out a day early in California. Its UTC times with no zone came out a day late."""
        LA, SYD = "America/Los_Angeles", "Australia/Sydney"
        self.assertEqual(self.days_of(LA, "CALL_DATETIME", "2026-11-03T00:00:00.000Z", "2026-11-04T00:00:00.000Z"), ["2026-11-03", "2026-11-04"])
        self.assertEqual(self.days_of(LA, "CALL_DATETIME", "2026-11-04T00:00:00Z", "2026-11-04T18:30:00Z"), ["2026-11-03", "2026-11-04"])  # four in the afternoon
        self.assertEqual(self.days_of(LA, "CALL_DATETIME", "2026-11-04 00:30:00.000", "2026-11-04 18:30:00.000"), ["2026-11-03", "2026-11-04"])  # UTC, or it was in the night
        self.assertEqual(self.days_of(LA, "CALL_DATETIME", "2026-11-04 16:30:00", "2026-11-04 08:00:00"), ["2026-11-04"] * 2)
        self.assertEqual(self.days_of(SYD, "CALL_DATETIME", "2026-11-04 14:00:00", "2026-11-04 09:00:00"), ["2026-11-04"] * 2)
        self.assertEqual(self.days_of(SYD, "CALL_DATETIME", "2026-11-03 23:00:00", "2026-11-04 03:00:00"), ["2026-11-04"] * 2)

    def test_what_a_warehouse_calls_the_day(self):
        for head in ("CALL_DATETIME", "started_at", "CALL_START_TIME", "CALL_TIMESTAMP", "CONVERSATION_DATETIME", "EVENT_DATE", "START_TIME_UTC", "Meeting Date"):
            with self.subTest(head):
                self.assertEqual(self.days_of("America/New_York", head, "2026-11-04T01:00:00Z"), ["2026-11-03"])

    def test_no_column_says_when(self):
        H, a, z = ["ID", "Topic", "Account", "Transcript"], "Sam Ortiz: Hello, one\nDana Reyes: Yes", "Sam Ortiz: Hello, two\nDana Reyes: No"
        o = self.no("add", self.sheet("e.csv", H, [1, "A", "F", a], [2, "B", "G", z]))
        self.assertIn("calls 1, 2 of 2: when was this call? In this file no column says when it was held (they are ID, Topic", o)  # once, not for every call
        self.assertIn("FILED ON 2026-12-20", self.ok("add", self.sheet("e 2026-12-20.csv", H, [1, "A", "F", a], [2, "B", "G", z])))

    def test_a_databases_rows_as_json(self):
        """Its own column names, a call to a row: refused, or, with one row to a line, all but one of the calls were dropped."""
        T = lambda w: [{"speaker": "Sam Ortiz", "start": 1, "text": f"Hello {w}"}, {"speaker": "Dana Reyes", "start": 5, "text": "We will sign"}]
        rows = [{"CONVERSATION_KEY": i, "DEAL_ID": f"D{d}", "DEAL_NAME": f"Deal {d}", "CALL_DATETIME": f"2026-11-0{i}T15:00:00Z", "TRANSCRIPT": T(i), "PARTICIPANTS": [{"name": "Dana Reyes", "affiliation": "External"}]} for i, d in ((1, 1), (1, 2), (2, 3))]
        for text in (json.dumps(rows), "\n".join(map(json.dumps, rows)), json.dumps({"data": [dict(r, TRANSCRIPT=json.dumps(r["TRANSCRIPT"])) for r in rows]})):
            got = [transcripts.parse(x) for x in transcripts.several(text)]
            self.assertEqual([(c["start"][:10], [d["name"] for d in c["crm"]], len(c["turns"])) for c in got], [("2026-11-01", ["Deal 1", "Deal 2"], 2), ("2026-11-02", ["Deal 3"], 2)])

    def test_the_teams_own_clock(self):
        """--at 2026-12-21T14:00 in Sydney was filed as UTC, a day late."""
        for z, at, day in (("Australia/Sydney", "2026-12-21T14:00", "2026-12-21"), ("Australia/Sydney", "2026-12-21", "2026-12-21"), ("America/Los_Angeles", "2026-12-22T00:00:00Z", "2026-12-21"), ("America/Los_Angeles", "2026-12-22T00:30:00Z", "2026-12-21"), ("America/Los_Angeles", "2026-12-22", "2026-12-22")):
            if not C.zone(z):
                self.skipTest("no time zone data here")
            self.ok("config", "timezone", z)
            o = self.ok("add", "-", "--title", z + at, "--at", at, stdin=vtt(TALK + [("Sam Ortiz", 30, z + at)]))
            self.assertIn("added " + day, o)

    # ---- parts and second tries
    def test_a_second_recording_starts_its_clock_again(self):
        a, b = self.put("a 2026-12-01.vtt", vtt([("Sam Ortiz", 1, "One two three four"), ("Dana Reyes", 600, "We like it a lot")])), self.put("b.vtt", vtt([("Sam Ortiz", 1, "Second part begins now"), ("Dana Reyes", 300, "The board said no")]))
        self.ok("add", a, b, "--join")
        self.assertEqual([x["t"] for x in self.calls()[0]["turns"]], [1, 600, 606, 905])
        self.assertIn("same words", self.no("add", a, a, "--join"))
        page = self.put("c.vtt", vtt([("Sam Ortiz", 610, "It goes on from there"), ("Dana Reyes", 700, "And on")]))
        self.ok("add", a, page, "--join")  # the next page of the same recording
        self.assertEqual([x["t"] for x in self.calls()[1]["turns"]], [1, 600, 610, 700])
        self.assertIn("wrong order", self.no("add", self.put("e.vtt", vtt([("Sam Ortiz", 700, "This is the end of the call")])), b, "--join"))

    def test_a_clock_on_the_wall(self):
        for a, b, d in (("11:58 AM", "12:03 PM", 300), ("11:58 PM", "12:03 AM", 300), ("1:00 PM", "1:45 PM", 2700)):
            c = transcripts.parse(f"Sam Ortiz {a}\nhello there\n\nDana Reyes {b}\nhi there\n\nSam Ortiz {b}\nbye")
            self.assertEqual([x["t"] for x in c["turns"]], [0, d, d])

    def test_putting_a_better_reading_in_keeps_its_deals(self):
        self.ok("add", self.sheet("z.csv", ["Call ID", "Deal ID", "Deal Name", "Start Time", "Transcript"], [1, "d1", "Fleet", "2026-12-01", "Sam Ortiz: Hello, one\nDana Reyes: We will sign"]))
        self.ok("add", "-", "--replace", "2026-12-01-fleet", stdin="Sam Ortiz: Hello, one.\nDana Reyes: We'll sign now")
        self.assertEqual([d["name"] for d in self.calls()[0]["crm"]], ["Fleet"])

    # ---- deals
    def test_dates_and_columns_as_crms_write_them(self):
        self.ok("deals", "--load", self.put("d.csv", "Deal - ID,Deal - Title,Deal - Organization,Deal - Expected close date\n1,A,Hartley,12/30/26\n2,B,Brava,\"Dec 30, 2026\"\n3,C,Nord,30-Dec-2026\n,,,\n4,D,Lark,2026/12/30\n"))
        self.assertEqual({(d["account"], d["close"]) for d in self.deals().values()}, {(a, "2026-12-30") for a in ("Hartley", "Brava", "Nord", "Lark")})
        self.assertIn("no column here holds the deals' names. The columns: Label, Amount", self.no("deals", "--load", self.put("e.csv", "Label,Amount\nA,5\n")))

    def test_letters_after_an_amount(self):
        """500 kr was half a million, and 41,000 MXN was 41 billion."""
        for v, n in (("500 kr", 500), ("41,000 MXN", 41000), ("500 KES", 500), ("41k", 41000), ("41 K EUR", 41000), ("$1.2m", 1200000), ("500 million", 5e8), ("€41,000", 41000), ("41000 per year", 41000)):
            self.assertEqual(C.deal_value("amount", v), n, v)
        with self.assertRaises(C.Oops):
            C.deal_value("amount", "3 crore")

    def test_the_currency_an_amount_is_in(self):
        self.ok("deals", "--load", self.put("d.csv", "Deal ID,Name,Amount,Amount Currency\n1,A,€41000,\n2,B,CAD 500,\n3,C,41000,EUR\n4,D,$700,\n"))
        self.assertEqual({k: d.get("currency") for k, d in self.deals().items()}, {"A": "EUR", "B": "CAD", "C": "EUR", "D": None})
        self.ok("deal", "A", "amount=£9000")
        self.assertEqual(self.deals()["A"]["currency"], "GBP")
        self.assertIn("counted in USD", self.ok("deals", "--load", self.put("e.csv", "Deal ID,Name,Amount\n5,E,500 kr\n")))

    def test_two_customers_with_a_renewal(self):
        """The second Renewal wrote its amount over the first."""
        f = self.put("p.csv", "Opportunity Name,Account Name,Amount\nRenewal,Hartley,10000\nRenewal,Brava,99000\n")
        self.ok("deals", "--load", f)
        self.assertEqual({k: d["amount"] for k, d in self.deals().items()}, {"Renewal (Hartley)": 10000, "Renewal (Brava)": 99000})
        self.assertIn("0 deals added, 0 changed, 2", self.ok("deals", "--load", f))
        self.assertIn("0 deals added, 1 changed", self.ok("deals", "--load", self.put("q.csv", "Opportunity Name,Account Name,Amount\nRenewal,Hartley,12000\n")))
        self.assertEqual(self.deals()["Renewal (Hartley)"]["amount"], 12000)
        self.assertIn("another row has this name", self.no("deals", "--load", self.put("r.csv", "Name,Account,Amount\nVans,Hartley,1\nVans,Hartley,2\n")))

    def test_names_in_other_letters(self):
        """Erasing one Japanese deal kept every other one out."""
        self.ok("deal", "田中運輸", "amount=1")
        self.ok("forget", "田中運輸", "--deal", "--yes")
        self.ok("deals", "--load", self.put("d.csv", "ID,Name,Amount\n2,佐藤商事,300\n"))
        self.assertIn("erased here", self.no("deals", "--load", self.put("e.csv", "ID,Name,Amount\n1,田中運輸,300\n")))
        self.assertEqual(list(self.deals()), ["佐藤商事"])
        self.assertEqual(C.slug("Hartley fleet"), "hartley-fleet")

    def test_the_id_an_older_version_gave_them(self):
        with open(os.path.join(self.d, "deals.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"at": "2026-12-01", "deal": "da39a3ee", "set": {"name": "田中運輸", "status": "open"}}, ensure_ascii=False) + "\n")
        self.ok("deal", "田中運輸", "amount=5")
        self.assertEqual([(d["id"], d["amount"]) for d in self.deals().values()], [("da39a3ee", 5)])
        self.ok("forget", "田中運輸", "--deal", "--yes")
        self.assertIn("erased", self.no("deals", "--load", self.put("e.csv", "ID,Name\n1,田中運輸\n")))

    def test_a_line_break_nobody_sees(self):
        """A deal pasted from a web page vanished: its name held U+2028, which cut its line in two."""
        for n, x in enumerate("\u2028\x85"):
            with open(os.path.join(self.d, "deals.jsonl"), "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps({"at": "2026-12-01", "deal": f"d{n}", "set": {"name": f"Hart{x}ley {n}", "status": "open"}}, ensure_ascii=False) + "\n")
        self.assertEqual(sorted(d["id"] for d in self.deals().values()), ["d0", "d1"])
        self.assertEqual(C.deal_value("name", "Hart\u2028ley"), "Hart ley")
        import cloud
        text = read(os.path.join(self.d, "deals.jsonl"))
        self.assertEqual(cloud.sound(C, "book", "deals", text), text)
        self.assertEqual(cloud.merge(C, "book", "deals", text, text)[0], text)


class Money(Base):
    def test_a_currency_in_words(self):
        """Counting dollars as euros because the column says "US Dollar" would be worse than having no amount."""
        self.start()
        self.ok("config", "currency", "EUR")
        p = os.path.join(self.tmp, "d.csv")
        with open(p, "w", encoding="utf-8") as f:
            f.write("Deal Name,Amount,Currency\nA,5,U.S. Dollar\nB,6,CAD - Canadian Dollar\nC,7,Euro\nD,8,Gold\n")
        self.assertIn("amount left as it was here: nobody can tell what money 'Gold' is", self.ok("deals", "--load", p))
        self.assertEqual({n: (d.get("amount"), d.get("currency")) for n, d in ((d["name"], d) for d in C.Book(self.d).deals.values())}, {"A": (5, "USD"), "B": (6, "CAD"), "C": (7, "EUR"), "D": (None, None)})
