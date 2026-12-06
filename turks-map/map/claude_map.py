"""Claude Code Map - builds a HiveMind-style 3D map of your Claude Code chats.

usage: python claude_map.py            -> map of the current (most recent) chat
       python claude_map.py all        -> total map of every chat
       python claude_map.py <id>       -> map of one chat by session id
No model calls: it only reads ~/.claude files, writes an HTML page and opens it.
"""
import json, os, sys, time
from pathlib import Path

HOME = Path.home()
CL = HOME / ".claude"
OUT = CL / "map"
HERE = Path(__file__).resolve().parent


def parse_session(p):
    s = {"id": p.stem, "cwd": None, "title": None, "custom": None, "summary": None,
         "prompts": 0, "tools": {}, "files": {}, "skills": {}, "agents": {}, "start": None}
    with open(p, encoding="utf-8", errors="replace") as f:
        for line in f:
            is_user = '"type":"user"' in line
            if is_user and '"tool_result"' not in line and '"isMeta":true' not in line:
                s["prompts"] += 1
            need = (s["cwd"] is None or (s["title"] is None and is_user) or '"tool_use"' in line
                    or '"type":"summary"' in line or 'title"' in line[:80])
            if not need:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("type")
            if t == "summary" and d.get("summary"):
                s["summary"] = d["summary"]
            if t in ("custom-title", "ai-title"):
                s["custom"] = d.get("customTitle") or d.get("aiTitle") or d.get("title") or s["custom"]
            if s["cwd"] is None and d.get("cwd"):
                s["cwd"] = d["cwd"]
            if s["start"] is None and d.get("timestamp"):
                s["start"] = d["timestamp"]
            msg = d.get("message") or {}
            content = msg.get("content")
            if t == "user" and s["title"] is None and not d.get("isMeta"):
                txt = content if isinstance(content, str) else " ".join(
                    b.get("text", "") for b in (content or []) if isinstance(b, dict) and b.get("type") == "text")
                txt = txt.strip()
                if txt and not txt.startswith("<"):
                    s["title"] = txt[:90]
            if t == "assistant" and isinstance(content, list):
                for b in content:
                    if not isinstance(b, dict) or b.get("type") != "tool_use":
                        continue
                    name = b.get("name", "?")
                    inp = b.get("input") or {}
                    if name.startswith("mcp__"):
                        name = "mcp:" + name.split("__")[1][:40]
                    s["tools"][name] = s["tools"].get(name, 0) + 1
                    fp = inp.get("file_path") or inp.get("notebook_path")
                    if isinstance(fp, str) and fp:
                        fp = fp.replace("\\", "/")
                        s["files"][fp] = s["files"].get(fp, 0) + 1
                    if name == "Skill" and inp.get("skill"):
                        k = str(inp["skill"])
                        s["skills"][k] = s["skills"].get(k, 0) + 1
                    if name in ("Agent", "Task"):
                        k = str(inp.get("subagent_type") or "general-purpose")
                        s["agents"][k] = s["agents"].get(k, 0) + 1
    s["title"] = s["custom"] or s["summary"] or s["title"] or s["id"][:8]
    for k in ("custom", "summary"):
        s.pop(k)
    return s


def load_sessions():
    OUT.mkdir(parents=True, exist_ok=True)
    cache_p = OUT / "cache.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    new, out = {}, []
    for p in (CL / "projects").glob("*/*.jsonl"):
        st = p.stat()
        key = str(p)
        c = cache.get(key)
        if c and c[0] == st.st_mtime and c[1] == st.st_size:
            s = c[2]
        else:
            try:
                s = parse_session(p)
            except Exception:
                continue
        s["mtime"] = st.st_mtime
        new[key] = [st.st_mtime, st.st_size, s]
        if s["prompts"] > 0:
            out.append(s)
    cache_p.write_text(json.dumps(new), encoding="utf-8")
    return out


class G:
    def __init__(self):
        self.nodes, self.edges, self.ix = [], [], {}

    def add(self, nid, label, cat, parent=None, **info):
        if nid in self.ix:
            return nid
        self.ix[nid] = len(self.nodes)
        self.nodes.append({"id": nid, "label": label, "cat": cat, "parent": parent, "info": info})
        return nid

    def link(self, a, b):
        self.edges.append([self.ix[a], self.ix[b]])


def when(s):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(s["mtime"]))


def add_session_children(g, s, sid, cats, file_cap):
    for name in s["tools"]:
        g.add("t:" + name, name, "tool", cats["tool"]); g.link(sid, "t:" + name)
    for name in s["skills"]:
        g.add("s:" + name, name, "skill", cats["skill"]); g.link(sid, "s:" + name)
    for name in s["agents"]:
        g.add("a:" + name, name, "agent", cats["agent"]); g.link(sid, "a:" + name)
    for fp, n in sorted(s["files"].items(), key=lambda x: -x[1])[:file_cap]:
        fid = "f:" + fp.lower()
        if fid in g.ix or file_cap > 12:
            g.add(fid, fp.rsplit("/", 1)[-1], "file", cats["file"], path=fp); g.link(sid, fid)


def build_all(sessions):
    g = G()
    hub = g.add("hub", "CLAUDE CODE", "hub")
    names = {"project": "PROJECTS", "tool": "TOOLS", "file": "FILES", "skill": "SKILLS",
             "agent": "AGENTS", "memory": "MEMORY", "plan": "PLANS"}
    cats = {}
    for k, v in names.items():
        cats[k] = g.add("c:" + k, v, "category", hub); g.link(hub, cats[k])
    fcount = {}
    for s in sessions:
        for fp in s["files"]:
            fcount[fp.lower()] = fcount.get(fp.lower(), 0) + 1
    keep = set(sorted(fcount, key=lambda k: -fcount[k])[:300])
    linked = set()
    for s in sorted(sessions, key=lambda s: -s["mtime"]):
        cwd = (s["cwd"] or "unknown").replace("\\", "/")
        pid = g.add("p:" + cwd.lower(), cwd.rstrip("/").rsplit("/", 1)[-1] or cwd, "project", cats["project"], path=cwd)
        if pid not in linked:
            linked.add(pid); g.link(cats["project"], pid)
        sid = g.add("x:" + s["id"], s["title"], "chat", pid, session=s["id"], prompts=s["prompts"],
                    updated=when(s), folder=cwd, tools=sum(s["tools"].values()), files=len(s["files"]))
        g.link(pid, sid)
        for fp in s["files"]:
            if fp.lower() in keep:
                g.add("f:" + fp.lower(), fp.rsplit("/", 1)[-1], "file", cats["file"], path=fp)
        add_session_children(g, s, sid, cats, 12)
    for p in sorted((CL / "projects").glob("*/memory/*.md")):
        g.add("m:" + str(p).lower(), p.name, "memory", cats["memory"], path=str(p).replace("\\", "/"))
    for p in sorted((CL / "plans").glob("*.md")):
        g.add("pl:" + p.name, p.stem, "plan", cats["plan"], path=str(p).replace("\\", "/"))
    for n in g.nodes:
        if n["parent"] and n["cat"] not in ("category", "chat", "project"):
            g.link(n["parent"], n["id"])
    c = lambda k: sum(1 for n in g.nodes if n["cat"] == k)
    stats = [(len(sessions), "chats"), (sum(s["prompts"] for s in sessions), "prompts"),
             (c("project"), "projects"), (c("tool"), "tools"), (c("file"), "files"),
             (c("skill"), "skills"), (c("agent"), "agents"), (c("memory"), "memory files"), (c("plan"), "plans")]
    return g, stats, "MAP"


def build_one(s):
    g = G()
    hub = g.add("x:" + s["id"], s["title"], "hub", session=s["id"], prompts=s["prompts"],
                updated=when(s), folder=s["cwd"])
    names = {"tool": "TOOLS", "file": "FILES", "skill": "SKILLS", "agent": "AGENTS"}
    cats = {}
    for k, v in names.items():
        cats[k] = g.add("c:" + k, v, "category", hub); g.link(hub, cats[k])
    add_session_children(g, s, hub, cats, 200)
    for n in g.nodes:
        if n["parent"] and n["cat"] != "category":
            g.link(n["parent"], n["id"])
    stats = [(s["prompts"], "prompts"), (sum(s["tools"].values()), "tool calls"),
             (len(s["tools"]), "tools"), (len(s["files"]), "files"),
             (len(s["skills"]), "skills"), (len(s["agents"]), "agents")]
    return g, stats, "THIS CHAT"


def open_app(out):
    """Open the map as its own full-screen app window (Edge, Chrome or Chromium app mode)."""
    import shutil, subprocess
    pf, pf86, la = os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("LOCALAPPDATA", "")
    cands = [pf86 + r"\Microsoft\Edge\Application\msedge.exe", pf + r"\Microsoft\Edge\Application\msedge.exe",
             pf + r"\Google\Chrome\Application\chrome.exe", la + r"\Google\Chrome\Application\chrome.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    cands += [shutil.which(n) or "" for n in ("microsoft-edge", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    for exe in cands:
        if exe and os.path.exists(exe):
            kw = {"creationflags": getattr(subprocess, "DETACHED_PROCESS", 0)} if os.name == "nt" else {"start_new_session": True}
            subprocess.Popen([exe, "--app=" + out.as_uri(), "--start-fullscreen", "--user-data-dir=" + str(OUT / "app-profile")],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **kw)
            return True
    return False


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    arg = args[0] if args else ""
    sessions = load_sessions()
    if not sessions:
        print("No Claude Code chats found."); return
    if arg.lower() == "all":
        g, stats, mode = build_all(sessions); name = "map-all.html"
    else:
        pick = [s for s in sessions if s["id"].startswith(arg)] if arg else []
        s = pick[0] if pick else max(sessions, key=lambda s: s["mtime"])
        g, stats, mode = build_one(s); name = "map-chat.html"
    data = {"nodes": g.nodes, "edges": g.edges, "stats": stats, "mode": mode,
            "built": time.strftime("%Y-%m-%d %H:%M")}
    if as_json:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(data)); return
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = html.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    out = OUT / name
    out.write_text(html, encoding="utf-8")
    if "--app" in sys.argv and open_app(out):
        print(f"Full-screen map opened ({mode.lower()}): {out}"); return
    if os.environ.get("CLAUDE_MAP_NO_OPEN") != "1":
        if os.name == "nt":
            os.startfile(str(out))
        else:
            import webbrowser; webbrowser.open(out.as_uri())
    print(f"Map opened ({mode.lower()}, {len(g.nodes)} nodes): {out}")


if __name__ == "__main__":
    main()
