import pandas as pd

# Charger le fichier CSV
df = pd.read_csv("SDBLight.csv", sep=";")

# Normaliser la colonne des noms de sorts
df["spell_name"] = df["spell_name"].str.strip().str.lower()

# Liste des modifications à apporter
modifications = {
    "detect evil and good": "radiant",
    "detect magic": "thunder",
    "detect poison and disease": "poison",
    "protection from poison": "poison",
    "warding bond": "radiant",
    "barkskin": "earth",
    "enhance ability": "force",
    "spider climb": "poison",
    "wall of force": "force",
    "wall of stone": "earth"
}

# Appliquer les modifications
df["type"] = df.apply(
    lambda row: modifications[row["spell_name"]] if row["spell_name"] in modifications else row["type"], axis=1
)

# Sauvegarde du fichier mis à jour
df.to_csv("SDBLight2.csv", sep=";", index=False)

print("✅ Modifications appliquées et CSV mis à jour !")
