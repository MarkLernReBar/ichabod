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
