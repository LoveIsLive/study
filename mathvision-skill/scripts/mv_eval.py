#!/usr/bin/env python3
"""Inspect a MathVision geometry report without reading all of it.

Works on both report kinds, detected from the file: Manim (07_manim_geometry.json) and GeoGebra
(07_geogebra_geometry.json, report_type "geogebra_element_report").

A real report is ~2.4 KB per element; a 5-scene storyboard is easily 1 MB+ (~300k tokens), far too much to
read directly. This tool gives you three levels, so you decide how deep to go:

  1. summary   (default)   layout problems found by the platform's deterministic rules, grouped, with counts
  2. drill-down            list the samples / elements, or print ONE element or ONE sample in full
  3. the raw file          always yours: it is plain JSON, read any slice with the commands below

  python mv_eval.py REPORT.json                         summary of problems
  python mv_eval.py REPORT.json --all                   also include non-blocking observations
  python mv_eval.py REPORT.json --samples               one line per sample (scene method, role, counts)
  python mv_eval.py REPORT.json --elements              one line per distinct element across the whole report
  python mv_eval.py REPORT.json --sample sample-0007    every element of one sample (compact)
  python mv_eval.py REPORT.json --element lbl_A         full raw data of one element (all samples)
  python mv_eval.py REPORT.json --sample sample-0007 --element lbl_A     that element in that sample, raw
  python mv_eval.py REPORT.json --schema                what the report contains, field by field
  python mv_eval.py REPORT.json --json                  the summary as JSON

It ONLY reports. It never edits code or decides anything. Exit code is 0 when there are no blocking issues,
1 when there are, 2 on bad usage / unreadable report.

How the rules work (ported from the platform's SceneEvaluationNode, same thresholds):
  * the frame is taken from the report's frame_bounds (Manim default x[-7.11, 7.11] y[-4, 4]);
  * offscreen: an element's bounds reach or pass a frame edge by more than 0.03;
  * overlap is only checked when at least one of the two is text, and the overlap must be >= 0.015 area AND
    >= 8% of the smaller element; text/text and text/geometry overlaps are blocking, the rest are mostly info;
  * underfilled view: with >= 3 elements, the visible content covers < 25% of the width AND < 20% of the height.
"""
import argparse
import json
import math
import sys
from collections import Counter, OrderedDict
from pathlib import Path

OFFSCREEN_TOLERANCE = 0.03
MIN_OVERLAP_AREA = 0.015
MIN_OVERLAP_RATIO = 0.08
TOUCH_TOLERANCE = 0.12
ENDPOINT_TOLERANCE = 0.18
LINE_TEXT_TOLERANCE = 0.03
MIN_WIDTH_UTILIZATION = 0.25
MIN_HEIGHT_UTILIZATION = 0.20
DEFAULT_FRAME = ([-7.111111, -4.0, 0.0], [7.111111, 4.0, 0.0])
TEXTUAL_CLASS_NAMES = {"Text", "MathTex", "MarkupText"}
POINT_LIKE = ("point", "dot")
LINE_LIKE = ("line", "segment", "ray", "vector", "arrow")


# --------------------------------------------------------------------------------------------------------------
# element model
# --------------------------------------------------------------------------------------------------------------

def _pt(value):
    if isinstance(value, (list, tuple)) and len(value) >= 2 and all(isinstance(v, (int, float)) for v in value[:2]):
        return [float(value[0]), float(value[1]), float(value[2]) if len(value) > 2 and isinstance(value[2], (int, float)) else 0.0]
    return None


def _pts(value):
    return [p for p in (_pt(v) for v in (value or [])) if p is not None]


def _bounds(node):
    if isinstance(node, dict):
        lo, hi = _pt(node.get("min")), _pt(node.get("max"))
        if lo and hi:
            return lo, hi
    return None


def _from_points(points, pad):
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return [min(xs) - pad, min(ys) - pad, 0.0], [max(xs) + pad, max(ys) + pad, 0.0]


def _shape_padding(shape_type):
    t = (shape_type or "").lower()
    if not t:
        return 0.05
    if "point" in t:
        return 0.15
    if any(k in t for k in ("segment", "line", "ray")):
        return 0.05
    return 0.0


GEOGEBRA = {"on": False}   # set by load(): GeoGebra reports use world coordinates and a different element vocabulary


class Element:
    """One visible element of one sample, normalised the same way the platform's evaluator reads it."""

    def __init__(self, raw):
        self.raw = raw
        self.stable_id = raw.get("stable_id")
        self.top_id = raw.get("top_level_stable_id")
        self.name = raw.get("semantic_name") or raw.get("name") or self.stable_id or "?"
        self.cls = raw.get("class_name") or "Unknown"
        self.sem_class = (raw.get("semantic_class") or "")
        self.text = raw.get("display_text")
        self.visible = bool(raw.get("visible", True))
        self.clipped = bool(raw.get("viewport_clipped", False))
        hints = raw.get("shape_hints") or {}
        shape = raw.get("evaluation_shape") or {}
        self.shape_type = shape.get("type") or raw.get("geometry_type")
        geometry_points = _pts(raw.get("geometry_points"))
        eval_points = _pts(shape.get("points")) or _pts(shape.get("sample_points"))
        center_shape = _pt(shape.get("center"))
        if center_shape and not eval_points:
            eval_points = [center_shape]
        self.path = _pts(hints.get("path_points")) or eval_points or geometry_points
        self.start, self.end = _pt(hints.get("start")), _pt(hints.get("end"))
        if (not self.start or not self.end) and len(self.path) >= 2:
            self.start, self.end = self.path[0], self.path[-1]
        self.radius = hints.get("radius") if isinstance(hints.get("radius"), (int, float)) else shape.get("radius")
        self.arc_center = _pt(hints.get("arc_center")) or center_shape
        # Reported bounds: prefer screen space (what is actually on screen), like the platform does.
        b = _bounds(raw.get("screen_bounds")) or _bounds(raw.get("bounds"))
        if b is None and shape:
            b = _bounds(shape) or (_from_points(self.path, _shape_padding(self.shape_type)) if self.path else None)
        if b is None and self.path:
            b = _from_points(self.path, _shape_padding(self.shape_type))
        self.min, self.max = (b if b else (None, None))
        self.center = _pt(raw.get("screen_center")) or _pt(raw.get("center")) or (
            [(self.min[0] + self.max[0]) / 2, (self.min[1] + self.max[1]) / 2, 0.0] if self.min else None)
        self.width = max(self.max[0] - self.min[0], 0.0) if self.min else 0.0
        self.height = max(self.max[1] - self.min[1], 0.0) if self.min else 0.0

    # ---- classification, same definitions as the platform -------------------------------------------------
    @property
    def textual(self):
        return (self.sem_class.lower() == "text" or self.cls in TEXTUAL_CLASS_NAMES or self.text is not None
                or (GEOGEBRA["on"] and self.cls.lower() in ("text", "numeric", "angle")))

    @property
    def point_like(self):
        return self.sem_class.lower() in POINT_LIKE or self.cls in ("Dot", "Dot3D")

    @property
    def line_like(self):
        return (self.sem_class.lower() in LINE_LIKE or self.cls in ("Line", "DashedLine", "Arrow", "Vector", "TangentLine")
                or (GEOGEBRA["on"] and self.cls.lower() in ("segment", "line", "ray", "vector")))

    @property
    def circle_like(self):
        return ((self.shape_type or "").lower() == "circle" or self.cls in ("Circle", "Arc", "AnnularSector")
                or (GEOGEBRA["on"] and self.cls.lower() in ("circle", "ellipse", "conic", "arc", "sector")))

    @property
    def zero_area(self):
        return self.width <= 1e-9 and self.height <= 1e-9

    def eval_bounds(self):
        """Bounds used for judging. NOTE: the platform recomputes circle bounds from shape_hints.arc_center +- radius
        when both exist. After `.move_to()`/`.shift()` Manim leaves arc_center at its construction value, so that
        rule can disagree with the real on-screen position. We use the reported on-screen bounds instead (and
        say so in the output when the two disagree), which is what the learner actually sees."""
        return (self.min, self.max) if self.min else (None, None)

    def stale_center_warning(self):
        if GEOGEBRA["on"]:
            return None
        if self.circle_like and self.radius and self.arc_center and self.min:
            platform_min = [self.arc_center[0] - self.radius, self.arc_center[1] - self.radius]
            if abs(platform_min[0] - self.min[0]) > 0.05 or abs(platform_min[1] - self.min[1]) > 0.05:
                return (f"shape_hints.arc_center={self.arc_center[:2]} does not match the on-screen bounds "
                        f"(the element was moved after creation); on-screen bounds were used")
        return None

    def label(self):
        base = self.name
        if self.text:
            base += f' "{self.text}"'
        return f"{base} [{self.cls}]"


def _family_key(name):
    v = (name or "").lower()
    if not v:
        return None
    for token in ("label_", "point_", "seg_", "line_", "brace_", "bar_"):
        v = v.replace(token, "")
    for token in ("label", "point", "segment", "line"):
        v = v.replace(token, "")
    import re
    v = re.sub(r"[\s\-]+", "_", v)
    cut = v.find("_")
    v = v[:cut] if cut > 0 else v
    v = re.sub(r"[^a-z0-9]", "", v)
    return v or None


# --------------------------------------------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------------------------------------------

def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _inside(p, lo, hi, tol):
    return lo[0] - tol <= p[0] <= hi[0] + tol and lo[1] - tol <= p[1] <= hi[1] + tol


def _on_seg(p, a, b, o, tol):
    return abs(o) <= tol and _inside(p, [min(a[0], b[0]), min(a[1], b[1]), 0], [max(a[0], b[0]), max(a[1], b[1]), 0], tol)


def _seg_hit(a1, a2, b1, b2, tol):
    o1, o2, o3, o4 = _orient(a1, a2, b1), _orient(a1, a2, b2), _orient(b1, b2, a1), _orient(b1, b2, a2)
    if ((o1 > tol and o2 < -tol) or (o1 < -tol and o2 > tol)) and ((o3 > tol and o4 < -tol) or (o3 < -tol and o4 > tol)):
        return True
    return _on_seg(b1, a1, a2, o1, tol) or _on_seg(b2, a1, a2, o2, tol) or _on_seg(a1, b1, b2, o3, tol) or _on_seg(a2, b1, b2, o4, tol)


def _pt_seg_dist(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    ls = vx * vx + vy * vy
    if ls <= 1e-9:
        return _dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ls))
    return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))


def _seg_hits_box(a, b, lo, hi, tol):
    if _inside(a, lo, hi, tol) or _inside(b, lo, hi, tol):
        return True
    bl, br, tl, tr = [lo[0], lo[1], 0], [hi[0], lo[1], 0], [lo[0], hi[1], 0], [hi[0], hi[1], 0]
    return any(_seg_hit(a, b, p, q, tol) for p, q in ((bl, br), (br, tr), (tr, tl), (tl, bl)))


def _geometry_touches_text(g, lo, hi):
    """Does a non-text element actually cross the text's box (not just its bounding box)?"""
    if len(g.path) >= 1 and not g.circle_like:
        prev = None
        for p in g.path:
            if _inside(p, lo, hi, LINE_TEXT_TOLERANCE):
                return True
            if prev and _seg_hits_box(prev, p, lo, hi, LINE_TEXT_TOLERANCE):
                return True
            prev = p
        return False
    if g.circle_like and g.radius and g.min:
        # use the on-screen circle: center from the bounds, radius from the shape hint
        cx, cy = (g.min[0] + g.max[0]) / 2, (g.min[1] + g.max[1]) / 2
        r = g.radius
        nx, ny = max(lo[0], min(cx, hi[0])), max(lo[1], min(cy, hi[1]))
        d = math.hypot(cx - nx, cy - ny)
        if r - LINE_TEXT_TOLERANCE <= d <= r + LINE_TEXT_TOLERANCE:
            return True
        return any(_inside(q, lo, hi, LINE_TEXT_TOLERANCE) for q in ([cx + r, cy, 0], [cx - r, cy, 0], [cx, cy + r, 0], [cx, cy - r, 0]))
    if g.line_like and g.start and g.end:
        return _seg_hits_box(g.start, g.end, lo, hi, LINE_TEXT_TOLERANCE)
    return True


def _best_center(e):
    return e.center or (e.arc_center if e.arc_center else None)


# --------------------------------------------------------------------------------------------------------------
# the rules
# --------------------------------------------------------------------------------------------------------------

def _issue(kind, severity, code, message, a, b=None, **extra):
    d = OrderedDict(type=kind, severity=severity, reason_code=code, message=message,
                    element=a.name, element_text=a.text)
    if b is not None:
        d["other_element"] = b.name
        d["other_text"] = b.text
    d.update(extra)
    return d


def check_offscreen(e, fmin, fmax):
    lo, hi = e.eval_bounds()
    if lo is None:
        return None
    lower = lambda v, m: v <= m or (m - v) > OFFSCREEN_TOLERANCE
    upper = lambda v, m: v >= m or (v - m) > OFFSCREEN_TOLERANCE
    left, right = lower(lo[0], fmin[0]), upper(hi[0], fmax[0])
    bottom, top = lower(lo[1], fmin[1]), upper(hi[1], fmax[1])
    if not (left or right or bottom or top):
        return None
    ov = OrderedDict(left=round(max(fmin[0] - lo[0], 0.0), 3) if left else 0.0,
                     right=round(max(hi[0] - fmax[0], 0.0), 3) if right else 0.0,
                     top=round(max(hi[1] - fmax[1], 0.0), 3) if top else 0.0,
                     bottom=round(max(fmin[1] - lo[1], 0.0), 3) if bottom else 0.0)
    sides = ", ".join(f"{k} by {v}" for k, v in ov.items() if v)
    if GEOGEBRA["on"] and e.clipped:
        # GeoGebra exports an infinite Line / Ray as a long stand-in segment (about +-1000 parameter units), and the
        # offscreen check works on that segment's bounds, so it can fire even when the line is inside the view. We keep
        # the platform's verdict and add context, so a correct figure is not shrunk just to silence it.
        return _issue("offscreen", "blocking", "OFFSCREEN",
                      f"{e.label()} is an unbounded {e.cls.lower()} and the report stretches it past the frame ({sides}); "
                      f"the report exports unbounded lines and rays as long segments, so this may not be a real layout problem", e, overflow=ov,
                      likely_false_positive=True,
                      recommended_action="check whether it is meant to be unbounded. If it should end inside the view, you can try a Segment between two points; otherwise keep it and mention the flag")
    return _issue("offscreen", "blocking", "OFFSCREEN",
                  f"{e.label()} extends outside the frame ({sides})", e, overflow=ov,
                  recommended_action=("widen the SetCoordSystem(x_min, x_max, y_min, y_max) window first, then move or scale the construction only if the view becomes sparse"
                                      if GEOGEBRA["on"] else
                                      "expand the Axes x_range/y_range first, then recentre/scale only if needed"))


def check_underfilled(elements, fmin, fmax):
    seen = [e for e in elements if e.visible and e.min]
    if len(seen) < 3:
        return None
    x0, y0 = min(e.min[0] for e in seen), min(e.min[1] for e in seen)
    x1, y1 = max(e.max[0] for e in seen), max(e.max[1] for e in seen)
    fw, fh = fmax[0] - fmin[0], fmax[1] - fmin[1]
    if fw <= 0 or fh <= 0:
        return None
    ux, uy = (x1 - x0) / fw, (y1 - y0) / fh
    if ux >= MIN_WIDTH_UTILIZATION or uy >= MIN_HEIGHT_UTILIZATION:
        return None
    return OrderedDict(type="underfilled_view", severity="blocking", reason_code="UNDERFILLED_VIEW",
                       message=f"Visible objects occupy only {ux * 100:.0f}% of frame width and {uy * 100:.0f}% of frame height",
                       element="visible-bounds", element_text=None, width_utilization=round(ux, 3),
                       height_utilization=round(uy, 3),
                       recommended_action="scale or spread the construction inside the frame")


def _should_check(a, b):
    if not a.visible or not b.visible:
        return False
    if a.stable_id and a.stable_id == b.stable_id:
        return False
    if a.top_id and b.top_id and a.top_id == b.top_id:
        return False
    if a.cls == b.cls and a.zero_area and b.zero_area:
        return False
    return a.textual or b.textual


def _overlap(a, b):
    (alo, ahi), (blo, bhi) = a.eval_bounds(), b.eval_bounds()
    if alo is None or blo is None:
        return None
    w = min(ahi[0], bhi[0]) - max(alo[0], blo[0])
    h = min(ahi[1], bhi[1]) - max(alo[1], blo[1])
    if w <= 1e-9 or h <= 1e-9:
        return None
    area = w * h
    la = max((ahi[0] - alo[0]) * (ahi[1] - alo[1]), 1e-9)
    lb = max((bhi[0] - blo[0]) * (bhi[1] - blo[1]), 1e-9)
    if area < MIN_OVERLAP_AREA or area / min(la, lb) < MIN_OVERLAP_RATIO:
        return None
    return round(area, 4), [round(max(alo[0], blo[0]), 3), round(max(alo[1], blo[1]), 3)], [round(min(ahi[0], bhi[0]), 3), round(min(ahi[1], bhi[1]), 3)]


def _point_touches_line(p, l):
    c = _best_center(p)
    if c is None or not l.start or not l.end:
        return False
    d = _pt_seg_dist(c, l.start, l.end)
    if d > TOUCH_TOLERANCE:
        return False
    return _dist(c, l.start) <= ENDPOINT_TOLERANCE or _dist(c, l.end) <= ENDPOINT_TOLERANCE or d <= TOUCH_TOLERANCE


def _lines_interact(a, b):
    if not (a.start and a.end and b.start and b.end):
        return False
    if _seg_hit(a.start, a.end, b.start, b.end, TOUCH_TOLERANCE):
        return True
    return any(_pt_seg_dist(p, q1, q2) <= TOUCH_TOLERANCE for p, q1, q2 in
               ((a.start, b.start, b.end), (a.end, b.start, b.end), (b.start, a.start, a.end), (b.end, a.start, a.end)))


def classify_overlap(a, b, ov):
    area, omin, omax = ov
    extra = dict(intersection_area=area, intersection_bounds=OrderedDict(min=omin, max=omax))
    if a.textual and b.textual:
        return _issue("overlap", "blocking", "TEXT_TEXT_OVERLAP", f"Text elements {a.label()} and {b.label()} overlap", a, b,
                      recommended_action="separate the text blocks", **extra)
    if a.textual or b.textual:
        t, o = (a, b) if a.textual else (b, a)
        fa, fb = _family_key(t.name), _family_key(o.name)
        if fa and fa == fb:
            return _issue("overlap", "warning", "TEXT_ATTACHED_TO_OWN_OBJECT",
                          f"Label {t.label()} overlaps its attached object {o.label()}", t, o,
                          recommended_action="ignore, or adjust the label buffer", **extra)
        if not _geometry_touches_text(o, t.min, t.max):
            return None
        return _issue("overlap", "blocking", "TEXT_GEOMETRY_OVERLAP",
                      f"Text element {t.label()} overlaps geometry element {o.label()}", t, o,
                      recommended_action="move the text away from the geometry", **extra)
    if a.point_like and b.point_like:
        fa, fb = _family_key(a.name), _family_key(b.name)
        if {fa, fb} == {"p", "pstar"} and _best_center(a) and _best_center(b) and _dist(_best_center(a), _best_center(b)) <= ENDPOINT_TOLERANCE:
            return _issue("overlap", "info", "OPTIMAL_POINT_ALIGNMENT", f"{a.label()} and {b.label()} are intentionally aligned at the optimal point", a, b, **extra)
    if (a.point_like and b.line_like) or (b.point_like and a.line_like):
        return None
    if a.line_like and b.line_like:
        if not _lines_interact(a, b):
            return None
        return _issue("overlap", "info", "GEOMETRIC_LINE_INTERSECTION", f"Lines {a.label()} and {b.label()} intersect as part of the construction", a, b,
                      recommended_action="keep if readable", **extra)
    if _family_key(a.name) and _family_key(a.name) == _family_key(b.name):
        return _issue("overlap", "info", "SAME_FAMILY_CONTACT", f"{a.label()} and {b.label()} belong to the same family and overlap", a, b, **extra)
    return _issue("overlap", "blocking", "GEOMETRY_GEOMETRY_OVERLAP", f"Geometry elements {a.label()} and {b.label()} overlap", a, b,
                  recommended_action="review if the overlap obscures the teaching focus", **extra)


def evaluate_sample(sample, fmin, fmax):
    everything = [Element(r) for r in sample.get("elements", [])]
    elements = [e for e in everything if e.visible and e.min]
    issues, notes = [], []
    unbounded = [e for e in everything if e.visible and not e.min]
    if unbounded:
        shown = ", ".join(e.name + (" (text)" if e.textual else f" ({e.cls})") for e in unbounded[:6])
        more = f" and {len(unbounded) - 6} more" if len(unbounded) > 6 else ""
        notes.append(f"{len(unbounded)} visible element(s) have no bounds in the report and were NOT checked: {shown}{more}"
                     + (". GeoGebra reports carry no position for text and polygons, so their offscreen/overlap problems cannot be seen here: check the PNG"
                        if GEOGEBRA["on"] else ""))
    for e in elements:
        off = check_offscreen(e, fmin, fmax)
        if off:
            issues.append(off)
        warn = e.stale_center_warning()
        if warn:
            notes.append(f"{e.name}: {warn}")
    under = check_underfilled(elements, fmin, fmax)
    if under:
        issues.append(under)
    for i, a in enumerate(elements):
        for b in elements[i + 1:]:
            if not _should_check(a, b):
                continue
            ov = _overlap(a, b)
            if ov is None:
                continue
            issue = classify_overlap(a, b, ov)
            if issue:
                issues.append(issue)
    return elements, issues, notes


# --------------------------------------------------------------------------------------------------------------
# report assembly and output
# --------------------------------------------------------------------------------------------------------------

def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"cannot read geometry report {path}: {exc}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(data, dict) or not isinstance(data.get("samples"), list):
        print(f"{path} is not a geometry report (no 'samples' list)", file=sys.stderr)
        sys.exit(2)
    GEOGEBRA["on"] = (data.get("report_type") == "geogebra_element_report")
    return data


def frame_of(data):
    fb = data.get("frame_bounds") or {}
    return _pt(fb.get("min")) or DEFAULT_FRAME[0], _pt(fb.get("max")) or DEFAULT_FRAME[1]


def evaluate(data):
    fmin, fmax = frame_of(data)
    samples, totals = [], Counter()
    for s in data["samples"]:
        elements, issues, notes = evaluate_sample(s, fmin, fmax)
        blocking = sum(1 for i in issues if i["severity"] == "blocking")
        samples.append(OrderedDict(
            sample_id=s.get("sample_id"), play_index=s.get("play_index"), sample_role=s.get("sample_role"),
            scene_method=s.get("scene_method"), source_line=s.get("source_line"), source_code=s.get("source_code"),
            element_count=len(elements), issue_count=len(issues), blocking_count=blocking, issues=issues, notes=notes))
        totals["samples"] += 1
        totals["elements"] += len(elements)
        totals["issues"] += len(issues)
        totals["blocking"] += blocking
        totals["issue_samples"] += 1 if issues else 0
        for i in issues:
            totals[f"type:{i['type']}"] += 1
            totals[f"code:{i['reason_code']}"] += 1
    return OrderedDict(frame=OrderedDict(min=fmin, max=fmax), totals=totals, samples=samples)


def _group_blocking(result):
    """Same problem seen in many samples is one problem: group by (reason, element(s)) and list where."""
    groups = OrderedDict()
    for s in result["samples"]:
        for i in s["issues"]:
            key = (i["reason_code"], i["element"], i.get("other_element"))
            g = groups.setdefault(key, OrderedDict(issue=i, samples=[], methods=OrderedDict()))
            g["samples"].append(s["sample_id"])
            if s["scene_method"]:
                g["methods"][s["scene_method"]] = True
    return list(groups.values())


def print_summary(result, show_all, as_json):
    t = result["totals"]
    approved = t["blocking"] == 0
    groups = _group_blocking(result)
    if as_json:
        out = OrderedDict(approved=approved, frame=result["frame"], samples=t["samples"], elements_seen=t["elements"],
                          samples_with_issues=t["issue_samples"], blocking_issues=t["blocking"], total_observations=t["issues"],
                          by_reason=OrderedDict((k[5:], v) for k, v in t.items() if k.startswith("code:")),
                          problems=[OrderedDict(severity=g["issue"]["severity"], reason_code=g["issue"]["reason_code"],
                                                message=g["issue"]["message"], element=g["issue"]["element"],
                                                other_element=g["issue"].get("other_element"),
                                                recommended_action=g["issue"].get("recommended_action"),
                                                scene_methods=list(g["methods"]), sample_count=len(g["samples"]),
                                                first_sample=g["samples"][0], overflow=g["issue"].get("overflow"),
                                                intersection_area=g["issue"].get("intersection_area"))
                                    for g in groups if show_all or g["issue"]["severity"] == "blocking"],
                          notes=[n for s in result["samples"] for n in s["notes"]])
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return approved
    fmin, fmax = result["frame"]["min"], result["frame"]["max"]
    print(f"frame: x[{fmin[0]:.2f}, {fmax[0]:.2f}]  y[{fmin[1]:.2f}, {fmax[1]:.2f}]   "
          f"samples: {t['samples']}   elements seen: {t['elements']}")
    print(f"RESULT: {'PASS - no blocking layout issues' if approved else 'FAIL - ' + str(t['blocking']) + ' blocking issue(s) in ' + str(t['issue_samples']) + ' sample(s)'}"
          f"   ({t['issues'] - t['blocking']} non-blocking observation(s))")
    shown = [g for g in groups if show_all or g["issue"]["severity"] == "blocking"]
    if shown:
        print()
        print("Problems (same problem in several samples is listed once):")
    for g in shown:
        i = g["issue"]
        where = ", ".join(g["methods"]) or "?"
        more = f" (+{len(g['samples']) - 1} more sample(s))" if len(g["samples"]) > 1 else ""
        print(f"  [{i['severity']}] {i['reason_code']}: {i['message']}")
        print(f"      in {where}; first seen {g['samples'][0]}{more}")
        if i.get("overflow"):
            print(f"      overflow: {dict(i['overflow'])}")
        if i.get("intersection_area") is not None:
            print(f"      overlap area {i['intersection_area']} at {i['intersection_bounds']['min']} .. {i['intersection_bounds']['max']}")
        if i.get("recommended_action"):
            print(f"      suggestion: {i['recommended_action']}")
    notes = [n for s in result["samples"] for n in s["notes"]]
    if notes:
        print()
        print("Notes:")
        for n in OrderedDict.fromkeys(notes):
            print("  -", n)
    print()
    print("Drill down:  --samples | --elements | --sample ID | --element NAME   (raw JSON stays readable)")
    return approved


def cmd_samples(data):
    print(f"{'sample':12} {'role':14} {'play':>4} {'elems':>5}  scene_method / source")
    for s in data["samples"]:
        src = (s.get("source_code") or "").strip()
        print(f"{str(s.get('sample_id')):12} {str(s.get('sample_role')):14} {str(s.get('play_index')):>4} "
              f"{len(s.get('elements', [])):>5}  {s.get('scene_method') or '-'}  {src[:60]}")


def cmd_elements(data):
    seen = OrderedDict()
    for s in data["samples"]:
        for r in s.get("elements", []):
            e = Element(r)
            rec = seen.setdefault(e.name, dict(cls=e.cls, text=e.text, samples=0, first=s.get("sample_id"), last=s.get("sample_id")))
            rec["samples"] += 1
            rec["last"] = s.get("sample_id")
    print(f"{'element':26} {'class':14} {'in samples':>10}  first..last   text")
    for name, r in seen.items():
        print(f"{name[:26]:26} {r['cls'][:14]:14} {r['samples']:>10}  {r['first']}..{r['last']}   {(r['text'] or '')[:30]}")


def cmd_sample(data, sample_id):
    for s in data["samples"]:
        if s.get("sample_id") == sample_id:
            print(f"{sample_id}  role={s.get('sample_role')}  scene_method={s.get('scene_method')}  line={s.get('source_line')}")
            print(f"source: {(s.get('source_code') or '').strip()}")
            print(f"{'element':24} {'class':12} {'x range':>20} {'y range':>20}  text")
            for r in s.get("elements", []):
                e = Element(r)
                if not e.min:
                    print(f"{e.name[:24]:24} {e.cls[:12]:12} (no bounds)")
                    continue
                print(f"{e.name[:24]:24} {e.cls[:12]:12} [{e.min[0]:7.2f},{e.max[0]:7.2f}]   [{e.min[1]:7.2f},{e.max[1]:7.2f}]  {(e.text or '')[:30]}")
            return True
    print(f"no sample {sample_id!r}. Use --samples to list them.", file=sys.stderr)
    return False


def cmd_element(data, name, sample_id=None):
    found = 0
    for s in data["samples"]:
        if sample_id and s.get("sample_id") != sample_id:
            continue
        for r in s.get("elements", []):
            if name in (r.get("semantic_name"), r.get("name"), r.get("stable_id")):
                found += 1
                print(json.dumps(OrderedDict(sample_id=s.get("sample_id"), scene_method=s.get("scene_method"), element=r),
                                 ensure_ascii=False, indent=2))
    if not found:
        print(f"no element {name!r}" + (f" in {sample_id}" if sample_id else "") + ". Use --elements to list them.", file=sys.stderr)
    return bool(found)


def cmd_schema(data):
    print("Top-level keys:", ", ".join(data.keys()))
    for k in ("scene_name", "report_type", "report_version", "manim_version", "element_bounds_space", "sample_count", "frame_size"):
        if k in data:
            print(f"  {k}: {data[k]}")
    print("  frame_bounds:", json.dumps(data.get("frame_bounds")))
    s = data["samples"][0] if data["samples"] else {}
    print("\nEach sample has:", ", ".join(s.keys()))
    print("  sample_role: why it was taken (scene_final = end of a scene method; others = during an animation)")
    print("  scene_method / source_line / source_code: where in YOUR code this sample came from")
    e = (s.get("elements") or [{}])[0]
    print("\nEach element has:", ", ".join(e.keys()))
    print("  semantic_name  : a readable name inferred from your variable / class (e.g. 'A', 'label_P')")
    print("  screen_bounds  : min/max x,y of the element ON SCREEN in Manim frame units  <- what overlap/offscreen use")
    print("  world_bounds   : the same in the scene's own coordinates (differs when there is a camera/axes transform)")
    print("  shape_hints    : radius/arc_center/start/end/path_points (geometry type dependent).")
    print("                   WARNING: arc_center is NOT updated by move_to()/shift(); trust screen_bounds for position.")
    print("  display_text   : the text of Text/MathTex, if any")
    print("\nRead one slice with:  --sample ID   or   --element NAME   (add both to narrow further)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", help="07_manim_geometry.json from mv_render.py")
    ap.add_argument("--all", action="store_true", help="also list non-blocking observations")
    ap.add_argument("--json", action="store_true", help="summary as JSON")
    ap.add_argument("--samples", action="store_true", help="one line per sample")
    ap.add_argument("--elements", action="store_true", help="one line per distinct element")
    ap.add_argument("--sample", metavar="ID", help="a sample id, e.g. sample-0007")
    ap.add_argument("--element", metavar="NAME", help="an element semantic_name / stable_id")
    ap.add_argument("--schema", action="store_true", help="explain the report's fields")
    args = ap.parse_args(argv)

    data = load(args.report)
    if args.schema:
        cmd_schema(data)
        return 0
    if args.samples:
        cmd_samples(data)
        return 0
    if args.elements:
        cmd_elements(data)
        return 0
    if args.element:
        return 0 if cmd_element(data, args.element, args.sample) else 2
    if args.sample:
        return 0 if cmd_sample(data, args.sample) else 2
    approved = print_summary(evaluate(data), args.all, args.json)
    return 0 if approved else 1


if __name__ == "__main__":
    sys.exit(main())
