import pandas as pd
from itertools import combinations

# Charger le fichier CSV avec le bon séparateur
file_path = "spells_updated.csv"
df = pd.read_csv(file_path, delimiter=";")

# Liste des attributs candidats
attributes = ["level", "casting time", "range", "area", 
              "attack", "type", "tag", "multiple", "ritual", 
              "concentration", "duration", "verbal", "somatic", "material", "type1", "type2", "type3", "type4", "type5", "type6", "type7", "type8", "type9", "type10", "type11"]
# Vérification des doublons pour chaque colonne (log debug)
for col in attributes:
    unique_values = df[col].nunique()
    print(f"🔎 {col}: {unique_values} valeurs uniques sur {len(df)} sorts.")

# Fonction pour compter les conflits
def count_conflicts(attribute_combination):
    grouped = df.groupby(list(attribute_combination))['spell_name'].nunique()
    conflicts = sum(grouped > 1)  # Nombre de conflits (sorts ayant les mêmes valeurs)
    return conflicts

# Essayer toutes les combinaisons en partant des plus petites
best_combination = None
min_conflicts = float('inf')

for size in range(1, len(attributes) + 1):
    for subset in combinations(attributes, size):
        conflicts = count_conflicts(subset)

        print(f"🔬 Test de {subset}: {conflicts} conflits")  # Debug

        if conflicts == 0:
            best_combination = subset
            break  # On s'arrête dès qu'on trouve une solution parfaite

        # Garder la meilleure combinaison si aucune n'est parfaite
        if conflicts < min_conflicts:
            min_conflicts = conflicts
            best_combination = subset

    if best_combination and conflicts == 0:
        break  # Sortir complètement si on a trouvé une solution idéale

# Affichage du résultat final
if best_combination:
    print(f"✅ Meilleure combinaison trouvée : {best_combination}")
else:
    print("❌ Aucune combinaison ne permet d'identifier chaque sort de manière unique.")
