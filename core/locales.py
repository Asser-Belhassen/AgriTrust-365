"""
PHASE 5: Inclusive UX Strategy - Localization
=============================================
Manages the tiered fallback system for multilingual support.
Prioritizes Tunisian Derja for farmer intimacy.
"""

from typing import Dict, Optional

# Supported Language Codes
LANG_FRENCH = 'fr'       # Admin / Expert
LANG_ARABIC = 'ar'       # Formal / Legal
LANG_DERJA = 'tn_derja'  # Local Dialect (Farmer)

# Tiered Fallback: Derja -> Arabic -> French
FALLBACK_CHAIN = {
    LANG_DERJA: LANG_ARABIC,
    LANG_ARABIC: LANG_FRENCH,
    LANG_FRENCH: None
}

# Key-Value Translations
# In production, these would be loaded from JSON/PO files
TRANSLATIONS = {
    # ----------------------------------------
    # ALERT NOTIFICATIONS
    # ----------------------------------------
    "alert.hail.warning": {
        "fr": "Alerte Météo : Risque de grêle dans 24h. Veuillez protéger vos cultures.",
        "ar": "تنبيه جوي: خطر تساقط البرد خلال 24 ساعة. يرجى حماية محاصيلكم.",
        "tn_derja": "Radd balek! Fama risque kbri mta3 tbrouri ghodwa. Ghatti el crops mte3ek fissa3 ken tnajjem."
    },
    "alert.drought.advisory": {
        "fr": "Conseil : Stress hydrique détecté. Irrigation recommandée.",
        "ar": "نصيحة: تم الكشف عن إجهاد مائي. يوصى بالري.",
        "tn_derja": "El ard chay7a chwaya. A3tiha chwaya mé lyoum khir."
    },
    
    # ----------------------------------------
    # TRUST SCORE EXPLANATIONS
    # ----------------------------------------
    "score.high.explanation": {
        "fr": "Confiance Élevée : Données météo et satellite concordantes.",
        "ar": "ثقة عالية: بيانات الطقس والأقمار الصناعية متطابقة.",
        "tn_derja": "Omourek wadh7a. El météo wel satellite mtawfakine."
    }
}

class LocalizationEngine:
    """
    Handles culturally-aware translation retrieval.
    """
    
    @staticmethod
    def get_text(key: str, locale: str = LANG_DERJA) -> str:
        """
        Get text for a specific key and locale with fallback.
        """
        # 1. Try exact match
        if key in TRANSLATIONS and locale in TRANSLATIONS[key]:
            return TRANSLATIONS[key][locale]
            
        # 2. Try Fallback
        fallback_locale = FALLBACK_CHAIN.get(locale)
        if fallback_locale:
             return LocalizationEngine.get_text(key, fallback_locale)
             
        # 3. Last Resort (e.g. key missing in all)
        return f"[{key}]"

# Example Usage logic
def get_farmer_notification_text(key: str, preferred_dialect: bool = True) -> str:
    lang = LANG_DERJA if preferred_dialect else LANG_ARABIC
    return LocalizationEngine.get_text(key, lang)
