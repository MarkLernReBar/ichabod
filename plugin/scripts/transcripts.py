"""Read a transcript from any recorder into one shape. Standard library only, no network.

A call is {title, start, timed, people: [{name, email, side}], turns: [{t, end, who, text}]}, times in seconds from the start."""
import json, re
from datetime import datetime, timezone

TIME = r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?"
TEXT = ("text", "raw_text", "sentence", "content", "transcript_text", "words", "body")
WHO = ("speaker_name", "speakerName", "display_name", "displayName", "speaker", "speaker_label", "participant", "author", "name", "who", "user", "source", "speakerId", "speaker_id")
START = ("start", "start_time", "startTime", "start_timestamp", "startMs", "start_ms", "offset", "timestamp", "time", "ts", "t", "begin")
END = ("end", "end_time", "endTime", "end_timestamp", "endMs", "end_ms")
OURS = {"me", "you", "microphone", "mic", "host", "rep", "seller"}
THEIRS = {"them", "system", "system audio", "other", "others", "guest", "customer", "prospect", "buyer", "client"}


def secs(v):
    """Seconds as (number, is it a clock on the wall?), or (None, False)."""
    if isinstance(v, bool) or v is None:
        return None, False
    if isinstance(v, (int, float)):
        return float(v), v > 1e9
    s = str(v).strip().strip("[]()")
    if re.fullmatch(TIME, s):
        p = [float(x) for x in s.replace(",", ".").split(":")]
        return sum(x * 60 ** i for i, x in enumerate(reversed(p))), False
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s), float(s) > 1e9
    d = when(s)
    return (d.timestamp(), True) if d else (None, False)


def when(s):
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        s = s / 1000 if s > 1e11 else s
        return datetime.fromtimestamp(s, timezone.utc) if 1e8 < s < 1e11 else None
    s = str(s or "").strip()
    if not re.match(r"\d{4}-\d{2}-\d{2}", s):
        return None
    s = re.sub(r"(\.\d{1,6})\d*", r"\1", s.replace("Z", "+00:00"))
    m = re.match(r"(.*\.)(\d{1,5})([+-].*)?$", s)
    if m:
        s = m[1] + m[2].ljust(6, "0") + (m[3] or "")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def pick(d, keys):
    for k in keys:
        if d.get(k) not in (None, "", []):
            return d[k]


def person(v):
    if isinstance(v, dict):
        e = pick(v, ("email", "emailAddress", "matched_calendar_invitee_email", "email_address"))
        return str(pick(v, ("display_name", "displayName", "name", "label", "id", "source")) or e or ""), e
    return ("" if v is None else str(v)), None


def parse(raw, title=None):
    """The call in this text, whatever wrote it. ValueError if there is no speech in it."""
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    call = {"title": title, "start": None, "people": [], "turns": []}
    s = raw.strip()
    if s[:1] in "[{":
        try:
            data = json.loads(s)
        except ValueError:
            data = None
        if data is not None:
            from_json(data, call)
            return finish(call)
    if re.search(rf"^\s*{TIME}\s*-->\s*{TIME}", s, re.M):
        cues(s, call)
    else:
        lines(s, call)
    return finish(call)


def from_json(data, call):
    best, meta = [], []

    def walk(x, depth=0):
        nonlocal best
        if depth > 12:
            return
        if isinstance(x, dict):
            meta.append(x)
            for v in x.values():
                walk(v, depth + 1)
        elif isinstance(x, list):
            rows = [r for r in x if isinstance(r, dict)]
            if rows and all("sentences" in r for r in rows):  # Gong: monologues of sentences, in milliseconds
                got = [dict(q, speakerId=r.get("speakerId"), start=q.get("start", 0) / 1000, end=q.get("end", 0) / 1000) for r in rows for q in r["sentences"] or []]
            else:
                got = [r for r in rows if isinstance(pick(r, TEXT), str) and (pick(r, WHO) is not None or pick(r, START) is not None) and r.get("type") != "text"]
            if sum(len(pick(r, TEXT) or "") for r in got) > sum(len(pick(r, TEXT) or "") for r in best):
                best = got
            for v in x:
                walk(v, depth + 1)

    walk(data)
    ids = {}
    for d in meta:
        call["title"] = call["title"] or (d.get("title") if isinstance(d.get("title"), str) else None) or d.get("meeting_title") or d.get("topic")
        for k in ("recording_start_time", "started", "scheduled_start_time", "start_time", "meeting_start", "date", "dateString", "created_at", "created"):
            if not call["start"] and not any(d is b for b in best) and when(d.get(k)):
                call["start"] = when(d[k]).isoformat()
        for k in ("parties", "calendar_invitees", "attendees", "meeting_attendees", "participants", "invitees", "people"):
            for p in d.get(k) if isinstance(d.get(k), list) else []:
                n, e = person(p)
                if isinstance(p, str) and "@" in p:
                    n, e = p.split("@")[0], p
                if not (n or e):
                    continue
                side = None
                if isinstance(p, dict):
                    a = str(p.get("affiliation") or "").lower()
                    side = "us" if a == "internal" or p.get("is_external") is False else "them" if a == "external" or p.get("is_external") is True else None
                    for q in ("speakerId", "speaker_id", "id"):
                        if p.get(q) is not None:
                            ids[str(p[q])] = n
                call["people"].append({"name": n or e, "email": e, "side": side})
    if not best:
        # a tool's answer often holds the transcript as one string
        text = max((v for d in meta for v in d.values() if isinstance(v, str)), key=len, default="")
        if len(text) > 40:
            got = parse(text, call["title"])
            call["turns"] = [dict(x, end=x["t"] + x["d"] if x["t"] is not None else None) for x in got["turns"]]
            call["title"], call["start"] = call["title"] or got["title"], call["start"] or got["start"]
            call["people"] += [p for p in got["people"] if p["name"] not in [q["name"] for q in call["people"]]]
        return
    for r in best:
        n, e = person(pick(r, WHO))
        n = ids.get(n, n)
        if e and not any(p.get("email") == e for p in call["people"]):
            call["people"].append({"name": n, "email": e, "side": None})
        a, wall = secs(pick(r, START))
        b, _ = secs(pick(r, END))
        call["turns"].append({"t": a, "end": b, "who": n, "text": pick(r, TEXT), "wall": wall})


def cues(s, call):
    for m in re.finditer(rf"({TIME})\s*-->\s*({TIME})[^\n]*\n(.*?)(?=\n\s*\n|\Z)", s, re.S):
        body = m[3]
        v = list(re.finditer(r"<v(?:\.[^ >]*)?\s+([^>]+)>(.*?)(?=<v[ .]|\Z)", body, re.S))
        parts = [(x[1], x[2]) for x in v] or [(None, body)]
        for who, text in parts:
            text = re.sub(r"<[^>]*>", "", text)
            text = " ".join(q for q in text.split("\n") if q.strip())
            if not who:
                q = re.match(r"\s*-?\s*([^:\n]{1,50}):\s+(.*)", text, re.S)
                if q and name_like(q[1]):
                    who, text = q[1], q[2]
            call["turns"].append({"t": secs(m[1])[0], "end": secs(m[2])[0], "who": who or "", "text": text})


def name_like(s):
    s = s.strip()
    return bool(s) and len(s) <= 50 and len(s.split()) <= 6 and not re.search(r"[.!?;,]$|https?|^\d+$", s) and (s[0].isupper() or s.lower() in OURS | THEIRS or not s[0].isascii())


def lines(s, call):
    t, n = rf"[\[(]?({TIME})[\])]?", r"\**\[?([^:\[\]()\n|*]{1,50}?)\]?\**"
    # one line holds both the speaker and the words
    inline = [(rf"^\s*{t}\s*[-|]?\s*{n}\s*:(?!\d)\s*\**\s*(.*)$", (1, 2, 3)), (rf"^\s*{n}\s*{t}\s*:(?!\d)\s*\**\s*(.*)$", (2, 1, 3))]
    # a line that only says who, and when; the words follow
    heads = [(rf"^\s*{t}\s*[-–|]?\s*{n}\s*$", (1, 2)), (rf"^\s*{n}\s*[-–|,]?\s*{t}\s*$", (2, 1))]
    L = s.split("\n")
    plain = re.compile(r"^\s*\**([^:\n*]{1,50}?)\**\s*:\s*\**\s*(\S.*)$")
    seen = {}
    for l in L:
        m = plain.match(l)
        if m and name_like(m[1]):
            seen[m[1].strip()] = seen.get(m[1].strip(), 0) + 1
    known = {k for k, v in seen.items() if v > 1} | (set(seen) if 1 < len(seen) <= 3 and max(seen.values()) == 1 else set())
    cur, now = None, None
    for l in L:
        if not l.strip():
            continue
        hit = None
        for rx, (a, b, c) in inline:
            m = re.match(rx, l)
            if m and name_like(m[b]):
                hit = (secs(m[a])[0], m[b].strip(), m[c])
                break
        if not hit:
            for rx, (a, b) in heads:
                m = re.match(rx, l)
                if m and name_like(m[b]):
                    hit = (secs(m[a])[0], m[b].strip(), "")
                    break
        if not hit:
            m = plain.match(l)
            if m and m[1].strip() in known:
                hit = (now, m[1].strip(), m[2])
        if hit:
            cur = {"t": hit[0], "end": None, "who": hit[1], "text": hit[2]}
            call["turns"].append(cur)
            now = None
        elif re.fullmatch(rf"\s*{t}\s*", l):
            now = secs(l)[0]
        elif cur:
            cur["text"] += " " + l.strip()
    if not call["turns"]:  # "PS - hi Colin", as people type it
        got = [re.match(r"^\s*(\S[^\n]{0,29}?)\s+[-–—]\s+(\S.*)$", l) for l in L]
        n = {}
        for m in got:
            if m and name_like(m[1]):
                n[m[1]] = n.get(m[1], 0) + 1
        voices = {k for k, v in n.items() if v > 1}
        if 2 <= len(voices) <= 12 and got and sum(n[k] for k in voices) >= .5 * sum(bool(l.strip()) for l in L):
            for l, m in zip(L, got):
                if m and m[1] in voices:
                    call["turns"].append({"t": None, "end": None, "who": m[1], "text": m[2]})
                elif l.strip() and call["turns"]:
                    call["turns"][-1]["text"] += " " + l.strip()
    if not call["turns"] and len(s.split()) > 20:
        for p in re.split(r"\n\s*\n", s):
            call["turns"].append({"t": None, "end": None, "who": "", "text": " ".join(p.split())})


def finish(call):
    T = []
    for x in call["turns"]:
        x["text"] = " ".join(str(x["text"] or "").split())
        x["who"] = " ".join(str(x["who"] or "").split()) or "Unknown"
        if x["text"]:
            T.append(x)
    if not T:
        raise ValueError("no speech found in this")
    ts = [x["t"] for x in T if x["t"] is not None]
    if len(ts) >= len(T) * .8:
        wall = any(x.get("wall") for x in T)
        base = min(ts) if wall or min(ts) > 3 * 3600 else 0
        if wall and not call["start"]:
            d = when(base)
            call["start"] = d.isoformat() if d else None
        k = 1000 if max(ts) - base > 12 * 3600 else 1
        last = 0
        for x in T:
            x["t"] = last = max(last, (x["t"] - base) / k) if x["t"] is not None else last
            x["end"] = (x["end"] - base) / k if x["end"] is not None else None
        call["timed"] = max(x["t"] for x in T) > 0
    else:
        call["timed"] = False
    out = []
    for x in T:
        p = out[-1] if out else None
        if p and p["who"] == x["who"] and len(p["text"].split()) + len(x["text"].split()) <= 60 and not (call["timed"] and p["end"] and x["t"] - p["end"] > 4):
            p["text"] += " " + x["text"]
            p["end"] = x["end"]
        else:
            out.append({"t": round(x["t"], 1) if call["timed"] else None, "end": round(x["end"], 1) if call["timed"] and x["end"] is not None else None, "who": x["who"], "text": x["text"]})
    for i, x in enumerate(out):  # how long each turn took: said, or worked out
        n = len(x["text"].split())
        if not call["timed"]:
            x["d"] = round(n / 2.5, 1)
        else:
            nxt = out[i + 1]["t"] if i + 1 < len(out) else None
            d = x["end"] - x["t"] if x["end"] is not None and x["end"] > x["t"] else min(nxt - x["t"], n * .75 + 2) if nxt is not None else n / 2.5
            x["d"] = round(max(d, n / 6), 1)
        del x["end"]
    call["turns"] = out
    P, seen = [], set()
    for p in call["people"]:
        k = (p.get("email") or p["name"]).lower()
        if k not in seen:
            seen.add(k)
            P.append(p)
    for w in dict.fromkeys(x["who"] for x in out):
        if not any(p["name"].lower() == w.lower() for p in P):
            m = [p for p in P if p["name"] and "@" not in p["name"] and " " not in w and p["name"].lower().split()[0] == w.lower()]
            if len(m) == 1 and w != "Unknown":
                m[0]["name"] = w if " " in w else m[0]["name"]
                for x in out:
                    if x["who"] == w:
                        x["who"] = m[0]["name"]
            else:
                P.append({"name": w, "email": None, "side": None})
    for p in P:
        if not p.get("side"):
            l = p["name"].lower()
            p["side"] = "us" if l in OURS else "them" if l in THEIRS else None
    call["people"] = P
    return call
