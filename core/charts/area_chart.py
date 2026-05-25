"""
AnimatedStackedArea — smooth stacked area chart with layer transitions.

Layers stack from bottom to top, showing each category's contribution
to the whole. Categories smoothly grow, shrink, appear, and disappear
as the animation advances through time.

Usage:
    chart = AnimatedStackedArea(
        data=time_series,
        x=100, y=80,
        width=800, height=500,
        color_map={"Coal": (120,120,120), "Gas": (200,150,80), ...},
    )
    chart.advance(dt, speed=1.0)
    chart.draw(screen, fonts)
"""

import math
from typing import Optional

import pygame

from core.transitions import ease_in_out_cubic, lerp, clamp
from core.color_schemes import get_color, CATEGORICAL_10


class AnimatedStackedArea:
    """
    Stacked area chart where each category forms a layer.
    Layers interpolate smoothly between time frames.
    """

    def __init__(
        self,
        data: list[dict],
        x: float,
        y: float,
        width: float,
        height: float,
        color_map: Optional[dict] = None,
        fallback_palette: Optional[list] = None,
        animation_duration: float = 1.5,
        show_labels: bool = True,
        show_timestamp: bool = True,
        show_grid: bool = True,
        layer_alpha: int = 220,
        bg_color: tuple = (18, 22, 30),
        grid_color: tuple = (40, 44, 52),
        axis_color: tuple = (70, 75, 82),
    ):
        """
        Args:
            data: Time series — list of {timestamp, display_label, values: {cat: val}}
            x, y: Top-left of chart area.
            width, height: Chart dimensions.
            color_map: Category → (R, G, B) dict.
            fallback_palette: Fallback colors for un-mapped categories.
            animation_duration: Seconds per frame transition.
            show_labels: Draw category labels.
            show_timestamp: Draw timestamp label.
            show_grid: Draw grid lines.
            layer_alpha: Base alpha for area fills (0–255).
            bg_color: Chart background.
            grid_color: Grid line color.
            axis_color: Axis color.
        """
        if len(data) < 2:
            raise ValueError("Need at least 2 data frames")

        self._data = data
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.color_map = color_map or {}
        self.fallback_palette = fallback_palette or CATEGORICAL_10
        self.animation_duration = animation_duration
        self.show_labels = show_labels
        self.show_timestamp = show_timestamp
        self.show_grid = show_grid
        self.layer_alpha = layer_alpha
        self.bg_color = bg_color
        self.grid_color = grid_color
        self.axis_color = axis_color

        # Animation state
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

        # Pre-compute ordering: sort categories by value at each frame for
        # consistent stacking. Use average value across all frames as the sort key
        # so layers don't swap order mid-animation (visually jarring).
        self._category_order = self._compute_stable_order()

        # Cached layer data
        self._layers: list[dict] = []

    # ── Public API ─────────────────────────────────────────────────────────

    def advance(self, dt: float, speed: float = 1.0):
        """Advance animation. Call every frame."""
        if self._paused:
            return

        self._t += dt * speed / self.animation_duration

        while self._t >= 1.0 and self._frame_idx < len(self._data) - 2:
            self._t -= 1.0
            self._frame_idx += 1

        if self._frame_idx >= len(self._data) - 1:
            self._frame_idx = len(self._data) - 2
            self._t = min(self._t, 1.0)

        self._compute_layers()

    def draw(self, screen: pygame.Surface, fonts=None):
        """Draw the stacked area chart."""
        # Chart background
        chart_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(screen, self.bg_color, chart_rect)
        pygame.draw.rect(screen, self.grid_color, chart_rect, 1)

        # Grid
        if self.show_grid:
            self._draw_grid(screen)

        # Axes
        self._draw_axes(screen)

        # Legend
        if self.show_labels and fonts and self._layers:
            self._draw_legend(screen, fonts)

        # Draw layers bottom-to-top
        for layer in reversed(self._layers):
            self._draw_layer(screen, layer)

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

    # ── Internal: layer computation ────────────────────────────────────────

    def _compute_stable_order(self) -> list[str]:
        """Determine category order by average value (stable stacking order)."""
        totals = {}
        for frame in self._data:
            for cat, val in frame.get("values", {}).items():
                totals[cat] = totals.get(cat, 0) + val

        # Sort largest average first (bottom of stack = largest)
        sorted_cats = sorted(totals.keys(), key=lambda c: totals[c], reverse=True)

        # Also include categories that might appear only in future frames
        for frame in self._data:
            for cat in frame.get("values", {}):
                if cat not in totals:
                    sorted_cats.append(cat)

        return sorted_cats

    def _compute_layers(self):
        """Compute interpolated stacked polygon points for each layer."""
        frame_a = self._data[self._frame_idx]
        frame_b = self._data[min(self._frame_idx + 1, len(self._data) - 1)]

        values_a = frame_a.get("values", {})
        values_b = frame_b.get("values", {})

        eased_t = ease_in_out_cubic(self._t)

        # Chart area bounds
        plot_left = self.x + self.width * 0.05
        plot_right = self.x + self.width * 0.96
        plot_bottom = self.y + self.height * 0.94
        plot_top = self.y + self.height * 0.06
        plot_w = plot_right - plot_left
        plot_h = plot_bottom - plot_top

        # Interpolate values for each category and compute cumulative
        interp_values = {}
        for cat in self._category_order:
            va = values_a.get(cat, 0)
            vb = values_b.get(cat, 0)
            interp_values[cat] = lerp(va, vb, eased_t)

        # Total for Y scaling
        total_a = sum(values_a.values()) or 1
        total_b = sum(values_b.values()) or 1
        total = lerp(total_a, total_b, eased_t)

        # Build stacked layers
        layers = []
        cum_y = plot_bottom  # start at bottom

        for idx, cat in enumerate(self._category_order):
            val = interp_values.get(cat, 0)
            if val <= 0 and total <= 0:
                continue

            # Height of this layer
            layer_h = (val / max(total, 0.001)) * plot_h
            top_y = cum_y - layer_h

            # Build polygon: bottom edge (previous cum_y line) → top edge (current top_y line)
            # For a single-frame stacked area, we draw rectangles between each
            # data point. For simplicity with time-series, we build trapezoid-like
            # shapes by including the next frame's data.
            color = get_color(cat, self.color_map, self.fallback_palette, idx)

            # Alpha: fade entering/exiting categories
            alpha = self.layer_alpha
            va = values_a.get(cat, 0)
            vb = values_b.get(cat, 0)
            if va == 0 and vb > 0:
                alpha = int(self.layer_alpha * eased_t)
            elif va > 0 and vb == 0:
                alpha = int(self.layer_alpha * (1.0 - eased_t))
            alpha = clamp(alpha, 0, 255)

            layers.append({
                "category": cat,
                "value": val,
                "top_y": top_y,
                "bottom_y": cum_y,
                "left": plot_left,
                "right": plot_right,
                "color": color,
                "alpha": alpha,
            })

            cum_y = top_y

        self._layers = layers

    # ── Internal: drawing ──────────────────────────────────────────────────

    def _draw_layer(self, screen: pygame.Surface, layer: dict):
        """Draw a single stacked area layer."""
        if layer["alpha"] <= 0:
            return

        color = layer["color"]
        alpha = layer["alpha"]

        # Build the rectangle for this layer
        rect = pygame.Rect(
            int(layer["left"]),
            int(layer["top_y"]),
            int(layer["right"] - layer["left"]),
            int(layer["bottom_y"] - layer["top_y"]),
        )

        if rect.width < 2 or rect.height < 1:
            return

        # Draw filled rectangle with alpha
        surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        surf.fill((*color, alpha))

        # Lighter top edge for 3D-ish effect
        highlight = (
            min(255, color[0] + 50),
            min(255, color[1] + 50),
            min(255, color[2] + 50),
        )
        hl_height = min(3, rect.height // 3)
        if hl_height > 0:
            hl_surf = pygame.Surface((rect.width, hl_height), pygame.SRCALPHA)
            hl_surf.fill((*highlight, min(255, alpha + 40)))
            surf.blit(hl_surf, (0, 0))

        # Border on top edge only (separator between layers)
        border_color = (60, 65, 72)
        if alpha > 100:
            pygame.draw.line(
                surf, border_color,
                (0, 0), (rect.width, 0), 1,
            )

        screen.blit(surf, (rect.x, rect.y))

    def _draw_grid(self, screen: pygame.Surface):
        """Draw horizontal grid lines."""
        for i in range(1, 5):
            y_frac = i / 5.0
            gy = self.y + self.height * 0.06 + y_frac * self.height * 0.88
            if self.y < gy < self.y + self.height:
                pygame.draw.line(
                    screen, self.grid_color,
                    (self.x + self.width * 0.05, gy),
                    (self.x + self.width * 0.96, gy),
                    1,
                )

    def _draw_axes(self, screen: pygame.Surface):
        """Draw X and Y axes."""
        plot_left = self.x + self.width * 0.05
        plot_right = self.x + self.width * 0.96
        plot_bottom = self.y + self.height * 0.94
        plot_top = self.y + self.height * 0.06

        # Y-axis
        pygame.draw.line(screen, self.axis_color,
                         (plot_left, plot_top), (plot_left, plot_bottom), 2)
        # X-axis
        pygame.draw.line(screen, self.axis_color,
                         (plot_left, plot_bottom), (plot_right, plot_bottom), 2)

    def _draw_legend(self, screen: pygame.Surface, fonts):
        """Draw a compact legend above the chart."""
        font = fonts.label()
        legend_x = int(self.x + self.width * 0.05)
        legend_y = int(self.y + 4)

        for i, layer in enumerate(reversed(self._layers)):
            if layer["alpha"] < 50:
                continue
            lx = legend_x + (i % 5) * 150
            ly = legend_y + (i // 5) * 22

            if ly > self.y + self.height * 0.04:
                break

            # Color swatch
            color = layer["color"]
            pygame.draw.rect(screen, color, (lx, ly, 12, 12), border_radius=2)

            # Label
            label = font.render(layer["category"], True, (200, 205, 215))
            screen.blit(label, (lx + 18, ly - 1))

    def _draw_timestamp(self, screen: pygame.Surface, fonts):
        """Draw current timestamp."""
        frame = self._data[min(self._frame_idx, len(self._data) - 1)]
        label = frame.get("display_label", "")
        if self._t > 0.5 and self._frame_idx < len(self._data) - 1:
            label = self._data[self._frame_idx + 1].get("display_label", "")

        ts_font = fonts.heading(bold=True)
        ts_surf = ts_font.render(label, True, (220, 225, 235))
        ts_x = self.x + self.width - ts_surf.get_width() - 10
        ts_y = self.y + self.height + 8
        screen.blit(ts_surf, (ts_x, ts_y))
