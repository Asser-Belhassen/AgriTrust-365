"""
Claim Agent for SonblaAI
Handles insurance claim declarations and provides RL-based decision explanations.
"""

from ..core.llm import llm

def claim_agent(message: str, claim_data: dict = None, rl_engine = None):
    """
    Handles claim related queries using LLM and RL engine insights.
    """
    
    context = ""
    if claim_data and rl_engine:
        # Get RL recommendation
        rl_result = rl_engine.choose_action(claim_data)
        context = f"""
        CONTEXTE DU SINISTRE (Analyse IA) :
        - Action recommandée : {rl_result['recommended_action_label']}
        - Justification technique : {rl_result['reasoning']}
        - Probabilité de sinistre : {claim_data.get('probability_sinistre', 0) * 100}%
        - Score satellite : {claim_data.get('satellite_score', 0) * 100}%
        """

    prompt = f"""Vous êtes l'agent expert en sinistres de AgriTrust 365.

    {context}

    Question : {message}

    RÈGLES DE RÉPONSE :
    1. Répondez en 2 ou 3 phrases MAXIMUM. 
    2. Soyez direct et agissez comme un assistant professionnel.
    3. Si des données RL sont présentes, résumez l'essentiel en une phrase.
    4. Répondez en français.
    """

    try:
        response = llm.invoke(prompt)
        if hasattr(response, 'content'):
            return response.content
        return str(response)
    except Exception as e:
        return f"Désolé, je rencontre une difficulté pour analyser ce sinistre : {str(e)}"
