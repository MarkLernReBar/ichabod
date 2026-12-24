"""The same short call, laid out the way each recorder writes it: from their public API documents, exports and other people's parsers. No live accounts."""
A = "Hi Dana, thanks for joining. How has the pilot gone?"
B = "Good, but last time this took us four months to set up."
C = "Understood, I will send the contract on Thursday."
SHAPES = {
'zoom vtt':f"WEBVTT\n\n1\n00:00:01.000 --> 00:00:05.000\nSam Ortiz: {A}\n\n2\n00:00:07.000 --> 00:00:12.000\nDana Reyes: {B}\n\n3\n00:00:13.000 --> 00:00:20.000\nSam Ortiz: {C}\n",
'teams vtt':f"WEBVTT\n\n3f2a-1/12-0\n00:00:01.000 --> 00:00:03.000\n<v Ortiz, Sam (External)>Hi Dana, thanks for joining. </v>\n\n3f2a-1/12-1\n00:00:03.000 --> 00:00:05.000\n<v Ortiz, Sam (External)>How has the pilot gone?</v>\n\n3f2a-1/13-0\n00:00:07.000 --> 00:00:12.000\n<v Reyes, Dana>{B}</v>\n",
'teams docx old':f"0:0:1.0 --> 0:0:5.250\nSam Ortiz\n{A}\n\n0:0:7.0 --> 0:0:12.0\nDana Reyes\n{B}\n\n0:0:13.0 --> 0:0:19.0\nSam Ortiz\n{C}",
'teams docx new':f"Pilot review-20261221_100000-Meeting Recording\n\nDecember 21, 2026, 3:00PM\n\n21m 4s\n\nSam Ortiz started transcription\n\nSam Ortiz   0:03\n{A}\n\nDana Reyes   0:09\n{B}\n\nSam Ortiz   0:20\n{C}\n\nSam Ortiz stopped transcription",
'meet doc':f"Dec 21, 2026\n\nPilot review - Transcript\nAttendees\n\nSam Ortiz, Dana Reyes\n\nTranscript\n\n00:00:00\n\nSam Ortiz: {A}\nDana Reyes: {B}\n\n00:05:00\n\nSam Ortiz: {C}\n\nMeeting ended after 00:21:04 👋\n\nThis editable transcript was computer generated and might contain errors.",
'otter txt':f"Sam Ortiz  0:03  \n{A}\n\nDana Reyes  0:09  \n{B}\n\nSam Ortiz  0:20  \n{C}\n\nTranscribed by https://otter.ai",
'fathom copy':f"Pilot review - December 21\nVIEW RECORDING - 21 mins (No highlights): https://fathom.video/share/x\n\n---\n\n0:03 - Sam Ortiz (Acme)\n  {A}\n\n0:09 - Dana Reyes\n  {B}\n\n0:20 - Sam Ortiz (Acme)\n  {C}\n",
'fathom api':{"transcript":[{"speaker":{"display_name":"Sam Ortiz","matched_calendar_invitee_email":"sam@acme.example"},"text":A,"timestamp":"00:00:03"},{"speaker":{"display_name":"Dana Reyes","matched_calendar_invitee_email":None},"text":B,"timestamp":"00:00:09"}]},
'granola api':{"transcript":[{"speaker":{"source":"microphone","attribution":"me","name":"Sam Ortiz"},"text":A,"start_time":"2026-12-21T15:00:10Z","end_time":"2026-12-21T15:00:14Z"},{"speaker":{"source":"speaker","attribution":"them"},"text":B,"start_time":"2026-12-21T15:00:16Z","end_time":"2026-12-21T15:00:22Z"}],"hasMore":True,"cursor":"abc"},
'granola text':{"id":"x","title":"Pilot","transcript":f" Me: {A}  Them: {B}  Me: {C} "},
'fireflies mcp':f"[00:03 - 00:08] Sam Ortiz: {A}\n[00:09 - 00:15] Dana Reyes: {B}\n[00:20 - 00:25] Sam Ortiz: {C}",
'fireflies api':{"data":{"transcript":{"title":"Pilot","date":1797865200000,"participants":["sam@acme.example,dana@hartley.example"],"meeting_attendees":[{"displayName":None,"email":"dana@hartley.example"}],"sentences":[{"index":0,"speaker_name":"Sam Ortiz","speaker_id":0,"text":A,"raw_text":A,"start_time":3.1,"end_time":8},{"index":1,"speaker_name":"Dana Reyes","speaker_id":1,"text":B,"raw_text":B,"start_time":9,"end_time":15}]}}},
'tldv':{"id":"a","meetingId":"m","data":[{"speaker":"Sam Ortiz","text":A,"startTime":3,"endTime":8},{"speaker":"Dana Reyes","text":B,"startTime":9,"endTime":15}]},
'gong one':{"callTranscripts":[{"callId":"1","transcript":[{"speakerId":"55","topic":"Intro","sentences":[{"start":3000,"end":8000,"text":A}]},{"speakerId":"66","topic":"x","sentences":[{"start":9000,"end":15000,"text":B}]}]}],"calls":[{"metaData":{"id":"1","title":"Pilot","started":"2026-12-21T10:00:00-05:00"},"parties":[{"speakerId":"55","name":"Sam Ortiz","affiliation":"Internal"},{"speakerId":"66","name":"Dana Reyes","affiliation":"External"}]}]},
'recall words':[{"participant":{"id":1,"name":"Sam Ortiz"},"words":[{"text":w,"start_timestamp":{"relative":3+i*.3},"end_timestamp":{"relative":3.2+i*.3}} for i,w in enumerate(A.split())]},{"participant":{"id":2,"name":"Dana Reyes"},"words":[{"text":w,"start_timestamp":{"relative":9+i*.3},"end_timestamp":{"relative":9.2+i*.3}} for i,w in enumerate(B.split())]}],
'zoom txt':f"[Sam Ortiz] 10:00:03\n{A}\n\n[Dana Reyes] 10:00:09\n{B}\n\n[Sam Ortiz] 10:00:20\n{C}\n",
'zoom tab':f"Sam Ortiz\t00:00:03\n{A}\n\nDana Reyes\t00:00:09\n{B}\n",
'read ai':f"0:03 Sam Ortiz:  {A}\n0:09 Dana Reyes: {B}\n0:20 Sam Ortiz: {C}",
'csv':f'start,end,speaker,text\n0:03,0:08,Sam Ortiz,"{A}"\n0:09,0:14,Dana Reyes,"{B}"\n',
'md bold':f"# Pilot\n\n**Sam Ortiz** (0:03): {A}\n\n**Dana Reyes** (0:09): {B}\n\n**Sam Ortiz** (0:20): {C}",
'md bold2':f"**Sam Ortiz:** {A}\n\n**Dana Reyes:** {B}",
'meet api':{"transcriptEntries":[{"name":"conferenceRecords/1/transcripts/2/entries/3","participant":"conferenceRecords/1/participants/9","text":A,"languageCode":"en-US","startTime":"2026-12-21T15:00:03Z","endTime":"2026-12-21T15:00:08Z"},{"name":"conferenceRecords/1/transcripts/2/entries/4","participant":"conferenceRecords/1/participants/8","text":B,"startTime":"2026-12-21T15:00:09Z","endTime":"2026-12-21T15:00:15Z"}]},
}


def mcp(*texts, **more):
    """An answer as MCP hands it over: a list of parts."""
    import json
    return dict({"content": [{"type": "text", "text": t if isinstance(t, str) else json.dumps(t)} for t in texts]}, **more)


_said = f"Me: {A}\nThem: {B}\nMe: {C}"
_fathom, _zoomed = SHAPES["fathom api"], SHAPES["zoom vtt"]
_notes = "Summary\n\nSetup time worries them.\n\nDetails\n\nPilot: it went well.\nBudget: forty-one thousand is approved for this.\n\nSuggested next steps\n\nDana Reyes: Will read the contract."
# What the recorders' connectors answer with. The fields named in their documents are used where there are any; how each one wraps or
# words the rest isn't documented anywhere, so these are made up on that pattern. No live accounts.
ANSWERS = {
"fathom, get transcript": mcp(_fathom),
"fathom, a line first": mcp("Transcript for recording 123:", _fathom),
"fathom, text with links": mcp(f"[@0:03](https://fathom.video/share/x?timestamp=3) - **Sam Ortiz (Acme)**\n\n{A}\n\n[@0:09](https://fathom.video/share/x?timestamp=9) - **Dana Reyes**\n\n{B}\n\n[@0:20](https://fathom.video/share/x?timestamp=20) - **Sam Ortiz (Acme)**\n\n{C}"),
"fathom, listed with its summary": {"items": [{"title": "Pilot", "recording_id": 123, "created_at": "2026-12-21T17:01:30Z", "recording_start_time": "2026-12-21T16:01:12Z", "calendar_invitees": [{"name": "Dana Reyes", "email": "dana@hartley.example", "is_external": True}], "default_summary": {"template_name": "general", "markdown_formatted": "## Summary\n" + "It went well. " * 40}, "action_items": [{"description": "Send the contract", "assignee": {"name": "Sam Ortiz"}}], **_fathom}], "limit": 10, "next_cursor": "eyJwYWdlX251bSI6Mn0="},
"granola, one string": mcp({"meeting_id": "m1", "title": "Pilot", "transcript": _said, "total_chunks": 1, "next_offset": None}),
"granola, one line": mcp({"id": "m1", "transcript": _said.replace("\n", "  ")}),
"fireflies, get transcript": mcp(f"title: Pilot\nid: abc\n[00:03 - 00:08] Sam Ortiz: {A}\n[00:09 - 00:15] Dana Reyes: {B}\n[00:20 - 00:25] Sam Ortiz: {C}"),
"fireflies, fetch": mcp({"id": "abc", "title": "Pilot", "date": 1797865200000, "summary": {"overview": "Setup time worries them. " * 30, "action_items": "**Sam Ortiz**\nSend the contract (00:20)"}, "sentences": [{"index": 0, "speaker_name": "Sam Ortiz", "text": A, "start_time": 3, "end_time": 8}, {"index": 1, "speaker_name": "Dana Reyes", "text": B, "start_time": 9, "end_time": 15}]}),
"otter, fetch": mcp({"id": "ot1", "title": "Pilot", "text": f"Sam Ortiz  0:03\n{A}\n\nDana Reyes  0:09\n{B}\n\nSam Ortiz  0:20\n{C}", "summary": "They like it. " * 40, "url": "https://otter.example/u/ot1", "metadata": {"action_items": ["Send the contract"]}}),
"zoom, recording resource": mcp({"meeting_uuid": "aB/+c==", "topic": "Pilot", "summary": "They like it. " * 60, "next_steps": [{"text": "Send the contract", "speaker": "Sam Ortiz", "start": 20}] * 30, "transcript": [{"speaker": "Sam Ortiz", "text": A, "start_time": "00:00:03"}, {"speaker": "Dana Reyes", "text": B, "start_time": "00:00:09"}]}),
"zoom, a transcript file": mcp({"file_name": "Pilot.vtt", "content": _zoomed}),
"gong, a page": mcp({"title": "Pilot", "started": "2026-12-21T15:00:00Z", "transcript": [{"speaker": "Sam Ortiz", "topic": "Intro", "text": A, "start": "0:03"}, {"speaker": "Dana Reyes", "topic": "Setup", "text": B, "start": "0:09"}], "has_more": False}),
"teams, read by address": mcp(SHAPES["teams vtt"]),
"meet, read from a drive": mcp({"fileContent": SHAPES["meet doc"]}),
"meet, notes and transcript in one": f"Dec 21, 2026\n\n{_notes}\n\n\U0001F4D6 Transcript\n\n00:00:00\n\nSam Ortiz: {A}\nDana Reyes: {B}\n\n00:05:00\n\nSam Ortiz: {C}",
"both kinds of content": dict(mcp("Done."), structuredContent=_fathom),
"the parts alone": mcp(_fathom)["content"],
"a string in result": {"result": _said},
"a string of a string": __import__("json").dumps(__import__("json").dumps(_fathom)),
"rpc": {"jsonrpc": "2.0", "id": 1, "result": mcp(_said)},
"prose around it": "Here is the transcript you asked for.\n\n```json\n" + __import__("json").dumps(_fathom, indent=1) + "\n```\nLet me know what else you need.",
"a resource": {"content": [{"type": "resource", "resource": {"uri": "x://1", "mimeType": "text/vtt", "text": _zoomed}}]},
}
SUMMARY = "is a summary"
NONE = "has no transcript"
MORE = "there is more"
FAILED = "answered with an error"
# ... and those that hold no call, with what has to be said about them
REFUSED = {
"fathom, get summary": (mcp({"summary": {"template_name": "general", "markdown_formatted": "## Summary\n\n**Pilot**: it went well.\n\n**Budget**: forty-one thousand is approved.\n\n## Next steps\n\n- **Sam Ortiz**: Send the contract"}}), SUMMARY),
"fathom, the same as text": ("# Meeting Purpose\n\nReview the pilot.\n\n## Key Takeaways\n\n- **Setup:** it took them four months last time.\n- **Budget:** forty-one thousand is approved for this.", SUMMARY),
"fathom, listed without": ({"items": [{"title": "Pilot", "recording_id": 1, "transcript": None, "default_summary": {"markdown_formatted": "It went well. " * 30}}]}, NONE),
"fathom, empty": (mcp({"transcript": []}), NONE),
"granola, get meetings": (mcp({"meetings": [{"id": "m1", "title": "Pilot", "notes": "Setup time worries them. " * 20, "summary": "They like it. " * 20}]}), SUMMARY),
"granola, first of two pages": (mcp({"meeting_id": "m1", "transcript": _said, "total_chunks": 2, "next_offset": 40000}), MORE),
"granola, the same in words": (mcp(f"total_chunks: 2\nnext_offset: 40000\n{_said}"), MORE),
"granola, no plan for it": (mcp("Transcripts are only available to paid Granola tiers. Upgrade your plan to read the transcript of any meeting, then try this tool again later.", isError=True), FAILED),
"fireflies, get summary": (mcp({"id": "abc", "title": "Pilot", "summary": {"keywords": ["pilot"], "overview": "Setup time worries them. " * 20, "shorthand_bullet": "**Setup** (00:09): four months"}}), SUMMARY),
"fireflies, api summary": ({"data": {"transcript": {"title": "Pilot", "summary": {"overview": "Setup time worries them. " * 20}}}}, SUMMARY),
"fireflies, nothing said": ({"data": {"transcript": {"title": "Pilot", "sentences": None, "summary": {"overview": "x " * 90}}}}, NONE),
"otter, search": (mcp({"results": [{"id": "ot1", "title": "Pilot", "summary": "They like it. " * 20, "outline": "Setup, then price. " * 10}], "next_cursor": None}), SUMMARY),
"zoom, assets": (mcp({"meeting_uuid": "u", "meeting_summary": {"summary_overview": "They like it. " * 30, "next_steps": ["Send the contract"]}, "recordings": []}), SUMMARY),
"zoom, next steps only": (mcp({"next_steps": [{"text": "Send the contract", "speaker": "Sam Ortiz", "start": 20}] * 3, "summary": "They like it. " * 9}), SUMMARY),
"gong, an answer": (mcp({"answer": "The buyer is worried about how long the setup takes. " * 5, "sources": []}), SUMMARY),
"gong, first page": (mcp({"title": "Pilot", "transcript": [{"speaker": "Sam Ortiz", "text": A}, {"speaker": "Dana Reyes", "text": B}], "pagination": {"has_more": True}}), MORE),
"meet, notes alone": (_notes, SUMMARY),
"an error": ({"error": {"code": 403, "message": "You don't have access to this recording, ask its owner to share it with you first. " * 3}}, FAILED),
"cut short by the client": ("The answer was truncated to fit.\n" + __import__("json").dumps(_fathom), MORE),
}
# lists of calls: what comes back, the ids to find in it, and whether another page follows
LISTS = {
"fathom": (mcp({"items": [{"title": "Pilot", "recording_id": 1, "created_at": "2026-12-21T17:01:30Z", "calendar_invitees": [{"name": "Dana", "id": 9, "title": "VP"}]}, {"title": "Vans", "recording_id": 2, "created_at": "2026-12-20T17:01:30Z"}], "next_cursor": "abc"}), ["1", "2"], True),
"granola": (mcp({"meetings": [{"id": "m1", "title": "Pilot", "date": "Dec 21, 2026 3:00 PM"}], "folders": [{"id": "f", "title": "Sales"}], "next_cursor": None}), ["m1"], False),
"fireflies": ([{"id": "abc", "title": "Pilot", "date": 1797865200000, "summary": {"overview": "x"}}], ["abc"], False),
"otter, stopped early": ({"results": [{"id": "ot1", "title": "Pilot", "start_time": "2026-12-21T15:00:00Z"}], "pagination_completion_reason": "time_limit"}, ["ot1"], True),
"otter, all of it": ({"results": [{"id": "ot1", "title": "Pilot"}], "pagination_completion_reason": "all_results_returned"}, ["ot1"], False),
"zoom": (mcp({"from": "2026-12-01", "next_page_token": "", "meetings": [{"uuid": "aB/+c==", "id": 555, "topic": "Weekly", "start_time": "2026-12-21T15:00:00Z", "recording_files": [{"id": "r", "file_type": "TRANSCRIPT"}]}, {"uuid": "dE==", "id": 555, "topic": "Weekly", "start_time": "2026-12-14T15:00:00Z"}]}), ["aB/+c==", "dE=="], False),
"a drive": ({"files": [{"id": "d1", "name": "Pilot - Transcript", "createdTime": "2026-12-21T16:00:00Z"}], "nextPageToken": "t"}, ["d1"], True),
"nothing": (mcp({"items": [], "next_cursor": None}), [], False),
}
