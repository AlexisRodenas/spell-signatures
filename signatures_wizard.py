# signatures_wizard.py
# Wrapper propre autour de signatures_wizard_base.py + renderer template amélioré:
# - pivot libre (pivot_x/pivot_y)
# - scale non uniforme (scale_x/scale_y)
# - compatibilité complète avec la signature base:
#     render_template_layers(ax, spell_row, template, style, selection=None) -> (artists_by_layer, artists_by_block)
#
# IMPORTANT:
# - Ce fichier ne doit PAS contenir le legacy V5.
# - Il ne remplace pas signatures_wizard_base.py: il le réutilise.

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import math

import signatures_wizard_base as _base

from matplotlib.patches import Arc, Circle, Ellipse
from matplotlib.lines import Line2D

# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def _get_transform_fields(block: Dict[str, Any], env: Dict[str, Any]) -> Tuple[float, float, float, float, float, float, float]:
    """
    Lit block["transform"] en expressions (safe_eval) et retourne:
      x,y, rot(rad), sx, sy, px, py
    """
    safe_eval = getattr(_base, "safe_eval")
    _as_float = getattr(_base, "_as_float")

    tr = (block.get("transform") or {})

    # compat: ancien champ "scale"
    sx_expr = tr.get("scale_x", tr.get("scale", 1))
    sy_expr = tr.get("scale_y", tr.get("scale", 1))

    x = _as_float(safe_eval(tr.get("x", 0), env), 0.0)
    y = _as_float(safe_eval(tr.get("y", 0), env), 0.0)
    rot = _as_float(safe_eval(tr.get("rotation", 0), env), 0.0)

    sx = _as_float(safe_eval(sx_expr, env), 1.0)
    sy = _as_float(safe_eval(sy_expr, env), 1.0)

    # pivot par défaut = position du bloc (très pratique en édition)
    px = _as_float(safe_eval(tr.get("pivot_x", tr.get("x", 0)), env), x)
    py = _as_float(safe_eval(tr.get("pivot_y", tr.get("y", 0)), env), y)

    return x, y, rot, sx, sy, px, py


def _apply_pivot_scale_rotate(px: float, py: float, rot: float, sx: float, sy: float, x: float, y: float) -> Tuple[float, float]:
    """
    Transforme un point (x,y) (en "local block space") en coordonnées data,
    autour du pivot (px,py):
      p' = pivot + R(rot) * (S(sx,sy) * (p - pivot))
    """
    dx = (x - px) * sx
    dy = (y - py) * sy
    c = math.cos(rot)
    s = math.sin(rot)
    rx = dx * c - dy * s
    ry = dx * s + dy * c
    return px + rx, py + ry


def _resolve_block_for_value(block: Dict[str, Any], attr_value: Any, key: str) -> Dict[str, Any]:
    # on réutilise la logique base (evolution steps/auto)
    return getattr(_base, "_resolve_block_for_value")(block, attr_value, key)


# --------------------------------------------------------------------
# Nouveau renderer template (API COMPAT)
# --------------------------------------------------------------------

def render_template_layers(
    ax,
    spell_row: Dict[str, Any],
    template: Dict[str, Any],
    style: Dict[str, Any],
    selection: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, List[Any]], Dict[Tuple[str, str], List[Any]]]:
    """
    API identique à signatures_wizard_base.render_template_layers().
    Retourne:
      artists_by_layer[layer_id] = [artists...]
      artists_by_block[(layer_id, block_id)] = [artists...]
    """
    selection = selection or {}
    sel_layer = selection.get("layer_id")
    sel_block = selection.get("block_id")

    ctx = getattr(_base, "_ctx_from_style")(style, center=(0.0, 0.0))
    safe_eval = getattr(_base, "safe_eval")
    _as_float = getattr(_base, "_as_float")
    attr_to_idx_bits = getattr(_base, "attr_to_idx_bits")

    artists_by_layer: Dict[str, List[Any]] = {}
    artists_by_block: Dict[Tuple[str, str], List[Any]] = {}

    def reg(artist, layer_id: str, block_id: str):
        try:
            artist._layer_id = layer_id
            artist._block_id = block_id
        except Exception:
            pass
        artists_by_layer.setdefault(layer_id, []).append(artist)
        artists_by_block.setdefault((layer_id, block_id), []).append(artist)

    layers = (template or {}).get("layers", []) or []
    for layer in layers:
        if not layer.get("enabled", True):
            continue

        layer_id = layer.get("id", "layer")
        attr = layer.get("bind_attr", "")

        v = (spell_row or {}).get(attr, "")
        idx, bits, nbits, key = attr_to_idx_bits(attr, v)

        env = {
            "ctx": ctx,
            "idx": idx,
            "bits": bits,
            "nbits": nbits,
            "v": v,
            "key": key,
            "cx": ctx.cx, "cy": ctx.cy,
            "math": math,
        }

        for block in (layer.get("blocks", []) or []):
            if not block.get("enabled", True):
                continue

            block_id = block.get("id", f"{layer_id}_block")
            block_eff = _resolve_block_for_value(block, v, key)

            tr = block_eff.get("transform", {}) or {}
            geo = block_eff.get("geometry", {}) or {}
            st = block_eff.get("style", {}) or {}

            # transform pivot/non-uniform
            x, y, rot, sx, sy, px, py = _get_transform_fields(block_eff, env)

            # style
            color = st.get("color", "black")
            lw = float(_as_float(safe_eval(st.get("linewidth", 1.5), env), 1.5))
            z = int(_as_float(safe_eval(st.get("zorder", 50), env), 50))

            # highlight selection
            if sel_layer == layer_id:
                color = "dodgerblue"
                lw = max(lw, 2.0)
            if sel_layer == layer_id and sel_block == block_id:
                color = "red"
                lw = max(lw, 2.6)

            t = str(block_eff.get("type", "")).lower()

            # ---- ARC ----
            if t == "arc":
                r = _as_float(safe_eval(geo.get("r", ctx.r_lines), env), ctx.r_lines)
                th1 = _as_float(safe_eval(geo.get("theta1", 0), env), 0.0) * 360.0
                th2 = _as_float(safe_eval(geo.get("theta2", 1), env), 1.0) * 360.0

                cx_t, cy_t = _apply_pivot_scale_rotate(px, py, rot, sx, sy, x, y)

                width = 2.0 * r * sx
                height = 2.0 * r * sy

                arc = Arc(
                    (ctx.cx + cx_t, ctx.cy + cy_t),
                    width=width,
                    height=height,
                    angle=math.degrees(rot),
                    theta1=th1,
                    theta2=th2,
                    color=color,
                    linewidth=lw,
                    zorder=z
                )
                ax.add_patch(arc)
                reg(arc, layer_id, block_id)

            # ---- CIRCLE / ELLIPSE ----
            elif t == "circle":
                rad = _as_float(safe_eval(geo.get("radius", 0.1), env), 0.1)
                cx_t, cy_t = _apply_pivot_scale_rotate(px, py, rot, sx, sy, x, y)

                if abs(sx - sy) < 1e-9:
                    circ = Circle(
                        (ctx.cx + cx_t, ctx.cy + cy_t),
                        radius=rad * sx,
                        fill=False,
                        edgecolor=color,
                        linewidth=lw,
                        zorder=z
                    )
                    ax.add_patch(circ)
                    reg(circ, layer_id, block_id)
                else:
                    ell = Ellipse(
                        (ctx.cx + cx_t, ctx.cy + cy_t),
                        width=2.0 * rad * sx,
                        height=2.0 * rad * sy,
                        angle=math.degrees(rot),
                        fill=False,
                        edgecolor=color,
                        linewidth=lw,
                        zorder=z
                    )
                    ax.add_patch(ell)
                    reg(ell, layer_id, block_id)

            # ---- LINE ----
            elif t == "line":
                x2 = _as_float(safe_eval(geo.get("x2", x + 0.5), env), x + 0.5)
                y2 = _as_float(safe_eval(geo.get("y2", y), env), y)

                x1t, y1t = _apply_pivot_scale_rotate(px, py, rot, sx, sy, x, y)
                x2t, y2t = _apply_pivot_scale_rotate(px, py, rot, sx, sy, x2, y2)

                ln = Line2D(
                    [ctx.cx + x1t, ctx.cx + x2t],
                    [ctx.cy + y1t, ctx.cy + y2t],
                    color=color,
                    linewidth=lw,
                    zorder=z
                )
                ax.add_line(ln)
                reg(ln, layer_id, block_id)

            # ---- TEXT ----
            elif t == "text":
                txt = str(geo.get("text", ""))
                fs = _as_float(safe_eval(st.get("fontsize", 10), env), 10.0)
                fs = fs * (0.5 * (sx + sy))

                xt, yt = _apply_pivot_scale_rotate(px, py, rot, sx, sy, x, y)

                tt = ax.text(
                    ctx.cx + xt, ctx.cy + yt,
                    txt,
                    color=color,
                    fontsize=fs,
                    rotation=math.degrees(rot),
                    ha="center",
                    va="center",
                    zorder=z
                )
                reg(tt, layer_id, block_id)

            # autres types: ignorés (sécurisé)
            else:
                continue

    return artists_by_layer, artists_by_block


# --------------------------------------------------------------------
# Monkey-patch base + re-export API base
# --------------------------------------------------------------------

_base.render_template_layers = render_template_layers

# re-export tout ce que base expose (dont generate_signature_spell, load_template_json, etc.)
for _k, _v in list(_base.__dict__.items()):
    if _k.startswith("_"):
        continue
    globals()[_k] = _v
