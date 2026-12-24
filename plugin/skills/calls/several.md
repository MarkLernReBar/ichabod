# Many calls, or many deals

`C` is the command from the calls skill.

## Many calls at once

- One answer or spreadsheet that holds several calls is filed as several: `C add export.csv`, without `--source`, `--title` or `--at`. If the sheet has a call under several deals, `C read` shows them all.
- If one fails, the rest still go in and it says which.
- Read those on open deals first, a deal's calls oldest first. Write each note from its own transcript, even if you save several at once.
- Say how many are left unread.

## One call about several deals

List them all, `"deal": ["Hartley fleet rollout", "Hartley fuel cards"]`, and give every fact, topic, next step and suggestion its own `"deal"`: one name, or a list if it is true of both. A deal missing from the list never hears what was agreed on that call. A passing mention isn't enough.

Two customers on one call? `account` holds one name, and new deals all get it. Put the other right afterwards: `C deal "Marlow fuel cards" account="Marlow Foods"`.

`Was it about these too?` Write the note again with both if it was, or `C only <call>` if it wasn't, and it stops asking. `C check` asks the same about calls read earlier. Never answer `only` for a call you haven't read.
