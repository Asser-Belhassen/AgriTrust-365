"""
Test script for Intent Classification and Orchestration
Run this to verify the intent classifier works correctly
"""

import sys
from pathlib import Path

# Add parent directory to path
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.append(str(Path(__file__).parent))

from ai.orchestrator import IntentClassifier, ChatOrchestrator


def test_intent_classifier():
    """Test the intent classifier with various messages"""
    
    classifier = IntentClassifier()
    
    test_cases = [
        # Greetings
        ("bonjour", "greeting"),
        ("salut", "greeting"),
        ("hello", "greeting"),
        ("hi", "greeting"),
        ("bonsoir", "greeting"),
        ("ça va", "greeting"),
        
        # Contract
        ("je veux voir mon contrat", "contract"),
        ("quelles sont les clauses de résiliation", "contract"),
        ("comment signer le contrat", "contract"),
        ("franchise dans le contrat", "contract"),
        ("durée du contrat", "contract"),
        
        # Claim
        ("je veux déclarer un sinistre", "claim"),
        ("comment obtenir un remboursement", "claim"),
        ("indemnisation pour la grêle", "claim"),
        ("ma culture a été détruite", "claim"),
        ("déclaration de dommage", "claim"),
        
        # Fraud
        ("détection de fraude", "fraud"),
        ("ce sinistre est suspect", "fraud"),
        ("comment vérifier l'authenticité", "fraud"),
        ("faux document", "fraud"),
        
        # Unknown
        ("quelle heure est-il", "unknown"),
        ("météo demain", "unknown"),
        ("asdfghjkl", "unknown"),
    ]
    
    print("=" * 60)
    print("INTENT CLASSIFIER TEST")
    print("=" * 60)
    
    passed = 0
    failed = 0
    
    for message, expected_intent in test_cases:
        detected_intent = classifier.classify(message)
        status = "✅ PASS" if detected_intent == expected_intent else "❌ FAIL"
        
        if detected_intent == expected_intent:
            passed += 1
        else:
            failed += 1
        
        print(f"{status} | Message: '{message}'")
        print(f"       Expected: {expected_intent}, Got: {detected_intent}")
        print()
    
    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed out of {len(test_cases)} tests")
    print("=" * 60)
    
    return failed == 0


def test_orchestrator_greetings():
    """Test that orchestrator handles greetings without calling agents"""
    
    orchestrator = ChatOrchestrator()
    
    print("\n" + "=" * 60)
    print("ORCHESTRATOR GREETING TEST")
    print("=" * 60)
    
    greetings = ["bonjour", "salut", "hello", "hi"]
    
    for greeting in greetings:
        print(f"\nInput: '{greeting}'")
        response = orchestrator.process_message(greeting)
        print(f"\nResponse:\n{response}")
        print("-" * 60)
        
        # Verify response doesn't mention missing contracts
        assert "contrat" not in response.lower() or "analyse de contrats" in response.lower(), \
            "Greeting response should not mention missing contracts"
        assert "AgriTrust 365" in response, "Response should introduce AgriTrust 365"
    
    print("\n✅ All greeting tests passed!")


def test_orchestrator_contract_without_upload():
    """Test that orchestrator asks for upload when contract question is asked without upload"""
    
    orchestrator = ChatOrchestrator()
    
    print("\n" + "=" * 60)
    print("ORCHESTRATOR CONTRACT (NO UPLOAD) TEST")
    print("=" * 60)
    
    contract_questions = [
        "quelles sont les clauses de mon contrat",
        "je veux voir mon contrat",
        "résiliation du contrat"
    ]
    
    for question in contract_questions:
        print(f"\nInput: '{question}'")
        response = orchestrator.process_message(question)
        print(f"Response:\n{response}")
        print("-" * 60)
        
        # Verify response asks for upload
        assert "upload" in response.lower() or "charger" in response.lower() or "pdf" in response.lower(), \
            "Response should ask user to upload a contract"
    
    print("\n✅ All contract (no upload) tests passed!")


if __name__ == "__main__":
    print("\n🧪 RUNNING AGRITRUST 365 ORCHESTRATOR TESTS\n")
    
    # Test 1: Intent Classifier
    classifier_passed = test_intent_classifier()
    
    # Test 2: Orchestrator Greetings
    try:
        test_orchestrator_greetings()
        greeting_passed = True
    except AssertionError as e:
        print(f"\n❌ Greeting test failed: {e}")
        greeting_passed = False
    
    # Test 3: Orchestrator Contract (no upload)
    try:
        test_orchestrator_contract_without_upload()
        contract_passed = True
    except AssertionError as e:
        print(f"\n❌ Contract test failed: {e}")
        contract_passed = False
    
    # Summary
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)
    print(f"Intent Classifier: {'✅ PASSED' if classifier_passed else '❌ FAILED'}")
    print(f"Greeting Handling: {'✅ PASSED' if greeting_passed else '❌ FAILED'}")
    print(f"Contract (No Upload): {'✅ PASSED' if contract_passed else '❌ FAILED'}")
    print("=" * 60)
    
    if classifier_passed and greeting_passed and contract_passed:
        print("\n🎉 ALL TESTS PASSED! The orchestrator is working correctly.\n")
        sys.exit(0)
    else:
        print("\n⚠️ SOME TESTS FAILED. Please review the output above.\n")
        sys.exit(1)
