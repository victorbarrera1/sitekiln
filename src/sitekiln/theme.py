"""Colours that always pass WCAG 2.2 AA contrast.

The model picks a palette; this module makes sure the palette is readable
before anything is rendered. It never trusts a colour pair it has not measured.
"""

from __future__ import annotations

from dataclasses import dataclass, field

AA_NORMAL = 4.5
AA_LARGE = 3.0

FONTS = {
    "sans": 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
    "serif": 'Georgia, Cambria, "Times New Roman", Times, serif',
    "mono": 'ui-monospace, "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace',
    "rounded": 'ui-rounded, "SF Pro Rounded", "Nunito", system-ui, sans-serif',
}


def parse_hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected a #rrggbb colour, got {color!r}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def _channel(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b = (_channel(c) for c in parse_hex(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(color: str, target: str, amount: float) -> str:
    c, t = parse_hex(color), parse_hex(target)
    return to_hex(tuple(ci + (ti - ci) * amount for ci, ti in zip(c, t, strict=False)))


def readable_on(background: str, color: str, ratio: float = AA_NORMAL) -> str:
    """Return ``color`` moved just far enough towards black or white to reach ``ratio``.

    The hue is kept as long as possible; only the lightness changes.
    """
    if contrast(color, background) >= ratio:
        return color
    target = "#000000" if luminance(background) > 0.18 else "#ffffff"
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if contrast(mix(color, target, mid), background) >= ratio:
            hi = mid
        else:
            lo = mid
    candidate = mix(color, target, hi)
    if contrast(candidate, background) < ratio:
        candidate = target
    return candidate


def best_text_on(background: str) -> str:
    """Black or white, whichever reads better on ``background``."""
    return "#000000" if contrast("#000000", background) >= contrast("#ffffff", background) else "#ffffff"


@dataclass
class Palette:
    background: str
    text: str
    muted: str
    primary: str
    on_primary: str
    link: str
    surface: str
    border: str
    focus: str
    notes: list[str] = field(default_factory=list)


def build_palette(theme: dict) -> Palette:
    """Turn the spec's three colours into a full palette that passes AA."""
    notes: list[str] = []
    bg = theme["background"].lower()
    text = theme["text"].lower()
    primary = theme["primary"].lower()

    fixed_text = readable_on(bg, text)
    if fixed_text != text:
        notes.append(
            f"text colour {text} had {contrast(text, bg):.2f}:1 contrast on {bg}; using {fixed_text} "
            f"({contrast(fixed_text, bg):.2f}:1)"
        )

    on_primary = best_text_on(primary)
    if contrast(on_primary, primary) < AA_NORMAL:
        fixed = readable_on(on_primary, primary)
        notes.append(
            f"button colour {primary} could not hold readable text; darkened to {fixed} "
            f"({contrast(on_primary, fixed):.2f}:1)"
        )
        primary = fixed

    link = readable_on(bg, primary)
    if link != primary:
        notes.append(f"links use {link} instead of {primary} so they stay readable on {bg}")

    surface_target = "#000000" if luminance(bg) > 0.18 else "#ffffff"
    surface = mix(bg, surface_target, 0.04)
    if contrast(fixed_text, surface) < AA_NORMAL:
        surface = bg
    muted = readable_on(surface, mix(fixed_text, bg, 0.35))
    border = readable_on(bg, mix(fixed_text, bg, 0.7), AA_LARGE)
    focus = readable_on(bg, primary, AA_LARGE)

    return Palette(
        background=bg,
        text=fixed_text,
        muted=muted,
        primary=primary,
        on_primary=on_primary,
        link=link,
        surface=surface,
        border=border,
        focus=focus,
        notes=notes,
    )
