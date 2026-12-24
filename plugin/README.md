# Ichabod

Your sales calls, read closely. Free, and it lives in Claude.

Ichabod reads the transcripts your recorder already makes and tells you which deals are real, what nobody has asked, and one thing to do better next time.

- **The recorder you have.** Zoom, Fathom, Granola, Fireflies, Otter, tl;dv, Teams, Google Meet, Gong, Claude's own meeting notes, or pasted text. Captions, Word, CSV, JSON or plain text.
- **Every claim has a receipt.** Each fact, worry and next step carries the exact words, and a script checks that they were really said, by whom, and that no "not" was left out. If they weren't said, it isn't saved.
- **The buyer said it, or you did.** It keeps the two apart. A forecast built on what your own reps said is a hope.
- **One call, several deals.** When a call covers more than one, each deal gets its own facts, worries and next steps from it.
- **Works beside your CRM.** Deals come in from any CRM as JSON or CSV, and what buyers said goes back out the same way, matched by the CRM's own id.
- **Coaching from your own calls**, against your earlier ones, not an industry average.

To install it: `/plugin marketplace add MarkLernReBar/ichabod`, then `/plugin install ichabod@ichabod`.

Say **"set up Ichabod"**, or paste a transcript and say "read this call".

- **Nothing to lose.** Keep it in a folder, or on a private page of your own that opens on your phone and that any later chat can pick up. Paste a call, change a deal or tick off a promise there, and Claude files it the next time you ask.

## What it doesn't do

It doesn't record, dial, send email sequences or run while nobody has asked it to, unless you schedule it. It reads what the transcript says: if the recorder misheard, so did Ichabod. A call scored by an AI is a way to start a conversation with someone, not a way to rate them.

## What is proven, and what isn't yet

This is a free beta. Be as skeptical of it as it is of your forecast.

- **Tested:** the scripts on Linux, Mac and Windows; one made-up call in 25 layouts, taken from what each recorder documents or exports, and 8,800 damaged versions of them; 1,500 hour-long calls in one folder; fourteen commands writing to one folder at once; seven new-user trials, three of them on this version, where Claude started from nothing, including garbled text, a transcript with instructions hidden in it and a request to erase a customer.
- **Not proven yet:** calls from a real sales team over a real quarter, a live connection to each recorder, and a team sharing one page. How well it reads a call depends on Claude, so check the quotes before you act on something that matters. The script proves the words were said, not that Claude understood them. They are one tap away.

Found something wrong? [Open an issue](https://github.com/MarkLernReBar/ichabod/issues). Leave real customer names and transcripts out of it.

## Your data

Everything is plain text in one folder of yours, or in the database of one private Claude page of yours. People you add to that page as Contributors can see and change all of it. The scripts use Python's standard library, make no network connections and read no passwords. Transcripts hold what other people said: share the folder with care, tell people when you record, and ask it to erase a call or a whole deal for good, from the folder and the page.

MIT license. Not affiliated with any of the products named here.
