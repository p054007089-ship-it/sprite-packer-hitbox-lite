#!/usr/bin/env python3
"""Sprite pack verifier (Python 3.9+ stdlib only). Shared by the Lite and Pro editions.

verify_pack(pack, png=None, frames_dir=None) -> (errors, warnings)

Checks:
  * schema keys, integer-only coordinates, unique names, animation references, fps range
  * every frame rect lies inside the atlas, no two frame footprints overlap, the configured padding gap is respected
  * trim offset + rect fit inside the source frame, pivot inside the source frame (warning otherwise), boxes have positive size
  * optional PNG: atlas dimensions equal "size"
  * optional frames_dir: the atlas pixels equal the source frames (trimmed crop, extruded ring) and trimmed-away pixels were really transparent
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import png_io  # noqa: E402

REQUIRED = ("format", "image", "size", "settings", "frames", "animations")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def verify_pack(pack, png=None, frames_dir=None):
    err, warn = [], []
    for k in REQUIRED:
        if k not in pack:
            err.append("missing key: " + k)
    if err:
        return err, warn
    if pack["format"] != "spritepacker-1":
        err.append("unsupported format: %r" % (pack["format"],))
        return err, warn
    aw, ah = pack["size"]["w"], pack["size"]["h"]
    st = pack["settings"]
    pad, ext = st.get("padding", 0), st.get("extrude", 0)
    names = [f["name"] for f in pack["frames"]]
    if len(names) != len(set(names)):
        err.append("duplicate frame names")
    boxes = []
    for f in pack["frames"]:
        n = f["name"]
        r, t, s, p = f["rect"], f["trim"], f["source"], f["pivot"]
        for grp, d in (("rect", r), ("trim", t), ("source", s), ("pivot", p)):
            for k, v in d.items():
                if not _is_int(v):
                    err.append("%s: %s.%s is not an integer" % (n, grp, k))
        if r["w"] <= 0 or r["h"] <= 0:
            err.append("%s: empty rect" % n)
        x0, y0, x1, y1 = r["x"] - ext, r["y"] - ext, r["x"] + r["w"] + ext, r["y"] + r["h"] + ext
        if x0 < 0 or y0 < 0 or x1 > aw or y1 > ah:
            err.append("%s: footprint (%d,%d)-(%d,%d) leaves the %dx%d atlas" % (n, x0, y0, x1, y1, aw, ah))
        boxes.append((n, x0, y0, x1 + pad, y1 + pad))
        if t["x"] < 0 or t["y"] < 0 or t["x"] + r["w"] > s["w"] or t["y"] + r["h"] > s["h"]:
            err.append("%s: trim offset + rect exceed the source size" % n)
        if not (0 <= p["x"] < s["w"] and 0 <= p["y"] < s["h"]):
            warn.append("%s: pivot (%d,%d) is outside the %dx%d source frame" % (n, p["x"], p["y"], s["w"], s["h"]))
        if f["duration"] < 1:
            err.append("%s: duration must be >= 1" % n)
        for grp in ("hitboxes", "hurtboxes"):
            for b in f[grp]:
                if not all(_is_int(b[k]) for k in ("x", "y", "w", "h")):
                    err.append("%s: %s has a non-integer value" % (n, grp))
                elif b["w"] <= 0 or b["h"] <= 0:
                    err.append("%s: %s has a non-positive size" % (n, grp))
                elif b["x"] < 0 or b["y"] < 0 or b["x"] + b["w"] > s["w"] or b["y"] + b["h"] > s["h"]:
                    warn.append("%s: a %s box reaches outside the source frame" % (n, grp[:-1]))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                err.append("overlap (including padding): %s and %s" % (a[0], b[0]))
    known = set(names)
    seen = set()
    for a in pack["animations"]:
        if not 1 <= a["fps"] <= 120:
            err.append("animation %s: fps out of range 1..120" % a["name"])
        if not a["frames"]:
            err.append("animation %s has no frames" % a["name"])
        for n in a["frames"]:
            if n not in known:
                err.append("animation %s references unknown frame %s" % (a["name"], n))
            seen.add(n)
    for n in names:
        if n not in seen:
            warn.append("frame %s is not used by any animation" % n)
    if png is not None:
        w, h, rows = png
        if (w, h) != (aw, ah):
            err.append("atlas PNG is %dx%d but JSON says %dx%d" % (w, h, aw, ah))
        elif frames_dir:
            err.extend(_pixel_check(pack, rows, frames_dir))
    return err, warn


def _pixel_check(pack, atlas_rows, frames_dir):
    err = []
    ext = pack["settings"].get("extrude", 0)
    for f in pack["frames"]:
        path = os.path.join(frames_dir, f["name"] + ".png")
        if not os.path.isfile(path):
            err.append("%s: source frame %s not found" % (f["name"], path))
            continue
        w, h, src = png_io.read_png(path)
        s, r, t = f["source"], f["rect"], f["trim"]
        if (w, h) != (s["w"], s["h"]):
            err.append("%s: source PNG is %dx%d, JSON says %dx%d" % (f["name"], w, h, s["w"], s["h"]))
            continue
        if pack["settings"].get("trim"):
            for y in range(h):
                for x in range(w):
                    inside = t["x"] <= x < t["x"] + r["w"] and t["y"] <= y < t["y"] + r["h"]
                    if not inside and src[y][x * 4 + 3] != 0:
                        err.append("%s: trimmed-away pixel (%d,%d) was not transparent" % (f["name"], x, y))
                        break
                else:
                    continue
                break
        bad = 0
        for j in range(-ext, r["h"] + ext):
            sy = min(max(j, 0), r["h"] - 1)
            for i in range(-ext, r["w"] + ext):
                sx = min(max(i, 0), r["w"] - 1)
                a = atlas_rows[r["y"] + j][(r["x"] + i) * 4:(r["x"] + i) * 4 + 4]
                b = src[t["y"] + sy][(t["x"] + sx) * 4:(t["x"] + sx) * 4 + 4]
                if a != b:
                    bad += 1
        if bad:
            err.append("%s: %d atlas pixels differ from the source frame" % (f["name"], bad))
    return err
