# -*- coding: utf-8 -*-
"""
signatures_wizard_base.py (WRAPPER)
- Garde le moteur V5 (signatures_wizard_V5.py)
- Ajoute un moteur TEMPLATE (layers/blocs) en surcouche
- Supporte la sélection (layer->bleu, block->rouge)
- Expose les maps d'objets matplotlib (artists) pour interaction (pick/drag) côté app
- Fix marges blanches (subplots_adjust + ax position)
"""

from __future__ import annotations

import os
import json
import math
import ast
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle
from matplotlib.lines import Line2D

import signatures_wizard_V5 as legacy


# ============================================================
# Utils chemins + templates
# ============================================================

def _abs_path(rel_or_abs: str) -> str:
    if not rel_or_abs:
        return rel_or_abs
    if os.path.isabs(rel_or_abs):
        return rel_or_abs
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, rel_or_abs)

def load_template_json(path: str) -> dict:
    path = _abs_path(path)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_template_json(path: str, data: dict) -> None:
    path = _abs_path(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def ensure_default_template(path: str = "templates/default_template.json") -> str:
    path_abs = _abs_path(path)
    os.makedirs(os.path.dirname(path_abs), exist_ok=True)
    if os.path.exists(path_abs):
        return path_abs

    default = {
        "schema_version": 1,
        "template_name": "default",
        "base": {"mode": "legacy"},  # legacy|blank
        "layers": [
            {
                "id": "range",
                "label": "Range",
                "bind_attr": "range",
                "enabled": True,
                "blocks": [
                    {
                        "id": "range_arc",
                        "type": "arc",
                        "enabled": True,
                        "transform": {"x": "0", "y": "0", "rotation": "0", "scale": "1"},
                        "geometry": {"r": "ctx.r_lines", "theta1": "0", "theta2": "0.6 + idx*0.25"},
                        "style": {"color": "black", "linewidth": 2.0, "zorder": 40},
                        "evolution": {"enabled": True, "mode": "auto"},
                    }
                ],
            }
        ],
    }
    save_template_json(path_abs, default)
    return path_abs


# ============================================================
# Safe-eval template expressions (sans appels de fonctions)
# ============================================================

_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp, ast.UnaryOp,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod,
    ast.USub, ast.UAdd,
    ast.Num, ast.Constant,
    ast.Name, ast.Load,
    ast.Attribute,
    ast.Tuple, ast.List,
)

def _check_ast(node: ast.AST) -> None:
    if not isinstance(node, _ALLOWED_NODES):
        raise ValueError(f"Expression interdite: {type(node).__name__}")
    for child in ast.iter_child_nodes(node):
        _check_ast(child)

def safe_eval(expr: Any, env: Dict[str, Any]) -> Any:
    if expr is None:
        return None
    if isinstance(expr, (int, float, bool)):
        return expr
    s = str(expr).strip()
    if s == "":
        return None

    node = ast.parse(s, mode="eval")
    _check_ast(node)

    safe_globals = {"__builtins__": {}, "math": math}
    safe_globals.update(env or {})
    return eval(compile(node, "<template_expr>", "eval"), safe_globals, {})


# ============================================================
# Context geometry
# ============================================================

@dataclass
class Ctx:
    cx: float
    cy: float
    r_points: float
    r_tri: float
    r_lines: float
    r_outer: float

def _ctx_from_style(style: dict, center=(0.0, 0.0)) -> Ctx:
    cx, cy = center
    r_points = float(style.get("r_points", 1.0))
    r_tri    = float(style.get("r_tri", 1.35))
    r_lines  = float(style.get("r_lines", 1.55))
    r_outer  = float(style.get("r_outer", 1.75))
    return Ctx(cx=cx, cy=cy, r_points=r_points, r_tri=r_tri, r_lines=r_lines, r_outer=r_outer)


# ============================================================
# Mapping via legacy (idx/bits)
# ============================================================

def _norm_value(attr: str, x: Any) -> str:
    if hasattr(legacy, "_norm_value"):
        return legacy._norm_value(attr, x)
    return str(x).strip().casefold()

def attr_to_idx_bits(attr: str, value: Any) -> Tuple[int, str, int, str]:
    key = _norm_value(attr, value)
    mappings = getattr(legacy, "mappings", {}) or {}
    required_bits = getattr(legacy, "required_bits", {}) or {}
    idx = mappings.get(attr, {}).get(key, 0)
    nbits = required_bits.get(attr, 1)
    bits = format(idx, f"0{nbits}b")
    return idx, bits, nbits, key


# ============================================================
# Template rendering
# ============================================================

def _as_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default

def _merge_dict(base: dict, override: dict) -> dict:
    out = dict(base or {})
    for k, v in (override or {}).items():
        out[k] = v
    return out

def _resolve_block_for_value(block: dict, attr_value: Any, key: str) -> dict:
    evo = (block.get("evolution") or {})
    if not evo.get("enabled", False):
        return block

    mode = str(evo.get("mode", "auto")).lower()

    if mode == "steps":
        steps = ((evo.get("steps") or {}).get("by_value") or {})
        ov = steps.get(str(attr_value), None)
        if ov is None:
            ov = steps.get(key, None)
        if isinstance(ov, dict):
            out = dict(block)
            for sect in ("transform", "geometry", "style"):
                if sect in ov:
                    out[sect] = _merge_dict(block.get(sect, {}), ov.get(sect, {}))
            return out
        return block

    return block  # auto

def render_template_layers(
    ax,
    spell_row: dict,
    template: dict,
    style: dict,
    selection: Optional[dict] = None,
) -> Tuple[dict, dict]:
    """
    Retourne:
      artists_by_layer[layer_id] = [artists...]
      artists_by_block[(layer_id, block_id)] = [artists...]
    """
    selection = selection or {}
    sel_layer = selection.get("layer_id")
    sel_block = selection.get("block_id")

    ctx = _ctx_from_style(style, center=(0.0, 0.0))

    artists_by_layer: Dict[str, List[Any]] = {}
    artists_by_block: Dict[Tuple[str, str], List[Any]] = {}

    def reg(artist, layer_id, block_id):
        try:
            artist._layer_id = layer_id
            artist._block_id = block_id
        except Exception:
            pass
        artists_by_layer.setdefault(layer_id, []).append(artist)
        artists_by_block.setdefault((layer_id, block_id), []).append(artist)

    for layer in template.get("layers", []):
        if not layer.get("enabled", True):
            continue

        layer_id = layer.get("id", "layer")
        attr = layer.get("bind_attr", "")

        v = spell_row.get(attr, "")
        idx, bits, nbits, key = attr_to_idx_bits(attr, v)

        env = {
            "ctx": ctx,
            "idx": idx,
            "bits": bits,
            "nbits": nbits,
            "v": v,
            "key": key,
            "cx": ctx.cx, "cy": ctx.cy
        }

        for block in layer.get("blocks", []):
            if not block.get("enabled", True):
                continue

            block_id = block.get("id", f"{layer_id}_block")
            block_eff = _resolve_block_for_value(block, v, key)

            tr = block_eff.get("transform", {}) or {}
            geo = block_eff.get("geometry", {}) or {}
            st = block_eff.get("style", {}) or {}

            x   = _as_float(safe_eval(tr.get("x", 0), env), 0.0)
            y   = _as_float(safe_eval(tr.get("y", 0), env), 0.0)
            rot = _as_float(safe_eval(tr.get("rotation", 0), env), 0.0)
            sc  = _as_float(safe_eval(tr.get("scale", 1), env), 1.0)

            color = st.get("color", "black")
            lw = float(st.get("linewidth", 1.5))
            z = int(st.get("zorder", 50))

            if sel_layer == layer_id:
                color = "dodgerblue"
                lw = max(lw, 2.0)
            if sel_block == block_id:
                color = "red"
                lw = max(lw, 2.6)

            t = str(block_eff.get("type", "")).lower()

            if t == "arc":
                r = _as_float(safe_eval(geo.get("r", ctx.r_lines), env), ctx.r_lines) * sc
                theta1 = _as_float(safe_eval(geo.get("theta1", 0), env), 0.0)
                theta2 = _as_float(safe_eval(geo.get("theta2", 1), env), 1.0)

                a = Arc(
                    (ctx.cx + x, ctx.cy + y),
                    2*r, 2*r,
                    angle=math.degrees(rot),
                    theta1=math.degrees(theta1),
                    theta2=math.degrees(theta2),
                    edgecolor=color,
                    linewidth=lw,
                    fill=False,
                    zorder=z
                )
                a.set_picker(True)
                ax.add_patch(a)
                reg(a, layer_id, block_id)

            elif t == "line":
                x2 = _as_float(safe_eval(geo.get("x2", x + 0.5), env), x + 0.5)
                y2 = _as_float(safe_eval(geo.get("y2", y), env), y)

                c = math.cos(rot); s = math.sin(rot)
                dx, dy = (x2 - x), (y2 - y)

                # APPLY SCALE TO LINE VECTOR
                dx *= sc
                dy *= sc

                rx2 = x + (dx*c - dy*s)
                ry2 = y + (dx*s + dy*c)

                line = Line2D(
                    [ctx.cx + x, ctx.cx + rx2],
                    [ctx.cy + y, ctx.cy + ry2],
                    color=color,
                    linewidth=lw,
                    zorder=z
                )
                line.set_picker(True)
                ax.add_line(line)
                reg(line, layer_id, block_id)

            elif t == "circle":
                rr = _as_float(safe_eval(geo.get("radius", 0.1), env), 0.1) * sc
                fill = bool(st.get("fill", False))
                face = st.get("facecolor", "none") if fill else "none"

                cpatch = Circle(
                    (ctx.cx + x, ctx.cy + y),
                    rr,
                    fill=fill,
                    facecolor=face,
                    edgecolor=color,
                    linewidth=lw,
                    zorder=z
                )
                cpatch.set_picker(True)
                ax.add_patch(cpatch)
                reg(cpatch, layer_id, block_id)

            elif t == "text":
                txt = str(geo.get("text", ""))
                fs = _as_float(safe_eval(st.get("fontsize", 10), env), 10) * sc

                tt = ax.text(
                    ctx.cx + x, ctx.cy + y,
                    txt,
                    rotation=math.degrees(rot),
                    ha="center", va="center",
                    fontsize=fs,
                    color=color,
                    zorder=z
                )
                tt.set_picker(True)
                try:
                    tt._layer_id = layer_id
                    tt._block_id = block_id
                except Exception:
                    pass
                reg(tt, layer_id, block_id)

    return artists_by_layer, artists_by_block


# ============================================================
# API principal
# ============================================================

def generate_signature_spell(
    spell,
    img_size: int = 700,
    color_mode: str = "color",
    point_image_path: Optional[str] = None,
    style: Optional[dict] = None,
    template: Optional[dict] = None,
    template_path: Optional[str] = None,
    template_selection: Optional[dict] = None,
    return_artist_maps: bool = False,
):
    """
    - base.mode == 'blank' : figure vide + template uniquement
    - sinon : legacy V5 + surcouche template
    - return_artist_maps : renvoie aussi (artists_by_layer, artists_by_block)
    """
    style = style or {}

    if template is None and template_path:
        template = load_template_json(template_path)

    base_mode = "legacy"
    if template and isinstance(template, dict):
        base_mode = ((template.get("base") or {}).get("mode") or "legacy").lower()

    if base_mode == "blank":
        fig, ax = plt.subplots(figsize=(img_size/100, img_size/100), dpi=100)
        ax.set_aspect("equal")
        ax.axis("off")
        lim = float(style.get("r_outer", 1.75)) + 0.9
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
    else:
        fig, ax = legacy.generate_signature_spell(
            spell,
            img_size=img_size,
            color_mode=color_mode,
            point_image_path=point_image_path,
            style=style
        )

    artists_by_layer = {}
    artists_by_block = {}

    if template:
        artists_by_layer, artists_by_block = render_template_layers(
            ax=ax,
            spell_row=spell.to_dict() if hasattr(spell, "to_dict") else (spell or {}),
            template=template,
            style=style,
            selection=template_selection or {}
        )

    # ---- Fix marges blanches Matplotlib (ne supprime pas le "letterboxing" aspect-equal dans widget rectangulaire)
    try:
        fig.set_constrained_layout(False)
        fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
        ax.set_position([0, 0, 1, 1])
    except Exception:
        pass

    if return_artist_maps:
        return fig, ax, artists_by_layer, artists_by_block
    return fig, ax
