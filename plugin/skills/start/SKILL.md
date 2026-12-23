---
name: start
description: >
  Sets up Ichabod: who is on the team, where call transcripts come from, and the first calls
  read. Use when the user says "set up Ichabod", "analyze my sales calls", "replace Gong",
  "connect my call recordings", or has just installed Ichabod and has no calls folder yet.
---

# Start

Get from nothing to "here is what is wrong with your deals" in one sitting. Ask as little as possible.

1. **Where it lives.** A folder that stays: one the user has connected or is working in, in a subfolder called `calls`. Look for a `calls.json` there first; if there is one, use it.
   Nowhere lasting to write? Say plainly that this will vanish with the conversation and that connecting a folder fixes it. Carry on if they want a look.
2. **Where calls come from.** Any recorder will do, Ichabod doesn't record. See what is connected: Claude's own meeting notes, Zoom, Fathom, Granola, Fireflies, Otter, tl;dv, Read AI, Google Meet or Teams transcripts in a drive, Gong itself. Pasted text and files work too.
   Nothing connected and nothing pasted? Ask which one they use and suggest that connector.
3. **Who is on the team.** Take the user's name and email from what you can see (the recorder's account, their calendar), and colleagues who host calls. Confirm the list in one line, don't interview.
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder> init --name "Acme sales" --team "Sam Ortiz <sam@acme.com>" --team "..."`
4. **Bring in the last 30 days**, at most 20 calls with people outside the company. Follow `${CLAUDE_PLUGIN_ROOT}/skills/calls/SKILL.md` to add and read them. More than ten? Read the ones on open deals first and say how many are left.
5. **Deals.** If a CRM is within reach (Horseman, HubSpot, Salesforce), take each deal's amount, stage, close date and owner from there. Otherwise ask for those once, in one list, after showing what the calls gave.
6. **Show it.** Lead with the two or three things they didn't know: a deal the buyer never put a date on, a promise that was missed, a rival mentioned twice. Quote the words. Then `view`, and share the page.

If they are coming from Gong: its connector or an export brings old calls over. Say before they cancel that Ichabod doesn't record, so another recorder has to.

Recording needs everyone's consent in many places. If they ask whether they may record, say it depends on where people are, and to ask before every call.
