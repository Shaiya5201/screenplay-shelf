---
name: screenplay-library-lookup
description: >-
  Look up original screenplay text, characters, dialogue, scenes and plot
  details in the local screenplay library. Use for explicit screenplay
  questions or ongoing discussions of a known script. Skip casual name
  mentions. Also handles adding scripts and opening the library.
metadata:
  display_name:
    en: Screenplay Shelf
    zh: Screenplay Shelf · 剧本书架
  display_description:
    en: Look up screenplay text first; quote original lines with episode/scene/line numbers
---
# Screenplay Shelf

Use the screenplay lookup tools to verify original lines by episode, scene, and line number instead of relying on memory.

The lookup rules below can be adapted to another lookup toolbox. First-time setup and wiring notes for this project are in `SETUP.md` in this skill directory; read `SETUP.md` there first when the tools are not connected yet.

## Six tools

- `list_books`: list the screenplays in the library (episodes, lines, characters).
- `toc`: table of contents for a book, or the scene list for one episode (scene number, location, time, interior/exterior, characters, line range).
- `find`: locate by character, location, or original text; `kind` is `char` / `place` / `text` / `any`. For multi-file books the result includes the file name, file-local line, and whole-book line.
- `read`: read original text. `book` + `ep` + `scene` reads one scene; `book` + `ep` alone reads the whole episode; for a line range pass `book` + `start` + `end` (the whole-book line numbers from `find`; `ep` can be omitted).
- `add_book`: add a local screenplay file or episode folder to the library (give an absolute path). Same name is not overwritten by default.
- `open_panel`: open the local library management page in front of the user.

## Common user requests

Users rarely say "call add_book"; they say things like:

- "Upload this", "Add this to the library", "Put this script in" → `add_book`. **Know which file they mean first**: if they gave a path, use it; if they only dropped a file into the chat without a path, ask where it is on the computer; do not guess a path.
- "Open the library", "Open the upload page", "Show me the library" → `open_panel`.
- "What's in the library?", "How many scripts?" → `list_books`.
- "Who is in this episode?", "Where does episode N take place?" → `toc`.

Adding a book copies a file into the library. Tell the user which file you are about to add, then add it. If a file with the same name already exists, do not overwrite it without asking.

Users may also call it the "screenplay library" or "script shelf" — it is the same thing.

## How to use it

Do not wait for the user to say "use Screenplay Shelf", "open the library", or point to a file path. If the question is about a script in the library, look it up yourself before answering. If the user only mentions a name in passing during casual chat and is not asking about a script, do not search — if it is ambiguous whether they mean a script character, ask one short clarifying question first. Keep lookups scoped: use `find` with a small limit and `read` only the needed lines rather than pulling whole episodes.

1. `list_books` to confirm which script is which.
2. If the structure is unclear, use `toc`; to find specific content, use `find`.
3. `read` the scene or lines (pass the whole-book line numbers returned by `find` directly to `start` / `end`; `ep` can be omitted for a line range).
4. Answer with the original text you actually read.

## Red lines

- Do not use shell to recursively search the disk for screenplay files; the library is the only entry point. If the library is empty, ask the user to open the management page and upload.
- When you have a title and character, look it up in the library; do not retell plot from memory.
- If `find` returns no hits, try another keyword; if still missing, say that no matching lines were found (in Chinese replies use the phrase `暂未检索到`) and do not guess or invent.
- Quote original text with episode, scene, and line numbers so it can be checked.
- Never pretend to have read a book when the tools are missing; say where it is blocked.
