# -*- coding: utf-8 -*-
import os
import re
import math
import logging
import hashlib

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import matplotlib.image as mpimg  # ← image points
from matplotlib.path import Path
from matplotlib.patches import RegularPolygon, Circle, PathPatch

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

TRIANGLE_OFFSET = 0.5
TRIANGLE_RADIUS = 0.18
POINT_RADIUS = 0.12

# Image globale optionnelle pour les points actifs
_POINT_IMAGE_ARRAY = None  # alimentée par generate_signature_spell(point_image_path=...)

# ---------------- Data ----------------
spells_csv = "spells.csv"                 # sep=';'
attributes_csv = "attributes_list.csv"    # sep=';'

attributes_to_encode = ["level", "school", "range", "area", "attack", "type", "tag", "duration"]
concentration_attr = "concentration"

def _load_attributes_df():
    if os.path.exists(attributes_csv):
        try:
            return pd.read_csv(attributes_csv, sep=";", engine="python", encoding="utf-8-sig")
        except Exception as e:
            logging.error(f"Erreur lecture {attributes_csv}: {e}")
    vals = {a: [] for a in attributes_to_encode}
    if os.path.exists(spells_csv):
        try:
            df_sp = pd.read_csv(spells_csv, sep=";", engine="python", encoding="utf-8-sig")
            for a in attributes_to_encode:
                if a in df_sp.columns:
                    vals[a] = (
                        pd.Series(df_sp[a]).dropna().astype(str).unique().tolist()
                    )
        except Exception as e:
            logging.error(f"Erreur lecture {spells_csv}: {e}")
    return pd.DataFrame(vals)

df_attr = _load_attributes_df()
mappings = {}
required_bits = {}

def _norm(x) -> str:
    """Normalise une valeur pour mapping / lookup (strip + casefold)."""
    return str(x).strip().casefold()
def _norm_value(attr: str, x):
    """Normalise par attribut (strip + casefold ; level → int si possible)."""
    s = str(x).strip()
    if attr == "level":
        try:
            f = float(s)
            i = int(f)
            if i == f:
                return str(i)  # '8.0' devient '8'
        except Exception:
            pass
    return s.casefold()
def _rebuild_mappings():
    global mappings, required_bits
    mappings = {}
    required_bits = {}

    for attr in attributes_to_encode:
        if attr not in df_attr.columns:
            continue

        ser = df_attr[attr].dropna()
        seen = set()
        ordered = []
        for v in ser:
            key = _norm_value(attr, v)
            if key and key not in seen:
                seen.add(key)
                ordered.append(key)

        mappings[attr] = {key: idx for idx, key in enumerate(ordered)}
        n_vals = max(1, len(ordered))
        required_bits[attr] = max(1, math.ceil(math.log2(n_vals)))

_rebuild_mappings()

colors = list(mcolors.TABLEAU_COLORS.values())
attribute_colors = {attr: colors[i % len(colors)] for i, attr in enumerate(attributes_to_encode)}

def _build_groups():
    max_points_per_circle = 50
    groups, current, cur_sum = [], [], 0
    for attr in attributes_to_encode:
        w = required_bits.get(attr, 1)
        if cur_sum + w <= max_points_per_circle:
            current.append(attr); cur_sum += w
        else:
            groups.append(current); current = [attr]; cur_sum = w
    if current: groups.append(current)
    return groups

groups = _build_groups()

# ---------------- Utils ----------------
def sanitize_filename(filename: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

def compute_circle_points(num_points: int, radius: float):
    if num_points <= 0:
        return []
    angles = [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]
    return [(radius*np.cos(a), radius*np.sin(a)) for a in angles]

def encode_group(spell: dict, group: list[str]):
    bin_str, info, start = "", [], 0
    for idx, attr in enumerate(group):
        value = str(spell.get(attr, "") if spell.get(attr, "") is not None else "")
        idx_val = mappings.get(attr, {}).get(value, 0)
        w = required_bits.get(attr, 1)
        bits = format(idx_val, f"0{w}b")[::-1]  # LSB first
        bin_str += bits
        info.append((attr, start, w, idx))
        start += w
    return bin_str, info

# ---------------- Rendu Points / Arcs / Triangles ----------------
def draw_first_attribute(bin_str, start, width, attr, attr_color, circle_points, ax):
    """
    Points du 1er attribut : vrais disques.
    - Motif de bits répété sur TOUTE la circonférence (comme avant).
    - '1' : image clip si dispo, sinon disque rempli attr_color.
    - '0' : disque blanc bordé.
    """
    global _POINT_IMAGE_ARRAY
    n = len(circle_points)
    if n == 0:
        return

    # motif local (LSB-first) → répété pour couvrir n points
    bits_local = [bin_str[start + j] for j in range(width)]
    if n > width:
        k = (n + width - 1) // width  # ceil(n/width)
        bits = (bits_local * k)[:n]
    else:
        # n <= width → tronque aux n premiers
        bits = bits_local[:n]

    img_arr = _POINT_IMAGE_ARRAY  # None si pas d'image

    for i in range(n):
        b = bits[i]
        x_pt, y_pt = circle_points[i]

        # Base blanche + bord
        base = Circle((x_pt, y_pt), radius=POINT_RADIUS,
                      facecolor="white", edgecolor=attr_color,
                      linewidth=1.2, zorder=9)
        ax.add_patch(base)

        if b == "1":
            if img_arr is not None:
                r = POINT_RADIUS
                im = ax.imshow(img_arr,
                               extent=(x_pt - r, x_pt + r, y_pt - r, y_pt + r),
                               zorder=10)
                im.set_clip_path(base)
                ax.add_patch(Circle((x_pt, y_pt), radius=POINT_RADIUS,
                                    facecolor="none", edgecolor=attr_color,
                                    linewidth=1.2, zorder=11))
            else:
                ax.add_patch(Circle((x_pt, y_pt), radius=POINT_RADIUS,
                                    facecolor=attr_color, edgecolor=attr_color,
                                    linewidth=1.2, zorder=10))
    # (Ancien ax.plot(..., marker='o') non utilisé)

def draw_intermediate_attribute(bin_str, start, width, index_in_group, k_limit,
                                attr, attr_color, circle_points, center, ax):
    k = min(index_in_group, k_limit)
    for j in range(width):
        pos = start + j
        bit = bin_str[pos]
        if bit == "1":
            start_idx = pos % len(circle_points)
            end_idx = (start_idx + 1 + k) % len(circle_points)
            x_start, y_start = circle_points[start_idx]
            x_end, y_end = circle_points[end_idx]
            ctrl_x = (x_start + x_end) / 2
            ctrl_y = (y_start + y_end) / 2
            ctrl_x = (ctrl_x + center[0]) / 2
            ctrl_y = (ctrl_y + center[1]) / 2
            verts = [(x_start, y_start), (ctrl_x, ctrl_y), (x_end, y_end)]
            codes = [Path.MOVETO, Path.CURVE3, Path.CURVE3]
            path = Path(verts, codes)
            patch = PathPatch(path, edgecolor=attr_color, linewidth=1.8, facecolor='none', zorder=3)
            ax.add_patch(patch)

def draw_triangle_attribute(ax, bin_str, start, width, attr, color, circle_points, center):
    n = len(circle_points)
    for pos in range(n):
        if start <= pos < start + width:
            bit = bin_str[pos - start]
        else:
            bit = "0"
        x_pt, y_pt = circle_points[pos]
        angle = np.arctan2(y_pt - center[1], x_pt - center[0])
        orientation = angle - np.pi/2
        d = TRIANGLE_OFFSET
        if pos == 0:
            orientation += np.pi
            d = TRIANGLE_OFFSET + 0.1
        cx = x_pt + d*np.cos(angle)
        cy = y_pt + d*np.sin(angle)
        tri = RegularPolygon(
            (cx, cy), numVertices=3, radius=TRIANGLE_RADIUS, orientation=orientation,
            facecolor=color if bit == "1" else 'none',
            edgecolor=color, linewidth=1.2, zorder=2
        )
        ax.add_patch(tri)

# ---------------- Rendu global ----------------
def generate_signature_spell(spell, img_size=500, **kwargs):
    """
    Génère la signature.
    kwargs: color_mode (ignoré), point_image_path (chemin image points).
    Retourne (fig, ax) pour l’app. (Si tu sauvegardes ailleurs, pense à plt.close(fig) après savefig.)
    """
    global _POINT_IMAGE_ARRAY
    _POINT_IMAGE_ARRAY = None
    pip = kwargs.get("point_image_path")
    if pip and isinstance(pip, str) and os.path.exists(pip):
        try:
            _POINT_IMAGE_ARRAY = mpimg.imread(pip)
        except Exception as e:
            logging.warning(f"Impossible de lire l'image des points '{pip}': {e}")
            _POINT_IMAGE_ARRAY = None

    n_groups = len(groups)
    gap = 4.0
    centers = [((i - (n_groups - 1) / 2) * gap, 1.0) for i in range(n_groups)]

    fig, ax = plt.subplots(figsize=(max(1, n_groups) * 6, 6))
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-6, 6)
    ax.set_ylim(-6, 6)

    triangle0_center = None

    for i, group in enumerate(groups):
        if not group:
            continue

        num_bits = max(required_bits.get(attr, 1) for attr in group)
        k_max = max(0, len(group) - 2)
        num_points = num_bits + k_max
        if num_points <= 0:
            continue

        group_radius = 0.8 + 0.05 * num_points
        base_tri_radius = group_radius + TRIANGLE_OFFSET

        pts = compute_circle_points(num_points, group_radius + TRIANGLE_OFFSET * 0.5)
        center = centers[i]
        circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]

        # Cercles noirs
        ax.add_patch(Circle(center, group_radius, fill=False, edgecolor="black", linewidth=1.5, zorder=1))
        ax.add_patch(Circle(center, base_tri_radius, fill=False, edgecolor="black", linewidth=1.5, zorder=1))
        ax.add_patch(Circle(center, base_tri_radius + TRIANGLE_RADIUS, fill=False, edgecolor="black", linewidth=1.5, zorder=1))

        # Attributs du groupe
        _, info = encode_group(spell, group)
        for (attr, start0, width, index_in_group) in info:
            attr_color = attribute_colors.get(attr, "black")
            #idx_val = mappings.get(attr, {}).get(str(spell.get(attr, "")), 0)
            val_key = _norm_value(attr, spell.get(attr, ""))
            idx_val = mappings.get(attr, {}).get(val_key, 0)

            bin_str_attr = format(idx_val, f"0{width}b")[::-1]

            if index_in_group == 0:
                draw_first_attribute(bin_str_attr, 0, width, attr, attr_color, circle_points, ax)
            elif index_in_group == len(group) - 1:
                draw_triangle_attribute(ax, bin_str_attr, 0, width, attr, attr_color, circle_points, center)
                if i == 0 and len(circle_points) > 0:
                    x_pt, y_pt = circle_points[0]
                    ang = np.arctan2(y_pt - center[1], x_pt - center[0])
                    x0 = x_pt + (TRIANGLE_OFFSET + 0.1) * np.cos(ang)
                    y0 = y_pt + (TRIANGLE_OFFSET + 0.1) * np.sin(ang)
                    triangle0_center = (x0, y0)
            else:
                k_effectif = index_in_group - 1
                draw_intermediate_attribute(bin_str_attr, 0, width, index_in_group,
                                            k_effectif, attr, attr_color, circle_points, center, ax)

    # Concentration (trou + point rouge si True)
    if triangle0_center:
        ax.add_patch(Circle(triangle0_center, 0.12, facecolor="white", edgecolor="none", zorder=5))
        cval = str(spell.get(concentration_attr, "")).strip().lower()
        if cval in ("true", "1", "yes", "oui"):
            ax.add_patch(Circle(triangle0_center, 0.04,
                                facecolor='red', edgecolor="none", zorder=6))

    return fig, ax

# ---------------- API simple pour l’app ----------------
def load_spells_df(path=None):
    p = path or spells_csv
    if not os.path.exists(p):
        return pd.DataFrame()
    try:
        return pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
    except Exception as e:
        logging.error(f"Erreur lecture {p}: {e}")
        return pd.DataFrame()

def load_attributes_df(path=None):
    p = path or attributes_csv
    if not os.path.exists(p):
        return pd.DataFrame()
    try:
        return pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
    except Exception as e:
        logging.error(f"Erreur lecture {p}: {e}")
        return pd.DataFrame()

__all__ = [
    "attributes_to_encode", "concentration_attr", "mappings",
    "required_bits", "attribute_colors", "groups",
    "generate_signature_spell",
    "load_spells_df", "load_attributes_df",
    "spells_csv", "attributes_csv",
    "TRIANGLE_OFFSET", "TRIANGLE_RADIUS", "POINT_RADIUS"
]
