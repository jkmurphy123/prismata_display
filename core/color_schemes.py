"""
Pre-built color palettes for data visualizations.

Each palette is a list of (R, G, B) tuples. Plugins can use these directly
or define their own category→color mappings.
"""

# ── Categorical palettes (for pie charts, stacked bars, etc.) ─────────────────

# 10-color palette (Tableau-inspired, colorblind-friendly)
CATEGORICAL_10 = [
    (78, 121, 167),    # blue
    (242, 142, 43),    # orange
    (225, 87, 89),     # red
    (118, 183, 178),   # teal
    (89, 161, 79),     # green
    (237, 201, 72),    # yellow
    (176, 122, 161),   # purple
    (255, 157, 167),   # pink
    (156, 117, 95),    # brown
    (186, 176, 172),   # gray
]

# 20-color extended palette
CATEGORICAL_20 = CATEGORICAL_10 + [
    (100, 180, 220),   # light blue
    (255, 190, 100),   # light orange
    (200, 100, 100),   # muted red
    (80, 160, 150),    # dark teal
    (130, 200, 100),   # light green
    (220, 220, 100),   # light yellow
    (200, 140, 180),   # light purple
    (255, 180, 180),   # light pink
    (180, 140, 120),   # light brown
    (160, 160, 170),   # light gray
]

# ── Specifically tuned for browser market share ───────────────────────────────

# Matches the iconic browser colors from the Reddit post
BROWSER_COLORS = {
    "Chrome": (66, 133, 244),          # Google blue
    "Firefox": (255, 149, 0),          # Firefox orange
    "Safari": (0, 172, 237),           # Safari blue
    "Edge": (0, 120, 215),             # Edge blue
    "Edge Legacy": (0, 120, 180),      # Old Edge
    "Internet Explorer": (0, 120, 215), # IE blue (same as Edge)
    "IE": (0, 120, 215),               # IE shorthand
    "Opera": (255, 27, 45),            # Opera red
    "Netscape": (0, 100, 150),         # Netscape teal
    "Other": (156, 156, 156),          # Gray for "other"
    "Mozilla": (200, 100, 50),         # Early Mozilla
    "AOL": (50, 100, 180),             # AOL blue
}

# ── Background themes ─────────────────────────────────────────────────────────

DARK_THEME = {
    "bg": (18, 22, 30),
    "text": (230, 230, 235),
    "text_secondary": (150, 155, 165),
    "grid": (40, 44, 52),
}

LIGHT_THEME = {
    "bg": (245, 245, 248),
    "text": (30, 30, 35),
    "text_secondary": (130, 130, 140),
    "grid": (210, 210, 215),
}


def get_color(category: str, color_map: dict = None, fallback_palette: list = None, index: int = 0) -> tuple:
    """
    Resolve a color for a category.

    Priority: color_map dict → fallback_palette[index % len] → gray.

    Args:
        category: Category name to look up.
        color_map: Optional dict mapping category names → (R, G, B).
        fallback_palette: Optional list of (R, G, B) for cycling.
        index: Position in the palette cycle if no map entry.

    Returns:
        (R, G, B) tuple.
    """
    if color_map and category in color_map:
        return color_map[category]
    if fallback_palette:
        return fallback_palette[index % len(fallback_palette)]
    return (150, 150, 150)


def hex_to_rgb(hex_str: str) -> tuple:
    """Convert '#RRGGBB' or 'RRGGBB' to (R, G, B)."""
    hex_str = hex_str.lstrip("#")
    return (
        int(hex_str[0:2], 16),
        int(hex_str[2:4], 16),
        int(hex_str[4:6], 16),
    )
