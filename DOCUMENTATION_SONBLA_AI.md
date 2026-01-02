# 🌾 Documentation Complète : Projet Sonbla AI
**Plateforme de Gestion de Sinistres Agricoles par Intelligence Artificielle et Imagerie Satellite**

---

## 1. Introduction et Problématique
Le secteur de l'assurance agricole en Tunisie fait face à trois défis majeurs :
1.  **L'Expertise Terrestre Lente** : Déplacer un expert sur des zones rurales prend du temps et coûte cher.
2.  **L'Incertitude Climatique** : La difficulté de prédire et de quantifier les dommages liés au stress hydrique.
3.  **Le Manque de Transparence** : Les agriculteurs ne comprennent souvent pas pourquoi leur demande est rejetée ou le montant de leur prime.

**Sonbla AI** répond à ces enjeux en digitalisant le processus complet, de la détection orbitale à la décision finale.

---

## 2. Déroulement de l'Application (User Journey)

La plateforme propose deux interfaces distinctes selon le rôle de l'utilisateur :

### A. Interface Agriculteur (Client)
1.  **Authentification & Profiling** : L'agriculteur accède à son compte. S'il n'est pas encore assuré, il peut simuler une offre.
2.  **Tableau de Bord** : Vue d'ensemble sur ses parcelles et l'état de ses sinistres en cours.
3.  **Déclaration de Sinistre** : Formulaire intuitif permettant de déclarer un sinistre (culture, surface, localisation automatique).
4.  **Assistant IA 24/7** : Accès au Chatbot pour poser des questions sur son contrat ou sur les démarches à suivre.

### B. Interface Analyste (Assureur)
C'est le cœur décisionnel de l'application, structuré en 5 étapes clés :
*   **Étape 1 : Dashboard de Gestion** : Liste de tous les sinistres entrants, triés par niveau de priorité et de risque.
*   **Étape 2 : Preuve Satellite** : Visualisation de la parcelle sur une carte interactive (Leaflet). Calcul en direct du NDVI. Le système compare l'état actuel de la plante avec l'historique climatique de la zone.
*   **Étape 3 : Analyse Risque & Pricing** : Le moteur actuariel calcule la charge probable du sinistre et ajuste la prime technique en fonction des preuves satellite collectées.
*   **Étape 4 : Recommandation RL (Agent Intelligent)** : Une IA spécialisée analyse toutes les données (NDVI, historique, montant) et suggère l'action optimale : "Payer immédiatement", "Demander des preuves" ou "Envoyer un expert".
*   **Étape 5 : Décision Finale** : L'analyste valide ou modifie la suggestion de l'IA, garantissant qu'un humain reste toujours dans la boucle.

---

## 3. Mécanisme Technique et Modèles Utilisés

Sonbla AI repose sur une architecture de **4 piliers d'Intelligence Artificielle** :

### I. Le Chatbot Intelligent (LLM + RAG)
*   **Modèles** : Meta Llama 3.3 (70B) ou Google Gemini 2.0 via l'API OpenRouter.
*   **Technique RAG (Retrieval Augmented Generation)** : Contrairement à un chatbot classique, l'IA interroge une base de données vectorielle (FAISS) contenant les contrats PDF. 
*   **Apport** : Permet de répondre avec précision à des questions telles que "Suis-je couvert contre la grêle selon l'article 4.2 ?" en citant le texte réel du contrat.

### II. Modèle Prédictif de Pertes (XGBoost)
*   **Technique** : Algorithme de Gradient Boosting entraîné sur les données climatiques tunisiennes (température, précipitations, humidité).
*   **Apport** : Prédit l'indice de perte climatique (Climate Loss Index) pour une zone donnée avant même que les dommages ne soient visibles.

### III. Modèle de Segmentation (Clustering K-Means)
*   **Technique** : Regroupement non supervisé des agriculteurs selon leurs caractéristiques (région, type de culture, surface).
*   **Apport** : Permet à l'assureur de définir des profils de risque personnalisés et d'ajuster les prix de manière équitable.

### IV. Agent de Décision (Reinforcement Learning - RL)
*   **Technique** : Un agent de triage qui apprend à minimiser les coûts opérationnels de l'assureur tout en maximisant la satisfaction client.
*   **Apport** : Automatise le triage des sinistres simples (Low risk) pour libérer du temps aux experts pour les cas complexes (High risk/Fraude suspectée).

---

## 4. Apport et Bénéfices

### 🌾 Pour l'Agriculteur
*   **Rapidité d'Indemnisation** : Réduction drastique des délais de paiement grâce à la validation satellite instantanée.
*   **Transparence Totale** : Compréhension de son contrat via l'IA et visualisation réelle de l'état de ses cultures sur la carte.
*   **Conseil Préventif** : Alertes climatiques basées sur les prévisions des modèles de risque.

### 🏢 Pour l'Entreprise d'Assurance
*   **Lutte Drastique contre la Fraude** : Le satellite (NDVI) ne peut pas être trompé. Il confirme physiquement si un champ a réellement souffert ou non.
*   **Efficacité Opérationnelle** : Automatisation de 70% des tâches répétitives (lecture de documents, triage de base).
*   **Calcul de Prime Précis** : Passage d'une tarification forfaitaire à une tarification individualisée basée sur les données réelles du terrain (Actuariat avancé).
*   **Réduction des Coûts d'Expertise** : Moins de déplacements physiques inutiles grâce à la "visite virtuelle" satellite.

---

## 5. Spécifications du Développement (Stack)
*   **Langage** : Python 3.14+
*   **Framework Web** : Flask (Architecture Blueprints pour la modularité).
*   **Base de Données** : SQLite avec système de migrations automatiques.
*   **Cartographie** : Leaflet.js avec fonds de carte Esri Satellite & Sentinel-2.
*   **DevOps** : Environnement configuré par variables `.env` pour une portabilité totale sur n'importe quel serveur cloud.

---
*Document créé pour le projet Sonbla AI - Vers une agriculture résiliente et connectée.*
