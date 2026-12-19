"""Git repositories below some folders: which ones are the same, and whether one has something that exists nowhere else.
READ ONLY: git is told not to write its own index, not to run anything set up inside the repository and not to use the network."""
from __future__ import annotations

import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from modulos import _long, measure

GIT = next((p for d in [*os.environ.get("PATH", "").split(os.pathsep), r"C:\Program Files\Git\cmd"] if d and os.path.isabs(d) and os.path.isfile(p := os.path.join(d, "git.exe" if os.name == "nt" else "git"))), None)      # never one left in the current folder
QUIET = {"creationflags": 0x08000000 | 0x00004000} if os.name == "nt" else {}
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "none", "GIT_NO_LAZY_FETCH": "1", "LC_ALL": "C"}
SAFE = ["--no-optional-locks", "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}", "-c", "core.untrackedCache=false", "-c", "safe.directory=*", "-c", "core.longpaths=true"]


def git(home: str, *args: str) -> str | None:
    if not GIT:
        return None
    try:
        r = subprocess.run([GIT, *SAFE, "-C", home, *args], capture_output=True, timeout=60, stdin=subprocess.DEVNULL, env=ENV, **QUIET)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def clean(url: str) -> str:
    """The same address written in any way, and never with the user or the password that some carry inside."""
    url = url.strip()
    m = re.match(r"^(?:[^@/\s]+@)?([\w.-]+):(?!//)(.+)$", url)                     # git@github.com:ana/web.git
    if m and not re.match(r"^[a-zA-Z]:[\\/]", url):
        host, path = m.groups()
    else:
        u = urlsplit(url)
        if u.scheme in ("http", "https", "ssh", "git"):
            host, path = u.hostname or "", u.path
        else:
            return "carpeta " + url.replace("\\", "/").rstrip("/").lower()
    return f"{host}/{path.strip('/')}".removesuffix(".git").lower()


def look(home: str, halt=lambda: False) -> dict:
    x = {"ruta": home, "bytes": 0, "remoto": "", "rama": "", "fecha": 0, "cambios": None, "sinSubir": None, "guardados": False, "raiz": "", "env": False}
    if halt():
        return x
    x["bytes"] = measure(os.path.join(home, ".git"), halt)[0]
    x["env"] = any(os.path.isfile(_long(os.path.join(home, n))) for n in (".env", ".env.local", ".env.production"))
    names = (git(home, "remote") or "").split()
    if names:
        x["remoto"] = clean(git(home, "config", "--get", f"remote.{'origin' if 'origin' in names else names[0]}.url") or "")
    st = git(home, "status", "--porcelain=v1", "--branch", "--untracked-files=normal", "--ignore-submodules=all")
    if st is None:
        return x                                                                      # no git, or a repository it cannot read: unknown, never «clean»
    lines = st.splitlines()
    x["rama"] = re.split(r"\.\.\.| \[", lines[0][3:].removeprefix("No commits yet on "))[0] if lines else ""
    x["cambios"] = len(lines) - 1
    one = (git(home, "log", "-1", "--format=%ct", "--all") or "").strip()
    x["fecha"] = int(one) if one.isdigit() else 0
    n = (git(home, "rev-list", "--count", "--branches", "--not", "--remotes") or "").strip()
    x["sinSubir"] = int(n) if n.isdigit() else None
    x["guardados"] = bool(git(home, "rev-parse", "--verify", "--quiet", "refs/stash"))
    if not x["remoto"]:
        x["raiz"] = ((git(home, "rev-list", "--max-parents=0", "--all") or "").split() or [""])[-1]      # two copies of one history share its first commit
    return x


def verdict(x: dict) -> str:
    if x["cambios"] is None or x["sinSubir"] is None:
        return "nose"
    return "solo" if not x["remoto"] or x["remoto"].startswith("carpeta ") else "pendiente" if x["cambios"] or x["sinSubir"] or x["guardados"] else "subido"


def rows(homes: list[str], say=lambda t: None, halt=lambda: False) -> list[dict]:
    out = []
    with ThreadPoolExecutor(4) as pool:
        for k, x in enumerate(pool.map(lambda h: look(h, halt), homes)):
            out.append({**x, "estado": verdict(x)})
            say(f"Mirando repositorios: {k + 1} de {len(homes)}")
    return out
