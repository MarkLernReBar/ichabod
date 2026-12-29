"""What goes wrong in real life: odd files, half-written folders, two sessions at once."""
import csv, io, json, os, re, subprocess, sys, time, unittest, zipfile
import shapes
from test_calls import NOTE, ROOT, TALK, Base, C, FakeDb, read, transcripts, vtt
from test_calls import Cloud as OnThePage


def docx(text, names=("word/document.xml",)):
    from xml.sax.saxutils import escape
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    p = "".join("<w:p><w:r>" + "<w:br/>".join(f'<w:t xml:space="preserve">{escape(l)}</w:t>' for l in b.split("\n")) + "</w:r></w:p>" for b in text.split("\n\n"))
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w") as z:
        for n in names:
            z.writestr(n, f'<?xml version="1.0"?><w:document xmlns:w="{W}"><w:body>{p}</w:body></w:document>')
    return o.getvalue()


class Recorders(unittest.TestCase):
    def good(self, c):
        self.assertEqual([x["text"] for x in c["turns"]][:2], [shapes.A, shapes.B])
        self.assertNotEqual(c["turns"][0]["who"], c["turns"][1]["who"])
        self.assertLess(len(c["turns"]), 4)
        self.assertIn(c["turns"][-1]["text"], (shapes.B, shapes.C))

    def test_every_layout(self):
        for k, v in shapes.SHAPES.items():
            with self.subTest(k):
                if k == "granola api":
                    v = dict(v, hasMore=False)
                c = transcripts.parse(v if isinstance(v, str) else json.dumps(v))
                self.good(c)
                if isinstance(v, str):
                    self.good(transcripts.parse(transcripts.decode(docx(v))))
                    for enc in ("utf-8-sig", "utf-16", "utf-16-le"):
                        self.good(transcripts.parse(transcripts.decode(v.encode(enc))))
                    self.good(transcripts.parse(v.replace("\n", "\r\n")))

    def test_answers_from_a_connected_recorder(self):
        for k, v in shapes.ANSWERS.items():
            with self.subTest(k):
                got = transcripts.several(v if isinstance(v, str) else json.dumps(v))
                self.assertEqual(len(got), 1)
                self.good(transcripts.parse(got[0]))

    def test_answers_that_are_not_what_was_said(self):
        for k, (v, why) in shapes.REFUSED.items():
            with self.subTest(k), self.assertRaisesRegex(ValueError, why):
                transcripts.parse(v if isinstance(v, str) else json.dumps(v))

    def test_a_list_of_calls(self):
        for k, (v, ids, more) in shapes.LISTS.items():
            with self.subTest(k):
                rows, again = transcripts.listed(json.dumps(v))
                self.assertEqual(([i for i, _, _ in rows], again), (ids, more))
        for bad in ("transcripts[1]{id,title}:\n abc,Pilot", '{"ok": true}', '{"meetings": [{"id": "a", "title": "x"}, {"title": "no id"}]}', "", "[1, 2"):
            with self.subTest(bad), self.assertRaises(ValueError):
                transcripts.listed(bad)

    def test_pages_of_plain_text_cut_in_the_middle(self):
        s = f"Me: {shapes.A}\nThem: {shapes.B}\nMe: {shapes.C}"
        for cut in (s.index("four"), s.index("Me: U"), s.index("Hi")):
            a, b = s[:cut], s[cut:]
            wrap = lambda t, n: json.dumps(shapes.mcp({"transcript": t, "next_offset": n}))
            self.good(transcripts.join([wrap(a, cut), wrap(b, None)]))
            with self.assertRaisesRegex(ValueError, "there is more"):
                transcripts.join([wrap(a, cut), wrap(b, 99)])

    def test_talk_about_a_summary_is_still_talk(self):
        for s in ("Sam Ortiz: Next steps?\nDana Reyes: Send the summary.\nSam Ortiz: Action items: one, the contract.", "0:01 - Sam Ortiz\nLet me share the\nSummary\nof it all.\n0:09 - Dana Reyes\nFine.\n0:12 - Sam Ortiz\nGood.",
                  "Sam: Hello there.\nDana: Hello to you.", "- Sam: Hello there.\n- Dana: Hello.\n- Sam: Shall we?"):
            self.assertGreater(len(transcripts.parse(s)["turns"]), 1)

    def test_notes_around_a_transcript_were_not_said(self):
        s = f"Transcript\nSam Ortiz: {shapes.A}\nDana Reyes: {shapes.B}\nSam Ortiz: {shapes.C}\n\nSummary\n\nSam Ortiz: Will send it.\nThey agreed."
        self.good(transcripts.parse(s))
        c = transcripts.parse(json.dumps({"transcript": "we would like to sign in january and then see how it goes from there with all of the trucks and drivers", "summary": "They like it. " * 40}))
        self.assertTrue(c["turns"][0]["text"].startswith("we would"))

    def test_no_word_is_lost_to_a_heading(self):
        """What people say can be "Notes." and "Transcript." and "Next steps", in every layout."""
        for T in ([("Sam Ortiz", "Did you get the document?"), ("Dana Reyes", "Notes."), ("Sam Ortiz", "Which one?"), ("Dana Reyes", "Transcript"), ("Sam Ortiz", "And after that?"), ("Dana Reyes", "Next steps"), ("Sam Ortiz", "Good.")],
                  [("Sam Ortiz", "The agenda: notes, pricing, next steps."), ("Dana Reyes", "In summary, it took four months."), ("Sam Ortiz", "Action items: I send the contract."), ("Dana Reyes", "Key takeaways: price is fine.")]):
            want = " ".join(x for _, x in T)
            colon = "\n".join(f"{w}: {x}" for w, x in T)
            under = lambda gap: "\n\n".join(f"{w}  0:{i:02d}{gap}{x}" for i, (w, x) in enumerate(T, 1))
            for k, s in {"colon": colon, "blank": colon.replace("\n", "\n\n"), "bullets": "\n".join("- " + l for l in colon.split("\n")), "under": under("\n"), "under, blank": under("\n\n"),
                         "titled": "Transcript\n\n" + under("\n"), "titled, blank": "Transcript\n\n" + under("\n\n"), "agenda first": "Agenda\n1. Price\n\n" + colon, "notes first, no title": "Notes\n\nCall her.\n\n" + colon + "\nDana Reyes: Bye.\nSam Ortiz: Bye.",
                         "notes first": "Summary\n\nWent well.\n\nTranscript\n\n" + under("\n"), "both sides": "Notes\n\nWent well.\n\n## Transcript\n\n" + colon + "\n\nAction items\n\n- call her",
                         "in a field": json.dumps({"title": "Pilot", "notes": colon + "\nDana Reyes: Bye.\nSam Ortiz: Bye."}), "lines": json.dumps({"transcript": colon.split("\n")})}.items():
                with self.subTest(k, first=T[0][1]):
                    got = " ".join(x["text"] for x in transcripts.parse(s)["turns"])
                    self.assertEqual(got.replace(" Bye. Bye.", ""), want)
        s = "Transcript\n\nSam: One.\nDana: Two.\n\nNext steps\n\nSam: Three.\nDana: Four."  # headings inside a talk
        c = transcripts.parse(s)
        self.assertEqual([x["who"] for x in c["turns"]], ["Sam", "Dana", "Sam", "Dana"])
        self.assertIn("HEADING", c["say"][0])

    def test_pages_cut_at_any_letter(self):
        T = [("Sam Ortiz", shapes.A), ("Dana Reyes", shapes.B), ("Sam Ortiz", shapes.C)]
        for s in ("\n".join(f"{w}: {x}" for w, x in T), "\n\n".join(f"{w}  0:{i}3\n{x}" for i, (w, x) in enumerate(T)), "\n".join(f"[00:0{i}] {w}: {x}" for i, (w, x) in enumerate(T))):
            for cut in range(1, len(s)):
                with self.subTest(s[:cut][-20:]):
                    self.good(transcripts.join([json.dumps({"transcript": s[:cut], "next_offset": cut}), json.dumps({"transcript": s[cut:], "next_offset": None})]))
        two = transcripts.join([shapes.SHAPES["meet doc"], shapes.SHAPES["meet doc"].replace(shapes.A, "We are back.")])  # stopped and started again: two documents
        self.assertTrue(any(x["text"].endswith("on Thursday. We are back.") for x in two["turns"]))

    def test_times_as_links_and_with_the_day(self):
        u = "(https://fathom.example/calls/9?timestamp=3)"
        for a, b in (("[0:0%d]" + u + " %s: %s", "\n"), ("**%s** [0:0%d]" + u + "\n%s", "\n\n"), ("[2026-12-21T15:00:0%d-05:00] %s: %s", "\n")):
            L = [(3, "Sam Ortiz", shapes.A), (7, "Dana Reyes", shapes.B), (9, "Sam Ortiz", shapes.C)]
            self.good(transcripts.parse(b.join(a % ((w, t, x) if a[0] == "*" else (t, w, x)) for t, w, x in L)))
        z = [{"text": x, "ts": f"00:00:0{t}.100", "end_ts": f"00:00:0{t}.900", "users": [{"username": w}]} for t, w, x in ((3, "Sam Ortiz", shapes.A), (7, "Dana Reyes", shapes.B))]
        self.good(transcripts.parse(json.dumps({"transcript": {"timeline": z}})))

    def test_damaged_answers_never_crash(self):
        import random
        r = random.Random(7)
        for v in [*shapes.ANSWERS.values(), *(x[0] for x in shapes.REFUSED.values()), *(x[0] for x in shapes.LISTS.values())]:
            s = v if isinstance(v, str) else json.dumps(v)
            for _ in range(12):
                i, j = sorted(r.randrange(len(s)) for _ in "ab")
                for t in (s[:i], s[:i] + s[j:], s[i:]):
                    for f in (transcripts.parse, transcripts.several, transcripts.listed):
                        try:
                            f(t)
                        except ValueError:
                            pass

    def test_days_in_the_heading(self):
        for k in ("meet doc", "teams docx new"):
            self.assertEqual(transcripts.parse(shapes.SHAPES[k])["start"], "2026-12-21")

    def test_part_of_a_call_is_refused_and_parts_join(self):
        a = shapes.SHAPES["granola api"]
        with self.assertRaisesRegex(ValueError, "part of the call"):
            transcripts.parse(json.dumps(a))
        b = {"transcript": [{"speaker": {"source": "microphone", "attribution": "me", "name": "Sam Ortiz"}, "text": shapes.C, "start_time": "2026-12-21T15:00:30Z"}], "hasMore": False}
        c = transcripts.join([json.dumps(a), json.dumps(b)])
        self.good(c)
        self.assertEqual(len(c["turns"]), 3)
        self.assertEqual([(p["name"], p["side"]) for p in c["people"]], [("Sam Ortiz", "us"), ("Them", "them")])

    def test_more_than_one_call_in_an_answer(self):
        one = shapes.SHAPES["gong one"]
        two = json.loads(json.dumps(one))
        two["callTranscripts"].append({"callId": "2", "transcript": [{"speakerId": "77", "topic": "x", "sentences": [{"start": 0, "end": 4000, "text": "A different call about fuel cards."}]}]})
        two["calls"].append({"metaData": {"id": "2", "title": "Fuel", "started": "2026-12-20T10:00:00Z"}, "parties": [{"speakerId": "77", "name": "Lee Park", "affiliation": "External"}]})
        got = [transcripts.parse(x) for x in transcripts.several(json.dumps(two))]
        self.assertEqual([(c["title"], c["start"][:10], c["turns"][0]["who"]) for c in got], [("Pilot", "2026-12-21", "Sam Ortiz"), ("Fuel", "2026-12-20", "Lee Park")])
        for k, v in shapes.SHAPES.items():
            self.assertEqual(len(transcripts.several(v if isinstance(v, str) else json.dumps(v))), 1, k)

    def test_what_is_not_a_transcript_is_refused(self):
        for b in (b"%PDF-1.7 ...", b"ID3\x03\x00\x00\x00\x00\x00 lots of sound" + bytes(500), docx("x", ("xl/workbook.xml",)), b"PK\x03\x04broken", b"{\\rtf1 hello}", b"<!doctype html><p>Sam: hi</p>", b'{"transcript": [{"speaker": "Sam", "text": "cut sh', b"", b"   \n"):
            with self.subTest(b[:12]), self.assertRaises(ValueError):
                transcripts.parse(transcripts.decode(b))

    def test_words_are_never_given_to_the_wrong_person(self):
        c = transcripts.parse("Sam Ortiz: Hello there.\nSam Ortiz: How are things?\nDana: Not good.\nSam Ortiz: Sorry.\nPriya Nair: I sign the budget.")
        self.assertEqual([x["who"] for x in c["turns"]], ["Sam Ortiz", "Dana", "Sam Ortiz", "Priya Nair"])
        c = transcripts.parse("[0:01] Sam Ortiz: Two things.\nPrice: forty a month.\n[0:09] Dana Reyes: Fine.")
        self.assertEqual([x["text"] for x in c["turns"]], ["Two things. Price: forty a month.", "Fine."])

    def test_no_spaces_between_words(self):
        c = transcripts.parse("Sam: 你好，一月可以签吗？\nLi: 我们一月不能保证。财务还没看过这个数字。")
        c.update(id="x", mark="x")
        self.assertEqual(C.locate(c, "财务还没看过")[0], 2)
        self.assertGreater(c["turns"][1]["d"], 3)


class Folder(Base):
    def put(self, n, b):
        p = os.path.join(self.tmp, n)
        with open(p, "wb") as f:
            f.write(b)
        return p

    def test_what_is_new_since_last_time(self):
        self.start()
        self.assertIn("List fathom calls from 2026-11-22 on: none are here from fathom yet", self.ok("new", "fathom"))
        talk = lambda w: "Sam Ortiz: How did it go?\nDana Reyes: It went %s.\nSam Ortiz: Good." % w
        self.ok("add", "-", "--title", "One", "--at", "2026-12-20", "--source", "Fathom:1", stdin=talk("well"))
        self.ok("add", "-", "--title", "Two", "--at", "2026-12-19", "--source", "fathom:2", stdin=talk("badly"))
        self.ok("add", "-", "--title", "Typed in", "--at", "2026-12-22", stdin=talk("quickly"))
        self.assertIn("from 2026-12-06 on", self.ok("new", "Fathom"))
        self.ok("forget", "fathom:2", "--yes")
        o = self.ok("new", "fathom:1", "fathom:2", "fathom:3")
        self.assertEqual(o, "fathom:3\n1 new, 1 here already, 1 erased or left out: don't fetch it\nHere but not read yet: 2026-12-20-one\n")
        item = lambda i, d: {"recording_id": i, "title": "Call %d" % i, "created_at": d + "T10:00:00Z"}
        p = self.put("p1.json", json.dumps(shapes.mcp({"items": [item(1, "2026-12-20"), item(3, "2026-12-21")], "next_cursor": "x"})).encode())
        q = self.put("p2.json", json.dumps({"items": [item(3, "2026-12-21"), item(4, "2026-12-09")], "next_cursor": None}).encode())
        self.assertIn("ANOTHER PAGE", self.ok("new", "fathom", p))
        o = self.ok("new", "fathom", p, q)  # a late one is as new as any
        self.assertIn("fathom:3  2026-12-21  Call 3\nfathom:4  2026-12-09  Call 4\n2 new, 1 here", o)
        self.assertNotIn("ANOTHER", o)
        self.assertIn("whose list", self.no("new", p))
        self.assertIn("no such file", self.no("new", "fathom", "gone.json"))
        self.assertIn("already have it", self.ok("add", "-", "--at", "2026-12-22", "--source", "fathom:4", stdin=talk("quickly")))  # it was here with no id
        self.assertIn("already have it", self.ok("add", "-", "--at", "2026-12-20", "--source", "zoom:Ab==", stdin=talk("well")))  # and from another recorder
        self.assertIn("0 new, 2 here", self.ok("new", "zoom:Ab==", "zoom:Ab==", "fathom:1", "fathom:4"))
        self.ok("forget", "2026-12-20-one", "--yes")
        self.assertIn("2 erased", self.ok("new", "zoom:Ab==", "fathom:1"))

    def test_a_call_left_out_by_its_id(self):
        self.start()
        self.one("Fathom 77 review")
        self.assertIn("no call here", self.no("forget", "fathom:7"))
        self.assertIn("nothing was erased", self.ok("forget", "fathom:7", "--yes"))
        self.assertIn("1 call\n", self.ok("list"))
        self.assertIn("0 new", self.ok("new", "fathom:7"))
        self.assertIn("erased", self.no("add", "-", "--at", "2026-12-21", "--source", "fathom:7", stdin="Sam: hello\nDana: hi there\nSam: so"))
        self.assertIn("no call matches", self.no("forget", "Nobody", "--yes"))

    def test_a_meeting_that_repeats_under_one_id(self):
        self.start()
        p = self.put("z.json", json.dumps({"meetings": [{"id": 555, "topic": "Weekly", "start_time": d} for d in ("2026-12-14T15:00:00Z", "2026-12-21T15:00:00Z")]}).encode())
        self.assertIn("a meeting that repeats", self.ok("new", "zoom", p))

    def test_nothing_is_passed_over_in_silence(self):
        self.start()
        o = self.ok("add", "-", "--at", "2026-12-14", "--source", "zoom:555", stdin="Notes\n\nCall her Monday.\n\nTranscript\n\nSam: How was it?\nDana: Good.\nSam: So.")
        self.assertIn("LEFT OUT 4 words", o)
        o = self.ok("add", "-", "--at", "2026-12-21", "--source", "zoom:555", stdin="Sam: And this week?\nDana: Bad.\nSam: Oh.")
        self.assertIn("Is it another call?", o)
        p = self.put("z.json", json.dumps({"meetings": [{"id": 555, "topic": "Weekly", "start_time": "2026-12-21T15:00:00Z"}]}).encode())
        self.assertIn("this one is NOT here", self.ok("new", "zoom", p))
        self.ok("add", "-", "--at", "2027-12-21", "--source", "zoom:9", stdin="Sam: Wrong year?\nDana: Yes.\nSam: Oh.")
        self.assertIn("from 2026-12-08 on", self.ok("new", "zoom"))

    def test_a_bad_answer_does_not_stop_the_rest(self):
        self.start()
        bad = self.put("bad.json", json.dumps(shapes.REFUSED["granola, no plan for it"][0]).encode())
        good = self.put("2026-12-21 pilot.json", json.dumps(shapes.ANSWERS["fathom, get transcript"]).encode())
        code, o, e = self.run_("add", bad, good)
        self.assertEqual(code, 1)
        self.assertIn("answered with an error", e)
        self.assertIn("1 to read", o)

    def test_a_quote_keeps_its_not(self):
        self.start()
        talk = [("Sam Ortiz", 1, "Can you sign in January?"), ("Dana Reyes", 5, "I can't promise January. No, we can meet on the sixth. We are not in any way ready to sign.")]
        i = self.one(talk=talk, note=None)
        n = lambda q: json.dumps({"kind": "demo", "summary": "x", "facts": [{"field": "timing", "value": "January", "quote": q}]})
        self.assertIn("cant", self.no("note", i, "-", stdin=n("promise January")))
        self.assertIn("not", self.no("note", i, "-", stdin=n("We are ... ready to sign")))
        self.ok("note", i, "-", stdin=n("I can't promise January"))
        self.ok("note", i, "-", stdin=n("we can meet on the sixth"))

    def test_one_bad_file_hides_nothing_else(self):
        self.start()
        a = self.one()
        b = self.one("Second", talk=TALK[:3] + [("Sam Ortiz", 23, "I'll send the contract on Thursday")], facts=[])
        for text in ("", "{", "[]", '{"id": "x"}'):
            with open(os.path.join(self.d, "calls", b + ".json"), "w") as f:
                f.write(text)
            code, o, e = self.run_("deals")
            self.assertEqual(code, 0)
            self.assertIn("Hartley", o)
            self.assertIn("damaged", e)
        self.assertIn("problems", self.ok("check"))
        self.assertIn(a, self.ok("list"))

    def test_a_write_cut_short(self):
        self.start()
        self.one()
        self.ok("deal", "Hartley", "amount=100")
        p = os.path.join(self.d, "deals.jsonl")
        with open(p, "a") as f:
            f.write('{"at": "2026-12-22", "deal": "hartley-fl')
        self.ok("deal", "Hartley", "amount=200")
        self.assertIn("$200", self.ok("deals"))
        self.ok("forget", "Hartley", "--deal", "--yes")
        self.assertEqual(read(p), "")

    def test_notes_from_an_older_version(self):
        self.start()
        i = self.one()
        p = os.path.join(self.d, "notes", i + ".json")
        n = json.loads(read(p))
        del n["suggest"], n["moments"]
        C.save(p, n)
        for c in (["deals"], ["deal", "Hartley"], ["moments"], ["check"], ["view"], ["said"], ["coach"], ["export", "deals"]):
            self.ok(*c)

    def test_two_sessions_at_once(self):
        self.start()
        run = lambda *a: subprocess.Popen([sys.executable, os.path.join(ROOT, "scripts", "calls.py"), "--dir", self.d, *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        P = [run("deal", f"Deal {k}", f"amount={k + 1}") for k in range(8)] + [run("add", self.put(f"call {k} 2026-12-0{k + 1}.vtt", vtt(TALK[:2] + [("Sam Ortiz", 30, f"This is number {k} of them")]).encode())) for k in range(6)]
        for p in P:
            _, e = p.communicate()
            self.assertEqual(p.returncode, 0, e)
        self.assertIn("8 open deals, $36", self.ok("deals"))
        self.assertIn("6 calls", self.ok("list"))
        self.assertNotIn(".lock", os.listdir(self.d))

    def test_a_lock_left_behind(self):
        self.start()
        p = os.path.join(self.d, ".lock")
        open(p, "w").close()
        os.utime(p, (time.time() - 999,) * 2)
        self.ok("deal", "X", "amount=1")

    def test_amounts_that_read_two_ways(self):
        self.start()
        for v, n in (("41k", "$41,000"), ("$1,250.50", "$1,250.50"), ("1.2m", "$1,200,000"), ("12'500", "$12,500"), ("41000.00", "$41,000")):
            self.ok("deal", "X", "amount=" + v)
            self.assertIn(n, self.ok("deals"), v)
        for v in ("41.000", "1.234,50", "1,5", "-3", "lots", "4 or 5", "1e9"):
            self.assertIn("isn't an amount", self.no("deal", "X", "amount=" + v))

    def test_a_colleague_added_later(self):
        self.start()
        self.one(talk=TALK + [("Nina Walsh", 40, "We have approved the budget of forty-one thousand on your side I think.")], facts=[{"field": "money", "value": "41k", "quote": "approved the budget of forty-one thousand"}])
        self.assertNotIn("only we said this", self.ok("deal", "Hartley"))
        self.assertIn("1 call", self.ok("config", "team", "-", stdin='[{"name": "Sam Ortiz", "email": "sam@acme.example"}, {"name": "Nina Walsh"}]'))
        self.assertIn("only we said this", self.ok("deal", "Hartley"))

    def test_a_buyer_with_a_colleagues_first_name(self):
        self.start()
        o = self.ok("add", "-", "--at", "2026-12-21", stdin="Sam Ortiz: Hello Sam, good to meet you.\nSam: Likewise, thanks for the time.")
        self.assertIn("Sam (them, a guess)", o)
        self.assertIn("Sam (us, a guess)", self.ok("add", "-", "--at", "2026-12-20", stdin="Sam: Hello Lee, good to meet you.\nLee: Likewise, thanks for the time."))

    def test_the_same_call_from_two_recorders(self):
        self.start()
        self.one(note=None)
        o = self.ok("add", "-", "--title", "Zoom", "--at", "2026-12-21", stdin="\n".join(f"{w}: um {x}" for w, _, x in TALK))
        self.assertIn("LOOKS LIKE THE SAME CALL AS 2026-12-21-hartley", o)

    def test_files_that_fail_do_not_stop_the_rest(self):
        self.start()
        a, b, c = self.put("a 2026-12-01.vtt", vtt().encode()), self.put("b 2026-12-02.pdf", b"%PDF-1.4"), self.put("c 2026-12-03.docx", docx(shapes.SHAPES["teams docx new"]))
        code, o, e = self.run_("add", a, b, os.path.join(self.tmp, "none.txt"), c)
        self.assertEqual(code, 1)
        self.assertIn("2 to read", o)
        self.assertIn("PDF", e)
        self.assertIn("no such file", e)

    def test_evening_calls_stay_on_their_day(self):
        self.ok("init", "--team", "Sam Ortiz", "--timezone", "America/Los_Angeles")
        if not C.zone("America/Los_Angeles"):
            self.skipTest("no time zone data here")
        self.assertIn("2026-12-21-late", self.ok("add", "-", "--title", "Late", "--at", "2026-12-22T01:30:00Z", stdin=vtt()))
        C.zone(None)

    def test_erasing_leaves_no_words_behind(self):
        self.start()
        i = self.one()
        self.ok("view")
        self.ok("cloud", "out", "--slug", "s")
        self.ok("forget", i, "--yes")
        left = "".join(read(os.path.join(p, f)) for p, _, F in os.walk(self.d) for f in F if f != "calls.html")
        self.assertNotIn("four months", left)

    def test_deals_from_a_crm_and_back(self):
        self.start()
        self.one()
        p = self.put("hs.csv", 'Record ID,Deal Name,Deal Stage,Amount,Close Date,Deal owner,Forecast category\n11,Hartley Fleet,Proposal,"41,000",2026-12-30 10:00,Sam Ortiz,Commit\n12,Brava,Closed Won,9000,2026-11-02,Sam Ortiz,\n13,Bad date,Open,41.000,31/12/2026,Sam Ortiz,\n14,,Open,1,,,\n'.encode())
        code, o, e = self.run_("deals", "--load", p)
        self.assertIn("2 deals added, 1 changed, 0 as they were", o)
        self.assertIn("(Bad date), amount left as it was here", o)
        self.assertIn("it has no name", e)
        self.assertIn("nothing backs it, and it is due 2026-12-31", self.ok("deals"))
        self.assertIn("the rep calls it commit", self.ok("deal", "Hartley"))
        j = self.put("sf.json", json.dumps({"results": [{"id": "11", "properties": {"dealname": "Hartley, renamed", "amount": "42000", "closedate": "1798588800000"}}]}).encode())
        self.assertIn("0 deals added, 1 changed", self.ok("deals", "--load", j))
        self.assertIn("0 deals added, 0 changed, 1 as they were", self.ok("deals", "--load", j))
        R = list(csv.DictReader(io.StringIO(self.ok("export", "deals", "--csv"))))
        self.assertEqual([(r["link"], r["amount"], r["close"], r["status"]) for r in R], [("11", "42000", "2026-12-30", "open"), ("12", "9000", "2026-11-02", "won"), ("13", "", "2026-12-31", "open")])
        self.assertEqual(R[1]["warnings"], "")
        for a, b, want in (("03/04/2026", "03/28/2026", "2026-03-04"), ("03/04/2026", "28/03/2026", "2026-04-03"), ("03/04/2026", "05/04/2026", "")):
            self.ok("deals", "--load", self.put("d.csv", f"Name,Close Date\nOne,{a}\nTwo,{b}\n".encode()))
            got = next(r for r in json.loads(self.ok("export", "deals")) if r["name"] == "One")["close"] or ""
            self.assertEqual(got, want)
            self.ok("deal", "One", "close=")
        for w in ("calls", "facts", "topics", "steps", "scores"):
            self.assertTrue(json.loads(self.ok("export", w)))
        self.ok("deal", "Brava", "name==HYPERLINK(1)")
        self.assertIn("'=HYPERLINK(1)", self.ok("export", "deals", "--csv"))

    TWO = [("Sam Ortiz", 1, "Let's take the fleet rollout first, then the fuel cards."), ("Dana Reyes", 6, "On the rollout, Priya has signed it off. We'll sign on Monday."),
           ("Sam Ortiz", 14, "And the fuel cards?"), ("Dana Reyes", 18, "Those are too expensive. Send me a smaller quote by Wednesday."), ("Sam Ortiz", 25, "I'll send it on Wednesday.")]

    def two(self):
        """An old price worry on the rollout, then a call that settles it and raises one on the cards."""
        self.start()
        self.one(facts=[], topics=[{"type": "price", "about": "price too high", "quote": "last time this took us four months", "handled": False}])
        self.assertIn("Left unanswered: price too high", self.ok("deal", "Hartley fleet"))
        i = self.one("Two things", at="2026-12-22", talk=self.TWO, note=None)
        n = {"deal": ["Hartley fleet", "Hartley cards"], "account": "Hartley", "kind": "negotiation", "summary": "Rollout agreed. Cards too dear.",
             "facts": [{"field": "approver", "value": "Priya, signed off", "quote": "Priya has signed it off", "deal": "Hartley fleet"}],
             "topics": [{"type": "price", "about": "price too high", "quote": "Those are too expensive", "handled": False, "deal": ["Hartley cards"]}],
             "next_steps": [{"who": "them", "what": "Sign", "due": "2026-12-28", "quote": "We'll sign on Monday", "deal": "Hartley fleet"}, {"who": "us", "what": "Send a smaller quote", "due": "2026-12-23", "quote": "I'll send it on Wednesday", "deal": "Hartley cards"}],
             "suggest": [{"set": "stage", "to": "Signing", "quote": "We'll sign on Monday", "deal": "Hartley fleet"}]}
        return i, n

    def test_a_call_about_two_deals(self):
        i, n = self.two()
        o = self.ok("note", i, "-", stdin=json.dumps(n))
        self.assertIn("New deal: Hartley cards", o)
        a, b = self.ok("deal", "Hartley fleet"), self.ok("deal", "Hartley cards")
        self.assertIn("Left unanswered: price too high (since 2026-12-21)", a)  # signing isn't the same as saying the price is settled
        self.assertIn("STILL OPEN on Hartley fleet: price too high (2026-12-21)", o)
        self.assertNotIn("too expensive", a)
        self.assertIn("Priya, signed off", a)
        self.assertIn("them: Sign", a)
        self.assertNotIn("smaller quote", a)
        self.assertIn("Left unanswered: price too high", b)
        self.assertNotIn("Priya", b)
        self.assertIn("us: Send a smaller quote", b)
        self.assertNotIn("Sign,", b)
        self.assertIn("price: price too high. 2 calls, 2 deals", self.ok("said"))
        R = json.loads(self.ok("export", "steps"))
        self.assertEqual({(r["what"], r["deal"]) for r in R if r["call"] == i}, {("Sign", "Hartley fleet"), ("Send a smaller quote", "Hartley cards")})
        self.assertIn("Hartley fleet; Hartley cards", self.ok("export", "calls"))
        self.assertIn("Hartley fleet, Hartley cards", self.ok("list"))
        self.ok("done", "Hartley cards", "smaller", "--on", "2026-12-22")
        m = json.loads(read(os.path.join(self.d, "notes", i + ".json")))
        self.assertEqual((len(m["next_steps"]), len(m["facts"]), len(m["topics"])), (2, 1, 1))  # ticking one off loses nothing of the other deal's
        self.ok("note", i, "-", stdin=json.dumps(n))
        self.assertIn("(done)", self.ok("deal", "Hartley cards"))
        self.ok("view")
        d = json.loads(re.search(r"window\.CALLS=(.*)</script>", read(os.path.join(self.d, "calls.html")))[1])
        self.assertEqual(d["calls"][i]["deal"], "Hartley fleet, Hartley cards")
        self.assertIn("Every quote", self.ok("check"))

    def test_a_worry_stays_until_the_buyer_settles_it(self):
        self.start()
        w = {"type": "price", "about": "price too high", "quote": "last time this took us four months", "handled": False}
        self.one(facts=[], topics=[w])
        say = lambda day, *T: self.one("Call " + day, at=day, talk=[("Sam Ortiz", 1, f"Hello on the {day}. The price is settled then."), ("Dana Reyes", 9, "Yes, the price works for us now.")], facts=[], next_steps=[], scores=[], moments=[], suggest=[], topics=list(T))
        yes = {"type": "price", "about": "Price too high", "handled": True}
        left = lambda: "Left unanswered: price too high" in self.ok("deal", "Hartley")
        say("2026-12-22")
        self.assertTrue(left())  # silence settles nothing
        say("2026-12-23", dict(yes, quote="The price is settled then"))
        self.assertTrue(left())  # nor does our own word for it
        self.assertIn("left unanswered 1 time", self.ok("said"))
        last = say("2026-12-24", dict(yes, quote="the price works for us now"))
        self.assertFalse(left())
        self.assertNotIn("left unanswered", self.ok("said"))
        self.ok("forget", last, "--yes")
        self.assertTrue(left())
        self.assertIn("Settled on Hartley fleet, on your word", self.ok("done", "Hartley", "price too"))
        self.assertFalse(left())

    def test_a_promise_ticked_off_in_other_words(self):
        self.start()
        q = "I'll send the contract on Thursday"
        self.one(facts=[], topics=[], next_steps=[{"who": "us", "what": "Send the summary", "quote": q}, {"who": "us", "what": "Set up a live PeopleTree link", "quote": q}, {"who": "them", "what": "Show the summary to Paul", "quote": q}])
        e = self.no("done", "Hartley", "the brochure")
        for w in ("open, ours: Send the summary", "open, theirs: Show the summary to Paul"):
            self.assertIn(w, e)
        self.assertIn("Done: Send the summary", self.ok("done", "Hartley", "sent the summary"))
        for again in ("sent the summary", "summary"):  # said twice, it must not tick off what the buyer does with it
            self.assertIn("Show the summary to Paul", self.no("done", "Hartley", again))
        self.assertIn("Done: Set up a live PeopleTree link", self.ok("done", "Hartley", "live link"))
        self.assertIn("Done, by them: Show the summary to Paul", self.ok("done", "Hartley", "Show the summary to Paul"))

    def test_words_that_fit_a_promise_and_a_worry(self):
        self.start()
        i = self.one(facts=[], topics=[{"type": "price", "about": "price", "quote": "last time this took us four months", "handled": False}],
                     next_steps=[{"who": "us", "what": "Send a price for ten", "quote": "I'll send the contract on Thursday"}, {"who": "us", "what": "Send a price for twenty", "quote": "I'll send the contract on Thursday"}])
        f = os.path.join(self.d, "notes", i + ".json")
        was = read(f)
        e = self.no("done", "Hartley", "price")
        for w in ("fits 3 things", "nothing was changed", "step, ours: Send a price for ten (" + i, "worry: price (" + i):
            self.assertIn(w, e)
        self.assertIn("fits 2 things", self.no("done", "Hartley", "price", "--step"))
        self.assertEqual(read(f), was)
        self.assertIn("Done: Send a price for ten", self.ok("done", "Hartley", "price for ten"))
        self.assertIn("Left unanswered: price", self.ok("deal", "Hartley"))
        self.assertIn("Settled", self.ok("done", "Hartley", "price", "--worry"))
        self.assertNotIn("Left unanswered: price", self.ok("deal", "Hartley"))
        self.assertIn("no open", self.no("done", "Hartley", "price", "--worry"))
        n = json.loads(was)  # read again: two promises on one line, and only the kept one counts as kept
        again = {k: [{q: v for q, v in x.items() if q in ("field", "value", "quote", "type", "about", "handled", "who", "what", "key", "score", "why", "tag")} for x in n[k]] for k in C.PARTS}
        again["next_steps"][1]["done"] = "2026-01-01"  # nor does saying so in a note
        self.ok("note", i, "-", stdin=json.dumps(dict(again, deal="Hartley fleet", kind="demo", summary="x")))
        m = json.loads(read(f))
        self.assertEqual([bool(x.get("done")) for x in m["next_steps"]], [True, False])
        self.assertNotIn("Left unanswered: price", self.ok("deal", "Hartley"))

    def test_the_same_promise_on_two_calls(self):
        self.start()
        s = [{"who": "us", "what": "Send the contract", "quote": "I'll send the contract on Thursday"}]
        a = self.one(facts=[], topics=[], next_steps=s)
        b = self.one("Later", at="2026-12-22", talk=TALK + [("Sam Ortiz", 50, "Bye now.")], facts=[], topics=[], next_steps=s)
        self.assertIn("fits 2 things", self.no("done", "Hartley", "contract"))
        self.ok("done", "Hartley", "contract", "--call", a)
        got = [bool(json.loads(read(os.path.join(self.d, "notes", i + ".json")))["next_steps"][0].get("done")) for i in (a, b)]
        self.assertEqual(got, [True, False])

    def test_a_worry_settled_on_one_deal_stays_on_the_other(self):
        i, n = self.two()
        n["topics"][0].update(about="too dear", deal=["Hartley cards", "Hartley fleet"])
        self.ok("note", i, "-", stdin=json.dumps(n))
        left = lambda: ["Left unanswered: too dear" in self.ok("deal", d) for d in ("Hartley fleet", "Hartley cards")]
        self.assertEqual(left(), [True, True])
        home, other, db = self.d, os.path.join(self.tmp, "other"), FakeDb()
        self.up(db)
        self.down(db, other)
        self.ok("done", "Hartley fleet", "too dear")
        self.assertEqual(left(), [False, True])
        self.assertIn("too dear. 1 call, 2 deals, left unanswered 1 time", self.ok("said"))
        self.up(db)
        self.d = home  # the other session settles the other one meanwhile
        self.ok("done", "Hartley cards", "too dear")
        self.assertEqual(left(), [True, False])
        self.assertNotIn("changed in both", self.down(db))
        self.assertEqual(left(), [False, False])
        self.ok("note", i, "-", stdin=json.dumps(n))
        self.assertEqual(left(), [False, False])

    def test_no_is_an_answer(self):
        self.start()
        self.ok("deal", "Hartley cards", "account=Hartley")
        self.ok("deal", "Brava", "amount=1")
        n = {"deal": "Hartley fleet", "account": "Hartley", "kind": "demo", "summary": "x"}
        i, k = [self.one(t, at=day, talk=self.TWO + [("Dana Reyes", 30, f"Brava told us about you, {t}.")], note=None) for t, day in (("One", "2026-12-21"), ("Two", "2026-12-22"))]
        for x in (i, k):
            self.assertIn(f"If not: only {x}", self.ok("note", x, "-", stdin=json.dumps(n)))
        self.assertIn("only about Hartley fleet", self.ok("only", i))
        o = self.ok("check")
        self.assertNotIn(i, o)
        self.assertIn(k, o)
        self.assertNotIn("Was it about", self.ok("note", i, "-", stdin=json.dumps(n)))  # still no when it is read again
        home, db = self.d, FakeDb()
        self.up(db)
        self.down(db, os.path.join(self.tmp, "other"))
        self.assertNotIn(i, self.ok("check"))
        self.d = home
        self.ok("only", k)
        self.assertNotIn("hint", self.ok("check"))

    def test_a_promise_from_an_earlier_call(self):
        self.start()
        self.one(facts=[], topics=[], next_steps=[{"who": "us", "what": "Send the contract", "quote": "I'll send the contract on Thursday"}])
        i = self.one("Later", at="2026-12-22", talk=self.TWO, note=None)
        o = self.ok("note", i, "-", stdin=json.dumps({"deal": "Hartley fleet", "kind": "demo", "summary": "x"}))
        self.assertIn("WE SAID WE WOULD, on Hartley fleet: Send the contract", o)
        self.assertIn("never ticked off: Send the contract", self.ok("deal", "Hartley fleet"))
        self.ok("done", "Hartley fleet", "contract")
        self.assertNotIn("never ticked off", self.ok("deal", "Hartley fleet"))

    def test_two_deals_have_to_be_told_apart(self):
        i, n = self.two()
        bare = json.loads(json.dumps(n))
        for x in bare["topics"]:
            del x["deal"]
        self.assertIn("topics 1: which deal is it about?", self.no("note", i, "-", stdin=json.dumps(bare)))
        bare["topics"][0]["deal"] = "Brava"
        self.assertIn("topics 1: deal has to be one of", self.no("note", i, "-", stdin=json.dumps(bare)))
        self.assertNotIn("cards", self.ok("deals"))  # nothing was made on the way to a refusal
        for bad in (7, [""], [["a"]]):
            self.no("note", i, "-", stdin=json.dumps(dict(n, deal=bad)))
        self.assertIn("isn't the deal of this note", self.no("note", i, "-", stdin=json.dumps(dict(n, deal="Hartley fleet"))))

    def test_a_deal_it_may_have_missed(self):
        self.start()
        self.ok("deal", "Hartley cards", "account=Hartley")
        self.ok("deal", "Brava", "amount=1")
        i = self.one("Two things", talk=self.TWO + [("Dana Reyes", 30, "Brava told us about you.")], note=None)
        o = self.ok("note", i, "-", stdin=json.dumps({"deal": "Hartley fleet", "account": "Hartley", "kind": "demo", "summary": "x"}))
        self.assertIn("Was it about these too?", o)
        self.assertIn("Brava", o)
        self.assertIn("Hartley cards", o)
        o = self.ok("check")
        self.assertIn(f"hint: {i}", o)
        self.assertIn(f"Were these calls also about Hartley cards? {i}", o)

    def test_erasing_one_of_two_deals(self):
        i, n = self.two()
        self.ok("note", i, "-", stdin=json.dumps(n))
        self.assertIn("also about Hartley fleet, which would lose them", self.no("forget", "Hartley cards", "--deal"))
        o = self.ok("forget", i, "--yes")
        self.assertIn("The deal Hartley fleet is still here", o)
        self.assertIn("The deal Hartley cards is still here", o)

    def test_won_and_lost_on_one_call(self):
        i, n = self.two()
        self.ok("note", i, "-", stdin=json.dumps(n))
        self.ok("deal", "Hartley fleet", "status=won")
        self.ok("deal", "Hartley cards", "status=lost")
        o = self.ok("coach", "--result")
        self.assertIn("won: 2 calls on 1 deal; lost: 1 call on 1 deal", o)
        self.assertIn("won 1 of 1 deals, lost 0 of 1 deals", o)

    up, down = OnThePage.up, OnThePage.down

    def test_two_deals_on_the_live_page(self):
        i, n = self.two()
        home, other, db = self.d, os.path.join(self.tmp, "other"), FakeDb()
        self.ok("deal", "Hartley cards", "amount=9")
        self.up(db)
        self.down(db, other)
        self.ok("note", i, "-", stdin=json.dumps(n))
        want = self.ok("deal", "Hartley fleet") + self.ok("deal", "Hartley cards")
        self.up(db)
        self.d = home  # here one of the two is erased before the other session's note arrives
        self.ok("forget", "Hartley cards", "--deal", "--yes")
        third = os.path.join(self.tmp, "third")
        self.down(db, third)
        self.assertEqual(self.ok("deal", "Hartley fleet") + self.ok("deal", "Hartley cards"), want)
        self.down(db, home)
        m = read(os.path.join(home, "notes", i + ".json"))
        self.assertNotIn("too expensive", m)
        self.assertNotIn("also", json.loads(m))
        self.assertIn("Priya, signed off", self.ok("deal", "Hartley fleet"))
        self.assertIn("Every quote", self.ok("check"))

    def test_won_against_lost(self):
        self.start()
        self.one()
        self.assertIn("Nothing to compare", self.ok("coach", "--result"))
        self.one("B", talk=TALK[:3] + [("Sam Ortiz", 23, "I'll send the contract on Thursday, okay?")], deal="Brava", account="Brava", facts=[])
        self.ok("deal", "Hartley fleet", "status=won")
        self.ok("deal", "Brava", "status=lost")
        o = self.ok("coach", "--result")
        self.assertIn("A hunch", o)
        self.assertIn("Who signs, by name: won 1 of 1 deals, lost 0 of 1 deals", o.replace("who signs", "Who signs"))

    def test_the_page_stays_light(self):
        import page
        self.start()
        self.one()
        was, page.WORDS = page.WORDS, 10
        try:
            self.ok("view")
        finally:
            page.WORDS = was
        d = json.loads(re.search(r"window\.CALLS=(.*)</script>", read(os.path.join(self.d, "calls.html")))[1])
        c = next(iter(d["calls"].values()))
        self.assertEqual(c["cut"], 3)
        self.assertTrue({1, 2, 3} >= {t[4] for t in c["turns"]} and c["turns"])


class RealShapes(Base):
    """Layouts met in real exports, with made-up words."""
    def warehouse(self, rows):
        import csv
        p = os.path.join(self.tmp, "WAREHOUSE.csv")
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["CONVERSATION_KEY", "DEAL_ID", "DEAL_NAME", "CALL_DATETIME", "TRANSCRIPT", "PARTICIPANTS"])
            w.writerows(rows)
        return p

    def test_a_spreadsheet_with_a_call_to_a_row(self):
        said = lambda a, b: json.dumps([{"speakerId": "1", "topic": "x", "sentences": [{"start": 1000, "end": 4000, "text": a}]}, {"speakerId": "2", "topic": "x", "sentences": [{"start": 5000, "end": 9000, "text": b}]}], indent=1)
        who = json.dumps([{"name": "Sam Ortiz", "speaker_id": "1", "affiliation": "company", "email_address": "sam@acme.com"}, {"name": "Dana Reyes", "speaker_id": "2", "affiliation": "non_company", "email_address": "dana@hartley.com"}])
        one = said("How did the pilot go, Dana?", "It went well for us, thanks.")
        p = self.warehouse([["k1", "d1", "Hartley fleet", "2026-01-12 10:20:30.456 Z", one, who], ["k1", "d2", "Hartley vans", "2026-01-12 10:20:30.456 Z", one, who],
                            ["k2", "d3", "Orchard", "2026-01-13 10:20:30 Z", said("What would you like to see?", "The price for ten sites, please."), who]])
        self.run_("init", "--team", "Sam Ortiz <sam@acme.com>")
        self.run_("add", p)
        b = C.Book(self.d)
        self.assertEqual(sorted(b.calls), ["2026-01-12-hartley-fleet", "2026-01-13-orchard"])
        c = b.calls["2026-01-12-hartley-fleet"]
        self.assertEqual([(q["name"], q["side"], q.get("guessed")) for q in c["people"]], [("Sam Ortiz", "us", None), ("Dana Reyes", "them", None)])
        self.assertEqual([(x["who"], x["t"]) for x in c["turns"]], [("Sam Ortiz", 1.0), ("Dana Reyes", 5.0)])

    def test_a_call_the_spreadsheet_has_under_several_deals(self):
        talk = json.dumps([{"speaker": "Sam Ortiz", "text": "How did the pilot go, Dana?", "start": 1}, {"speaker": "Dana Reyes", "text": "Well. We will sign for the fleet, and the vans can wait.", "start": 5}])
        who = json.dumps([{"name": "Sam Ortiz", "affiliation": "company"}, {"name": "Dana Reyes", "affiliation": "non_company"}])
        day = "2026-01-12 10:20:30 Z"
        self.start()
        self.ok("deal", "Renamed since", "link=d2")
        self.ok("add", self.warehouse([["k1", "d1", "Hartley fleet", day, talk, who]]))
        i = "2026-01-12-hartley-fleet"
        fact = {"field": "timing", "value": "Will sign", "quote": "We will sign for the fleet"}
        self.assertNotIn("also has this call", self.ok("note", i, "-", stdin=json.dumps({"deal": "Hartley fleet", "kind": "demo", "summary": "x", "facts": [fact]})))
        both = self.warehouse([["k1", "d1", "Hartley fleet", day, talk, who], ["k1", "d2", "Hartley vans", day, talk, who], ["k3", "d3", "Orchard", day, "", who]])
        code, o, e = self.run_("add", both)
        self.assertIn(f"already have it: {i}. The export also has it under Hartley vans", o)
        self.assertIn('call 2 of 2: "Orchard" has no transcript', e)
        self.assertIn("the CRM also has", self.ok("check"))
        self.assertIn("under: Hartley fleet; Hartley vans", self.ok("read", i))
        o = self.ok("note", i, "-", stdin=json.dumps({"deal": ["Hartley fleet", "Hartley vans"], "kind": "demo", "summary": "x", "facts": [dict(fact, deal="Hartley fleet")]}))
        self.assertNotIn("CRM also", o)
        D = {d["link"]: d["name"] for d in json.loads(self.ok("export", "deals"))}
        self.assertEqual(D, {"d1": "Hartley fleet", "d2": "Renamed since"})  # the CRM's id decides, not the name
        self.assertNotIn("the CRM also has", self.ok("check"))

    def test_the_crm_has_already_said_which_deals(self):
        talk = "Sam Ortiz: How did the pilot go?\nDana Reyes: Well, and the vans can wait."
        self.start()
        self.ok("deal", "Third one", "account=Hartley")
        rows = [["k1", "d1", "Hartley fleet", "2026-01-12", talk, ""], ["k1", "d2", "Hartley vans", "2026-01-12", talk, ""]]
        self.ok("add", self.warehouse(rows))
        i = "2026-01-12-hartley-fleet"
        n = {"deal": ["Hartley fleet", "Hartley vans"], "account": "Hartley", "kind": "demo", "summary": "x"}
        self.assertNotIn("Was it about", self.ok("note", i, "-", stdin=json.dumps(n)))
        self.assertNotIn("hint", self.ok("check"))
        self.ok("note", i, "-", stdin=json.dumps(dict(n, deal="Hartley fleet")))
        self.assertIn("under Hartley vans", self.ok("check"))
        self.ok("only", i)
        self.assertNotIn("hint", self.ok("check"))
        self.assertNotIn("vans", read(os.path.join(self.d, "notes", i + ".json")))
        self.ok("add", self.warehouse(rows + [["k1", "d9", "Hartley boats", "2026-01-12", talk, ""]]))
        o = self.ok("check")  # a deal nobody has asked about yet
        self.assertIn("under Hartley boats", o)
        self.assertNotIn("Hartley vans", o)

    def test_an_erased_deal_leaves_the_calls_that_stay(self):
        talk = "Sam Ortiz: How did the pilot go?\nDana Reyes: Well, thank you."
        self.start()
        p = self.warehouse([["k1", "d1", "Hartley fleet", "2026-01-12", talk, ""], ["k1", "d2", "Quill secret", "2026-01-12", talk, ""]])
        self.ok("add", p)
        self.ok("deal", "Quill secret", "link=d2")
        self.ok("forget", "Quill secret", "--deal", "--yes")
        self.ok("add", p)
        self.assertNotIn("Quill", read(os.path.join(self.d, "calls", "2026-01-12-hartley-fleet.json")))

    def test_prose_about_a_transcript_is_not_a_spreadsheet(self):
        s = "Transcript, date 2026-01-02, title\nSam Ortiz: Hello there, Dana.\nDana Reyes: Hello, Sam.\nSam Ortiz: Shall we start?"
        self.assertEqual(transcripts.several(s), [s])

    def test_fathom_notes_in_between_were_not_said(self):
        s = """Pilot review - January 12
VIEW RECORDING - 12 mins (No highlights): https://fathom.video/share/x

---

0:01 - Sam Ortiz (Acme)
  Hello both.
  ACTION ITEM: Send the contract to Dana - WATCH: https://fathom.video/share/x?timestamp=4.9  I will send it over.

0:16 - dana
  We are happy with that.

0:20 - Sam Ortiz (Acme)
  Good.

0:25 - dana
  Thank you.
"""
        c = transcripts.parse(s)
        self.assertEqual([(x["who"], x["text"]) for x in c["turns"]], [("Sam Ortiz", "Hello both. I will send it over."), ("dana", "We are happy with that."), ("Sam Ortiz", "Good."), ("dana", "Thank you.")])

    def test_fathom_as_markdown(self):
        s = """# **Pilot \\- January 13**

[**VIEW RECORDING \\- 11 mins (No highlights)**](https://fathom.video/share/x)

[@0:00](https://fathom.video/share/x?timestamp=0.6) \\- **Sam Ortiz (acme.com)**

Hello Dana.

**SCREEN SHARING: Sam started sharing \\- [WATCH](https://fathom.video/share/x?timestamp=7)**

[@0:15](https://fathom.video/share/x?timestamp=15) \\- **Dana Reyes (Hartley)**

I can see it.
"""
        c = transcripts.parse(s)
        self.assertEqual([(x["who"], x["t"], x["text"]) for x in c["turns"]], [("Sam Ortiz", 0.0, "Hello Dana."), ("Dana Reyes", 15.0, "I can see it.")])


if __name__ == "__main__":
    unittest.main()
