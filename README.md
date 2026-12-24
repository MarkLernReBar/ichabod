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

Type these in Claude Code.

Then say **"set up Ichabod"**, or paste a transcript and say "read this call".

## What is proven, and what isn't yet

This is a free beta. Be as skeptical of it as it is of your forecast.

- **Tested:** the scripts on Linux, Mac and Windows; one made-up call in 22 layouts, taken from what each recorder documents or exports, and 8,800 damaged versions of them; 1,500 hour-long calls in one folder; fourteen commands writing to one folder at once; seven new-user trials, three of them on this version, where Claude started from nothing, including garbled text, a transcript with instructions hidden in it and a request to erase a customer.
- **Not proven yet:** calls from a real sales team over a real quarter, a live connection to each recorder, and a team sharing one page. How well it reads a call depends on Claude, so check the quotes before you act on something that matters. The script proves the words were said, not that Claude understood them. They are one tap away.

Found something wrong? [Open an issue](https://github.com/MarkLernReBar/ichabod/issues). Leave real customer names and transcripts out of it.

## What is where

| Folder | |
|---|---|
| `plugin` | The plugin itself. This is all that gets installed |
| `plugin/app` | The page. The live page and the one-file page are the same code |
| `tests` | `python3 -m unittest discover -s tests` |

MIT license. Not affiliated with any of the products named here.
