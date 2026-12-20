# Screenplay Shelf · 剧本书架

[中文说明](README.zh-CN.md)

Screenplay Shelf is a modular toolkit for working with Chinese screenplays. Reuse the parser, build episode and scene lookup into your own Python workflow, or adapt the AI lookup instructions to your existing tools. A ready-to-run local [MCP](https://modelcontextprotocol.io/) server brings these components together: put scripts in `books/` and an AI assistant can look up original lines by episode, scene, and line instead of guessing from memory.

It is built for common Chinese screenplay layouts (plus plain text and novels), not for Final Draft `.fdx` or Fountain files.

## Take it apart

Take the modules you need together with their dependencies:

| Piece | What it is | Needs |
| --- | --- | --- |
| `engine/parse.py` | Line classifier: decides whether a line is an episode header, scene header, cast list, action, caption, VO, dialogue, or plain text. | Python standard library only; usable on its own |
| `engine/book.py` | One book: reads `.md` / `.txt` / `.docx`, splits episodes and scenes, builds the lookup index, and provides `find` / `read` / `toc`. | `parse.py`, keeping the `engine` package layout; works without MCP |
| `engine/library.py` | The library: scans `books/`, validates books, reloads them, and resolves book names. | `book.py` (and `parse.py`) |
| `engine/panel.py` | Local drag-and-drop upload and management page. | `library.py` and below, `starlette` plus an ASGI server such as `uvicorn` to run it; the caller supplies the library instance, `books_dir`, token, and port |
| `server.py` | The MCP server wiring the tools together and importing books. | `book.py`, `library.py`, `panel.py`, `mcp`, `uvicorn`; the desktop window needs `pywebview` |
| `plugin/skills/screenplay-library-lookup/` | `SKILL.md`: AI lookup rules. `SETUP.md`: Shelf-specific first-time setup and wiring. | The lookup rules can be adapted for other tools; `SETUP.md` references this project's `state.json`, tool names, parameters, transports, and panel URL |

```python
from engine.book import Book

book = Book("demo", "examples/demo.md")
print(book.read(1, scene_no=1))
print(book.find("林夏", kind="char"))
```

This example needs only `engine/__init__.py`, `engine/parse.py`, and `engine/book.py`, plus a script file (the example uses `examples/demo.md`; pass your own path instead); no MCP dependencies are required. The Python API differs from the MCP tools: `Book.find` returns a list of dicts and defaults to `limit=40` (MCP `find` returns formatted text with default `limit=3`); `Book.toc(ep_no=None)` and `Book.read(ep_no, scene_no=None, start=None, end=None)` take no `book` argument and use `ep_no` / `scene_no` (for line-range reads in Python, pass `ep_no=None` explicitly, e.g. `book.read(None, start=1, end=5)`).

## What makes it different

- **Look up lines instead of putting the whole script in context**: the AI queries the library when it needs text and gets back matching lines with episode, scene, and line numbers to cite.
- **Automatic lookup where the client supports it**: in clients that support automatic skill selection, the rule in `SKILL.md` can trigger a library lookup without naming the tool; whether a given question triggers it depends on the client and model.
- **One local shelf for many scripts**: add whole `.docx` files or folders of per-episode files; the local management page supports drag-and-drop upload, rename, updated time, and delete.
- **Local**: the server binds to `127.0.0.1`, makes no outbound network calls, and uses no API keys or telemetry.
- **Plain MCP**: works with clients that support stdio or local loopback HTTP MCP.

## Features

- **Formats**: common Chinese screenplay layout (episode / scene / cast / action / dialogue lines), numbered scene headers (`1-1 地点 日 内`, Chinese time and interior/exterior words), scripts reconstructed from video with time ranges (`第1场｜00:00–00:35｜内景·客厅｜日`), and novels (chapter / section headings). Unrecognised lines remain searchable as plain text.
- **Input**: `.md`, `.txt`, `.docx` files, or a directory of per-episode files (`1.md`, `2.md`, ...; numeric filenames become episode numbers when a file has no explicit `第N集` header).
- **Tools**: `list_books`, `toc`, `find`, `read`, `add_book`, `open_panel`.
- **Local web panel**: `http://127.0.0.1:8788/` for drag-and-drop upload and book management. Drag-and-drop accepts individual or multiple files; for episode folders, place them in `books/` or use `add_book`.
- **Other**: full-text search (`text`) keeps punctuation and internal spaces and ignores case, while character and place searches ignore punctuation/spacing when matching; multi-file books report both file-local and whole-book line numbers; character appearances are counted once per scene, preferring the cast list over dialogue.

## Requirements

- Python 3.11+
- Windows is the primary tested platform (optional WebView2 window needs `pywebview`). The HTTP/stdio server itself is pure Python and should also run on macOS/Linux.
- CI runs the full test suite on Windows and Ubuntu; macOS is not yet fully tested.

```bash
pip install -r requirements.txt
```

## Quick start

Choose **one** transport. Do not run HTTP mode and register the stdio server at the same time — both start the management panel on port 8788.

### Option A — Claude Code, Codex CLI, or another local CLI agent (stdio, recommended)

1. Install dependencies (above).
2. Register the stdio server. Use an absolute path to a Python 3.11+ interpreter; if you use a virtual environment, use that environment's Python path.
   - Claude Code: `claude mcp add --transport stdio shelf -- "<abs-path-to-python>" "<absolute-path>/server.py" --transport stdio`
   - Codex CLI: `codex mcp add shelf -- "<abs-path-to-python>" "<absolute-path>/server.py" --transport stdio`
     (hand-edited Codex config is TOML: `[mcp_servers.shelf]`, not JSON)
3. The client starts the server when it starts a session. Open `http://127.0.0.1:8788/` to drag in a script, or copy the demo first: copy `examples/demo.md` to `books/demo.md` (on Windows: `copy examples\demo.md books\demo.md`). Manual copies into `books/` are best done before the server starts; while it is running, prefer the panel or `add_book`.
4. To let skill-capable clients trigger lookups on their own, copy `plugin/skills/screenplay-library-lookup` into your client's skills directory (for example `~/.claude/skills/` or `~/.agents/skills/`). Whether a given question triggers it depends on the client and model.

### Option B — desktop clients that accept a local loopback MCP HTTP server

1. Start the server and keep it running:
   `python server.py --transport http --port 8787 --no-window --open-browser`
   (On Windows you can double-click `start.bat`. For the optional desktop window mode, install `pywebview` and replace `--no-window` with `--window`.)
2. In the client, enter `http://127.0.0.1:8787/mcp`. If it asks for JSON, see `plugin/mcp.json`; some desktop clients accept just the URL and use different names for the `type` field, so follow the client's own wording.
3. Put scripts into `books/` through the panel on `http://127.0.0.1:8788/`.

Hosted connectors that only accept remote URLs (for example ChatGPT custom connectors, or platforms whose MCP docs require a public endpoint) cannot reach `127.0.0.1` in this version. Do not expose the local service to the public network.

The panel uses port 8788 by default, configurable via `--panel-port`; the MCP port follows `--port` (default 8787). `plugin/mcp.json` has a generic MCP config and `plugin/plugin.json` has manifest metadata. Only stdio and streamable HTTP were tested; connector UIs vary by client.

## Example

```
You: What did Lin Xia say at the end of Episode 2?
AI → toc(book="demo", ep=2) → 场1 | 咖啡馆 夜 内 | 行12–16
AI → read(book="demo", ep=2, scene=1) → 15| △ 林夏翻开笔记本… / 16| 林夏（轻声）：原来是你写的。
AI: At the end of Episode 2, Lin Xia says "原来是你写的。" (demo.md, episode 2, scene 1, line 16).
```

## Tools

| Tool | Description |
| --- | --- |
| `list_books()` | List books in the library (episodes, lines, characters). |
| `toc(book, ep=None)` | Book table of contents, or the scene list of one episode. |
| `find(book, query, kind="any", limit=3)` | Find by character (`char`), place (`place`), or text (`text`). Returns episode/scene/line locations; for multi-file books it also shows the file name, file-local line and whole-book line. Use a small `limit` (raise it only when needed). |
| `read(book, ep=None, scene=None, start=None, end=None)` | Read original text with line numbers. `book + ep + scene` reads one scene; `book + ep` reads the episode; `book + start + end` reads by whole-book line numbers (the whole-book line from `find`; `ep` can be omitted). |
| `add_book(path, overwrite=False)` | Copy a local `.md`/`.txt`/`.docx` file or directory into `books/`. |
| `open_panel()` | Open the local upload/management page. |

## Data and privacy

- `books/` lives next to `server.py` (or next to a packaged `shelf.exe`); state is written to `%LOCALAPPDATA%\shelf\state.json` on Windows and `~/shelf/state.json` elsewhere.
- The HTTP MCP server and the panel bind to `127.0.0.1` only. The panel API requires a per-process token, checks Host/Origin, and sends no wildcard CORS headers.
- The server makes no outbound network calls, but any MCP client/AI you connect may send tool output (including original script text) to its own model service. Check your client's privacy terms before using it with sensitive scripts.
- `add_book(path)` copies a `.md`/`.txt`/`.docx` path that the server process can read into `books/`; only run it with clients you trust.
- Do not commit scripts you do not have the rights to redistribute. `books/` is git-ignored.

## Tests

```bash
python tests/test_parse.py            # parser unit tests
python tests/test_tool_annotations.py # all six MCP tools declare the four behaviour hints
python tests/test_add_book.py         # import safety / overwrite / dir filter
python tests/test_library.py          # same base name with .md and .txt
python tests/test_panel.py            # panel auth, origin check, upload/delete/rename
python tests/test_retrieval_regression.py  # 46 retrieval regression cases
cp examples/demo.md books/demo.md
python tests/smoke_stdio.py           # stdio MCP smoke (content assertions)
# with HTTP server running: python server.py --transport http --port 8787 --no-window
python tests/smoke_http.py
```

Set `SHELF_BOOK` / `SHELF_URL` to test against another book or endpoint.

## Packaging (optional)

A PyInstaller spec (`shelf.spec`) is included for building a standalone `shelf.exe` with a small WebView2 window. These build tools are not needed for normal use:

```bash
pip install pyinstaller pywebview
python -m PyInstaller --noconfirm shelf.spec
```

## License

[MIT](LICENSE)
