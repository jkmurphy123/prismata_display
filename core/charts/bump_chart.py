"""
AnimatedBumpChart — ranked entities with smooth bezier connectors.

Entities slide up and down as their rank changes. Curved connector lines
between time points make rank transitions visually clear. New entrants
fade in from the edge, departing ones fade out.

This is the "bump chart" popularized by data journalists for showing
how rankings evolve over time (music genres, sports teams, brands, etc.).

Usage:
    chart = AnimatedBumpChart(
        data=time_series,
        x=100, y=60,
        width=900, height=550,
        max_ranks=10,
        color_map={"Rock": (220,60,60), "Pop": (60,160,220), ...},
    )
    chart.advance(dt, speed=1.0)
    chart.draw(screen, fonts)
"""

import math
from typing import Optional

import pygame

from core.transitions import ease_in_out_cubic, lerp, clamp
from core.color_schemes import get_color, CATEGORICAL_10


class AnimatedBumpChart:
    """
    Rank bump chart with bezier-curved connectors.
    """

    def __init__(
        self,
        data: list[dict],
        x: float,
        y: float,
        width: float,
        height: float,
        max_ranks: int = 10,
        color_map: Optional[dict] = None,
        fallback_palette: Optional[list] = None,
        animation_duration: float = 1.8,
        show_labels: bool = True,
        show_timestamp: bool = True,
        show_grid: bool = True,
        line_width: int = 3,
        dot_radius: int = 5,
        curve_tension: float = 0.4,
        bg_color: tuple = (18, 22, 30),
        grid_color: tuple = (40, 44, 52),
    ):
        """
        Args:
            data: Time series — {timestamp, display_label, values: {cat: val}}
            x, y: Top-left of chart area.
            width, height: Chart dimensions.
            max_ranks: Maximum number of ranks to show (top N).
            color_map: Category → (R, G, B).
            fallback_palette: Fallback colors.
            animation_duration: Seconds per frame transition.
            show_labels: Draw category labels next to dots.
            show_timestamp: Draw timestamp.
            show_grid: Draw rank grid lines.
            line_width: Width of connector lines.
            dot_radius: Radius of rank dots.
            curve_tension: Bezier curve tension (0=straight, 0.5=pronounced curve).
            bg_color: Chart background.
            grid_color: Grid line color.
        """
        if len(data) < 2:
            raise ValueError("Need at least 2 data frames")

        self._data = data
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.max_ranks = max_ranks
        self.color_map = color_map or {}
        self.fallback_palette = fallback_palette or CATEGORICAL_10
        self.animation_duration = animation_duration
        self.show_labels = show_labels
        self.show_timestamp = show_timestamp
        self.show_grid = show_grid
        self.line_width = line_width
        self.dot_radius = dot_radius
        self.curve_tension = curve_tension
        self.bg_color = bg_color
        self.grid_color = grid_color

        # Animation state
        self._frame_idx = 0
        self._t = 0.0
        self._paused = False

        # Build rank history: for each entity, list of (frame_index, rank)
        self._rank_history: dict[str, list[tuple[int, int]]] = {}
        self._build_rank_history()

        # Cached entities for current render
        self._entities: list[dict] = []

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

        self._compute_positions()

    def draw(self, screen: pygame.Surface, fonts=None):
        """Draw the bump chart."""
        # Chart background
        chart_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(screen, self.bg_color, chart_rect)
        pygame.draw.rect(screen, self.grid_color, chart_rect, 1)

        # Grid lines for each rank
        if self.show_grid:
            self._draw_grid(screen)

        # Rank labels on the left
        if fonts:
            self._draw_rank_labels(screen, fonts)

        # Connector lines first (behind dots)
        self._draw_connectors(screen)

        # Dots and labels on top
        for ent in self._entities:
            self._draw_entity(screen, ent, fonts)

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

    # ── Internal: rank history ─────────────────────────────────────────────

    def _build_rank_history(self):
        """Pre-compute ranks for each entity at each time frame."""
        for fi, frame in enumerate(self._data):
            values = frame.get("values", {})
            sorted_items = sorted(values.items(), key=lambda kv: kv[1], reverse=True)
            for rank, (cat, _) in enumerate(sorted_items):
                if rank >= self.max_ranks:
                    break
                if cat not in self._rank_history:
                    self._rank_history[cat] = []
                self._rank_history[cat].append((fi, rank))

    def _get_rank(self, cat: str, frame_idx: int) -> Optional[int]:
        """Get an entity's rank at a given frame, or None if not present."""
        history = self._rank_history.get(cat, [])
        for fi, rank in history:
            if fi == frame_idx:
                return rank
        return None

    # ── Internal: position computation ─────────────────────────────────────

    def _compute_positions(self):
        """Compute interpolated screen positions for the current animation state."""
        eased_t = ease_in_out_cubic(self._t)

        plot_left = self.x + self.width * 0.08
        plot_right = self.x + self.width * 0.95
        plot_top = self.y + self.height * 0.06
        plot_bottom = self.y + self.height * 0.92
        rank_space = (plot_bottom - plot_top) / max(1, self.max_ranks - 1)

        # Current and next frame values
        frame_a = self._data[self._frame_idx]
        frame_b = self._data[min(self._frame_idx + 1, len(self._data) - 1)]
        values_a = frame_a.get("values", {})
        values_b = frame_b.get("values", {})

        # All entities present in either frame
        all_entities = set(values_a.keys()) | set(values_b.keys())

        entities = []
        for idx, cat in enumerate(all_entities):
            rank_a = self._get_rank(cat, self._frame_idx)
            rank_b = self._get_rank(cat, min(self._frame_idx + 1, len(self._data) - 1))

            # Interpolate rank
            if rank_a is None and rank_b is not None:
                # Entering: start from off-screen (below last rank)
                entry_rank = self.max_ranks + 1
                rank = lerp(entry_rank, rank_b, eased_t)
                entering = True
                exiting = False
            elif rank_b is None and rank_a is not None:
                # Exiting: slide off-screen
                exit_rank = self.max_ranks + 1
                rank = lerp(rank_a, exit_rank, eased_t)
                entering = False
                exiting = True
            elif rank_a is None and rank_b is None:
                continue
            else:
                rank = lerp(rank_a, rank_b, eased_t)
                entering = False
                exiting = False

            # Screen position
            py = plot_top + rank * rank_space
            px = plot_right  # current frame is at right edge

            # Value for sizing / importance
            va = values_a.get(cat, 0)
            vb = values_b.get(cat, 0)
            value = lerp(va, vb, eased_t)

            # Color
            color = get_color(cat, self.color_map, self.fallback_palette, idx)

            # Alpha
            alpha = 255
            if entering:
                alpha = int(255 * eased_t)
            elif exiting:
                alpha = int(255 * (1.0 - eased_t))
            alpha = clamp(alpha, 0, 255)

            # Previous screen position (for connector drawing)
            prev_rank = self._get_rank(cat, max(0, self._frame_idx - 1))
            if prev_rank is None:
                prev_rank = rank  # no history, just use current

            entities.append({
                "category": cat,
                "rank": rank,
                "value": value,
                "x": px,
                "y": py,
                "color": color,
                "alpha": alpha,
                "entering": entering,
                "exiting": exiting,
                "prev_rank": prev_rank,
            })

        self._entities = entities

    # ── Internal: drawing ──────────────────────────────────────────────────

    def _draw_grid(self, screen: pygame.Surface):
        """Draw horizontal lines for each rank."""
        plot_left = self.x + self.width * 0.08
        plot_right = self.x + self.width * 0.95
        plot_top = self.y + self.height * 0.06
        plot_bottom = self.y + self.height * 0.92
        rank_space = (plot_bottom - plot_top) / max(1, self.max_ranks - 1)

        for r in range(self.max_ranks):
            gy = plot_top + r * rank_space
            if r == 0:
                alpha = 80
            else:
                alpha = 25
            pygame.draw.line(
                screen, (*self.grid_color[:3], alpha),
                (plot_left, gy), (plot_right, gy), 1,
            )

    def _draw_rank_labels(self, screen: pygame.Surface, fonts):
        """Draw '#1', '#2', etc. on the left."""
        font = fonts.label(bold=False)
        plot_left = self.x + self.width * 0.08
        plot_top = self.y + self.height * 0.06
        plot_bottom = self.y + self.height * 0.92
        rank_space = (plot_bottom - plot_top) / max(1, self.max_ranks - 1)

        for r in range(self.max_ranks):
            gy = plot_top + r * rank_space
            label = font.render(f"#{r + 1}", True, (140, 145, 155))
            screen.blit(label, (plot_left - label.get_width() - 8, gy - label.get_height() // 2))

    def _draw_connectors(self, screen: pygame.Surface):
        """Draw bezier curves connecting each entity's historical positions."""
        plot_left = self.x + self.width * 0.08
        plot_right = self.x + self.width * 0.95
        plot_top = self.y + self.height * 0.06
        plot_bottom = self.y + self.height * 0.92
        rank_space = (plot_bottom - plot_top) / max(1, self.max_ranks - 1)

        # Compute X spacing between frames
        frame_spacing = (plot_right - plot_left) / max(1, len(self._data) - 1)

        for ent in self._entities:
            if ent["alpha"] < 30:
                continue

            cat = ent["category"]
            history = self._rank_history.get(cat, [])
            if len(history) < 2:
                continue

            color = ent["color"]
            alpha = ent["alpha"]

            # Build screen-space points for all historical frames up to current
            points = []
            for fi, rank in history:
                if fi > self._frame_idx + 1:
                    break
                px = plot_left + fi * frame_spacing
                py = plot_top + rank * rank_space
                points.append((px, py))

            # Add the current interpolated point
            if points:
                points[-1] = (ent["x"], ent["y"])

            if len(points) < 2:
                continue

            # Draw bezier curve for each segment
            for i in range(len(points) - 1):
                x1, y1 = points[i]
                x2, y2 = points[i + 1]

                # Skip if too close (nearly zero length)
                if abs(x2 - x1) < 2:
                    continue

                # Control points for bezier
                dx = (x2 - x1) * self.curve_tension
                cx1 = x1 + dx
                cy1 = y1
                cx2 = x2 - dx
                cy2 = y2

                # Draw bezier as series of short line segments
                self._draw_bezier_segment(
                    screen, (x1, y1), (cx1, cy1), (cx2, cy2), (x2, y2),
                    color, alpha,
                )

    def _draw_bezier_segment(
        self,
        screen: pygame.Surface,
        p0: tuple, p1: tuple, p2: tuple, p3: tuple,
        color: tuple, alpha: int,
    ):
        """Draw a cubic bezier segment using 20 line segments."""
        segments = 20
        prev_x, prev_y = p0

        for i in range(1, segments + 1):
            t = i / segments
            # Cubic bezier formula
            u = 1 - t
            x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]

            if alpha < 255:
                c = (
                    int(color[0] * alpha / 255),
                    int(color[1] * alpha / 255),
                    int(color[2] * alpha / 255),
                )
            else:
                c = color

            pygame.draw.line(
                screen, c,
                (int(prev_x), int(prev_y)),
                (int(x), int(y)),
                self.line_width,
            )
            prev_x, prev_y = x, y

    def _draw_entity(self, screen: pygame.Surface, ent: dict, fonts):
        """Draw a single entity's dot and label."""
        if ent["alpha"] < 20:
            return

        color = ent["color"]
        alpha = ent["alpha"]

        if alpha < 255:
            c = (
                int(color[0] * alpha / 255),
                int(color[1] * alpha / 255),
                int(color[2] * alpha / 255),
            )
        else:
            c = color

        px, py = int(ent["x"]), int(ent["y"])

        # Glow
        glow_r = self.dot_radius + 3
        glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*c, 60), (glow_r, glow_r), glow_r)
        screen.blit(glow, (px - glow_r, py - glow_r))

        # Dot
        pygame.draw.circle(screen, c, (px, py), self.dot_radius)
        pygame.draw.circle(screen, (255, 255, 255), (px, py), max(1, self.dot_radius - 2))

        # Label
        if self.show_labels and fonts and alpha > 80:
            label_font = fonts.label(bold=True)
            label_surf = label_font.render(ent["category"], True, (230, 235, 245))
            # Position label to the left of the dot
            lx = px - self.dot_radius - label_surf.get_width() - 6
            ly = py - label_surf.get_height() // 2

            # If too close to left edge, put it on the right
            if lx < self.x + 5:
                lx = px + self.dot_radius + 6

            screen.blit(label_surf, (lx, ly))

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
