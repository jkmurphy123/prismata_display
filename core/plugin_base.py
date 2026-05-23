"""
DataVizPlugin — abstract base class that every visualization plugin must implement.

This mirrors the mode_manager scene interface:

    __init__(config)     Receive merged config (registry defaults + instance overrides)
    enter(controller)    Called when plugin becomes active — set up layout
    exit()               Called when switching away — clean up
    handle_event(event)  Forwarded pygame events (optional override)
    update(dt)           Called every frame with delta seconds
    render(screen)       Draw to the shared pygame surface

No plugin ever creates a display or window. The controller owns one pygame window
forever. Plugins only draw to the surface they are given.
"""

from abc import ABC, abstractmethod


class DataVizPlugin(ABC):
    """Base class for all data-visualization kiosk plugins."""

    def __init__(self, config: dict):
        """
        Args:
            config: Merged configuration dict containing:
                - Registry type_config defaults
                - Instance-specific overrides from plugins_config.json
                - Automatic metadata (plugin_number, display_width, display_height, etc.)
        """
        self.config = config
        self.controller = None  # Set by enter(); provides .screen, .fonts, .clock, etc.

    @abstractmethod
    def enter(self, controller):
        """
        Called when this plugin becomes the active one.

        Use this to:
        - Read final screen dimensions from controller.screen.get_size()
        - Create chart instances with proper layout
        - Initialize animation state
        - Load data if not already done in __init__

        The controller object provides:
            controller.screen       — pygame.Surface (the shared display)
            controller.fonts        — FontManager instance
            controller.clock        — pygame.time.Clock (for FPS)
            controller.cfg          — This plugin's merged config dict
        """
        ...

    @abstractmethod
    def exit(self):
        """Called when the controller switches away from this plugin.

        Clean up any resources, stop timers, release surfaces.
        The controller may keep the instance alive for a return visit,
        so exit() should leave it in a re-enterable state if practical.
        """
        ...

    def handle_event(self, event):
        """
        Receive a pygame event. Default implementation ignores all events.

        Override if your plugin responds to keyboard/mouse/touch input.
        The controller already handles QUIT and the rotary encoder before
        forwarding events here.
        """
        pass

    @abstractmethod
    def update(self, dt: float):
        """
        Advance animation state.

        Called every frame before render().

        Args:
            dt: Delta time in seconds since last frame (typically ~0.016 at 60 fps).
                Use this for frame-rate-independent animation.
        """
        ...

    @abstractmethod
    def render(self, screen):
        """
        Draw to the shared screen surface.

        Called every frame after update(). The screen is a pygame.Surface
        representing the full display. Do NOT call pygame.display.flip() —
        the controller does that after all plugins have rendered.

        Args:
            screen: pygame.Surface — the entire display surface.
        """
        ...
