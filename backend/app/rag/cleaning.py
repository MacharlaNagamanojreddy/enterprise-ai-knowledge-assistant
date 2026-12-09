"""Text normalisation applied before chunking."""

import re
import unicodedata

_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_LINE_WRAP = re.compile(r"(?<!\n)\n(?!\n)")
_SPACES = re.compile(r"[ \t\f\v ]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


def clean_text(text: str) -> str:
    """Normalise unicode and whitespace while keeping paragraph breaks.

    - NFKC folds ligatures (ﬁ -> fi) and full-width forms that PDFs often contain.
    - Words hyphenated across a line break are re-joined.
    - Single newlines (hard line wraps) become spaces; blank lines stay paragraph breaks.
    """
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c)[0] != "C")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = _BLANK_LINES.sub("\n\n", text)
    text = _LINE_WRAP.sub(" ", text)
    text = _SPACES.sub(" ", text)
    paragraphs = (p.strip() for p in text.split("\n\n"))
    return "\n\n".join(p for p in paragraphs if p)
