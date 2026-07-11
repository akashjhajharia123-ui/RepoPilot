def format_display_name(first_name, last_name, nickname=None):
    """Build a display name, preferring nickname if provided."""
    return nickname.strip().title()
