"""Dev-time generator (NOT shipped in the skill). Re-run it when GeoGebraRenderService or
GeoGebraValidationSupport change. It extracts the GeoGebra browser-side scripts from GeoGebraRenderService.java
verbatim into mathvision-skill/scripts/ggb/ (only Java string-splices become explicit placeholders; the JavaScript
logic is untouched) and exports the documented command whitelist as documented_commands.json."""
import re
from pathlib import Path

JAVA = Path(r"D:\project\study\src\main\java\com\kwang\study\mathvision\workflow\render\GeoGebraRenderService.java")
OUT = Path(r"D:\project\study\mathvision-skill\scripts\ggb")
OUT.mkdir(parents=True, exist_ok=True)
src = JAVA.read_text(encoding="utf-8").split("\n")
BS = chr(92)
LIT = re.compile(r'^\s*\+?\s*"((?:[^"\\]|\\.)*)"\s*\+?\s*,?\s*$')


def unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == BS and i + 1 < len(s):
            n = s[i + 1]
            out.append({"n": "\n", "t": "\t", '"': '"', "'": "'", BS: BS}.get(n, c + n))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def region(start_marker, end_marker):
    a = next(i for i, l in enumerate(src) if start_marker in l)
    b = next(i for i, l in enumerate(src) if end_marker in l and i > a)
    return src[a:b]


def splice(lines, join):
    """Literal lines -> text; every non-literal Java line must be handled by `repl`, else it is dropped."""
    parts = []
    for l in lines:
        m = LIT.match(l)
        parts.append(unescape(m.group(1)) if m else ("\x01" + l.strip()))
    return parts


# ---- replay (validator) script ---------------------------------------------------------------------------
parts = splice(region("private String executeValidationScript", "private ValidationReport parseValidationReport"), "\n")
res = []
for p in parts:
    if p.startswith("\x01"):
        if "internalHelperPrefix" in p:
            res.append(" const internalHelperPrefix = '__ggb_cond_';")
        continue
    res.append(p)
replay = "\n".join(res).strip()
assert replay.startswith("(async ([commands, scriptingCommands]) => {"), replay[:80]
assert replay.endswith("})"), replay[-30:]
(OUT / "replay.js").write_text(
    "/* Extracted verbatim from GeoGebraRenderService.executeValidationScript (platform).\n"
    " * Called as page.evaluate(<this function>, [commands, scriptingCommandNames]); returns a JSON string. */\n"
    + replay + "\n", encoding="utf-8")

# ---- geometry export script ----------------------------------------------------------------------------
parts = splice(region("private String extractGeometry", "private String buildFallbackElementGeometryReport"), "\n")
res = []
for p in parts:
    if p.startswith("\x01"):
        j = p[1:]
        if "internalHelperPrefix" in j:
            res.append(" const internalHelperPrefix = '__ggb_cond_';")
        elif "VIEW_MIN" in j:
            res.append(" const VIEW_MIN = [view.xMin, view.yMin, 0];")
        elif "VIEW_MAX" in j:
            res.append(" const VIEW_MAX = [view.xMax, view.yMax, 0];")
        elif "min: [" in j and "bounds.xMin" in j:
            res.append("     min: [view.xMin, view.yMin, 0],")
        elif "max: [" in j and "bounds.xMax" in j:
            res.append("     max: [view.xMax, view.yMax, 0],")
        elif "width:" in j:
            res.append("     width: view.xMax - view.xMin,")
        elif "height:" in j:
            res.append("     height: view.yMax - view.yMin")
        continue
    res.append(p)
geo = "\n".join(res).strip()
geo = geo.replace("([figureName, scenesJson]) => {", "([figureName, scenesJson, view]) => {", 1)
assert geo.startswith("([figureName, scenesJson, view]) => {"), geo[:80]
(OUT / "geometry.js").write_text(
    "/* Extracted from GeoGebraRenderService.extractGeometry (platform). The only change: the view window is passed in\n"
    " * as the third argument `view` = {xMin, xMax, yMin, yMax} instead of being spliced in by Java.\n"
    " * Called as page.evaluate(<this function>, [figureName, scenesJson, view]); returns a JSON string. */\n"
    + geo + "\n", encoding="utf-8")

# ---- preview page ------------------------------------------------------------------------------------------
lines = region("private String buildPreviewHtml", "private String buildValidatorHtml")
buf = []
for l in lines:
    m = LIT.match(l)
    if m:
        buf.append(unescape(m.group(1)))
        continue
    j = l.strip()
    if j.startswith('return "<!doctype html>'):
        buf.append("<!doctype html>" + chr(10))
    elif "<title>" in j:
        buf.append("  <title>{{TITLE}}</title>\n")
    elif "<h1>" in j:
        buf.append("      <h1>{{TITLE}}</h1>\n")
    elif "escapeHtml(VALIDATION_FILE)" in j:
        buf.append("07_geogebra_validation.json")
    elif "commands-data" in j:
        buf.append('  <script id="commands-data" type="text/plain">{{COMMANDS_B64}}</script>\n')
    elif "scene-data" in j:
        buf.append('  <script id="scene-data" type="text/plain">{{SCENES_B64}}</script>\n')
    elif "const figureName" in j:
        buf.append("    const figureName = {{FIGURE_NAME_JSON}};\n")
    elif "scriptingCommandNames = new Set" in j:
        buf.append("    const scriptingCommandNames = new Set({{SCRIPTING_COMMANDS_JSON}});\n")
    elif "internalHelperPrefix" in j:
        buf.append("    const internalHelperPrefix = '__ggb_cond_';\n")
    elif j.startswith('+ "</html>'):
        buf.append("</html>" + chr(10))
    elif "DEPLOY_GGB_URL" in j:
        buf.append("        script.src = 'https://www.geogebra.org/apps/deployggb.js';\n")
html = "".join(buf)
html = html[html.index("<!doctype html>"):]
html = html.rstrip() + chr(10)
for ph in ("{{TITLE}}", "{{COMMANDS_B64}}", "{{SCENES_B64}}", "{{FIGURE_NAME_JSON}}", "{{SCRIPTING_COMMANDS_JSON}}"):
    assert ph in html, ph
(OUT / "preview.template.html").write_text(html, encoding="utf-8")
print("replay.js", len(replay), "geometry.js", len(geo), "preview.template.html", len(html))

# ---- documented command whitelist (GeoGebraValidationSupport) ------------------------------------------------
import json

VALIDATION = Path(r"D:\project\study\src\main\java\com\kwang\study\mathvision\workflow\util\GeoGebraValidationSupport.java")
text = VALIDATION.read_text(encoding="utf-8")
groups = {}
for m in re.finditer(r"private static final Set<String> DOCUMENTED_(\w+) = orderedSet\((.*?)\);", text, re.S):
    groups[m.group(1).lower()] = re.findall(r'"([^"]+)"', m.group(2))
groups.pop("commands", None)
every = []
for names in groups.values():
    for n in names:
        if n not in every:
            every.append(n)
groups["all"] = every
(OUT / "documented_commands.json").write_text(json.dumps(groups, indent=1), encoding="utf-8")
print("documented_commands", {k: len(v) for k, v in groups.items()})
