---
name: ask
description: >
  Answers questions across every call: what customers say about a rival, price or feature, how
  often it comes up, on which deals, in their exact words. Use when the user says "what are
  customers saying about", "who mentioned", "how often does X come up", "find the call where",
  "why are we losing", "top objections", or "voice of the customer".
---

# Ask

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

- `C said`: what buyers keep raising, by calls and deals (`--type objection`, `--since 2026-10-01`). For worries the count is of calls where it was raised. A call where they only said it was settled isn't one of them; "left unanswered" and "settled on" say how it stands now. Give both: "raised on 6 calls, still open on one deal".
- `C find samsara`: the exact words, everywhere (`--side them`, or several spellings at once, `C find samsara "sam sara" --any`). People say things many ways, and transcripts misspell names: search two or three versions before you say it never came up.
- `C moments`: the parts kept for training.
- `C read <call> --from 40 --to 60`: around a line. Read it before quoting: "we'd never use them" and "we use them" both match.

Answer with the count, out of how many calls, then two or three quotes with who and when. Count calls or deals, never lines. A few calls is a few calls: "3 of 9", not "33%".
Say when calls haven't been read yet, because `said` only knows the ones that have.

To watch for something from now on, add it to the trackers: `C config trackers -`, with the whole list as JSON.
