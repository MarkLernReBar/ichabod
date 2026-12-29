# Ichabod

Your sales calls, read closely. Free, and it lives in Claude.

Ichabod reads the transcripts your recorder already makes and tells you which deals are real, what nobody has asked, and one thing to do better next time.

- **The recorder you have.** Zoom, Fathom, Granola, Fireflies, Otter, tl;dv, Teams, Google Meet, Gong, Claude's own meeting notes, or pasted text. Captions, Word, CSV, JSON or plain text.
- **Every fact has a receipt.** Each fact, worry and next step carries the exact words. A script checks that they were really said, and by whom, and refuses a quote that cuts off the "not" that turns it round. If the words weren't said, it isn't saved. Then Claude is made to look at each one again beside the full sentence it came from.
- **The buyer said it, or you did.** It keeps the two apart. A deal is backed only when the buyer has said who signs, when and with what money, nothing they said stands against it, and they agreed to a next step with a date. The words are printed under it.
- **A target, and what changed.** Set the number for the quarter once. The forecast gives the gap, and what moved since last week.
- **Nothing promised gets lost.** "What should I do today?" lists what you owe, what they owe you, and which deals have gone quiet, across every deal.
- **One call, several deals.** When a call covers more than one, each deal gets its own facts, worries and next steps from it.
- **Works beside your CRM.** Deals come in from any CRM as JSON or CSV, and what buyers said goes back out the same way, matched by the CRM's own id. With Horseman CRM it is one file each way. A new amount, stage or date is only proposed, with the quote: your CRM stays in charge.
- **Coaching from your own calls**, against your earlier ones, not an industry average.

To install it: `/plugin marketplace add MarkLernReBar/ichabod`, then `/plugin install ichabod@ichabod`.

Say **"set up Ichabod"**, or paste a transcript and say "read this call".

- **Nothing to lose.** Keep it in a folder, or on a private page of your own that opens on your phone and that any later chat can pick up. Paste a call there and Claude gives you a first reading on the spot, showing only quotes the page found in the call. That call, a changed deal or a promise ticked off is filed the next time you ask Claude.

## What it doesn't do

It doesn't record, dial, send email sequences or run while nobody has asked it to, unless you schedule it. It reads what the transcript says: if the recorder misheard, so did Ichabod. A call scored by an AI is a way to start a conversation with someone, not a way to rate them.

## What is proven, and what isn't yet

This is a free beta. Be as skeptical of it as it is of your forecast.

- **Tested:** the scripts on Linux, Mac and Windows, with 347 tests you can run; transcripts in the layouts the common recorders document or export, and in eighteen that people paste, and thousands of damaged versions of them; several copies of one folder changed at random and brought together; 1,500 hour-long calls in one folder; first-time-user trials where Claude started from nothing, including garbled text, a transcript with instructions hidden in it and a request to erase a customer. The calls in all of that were made up. An earlier version was also run on real calls from one company.
- **Not proven yet:** a real sales team over a real quarter, a live connection to each recorder, a team sharing one page, and how good and how quick the page's own first reading is. How well it reads a call depends on Claude. The script proves that the words were said and by whom, not that they mean what Claude wrote beside them, so read the quote before you act on something that matters. It is one tap away.

Found something wrong? [Open an issue](https://github.com/MarkLernReBar/ichabod/issues). Leave real customer names and transcripts out of it.

## Your data

Everything is kept as plain text in one folder of yours, or in the database of one private Claude page of yours. Claude reads your transcripts to do this, so they go to Anthropic under the terms of your Claude plan, like anything you give Claude. A call you paste on the page is sent to Claude when you press “Read it now”. People you add to that page as Contributors can see and change all of it. The scripts use Python's standard library, make no network connections and read no passwords. Transcripts hold what other people said: share the folder with care, tell people when you record, and ask it to erase a call, or a deal with the calls on it, from the folder and the page. It can't reach the recording, files you exported or copied, or the chat itself, and it says so.

MIT license. Not affiliated with any of the products named here.
