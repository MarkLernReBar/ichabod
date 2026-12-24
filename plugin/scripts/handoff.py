"""What the calls said, for a CRM: the "handoff/1" file that Horseman and Tarry read, and the changes a person has to agree to.

Nothing here remembers what was sent. Every call and step has an id that never changes, so the reader can tell what it already has.
The CRM owns amounts, stages and dates, so for a deal it knows only what a buyer said differently goes in."""
import hashlib, re, textwrap
from datetime import date, datetime, timedelta, timezone


def ref(c):
    """The recorder's own id if there is one, so that a CRM that logs calls itself sees it is the same one."""
    s = str(c.get("source") or "")
    return s if re.match(r"(?!page:|import:|rule:|ichabod:)[a-z][a-z0-9_-]*:[^\s#]+\Z", s) else "ichabod:" + c["id"]


def step_id(C, x):
    """Kept in the note when a promise is put in other words later."""
    return x.get("id") or hashlib.sha256(f"{x['who']} {C.norm(x['what'])}".encode()).hexdigest()[:8]


def talks(C, b, i, since=""):
    """The calls with the customer on a deal, oldest first. What we say among ourselves never leaves."""
    return [(c, n) for c, n in C.deal_calls(b, i) if n["kind"] != "internal" and any(p.get("side") == "them" for p in c["people"]) and C.ids_day(c) >= since]


def same(C, k, old, to):
    if old is None or k != "close":
        return old is not None and C.norm(old) == C.norm(to)
    last = (date.fromisoformat(to) + timedelta(1)).day == 1  # "January" is any day in January
    return old == to or last and old[:7] == to[:7]


def figure(C, v, cur):
    """An amount in the deal's own currency, or None: "41,000 a month" and euros on a dollar deal are for a person to read."""
    rest = re.sub(r"[\d\s.,']", "", str(v)).upper()
    own = ("", cur, {"EUR": "€", "GBP": "£"}.get(cur, "$" if cur.endswith("D") else cur))
    try:
        return C.deal_value("amount", v) if rest in own or re.sub("[KM]$", "", rest) in own else None
    except C.Oops:
        return None


def changes(C, b, d, since=""):
    """What the calls say an open deal should be, where it isn't. `ask` says why a person has to look first."""
    last, R = {}, []
    for c, n in talks(C, b, d["id"], since) if C.OPEN(d) else ():
        for x in n["suggest"]:
            if x["set"] not in last or x["side"] == "them" or last[x["set"]][1]["side"] != "them":  # the buyer's word is never replaced by ours
                last[x["set"]] = c, x
    for k, (c, x) in last.items():
        cur = d.get("currency") or b.cur
        to = figure(C, x["to"], cur) if k == "amount" else x["to"]
        if d["id"] in (x.get("settled") or {}) or to is not None and same(C, k, d.get(k), to):
            continue
        on = C.ids_day(c)
        moved = max((at[:10] for at, f, old, _ in b.past[d["id"]] if f == k and old is not None and at[:10] > on), default=None)
        ask = [f"not a plain amount in {cur}"] * (to is None) + ["only we said this"] * (x["side"] != "them") + [f"it hangs on something: {C.condition(x)}"] * bool(C.condition(x)) + [f"changed on the deal after this call, {moved}"] * bool(moved) + ["a person, not a field"] * (k == "contact")
        R.append({"deal": d["name"], "link": d.get("link"), "set": k, "was": d.get(k), "now": x["to"] if to is None else to, "currency": cur if k == "amount" else None, "because": x["quote"], "who": x["who_said"], "date": on, "source": ref(c), "ask": "; ".join(ask) or None})
    return R


def when(C, c):
    """Noon where the team is, when only the day is known: a CRM keeps days."""
    s = c["start"]
    if len(s) < 19 or "T00:00:00" in s:
        t = datetime.fromisoformat(s[:10] + "T12:00:00")
        return (t.replace(tzinfo=C.ZONE) if C.ZONE else t.astimezone()).isoformat()
    return s if re.search(r"(Z|[+-]\d\d:\d\d)$", s) else s + "Z"


def deal(C, b, d, since=""):
    """One deal of the file, and how many of its changes need a person first."""
    T, P, F, S = talks(C, b, d["id"]), {}, {}, {}
    off = {C.norm(n) for n in quiet(b, d)}
    L = [(c, n) for c, n in T if C.ids_day(c) >= since]
    if not L and (d.get("status") != "won" or (d.get("close") or "") < since):
        return None, 0
    own = ("status", "stage", "amount", "close", "owner") if not d.get("link") else () if C.OPEN(d) else ("status", "close", "owner")
    r = {"id": d["id"], "link": d.get("link"), "name": d["name"], "account": d.get("account") if C.norm(d.get("account")) != C.norm(d["name"]) else None, **{k: d.get(k) for k in own}}
    if r.get("amount") is not None:
        r["currency"] = d.get("currency") or b.cur
    if r.get("owner"):
        r["owner_email"] = next((m.get("email") for m in b.cfg["team"] if C.norm(m["name"]) == C.norm(r["owner"])), None)
    for c, n in T:
        if len({C.norm(b.deals[i].get("account") or i) for i in C.deals_of(n) if i in b.deals}) < 2:  # with two customers on a call, nobody has said who is whose
            for p in c["people"]:
                if p.get("side") == "them":
                    q = P.setdefault(C.norm(p["name"]), {"name": p["name"]})
                    q.update({"do_not_contact": True} if C.norm(p["name"]) in off else {"email": p["email"]} if p.get("email") else {})
        F.update({"problem" if x["field"] == "pain" and "problem" not in b.fields else x["field"]: (c, x) for x in n["facts"] if x["side"] == "them"})  # the format's own word for it
    why = lambda text, who, source: {"text": text, "who": who, "source": source}
    because = {"facts." + k: why(x["quote"], x["who_said"], ref(c)) for k, (c, x) in F.items()}
    M = changes(C, b, d, since)
    for m in M:
        if not m["ask"]:
            r[m["set"]] = m["now"]
            because[m["set"]] = why(m["because"], m["who"], m["source"])
            if m["set"] == "amount":
                r["currency"] = m["currency"]
    for c, n in L:
        for x in n["next_steps"]:
            theirs = f"Check with {x['who_said'] if x['side'] == 'them' else 'them'}: "
            t = {"id": f"{ref(c)}/{step_id(C, x)}", "title": (theirs if x["who"] == "them" else "") + x["what"], "due": x.get("due"), "owner": x["who_said"] if x["who"] == x["side"] == "us" else None, "done": x.get("done")}
            S.setdefault(t["id"], {k: v for k, v in t.items() if v})
    r.update(people=list(P.values()), facts={k: textwrap.shorten(str(x["value"]), 200, placeholder="...") for k, (_, x) in F.items()}, because=because,
             log=[{"id": ref(c), "kind": "call", "at": when(C, c), "text": n["summary"]} for c, n in L], tasks=list(S.values()))
    return {k: v for k, v in r.items() if v not in (None, "", [], {})}, sum(bool(m["ask"]) for m in M)


def write(C, b, since=""):
    """The whole file, and what the user should hear about it."""
    got = [x for x in (deal(C, b, d, since) for d in b.deals.values()) if x[0]]
    asks = sum(n for _, n in got)
    alone = [i for i, n in b.notes.items() if i in b.calls and C.deals_of(n) and n["kind"] != "internal" and not any(p.get("side") == "them" for p in b.calls[i]["people"])]
    say = [f"{C.many(asks, 'change')} left out until a person has looked: export changes"] * bool(asks) + ["Left out, nobody from the customer is on it: " + ", ".join(alone)] * bool(alone)
    return {"format": "handoff/1", "from": "ichabod", "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "deals": [x for x, _ in got]}, say


def whose(C, b, x, r):
    """(the deal here that a row of the file means, the link to keep). By its link or the sender's own id, one of which may be ours."""
    sender, link, own = str(x.get("from") or ""), str(r.get("link") or ""), str(r.get("id") or "")
    own = f"{sender}:{own}" if sender and own else ""
    for s in filter(None, (link, "" if sender == "ichabod" else own)):
        hit = b.deals.get(s[8:]) if s.startswith("ichabod:") else next((d for d in b.deals.values() if C.same_link(d.get("link"), s)), None)
        if hit:
            break
    else:
        hit = None
    return hit, next((s for s in (link, own) if s and not s.startswith("ichabod:")), None)


def read(C, b, x):
    """The deals in somebody's file, as rows for `deals --load`: only what a CRM decides."""
    v = re.match(r"handoff/(\d+)\Z", str(x["format"]))
    if v and v[1] == "1" and not isinstance(x.get("deals"), list):
        raise C.Oops("there is no list of deals in this file")
    if not v or v[1] != "1":
        raise C.Oops(f"this file is '{x['format']}', and this Ichabod reads handoff/1. Update Ichabod, or ask for that one")
    mine, R = {ref(c) for c in b.calls.values()} if x.get("from") == "ichabod" else set(), []
    for r in x["deals"]:
        if isinstance(r, dict):
            why = r.get("because") if isinstance(r.get("because"), dict) else {}
            asked = {k for k, w in why.items() if isinstance(w, dict) and w.get("source") in mine}  # our own question, not the CRM's answer
            hit, link = whose(C, b, x, r)
            r = {**{k: r.get(k) for k in ("name", "account", "status", "stage", "amount", "currency", "close", "owner") if k not in asked}, "link": link, "given": bool(r.get("link")), "here": hit and hit["id"], "because": why}
        R.append(r)
    return R


def quiet(b, d):
    """The people on this deal who asked not to be written to, as the CRM last said."""
    L = b.cfg.get("do_not_contact")
    return [n for n in (L.get(b.key(d)) or [] if isinstance(L, dict) else []) if isinstance(n, str)]


def asked_off(C, b, x):
    """Keeps who asked not to be contacted, by customer, and forgets it only when the CRM names them without it. True if that changed."""
    L, K = {k: list(v) for k, v in (b.cfg.get("do_not_contact") or {}).items()}, {b.key(d) for d in b.deals.values()}
    for r in x["deals"]:
        for p in r["people"] if isinstance(r, dict) and isinstance(r.get("people"), list) else []:
            if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"].strip() and r.get("name") and b.key(r) in K:
                k, n = b.key(r), " ".join(p["name"].split())[:80]
                have = [q for q in L.get(k, []) if C.norm(q) != C.norm(n)]
                L[k] = have + [n] * (p.get("do_not_contact") is True)
    L = {k: v for k, v in L.items() if v}
    new = L != (b.cfg.get("do_not_contact") or {})
    if new:
        b.cfg["do_not_contact"] = L
    return new


def ticked(C, b, x):
    """What was ticked off there is ticked off here."""
    S, k = {}, 0
    for i, n in b.notes.items():
        for s in n["next_steps"] if i in b.calls else []:  # the same words can be promised on two deals, as two steps
            S.setdefault(f"{ref(b.calls[i])}/{step_id(C, s)}", []).append((n, s))
    for r, t in ((r, t) for r in x["deals"] if isinstance(r, dict) for t in (r["tasks"] if isinstance(r.get("tasks"), list) else []) if isinstance(t, dict) and t.get("done")):
        L = S.get(str(t.get("id")), [])
        for n, s in L:
            d = (whose(C, b, x, r)[0] or C.in_crm(b, {"link": None, "name": r.get("name") or ""})) if len(L) > 1 else None
            try:
                if not s.get("done") and (len(L) == 1 or d and d["id"] in C.on_deals(n, s)):
                    C.finish_step(b, n, s, min(str(C.day(t["done"])), str(C.today())))
                    k += 1
            except C.Oops:
                pass
    if k:
        print(f"{C.many(k, 'step')} ticked off there, so here too")
