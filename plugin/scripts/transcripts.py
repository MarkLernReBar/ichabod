"""Read a transcript from any recorder into one shape. Standard library only, no network.

A call is {title, start, timed, people: [{name, email, side}], turns: [{t, end, who, text}]}, times in seconds from the start."""
import csv, io, json, re, zipfile
from datetime import date, datetime, timezone
from xml.etree import ElementTree

TIME = r"(?:\d{1,2}:\d{1,2}:\d{1,2}|\d{1,3}:\d{2})(?:[.,]\d{1,3})?(?:\s?[AaPp][Mm]\b)?"
TEXT = ("text", "raw_text", "sentence", "content", "transcript_text", "words", "body")
WHO = ("speaker_name", "speakerName", "display_name", "displayName", "speaker", "speaker_label", "participant", "author", "name", "who", "user", "source", "speakerId", "speaker_id")
START = ("start", "start_time", "startTime", "start_timestamp", "startMs", "start_ms", "offset", "timestamp", "time", "ts", "t", "begin")
END = ("end", "end_time", "endTime", "end_timestamp", "endMs", "end_ms")
CJK = "\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\u0e00-\u0e7f"  # written without spaces between words
OURS = {"me", "you", "microphone", "mic", "host", "rep", "seller"}
THEIRS = {"them", "system", "system audio", "other", "others", "guest", "customer", "prospect", "buyer", "client"}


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
            h = secs(m[1])[0]
            return h % 43200 + 43200 * (m[2].lower() == "p"), False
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
    s = re.sub(r"\s*(?:Z|UTC)$", "+00:00", s)
    s = re.sub(r"(\.\d{1,6})\d*", r"\1", re.sub(r"\s+([+-]\d{2}:?\d{2})$", r"\1", s))
    m = re.match(r"(.*\.)(\d{1,5})([+-].*)?$", s)
    if m:
        s = m[1] + m[2].ljust(6, "0") + (m[3] or "")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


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
        if not m or (year_needed and not y):
            m = re.search(word + r"[ ._-]*" + day_ + year, s)
            mon, d, y = m.groups() if m else (None, None, None)
        if not m or (year_needed and not y):
            return None
        got = date(int(y or now.year), MON.index(mon) + 1, int(d))
        return (got if y or got <= now else got.replace(year=got.year - 1)).isoformat()
    except ValueError:
        return None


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
    call = None
    for raw in raws:
        c = gather(raw, title)
        if call:
            call["turns"] += c["turns"]
            call["people"] += c["people"]
            call["start"], call["title"] = call["start"] or c["start"], call["title"] or c["title"]
        else:
            call = c
        call["more"] = c.get("more")
    if call.pop("more", None):
        raise ValueError("this is only part of the call: the recorder says there is more. Fetch the rest, then add all the parts in order with --join")
    return finish(call)


SHEET = {"transcript": "transcript transcripttext calltranscript transcription content text", "title": "title calltitle meetingtitle subject topic callname",
         "started": "started start starttime calldatetime calldate callstart callstarted date datetime meetingdate createdat timestamp", "participants": "participants parties attendees people invitees",
         "id": "conversationkey callid conversationid meetingid id recordingid",
         "deal": "dealname opportunityname opportunity deal", "link": "dealid opportunityid crmid", "account": "companyname accountname account company customer customername"}


def sheet(s):
    """The calls in a spreadsheet with one to a row, as a data warehouse or a recorder's bulk export writes them, or None."""
    head = s.split("\n", 1)[0]
    d = max(",;\t", key=head.count)
    H = {h: k for k, v in SHEET.items() for h in v.split()}
    keys = [H.get(re.sub(r"[^a-z]", "", h.lower())) for h in head.split(d)]
    if "transcript" not in keys or len({k for k in keys if k}) < 2 or table(s):
        return None
    try:
        csv.field_size_limit(2 ** 31 - 1)
        rows = list(csv.reader(io.StringIO(s), delimiter=d))[1:]
    except csv.Error:
        raise ValueError("this spreadsheet is damaged. Export it again")
    if not rows or sum(len(r) == len(keys) for r in rows) < .8 * len(rows):  # prose with a comma in its first line
        return None
    out = {}
    for r in rows:
        c = {}
        for k, v in zip(keys, r):
            if k and v.strip() and k not in c:
                c[k] = v
        if not any(c.values()):
            continue
        for k in ("transcript", "participants"):
            if c.get(k, "").strip()[:1] in ("[", "{"):
                try:
                    c[k] = json.loads(c[k])
                except ValueError:
                    pass  # said when that call is added, so the others still go in
        if isinstance(c.get("participants"), str):
            c["participants"] = [q.strip() for q in re.split(r"[;,\n]", c["participants"]) if q.strip()]
        got = c
        c["title"] = c.get("title") or c.get("deal") or c.get("account")  # or every call in the file is called the same
        c = out.setdefault(c.get("id") or len(out), dict(c, sheet=[]))  # a call on two deals is in there twice
        d = {"name": got.get("deal"), "link": got.get("link"), "account": got.get("account")}
        if d["name"] and d not in c["sheet"]:
            if any(q["name"] == d["name"] for q in c["sheet"]) and d["link"]:  # two deals of one name
                d["name"] += f" ({d['link']})"
            c["sheet"].append(d)
    return [json.dumps(c, ensure_ascii=False) for c in out.values()] or None


def several(raw):
    """The calls in one answer that holds more than one, each as its own text."""
    s = raw.strip().lstrip("\ufeff")
    if s[:1] not in "[{":
        return sheet(s) or [raw]
    try:
        x = json.loads(s)
    except ValueError:
        return [raw]

    def inside(v, depth=0):  # does this hold the words of a call, further down?
        if depth > 6:
            return False
        if isinstance(v, list):
            return bool(rows_of(v)) or any(inside(q, depth + 1) for q in v[:50])
        return isinstance(v, dict) and any(inside(q, depth + 1) for q in v.values())

    def look(v, depth=0):
        if depth > 5:
            return None
        if isinstance(v, list):
            if rows_of(v):
                return None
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
            if i is not None and not inside(v):
                about.setdefault(str(i), []).append(v)
        if depth < 6:
            for q in v.values() if isinstance(v, dict) else v if isinstance(v, list) else ():
                meta(q, depth + 1)
    meta(x)
    return [json.dumps([q] + about.get(str(q.get("callId") or q.get("id")), []), ensure_ascii=False) for q in got[1]]


def gather(raw, title=None):
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").replace("\u2028", "\n").replace("\u00a0", " ")
    call = {"title": title, "start": None, "people": [], "turns": []}
    s = raw.strip()
    if s[:1] in "[{":
        data = None
        try:
            data = json.loads(s)
        except ValueError:
            try:  # one object to a line
                data = [json.loads(l) for l in s.split("\n") if l.strip()]
            except ValueError:
                if s[0] == "{" or re.match(r"\[\s*[\[{]", s):
                    raise ValueError("this JSON is cut short or damaged. Fetch it again")
        if data is not None:
            from_json(data, call)
            return call
    if re.match(r"\s*<(!doctype|html|\?xml)", s, re.I):
        raise ValueError("this is a web page, not a transcript. Copy the transcript's text out of it")
    rows = table(s)
    if rows:
        from_json(rows, call)
    elif re.search(rf"^\s*{TIME}\s*-->\s*{TIME}", s, re.M):
        cues(s, call)
    else:
        lines(s, call)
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
            return [dict(zip(keys, r)) for r in R if len(r) >= 2]
    return None


def rows_of(x):
    """The things said in this list, one row for each, or nothing if it isn't that kind of list."""
    rows = [r for r in x if isinstance(r, dict)]
    if rows and all("sentences" in r and "speakerId" in r for r in rows):  # Gong: monologues of sentences, in milliseconds
        return [dict(q, speakerId=r.get("speakerId"), start=(q.get("start") or 0) / 1000, end=(q.get("end") or 0) / 1000) for r in rows for q in r["sentences"] or [] if isinstance(q, dict)]
    if rows and all(isinstance(r.get("words"), list) and pick(r, WHO) is not None and not isinstance(pick(r, TEXT[:-2]), str) for r in rows):  # one voice at a time, word by word
        got = []
        for r in rows:
            w = [q for q in r["words"] if isinstance(q, dict) and isinstance(pick(q, ("text", "word", "punctuated_word")), str)]
            if w:
                got.append({"speaker": pick(r, WHO), "text": " ".join(pick(q, ("punctuated_word", "text", "word")) for q in w), "start": pick(w[0], START), "end": pick(w[-1], END)})
        return got
    return [r for r in rows if isinstance(pick(r, TEXT), str) and (pick(r, WHO) is not None or pick(r, START) is not None) and r.get("type") != "text"]


def from_json(data, call):
    if isinstance(data, dict) and isinstance(data.get("sheet"), list):  # a row of ours, see sheet()
        if not data.get("transcript"):
            raise ValueError(f"\"{data.get('title') or data.get('id')}\" has no transcript in its row")
        call["crm"] = [d for d in data["sheet"] if isinstance(d, dict) and d.get("name")]
    best, meta, size = [], [], 0

    def walk(x, depth=0):
        nonlocal best, size
        if depth > 12:
            return
        if isinstance(x, dict):
            meta.append(x)
            for v in x.values():
                walk(v, depth + 1)
        elif isinstance(x, list):
            got = rows_of(x)
            n = sum(len(pick(r, TEXT) or "") for r in got)
            if n > size:
                best, size = got, n
            for v in x:
                walk(v, depth + 1)

    walk(data)
    ids = {}
    for d in meta:
        call["title"] = call["title"] or (d.get("title") if isinstance(d.get("title"), str) else None) or next((d[k] for k in ("meeting_title", "topic", "meetingTitle", "subject") if isinstance(d.get(k), str) and "sentences" not in d and not any(d is b for b in best)), None)
        for k in ("recording_start_time", "started", "scheduled_start_time", "start_time", "meeting_start", "date", "dateString", "created_at", "created"):
            if not call["start"] and not any(d is b for b in best) and when(d.get(k)):
                call["start"] = when(d[k]).isoformat()
        for k in ("parties", "calendar_invitees", "attendees", "meeting_attendees", "participants", "invitees", "people"):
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
                    side = "us" if a in ("internal", "company") or p.get("is_external") is False else "them" if a in ("external", "non_company") or p.get("is_external") is True else None
                    for q in ("speakerId", "speaker_id", "id"):
                        if p.get(q) is not None:
                            ids[str(p[q])] = n
                call["people"].append({"name": n or e, "email": e, "side": side})
    def more(x, depth=0):  # a page of the transcript, with another to come
        if isinstance(x, dict):
            near = [v for v in x.values() if isinstance(v, list) and rows_of(v)]
            if near and (any(x.get(k) is True for k in ("hasMore", "has_more")) or any(isinstance(x.get(k), str) and x[k] for k in ("nextPageToken", "next_page_token", "next_cursor", "nextCursor"))):
                return True
        return depth < 8 and any(more(v, depth + 1) for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()) if isinstance(v, (dict, list)))
    call["more"] = bool(best) and more(data)
    if not best:
        # a tool's answer often holds the transcript as one string
        text = max((v for d in meta for v in d.values() if isinstance(v, str)), key=len, default="")
        if len(text) > 40:
            got = gather(text, call["title"])
            call["turns"], call["more"] = got["turns"], got.get("more")
            call["title"], call["start"] = call["title"] or got["title"], call["start"] or got["start"]
            call["people"] += [p for p in got["people"] if p["name"] not in [q["name"] for q in call["people"]]]
        return
    for r in best:
        n, e = person(pick(r, WHO))
        n, v = ids.get(n, n), pick(r, WHO)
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
    s = re.sub(rf"\n(?:\d+|[\w./-]*\d[\w./-]*)[ \t]*\n(?=\s*{TIME}\s*-->)", "\n\n", s)  # the numbers between captions
    C = list(re.finditer(rf"({TIME})\s*-->\s*({TIME})[^\n]*\n(.*?)(?=\n\s*\n|\n[^\n]*-->|\Z)", s, re.S))
    tops = [m[3].strip().split("\n", 1) for m in C]
    named = bool(tops) and "<v" not in s and sum(len(q) == 2 and person_like(q[0]) for q in tops) > .7 * len(tops) and (len({q[0] for q in tops}) < len(tops) or len(tops) < 4)
    for m, top in zip(C, tops):
        body = m[3]
        if named and len(top) == 2 and person_like(top[0]):
            call["turns"].append({"t": secs(m[1])[0], "end": secs(m[2])[0], "who": top[0].strip(), "text": " ".join(top[1].split())})
            continue
        v = list(re.finditer(r"<v(?:\.[^ >]{0,80})?\s+([^>\n]{1,120})>(.*?)(?=<v[ .]|\Z)", body, re.S))
        parts = [(x[1], x[2]) for x in v] or [(None, body)]
        for who, text in parts:
            text = re.sub(r"<[^>]*>", "", text)
            text = " ".join(q for q in text.split("\n") if q.strip())
            if not who:
                q = re.match(r"\s*-?\s*([^:\n]{1,50}):\s+(.*)", text, re.S)
                if q and name_like(q[1]):
                    who, text = q[1], q[2]
            elif re.fullmatch(r"[^,()]+, [^,()]+( \(.*\))?", who.strip()):  # Teams: "Ortiz, Sam (Acme)"
                a, z = re.sub(r"\s*\(.*\)$", "", who.strip()).split(", ")
                who = f"{z} {a}"
            call["turns"].append({"t": secs(m[1])[0], "end": secs(m[2])[0], "who": who or "", "text": text})


def name_like(s):
    s = s.strip()
    return bool(s) and len(s) <= 50 and len(s.split()) <= 6 and not re.search(r"[.!?;,]$|https?|^\d+$|\b20\d\d\b", s) and (s[0].isupper() or s.lower() in OURS | THEIRS or not s[0].isascii())


NOT_NAMES = set("note notes action actions agenda answer attendees summary question update topic example important warning ps re fyi todo date time title subject transcript duration location participants host invited recording http https call meeting next step steps option price total step decision link source from to cc".split())


def person_like(s):
    """Does this look like somebody's name, seen only once?"""
    W = s.strip().split()
    return name_like(s) and len(W) <= 5 and W[0].lower() not in NOT_NAMES and all(w[0].isupper() or w[0] in "('\"" or w.isdigit() or not w[0].isascii() or w.lower() in ("de", "da", "del", "van", "von", "der", "den", "la", "le", "bin", "al", "el", "di") for w in W)


EXTRA = re.compile(r"Transcribed by https?://otter\.ai.*|.{0,60} (?:started|stopped) transcription|Meeting ended after .*|This editable transcript was computer generated.*|View original transcript.*|VIEW RECORDING.*|-{3,}|={3,}", re.I)


# what Fathom writes in between, in its own words: nobody on the call said this, though the talk can go on after the link
ADDED = re.compile(r"^\s*\**[A-Z][A-Z ]{3,30}: .*?-\s*(?:WATCH: \S+|\[WATCH\]\([^)\s]*\))\**")
# Fathom as Markdown: [@0:15](https://...) - **Dana Reyes (Hartley)**
MARKDOWN = re.compile(rf"^\s*\[@?({TIME})\]\(\S*\)\s*-\s*\**([^*]{{1,120}}?)\**\s*$")


def lines(s, call):
    t, n = rf"[\[(]?({TIME})(?:\s*(?:-->|-|–|to)\s*{TIME})?[\])]?", r"\**\[?([^:\[\]()\n|*]{1,50}?)\]?(?:\s*\([^()\n]{1,60}\))?\**"
    # one line holds both the speaker and the words
    inline = [(rf"^\s*{t}\s*[-–|]?\s*{n}\s*:(?!\d)\s*\**\s*(.*)$", (1, 2, 3)), (rf"^\s*{n}\s*{t}\s*\**\s*:(?!\d)\s*\**\s*(.*)$", (2, 1, 3))]
    # a line that only says who, and when; the words follow
    heads = [(rf"^\s*@?{t}\s*[-–|]?\s*{n}\s*$", (1, 2)), (rf"^\s*{n}\s*[-–|,]?\s*{t}\s*$", (2, 1))]
    L = [MARKDOWN.sub(r"\1 - \2", ADDED.sub("", l.replace("\\-", "-"))) for l in s.split("\n")]
    L = [l for l in L if not EXTRA.fullmatch(l.strip())]
    low = {}  # "0:16 - dana": some people don't write their name with a capital. Said twice, it is a name
    for l in L:
        m = re.match(heads[0][0], l)
        if m and m[2][0].islower() and re.fullmatch(r"[\w.'-]+(?: [\w.'-]+)?", m[2]):
            low[m[2]] = low.get(m[2], 0) + 1
    low = {k for k, v in low.items() if v > 1}
    plain = re.compile(r"^\s*[-*•]?\s*\**([^:\n*]{1,50}?)\**\s*:\s*\**\s*(\S.*)$")

    def timed(l):
        for rx, (a, b, c) in inline:
            m = re.match(rx, l)
            if m and name_like(m[b]):
                return secs(m[a])[0], m[b].strip(), m[c]
        for rx, (a, b) in heads:
            m = re.match(rx, l)
            if m and (name_like(m[b]) or m[b] in low):
                return secs(m[a])[0], m[b].strip(), ""
    marked = [timed(l) for l in L]
    seen = {}
    for l in L:
        m = plain.match(l)
        if m and name_like(m[1]):
            seen[m[1].strip()] = seen.get(m[1].strip(), 0) + 1
    T = {h[1] for h in marked if h}
    # one name with a time on it can be a slip; two or more is how this file is written, and then only those names speak
    known = T if sum(map(bool, marked)) > 1 else {k for k, v in seen.items() if (v > 1 or person_like(k)) and k.lower() not in NOT_NAMES}
    if sum(map(bool, marked)) < 2 and known:
        marked = [None] * len(L)
    for l in L[:12]:  # what stands above the first words
        if any(m is not None for m in (timed(l),)) or (plain.match(l) and plain.match(l)[1].strip() in known):
            break
        call["start"] = call["start"] or date_in(l, year_needed=True)
    cur, now = None, None
    for l, hit in zip(L, marked):
        if not l.strip():
            continue
        if not hit:
            m = plain.match(l)
            if m and m[1].strip() in known:
                hit = (now, m[1].strip(), m[2])
        if hit:
            cur = {"t": hit[0], "end": None, "who": hit[1], "text": hit[2]}
            call["turns"].append(cur)
            now = None
        elif re.fullmatch(rf"\s*{t}\s*", l):
            now = secs(re.match(rf"\s*{t}", l)[1])[0]
        elif cur:
            cur["text"] += " " + l.strip()
    if len({x["who"] for x in call["turns"]}) < 2:  # everything on one line: "Me: hello Them: hi"
        tag = r"(?:(?<=\s)|^)(Me|Them|You|Speaker \d+|Speaker [A-Z])\s*:\s+"
        P = re.split(tag, " ".join(s.split()))
        if len(set(P[1::2])) > 1:
            call["turns"] = [{"t": None, "end": None, "who": w, "text": x} for w, x in zip(P[1::2], P[2::2])]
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
    for p in [p for p in P if p.get("email") and (not p["name"] or "@" in p["name"])]:  # only an address: whose voice is it?
        f = re.sub(r"[^a-z]", "", p["email"].split("@")[0].lower())
        hit = []
        for w in voices:
            q = [re.sub(r"[^a-z]", "", v) for v in w.lower().split()]
            if f and len(q) > 1 and all(q) and f in (q[0], q[0] + q[-1], q[0][0] + q[-1], q[0] + q[-1][0], q[-1] + q[0]) or f and [f] == q:
                hit.append(w)
        if len(hit) == 1 and not any(o["name"] == hit[0] and o.get("email") for o in P):
            P[:] = [o for o in P if o is p or o["name"] != hit[0]]
            p["name"] = hit[0]
        else:
            p["name"] = p["name"] or p["email"]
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
