# Sprite Packer + Hitbox Lite — Open-Core 2D Atlas Starter (MIT)

<p align="center"><a href="https://p054007089.itch.io/sprite-packer-hitbox-godot4-studio"><img src="https://img.itch.zone/aW1nLzM1MDM1MDI5LmdpZg==/original/BZmrSZ.gif" alt="Sprite Packer + Pivot / Hitbox Editor preview" width="520" /></a></p>

[![License: MIT](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)
[![Python: 3.9+ stdlib](https://img.shields.io/badge/Python-3.9%2B_zero_deps-blue.svg)](#lite-vs-pro)

A lightweight, **100% local** starter for packing 2D animation frames and structuring per-frame pivot, attack hitbox, and body hurtbox coordinates cleanly for **Godot 4** and **Unity 2D**.

<p align="center">
  <strong><a href="https://p054007089.itch.io/sprite-packer-hitbox-godot4-studio" target="_blank" rel="noopener">▶ Launch the Free Browser Packer &amp; Hitbox Editor on itch.io</a></strong>
  &nbsp;&middot;&nbsp;
  <a href="https://hocheung5.gumroad.com/l/sprite-packer-hitbox-godot4-studio/LAUNCH" target="_blank" rel="noopener">Pro Studio: Unlimited Frames + Godot 4 .tres + Unity JSON + Trim/Extrude CLI ($5.99 w/ Code LAUNCH, Reg. $7.99)</a>
</p>

## Lite vs. Pro

| Capability | Lite (this repo, MIT) | [Pro Studio ($5.99 w/ `LAUNCH`, Reg. $7.99)](https://hocheung5.gumroad.com/l/sprite-packer-hitbox-godot4-studio/LAUNCH) |
| :--- | :---: | :---: |
| Basic frame packing &amp; hitbox/pivot JSON schema | Included | Included |
| Unlimited PNG frames + **trim &amp; edge extrusion** | — | **Included** |
| **Godot 4 `SpriteFrames` `.tres`** (`format=3`, zero fake `uid://`) | — | **Included** |
| **Unity 2D sprite-slice JSON** + hitbox metadata | — | **Included** |
| Offline Pro HTML studio + CLI (`pack / verify / export-godot / export-unity`) | Browser demo | **Included** |

## Honest Scope

Written to documented Godot 4.x `SpriteFrames` and Unity 2D sprite-slice specifications and validated via automated packing, coordinate, and syntax tests (not opened in a live editor binary). Zero generative AI art, zero cloud uploads. AI coding and documentation assistants were used during authoring. MIT licensed.

## Quick start (Lite)

```
python3 spritepack_lite.py pack samples --out out --name idle
python3 spritepack_lite.py verify out/idle.json --frames samples
python3 -m unittest discover -s tests -v
```

Lite packs whole frames with a tallest-first shelf packer into a power-of-two atlas and writes the same `spritepacker-1` JSON as the Pro edition
(frame rects, source size, a default foot pivot, empty hitbox / hurtbox lists, animations). `verify` checks bounds, overlaps, padding, integer-only coordinates,
animation references and, with `--frames`, that every atlas pixel equals its source frame. Pivots and boxes can be edited by hand or in the free browser editor.

Sample frames (samples/*.png) are original procedural pixel art released under CC0 1.0 Universal. No generative AI art was used.
