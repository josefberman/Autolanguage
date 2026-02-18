"""
Text correction module — clipboard-based for speed.

Uses clipboard paste instead of character-by-character typing,
making corrections nearly instant so the user's ongoing typing
doesn't get mixed in.

Flow:
1. Backspace to remove the trailing space
2. Ctrl+Shift+Left to select the entire mistyped word
3. Put corrected text + space on clipboard
4. Ctrl+V to paste (instant!)
"""

import subprocess
import time
import keyboard as kb
from key_mapping import is_hebrew_char, is_english_char
from language_detector import (
    get_current_language,
    set_keyboard_layout_to,
    translate_scan_code,
    find_layout_hkl,
)


def set_clipboard(text: str):
    """Set text to clipboard using Windows clip.exe (safe, no ctypes crashes)."""
    try:
        process = subprocess.Popen(
            ['clip.exe'],
            stdin=subprocess.PIPE,
            shell=False,
        )
        # clip.exe expects UTF-16-LE on Windows
        process.communicate(input=text.encode('utf-16-le'))
    except Exception:
        pass


# ─── Text Translation ────────────────────────────────────────────────────────

def get_actual_text(scan_codes: list, hkl: int) -> str:
    """Get the actual text that was displayed on screen for the given scan codes and layout."""
    chars = []
    for sc in scan_codes:
        ch = translate_scan_code(sc, hkl)
        if ch:
            chars.append(ch)
    return ''.join(chars)


def get_target_text(scan_codes: list, target_lang: str) -> str:
    """Get what the text WOULD be in the target language layout."""
    target_hkl = find_layout_hkl(target_lang)
    if not target_hkl:
        return ''
    return get_actual_text(scan_codes, target_hkl)


# ─── Correction ──────────────────────────────────────────────────────────────

def correct_word(
    scan_codes: list,
    current_lang: str,
    target_lang: str,
    suppress_hook=None,
    restore_hook=None,
):
    """
    Correct a mistyped word using clipboard for near-instant replacement.
    
    Uses: Backspace → Ctrl+Shift+Left (select word) → Ctrl+V (paste correction)
    Total visible time: ~100ms instead of seconds.
    """
    if not scan_codes or len(scan_codes) < 2:
        return
    
    # Get the corrected text before starting
    target_text = get_target_text(scan_codes, target_lang)
    if not target_text:
        return
    
    if suppress_hook:
        suppress_hook()
    
    try:
        # Small delay to let the space keystroke finish
        time.sleep(0.05)
        
        # 1. Remove the trailing space
        kb.press_and_release('backspace')
        time.sleep(0.03)
        
        # 2. Select the entire mistyped word
        kb.press_and_release('ctrl+shift+left')
        time.sleep(0.03)
        
        # 3. Switch the keyboard layout
        set_keyboard_layout_to(target_lang)
        time.sleep(0.05)
        
        # 4. Put corrected text + trailing space on clipboard and paste
        set_clipboard(target_text + ' ')
        time.sleep(0.03)
        
        kb.press_and_release('ctrl+v')
        time.sleep(0.05)
        
    finally:
        if restore_hook:
            time.sleep(0.05)
            restore_hook()
