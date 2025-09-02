import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os, math, hashlib, re
from matplotlib.patches import RegularPolygon, Rectangle

# ============================================================
# 1. Chargement et filtrage des données
# ============================================================
spells_csv = "spells.csv"
attributes_csv = "attributes_list.csv"

df_spells = pd.read_csv(spells_csv, sep=";")
# Conserver uniquement les sorts provenant de "Basic Rules" et "Players Handbook"
df_spells = df_spells[df_spells["source"].isin(["Basic Rules", "Players Handbook"])]
df_attr = pd.read_csv(attributes_csv, sep=";")

# Pour la signature des sorts, on utilise tous les attributs EXCEPTÉ "concentration"
attributes_to_encode = ["level", "school", "range", "area", "attack", "type", "tag", "duration"]
# On traitera "concentration" séparément
concentration_attr = "concentration"

# ============================================================
# 2. Création des mappings et calcul du nombre minimal de bits
# ============================================================
mappings = {}
required_bits = {}

for attr in attributes_to_encode:
    vals = df_attr[attr].dropna().tolist()
    unique_vals = []
    for v in vals:
        if v != "" and v not in unique_vals:
            unique_vals.append(v)
    mappings[attr] = {val: idx for idx, val in enumerate(unique_vals)}
    n_vals = len(unique_vals)
    required_bits[attr] = max(1, math.ceil(math.log2(n_vals)) if n_vals > 0 else 1)

# ============================================================
# 3. Attribution des couleurs pour chaque attribut
# ============================================================
import matplotlib.colors as mcolors
colors = list(mcolors.TABLEAU_COLORS.values())  # Palette de couleurs
attribute_colors = {attr: colors[i % len(colors)] for i, attr in enumerate(attributes_to_encode)}

print("Couleurs attribuées aux attributs :")
for attr, col in attribute_colors.items():
    print(f"  {attr} -> {col}")

# ============================================================
# 4. Regroupement des attributs (hors concentration) par cercle
# ============================================================
# On souhaite placer le maximum d'attributs complets dans un cercle (sans les découper)
max_points_per_circle = 20
groups = []
current_group = []
current_sum = 0
for attr in attributes_to_encode:
    bits_needed = required_bits[attr]
    if current_sum + bits_needed <= max_points_per_circle:
        current_group.append(attr)
        current_sum += bits_needed
    else:
        groups.append(current_group)
        current_group = [attr]
        current_sum = bits_needed
if current_group:
    groups.append(current_group)

print("Groupes d'attributs (pour signatures de sorts) :")
for i, group in enumerate(groups):
    print(f"  Groupe {i+1} : {group}")

# ============================================================
# 5. Fonctions communes
# ============================================================
def sanitize_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

def compute_circle_points(num_points, radius):
    """Calcule num_points positions sur un cercle parfait de rayon donné, point 0 en haut."""
    angles = [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]
    return [(radius * np.cos(a), radius * np.sin(a)) for a in angles]

def encode_group(spell, group):
    """
    Pour un groupe (liste d'attributs), encode chaque attribut en binaire sur largeur fixe
    (selon required_bits) et concatène ces chaînes.
    Retourne :
      - bin_str : la chaîne binaire concaténée pour le groupe
      - info : liste de tuples (attr, start, width, offset) pour chaque attribut dans le groupe.
    """
    bin_str = ""
    info = []
    start = 0
    for offset, attr in enumerate(group):
        value = spell.get(attr, None)
        if pd.isna(value) or value == "":
            value = "none"
        idx_val = mappings[attr].get(value, 0)
        width = required_bits[attr]
        b_str = format(idx_val, f"0{width}b")
        bin_str += b_str
        info.append((attr, start, width, offset))
        start += width
    return bin_str, info

# ============================================================
# 6. Génération de la signature graphique pour un sort complet
# ============================================================
def generate_signature_spell(spell):
    """
    Génère la signature graphique d'un sort.
    - Les attributs hors concentration sont regroupés en cercles (selon la répartition dans "groups").
      Pour chaque groupe, le nombre de points est la somme des bits requis pour les attributs du groupe.
      Pour chaque point, le marqueur est tracé selon :
          • Si l'attribut est le premier du groupe : point creux.
          • Si l'attribut est le dernier du groupe : triangle placé directement sur le point (plein si bit "1", creux sinon).
          • Sinon, pour les attributs intermédiaires, on trace les traits reliant les points (comme d'habitude).
    - Ensuite, un carré séparé est dessiné pour l'attribut "concentration".
          • Si la concentration est "True", le carré affiche un point central rempli.
          • Sinon, seul le carré (avec ses coins) est affiché.
    - Le nom du sort est affiché en haut.
    """
    n_groups = len(groups)
    gap = 4
    centers = [((i - (n_groups-1)/2)*gap, 1) for i in range(n_groups)]

    fig, ax = plt.subplots(figsize=(n_groups*3, 6))
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-6, 6)
    ax.set_ylim(-5, 4)

    spell_name = spell.get("spell_name", "unknown")
    ax.text(0, 3.5, spell_name, fontsize=20, ha='center')

    # Affichage du log pour chaque groupe
    print(f"\n🌀 Signature du sort : {spell_name}")

    # Pour chaque groupe d'attributs
    for i, group in enumerate(groups):
        bin_str, info = encode_group(spell, group)
        num_points = len(bin_str)
        if num_points == 0:
            continue

        radius = 0.8 + 0.05 * num_points
        pts = compute_circle_points(num_points, radius)
        center = centers[i]
        circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]

        circ = plt.Circle(center, radius, color='gray', fill=False, linestyle='dotted', linewidth=1.5)
        ax.add_artist(circ)

        # Affichage de quel attribut est représenté par quoi
        print(f"  🔹 Groupe {i+1} (Cercle à {num_points} points)")

        first_attr = group[0]
        last_attr = group[-1] if len(group) > 1 else None

        print(f"    - ⚪ {first_attr} → Points creux")
        if last_attr and last_attr != first_attr:
            print(f"    - 🔺 {last_attr} → Triangles creux")

        # Dessiner les points creux (pour le premier attribut)
        for (x, y) in circle_points:
            ax.plot(x, y, marker='o', markersize=6, markerfacecolor='none', markeredgecolor='k')

        # Pour chaque attribut dans le groupe
        k_limit = max(0, math.floor(num_points/2) - 1)
        offset = 0

        for (attr, start, width, index_in_group) in info:
            attr_color = attribute_colors[attr]
            k = min(index_in_group, k_limit)

            if index_in_group == 0:
                # Points creux -> Premier attribut
                for j in range(width):
                    pos = start + j
                    if bin_str[pos] == "1":
                        x_pt, y_pt = circle_points[pos % num_points]
                        ax.plot(x_pt, y_pt, marker='o', markersize=6, markerfacecolor='k', markeredgecolor='k')
            elif index_in_group < k_limit:
                # Traits -> Attributs intermédiaires
                print(f"    - ─ {attr} → Traits entre les points (décalage k={k})")
                for j in range(width):
                    pos = start + j
                    if bin_str[pos] == "1":
                        start_idx = (offset + j) % num_points
                        end_idx = (start_idx + 1 + k) % num_points
                        x_start, y_start = circle_points[start_idx]
                        x_end, y_end = circle_points[end_idx]
                        ax.plot([x_start, x_end], [y_start, y_end], color=attr_color, linewidth=2)
            else:
                # Triangles -> Dernier attribut
                for j in range(width):
                    pos = start + j
                    x_pt, y_pt = circle_points[pos % num_points]
                    angle = np.arctan2(y_pt - center[1], x_pt - center[0])
                    orientation = angle - np.pi/2
                    facecolor = attr_color if bin_str[pos] == "1" else 'none'
                    tri = RegularPolygon((x_pt, y_pt), numVertices=3, radius=0.15, orientation=orientation,
                                          facecolor=facecolor, edgecolor='k')
                    ax.add_patch(tri)

            offset += width

    # Dessiner le carré pour "concentration"
    conc_value = spell.get(concentration_attr, "False")
    conc_center = (0, -3.5)
    square_size = 1.0

    lower_left = (conc_center[0] - square_size/2, conc_center[1] - square_size/2)
    square = Rectangle(lower_left, square_size, square_size, edgecolor='gray', facecolor='none', linestyle='solid', linewidth=1.5)
    ax.add_patch(square)

    if conc_value == "True":
        ax.plot(conc_center[0], conc_center[1], marker='s', markersize=10, markerfacecolor='k', markeredgecolor='k')

    ax.text(conc_center[0], conc_center[1] - square_size/2 - 0.4, f"{concentration_attr} = {conc_value}", fontsize=12, ha='center')

    return fig, ax

# ============================================================
# 7. Génération des signatures graphiques pour chaque sort
# ============================================================
output_dir_spells = "colored_signature_spells"
os.makedirs(output_dir_spells, exist_ok=True)

total_spells = len(df_spells)
for idx, row in df_spells.iterrows():
    spell = row.to_dict()
    fig, ax = generate_signature_spell(spell)
    filename = f"{output_dir_spells}/{sanitize_filename(spell.get('spell_name', 'unknown'))}.png"
    fig.savefig(filename, bbox_inches='tight', dpi=150)
    plt.close(fig)
    print(f"[{idx+1}/{total_spells}] Signature générée pour : {spell.get('spell_name', 'unknown')}")

# ============================================================
# 8. Génération des signatures graphiques pour chaque valeur unique
# ============================================================
def generate_single_attribute_signature(attr, val):
    """
    Génère la signature graphique pour une valeur unique d'un attribut.
    Les points utilisés seront ceux du groupe auquel appartient l'attribut.
    Seules les positions correspondant à cet attribut (déterminées par l'offset et la largeur)
    seront affichées (avec leur style spécifique, ici on conserve le style des signatures de sorts).
    """
    print(f"Generating signature for attribute '{attr}' with value '{val}'")
    group_found = None
    for group in groups:
        if attr in group:
            group_found = group
            break
    if group_found is None:
        group_found = [attr]
    
    num_points = sum(required_bits[a] for a in group_found)
    offset = 0
    for a in group_found:
        if a == attr:
            break
        offset += required_bits[a]
    width = required_bits[attr]
    idx_val = mappings[attr].get(val, 0)
    bin_str = format(idx_val, f"0{width}b")
    
    radius = 0.8 + 0.05 * num_points
    pts = compute_circle_points(num_points, radius)
    center = (0, 0)
    circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]
    
    fig, ax = plt.subplots(figsize=(4, 4))
    ax.axis('off')
    ax.set_aspect('equal')
    circle = plt.Circle(center, radius, color="gray", fill=False, linestyle='dotted', linewidth=1.5)
    ax.add_artist(circle)
    # Dessiner les points
    for idx, (x, y) in enumerate(circle_points):
        if offset <= idx < offset + width:
            bit = bin_str[idx - offset]
        else:
            bit = "0"
        # Pour le premier attribut du groupe, on utilise des points creux
        # Pour le dernier attribut du groupe, on utilise des triangles
        if attr == group_found[0]:
            if bit=="1":
                ax.plot(x, y, marker='o', markersize=6, markerfacecolor='k', markeredgecolor='k')
            else:
                ax.plot(x, y, marker='o', markersize=6, markerfacecolor='none', markeredgecolor='k')
        elif attr == group_found[-1]:
            angle = np.arctan2(y - center[1], x - center[0])
            orientation = angle - np.pi/2
            if bit=="1":
                facecolor = attribute_colors[attr]
            else:
                facecolor = 'none'
            tri = RegularPolygon((x, y), numVertices=3, radius=0.15, orientation=orientation,
                                  facecolor=facecolor, edgecolor='k')
            ax.add_patch(tri)
        else:
            # Attribut intermédiaire : tracé classique (point rempli si 1, creux sinon) + triangle au-dessus
            if bit=="1":
                ax.plot(x, y, marker='o', markersize=6, markerfacecolor='k', markeredgecolor='k')
            else:
                ax.plot(x, y, marker='o', markersize=6, markerfacecolor='none', markeredgecolor='k')
            angle = np.arctan2(y - center[1], x - center[0])
            d = 0.3
            tri_center = (x + d * np.cos(angle), y + d * np.sin(angle))
            orientation = angle - np.pi/2
            if bit=="1":
                facecolor = attribute_colors[attr]
            else:
                facecolor = 'none'
            tri = RegularPolygon(tri_center, numVertices=3, radius=0.15, orientation=orientation,
                                  facecolor=facecolor, edgecolor='k')
            ax.add_patch(tri)
    ax.text(0, -radius - 0.4, f"{attr} = {val}", fontsize=12, ha='center')
    return fig, ax

output_dir_values = "colored_signature_values"
os.makedirs(output_dir_values, exist_ok=True)

for attr in attributes_to_encode:
    for val, idx_val in mappings[attr].items():
        fig, ax = generate_single_attribute_signature(attr, val)
        clean_val = sanitize_filename(str(val))
        filename = f"{output_dir_values}/{attr}_{clean_val}.png"
        fig.savefig(filename, bbox_inches='tight', dpi=150)
        plt.close(fig)
        print(f"Signature générée pour {attr} = {val}")

# ============================================================
# 9. Vérification de l'unicité des signatures graphiques des sorts et valeurs
# ============================================================
def compute_md5(filename):
    with open(filename, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

all_files = []
for folder in [output_dir_spells, output_dir_values]:
    for root, dirs, files in os.walk(folder):
        for file in files:
            if file.endswith(".png"):
                all_files.append(os.path.join(root, file))

hashes = {}
duplicates = []
for file in all_files:
    h = compute_md5(file)
    if h in hashes:
        duplicates.append((file, hashes[h]))
    else:
        hashes[h] = file

if duplicates:
    print("⚠️ Des signatures identiques ont été trouvées :")
    for dup in duplicates:
        print(dup)
else:
    print("✅ Toutes les signatures graphiques sont uniques.")
