# Ichabod

**Your sales calls, read closely.** Free, and it lives in Claude.

Ichabod reads the transcripts your recorder already makes and tells you which deals are real, what nobody has asked, and one thing to do better next time. Every claim comes with the exact words, checked against the transcript.

**[What it does, what it doesn't, and what happens to your data](plugin/README.md)**

## Install

```
/plugin marketplace add MarkLernReBar/ichabod
/plugin install ichabod@ichabod
```

Then say **"set up Ichabod"**, or paste a transcript and say "read this call".

## What is where

| Folder | |
|---|---|
| `plugin` | The plugin itself. This is all that gets installed |
| `plugin/app` | The page. The live page and the one-file page are the same code |
| `tests` | `python3 -m unittest discover -s tests` |

MIT license. Not affiliated with any of the products named here.
