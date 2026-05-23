"""
Global Temperature Anomaly — animated line chart plugin.

Shows Earth's warming trend from 1880 to 2023 using the progressive-reveal
line chart with multiple datasets (NASA, NOAA, HadCRUT, and the global average).
"""

import os

import pygame

from core.plugin_base import DataVizPlugin
from core.charts.line_chart import AnimatedLineChart
from core.data_loader import load_time_series
from core.color_schemes import DARK_THEME

# Warm-to-hot palette for temperature series
TEMP_COLORS = {
    "Global": (255, 200, 100),
    "NASA": (255, 150, 80),
    "HadCRUT": (255, 180, 120),
    "NOAA": (255, 130, 60),
}


class GlobalTemperaturesPlugin(DataVizPlugin):
    """Progressive line chart of global temperature anomalies."""

    def __init__(self, config: dict):
        super().__init__(config)

        data_path = config.get("data_file", "")
        if not os.path.isabs(data_path):
            data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "global_temperatures",
                "data",
                "temperatures.csv",
            )

        self._data = load_time_series(data_path)
        self._animation_speed = float(config.get("animation_speed", 1.0))
        self._loop = bool(config.get("loop", True))
        self._title_text = config.get("title", "Global Temperature Anomaly")
        self._show_fill = bool(config.get("show_fill", True))
        self._plugin_number = config.get("plugin_number", 0)

        self._chart: AnimatedLineChart = None
        self._title_surf = None
        self._title_rect = None
        self._subtitle_surf = None
        self._subtitle_rect = None

    def enter(self, controller):
        self.controller = controller
        sw, sh = controller.screen.get_size()

        margin = int(min(sw, sh) * 0.05)
        chart_x = margin
        chart_y = int(sh * 0.12)
        chart_w = sw - margin * 2
        chart_h = int(sh * 0.72)

        self._chart = AnimatedLineChart(
            data=self._data,
            x=chart_x,
            y=chart_y,
            width=chart_w,
            height=chart_h,
            series=["Global", "NASA", "HadCRUT", "NOAA"],
            color_map=TEMP_COLORS,
            animation_duration=2.0,
            show_dots=True,
            show_fill=self._show_fill,
            show_grid=True,
            show_timestamp=True,
            line_width=3,
            dot_radius=3,
            bg_color=DARK_THEME["bg"],
            grid_color=DARK_THEME["grid"],
            axis_color=(70, 75, 82),
            revealed_fraction=1.0,
        )

        # Title
        title_font = controller.fonts.title()
        self._title_surf = title_font.render(self._title_text, True, DARK_THEME["text"])
        self._title_rect = self._title_surf.get_rect(
            midtop=(sw // 2, int(sh * 0.02))
        )

        # Subtitle
        sub_font = controller.fonts.body()
        self._subtitle_surf = sub_font.render(
            "°C above pre-industrial baseline  ·  1880–2023",
            True, DARK_THEME["text_secondary"],
        )
        self._subtitle_rect = self._subtitle_surf.get_rect(
            midtop=(sw // 2, self._title_rect.bottom + 4)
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
        if self._subtitle_surf:
            screen.blit(self._subtitle_surf, self._subtitle_rect)

        if self._chart:
            self._chart.draw(screen, self.controller.fonts)

        # Legend
        legend_font = self.controller.fonts.label()
        legend_y = int(screen.get_height() * 0.86)
        legend_x = screen.get_width() // 2 - 180
        for i, (name, color) in enumerate(TEMP_COLORS.items()):
            lx = legend_x + i * 100
            pygame.draw.circle(screen, color, (lx, legend_y + 6), 5)
            label = legend_font.render(name, True, DARK_THEME["text_secondary"])
            screen.blit(label, (lx + 14, legend_y))

        hint_font = self.controller.fonts.small()
        hint = hint_font.render(
            f"Plugin {self._plugin_number}  |  ← → to switch",
            True, DARK_THEME["text_secondary"],
        )
        hint_rect = hint.get_rect(midbottom=(screen.get_width() // 2, screen.get_height() - 10))
        screen.blit(hint, hint_rect)
