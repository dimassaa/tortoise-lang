"""SVG writer for Tortoise drawings.

The turtle works in mathematical coordinates (y up); SVG uses y down, so the
writer flips y and fits the drawing into a tight viewBox with a proportional
margin.
"""

from __future__ import annotations

from html import escape

from .engine import Dot, Drawing, Stroke


def _fmt(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _path_data(stroke: Stroke) -> str:
    parts = [f"M{_fmt(stroke.points[0][0])} {_fmt(-stroke.points[0][1])}"]
    for x, y in stroke.points[1:]:
        parts.append(f"L{_fmt(x)} {_fmt(-y)}")
    if stroke.fill:
        parts.append("Z")
    return "".join(parts)


def to_svg(drawing: Drawing, title: str = "Tortoise drawing") -> str:
    bounds = drawing.bounds()
    if bounds is None:
        bounds = (0.0, 0.0, 10.0, 10.0)
    min_x, min_y, max_x, max_y = bounds
    width, height = max(max_x - min_x, 1e-6), max(max_y - min_y, 1e-6)
    pad = max(8.0, 0.04 * max(width, height))
    view_w, view_h = width + 2 * pad, height + 2 * pad
    vb_x, vb_y = min_x - pad, -max_y - pad

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_fmt(vb_x)} {_fmt(vb_y)} '
        f'{_fmt(view_w)} {_fmt(view_h)}" width="{max(1, round(view_w))}" '
        f'height="{max(1, round(view_h))}" role="img" aria-label="{escape(title)}">',
        f"<title>{escape(title)}</title>",
    ]
    if drawing.background:
        out.append(
            f'<rect x="{_fmt(vb_x)}" y="{_fmt(vb_y)}" width="{_fmt(view_w)}" '
            f'height="{_fmt(view_h)}" fill="{escape(drawing.background)}"/>'
        )
    for item in drawing.items:
        if isinstance(item, Stroke):
            if len(item.points) < 2:
                continue
            paint = f'fill="{escape(item.color)}"' if item.fill else 'fill="none"'
            out.append(
                f'<path d="{_path_data(item)}" {paint} '
                f'stroke="{escape(item.color)}" stroke-width="{_fmt(item.width)}" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )
        elif isinstance(item, Dot):
            out.append(
                f'<circle cx="{_fmt(item.x)}" cy="{_fmt(-item.y)}" r="{_fmt(item.radius)}" '
                f'fill="{escape(item.color)}"/>'
            )
    out.append("</svg>")
    return "\n".join(out)
