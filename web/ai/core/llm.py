from langchain_core.language_models import LLM
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from typing import Optional, List, Any
import re
import os

class MockLLM(LLM):
    """Context-aware mock LLM: extracts concise answers from the provided contract text."""

    @property
    def _llm_type(self) -> str:
        return "mock"

    def _call(self, prompt: str, stop: Optional[List[str]] = None, run_manager: Optional[CallbackManagerForLLMRun] = None, **kwargs: Any) -> str:
        text = prompt or ""

        # Extract question (single-line) and contract context (after 'Contract text:')
        q_match = re.search(r"Question:\s*(.*?)(?:\n|$)", text, flags=re.IGNORECASE)
        question = q_match.group(1).strip() if q_match else ""

        c_match = re.search(r"Contract text:\s*(.*)", text, flags=re.IGNORECASE | re.DOTALL)
        context = c_match.group(1).strip() if c_match else text

        # Debug: log extracted values
        import sys
        print(f"[MockLLM DEBUG] Question: '{question}'", file=sys.stderr)

        q_lower = question.lower()
        ctx = context

        # Helper: return first matching regex group or full match
        def extract(pat, flags=0):
            m = re.search(pat, ctx, flags)
            if not m: return None
            if m.groups():
                for g in m.groups():
                    if g and g.strip(): return g.strip()
            return m.group(0).strip()

        # Patterns for fields
        insurer_pat = r"assureur\s*[:\-]?\s*(.+)|compagnie d'assurance\s*[:\-]?\s*(.+)"
        insured_pat = r"assur[eé]\s*[:\-]?\s*(.+)"
        deductible_pat = r"([^.\n]*franch[iî]s[e]?[^.\n]*[\d\s,\.]*€[^.\n]*)"
        
        # Responses
        if re.search(r"bonjour|salut|hello|hi", q_lower):
            return "Bonjour ! Je suis l'assistant Sonbla. Je peux vous aider à analyser vos risques, vérifier vos contrats ou déclarer un sinistre."

        if re.search(r"insur|assureur|who is the insurer|compagnie", q_lower):
            out = extract(insurer_pat, re.IGNORECASE)
            return out if out else "Je n'ai pas trouvé l'assureur dans le document. Vérifiez le fichier chargé."

        if re.search(r"insured|assur|who is the insured", q_lower):
            out = extract(insured_pat, re.IGNORECASE)
            return out if out else "Je n'ai pas trouvé d'assuré spécifié."

        # Default Fallback for Mock
        return f"Je fonctionne actuellement en mode 'Mock' (Démonstration). Pour une vraie réponse intelligente, veuillez configurer une clé API (Local, OpenAI, Gemini) dans le fichier `.env`.\n\nVotre question était : {question}"

def get_llm():
    """Factory to return the best available LLM"""
    
    # 1. Custom OpenAI Compatible (Ollama, LM Studio, etc.)
    api_base = os.environ.get("OPENAI_API_BASE")
    if api_base:
        try:
            from langchain_openai import ChatOpenAI
            print(f"[LLM] Using Custom LLM at {api_base}")
            api_key = os.environ.get("OPENAI_API_KEY", "dummy-key")
            model_name = os.environ.get("OPENAI_MODEL_NAME", "local-model")
            headers = {
                "HTTP-Referer": "https://agritrust365.ai", # Identifiant pour OpenRouter
                "X-Title": "AgriTrust 365 Assistant"
            }
            return ChatOpenAI(
                base_url=api_base, 
                api_key=api_key, 
                model=model_name,
                temperature=0.7,
                default_headers=headers
            )
        except ImportError:
            print("[LLM Warning] OPENAI_API_BASE found but langchain_openai not installed.")

    # 2. Standard OpenAI
    openai_key = os.environ.get("OPENAI_API_KEY")
    if openai_key and not api_base:
        try:
            from langchain_openai import ChatOpenAI
            print("[LLM] Using OpenAI GPT-3.5")
            return ChatOpenAI(temperature=0.7, model="gpt-3.5-turbo", api_key=openai_key)
        except ImportError:
            print("[LLM Warning] OPENAI_API_KEY found but langchain_openai not installed.")
    
    # 3. Google Gemini
    google_key = os.environ.get("GOOGLE_API_KEY")
    if google_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            print("[LLM] Using Google Gemini")
            return ChatGoogleGenerativeAI(model="gemini-pro", google_api_key=google_key)
        except ImportError:
            print("[LLM Warning] GOOGLE_API_KEY found but langchain_google_genai not installed.")

    print("[LLM Warning] No API keys found. Using MockLLM.")
    return MockLLM()

# Initialize the LLM
llm = get_llm()
