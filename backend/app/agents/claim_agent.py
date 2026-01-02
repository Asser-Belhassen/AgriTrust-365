def claim_agent(data: dict):
    required = ["date", "type", "description"]

    missing = [f for f in required if f not in data]

    if missing:
        return {
            "status": "incomplete",
            "missing_fields": missing
        }

    return {
        "status": "ok",
        "message": "Votre déclaration est complète."
    }
