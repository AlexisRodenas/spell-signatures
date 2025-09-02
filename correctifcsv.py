import pandas as pd

# Charger le fichier CSV
file_path = "SBDDALL_corrigé.csv"  # Mets ici le bon chemin vers ton fichier
df = pd.read_csv(file_path, delimiter=";")

# Normaliser la colonne "concentration"
df['Attack'] = df['Attack'].fillna('no')
df['concentration'] = df['concentration'].fillna('no')
df["concentration"] = df["concentration"].astype(str).str.strip().str.lower().map({"yes": True, "y": True, "no": False, "n": False})

# Sauvegarder les modifications dans un nouveau fichier (ou écraser l'ancien)
df.to_csv("SBDDALL_corrigé2.csv", sep=";", index=False)

print("✅ Correction appliquée et fichier sauvegardé sous 'SBDDALL2.csv'")
