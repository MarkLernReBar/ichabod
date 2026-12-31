# Ichabod

![Your rep called it a commit. The buyer never did.](docs/cover.jpg)

**Your sales calls, read closely.** Free, and it lives in Claude.

Ichabod reads the transcripts your recorder already makes and tells you which deals are real, what nobody has asked, and one thing to do better next time. Every fact it saves about a deal comes with the exact words, checked against the transcript.

**[What it does, what it doesn't, and what happens to your data](plugin/README.md)**

## Install

```
/plugin marketplace add MarkLernReBar/ichabod
/plugin install ichabod@ichabod
```

Type these in Claude Code. It needs Python 3, which most computers with Claude Code have.

Then say **"set up Ichabod"**, or paste a transcript and say "read this call".

## What is proven, and what isn't yet

This is a free beta. Be as skeptical of it as it is of your forecast.

- **Tested:** the scripts on Linux, Mac and Windows, with 348 tests you can run; transcripts in the layouts the common recorders document or export, and in eighteen that people paste, and thousands of damaged versions of them; several copies of one folder changed at random and brought together; 1,500 hour-long calls in one folder; first-time-user trials where Claude started from nothing, including garbled text, a transcript with instructions hidden in it and a request to erase a customer. The calls in all of that were made up. An earlier version was also run on real calls from one company.
- **Not proven yet:** a real sales team over a real quarter, a live connection to each recorder, a team sharing one page, and how good and how quick the page's own first reading is. How well it reads a call depends on Claude. The script proves that the words were said and by whom, not that they mean what Claude wrote beside them, so read the quote before you act on something that matters. It is one tap away.

Found something wrong? [Open an issue](https://github.com/MarkLernReBar/ichabod/issues). Leave real customer names and transcripts out of it.

## What is where

| Folder | |
|---|---|
| `plugin` | The plugin itself. This is all that gets installed |
| `plugin/app` | The page. The live page and the one-file page are the same code |
| `tests` | `python3 -m unittest discover -s tests` |

MIT license. Not affiliated with any of the products named here.

## Other Claude plugins in this suite

Five free plugins that replace everyday business software inside Claude. Every fact links to its source and people make the decisions.

| Plugin | What it replaces |
| --- | --- |
| [Horseman CRM](https://github.com/MarkLernReBar/horseman-crm) | Headless CRM with quote-linked deal updates and undo |
| **Ichabod** (this repo) | Sales call analysis, deal risk, and coaching tied to transcript quotes |
| [Van Tassel](https://github.com/MarkLernReBar/van-tassel) | Hiring, blind application review, and mobile interview scorecards |
| [Van Winkle](https://github.com/MarkLernReBar/van-winkle) | RFP and security questionnaire answers inside the customer's Excel or Word file |
| [Tarry](https://github.com/MarkLernReBar/tarry) | Project scheduling that forecasts finish dates and cascade delays |
