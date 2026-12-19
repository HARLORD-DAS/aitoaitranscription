import hashlib
import hmac


def sign_a2a_message(secret: str, timestamp: str, message_id: str, correlation_id: str) -> str:
    """Create HMAC-SHA256 signature for A2A request authentication."""
    canonical = f"{timestamp}.{message_id}.{correlation_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()


def verify_a2a_signature(
    secret: str,
    provided_signature: str,
    timestamp: str,
    message_id: str,
    correlation_id: str,
) -> bool:
    if not provided_signature:
        return False
    expected = sign_a2a_message(secret, timestamp, message_id, correlation_id)
    return hmac.compare_digest(expected, provided_signature)
