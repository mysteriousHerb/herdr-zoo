# /// script
# dependencies = ["pillow", "numpy", "resvg-py"]
# ///
"""Flat Pets: our own sprite pack of plain flat animal heads, drawn as SVG here and rendered
with resvg to one GIF per agent state. The look is the font-preview mock's: a big
rounded-square head, two simple ears, dot eyes, a small mouth. An animal is its ears, its
colour and at most one feature (the panda's patches, the pig's snout, a beak); no cheeks,
eye shine, whiskers or inner ears (the user's call 2026-12-03: the detailed first try read
as too busy).

  work    = a hop with a squash on landing
  blocked = a head shake, an "o" mouth and a red "!" bubble
  done    = ^^ eyes, an open smile and a bounce
  idle    = a blink (two frames: eyes open for 2.4 s, closed for 0.16 s, so idle costs little)

Same 112 px canvas for every state (shown at half size), the head's bottom on one baseline.
GIF has 1-bit transparency, so instead of a hard outline the edge pixels are blended over a
dark matte and kept opaque: smooth edges on Herdr's dark panels, a faint dark rim on light
tiles. Original art, shareable (MIT, like the tiles).

Run: uv run scripts/make_flat_pets.py            -> mods/zoo/packs/flat-pets/ + catalog
     uv run scripts/make_flat_pets.py --out DIR   -> GIFs only, into DIR (for a preview)
"""

import json
import math
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
LOOK = 1          # bump when the pictures change: Herdr caches images by path
SIZE = 112        # file px; shown at half size
SS = 4            # supersampling
FPS = 20
INK = "#1a0f0a"   # the mock's warm near-black
MATTE = np.array([27, 21, 48], np.float32)  # edge pixels are blended over this (Herdr's dark panels)
HEAD = (7, 20, 50, 40, 12)  # x, y, w, h, corner radius, in a 64-unit square; bottom at y=60
EYES = (23, 41, 38.5)       # left x, right x, y


def pair(fn):
    """A left-side part and its mirror image."""
    return fn() + f'<g transform="translate(64 0) scale(-1 1)">{fn()}</g>'


def shape(d, c):
    return f'<path d="{d}" fill="{c}" stroke="{c}" stroke-width="3" stroke-linejoin="round"/>'


# ears ----------------------------------------------------------------------------------------
def ears_square(c):
    return pair(lambda: f'<rect x="10.6" y="11" width="14.3" height="18" rx="5.4" fill="{c}"/>')


def ears_round(c, cx=15, cy=22, r=9):
    return pair(lambda: f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>')


def ears_pointed(c):
    return pair(lambda: shape("M9 30 L12 8 L29 21 Z", c))


def ears_long(c):
    return pair(lambda: f'<rect x="14" y="6" width="11" height="24" rx="5.5" fill="{c}"/>')


# the face ------------------------------------------------------------------------------------
def eyes(mode, c=INK, r=4, at=EYES):
    lx, rx, y = at
    out = ""
    for x in (lx, rx):
        if mode == "closed":
            out += f'<path d="M{x-4} {y+.5} h8" stroke="{c}" stroke-width="2.8" stroke-linecap="round"/>'
        elif mode == "happy":
            out += f'<path d="M{x-4} {y+2} Q{x} {y-4} {x+4} {y+2}" fill="none" stroke="{c}" stroke-width="2.8" stroke-linecap="round"/>'
        else:
            out += f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'
    return out


def mouth(mode, y=45, plain=True):
    """plain: the mock's small rounded bar when calm; False = nothing when calm (a nose or beak says it)."""
    if mode == "happy":
        return f'<path d="M26.5 {y} Q32 {y+8} 37.5 {y} Z" fill="{INK}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
    if mode == "worried":
        return f'<ellipse cx="32" cy="{y+2.5}" rx="2.6" ry="3" fill="{INK}"/>'
    return f'<rect x="27" y="{y}" width="10" height="4.6" rx="2.3" fill="{INK}"/>' if plain else ""


def beak(c="#f59e0b", y=44):
    return shape(f"M28 {y} L36 {y} L32 {y+5} Z", c)


def nose(c=INK, y=45.5, rx=3.6, ry=2.6):
    return f'<ellipse cx="32" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}"/>'


def face(m, extra="", plain=True, my=45):
    """The usual face: dot eyes, a mouth; `extra` (a nose) shows when calm."""
    calm = m in ("open", "closed")
    return eyes(m) + (extra if calm else "") + mouth(m, my, plain)


# the pets --------------------------------------------------------------------------------------
PETS = [
    # the mock's own head: square ears, dot eyes, a small mouth
    dict(id="clauddy", name="Clauddy", tile="grass", c="#d97757", back=ears_square("#d97757"), face=face),
    dict(id="cubby", name="Cubby", tile="grass", c="#f5a524", back=ears_square("#f5a524"), face=face),
    dict(id="moss", name="Moss", tile="water", c="#7ccf8a", back=ears_square("#7ccf8a"), face=face),
    dict(id="bear", name="Bear", tile="grass", c="#c08457", back=ears_round("#c08457"),
         face=face),
    dict(id="frog", name="Frog", tile="water", c="#6cc070",
         back=pair(lambda: '<circle cx="20" cy="23" r="10" fill="#6cc070"/>'),
         face=lambda m: eyes(m, at=(20, 44, 23)) + (
             mouth(m, 44) if m == "worried" else
             f'<path d="M22 44 Q32 {53 if m == "happy" else 50} 42 44" fill="none" stroke="{INK}" stroke-width="2.8" stroke-linecap="round"/>')),
    dict(id="fox", name="Fox", tile="grass", c="#ec8133", back=ears_pointed("#ec8133"),
         face=face),
    dict(id="cat", name="Cat", tile="grass", c="#a7b0c4", back=ears_pointed("#a7b0c4"),
         face=face),
    dict(id="bunny", name="Bunny", tile="grass", c="#f3ede8", back=ears_long("#f3ede8"),
         face=face),
    dict(id="panda", name="Panda", tile="grass", c="#f6f4f2", back=ears_round("#2b2a33"),
         front=pair(lambda: '<ellipse cx="23" cy="38.5" rx="7" ry="8.5" transform="rotate(-22 23 38.5)" fill="#2b2a33"/>'),
         face=lambda m: eyes(m, "#fff", 2.8) + mouth(m, 47)),
    dict(id="pig", name="Pig", tile="grass", c="#f6a9bb", back=pair(lambda: shape("M10 27 L13 11 L26 20 Z", "#f6a9bb")),
         face=lambda m: eyes(m, at=(23, 41, 36)) + '<ellipse cx="32" cy="46" rx="8.5" ry="5.8" fill="#e8869f"/>'
         + '<circle cx="29.2" cy="46" r="1.7" fill="#a8455f"/><circle cx="34.8" cy="46" r="1.7" fill="#a8455f"/>'
         + (mouth(m, 54, False) if m in ("happy", "worried") else "")),
    dict(id="owl", name="Owl", tile="sky", c="#9a7656", back=pair(lambda: shape("M8 28 L9 10 L21 20 Z", "#9a7656")),
         face=lambda m: eyes(m) + beak(y=43)),
    dict(id="penguin", name="Penguin", tile="water", c="#3d4468",
         front='<g clip-path="url(#h)"><circle cx="23" cy="42" r="12" fill="#f6f4f2"/><circle cx="41" cy="42" r="12" fill="#f6f4f2"/><rect x="18" y="42" width="28" height="20" fill="#f6f4f2"/></g>',
         face=lambda m: eyes(m, at=(23, 41, 40)) + beak(y=46)),
    dict(id="chick", name="Chick", tile="grass", c="#ffd84d",
         back='<path d="M32 22 Q27 11 31 9 M32 22 Q34 10 38 11" fill="none" stroke="#ffd84d" stroke-width="4.5" stroke-linecap="round"/>',
         face=lambda m: eyes(m) + beak("#f38b2a", 44)),
    dict(id="koala", name="Koala", tile="sky", c="#a4aab3", back=ears_round("#a4aab3", 13, 25, 10),
         face=lambda m: eyes(m, at=(22, 42, 37)) + (nose("#3a3440", 46, 5, 6.5) if m in ("open", "closed") else mouth(m, 46))),
    dict(id="mouse", name="Mouse", tile="grass", c="#bdb6cc", back=ears_round("#bdb6cc", 12, 19, 10),
         face=face),
    dict(id="raccoon", name="Raccoon", tile="grass", c="#9a98a6", back=ears_pointed("#9a98a6"),
         front='<g clip-path="url(#h)"><rect x="4" y="32" width="56" height="13" rx="6.5" fill="#3e3a48"/></g>',
         face=lambda m: eyes(m, "#fff", 2.8) + mouth(m, 49)),
    dict(id="dog", name="Dog", tile="grass", c="#e0b07a",
         after=pair(lambda: '<path d="M13 20 Q4 20 4 32 Q4 43 10 44 Q16 43 16 32 Z" fill="#9c6b3f"/>'),
         face=face),
    # a few that aren't animals
    dict(id="robo", name="Robo", tile="sky", c="#9fb3c8",
         back='<path d="M32 21 V11" stroke="#6b7f96" stroke-width="3.2" stroke-linecap="round"/><circle cx="32" cy="9" r="4.2" fill="#ef4b5b"/>'
         + pair(lambda: '<rect x="2.5" y="33" width="7" height="12" rx="2.5" fill="#6b7f96"/>'),
         face=face),
    dict(id="ghost", name="Ghost", tile="sky", c="#ece8f6",
         body='<path d="M7 60 V38 Q7 18 32 18 Q57 18 57 38 V60 Q53 54.5 48.5 60 Q44 54.5 39.5 60 Q35.5 54.5 32 60 Q28.5 54.5 24.5 60 Q20 54.5 15.5 60 Q11 54.5 7 60 Z" fill="#ece8f6"/>',
         face=face),
    dict(id="dino", name="Dino", tile="grass", c="#5cc8a0",
         back="".join(shape(f"M{x-6} 23 L{x} {y} L{x+6} 23 Z", "#3f9e7a") for x, y in ((20, 13), (32, 9), (44, 13))),
         face=face),
    dict(id="alien", name="Alien", tile="sky", c="#a6e05a",
         back=pair(lambda: '<path d="M24 22 L17 9" stroke="#a6e05a" stroke-width="3.2" stroke-linecap="round"/><circle cx="16.5" cy="8.5" r="4.2" fill="#a6e05a"/>'),
         face=lambda m: eyes(m, r=5) + mouth(m, 47)),
    dict(id="lion", name="Lion", tile="grass", c="#f5b84b",
         back='<rect x="2.5" y="12" width="59" height="51" rx="23" fill="#c46a2c"/>',
         face=face),
]


def frame_svg(pet, state, i, n):
    p = i / n
    mode = {"work": "open", "blocked": "worried", "done": "happy", "idle": "open"}[state]
    tf, over = "", ""
    if state == "work":
        h = math.sin(math.pi * p)
        sq = 0.08 * max(0.0, 1 - h * 3)  # squash only near the ground
        tf = f"translate(0 {-5 * h:.2f}) translate(32 60) scale({1 + sq:.3f} {1 - sq:.3f}) translate(-32 -60)"
    elif state == "blocked":
        tf = f"rotate({7 * math.sin(4 * math.pi * p):.2f} 32 58)"
        k = 1 + 0.1 * math.sin(2 * math.pi * p)
        over = (f'<g transform="translate(56 9) scale({k:.3f})"><circle r="7.5" fill="#ef4b5b"/>'
                '<rect x="-1.4" y="-5" width="2.8" height="6.4" rx="1.4" fill="#fff"/><circle cy="3.7" r="1.5" fill="#fff"/></g>')
    elif state == "done":
        tf = f"translate(0 {-3 * abs(math.sin(2 * math.pi * p)):.2f})"
    elif state == "idle" and i == 1:
        mode = "closed"
    x, y, w, h, r = HEAD
    body = (pet.get("back", "") + pet.get("body", f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{pet["c"]}"/>')
            + pet.get("front", "") + pet["face"](mode) + pet.get("after", ""))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{SIZE * SS}" height="{SIZE * SS}">'
            f'<defs><clipPath id="h"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath></defs>'
            f'<g transform="{tf}">{body}</g>{over}</svg>')


FRAMES = {"work": 12, "blocked": 16, "done": 16, "idle": 2}


def render(svg):
    """Supersampled render, box-shrunk with premultiplied alpha; edge pixels blended over MATTE."""
    big = np.asarray(Image.open(BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg)))).convert("RGBA")).astype(np.float32) / 255
    big[..., :3] *= big[..., 3:4]
    small = big.reshape(SIZE, SS, SIZE, SS, 4).mean(axis=(1, 3))
    a = small[..., 3:4]
    rgb = small[..., :3] * 255 + MATTE * (1 - a)   # premultiplied colour over the matte
    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = np.where(a[..., 0] >= 0.3, 255, 0)
    return Image.fromarray(out, "RGBA")


def to_gif(frames, durations, path):
    pal = []
    for f in frames:
        rgba = np.asarray(f)
        q = Image.fromarray(rgba[..., :3]).convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        data = np.asarray(q).copy()
        data[rgba[..., 3] < 128] = 255
        p = Image.fromarray(data, "P")
        palette = q.getpalette()[: 255 * 3] + [0, 0, 0]
        p.putpalette(palette + [0] * (768 - len(palette)))
        p.info["transparency"] = 255
        pal.append(p)
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=durations, loop=0, disposal=2,
                transparency=255, optimize=False)


def build(out):
    for pet in PETS:
        d = out / pet["id"]
        d.mkdir(parents=True, exist_ok=True)
        for state, n in FRAMES.items():
            frames = [render(frame_svg(pet, state, i, n)) for i in range(n)]
            dur = [2400, 160] if state == "idle" else [round(1000 / FPS)] * n
            to_gif(frames, dur, d / f"{state}-{LOOK}.gif")
        print(pet["id"])


def main():
    if "--out" in sys.argv:
        return build(Path(sys.argv[sys.argv.index("--out") + 1]))
    out = REPO / "mods" / "zoo" / "packs" / "flat-pets"
    build(out)
    pack = {
        "id": "flat-pets",
        "name": "Flat Pets",
        "credit": "Flat Pets, drawn for herdr-zoo (MIT)",
        "files": {s: f"mods/zoo/packs/flat-pets/{{id}}/{s}-{LOOK}.gif" for s in FRAMES},
        "bob": False,
        "sprites": [{"id": p["id"], "name": p["name"], "w": SIZE // 2, "h": SIZE // 2, "tile": p["tile"]} for p in PETS],
    }
    (out.parent / "flat-pets.json").write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    sys.path.insert(0, str(Path(__file__).parent))
    from make_packs import write_catalog
    write_catalog()


if __name__ == "__main__":
    main()
