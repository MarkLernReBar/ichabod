---
name: follow-up
description: >
  Writes the follow-up after a sales call and the prep before the next one, from what was
  actually said. Use when the user says "write the follow-up", "recap email", "prep me for my
  call with", "what should I ask", "what did we promise", or "hand this account over".
---

# Follow-up and prep

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. If the call isn't in yet, add and read it first (`${CLAUDE_PLUGIN_ROOT}/skills/calls/SKILL.md`). No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

**Follow-up.** Short enough to read on a phone. Their problem in their words, what each side agreed to do with dates, one question if something important is still unknown. Nothing that wasn't said, no prices or promises the user didn't make. If nothing was agreed, end on the one question that gets a next step. A promise with no content ("we can sort that") needs an answer before it goes out: tell the user what to find out. Sign it as whoever was on the call. Leave a draft; the user sends it. `C deal <deal>` says `DO NOT CONTACT` for somebody? They get no mail: address it to the others, or tell the user.

**Prep.** `C deal <deal>`, then the last call. On one screen:
- What to get out of this call: the one unknown that matters most.
- What they said last time, quoted, and what we promised and whether it was done.
- What they were worried about and left unanswered.
- Three questions, written to be said out loud, for what the buyer hasn't told us. Never ask what they have already answered.

**Handover.** The deal, everyone on it, what was promised, what they care about, in the buyer's own words, with the calls to listen to.
