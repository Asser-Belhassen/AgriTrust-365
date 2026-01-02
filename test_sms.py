"""
Script de test pour le système SMS AgriTrust 365
Usage: python test_sms.py
"""
import sys
sys.path.insert(0, 'web')

from utils.notifications import (
    send_sms_notification,
    notify_claim_approved,
    notify_expert_visit,
    notify_payment_sent,
    get_sms_logs
)

print("=" * 50)
print("🧪 TEST DU SYSTÈME SMS AgriTrust 365")
print("=" * 50)

# Test 1: SMS simple
print("\n📱 Test 1: SMS simple")
result = send_sms_notification("+21612345678", "Test: Votre sinistre a été enregistré avec succès.")
print(f"   Résultat: {'✅ Succès' if result else '❌ Échec'}")

# Test 2: Notification d'approbation
print("\n📱 Test 2: Notification d'approbation")
result = notify_claim_approved("+21698765432", "FARM_123456")
print(f"   Résultat: {'✅ Succès' if result else '❌ Échec'}")

# Test 3: Visite d'expert
print("\n📱 Test 3: Notification visite expert")
result = notify_expert_visit("+21655555555", "FARM_789", "15/01/2026")
print(f"   Résultat: {'✅ Succès' if result else '❌ Échec'}")

# Test 4: Paiement envoyé
print("\n📱 Test 4: Notification de paiement")
result = notify_payment_sent("+21699999999", "FARM_456", 7500.50)
print(f"   Résultat: {'✅ Succès' if result else '❌ Échec'}")

# Afficher les logs
print("\n" + "=" * 50)
print("📋 LOGS SMS RÉCENTS:")
print("=" * 50)
logs = get_sms_logs(limit=5)
for log in logs:
    print(f"  [{log.get('timestamp', '')[:19]}] {log.get('recipient')} - {log.get('type')} - {'✅' if log.get('success') else '❌'}")

print("\n" + "=" * 50)
print("ℹ️  Mode actuel: MOCK (Twilio non configuré)")
print("    Pour activer Twilio, ajoutez dans .env:")
print("    TWILIO_ACCOUNT_SID=...")
print("    TWILIO_AUTH_TOKEN=...")
print("    TWILIO_PHONE_NUMBER=+1...")
print("=" * 50)
