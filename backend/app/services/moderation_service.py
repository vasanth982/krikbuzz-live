import re
from typing import Tuple

from app.core.config import get_settings

# Deterministic local blocklist covering abusive terms, slurs, harassment, and threats.
_ABUSIVE_PATTERNS = [
    r"\bf+u+c+k+\w*\b",
    r"\bs+h+i+t+\w*\b",
    r"\bb+i+t+c+h+\w*\b",
    r"\ba+s+s+h+o+l+e+\w*\b",
    r"\bb+a+s+t+a+r+d+\w*\b",
    r"\bd+i+c+k+h+e+a+d+\b",
    r"\bc+u+n+t+\w*\b",
    r"\bm+o+t+h+e+r+f+u+c+k+\w*\b",
    r"\bidiot\b",
    r"\bmoron\b",
    r"\bkill\s+yourself\b",
    r"\bkys\b",
    r"\bi\s+will\s+kill\s+you\b",
    r"\bhate\s+you\s+all\b",
    r"\bscam\s+link\b",
    r"\bfree\s+crypto\b",
    r"\bbuy\s+followers\b",
    r"\bn+i+g+g+\w*\b",
    r"\bf+a+g+g+o+t+\w*\b",
    r"\br+e+t+a+r+d+\w*\b",
]
_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in _ABUSIVE_PATTERNS]
_URL_SPAM_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_REPEAT_CHARS_RE = re.compile(r"(.)\1{9,}")


def moderate_locally(text: str) -> Tuple[bool, str]:
    """
    Returns (is_allowed, reason).
    Deterministic fallback moderation when Gemini is not configured or unavailable.
    """
    cleaned = text.strip()
    if not cleaned:
        return False, "Message cannot be empty."

    for pattern in _COMPILED_PATTERNS:
        if pattern.search(cleaned):
            return False, "Message blocked: abusive, harassing, or inappropriate language detected."

    if _REPEAT_CHARS_RE.search(cleaned):
        return False, "Message blocked: excessive repeated characters detected."

    if len(_URL_SPAM_RE.findall(cleaned)) >= 2:
        return False, "Message blocked: multiple external links are not allowed."

    return True, "approved"


async def moderate_message(text: str) -> Tuple[bool, str, str]:
    """
    Moderate chat text using Gemini if configured, else deterministic local rules.
    Always runs local safety check first so obvious abuse is caught fast even if AI fails.
    Returns (is_allowed, reason, provider).
    """
    local_ok, local_reason = moderate_locally(text)
    if not local_ok:
        return False, local_reason, "local"

    settings = get_settings()
    if not settings.is_gemini_configured:
        return True, "approved", "local"

    try:
        from app.services.ai_service import _call_gemini_text

        prompt = (
            "You are a strict sports chat moderator for a family-friendly live cricket platform.\n"
            "Classify the following fan message as ALLOW or BLOCK.\n"
            "BLOCK if it contains hate speech, slurs, profanity, harassment, threats, explicit content, "
            "scam links, or severe spam. ALLOW normal cricket banter, cheering, and match discussion.\n"
            "Respond strictly in the format:\n"
            "ALLOW\n"
            "or\n"
            "BLOCK: <short one-line reason>\n\n"
            f"MESSAGE: {text}"
        )
        raw = await _call_gemini_text(prompt, timeout_seconds=4.0)
        if not raw:
            return True, "approved", "local"
        upper = raw.strip().upper()
        if upper.startswith("BLOCK"):
            reason = raw.split(":", 1)[1].strip() if ":" in raw else "Inappropriate content detected by AI moderator."
            return False, f"Message blocked: {reason}", "gemini"
        return True, "approved", "gemini"
    except Exception:
        return True, "approved", "local"

