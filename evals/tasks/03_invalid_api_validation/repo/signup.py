def validate_signup(payload):
    """Validate a signup payload. Returns (is_valid, error_message)."""
    email = payload.get("email", "")
    age = payload.get("age", 0)
    if "@" not in email:
        return False, "invalid email"
    return True, None
