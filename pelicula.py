"""ffmpeg, if it is on this PC: a strip of moments of a video and a copy the browser can play, made on the fly. Reads only: what it
makes goes straight to the viewer, never to a file. Without ffmpeg everything else works the same."""
from __future__ import annotations

import json
import os
import subprocess
from threading import Semaphore

MOMENTS = 12
EXE = ".exe" if os.name == "nt" else ""
PLACES = [os.environ.get("FOTOS_FFMPEG", ""), r"C:\ffmpeg\bin", r"C:\ffmpeg", *os.environ.get("PATH", "").split(os.pathsep)]
QUIET = {"creationflags": 0x08000000 | 0x00004000} if os.name == "nt" else {}                # no window, below normal priority
LOCAL = ["-protocol_whitelist", "file,pipe"]                                                 # a playlist must never make it go to the Internet
_turn = Semaphore(3)


def _find(name: str) -> str | None:
    return next((p for d in PLACES if d and os.path.isabs(d) for p in [os.path.join(d, name + EXE)] if os.path.isfile(p)), None)


FFMPEG, FFPROBE = _find("ffmpeg"), _find("ffprobe")


def info(path: str) -> tuple[float, int, int] | None:
    """(seconds, width, height) of the formats whose header video_info cannot read (AVI, MKV, WMV…)."""
    if not FFPROBE:
        return None
    try:
        r = subprocess.run([FFPROBE, "-v", "error", *LOCAL, "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", path],
                           capture_output=True, timeout=20, stdin=subprocess.DEVNULL, **QUIET)
        d = json.loads(r.stdout or b"{}")
        s = d["streams"][0]
        return round(float(d["format"]["duration"]), 2), int(s["width"]), int(s["height"])
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError):
        return None


def moments(secs: float) -> list[float]:
    return [round(secs * (n + .5) / MOMENTS, 2) for n in range(MOMENTS)]


def strip(path: str, secs: float) -> bytes | None:
    """One JPEG with MOMENTS frames side by side, from the start to the end."""
    if not FFMPEG or not secs:
        return None
    args = [FFMPEG, "-v", "error", "-nostdin"]
    for t in moments(secs):
        args += [*LOCAL, "-ss", str(t), "-i", path]
    chain = "".join(f"[{n}:v:0]scale=-2:120:flags=fast_bilinear,setsar=1,format=yuvj420p,trim=end_frame=1,setpts=0[m{n}];" for n in range(MOMENTS)) + "".join(f"[m{n}]" for n in range(MOMENTS)) + f"hstack={MOMENTS}[o]"
    with _turn:
        try:
            r = subprocess.run([*args, "-filter_complex", chain, "-map", "[o]", "-frames:v", "1", "-q:v", "5", "-f", "mjpeg", "pipe:1"],
                               capture_output=True, timeout=40, **QUIET)
        except (OSError, subprocess.TimeoutExpired):
            return None
    return r.stdout or None


def still(path: str, secs: float = 0) -> bytes | None:
    if not FFMPEG:
        return None
    try:
        r = subprocess.run([FFMPEG, "-v", "error", "-nostdin", *LOCAL, "-ss", str(min(1, secs / 3)), "-i", path, "-frames:v", "1", "-f", "mjpeg", "pipe:1"],
                           capture_output=True, timeout=20, **QUIET)
        return r.stdout or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def playable(path: str, start: float = 0) -> subprocess.Popen | None:
    """The video as H.264 while it is being watched (at most 720 lines), for formats the browser does not know."""
    if not FFMPEG:
        return None
    return subprocess.Popen([FFMPEG, "-v", "error", "-nostdin", *LOCAL, "-ss", str(max(0, start)), "-i", path, "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=-2:'min(720,trunc(ih/2)*2)'",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", "-b:a", "128k",
                             "-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **QUIET)
