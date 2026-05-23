"""
Template plugin — copy this folder to start a new visualization.

Shows a simple animated demo to prove the plugin pipeline works:
  - A colored circle that pulses
  - The plugin slot number
  - A test message from config

Replace all of this with your chart code.
"""

import math
import time

import pygame

from core.plugin_base import DataVizPlugin


class TemplatePlugin(DataVizPlugin):
    """
    Minimal plugin that demonstrates the full lifecycle:
    __init__ → enter → update → render → exit.
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.test_param = config.get("test_param", "default")
        self.color_hex = config.get("color", "#ff6644")
        self.speed = float(config.get("speed", 1.0))
        self.plugin_number = config.get("plugin_number", 0)

        # Parse hex color
        hex_str = self.color_hex.lstrip("#")
        self.color = (
            int(hex_str[0:2], 16),
            int(hex_str[2:4], 16),
            int(hex_str[4:6], 16),
        )

        self._t0 = 0.0
        self._center = (0, 0)
        self._base_radius = 50

    def enter(self, controller):
        self.controller = controller
        sw, sh = controller.screen.get_size()
        self._center = (sw // 2, sh // 2)
        self._base_radius = int(min(sw, sh) * 0.15)
        self._t0 = time.time()

    def exit(self):
        self.controller = None

    def handle_event(self, event):
        # React to key presses if desired
        pass

    def update(self, dt: float):
        # Nothing to update — animation is time-based in render()
        pass

    def render(self, screen: pygame.Surface):
        # Dark background
        screen.fill((15, 15, 25))

        fonts = self.controller.fonts

        # Pulsing circle
        elapsed = time.time() - self._t0
        pulse = (math.sin(elapsed * 2.5 * self.speed) + 1.0) / 2.0
        radius = int(self._base_radius * (0.7 + 0.3 * pulse))

        # Glow effect
        glow_radius = radius + 20
        glow_surf = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
        glow_color = (*self.color, 40)
        pygame.draw.circle(glow_surf, glow_color, (glow_radius, glow_radius), glow_radius)
        screen.blit(glow_surf,
                     (self._center[0] - glow_radius, self._center[1] - glow_radius))

        # Main circle
        pygame.draw.circle(screen, self.color, self._center, radius)
        pygame.draw.circle(screen, (255, 255, 255, 60), self._center, radius, 2)

        # Title
        title_font = fonts.title()
        title = title_font.render("Data Viz Kiosk", True, (240, 240, 240))
        title_rect = title.get_rect(center=(self._center[0], self._center[1] + radius + 80))
        screen.blit(title, title_rect)

        # Config message
        body_font = fonts.body()
        msg = body_font.render(
            f"Plugin {self.plugin_number} — {self.test_param}",
            True, (180, 180, 180),
        )
        msg_rect = msg.get_rect(center=(self._center[0], title_rect.bottom + 30))
        screen.blit(msg, msg_rect)

        # Hint
        hint_font = fonts.small()
        hint = hint_font.render("← → to switch plugins", True, (120, 120, 120))
        hint_rect = hint.get_rect(center=(self._center[0], msg_rect.bottom + 40))
        screen.blit(hint, hint_rect)
