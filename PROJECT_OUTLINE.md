# Data Viz Kiosk — Project Outline

## Concept

A kiosk app that displays full-screen animated data visualizations, controlled by a
single rotary knob. Each "plugin" is a self-contained visualization (e.g., browser
market share pie chart, global temperature line chart). Plugins are registered in
a master config file — adding or removing a plugin is just a JSON edit. Screen
orientation and resolution are configured once; no plugin code ever needs to change.

Inspired by the Reddit post showing browser market share as an animated pie chart
(Jan 1994 – Mar 2022), the goal is to turn static data tables into visually
striking, living displays that cycle on a kiosk screen.

## Technology Choice: Python + Pygame

Staying close to the proven mode_manager reference architecture:

- **Pygame** handles fullscreen rendering, event loop, and input — one window forever,
  all plugins draw to the same shared surface. Pygame's 2D primitives are more than
  capable of smooth pie/bar/line animations at 60 fps.
- **Python** keeps the plugin system simple (dynamic imports, dict configs).
- **gpiozero** for the rotary encoder input (same as mode_manager).
- No browser, no Electron, no GPU pipeline complexity — just a focused
  single-process app that runs forever on a Raspberry Pi or any Linux box.

The "secret sauce" for the animations is simple: each plugin holds a time-series
dataset, and the core chart components interpolate smoothly between data frames using
eased lerp. This gives the morphing pie slice effect from the Reddit video.

## Folder Structure

```
data_viz_kiosk/
│
├── controller.py                  # Main launcher (like mode_controller.py)
│                                  #   - Loads registry + config
│                                  #   - Creates single pygame fullscreen window
│                                  #   - Runs event loop (60 fps)
│                                  #   - Reads rotary encoder for plugin switching
│                                  #   - Crossfade transitions between plugins
│
├── plugins_registry.json          # Defines what plugin TYPES exist
│                                  #   type_name → entrypoint + defaults + schema
│
├── plugins_config.json            # Defines which plugin INSTANCES are active
│                                  #   slot_number → type + per-instance params
│                                  #   (supports multiple instances of same type)
│
├── plugins_config_landscape.json  # Alt config for landscape displays
├── plugins_config_portrait.json   # Alt config for portrait displays
│
├── requirements.txt               # pygame, gpiozero, numpy (if needed)
│
├── core/                          # SHARED FRAMEWORK — all plugins import from here
│   ├── __init__.py
│   │
│   ├── plugin_base.py             # Abstract base class all plugins must implement
│   │                              #   __init__(config), enter(ctrl), exit(),
│   │                              #   handle_event(e), update(dt), render(screen)
│   │
│   ├── charts/                    # Reusable animated chart components
│   │   ├── __init__.py
│   │   ├── pie_chart.py           # AnimatedPieChart
│   │   │                          #   - Smooth slice-size interpolation
│   │   │                          #   - Donut hole option
│   │   │                          #   - Auto-legend with color swatches
│   │   │                          #   - Center label (e.g., year/date)
│   │   │                          #   - Entry/exit animations per slice
│   │   │
│   │   ├── bar_chart.py           # AnimatedBarChart (racing bars)
│   │   │                          #   - Horizontal or vertical
│   │   │                          #   - Smooth rank changes (bars swap positions)
│   │   │                          #   - Value labels that count up/down
│   │   │
│   │   ├── line_chart.py          # AnimatedLineChart
│   │   │                          #   - Progressive reveal (draws line over time)
│   │   │                          #   - Multiple series with distinct colors
│   │   │                          #   - Dot markers at data points
│   │   │                          #   - Gradual axis scale changes
│   │   │
│   │   ├── area_chart.py          # AnimatedStackedArea
│   │   │                          #   - Layers build up/down smoothly
│   │   │                          #   - Gradient fills between series
│   │   │
│   │   └── bump_chart.py          # AnimatedBumpChart
│   │                              #   - Ranked entities sliding up/down
│   │                              #   - Curved connector lines (bezier)
│   │                              #   - New entrants fade in, departed fade out
│   │
│   ├── transitions.py             # Shared visual effects
│   │                              #   - ease_in_out_cubic(t), lerp(a, b, t)
│   │                              #   - NumberEaser (smooth counting animation)
│   │                              #   - alpha_fade(surface, alpha)
│   │
│   ├── color_schemes.py           # Pre-built palettes
│   │                              #   - CATEGORICAL_10, CATEGORICAL_20
│   │                              #   - DARK_THEME_BG, LIGHT_THEME_BG
│   │                              #   - Each plugin can override or bring its own
│   │
│   ├── label_engine.py            # Smart label placement
│   │                              #   - Pie slice labels (inside/outside)
│   │                              #   - Collision avoidance
│   │                              #   - Leader lines for small slices
│   │
│   ├── data_loader.py             # Load datasets from CSV/JSON
│   │                              #   - Auto-detect date format
│   │                              #   - Pivot wide→long format for time series
│   │                              #   - Cache parsed data
│   │
│   └── fonts.py                   # Centralized font management
│                                  #   - Auto-scale fonts to screen size
│                                  #   - Title / subtitle / body / label tiers
│
├── plugins/                       # PLUGINS — one folder per visualization
│   │
│   ├── browser_market_share/      # FIRST PLUGIN (matching the Reddit post)
│   │   ├── __init__.py
│   │   ├── plugin.py              # BrowserSharePlugin(DataVizPlugin)
│   │   │                          #   - Loads browser CSV
│   │   │                          #   - Uses core.charts.pie_chart
│   │   │                          #   - Maps browser names → colors
│   │   │                          #   - Shows year in center, legend on side
│   │   ├── config.json            # Plugin defaults (speed, colors, etc.)
│   │   └── data/
│   │       └── browser_share.csv  # Year | Browser | Share
│   │
│   ├── os_market_share/           # Same pie chart, different dataset
│   │   ├── __init__.py
│   │   ├── plugin.py
│   │   ├── config.json
│   │   └── data/
│   │       └── os_share.csv
│   │
│   ├── global_temperatures/       # Line chart: warming over time
│   │   ├── __init__.py
│   │   ├── plugin.py              # Uses core.charts.line_chart
│   │   ├── config.json
│   │   └── data/
│   │       └── temperatures.csv
│   │
│   ├── programming_languages/     # Racing bar chart (TIOBE-style)
│   │   ├── __init__.py
│   │   ├── plugin.py              # Uses core.charts.bar_chart
│   │   ├── config.json
│   │   └── data/
│   │       └── lang_popularity.csv
│   │
│   ├── music_genres/              # Bump chart: genre popularity ranks
│   │   ├── __init__.py
│   │   ├── plugin.py              # Uses core.charts.bump_chart
│   │   ├── config.json
│   │   └── data/
│   │       └── genre_ranks.csv
│   │
│   └── _template/                 # Copy this to start a new plugin
│       ├── __init__.py
│       ├── plugin.py              # Minimal working skeleton
│       ├── config.json
│       └── data/
│           └── README.md
│
└── README.md
```

## Plugin Interface Contract

Every plugin module must export a class inheriting from `core.plugin_base.DataVizPlugin`:

| Method | Signature | Purpose |
|--------|-----------|---------|
| `__init__` | `(self, config: dict)` | Receive merged config (registry defaults + instance overrides) |
| `enter` | `(self, controller)` | Called when plugin becomes active. Controller provides `.screen`, `.fonts`, `.clock`. Set up layout based on screen dimensions here. |
| `exit` | `(self)` | Clean up any resources. Called before next plugin's `enter`. |
| `handle_event` | `(self, event: pygame.Event)` | Forwarded pygame events. Most plugins ignore this. |
| `update` | `(self, dt: float)` | Called every frame with delta seconds. Advance animation state. |
| `render` | `(self, screen: pygame.Surface)` | Draw to the shared screen. Called every frame after `update`. |

Key principle: **No plugin creates its own display or window.** The controller owns one
pygame window forever. Plugins just draw to the surface they are given.

## Configuration System (mirrors mode_manager)

### plugins_registry.json
```json
{
  "settings": {
    "plugins_config_file": "plugins_config_portrait.json"
  },
  "types": {
    "browser_market_share": {
      "entrypoint": "plugins.browser_market_share.plugin:BrowserSharePlugin",
      "type_config": {
        "animation_speed": 1.0,
        "theme": "dark"
      },
      "required": ["data_file"],
      "optional": ["animation_speed", "theme", "title", "color_map"]
    }
  }
}
```

### plugins_config.json
```json
{
  "plugins": {
    "0": {
      "type": "browser_market_share",
      "data_file": "plugins/browser_market_share/data/browser_share.csv",
      "title": "Browser Market Share"
    },
    "1": {
      "type": "global_temperatures",
      "data_file": "plugins/global_temperatures/data/temperatures.csv",
      "title": "Global Temperature Anomaly"
    }
  }
}
```

## How a Plugin Uses Core Components (example: browser share)

```python
# plugins/browser_market_share/plugin.py
from core.plugin_base import DataVizPlugin
from core.charts.pie_chart import AnimatedPieChart
from core.data_loader import load_time_series
from core.color_schemes import CATEGORICAL_10

class BrowserSharePlugin(DataVizPlugin):
    def __init__(self, config):
        super().__init__(config)
        self.data = load_time_series(config["data_file"])
        self.pie = None          # Created in enter() when screen size is known
        self.year_label = None
        self.legend = None

    def enter(self, controller):
        # Screen dimensions are now known
        screen_w, screen_h = controller.screen.get_size()
        self.pie = AnimatedPieChart(
            data=self.data,
            center=(screen_w * 0.35, screen_h * 0.50),   # pie on left
            radius=min(screen_w, screen_h) * 0.35,
            color_map=CATEGORICAL_10,
            animation_speed=self.config.get("animation_speed", 1.0),
        )
        # ... set up legend, year label, etc.

    def update(self, dt):
        self.pie.advance(dt)       # Interpolate to next data frame

    def render(self, screen):
        screen.fill((20, 20, 30))  # Dark background
        self.pie.draw(screen)
        self.legend.draw(screen)
        self.year_label.draw(screen)
```

The plugin only worries about _layout_ and _which dataset_. The AnimatedPieChart
handles all the hard stuff: slice interpolation, smooth color transitions when
browsers enter/exit, label placement, and donut-hole year display.

## Animation Engine Design (core of the magic)

The `AnimatedPieChart` works like this internally:

1. **Data is a time series**: `[{timestamp, {category: value, ...}}, ...]`
2. **Two-frame interpolation**: At any moment, we are interpolating between
   `frame[N]` and `frame[N+1]` using a progress `t` that eases from 0→1.
3. **Slice angles**: For each category present in either frame, compute its
   angle in both frames, then lerp the angle. New categories grow from 0°;
   departing categories shrink to 0°.
4. **Radii**: Can optionally pulse or breathe.
5. **Colors**: If a new category enters, its color fades in. Same for exiting.
6. **Center text**: Shows the timestamp (e.g., "March 2002"), incrementing
   smoothly through months.

The same interpolation pattern applies to bar charts (bar lengths), line charts
(point positions), and bump charts (Y positions with bezier curves).

## Additional Plugin Ideas (beyond the first batch)

| Plugin | Chart Type | Data Source |
|--------|-----------|-------------|
| Smartphone OS share (iOS vs Android) | Pie chart | Public dataset |
| Energy production by source | Stacked area | Our World in Data |
| World population by continent | Pie chart | UN data |
| Movie box office by genre/year | Racing bars | IMDB / Box Office Mojo |
| Social media platform users | Line chart | Statista-style data |
| CPU/GPU benchmark history | Bump chart | PassMark data |
| Cryptocurrency market cap | Treemap / packed circles | CoinGecko API |
| Space launch counts by country | Stacked bar | Space Launch Report |
| Coffee price history | Line chart | Commodity data |
| Carbon emissions by country | Racing bars | Global Carbon Project |

## Runtime Behavior

1. **Start**: `python controller.py` → loads registry, loads config, creates
   fullscreen pygame window, starts on plugin 0.
2. **Rotary input**: Turning the knob left/right triggers a crossfade to the
   next/previous plugin. The crossfade is the same 0.2s black fade used in
   mode_manager.
3. **Auto-advance** (optional): A configurable timer can auto-cycle plugins
   every N minutes if desired.
4. **Data reload**: Some plugins could optionally re-fetch live data on each
   activation (e.g., crypto prices via API).
5. **Graceful errors**: If a plugin fails to load or throws during `render`,
   the controller catches it, displays a fallback screen ("Plugin Error —
   Check Logs"), and allows switching to the next plugin. The kiosk never
   crashes.

## What Makes This Different from mode_manager

| Aspect | mode_manager | data_viz_kiosk |
|--------|-------------|----------------|
| Content | Fantasy/sci-fi visual scenes | Real-world data visualizations |
| Rendering | Each mode does its own thing | Shared chart components |
| Code reuse | Minimal (copy-paste patterns) | Core library with importable charts |
| Data | Hardcoded or procedural | CSV/JSON datasets, pivot-ready |
| Plugin complexity | ~300 lines each | ~80-150 lines each (core does heavy lifting) |
| Layout | Each mode figures it out | Chart components auto-scale to screen |

## Development Roadmap

### Phase 1: Foundation (skeleton that runs)
- [ ] `controller.py` with pygame shell, registry/config loading, plugin switching
- [ ] `core/plugin_base.py` — DataVizPlugin ABC
- [ ] `core/data_loader.py` — CSV time-series parser
- [ ] `core/fonts.py` — Auto-scaling font system
- [ ] `core/transitions.py` — Easing functions, lerp, NumberEaser
- [ ] `plugins/_template/` — Copy-paste starter plugin
- [ ] Rotary encoder input (with keyboard fallback for dev: ← → arrows)

### Phase 2: First Visualization (the Reddit one)
- [ ] `core/charts/pie_chart.py` — AnimatedPieChart
- [ ] `core/color_schemes.py` — Color palettes
- [ ] `core/label_engine.py` — Smart label placement
- [ ] `plugins/browser_market_share/` — Full plugin with real data
- [ ] Historical browser share dataset (curated CSV)

### Phase 3: More Chart Types
- [ ] `core/charts/bar_chart.py` — Racing bar chart
- [ ] `core/charts/line_chart.py` — Progressive line reveal
- [ ] `core/charts/area_chart.py` — Stacked area
- [ ] `core/charts/bump_chart.py` — Rank bump chart
- [ ] 3-4 additional plugins using these chart types

### Phase 4: Polish
- [ ] Configurable crossfade duration per plugin
- [ ] Auto-advance timer (optional)
- [ ] Live data plugins (API-based)
- [ ] Multiple config profiles (portrait, landscape, square)
- [ ] systemd service file for auto-start on boot
