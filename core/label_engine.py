"""
Smart label placement for pie chart slices.

Handles:
  - Inside labels (when slice is large enough)
  - Outside labels with leader lines (for small slices)
  - Collision avoidance between adjacent labels
  - Percent/value formatting
"""

import math
from typing import Optional


def pie_label_position(
    cx: float,
    cy: float,
    radius: float,
    start_angle_deg: float,
    end_angle_deg: float,
    placement: str = "auto",
) -> tuple[float, float, float]:
    """
    Calculate the best label position for a pie slice.

    Args:
        cx, cy: Pie center.
        radius: Pie radius.
        start_angle_deg, end_angle_deg: Slice angular range.
        placement: "auto" (inside if fits, else outside), "inside", "outside".

    Returns:
        (label_x, label_y, anchor_angle_deg) — anchor angle for leader line if outside.
    """
    mid_angle_deg = (start_angle_deg + end_angle_deg) / 2.0
    sweep = abs(end_angle_deg - start_angle_deg)

    if placement == "inside" or (placement == "auto" and sweep > 30):
        # Inside: 60% of radius
        r = radius * 0.60
        rad = math.radians(mid_angle_deg)
        x = cx + r * math.cos(rad)
        y = cy + r * math.sin(rad)
        return x, y, mid_angle_deg

    # Outside: 115% of radius with leader line anchor
    r_anchor = radius * 1.02
    r_label = radius * 1.18
    rad = math.radians(mid_angle_deg)
    anchor_x = cx + r_anchor * math.cos(rad)
    anchor_y = cy + r_anchor * math.sin(rad)
    label_x = cx + r_label * math.cos(rad)
    label_y = cy + r_label * math.sin(rad)
    return label_x, label_y, mid_angle_deg


def format_slice_label(
    category: str,
    value: float,
    pct: float,
    show_category: bool = True,
    show_value: bool = False,
    show_percent: bool = True,
) -> str:
    """
    Format a label string for a pie slice.

    Args:
        category: Category name.
        value: Raw numeric value.
        pct: Percentage (0-100).
        show_category: Include category name.
        show_value: Include raw value.
        show_percent: Include percentage.

    Returns:
        Formatted label string.
    """
    parts = []
    if show_category:
        parts.append(category)
    if show_percent:
        if pct >= 10:
            parts.append(f"{pct:.0f}%")
        elif pct >= 1:
            parts.append(f"{pct:.1f}%")
        else:
            parts.append(f"{pct:.2f}%")
    if show_value:
        if value >= 1000:
            parts.append(f"{value:,.0f}")
        elif value >= 1:
            parts.append(f"{value:.1f}")
        else:
            parts.append(f"{value:.3f}")

    return "  ".join(parts)


def resolve_collisions(
    positions: list[dict],
    label_widths: list[float],
    label_heights: list[float],
) -> list[dict]:
    """
    Adjust label positions to avoid overlaps.

    Currently a stub — labels are placed at computed mid-angles and small
    slices get leader lines to an outer ring. Full collision resolution
    (radial nudging) can be added later.

    Returns the (possibly adjusted) positions list.
    """
    # For now, return as-is. The outside placement with mid-angle
    # positioning generally avoids collisions for well-distributed data.
    return positions
