"""
Intent Classifier for SonblaAI Chatbot
Classifies user messages into specific intents before routing to agents
"""

import re
from typing import Literal

IntentType = Literal["greeting", "contract", "claim", "fraud", "unknown"]


class IntentClassifier:
    """
    Classifies user input into one of the following intents:
    - greeting: Salutations and general greetings
    - contract: Contract-related questions
    - claim: Insurance claim questions
    - fraud: Fraud detection questions
    - unknown: Unclear intent
    """
    
    def __init__(self):
        # Define keywords for each intent with improved coverage
        self.intent_patterns = {
            "greeting": [
                r"\b(bonjour|salut|hello|hi|hey|bonsoir|coucou|ça va|comment allez-vous)\b",
                r"\b(good morning|good afternoon|good evening)\b"
            ],
            "contract": [
                # Core contract terms (excluding "document" alone to avoid fraud conflicts)
                r"\b(contrat|clause|signer|résilier|résiliation)\b",
                r"\b(police d'assurance|conditions générales|conditions particulières)\b",
                r"\b(engagement|durée|renouvellement|échéance)\b",
                r"\b(garantie|couverture|exclusion|franchise)\b",
                r"\b(contract|policy|terms|conditions)\b",
                # Multi-word expressions for contract
                r"(papier d'assurance|document d'assurance)",
                # PDF only in contract context
                r"\bpdf\b(?!.*\b(faux|suspect|fraude)\b)"
            ],
            "claim": [
                # Core claim terms (sinistre, remboursement, indemnisation)
                r"\b(sinistr|rembours|indemni|déclar)\b",
                r"\b(dommag|perte|accident|incident|catastroph)\b",
                r"\b(compens|dédommag|expertis)\b",
                # Weather/disaster events
                r"\b(grêl|sécheress|inond|tempêt|gel|orag)\b",
                # Agricultural damage terms
                r"\b(cultur|récolt|parcell|champ|plantat)\b",
                # Damage verbs and states
                r"\b(détrui|endomm|ravag|perdu|abîm)\b",
                # Multi-word claim expressions
                r"(déclaration de (sinistre|dommage))",
                r"(demande (d'indemnisation|de remboursement))"
            ],
            "fraud": [
                # Core fraud terms - MUST be checked BEFORE claim
                r"\b(fraud|arnaqu|escroqu|suspect|suspicion|louche|douteux)\b",
                # Support "faux", "fausse", "fausses", "falsifié", etc.
                r"\b(faux|fausse|falsifi|contrefa)\b",
                # Deception terms (mentir, mensonge, tromper)
                r"\b(mensong|mentir|tromper|manipul)\b",
                # Detection and verification (détection, vérifier, authentifier)
                r"\b(détect|vérifi|authenti|valid)\b",
                # Multi-word fraud expressions
                r"(tentative (d'arnaque|de fraude))",
                r"((faux|fausse|fausses) (document|papier|dossier|déclaration))",
                r"((sinistre|dossier|cas) (suspect|douteux|louche))"
            ]
        }
    
    def classify(self, message: str) -> IntentType:
        """
        Classify a user message into an intent
        
        Args:
            message: User input message
            
        Returns:
            IntentType: One of "greeting", "contract", "claim", "fraud", "unknown"
        """
        if not message or not message.strip():
            return "unknown"
        
        message_lower = message.lower().strip()
        
        # Check each intent in priority order
        # CRITICAL: fraud MUST be checked BEFORE claim to avoid misclassification
        # Priority: greeting > fraud > contract > claim > unknown
        
        # 1. Check for greetings (highest priority)
        if self._matches_intent(message_lower, "greeting"):
            return "greeting"
        
        # 2. Check for fraud intent (BEFORE claim to catch "sinistre suspect")
        if self._matches_intent(message_lower, "fraud"):
            return "fraud"
        
        # 3. Check for contract intent
        if self._matches_intent(message_lower, "contract"):
            return "contract"
        
        # 4. Check for claim intent (AFTER fraud)
        if self._matches_intent(message_lower, "claim"):
            return "claim"
        
        # 5. Default to unknown
        return "unknown"
    
    def _matches_intent(self, message: str, intent: str) -> bool:
        """
        Check if message matches any pattern for the given intent
        
        Args:
            message: Lowercase user message
            intent: Intent name to check
            
        Returns:
            bool: True if message matches intent patterns
        """
        patterns = self.intent_patterns.get(intent, [])
        for pattern in patterns:
            if re.search(pattern, message, re.IGNORECASE):
                return True
        return False
    
    def get_confidence_scores(self, message: str) -> dict[str, float]:
        """
        Get confidence scores for all intents (for debugging/logging)
        
        Args:
            message: User input message
            
        Returns:
            dict: Intent -> confidence score (0.0 to 1.0)
        """
        if not message or not message.strip():
            return {intent: 0.0 for intent in self.intent_patterns.keys()}
        
        message_lower = message.lower().strip()
        scores = {}
        
        for intent, patterns in self.intent_patterns.items():
            matches = sum(1 for pattern in patterns if re.search(pattern, message_lower, re.IGNORECASE))
            # Simple confidence: number of matches / total patterns
            scores[intent] = min(1.0, matches / max(1, len(patterns)))
        
        return scores
