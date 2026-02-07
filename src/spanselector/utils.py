from __future__ import annotations


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def tint_color(hex_color: str, factor: float) -> str:
    """Blend hex_color toward white by factor (0..1) and return hex."""
    if not (0 <= factor <= 1):
        raise ValueError("factor must be between 0 and 1")
    r, g, b = _hex_to_rgb(hex_color)
    r = int(r + (255 - r) * factor)
    g = int(g + (255 - g) * factor)
    b = int(b + (255 - b) * factor)
    return _rgb_to_hex((r, g, b))


def assign_colors(fields: list[str], supplied: dict[str, str] | None = None) -> dict[str, str]:
    """Assign colors to fields. Use supplied mapping where present, otherwise
    assign primary colors first and then tints/shades. Deterministic by order."""
    supplied = supplied or {}
    colors: dict[str, str] = {}
    primary = ["#e53935", "#1e88e5", "#fdd835"]

    for f in fields:
        if f in supplied and isinstance(supplied[f], str):
            colors[f] = supplied[f]

    remaining = [f for f in fields if f not in colors]
    for i, f in enumerate(remaining):
        base = primary[i % len(primary)]
        cycle = i // len(primary)
        factor = min(0.15 * cycle + 0.15, 0.6)
        colors[f] = tint_color(base, factor)

    return colors
