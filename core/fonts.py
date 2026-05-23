"""
Centralized font management with auto-scaling.

All font sizes are computed relative to screen dimensions so plugins don't
need to hardcode pixel sizes. The FontManager returns pygame Font objects
at the correct size for the current display.
"""

import os
from typing import Optional

import pygame


class FontManager:
    """
    Provides tiered font sizes that auto-scale to the display.

    Usage:
        fonts = FontManager(screen_width, screen_height)
        title = fonts.title()      # largest
        heading = fonts.heading()
        body = fonts.body()
        label = fonts.label()      # smallest
    """

    # Scale factors: fraction of the smaller screen dimension
    TITLE_SCALE = 0.065    # e.g., 70px on a 1080-tall screen
    HEADING_SCALE = 0.042
    BODY_SCALE = 0.028
    LABEL_SCALE = 0.020
    SMALL_SCALE = 0.014

    def __init__(
        self,
        display_width: int,
        display_height: int,
        font_name: Optional[str] = None,
    ):
        """
        Args:
            display_width, display_height: Screen dimensions in pixels.
            font_name: Optional system font name. If None, uses pygame default.
        """
        self._base = min(display_width, display_height)
        self._font_name = font_name
        self._cache: dict[tuple, pygame.font.Font] = {}

    def _get(self, size_px: int, bold: bool = False) -> pygame.font.Font:
        key = (size_px, bold)
        if key not in self._cache:
            if self._font_name:
                self._cache[key] = pygame.font.SysFont(self._font_name, size_px, bold=bold)
            else:
                self._cache[key] = pygame.font.Font(None, size_px)
        return self._cache[key]

    def title(self, bold: bool = True) -> pygame.font.Font:
        return self._get(max(22, int(self._base * self.TITLE_SCALE)), bold)

    def heading(self, bold: bool = True) -> pygame.font.Font:
        return self._get(max(18, int(self._base * self.HEADING_SCALE)), bold)

    def body(self, bold: bool = False) -> pygame.font.Font:
        return self._get(max(14, int(self._base * self.BODY_SCALE)), bold)

    def label(self, bold: bool = False) -> pygame.font.Font:
        return self._get(max(11, int(self._base * self.LABEL_SCALE)), bold)

    def small(self, bold: bool = False) -> pygame.font.Font:
        return self._get(max(9, int(self._base * self.SMALL_SCALE)), bold)

    def custom(self, scale: float, bold: bool = False) -> pygame.font.Font:
        """Get a font at a custom scale factor (fraction of base dimension)."""
        return self._get(max(8, int(self._base * scale)), bold)
