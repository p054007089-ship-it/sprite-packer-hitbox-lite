#!/usr/bin/env python3
"""Sprite Packer + Hitbox Lite (MIT) - shelf packer and JSON verifier (Python 3.9+ stdlib only).

  spritepack_lite.py pack   FRAMES_DIR|PNG...  --out DIR --name hero [--padding 1 --fps 8]
  spritepack_lite.py verify hero.json [--atlas hero.png] [--frames FRAMES_DIR]

The JSON uses the same "spritepacker-1" schema as the Pro edition: frame rects, source size, pivot, hitboxes, hurtboxes, animations.
Lite packs whole frames (no trim, no extrusion) with a simple shelf algorithm and writes a default foot pivot; edit pivot / box values
by hand or in the free browser editor. Exit codes: 0 ok, 1 verification errors, 2 usage / input error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import png_io  # noqa: E402
import spritepack_verify as ver  # noqa: E402

NAME_RE = re.compile(r"^(.+?)[_\-]?(\d+)$")


def _anim(name):
    m = NAME_RE.match(name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def pack_shelf(frames, padding=1, max_size=2048):
    """frames: list of dict(name, w, h, rows). Returns (w, h, rows, pack). Tallest-first shelves, power-of-two atlas."""
    if not frames:
        raise ValueError("no frames to pack")
    order = sorted(frames, key=lambda f: (-f["h"], -f["w"], f["name"]))
    side = 16
    while side <= max_size:
        shelves, x, y, row_h, pos, ok = [], 0, 0, 0, {}, True
        for f in order:
            cw, ch = f["w"] + padding, f["h"] + padding
            if cw > side or ch > side:
                ok = False
                break
            if x + cw > side:
                x, y, row_h = 0, y + row_h, 0
            if y + ch > side:
                ok = False
                break
            pos[f["name"]] = (x, y)
            x += cw
            row_h = max(row_h, ch)
        if ok:
            break
        side *= 2
    else:
        raise ValueError("frames do not fit into %dx%d" % (max_size, max_size))
    atlas = [bytearray(side * 4) for _ in range(side)]
    out = []
    for f in sorted(frames, key=lambda f: (_anim(f["name"])[0], _anim(f["name"])[1], f["name"])):
        x, y = pos[f["name"]]
        for j, row in enumerate(f["rows"]):
            atlas[y + j][x * 4:(x + f["w"]) * 4] = row
        a, i = _anim(f["name"])
        out.append({"name": f["name"], "anim": a, "index": i, "rect": {"x": x, "y": y, "w": f["w"], "h": f["h"]}, "trim": {"x": 0, "y": 0},
                    "source": {"w": f["w"], "h": f["h"]}, "pivot": {"x": f["w"] // 2, "y": f["h"] - 1}, "duration": 1, "hitboxes": [], "hurtboxes": []})
    return side, side, atlas, out


def cmd_pack(a):
    files = []
    for p in a.inputs:
        if os.path.isdir(p):
            files += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith(".png")]
        elif os.path.isfile(p):
            files.append(p)
        else:
            print("ERROR input not found: " + p)
            return 2
    frames = []
    for path in files:
        w, h, rows = png_io.read_png(path)
        frames.append({"name": re.sub(r"[^A-Za-z0-9_\-]", "_", os.path.splitext(os.path.basename(path))[0]), "w": w, "h": h, "rows": rows})
    try:
        aw, ah, atlas, out = pack_shelf(frames, a.padding)
    except ValueError as exc:
        print("ERROR " + str(exc))
        return 2
    anims = [{"name": n, "fps": a.fps, "loop": True, "frames": [f["name"] for f in out if f["anim"] == n]} for n in sorted({f["anim"] for f in out})]
    pack = {"format": "spritepacker-1", "image": a.name + ".png", "size": {"w": aw, "h": ah},
            "settings": {"padding": a.padding, "extrude": 0, "trim": False, "pot": True, "max_size": 2048}, "frames": out, "animations": anims}
    os.makedirs(a.out, exist_ok=True)
    png_io.write_png(os.path.join(a.out, a.name + ".png"), aw, ah, atlas)
    with open(os.path.join(a.out, a.name + ".json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(pack, indent=2) + "\n")
    print("packed %d frames into %dx%d atlas -> %s" % (len(out), aw, ah, os.path.join(a.out, a.name + ".png")))
    return 0


def cmd_verify(a):
    pack = json.load(open(a.pack, encoding="utf-8"))
    png = None
    atlas = a.atlas or os.path.join(os.path.dirname(os.path.abspath(a.pack)), pack.get("image", ""))
    if os.path.isfile(atlas):
        png = png_io.read_png(atlas)
    elif a.atlas:
        print("ERROR atlas not found: " + atlas)
        return 2
    errors, warnings = ver.verify_pack(pack, png, a.frames)
    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)
    print("%d frames, %d animations: %d errors, %d warnings%s" % (len(pack.get("frames", [])), len(pack.get("animations", [])), len(errors), len(warnings),
                                                                  "" if png else " (atlas PNG not checked)"))
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("inputs", nargs="+")
    p.add_argument("--out", default="out")
    p.add_argument("--name", default="atlas")
    p.add_argument("--padding", type=int, default=1)
    p.add_argument("--fps", type=int, default=8)
    p.set_defaults(fn=cmd_pack)
    p = sub.add_parser("verify")
    p.add_argument("pack")
    p.add_argument("--atlas")
    p.add_argument("--frames")
    p.set_defaults(fn=cmd_verify)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, KeyError) as exc:
        print("ERROR " + str(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
