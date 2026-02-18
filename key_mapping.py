"""
Hebrew ↔ English keyboard layout character mapping.

Based on the standard Israeli Hebrew keyboard layout mapped to US QWERTY.
Each key position on the physical keyboard produces a different character
depending on whether the Hebrew or English layout is active.
"""

# Maps Hebrew characters to what the same key would produce in English layout
HEBREW_TO_ENGLISH = {
    # Top row (number row - shifted symbols that differ)
    # Regular number keys are the same in both layouts
    
    # QWERTY row
    '/': 'q',
    "'": 'w',
    'ק': 'e',
    'ר': 'r',
    'א': 't',
    'ט': 'y',
    'ו': 'u',
    'ן': 'i',
    'ם': 'o',
    'פ': 'p',
    
    # Home row (ASDF row)
    'ש': 'a',
    'ד': 's',
    'ג': 'd',
    'כ': 'f',
    'ע': 'g',
    'י': 'h',
    'ח': 'j',
    'ל': 'k',
    'ך': 'l',
    'ף': ';',
    ',': "'",
    
    # Bottom row (ZXCV row)
    'ז': 'z',
    'ס': 'x',
    'ב': 'c',
    'ה': 'v',
    'נ': 'b',
    'מ': 'n',
    'צ': 'm',
    'ת': ',',
    'ץ': '.',
    '.': '/',
}

# Maps English characters to what the same key would produce in Hebrew layout
ENGLISH_TO_HEBREW = {v: k for k, v in HEBREW_TO_ENGLISH.items()}

# Shifted keys mapping (Hebrew shifted → English shifted)
HEBREW_TO_ENGLISH_SHIFTED = {
    # These are characters produced when Shift is held
    # Most number row shifted chars are the same, but some punctuation differs
}

ENGLISH_TO_HEBREW_SHIFTED = {v: k for k, v in HEBREW_TO_ENGLISH_SHIFTED.items()}


def convert_hebrew_to_english(text: str) -> str:
    """Convert text typed with Hebrew layout to what it should be in English."""
    return ''.join(HEBREW_TO_ENGLISH.get(ch, ch) for ch in text)


def convert_english_to_hebrew(text: str) -> str:
    """Convert text typed with English layout to what it should be in Hebrew."""
    return ''.join(ENGLISH_TO_HEBREW.get(ch, ch) for ch in text)


def is_hebrew_char(ch: str) -> bool:
    """Check if a character is in the Hebrew Unicode block."""
    return '\u0590' <= ch <= '\u05FF'


def is_english_char(ch: str) -> bool:
    """Check if a character is a Latin letter."""
    return ch.isascii() and ch.isalpha()


def classify_text(text: str) -> str:
    """
    Classify text as 'hebrew', 'english', or 'unknown'.
    
    Returns the language that the majority of alphabetic characters belong to.
    """
    hebrew_count = sum(1 for ch in text if is_hebrew_char(ch))
    english_count = sum(1 for ch in text if is_english_char(ch))
    
    if hebrew_count > english_count:
        return 'hebrew'
    elif english_count > hebrew_count:
        return 'english'
    else:
        return 'unknown'
