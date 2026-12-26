#!/usr/bin/env python3
"""Render a MathVision Manim script and report what happened. Does one thing: run it, once.

It does NOT edit code, retry, or decide what to do next. The agent reads the report and decides.

  python mv_render.py scene.py --out run_dir
  python mv_render.py scene.py --out run_dir --quality medium --no-geometry
  python mv_render.py scene.py --out run_dir --timeout 900

What it does for you (the parts that are tedious and easy to get wrong):
  * copies the script into --out as scene_render.py and appends the geometry-export hook, so the script you
    wrote is never modified;
  * starts `manim render` with UTF-8 forced, in its own process tree, with a timeout sized from the code;
  * kills the whole process tree when a fatal Python traceback appears on stderr (Manim otherwise keeps
    running), on timeout, and on Ctrl-C;
  * finds the produced mp4 and the geometry report;
  * classifies a failure as "code" or "environment" (using both the error text AND whether the needed tools
    exist on this machine) and extracts a compact traceback.

Output: a JSON report on stdout (and --out/render_report.json). Exit code: 0 rendered, 1 failed, 2 bad usage.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

SCENE_FILE = "scene_render.py"
GEOMETRY_HELPER = "mathvision_geometry_export.py"
EDGE_TTS_HELPER = "mathvision_edge_tts.py"
GEOMETRY_OUTPUT = "07_manim_geometry.json"
GEOMETRY_ENV = "MATHVISION_GEOMETRY_PATH"
QUALITY_FLAGS = {"low": "-ql", "medium": "-qm", "high": "-qh"}
MIN_TIMEOUT_MINUTES = 10
LINES_PER_MINUTE = 120
MINUTES_PER_SCENE = 2

TRACEBACK = "Traceback (most recent call last)"
PY_EXC = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception):\s+.+")
CONTROL_EXC = ("EndSceneEarlyException:", "RerunSceneException:")
ERROR_SIGNATURE = re.compile(r"\b(?:[A-Za-z_][A-Za-z0-9_]*Error|[A-Za-z_][A-Za-z0-9_]*Exception)\s*:\s*.+")
SCENE_DECL = re.compile(r"(?m)^\s*def\s+(scene_[A-Za-z0-9_]*)\s*\(")
SCENE_CALL = re.compile(r"\bself\.(scene_[A-Za-z0-9_]*)\s*\(")

# Same patterns the platform uses to decide "this is the machine, not the code".
ENVIRONMENT_PATTERNS = [re.compile(p, re.I) for p in (
    r"no module named", r"command not found", r"permission denied", r"out of memory", r"disk quota",
    r"segmentation fault", r"\bkilled\b", r"cannot allocate memory", r"ffmpeg.*not found", r"latex.*not found",
    r"dvisvgm.*not found", r"edge tts synthesis failed", r"speech\.platform\.bing\.com",
    r"edge_tts\.exceptions\.(?:noaudioreceived|websocketerror|unexpectedresponse)",
)]
INFRA_WORDS = re.compile(r"\b(cannot|failed|unable|refused|denied|not found|not available|timed? ?out|unreachable)\b", re.I)

CATEGORIES = [
    ("SYNTAX", [r"syntaxerror", r"indentationerror"]),
    ("LATEX_COMPILE_FAILURE", [r"missing \$ inserted", r"latex compilation error", r"latex error converting",
                               r"tex error converting", r"dvisvgm"]),
    ("MANIM_API_MISUSE", [r"documented manim api call", r"invalid animation target"]),
    ("EMPTY_REDRAW_TARGET", [r"empty redraw target", r"cannot animate empty", r"no points to animate", r"zero mobject"]),
    ("NAME_RESOLUTION", [r"nameerror", r"attributeerror"]),
    ("TYPE_VALUE", [r"typeerror", r"valueerror"]),
    ("INDEX_KEY", [r"indexerror", r"keyerror"]),
    ("IMPORT", [r"importerror", r"modulenotfounderror"]),
    ("NOT_IMPLEMENTED", [r"notimplementederror"]),
]


def classify(text):
    low = text or ""
    for name, patterns in CATEGORIES:
        if any(re.search(p, low, re.I) for p in patterns):
            return name
    return "OTHER"


def is_environment_error(text):
    if not text or not text.strip():
        return False
    if any(p.search(text) for p in ENVIRONMENT_PATTERNS):
        return True
    if not ERROR_SIGNATURE.search(text):
        lower = text.lower()
        return len(lower) < 200 and bool(INFRA_WORDS.search(lower))
    return False


def missing_tools(code, stdout, stderr, voiceover):
    """Tools that are demonstrably absent from PATH AND plausibly involved in this failure.

    Error text alone is unreliable: when LaTeX is not installed Manim does not print "latex not found",
    it raises `FileNotFoundError: [WinError 2]` from deep inside subprocess. So we also look at the machine.
    A tool only counts as the cause when it is missing AND the failure shows a file/command lookup failing
    (and, for LaTeX, the code actually uses a LaTeX-backed class). Mere absence is never enough."""
    text = stdout + "\n" + stderr
    lookup_failed = bool(re.search(
        r"FileNotFoundError|No such file or directory|WinError 2|cannot find the file|"
        r"command not found|is not recognized", text, re.I))
    # The \b matters: without it `Text(` would match `Tex(`. Text and MarkupText do NOT need LaTeX.
    needs_latex = bool(re.search(
        r"\b(MathTex|Tex|Matrix|IntegerMatrix|DecimalMatrix|MobjectMatrix|BulletedList|Title|Table|"
        r"MathTable|BraceLabel|BraceText)\s*\(", code))
    missing = []
    if not shutil.which("latex") and lookup_failed and needs_latex:
        missing.append("latex")
    if not shutil.which("dvisvgm") and lookup_failed and needs_latex and shutil.which("latex"):
        missing.append("dvisvgm")
    if not shutil.which("ffmpeg") and lookup_failed:
        missing.append("ffmpeg")
    if voiceover and not shutil.which("sox") and re.search(r"sox", text, re.I):
        missing.append("sox")
    return missing


def estimate_timeout_minutes(code):
    non_blank = sum(1 for line in code.splitlines() if line.strip())
    scenes = {m.group(1) for m in SCENE_DECL.finditer(code)} | {m.group(1) for m in SCENE_CALL.finditer(code)}
    by_lines = -(-non_blank // LINES_PER_MINUTE) if non_blank else 0
    return max(MIN_TIMEOUT_MINUTES, by_lines + max(1, len(scenes)) * MINUTES_PER_SCENE), non_blank, max(1, len(scenes))


def last_traceback(stderr):
    """The last full traceback, exactly as Manim printed it (Rich frames and source context intact)."""
    idx = stderr.rfind(TRACEBACK)
    if idx < 0:
        return ""
    return stderr[idx:].strip()


_BORDER = re.compile(r"^[\s│┃║|]+|[\s│┃║|]+$")


def strip_border(line):
    return _BORDER.sub("", line)


def error_signature(text):
    """The `SomeError: message` line, plus up to two continuation lines (Manim wraps long messages)."""
    lines = (text or "").splitlines()
    for i in range(len(lines) - 1, -1, -1):
        m = ERROR_SIGNATURE.search(lines[i].strip())
        if m:
            sig = m.group().strip()
            extra = []
            for j in range(i + 1, len(lines)):
                nxt = strip_border(lines[j]).strip()
                if not nxt:
                    continue
                if ERROR_SIGNATURE.search(nxt) or nxt.startswith(">") or re.match(r"^[0-9]+\s", nxt):
                    break
                extra.append(nxt)
                if len(extra) == 2:
                    break
            if extra:
                sig += " " + " ".join(extra)
            return sig[:200]
    flat = re.sub(r"\s+", " ", text or "").strip()
    return flat[:200]


def user_frames(tb):
    """The frames that point at the user's script: `scene_render.py:LINE in function` plus the shown source."""
    out = []
    lines = tb.splitlines()
    for i, raw in enumerate(lines):
        line = strip_border(raw)
        if re.search(r"scene_render\.py|mathvision_geometry_export\.py", line, re.I):
            block = [line]
            # Rich prints the frame as: header, blank, a few numbered source lines with `>` on the failing one.
            # Skip blanks and stop right after the `>` line (or at the next frame header).
            for nxt in lines[i + 1:i + 14]:
                clean = strip_border(nxt).rstrip()
                if not clean.strip():
                    continue
                if re.search(r"\.py:\d+ in ", clean):
                    break
                block.append(clean)
                if clean.lstrip().startswith(">"):
                    break
            out.append("\n".join(block))
    return out


def latex_context(text):
    """Manim prints LaTeX problems on stdout as `ERROR LaTeX compilation error: ...` + `Context of error`."""
    lines = text.splitlines()
    hits = [i for i, l in enumerate(lines) if re.search(r"latex compilation error|context of error", l, re.I)]
    if not hits:
        return ""
    keep = set()
    for i in hits:
        keep.update(range(max(0, i - 1), min(len(lines), i + 8)))
    return "\n".join(strip_border(lines[i]).rstrip() for i in sorted(keep) if lines[i].strip())


def compact_error(stdout, stderr, max_frames=3):
    """Short, actionable failure text: signature, the user-code frames, LaTeX context."""
    tb = last_traceback(stderr)
    source = tb or stderr
    signature = error_signature(source) or error_signature(stdout)
    parts = [f"{classify(source + chr(10) + stdout)}: {signature}" if signature else classify(source + stdout)]
    frames = user_frames(tb)[-max_frames:]
    if frames:
        parts.append("Your code (innermost last):\n" + "\n---\n".join(frames))
    tex = latex_context(stdout + "\n" + stderr)
    if tex:
        parts.append("LaTeX:\n" + tex)
    return "\n\n".join(parts)


def kill_tree(proc):
    """Kill the process and everything it started. Manim spawns ffmpeg/latex children."""
    try:
        if platform.system() == "Windows":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=20)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def find_video(out_dir):
    media = out_dir / "media" / "videos"
    if not media.exists():
        return None
    candidates = [p for p in media.rglob("MainScene.mp4") if "partial_movie_files" not in p.parts]
    if not candidates:
        candidates = [p for p in media.rglob("*.mp4") if "partial_movie_files" not in p.parts]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def probe_duration(video):
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration", "-of",
                              "default=nw=1:nk=1", str(video)], capture_output=True, text=True, timeout=30)
        return round(float(out.stdout.strip()), 2)
    except Exception:
        return None


def build_report(**kw):
    kw["video_path"] = str(kw["video_path"]) if kw.get("video_path") else None
    return kw


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", help="your Manim .py (the file is never modified)")
    ap.add_argument("--out", required=True, help="work directory for this attempt (created if missing)")
    ap.add_argument("--scene", default="MainScene", help="scene class to render (default MainScene)")
    ap.add_argument("--quality", choices=sorted(QUALITY_FLAGS), default="low")
    ap.add_argument("--timeout", type=float, default=None, help="minutes; default is sized from the code")
    ap.add_argument("--no-geometry", action="store_true", help="skip the geometry-export hook")
    ap.add_argument("--keep-output", action="store_true", help="do not clear a previous media/ in --out")
    ap.add_argument("--quiet", action="store_true", help="do not stream Manim output to stderr")
    args = ap.parse_args(argv)

    script = Path(args.script)
    if not script.is_file():
        print(f"script not found: {script}", file=sys.stderr)
        return 2
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    code = script.read_text(encoding="utf-8")

    if not args.keep_output:
        shutil.rmtree(out / "media", ignore_errors=True)
    geometry_path = out / GEOMETRY_OUTPUT
    if geometry_path.exists():
        geometry_path.unlink()

    here = Path(__file__).resolve().parent
    instrumented = code
    geometry_helper_ok = False
    if not args.no_geometry:
        helper_src = here / GEOMETRY_HELPER
        if helper_src.is_file():
            shutil.copyfile(helper_src, out / GEOMETRY_HELPER)
            geometry_helper_ok = True
            instrumented = (code.rstrip() + "\n\n"
                            f"from mathvision_geometry_export import patch_scene_for_geometry_export as __mathvision_patch_scene\n"
                            f"{args.scene} = __mathvision_patch_scene({args.scene})\n")
    uses_voice = "mathvision_edge_tts" in code or "EdgeTTSService" in code
    if uses_voice:
        helper_src = here / EDGE_TTS_HELPER
        if helper_src.is_file():
            shutil.copyfile(helper_src, out / EDGE_TTS_HELPER)
    (out / SCENE_FILE).write_text(instrumented, encoding="utf-8")

    minutes, non_blank, scene_count = estimate_timeout_minutes(code)
    if args.timeout:
        minutes = args.timeout
    voiceover = any(t in code for t in ("manim_voiceover", "VoiceoverScene", "self.voiceover("))

    cmd = ["manim", "render", QUALITY_FLAGS[args.quality]]
    if voiceover:
        cmd.append("--disable_caching")
    cmd += ["--media_dir", str(out / "media"), SCENE_FILE, args.scene]
    if platform.system() == "Windows":
        cmd = ["cmd.exe", "/c"] + cmd

    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if geometry_helper_ok:
        env[GEOMETRY_ENV] = str(geometry_path)

    popen_kwargs = dict(cwd=str(out), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                        encoding="utf-8", errors="replace")
    if platform.system() != "Windows":
        popen_kwargs["start_new_session"] = True
    started = time.time()
    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except FileNotFoundError:
        report = build_report(success=False, stage="start", exit_code=None, timed_out=False, killed_on_traceback=False,
                              error_type="environment", category="ENVIRONMENT",
                              error="找不到 manim 命令。先运行 mv_env.py 检查环境。", video_path=None)
        _emit(report, out)
        return 1

    out_buf, err_buf = [], []
    state = {"traceback_seen": False, "fatal": None}

    def pump_out():
        for line in proc.stdout:
            out_buf.append(line)

    def pump_err():
        for line in proc.stderr:
            err_buf.append(line)
            if not args.quiet:
                sys.stderr.write(line)
            if TRACEBACK in line:
                state["traceback_seen"] = True
            elif (state["traceback_seen"] and state["fatal"] is None and PY_EXC.match(line)
                  and not line.strip().startswith(CONTROL_EXC)):
                state["fatal"] = line.strip()
                kill_tree(proc)

    threads = [threading.Thread(target=pump_out, daemon=True), threading.Thread(target=pump_err, daemon=True)]
    for t in threads:
        t.start()
    timed_out = False
    try:
        proc.wait(timeout=minutes * 60)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(proc)
        proc.wait(timeout=10)
    except KeyboardInterrupt:
        kill_tree(proc)
        raise
    for t in threads:
        t.join(timeout=5)

    stdout, stderr = "".join(out_buf), "".join(err_buf)
    elapsed = round(time.time() - started, 1)
    video = find_video(out)
    geometry = geometry_path if geometry_path.exists() else None
    success = proc.returncode == 0 and video is not None and state["fatal"] is None and not timed_out

    base = dict(
        exit_code=proc.returncode, elapsed_seconds=elapsed, timeout_minutes=round(minutes, 1), quality=args.quality,
        code_lines=non_blank, scene_methods=scene_count, voiceover=voiceover,
        geometry_path=str(geometry) if geometry else None, geometry_requested=geometry_helper_ok,
        work_dir=str(out), script=str(out / SCENE_FILE),
    )
    if success:
        report = build_report(success=True, stage="done", timed_out=False, killed_on_traceback=False,
                              video_path=video, duration_seconds=probe_duration(video),
                              size_bytes=video.stat().st_size, warnings=_warnings(stdout, stderr), **base)
    else:
        failure_text = (f"Render timed out after {minutes:g} minutes" if timed_out
                        else (stderr if last_traceback(stderr) or stderr.strip() else stdout))
        combined = failure_text + "\n" + stdout
        env_err = is_environment_error(combined) if not timed_out else False
        if timed_out and TRACEBACK in stderr:
            env_err = is_environment_error(stderr)
        tools = [] if timed_out else missing_tools(code, stdout, stderr, voiceover)
        if tools:
            env_err = True
        report = build_report(
            success=False, stage="timeout" if timed_out else "render", timed_out=timed_out,
            killed_on_traceback=state["fatal"] is not None,
            error_type="environment" if env_err else "code",
            category="ENVIRONMENT" if env_err else classify(combined),
            error=("Render timed out after %g minutes" % minutes) if timed_out and not last_traceback(stderr)
            else compact_error(stdout, stderr),
            full_traceback=last_traceback(stderr) or None, video_path=None,
            missing_tools=tools or None, **base)
        if tools:
            report["error"] = (
                "缺少必需的工具: " + ", ".join(tools) + "。这是机器环境问题,不是代码问题,改代码不会有用。"
                "运行 mv_env.py 查看安装办法。\n\n" + report["error"])
        if not video and proc.returncode == 0 and not state["fatal"] and not timed_out:
            report["error"] = "Manim 退出码为 0,但没有产出视频文件"
            report["error_type"] = "environment"
    _emit(report, out)
    return 0 if report["success"] else 1


def _warnings(stdout, stderr):
    """Things that did not stop the render but are worth a look."""
    notes = []
    text = stdout + "\n" + stderr
    if re.search(r"latex compilation error", text, re.I):
        notes.append("stdout 里有 LaTeX 报错,但 Manim 仍然产出了视频:公式可能渲染不全或缺失")
    if re.search(r"\bWARNING\b", text):
        notes.append("日志里有 WARNING,请查看 stdout")
    return notes


def _emit(report, out):
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (out / "render_report.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    sys.exit(main())
