"""Keeps a calls folder and its live page in step. No network here: Claude carries the files.

The page's database holds everything the folder does, so either can be rebuilt from the other:
    book/settings, book/deals, book/forgotten
    calls/<id>    one transcript
    notes/<id>    what was made of it
    view/main     what the page shows, worked out here
    inbox/<id>    what somebody did on the page, waiting to be filed here
A long text is kept in parts (calls/x, calls/x--2, ...), each saying how many there are and which writing it belongs to."""
import hashlib, json, os, re, shutil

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
            for l in text.splitlines():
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


def sound(C, kind, i, s):
    """The text of a document as the folder keeps it, or None if it isn't what it should be."""
    try:
        if kind == "book" and i == "deals":
            for l in s.splitlines():
                e = json.loads(l)
                if not (isinstance(e["deal"], str) and isinstance(e["at"], str) and isinstance(e["set"], dict)):
                    return None
                for k, v in e["set"].items():
                    C.deal_value(k, v)
            return s
        x = json.loads(s)
        if kind == "book":
            ok = isinstance(x, list) and all(isinstance(v, str) for v in x) if i == "forgotten" else i == "settings" and isinstance(x.get("name"), str) and x["team"] and all(isinstance(t["name"], str) for t in x["team"])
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


def merge(kind, i, mine, theirs):
    """Both sides changed. What can be added up is; otherwise the folder's stays. Returns (text, was anything of theirs dropped?)."""
    if kind == "book" and i == "deals":
        L, seen = [], set()
        for l in theirs.splitlines() + mine.splitlines():
            if l.strip() and dump(json.loads(l)) not in seen:
                seen.add(dump(json.loads(l)))
                L.append(l)
        L.sort(key=lambda l: json.loads(l)["at"])
        return "".join(l + "\n" for l in L), False
    if kind == "book" and i == "forgotten":
        return dump(sorted(set(json.loads(mine)) | set(json.loads(theirs)))), False
    if kind == "notes":  # promises kept on either side stay kept
        a, b = json.loads(mine), json.loads(theirs)
        for part, w in (("next_steps", "what"), ("topics", "about")):
            done = {(x.get("line"), x.get(w)): x["done"] for x in b.get(part) or [] if x.get("done")}
            for x in a.get(part) or []:
                if not x.get("done") and (x.get("line"), x.get(w)) in done:
                    x["done"] = done[x.get("line"), x.get(w)]
        said = {(x.get("line"), x.get("about")): x["settled"] for x in b.get("topics") or [] if x.get("settled")}
        for x in a.get("topics") or []:
            if (x.get("line"), x.get("about")) in said:
                x["settled"] = dict(said[x.get("line"), x.get("about")], **(x.get("settled") or {}))
        if b.get("only") and C.deals_of(a) == C.deals_of(b):
            a["only"] = sorted(set(a.get("only") or []) | set(b["only"]))
        bare = lambda n: dump(dict(n, only=None, **{p: [{k: v for k, v in x.items() if k not in ("done", "settled")} for x in n.get(p) or []] for p in ("next_steps", "topics")}))
        return dump(a), bare(a) != bare(b)
    return mine, True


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
    gone = set(json.loads(current(C, root, "book", "forgotten") or "[]")) | set(json.loads(got.get(("book", "forgotten"), "[]")))
    order = {"book": 0, "calls": 1, "notes": 2}
    for (k, i), s in sorted(got.items(), key=lambda x: (order[x[0][0]], x[0][1])):
        if k != "book" and C.mark(i) in gone:
            continue
        if k == "notes":  # nothing gets in with words nobody said
            c = current(C, root, "calls", i)
            if c is None or not all(C.locate(json.loads(c), x["quote"]) for q in STEPS for x in json.loads(s)[q] if x.get("quote")):
                print(f"note: notes/{i} on the page quotes words that aren't in its transcript, or its transcript is missing. Skipped")
                continue
        name = f"{k}/{i}"
        mine, last = current(C, root, k, i), st["docs"].get(name, {}).get("whole")
        theirs = digest(s)
        if mine is None or (digest(mine) != theirs and digest(mine) == last):
            put(C, root, k, i, s)
            if k in new:
                new[k] += 1
        elif digest(mine) != theirs and theirs != last:
            both, lost = merge(k, i, mine, s)
            put(C, root, k, i, both)
            if lost:
                print(f"note: {name} changed in both places. Kept this folder's")
        st["docs"][name]["whole"] = theirs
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


def keep_text(b, i, d):
    p = os.path.join(b.root, "from-page", re.sub(r"[^\w-]", "", i) + ".txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(str(d["text"]))
    return p


def act(C, b, i, d):
    """Do here what somebody did on the page, by the same rules. True if it has to stay on the page."""
    if d.get("kind") == "deal":
        x = b.deals.get(d["deal"])
        if not x:
            raise C.Oops("that deal is no longer here")
        got = b.set_deal(x["id"], {k: C.deal_value(k, v) for k, v in d["set"].items()})
        print(f"FROM THE PAGE: {x['name']}: " + (", ".join(f"{k} is now {v}" for k, v in got.items()) or "already so"))
    elif d.get("kind") == "done":
        n = b.notes[d["call"]]
        x = next((x for x in n["next_steps"] if x.get("line") == d.get("line") and x["what"] == d["what"]), None)
        if not x:
            raise C.Oops("that step is no longer in the note")
        if not x.get("done"):
            C.finish_step(b, n, x, str(C.day(d["on"])))
        print(f"FROM THE PAGE: done: {x['what']}")
    elif d.get("kind") == "call":
        try:
            k, new = C.add(b, str(d["text"]), title=str(d["title"])[:200], at=str(d["at"]), source="page:" + i)
        except ValueError as e:
            p = keep_text(b, i, d)
            print(f"WAITING FOR YOU: \"{str(d['title'])[:80]}\", pasted on the page, couldn't be read ({e}). It is in {p}. Put it in shape and: add {p} --source page:{i} --at {str(d['at'])[:10]} --title ...")
            return True
        if new:
            C.describe(b, k)
            if len({x["who"] for x in b.calls[k]["turns"]}) == 1:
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
            pend[path] = {"h": h, "whole": h}
            if was.get("h") == h and was.get("v"):
                continue
            f = os.path.join(os.path.abspath(out), path.replace("/", "__") + ".json")
            with open(f, "w", encoding="utf-8") as g:
                json.dump({"k": k, "of": len(P), "h": h, "j": p}, g, ensure_ascii=False)
            sets.append((dict({"op": "set", "path": path, "file_path": f}, **({"ifVersion": was["v"]} if was.get("v") else {})), os.path.getsize(f)))
    for path, was in st["docs"].items():
        k, _, i = path.partition("/")
        whole = re.sub(r"--\d+\Z", "", i)
        if path not in keep and was.get("v") and (C.mark(whole) in b.gone or f"{k}/{whole}" in keep):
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
