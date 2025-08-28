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
import matplotlib.image as mpimg
from matplotlib.path import Path
from matplotlib.patches import RegularPolygon, Circle, PathPatch

# =========================================
# Logging
# =========================================
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

TRIANGLE_OFFSET = 0.5      # décalage radial des triangles vers l’extérieur
TRIANGLE_RADIUS = 0.18     # rayon des triangles
# --- Nouveaux réglages pour l’anneau des points ---
POINT_RING_OFFSET_RATIO = 0.5  # 0.0 => sur le cercle interne (group_radius), 1.0 => collé à la base des triangles
POINT_RADIUS = 0.18            # rayon visuel des points (adapter si besoin)

# =========================================
# 1) Données
# =========================================
spells_csv = "spells.csv"                 # séparateur ";"
attributes_csv = "attributes_list.csv"    # séparateur ";"

# Ordre et rôle identiques à V4
attributes_to_encode = ["level", "school", "range", "area", "attack", "type", "tag", "duration"]
concentration_attr = "concentration"

def _load_attributes_df():
    """Charge attributes_list.csv ; sinon déduit la liste de valeurs depuis spells.csv."""
    if os.path.exists(attributes_csv):
        return pd.read_csv(attributes_csv, sep=";")
    vals = {a: [] for a in attributes_to_encode}
    if os.path.exists(spells_csv):
        df_sp = pd.read_csv(spells_csv, sep=";")
        for a in attributes_to_encode:
            if a in df_sp.columns:
                vals[a] = (
                    pd.Series(df_sp[a])
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )
    return pd.DataFrame(vals)

# Ces globals seront rechargés par reload_attributes_and_mappings()
df_attr = _load_attributes_df()
mappings = {}
required_bits = {}

def _rebuild_mappings():
    global mappings, required_bits
    mappings = {}
    required_bits = {}
    for attr in attributes_to_encode:
        vals = df_attr.get(attr, pd.Series([], dtype=object)).dropna().astype(str).tolist()
        unique_vals = []
        for v in vals:
            if v != "" and v not in unique_vals:
                unique_vals.append(v)
        mappings[attr] = {val: idx for idx, val in enumerate(unique_vals)}
        n_vals = len(unique_vals)
        required_bits[attr] = max(1, math.ceil(math.log2(n_vals)) if n_vals > 0 else 1)

_rebuild_mappings()

# Couleurs (comme V4)
colors = list(mcolors.TABLEAU_COLORS.values())
attribute_colors = {attr: colors[i % len(colors)] for i, attr in enumerate(attributes_to_encode)}

# =========================================
# 2) Groupes d'attributs (packing par somme des bits)
# =========================================
def _build_groups():
    max_points_per_circle = 50
    groups = []
    current_group, current_sum = [], 0
    for attr in attributes_to_encode:
        w = required_bits[attr]
        if current_sum + w <= max_points_per_circle:
            current_group.append(attr)
            current_sum += w
        else:
            groups.append(current_group)
            current_group = [attr]
            current_sum = w
    if current_group:
        groups.append(current_group)
    return groups

groups = _build_groups()

# =========================================
# 3) Utilitaires
# =========================================
def reload_attributes_and_mappings(new_spells_csv=None, new_attributes_csv=None):
    """
    Permet à l'app de changer les CSV puis de recharger df_attr, mappings, required_bits, groups.
    """
    global spells_csv, attributes_csv, df_attr, groups
    if new_spells_csv:
        spells_csv = new_spells_csv
    if new_attributes_csv:
        attributes_csv = new_attributes_csv
    df_attr = _load_attributes_df()
    _rebuild_mappings()
    groups = _build_groups()
    logging.info("Attributs & mappings rechargés.")

def load_spells_df(path=None):
    p = path or spells_csv
    if os.path.exists(p):
        try:
            return pd.read_csv(p, sep=";")
        except Exception as e:
            logging.error(f"Erreur lecture {p}: {e}")
    return pd.DataFrame()

def load_attributes_df(path=None):
    p = path or attributes_csv
    if os.path.exists(p):
        try:
            return pd.read_csv(p, sep=";")
        except Exception as e:
            logging.error(f"Erreur lecture {p}: {e}")
    return pd.DataFrame()

def sanitize_filename(filename: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

def compute_circle_points(num_points: int, radius: float):
    """Points sur cercle (point 0 en haut)."""
    if num_points <= 0:
        return []
    angles = [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]
    return [(radius*np.cos(a), radius*np.sin(a)) for a in angles]

def encode_group(spell: dict, group: list[str]):
    """
    Comme V4 : retourne bin_str concaténé (non utilisé pour le dessin final)
    et info [(attr, start, width, index_in_group)].
    Ici, chaque attribut commence à start=0 pour le rendu final (géométrie V4).
    """
    bin_str = ""
    info = []
    start = 0
    for index_in_group, attr in enumerate(group):
        value = spell.get(attr, "")
        if value is None or (isinstance(value, float) and pd.isna(value)):
            value = ""
        value = str(value)
        idx_val = mappings.get(attr, {}).get(value, 0)
        width = required_bits[attr]
        bits = format(idx_val, f"0{width}b")[::-1]
        bin_str += bits
        info.append((attr, start, width, index_in_group))
    return bin_str, info

# =========================================
# 4) Dessin des points (avec image optionnelle)
# =========================================
def _draw_points(ax, bits, circle_points, color, img=None, point_image=None, point_radius=0.12):
    """
    Dessine les points autour du cercle.
    - bits: iterable de '0'/'1'
    - circle_points: liste de (x, y) pour chaque bit
    - color: couleur de l'attribut (contour & remplissage actif)
    - img / point_image: soit un array image déjà chargé (mpimg.imread),
                         soit un chemin str vers une image.
    - point_radius: rayon du point.
    """
    # --- Résoudre l'image une seule fois (array numpy) ---
    img_arr = None
    # priorité à 'img', sinon 'point_image'
    candidate = img if img is not None else point_image
    if candidate is not None:
        try:
            if isinstance(candidate, str):              # chemin → charger
                if os.path.exists(candidate):
                    img_arr = mpimg.imread(candidate)
            else:                                       # déjà un array
                img_arr = candidate
        except Exception:
            img_arr = None  # fallback si lecture impossible

    # --- Dessin des points ---
    for i, bit in enumerate(bits):
        x_pt, y_pt = circle_points[i]

        # Base blanche avec contour (toujours)
        base = Circle((x_pt, y_pt), radius=point_radius,
                      facecolor="white", edgecolor=color,
                      linewidth=1.2, zorder=9)
        ax.add_patch(base)

        if bit == "1":
            if img_arr is not None:
                # Image clippée dans le cercle
                r = point_radius
                im = ax.imshow(img_arr,
                               extent=(x_pt - r, x_pt + r, y_pt - r, y_pt + r),
                               zorder=10)
                im.set_clip_path(base)
                # finitions : fin contour au-dessus
                ax.add_patch(Circle((x_pt, y_pt),
                                    radius=point_radius,
                                    facecolor="none",
                                    edgecolor=color,
                                    linewidth=1.2,
                                    zorder=11))
            else:
                # Fallback : remplissage plein en couleur
                ax.add_patch(Circle((x_pt, y_pt),
                                    radius=point_radius,
                                    facecolor=color,
                                    edgecolor=color,
                                    linewidth=1.2,
                                    zorder=10))
        # si "0" → le point reste blanc (déjà dessiné)

# =========================================
# 5) Autres primitives fidèles à V4
# =========================================
def draw_first_attribute(bin_str, start, width, attr, color, circle_points, ax, point_image=None):
    # bits directement sur cette "fenêtre" (start=0 dans notre géométrie)
    bits = [bin_str[start + j] for j in range(width)]
    # Répéter si moins de points que le cercle (sécurité)
    if len(circle_points) > width:
        k = (len(circle_points) // width) + 1
        bits = (bits * k)[:len(circle_points)]
    _draw_points(ax, bits, circle_points, edge_color=color, point_image=point_image)

def draw_intermediate_attribute(bin_str, start, width, index_in_group, k_limit,
                                attr, color, circle_points, center, ax):
    # k démarre à 0 pour le 2e attribut du groupe
    POINT_EDGE_OFFSET = 0.05
    k = min(index_in_group, k_limit)
    n = len(circle_points)
    for j in range(width):
        pos = start + j
        bit = bin_str[pos]
        if bit != "1":
            continue
        i0 = pos % n
        i1 = (i0 + 1 + k) % n
        x0, y0 = circle_points[i0]
        x1, y1 = circle_points[i1]
        v0x, v0y = x0 - center[0], y0 - center[1]
        v1x, v1y = x1 - center[0], y1 - center[1]
        norm0 = math.sqrt(v0x**2 + v0y**2)
        norm1 = math.sqrt(v1x**2 + v1y**2)
        if norm0 > 0:
            x0 = x0 - ((POINT_RADIUS + POINT_EDGE_OFFSET) * v0x / norm0)
            y0 = y0 - ((POINT_RADIUS + POINT_EDGE_OFFSET) * v0y / norm0)
        if norm1 > 0:
            x1 = x1 - ((POINT_RADIUS + POINT_EDGE_OFFSET) * v1x / norm1)
            y1 = y1 - ((POINT_RADIUS + POINT_EDGE_OFFSET) * v1y / norm1)

        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cx = (cx + center[0]) / 2
        cy = (cy + center[1]) / 2
        path = Path([(x0, y0), (cx, cy), (x1, y1)], [Path.MOVETO, Path.CURVE3, Path.CURVE3])
        ax.add_patch(PathPatch(path, edgecolor=color, linewidth=1.8, facecolor='none', zorder=3))

def draw_triangle_attribute(ax, bin_str, start, width, attr, color, circle_points, center):
    """
    Dessine des triangles sur TOUTES les positions du cercle.
    Actifs (remplis) si le bit (dans la fenêtre [start, start+width[) vaut 1,
    sinon triangles vides.
    """
    triangle_centers = []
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
            orientation += np.pi  # triangle du sommet retourné
            d = TRIANGLE_OFFSET + 0.1
        cx = x_pt + d*np.cos(angle)
        cy = y_pt + d*np.sin(angle)
        triangle_centers.append((bit, (cx, cy)))
        tri = RegularPolygon(
            (cx, cy), numVertices=3, radius=TRIANGLE_RADIUS, orientation=orientation,
            facecolor=color if bit == "1" else 'none',
            edgecolor=color, linewidth=1.2, zorder=2
        )
        ax.add_patch(tri)
    return triangle_centers

def draw_concentration(ax, triangle0_center, color_mode="color"):
    # trou blanc permanent
    ax.add_patch(Circle(triangle0_center, 0.12, facecolor="white", edgecolor="none", zorder=5))
    # point rouge/noir si True (fait dans generate_signature_spell)
    return

# =========================================
# 6) Génération d’un sort (sans textes)
# =========================================
def generate_signature_spell(spell: dict, color_mode="color", point_image_path=None,save_path=None):


    
    
    def col(attr):
        return "black" if color_mode == "bw" else attribute_colors.get(attr, "black")

    n_groups = len(groups)
    gap = 4.0
    centers = [((i - (n_groups - 1)/2) * gap, 1.0) for i in range(n_groups)]
    img = None
    if point_image_path and os.path.exists(point_image_path):
        try:
            img = mpimg.imread(point_image_path)
        except Exception as e:
            img = None
    fig, ax = plt.subplots(figsize=(max(1, n_groups) * 6, 6))
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-6, 6)
    ax.set_ylim(-6, 6)

    triangle0_center = None

    for i, group in enumerate(groups):
        if not group:
            continue

        num_bits = max(required_bits[attr] for attr in group)
        k_max = max(0, len(group) - 2)
        num_points = num_bits + k_max
        if num_points <= 0:
            continue

        # --- Cercles & anneau des points ---
        group_radius = 0.8 + 0.05 * num_points              # cercle interne (historique, "sous les points")
        base_tri_radius = group_radius + TRIANGLE_OFFSET     # cercle à la base des triangles
        points_radius = group_radius + TRIANGLE_OFFSET * POINT_RING_OFFSET_RATIO  # points entre les deux

        # Points positionnés SUR points_radius (entre les deux cercles)
        pts = compute_circle_points(num_points, points_radius)
        center = centers[i]
        circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]

        # --- cercles noirs (dessinés avant le reste) ---
        # cercle interne
        ax.add_patch(Circle(center, group_radius, fill=False, edgecolor="black", linewidth=1.5, zorder=1))
        # cercle à la base des triangles
        ax.add_patch(Circle(center, base_tri_radius, fill=False, edgecolor="black", linewidth=1.5, zorder=1))
        # grand cercle touchant les sommets des triangles
        ax.add_patch(Circle(center, base_tri_radius + TRIANGLE_RADIUS, fill=False, edgecolor="black", linewidth=1.5, zorder=1))

        # --- rendu des attributs ---
        _, info = encode_group(spell, group)
        for (attr, _start_unused, width, index_in_group) in info:
            attr_color = col(attr)
            idx_val = mappings.get(attr, {}).get(str(spell.get(attr, "")), 0)

            # Cas spécial LEVEL & DURATION (points répétés + triangles cardinaux)
            if attr in ("level", "duration") and index_in_group == 0:
                # Répéter 4 bits tout autour (sur le nouvel anneau des points)
                base_bits = format(int(idx_val), "04b")[::-1]
                repeated_bits = (base_bits * ((len(circle_points) // 4) + 1))[:len(circle_points)]
                _draw_points(ax, repeated_bits, circle_points, color=attr_color, img=img)

            elif attr in ("level", "duration") and index_in_group == len(group) - 1:
                # 4 triangles fixes (haut/droite/bas/gauche) placés sur base_tri_radius
                base_bits = format(int(idx_val), "04b")[::-1]
                directions = [np.pi/2, 0, -np.pi/2, np.pi]  # haut, droite, bas, gauche
                for k, angle in enumerate(directions):
                    x_pt = center[0] + base_tri_radius * np.cos(angle)
                    y_pt = center[1] + base_tri_radius * np.sin(angle)
                    tri = RegularPolygon(
                        (x_pt, y_pt), numVertices=3, radius=TRIANGLE_RADIUS,
                        orientation=angle - np.pi/2,
                        facecolor=attr_color if base_bits[k] == "1" else 'none',
                        edgecolor=attr_color, linewidth=1.2, zorder=2
                    )
                    ax.add_patch(tri)
                    if i == 0 and k == 0:  # triangle du haut = pos 0
                        triangle0_center = (x_pt, y_pt)

            else:
                # Cas normal (comme V4) : points 1er attribut / arcs intermédiaires / triangles dernier attribut
                width = required_bits[attr]
                bin_str_attr = format(int(idx_val), f"0{width}b")[::-1]
                if index_in_group == 0:
                    draw_first_attribute(bin_str_attr, 0, width, attr, attr_color, circle_points, ax, point_image=point_image_path)
                elif index_in_group == len(group) - 1:
                    centers_tri = draw_triangle_attribute(ax, bin_str_attr, 0, width, attr, attr_color, circle_points, center)
                    if i == 0 and centers_tri:
                        triangle0_center = centers_tri[0][1]
                else:
                    k_effectif = index_in_group - 1
                    draw_intermediate_attribute(bin_str_attr, 0, width, index_in_group,
                                                k_effectif, attr, attr_color, circle_points, center, ax)

    # --- Concentration : trou + petit point si True ---
    if triangle0_center:
        # trou blanc permanent
        ax.add_patch(Circle(triangle0_center, 0.12, facecolor="white", edgecolor="none", zorder=5))
        cval = str(spell.get(concentration_attr, "")).strip().lower()
        if cval in ("true", "1", "yes", "oui"):
            ax.add_patch(Circle(triangle0_center,
                                radius=0.04,
                                facecolor='red' if color_mode == "color" else "black",
                                edgecolor="none",
                                zorder=6))
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150)
        plt.close(fig)  # 🔴 ferme la figure après sauvegarde
    else:
        return fig, ax, img

# =========================================
# 7) Batch (à la demande)
# =========================================
def _load_spells_filtered():
    if not os.path.exists(spells_csv):
        logging.warning("spells.csv introuvable")
        return pd.DataFrame()
    df = pd.read_csv(spells_csv, sep=";")
    return df.reset_index(drop=True)

def generate_all_signatures_colored(output_dir="signatures", point_image_path=None):
    os.makedirs(output_dir, exist_ok=True)
    df = _load_spells_filtered()
    for _, row in df.iterrows():
        spell = row.to_dict()
        fig, ax = generate_signature_spell(spell, color_mode="color", point_image_path=point_image_path)
        name = sanitize_filename(str(spell.get("spell_name", "unknown")))
        fig.savefig(os.path.join(output_dir, f"{name}.png"), bbox_inches="tight", dpi=150)
        plt.close(fig)
    logging.info(f"Signatures couleur générées dans: {output_dir}")

def generate_all_signatures_bw(output_dir="signatures_bw", point_image_path=None):
    os.makedirs(output_dir, exist_ok=True)
    df = _load_spells_filtered()
    for _, row in df.iterrows():
        spell = row.to_dict()
        fig, ax = generate_signature_spell(spell, color_mode="bw", point_image_path=point_image_path)
        name = sanitize_filename(str(spell.get("spell_name", "unknown")))
        fig.savefig(os.path.join(output_dir, f"{name}.png"), bbox_inches="tight", dpi=150)
        plt.close(fig)
    logging.info(f"Signatures N&B générées dans: {output_dir}")

# =========================================
# 8) API publique
# =========================================
__all__ = [
    "attributes_to_encode", "concentration_attr", "mappings",
    "required_bits", "attribute_colors", "groups",
    "reload_attributes_and_mappings", "load_spells_df", "load_attributes_df",
    "generate_signature_spell",
    "generate_all_signatures_colored", "generate_all_signatures_bw",
    "spells_csv", "attributes_csv",
    "POINT_RING_OFFSET_RATIO", "POINT_RADIUS", "TRIANGLE_OFFSET", "TRIANGLE_RADIUS"
]
