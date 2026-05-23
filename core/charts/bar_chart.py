"""
AnimatedBarChart — racing bar chart with smooth rank transitions.

Each bar smoothly animates its:
  - Length (value change between frames)
  - Vertical position (rank change — bars cross over each other)
  - Entry/exit (fade in from zero, fade out to zero)

This is the classic "racing bar chart" visualization popularized by
Flourish and Data Is Beautiful.

Usage:
    chart = AnimatedBarChart(
        data=time_series,
        x=80, y=60,                    # top-left of chart area
        width=900, height=600,
        max_bars=10,                   # show top 10
        color_map={"Python": (53,114,189), ...},
    )

    # In update():
    chart.advance(dt, speed=1.0)

    # In render():
    chart.draw(screen, fonts)
"""

import math
from typing import Optional

import pygame

from core.transitions import ease_in_out_cubic, lerp, clamp
from core.color_schemes import get_color, CATEGORICAL_10


class AnimatedBarChart:
    """
    Racing bar chart with smooth rank and value transitions.
    """

    def __init__(
        self,
        data: list[dict],
        x: float,
        y: float,
        width: float,
        height: float,
        max_bars: int = 10,
        color_map: Optional[dict] = None,
        fallback_palette: Optional[list] = None,
        animation_duration: float = 1.5,
        show_values: bool = True,
        show_timestamp: bool = True,
        bar_radius: int = 4,
        bar_gap: int = 4,
        bg_color: tuple = (18, 22, 30),
        grid_color: tuple = (40, 44, 52),
    ):
        """
        Args:
            data: Time series — list of {timestamp, display_label, values: {cat: val}}
            x, y: Top-left corner of the chart area (excluding labels).
            width, height: Size of the chart area.
            max_bars: Maximum number of bars to show (top N).
            color_map: Category → (R, G, B) dict.
            fallback_palette: Palette for un-mapped categories.
            animation_duration: Seconds per frame transition.
            show_values: Draw value labels on bars.
            show_timestamp: Draw timestamp label.
            bar_radius: Corner radius for bars.
            bar_gap: Gap between bars in pixels.
            bg_color: Chart background.
            grid_color: Color for subtle grid lines.
        """
        if len(data) < 2:
            raise ValueError("Need at least 2 data frames")

        self._data = data
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.max_bars = max_bars
        self.color_map = color_map or {}
        self.fallback_palette = fallback_palette or CATEGORICAL_10
        self.animation_duration = animation_duration
        self.show_values = show_values
        self.show_timestamp = show_timestamp
        self.bar_radius = bar_radius
        self.bar_gap = bar_gap
        self.bg_color = bg_color
        self.grid_color = grid_color

        # Animation state
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

        # Cached bar data for current render
        self._bars: list[dict] = []

    # ── Public API ─────────────────────────────────────────────────────────

    def advance(self, dt: float, speed: float = 1.0):
        """Advance animation by dt seconds. Call every frame."""
        if self._paused:
            return

        self._t += dt * speed / self.animation_duration

        while self._t >= 1.0 and self._frame_idx < len(self._data) - 2:
            self._t -= 1.0
            self._frame_idx += 1

        if self._frame_idx >= len(self._data) - 1:
            self._frame_idx = len(self._data) - 2
            self._t = min(self._t, 1.0)

        self._compute_bars()

    def draw(self, screen: pygame.Surface, fonts=None):
        """Draw the bar chart."""
        # Chart area background
        chart_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(screen, self.bg_color, chart_rect)
        pygame.draw.rect(screen, self.grid_color, chart_rect, 1)

        # Grid lines (subtle vertical lines at 25%, 50%, 75%)
        for pct in [0.25, 0.50, 0.75]:
            gx = self.x + int(self.width * pct)
            pygame.draw.line(
                screen, self.grid_color,
                (gx, self.y), (gx, self.y + self.height), 1,
            )

        # Bars
        for bar in self._bars:
            self._draw_bar(screen, bar, fonts)

        # Timestamp
        if self.show_timestamp and fonts:
            self._draw_timestamp(screen, fonts)

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def restart(self):
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

    @property
    def current_label(self) -> str:
        return self._data[self._frame_idx].get("display_label", "")

    @property
    def is_finished(self) -> bool:
        return self._frame_idx >= len(self._data) - 2 and self._t >= 1.0

    # ── Internal: bar computation ──────────────────────────────────────────

    def _compute_bars(self):
        """Compute interpolated bar positions for current animation state."""
        frame_a = self._data[self._frame_idx]
        frame_b = self._data[min(self._frame_idx + 1, len(self._data) - 1)]

        values_a = frame_a.get("values", {})
        values_b = frame_b.get("values", {})

        # Sort both frames by value descending
        sorted_a = sorted(values_a.items(), key=lambda kv: kv[1], reverse=True)[:self.max_bars]
        sorted_b = sorted(values_b.items(), key=lambda kv: kv[1], reverse=True)[:self.max_bars]

        # Build rank indices
        rank_a = {cat: i for i, (cat, _) in enumerate(sorted_a)}
        rank_b = {cat: i for i, (cat, _) in enumerate(sorted_b)}

        # Gather all categories visible in either frame
        all_cats = set(values_a.keys()) | set(values_b.keys())

        eased_t = ease_in_out_cubic(self._t)

        # Max value for scaling bar widths
        max_val_a = sorted_a[0][1] if sorted_a else 1.0
        max_val_b = sorted_b[0][1] if sorted_b else 1.0
        max_val = lerp(max_val_a, max_val_b, eased_t)

        # Compute bar height
        bar_h = max(8, (self.height - self.bar_gap * (self.max_bars - 1)) // self.max_bars)
        total_bar_space = bar_h + self.bar_gap

        bars = []
        for idx, cat in enumerate(sorted(values_a.keys(), key=lambda c: values_a.get(c, 0), reverse=True)):
            val_a = values_a.get(cat, 0.0)
            val_b = values_b.get(cat, 0.0)

            # Interpolated value
            val = lerp(val_a, val_b, eased_t)

            # Rank interpolation
            r_a = rank_a.get(cat, self.max_bars)  # absent → off-screen
            r_b = rank_b.get(cat, self.max_bars)
            rank = lerp(r_a, r_b, eased_t)

            # Bar geometry
            bar_width = int((val / max(max_val, 0.001)) * self.width * 0.92) if max_val > 0 else 0
            bar_y = self.y + rank * total_bar_space
            bar_x = self.x

            # Color
            color = get_color(cat, self.color_map, self.fallback_palette, idx)

            # Alpha for entering/exiting
            alpha = 255
            if val_a == 0 and val_b > 0:
                alpha = int(255 * eased_t)
            elif val_a > 0 and val_b == 0:
                alpha = int(255 * (1.0 - eased_t))
            alpha = clamp(alpha, 0, 255)

            bars.append({
                "category": cat,
                "value": val,
                "value_a": val_a,
                "value_b": val_b,
                "rank": rank,
                "bar_width": bar_width,
                "bar_x": bar_x,
                "bar_y": bar_y,
                "bar_h": bar_h,
                "color": color,
                "alpha": alpha,
                "entering": val_a == 0 and val_b > 0,
                "exiting": val_a > 0 and val_b == 0,
            })

        # Sort by interpolated rank for draw order
        bars.sort(key=lambda b: b["rank"])
        self._bars = bars

    # ── Internal: drawing ──────────────────────────────────────────────────

    def _draw_bar(self, screen: pygame.Surface, bar: dict, fonts):
        """Draw a single bar with label and value."""
        color = bar["color"]
        alpha = bar["alpha"]

        if alpha < 255:
            color = (
                int(color[0] * alpha / 255),
                int(color[1] * alpha / 255),
                int(color[2] * alpha / 255),
            )

        bw = bar["bar_width"]
        if bw < 2:
            return

        # Bar rect
        bar_rect = pygame.Rect(
            int(bar["bar_x"]), int(bar["bar_y"]),
            bw, bar["bar_h"],
        )

        # Glow behind the bar
        if bw > 20:
            glow_surf = pygame.Surface((bw + 20, bar["bar_h"] + 12), pygame.SRCALPHA)
            glow_color = (*color, 50)
            pygame.draw.rect(
                glow_surf, glow_color,
                (10, 6, bw, bar["bar_h"]),
                border_radius=self.bar_radius,
            )
            screen.blit(glow_surf, (bar["bar_x"] - 10, bar["bar_y"] - 6))

        # Main bar
        pygame.draw.rect(screen, color, bar_rect, border_radius=self.bar_radius)

        # Lighter highlight on top
        if bw > 30:
            highlight = (
                min(255, color[0] + 60),
                min(255, color[1] + 60),
                min(255, color[2] + 60),
            )
            hl_rect = pygame.Rect(
                int(bar["bar_x"]) + 3, int(bar["bar_y"]) + 2,
                bw - 6, bar["bar_h"] // 3,
            )
            pygame.draw.rect(screen, highlight, hl_rect, border_radius=self.bar_radius)

        # Category label (to the left of the bar)
        if fonts:
            cat_font = fonts.label(bold=True)
            cat_surf = cat_font.render(bar["category"], True, (230, 235, 240))
            cat_x = int(bar["bar_x"]) - cat_surf.get_width() - 10
            cat_y = int(bar["bar_y"]) + (bar["bar_h"] - cat_surf.get_height()) // 2
            if cat_x > 5:
                screen.blit(cat_surf, (cat_x, cat_y))
            else:
                # Fallback: label inside the bar
                screen.blit(cat_surf, (int(bar["bar_x"]) + 10, cat_y))

        # Value label (right end of bar)
        if self.show_values and fonts and bw > 40:
            val_font = fonts.label(bold=True)
            if bar["value"] >= 1000:
                val_text = f"{bar['value']:,.0f}"
            elif bar["value"] >= 10:
                val_text = f"{bar['value']:.1f}"
            else:
                val_text = f"{bar['value']:.2f}"

            val_surf = val_font.render(val_text, True, (240, 245, 250))
            vx = int(bar["bar_x"]) + bw - val_surf.get_width() - 10
            vy = int(bar["bar_y"]) + (bar["bar_h"] - val_surf.get_height()) // 2

            if vx > int(bar["bar_x"]) + 10:
                screen.blit(val_surf, (vx, vy))
            elif bw > 60:
                screen.blit(val_surf, (int(bar["bar_x"]) + 10, vy))

    def _draw_timestamp(self, screen: pygame.Surface, fonts):
        """Draw the current timestamp below the chart."""
        frame = self._data[min(self._frame_idx, len(self._data) - 1)]
        label = frame.get("display_label", "")

        if self._t > 0.5 and self._frame_idx < len(self._data) - 1:
            label = self._data[self._frame_idx + 1].get("display_label", "")

        ts_font = fonts.heading(bold=True)
        ts_surf = ts_font.render(label, True, (220, 225, 235))
        ts_x = self.x + self.width - ts_surf.get_width() - 10
        ts_y = self.y + self.height + 8
        screen.blit(ts_surf, (ts_x, ts_y))
