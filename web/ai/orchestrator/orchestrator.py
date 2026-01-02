"""
Orchestrator for SonblaAI Multi-Agent System
Routes user messages to the appropriate agent based on intent classification
"""

from typing import Optional, Dict, Any
from .intent_classifier import IntentClassifier, IntentType
import sys


class ChatOrchestrator:
    """
    Main orchestrator that:
    1. Classifies user intent
    2. Routes to appropriate agent
    3. Handles greetings and unknown intents directly
    """
    
    def __init__(self):
        self.classifier = IntentClassifier()
        self.vectorstore = None
        self.qa_chain = None
    
    def set_vectorstore(self, vectorstore, qa_chain):
        """
        Set the contract vectorstore and QA chain
        
        Args:
            vectorstore: Vector store for contract documents
            qa_chain: QA chain for contract agent
        """
        self.vectorstore = vectorstore
        self.qa_chain = qa_chain
    
    def process_message(self, message: str, claim_data: dict = None, rl_engine = None) -> str:
        """
        Main entry point: classify intent and route to appropriate handler
        
        Args:
            message: User input message
            claim_data: Optional data about a specific claim
            rl_engine: Optional RL decision engine
            
        Returns:
            str: Response from the appropriate agent or direct response
        """
        if not message or not message.strip():
            return "Je n'ai pas compris votre message. Pouvez-vous reformuler ?"
        
        # Step 1: Classify intent
        intent = self.classifier.classify(message)
        
        # Log intent for debugging
        print(f"[Orchestrator] Intent detected: {intent}", file=sys.stderr)
        print(f"[Orchestrator] Message: {message}", file=sys.stderr)
        
        # Step 2: Route based on intent
        if intent == "greeting":
            return self._handle_greeting()
        
        elif intent == "contract":
            return self._handle_contract(message)
        
        elif intent == "claim":
            return self._handle_claim(message, claim_data, rl_engine)
        
        elif intent == "fraud":
            return self._handle_fraud(message)
        
        else:  # unknown
            return self._handle_unknown()

    def _handle_greeting(self) -> str:
        """
        Handle greeting messages directly without calling any agent
        
        Returns:
            str: Welcome message
        """
        return """Bonjour 👋  
Je suis AgriTrust 365, votre assistant assurance.

Je peux vous aider avec :
📄 l'analyse de contrats  
📑 les déclarations de sinistre  
🚨 la détection de fraude  

Dites-moi simplement ce dont vous avez besoin."""
    
    def _handle_contract(self, message: str) -> str:
        """
        Handle contract-related questions using the Contract Agent
        
        Args:
            message: User question about contracts
            
        Returns:
            str: Response from Contract Agent or error message
        """
        # STRICT RULE: Check if contract is loaded
        if self.qa_chain is None or self.vectorstore is None:
            return """📄 **Analyse de contrat**

Pour que je puisse analyser votre contrat, vous devez d'abord uploader un document PDF.

Utilisez le bouton 📎 ci-dessus pour charger votre contrat d'assurance, puis posez-moi vos questions sur :
• Les clauses et conditions
• Les garanties et exclusions
• Les franchises
• Les modalités de résiliation
• Etc."""
        
        # Contract is loaded, use Contract Agent
        try:
            print(f"[Orchestrator] Routing to Contract Agent", file=sys.stderr)
            response = self.qa_chain.invoke({"question": message})
            
            # Handle different response types
            if hasattr(response, 'content'):
                return response.content
            elif isinstance(response, dict) and 'answer' in response:
                return response['answer']
            else:
                return str(response)
        
        except Exception as e:
            print(f"[Orchestrator] Contract Agent Error: {e}", file=sys.stderr)
            return f"❌ Erreur lors de l'analyse du contrat : {str(e)}"
    
    def _handle_claim(self, message: str, claim_data: dict = None, rl_engine = None) -> str:
        """
        Handle claim-related questions using the improved Claim Agent
        """
        print(f"[Orchestrator] Routing to Claim Agent", file=sys.stderr)
        
        try:
            from ..agents.claim_agent import claim_agent
            return claim_agent(message, claim_data, rl_engine)
        except Exception as e:
            print(f"[Orchestrator] Claim Agent Error: {e}", file=sys.stderr)
            return f"❌ Erreur lors du traitement de votre demande de sinistre : {str(e)}"
    
    def _handle_fraud(self, message: str) -> str:
        """
        Handle fraud-related questions using the Fraud Agent
        
        Args:
            message: User question about fraud
            
        Returns:
            str: Response from Fraud Agent
        """
        print(f"[Orchestrator] Routing to Fraud Agent", file=sys.stderr)
        
        # Import LLM for fraud analysis
        from ..core.llm import llm
        
        prompt = f"""Expert fraude AgriTrust 365.
        Question : {message}
        RÈGLES : Réponse en 2-3 phrases max. Soyez factuel sur les indicateurs de fraude et les méthodes de vérification. Français uniquement."""
        
        try:
            response = llm.invoke(prompt)
            
            # Handle different response types
            if hasattr(response, 'content'):
                return response.content
            else:
                return str(response)
        
        except Exception as e:
            print(f"[Orchestrator] Fraud Agent Error: {e}", file=sys.stderr)
            return f"❌ Erreur lors de l'analyse de fraude : {str(e)}"
    
    def _handle_unknown(self) -> str:
        """
        Handle messages with unclear intent
        
        Returns:
            str: Clarification request
        """
        return """Je ne suis pas sûr de comprendre. 
Votre demande concerne-t-elle un **contrat**, un **sinistre** ou une **fraude** ?
Merci de préciser pour que je puisse vous aider."""
    
    def get_intent(self, message: str) -> IntentType:
        """
        Get the classified intent for a message (for debugging)
        
        Args:
            message: User input message
            
        Returns:
            IntentType: Classified intent
        """
        return self.classifier.classify(message)
