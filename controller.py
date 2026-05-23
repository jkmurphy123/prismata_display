#!/usr/bin/env python3
"""
Data Viz Kiosk Controller

Main launcher that:
  - Loads the plugin registry and active plugin config
  - Creates a single fullscreen Pygame window (one window forever)
  - Handles rotary encoder input for plugin switching (with keyboard fallback)
  - Manages crossfade transitions between plugins
  - Routes events/update/render to the active plugin

Usage:
  python controller.py                          # fullscreen, 1st plugin
  python controller.py --plugin 2               # start on plugin 2
  python controller.py --windowed --w 1280 --h 720   # dev mode

Keyboard shortcuts (development fallback when no rotary encoder):
  Left / Right arrow  → previous / next plugin
  ESC or Q            → quit
"""

import importlib
import json
import os
import sys
import time

import pygame

from core.fonts import FontManager

# ── Paths ──────────────────────────────────────────────────────────────────────

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REGISTRY_FILE = os.path.join(BASE_DIR, "plugins_registry.json")


# ── Config helpers ─────────────────────────────────────────────────────────────

def load_json(path, default=None):
    """Load a JSON file, returning default on failure."""
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"[Controller] Failed to load {path}: {e}")
        return default if default is not None else {}


def resolve_config_path(base_dir: str, filename_or_path: str) -> str:
    """Allow registry to specify a relative or absolute config path."""
    if not filename_or_path:
        return os.path.join(base_dir, "plugins_config.json")
    if os.path.isabs(filename_or_path):
        return filename_or_path
    return os.path.join(base_dir, filename_or_path)


def normalize_type(t: str) -> str:
    """Normalize a type string for matching: lowercased, spaces/underscores removed."""
    return str(t).strip().lower().replace(" ", "").replace("_", "")


# ── Plugin Manager ─────────────────────────────────────────────────────────────

class PluginManager:
    """
    Loads plugins from the registry, manages transitions between them.

    Mirrors mode_manager's ModeManager but adapted for data viz plugins.
    """

    def __init__(self, screen: pygame.Surface, registry: dict, plugins_config: dict):
        self.screen = screen
        # Normalize registry keys for lookup (same as normalize_type for config entries)
        self.registry = {normalize_type(k): v for k, v in registry.items()}
        self.plugins_config = plugins_config
        self.fonts: FontManager = FontManager(*screen.get_size())

        self.plugin_index = 0
        self.current_plugin = None
        self._plugin_count = self._count_plugins()

        # Transition state
        self.fade_seconds = 0.25
        self._fade_t = 0.0
        self._fade_state = "idle"  # idle | fading_out | fading_in
        self._pending_index = None

        # Overlay
        self.show_plugin_number = True
        self._overlay_font_size = 18
        self._overlay_margin = 8

    def _count_plugins(self) -> int:
        """Count how many plugin slots are configured."""
        if not self.plugins_config:
            return 0
        nums = [int(k) for k in self.plugins_config.keys() if k.isdigit()]
        return max(nums) + 1 if nums else 0

    # ── Plugin loading ─────────────────────────────────────────────────────

    def load_entrypoint(self, entrypoint: str):
        """Dynamically import a class from 'package.module:ClassName'."""
        if ":" not in entrypoint:
            raise ValueError(f"Invalid entrypoint '{entrypoint}' — expected 'module:Class'")
        module_name, class_name = entrypoint.split(":", 1)
        module = importlib.import_module(module_name)
        return getattr(module, class_name)

    def create_plugin_instance(self, slot_number: int):
        """Instantiate a plugin for the given slot number."""
        cfg = self.plugins_config.get(str(slot_number))
        if not cfg:
            print(f"[PluginManager] No config for slot {slot_number}")
            return None

        raw_type = cfg.get("type")
        if not raw_type:
            print(f"[PluginManager] Slot {slot_number} missing 'type' field")
            return None

        type_key = normalize_type(raw_type)
        spec = self.registry.get(type_key)
        if not spec:
            print(f"[PluginManager] Unknown plugin type '{raw_type}'. "
                  f"Known types: {list(self.registry.keys())}")
            return None

        entrypoint = spec.get("entrypoint")
        if not entrypoint:
            print(f"[PluginManager] No entrypoint for type '{type_key}'")
            return None

        # Merge config: registry defaults → instance overrides
        merged_cfg = {}
        merged_cfg.update(spec.get("type_config", {}))
        merged_cfg.update(cfg)
        merged_cfg["plugin_number"] = slot_number

        cls = self.load_entrypoint(entrypoint)
        print(f"[PluginManager] Loading slot {slot_number}: {type_key} → {entrypoint}")
        return cls(merged_cfg)

    # ── Lifecycle ──────────────────────────────────────────────────────────

    def start(self, initial_index: int = 0):
        """Start on the given plugin index."""
        if self._plugin_count == 0:
            print("[PluginManager] No plugins configured.")
            return
        self.plugin_index = initial_index % self._plugin_count
        self._activate_now(self.plugin_index)

    def request_switch(self, new_index: int):
        """Begin a crossfade transition to the new plugin."""
        if self._plugin_count == 0:
            return
        new_index = new_index % self._plugin_count
        if new_index == self.plugin_index and self._fade_state == "idle":
            return
        self._pending_index = new_index
        self._fade_t = 0.0
        self._fade_state = "fading_out"

    def switch_next(self):
        self.request_switch(self.plugin_index + 1)

    def switch_prev(self):
        self.request_switch(self.plugin_index - 1)

    def _activate_now(self, index: int):
        """Immediately switch to the given plugin index."""
        # Exit old plugin
        if self.current_plugin is not None:
            try:
                self.current_plugin.exit()
            except Exception as e:
                print(f"[PluginManager] exit() error on slot {self.plugin_index}: {e}")
            self.current_plugin = None

        self.plugin_index = index
        self.current_plugin = self.create_plugin_instance(index)

        if self.current_plugin is None:
            print(f"[PluginManager] Failed to create plugin for slot {index}")
            return

        # Refresh font sizes (screen may have changed)
        sw, sh = self.screen.get_size()
        self.fonts = FontManager(sw, sh)

        # Enter new plugin
        try:
            self.current_plugin.enter(self)
        except Exception as e:
            print(f"[PluginManager] enter() error on slot {index}: {e}")
            self.current_plugin = None

    # ── Main loop hooks ────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event):
        if self.current_plugin is not None:
            try:
                self.current_plugin.handle_event(event)
            except Exception as e:
                print(f"[PluginManager] handle_event() error: {e}")

    def update(self, dt: float):
        # Crossfade transition logic
        if self._fade_state == "fading_out":
            self._fade_t += dt
            if self._fade_t >= self.fade_seconds:
                if self._pending_index is not None:
                    self._activate_now(self._pending_index)
                self._pending_index = None
                self._fade_state = "fading_in"
                self._fade_t = self.fade_seconds

        elif self._fade_state == "fading_in":
            self._fade_t -= dt
            if self._fade_t <= 0.0:
                self._fade_t = 0.0
                self._fade_state = "idle"

        # Plugin update
        if self.current_plugin is not None:
            try:
                self.current_plugin.update(dt)
            except Exception as e:
                print(f"[PluginManager] update() error: {e}")

    def render(self):
        """Render the current plugin + overlay + crossfade."""
        if self.current_plugin is not None:
            try:
                self.current_plugin.render(self.screen)
            except Exception as e:
                print(f"[PluginManager] render() error: {e}")
                self._render_fallback()
        else:
            self._render_fallback()

        # Slot number overlay (bottom-left)
        if self.show_plugin_number:
            self._render_overlay()

        # Crossfade overlay (black with animated alpha)
        if self._fade_state != "idle":
            self._render_fade_overlay()

    def _render_fallback(self):
        """Render a fallback screen when no plugin is active."""
        self.screen.fill((20, 20, 30))
        font = self.fonts.heading()
        text = font.render("No Plugin Loaded", True, (180, 180, 180))
        rect = text.get_rect(center=self.screen.get_rect().center)
        self.screen.blit(text, rect)

    def _render_overlay(self):
        """Draw the current slot number in the corner."""
        try:
            font = pygame.font.Font(None, self._overlay_font_size)
            label = font.render(f"{self.plugin_index}", True, (160, 160, 160))
            x = self._overlay_margin
            y = self.screen.get_height() - label.get_height() - self._overlay_margin
            self.screen.blit(label, (x, y))
        except Exception:
            pass

    def _render_fade_overlay(self):
        """Draw a black overlay with animated alpha for crossfade."""
        if self.fade_seconds <= 0:
            alpha = 255
        else:
            alpha = int(255 * (self._fade_t / self.fade_seconds))
        alpha = max(0, min(255, alpha))
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        self.screen.blit(overlay, (0, 0))


# ── CLI ────────────────────────────────────────────────────────────────────────

def parse_args():
    """Minimal argument parser (no argparse dependency needed)."""
    args = {
        "windowed": False,
        "width": 1280,
        "height": 720,
        "start_plugin": 0,
    }
    argv = sys.argv[1:]
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--windowed":
            args["windowed"] = True
        elif arg == "--w" and i + 1 < len(argv):
            args["width"] = int(argv[i + 1])
            i += 1
        elif arg == "--h" and i + 1 < len(argv):
            args["height"] = int(argv[i + 1])
            i += 1
        elif arg == "--plugin" and i + 1 < len(argv):
            args["start_plugin"] = int(argv[i + 1])
            i += 1
        i += 1
    return args


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    # ── Load registry ──────────────────────────────────────────────────────
    registry_json = load_json(REGISTRY_FILE, {})
    registry = registry_json.get("types", {})
    settings = registry_json.get("settings", {})
    config_filename = settings.get("plugins_config_file", "plugins_config.json")
    config_path = resolve_config_path(BASE_DIR, config_filename)

    print(f"[Controller] Registry: {len(registry)} plugin types")
    print(f"[Controller] Config:   {config_path}")

    plugins_config_raw = load_json(config_path, {})
    plugins_config = plugins_config_raw.get("plugins", {})

    # ── Init pygame ────────────────────────────────────────────────────────
    pygame.init()
    pygame.display.init()
    pygame.font.init()
    pygame.mouse.set_visible(False)

    if args["windowed"]:
        screen = pygame.display.set_mode((args["width"], args["height"]))
        print(f"[Controller] Windowed mode: {args['width']}x{args['height']}")
    else:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        print(f"[Controller] Fullscreen: {screen.get_width()}x{screen.get_height()}")

    pygame.display.set_caption("Data Viz Kiosk")

    # ── Create manager ─────────────────────────────────────────────────────
    manager = PluginManager(screen, registry, plugins_config)

    if manager._plugin_count == 0:
        print("[Controller] ERROR: No plugins in config. Exiting.")
        pygame.quit()
        sys.exit(1)

    manager.start(initial_index=args["start_plugin"])
    print(f"[Controller] Running — {manager._plugin_count} plugins. "
          f"← → to switch, ESC to quit.")

    clock = pygame.time.Clock()
    running = True

    try:
        while running:
            dt = clock.tick(60) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_LEFT:
                        manager.switch_prev()
                    elif event.key == pygame.K_RIGHT:
                        manager.switch_next()
                    else:
                        manager.handle_event(event)

                else:
                    manager.handle_event(event)

            manager.update(dt)
            manager.render()
            pygame.display.flip()

    except KeyboardInterrupt:
        print("\n[Controller] Interrupted.")
        running = False

    finally:
        # Clean exit
        if manager.current_plugin is not None:
            try:
                manager.current_plugin.exit()
            except Exception:
                pass
        pygame.quit()
        print("[Controller] Exited.")


if __name__ == "__main__":
    main()
