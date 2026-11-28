# -*- coding: utf-8 -*-
"""Convertit tes symboles Skin/symbol/*.svg en glyphes Star (data/symbols.js).

Chaque symbole remplace le glyphe du lexique qui a le même sens (table MAP).
Les tracés sont ramenés dans la boîte [-50, 50]² des glyphes.

    python tools/import_symbols.py
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT.parent / "Skin" / "symbol"
OUT = ROOT / "data" / "symbols.js"

# fichier (sans .svg) -> identifiant(s) du lexique remplacé(s)
MAP = {
    "ft": ["distance"],          # distance en pieds
    "vis": ["eye"],              # vue
    "son": ["V"],                # composante verbale (le son)
    "point": ["point"],          # point de l'espace
    "grant": ["boost"],          # conférer / augmenter (« + »)
    "ranged": ["attack:ranged"], # attaque à distance
    "x": ["times"],              # fois
    "carré": ["square"],         # surface carrée
    "magie": ["magic"],          # magie / sort
}

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
TOK = re.compile(r"[MmLlHhVvCcSsQqTtZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def strip_ns(tag: str) -> str:
    return tag.split("}")[-1]


def fmt(v: float) -> str:
    s = f"{v:.1f}"
    return "0" if s in ("-0.0", "0.0") else s.rstrip("0").rstrip(".")


class Box:
    def __init__(self, vb):
        x, y, w, h = vb
        self.x, self.y = x, y
        self.k = 100.0 / max(w, h)
        self.cx = x + w / 2
        self.cy = y + h / 2

    def p(self, x, y):
        return (x - self.cx) * self.k, (y - self.cy) * self.k


def path_to_box(d: str, box: Box) -> str:
    toks = TOK.findall(d)
    out = []
    i = 0
    cmd = None
    cur = (0.0, 0.0)
    start = (0.0, 0.0)

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    def emit(c, pts):
        out.append(c + " ".join(fmt(v) for xy in pts for v in box.p(*xy)))

    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                out.append("Z")
                cur = start
                continue
        rel = cmd.islower()
        C = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if C == "M":
            x, y = num() + ox, num() + oy
            emit("M", [(x, y)])
            cur = start = (x, y)
            cmd = "l" if rel else "L"
        elif C == "L":
            x, y = num() + ox, num() + oy
            emit("L", [(x, y)])
            cur = (x, y)
        elif C == "H":
            x = num() + (cur[0] if rel else 0)
            emit("L", [(x, cur[1])])
            cur = (x, cur[1])
        elif C == "V":
            y = num() + (cur[1] if rel else 0)
            emit("L", [(cur[0], y)])
            cur = (cur[0], y)
        elif C == "C":
            pts = [(num() + ox, num() + oy) for _ in range(3)]
            emit("C", pts)
            cur = pts[-1]
        elif C == "Q":
            pts = [(num() + ox, num() + oy) for _ in range(2)]
            emit("Q", pts)
            cur = pts[-1]
        elif C == "S":
            pts = [(num() + ox, num() + oy) for _ in range(2)]
            emit("S", pts)
            cur = pts[-1]
        elif C == "T":
            pts = [(num() + ox, num() + oy)]
            emit("T", pts)
            cur = pts[-1]
        else:
            i += 1
    return "".join(out)


def circle_d(cx, cy, r):
    return f"M{fmt(cx - r)} {fmt(cy)}a{fmt(r)} {fmt(r)} 0 1 0 {fmt(2 * r)} 0a{fmt(r)} {fmt(r)} 0 1 0 {fmt(-2 * r)} 0Z"


def convert(path: Path):
    root = ET.parse(path).getroot()
    vb = [float(v) for v in NUM.findall(root.get("viewBox", "0 0 512 512"))]
    box = Box(vb)
    parts = []

    def walk(el, inherited):
        attrs = dict(inherited)
        for k in ("fill", "stroke"):
            if el.get(k) is not None:
                attrs[k] = el.get(k)
        tag = strip_ns(el.tag)
        fill = attrs.get("fill", "#000")
        stroke = attrs.get("stroke", "none")
        filled = fill not in ("none", "transparent")
        stroked = stroke not in ("none", "transparent")
        d = None
        if tag == "path":
            d = path_to_box(el.get("d", ""), box)
        elif tag == "circle":
            cx, cy = box.p(float(el.get("cx", 0)), float(el.get("cy", 0)))
            d = circle_d(cx, cy, float(el.get("r", 0)) * box.k)
        elif tag == "rect":
            x0, y0 = box.p(float(el.get("x", 0)), float(el.get("y", 0)))
            w = float(el.get("width", 0)) * box.k
            h = float(el.get("height", 0)) * box.k
            d = f"M{fmt(x0)} {fmt(y0)}h{fmt(w)}v{fmt(h)}h{fmt(-w)}Z"
        if d:
            if filled and not stroked:
                parts.append({"d": d, "t": "f"})
            elif stroked:
                parts.append({"d": d, "t": "s"})
                if filled and tag != "path":
                    parts.append({"d": d, "t": "f"})
            else:
                parts.append({"d": d, "t": "f"})
        for ch in el:
            walk(ch, attrs)

    walk(root, {})
    return parts


def main():
    out = {}
    for name, ids in MAP.items():
        f = SRC / f"{name}.svg"
        if not f.exists():
            print("absent :", f.name)
            continue
        parts = convert(f)
        for i in ids:
            out[i] = parts
        print(f"{name:8s} -> {', '.join(ids)} ({len(parts)} tracé(s))")
    js = (
        "// Fichier généré par tools/import_symbols.py à partir de Skin/symbol/*.svg.\n"
        "// Chaque symbole remplace le glyphe du lexique de même sens.\n"
        "(typeof window !== 'undefined' ? window : globalThis).STAR_SYMBOLS = "
        + json.dumps(out, ensure_ascii=False, indent=1)
        + ";\n"
    )
    OUT.write_text(js, encoding="utf-8")
    print("écrit :", OUT)


if __name__ == "__main__":
    main()
