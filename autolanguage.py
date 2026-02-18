"""
AutoLanguage Switcher — Main Entry Point

A Windows system tray application that detects when you're typing in the
wrong keyboard language (Hebrew vs English) and automatically corrects
the text and switches the layout.

Detection uses an English dictionary (~30K words) for high accuracy:
- Hebrew active + keys spell a real English word  →  correct to English
- English active + text is NOT a real English word →  correct to Hebrew

Manual fallback hotkey: Ctrl+Shift+Space to force-convert the last word.

Usage:
    python autolanguage.py     (run as Administrator)
"""

import sys
import threading
import time
import keyboard as kb
from spellchecker import SpellChecker

from key_mapping import is_hebrew_char, is_english_char, classify_text
from language_detector import (
    get_current_language,
    get_keyboard_layout_hkl,
    translate_scan_code,
    find_layout_hkl,
    tracker,
)
from text_corrector import correct_word, get_actual_text
from tray_icon import TrayIcon

# ─── Configuration ────────────────────────────────────────────────────────────
TOGGLE_HOTKEY = 'ctrl+shift+l'
MANUAL_CONVERT_HOTKEY = 'ctrl+shift+space'
MIN_WORD_LENGTH = 2

WORD_BOUNDARY_KEYS = {'space', 'enter'}

IGNORE_KEYS = {
    'ctrl', 'alt', 'shift', 'alt gr', 'left windows', 'right windows',
    'caps lock', 'num lock', 'scroll lock', 'print screen',
    'insert', 'delete', 'home', 'end', 'page up', 'page down',
    'up', 'down', 'left', 'right',
    'f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12',
}

# ─── English Dictionary ──────────────────────────────────────────────────────
# Using pyspellchecker's built-in dictionary (~30K words)
_spell = SpellChecker(language='en')


def is_known_english_word(word: str) -> bool:
    """
    Check if a word is a known English word using the dictionary.
    Returns True only for real English words, not gibberish.
    """
    if not word or len(word) < 2:
        return False
    
    w = word.lower().strip()
    
    # Must be only letters (no numbers, symbols, etc.)
    if not w.isalpha():
        return False
    
    # Check against the dictionary
    return w in _spell


class AutoLanguageSwitcher:
    """Main application class that orchestrates keyboard hooking and correction."""
    
    def __init__(self):
        self.enabled = True
        self.scan_buffer = []
        self.layout_at_start = None
        self.lang_at_start = None
        self.hook_active = True
        self.tray = None
        # Keep a copy of the last completed word for manual conversion
        self._last_scan_codes = []
        self._last_lang = None
    
    # ─── Hook Management ──────────────────────────────────────────────────
    
    def suppress_hook(self):
        self.hook_active = False
    
    def restore_hook(self):
        self.scan_buffer.clear()
        self.layout_at_start = None
        self.lang_at_start = None
        self.hook_active = True
    
    # ─── Keyboard Event Handler ───────────────────────────────────────────
    
    def on_key_event(self, event: kb.KeyboardEvent):
        """Handle a keyboard event from the global hook."""
        # ALWAYS feed events to the layout tracker
        tracker.on_key_event(event.name, event.event_type)
        
        if not self.enabled or not self.hook_active:
            return
        
        if event.event_type != kb.KEY_DOWN:
            return
        
        key_name = event.name
        scan_code = event.scan_code
        
        if key_name in IGNORE_KEYS:
            return
        
        if key_name == 'backspace':
            if self.scan_buffer:
                self.scan_buffer.pop()
            return
        
        if key_name in ('escape', 'tab'):
            self.scan_buffer.clear()
            self.layout_at_start = None
            self.lang_at_start = None
            return
        
        # Word boundary: trigger check
        if key_name in WORD_BOUNDARY_KEYS:
            if len(self.scan_buffer) >= MIN_WORD_LENGTH:
                self._check_and_correct()
            else:
                self.scan_buffer.clear()
                self.layout_at_start = None
                self.lang_at_start = None
            return
        
        # Skip multi-character key names (special keys)
        if len(key_name) > 1:
            return
        
        # Record layout when first character of word is typed
        if not self.scan_buffer:
            self.layout_at_start = get_keyboard_layout_hkl()
            self.lang_at_start = get_current_language()
        
        self.scan_buffer.append(scan_code)
    
    def _check_and_correct(self):
        """Check the buffered word for language mismatch and correct if needed."""
        if not self.layout_at_start or not self.lang_at_start:
            self.scan_buffer.clear()
            return
        
        if self.lang_at_start == 'unknown':
            self.scan_buffer.clear()
            return
        
        scan_codes = list(self.scan_buffer)
        current_lang = self.lang_at_start
        
        # Save for manual conversion fallback
        self._last_scan_codes = scan_codes
        self._last_lang = current_lang
        
        # Clear buffer now
        self.scan_buffer.clear()
        self.layout_at_start = None
        self.lang_at_start = None
        
        english_hkl = find_layout_hkl('english')
        hebrew_hkl = find_layout_hkl('hebrew')
        if not english_hkl or not hebrew_hkl:
            return
        
        target_lang = None
        
        if current_lang == 'hebrew':
            # Layout is Hebrew → screen shows Hebrew characters.
            # Check: would the same keys produce a KNOWN English word?
            english_version = get_actual_text(scan_codes, english_hkl)
            if english_version and is_known_english_word(english_version):
                target_lang = 'english'
        
        elif current_lang == 'english':
            # Layout is English → screen shows English characters.
            # Check: is the English text NOT a known word, AND the Hebrew
            # version is valid Hebrew characters?
            english_text = get_actual_text(scan_codes, english_hkl)
            hebrew_version = get_actual_text(scan_codes, hebrew_hkl)
            
            if (english_text 
                and hebrew_version
                and not is_known_english_word(english_text)
                and all(is_hebrew_char(c) for c in hebrew_version)):
                target_lang = 'hebrew'
        
        if target_lang:
            threading.Thread(
                target=correct_word,
                args=(scan_codes, current_lang, target_lang,
                      self.suppress_hook, self.restore_hook),
                daemon=True,
            ).start()
    
    def _manual_convert(self):
        """
        Manual convert hotkey: force-convert the last word regardless of
        dictionary detection. Useful for names, technical terms, etc.
        """
        if not self._last_scan_codes or not self._last_lang:
            return
        
        # Toggle target: if last lang was english → hebrew, and vice versa
        target_lang = 'hebrew' if self._last_lang == 'english' else 'english'
        scan_codes = self._last_scan_codes
        current_lang = self._last_lang
        
        # Clear to avoid double-conversion
        self._last_scan_codes = []
        self._last_lang = None
        
        threading.Thread(
            target=correct_word,
            args=(scan_codes, current_lang, target_lang,
                  self.suppress_hook, self.restore_hook),
            daemon=True,
        ).start()
    
    # ─── Toggle / Exit ────────────────────────────────────────────────────
    
    def toggle(self, enabled=None):
        if enabled is None:
            self.enabled = not self.enabled
        else:
            self.enabled = enabled
        self.scan_buffer.clear()
        self.layout_at_start = None
        self.lang_at_start = None
        if self.tray:
            self.tray.set_enabled(self.enabled)
    
    def on_hotkey(self):
        self.toggle()
    
    def on_tray_toggle(self, enabled):
        self.enabled = enabled
        self.scan_buffer.clear()
    
    def exit(self):
        self.enabled = False
        self.hook_active = False
        kb.unhook_all()
        if self.tray:
            self.tray.stop()
    
    # ─── Main Run ─────────────────────────────────────────────────────────
    
    def run(self):
        print("=" * 55)
        print("  AutoLanguage Switcher")
        print("=" * 55)
        print(f"  Status:     Active")
        print(f"  Toggle:     {TOGGLE_HOTKEY.upper()}")
        print(f"  Convert:    {MANUAL_CONVERT_HOTKEY.upper()} (manual)")
        print(f"  Dictionary: pyspellchecker English loaded")
        print(f"  Tray:       Right-click for menu")
        print("=" * 55)
        
        from language_detector import get_all_keyboard_layouts, _classify_hkl
        layouts = get_all_keyboard_layouts()
        print(f"\n  Layouts: {', '.join(_classify_hkl(h).title() for h in layouts)}")
        print(f"  Current: {get_current_language()}")
        print()
        
        # Register hooks and hotkeys
        kb.hook(self.on_key_event)
        kb.add_hotkey(TOGGLE_HOTKEY, self.on_hotkey)
        kb.add_hotkey(MANUAL_CONVERT_HOTKEY, self._manual_convert)
        
        # Run tray icon (blocks)
        self.tray = TrayIcon(
            on_toggle=self.on_tray_toggle,
            on_exit=self.exit,
        )
        
        try:
            self.tray.run()
        except KeyboardInterrupt:
            self.exit()


def main():
    app = AutoLanguageSwitcher()
    app.run()


if __name__ == '__main__':
    main()
