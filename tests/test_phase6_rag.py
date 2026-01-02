"""
Phase 6 Tests: Contract Agent & RAG
===================================
Tests for:
1. Anti-hallucination (Source citation requirements)
2. Contract Agent safety
"""

import unittest
from unittest.mock import MagicMock
import sys
from pathlib import Path

# Add project root
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from web.ai.agents.contract_agent import SafeContractAgent, CitedAnswer

class MockDocument:
    def __init__(self, content, metadata):
        self.page_content = content
        self.metadata = metadata

class TestSafeContractAgent(unittest.TestCase):
    """Test the safety mechanisms of the Contract Agent."""
    
    def setUp(self):
        # Mock VectorStore
        self.mock_vectorstore = MagicMock()
        
        # Mock LLM (LangChain runnable style)
        self.mock_llm = MagicMock()
        
        # Create agent
        self.agent = SafeContractAgent(self.mock_vectorstore, self.mock_llm)
        
        # Override the chain with a mock that returns what we want
        self.agent.chain = MagicMock()

    def test_cited_answer_validation(self):
        """Test that answers with citations are marked reliable."""
        # Simulate LLM response with proper citations
        self.agent.chain.invoke.return_value = """
        D'après l'Article 12 (page 5), les dommages sont couverts.
        L'Article 13 (page 6) précise les exclusions.
        """
        
        result = self.agent.ask("Quelles sont les garanties?")
        
        self.assertTrue(result.has_reliable_source)
        self.assertGreater(result.confidence, 0.8)
        self.assertEqual(len(result.sources), 2)
        self.assertEqual(result.sources[0].page, 5)

    def test_not_found_response(self):
        """Test querying for non-existent information."""
        # Simulate LLM admitting it can't find info
        self.agent.chain.invoke.return_value = """
        Je ne trouve pas cette information dans le contrat fourni.
        """
        
        result = self.agent.ask("Quelle est la clause martienne?")
        
        self.assertFalse(result.has_reliable_source)
        self.assertLess(result.confidence, 0.2)
        self.assertIn("je ne trouve pas", result.answer.lower())

    def test_hallucination_warning(self):
        """Test uncited answer triggers warning."""
        # Simulate LLM answering without citation (hallucination risk)
        self.agent.chain.invoke.return_value = """
        La franchise est généralement de 10%.
        """
        
        result = self.agent.ask("Franchise?")
        
        self.assertFalse(result.has_reliable_source)
        self.assertLess(result.confidence, 0.5)
        self.assertTrue("⚠️" in result.answer)

    def test_uncertainty_detection(self):
        """Test answers with uncertainty words."""
        # Simulate LLM being unsure
        self.agent.chain.invoke.return_value = """
        Il semble que l'Article 4 couvre cela, mais je ne suis pas sûr.
        """
        
        result = self.agent.ask("Question floue?")
        
        # Even with "Article 4" mentioned, uncertainty words drop confidence
        self.assertLess(result.confidence, 0.9) # Should not be 0.9 (high)


if __name__ == "__main__":
    unittest.main()
