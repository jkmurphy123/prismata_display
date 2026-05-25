"""
Global Energy Production by Source — stacked area chart plugin.

Shows the shift in global electricity generation from fossil fuels
toward renewables (1990–2023). Wind & solar rise dramatically while
coal plateaus and begins to decline.
"""

import os

import pygame

from core.plugin_base import DataVizPlugin
from core.charts.area_chart import AnimatedStackedArea
from core.data_loader import load_time_series
from core.color_schemes import DARK_THEME

ENERGY_COLORS = {
    "Coal": (80, 80, 85),
    "Natural Gas": (180, 130, 70),
    "Nuclear": (200, 60, 60),
    "Hydro": (60, 140, 210),
    "Wind & Solar": (100, 200, 100),
    "Other Renewables": (140, 210, 140),
}


class EnergyProductionPlugin(DataVizPlugin):
    """Stacked area chart of global energy production."""

    def __init__(self, config: dict):
        super().__init__(config)

        data_path = config.get("data_file", "")
        if not os.path.isabs(data_path):
            data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "energy_production",
                "data",
                "energy_sources.csv",
            )

        self._data = load_time_series(data_path)
        self._speed = float(config.get("animation_speed", 1.0))
        self._loop = bool(config.get("loop", True))
        self._title = config.get("title", "Global Energy by Source")
        self._plugin_number = config.get("plugin_number", 0)

        self._chart: AnimatedStackedArea = None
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

        self._chart = AnimatedStackedArea(
            data=self._data,
            x=chart_x,
            y=chart_y,
            width=chart_w,
            height=chart_h,
            color_map=ENERGY_COLORS,
            animation_duration=2.0,
            show_labels=True,
            show_timestamp=True,
            show_grid=True,
            layer_alpha=200,
            bg_color=DARK_THEME["bg"],
            grid_color=DARK_THEME["grid"],
        )

        title_font = controller.fonts.title()
        self._title_surf = title_font.render(self._title, True, DARK_THEME["text"])
        self._title_rect = self._title_surf.get_rect(midtop=(sw // 2, int(sh * 0.02)))

        sub_font = controller.fonts.body()
        self._subtitle_surf = sub_font.render(
            "Terawatt-hours  ·  1990–2023", True, DARK_THEME["text_secondary"]
        )
        self._subtitle_rect = self._subtitle_surf.get_rect(
            midtop=(sw // 2, self._title_rect.bottom + 4)
        )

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
        if self._subtitle_surf:
            screen.blit(self._subtitle_surf, self._subtitle_rect)
        if self._chart:
            self._chart.draw(screen, self.controller.fonts)

        hint = self.controller.fonts.small().render(
            f"Plugin {self._plugin_number}  |  ← → to switch",
            True, DARK_THEME["text_secondary"],
        )
        screen.blit(hint, hint.get_rect(
            midbottom=(screen.get_width() // 2, screen.get_height() - 10)
        ))
