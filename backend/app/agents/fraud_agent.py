def fraud_agent(amount: float, previous_claims: int):
    score = 0

    if amount > 10000:
        score += 0.5
    if previous_claims > 3:
        score += 0.5

    return {
        "fraud_score": score,
        "flagged": score >= 0.7
    }
