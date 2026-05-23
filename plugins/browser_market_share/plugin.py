"""
Browser Market Share — animated pie chart plugin.

Replicates the Reddit post showing browser market share evolution
from Netscape's dominance (1994) through the IE era, Firefox rise,
and Chrome's takeover (to 2022).

Uses the core AnimatedPieChart component with browser-branded colors
and auto-looping behavior.
"""

import os

import pygame

from core.plugin_base import DataVizPlugin
from core.charts.pie_chart import AnimatedPieChart
from core.data_loader import load_time_series
from core.color_schemes import BROWSER_COLORS, DARK_THEME, CATEGORICAL_10


class BrowserSharePlugin(DataVizPlugin):
    """Animated pie chart of browser market share over time."""

    def __init__(self, config: dict):
        super().__init__(config)

        data_path = config.get("data_file", "")
        if not os.path.isabs(data_path):
            data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "browser_market_share",
                "data",
                "browser_share.csv",
            )

        self._data = load_time_series(data_path)
        self._animation_speed = float(config.get("animation_speed", 1.0))
        self._donut = bool(config.get("donut", False))
        self._show_legend = bool(config.get("show_legend", True))
        self._loop = bool(config.get("loop", True))
        self._title_text = config.get("title", "Browser Market Share")
        self._plugin_number = config.get("plugin_number", 0)

        self._pie: AnimatedPieChart = None
        self._title_surf = None
        self._title_rect = None

    def enter(self, controller):
        self.controller = controller
        sw, sh = controller.screen.get_size()

        # Layout: pie on the left side, legend on the right
        pie_radius = int(min(sw, sh) * 0.38)
        pie_cx = int(sw * 0.35)
        pie_cy = sh // 2

        self._pie = AnimatedPieChart(
            data=self._data,
            center=(pie_cx, pie_cy),
            radius=pie_radius,
            color_map=BROWSER_COLORS,
            fallback_palette=CATEGORICAL_10,
            donut_ratio=0.35 if self._donut else 0.0,
            animation_duration=1.8,  # seconds per frame — smooth but not slow
            show_center_label=True,
            show_slice_labels=True,
            show_legend=self._show_legend,
            label_min_pct=2.5,
            bg_color=DARK_THEME["bg"],
        )

        # Title
        title_font = controller.fonts.title()
        self._title_surf = title_font.render(self._title_text, True, DARK_THEME["text"])
        self._title_rect = self._title_surf.get_rect(
            midtop=(sw // 2, int(sh * 0.03))
        )

    def exit(self):
        self.controller = None
        self._pie = None

    def update(self, dt: float):
        if self._pie is None:
            return

        self._pie.advance(dt, speed=self._animation_speed)

        # Loop back to start when finished
        if self._loop and self._pie.is_finished:
            self._pie.restart()

    def render(self, screen: pygame.Surface):
        # Background
        screen.fill(DARK_THEME["bg"])

        # Title
        if self._title_surf:
            screen.blit(self._title_surf, self._title_rect)

        # Pie chart
        if self._pie:
            self._pie.draw(screen, self.controller.fonts)

        # Footer hint
        hint_font = self.controller.fonts.small()
        hint = hint_font.render(
            f"Plugin {self._plugin_number}  |  {len(self._data)} data points  |  ← → to switch",
            True, DARK_THEME["text_secondary"],
        )
        hint_rect = hint.get_rect(
            midbottom=(screen.get_width() // 2, screen.get_height() - 12)
        )
        screen.blit(hint, hint_rect)
