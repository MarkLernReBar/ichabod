---
name: forecast
description: >
  Forecasts the quarter from what buyers said on calls and sets it against what reps are
  calling. Use when the user says "forecast", "will we hit the number", "what will close this
  quarter", "is this commit real", or "forecast call prep".
---

# Forecast

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

`C forecast`, or `--by 2026-01-31`. Bring amounts, close dates and the reps' own calls from the CRM first if it is connected.

- **Backed by the buyer**: they told us who signs, when they need it and that there is money; there is a dated next step; nothing serious is wrong.
- **Partly backed**: they have told us at least half of what matters.
- **Taken on trust**: the rest. It may well close. Nobody on the buying side has said why it would.

Ask what the target is, and what has already closed, if they haven't said: neither is stored here. Give the number that is backed, the gap to the target if there is one, and the two or three deals that decide it, each with the one thing to find out this week. `THE REP CALLS THIS COMMIT` on a deal that isn't backed is the most useful line there is: lead with it.

Never multiply amounts by made-up odds, and never promise a number. If deals have no amount, no date or no calls, say how much of the pipeline that is, because the forecast can't see it.
