"""Helper for the Windows .cmd scripts (setup / doctor). Pure Python + stdlib, no PowerShell.

    .venv\\Scripts\\python.exe scripts\\windows\\winsetup.py setup
    .venv\\Scripts\\python.exe scripts\\windows\\winsetup.py doctor
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
IS_WIN = os.name == "nt"
for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def ok(m):   print(f"  [OK]   {m}")
def warn(m): print(f"  [WARN] {m}")
def fail(m): print(f"  [FAIL] {m}")


def http_json(url: str, timeout: float = 5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def has_claude_key() -> bool:
    names = ("ANTHROPIC_API_KEY", "ANTHROPIC_KEY")
    return any(env_get(n) or os.environ.get(n) for n in names)


def env_get(key: str) -> str | None:
    if not ENV.exists():
        return None
    m = re.search(rf"(?m)^{key}=([^\r\n#]*)", ENV.read_text(encoding="utf-8-sig"))
    return m.group(1).strip() if m else None


def env_set(key: str, value: str) -> None:
    text = ENV.read_text(encoding="utf-8-sig")
    line = f"{key}={value}"
    text = re.sub(rf"(?m)^{key}=.*$", line, text) if re.search(rf"(?m)^{key}=", text) else text + f"\n{line}\n"
    ENV.write_text(text, encoding="utf-8")          # no BOM -> cmd `for /f` reads it cleanly


def setx(key: str, value: str) -> None:
    """Persist a user env var for NEW terminals (what `setx` does in cmd)."""
    if IS_WIN:
        subprocess.run(["setx", key, value], capture_output=True, check=False)


def git_bash() -> str | None:
    cands = [r"C:\Program Files\Git\bin\bash.exe",
             os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\bin\bash.exe")]
    if g := shutil.which("git"):
        cands.append(str(Path(g).resolve().parents[1] / "bin" / "bash.exe"))
    return next((c for c in cands if Path(c).exists()), None)


def newest_input() -> Path | None:
    files = [p for p in (ROOT / "data" / "input").glob("*") if p.suffix.lower() in (".xlsx", ".xls", ".csv")]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


# ---------------------------------------------------------------------------------- setup
def setup() -> int:
    print("\n== Git for Windows (Claude Code runs hooks/skills through Git Bash)")
    if b := git_bash():
        setx("CLAUDE_CODE_GIT_BASH_PATH", b)
        ok(f"Git Bash: {b}  (CLAUDE_CODE_GIT_BASH_PATH saved)")
    else:
        warn("Git for Windows not found -> install https://git-scm.com/downloads/win and re-run setup.cmd")

    print("\n== .env")
    if not ENV.exists():
        shutil.copy(ROOT / ".env.example", ENV)
        ok("created .env from .env.example")
    if (env_get("WEBHOOK_TOKEN") or "").startswith("generate-") or not env_get("WEBHOOK_TOKEN"):
        env_set("WEBHOOK_TOKEN", secrets.token_hex(20))
        ok("generated WEBHOOK_TOKEN")
    setx("WEBHOOK_TOKEN", env_get("WEBHOOK_TOKEN"))
    ok("WEBHOOK_TOKEN saved to user environment (open a NEW cmd window to see it)")

    print("\n== Claude API")
    if has_claude_key():
        ok("ANTHROPIC_API_KEY found")
    else:
        warn("set ANTHROPIC_API_KEY in .env (needed for the narrative and the Ask tab)")

    if env_get("SCREENER_USERNAME") in (None, "", "you@example.com"):
        warn("Optional: set SCREENER_USERNAME / SCREENER_PASSWORD in .env (PEG straight from Screener)")

    print("\n== Claude Code")
    if shutil.which("claude"):
        ok(subprocess.run(["claude", "--version"], capture_output=True, text=True, shell=IS_WIN).stdout.strip() or "claude found")
    else:
        warn("Claude Code not installed. In cmd:  curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd")

    print("\n== Data + tests")
    (ROOT / "data" / "input").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "output").mkdir(parents=True, exist_ok=True)
    wb = newest_input()
    env = {**os.environ, "PYTHONUTF8": "1"}
    if wb:
        subprocess.run([sys.executable, "-m", "investor.cli", "ingest", str(wb)], cwd=ROOT, env=env)
        subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, env=env)
    else:
        warn(r"copy your workbook into data\input\ and run setup.cmd again")
    print("\nSetup complete. Next: open a NEW cmd window ->  scripts\\windows\\doctor.cmd  then  start.cmd")
    return 0


# ---------------------------------------------------------------------------------- doctor
def doctor() -> int:
    print("\nInvestor Copilot doctor\n")
    bad = 0

    def check(name, fn, fix):
        nonlocal bad
        try:
            r = fn()
        except Exception as e:
            r, fix = None, f"{fix}  ({type(e).__name__})"
        if r:
            ok(f"{name:20} {r}")
        else:
            bad += 1
            fail(f"{name:20} -> {fix}")

    check("python", lambda: sys.version.split()[0] if sys.version_info >= (3, 11) else None, "need Python 3.11+")
    if (ROOT / ".venv").exists():
        check("venv active", lambda: "yes" if ".venv" in sys.executable else None, r"run with .venv\Scripts\python.exe")
    else:
        ok(f"{'venv':20} not used (system Python: {sys.executable})")
    check("packages", lambda: __import__("langgraph") and __import__("anthropic") and __import__("fastapi")
          and __import__("streamlit") and "ok", "pip install -r requirements.txt")
    check("Git Bash", lambda: os.environ.get("CLAUDE_CODE_GIT_BASH_PATH") or git_bash(), "install Git for Windows, re-run setup.cmd")
    check("claude CLI", lambda: shutil.which("claude"), "install Claude Code (see WINDOWS_GUIDE.md step 2)")
    check(".env", lambda: "present" if ENV.exists() else None, "run setup.cmd")
    check("WEBHOOK_TOKEN env", lambda: "matches .env" if env_get("WEBHOOK_TOKEN") and os.environ.get("WEBHOOK_TOKEN") == env_get("WEBHOOK_TOKEN") else None,
          "open a NEW cmd window after setup (or use start.cmd, which sets it)")
    check("Claude API key", lambda: "present" if has_claude_key() else None, "set ANTHROPIC_API_KEY in .env")
    sys.path.insert(0, str(ROOT))
    check("snapshot in DB", lambda: __import__("investor.db", fromlist=["db"]).latest_snapshot_id(),
          r"python -m investor.cli ingest data\input\<file>.xlsx")
    check("API :8000", lambda: http_json("http://localhost:8000/health", 3).get("ok"), "start.cmd (API window)")
    for name, url in [("screener.in", "https://www.screener.in/"), ("AMFI NAV", "https://www.amfiindia.com/spages/NAVAll.txt"),
                      ("mfapi.in", "https://api.mfapi.in/mf/122639")]:
        check(name, lambda u=url: urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=8).status,
              "network / proxy blocks it")

    def hook_test():
        p = subprocess.run([sys.executable, str(ROOT / ".claude" / "hooks" / "guard_bash.py")],
                           input='{"tool_input":{"command":"type .env"}}', capture_output=True, text=True)
        return "blocks .env read" if '"deny"' in p.stdout else None
    check("hook guard_bash", hook_test, r"check .claude\hooks\guard_bash.py")
    print(f"\n{'All good.' if not bad else f'{bad} check(s) need attention.'}\n")
    return 1 if bad else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "doctor"
    sys.exit({"setup": setup, "doctor": doctor}[cmd]())
