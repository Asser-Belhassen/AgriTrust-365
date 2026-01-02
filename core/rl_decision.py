class ClaimTriageRL:

    def __init__(self):
        self.OP_COST = {0: 0, 1: 50, 2: 120, 3: 500}
        self.DELAY_COST = {0: 0, 1: 80, 2: 40, 3: 150}
        self.LEAKAGE = {0: 1.0, 1: 0.5, 2: 0.2, 3: 0.05}

    def expected_cost(self, claim, action):
        """
        claim: dict with keys:
          - probability_sinistre
          - montant_indemnisation_tnd
          - satellite_score (optional)
          - score_confiance_dynamique (optional)
        """
        p = claim.get("probability_sinistre", 0)
        amount = claim.get("montant_indemnisation_tnd", 0)
        sat_score = claim.get("satellite_score", 0.5)
        conf_score = claim.get("score_confiance_dynamique", 0.5)

        # Adjusted Leakage: If satellite confirmation is high, leakage risk decreases
        # If dynamic confidence is low, leakage risk increases
        base_leakage = self.LEAKAGE[action]
        adjusted_leakage = base_leakage * (2.0 - sat_score) * (1.5 - conf_score)
        
        # Clip adjusted leakage to ensure it stays in a reasonable range [0, 1]
        adjusted_leakage = max(0.01, min(1.0, adjusted_leakage))

        fraud_loss = p * amount * adjusted_leakage

        return (
            self.OP_COST[action]
            + self.DELAY_COST[action]
            + fraud_loss
        )

    def choose_action(self, claim):
        """
        RL policy: choose action with minimal expected cost
        """
        costs = {
            action: self.expected_cost(claim, action)
            for action in self.OP_COST.keys()
        }

        best_action = min(costs, key=costs.get)
        
        # Map action codes to human-readable names
        ACTION_NAMES = {
            0: "AUTO_PAY",
            1: "ASK_DOCS", 
            2: "REMOTE_CHECK",
            3: "FIELD_EXPERT"
        }
        
        ACTION_LABELS = {
            0: "Paiement automatique",
            1: "Demander des documents",
            2: "Vérification à distance",
            3: "Visite d'un expert sur le terrain"
        }

        # Detailed Reasoning for Chatbot/UI
        reasoning = []
        if best_action == 0:
            reasoning.append("Le risque de fraude est jugé négligeable par rapport aux coûts d'investigation.")
        elif best_action == 3:
            reasoning.append("Le montant élevé et l'absence de confirmation satellite justifient un déplacement terrain.")
        
        if claim.get("satellite_score", 0.5) < 0.4:
            reasoning.append("Les données Sentinel-2 indiquent une anomalie de végétation non confirmée.")

        return {
            "recommended_action": best_action,
            "recommended_action_name": ACTION_NAMES[best_action],
            "recommended_action_label": ACTION_LABELS[best_action],
            "action_costs": {
                ACTION_NAMES[action]: round(cost, 2) 
                for action, cost in costs.items()
            },
            "reasoning": " ".join(reasoning),
            "cost_breakdown": {
                ACTION_NAMES[action]: {
                    "total_cost": round(costs[action], 2),
                    "operation_cost": self.OP_COST[action],
                    "delay_cost": self.DELAY_COST[action],
                    "fraud_risk_cost": round(costs[action] - self.OP_COST[action] - self.DELAY_COST[action], 2)
                }
                for action in self.OP_COST.keys()
            }
        }
