import pandas as pd
from itertools import combinations

# Charger le fichier nettoyé
df = pd.read_csv("spells_updated.csv", delimiter=';')
# Liste des attributs candidats
attributes = ["level", "school", "casting time", "duration", "range", "area", 
              "attack", "type", "tag", "multiple", "ritual", 
              "concentration", "verbal", "somatic", "material","type1", "type2", "type3", "type4", "type5", "type6", "type7", "type8", "type9", "type10", "type11"]

# Fonction pour tester une combinaison d'attributs
def count_conflicts(cols):
    """Retourne le nombre de sorts ayant la même combinaison de valeurs pour les attributs donnés."""
    grouped = df.groupby(list(cols)).size()
    return sum(grouped > 1)  # Nombre de conflits (sorts non uniques)

# Trouver la meilleure combinaison
best_combo = None
min_conflicts = float("inf")

# Tester toutes les combinaisons possibles (de 1 attribut jusqu'à tout)
for r in range(1, len(attributes) + 1):
    for combo in combinations(attributes, r):
        conflicts = count_conflicts(combo)
        if conflicts == 0:  # Aucune collision, solution trouvée
            print(f"✅ Meilleure combinaison trouvée : {combo}")
            best_combo = combo
            min_conflicts = 0
            break
    if min_conflicts == 0:
        break  # Arrêter dès qu'on trouve une solution parfaite

if best_combo is None:
    print("❌ Aucune combinaison ne permet d'éviter les conflits.")
# Fonction pour détecter les conflits et les exporter
def detect_and_export_conflicts(df, attributs_testes, output_csv="conflits.csv"):
    # Regrouper par les attributs testés et repérer les conflits
    grouped = df.groupby(attributs_testes)
    
    # Filtrer les groupes où il y a des conflits (plus d'un sort par groupe)
    conflicts = grouped.filter(lambda x: len(x) > 1)
    
    # Ajouter une colonne pour identifier les groupes de conflits
    conflicts["conflit_id"] = conflicts.groupby(attributs_testes).ngroup()

    # Reformater les données pour bien voir les conflits
    conflict_summary = conflicts.groupby("conflit_id").agg({
        "spell_name": lambda x: ", ".join(x),  # Liste des sorts en conflit
        **{col: "first" for col in attributs_testes}  # Garder les valeurs des attributs
    }).reset_index()

    # Ajouter une colonne pour indiquer le nombre de conflits par groupe
    conflict_summary["nombre_de_conflits"] = conflict_summary["spell_name"].apply(lambda x: len(x.split(", ")))

    # Sauvegarde en CSV
    conflict_summary.to_csv(output_csv, sep=";", index=False)
    print(f"✅ Conflits exportés dans {output_csv}")

# Exemple d'appel avec les attributs que tu veux tester
#detect_and_export_conflicts(df, ["level", "school", "range", "area", "casting time", "duration", "save", "type", "tag", "concentration"])