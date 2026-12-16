# Screenplay Shelf — first-time setup and wiring

This file is Shelf-specific: it references this project's `state.json`, tool names, parameters, transports, and panel URL. The lookup rules live in `SKILL.md`.

When setting up this library for the first time, complete environment verification before finishing: confirm the chosen transport works with `list_books`, open the management panel, and briefly tell the user how to upload scripts. Do not stop at "installed, available next turn."

Clients differ: local agent CLIs can register a stdio MCP server; some desktop clients accept a local loopback HTTP MCP server; hosted connectors may only accept remote URLs. Check what this client actually supports before promising a connection.

## First check: is it already installed on this machine?

Read this file: `%LOCALAPPDATA%\shelf\state.json` (Windows) or `~/shelf/state.json` (macOS/Linux).

- **Exists**: this machine is set up. `books` lists the current shelf, `exe` is the program path, `books_dir` is where scripts live. For HTTP mode, if the service is not running, start it with `python "<exe>" --transport http --no-window` when `exe` ends in `.py` (or run `exe --no-window` directly for a packaged `.exe`); for stdio mode, let the client start it instead of launching manually. No need to ask the user where anything is. A `connector: true` flag only means setup was recorded before; always call `list_books` once to confirm the tools actually work before relying on it.
- **Missing**: fresh environment; follow "First run" below.

## First run: check the environment yourself

This section is for first-time setup only (no `state.json` yet). Before installing anything on the machine (copying files, installing dependencies, editing client config), explain in one sentence what you will do and ask for permission. If the user declines or is not available, stop. Restarting an already-installed service from `state.json` does not need this permission step — just do it and mention it.

**1. Do you have `list_books`?** Call it once to confirm. If it works, the setup is done; skip the rest.

**2. Decide ONE transport before starting anything.** Do not start the HTTP server and register stdio too — both bind the panel port 8788.

- **Claude Code, Codex CLI, or another local agent CLI**: use **stdio**; do not start a server manually.
- **A GUI client that supports a local loopback streamable-HTTP MCP server**: use **HTTP** on `http://127.0.0.1:8787/mcp`.
- **A hosted connector that only accepts remote URLs**: this v0.1 release is local-only. Tell the user it cannot connect directly and stop. Do not expose the local service to the public network.

**3. Locate the program** (the user should not have to configure anything else):

- Source checkout (no `shelf.exe`): the program is `server.py` in the repository root; install dependencies with `pip install -r requirements.txt` if needed.
- Packaged `shelf.exe` (only if the user received a separately packaged build; not included in this source repository) or pointed to by the user: use it directly (copying it to `%LOCALAPPDATA%\shelf\` on Windows, `~/shelf/` elsewhere, only after permission).
- Otherwise ask the user where the program or packaged file is; for a source checkout the program is `server.py`. Do not go searching their disk on your own.

**4. Connect using the transport chosen in step 2.**

- **stdio (local agent CLI)**: ask before running a command or editing config, then register the server. The client starts it itself; the server also starts the panel on 8788 after it is launched.
  - Claude Code: `claude mcp add --transport stdio shelf -- python "<abs path to server.py>" --transport stdio`
  - Codex CLI: `codex mcp add shelf -- python "<abs path to server.py>" --transport stdio` (hand-edited Codex config is TOML: `[mcp_servers.shelf]`, not JSON)
- **HTTP (local loopback GUI client)**: first check `http://127.0.0.1:8788/api/health`; if it is already up, do not start a second copy. Otherwise start the server in the background so it does not block the shell (`python server.py --transport http --port 8787 --no-window`, or the packaged exe with `--no-window`; on Windows PowerShell use `Start-Process`, on macOS/Linux use `&`); wait up to 30 seconds for the health endpoint, then enter `http://127.0.0.1:8787/mcp` in the client's connector settings. In GUI clients this click is an admin action you cannot perform for the user.
- If a CLI has no MCP command and its config format is unclear, fall back to telling the user the config to add.

**5. Open the upload page and verify.** Once the tools work, open `http://127.0.0.1:8788/` in a browser and tell the user they can drag screenplay files into the dashed area to add them. Call `list_books` once to verify the connection. If the user agrees, set `connector` to `true` in `state.json` (leave the other fields alone). If tools are not visible this turn, ask the user to start a new conversation or reload the client and try again — do not ask them to reinstall anything.

**6. If you cannot connect, say so directly.** If you cannot run local commands, or this client has no local MCP support or config access (plain chat only): say this machine cannot be connected and you cannot access the text, and explain where it is blocked.

## What to tell the user when done

Once it is installed and the tools work, tell the user in plain words what is now on this machine and how to use it. A few sentences, no tool names, no parameter lists, no filler:

Cover three things: they can ask about the screenplay and you will look up the original text; how to add books; how to open the page if they want to manage books themselves. Then get back to their actual task.
