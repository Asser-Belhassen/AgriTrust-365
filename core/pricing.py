def compute_pure_premium(probability_sinistre: float, expected_loss: float) -> float:
    """
    Pure premium = expected loss
    """
    return float(probability_sinistre) * float(expected_loss)


def compute_technical_premium(pure_premium: float, satellite_score: float) -> float:
    """
    Insurance-consistent:
      - satellite does NOT change pure premium
      - satellite affects:
          (1) uncertainty / capital loading
          (2) operational handling cost
    """

    sat = float(satellite_score)

    # (1) Risk / uncertainty multiplier
    # weak evidence => more uncertainty buffer
    risk_multiplier = 1 + (1 - sat) * 0.20  # up to +20%

    # (2) Ops multiplier
    # strong evidence => automation savings (less expert / less disputes)
    if sat >= 0.8:
        ops_multiplier = 0.90
    elif sat >= 0.4:
        ops_multiplier = 1.00
    else:
        ops_multiplier = 1.15

    return float(pure_premium) * risk_multiplier * ops_multiplier
