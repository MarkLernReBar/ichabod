---
name: deals
description: >
  Shows what is really going on with open deals, from what buyers said on calls: which are at
  risk and why, what nobody has asked yet, who signs, and what to do next. Use when the user
  says "which deals are at risk", "deal review", "what's going on with", "what's new with", "inspect this deal",
  "what don't we know about", or "MEDDIC".
---

# Deals

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

- All of them: `C deals`, worst first (`--owner Sam`). One: `C deal hartley`.
- Change: `C deal hartley stage=Proposal amount=41000 close=2026-03-01 owner="Sam Ortiz" call=commit`. `call` is the rep's own word: commit, likely or maybe. `touched=today` when there was contact that wasn't a call. `status=won` or `lost` closes it today; add `close=` for another day. Ask if anything promised still has to happen.
- A promise that was kept: `C done hartley contract`, `--on 2026-12-18` if it wasn't today. If the words fit more than one thing it changes nothing and lists them: pick with more words, `--step`, `--worry` or `--call`, and ask the user if you can't tell.
- The buyer named a ceiling ("under thirty five"), not a price? That isn't the amount. Ask what you will quote.

First see that the numbers are fresh. If a CRM is connected, bring amounts, stages and close dates from it: save its answer to a file and `C deals --load <file>` (JSON or CSV). It matches by the CRM's id, then by exact name, never removes a deal, and lists the rows it couldn't use. If calls are waiting (`C list --unread`), read them first or say how many aren't in.

**Three kinds of knowing**, and keep them apart when you talk: the buyer said it; only we said it; nobody has said it. "Only we said this" is where deals die: say so.

For one deal, give: where it stands in a sentence, the one or two things most likely to lose it, with the words, and **what to ask on the next call**, written as a question the user could say out loud. Then stop.

For all of them, name the ones that need something this week and what that is. The rest get one line together.

**To another system.** `C export deals` (or `calls`, `facts`, `topics`, `steps`, `scores`), with `--csv` for a spreadsheet. Each row carries the CRM's id as `link` or `deal_link`, so what buyers said can be written back to the right deal: show the user what will change in their CRM and get a yes first. An empty cell means nobody has said, so set the import to skip blanks, or it wipes what the CRM knows.

A warning is a reason to look, not a verdict. If the user knows better, take it and record what changed.
