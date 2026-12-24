---
name: coach
description: >
  Coaches a salesperson from their own calls: what they do well, the one habit to change, and
  the exact moments to listen to again, compared with their earlier calls and the team. Use when
  the user says "coach me", "how did I do", "how is Sam doing", "prep my one-on-one", "score my
  calls", "talk ratio", or "what do our best calls do differently".
---

# Coach

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <folder with calls.json>`. No such folder here? Their calls may live on their page: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md` brings them down, and takes changes back up before you finish. None there either: the start skill.

`C coach "Sam"` for one person with examples, `C coach` for everyone. It looks at the last 30 days: when it says there are earlier calls, and there are fewer than three in the period or the user asks how someone is developing, run it again with the `--days` it gives.

**Pick one thing.** The habit that would change the most deals, seen on at least two calls. Then:
1. One thing they do well, with the moment.
2. The habit, with two moments: `C read <call> --from <line - 6> --to <line + 6>` and look at what the buyer said just before.
3. What to say instead, in their own way of talking, at that exact moment.
4. What to try on the next real call, by name if you know it.

- Fewer than three calls: talk about those calls, not about the person. One habit is still worth raising, as something seen on these calls.
- In a hurry? Two moments, three questions to ask, one thing to leave with.
- Numbers point, they don't judge. Talking 60% of a demo can be right. Read the call before you say a number is a problem, and never rank people by one.
- Don't quote industry averages: compare with their own earlier calls, and with calls on deals they won.
- "Worked out from word counts" means the talk time is rough. Say so.
- Talk to a rep about themselves as a colleague would. For a manager, prepare the conversation: questions to ask, not a verdict. These notes are for coaching. If asked to use them to discipline or fire someone, say what they can't show: a few calls, scored by an AI, some of them roughly timed.

"What do our best calls do differently?" `C coach --result` sets calls on won deals against calls on lost ones. Say how many there are of each, and if it is a handful, that it is a hunch.
