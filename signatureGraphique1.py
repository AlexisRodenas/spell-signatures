import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os

# Définition des formes pour chaque attribut
shapes = {
    'level': 'o',       # Cercle
    'school': 's',      # Carré
    'range': 'D',       # Losange
    'area': '^',        # Triangle
    'attack': 'v',      # Triangle inversé
    'type': 'p',        # Pentagone
    'tag': '*',         # Étoile
    'concentration': 'H',  # Hexagone
    'duration': 'X'     # Croisillon
}

# Charger les sorts depuis un CSV
df = pd.read_csv("SDBLight.csv", sep=";")  # Adapter au fichier réel
df = df[df["source"].isin(["Basic Rules", "Players Handbook"])].copy()

# Créer le dossier des signatures s'il n'existe pas
output_dir = "signatures"
os.makedirs(output_dir, exist_ok=True)

# Nombre total de sorts
total_spells = len(df)

def generate_signature(spell, index):
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.set_aspect('equal')
    ax.axis('off')

    # Nombre de formes (attributs)
    n = len(shapes)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False)
    radius = 1  # Rayon du cercle

    for i, (attr, shape) in enumerate(shapes.items()):
        value = spell.get(attr, 'none')
        if value != 'none' and not pd.isna(value):  # Ignore les valeurs nulles
            x = radius * np.cos(angles[i])
            y = radius * np.sin(angles[i])
            ax.scatter(x, y, marker=shape, s=200, color='black')

    plt.title(spell['spell_name'])
    
    # Sauvegarde du fichier
    filename = f"{output_dir}/{spell['spell_name'].replace(' ', '_').replace('/', '_')}.png"
    plt.savefig(filename, bbox_inches='tight', dpi=300)
    plt.close()

    # Afficher la progression
    print(f"📜 [{index + 1}/{total_spells}] Génération de la signature pour : {spell['spell_name']}")

# Générer les signatures pour tous les sorts
for idx, spell in df.iterrows():
    generate_signature(spell.to_dict(), idx)

print(f"\n✅ Signatures générées et enregistrées dans le dossier '{output_dir}'.")
