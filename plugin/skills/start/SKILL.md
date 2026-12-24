---
name: start
description: >
  Sets up Ichabod: who is on the team, where call transcripts come from, and the first calls
  read. Use when the user says "set up Ichabod", "analyze my sales calls", "replace Gong",
  "connect my call recordings", "what do I do?", or has just installed Ichabod and has no calls
  folder yet.
---

# Start

Get from nothing to "here is what is wrong with your deals" in one sitting. Ask as little as possible.

**"What do I do?"** One line back: "Paste a sales call here, or drop in the file, and I'll tell you what the buyer really said." With a call in hand, the user's name is enough: do 1 and 3, read it, show what you found. Then three things to say next: "what should I do today?", "which deals are at risk?", "prep me for my call with...". The rest below can wait.

1. **Where it lives.** Look for what is already there first: a folder with a `calls.json`, or an artifact of theirs named "<Business> calls". Found one? Use it.
   - A folder that stays, one the user has connected or is working in: use a subfolder called `calls`.
   - No such folder, as in most chats: it lives on a private page of theirs, with its own database, which any later chat and their phone can open. Work in a folder here and follow `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` to create the page once the first calls are read, and send it up before you reply. Tell them; don't ask.
   - Neither a lasting folder nor a way to publish a page with a database? Say plainly that this will vanish with the conversation and that connecting a folder fixes it. Carry on if they want a look.
2. **Where calls come from.** Any recorder will do, Ichabod doesn't record. See what is connected: Claude's own meeting notes, Zoom, Fathom, Granola, Fireflies, Otter, tl;dv, Read AI, Google Meet or Teams transcripts in a drive, Gong itself. Pasted text and files work too.
   Nothing connected and nothing pasted? Ask which one they use and suggest that connector.
   Before you promise anything, look up theirs in `${CLAUDE_PLUGIN_ROOT}/skills/calls/recorders.md`: some give transcripts only on a paid plan (Granola), only once an admin allows it (Teams), or only answers and no transcript (Gong, depending on how it was set up). If so, say it now, with what works today.
3. **Who is on the team.** Take the user's name and email from what you can see (the recorder's account, their calendar), and colleagues who host calls. Confirm the list in one line, don't interview. An email you don't know can wait: a name is enough. Set the currency they sell in; without it, it is dollars. Set their time zone, or an evening call lands on the next day.
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder> init --name "Acme sales" --currency GBP --timezone Europe/London --team "Sam Ortiz <sam@acme.com>" --team "..."`
4. **Bring in the last 30 days**, at most 20 calls with people outside the company. Follow `${CLAUDE_PLUGIN_ROOT}/skills/calls/SKILL.md` and `several.md` beside it.
5. **Deals.** If a CRM is within reach (Horseman, HubSpot, Salesforce), save its answer or its CSV export to a file (from Horseman, `crm.py handoff out --open --out deals.json`; its folder has a `calls.json` of its own, so keep the calls in another) and bring all the deals in at once: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder> deals --load deals.csv`. It takes name, account, stage, amount, close, owner, forecast category and the CRM's own id, and matches by that id from then on. Otherwise ask for those once, in one list, after showing what the calls gave. Ask for this quarter's target along with it, and keep it: `... target 500000`. In the quarter's last weeks, ask for the next one's: `... target 500000 --by 2027-03-31`. No target is fine.
6. **Show it.** Lead with the two or three things they didn't know: a deal the buyer never put a date on, a promise that was missed, a rival mentioned twice. Quote the words. Then give them the live page, or `view` when it lives in a folder.

If they are coming from Gong: an export brings old calls over, and so may its connector if it gives transcripts. Say before they cancel that Ichabod doesn't record, so another recorder has to.

If `python3` isn't found, as on some Windows machines, use `python`.

Recording needs everyone's consent in many places. If they ask whether they may record, say it depends on where people are, and to ask before every call.
