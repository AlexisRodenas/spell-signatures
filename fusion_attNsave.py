import pandas as pd

# Charger le fichier CSV
df = pd.read_csv("SDBLight.csv", sep=";")


# Remplacer "none" par NaN pour le traiter comme une valeur manquante
df["attack"].replace("none", pd.NA, inplace=True)
df["save"].replace("none", pd.NA, inplace=True)

# Fusionner les colonnes : si "attack" est NaN, prendre "save", sinon garder "attack"
df["attack"] = df["attack"].combine_first(df["save"])

# Remettre "none" dans les valeurs manquantes après fusion
df["attack"].fillna("none", inplace=True)

# Supprimer la colonne "save"
df.drop(columns=["save"], inplace=True)

# Sauvegarder le fichier modifié
df.to_csv("SDBLight2.csv", sep=";", index=False)

print("✅ Fusion terminée : colonne 'save' supprimée et intégrée dans 'attack'.")
