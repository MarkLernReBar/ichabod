"""Everything on one page: deals, the quarter, coaching, what buyers say, and the calls themselves. No outside requests.
The page itself is in app/. The live page uses the same files and gets the same data from its database."""
import json, os
from datetime import timedelta

WORDS = 6 * 1024 * 1024  # of transcript in the one-file page. Past that, older calls keep only the lines that are quoted
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")


def part(n):
    with open(os.path.join(APP, n), encoding="utf-8") as f:
        return f.read()


def gather(C, b, days, words=True):
    """What the page shows. Without words, the transcripts stay out: the live page fetches each one when it is opened."""
    lo, hi, G, undated, won = C.forecast(b, type("a", (), {"by": None}))
    since = str(C.today() - timedelta(days))
    of = {}
    for d in b.deals.values():
        if C.OPEN(d):
            s = C.state(b, d)
            of[d["id"]] = dict(s, bucket=C.bucket(b, s))
            L = C.deal_calls(b, d["id"])
            for k, (c, _) in enumerate(L[:-1]):  # what we promised on earlier calls and nobody ticked off, as in calls.py. The late ones say so themselves
                for x in s["steps"]:
                    if x["call"] == c["id"] and x["who"] == "us" and not (x["late"] or x.get("done") or C.kept(L, k, x)):
                        x["open"] = True
    used = {x["call"] for s in of.values() for x in s["facts"].values()} | {c for s in of.values() for c in s["calls"]}
    cited = {}
    for n in b.notes.values():
        cited.setdefault(n["call"], set()).update(x["line"] for k in C.PARTS for x in n[k] if x.get("line"))
    calls, left = {}, WORDS
    for i, c in sorted(b.calls.items(), key=lambda x: x[1]["start"], reverse=True):
        if C.ids_day(c) >= since or i in used:
            n = b.notes.get(i) or {}
            S = C.sides(c)
            calls[i] = {"title": c["title"], "on": C.ids_day(c), "m": C.measure(c), "people": c["people"], "note": n, "deal": ", ".join(b.deals[d]["name"] for d in C.deals_of(n) if d in b.deals) or None}
            if words:
                T = [[C.clock(x["t"]), x["who"], S.get(x["who"]), x["text"], k] for k, x in enumerate(c["turns"], 1)]
                size = sum(len(x[3]) + 40 for x in T)
                if size > left:
                    near = {k + j for k in cited.get(i, ()) for j in range(-2, 3)}
                    T, calls[i]["cut"] = [x for x in T if x[4] in near], len(T)
                else:
                    left -= size
                calls[i]["turns"] = T
            else:
                calls[i]["rev"] = c["mark"] + str([S.get(p) for p in sorted(S)])
    now = C.coach(b, C.today() - timedelta(30), None)
    team = [{"name": w, "calls": len(r["calls"]), "talk": C.mean(r["talk"]), "mono": C.mean(r["monologue"]), "asked": C.mean(r["per_hour"]), "next": [sum(r["next"]), len(r["next"])], "scores": {k: [C.mean([x[0] for x in v]) / 2, len(v), min(v, key=lambda x: x[0])[1]] for k, v in r["scores"].items()}} for w, r in now.items()]
    topics, U = {}, C.unsettled(b)
    for i, n in b.notes.items():
        if i in calls:
            for x in n["topics"]:
                if x["side"] == "them":
                    t = topics.setdefault(("" if x["type"] in C.WORRY else x["type"]) + "/" + C.norm(x["about"]), {"type": x["type"], "about": x["about"], "said": []})
                    t["said"].append({"call": i, "line": x["line"], "quote": x["quote"], "who": x["who_said"], "handled": x.get("handled") if x.get("handled") is not False and not C.fear(x) else (i, x["line"], C.norm(x["about"])) not in U})
    return {"name": b.cfg["name"], "cur": b.cur, "today": str(C.today()), "lo": str(lo), "hi": str(hi), "deals": list(of.values()), "calls": calls, "team": team, "card": b.card, "fields": b.fields, "topics": sorted(topics.values(), key=lambda t: -len({x["call"] for x in t["said"]})),
            "won": [len(won), C.sums(b, won)[b.cur], C.sums(b, won), sum(d.get("amount") is None for d in won)], "targets": C.against(b, lo, hi, G, won), "undated": [s["deal"]["id"] for s in undated], "buckets": {k: [s["deal"]["id"] for s in v] for k, v in G.items()}, "names": C.BUCKETS, **({} if words else {"ours": [m["name"] for m in b.cfg["team"]]})}  # who is ours: only the live page asks


def write(C, b, out, days):
    """The page as one file, with its data inside."""
    j = json.dumps(gather(C, b, days), ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    esc = str(b.cfg["name"]).replace("&", "&amp;").replace("<", "&lt;")
    h = part("index.html")
    for old, new in (("<title>Ichabod</title>", f"<title>{esc}</title>"),
                     ('<link rel="stylesheet" href="look.css">\n<link rel="stylesheet" href="page.css">', "<style>" + part("look.css") + part("page.css") + "</style>"),
                     ('<script src="page.js"></script>', "<script>window.CALLS=" + j + "</script>\n<script>" + part("page.js") + "</script>")):
        if old not in h:
            raise C.Oops("app/index.html has changed shape: " + old)
        h = h.replace(old, new)
    with open(out + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(h)
    C.swap(out)
    return len(h.encode())
