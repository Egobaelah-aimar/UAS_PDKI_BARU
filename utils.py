import re
from flask import escape

def validate_username(username):
    return bool(re.match(r'^[a-zA-Z0-9_]{3,20}$', username))

def validate_amount(amount):
    try:
        val = float(amount)
        return val > 0 and round(val, 2) == val
    except ValueError:
        return False

def sanitize_text(text):
    return escape(text) if text else ''