---
name: forecast
description: >
  Forecasts the quarter from what buyers said on calls and sets it against what reps are
  calling. Use when the user says "forecast", "will we hit the number", "what will close this
  quarter", "is this commit real", "our target is", "what changed since last week", or "forecast
  call prep".
---

# Forecast

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

`C forecast`, or `--by 2026-01-31`. Bring amounts, close dates and the reps' own calls from the CRM first if it is connected.

- **Backed by the buyer**: they told us who signs, when they need it and that there is money, and none of what they said stands against it; a coming step has a date in their own words, not only our promise; nothing serious is wrong, like a promise of ours that is late since the last call, or a buyer's date after the close date. A late promise from an earlier call is shown beside the deal and lowers nothing: ask whether it was kept. Their words are printed under each: **read them**. If they don't say what the line claims, say so, take the deal out of the number, and write that call's note again.
- **Partly backed**: they have told us at least half of what matters, or who signs, when and the money.
- **Taken on trust**: the rest. It may well close. Nobody on the buying side has said why it would.

**The target** is kept with the settings: `C target 500000` for this quarter, `--for Sam` for one person's own, `--by 2027-03-31` for another quarter, with `--from` when it isn't the calendar's. `C target` lists them, `C target none` takes one away. If the forecast says there is none, ask once and set it (near the quarter's end, the next one's too); never work one out.

Give what is won, what is in deals the buyers back (the amounts are the deals' own: if the buyer named another, say so), the gap to the target, and the two or three deals that decide it, each with the one thing to find out this week. The gap counts only what is won or backed: say what is on trust beside it, never as part of it. Other currencies stay out of the gap and are named; don't convert them unless the user gives a rate. `THE REP CALLS THIS COMMIT` on a deal that isn't backed is the most useful line there is: lead with it.

**What changed**: `C forecast --since 2026-12-01`, or `2w`. Lead with what moved the number: won, lost, moved out. Backing and warnings come second: "then" is worked out from the calls held before that day, not from what was shown on it, so never say "we told you" from it. Amounts and dates are compared from the day they were written here, so on the first day only backing and warnings are.

When the buyer named another amount or date than the CRM's, it is printed under the deal: give both, and ask which one to use. Calls waiting to be read are named too: read them first, or say that the number is without them.

Never multiply amounts by made-up odds, and never promise a number. If deals have no amount, no date or no calls, say how much of the pipeline that is.
