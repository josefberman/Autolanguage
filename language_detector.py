"""
Detect the active Windows keyboard layout and translate scan codes to actual characters.

Uses two strategies for layout detection:
1. Internal tracking of Alt+Shift layout toggle events (primary, reliable)
2. Win32 API GetKeyboardLayout as fallback (may fail in admin context)
"""

import ctypes
from ctypes import wintypes
import time

# ─── Win32 API Setup (proper 64-bit types) ────────────────────────────────────

user32 = ctypes.WinDLL('user32', use_last_error=True)

# GetForegroundWindow() -> HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetForegroundWindow.argtypes = []

# GetWindowThreadProcessId(HWND, LPDWORD) -> DWORD
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]

# GetKeyboardLayout(DWORD) -> HKL
user32.GetKeyboardLayout.restype = ctypes.c_void_p
user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]

# MapVirtualKeyExW(UINT, UINT, HKL) -> UINT
user32.MapVirtualKeyExW.restype = wintypes.UINT
user32.MapVirtualKeyExW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p]

# ToUnicodeEx
user32.ToUnicodeEx.restype = ctypes.c_int
user32.ToUnicodeEx.argtypes = [
    wintypes.UINT, wintypes.UINT,
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_wchar_p, ctypes.c_int,
    wintypes.UINT, ctypes.c_void_p,
]

# GetKeyboardLayoutList
user32.GetKeyboardLayoutList.restype = ctypes.c_int
user32.GetKeyboardLayoutList.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]

# MAPVK constants
MAPVK_VSC_TO_VK = 1


# ─── Layout Enumeration ──────────────────────────────────────────────────────

def get_all_keyboard_layouts():
    """Get all installed keyboard layouts as a list of HKL values."""
    count = user32.GetKeyboardLayoutList(0, None)
    if count == 0:
        return []
    hkls = (ctypes.c_void_p * count)()
    user32.GetKeyboardLayoutList(count, hkls)
    return list(hkls)


def _classify_hkl(hkl):
    """Classify an HKL as 'english', 'hebrew', or 'other'."""
    if not hkl:
        return 'other'
    lang_id = hkl & 0xFFFF
    primary = lang_id & 0x3FF
    if primary == 0x09:
        return 'english'
    elif primary == 0x0D:
        return 'hebrew'
    return 'other'


def find_layout_hkl(language: str) -> int:
    """Find the HKL for a specific language from installed layouts."""
    for hkl in get_all_keyboard_layouts():
        if _classify_hkl(hkl) == language:
            return hkl
    return 0


# Cache the HKLs at import time
_ENGLISH_HKL = find_layout_hkl('english')
_HEBREW_HKL = find_layout_hkl('hebrew')

# Build ordered list of layout languages for Alt+Shift toggle tracking
_LAYOUT_ORDER = []
for hkl in get_all_keyboard_layouts():
    lang = _classify_hkl(hkl)
    if lang in ('english', 'hebrew'):
        _LAYOUT_ORDER.append(lang)


# ─── Internal Layout Tracker ─────────────────────────────────────────────────

class LayoutTracker:
    """
    Tracks the current keyboard layout by monitoring Alt+Shift toggle events.
    
    This is more reliable than the Win32 API when running as admin,
    because GetKeyboardLayout can fail across UIPI boundaries.
    """
    
    def __init__(self):
        self._current_index = 0  # Index into _LAYOUT_ORDER
        self._alt_pressed = False
        
        # Try to detect initial layout from API
        self._detect_initial_layout()
    
    def _detect_initial_layout(self):
        """Try to detect the initial layout using the Win32 API."""
        hkl = None
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            tid = user32.GetWindowThreadProcessId(hwnd, None)
            if tid:
                hkl = user32.GetKeyboardLayout(tid)
        if not hkl:
            hkl = user32.GetKeyboardLayout(0)
        
        if hkl:
            lang = _classify_hkl(hkl)
            if lang in _LAYOUT_ORDER:
                self._current_index = _LAYOUT_ORDER.index(lang)
    
    @property
    def current_language(self) -> str:
        """Get the currently tracked language."""
        if _LAYOUT_ORDER:
            return _LAYOUT_ORDER[self._current_index % len(_LAYOUT_ORDER)]
        return 'unknown'
    
    @property
    def current_hkl(self) -> int:
        """Get the HKL for the current tracked language."""
        lang = self.current_language
        if lang == 'english':
            return _ENGLISH_HKL
        elif lang == 'hebrew':
            return _HEBREW_HKL
        return 0
    
    def on_key_event(self, key_name: str, event_type: str):
        """
        Process a key event and detect layout switches.
        
        Call this for every keyboard event (both down and up).
        Detects Alt+Shift toggle pattern.
        """
        if event_type == 'down':
            if key_name == 'alt':
                self._alt_pressed = True
            elif key_name == 'shift' and self._alt_pressed:
                # Alt+Shift detected — toggle layout
                self._toggle()
                self._alt_pressed = False
        elif event_type == 'up':
            if key_name == 'alt' or key_name == 'alt gr':
                self._alt_pressed = False
    
    def _toggle(self):
        """Move to the next layout in the installed layout order."""
        if _LAYOUT_ORDER:
            self._current_index = (self._current_index + 1) % len(_LAYOUT_ORDER)
    
    def force_set(self, language: str):
        """Manually set the current layout (e.g., after programmatic switch)."""
        if language in _LAYOUT_ORDER:
            self._current_index = _LAYOUT_ORDER.index(language)


# Global tracker instance
tracker = LayoutTracker()


# ─── Public API ───────────────────────────────────────────────────────────────

def get_current_language() -> str:
    """Get the current keyboard language using the internal tracker."""
    return tracker.current_language


def get_keyboard_layout_hkl() -> int:
    """Get the HKL for the current tracked language."""
    return tracker.current_hkl


def translate_scan_code(scan_code: int, hkl: int = None, shift: bool = False) -> str:
    """
    Translate a scan code to the actual Unicode character using ToUnicodeEx.
    """
    if hkl is None:
        hkl = get_keyboard_layout_hkl()
    
    if not hkl:
        return ''
    
    vk = user32.MapVirtualKeyExW(scan_code, MAPVK_VSC_TO_VK, hkl)
    if vk == 0:
        return ''
    
    keyboard_state = (ctypes.c_ubyte * 256)()
    if shift:
        keyboard_state[0x10] = 0x80
    
    buf = ctypes.create_unicode_buffer(5)
    result = user32.ToUnicodeEx(vk, scan_code, keyboard_state, buf, 5, 0, hkl)
    
    if result > 0:
        return buf.value[:result]
    return ''


def switch_keyboard_layout():
    """Switch the keyboard layout by simulating Alt+Shift."""
    import keyboard as kb
    kb.press('alt')
    kb.press_and_release('shift')
    kb.release('alt')
    # Don't update tracker here — the hook will see the Alt+Shift events


def set_keyboard_layout_to(language: str):
    """
    Switch keyboard layout to the specified language.
    """
    current = get_current_language()
    if current == language:
        return
    
    for _ in range(len(_LAYOUT_ORDER)):
        switch_keyboard_layout()
        time.sleep(0.1)
        # Manually update tracker since our own simulated keys
        # may not go through the hook
        tracker._toggle()
        if tracker.current_language == language:
            return
