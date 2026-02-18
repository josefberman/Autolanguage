"""
System tray icon module.

Creates a pystray system tray icon with:
- Green circle when active, red circle when disabled
- Right-click menu with Enable/Disable toggle and Exit
"""

import threading
from PIL import Image, ImageDraw
import pystray
from pystray import MenuItem as item


def create_icon_image(color: str, size: int = 64) -> Image.Image:
    """
    Create a simple circular icon with the given color.
    
    Args:
        color: Fill color ('green' for active, 'red' for disabled)
        size: Icon size in pixels
    
    Returns:
        PIL Image
    """
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    # Draw outer circle (border)
    draw.ellipse([2, 2, size - 3, size - 3], outline='white', width=2)
    
    # Draw inner filled circle
    padding = 6
    draw.ellipse(
        [padding, padding, size - padding - 1, size - padding - 1],
        fill=color
    )
    
    # Draw a small "A/א" text indicator
    try:
        draw.text((size // 2 - 6, size // 2 - 8), "Aא", fill='white')
    except Exception:
        pass  # If font rendering fails, just use the colored circle
    
    return image


class TrayIcon:
    """Manages the system tray icon and its state."""
    
    def __init__(self, on_toggle: callable = None, on_exit: callable = None):
        """
        Initialize the tray icon.
        
        Args:
            on_toggle: Callback when user toggles enable/disable
            on_exit: Callback when user clicks Exit
        """
        self.enabled = True
        self.on_toggle = on_toggle
        self.on_exit = on_exit
        self.icon = None
        self._create_icon()
    
    def _create_icon(self):
        """Create the pystray icon with menu."""
        self.icon = pystray.Icon(
            name='AutoLanguage',
            icon=create_icon_image('green'),
            title='AutoLanguage Switcher (Active)',
            menu=pystray.Menu(
                item(
                    'Disable' if self.enabled else 'Enable',
                    self._toggle,
                    default=True,  # Double-click action
                ),
                item('Exit', self._exit),
            )
        )
    
    def _toggle(self, icon, menu_item):
        """Toggle the enabled state."""
        self.enabled = not self.enabled
        self._update_icon()
        if self.on_toggle:
            self.on_toggle(self.enabled)
    
    def _exit(self, icon, menu_item):
        """Exit the application."""
        if self.on_exit:
            self.on_exit()
        icon.stop()
    
    def _update_icon(self):
        """Update the icon appearance based on current state."""
        if self.enabled:
            self.icon.icon = create_icon_image('green')
            self.icon.title = 'AutoLanguage Switcher (Active)'
        else:
            self.icon.icon = create_icon_image('red')
            self.icon.title = 'AutoLanguage Switcher (Disabled)'
        
        # Rebuild menu to update the toggle label
        self.icon.menu = pystray.Menu(
            item(
                'Disable' if self.enabled else 'Enable',
                self._toggle,
                default=True,
            ),
            item('Exit', self._exit),
        )
    
    def set_enabled(self, enabled: bool):
        """Programmatically set the enabled state."""
        self.enabled = enabled
        if self.icon:
            self._update_icon()
    
    def run(self):
        """Start the tray icon (blocks the calling thread)."""
        self.icon.run()
    
    def stop(self):
        """Stop the tray icon."""
        if self.icon:
            self.icon.stop()
