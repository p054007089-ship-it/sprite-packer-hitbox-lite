#!/usr/bin/env python3
"""
Automated verification suite for Sprite Packer + Hitbox Lite (MIT) - Python 3.9+ stdlib only.

  * the PNG reader / writer round trips, the shelf packer never overlaps and keeps the padding gap
  * packed atlases equal their source frames pixel for pixel
  * the verifier reports overlaps, out-of-bounds rects, bad animation references, non-integer values and wrong atlas sizes
  * the shipped example files are valid and equal a fresh pack
  * Lite stays Lite: no Godot / Unity exporter, trim or extrusion code is included

Run from the repo root:   python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import png_io  # noqa: E402
import spritepack_lite as lite  # noqa: E402
import spritepack_verify as ver  # noqa: E402

SAMPLES = sorted((ROOT / "samples").glob("*.png"))


def load_frames():
    out = []
    for p in SAMPLES:
        w, h, rows = png_io.read_png(p)
        out.append({"name": p.stem, "w": w, "h": h, "rows": rows})
    return out


class TestPngIo(unittest.TestCase):
    def test_round_trip(self):
        rows = [bytearray([i * 7 % 256, 1, 2, 255] * 5) for i in range(3)]
        w, h, got = png_io.decode_png(png_io.encode_png(5, 3, rows))
        self.assertEqual((w, h), (5, 3))
        self.assertEqual([bytes(r) for r in got], [bytes(r) for r in rows])

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            png_io.decode_png(b"nope")


class TestShelfPacker(unittest.TestCase):
    def test_four_samples(self):
        self.assertEqual(len(SAMPLES), 4)

    def test_no_overlap_and_pixels_equal(self):
        for pad in (0, 1, 3):
            frames = load_frames()
            aw, ah, atlas, out = lite.pack_shelf(frames, pad)
            anims = [{"name": "idle", "fps": 8, "loop": True, "frames": [f["name"] for f in out]}]
            pack = {"format": "spritepacker-1", "image": "idle.png", "size": {"w": aw, "h": ah}, "settings": {"padding": pad, "extrude": 0, "trim": False, "pot": True, "max_size": 2048},
                    "frames": out, "animations": anims}
            errs, _ = ver.verify_pack(pack, (aw, ah, atlas), str(ROOT / "samples"))
            self.assertEqual(errs, [], pad)
            self.assertTrue(aw & (aw - 1) == 0)

    def test_too_big_raises(self):
        big = [{"name": "a_00", "w": 3000, "h": 10, "rows": [bytearray(3000 * 4)] * 10}]
        with self.assertRaises(ValueError):
            lite.pack_shelf(big, 1)


class TestVerifier(unittest.TestCase):
    def setUp(self):
        self.pack = json.loads((ROOT / "examples" / "idle.json").read_text())
        self.png = png_io.read_png(ROOT / "examples" / "idle.png")

    def errs(self, pack, png=None):
        return ver.verify_pack(pack, png)[0]

    def test_shipped_example_is_valid(self):
        self.assertEqual(ver.verify_pack(self.pack, self.png, str(ROOT / "samples"))[0], [])

    def test_example_equals_fresh_pack(self):
        aw, ah, atlas, out = lite.pack_shelf(load_frames(), 1)
        self.assertEqual(out, self.pack["frames"])
        self.assertEqual([bytes(r) for r in atlas], [bytes(r) for r in self.png[2]])

    def test_overlap_and_bounds(self):
        p = copy.deepcopy(self.pack)
        p["frames"][1]["rect"]["x"] = p["frames"][0]["rect"]["x"] + 2
        p["frames"][1]["rect"]["y"] = p["frames"][0]["rect"]["y"]
        self.assertTrue(any("overlap" in e for e in self.errs(p)))
        p = copy.deepcopy(self.pack)
        p["frames"][0]["rect"]["x"] = p["size"]["w"] - 1
        self.assertTrue(any("leaves" in e for e in self.errs(p)))

    def test_references_integers_sizes(self):
        p = copy.deepcopy(self.pack)
        p["animations"][0]["frames"].append("nope_01")
        p["frames"][0]["pivot"]["x"] = 2.5
        e = self.errs(p)
        self.assertTrue(any("unknown frame" in x for x in e) and any("not an integer" in x for x in e))
        self.assertTrue(any("atlas PNG is" in e for e in self.errs(self.pack, (self.png[0] + 1, self.png[1], self.png[2]))))

    def test_pixel_damage(self):
        w, h, rows = self.png
        rows = [bytearray(r) for r in rows]
        r = self.pack["frames"][2]["rect"]
        rows[r["y"] + 3][(r["x"] + 3) * 4] ^= 255
        e = ver.verify_pack(self.pack, (w, h, rows), str(ROOT / "samples"))[0]
        self.assertTrue(any("atlas pixels differ" in x for x in e), e)


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "spritepack_lite.py"), *map(str, args)], capture_output=True, text=True)

    def test_pack_then_verify(self):
        with tempfile.TemporaryDirectory() as td:
            r = self.run_cli("pack", ROOT / "samples", "--out", td, "--name", "hero")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("packed 4 frames", r.stdout)
            r = self.run_cli("verify", Path(td) / "hero.json", "--frames", ROOT / "samples")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("0 errors", r.stdout)
            (Path(td) / "hero.png").write_bytes(png_io.encode_png(8, 8, [bytearray(32)] * 8))
            r = self.run_cli("verify", Path(td) / "hero.json")
            self.assertEqual(r.returncode, 1)

    def test_usage_errors(self):
        self.assertNotEqual(self.run_cli("pack", "/no/such/dir").returncode, 0)
        self.assertNotEqual(self.run_cli("verify", "/no/such.json").returncode, 0)


class TestLiteStaysLite(unittest.TestCase):
    def test_no_pro_code(self):
        text = "".join(p.read_text(encoding="utf-8") for p in ROOT.glob("*.py"))
        for leak in ("def export_godot", "def export_unity", "gd_resource", "SpriteFrames", "pixelsPerUnit", "def trim_box", "def extrude_cell", "def maxrects_pack"):
            self.assertNotIn(leak, text, leak)
        self.assertFalse(list(ROOT.rglob("*.tres")) or list(ROOT.rglob("*.cs")) or list(ROOT.rglob("*.gd")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
