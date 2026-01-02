
import sys
from pathlib import Path

# Setup paths
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.append(str(Path(__file__).parent))

from ai.orchestrator import ChatOrchestrator
from core.rl_decision import ClaimTriageRL

def test_rl_integration():
    orchestrator = ChatOrchestrator()
    rl_engine = ClaimTriageRL()
    
    # 1. Simuler un sinistre à haut risque (Gros montant, pas de satellite)
    high_risk_claim = {
        "id_agriculteur": "FARM_TEST_001",
        "montant_indemnisation_tnd": 45000,
        "probability_sinistre": 0.9,
        "satellite_score": 0.2, # Très mauvais score satellite
        "score_confiance_dynamique": 0.3
    }
    
    print("\n--- TEST 1 : SINISTRE À HAUT RISQUE ---")
    question = "Pourquoi ce dossier nécessite-t-il une visite d'expert ?"
    response = orchestrator.process_message(question, claim_data=high_risk_claim, rl_engine=rl_engine)
    print(f"Question: {question}")
    print(f"Réponse du Chatbot:\n{response}")

    # 2. Simuler un sinistre à bas risque (Petit montant, bon satellite)
    low_risk_claim = {
        "id_agriculteur": "FARM_TEST_002",
        "montant_indemnisation_tnd": 1200,
        "probability_sinistre": 0.1,
        "satellite_score": 0.9, # Excellent score satellite
        "score_confiance_dynamique": 0.9
    }
    
    print("\n--- TEST 2 : SINISTRE À BAS RISQUE ---")
    question = "Comment l'IA a-t-elle décidé mon remboursement ?"
    response = orchestrator.process_message(question, claim_data=low_risk_claim, rl_engine=rl_engine)
    print(f"Question: {question}")
    print(f"Réponse du Chatbot:\n{response}")

if __name__ == "__main__":
    test_rl_integration()
