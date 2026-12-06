# Turks Map

![Turks Map: an interactive 3D star map of Claude Code chats](https://raw.githubusercontent.com/turkushan490/turks-map/main/docs/map.gif)

*Demo data: the fly-in, a slow turn, then a chat lighting up the tools, files and agents it used.*

A star map of your Claude Code chats. Turks Map adds a **◆ MAP** bar above the message box, in the desktop app and in the CLI, with one button that opens an interactive full-screen 3D map of this chat or of all your chats.

The map shows your projects, chats, the tools and skills they used, the files they touched, agents, memory files and plans, connected as a constellation. Drag to rotate, right-drag to move, scroll to zoom, click a star to see its connections, click again to open it. It has search, a folder tree, legend filters and a fly-in intro.

Everything runs locally: a small Python script reads the chat history Claude Code already keeps in `~/.claude`, and nothing is sent anywhere. Opening the map makes no model calls, so it costs no usage.

## Install

In Claude Code:

```
/plugin marketplace add turkushan490/turks-map
/plugin install turks-map@turks-map
```

Then start a new session.

### Requirements

- Python 3 on your PATH (`python`, `python3` or `py`)
- Microsoft Edge, Google Chrome or Chromium, for the full-screen window (otherwise the map opens in your default browser)

## Use

| | |
| --- | --- |
| **⛶ Full screen** (or `f` while the bar has focus) | open the map full screen |
| **This chat** / **All chats** (`c` / `a`) | choose what the map shows |
| `/map` | open the map of this chat |
| `/map all` | open the map of every chat |
| **Esc** or **✕** | close the map |

In the CLI, press `ctrl+x tab` to move focus to the bar, then use the hotkeys.

## How it works

- `turks-map/map/claude_map.py` reads `~/.claude/projects/*/*.jsonl`, `~/.claude/projects/*/memory/*.md` and `~/.claude/plans/*.md`, builds the graph and writes the page to `~/.claude/map/` (with a small cache there).
- `turks-map/map/template.html` is the map itself: one self-contained page, no external files.
- `turks-map/hooks/register.tsx` adds the bar and the `/map` command.

You can also run the script by itself: `python turks-map/map/claude_map.py all` opens the full map in your browser.

## License

MIT
