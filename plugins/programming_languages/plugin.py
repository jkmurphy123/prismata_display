"""
Programming Language Popularity — racing bar chart plugin.

Shows the rise and fall of programming language popularity from 2004–2024.
Python climbs from obscurity to #1, Java declines, TypeScript and Rust emerge.
"""

import os

import pygame

from core.plugin_base import DataVizPlugin
from core.charts.bar_chart import AnimatedBarChart
from core.data_loader import load_time_series
from core.color_schemes import DARK_THEME

# Brand-adjacent colors for each language
LANG_COLORS = {
    "Python": (53, 114, 189),
    "JavaScript": (240, 219, 79),
    "Java": (237, 32, 36),
    "C": (85, 85, 85),
    "C++": (0, 83, 156),
    "C#": (104, 33, 122),
    "PHP": (79, 93, 149),
    "TypeScript": (49, 120, 198),
    "Rust": (222, 165, 132),
    "Go": (0, 173, 216),
    "Swift": (240, 81, 56),
}


class ProgrammingLanguagesPlugin(DataVizPlugin):
    """Racing bar chart of programming language popularity."""

    def __init__(self, config: dict):
        super().__init__(config)

        data_path = config.get("data_file", "")
        if not os.path.isabs(data_path):
            data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "programming_languages",
                "data",
                "lang_popularity.csv",
            )

        self._data = load_time_series(data_path)
        self._animation_speed = float(config.get("animation_speed", 1.0))
        self._loop = bool(config.get("loop", True))
        self._title_text = config.get("title", "Programming Language Popularity")
        self._plugin_number = config.get("plugin_number", 0)

        self._chart: AnimatedBarChart = None
        self._title_surf = None
        self._title_rect = None

    def enter(self, controller):
        self.controller = controller
        sw, sh = controller.screen.get_size()

        # Layout: chart occupies most of the screen
        margin = int(min(sw, sh) * 0.04)
        label_area = int(sw * 0.14)  # room for category labels on the left

        chart_x = label_area
        chart_y = int(sh * 0.10)
        chart_w = sw - label_area - margin
        chart_h = int(sh * 0.80)

        self._chart = AnimatedBarChart(
            data=self._data,
            x=chart_x,
            y=chart_y,
            width=chart_w,
            height=chart_h,
            max_bars=8,
            color_map=LANG_COLORS,
            animation_duration=1.8,
            show_values=True,
            show_timestamp=True,
            bar_radius=5,
            bar_gap=4,
            bg_color=DARK_THEME["bg"],
            grid_color=DARK_THEME["grid"],
        )

        # Title
        title_font = controller.fonts.title()
        self._title_surf = title_font.render(self._title_text, True, DARK_THEME["text"])
        self._title_rect = self._title_surf.get_rect(
            midtop=(sw // 2, int(sh * 0.02))
        )

    def exit(self):
        self.controller = None
        self._chart = None

    def update(self, dt: float):
        if self._chart is None:
            return
        self._chart.advance(dt, speed=self._animation_speed)
        if self._loop and self._chart.is_finished:
            self._chart.restart()

    def render(self, screen: pygame.Surface):
        screen.fill(DARK_THEME["bg"])

        if self._title_surf:
            screen.blit(self._title_surf, self._title_rect)

        if self._chart:
            self._chart.draw(screen, self.controller.fonts)

        hint_font = self.controller.fonts.small()
        hint = hint_font.render(
            f"Plugin {self._plugin_number}  |  {len(self._data)} years  |  ← → to switch",
            True, DARK_THEME["text_secondary"],
        )
        hint_rect = hint.get_rect(
            midbottom=(screen.get_width() // 2, screen.get_height() - 10)
        )
        screen.blit(hint, hint_rect)
