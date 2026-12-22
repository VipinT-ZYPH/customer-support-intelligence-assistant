"""Text cleaning and normalization utilities."""

import re


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTISPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_HYPHEN_BREAK_RE = re.compile(r"(\w)-\s*\n\s*(\w)")
_REPEATED_PUNCT_RE = re.compile(r"([_=*~])\1{4,}")


def clean_text(text: str) -> str:
    """Clean extracted PDF/text content while preserving paragraph structure.

    Operations:
    - Normalize line endings (CRLF/CR -> LF)
    - Strip non-printable control characters
    - Rejoin hyphenated line breaks typical of PDF extraction
    - Remove decorative horizontal rules (e.g., ``=====``, ``-----``)
    - Collapse redundant spaces and excessive blank lines
    """
    if not text:
        return ""

    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = _HYPHEN_BREAK_RE.sub(r"\1\2", cleaned)
    cleaned = _REPEATED_PUNCT_RE.sub(" ", cleaned)
    cleaned = re.sub(r"-{5,}", " ", cleaned)

    lines = [_MULTISPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def normalize_for_dedup(text: str) -> str:
    """Lowercase alphanumeric normalization used for near-duplicate checks."""
    lowered = text.lower()
    lowered = re.sub(r"[^a-z0-9\s]", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()
