# memoize

A floating HUD that lives near your terminal and reminds you of the commands you keep forgetting you know.

## What it does

memoize watches your zsh history in the background. When you change directories, it updates a small always-on-top window with commands you haven't used in a while — ranked by how overdue they are — plus smarter alternatives to what you've been running lately.

Concretely: if you're in a git repo and keep typing `git status`, `git add .`, `git commit -m "..."` as three separate commands, it'll start showing you `git commit -am`. If you ran `git log --oneline --graph` once three weeks ago and haven't touched it since, it floats to the top. The window never interrupts, never blocks input, and updates within a second of you `cd`-ing somewhere.

## How it works

```
zsh plugin → Unix socket → Python asyncio backend → WebSocket → pywebview HUD
```

The zsh plugin hooks into `preexec`/`precmd`/`chpwd` and fires JSON events over a Unix socket (no subshells, no prompt delay). The backend records history in SQLite, figures out what kind of project you're in, scores your command history, and pushes results to the HUD over WebSocket. The HUD is a frameless, always-on-top pywebview window — 210×164px, draggable, Evangelion-ish aesthetic.

### Scoring

Two signals feed the scorer:

- **Recency decay** — the longer since you last ran something, the higher it scores (`1 - e^(-λt)`, so things you ran yesterday are basically invisible and things you haven't touched in six weeks rank high)
- **Frequency sweet-spot** — a Gaussian peaked around 6 uses, so commands you run daily and have clearly internalized drop off, and commands you've only ever run once don't surface either

Commands you've marked as learned drop out entirely. Pattern suggestions are separate — they fire when you've been running a detectable sequence recently but haven't adopted the better version yet.

### Patterns

`data/patterns/` holds YAML files that define what to watch for:

```yaml
- detect: [git add, git commit]
  improvement: git commit -am
  description: Stage tracked files and commit in one step
  example: "git commit -am 'fix: update config'"
  tags: [git]
```

There are pattern files for git, Python, Docker, Terraform, and generic shell habits. They hot-reload without restarting the server.

### Context detection

The backend checks what's in your current directory — `.git` folder, `requirements.txt`, `Dockerfile`, `*.tf` files — and tags the session accordingly. That tag is what determines which patterns are relevant and which aren't.

## Setup

**Requirements:** Python 3.13+, zsh 5.1+, socat

```bash
# Install the Python package
pip install -e .

# Add the zsh plugin to your .zshrc
echo 'source /path/to/shell/memoize.plugin.zsh' >> ~/.zshrc

# Start the HUD (also starts the backend)
memoize
```

The window starts in the top-right corner assuming a 1920px wide screen. Drag it wherever — position saves automatically to `~/.local/share/memoize/window.json`.

### Credential filtering

The zsh plugin drops commands before they ever reach the socket if they look sensitive. It checks in order:

1. Matches zsh's `HISTORY_IGNORE`
2. Contains `password`, `token`, `secret`, or `bearer`
3. Contains a 32+ character hex string (API keys)
4. Looks like a JWT (`eyJ...`)
5. Contains an AWS key prefix (`AKIA...`)
6. Matches anything in `~/.memoize/blocklist`

Nothing gets redacted — the whole command is just dropped.

## Stack

| Component | Tech |
|-----------|------|
| Shell plugin | zsh, socat |
| Backend | Python 3.13, asyncio, SQLite |
| IPC | Unix socket (shell → backend), WebSocket (backend → HUD) |
| HUD | pywebview 6.1+, vanilla JS/CSS |
| Patterns | YAML |

## Platform

macOS and Linux. Windows mostly doesn't work — pywebview has a pythonnet compatibility issue on Python 3.14, and `asyncio.start_unix_server` isn't supported on Windows' ProactorEventLoop. The server falls back to WebSocket-only on Windows, but the full pipeline needs Unix sockets.

## What's deliberately not here

**Fish shell** — zsh first, fish later once the core is stable.

**Live typing fuzzy-match** — post-v1, needs design work.

**AI command generation** — this was an explicit no. The whole point is surfacing commands you already know; having a model hallucinate shell flags defeats that.
