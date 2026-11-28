"""Vectorise les formes de l'utilisateur (Skin/type/*.png) en tracés SVG.

Les PNG sont des silhouettes polygonales pleines : on suit leur contour
(marching squares sur la transparence), puis on simplifie (Douglas-Peucker)
pour retrouver les sommets. Le résultat est écrit dans data/skins.js et
remplace automatiquement le glyphe du lexique portant le même nom
(fire.png -> glyphe « fire », earth.png -> « earth », etc.).

Usage : python sceau/tools/vectorize_skins.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT.parent / "Skin" / "type"
OUT = ROOT / "data" / "skins.js"
EPS = 1.3  # tolérance de simplification, en pixels
BOX = 90.0  # taille du glyphe dans la boîte [-50, 50]


def marching_squares(a, level=0.5):
    """Segments de l'isoligne `level` sur la grille a (h x w)."""
    h, w = a.shape
    segs = []

    def interp(p1, p2, v1, v2):
        t = 0.5 if v1 == v2 else (level - v1) / (v2 - v1)
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))

    for y in range(h - 1):
        for x in range(w - 1):
            tl, tr, br, bl = a[y, x], a[y, x + 1], a[y + 1, x + 1], a[y + 1, x]
            idx = (tl > level) * 8 + (tr > level) * 4 + (br > level) * 2 + (bl > level) * 1
            if idx in (0, 15):
                continue
            P = {"tl": (x, y), "tr": (x + 1, y), "br": (x + 1, y + 1), "bl": (x, y + 1)}
            top = interp(P["tl"], P["tr"], tl, tr)
            right = interp(P["tr"], P["br"], tr, br)
            bottom = interp(P["bl"], P["br"], bl, br)
            left = interp(P["tl"], P["bl"], tl, bl)
            center = (tl + tr + br + bl) / 4
            table = {
                1: [(left, bottom)], 2: [(bottom, right)], 3: [(left, right)], 4: [(top, right)],
                5: [(left, top), (bottom, right)] if center > level else [(left, bottom), (top, right)],
                6: [(top, bottom)], 7: [(left, top)], 8: [(left, top)], 9: [(top, bottom)],
                10: [(top, right), (left, bottom)] if center > level else [(top, left), (bottom, right)],
                11: [(top, right)], 12: [(left, right)], 13: [(bottom, right)], 14: [(left, bottom)],
            }
            segs.extend(table[idx])
    return segs


def chain(segs):
    """Assemble les segments en boucles fermées."""
    key = lambda p: (round(p[0], 4), round(p[1], 4))
    adj = {}
    for a, b in segs:
        adj.setdefault(key(a), []).append(key(b))
        adj.setdefault(key(b), []).append(key(a))
    seen = set()
    loops = []
    for start in list(adj):
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        if len(loop) > 8:
            loops.append(loop)
    return loops


def dp(points, eps):
    """Douglas-Peucker sur une polyligne ouverte."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy) or 1e-9
    best, bi = -1, 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norm
        if d > best:
            best, bi = d, i
    if best > eps:
        return dp(points[: bi + 1], eps)[:-1] + dp(points[bi:], eps)
    return [points[0], points[-1]]


def simplify_closed(loop, eps):
    # coupe la boucle entre ses deux points les plus éloignés
    p0 = loop[0]
    far = max(range(len(loop)), key=lambda i: (loop[i][0] - p0[0]) ** 2 + (loop[i][1] - p0[1]) ** 2)
    a = dp(loop[: far + 1], eps)
    b = dp(loop[far:] + [loop[0]], eps)
    return a[:-1] + b[:-1]


def vectorize(path):
    im = Image.open(path).convert("RGBA")
    alpha = np.asarray(im)[:, :, 3].astype(float) / 255.0
    alpha = np.pad(alpha, 2)
    loops = [simplify_closed(l, EPS) for l in chain(marching_squares(alpha))]
    loops = [l for l in loops if len(l) >= 3]
    xs = [p[0] for l in loops for p in l]
    ys = [p[1] for l in loops for p in l]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    s = BOX / max(max(xs) - min(xs), max(ys) - min(ys))
    d = ""
    for l in loops:
        d += "M" + "L".join(f"{(x - cx) * s:.1f} {(y - cy) * s:.1f}" for x, y in l) + "Z"
    return d, sum(len(l) for l in loops)


def main():
    out = {}
    for f in sorted(SRC.glob("*.png")):
        d, n = vectorize(f)
        out[f.stem] = d
        print(f"{f.stem:12s} {n:3d} sommets")
    OUT.write_text(
        "// Fichier généré par tools/vectorize_skins.py à partir de Skin/type/*.png.\n"
        "// Chaque tracé remplace le glyphe du lexique de même nom.\n"
        "(typeof window !== 'undefined' ? window : globalThis).SCEAU_SKINS = "
        + json.dumps(out, indent=1) + ";\n",
        encoding="utf-8",
    )
    print(f"écrit {OUT}")


if __name__ == "__main__":
    main()
