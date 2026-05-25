"""
Music Genre Popularity — bump chart plugin.

Shows how music genre popularity rankings shifted from 1970–2020.
Rock dominates then declines, Hip-Hop rockets to #1, Electronic surges.
"""

import os

import pygame

from core.plugin_base import DataVizPlugin
from core.charts.bump_chart import AnimatedBumpChart
from core.data_loader import load_time_series
from core.color_schemes import DARK_THEME

GENRE_COLORS = {
    "Rock": (220, 60, 60),
    "Pop": (220, 60, 200),
    "Hip-Hop": (240, 180, 40),
    "R&B": (140, 80, 200),
    "Country": (180, 140, 80),
    "Electronic": (60, 200, 220),
    "Latin": (240, 120, 60),
    "Jazz": (80, 140, 200),
    "Classical": (180, 180, 180),
    "Folk": (140, 180, 120),
}


class MusicGenresPlugin(DataVizPlugin):
    """Bump chart of music genre popularity ranks."""

    def __init__(self, config: dict):
        super().__init__(config)

        data_path = config.get("data_file", "")
        if not os.path.isabs(data_path):
            data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "music_genres",
                "data",
                "genre_ranks.csv",
            )

        self._data = load_time_series(data_path)
        self._speed = float(config.get("animation_speed", 1.0))
        self._loop = bool(config.get("loop", True))
        self._title = config.get("title", "Music Genre Popularity")
        self._plugin_number = config.get("plugin_number", 0)

        self._chart: AnimatedBumpChart = None
        self._title_surf = None
        self._title_rect = None

    def enter(self, controller):
        self.controller = controller
        sw, sh = controller.screen.get_size()

        margin = int(min(sw, sh) * 0.05)
        chart_x = margin
        chart_y = int(sh * 0.10)
        chart_w = sw - margin * 2
        chart_h = int(sh * 0.76)

        self._chart = AnimatedBumpChart(
            data=self._data,
            x=chart_x,
            y=chart_y,
            width=chart_w,
            height=chart_h,
            max_ranks=8,
            color_map=GENRE_COLORS,
            animation_duration=2.2,
            show_labels=True,
            show_timestamp=True,
            show_grid=True,
            line_width=3,
            dot_radius=6,
            curve_tension=0.4,
            bg_color=DARK_THEME["bg"],
            grid_color=DARK_THEME["grid"],
        )

        title_font = controller.fonts.title()
        self._title_surf = title_font.render(self._title, True, DARK_THEME["text"])
        self._title_rect = self._title_surf.get_rect(midtop=(sw // 2, int(sh * 0.02)))

    def exit(self):
        self.controller = None
        self._chart = None

    def update(self, dt: float):
        if self._chart:
            self._chart.advance(dt, speed=self._speed)
            if self._loop and self._chart.is_finished:
                self._chart.restart()

    def render(self, screen: pygame.Surface):
        screen.fill(DARK_THEME["bg"])
        if self._title_surf:
            screen.blit(self._title_surf, self._title_rect)
        if self._chart:
            self._chart.draw(screen, self.controller.fonts)

        hint = self.controller.fonts.small().render(
            f"Plugin {self._plugin_number}  |  ← → to switch",
            True, DARK_THEME["text_secondary"],
        )
        screen.blit(hint, hint.get_rect(
            midbottom=(screen.get_width() // 2, screen.get_height() - 10)
        ))
