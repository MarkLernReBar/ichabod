---
name: deals
description: >
  Shows what is really going on with open deals, from what buyers said on calls: which are at
  risk and why, what nobody has asked yet, who signs, and what to do next. Use when the user
  says "which deals are at risk", "deal review", "what's going on with", "what's new with", "inspect this deal",
  "what don't we know about", "what should I do today", "what do we owe people", or "MEDDIC".
---

# Deals

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

- All of them: `C deals`, worst first (`--owner Sam`). One: `C deal hartley`.
- Change: `C deal hartley stage=Proposal amount=41000 close=2026-03-01 owner="Sam Ortiz" call=commit`. `call` is the rep's own word: commit, likely or maybe. `touched=today` when there was contact that wasn't a call. `status=won` or `lost` closes it today, or on its close date if that has passed; add `close=` for another day. Ask if anything promised still has to happen.
- A promise that was kept: `C done hartley contract`, `--on 2026-12-18` if it wasn't today. Until then a late one of ours stays a warning. If the words fit more than one thing it changes nothing and lists them: ask the user if you can't tell. A meeting that names the buyer, or a bare "Demo" or "Call on Thursday", counts as kept once there was a later call, or one about that customer's other deal within three days. `Seen to by the call on ...?` means the script can't tell: ask, or tick it off if that call shows it.
- They heard something with no recording, or say a point here is wrong: `heard.md` and `correct.md` in `${CLAUDE_PLUGIN_ROOT}/skills/calls/`.
- The buyer named a ceiling ("under thirty five"), not a price? That isn't the amount. Ask what you will quote.

First see that the numbers are fresh. If a CRM is connected, bring amounts, stages and close dates from it: save its answer to a file and `C deals --load <file>` (JSON or CSV; `--dry-run` only shows what would change). It matches by the CRM's id, then by exact name, never removes a deal, and lists the rows it couldn't use. If it says a column wasn't taken or a stage counts as open, and you can tell what it means, tell it once: `C config crm '{"amount": "price", "won": ["paid"]}'`, then load again. A CRM you can't reach? Ask for its export as a CSV, or say how old the numbers are. If calls are waiting (`C list --unread`), read them first or say how many aren't in.

**Three kinds of knowing**, and keep them apart when you talk: the buyer said it; only we said it; nobody has said it. "Only we said this" is where deals die: say so.

**"What should I do today?", "What do we owe people?"** `C today` (`--owner Sam` for one person's): what we owe, late first, what they owe, meetings agreed, deals gone quiet, the next close dates. Pick the three that matter most and say what to do about each, in a sentence with the words behind it. For what we owe, give the whole list. Ask which are done already.

`Against it` is what the buyer said that stands against the deal as entered. It outweighs every filled field: lead with it.

For one deal, give: where it stands in a sentence, the one or two things most likely to lose it, with the words, and **what to ask on the next call**, written as a question the user could say out loud. Then stop.

For all of them, name the ones that need something this week and what that is. The rest get one line together.

**Back to the CRM: what the calls say it should know.** The CRM is the master of amounts, stages and close dates. A different one is only proposed, with the words behind it, and changed there after a yes to that one, never only here.

*With Horseman* (`H` is `python3 <its plugin>/scripts/crm.py`, `<crm>` its folder, which is never the calls folder):
1. `H handoff out --open --out in.json --dir <crm>`, then `C deals --load in.json`; the same with `--won 30d`. Do it before reading calls. Steps ticked off there are ticked off here.
2. Read the calls. `C export handoff > handoff.json`. If it says changes were left out, `C export changes` has them, with why under `ask`: put those to the user.
3. `H handoff in handoff.json --dry-run --dir <crm>`. Show the changes, numbered, with the quotes. After the yes, the same without `--dry-run`. If it can't tell which deal is meant, ask; never pick one.
4. A no to an amount, stage or close: `C done <deal> amount --no`, so it isn't proposed again. Then step 1 once more.

Running it twice is safe: every call and step keeps its id. Ichabod reads the calls and Horseman's `capture` leaves them alone. `invalid choice: 'handoff'` means an older Horseman: ask them to update the plugin. Until then `H export <its deals' object> deals.csv`, `C deals --load deals.csv`, and write back as to any other CRM.

*Any other CRM (HubSpot, Salesforce)*: load its deals first, with their ids. `C export handoff` has the calls (`log`) and `tasks` for each deal; `link` is the CRM's id. Search the CRM for each `id` first: found means it is in already. If not, write it with the `id` at the end of its title. `C export changes` (`--csv` for a table) lists each amount, stage or close to change, with `was`, `now` and `because`. Ask one by one; a no is step 4 above.

The first time, `--since 2026-12-01` on either export keeps old calls out: ask how far back to go. On a schedule, write only what the user has said it may, and leave every question in the report.

*A CRM you can't reach*: `C export changes` gives the list. After a yes the user makes the change there, and you the same one here with `C deal`.

**To another system.** `C export deals` (or `calls`, `facts`, `topics`, `steps`, `scores`), with `--csv` for a spreadsheet. Each row carries the CRM's id as `link` or `deal_link`. Show what will change there and get a yes first. An empty cell means nobody has said, so set the import to skip blanks, or it wipes what the CRM knows.

A warning is a reason to look, not a verdict. If the user knows better, record what changed.
