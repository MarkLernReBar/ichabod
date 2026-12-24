# Fetching calls from a recorder

Read the first part and theirs. **Documented** means the maker's own pages said so in December 2026. **Unknown** means nobody has published it, or only others report it: find out from the first answer and don't state it as a fact. None of this was tried on a live account. Trust a tool's own description over this page.

`C` is the command from the calls skill.

## The same for all of them

1. `C new fathom` says which day to list from. It goes back two weeks before the newest call here, because some arrive late. After a longer break, or if someone added calls by hand since the last catch-up, go back further.
2. List everyone's calls from that day, not only the user's, if they want the team's. Save each page as it came, and fetch until no more follow. A filter that silently stops looks like a quiet week.
3. `C new fathom page1.json page2.json` names those that aren't here. It understands the list if it is JSON. If not, name them: `C new fathom:123 fathom:124`. The ids it prints are what `--source` takes.
4. Internal and personal ones would come back every time. `C forget fathom:123 --yes` on an id that isn't here only keeps it out.
5. For each: the **full transcript**, never a search result or an answer to a question. Then `C add t.json --source fathom:123 --title "..." --at <its start, from the list> --person ...`, with the people from the list or the calendar.
6. More to come? It says so for the marks it knows (`hasMore`, `next_offset`, a cursor). Look yourself too: does the last line sound like the end, and the length fit the meeting? Then join the pages.

- **No transcript yet:** leave it. It wasn't filed, so it is still new next time. Don't fetch a meeting that is still going on.
- **Times:** give `--at` the start with its zone, `2026-12-21T15:00:00Z`. The team's zone decides the day. If a filter takes only a day and its zone is unknown, list from one day earlier.
- **Two recorders, or two people who each recorded it:** each has its own id. It shows once both are in.
- **`LEFT OUT`, `THERE IS A HEADING IN IT`:** notes stood next to the transcript. Look at the file: were those words said or not?
- **It can't be done:** say why in one line (their plan, an admin's setting, someone else's call) and what works today: open the call in the recorder, copy or download the transcript, paste it here.

## Fathom: `fathom:<recording id>`

- **List:** by date, recorder and team, with cursor pages. Documented. One request may return few, about ten: reported by others.
- **Transcript:** by recording id. Speakers and times from the start are in it, the times as links in the connector. Documented. The day isn't, so `--at`.
- **Watch for:** the number in a call's link is a *call id*, not the recording id. A tool turns one into the other. Documented. In its API the date filter goes by when Fathom made the entry, not when the call began or was shared: a call shared weeks later may need a list from further back. Fathom says the assistant fetches at most three transcripts for a question: go on in rounds of three.
- **Plans:** its API is on all of them; of the connector it doesn't say. Only calls the user recorded or that were shared with them are seen.

## Granola: `granola:<meeting id>`

- **List:** search or list meetings by date, with cursor pages. Reported by others that connect to it. **Always give the dates**: with none, it lists only the last 7 days.
- **Transcript:** by meeting id, about 40,000 bytes at a time, so an hour's call takes more than one: ask again from `next_offset`, with the same choice of timestamps, and join. Reported by others.
- **Watch for:** without speaker tags everyone else is `Them` and the user is `Me`. With them (Meet, Zoom or Teams, desktop app) there are names. Several buyers under `Them` are one voice here: say so, and don't guess who spoke. Back-to-back calls can run into one transcript. It reads one workspace at a time; switching it also switches the user's app, so ask first. Documented.
- **Plans:** the free one gives no transcripts, and only 30 days of notes. On Enterprise an admin can turn them off. Documented.

## Fireflies: `fireflies:<transcript id>`

- **List:** `fromDate`, at most 50 at a time, then `skip` 50 and on until fewer come back. Nothing says that it tells you when there are more. Ask for `format` json: its default (`toon`) is a layout this can't read. Documented.
- **Transcript:** by id: `[00:05 - 00:08] Speaker: words`. Documented.
- **Watch for:** `is_live` true means the call is still going on and this is only what was said so far. Leave it for later.
- **Unknown:** which plans give this. The time zone of `fromDate`. If two teammates' notetakers in one meeting make two entries.

## Otter: `otter:<id>`

- **List:** its search with no words and `created_after` (`YYYY/MM/DD`), at most 25 at a time, with `next_cursor`. When it stops, any reason other than `all_results_returned` means it isn't all of them: narrow the days. Reported by others from the tool's own description.
- **Transcript:** its fetch, by the id from the search. Names and times are in it, and a summary too: only the transcript is filed. Otter documents that fetch gives the full transcript of what the user recorded or was shared with them.
- **Watch for:** its own idea of "today" is Pacific time.

## Zoom: `zoom:<meeting UUID>`

- **List:** search meetings (`from` and `to` in UTC, a page token that lasts 15 minutes), and the list of cloud recordings. Documented. Use both: each can miss calls the other has, and the recordings are only those of the user who signed in, not the team's. An empty search isn't proof, users report.
- **Transcript:** the recording's resources, by UUID. Documented that a transcript is among them, not in what form. The meeting's *assets* are a summary and links.
- **Watch for:** the meeting **number** is the same for every call in a series. Always the UUID, or next week's call counts as already here. My Notes are notes, not the transcript.
- **Plans:** needs a cloud recording with transcription on. Meetings without one are reported to give nothing here, even when the transcript can be downloaded from Zoom's web page: then ask for that `.vtt`.

## Gong: `gong:<call id>`

- **In Claude's directory** it was listed with three tools that answer questions about an account or a deal. Those answers are Gong's words, not the buyer's. Never file one.
- **Gong's own pages** also document a tool for finding calls and one for the transcript, a page at a time, for someone who signs in as themselves. A company-wide sign-in has only the answers. Look at the tools you have. If the transcript is there: the call search looks back only 30 days unless given dates and sees one workspace at a time (a tool lists them), the transcript's start time is in UTC, and fetch every page and join. Documented.
- **None there?** Their admin can turn on personal access, or export: a spreadsheet with a call to a row, or the JSON of Gong's API, goes straight in.
- **Credits:** running one of Gong's agents costs credits. Documented. Don't: none is needed here. Unknown for the other tools, so ask before fetching months of calls.

## Google Meet, in Drive: `meet:<file id>`

- **List:** files in the drive with "Transcript" in the name, created since that day. Since July 2026 they are in a folder "Google Meet", one folder for each meeting, and one for all of a repeating meeting; older ones in "Legacy Meet Recordings". Attendees may have only shortcuts: use the id of the file itself. Documented.
- **Transcript:** read the file's text, or download it as Word. In the exports seen, names are in it and the times stand apart from the words, every few minutes. Google doesn't document the layout.
- **Watch for:** "Notes by Gemini" is a summary, unless a transcript is in the same file: then only that part is filed. Stopped and started again makes two files of one call: join them. If the text looks cut off, download it instead.
- **Plans:** Business Standard and up, and a few others such as Workspace Individual, on the organizer's account, and someone has to turn it on in the call. The file is the organizer's: the user may have to ask for it. Documented.

## Microsoft Teams, in Microsoft 365: `teams:<transcript or file address>`

- **List:** the calendar for that day on, for meetings with people outside. Then try to read the meeting's transcript by its address. Claude's own pages list a permission to read transcripts and a tool that reads things by address, but not that it reads these, nor how to find the address: look in what the calendar event returns. Also search OneDrive and SharePoint for a saved `.vtt` or `.docx`.
- **Watch for:** a transcript with no names. Names are a separate setting, off at first. People can also hide theirs. Place the voices with `C who` or ask. A series has one calendar entry and a transcript for each day: the id has to be the transcript's.
- **It is off at first:** a Teams admin has to turn on "Microsoft Graph access" for transcripts, and approve the permission to read them. A personal Microsoft account can't. Until then the organizer can download it from the meeting's Recap. Documented.

## Where this comes from

The makers' help and developer pages: developers.fathom.ai, docs.granola.ai, docs.fireflies.ai, help.otter.ai, github.com/zoom/skills, help.gong.io, support.google.com/meet, support.claude.com. "Reported by others": docs.composio.dev, docs.scalekit.com, devforum.zoom.us.
