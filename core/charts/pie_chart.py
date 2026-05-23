"""
AnimatedPieChart — a pie chart that smoothly morphs between time-slice data frames.

This is the component that replicates the Reddit browser-share animation:
  - Slice angles interpolate smoothly from one time period to the next
  - New categories grow from 0°, departing categories shrink to 0°
  - Colors can transition when a category changes its mapped color
  - Center label shows the current timestamp
  - Supports donut hole and legend

Usage:
    pie = AnimatedPieChart(
        data=time_series,       # from data_loader.load_time_series()
        center=(400, 350),
        radius=300,
        color_map={"Chrome": (66,133,244), ...},
        donut_ratio=0.0,        # 0 = full pie, 0.4 = donut
    )

    # In update():
    pie.advance(dt_speed=1.0)   # advance animation by dt * speed

    # In render():
    pie.draw(screen, fonts)     # draw everything
"""

import math
from typing import Optional

import pygame

from core.transitions import ease_in_out_cubic, lerp, lerp_color, lerp_angle, clamp
from core.label_engine import pie_label_position, format_slice_label
from core.color_schemes import get_color, CATEGORICAL_10


class AnimatedPieChart:
    """
    A pie chart that smoothly animates between consecutive data frames.

    The chart owns a time-series dataset and advances through it automatically.
    Each call to advance() moves the interpolation progress forward. When it
    reaches 1.0, it advances to the next frame pair.

    Categories that appear or disappear mid-series are handled gracefully:
    entering categories grow from 0°, exiting categories shrink to 0°.
    """

    def __init__(
        self,
        data: list[dict],
        center: tuple[float, float],
        radius: float,
        color_map: Optional[dict] = None,
        fallback_palette: Optional[list] = None,
        donut_ratio: float = 0.0,
        animation_duration: float = 1.5,  # seconds per frame transition
        show_center_label: bool = True,
        show_slice_labels: bool = True,
        show_legend: bool = True,
        label_min_pct: float = 2.0,       # hide labels on slices < this %
        bg_color: tuple = (18, 22, 30),
    ):
        """
        Args:
            data: Time series from data_loader — list of {timestamp, display_label, values: {cat: val}}
            center: (x, y) center of the pie on screen.
            radius: Pie radius in pixels.
            color_map: Optional dict mapping category names → (R, G, B).
            fallback_palette: Optional list of (R, G, B) for un-mapped categories.
            donut_ratio: 0.0 = full pie, 0.4 = donut hole at 40% radius.
            animation_duration: Seconds to transition between frames.
            show_center_label: Draw timestamp in center.
            show_slice_labels: Draw labels on/around slices.
            show_legend: Draw a legend to the right of the pie.
            label_min_pct: Minimum percentage to show a slice label.
            bg_color: Background color for the chart area (used for antialiasing).
        """
        if len(data) < 2:
            raise ValueError("Need at least 2 data frames for animation")

        self._data = data
        self.center = center
        self.cx, self.cy = center
        self.radius = radius
        self.color_map = color_map or {}
        self.fallback_palette = fallback_palette or CATEGORICAL_10
        self.donut_ratio = donut_ratio
        self.animation_duration = animation_duration
        self.show_center_label = show_center_label
        self.show_slice_labels = show_slice_labels
        self.show_legend = show_legend
        self.label_min_pct = label_min_pct
        self.bg_color = bg_color

        # Animation state
        self._frame_idx = 0        # current from-frame
        self._t = 0.0              # interpolation progress [0, 1]
        self._paused = False

        # Cached computed slice data for current render
        self._slices: list[dict] = []

    # ── Public API ─────────────────────────────────────────────────────────

    def advance(self, dt: float, speed: float = 1.0):
        """
        Advance the animation by dt seconds.

        Call this every frame from your plugin's update().

        Args:
            dt: Delta time in seconds.
            speed: Multiplier — 1.0 = real time, 2.0 = double speed.
        """
        if self._paused:
            return

        self._t += dt * speed / self.animation_duration

        while self._t >= 1.0 and self._frame_idx < len(self._data) - 2:
            self._t -= 1.0
            self._frame_idx += 1

        # Clamp at end
        if self._frame_idx >= len(self._data) - 1:
            self._frame_idx = len(self._data) - 2
            self._t = min(self._t, 1.0)

        self._compute_slices()

    def draw(self, screen: pygame.Surface, fonts=None):
        """
        Draw the pie chart onto the screen.

        Args:
            screen: pygame surface to draw on.
            fonts: Optional FontManager for text rendering.
        """
        # Draw slices
        for sl in self._slices:
            self._draw_slice(screen, sl)

        # Donut hole
        if self.donut_ratio > 0:
            hole_r = int(self.radius * self.donut_ratio)
            pygame.draw.circle(screen, self.bg_color, (int(self.cx), int(self.cy)), hole_r)
            pygame.draw.circle(screen, (60, 66, 76), (int(self.cx), int(self.cy)), hole_r, 1)

        # Labels (drawn after slices so they sit on top)
        if self.show_slice_labels and fonts:
            self._draw_labels(screen, fonts)

        # Center timestamp
        if self.show_center_label:
            self._draw_center_label(screen, fonts)

        # Legend
        if self.show_legend and fonts:
            self._draw_legend(screen, fonts)

    def pause(self):
        """Pause the animation."""
        self._paused = True

    def resume(self):
        """Resume the animation."""
        self._paused = False

    def restart(self):
        """Restart from the beginning."""
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

    @property
    def current_label(self) -> str:
        """The display label for the current time period."""
        return self._data[self._frame_idx].get("display_label", "")

    @property
    def is_finished(self) -> bool:
        """True if the animation has reached the final frame."""
        return self._frame_idx >= len(self._data) - 2 and self._t >= 1.0

    # ── Internal: slice computation ────────────────────────────────────────

    def _compute_slices(self):
        """Compute interpolated slice angles for the current animation state."""
        frame_a = self._data[self._frame_idx]
        frame_b = self._data[min(self._frame_idx + 1, len(self._data) - 1)]

        values_a = frame_a.get("values", {})
        values_b = frame_b.get("values", {})

        total_a = sum(values_a.values()) or 1.0
        total_b = sum(values_b.values()) or 1.0

        # Gather all categories present in either frame
        all_categories = set(values_a.keys()) | set(values_b.keys())

        # Build interpolated angles
        eased_t = ease_in_out_cubic(self._t)

        slices = []
        for idx, cat in enumerate(sorted(all_categories)):
            val_a = values_a.get(cat, 0.0)
            val_b = values_b.get(cat, 0.0)

            pct_a = (val_a / total_a) * 100.0
            pct_b = (val_b / total_b) * 100.0

            angle_a = (val_a / total_a) * 360.0
            angle_b = (val_b / total_b) * 360.0

            # Interpolate
            angle = lerp(angle_a, angle_b, eased_t)
            pct = lerp(pct_a, pct_b, eased_t)
            value = lerp(val_a, val_b, eased_t)

            # Color
            color_a = get_color(cat, self.color_map, self.fallback_palette, idx)
            color_b = color_a  # default: color doesn't change
            color = color_a

            # Fade effect for entering/exiting categories
            alpha = 255
            if val_a == 0 and val_b > 0:
                # Entering: fade in
                alpha = int(255 * eased_t)
            elif val_a > 0 and val_b == 0:
                # Exiting: fade out
                alpha = int(255 * (1.0 - eased_t))

            slices.append({
                "category": cat,
                "angle": angle,
                "pct": pct,
                "value": value,
                "color": color,
                "alpha": clamp(alpha, 0, 255),
                "entering": val_a == 0 and val_b > 0,
                "exiting": val_a > 0 and val_b == 0,
            })

        # Sort by angle descending so large slices are drawn first (stable visual)
        slices.sort(key=lambda s: s["angle"], reverse=True)

        # Compute cumulative start angles
        cum = -90.0  # start at 12 o'clock
        for sl in slices:
            sl["start_angle"] = cum
            sl["end_angle"] = cum + sl["angle"]
            cum += sl["angle"]

        self._slices = slices

    # ── Internal: drawing ──────────────────────────────────────────────────

    def _draw_slice(self, screen: pygame.Surface, sl: dict):
        """Draw a single pie slice with glow effect."""
        angle = sl["angle"]
        if angle < 0.1:
            return  # skip near-zero slices

        color = sl["color"]
        alpha = sl["alpha"]

        # Apply alpha to color
        if alpha < 255:
            color = (
                int(color[0] * alpha / 255),
                int(color[1] * alpha / 255),
                int(color[2] * alpha / 255),
            )

        # Draw filled arc (pie slice)
        rect = pygame.Rect(
            self.cx - self.radius, self.cy - self.radius,
            self.radius * 2, self.radius * 2,
        )

        # Pygame's draw.arc is too thin. We need filled arcs.
        # Strategy: draw the arc as a polygon of points along the circle.
        points = self._arc_points(sl["start_angle"], sl["end_angle"])
        if len(points) >= 3:
            pygame.draw.polygon(screen, color, points)
            # Thin border between slices
            border_color = (
                min(255, color[0] + 30),
                min(255, color[1] + 30),
                min(255, color[2] + 30),
            )
            pygame.draw.polygon(screen, border_color, points, 1)

    def _arc_points(self, start_deg: float, end_deg: float) -> list[tuple]:
        """
        Generate polygon points for a pie slice arc.

        Returns a list of (x, y) points: center → arc → center, forming
        a closed polygon for pygame.draw.polygon.
        """
        sweep = abs(end_deg - start_deg)
        # Number of segments: enough for smooth curves
        num_segments = max(3, int(sweep / 3.0))

        points = [(self.cx, self.cy)]  # center point

        for i in range(num_segments + 1):
            t = i / num_segments
            angle_deg = start_deg + t * (end_deg - start_deg)
            rad = math.radians(angle_deg)
            x = self.cx + self.radius * math.cos(rad)
            y = self.cy + self.radius * math.sin(rad)
            points.append((x, y))

        return points

    def _draw_center_label(self, screen: pygame.Surface, fonts):
        """Draw the current timestamp in the center of the pie."""
        if fonts is None:
            return

        frame = self._data[min(self._frame_idx, len(self._data) - 1)]
        label_text = frame.get("display_label", "")

        # If transitioning heavily, show the next frame's label
        if self._t > 0.6 and self._frame_idx < len(self._data) - 1:
            label_text = self._data[self._frame_idx + 1].get("display_label", "")

        # Draw year large, month smaller
        parts = label_text.split(" ")
        year = parts[-1] if parts else label_text
        month = " ".join(parts[:-1]) if len(parts) > 1 else ""

        font_year = fonts.title(bold=True)
        font_month = fonts.body()

        # Year
        year_surf = font_year.render(year, True, (240, 240, 245))
        year_rect = year_surf.get_rect(center=(self.cx, self.cy))
        screen.blit(year_surf, year_rect)

        # Month (above the year if donut, below if full pie)
        if month:
            if self.donut_ratio > 0:
                # Donut: month above year inside the hole
                month_surf = font_month.render(month, True, (180, 190, 200))
                month_rect = month_surf.get_rect(
                    center=(self.cx, self.cy - year_surf.get_height() // 2 - 8)
                )
                screen.blit(month_surf, month_rect)
            else:
                # Full pie: month below year
                month_surf = font_month.render(month, True, (180, 190, 200))
                month_rect = month_surf.get_rect(
                    center=(self.cx, self.cy + year_surf.get_height() // 2 + 6)
                )
                screen.blit(month_surf, month_rect)

    def _draw_labels(self, screen: pygame.Surface, fonts):
        """Draw category labels on/around each slice."""
        if fonts is None:
            return

        font = fonts.label(bold=True)

        for sl in self._slices:
            if sl["pct"] < self.label_min_pct:
                continue

            label_text = format_slice_label(
                sl["category"],
                sl["value"],
                sl["pct"],
                show_category=True,
                show_percent=True,
            )

            label_surf = font.render(label_text, True, (240, 240, 245))
            lw, lh = label_surf.get_size()

            # Decide placement
            sweep = abs(sl["end_angle"] - sl["start_angle"])
            if sweep > 40:
                # Inside label
                mid = (sl["start_angle"] + sl["end_angle"]) / 2.0
                r = self.radius * 0.62
                rad = math.radians(mid)
                lx = self.cx + r * math.cos(rad) - lw / 2
                ly = self.cy + r * math.sin(rad) - lh / 2
                screen.blit(label_surf, (lx, ly))
            else:
                # Outside label with leader line
                mid = (sl["start_angle"] + sl["end_angle"]) / 2.0
                rad = math.radians(mid)

                # Leader line anchor at edge of pie
                ax = self.cx + (self.radius + 4) * math.cos(rad)
                ay = self.cy + (self.radius + 4) * math.sin(rad)

                # Label position outside
                lx = self.cx + (self.radius + 18) * math.cos(rad) - lw / 2
                ly = self.cy + (self.radius + 18) * math.sin(rad) - lh / 2

                # Adjust horizontal alignment
                if math.cos(rad) > 0:
                    lx = ax + 10
                else:
                    lx = ax - lw - 10

                # Leader line
                line_color = sl["color"]
                if sl["alpha"] < 255:
                    line_color = (
                        int(line_color[0] * sl["alpha"] / 255),
                        int(line_color[1] * sl["alpha"] / 255),
                        int(line_color[2] * sl["alpha"] / 255),
                    )
                pygame.draw.line(screen, line_color, (ax, ay), (lx + lw // 2, ly + lh // 2), 1)

                screen.blit(label_surf, (lx, ly))

    def _draw_legend(self, screen: pygame.Surface, fonts):
        """Draw a legend to the right of the pie."""
        if fonts is None or not self._slices:
            return

        font = fonts.label()
        legend_x = int(self.cx + self.radius + 30)
        legend_y = int(self.cy - len(self._slices) * 14)

        # Clamp legend to stay on screen
        screen_w = screen.get_width()
        if legend_x + 200 > screen_w:
            legend_x = screen_w - 210

        for i, sl in enumerate(self._slices):
            if sl["angle"] < 0.5:
                continue

            y = legend_y + i * 28
            if y < 20 or y > screen.get_height() - 40:
                continue

            # Color swatch
            color = sl["color"]
            if sl["alpha"] < 255:
                color = (
                    int(color[0] * sl["alpha"] / 255),
                    int(color[1] * sl["alpha"] / 255),
                    int(color[2] * sl["alpha"] / 255),
                )
            pygame.draw.rect(screen, color, (legend_x, y, 16, 16), border_radius=3)
            pygame.draw.rect(screen, (80, 85, 92), (legend_x, y, 16, 16), 1, border_radius=3)

            # Label
            label = font.render(
                f"{sl['category']}  {sl['pct']:.1f}%",
                True, (210, 215, 220),
            )
            screen.blit(label, (legend_x + 24, y - 1))
