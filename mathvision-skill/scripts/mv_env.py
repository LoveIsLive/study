#!/usr/bin/env python3
"""Check whether this machine can render MathVision Manim scenes.

Reports only. It never installs anything and never modifies the system. For every missing item it prints
what is missing, what it breaks, and how to install it, so the agent can tell the user precisely.

  python mv_env.py            human-readable report
  python mv_env.py --json     machine-readable report
  python mv_env.py --deep     also render a tiny scene to prove the toolchain works end to end (a few seconds,
                              needs LaTeX; does NOT touch the network)
  python mv_env.py --geogebra check what GeoGebra figures need instead (python playwright, a Chromium/Chrome/Edge,
                              the GeoGebra applet files / network). With --deep it replays a tiny script for real.

Exit code: 0 = everything required is present, 1 = something required is missing, 2 = --deep render failed.
"""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MIN_PYTHON = (3, 11)
TTS_HOST = "speech.platform.bing.com"


def _which(name):
    return shutil.which(name)


def _module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _installed_version(dist):
    try:
        from importlib import metadata
        return metadata.version(dist)
    except Exception:
        return None


def _os_hint(linux, mac, win):
    system = platform.system()
    return {"Linux": linux, "Darwin": mac, "Windows": win}.get(system, linux)


def _check_font():
    """Chinese text needs a Chinese-capable font. Manim itself only warns when a font is missing, so this
    is a best-effort check: a missing font renders squares instead of failing."""
    wanted = ("microsoft yahei", "noto sans cjk", "noto sans sc", "source han sans", "simhei", "simsun",
              "pingfang", "wenquanyi", "wqy", "hiragino sans gb", "droid sans fallback")
    try:
        if platform.system() == "Windows":
            fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
            names = " ".join(p.name.lower() for p in fonts.glob("*")) if fonts.exists() else ""
            return any(w.replace(" ", "") in names.replace(" ", "") for w in ("msyh", "simhei", "simsun", "notosanscjk"))
        if _which("fc-list"):
            out = subprocess.run(["fc-list", ":lang=zh"], capture_output=True, text=True, timeout=20).stdout.lower()
            return bool(out.strip()) and any(w in out for w in wanted)
        if platform.system() == "Darwin":
            return Path("/System/Library/Fonts/PingFang.ttc").exists() or Path("/Library/Fonts").exists()
    except Exception:
        pass
    return None  # unknown


def _check_tts_reachable():
    import socket
    try:
        with socket.create_connection((TTS_HOST, 443), timeout=4):
            return True
    except OSError:
        return False


def collect(include_network=True):
    items = []

    def add(key, label, ok, required, detail="", fix="", impact=""):
        items.append({"key": key, "label": label, "ok": ok, "required": required,
                      "detail": detail, "fix": fix, "impact": impact})

    py_ok = sys.version_info >= MIN_PYTHON
    add("python", "Python >= 3.11", py_ok, True, platform.python_version(),
        _os_hint("安装 Python 3.11+ (Ubuntu: apt install python3.12)", "brew install python@3.12",
                 "从 python.org 安装 Python 3.11+"),
        "Manim 0.20 需要 Python 3.11 及以上")

    manim_ok = _which("manim") is not None and _module("manim")
    add("manim", "manim 命令与 Python 包", manim_ok, True,
        _installed_version("manim") or ("找到命令但包不可导入" if _which("manim") else ""),
        "python -m pip install manim==0.20.1 numpy==2.4.4", "没有它无法渲染任何视频")

    add("numpy", "numpy", _module("numpy"), True, _installed_version("numpy") or "",
        "python -m pip install numpy", "生成的代码依赖 numpy")

    add("ffmpeg", "ffmpeg", _which("ffmpeg") is not None, True, _which("ffmpeg") or "",
        _os_hint("apt install ffmpeg", "brew install ffmpeg", "从 ffmpeg.org 安装并把 bin 目录加入 PATH"),
        "Manim 用它编码视频")

    latex_ok = _which("latex") is not None
    add("latex", "LaTeX (latex)", latex_ok, True, _which("latex") or "",
        _os_hint("apt install texlive-latex-extra texlive-fonts-extra", "brew install --cask mactex-no-gui",
                 "安装 MiKTeX 或 TeX Live,并把 bin 目录加入 PATH"),
        "MathTex / Tex 公式渲染需要;只用 Text 的场景不受影响,但大多数数学场景都有公式")
    add("dvisvgm", "dvisvgm", _which("dvisvgm") is not None, True, _which("dvisvgm") or "",
        _os_hint("apt install texlive-extra-utils(通常随 TeX Live 附带)", "随 MacTeX 附带",
                 "随 MiKTeX / TeX Live 附带,缺失时在包管理器里补装 dvisvgm"),
        "Manim 把 LaTeX 的 DVI 转成 SVG 时需要")

    font = _check_font()
    add("cjk_font", "中文字体", bool(font), False,
        "未检测到" if font is False else ("无法检测" if font is None else "已检测到"),
        _os_hint("apt install fonts-noto-cjk", "系统自带 PingFang", "系统自带 Microsoft YaHei"),
        "缺中文字体时,中文文字会渲染成方块,不会报错,只能肉眼发现")

    # voiceover is optional: only needed when the storyboard has voiceover_text
    for mod, dist, fix in (("manim_voiceover", "manim-voiceover", "python -m pip install manim-voiceover==0.3.7"),
                           ("edge_tts", "edge-tts", "python -m pip install edge-tts==7.2.8"),
                           ("pydub", "pydub", "python -m pip install pydub==0.25.1"),
                           ("mutagen", "mutagen", "python -m pip install mutagen==1.47.0"),
                           ("sox", "sox", "python -m pip install sox==1.5.0")):
        add(mod, f"{dist}(旁白)", _module(mod), False, _installed_version(dist) or "", fix,
            "只有分镜里有旁白时才需要")
    add("sox_bin", "sox 命令(旁白)", _which("sox") is not None, False, _which("sox") or "",
        _os_hint("apt install sox", "brew install sox", "winget install sox 或从 sourceforge 安装"),
        "manim-voiceover 处理音频需要;只有旁白需要")
    add("pkg_resources", "pkg_resources(旁白)", _module("pkg_resources"), False, "",
        "python -m pip install \"setuptools<81\"", "manim-voiceover 0.3.7 仍然导入它")

    if include_network:
        reach = _check_tts_reachable()
        add("tts_network", "Edge TTS 网络", reach, False, TTS_HOST + ":443",
            "检查网络、代理或防火墙;不能联网时选择不要旁白",
            "旁白合成需要联网访问微软的语音服务;没有网络就无法生成带旁白的视频")
    return items


GGB_HOST = "www.geogebra.org"


def _ggb_cache_dir():
    configured = os.environ.get("MATHVISION_GEOGEBRA_CACHE_DIR", "").strip()
    return Path(configured) if configured else Path.home() / ".mathvision" / "geogebra"


def _find_browser():
    """Which browser Playwright can actually start (same order mv_ggb_render.py tries)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, "playwright is not installed"
    problems = []
    try:
        with sync_playwright() as pw:
            for label, kw in (("playwright-chromium", {}), ("chrome", {"channel": "chrome"}), ("msedge", {"channel": "msedge"})):
                try:
                    browser = pw.chromium.launch(headless=True, **kw)
                    browser.close()
                    return label, ""
                except Exception as exc:  # noqa: BLE001
                    problems.append("%s: %s" % (label, str(exc).strip().splitlines()[0][:80]))
    except Exception as exc:  # noqa: BLE001
        problems.append(str(exc).strip().splitlines()[0][:100])
    return None, "; ".join(problems)


def collect_geogebra(include_network=True):
    items = []

    def add(key, label, ok, required, detail="", fix="", impact=""):
        items.append({"key": key, "label": label, "ok": ok, "required": required,
                      "detail": detail, "fix": fix, "impact": impact})

    add("python", "Python >= 3.11", sys.version_info >= MIN_PYTHON, True, platform.python_version(),
        _os_hint("安装 Python 3.11+", "brew install python@3.12", "从 python.org 安装 Python 3.11+"), "运行 mv_ggb_render.py 需要")
    has_pw = _module("playwright")
    add("playwright", "playwright (Python 包)", has_pw, True, _installed_version("playwright") or "",
        "python -m pip install playwright", "驱动无头浏览器重放 GeoGebra 命令,没有它无法验证和截图")
    browser, why = _find_browser() if has_pw else (None, "需要先装 playwright")
    add("browser", "可启动的 Chromium / Chrome / Edge", browser is not None, True, browser or "",
        "python -m playwright install chromium (或装 Chrome / Edge,然后用 --browser-path 指定)",
        "GeoGebra 小程序跑在浏览器里" + ("" if browser else "。尝试结果:" + why))
    cache = _ggb_cache_dir()
    cached = (cache / "deployggb.js").exists() and (cache / "apps").exists()
    add("applet_cache", "GeoGebra 小程序文件缓存", cached, False, str(cache) if cached else "",
        "第一次运行 mv_ggb_render.py 时会自动下载(约 8.6 MB);之后可离线重放",
        "没有缓存时第一次运行需要联网")
    if include_network:
        try:
            import socket
            with socket.create_connection((GGB_HOST, 443), timeout=4):
                reach = True
        except OSError:
            reach = False
        # Reaching the host matters twice: the first run downloads the applet, and the FINAL preview page
        # loads GeoGebra from this host every time it is opened.
        add("geogebra_network", "能访问 " + GGB_HOST, reach, False, GGB_HOST + ":443",
            "检查网络、代理或防火墙",
            "预览页 07_geogebra_preview.html 每次打开都从 geogebra.org 加载小程序;没有网络就打不开最终产物(本机缓存只用于验证)")
    return items


def deep_check_geogebra(timeout=240):
    """Replay a tiny script with mv_ggb_render.py: proves playwright + browser + applet files really work."""
    import tempfile
    script = "SetCoordSystem(-7.1, 7.1, -4, 4)\nA = Point({0, 0})\nB = Point({3, 0})\ns = Segment(A, B)\nP = Point(s)\n"
    with tempfile.TemporaryDirectory(prefix="mv_env_ggb_") as tmp:
        src = Path(tmp) / "t.ggb"
        src.write_text(script, encoding="utf-8")
        try:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "mv_ggb_render.py"), str(src),
                                   "--out", str(Path(tmp) / "out"), "--no-png", "--quiet"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "超过 %d 秒" % timeout
        report = Path(tmp) / "out" / "render_report.json"
        if report.exists():
            data = json.loads(report.read_text(encoding="utf-8"))
            if data.get("success"):
                return True, "命令全部重放成功,可拖动对象: %s" % (data.get("draggable") or "无")
            return False, str(data.get("error") or "")[:300]
        return False, (proc.stderr or proc.stdout or "没有产出报告").strip()[:300]


def deep_check(timeout=180):
    """Render a one-second scene. Proves manim + ffmpeg (+ latex when a MathTex is used) really work."""
    code = (
        "from manim import *\n"
        "class MainScene(Scene):\n"
        "    def construct(self):\n"
        "        t = MathTex(r'a^2+b^2=c^2')\n"
        "        self.play(Write(t), run_time=0.3)\n"
        "        self.wait(0.2)\n"
    )
    with tempfile.TemporaryDirectory(prefix="mv_env_") as tmp:
        scene = Path(tmp) / "scene.py"
        scene.write_text(code, encoding="utf-8")
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        try:
            proc = subprocess.run(["manim", "render", "-ql", "--media_dir", str(Path(tmp) / "media"),
                                   str(scene), "MainScene"], cwd=tmp, env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except FileNotFoundError:
            return False, "找不到 manim 命令"
        except subprocess.TimeoutExpired:
            return False, f"渲染超过 {timeout} 秒"
        produced = list(Path(tmp).rglob("*.mp4"))
        if proc.returncode == 0 and produced:
            return True, "渲染成功"
        tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-6:])
        return False, tail or f"退出码 {proc.returncode}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--deep", action="store_true", help="另外实际渲染一个小场景")
    ap.add_argument("--no-network", action="store_true", help="跳过联网检查")
    ap.add_argument("--geogebra", action="store_true", help="检查 GeoGebra 目标需要的环境,而不是 Manim 的")
    args = ap.parse_args()

    if args.geogebra:
        return main_geogebra(args)

    items = collect(include_network=not args.no_network)
    missing_required = [i for i in items if i["required"] and not i["ok"]]
    missing_optional = [i for i in items if not i["required"] and not i["ok"]]
    deep = None
    if args.deep:
        ok, message = deep_check()
        deep = {"ok": ok, "message": message}

    report = {
        "platform": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "ready_for_silent_video": not missing_required,
        "ready_for_voiceover": not missing_required and not any(
            not i["ok"] for i in items if i["key"] in
            ("manim_voiceover", "edge_tts", "pydub", "mutagen", "sox", "sox_bin", "pkg_resources", "tts_network")),
        "missing_required": [i["key"] for i in missing_required],
        "missing_optional": [i["key"] for i in missing_optional],
        "items": items,
        "deep_render": deep,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"平台: {report['platform']}   Python: {report['python']}")
        print()
        for i in items:
            mark = "OK  " if i["ok"] else ("缺失" if i["required"] else "可选缺失")
            print(f"[{mark}] {i['label']}" + (f"  ({i['detail']})" if i["detail"] and i["ok"] else ""))
            if not i["ok"]:
                print(f"       影响: {i['impact']}")
                print(f"       办法: {i['fix']}")
        print()
        print("能渲染无旁白视频:", "是" if report["ready_for_silent_video"] else "否")
        print("能渲染带旁白视频:", "是" if report["ready_for_voiceover"] else "否")
        if deep is not None:
            print("实际渲染测试:", "通过" if deep["ok"] else "失败", "-", deep["message"])
    if deep is not None and not deep["ok"]:
        return 2
    return 1 if missing_required else 0


def main_geogebra(args):
    items = collect_geogebra(include_network=not args.no_network)
    missing_required = [i for i in items if i["required"] and not i["ok"]]
    deep = None
    if args.deep and not missing_required:
        ok, message = deep_check_geogebra()
        deep = {"ok": ok, "message": message}
    report = {
        "target": "geogebra",
        "platform": "%s %s" % (platform.system(), platform.release()),
        "python": platform.python_version(),
        "ready_for_geogebra": not missing_required,
        "missing_required": [i["key"] for i in missing_required],
        "missing_optional": [i["key"] for i in items if not i["required"] and not i["ok"]],
        "items": items,
        "deep_render": deep,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("目标: GeoGebra   平台: %s   Python: %s" % (report["platform"], report["python"]))
        print()
        for i in items:
            mark = "OK  " if i["ok"] else ("缺失" if i["required"] else "可选缺失")
            print("[%s] %s%s" % (mark, i["label"], ("  (%s)" % i["detail"]) if i["detail"] and i["ok"] else ""))
            if not i["ok"]:
                print("       影响: " + i["impact"])
                print("       办法: " + i["fix"])
        print()
        print("能验证 GeoGebra 脚本:", "是" if report["ready_for_geogebra"] else "否")
        if deep is not None:
            print("实际重放测试:", "通过" if deep["ok"] else "失败", "-", deep["message"])
    if deep is not None and not deep["ok"]:
        return 2
    return 1 if missing_required else 0


if __name__ == "__main__":
    sys.exit(main())
