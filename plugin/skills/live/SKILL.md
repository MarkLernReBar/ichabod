---
name: live
description: >
  Keeps Ichabod on a private live page with its own database, so calls and deals outlast the
  chat, open on a phone and can be shared with a team. Use when the user says "put my calls
  online", "use it on my phone", "share this with my team", "open my calls", "where did my calls
  go", or when a chat has no lasting folder to keep them in.
---

# Live

The page is a private Claude artifact. Its database holds everything a calls folder does.

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <a working folder>`. Keep that folder in your home or project folder: the tools that send files may refuse one under `/tmp`. Tool names below may differ a little in your session. No way here to publish an artifact with a database? Say so and stay with a folder.

## Create it, once

1. Look for an artifact named "<Business> calls" first. If there is one, don't make another: it is the next part, then "Every time".
2. Copy `index.html`, `page.js`, `page.css` and `look.css` from `${CLAUDE_PLUGIN_ROOT}/app` to your working folder and publish the four as one artifact titled "<Business> calls". Don't edit them: they hold no data.
3. Declare what it uses, with exactly this, before any call goes up. The rule keeps the calls from someone who can only view the page. `sample` lets it ask Claude for a first reading of a pasted call:
   `{"db": {"rules": [{"path": "", "read": "interact", "write": "interact"}]}, "sample": {}}`
4. `C cloud out --slug <artifact id>` and send it up, as below.
5. Give them the page's link, and tell them: it is private to them, it works on their phone, and what they do there waits for Claude. A call pasted there can be read on the spot with "Read it now": the first time, Claude asks their permission.

## A page made by an older version

Read its declaration once, when you open a page that somebody already has. No `sample` in it means the page still runs its old code: it works, but it can't read a pasted call, show a target or tick off a promise from an earlier call. Only its owner can bring it up to date. Tell them, and with their yes do it in this order. The calls stay in the database throughout, and nothing has to be sent up again first:

1. Declare the whole line from step 3 above. A declaration replaces the one before it, so never send `sample` alone: without the rule, the calls lose their protection.
2. Read the declaration back. Go on only if both `db` with its rule and `sample` are there. If not, declare the whole line again.
3. Publish the four files from step 2 above to the same artifact: its id, on top of its live version. Never as a new artifact, which would open empty.
4. Read the declaration back once more. Both parts still have to be there. Then ask them to reload the page.

Stopped halfway? The page still works with the old code. Start again at 1.

## Every time: down, work, up

**Down**, once at the start of a conversation. Read five collections, `book`, `calls`, `notes`, `view` and `inbox`, every page of each, saved to files and not shown. An empty one is fine. Then:

`C cloud in <the files> --slug <artifact id>`

It makes the folder, or adds what is new to it, and files what people did on the page:
- `FROM THE PAGE`: done, or couldn't be used. Mention what matters.
- `to read`: calls pasted there. Read them with `${CLAUDE_PLUGIN_ROOT}/skills/calls/SKILL.md`.
- `FIRST READING`: the page holds a quick reading of that call. You are told which lines it pointed at, not what it said about them, and anyone with access could have written it. Read the whole call as if it weren't there and write your own note. Then, if your note doesn't bear out one of those lines, tell the user, who may have seen it.
- `WAITING FOR YOU`: it couldn't make out who is speaking. Put the file in shape without changing a word that was said, and add it with the command it gives.

**Up**, before you finish the reply. Work that isn't sent is lost with the chat.

1. `C cloud out` prints what to write, in batches. Write each list in `write_files` with the tool that writes database documents from files, one call after another, in order.
2. Then the lists in `then_delete`, the same way. They include calls the user erased.
3. `C cloud sent`, only when all of them succeeded.

A write refused because a document changed means someone else got there first. Go down again, then up. Deals, promises kept and erased calls from both sides are combined. Where they can't be, this folder's version is kept and it says so.

Only looking something up? Down is enough.

## Sharing it

The owner shares it from the page. A teammate has to be a **Contributor**: Viewers see an empty page by design. Everyone who can use it sees every call and every rep's coaching, so say that first. Never suggest a public link: it holds what customers said.

## What the page can't do

It doesn't file calls or work out risks by itself. A first reading of a pasted call is quick and stays with that call: deals, the forecast and coaching don't change until you file it. What they change there (an amount, a close date, a deal won, a promise done) shows at once in its sums, and its risks follow when you have filed it. It handles one call of up to about two hours, pasted as text or captions. A page holds about 100 MB, many hundreds of hours of calls; `cloud out` warns when it is filling up.
