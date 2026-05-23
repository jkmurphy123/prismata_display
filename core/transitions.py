"""
Easing functions, interpolation helpers, and animated number counters.

All functions are frame-rate-independent — they accept normalized progress `t`
in range [0.0, 1.0] and return the eased value.
"""

import math
from typing import Union


# ── Easing functions ──────────────────────────────────────────────────────────

def ease_out_cubic(t: float) -> float:
    """Decelerate to zero. Good for arrivals."""
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    """Accelerate then decelerate. Best all-purpose easing for chart animations."""
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 4.0 * t**3
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_expo(t: float) -> float:
    """Exponential decay. Snappy stop."""
    t = max(0.0, min(1.0, t))
    if t >= 1.0:
        return 1.0
    return 1.0 - math.pow(2.0, -10.0 * t)


def ease_in_out_quad(t: float) -> float:
    """Quadratic ease. Slightly snappier than cubic."""
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 2.0 * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 2) / 2.0


def ease_out_elastic(t: float) -> float:
    """Elastic bounce at the end. Fun for emphasis but don't overuse."""
    t = max(0.0, min(1.0, t))
    if t == 0.0 or t == 1.0:
        return t
    c4 = (2.0 * math.pi) / 3.0
    return math.pow(2.0, -10.0 * t) * math.sin((t * 10.0 - 0.75) * c4) + 1.0


# ── Linear interpolation ──────────────────────────────────────────────────────

def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation between a and b by t (0→1)."""
    return a + (b - a) * t


def lerp_color(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    """Interpolate between two RGB tuples."""
    return (
        int(lerp(a[0], b[0], t)),
        int(lerp(a[1], b[1], t)),
        int(lerp(a[2], b[2], t)),
    )


def lerp_angle(a_deg: float, b_deg: float, t: float) -> float:
    """Interpolate between two angles (in degrees) taking the shortest path."""
    diff = (b_deg - a_deg) % 360.0
    if diff > 180.0:
        diff -= 360.0
    return a_deg + diff * t


# ── NumberEaser — smooth animated counting ─────────────────────────────────────

class NumberEaser:
    """
    Smoothly animate a numeric value from its current to a target.

    Usage:
        easer = NumberEaser(0.0)
        ...
        easer.target = 42.0
        easer.update(dt)     # call every frame
        print(easer.current) # smoothly approaches 42.0
    """

    def __init__(self, value: float = 0.0, speed: float = 3.0):
        """
        Args:
            value: Starting value.
            speed: Approach speed (higher = faster). Around 2-5 feels natural.
        """
        self.current = float(value)
        self.target = float(value)
        self.speed = speed

    def update(self, dt: float) -> float:
        """
        Advance toward target. Returns updated current value.

        Uses exponential smoothing: current += (target - current) * (1 - e^(-speed * dt))
        This is frame-rate independent.
        """
        if abs(self.target - self.current) < 0.005:
            self.current = self.target
            return self.current
        factor = 1.0 - math.exp(-self.speed * dt)
        self.current += (self.target - self.current) * factor
        return self.current

    def snap(self):
        """Instantly jump to target."""
        self.current = self.target

    def reset(self, value: float = 0.0):
        """Set both current and target to value."""
        self.current = float(value)
        self.target = float(value)


# ── Clamp ──────────────────────────────────────────────────────────────────────

def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp value to [lo, hi]."""
    return max(lo, min(hi, value))


# ── Angle math ─────────────────────────────────────────────────────────────────

def polar_to_cartesian(cx: float, cy: float, radius: float, angle_deg: float) -> tuple[float, float]:
    """Convert polar coords (center, radius, angle in degrees) to cartesian."""
    rad = math.radians(angle_deg)
    return cx + radius * math.cos(rad), cy + radius * math.sin(rad)
