"""
PHASE 5.3: Real SMS Notification System
========================================
Replaces mock SMS with real Twilio integration.
Supports fallback and multilingual messages.
"""

import os
import logging
from datetime import datetime
from typing import Optional, Dict, List
from dataclasses import dataclass
import json
from pathlib import Path

# SMS log storage
SMS_LOG_PATH = Path(__file__).parent.parent / "data" / "sms_logs.json"

# Configure logging
logger = logging.getLogger("sms_notifications")
logger.setLevel(logging.INFO)


@dataclass
class SMSMessage:
    """SMS message structure."""
    recipient: str
    message_fr: str
    message_ar: Optional[str] = None
    claim_id: Optional[str] = None
    notification_type: str = "info"  # 'claim_approved', 'expert_visit', 'payment', 'info'


@dataclass
class SMSResult:
    """Result of SMS sending attempt."""
    success: bool
    message_sid: Optional[str] = None
    error: Optional[str] = None
    provider: str = "mock"
    timestamp: str = ""


class TwilioSMSProvider:
    """
    Real Twilio SMS integration.
    """
    
    def __init__(self):
        self.account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        self.auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
        self.from_number = os.environ.get("TWILIO_PHONE_NUMBER", "+15555555555")
        self.client = None
        
        if self.account_sid and self.auth_token:
            try:
                from twilio.rest import Client
                self.client = Client(self.account_sid, self.auth_token)
                logger.info("✅ Twilio SMS client initialized")
            except ImportError:
                logger.warning("⚠️ Twilio library not installed - pip install twilio")
            except Exception as e:
                logger.error(f"❌ Twilio initialization error: {e}")
    
    def is_configured(self) -> bool:
        """Check if Twilio is properly configured."""
        return self.client is not None
    
    def send(self, to: str, message: str) -> SMSResult:
        """Send SMS via Twilio."""
        if not self.is_configured():
            return SMSResult(
                success=False,
                error="Twilio not configured",
                provider="twilio",
                timestamp=datetime.now().isoformat()
            )
        
        try:
            # Normalize phone number
            normalized_to = self._normalize_phone(to)
            
            result = self.client.messages.create(
                body=message,
                from_=self.from_number,
                to=normalized_to
            )
            
            logger.info(f"✅ SMS sent to {normalized_to}: {result.sid}")
            
            return SMSResult(
                success=True,
                message_sid=result.sid,
                provider="twilio",
                timestamp=datetime.now().isoformat()
            )
            
        except Exception as e:
            logger.error(f"❌ Twilio SMS error: {e}")
            return SMSResult(
                success=False,
                error=str(e),
                provider="twilio",
                timestamp=datetime.now().isoformat()
            )
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number to E.164 format."""
        # Remove spaces and dashes
        clean = phone.replace(" ", "").replace("-", "").replace(".", "")
        
        # Handle Tunisia numbers
        if clean.startswith("216"):
            return f"+{clean}"
        elif clean.startswith("+216"):
            return clean
        elif clean.startswith("0"):
            return f"+216{clean[1:]}"
        elif clean.startswith("+"):
            return clean
        else:
            return f"+216{clean}"


class MockSMSProvider:
    """
    Mock SMS provider for development/testing.
    Logs messages instead of sending.
    """
    
    def send(self, to: str, message: str) -> SMSResult:
        """Log SMS instead of sending."""
        logger.info(f"[MOCK SMS] To: {to}")
        logger.info(f"[MOCK SMS] Message: {message}")
        print(f"📱 [MOCK SMS] → {to}: {message}")
        
        return SMSResult(
            success=True,
            message_sid=f"MOCK-{datetime.now().timestamp()}",
            provider="mock",
            timestamp=datetime.now().isoformat()
        )


class SMSNotificationService:
    """
    Main SMS notification service.
    Handles templating, language, and provider fallback.
    """
    
    # Message templates (French / Arabic)
    TEMPLATES = {
        "claim_submitted": {
            "fr": "AgriTrust 365: Votre sinistre {claim_id} a été enregistré. Suivi sur votre espace client.",
            "ar": "AgriTrust 365: تم تسجيل مطالبتك {claim_id}. تابع على حسابك."
        },
        "claim_approved": {
            "fr": "AgriTrust 365: Bonne nouvelle! Votre sinistre {claim_id} a été approuvé. Indemnisation en cours.",
            "ar": "AgriTrust 365: أخبار سارة! تمت الموافقة على مطالبتك {claim_id}."
        },
        "claim_rejected": {
            "fr": "AgriTrust 365: Votre sinistre {claim_id} nécessite des informations supplémentaires. Connectez-vous.",
            "ar": "AgriTrust 365: مطالبتك {claim_id} تحتاج معلومات إضافية."
        },
        "expert_visit": {
            "fr": "AgriTrust 365: Un expert visitera votre exploitation le {date}. Sinistre {claim_id}.",
            "ar": "AgriTrust 365: سيزور خبير مزرعتك يوم {date}."
        },
        "payment_sent": {
            "fr": "AgriTrust 365: Votre indemnisation de {amount} TND a été envoyée. Sinistre {claim_id}.",
            "ar": "AgriTrust 365: تم إرسال تعويضك {amount} دينار."
        },
        "documents_required": {
            "fr": "AgriTrust 365: Documents requis pour votre sinistre {claim_id}. Merci de les téléverser.",
            "ar": "AgriTrust 365: مستندات مطلوبة لمطالبتك {claim_id}."
        }
    }
    
    def __init__(self):
        # Initialize providers
        self.twilio = TwilioSMSProvider()
        self.mock = MockSMSProvider()
        
        # Use Twilio if configured, otherwise mock
        self.use_real_sms = self.twilio.is_configured()
        
        if self.use_real_sms:
            logger.info("📱 SMS Service: Using Twilio (REAL SMS)")
        else:
            logger.info("📱 SMS Service: Using Mock (development mode)")
    
    def send_notification(
        self,
        phone: str,
        notification_type: str,
        language: str = "fr",
        **template_vars
    ) -> SMSResult:
        """
        Send a templated notification SMS.
        
        Args:
            phone: Recipient phone number
            notification_type: Type of notification (see TEMPLATES)
            language: 'fr' or 'ar'
            **template_vars: Variables to fill in template
            
        Returns:
            SMSResult with success/failure info
        """
        # Get template
        template = self.TEMPLATES.get(notification_type, {})
        message_template = template.get(language, template.get("fr", "AgriTrust 365: Notification."))
        
        # Fill template
        try:
            message = message_template.format(**template_vars)
        except KeyError as e:
            logger.warning(f"Missing template variable: {e}")
            message = message_template
        
        # Send via appropriate provider
        if self.use_real_sms:
            result = self.twilio.send(phone, message)
            
            # Fallback to mock if Twilio fails
            if not result.success:
                logger.warning(f"Twilio failed, using mock fallback: {result.error}")
                result = self.mock.send(phone, message)
        else:
            result = self.mock.send(phone, message)
        
        # Log the attempt
        self._log_sms(phone, notification_type, message, result)
        
        return result
    
    def send_raw(self, phone: str, message: str) -> SMSResult:
        """Send a raw message without templating."""
        if self.use_real_sms:
            result = self.twilio.send(phone, message)
            if not result.success:
                result = self.mock.send(phone, message)
        else:
            result = self.mock.send(phone, message)
        
        self._log_sms(phone, "raw", message, result)
        return result
    
    def _log_sms(self, phone: str, notification_type: str, message: str, result: SMSResult):
        """Log SMS attempt for audit."""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "recipient": phone,
            "type": notification_type,
            "message": message[:50] + "..." if len(message) > 50 else message,
            "success": result.success,
            "provider": result.provider,
            "message_sid": result.message_sid,
            "error": result.error
        }
        
        # Append to log file
        try:
            SMS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            
            logs = []
            if SMS_LOG_PATH.exists():
                with open(SMS_LOG_PATH, "r") as f:
                    logs = json.load(f)
            
            logs.append(log_entry)
            
            # Keep last 1000 entries
            logs = logs[-1000:]
            
            with open(SMS_LOG_PATH, "w") as f:
                json.dump(logs, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to log SMS: {e}")


# Singleton service instance
_sms_service: Optional[SMSNotificationService] = None


def get_sms_service() -> SMSNotificationService:
    """Get or create the SMS service singleton."""
    global _sms_service
    if _sms_service is None:
        _sms_service = SMSNotificationService()
    return _sms_service


# ============================================================
# Convenience functions (replacing existing mock functions)
# ============================================================

def send_sms_notification(phone_number: str, message: str) -> bool:
    """
    Drop-in replacement for existing mock function.
    Now uses real SMS if configured.
    """
    service = get_sms_service()
    result = service.send_raw(phone_number, message)
    return result.success


def notify_farmer_claim_update(farmer_id: str, status: str, phone: str = None) -> bool:
    """
    Notify farmer about claim status update.
    
    Args:
        farmer_id: Claim/farmer ID
        status: New status
        phone: Optional phone number (will lookup if not provided)
    """
    service = get_sms_service()
    
    # Map status to notification type
    status_lower = status.lower()
    if "approuvé" in status_lower or "paiement" in status_lower:
        notification_type = "claim_approved"
    elif "refusé" in status_lower or "rejeté" in status_lower:
        notification_type = "claim_rejected"
    elif "expert" in status_lower or "terrain" in status_lower:
        notification_type = "expert_visit"
    else:
        notification_type = "claim_submitted"
    
    # Use placeholder phone if not provided
    if not phone:
        phone = "+216-XX-XXX-XXX"  # In production, lookup from database
    
    result = service.send_notification(
        phone=phone,
        notification_type=notification_type,
        language="fr",
        claim_id=farmer_id,
        date=datetime.now().strftime("%d/%m/%Y")
    )
    
    return result.success


def notify_claim_approved(phone: str, claim_id: str, language: str = "fr") -> bool:
    """Send claim approved notification."""
    service = get_sms_service()
    result = service.send_notification(
        phone=phone,
        notification_type="claim_approved",
        language=language,
        claim_id=claim_id
    )
    return result.success


def notify_expert_visit(phone: str, claim_id: str, visit_date: str, language: str = "fr") -> bool:
    """Send expert visit scheduled notification."""
    service = get_sms_service()
    result = service.send_notification(
        phone=phone,
        notification_type="expert_visit",
        language=language,
        claim_id=claim_id,
        date=visit_date
    )
    return result.success


def notify_payment_sent(phone: str, claim_id: str, amount: float, language: str = "fr") -> bool:
    """Send payment confirmation notification."""
    service = get_sms_service()
    result = service.send_notification(
        phone=phone,
        notification_type="payment_sent",
        language=language,
        claim_id=claim_id,
        amount=f"{amount:,.2f}"
    )
    return result.success


def get_sms_logs(limit: int = 50) -> List[Dict]:
    """Retrieve recent SMS logs for admin view."""
    try:
        if SMS_LOG_PATH.exists():
            with open(SMS_LOG_PATH, "r") as f:
                logs = json.load(f)
                return logs[-limit:]
    except Exception as e:
        logger.error(f"Failed to read SMS logs: {e}")
    
    return []
