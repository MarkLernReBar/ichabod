"""Read a transcript from any recorder into one shape. Standard library only, no network.

A call is {title, start, timed, people: [{name, email, side}], turns: [{t, end, who, text}]}, times in seconds from the start."""
import collections, csv, functools, io, json, re, zipfile
from datetime import date, datetime, timezone
from xml.etree import ElementTree

TIME = r"(?:\d{1,2}:\d{1,2}:\d{1,2}|\d{1,3}:\d{2})(?:[.,]\d{1,3})?(?:\s?[AaPp][Mm]\b)?"
TEXT = ("text", "raw_text", "sentence", "content", "transcript_text", "speech", "words", "body")
WHO = ("speaker_name", "speakerName", "display_name", "displayName", "speaker", "speaker_label", "participant", "author", "name", "who", "user", "source", "speakerId", "speaker_id")
START = ("start", "start_time", "startTime", "start_timestamp", "startMs", "start_ms", "offset", "timestamp", "time", "ts", "t", "begin")
END = ("end", "end_time", "endTime", "end_timestamp", "endMs", "end_ms")
CJK = "\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\u0e00-\u0e7f"  # written without spaces between words
OURS = {"me", "you", "microphone", "mic", "host", "rep", "seller"}
THEIRS = {"them", "system", "system audio", "other", "others", "guest", "customer", "prospect", "buyer", "client"}
HERE = timezone.utc  # where a time was written that names no zone: calls.py puts the team's here
csv.field_size_limit(2 ** 31 - 1)


def loads(s):
    try:
        return json.loads(s)
    except RecursionError:
        raise ValueError("too many brackets in brackets")


def secs(v):
    """Seconds as (number, is it a clock on the wall?), or (None, False)."""
    if isinstance(v, bool) or v is None:
        return None, False
    if isinstance(v, (int, float)):
        return float(v), v > 1e9
    if isinstance(v, dict):
        return secs(pick(v, ("relative", "seconds", "absolute")))
    s = str(v).strip().strip("[]()")
    if re.fullmatch(TIME, s):
        m = re.fullmatch(r"(.*?)\s?([ap])m", s, re.I)
        if m:
            h = secs(m[1])[0] * (60 if m[1].count(":") == 1 else 1)  # 10:30 AM is hours and minutes
            return h % 43200 + 43200 * (m[2].lower() == "p"), False
        p = [float(x) for x in s.replace(",", ".").split(":")]
        return sum(x * 60 ** i for i, x in enumerate(reversed(p))), False
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s), float(s) > 1e9
    d = when(s)
    return (d.timestamp(), True) if d else (None, False)


def when(s, zone=None):
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        s = s / 1000 if s > 1e11 else s
        return datetime.fromtimestamp(s, timezone.utc) if 1e8 < s < 1e11 else None
    s = str(s or "").strip()
    if not re.match(r"\d{4}-\d{2}-\d{2}", s):
        return None
    s = re.sub(r"\s*(?:Z|UTC)$", "+00:00", s)
    s = re.sub(r"(:\d\d(?:\.\d+)?)\s*([+-]\d\d):?(\d\d)?$", lambda m: f"{m[1]}{m[2]}:{m[3] or '00'}", s)  # +0000 and +00: only a new Python reads those
    s = re.sub(r"(\.\d{1,6})\d*", r"\1", s)
    m = re.match(r"(.*\.)(\d{1,5})([+-].*)?$", s)
    if m:
        s = m[1] + m[2].ljust(6, "0") + (m[3] or "")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=zone or HERE)


DAYS = re.compile(r"(?<![\d/.-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/-])")


def order_in(values):
    """03/04/2026 is March in one country and April in the next: the rest of the column says which. True if the month is first."""
    D = [(int(m[1]), int(m[3])) for v in values for m in [DAYS.search(str(v or ""))] if m]
    return {(True, False): False, (False, True): True}.get((any(a > 12 for a, _ in D), any(b > 12 for _, b in D)))


def habits(values, head=""):
    """What a whole column of dates tells about each of them, for moment()."""
    V, how = [str(v) for v in values if str(v or "").strip()], {}
    how["month_first"] = order_in(V)
    how["just_day"] = bool(V) and all(re.search(MIDNIGHT, v.strip()) for v in V)  # days, written as times: not a call every midnight
    # a database often leaves out that its times are UTC. Read as the team's own, some of those calls would be in the night
    night = lambda zone: sum(len(m) > 10 and not 6 <= datetime.fromisoformat(m).astimezone(HERE).hour < 22 for v in V for m in [moment(v, zone=zone, **how)[0] or ""])
    how["zone"] = timezone.utc if squash(head).endswith("utc") or night(timezone.utc) < night(None) else None
    return how


MIDNIGHT = r"\d[T ]00:00(?::00(?:\.0+)?)?(?:Z| ?UTC|\s?\+00(?::?00)?)?$"


def moment(v, month_first=None, just_day=False, zone=None):
    """What a date field says: (day, or day and time, None), or (None, what is wrong with it), or (None, None) if it holds no date."""
    if isinstance(v, bool) or not isinstance(v, (str, int, float)):
        return None, None
    s = " ".join(str(v).split())
    d = when(int(s) if re.fullmatch(r"\d{10}|\d{13}", s) else v, zone)
    if d:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", s) or just_day and re.search(MIDNIGHT, s):
            return s[:10], None
        return (d.astimezone(HERE) if (d.hour, d.minute, d.second) == (0, 0, 0) else d).isoformat(), None  # midnight in London is an afternoon in California
    if not s or not isinstance(v, str) or re.fullmatch(rf"{TIME}|\d+(?:\.\d+)?", s):
        return None, None
    m, got = DAYS.search(s), None
    if m:
        a, b, y = int(m[1]), int(m[3]), int(m[4]) + (2000 if len(m[4]) == 2 else 0)
        ways = []
        for first, mon, dd in ((True, a, b), (False, b, a)):
            try:
                if month_first in (None, first):
                    ways.append(date(y, mon, dd))
            except ValueError:
                pass
        if len(set(ways)) > 1:
            return None, f"its date, {m[0]}, reads two ways: {ways[0]} or {ways[1]}"
        got = ways[0].isoformat() if ways else None
    got = got or date_in(s, year_needed=True)
    if not got:
        return None, f"its date, {s[:40]}, can't be read"
    c = re.search(r"(?<![\d:])(\d{1,2}:\d\d(?::\d\d)?)(?:\.\d+)?(?:\s*([ap])\.?m\b\.?)?\s*(.*)$", s, re.I)
    if c and re.fullmatch(r"(?:Z|UTC|GMT|[+-]\d\d:?\d\d)?", c[3]):  # PST and the like: the day is sure, the hour isn't
        t = int(secs(c[1] + (":00" if c[1].count(":") == 1 else ""))[0])
        t = t % 43200 + 43200 * (c[2].lower() == "p") if c[2] else t
        d = when(f"{got}T{t // 3600:02}:{t // 60 % 60:02}:{t % 60:02}{'Z' if c[3] in ('Z', 'UTC', 'GMT') else c[3]}", zone)
        return (d.isoformat(), None) if d else (got, None)
    return got, None


def words(s):
    """How many words, also where a language doesn't put spaces between them."""
    return len(re.sub(f"[{CJK}]{{2}}", " x ", s).split())


def date_in(name, now=None, year_needed=False):
    """The day in a file's name or heading: 2026-12-21, 20261221, 21 dec, Dec 21 2026. Without a year, the last one there was."""
    now = now or date.today()
    MON = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    word = r"(?<![a-z])(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)(?:uary|ruary|ch|il|e|y|ust|t|tember|ober|ember)?(?![a-z])"
    day_, year = r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?(?!\d)", r"(?:[ ,._-]*(20\d\d))?"
    s = name.lower()
    try:
        m = re.search(r"(?<!\d)(20\d\d)[-_./]?([01]\d)[-_./]?([0-3]\d)(?!\d)", s)
        if m:
            return date(*map(int, m.groups())).isoformat()
        m = re.search(day_ + r"[ ._-]*" + word + year, s)
        d, mon, y = m.groups() if m else (None, None, None)
        if m and year_needed and not y:  # "Tue, 15 Dec 26", but not "15 Dec 10:30" or "15 Dec 30 min"
            q = re.match(r"[ ,._-]*['’]?(\d\d)(?![\d:.]|\s*(?:min|m\b|h\b|am\b|pm\b|sec|people|participants))", s[m.end():])
            y = str(2000 + int(q[1])) if q and now.year - 10 <= 2000 + int(q[1]) <= now.year + 1 else None
        if not m or (year_needed and not y):
            m = re.search(word + r"[ ._-]*" + day_ + year, s)
            mon, d, y = m.groups() if m else (None, None, None)
        if not m or (year_needed and not y):
            return None
        got = date(int(y or now.year), MON.index(mon) + 1, int(d))
        return (got if y or got <= now else got.replace(year=got.year - 1)).isoformat()
    except ValueError:
        return None


def title_in(base):
    """A file's name without what the recorder put around it: GMT20261210-140000_Recording.transcript says nothing."""
    s = re.sub(r"(?i)^GMT\d{8}-\d{6}(?=_|$)|[_ ]otter[_. ]ai$|\.(?:transcript|cc|vtt|srt)$", "", base)
    if s != base:
        s = re.sub(r"(?i)\.(?:transcript|cc)$", "", s)
        s = re.sub(r"(?i)^[\W_]*recording(?:[_ ]\d+x\d+)?$", "", s)
    return s.strip(" _.-")


def pick(d, keys):
    for k in keys:
        if d.get(k) not in (None, "", []):
            return d[k]


def person(v):
    if isinstance(v, dict):
        e = pick(v, ("email", "emailAddress", "email_address", "matched_calendar_invitee_email"))
        return str(pick(v, ("display_name", "displayName", "name", "label", "id", "source")) or e or ""), e
    return ("" if v is None else str(v)), None


def decode(b):
    """The text in a file's bytes, whoever saved it. ValueError if it holds no text to read."""
    if b[:4] == b"PK\x03\x04":
        return word_text(b)
    if b[:5] == b"%PDF-":
        raise ValueError("a PDF can't be read safely here. Copy its text into a .txt file, without changing a word")
    if b[:5] == b"{\\rtf":
        raise ValueError("this is rich text. Save it as plain text or Word first")
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "replace")
    if b"\0" in b[:4000]:
        k = b[:4000]
        if k[1::2].count(0) > len(k) * .3 or k[::2].count(0) > len(k) * .3:
            return b.decode("utf-16-le" if k[1::2].count(0) > k[::2].count(0) else "utf-16-be", "replace")
        raise ValueError("this isn't text. If it is a recording, get its transcript from the recorder: Ichabod reads words, not sound")
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def word_text(b):
    """A Word file, as Teams and Google Docs save them."""
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 60 * 2 ** 20:
                raise ValueError("this Word file is too large to be a transcript")
            x = z.read(info)
    except (KeyError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        raise ValueError("this is a zip or an Office file with no transcript in it. Unpack it, or save the transcript as text or Word")
    if b"<!DOCTYPE" in x[:2000]:
        raise ValueError("this Word file isn't made the way Word makes them")
    try:
        root = ElementTree.fromstring(x)
    except ElementTree.ParseError:
        raise ValueError("this Word file is damaged")
    out = []
    for p in root.iter(W + "p"):
        out.append("".join(e.text or "" if e.tag == W + "t" else "\n" if e.tag in (W + "br", W + "cr") else "\t" if e.tag == W + "tab" else "" for e in p.iter()))
    return "\n".join(out)


def parse(raw, title=None):
    """The call in this text, whatever wrote it. ValueError if there is no speech in it."""
    return join([raw], title)


def join(raws, title=None):
    """One call from its parts, in order: some recorders hand a transcript over a page at a time."""
    raws, call = [opened(r) for r in raws], None
    got = [gather(r, title) for r in raws]
    if len(got) > 1 and all("text" in c for c in got) and (all(c.get("more") for c in got[:-1]) or not any(heads_itself(c["text"]) for c in got[1:])) and not any([apart(x["turns"], y["turns"]) for x, y in zip(got, got[1:])]):  # pages cut anywhere, also in the middle of a word: put the text back first
        text = got[0]["text"]
        for was, c in zip(got, got[1:]):
            edge = text[-1:].isspace() or c["text"][:1].isspace() or re.fullmatch(r"[\[(]?[\d:]*", text.split("\n")[-1])  # cut to the letter, and all still there
            text += ("" if edge else "\n" if starts_a_turn(c["text"]) else "" if was.get("more") else " ") + c["text"]
        whole = gather(text, title)
        for k in ("title", "start"):
            whole[k] = whole[k] or next((c[k] for c in got if c[k]), None)
        whole["people"] = [p for c in got for p in c["people"]]
        got = [dict(whole, more=got[-1].get("more"))]
    for c in got:
        if call:
            follow(call, c)
            call["people"] += c["people"]
            call["undated"] = call.get("undated") or c.get("undated")
            call["warn"] = (call.get("warn") or []) + (c.get("warn") or [])
            call["say"] = call.get("say", []) + c.get("say", [])
            call["start"], call["title"] = call["start"] or c["start"], call["title"] or c["title"]
        else:
            call = c
        call["more"] = c.get("more")
    for k in ("parts", "warn", "undated"):
        if k == "parts" or not call.get(k):
            call.pop(k, None)
    call.pop("text", None)
    if call.pop("more", None):
        raise ValueError("this is only part of the call: the recorder says there is more. Fetch the rest, then add all the parts in order with --join")
    return finish(call)


def apart(A, B):
    """Does the clock start again between two parts? A second recording does that, the next page of the same one doesn't. ValueError if they can't follow each other."""
    if sum(words(str(x["text"])) for x in B) > 5 and [x["text"] for x in A] == [x["text"] for x in B]:
        raise ValueError("two of these parts hold the same words. Give each part once")
    wall = any(x.get("wall") for x in A + B)
    A, B = ([x["t"] for x in T if x["t"] is not None] for T in (A, B))
    if not A or not B:
        return False
    k = 1000 if max(A) - min(A) > 12 * 3600 and max(A) < 1e9 else 1
    if min(A) > 60 * k and max(B) <= min(A) and (not wall or min(A) - max(B) < 12 * 3600):
        raise ValueError("these parts are in the wrong order: a later one is from before the first. Give them in the order they were said")
    return not wall and (min(B) < max(A) - 30 * k or min(B) < 5 * k and min(B) < max(A))


def follow(call, c):
    """Puts a part's turns after what is there."""
    parts = call.setdefault("parts", [call["turns"]])
    for p in parts:
        if [x["text"] for x in p] == [x["text"] for x in c["turns"]]:  # says so
            apart(p, c["turns"])
    parts.append(c["turns"])
    if apart(call["turns"], c["turns"]):
        end = max(v for x in call["turns"] for v in (x["t"], x["end"]) if v is not None)
        for x in c["turns"]:
            x["t"], x["end"] = (v if v is None else v + end for v in (x["t"], x["end"]))
    call["turns"] = call["turns"] + c["turns"]


SHEET = {"transcript": "transcript transcripttext transcriptjson calltranscript fulltranscript rawtranscript transcription utterances content text", "title": "title calltitle meetingtitle subject topic callname name",
         "created": "createdat created createddate", "part": "part partnumber partno segment segmentnumber chunk chunknumber chunkindex sequence", "participants": "participants parties attendees people invitees",
         "id": "conversationkey callid conversationid meetingid id recordingid",
         "deal": "dealname opportunityname opportunity deal", "link": "dealid opportunityid crmid", "account": "companyname accountname account company customer customername"}
squash = lambda h: re.sub(r"[^a-z]", "", str(h).lower())
# CALL_DATETIME, Started At, meetingStartTime, START_TIME_UTC: when it was held
HELD = re.compile(r"(?!(?:call|meeting|conversation|recording|event|at|on)$)(?:call|meeting|conversation|recording|event)?(?:start|started)?(?:date|day|time|datetime|timestamp|at|on){0,4}(?:utc)?")


def column(h):
    h = squash(h)
    return next((k for k, v in SHEET.items() if h in v.split()), None) or ("started" if h and HELD.fullmatch(h) else None)


def sheet(s):
    """The calls in a spreadsheet with one to a row, as a data warehouse or a recorder's bulk export writes them, or None."""
    head = s.split("\n", 1)[0]
    d = max(",;\t", key=head.count)
    heads = [h.strip().strip('"') for h in head.split(d)]
    keys = [column(h) for h in heads]
    if "transcript" not in keys or len({k for k in keys if k}) < 2 or table(s):
        return None
    try:
        csv.field_size_limit(2 ** 31 - 1)
        rows = list(csv.reader(io.StringIO(s), delimiter=d))[1:]
    except csv.Error:
        raise ValueError("this spreadsheet is damaged. Export it again")
    if not rows or sum(len(r) == len(keys) for r in rows) < .8 * len(rows):  # prose with a comma in its first line
        return None
    return filed(heads, rows)


def filed(heads, rows):
    """The calls in rows with a whole call in each."""
    keys = [column(h) for h in heads]
    how = [habits([r[i] for r in rows if len(r) > i], heads[i]) if k in ("started", "created") else None for i, k in enumerate(keys)]
    lost = None if any(how) else f"no column says when it was held (they are {', '.join(heads)[:300]})"
    calls, firms = {}, {}
    for n, r in enumerate(rows):
        c, at = {}, {"started": [], "created": []}
        for h, k, v in zip(how, keys, r):
            if k in at and v.strip():
                at[k].append((h, v))
            elif k and v.strip() and k not in c:
                c[k] = v
        if not (c or any(at.values())):
            continue
        c.update(dated(at["started"]) or dated(at["created"]) or ({"nodate": lost} if lost else {}))
        c["warn"] = ["ITS TRANSCRIPT IS CUT SHORT: it has 32,767 characters, all that a spreadsheet cell can hold in Excel, so the end of the call is missing. Get this one from the recorder"] * (len(c.get("transcript", "").encode("utf-16-le", "replace")) // 2 == 32767)
        said = " ".join(c.get("transcript", "").split())
        for k in ("transcript", "participants"):
            if c.get(k, "").strip()[:1] in ("[", "{"):
                try:
                    c[k] = loads(c[k])
                except ValueError:
                    pass  # said when that call is added, so the others still go in
        if isinstance(c.get("participants"), str):
            c["participants"] = [q.strip() for q in re.split(r"[;,\n]", c["participants"]) if q.strip()]
        c["title"] = c.get("title") or c.get("deal") or c.get("account")  # or every call in the file is called the same
        part = c.pop("part", "").strip()
        part = int(part) if re.fullmatch(r"[0-9]{1,4}", part) else None
        deal = {"name": c.get("deal"), "link": c.get("link"), "account": c.get("account")}
        if deal["name"] and deal["account"] and not deal["link"]:
            firms.setdefault(deal["name"], set()).add(deal["account"])
        same = calls.setdefault(c.get("id") or n, [])  # a call on two deals is in there twice; a meeting that repeats has one id for every week
        old = next((o for o in same if (o["said"], o["part"]) == (said, part) or not said or not o["said"]), None)
        if not old:
            old = dict(call=c, said=said, part=part, deals=[])
            same.append(old)
        elif said and not old["said"]:
            old.update(call=c, said=said, part=part)
        if deal["name"] and deal not in old["deals"]:
            old["deals"].append(deal)
    out = []
    for same in calls.values():
        days = {}
        for o in same:
            days.setdefault((o["call"].get("started") or "")[:10], []).append(o)
        for L in days.values():
            P = [o["part"] for o in L]
            if len(L) > 1 and None not in P and len(set(P)) == len(P):  # one call, in parts
                L.sort(key=lambda o: o["part"])
                c = dict(L[0]["call"], parts=[o["call"]["transcript"] for o in L], warn=[w for o in L for w in o["call"]["warn"]])
                P.sort()
                if P[0] > 1 or P[-1] - P[0] >= len(P):
                    c["warn"].append(f"A PART OF IT IS MISSING: only parts {', '.join(map(str, P))} are here")
                L = [dict(L[0], call=c, deals=[q for i, o in enumerate(L) for q in o["deals"] if not any(q in w["deals"] for w in L[:i])])]
            elif len(L) > 1 and L[0]["call"].get("id"):
                for o in L:
                    o["call"]["warn"].append("Another row has the same id and day, and other words. If they are parts of one call, forget these and add the parts with --join")
            for o in L:
                o["call"]["sheet"] = []
                for q in o["deals"]:
                    q = dict(q)
                    if not q["link"] and len(firms.get(q["name"], ())) > 1 and q["account"]:  # two customers, each with a "Renewal"
                        q["name"] += f" ({q['account']})"
                    elif q["link"] and any(w["name"] == q["name"] for w in o["call"]["sheet"]):  # two deals of one name
                        q["name"] += f" ({q['link']})"
                    if not any(w["name"] == q["name"] for w in o["call"]["sheet"]):
                        o["call"]["sheet"].append(q)
                out.append(o["call"])
    return [json.dumps(c, ensure_ascii=False) for c in out] or None


def dated(cells):
    """The day of a call from the cells of its row that say when it was, each with the habits of its column: {started} or {undated}."""
    clock, day, wrong = None, None, None
    for h, v in cells:
        if re.fullmatch(TIME, v.strip()):
            clock = clock or v.strip()
            continue
        got, bad = moment(v, **h)
        if got and (not day or len(day) == 10 < len(got) and got[:10] == day):
            day = got
        wrong = wrong or bad
    if day and clock and len(day) == 10:
        day = moment(f"{day} {clock}")[0] or day
    return {"started": day} if day else {"undated": wrong} if wrong else None


CALL_ID = {"callid", "conversationid", "conversationkey", "meetingid", "meetinguuid", "recordingid", "transcriptid"}
TITLED = {"calltitle", "meetingtitle", "callname", "meetingname"}
ON = {"calldate", "date", "meetingdate", "callstart", "callstarted", "callstarttime", "calldatetime", "started", "startedat", "meetingstarttime", "recordingstarttime"}  # not "start time": that is when the sentence began


def by_call(rows):
    """The calls in a list with one row to a sentence, or None if it doesn't say which call each is from."""
    col = lambda names: next((k for r in rows[:50] for k in r if squash(k) in names), None)
    i, name, on = col(CALL_ID), col(TITLED), col(ON)
    if not (i or name or on):
        return None
    how, days, out = habits([r.get(on) for r in rows]) if on else None, {}, {}
    for r in rows:
        v = r.get(on) if on else None
        if str(v) not in days:
            days[str(v)] = dated([(how, str(v))]) if v not in (None, "") else None
        when_ = days[str(v)] or {}
        c = out.setdefault((str(r.get(i or name)), (when_.get("started") or "")[:10] if i or name else ""), {"id": r.get(i), "title": r.get(name), "transcript": [], **when_})
        c["transcript"].append(r)
    return list(out.values())


SAID = re.compile(r"(?:full|raw|meeting|call)?_?(?:transcripts?|transcription|sentences|utterances)(?:_?(?:text|content|entries|items))?", re.I)
NOTED = re.compile(r".*(?:summary|summaries|overview|gist|outline|recap|action_?items|next_?steps|takeaways|key_?points|key_?topics|chapters|highlights|markdown_formatted|description|agenda|answer|brief|shorthand_bullet|insights)|(?:ai|enhanced|private|user|meeting)?_?notes(?:_(?:markdown|text))?", re.I)
NO_SPEECH = "this is a summary or notes, not what was said, so there is nothing to quote. Ask the recorder for the full transcript. If it gives none, this call can't be read"
PART = "this is only part of the answer: it says there is more. Fetch the rest"


def opened(raw, depth=0):
    """A connected tool's answer, out of the wrapping it was saved in: MCP's list of parts, one string, or a line of prose around JSON."""
    s = raw.strip().lstrip("\ufeff")
    if depth > 4 or not re.search(r"[{\[]", s[:4000]):
        return raw
    x = None
    if s[0] in "[{\"":
        try:
            x = loads(s)
        except ValueError:
            pass
    if x is None:
        return within(raw, s, depth)
    if isinstance(x, str):
        return opened(x, depth + 1)
    if isinstance(x, dict) and isinstance(x.get("result"), dict) and isinstance(x["result"].get("content"), list):
        x = x["result"]
    if isinstance(x, dict) and len(x) == 1 and isinstance(next(iter(x.values())), str) and next(iter(x)) in ("result", "output", "text", "content"):
        return opened(next(iter(x.values())), depth + 1)
    L = x.get("content") if isinstance(x, dict) else x
    if not (isinstance(L, list) and all(isinstance(p, dict) and p.get("type") in ("text", "image", "audio", "resource", "resource_link") and pick(p, WHO[:8] + START) is None for p in L) and (L or "isError" in x or "structuredContent" in x)):
        return raw
    T = [t for t in (p.get("text") if p["type"] == "text" else p["resource"].get("text") if isinstance(p.get("resource"), dict) else None for p in L) if isinstance(t, str) and t.strip()]
    if isinstance(x, dict) and x.get("isError"):
        raise ValueError("the recorder answered with an error, not a call: " + " ".join(" ".join(T).split())[:200])
    data, prose = [], []
    for t in [opened(t, depth + 1) for t in T]:
        try:
            q = loads(t)
            (data if isinstance(q, (dict, list)) else prose).append(q if isinstance(q, (dict, list)) else t)
        except ValueError:
            prose.append(t)
    text = "\n".join(prose) if not data else json.dumps(data[0] if len(data) == 1 and not prose else data + [{"text": "\n".join(prose)}] * bool(prose), ensure_ascii=False)
    whole = json.dumps(x["structuredContent"], ensure_ascii=False) if isinstance(x, dict) and x.get("structuredContent") else ""
    return whole if len(whole) > len(text) else text


def within(raw, s, depth):
    """The JSON in the middle of some prose, if that is what most of this is."""
    try:
        if s[0] == "{" and all(isinstance(loads(l), dict) for l in s.split("\n") if l.strip()):  # one object to a line
            return raw
    except ValueError:
        pass
    for i in sorted({s.find("{"), s.find("[")} - {-1}):
        try:
            x, n = json.JSONDecoder().raw_decode(s[i:])
        except (ValueError, RecursionError):
            continue
        around = s[:i] + "\n" + s[i + n:]
        if n > len(s) / 2 and isinstance(x, (dict, list)) and any(isinstance(q, (dict, list)) for q in (x.values() if isinstance(x, dict) else x)) and s[i + n:].lstrip()[:1] not in ("{", "["):
            if re.search(r"truncated|" + NEXT, around, re.I):
                raise ValueError(PART)
            return opened(s[i:i + n], depth + 1)
    return raw


# "next_offset: 40000", however it is written, but not when it is null
NEXT = r"\b(?:next_?(?:offset|cursor|page_?token)[\"']?\s*[:=]\s*[\"']?(?!null\b|none\b|0\b)\w|has_?more[\"']?\s*[:=]\s*true\b)"
PAGING = re.compile(r"^\W*(?:next_?(?:offset|cursor|page_?token)|has_?more|total_chunks)[\"']?\s*[:=].*$", re.I)


def unfinished(x):
    """Does this part of an answer say that another page follows?"""
    for p in [x] + [v for k, v in x.items() if isinstance(v, dict) and re.match(r"pag|meta|cursor", k, re.I)]:
        flag = [p[k] for k in ("hasMore", "has_more") if isinstance(p.get(k), bool)]
        if any(flag) or not flag and any(isinstance(p.get(k), (str, int)) and not isinstance(p[k], bool) and p[k] for k in ("nextPageToken", "next_page_token", "next_cursor", "nextCursor", "next_offset", "nextOffset")):
            return True
    return False


def listed(raw):
    """The calls in a recorder's list: [(id, title, day and time)], and whether more pages follow."""
    x = opened(raw)
    try:
        x = loads(x)
    except ValueError:
        raise ValueError("this list isn't JSON. Ask the recorder for JSON if it can, or name the calls: new fathom:123 fathom:124")

    def row(d):
        i = pick(d, ("recording_id", "recordingId", "meeting_uuid", "uuid", "id", "meeting_id", "meetingId", "transcript_id", "transcriptId", "conversation_id", "call_id", "callId", "fileId", "uri"))
        t = next((d[k] for k in ("title", "meeting_title", "topic", "name", "subject") if isinstance(d.get(k), str)), None)
        at = None
        for k in ("recording_start_time", "started", "start_time", "startTime", "meeting_start_time", "scheduled_start_time", "start", "date", "dateString", "created_at", "created", "createdTime"):
            v = d.get(k)
            at = at or moment(v, just_day=k.startswith("date"))[0]
        return (str(i), t or "", at) if isinstance(i, (str, int)) and not isinstance(i, bool) and (t or at) else None
    more, level, empty = False, [x], False
    for _ in range(6):  # the outermost list is the calls; what is further in is about them
        deep, found = [], []
        for v in level:
            if isinstance(v, dict):
                more = more or unfinished(v) or v.get("pagination_completion_reason", "all_results_returned") not in (None, "", "all_results_returned")
                deep += [q for q in v.values() if isinstance(q, (dict, list))]
            else:
                empty = empty or not v
                rows = [row(q) for q in v if isinstance(q, dict)]
                if any(rows):
                    found.append(rows)
                deep += [q for q in v if isinstance(q, (dict, list))]
        if found:
            dated = [R for R in found if any(r and r[2] for r in R)]
            R = [r for R in dated or found for r in R]
            if None in R:
                raise ValueError(f"{R.count(None)} of the calls in this list have no id that can be read. Name them instead: new fathom:123 fathom:124")
            return R, more
        level = deep
    if isinstance(x, dict) and row(x):
        return [row(x)], more
    if not empty:
        raise ValueError("no calls found in this. Name them instead: new fathom:123 fathom:124")
    return [], more


def several(raw):
    """The calls in one answer that holds more than one, each as its own text."""
    raw = opened(raw)
    s = raw.strip().lstrip("\ufeff")
    if s[:1] not in "[{":
        rows = table(s)
        got = by_call(rows) if rows else None
        return [json.dumps(c, ensure_ascii=False) for c in got] if got else sheet(s) or [raw]
    try:
        x = loads(s)
    except ValueError:
        try:
            x = [loads(l) for l in s.split("\n") if l.strip()]  # one object to a line
        except ValueError:
            return [raw]
    got = warehouse(x)
    if got:
        return got

    def inside(v, depth=0):  # does this hold the words of a call, further down?
        if depth > 6:
            return False
        if isinstance(v, list):
            return bool(rows_of(v)) or any(inside(q, depth + 1) for q in v[:50])
        return isinstance(v, dict) and any(inside(q, depth + 1) or isinstance(q, str) and SCRIPT.fullmatch(str(k)) and talk(q) for k, q in v.items())

    def look(v, depth=0):
        if depth > 5:
            return None
        if isinstance(v, list):
            if rows_of(v):
                got = by_call(rows_of(v)) or []
                return (v, got) if len({str(q["id"]) for q in got}) > 1 else None
            hold = [q for q in v if isinstance(q, dict) and inside(q)]
            if len(hold) > 1:
                return v, hold
        for q in v if isinstance(v, list) else v.values() if isinstance(v, dict) else ():
            got = look(q, depth + 1)
            if got:
                return got
    got = look(x)
    if not got:
        return [raw]
    about = {}  # what is said about each call elsewhere in the same answer: its title, day and people

    def meta(v, depth=0):
        if isinstance(v, dict):
            i = v.get("id") or v.get("callId") or (v.get("metaData") or {}).get("id") if isinstance(v.get("metaData") or {}, dict) else None
            if i is not None and not inside(v) and not isinstance(pick(v, TEXT), str):
                about.setdefault(str(i), []).append(v)
        if depth < 6:
            for q in v.values() if isinstance(v, dict) else v if isinstance(v, list) else ():
                meta(q, depth + 1)
    meta(x)
    return [json.dumps([q] + about.get(str(q.get("callId") or q.get("id")), []), ensure_ascii=False) for q in got[1]]


def warehouse(x):
    """The calls in a database's rows written as JSON, where the names of the columns are its own, or None."""
    while isinstance(x, dict) and len(x) < 4 and any(isinstance(v, list) for v in x.values()):
        x = next(v for v in x.values() if isinstance(v, list))
    if not isinstance(x, list) or not x or not all(isinstance(r, dict) for r in x):
        return None
    heads = list(dict.fromkeys(k for r in x for k in r))
    keys = [column(h) for h in heads]
    if "transcript" not in keys or "id" not in keys or not ("deal" in keys or "started" in keys and not {"started", "start_time", "date"} & set(heads)):
        return None
    if rows_of(x) and not any(talk(v) or v.strip()[:1] in ("[", "{") for r in x[:50] for h, v in r.items() if column(h) == "transcript" and isinstance(v, str)):
        return None  # a sentence to a row
    return filed(heads, [["" if r.get(h) is None else r[h] if isinstance(r[h], str) else json.dumps(r[h], ensure_ascii=False) for h in heads] for r in x])


SCRIPT = re.compile(r"(?:full|raw|call|meeting)?_?transcript(?:ion)?(?:_?(?:text|content))?", re.I)
# what recorders and people write about a call, next to its transcript
ABOUT = re.compile(r".*(?:summary|summaries|overview|notes|chapters|highlights|moments|action_?items|next_?steps|outline|comments|insights|key_?points|takeaways|recap|gist|questions|feedback|description|agenda)", re.I)


def talk(s):
    """Do two people speak in this, or one of them twice?"""
    return len(re.findall(r"(?:^|\n)[^:\n]{1,60}:\s|(?:^|\s)(?:Me|Them|Speaker \w+):\s|\d:\d\d", s[:20000])) > 1


def only_speech(x):
    """Where a call has its transcript, what was written about it is left out: nobody said that."""
    def has(v, depth=0):
        if depth > 8 or not isinstance(v, (dict, list)):
            return False
        if isinstance(v, dict):
            return any(SCRIPT.fullmatch(str(k)) and (q.strip() if isinstance(q, str) else any(isinstance(w, list) and rows_of(w) for w in q.values()) if isinstance(q, dict) else q) or has(q, depth + 1) for k, q in v.items())
        return any(has(q, depth + 1) for q in v[:50])

    def cut(v, depth=0):
        if depth > 8:
            return v
        if isinstance(v, dict):
            return {k: q if SCRIPT.fullmatch(str(k)) and not isinstance(q, dict) else cut(q, depth + 1) for k, q in v.items() if not ABOUT.fullmatch(str(k))}
        return [cut(q, depth + 1) for q in v] if isinstance(v, list) else v
    return cut(x) if has(x) else x


def gather(raw, title=None):
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").replace("\u2028", "\n").replace("\u00a0", " ")
    call = {"title": title, "start": None, "people": [], "turns": []}
    s = raw.strip()
    if s[:1] in "[{":
        data = None
        try:
            data = loads(s)
        except ValueError:
            try:  # one object to a line
                data = [loads(l) for l in s.split("\n") if l.strip()]
            except ValueError:
                if s[0] == "{" or re.match(r"\[\s*[\[{](?!@?\d+:\d)", s):
                    raise ValueError("this JSON is cut short or damaged. Fetch it again")
        if data is not None:
            from_json(data, call)
            return call
    if re.match(r"\s*<(!doctype|html|\?xml)", s, re.I):
        raise ValueError("this is a web page, not a transcript. Copy the transcript's text out of it")
    rows = table(s)
    s, raw = (re.sub(r"[ \t]{40,}", "    ", q) for q in (s, raw))  # a line with 20,000 spaces in it took minutes
    if rows:
        from_json(rows, call)
    elif re.search(rf"^\s*{TIME}\s*-->\s*{TIME}", s, re.M):
        cues(s, call)
    else:
        call["more"] = bool(re.search(NEXT, s[:2000] + "\n" + s[-2000:], re.I))
        call["text"] = "\n".join(l for l in raw.split("\n") if not PAGING.match(l))
        lines(call["text"].strip(), call)
    return call


def table(s):
    """A spreadsheet of who said what, or None."""
    head = s.split("\n", 1)[0].lower()
    for d in ",\t;":
        H = [h.strip().strip('"') for h in head.split(d)]
        names = {"speaker": "speaker", "speaker name": "speaker", "speaker_name": "speaker", "name": "speaker", "text": "text", "sentence": "text", "transcript": "text", "content": "text", "start": "start", "start time": "start", "start_time": "start", "timestamp": "start", "time": "start", "end": "end", "end time": "end", "end_time": "end"}
        keys = [names.get(h, h) for h in H]
        if "speaker" in keys and "text" in keys:
            R = list(csv.reader(io.StringIO(s), delimiter=d))[1:]
            if "name" in H and "transcript" in H:  # a name and a whole call to a row, not a speaker and a sentence
                C = [r[H.index("transcript")] for r in R if len(r) > H.index("transcript")]
                if sum(talk(c) or c.strip()[:1] in ("[", "{") for c in C) * 2 >= max(1, len(C)):
                    return None
            return [dict(zip(keys, r)) for r in R if len(r) >= 2]
    return None


VOICE = ("speaker_name", "speakerName", "speaker", "speaker_label", "speakerId", "speaker_id")


def rows_of(x):
    """The things said in this list, one row for each, or nothing if it isn't that kind of list."""
    rows = [r for r in x if isinstance(r, dict)]
    if len(rows) > 1 and all(isinstance(r.get("transcript"), str) and pick(r, VOICE) is not None and not isinstance(pick(r, TEXT[:-2]), str) for r in rows) and not any(talk(r["transcript"]) or any(k in r for k in ("date", "title", "started", "call_id", "meeting_id")) for r in rows):  # Deepgram, MeetGeek, Avoma: what one voice said is its "transcript"
        return [dict(r, text=r["transcript"], start=r["timestamps"][0] if pick(r, START) is None and isinstance(r.get("timestamps"), list) and r["timestamps"] else pick(r, START)) for r in rows]
    if len(rows) > 1 and all(isinstance(r.get("word"), str) and pick(r, VOICE) is not None and pick(r, START) is not None for r in rows):  # a voice on every word
        got = []
        for r in rows:
            w, v = pick(r, ("punctuated_word", "word")), pick(r, VOICE)
            if got and got[-1]["speaker"] == v:
                got[-1]["text"] += " " + w
                got[-1]["end"] = pick(r, END)
            else:
                got.append({"speaker": v, "text": w, "start": pick(r, START), "end": pick(r, END)})
        return got
    if rows and all("sentences" in r and "speakerId" in r for r in rows):  # Gong: monologues of sentences, in milliseconds
        return [dict(q, speakerId=r.get("speakerId"), start=(q.get("start") or 0) / 1000, end=(q.get("end") or 0) / 1000) for r in rows for q in r["sentences"] or [] if isinstance(q, dict)]
    if rows and all(isinstance(r.get("sentences"), list) and pick(r, WHO) is not None for r in rows):
        return [dict(q, speaker=pick(r, WHO)) for r in rows for q in r["sentences"] if isinstance(q, dict) and isinstance(pick(q, TEXT), str)]
    if rows and all(isinstance(r.get("words"), list) and pick(r, WHO) is not None and not isinstance(pick(r, TEXT[:-2]), str) for r in rows):  # one voice at a time, word by word
        got = []
        for r in rows:
            w = [q for q in r["words"] if isinstance(q, dict) and isinstance(pick(q, ("text", "word", "punctuated_word")), str)]
            if w:
                got.append({"speaker": pick(r, WHO), "text": " ".join(pick(q, ("punctuated_word", "text", "word")) for q in w), "start": pick(w[0], START), "end": pick(w[-1], END)})
        return got
    rows = [dict(r, speaker=r["users"][0].get("username")) if pick(r, WHO) is None and isinstance(r.get("users"), list) and r["users"] and isinstance(r["users"][0], dict) else r for r in rows]  # Zoom's timeline
    return [r for r in rows if isinstance(pick(r, TEXT), str) and (pick(r, WHO) is not None or pick(r, START) is not None) and r.get("type") != "text"]


def from_json(data, call):
    if isinstance(data, dict) and isinstance(data.get("sheet"), list):  # a row of ours, see sheet()
        if not data.get("transcript"):
            raise ValueError(f"\"{data.get('title') or data.get('id')}\" has no transcript in its row")
        call["crm"] = [d for d in data["sheet"] if isinstance(d, dict) and d.get("name")]
        if data.get("parts"):
            got = [gather(p if isinstance(p, str) else json.dumps(p, ensure_ascii=False)) for p in data["parts"]]
            for c in got[1:]:
                follow(got[0], c)
            data = dict(data, parts=None, transcript=[{"speaker": x["who"] or "Unknown", "text": x["text"], "start": x["t"], "end": x["end"]} for x in got[0]["turns"]])
    data = only_speech(data)
    if isinstance(data, dict) and isinstance(data.get("error") or data.get("errors"), (str, dict, list)) and not any(isinstance(data.get(k), (dict, list)) for k in ("data", "transcript", "result")):
        raise ValueError("the recorder answered with an error, not a call: " + str(data.get("error") or data["errors"])[:200])
    best, meta, size, strings, lacking = [], [], 0, [], False

    def walk(x, depth=0, kind=None):  # kind: True inside a transcript, False inside a summary, None elsewhere
        nonlocal best, size, lacking
        if depth > 12:
            return
        if isinstance(x, dict):
            meta.append(x)
            for k, v in x.items():
                K = True if SAID.fullmatch(str(k)) else False if NOTED.fullmatch(str(k)) else kind
                lacking = lacking or K is True and k != "transcripts" and v in (None, "", [], {})
                if isinstance(v, list) and len(v) > 1 and (K or re.fullmatch("chunks|pages|parts", str(k))):  # a transcript in pieces
                    T = [q if isinstance(q, str) else pick(q, TEXT) if isinstance(q, dict) and pick(q, WHO) is None and pick(q, START) is None else None for q in v]
                    if all(isinstance(q, str) for q in T):
                        strings.append((K, "\n".join(T)))
                if isinstance(v, str):
                    strings.append((None if K and kind and k not in TEXT else K, v))
                walk(v, depth + 1, K)
        elif isinstance(x, list):
            strings.extend((kind, v) for v in x if isinstance(v, str))
            got = rows_of(x) if kind is not False else []
            n = sum(len(pick(r, TEXT) or "") for r in got)
            if n > size:
                best, size = got, n
            for v in x:
                walk(v, depth + 1, kind)

    walk(data)
    ids, taken, two, rows = {}, {}, set(), {id(b) for b in best}
    for d in meta:
        call["title"] = call["title"] or (d.get("title") if isinstance(d.get("title"), str) else None) or next((d[k] for k in ("meeting_title", "topic", "meetingTitle", "subject") if isinstance(d.get(k), str) and "sentences" not in d and id(d) not in rows), None)
        if "sheet" in d and d.get("nodate"):
            call["nodate"] = d["nodate"]
        for w in d["warn"] if isinstance(d.get("warn"), list) and "sheet" in d else ():
            call.setdefault("warn", []).append(w)
        if d.get("undated") and isinstance(d["undated"], str) and ("sheet" in d or "transcript" in d):
            call["undated"] = d["undated"]
        for k in ("recording_start_time", "started", "scheduled_start_time", "start_time", "meeting_start", "date", "dateString"):
            if not call["start"] and id(d) not in rows:
                call["start"], bad = moment(d.get(k), just_day=k.startswith("date"))
                if bad and (d is meta[0] or re.search(r"20\d\d|\d[/.-]\d", str(d[k]))):
                    call["undated"] = call.get("undated") or bad
        for k in ("parties", "calendar_invitees", "attendees", "meeting_attendees", "participants", "invitees", "people", "speakers"):
            P = d.get(k) if isinstance(d.get(k), list) else []
            for p in [q.strip() for p in P if isinstance(p, str) for q in p.split(",")] + [p for p in P if not isinstance(p, str)]:
                n, e = person(p)
                if isinstance(p, str) and "@" in p:
                    n, e = "", p
                if not (n or e):
                    continue
                side = None
                if isinstance(p, dict):
                    a = str(p.get("affiliation") or "").lower()
                    side = "us" if a in ("internal", "company") or p.get("is_external") is False or p.get("is_rep") is True else "them" if a in ("external", "non_company") or p.get("is_external") is True or p.get("is_rep") is False else None
                    mine = [str(p[q]) for q in ("speakerId", "speaker_id", "id") if p.get(q) is not None]
                    was = taken.setdefault(n.lower(), (mine, side, e))
                    if mine and was[0] and not set(mine) & set(was[0]) and (side and was[1] and side != was[1] or e and was[2] and str(e).split("@")[-1].lower() != str(was[2]).split("@")[-1].lower()):
                        n += " (2)"  # one name, two people: a colleague and a buyer
                        two.update(mine)
                    for q in mine:
                        ids[q] = n
                call["people"].append({"name": n or e, "email": e, "side": side})
    for d in meta:  # when it was written down, if nothing says when it was held
        for k in ("created_at", "created"):
            if not call["start"] and not call.get("undated") and id(d) not in rows:
                call["start"] = moment(d.get(k))[0]

    def more(x, depth=0):  # a page of the transcript, with another to come
        if isinstance(x, dict) and any(isinstance(v, list) and rows_of(v) or isinstance(v, str) and (len(v) > 200 or SAID.fullmatch(str(k))) for k, v in x.items()) and unfinished(x):
            return True
        return depth < 8 and any(more(v, depth + 1) for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()) if isinstance(v, (dict, list)))
    call["more"] = more(data)
    if not best:
        # a tool's answer often holds the transcript as one string
        longest = {k: max((v for q, v in strings if q is k), key=len, default="") for k in (True, None, False)}
        text = longest[True] if longest[True].strip() else ""  # with the space at its end: the next page may go on in the middle of a word
        if not text:  # people paste a whole transcript into a field for notes, or it comes under a name of no use
            text = next((v for v in (longest[None], longest[False]) if len(v) > 40 and talks(v)), "")
            longest[True] = text
        if not text and lacking:
            raise ValueError("the recorder has no transcript for this call, or not yet. Try again later")
        text = text or longest[None]
        if len(text) > 40 or longest[True]:
            got = gather(text, call["title"])
        if not longest[True].strip() and len(longest[False]) > len(text) and (len(text) <= 40 or len({t["who"] for t in got["turns"]}) < 2):
            raise ValueError(NO_SPEECH)
        if len(text) > 40 or longest[True]:
            call["turns"], call["more"] = got["turns"], call["more"] or got.get("more")
            call["title"], call["start"] = call["title"] or got["title"], call["start"] or got["start"]
            call["people"] += [p for p in got["people"] if p["name"] not in [q["name"] for q in call["people"]]]
            if got.get("warn"):
                call["warn"] = (call.get("warn") or []) + got["warn"]
            call["undated"] = call.get("undated") or got.get("undated")
            for k in ("text", "say"):
                if k in got:
                    call[k] = got[k]
        return
    for r in best:
        n, e = person(pick(r, WHO))
        n, v = ids.get(n, n), pick(r, WHO)
        if two:  # the name alone doesn't say which of them this is
            n = next((ids[str(q)] for q in (pick(r, ("speakerId", "speaker_id")), v.get("id") if isinstance(v, dict) else None) if str(q) in two), n)
        a = str(v.get("attribution") or "").lower() if isinstance(v, dict) else ""
        if a in ("me", "them"):
            n = n if v.get("name") or v.get("diarization_label") else a.capitalize()
            if v.get("name"):
                call["people"].append({"name": n, "email": e, "side": "us" if a == "me" else None})
        if e and not any(p.get("email") == e for p in call["people"]):
            call["people"].append({"name": n, "email": e, "side": None})
        a, wall = secs(pick(r, START))
        b, _ = secs(pick(r, END))
        call["turns"].append({"t": a, "end": b, "who": n, "text": pick(r, TEXT), "wall": wall})


def cues(s, call):
    s = re.sub(rf"\n(?=[^\n\d]{{0,200}}\d)[\w./-]{{1,200}}[ \t]*\n(?=\s*{TIME}\s*-->)", "\n\n", s)  # the numbers between captions
    C = list(re.finditer(rf"({TIME})\s*-->\s*({TIME})[^\n]*\n(.*?)(?=\n\s*\n|\n[^\n]*-->|\Z)", s, re.S))
    tops = [m[3].strip().split("\n", 1) for m in C]
    named = bool(tops) and "<v" not in s and sum(len(q) == 2 and surely(q[0]) for q in tops) > .7 * len(tops) and (len({q[0] for q in tops}) < len(tops) or len(tops) < 4)
    NAME = re.compile(r"\s*(?:-\s*)?([^:\n]{1,80}):\s+(.*)", re.S)
    front = [NAME.match(re.sub(r"<[^>]*>", "", p)) for m in C if not named and "<v" not in m[3] for p in captions(m[3])]
    known, odd = speakers([(q[1].strip(), q[2]) for q in front if q], len(front))
    if front and sum(map(bool, front)) >= .8 * len(front):  # every caption opens with a name
        more = {q[1].strip() for q in front if q and name_like(q[1]) and maybe(q[1])}
        known, odd = known | more, {k: v for k, v in odd.items() if k not in more}
    unsure(call, list(odd.values()))
    for m, top in zip(C, tops):
        body = m[3]
        if named and len(top) == 2 and maybe(top[0]):
            call["turns"].append({"t": secs(m[1])[0], "end": secs(m[2])[0], "who": top[0].strip(), "text": " ".join(top[1].split())})
            continue
        v = list(re.finditer(r"<v(?:\.[^ >]{0,80})?\s+([^>\n]{1,120})>(.*?)(?=<v[ .]|\Z)", body, re.S))
        parts = [(x[1], x[2]) for x in v] or [(None, x) for x in captions(body, known)]
        t0, t1 = secs(m[1])[0], secs(m[2])[0]
        long = sum(len(x) for _, x in parts) or 1
        for who, text in parts:
            text = re.sub(r"<[^>]*>", "", text)
            text = " ".join(q for q in text.split("\n") if q.strip())
            if not who:
                q = NAME.match(text)
                if q and q[1].strip() in known:
                    who, text = q[1].strip(), q[2]
            elif re.fullmatch(r"[^,()]+, [^,()]+( \(.*\))?", who.strip()):  # Teams: "Ortiz, Sam (Acme)"
                a, z = re.sub(r"\s*\(.*\)$", "", who.strip()).split(", ")
                who = f"{z} {a}"
            end = t1 if len(parts) == 1 or v else t0 + (t1 - t0) * min(1, len(text) / long)  # two people in one caption share its time
            call["turns"].append({"t": t0, "end": end, "who": who or "", "text": text})
            t0 = t0 if v else end


def captions(body, known=None):
    """What each person says in one caption: two of them can share it, a line each."""
    L = body.split("\n")
    if len(L) < 2:
        return [body]
    out = []
    for l in L:
        q = re.match(r"\s*(-\s*)?(?:([^:\n]{1,80}):\s)?", l)
        if out and not (q[2] and (q[1] if known is None else q[2].strip() in known)):
            out[-1] += "\n" + l
        else:
            out.append(l)
    return out


def name_like(s):
    s = s.strip()
    return bool(s) and len(s) <= 50 and len(s.split()) <= 6 and not re.search(r"[.!?;,]$|https?|^\d+$|\b20\d\d\b", s) and (s.split()[0] != s.split()[0].lower() or s.lower() in OURS | THEIRS or not s[0].isascii())  # iPhone too


NOT_NAMES = set("note notes action actions agenda answer attendees summary question update topic example important warning ps re fyi todo date time title subject transcript duration location participants host invited recording http https call meeting next step steps option price total step decision link source from to cc".split())


def person_like(s):
    """Does this look like somebody's name, seen only once?"""
    W = s.strip().split()
    return name_like(s) and len(W) <= 5 and W[0].lower() not in NOT_NAMES and all(w[0].isupper() or w[0] in "('\"" or w.isdigit() or not w[0].isascii() or w.lower() in ("de", "da", "del", "van", "von", "der", "den", "la", "le", "bin", "al", "el", "di") for w in W)


CONTACT = re.compile(r"[^\s@]+@[^\s@]+\.\w+|(?=(?:\D*\d){7})\+?[\d ().-]{7,24}")
undot = lambda s: re.sub(r"\b(\w|Jr|Sr|Inc|Ltd|Esq|Co|Ph\.D)\.$", r"\1", s.strip(), flags=re.I)  # the full stop of "Priya N." ends no sentence


OPENERS = set("so and but then maybe let's yes no ok okay yeah well at by until from today tomorrow everyone first second third monday tuesday wednesday thursday friday saturday sunday".split())  # "Thursday 3:00", "Yes: exactly"


@functools.lru_cache(4096)
def surely(s):
    """A name by its shape alone, also "Priya N.", "Robert Hale Jr.", "Dana | Hartley", a phone number or an address."""
    s = undot(s)
    W = re.split(r"\s*[|/·&•]\s*|\s+", s)
    if all(w.lower().strip(",") in OPENERS for w in W):
        return False
    return bool(CONTACT.fullmatch(s)) or person_like(" ".join(w for w in W if w)) or 5 < len(W) <= 10 and len(s) <= 80 and W[0].lower() not in NOT_NAMES and not re.search(r"[.!?;,]$|https?", s) and all(w[:1].isupper() for w in W)


@functools.lru_cache(4096)
def maybe(s):
    """Can this be what a recorder calls somebody? "2nd floor room", "dana reyes", but not the front of a sentence."""
    s = undot(s)
    W = s.split()
    return bool(W) and len(s) <= 80 and len(W) <= 10 and not re.search(r"[.!?;,]$|https?:|\b20\d\d\b", s) and any(ch.isalpha() for ch in s)


def speakers(P, n):
    """Who speaks, from every (name, words) that opens a line of "Name: words", out of n lines. And the names that were left out though they stand where the others do."""
    seen, first = {}, {}
    for k, w in P:
        seen[k] = seen.get(k, 0) + 1
        first.setdefault(k, w.strip())
    role = {k for k in seen if k.lower() in OURS | THEIRS}
    fit = {k for k, v in seen.items() if k.lower() not in NOT_NAMES | OPENERS and (name_like(k) and (v > 1 or person_like(k)) or surely(k) and len(k.split()) < 6)}
    fit |= {k for k in role if seen[k] > 1 or len(role) > 1 and first[k] not in seen and not person_like(first[k])}  # Host: and Guest:, but not "Host: Sam Ortiz" in a heading
    fit -= {k for k in role if seen[k] == 1 and first[k] in seen}
    every = sum(seen[k] for k in fit) + sum(v for k, v in seen.items() if k not in fit and v > 1 and maybe(k)) >= .8 * n  # a turn to a line, each with its name in front
    odd = {}
    for k, v in seen.items() if every else ():
        if k not in fit and k.split()[0].lower() not in NOT_NAMES:
            if maybe(k) and (surely(k) or v > 1 and len(k.split()) <= 6):
                fit.add(k)
            elif len(k.split()) <= 6 and not re.search(r"\d$|https?$", k):
                odd[k] = f"{k}: {first[k]}"
    return fit, odd


def unsure(call, L):
    """Says which lines may have been somebody's name."""
    if L:
        call.setdefault("warn", []).append(f"{len(L)} line{'s' * (len(L) != 1)} may name a speaker, but {'were' if len(L) != 1 else 'was'} read as part of what the one before said: " + "; ".join('"' + " ".join(l.split())[:80] + '"' for l in L[:4]) + ("; and more" if len(L) > 4 else "") + ". If so, write that name the way the others are written, and add it again with --replace")


EXTRA = re.compile(r"Transcribed by https?://otter\.ai.*|.{0,60} (?:started|stopped) transcription|Meeting ended after .*|This editable transcript was computer generated.*|View original transcript.*|VIEW RECORDING.*|-{3,}|={3,}", re.I)


# what Fathom writes in between, in its own words: nobody on the call said this, though the talk can go on after the link
ADDED = re.compile(r"^\s*\**[A-Z][A-Z ]{3,30}: .*?-\s*(?:WATCH: \S+|\[WATCH\]\([^)\s]*\))\**")
# Fathom as Markdown: [@0:15](https://...) - **Dana Reyes (Hartley)**
MARKDOWN = re.compile(rf"^\s*\[@?({TIME})\]\(\S*\)\s*-\s*\**([^*]{{1,120}}?)\**\s*$")


# what a mail that brought the transcript has under it. Only after the last turn, and only as a paragraph of its own
FOOT = re.compile(r"\s*(?:you(?:'re| are)? (?:received|receiving|got) this (?:e-?mail|message|because)|this (?:e-?mail|message) was sent (?:to|by|from)|unsubscribe\b|sent from my \w+|(?:manage|update) (?:your )?(?:e-?mail )?(?:preferences|notifications?)\b|view (?:this )?(?:e-?mail )?in (?:your )?browser)", re.I)


CLOCK = re.compile(rf"([\[(]?)({TIME})(?:\s*(?:-->|-|–|to)\s*{TIME})?[\])]?")


def stands(l):
    """A line that is laid out as a speaker's, whatever the name looks like: (the layout, seconds, name, what the brackets after it say, words), or None."""
    l = l.strip().lstrip("@")
    m = next(CLOCK.finditer(l[:140]), None)
    if not m:
        return None
    if m.start():
        name, rest = l[:m.start()], l[m.end():]
        q = re.match(r"\s*\**\s*(?::(?!\d)\s*\**\s*(.*))?$", rest)
        gap, words_ = re.search(r"[\s|,–-]*$", name)[0], q and q[1]
    else:
        q = re.match(r"([\s|–-]*)([^:\n]{1,80}?)\s*(?::(?!\d)\s*\**\s*(.*))?$", l[m.end():])
        gap, name, words_ = (q[1], q[2], q[3]) if q else ("", "", None)
    name = name.strip(" \t|,–-*")
    if not q or not name or ":" in name:
        return None
    if name[0] == "[" and name[-1] == "]":
        name = name[1:-1]
    name = re.sub(r"\s*\((?:she|he|they|her|him|them)\b[^()]*\)", "", name, flags=re.I)
    label = ""
    while True:
        b = re.fullmatch(r"(.*?\S)\s*[(\[]([^()\[\]]{1,60})[)\]]", name)
        if not b:
            break
        name, label = b[1], b[2]
    return (bool(m.start()), words_ is None, m[1], "\t" in gap, len(gap) > 1, m[2][-1:] in "mM"), secs(m[2])[0], name.strip(), label, words_ or ""


def settle(L, marked):
    """Which lines of a file with times in it say who speaks. A name is one by its shape, or because it stands where names stand here and comes back, or fits in between. Returns the marks, and the lines that were left as speech."""
    S = [stands(l) if hit or re.search(r"\d:\d\d", l.lstrip()[:140]) else None for l, hit in zip(L, marked)]
    follows, nxt = [False] * len(L), None
    for i in range(len(L) - 1, -1, -1):  # do words come after it?
        follows[i] = nxt is not None and not S[nxt]
        nxt = i if L[i].strip() else nxt
    ok = [q and (surely(q[2]) or q[2].lower() in OURS | THEIRS) for q in S]
    seen, lay = {}, {}
    for i, q in enumerate(S):
        if q and (not q[0][1] or follows[i]) and (ok[i] or maybe(q[2])):
            seen[q[0], q[2]] = seen.get((q[0], q[2]), 0) + 1
    for i, q in enumerate(S):
        if q and (ok[i] or seen.get((q[0], q[2]), 0) > 1):
            lay[q[0]] = lay.get(q[0], 0) + 1
    lay = {k for k, v in lay.items() if v > 1 and v * 5 >= max(lay.values())}
    if not lay:
        return marked, []
    again = [bool(q) and q[0] in lay and seen.get((q[0], q[2]), 0) > 1 for q in S]
    base = [i for i, q in enumerate(S) if again[i]] or [i for i, q in enumerate(S) if q and ok[i]]
    gap = lambda i: i == 0 or not L[i - 1].strip()
    spaced = all(gap(i) for i in base)
    firm = {}
    for i, q in enumerate(S):  # two people of one first name, told apart by what is in the brackets
        if q and q[3] and q[3].lower() not in ("host", "co-host", "guest", "external", "internal", "unverified", "you", "me", "muted"):
            firm.setdefault(q[2], set()).add(q[3])
    out, odd, at = [], [], 0
    for i, (l, hit, q) in enumerate(zip(L, marked, S)):
        while at < len(base) and base[at] < i:
            at += 1
        if not q:
            out.append(hit)
            continue
        take = again[i] and (hit or maybe(q[2]) or ok[i])
        if not take and (hit or q[0] in lay):
            before = S[base[at - 1]][1] if at else None
            k = at + (at < len(base) and base[at] == i)
            after = S[base[k]][1] if k < len(base) else None
            t = q[1]  # does its time fit between the names around it?
            fits = (before is None or t >= before - 60 or q[0][-1] and before - t > 43200) and (after is None or t <= after + 60 or q[0][-1] and t - after > 43200) or before is not None and after is not None and after < before
            take = fits and (ok[i] or q[0] in lay and maybe(q[2]) and (not q[0][1] or follows[i] and gap(i) >= spaced))
        if take:
            n = f"{q[2]} ({q[3]})" if len(firm.get(q[2], ())) > 1 and q[3] else q[2]
            out.append((q[1], n, q[4]))
        else:
            out.append(None)
            if at and (surely(q[2]) or maybe(q[2])) and (not q[0][1] or follows[i]):
                odd.append(l)
    return out, odd


# the time as a link, [0:15](https://...), before or after the name; and with the day in it: [2026-12-21T15:00:10-05:00]
LINKED = re.compile(rf"^([^:\[\]()\n]{{0,60}})\[{{1,2}}@?({TIME})\]{{1,2}}\(https?://[^\s)]*\)")
DATED = re.compile(r"^(\s*)\[\d{4}-\d\d-\d\d[T ](\d\d:\d\d(?::\d\d)?)[^\]\n]{0,12}\]")


# headings that recorders and Google's notes put over what they wrote themselves. "Next steps?" is somebody talking
HEADING = re.compile(r"^[\W_]*(?:(?:meeting |call |ai |executive |quick |full )?(?:summary|notes|overview|recap)|key (?:points|takeaways|topics)|takeaways|action items|(?:suggested )?next steps|meeting purpose|topics(?: discussed)?|details|decisions|outline)[\s*_#:]*$", re.I)
SPOKEN = re.compile(r"^[\W_]*(?:full |meeting )?transcript(?:ion)?[\s*_#:]*$", re.I)


def starts_a_turn(s):
    l = s.lstrip().split("\n", 1)[0]
    m = re.match(rf"\s*(?:[-*•]\s*)?\**[\[(]?({TIME})?[^:\n]{{0,60}}?", l)
    n = re.match(r"\**([^:\n*]{1,50}?)\**\s*:\s", l)
    return bool(m[1] or n and (name_like(n[1])))


def heads_itself(s):
    """Is this a document of its own, with a heading or a day over it, and not the rest of a page?"""
    for l in [l for l in s.split("\n") if l.strip()][:8]:
        if starts_a_turn(l):
            return False
        if SPOKEN.match(l) or HEADING.match(l) or date_in(l, year_needed=True):
            return True
    return False


def returns(who):
    """How often somebody speaks again after somebody else: people talking do, a list of who does what hardly."""
    return sum(w != who[i] and w in who[:i] for i, w in enumerate(who[1:]))


def talks(s):
    try:
        return returns([x["who"] for x in gather(s)["turns"]]) > 1
    except ValueError:
        return False


HEAD = re.compile(rf"^\s*@?[\[(]?{TIME}[\])]?\s*[-–|]?\s*\S[^:\n]{{0,60}}$|^\s*\S[^:\n]{{0,60}}[-–|,\s]\s*[\[(]?{TIME}[\])]?\s*$")


def headed(L, i, rx=HEADING):
    """Is line i a heading, and not a word that somebody said?"""
    if not rx.match(L[i]):
        return False
    before = next((l for l in reversed(L[:i]) if l.strip()), None)
    return before is None or not HEAD.match(before) and (not L[i - 1].strip() or bool(re.match(r"\s*(#|\*\*|[^\w\s\x00-\x7f])", L[i])))


STAMP = rf"(?:{TIME}|(?:\d{{1,2}}h ?)?\d{{1,3}}m ?\d{{1,2}}s)"
BARE = rf"(?:[\[(]({STAMP})(?:\s*(?:-->|-|–|to)\s*{STAMP})?[\])]|({STAMP}))"  # a range only in brackets: "0:20 - 10:30 on Monday?" is a time and what was said
AFTER = r"(?:\s*\|\s*|\s+[-–—]\s+)"  # what stands between a name and the words, where it isn't a colon or a tab
NAMED = r"([^\t|:\[\]]{1,60}?)"
WHOLE = [(re.compile(rx), k) for rx, k in (  # a turn to a line, and in which order: t for the time, n for the name
    (rf"{BARE}\t+([^\t:]{{1,60}}?)\t+(\S.*)", "tn"), (rf"([^\t:]{{1,60}}?)\t+{BARE}\t+(\S.*)", "nt"),
    (rf"{BARE}(?:{AFTER}|\s+){NAMED}(?:{AFTER}|\s*:\s+)(\S.*)", "tn"), (rf"{NAMED}(?:{AFTER}{BARE}{AFTER}|\s*:\s*{BARE}\s+)(\S.*)", "nt"),
    (rf"{NAMED}\s*[\[(]({STAMP})[\])](?:\s*[-–—|])?\s+(\S.*)", "nt"),
    (r"([^\t:]{1,60}?)\t+(\S.*)", "n"), (rf"{NAMED}(?:\s*\|\s*|\s*:\s+)(\S.*)", "n"), (r"\[([^\[\]\t:]{1,60})\]\s+(\S.*)", "n"))]
OVER = [(re.compile(rx), k) for rx, k in ((rf"{NAMED}\s*[-–|,]?\s*{BARE}", "nt"), (rf"{BARE}\s*[-–|,]?\s*{NAMED}", "tn"))]  # a line that says who, over the words
TOPICAL = set("monday tuesday wednesday thursday friday saturday sunday mon tue wed thu fri sat sun overview introduction intro pricing budget setup timeline risks risk decision decisions requirements feedback pros cons".split())  # these come back too, over a plan or a summary
TITLES = set("speaker speakers name who person participant time timestamp start text words transcript said sentence".split())
LISTS = re.compile(r"(?:owners?|assignees?|assigned to|tasks?|action items?|actions?|due(?: date)?|status|agenda|priority|to.?dos?|what|when|(?:next )?steps?|follow.?ups?|notes?|comments?|summary|topics?|sessions?|presenters?|reps?|stages?|deals?|features?|deadline)", re.I)  # over a plan or a list of who does what
SPEECH = re.compile(r"[?？؟¿]|\b(?:i|im|ill|id|ive|we|were|well|weve|you|youre|your|me|my|our|us|yeah|yes|yep|no|ok|okay|thanks|thank|hi|hello|hey|sure|right|great|lets)\b", re.I)


def talked(said):
    """Are these the words of people talking, and not a plan, a log or what somebody wrote about each of them?"""
    said = [re.sub(r"['’]", "", x) for x in said if x.strip()]
    english = len(re.findall(r"\b(?:the|and|to|of|is|for|a|in|it|that|with)\b", " ".join(said), re.I)) * 25 > sum(map(words, said))
    if sum(bool(SPEECH.search(x)) for x in said) < (.3 * len(said) if english else 1 if not CJK_SAID.search("".join(said)) else 0):
        return False
    return sum(bool(re.match(r"(?:wants|asked|asks|will|sent|shared|called|booked|said|says|needs)\b", x, re.I)) for x in said) <= .3 * len(said)


def passed_over(names):
    return f"May also be somebody's name, but read as part of what the one before said: {', '.join(list(dict.fromkeys(names))[:6])}"


def laid_out(L):
    """The turns of a transcript that keeps to one layout from its first turn to its last, whichever that is, and what to say about it. Or None.
    Only asked where nothing else could tell the voices apart, so it has to be sure: a layout fits nearly every line, the names look like names and take turns, and what stands beside them is talk, not a plan, a log or notes."""
    def seconds(v):
        return secs(v)[0] if ":" in v else sum(int(n) * k for n, k in zip(re.findall(r"\d+", v)[::-1], (1, 60, 3600)))
    rows, whole_line = [], []  # the line without its Markdown, was it marked as a heading, and is there a gap before it; and the line as it goes on from the one before
    gap = True
    for l in L:
        bare = re.sub(r"\*\*|__|`", "", re.sub(r"^\s*(?:[>|•]\s*|[-*]\s+|#{1,6}\s+)*", "", l))
        bare = re.sub(r"\s*\|?\s*$", "", bare).strip(" ")
        if bare.strip("|-: \t"):
            cells = [c.strip() for c in re.split(r"[|\t]", bare)]
            if len(rows) < 4 and (len(cells) > 1 or l.lstrip()[:1] == "#") and any(LISTS.fullmatch(c) for c in cells):
                return None
            if len(rows) < 4 and len(cells) > 1 and all(c.lower() in TITLES or c.lower().split(" ")[0] in ("speaker", "start", "end") for c in cells):
                rows, whole_line, gap = [], [], True  # the top of a table
                continue
            rows.append((bare, bool(re.match(r"\s*(?:>\s*)*(?:#{1,6}\s|\*\*[^*]+\*\*:?\s*$)", l)), gap))
            whole_line.append(re.sub(r"\*\*|__|`", "", re.sub(r"^\s*(?:[>|]\s*)*|\s*\|\s*$", "", l)).strip())
            gap = l.lstrip()[:1] == "#"
        else:
            gap = gap or not l.strip()
    sure = lambda who: surely(who) and not all(w in TOPICAL for w in who.lower().split())
    may = lambda who: (maybe(who) or bool(CONTACT.fullmatch(who)) and not re.match(r"20\d\d[-. ]\d", who)) and not re.search(r"[?!。！？]|\. (?!\w+$)", who) and not all(w in TOPICAL | OPENERS for w in who.lower().split())
    role = lambda who: who.lower() in OURS | THEIRS

    def judge(T, whole, skip=(), marked=False):
        """T: (row, seconds, name, words) of each turn there may be. (how good, turns, names passed over)."""
        T = [x for x in T if may(x[2])]
        clock = bool(T) and T[0][1] is not None
        n = {}
        for x in T:
            n[x[2]] = n.get(x[2], 0) + 1
        keep, odd, was = [], [], 0
        for k, x in enumerate(T):
            fits = clock and x[1] >= was - 1 and all(x[1] <= y[1] + 1 for y in T[k + 1:k + 2])
            if n[x[2]] > 1 and (x[2].lower() not in NOT_NAMES or role(x[2])) or (sure(x[2]) or fits) and (clock or keep) and (whole or fits or marked and not HEADING.match(x[2])):
                keep.append(x)
                was = x[1] if clock else 0
            else:
                odd.append(x[2])
        T, who = keep, {x[2] for x in keep}
        if len(who) < 2 or returns([x[2] for x in T]) < 2 or len([w for w in who if sure(w) or role(w)]) < 2 and not (clock and returns([x[2] for x in T]) > 5):
            return None
        if clock and (max(x[1] for x in T) == 0 or sum(b[1] < a[1] - 2 for a, b in zip(T, T[1:])) > len(T) * .03):
            return None  # times that jump about are part of what is said
        if whole and len(T) < .8 * (len(rows) - T[0][0]):
            return None
        out, at, cur, over = [], {x[0]: x for x in T}, None, None
        for i, (l, _, _) in enumerate(rows):
            if i in at:
                cur = {"t": at[i][1], "end": None, "who": at[i][2], "text": at[i][3]}
                out.append(cur)
            elif cur and i > T[-1][0] and rows[i][1] and HEADING.match(l):  # "### Action items", after the last of them
                over = " ".join(r[0] for r in rows[i:])
                break
            elif cur and i not in skip:
                cur["text"] += " " + whole_line[i]
        if sum(bool(x["text"].strip()) for x in out) < .8 * len(out):
            return None
        said = [re.sub(r"['’]", "", x["text"]) for x in out if x["text"].strip()]
        if not clock and sum(bool(re.match(rf"{BARE}(?!\S)", x)) for x in said) > len(said) / 2:
            return None  # the layout that knows the times is the one
        if not talked(said):
            return None
        warn = [] if clock and not odd or all(" " in w and sure(w) for w in who) and not odd else [f"AN UNUSUAL LAYOUT, read as {', '.join(list(dict.fromkeys(x['who'] for x in out))[:6])} taking turns. Read the first lines, to see that each has their own words"]
        if over:
            warn.append(f"Left out, as notes that nobody said: \"{over[:80]}\"")
        if odd:
            warn.append(passed_over(odd))
        share = sum(n[w] > 1 or sure(w) for w in who) / len(who), sum(sure(x[2]) for x in T) / len(T)
        return (round(share[1], 1), -len(who) / len(T), len(T)), out, warn

    def cut(rx, k, whole):
        T = []
        for i, (l, _, _) in enumerate(rows):
            m = rx.fullmatch(l)
            if m:
                g = [x for x in m.groups() if x is not None]
                T.append((i, g[k.index("t")] if "t" in k else None, g[k.index("n")].strip(), g[len(k)] if whole else ""))
        half = [re.fullmatch(r"(.*\d)\s?([AaPp][Mm])", x[1] or "") for x in T]
        if whole and 0 < sum(map(bool, half)) < len(T) / 2:  # "0:09 am not sure": only a few have it, so it was said
            T = [(x[0], h[1], x[2], f"{h[2]} {x[3]}") if h else x for x, h in zip(T, half)]
        return [(i, None if t is None else seconds(t), who, said) for i, t, who, said in T]

    stamp = [re.fullmatch(BARE, l) for l, _, _ in rows]
    name = lambda i: 0 <= i < len(rows) and not stamp[i] and len(rows[i][0]) <= 60 and may(rows[i][0].rstrip(":"))
    clocks = [i for i, m in enumerate(stamp) if m]
    found = [judge(cut(rx, k, True), True) for rx, k in WHOLE]
    found += [judge([x for x in cut(rx, k, False) if not stamp[x[0]]], False) for rx, k in OVER]  # "Dana Reyes 0m 9s"
    for by in (-1, 1):  # a name, a time and the words, a line each; or the time first
        T = [(i + by, seconds(stamp[i][1] or stamp[i][2]), rows[i + by][0].rstrip(": "), "") for i in clocks if name(i + by)]
        found.append(judge(T, False, set(clocks)) if len(T) >= .8 * len(clocks) else None)
    if not clocks:
        full = lambda w: sure(w) and (" " in w and not CONTACT.fullmatch(w)) or role(w)
        found.append(judge([(i, None, l.rstrip(": "), "") for i, (l, big, _) in enumerate(rows) if big and name(i)], False, marked=True))  # "### Dana Reyes"
    if not clocks and not found[-1]:
        apart = sum(r[2] for r in rows) > .9 * len(rows)  # an empty line after every line, also between a name and the words
        at, doubt = {}, []
        for i, (l, _, new) in enumerate(rows):
            if new and name(i) and not SPEECH.search(l):
                at.setdefault(l.rstrip(": "), []).append(i)
        names = {w for w in at if full(w)}
        near = lambda i, W: 0 <= i < len(rows) and rows[i][0].rstrip(": ") in W
        for w, I in at.items():  # a word or a number that stands where the names do: never beside one of them, always with words under it
            if w not in names and len(w.split()) < 4:
                fit = sum(i + 1 < len(rows) and (apart or not rows[i + 1][2]) and not near(i - 1, names) and not near(i + 1, names) for i in I)
                if fit >= .9 * len(I):
                    names = names | {w}
                elif len(I) > 2 and fit > len(I) / 2:
                    doubt.append(w)
        T = [(i, None, l.rstrip(": "), "", new) for i, (l, _, new) in enumerate(rows) if name(i) and l.rstrip(": ") in names]
        after = {x[2] for x in T if x[4]}
        first = next((x[0] for x in T if x[4]), 0)
        found.append(judge([x for x in T if x[4] or x[0] < first and x[2] in after and T[-1][0] > first], False, marked=True))  # a full name alone, after a gap: under a title there may be none
        if found[-1] and doubt:
            found[-1][2].append(passed_over(doubt))
    got = [x for x in found if x]
    return max(got, key=lambda x: x[0])[1:] if got else None


CJK_SAID = re.compile(f"[{CJK}]")


def lines(s, call):
    top = s.split("\n")
    voice = lambda L: [m[1].strip() for m in (re.match(r"^\s*[-*•]?\s*\**([^:\n*]{1,50}?)\**\s*:\s*\**\s*\S", l) for l in L) if m and name_like(m[1])]
    said = next((i for i, l in enumerate(top) if headed(top, i, SPOKEN) and any(headed(top, j) for j in range(i))), None)
    if said is not None and (sum(bool(HEAD.match(l)) for l in top[:said]) > 2 or returns(voice(top[:said])) > 1):
        said = None  # they were talking already
    left = []
    if said is not None:  # notes first, then the transcript: nobody said the notes
        for l in top[:12]:
            call["start"] = call["start"] or date_in(l, year_needed=True)
        left, top = top[:said], top[said + 1:]
    body = next((i for i in range(len(top)) if headed(top, i, SPOKEN)), None if said is None else -1)
    if body is not None:  # ... and nor when the notes come after
        end = next((i for i in range(body + 2, len(top)) if headed(top, i) and not top[i - 1].strip() and not re.search(TIME, "\n".join(top[i:])) and len(set(voice(top[i:])) & set(voice(top[:i]))) < 2), None)
        if end:
            left, top = left + top[end:], top[:end]
    left = " ".join(left).split()
    if left:
        call["say"] = [f"LEFT OUT {len(left)} words as notes that nobody said: \"{' '.join(left)[:80]}\"... If somebody said them, take the headings out of the file"]
    s = "\n".join(top)
    t, n = rf"[\[(]?({TIME})(?:\s*(?:-->|-|–|to)\s*{TIME})?[\])]?", r"\**\[?([^:\[\]()\n|*]{1,50}?)\]?(?:\s*\([^()\n]{1,60}\))?\**"
    # one line holds both the speaker and the words
    inline = [(rf"^\s*{t}\s*[-–|]?\s*{n}\s*:(?!\d)\s*\**\s*(.*)$", (1, 2, 3)), (rf"^\s*{n}\s*{t}\s*\**\s*:(?!\d)\s*\**\s*(.*)$", (2, 1, 3))]
    # a line that only says who, and when; the words follow
    heads = [(rf"^\s*@?{t}\s*[-–|]?\s*{n}\s*$", (1, 2)), (rf"^\s*{n}\s*[-–|,]?\s*{t}\s*$", (2, 1))]
    stamp = next((m for m in map(DATED.match, s.split("\n")[:12]) if m), None)
    if stamp:
        call["start"] = call["start"] or moment(re.sub(r"[^\dZ]$", "", stamp[0].strip(" [")))[0]
    L = [DATED.sub(r"\1[\2]", LINKED.sub(r"\1\2", MARKDOWN.sub(r"\1 - \2", ADDED.sub("", l.replace("\\-", "-"))))) for l in s.split("\n")]
    L = [re.sub(r"^\s*#{1,6}\s+(?=\S.{0,80}\d:\d\d\W*$)", "", l) for l in L if not EXTRA.fullmatch(l.strip())]
    alone = [re.match(r"^\s*\**([^:\n*]{1,50}?)\**\s*:\s*\**\s*$", l) for l in L]
    if returns([m[1] for m in alone if m and name_like(m[1])]) > 3:  # "Dana Reyes:" on one line, and the words on the next
        L = "\n".join(l.rstrip() + " \0" if m and name_like(m[1]) else l for l, m in zip(L, alone)).replace("\0\n", "").split("\n")
    plain = re.compile(r"^\s*[-*•]?\s*\**([^:\n*]{1,80}?)\**\s*:\s*\**\s*(\S.*)$")

    def timed(l):
        if not re.search(r"\d:\d", l.lstrip()[:200]):
            return None
        for rx, (a, b, c) in inline:
            m = re.match(rx, l)
            if m and name_like(m[b]):
                return secs(m[a])[0], m[b].strip(), m[c]
        for rx, (a, b) in heads:
            m = re.match(rx, l)
            if m and name_like(m[b]):
                return secs(m[a])[0], m[b].strip(), ""
    marked, odd = settle(L, [timed(l) for l in L])
    pairs = [(m[1].strip(), m[2]) for m in map(plain.match, L) if m and m[1].strip() and not re.search(r"\d:\d\d", m[0][:m.start(2) + 2])]
    T = {h[1] for h in marked if h}
    # one name with a time on it can be a slip; two or more is how this file is written, and then only those names speak
    known, off = speakers(pairs, sum(bool(l.strip()) for l in L))
    if returns([h[1] for h in marked if h]) < 2 and returns([k for k, _ in pairs if k in known]) > 3:
        marked = [None] * len(L)  # "Let's say Thursday at 3:00", twice, in a file that has no times
    elif sum(map(bool, marked)) > 1:
        known, off = T, {}
    unsure(call, odd if known is T else list(off.values()))
    if sum(map(bool, marked)) < 2 and known:
        marked = [None] * len(L)
    for l in L[:12]:  # what stands above the first words
        if any(m is not None for m in (timed(l),)) or (plain.match(l) and plain.match(l)[1].strip() in known):
            break
        call["start"] = call["start"] or date_in(l, year_needed=True)
        if not call["start"] and DAYS.search(l) and re.match(r"\W*(?:(?:[a-z]+ ){0,2}(?:date|time|when|on|started?|recorded)\b\W*)?\d[\d/.-]+\W*(?:\d|$)", l, re.I):
            call["start"], call["undated"] = moment(l)
    last = max((i for i, l in enumerate(L) if marked[i] or plain.match(l) and plain.match(l)[1].strip() in known), default=len(L))
    foot = next((i for i in range(last + 1, len(L)) if FOOT.match(L[i].replace("’", "'")) and not L[i - 1].strip(" -_*\u200c")), None)
    if foot and sum(bool(l.strip()) for l in L[foot:]) < 9:
        call.setdefault("warn", []).append(f"Left out, as the foot of a mail that nobody said: \"{' '.join(' '.join(L[foot:]).split())[:80]}\"")
        while not L[foot - 1].strip(" -_*\u200c"):
            foot -= 1
        L, marked = L[:foot], marked[:foot]
    cur, now, head, first = None, None, None, None
    for i, (l, hit) in enumerate(zip(L, marked)):
        head = i if head is None and headed(L, i) else head
        if not l.strip():
            continue
        if not hit:
            m = plain.match(l)
            if m and m[1].strip() in known:
                hit = (now, m[1].strip(), m[2])
        if hit:
            first = i if first is None else first
            cur = {"t": hit[0], "end": None, "who": hit[1], "text": hit[2]}
            call["turns"].append(cur)
            now = None
        elif re.fullmatch(rf"\s*{t}\s*", l):
            now = secs(re.match(rf"\s*{t}", l)[1])[0]
        elif cur:
            cur["text"] += " " + l.strip()
    if any(hit and re.search(r"[ap]m$", CLOCK.search(l)[2], re.I) for l, hit in zip(L, marked)):  # a clock on the wall
        for x in call["turns"]:
            x["wall"] = True
    V, full = collections.Counter(x["who"] for x in call["turns"]), sum(bool(l.strip()) for l in L)
    inside = sum(bool(re.match(rf"[\[(]?{TIME}[\])]?\s", x["text"])) for x in call["turns"]) > .8 * len(call["turns"])  # "Dana: 0:09 No problem"
    if len(V) < 2 or inside or sum(v < 2 for v in V.values()) * 2 >= len(V) or len(call["turns"]) * 8 < full or sum(bool(CLOCK.search(l[:90])) for l in L) > 1.5 * len(call["turns"]):
        T = laid_out(L)
        if T and (len(V) < 2 or inside or len(T[0]) > 1.5 * len(call["turns"])):
            call["turns"], first, head = T[0], first or 0, None
            call["warn"] = [w for w in call.get("warn", []) if w.startswith("Left out")] + T[1]
        elif inside and len(V) > 1:  # too short to be sure of a layout, but the times are times
            cut = [re.match(rf"[\[(]?(\d+(?::\d\d)+)[\])]?\s+", x["text"]) for x in call["turns"]]
            at = [secs(m[1])[0] for m in cut if m]
            if at == sorted(at) and all(x["t"] is None for x in call["turns"]):
                for x, m in zip(call["turns"], cut):
                    if m:
                        x["t"], x["text"] = secs(m[1])[0], x["text"][m.end():]
    n = [x["who"] for x in call["turns"]]
    talk = len(set(n)) > 1 and len(n) > len(set(n))  # somebody speaks again after somebody else
    full = [l for l in L if l.strip()]
    listy = len(full) > 2 and sum(bool(re.match(r"\s*[-*•]\s", l)) for l in full) >= len(full) / 2 and not any(plain.match(l) and plain.match(l)[1].strip() in known and not re.match(r"\s*[-*•]\s", l) for l in full)
    if returns(n) > 1 and not any(headed(L, i) for i in range(first or 0, len(L))):
        head = None  # an agenda or notes on top, and then a long talk
    if not (talk and sum(x["t"] is not None for x in call["turns"]) > 1) and (head is not None and (not talk or first is None or head < first) or listy and n and not talk):
        raise ValueError(NO_SPEECH + ". If it can be, put only what was said in the file")
    odd = next((L[i] for i in range((first or 0) + 1, len(L)) if first is not None and headed(L, i)), None)
    if odd:
        call["say"] = call.get("say", []) + [f"THERE IS A HEADING IN IT, \"{odd.strip()}\". Kept as speech. If what follows is notes that nobody said, take them out of the file"]
    if len({x["who"] for x in call["turns"]}) < 2:  # everything on one line: "Me: hello Them: hi"
        tag = r"(?:(?<=\s)|^)(Me|Them|You|Speaker \d+|Speaker [A-Z])\s*:\s+"
        P = re.split(tag, " ".join(s.split()))
        if len(set(P[1::2])) > 1:
            call["turns"] = [{"t": None, "end": None, "who": w, "text": x} for w, x in zip(P[1::2], P[2::2])]
    if not call["turns"]:  # "PS - hi Colin", as people type it
        got = [re.match(r"^\s*(\S[^\n]{0,59}?)\s+[-–—]\s+(\S.*)$", l) for l in L]
        n = collections.Counter(m[1] for m in got if m)
        voices = {k for k, v in n.items() if v > 1 and name_like(k) and len(k) <= 30}
        rest = {k for k in n if k not in voices and k.split()[0].lower() not in NOT_NAMES | OPENERS and len(k.split()) <= 6}
        if voices and sum(map(bool, got)) >= .8 * sum(bool(l.strip()) for l in L):  # a turn to a line, each with its name in front
            voices |= {k for k in rest if CONTACT.fullmatch(k) or surely(k) and " " in k or n[k] > 2 and maybe(k) and not SPEECH.search(k)}
        rest = [k for k in rest - voices if (maybe(k) or CONTACT.fullmatch(k)) and (n[k] > 1 or len(k.split()) < 3) and not SPEECH.search(k)]
        if 2 <= len(voices) <= 12 and talked([m[2] for m in got if m and m[1] in voices]) and not all(w.lower() in TOPICAL for k in voices for w in k.split()) and sum(n[k] for k in voices) >= .5 * sum(bool(l.strip()) for l in L):
            for l, m in zip(L, got):
                if m and m[1] in voices:
                    call["turns"].append({"t": None, "end": None, "who": m[1], "text": m[2]})
                elif l.strip() and call["turns"]:
                    call["turns"][-1]["text"] += " " + l.strip()
            if rest:
                call.setdefault("warn", []).append(passed_over(rest))
    if not call["turns"] and words(s) > 20:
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
        if max(ts) <= 86400:  # past midnight, on a clock on the wall
            days, was = 0, None
            for x in T:
                if x["t"] is not None:
                    days += 86400 * (was is not None and was - x["t"] > 43200)
                    was = x["t"]
                    x["t"] += days
                    x["end"] = x["end"] + days if x["end"] is not None else None
            ts = [x["t"] for x in T if x["t"] is not None]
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
        if p and p["who"] == x["who"] and words(p["text"]) + words(x["text"]) <= 60 and not (call["timed"] and p["end"] and x["t"] - p["end"] > 4):
            p["text"] += " " + x["text"]
            p["end"] = x["end"]
        else:
            out.append({"t": round(x["t"], 1) if call["timed"] else None, "end": round(x["end"], 1) if call["timed"] and x["end"] is not None else None, "who": x["who"], "text": x["text"]})
    for i, x in enumerate(out):  # how long each turn took: said, or worked out
        n = words(x["text"])
        if not call["timed"]:
            x["d"] = round(n / 2.5, 1)
        else:
            nxt = out[i + 1]["t"] if i + 1 < len(out) else None
            d = x["end"] - x["t"] if x["end"] is not None and x["end"] > x["t"] else min(nxt - x["t"], n * .75 + 2) if nxt is not None else n / 2.5
            x["d"] = round(max(d, n / 6), 1)
        del x["end"]
    call["turns"] = out
    P, seen, voices = [], set(), list(dict.fromkeys(x["who"] for x in out))
    if len(voices) > 500:
        raise ValueError(f"{len(voices)} different names speak in this, so it isn't a call")
    for p in call["people"]:
        k = (p.get("email") or p["name"]).lower()
        if k not in seen:
            seen.add(k)
            P.append(p)
    bare = [p for p in P if p.get("email") and (not p["name"] or "@" in p["name"])]  # only an address: whose voice is it?
    for sure in (True, False):  # sam.keller@ before sam@: a first name alone fits more than one person
        for p in [p for p in bare if not p.get("found")]:
            f = re.sub(r"[^a-z]", "", p["email"].split("@")[0].lower())
            hit = []
            for w in voices:
                q = [re.sub(r"[^a-z]", "", v) for v in w.lower().split()]
                if f and len(q) > 1 and all(q) and f in ((q[0] + q[-1], q[0][0] + q[-1], q[0] + q[-1][0], q[-1] + q[0]) if sure else (q[0],)) or f and [f] == q:
                    hit.append(w)
            if len(hit) == 1 and not any(o["name"] == hit[0] and o.get("email") for o in P):
                P[:] = [o for o in P if o is p or o["name"] != hit[0]]
                p["name"], p["found"] = hit[0], True
                if not sure:
                    p["loose"] = True
    for p in bare:
        p["name"] = p["name"] or p["email"]
        p.pop("found", None)
    for w in voices:
        if not any(p["name"].lower() == w.lower() for p in P):
            m = [p for p in P if p["name"] and "@" not in p["name"] and p["name"] not in voices and " " not in w and p["name"].lower().split()[0] == w.lower()]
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
