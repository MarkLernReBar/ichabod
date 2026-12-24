"""Keeps a calls folder and its live page in step. No network here: Claude carries the files.

The page's database holds everything the folder does, so either can be rebuilt from the other:
    book/settings, book/deals, book/forgotten
    calls/<id>    one transcript
    notes/<id>    what was made of it
    view/main     what the page shows, worked out here
    inbox/<id>    what somebody did on the page, waiting to be filed here
A long text is kept in parts (calls/x, calls/x--2, ...), each saying how many there are and which writing it belongs to."""
import hashlib, json, os, re, shutil
from datetime import datetime, timedelta, timezone

PART = 200000  # bytes of one document, of the 256 KiB the database allows
FULL = 80 * 1024 * 1024  # of the 100 MB it holds
STEPS = ("facts", "topics", "next_steps", "scores", "moments", "suggest")
ID = re.compile(r"[a-z0-9][a-z0-9-]*\Z")

dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # the order of fields is the order people see, so it is kept
digest = lambda s: hashlib.sha1(s.encode()).hexdigest()[:16]
size = lambda s: len(json.dumps(s, ensure_ascii=False).encode())


def state(root):
    try:
        with open(os.path.join(root, ".cloud.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"slug": None, "docs": {}, "inbox": {}, "filed": []}


def split(s):
    """Pieces that each fit in a document, however much escaping they need."""
    out = []
    while s:
        n = min(len(s), PART)
        while size(s[:n]) > PART:
            n = max(1, int(n * PART / size(s[:n]) * .98))
        out.append(s[:n])
        s = s[n:]
    return out or [""]


def documents(C, paths):
    """(id, data, version) from whatever the database tools saved: one JSON value, or one object to a line."""
    for p in paths:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        try:
            found = [json.loads(text)]
        except ValueError:
            found = []
            for l in text.split("\n"):
                l = l.strip().rstrip(",")
                if l.startswith("{"):
                    try:
                        found.append(json.loads(l))
                    except ValueError:
                        print(f"note: a damaged line in {os.path.basename(p)} was skipped. Read that collection again if something is missing")
        while found:
            x = found.pop(0)
            if isinstance(x, list):
                found = x + found
            elif isinstance(x, dict) and isinstance(x.get("data"), dict) and (x.get("id") or x.get("path")):
                yield str(x.get("path") or x["id"]).split("/")[-1], x["data"], x.get("version")
            elif isinstance(x, dict):
                found = [v for v in x.values() if isinstance(v, (list, dict))] + found


def written(C, v):
    """A currency as this version writes it, or in plain letters, as 0.5.3 let people write it ("Euro"): refusing those would lock them out of their own calls. Book then asks for the code."""
    if not C.currency(v) and not (isinstance(v, str) and re.fullmatch(r"[^\W\d_]([^\W\d_]| ){0,30}", v)):
        raise C.Oops("not a currency")
    return True


def sound(C, kind, i, s):
    """The text of a document as the folder keeps it, or None if it isn't what it should be."""
    try:
        if kind == "book" and i == "deals":
            for l in filter(None, s.split("\n")):
                e = json.loads(l)
                if not (isinstance(e["deal"], str) and isinstance(e["at"], str) and isinstance(e["set"], dict)):
                    return None
                for k, v in e["set"].items():
                    if k == "currency" and v:
                        written(C, v)
                    else:
                        C.deal_value(k, v)
            return s
        x = json.loads(s)
        if kind == "book":
            ok = isinstance(x, list) and all(isinstance(v, str) for v in x) if i == "forgotten" else i == "settings" and isinstance(x.get("name"), str) and written(C, x.get("currency", "USD")) and x["team"] and all(isinstance(t["name"], str) for t in x["team"])
        elif kind == "calls":
            ok = x["id"] == i and isinstance(x["mark"], str) and re.match(r"\d{4}-\d\d-\d\d", x["start"]) and x["turns"] and isinstance(x["timed"], bool) and all(isinstance(p["name"], str) for p in x["people"]) and all(isinstance(t["who"], str) and isinstance(t["text"], str) and isinstance(t["d"], (int, float)) and (isinstance(t["t"], (int, float)) or not x["timed"]) for t in x["turns"])
        else:
            ok = x["call"] == i and all(isinstance(v, dict) for k in STEPS for v in x[k])
        return s if ok else None
    except (ValueError, KeyError, TypeError, AttributeError, C.Oops):
        return None


def place(root, kind, i):
    if kind == "book":
        return os.path.join(root, {"settings": "calls.json", "deals": "deals.jsonl", "forgotten": "forgotten.json"}[i])
    return os.path.join(root, kind, i + ".json")


def current(C, root, kind, i):
    p = place(root, kind, i)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        return "".join(l + "\n" for l, _ in C.deal_lines(f.read(), warn=False)) if i == "deals" and kind == "book" else dump(json.load(f))


def put(C, root, kind, i, s):
    p = place(root, kind, i)
    if kind == "book" and i == "deals":
        os.makedirs(root, exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
        C.swap(p)
    else:
        C.save(p, json.loads(s))


def bare(s):
    """Settings without the targets, to see whether anything else in them changed."""
    return digest(dump({k: v for k, v in json.loads(s).items() if k != "targets"}))


def reading(s):
    """What a note says, without what is added up from both sides or follows from the transcript."""
    n = json.loads(s)
    drop = ("done", "settled", "line", "who_said", "side", "t")
    return digest(dump({**{k: v for k, v in n.items() if k not in ("only", "sent", "mark")}, **{p: [{k: v for k, v in x.items() if k not in drop} for x in n.get(p) or []] for p in STEPS}}))


def known(k, i, s):
    """What to remember of a document both sides have, to see later which side changed it."""
    return {"whole": digest(s), **({"rest": reading(s)} if k == "notes" else {"rest": bare(s)} if k == "book" and i == "settings" else {})}


def merge(C, kind, i, mine, theirs, base=None):
    """Both sides changed. What can be added up is; otherwise the folder's stays. Returns (text, was anything of theirs dropped?)."""
    if kind == "book" and i == "deals":
        L, seen = [], set()
        for l in theirs.split("\n") + mine.split("\n"):
            if l.strip() and dump(json.loads(l)) not in seen:
                seen.add(dump(json.loads(l)))
                L.append(l)
        L.sort(key=lambda l: json.loads(l)["at"])
        return "".join(l + "\n" for l in L), False
    if kind == "book" and i == "forgotten":
        return dump(sorted(set(json.loads(mine)) | set(json.loads(theirs)))), False
    if kind == "book" and i == "settings":  # targets add up; of the rest, whichever side changed it
        a, b = json.loads(mine), json.loads(theirs)
        A, B = C.target_lines(a), C.target_lines(b)
        T = sorted(B + [t for t in A if t not in B], key=lambda t: t["at"])
        now, x, y = C.latest(T), C.latest(A), C.latest(B)
        for k in now:
            if k in x and k in y and x[k] not in B and y[k] not in A and (x[k]["amount"], x[k]["currency"]) != (y[k]["amount"], y[k]["currency"]):
                say = lambda t: C.money(t["amount"], t["currency"]) if t["amount"] else "none"
                print(f"note: the target for {now[k].get('who') or 'the team'}, {k[0]} to {k[1]}, was set in both places: {say(x[k])} in this folder, {say(y[k])} on the page. Kept the one set last, {say(now[k])}. Ask the user if that is right")
        out = b if bare(mine) == base else a
        return dump(dict(out, targets=T) if T else out), out is a and bare(mine) != bare(theirs)
    if kind == "notes":  # promises kept on either side stay kept
        if reading(mine) == base != reading(theirs):  # it was read again there, and only ticked here
            mine, theirs = theirs, mine
        lost = reading(theirs) not in (reading(mine), base)
        a, b = json.loads(mine), json.loads(theirs)
        C.differs([], [], C.carry_over(a, b), where=f"note: in {i}, no longer in its note")
        if b.get("only") and C.deals_of(a) == C.deals_of(b):
            a["only"] = sorted(set(a.get("only") or []) | set(b["only"]))
        return dump(a), lost
    return mine, True


def same_call(C, a, b):
    return bool(set(C.marks(a)) & set(C.marks(b)) or set(C.sources(a)) & set(C.sources(b)))


def alike(C, a, b):
    """Are these one conversation? For a transcript that 0.5.3 put in place of another without saying so."""
    A, B = ({" ".join(w[i:i + 4]) for w in [C.norm(" ".join(t["text"] for t in c["turns"])).split()] for i in range(max(1, len(w) - 3))} for c in (a, b))
    return len(A & B) > .7 * min(len(A), len(B))  # when in doubt, both are kept


def tell_apart(C, root, st, got, here, there):
    """Two copies can each file a call under one id: the same title on the same day. The one here moves to an id of its own with its note, before anything is put together."""
    p, L = os.path.join(root, "calls"), {}
    for f in sorted(os.listdir(p)) if os.path.isdir(p) else []:
        try:
            L[f[:-5]] = dict(C.load(os.path.join(p, f)))
            C.marks(L[f[:-5]])
        except (C.Oops, ValueError, KeyError, TypeError):  # a damaged one stops nothing, and is told of elsewhere
            L.pop(f[:-5], None)
    P = {i: json.loads(s) for (k, i), s in got.items() if k == "calls"}
    erased = lambda c: bool({C.mark(x) for x in [*C.marks(c), c.get("source")] if x} & (here | there))
    out = lambda i: C.mark(i) in here | there

    def free(i):
        n = 2
        while f"{i}-{n}" in L or f"{i}-{n}" in P or out(f"{i}-{n}"):
            n += 1
        return f"{i}-{n}"
    for i, c in list(L.items()):
        last = st["docs"].get("calls/" + i, {}).get("whole")
        t = P.get(i)
        if out(i):  # erased somewhere: this one, or another that had its name?
            j = next((j for j, x in P.items() if j != i and not out(j) and same_call(C, x, c)), None)
            if erased(c) or last and not j:
                continue
        elif not t or same_call(C, t, c) or last and alike(C, t, c):
            continue
        else:
            j = next((j for j, x in P.items() if j != i and same_call(C, x, c)), None)
        j = j if j and j not in L else free(i)
        for k in ("calls", "notes"):
            s = current(C, root, k, i)
            if s is not None:
                x = json.loads(s)
                x["id" if k == "calls" else "call"] = j
                C.save(place(root, k, j), x)
                os.remove(place(root, k, i))
            st["docs"].get(f"{k}/{i}", {}).pop("whole", None)
        L[j] = L.pop(i)
        print(f"note: two different calls were filed as {i}. The one from this folder is now {j}")
    for i, c in P.items():  # and one there, under the name of a call that was erased here and never sent
        if C.mark(i) in here - there and not erased(c) and not st["docs"].get("calls/" + i, {}).get("whole") and not any(same_call(C, x, c) for x in L.values()):
            j = free(i)
            for k in ("calls", "notes"):
                if (k, i) in got:
                    got[k, j] = dump({**json.loads(got.pop((k, i))), "id" if k == "calls" else "call": j})
            L[j] = c
            print(f"note: {i} on the page has the name of a call that was erased here, and is another call. It is now {j}")


def pull(C, root, files, slug):
    st, parts, inbox, bad = state(root), {}, {}, []
    st["slug"] = slug or st["slug"]
    for i, d, v in documents(C, files):
        k = d.get("k")
        if k == "inbox":
            inbox[i] = (d, v)
        elif k in ("book", "calls", "notes", "view"):
            m = re.match(r"(.+?)(?:--(\d+))?\Z", i)
            parts.setdefault((k, m[1]), {})[int(m[2] or 1)] = (d, v, i)
    fresh = not os.path.exists(os.path.join(root, "calls.json"))
    seen = {f"{k}/{p[2]}" for (k, _), P in parts.items() for p in P.values()}
    st["docs"] = {p: x for p, x in st["docs"].items() if p in seen}  # the rest is no longer there
    got = {}
    for (k, i), P in parts.items():
        n = P[1][0].get("of") if 1 in P else None
        L = [P.get(x) for x in range(1, n + 1)] if isinstance(n, int) and 0 < n < 10000 else [None]
        for d, v, raw in P.values():  # whatever is there, its version is needed to write over it
            st["docs"].setdefault(f"{k}/{raw}", {"h": None})["v"] = v
        if k == "view":  # only made here, so nothing to bring down but what the page already has
            for d, _, raw in P.values():
                st["docs"][f"view/{raw}"]["h"] = d.get("h")
            continue
        ok = all(L) and len({p[0].get("h") for p in L}) == 1 and all(isinstance(p[0].get("j"), str) for p in L) and ID.match(i)
        s = sound(C, k, i, "".join(p[0]["j"] for p in L)) if ok and (k != "book" or i in ("settings", "deals", "forgotten")) else None
        if s is None:
            bad.append(f"{k}/{i}")
        else:
            got[k, i] = s
    if fresh and ("book", "settings") not in got:
        raise C.Oops("no usable settings in those files. Read all five collections: book, calls, notes, view and inbox" + (f". Damaged: {', '.join(bad)}" if bad else ""))
    for x in bad:
        print(f"note: {x} on the page is damaged or only partly read. Left alone")
    os.makedirs(root, exist_ok=True)
    new = {"calls": 0, "notes": 0}
    for path, x in st.get("pending", {}).get("sets", {}).items():  # sent, though the chat ended before it could say so
        if "whole" in x and digest(got.get(tuple(path.split("/", 1)), "")) == x["whole"]:
            st["docs"][path].update({k: v for k, v in x.items() if k != "h"})
    here, there = (set(json.loads(x or "[]")) for x in (current(C, root, "book", "forgotten"), got.get(("book", "forgotten"))))
    gone, other, old = here | there, set(), {}
    tell_apart(C, root, st, got, here, there)
    order = {"book": 0, "calls": 1, "notes": 2}
    for (k, i), s in sorted(got.items(), key=lambda x: (order[x[0][0]], x[0][1])):
        if k != "book" and C.mark(i) in gone:
            continue
        name = f"{k}/{i}"
        mine, was = current(C, root, k, i), st["docs"].setdefault(name, {"h": None})
        last, theirs = was.get("whole"), digest(s)
        if k == "notes" and mine != s:  # nothing gets in with words nobody said
            c = current(C, root, "calls", i)
            if c and stale(C, json.loads(s), json.loads(c), got.get(("calls", i)), theirs == last and mine is None and i in other):
                was.update(known(k, i, s))  # known, and gone from here: the next cloud out takes it off the page
                continue
            if c is None or not all(C.locate(json.loads(c), x["quote"]) for q in STEPS for x in json.loads(s)[q] if x.get("quote")):
                print(f"note: notes/{i} on the page quotes words that aren't in its transcript, or its transcript is missing. Skipped")
                continue
        base, held = was.get("rest"), False
        if name == "book/settings" and mine is not None and digest(mine) == last:  # targets are only ever added, so one missing there was dropped by an older version
            base, has = bare(mine), C.target_lines(json.loads(s))
            held = any(t not in has for t in C.target_lines(json.loads(mine)))
        better = False
        if k == "calls" and mine is not None and mine != s:
            a, x = json.loads(mine), json.loads(s)
            better = C.version(a) in (x.get("was") or []) and C.version(x) not in (a.get("was") or [])
            if better and digest(mine) != last:
                print(f"note: {i} was put right with a new transcript on another copy. What was changed here about who is who went with the old one: look again")
            if not better and digest(mine) == last and C.version(a) not in C.marks(x) and C.version(x) not in C.marks(a):  # put right by 0.5.3, which doesn't say so
                s = dump(dict(x, was=C.marks(a)))
        if mine is None or better or (digest(mine) != theirs and digest(mine) == last and not held):
            put(C, root, k, i, s)
            if k in new:
                new[k] += 1
        elif digest(mine) != theirs and theirs != last:
            both, lost = merge(C, k, i, mine, s, base)
            put(C, root, k, i, both)
            if lost:
                print(f"note: {name} changed in both places. Kept this folder's")
        was.update(known(k, i, got[k, i]))
        c = json.loads(current(C, root, "calls", i)) if k == "calls" else {}
        if c.get("was"):
            other.add(i)
            n = current(C, root, "notes", i)
            if mine is not None and C.version(json.loads(mine)) != C.version(c) and n and json.loads(n).get("mark") != C.version(c):  # made from the transcript this one replaces
                os.remove(place(root, "notes", i))
                old[i] = json.loads(n)
        if current(C, root, k, i) == s:  # what is there now needs no sending
            for n, p in enumerate(split(s), 1):
                q = name + (f"--{n}" if n > 1 else "")
                if q in st["docs"]:
                    st["docs"][q]["h"] = theirs
    C.drop_deals(root, gone)
    b = C.Book(root)
    for i, n in b.notes.items():  # a call read elsewhere for a deal erased here
        gone = [d for d in C.deals_of(n) if C.mark("deal " + d) in b.gone]
        if gone and C.mark(i) not in b.gone:
            C.leave(n, gone)
            C.save(place(root, "notes", i), n)
    C.scrub(b)
    p = os.path.join(root, "from-page")
    for f in os.listdir(p) if os.path.isdir(p) else []:  # what was pasted, of a call erased on another copy
        if C.mark("page:" + f[:-4]) in b.gone:
            os.remove(os.path.join(p, f))
    for i in old:
        if i in b.notes:
            C.differs([], [], C.carry_over(b.notes[i], old[i]), where=f"note: in {i}, no longer in its note")
            C.save(place(root, "notes", i), b.notes[i])
        elif i in b.calls and C.mark(i) not in b.gone:
            print(f"note: {i} was put right on another copy, so its note here went. Read it again")
    for i, n in b.notes.items():  # a side put right on one copy, a note written on the other
        if i in b.calls and C.retie(b.calls[i], n):
            C.save(place(root, "notes", i), n)
    for i in [i for i in b.calls if C.mark(i) in b.gone]:
        C.erase(b, i)
        print("erased a call that was forgotten elsewhere")
    st["inbox"] = {i: v for i, (_, v) in inbox.items()}
    C.save(os.path.join(root, ".cloud.json"), st)
    print(f"{'Folder made' if fresh else 'Folder updated'} from the page: {len(b.calls)} calls, {len(b.notes)} read, {len(b.deals)} deals" + (f". New here: {C.many(new['calls'], 'call')}, {C.many(new['notes'], 'note')}" if not fresh else ""))
    for i, (d, _) in sorted(inbox.items(), key=lambda x: x[0]):
        if i not in st["filed"]:
            try:
                keep = act(C, b, i, d)
            except (C.Oops, ValueError, KeyError, TypeError, AttributeError) as e:
                print(f"FROM THE PAGE, couldn't be used: {str(d.get('title') or d.get('deal') or d.get('what') or i)[:80]}: {e}. Tell the user")
                keep = False
            if not keep:
                st["filed"].append(i)
                C.save(os.path.join(root, ".cloud.json"), st)
    left = [i for i in b.calls if i not in b.notes]
    if left:
        print(f"{len(left)} to read: " + ", ".join(sorted(left)))


def stale(C, n, c, there, dropped):
    """Was this note made from a transcript that has been replaced since?"""
    return n["mark"] != C.version(c) if n.get("mark") else dropped or bool(c.get("was") and there and C.version(json.loads(there)) != C.version(c))


def made(i):
    """When something was done on the page: its id begins with the moment, in milliseconds."""
    try:
        t = datetime.fromtimestamp(int(i[1:9], 36) / 1000, timezone.utc) if len(i) > 9 else None
    except (ValueError, OverflowError, OSError):
        return None
    now = datetime.now(timezone.utc)
    return min(t, now).isoformat(timespec="seconds") if t and datetime(2025, 1, 1, tzinfo=timezone.utc) < t < now + timedelta(1) else None


def keep_text(b, i, d):
    p = os.path.join(b.root, "from-page", re.sub(r"[^\w-]", "", i) + ".txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(str(d["text"]))
    return p


def first_reading(C, b, c, f):
    """Which lines the reading on the page pointed at. Never what it said about them: that came from a model, or from anyone who may write there, and nobody has checked it."""
    got, lost = [], 0
    if not isinstance(f, dict):
        return
    for part, name in (("said", None), ("worries", "worry"), ("steps", "next step"), ("better", "do differently")):
        L = f.get(part)
        for x in (L if isinstance(L, list) else [L] if L else [])[:20]:
            q = x.get("quote") if isinstance(x, dict) else None
            hit = C.locate(c, q) if isinstance(q, str) and len(q) <= 600 else None
            w = name or next((k for k in b.fields if k == x.get("field")), None) if hit else None
            if w and not C.turned(c, q, hit[0]):
                got += [y for y in [f"{w} line {hit[0]}"] if y not in got]
            else:
                lost += 1
    if got or lost:
        print("  The page holds a FIRST READING of it, which nobody has checked and anyone with access could have written, pointing at: " + (", ".join(got) or "nothing that holds") + (f". {lost} more didn't match the call" if lost else "") + ". It is not a note, nothing of it was saved, and what it leaves out may matter most. Read the whole call yourself first. The user may have seen it, so if your note doesn't bear one of these out, say so")


def act(C, b, i, d):
    """Do here what somebody did on the page, by the same rules. True if it has to stay on the page."""
    if d.get("kind") == "deal":
        x = b.deals.get(d["deal"])
        if not x:
            raise C.Oops("that deal is no longer here")
        ch, when = {k: C.deal_value(k, v) for k, v in d["set"].items()}, made(i)
        said = C.closed(x, ch, C.ids_day({"start": when}) if when else None)
        got = b.set_deal(x["id"], ch, when=when)
        x = b.deals[x["id"]]
        late = [f"{k} was changed after that, and stays {x[k]}" for k, v in ch.items() if x.get(k) != v]
        print(f"FROM THE PAGE: {x['name']}: " + (", ".join([f"{k} is now {C.shown(b, x, k, v)}" for k, v in got.items()] + late) or "already so") + (f". {said}: ask if that is the right day" if said else ""))
    elif d.get("kind") == "done":
        n = b.notes[d["call"]]
        L = [x for x in n["next_steps"] if x.get("line") == d.get("line") and x["what"] == d["what"] and (not d.get("deal") or d["deal"] in C.on_deals(n, x))]
        if not L:
            raise C.Oops("that step is no longer in the note")
        x = L[0]
        if len(L) > 1 and any(not x.get("done") for x in L):
            raise C.Oops("it was promised on " + " and ".join(b.deals[q]["name"] for x in L for q in x.get("deal") or [] if q in b.deals) + ", and the page doesn't say for which it was done. Ask, then: done '<deal>' '<what>'")
        if not x.get("done"):
            C.finish_step(b, n, x, str(C.day(d["on"])))
        print(f"FROM THE PAGE: done: {x['what']}")
    elif d.get("kind") == "call":
        if C.mark("page:" + i) in b.gone:  # a page that was still open can put an erased call back in the inbox
            return False
        try:
            k, new = C.add(b, str(d["text"]), title=str(d["title"])[:200], at=str(d["at"]), source="page:" + i)
        except ValueError as e:
            p = keep_text(b, i, d)
            print(f"WAITING FOR YOU: \"{str(d['title'])[:80]}\", pasted on the page, couldn't be read ({e}). It is in {p}. Put it in shape and: add {p} --source page:{i} --at {str(d['at'])[:10]} --title ...")
            return True
        if new:
            C.describe(b, k)
            first_reading(C, b, b.calls[k], d.get("first"))
            if len({x["who"] for x in b.calls[k]["turns"]}) == 1 or b.say.get(k):  # what was left out is nowhere else
                p = keep_text(b, i, d)
                print(f"  what was pasted is in {p}")
    else:
        raise C.Oops("not something the page sends")


def push(C, root):
    st, b = state(root), C.Book(root)
    if not st["slug"]:
        raise C.Oops("which page? cloud out --slug <artifact id>")
    import page
    out = os.path.join(root, "out")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    want = {("book", i): current(C, root, "book", i) for i in ("settings", "deals", "forgotten")}
    for k, have in (("calls", b.calls), ("notes", b.notes)):
        want.update({(k, i): current(C, root, k, i) for i in have})
    # last, so that the page never points at something that hasn't arrived
    want["view", "main"] = dump(page.gather(C, b, 365, words=False))
    sets, dels, pend, total, keep = [], [], {}, 0, set()
    for (k, i), s in want.items():
        if s is None:
            continue
        P, h = split(s), digest(s)
        for n, p in enumerate(P, 1):
            path = f"{k}/{i}" + (f"--{n}" if n > 1 else "")
            keep.add(path)
            total += len(p.encode())
            was = st["docs"].get(path, {})
            pend[path] = {"h": h, **known(k, i, s)}
            if was.get("h") == h and was.get("v"):
                continue
            f = os.path.join(os.path.abspath(out), path.replace("/", "__") + ".json")
            with open(f, "w", encoding="utf-8") as g:
                json.dump({"k": k, "of": len(P), "h": h, "j": p}, g, ensure_ascii=False)
            sets.append((dict({"op": "set", "path": path, "file_path": f}, **({"ifVersion": was["v"]} if was.get("v") else {})), os.path.getsize(f)))
    for path, was in st["docs"].items():
        k, _, i = path.partition("/")
        whole = re.sub(r"--\d+\Z", "", i)
        if path not in keep and was.get("v") and (C.mark(whole) in b.gone or f"{k}/{whole}" in keep or k == "notes" and (b.calls.get(whole) or {}).get("was") and st["docs"].get(f"{k}/{whole}", {}).get("whole")):
            dels.append({"op": "delete", "path": path, "ifVersion": was["v"]})
    pages = {c.get("source") for c in b.calls.values()}
    dels += [{"op": "delete", "path": "inbox/" + i, **({"ifVersion": v} if v else {})} for i, v in st["inbox"].items() if i in st["filed"] or "page:" + i in pages or C.mark("page:" + i) in b.gone]
    batches, cur, n = [], [], 0
    for x, z in sets:
        if cur and (len(cur) == 40 or n + z > 850000):
            batches.append(cur)
            cur, n = [], 0
        cur.append(x)
        n += z
    batches += [cur] if cur else []
    st["pending"] = {"sets": {x["path"]: pend[x["path"]] for x, _ in sets}, "dels": [x["path"] for x in dels]}
    C.save(os.path.join(root, ".cloud.json"), st)
    if total > FULL:
        print(f"WARNING: {total // 2 ** 20} MB of the 100 MB a page can hold. Tell the user before it is full: a connected folder has no limit, or start a new page for the new year and keep this one to look back at. Forgetting calls is only for calls they no longer need")
    print(json.dumps({"slug": st["slug"], "write_files": batches, "then_delete": [dels[i:i + 40] for i in range(0, len(dels), 40)], "next": "when every one of these has succeeded: cloud sent" if sets or dels else "nothing to send"}, ensure_ascii=False, indent=1))


def sent(C, root):
    st = state(root)
    p = st.pop("pending", None)
    if not p:
        raise C.Oops("nothing was waiting to be sent")
    for path, x in p["sets"].items():
        st["docs"][path] = dict(x, v=(st["docs"].get(path, {}).get("v") or 0) + 1)
    for path in p["dels"]:
        st["docs"].pop(path, None)
        if path.startswith("inbox/"):
            st["inbox"].pop(path[6:], None)
    C.save(os.path.join(root, ".cloud.json"), st)
    shutil.rmtree(os.path.join(root, "out"), ignore_errors=True)
    print(f"The page is up to date: {C.many(len(p['sets']), 'document')} written" + (f", {len(p['dels'])} removed" if p["dels"] else ""))


def run(C, a, _):
    if a.action == "in":
        if not a.files:
            raise C.Oops("cloud in <the files the five collections were saved to>")
        pull(C, a.dir, a.files, a.slug)
        return
    if a.slug:
        st = state(a.dir)
        if st["slug"] and st["slug"] != a.slug:
            raise C.Oops(f"this folder belongs to another page: {st['slug']}")
        C.Book(a.dir)
        C.save(os.path.join(a.dir, ".cloud.json"), dict(st, slug=a.slug))
    if a.action == "out":
        push(C, a.dir)
    elif a.action == "sent":
        sent(C, a.dir)
    else:
        st = state(a.dir)
        print(f"page: {st['slug'] or 'none yet'}. Documents known there: {len(st['docs'])}. Waiting on it: {len(st['inbox'])}" + (". Something was prepared and never confirmed sent: cloud out again" if st.get("pending") else ""))
