#!/usr/bin/env python3
"""Run a MathVision GeoGebra command script in a headless browser and report what happened.
Does one thing: replay the commands once and describe the result. It never edits your script, never retries,
never decides what to do next.

  python mv_ggb_render.py figure.ggb --out run_dir
  python mv_ggb_render.py figure.ggb --out run_dir --no-geometry --no-png
  python mv_ggb_render.py figure.ggb --out run_dir --browser-path "C:/.../chrome.exe"

What it does for you (the parts that are tedious and easy to get wrong):
  * strips comments, keeps `# @scene {...}` scene directives, and replays the commands in order in a real GeoGebra
    applet (loaded from a local copy of the official applet files; first run downloads about 8.6 MB and caches it);
  * uses the SAME replay logic as the platform (scripting commands like SetColor/SetCaption/SetFixed are applied
    through the applet API; a command that returns false is reported as a failure);
  * writes the interactive preview page (the deliverable), a per-command validation report, the geometry report
    (element bounds per scene, used by mv_eval.py), and a PNG of the initial view per scene.

Outputs in --out:
  07_geogebra_preview.html      the interactive figure. THIS is the final artifact (it needs internet to load GeoGebra)
  07_geogebra_validation.json   every command: success/error, objects created
  07_geogebra_geometry.json     element bounds per scene (feed it to mv_eval.py)
  07_geogebra_objects.json      every final object: type, visible, draggable (isMoveable), defining command
  07_geogebra_scene_<id>.png    screenshot of each scene's initial view (or 07_geogebra_view.png without scenes)
  render_report.json            the JSON printed on stdout

Exit code: 0 all commands succeeded, 1 something failed, 2 bad usage. Needs: pip install playwright, plus a Chromium/
Chrome/Edge on this machine (use --browser-path, or `python -m playwright install chromium`).
"""
import argparse
import base64
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "ggb"
DEPLOY_URL = "https://www.geogebra.org/apps/deployggb.js"
CODEBASE_PATH = "/apps/5.4.920.0/web3d/"
CACHE_ENV = "MATHVISION_GEOGEBRA_CACHE_DIR"
DEPLOY_ENV = "MATHVISION_GEOGEBRA_DEPLOY_URL"
APPLET_W, APPLET_H = 960, 540
TIMEOUT_MS = 45_000
SCENE_PREFIX = "# @scene "
BUTTONS_BEGIN, BUTTONS_END = "# AUTOGEN_SCENE_BUTTONS_BEGIN", "# AUTOGEN_SCENE_BUTTONS_END"
DEFAULT_VIEW = (-7.0, 7.0, -4.0, 4.0)
SET_COORD = re.compile(r"^SetCoordSystem\s*\(([^)]*)\)\s*$", re.I)
PREVIEW_FILE, VALIDATION_FILE, GEOMETRY_FILE = "07_geogebra_preview.html", "07_geogebra_validation.json", "07_geogebra_geometry.json"
OBJECTS_FILE = "07_geogebra_objects.json"
ENV_ERRORS = ("executable doesn't exist", "failed to launch", "browsertype.launch", "did not become ready",
              "deploy script", "net::err", "err_internet_disconnected", "name_not_resolved", "timeout")


# --------------------------------------------------------------------------------------------------------------
# script parsing (same rules as the platform's GeoGebraCodeUtils)
# --------------------------------------------------------------------------------------------------------------

def extract_code(text):
    """Accept a fenced ```geogebra block or raw commands."""
    m = re.search(r"```+\s*(?:geogebra|ggb|text)?\s*\r?\n?([\s\S]*?)\r?\n?```+", text)
    return m.group(1) if m else text


def parse_script(text):
    code = extract_code(text)
    commands, scenes = [], []
    for line in code.splitlines():
        t = line.strip()
        if not t:
            continue
        if t.startswith(SCENE_PREFIX):
            try:
                scenes.append(json.loads(t[len(SCENE_PREFIX):]))
            except ValueError as exc:
                scenes.append({"id": "invalid", "title": "unparseable scene directive: " + str(exc)[:60], "show": [], "hide": []})
            continue
        if t.startswith("#") or t.startswith("//"):
            continue
        commands.append(t)
    return commands, scenes


def view_window(commands):
    view = DEFAULT_VIEW
    for c in commands:
        m = SET_COORD.match(c)
        if not m:
            continue
        parts = [p.strip() for p in m.group(1).split(",")]
        if len(parts) != 4:
            continue
        try:
            xmin, xmax, ymin, ymax = (float(p) for p in parts)
        except ValueError:
            continue
        if xmin < xmax and ymin < ymax:
            view = (xmin, xmax, ymin, ymax)
    return view


# --------------------------------------------------------------------------------------------------------------
# local web server for the applet files
# --------------------------------------------------------------------------------------------------------------

def cache_dir():
    configured = os.environ.get(CACHE_ENV, "").strip()
    return Path(configured) if configured else Path.home() / ".mathvision" / "geogebra"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MathVision GeoGebra validator"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
    if not body:
        raise OSError("empty response body")
    return body


def make_handler(root):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/":
                return self._send(200, b"<!doctype html><meta charset=utf-8><div id=ggb></div>", "text/html")
            local = (root / path.lstrip("/")).resolve()
            if root.resolve() not in local.parents and local != root.resolve():
                return self._send(403, b"forbidden", "text/plain")
            try:
                if not (local.exists() and local.stat().st_size > 0):
                    base = os.environ.get(DEPLOY_ENV, "").strip() if path == "/deployggb.js" else ""
                    url = base or (DEPLOY_URL if path == "/deployggb.js" else "https://www.geogebra.org" + path + ("?" + query if query else ""))
                    data = fetch(url)
                    local.parent.mkdir(parents=True, exist_ok=True)
                    local.write_bytes(data)
                body = local.read_bytes()
            except (OSError, urllib.error.URLError) as exc:
                return self._send(502, ("GeoGebra asset unavailable: %s" % exc).encode(), "text/plain")
            ctype = {"js": "application/javascript", "css": "text/css", "html": "text/html", "png": "image/png",
                     "svg": "image/svg+xml", "woff2": "font/woff2", "woff": "font/woff", "ttf": "font/ttf",
                     "gif": "image/gif"}.get(path.rsplit(".", 1)[-1].lower(), "application/octet-stream")
            self._send(200, body, ctype)

    return Handler


def start_server():
    root = cache_dir()
    root.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# --------------------------------------------------------------------------------------------------------------
# preview page (the deliverable)
# --------------------------------------------------------------------------------------------------------------

def b64(obj):
    return base64.b64encode(json.dumps(obj, ensure_ascii=False).encode("utf-8")).decode("ascii")


def build_preview(commands, scenes, figure_name, scripting_commands):
    html = (ASSETS / "preview.template.html").read_text(encoding="utf-8")
    safe = (figure_name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))
    return (html.replace("{{TITLE}}", safe)
            .replace("{{COMMANDS_B64}}", b64(commands))
            .replace("{{SCENES_B64}}", b64(scenes))
            .replace("{{FIGURE_NAME_JSON}}", json.dumps(figure_name))
            .replace("{{SCRIPTING_COMMANDS_JSON}}", json.dumps(scripting_commands)))


# --------------------------------------------------------------------------------------------------------------
# browser run
# --------------------------------------------------------------------------------------------------------------

def launch(pw, browser_path):
    if browser_path:
        return pw.chromium.launch(headless=True, executable_path=browser_path), "path:" + browser_path
    tried = []
    for label, kw in (("playwright-chromium", {}), ("chrome", {"channel": "chrome"}), ("msedge", {"channel": "msedge"})):
        try:
            return pw.chromium.launch(headless=True, **kw), label
        except Exception as exc:  # noqa: BLE001 - we want to try the next browser
            tried.append("%s: %s" % (label, str(exc).strip().splitlines()[0][:100]))
    raise RuntimeError("could not launch any browser (" + "; ".join(tried) + ")")


def run_browser(args, out, commands, scenes, scripting_commands, view, figure_name):
    from playwright.sync_api import sync_playwright

    console, page_errors, request_failures = [], [], []
    server = start_server()
    port = server.server_address[1]
    origin = "http://127.0.0.1:%d" % port
    result = {"validation": None, "geometry": None, "pngs": [], "browser": None, "error": None, "objects": None}
    try:
        with sync_playwright() as pw:
            browser, result["browser"] = launch(pw, args.browser_path)
            try:
                ctx = browser.new_context(locale="en-US", viewport={"width": APPLET_W + 60, "height": APPLET_H + 80})
                page = ctx.new_page()
                page.set_default_timeout(TIMEOUT_MS)
                page.on("console", lambda m: console.append("%s: %s" % (m.type, m.text[:300])))
                page.on("pageerror", lambda e: page_errors.append(str(e)[:300]))
                page.on("requestfailed", lambda r: request_failures.append("%s :: %s" % (r.url[:200], r.failure)))
                page.goto(origin + "/")
                page.add_script_tag(url=origin + "/deployggb.js")
                page.wait_for_function("() => typeof window.GGBApplet === 'function'", timeout=TIMEOUT_MS)
                page.evaluate("""([params, codebase, timeoutMs]) => {
                    window.__ggbReady = false; window.__ggbInitError = null; window.ggbApplet = null;
                    params.appletOnLoad = function (api) { if (api && typeof api.evalCommand === 'function') { window.ggbApplet = api; window.__ggbReady = true; } };
                    try {
                        const applet = new GGBApplet(params);
                        applet.setHTML5Codebase(codebase, false);
                        applet.inject('ggb');
                        window.__ggbInjected = applet;
                    } catch (e) { window.__ggbInitError = String(e && e.message || e); return; }
                    const started = Date.now();
                    const poll = () => {
                        if (window.__ggbReady || window.__ggbInitError) return;
                        if (!window.ggbApplet && window.__ggbInjected && window.__ggbInjected.getAppletObject) {
                            try { const a = window.__ggbInjected.getAppletObject(); if (a && a.evalCommand) { window.ggbApplet = a; window.__ggbReady = true; return; } } catch (e) {}
                        }
                        if (Date.now() - started > timeoutMs) { window.__ggbInitError = 'GeoGebra applet did not become ready within ' + timeoutMs + 'ms'; return; }
                        setTimeout(poll, 250);
                    };
                    poll();
                }""", [{"appName": "classic", "width": APPLET_W, "height": APPLET_H, "showToolBar": False,
                        "showAlgebraInput": False, "showMenuBar": False, "showResetIcon": False,
                        "enableShiftDragZoom": False, "enableRightClick": False, "useBrowserForJS": True,
                        "id": "ggbValidatorApplet", "perspective": "G"},
                       origin + CODEBASE_PATH, TIMEOUT_MS * 2])
                page.wait_for_function("() => window.__ggbReady === true || !!window.__ggbInitError", timeout=TIMEOUT_MS * 2)
                init_error = page.evaluate("() => window.__ggbInitError || ''")
                if init_error:
                    raise RuntimeError("GeoGebra applet bootstrap failed: " + init_error)
                page.evaluate("() => { ggbApplet.setErrorDialogsActive(false); ggbApplet.setRepaintingActive(false); }")

                replay = (ASSETS / "replay.js").read_text(encoding="utf-8")
                result["validation"] = json.loads(page.evaluate(replay, [commands, scripting_commands]))

                v = result["validation"]
                result["objects"] = page.evaluate("""() => {
                    const out = [];
                    const names = Array.from(ggbApplet.getAllObjectNames() || []).filter(n => !String(n).startsWith('__ggb_cond_'));
                    for (const n of names) {
                        const get = (f, fb) => { try { const r = f(); return r === undefined ? fb : r; } catch (e) { return fb; } };
                        out.push({ name: n, type: get(() => ggbApplet.getObjectType(n), null),
                                   visible: get(() => ggbApplet.getVisible(n), true),
                                   draggable: !!get(() => ggbApplet.isMoveable(n), false),
                                   command: get(() => ggbApplet.getCommandString(n, true), null) || get(() => ggbApplet.getDefinitionString(n), null) });
                    }
                    return out;
                }""")
                if not args.no_geometry and v.get("completed") and v.get("appletLoaded"):
                    geo = (ASSETS / "geometry.js").read_text(encoding="utf-8")
                    view_arg = {"xMin": view[0], "xMax": view[1], "yMin": view[2], "yMax": view[3]}
                    result["geometry"] = json.loads(page.evaluate(geo, [figure_name, json.dumps(scenes), view_arg]))
                if not args.no_png and v.get("completed"):
                    result["pngs"] = take_pngs(page, out, scenes)
                    # scene visibility was changed by the geometry export / png loop; nothing else to restore here
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc).strip().splitlines()[0][:400] if str(exc).strip() else exc.__class__.__name__
    finally:
        server.shutdown()
    result["console"], result["page_errors"], result["request_failures"] = console, page_errors, request_failures
    return result


def take_pngs(page, out, scenes):
    """One PNG per scene (applying the scene's show/hide), or one PNG of the whole construction."""
    pngs = []
    page.evaluate("() => { ggbApplet.setRepaintingActive(true); }")
    time.sleep(0.5)
    targets = scenes if scenes else [None]
    for i, scene in enumerate(targets):
        if scene:
            page.evaluate("""(s) => { for (const n of (s.hide || [])) { try { ggbApplet.setVisible(n, false); } catch (e) {} }
                                       for (const n of (s.show || [])) { try { ggbApplet.setVisible(n, true); } catch (e) {} } }""", scene)
            time.sleep(0.3)
        data = page.evaluate("() => ggbApplet.getPNGBase64(1, false, 96)")
        if not data:
            continue
        sid = re.sub(r"[^A-Za-z0-9_.-]", "_", str((scene or {}).get("id") or "view")) if scene else "view"
        path = out / ("07_geogebra_scene_%s.png" % sid if scene else "07_geogebra_view.png")
        path.write_bytes(base64.b64decode(data))
        pngs.append(str(path))
    return pngs


# --------------------------------------------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------------------------------------------

def failure_summary(validation):
    fails = [c for c in validation.get("commands", []) if c.get("success") is False]
    if not fails:
        return validation.get("error")
    lines = ["GeoGebra found %d failing command(s) out of %d after replaying the full script:" % (len(fails), len(validation.get("commands", [])))]
    for c in fails:
        line = "- Command %d returned false: %s" % (c.get("index", 0), c.get("command", "<missing>"))
        if c.get("error"):
            line += " (%s)" % c["error"]
        lines.append(line)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", help="your GeoGebra command script (never modified)")
    ap.add_argument("--out", required=True, help="work directory for this attempt (created if missing)")
    ap.add_argument("--name", default="GeoGebraFigure", help="figure name (default GeoGebraFigure)")
    ap.add_argument("--browser-path", help="path to a Chromium/Chrome/Edge executable")
    ap.add_argument("--no-geometry", action="store_true", help="skip the geometry export")
    ap.add_argument("--no-png", action="store_true", help="skip the PNG screenshots")
    ap.add_argument("--quiet", action="store_true", help="do not print the report to stdout")
    args = ap.parse_args(argv)

    script = Path(args.script)
    if not script.is_file():
        print("script not found: %s" % script, file=sys.stderr)
        return 2
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("playwright is not installed. Run: python -m pip install playwright", file=sys.stderr)
        return 2
    for needed in ("preview.template.html", "replay.js", "geometry.js"):
        if not (ASSETS / needed).is_file():
            print("missing asset %s next to this script" % (ASSETS / needed), file=sys.stderr)
            return 2

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    text = script.read_text(encoding="utf-8")
    commands, scenes = parse_script(text)
    view = view_window(commands)
    documented = json.loads((ASSETS / "documented_commands.json").read_text(encoding="utf-8")) if (ASSETS / "documented_commands.json").is_file() else {}
    scripting = documented.get("scripting_commands", [])

    (out / PREVIEW_FILE).write_text(build_preview(commands, scenes, args.name, scripting), encoding="utf-8")
    for stale in out.glob("07_geogebra_*"):
        if stale.name != PREVIEW_FILE:
            stale.unlink()

    started = time.time()
    if not commands:
        run = {"validation": {"completed": True, "commands": [], "error": "No executable GeoGebra commands were found after stripping comments."},
               "geometry": None, "pngs": [], "browser": None, "error": None, "objects": None, "console": [], "page_errors": [], "request_failures": []}
    else:
        run = run_browser(args, out, commands, scenes, scripting, view, args.name)
    elapsed = round(time.time() - started, 1)

    v = run["validation"] or {}
    if run["validation"] is not None:
        (out / VALIDATION_FILE).write_text(json.dumps({**v, "consoleMessages": run["console"], "pageErrors": run["page_errors"],
                                                       "requestFailures": run["request_failures"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    if run["objects"] is not None:
        (out / OBJECTS_FILE).write_text(json.dumps(run["objects"], ensure_ascii=False, indent=2), encoding="utf-8")
    if run["geometry"] is not None:
        (out / GEOMETRY_FILE).write_text(json.dumps(run["geometry"], ensure_ascii=False, indent=2), encoding="utf-8")

    failed = [c for c in v.get("commands", []) if c.get("success") is False]
    success = (run["error"] is None and bool(v) and v.get("completed") and not failed and not v.get("error"))
    env_text = " ".join([run["error"] or "", v.get("error") or "", " ".join(run["request_failures"][:3])]).lower()
    error_type = None
    if not success:
        error_type = "environment" if (run["error"] and any(k in env_text for k in ENV_ERRORS)) or (not v and run["error"]) else "code"
    geometry = run["geometry"] or {}
    report = {
        "success": bool(success),
        "error_type": error_type,
        "error": (run["error"] or failure_summary(v)) if not success else None,
        "elapsed_seconds": elapsed,
        "figure_name": args.name,
        "total_commands": len(commands),
        "successful_commands": sum(1 for c in v.get("commands", []) if c.get("success")),
        "failed_commands": len(failed),
        "failed": [{"index": c.get("index"), "command": c.get("command"), "error": c.get("error")} for c in failed],
        "final_objects": v.get("finalObjectNames", []),
        "draggable": [o["name"] for o in (run["objects"] or []) if o.get("draggable") and o.get("visible")],
        "fixed_points": [o["name"] for o in (run["objects"] or []) if o.get("type") == "point" and not o.get("draggable")],
        "scene_directives": [s.get("id") for s in scenes],
        "view": {"x": [view[0], view[1]], "y": [view[2], view[3]], "from_script": any(SET_COORD.match(c) for c in commands)},
        "preview_path": str(out / PREVIEW_FILE),
        "validation_path": str(out / VALIDATION_FILE) if run["validation"] is not None else None,
        "objects_path": str(out / OBJECTS_FILE) if run["objects"] is not None else None,
        "geometry_path": str(out / GEOMETRY_FILE) if run["geometry"] is not None else None,
        "geometry_error": geometry.get("error"),
        "png_paths": run["pngs"],
        "browser": run["browser"],
        "static": static_findings(text, commands, documented),
        "warnings": warnings_for(commands, scenes, v, run, view) + scripting_target_warnings(commands, v),
        "console_errors": [m for m in run["console"] if m.startswith("error")][:5],
        "page_errors": run["page_errors"][:5],
        "request_failures": run["request_failures"][:5],
    }
    text_out = json.dumps(report, ensure_ascii=False, indent=2)
    (out / "render_report.json").write_text(text_out, encoding="utf-8")
    if not args.quiet:
        print(text_out)
    return 0 if success else 1


FULL_WIDTH = re.compile("[，；：。！？（）【】《》“”‘’]")
COMMAND_CALL = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\s*\(")
OBJECT_FIRST = {"SetColor", "SetDynamicColor", "SetLineThickness", "SetLineOpacity", "SetLineStyle", "SetPointStyle",
                "SetPointSize", "SetFilling", "SetDecoration", "ShowLabel", "SetLabelMode", "SetCaption", "SetFixed",
                "SetTooltipMode", "SetTrace", "SetLayer", "SetConditionToShowObject", "SetVisibleInView",
                "SetLevelOfDetail", "SetValue"}


def strip_quoted(command):
    out, quote = [], False
    for i, ch in enumerate(command):
        prev = command[i - 1] if i else ""
        if ch == '"' and prev != chr(92):
            quote = not quote
            out.append(" ")
        else:
            out.append(" " if quote else ch)
    return "".join(out)


def static_findings(text, commands, documented):
    """Report-only version of the platform's static rules. `blockers` are what the platform treats as render blockers
    (it would stop and send the script back for repair); `warnings` are what it only flags."""
    blockers, warnings = [], []
    code = extract_code(text)
    for no, line in enumerate(code.splitlines(), 1):
        m = FULL_WIDTH.search(line)
        if m:
            blockers.append("line %d: full-width punctuation %r (the platform rejects it anywhere, even inside quoted Chinese text): %s"
                            % (no, m.group(), line.strip()[:80]))
    for i, c in enumerate(commands, 1):
        if ";" in c:
            blockers.append("command %d: more than one command on a line (the platform requires one command per line): %s" % (i, c[:80]))
    if not commands:
        blockers.append("no executable GeoGebra commands found")
    known = set(documented.get("all", []))
    if known:
        for i, c in enumerate(commands, 1):
            for name in COMMAND_CALL.findall(strip_quoted(c)):
                if name not in known:
                    warnings.append("command %d: undocumented command %s() (not in the platform's whitelist): %s" % (i, name, c[:80]))
    return {"blockers": blockers, "warnings": warnings}


def scripting_target_warnings(commands, validation):
    """SetColor/SetCaption/... are applied through the applet API, which can return success for an object that does
    not exist. Flag those so a typo in an object name is not mistaken for success."""
    existing = set(validation.get("finalObjectNames", []))
    notes = []
    for i, c in enumerate(commands, 1):
        m = re.match(r"^([A-Za-z][A-Za-z0-9_]*)\s*\((.*)\)$", c.strip())
        if not m or m.group(1) not in OBJECT_FIRST:
            continue
        first = m.group(2).split(",")[0].strip().strip('"').strip("'")
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_']*", first) and first not in existing:
            notes.append("command %d: %s targets %r, which does not exist after the script ran (the command may still report success): %s"
                         % (i, m.group(1), first, c[:80]))
    return notes


def warnings_for(commands, scenes, v, run, view):
    notes = []
    xs, ys = view[1] - view[0], view[3] - view[2]
    aspect = (xs / ys) / (APPLET_W / APPLET_H)
    if abs(aspect - 1) > 0.1:
        notes.append("SetCoordSystem 窗口宽高比是 %.2f,画布是 %.2f:x 和 y 的缩放会不一致,圆会被画成椭圆,相等的长度看起来不相等。"
                     "这种情况下要么让窗口宽高比接近 %.2f(例如 x 范围 = y 范围 × 1.78),要么接受变形" % (xs / ys, APPLET_W / APPLET_H, APPLET_W / APPLET_H))
    if not any(SET_COORD.match(c) for c in commands):
        notes.append("脚本里没有 SetCoordSystem,平台会按默认 (-7, 7, -4, 4) 评估版面,但真实视图不一定是这个窗口")
    if v.get("completed") and not v.get("failedCommands") and not v.get("commands"):
        notes.append("没有命令被执行")
    undefined = [c.get("command") for c in v.get("commands", []) if c.get("success") and any(
        (o.get("defined") is False) for o in c.get("createdObjects", []))]
    if undefined:
        notes.append("这些命令返回成功,但创建出的对象是未定义的(例如依赖的对象不存在或参数不合法):" + "; ".join(undefined[:3]))
    if run["geometry"] is not None and run["geometry"].get("error"):
        notes.append("几何导出失败:" + str(run["geometry"]["error"])[:120])
    return notes


if __name__ == "__main__":
    sys.exit(main())
