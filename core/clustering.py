# =============================================================================
# PIPELINE COMPLET
# CLUSTERING + PROFILAGE + TARIFICATION + PRÉDICTION DE CLUSTER
# =============================================================================

import pandas as pd
import numpy as np
import joblib

from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import silhouette_score, accuracy_score

# =============================================================================
# 0. CONFIGURATION
# =============================================================================

DATA_FARMERS = "data/farmers.csv"
DATA_CLIMATE = "data/climate.csv"

MODEL_PATH = "core/clustering_model.joblib"
PREMIUM_PATH = "core/premium_by_cluster.joblib"

RANDOM_STATE = 42

# =============================================================================
# 1. FEATURES OFFICIELLES
# =============================================================================

FEATURES_NUM = [
    "surface_ha",
    "rainfall_10y_avg",
    "ndvi_mean",
    "temp_min",
    "temp_max",
    "humidity",
    "wind_speed",
    "latitude",
    "longitude"
]

FEATURES_CAT = [
    "culture",
    "type_irrigation",
    "gouvernorat",
    "zone_bioclimatique"
]

# =============================================================================
# 2. FONCTIONS DE CHARGEMENT
# =============================================================================

def train_models():
    print("Chargement des données...")
    df = pd.read_csv(DATA_FARMERS)
    print(f"   ✓ farmers.csv : {df.shape}")

# =============================================================================
# 3. PRÉPARATION & ENCODAGE
# =============================================================================

    df = df.dropna(subset=FEATURES_NUM + FEATURES_CAT)
    
    label_encoders = {}
    for col in FEATURES_CAT:
        le = LabelEncoder()
        df[f"{col}_enc"] = le.fit_transform(df[col].astype(str))
        label_encoders[col] = le
    
    FEATURES_FINAL = FEATURES_NUM + [f"{c}_enc" for c in FEATURES_CAT]
    X = df[FEATURES_FINAL].values
    
    # =============================================================================
    # 4. NORMALISATION
    # =============================================================================
    
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # =============================================================================
    # 5. PCA
    # =============================================================================
    
    pca_full = PCA()
    pca_full.fit(X_scaled)
    var_cum = np.cumsum(pca_full.explained_variance_ratio_)
    n_components = np.argmax(var_cum >= 0.80) + 1
    
    pca = PCA(n_components=n_components)
    X_pca = pca.fit_transform(X_scaled)
    
    print(f"PCA → {n_components} composantes (80% variance)")
    
    # =============================================================================
    # 6. CLUSTERING
    # =============================================================================
    
    # CLUSTERING (Optimisé: on utilise 4 segments comme défini pour le business)
    best_k = 4
    print(f"Clustering → Utilisation de {best_k} segments")

    kmeans = KMeans(n_clusters=best_k, random_state=RANDOM_STATE, n_init=10)
    df["cluster"] = kmeans.fit_predict(X_pca)
    
    # =============================================================================
    # 7. PROFIL DES CLUSTERS
    # =============================================================================
    
    profiles = df.groupby("cluster")[FEATURES_NUM].mean()
    
    segment_names = {}
    for c in range(best_k):
        s = "Grande" if profiles.loc[c, "surface_ha"] > profiles["surface_ha"].median() else "Petite"
        r = "Risque Élevé" if profiles.loc[c, "rainfall_10y_avg"] < profiles["rainfall_10y_avg"].median() else "Risque Modéré"
        segment_names[c] = f"{s} Exploitation – {r}"
    
    df["segment_name"] = df["cluster"].map(segment_names)
    
    # =============================================================================
    # 8. TARIFICATION PAR CLUSTER
    # =============================================================================
    
    if "premium_recommended" in df.columns:
        premium_by_cluster = df.groupby("cluster")["premium_recommended"].mean().to_dict()
    else:
        premium_by_cluster = {c: 300 + 150 * c for c in range(best_k)}
    
    # =============================================================================
    # 9. MODÈLE PRÉDICTIF DES CLUSTERS
    # =============================================================================
    
    X_train, X_test, y_train, y_test = train_test_split(
        X_pca, df["cluster"], test_size=0.2, stratify=df["cluster"], random_state=RANDOM_STATE
    )
    
    clf = RandomForestClassifier(
        n_estimators=150,
        max_depth=12,
        random_state=RANDOM_STATE,
        n_jobs=-1
    )
    clf.fit(X_train, y_train)
    
    acc = accuracy_score(y_test, clf.predict(X_test))
    print(f"Accuracy classificateur: {acc*100:.2f}%")
    
    # =============================================================================
    # 10. SAUVEGARDE DES MODÈLES
    # =============================================================================
    
    # Calcul de la table de référence pour l'enrichissement futur
    ref_gouvernorats = df.groupby("gouvernorat")[FEATURES_NUM + ["zone_bioclimatique"]].first().reset_index()

    joblib.dump({
        "scaler": scaler,
        "pca": pca,
        "kmeans": kmeans,
        "classifier": clf,
        "label_encoders": label_encoders,
        "features_num": FEATURES_NUM,
        "features_cat": FEATURES_CAT,
        "segment_names": segment_names,
        "ref_gouvernorats": ref_gouvernorats
    }, MODEL_PATH)
    
    joblib.dump(premium_by_cluster, PREMIUM_PATH)
    print("Modèles sauvegardés")

# =============================================================================
# 11. ENRICHISSEMENT AUTOMATIQUE (ONLINE)
# =============================================================================

def enrich_form_data(form, ref_gouvernorats):
    gouv = form["gouvernorat"]
    
    # Recherche dans la table de référence
    if gouv in ref_gouvernorats["gouvernorat"].values:
        row = ref_gouvernorats[ref_gouvernorats["gouvernorat"] == gouv].iloc[0]
    else:
        # Fallback si gouvernorat inconnu (moyenne nationale)
        row = ref_gouvernorats.mean(numeric_only=True)
        row["zone_bioclimatique"] = "semi-aride"

    enriched = {**form}
    for feat in FEATURES_NUM:
        if feat not in enriched:
            enriched[feat] = row[feat]
    
    if "zone_bioclimatique" not in enriched:
        enriched["zone_bioclimatique"] = row["zone_bioclimatique"]
        
    return enriched

# =============================================================================
# 12. MOTEUR ACTUARIEL (ACTUARY ENGINE)
# =============================================================================

CROP_METRICS = {
    "olives": {"value_ha": 5500, "base_rate": 0.055},
    "cereals": {"value_ha": 3200, "base_rate": 0.085},
    "dates": {"value_ha": 9000, "base_rate": 0.045},
    "vegetables": {"value_ha": 6500, "base_rate": 0.070}
}

def actuarial_pricing_engine(data, cluster_id):
    """
    Simule un calcul d'actuaire professionnel :
    Premium = (Valeur Assurée * Taux de Base * Facteur Risque) + Chargement
    """
    crop = data.get("culture", "cereals")
    surface = data.get("surface_ha", 1.0)
    
    metrics = CROP_METRICS.get(crop, CROP_METRICS["cereals"])
    valeur_assuree = surface * metrics["value_ha"]
    
    # Facteur de risque basé sur le cluster (vulnerabilité)
    # Plus le cluster ID est élevé, plus le risque est grand dans notre modèle KMeans
    risk_factor = 1.0 + (cluster_id * 0.25) 
    
    # Facteur climatique (NDVI bas = risque haut)
    ndvi = data.get("ndvi_mean", 0.5)
    climate_factor = 1.15 if ndvi < 0.4 else 1.0
    
    prime_pure = valeur_assuree * metrics["base_rate"] * risk_factor * climate_factor
    
    # Chargements (Sécurité + Admin)
    safety_loading = prime_pure * 0.15 # 15% marge de sécurité
    admin_fees = 45.0 # Frais fixes
    
    total_premium = prime_pure + safety_loading + admin_fees
    
    return {
        "total": round(total_premium, 2),
        "breakdown": {
            "pure_premium": round(prime_pure, 2),
            "safety_loading": round(safety_loading, 2),
            "admin_fees": admin_fees,
            "insured_value": round(valeur_assuree, 2)
        }
    }

# =============================================================================
# 13. PRÉDICTION POUR UN NOUVEL UTILISATEUR
# =============================================================================

def predict_cluster_from_form(form_input):
    models = joblib.load(MODEL_PATH)

    data = enrich_form_data(form_input, models["ref_gouvernorats"])

    X_num = [data[f] for f in models["features_num"]]
    X_cat = []

    for f in models["features_cat"]:
        le = models["label_encoders"][f]
        X_cat.append(le.transform([data[f]])[0] if data[f] in le.classes_ else 0)

    X = np.array(X_num + X_cat).reshape(1, -1)
    X_scaled = models["scaler"].transform(X)
    X_pca = models["pca"].transform(X_scaled)

    cluster = int(models["classifier"].predict(X_pca)[0])
    proba = models["classifier"].predict_proba(X_pca)[0][cluster]

    # Utilisation du moteur actuariel au lieu des moyennes simples
    pricing = actuarial_pricing_engine(data, cluster)

    return {
        "cluster": cluster,
        "segment": models["segment_names"][cluster],
        "premium_tnd": pricing["total"],
        "confidence_%": round(proba * 100, 2),
        "actuarial_details": pricing["breakdown"]
    }

# =============================================================================
# 13. TEST & EXÉCUTION
# =============================================================================

if __name__ == "__main__":
    # Si on lance le script directement, on entraîne les modèles
    train_models()
    
    test_form = {
        "gouvernorat": "Kairouan",
        "surface_ha": 15,
        "culture": "olives",
        "type_irrigation": "pluvial"
    }

    print("\nTest prédiction:")
    print(predict_cluster_from_form(test_form))