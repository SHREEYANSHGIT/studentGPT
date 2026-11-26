import re
import unicodedata

# Patterns indicative of prompt-injection attempts inside untrusted documents
_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions?"),
    re.compile(r"(?i)disregard\s+(all\s+)?(previous|prior|system)\s+(instructions?|prompts?)"),
    re.compile(r"(?i)you\s+are\s+now\s+(in\s+)?developer\s+mode"),
    re.compile(r"(?i)system\s*prompt\s*override"),
    re.compile(r"(?i)<\s*/?\s*system\s*>"),
]


def neutralize_prompt_injections(text: str) -> str:
    """
    Neutralizes common prompt-injection phrases found inside untrusted student files
    by tagging them as inert text rather than deleting genuine content unexpectedly.
    """
    cleaned = text
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[REDACTED_DIRECTIVE]", cleaned)
    return cleaned


def clean_text(raw_text: str) -> str:
    """
    Normalizes Unicode, strips control characters, collapses excessive whitespace,
    and neutralizes prompt-injection directives while keeping structure readable.
    """
    if not raw_text:
        return ""

    # Normalize Unicode compatibility characters (e.g. ligatures, fancy quotes)
    text = unicodedata.normalize("NFKC", raw_text)

    # Remove null bytes and non-printable control chars (keep newline and tab)
    text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\r\t")

    # Normalize Windows/Mac line endings to \n
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Replace tabs and multiple spaces with a single space per line
    lines = []
    for line in text.split("\n"):
        normalized_line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(normalized_line)

    text = "\n".join(lines)

    # Collapse 3+ consecutive blank lines into 2 newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Apply prompt-injection neutralization
    text = neutralize_prompt_injections(text)

    return text.strip()
