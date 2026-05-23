"""
AnimatedLineChart — progressive line reveal with smooth data transitions.

The line chart draws itself progressively — as time advances, more of
the line is revealed. Between data frames, points smoothly interpolate
to new positions. Multiple series are supported with distinct colors.

Usage:
    chart = AnimatedLineChart(
        data=time_series,
        x=100, y=80,
        width=800, height=500,
        series=["Python", "JavaScript", "Java"],
        color_map={"Python": (53,114,189), ...},
    )

    chart.advance(dt, speed=1.0)
    chart.draw(screen, fonts)
"""

import math
from typing import Optional

import pygame

from core.transitions import ease_in_out_cubic, lerp, clamp
from core.color_schemes import get_color, CATEGORICAL_10


class AnimatedLineChart:
    """
    Multi-series line chart with progressive reveal and smooth interpolation.
    """

    def __init__(
        self,
        data: list[dict],
        x: float,
        y: float,
        width: float,
        height: float,
        series: Optional[list[str]] = None,
        color_map: Optional[dict] = None,
        fallback_palette: Optional[list] = None,
        animation_duration: float = 1.5,
        show_dots: bool = True,
        show_fill: bool = False,
        show_grid: bool = True,
        show_timestamp: bool = True,
        line_width: int = 3,
        dot_radius: int = 4,
        bg_color: tuple = (18, 22, 30),
        grid_color: tuple = (40, 44, 52),
        axis_color: tuple = (70, 75, 82),
        revealed_fraction: float = 1.0,  # how much of the current frame is drawn (0→1)
    ):
        """
        Args:
            data: Time series — list of {timestamp, display_label, values: {cat: val}}
            x, y: Top-left of the chart area.
            width, height: Chart dimensions.
            series: Which categories to plot. If None, auto-detect all.
            color_map: Category → (R, G, B).
            fallback_palette: Fallback colors.
            animation_duration: Seconds per frame transition.
            show_dots: Draw dots at data points.
            show_fill: Fill area under each line (translucent).
            show_grid: Draw grid lines.
            show_timestamp: Draw timestamp label.
            line_width: Width of the line.
            dot_radius: Radius of data point dots.
            bg_color: Chart background.
            grid_color: Grid line color.
            axis_color: Axis line color.
            revealed_fraction: 0→1, how much of the line to draw (progressive reveal).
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
        self.show_dots = show_dots
        self.show_fill = show_fill
        self.show_grid = show_grid
        self.show_timestamp = show_timestamp
        self.line_width = line_width
        self.dot_radius = dot_radius
        self.bg_color = bg_color
        self.grid_color = grid_color
        self.axis_color = axis_color
        self.revealed_fraction = revealed_fraction

        # Auto-detect series
        if series is None:
            all_cats = set()
            for frame in data:
                all_cats.update(frame.get("values", {}).keys())
            series = sorted(all_cats)
        self._series = series

        # Animation state
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

        # Compute global min/max for Y-axis
        self._y_min, self._y_max = self._compute_global_range()

        # Cached points per series
        self._series_points: dict[str, list[tuple[float, float]]] = {}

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

    def draw(self, screen: pygame.Surface, fonts=None):
        """Draw the line chart."""
        # Chart background
        chart_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(screen, self.bg_color, chart_rect)
        pygame.draw.rect(screen, self.grid_color, chart_rect, 1)

        # Grid
        if self.show_grid:
            self._draw_grid(screen)

        # Axes
        self._draw_axes(screen)

        # Compute points for current animation state
        eased_t = ease_in_out_cubic(self._t)
        self._compute_points(eased_t)

        # Draw each series
        for i, series_name in enumerate(self._series):
            if series_name not in self._series_points:
                continue
            points = self._series_points[series_name]
            if len(points) < 2:
                continue

            color = get_color(series_name, self.color_map, self.fallback_palette, i)

            # Fill under line
            if self.show_fill:
                self._draw_fill(screen, points, color)

            # Line
            self._draw_line(screen, points, color)

            # Dots
            if self.show_dots:
                self._draw_dots(screen, points, color)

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

    # ── Internal ───────────────────────────────────────────────────────────

    def _compute_global_range(self) -> tuple[float, float]:
        """Find min/max across all frames and series for Y-axis."""
        y_min = float("inf")
        y_max = float("-inf")
        for frame in self._data:
            for cat in self._series:
                v = frame.get("values", {}).get(cat, 0)
                if v < y_min:
                    y_min = v
                if v > y_max:
                    y_max = v
        if y_min == float("inf"):
            y_min, y_max = 0, 1
        if y_min == y_max:
            y_max = y_min + 1
        return y_min, y_max

    def _to_screen(self, frame_idx: float, value: float) -> tuple[float, float]:
        """Convert data coordinates to screen pixel coordinates."""
        # X: fraction through the data range
        x_frac = frame_idx / max(1, len(self._data) - 1)
        sx = self.x + self.width * 0.08 + x_frac * self.width * 0.88

        # Y: value scaled to [0,1]
        y_frac = (value - self._y_min) / (self._y_max - self._y_min)
        sy = self.y + self.height * 0.06 + (1.0 - y_frac) * self.height * 0.88

        return sx, sy

    def _compute_points(self, eased_t: float):
        """Compute interpolated screen-space points for each series."""
        self._series_points = {}

        for series_name in self._series:
            points = []
            for i in range(min(self._frame_idx + 2, len(self._data))):
                frame = self._data[i]
                val = frame.get("values", {}).get(series_name, 0)

                # Interpolate the last segment
                if i == self._frame_idx + 1 and i < len(self._data):
                    prev_val = self._data[self._frame_idx].get("values", {}).get(series_name, 0)
                    val = lerp(prev_val, val, eased_t)

                sx, sy = self._to_screen(i, val)
                points.append((sx, sy))

            self._series_points[series_name] = points

    def _draw_grid(self, screen: pygame.Surface):
        """Draw horizontal and vertical grid lines."""
        # Horizontal grid (Y-axis)
        for i in range(1, 5):
            y_frac = i / 5.0
            gy = self.y + self.height * 0.06 + y_frac * self.height * 0.88
            if self.y < gy < self.y + self.height:
                pygame.draw.line(
                    screen, self.grid_color,
                    (self.x + self.width * 0.08, gy),
                    (self.x + self.width * 0.96, gy),
                    1,
                )

        # Vertical grid (X-axis) — subtle
        num_v = min(8, len(self._data))
        for i in range(1, num_v):
            x_frac = i / num_v
            gx = self.x + self.width * 0.08 + x_frac * self.width * 0.88
            pygame.draw.line(
                screen, self.grid_color,
                (gx, self.y + self.height * 0.06),
                (gx, self.y + self.height * 0.94),
                1,
            )

    def _draw_axes(self, screen: pygame.Surface):
        """Draw the X and Y axes."""
        # X-axis
        x_axis_y = self.y + self.height * 0.06
        pygame.draw.line(
            screen, self.axis_color,
            (self.x + self.width * 0.08, x_axis_y),
            (self.x + self.width * 0.96, x_axis_y),
            2,
        )

        # Y-axis
        y_axis_x = self.x + self.width * 0.08
        pygame.draw.line(
            screen, self.axis_color,
            (y_axis_x, self.y + self.height * 0.06),
            (y_axis_x, self.y + self.height * 0.94),
            2,
        )

    def _draw_line(self, screen: pygame.Surface, points: list, color: tuple):
        """Draw the line connecting points, with progressive reveal."""
        if len(points) < 2:
            return

        # Only draw up to the revealed fraction
        num_visible = max(2, int(len(points) * self.revealed_fraction))
        visible = points[:num_visible]

        if len(visible) < 2:
            return

        # Anti-aliased line using aalines
        pygame.draw.aalines(screen, color, False, visible, self.line_width)

    def _draw_fill(self, screen: pygame.Surface, points: list, color: tuple):
        """Draw translucent fill under the line."""
        if len(points) < 2:
            return

        num_visible = max(2, int(len(points) * self.revealed_fraction))
        visible = points[:num_visible]

        if len(visible) < 2:
            return

        # Build polygon: line points + bottom corners
        poly = list(visible)
        poly.append((visible[-1][0], self.y + self.height * 0.94))
        poly.append((visible[0][0], self.y + self.height * 0.94))

        fill_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        # Offset points to surface-local coordinates
        local_poly = [(px - self.x, py - self.y) for px, py in poly]
        pygame.draw.polygon(fill_surf, (*color, 35), local_poly)

        screen.blit(fill_surf, (self.x, self.y))

    def _draw_dots(self, screen: pygame.Surface, points: list, color: tuple):
        """Draw dots at data points."""
        num_visible = max(2, int(len(points) * self.revealed_fraction))
        visible = points[:min(num_visible, len(points))]

        for px, py in visible[1:-1]:  # skip first and last for cleaner look
            pygame.draw.circle(screen, color, (int(px), int(py)), self.dot_radius)
            # White center dot
            pygame.draw.circle(screen, (255, 255, 255), (int(px), int(py)), max(1, self.dot_radius - 2))

        # Last visible point gets a larger dot
        if len(visible) > 1:
            lx, ly = visible[-1]
            pygame.draw.circle(screen, color, (int(lx), int(ly)), self.dot_radius + 2)
            pygame.draw.circle(screen, (255, 255, 255), (int(lx), int(ly)), self.dot_radius)

    def _draw_timestamp(self, screen: pygame.Surface, fonts):
        """Draw the current timestamp."""
        frame = self._data[min(self._frame_idx, len(self._data) - 1)]
        label = frame.get("display_label", "")

        if self._t > 0.5 and self._frame_idx < len(self._data) - 1:
            label = self._data[self._frame_idx + 1].get("display_label", "")

        ts_font = fonts.heading(bold=True)
        ts_surf = ts_font.render(label, True, (220, 225, 235))
        ts_x = self.x + self.width - ts_surf.get_width() - 10
        ts_y = self.y + self.height + 8
        screen.blit(ts_surf, (ts_x, ts_y))
