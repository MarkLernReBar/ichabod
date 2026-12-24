---
name: live
description: >
  Keeps Ichabod on a private live page with its own database, so calls and deals outlast the
  chat, open on a phone and can be shared with a team. Use when the user says "put my calls
  online", "use it on my phone", "share this with my team", "open my calls", "where did my calls
  go", or when a chat has no lasting folder to keep them in.
---

# Live

The page is a private Claude artifact. Its database holds everything a calls folder does, so any chat can bring it down, work, and send it back. For most people the page is where their calls live.

`C` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/calls.py --dir <a working folder>`. Tool names below may differ a little in your session. No way here to publish an artifact with a database? Say so and stay with a folder.

## Create it, once

1. Look for an artifact named "<Business> calls" first. If there is one, go to the next part.
2. Copy `index.html`, `page.js`, `page.css` and `look.css` from `${CLAUDE_PLUGIN_ROOT}/app` to your working folder and publish the four as one artifact titled "<Business> calls". Don't edit them: they hold no data.
3. Declare its database, with exactly this, so that someone who can only view the page can't read the calls:
   `{"db": {"rules": [{"path": "", "read": "interact", "write": "interact"}]}}`
4. `C cloud out --slug <artifact id>` and send it up, as below.
5. Give them the page's link, and tell them: it is private to them, it works on their phone, and what they do there waits for Claude.

## Every time: down, work, up

**Down**, once at the start of a conversation. Read five collections, `book`, `calls`, `notes`, `view` and `inbox`, every page of each, saved to files and not shown. An empty one is fine. Then:

`C cloud in <the files> --slug <artifact id>`

It makes the folder, or adds what is new to it, and files what people did on the page:
- `FROM THE PAGE`: done, or couldn't be used. Mention what matters.
- `to read`: calls pasted there. Read them with `${CLAUDE_PLUGIN_ROOT}/skills/calls/SKILL.md`.
- `WAITING FOR YOU`: it couldn't make out who is speaking. Put the file in shape without changing a word that was said, and add it with the command it gives.

**Up**, before you finish the reply. Work that isn't sent is lost with the chat.

1. `C cloud out` prints what to write, in batches. Write each list in `write_files` with the tool that writes database documents from files, one call after another, in order.
2. Then the lists in `then_delete`, the same way. They matter: they include calls the user erased.
3. `C cloud sent`, only when all of them succeeded.

A write refused because a document changed means someone else got there first. Go down again, then up. Deals, promises kept and erased calls from both sides are combined. Where they can't be, this folder's version is kept and it says so.

Only looking something up? Down is enough.

## Sharing it

The owner shares it from the page. A teammate has to be a **Contributor**: Viewers see an empty page by design. Everyone who can use it sees every call and every rep's coaching, so say that first. Never suggest a public link: it holds what customers said.

## What the page can't do

It doesn't read calls or work out risks by itself. Those are as of the last time you went up, and the page says so. A page holds about 100 MB, many hundreds of hours of calls; `cloud out` warns when it is filling up.
