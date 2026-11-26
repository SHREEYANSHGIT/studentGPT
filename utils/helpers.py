import hashlib
from datetime import datetime
from typing import Any, Dict

def compute_file_hash(file_bytes: bytes) -> str:
    """Computes SHA-256 hash of file content to detect duplicates."""
    hasher = hashlib.sha256()
    hasher.update(file_bytes)
    return hasher.hexdigest()

def get_current_timestamp() -> str:
    """Returns ISO formatted current timestamp."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def sanitize_text(text: str) -> str:
    """Basic text sanitization for safety and clean display."""
    if not text:
        return ""
    # Remove null bytes or unusual control characters except standard whitespace
    return "".join(ch for ch in text if ch.isprintable() or ch in "\n\r\t")
