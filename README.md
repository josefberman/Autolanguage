# AutoLanguage Switcher

A Windows system tray application that detects when you're typing in the wrong keyboard language (Hebrew ↔ English) and automatically corrects the text + switches the layout.

## How It Works

1. **Global keyboard hook** captures all keystrokes system-wide
2. Characters are buffered per-word (until space/enter)
3. On word boundary, the app checks if the typed text matches the active keyboard layout using an **English dictionary (~30K words)**
4. If a mismatch is detected:
   - Selects the mistyped word (`Ctrl+Shift+Left`)
   - Switches the keyboard layout
   - Pastes the corrected text from clipboard (`Ctrl+V`)
5. Runs silently in the system tray

## Installation

```bash
pip install -r requirements.txt
```

## Usage

Run as **Administrator** (required for global keyboard hook):

```bash
python autolanguage.py
```

## Hotkeys

| Hotkey | Action |
|--------|--------|
| `Ctrl+Shift+L` | Toggle auto-correction on/off |
| `Ctrl+Shift+Space` | Manually convert the last word (for names, technical terms, etc.) |

## System Tray

- 🟢 Green icon = active
- 🔴 Red icon = disabled
- Right-click for menu (Enable/Disable, Exit)

## Detection Logic

| Active Layout | Typed Text | Action |
|---------------|-----------|--------|
| Hebrew | Keys spell a known English word | → Switch to English, retype |
| English | Text is NOT a known English word, but maps to valid Hebrew | → Switch to Hebrew, retype |

## Requirements

- Windows 10/11
- Python 3.8+
- Administrator privileges
- Hebrew + English keyboard layouts installed
