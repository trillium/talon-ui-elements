from dataclasses import dataclass
from talon.types import Rect
from talon.skia import Path

try:
    from skia import PathBuilder
except ImportError:
    PathBuilder = None


@dataclass
class BorderRadius:
    """
    Can be:
    - Single value (int/float): uniform radius for all corners
    - Tuple of 4 values: (top_left, top_right, bottom_right, bottom_left)
    - Copy constructor
    """
    top_left: float = 0
    top_right: float = 0
    bottom_right: float = 0
    bottom_left: float = 0

    def __init__(self, value=0):
        if isinstance(value, (int, float)):
            self.top_left = self.top_right = self.bottom_right = self.bottom_left = float(value)
        elif isinstance(value, tuple) and len(value) == 4:
            self.top_left = float(value[0])
            self.top_right = float(value[1])
            self.bottom_right = float(value[2])
            self.bottom_left = float(value[3])
        elif isinstance(value, BorderRadius):
            self.top_left = value.top_left
            self.top_right = value.top_right
            self.bottom_right = value.bottom_right
            self.bottom_left = value.bottom_left
        else:
            self.top_left = self.top_right = self.bottom_right = self.bottom_left = 0.0

        self._has_radius = bool(self.top_left or self.top_right or self.bottom_right or self.bottom_left)
        self._is_uniform = (self.top_left == self.top_right == self.bottom_right == self.bottom_left)

    def is_uniform(self) -> bool:
        return self._is_uniform

    def has_radius(self) -> bool:
        return self._has_radius

    def scale(self, factor: float) -> 'BorderRadius':
        return BorderRadius((
            self.top_left * factor,
            self.top_right * factor,
            self.bottom_right * factor,
            self.bottom_left * factor
        ))


def _build_rounded_rect(builder, rect: Rect, border_radius: BorderRadius):
    """Build rounded rect path commands on a Path or PathBuilder."""
    _build_rounded_rect_svg_segments(builder, rect, border_radius)


def _build_rounded_rect_svg_segments(builder, rect: Rect, border_radius: BorderRadius):
    """Append one rounded-rect subpath to builder.

    Newer Talon builds removed the Path builder methods (move_to/line_to/
    cubic_to/close), so segments are recorded as SVG path data instead.
    `builder` may be a list (segments appended) or an object with
    move_to/line_to/cubic_to/close methods (legacy runtimes).
    """
    x, y, w, h = rect.x, rect.y, rect.width, rect.height

    max_radius_x = w / 2
    max_radius_y = h / 2

    tl = min(border_radius.top_left, max_radius_x, max_radius_y)
    tr = min(border_radius.top_right, max_radius_x, max_radius_y)
    br = min(border_radius.bottom_right, max_radius_x, max_radius_y)
    bl = min(border_radius.bottom_left, max_radius_x, max_radius_y)

    kappa = 0.5522847498

    seg = []
    seg.append(f"M {x + tl} {y}")
    seg.append(f"L {x + w - tr} {y}")

    if tr > 0:
        seg.append(
            f"C {x + w - tr + (tr * kappa)} {y}, "
            f"{x + w} {y + tr - (tr * kappa)}, "
            f"{x + w} {y + tr}"
        )

    seg.append(f"L {x + w} {y + h - br}")

    if br > 0:
        seg.append(
            f"C {x + w} {y + h - br + (br * kappa)}, "
            f"{x + w - br + (br * kappa)} {y + h}, "
            f"{x + w - br} {y + h}"
        )

    seg.append(f"L {x + bl} {y + h}")

    if bl > 0:
        seg.append(
            f"C {x + bl - (bl * kappa)} {y + h}, "
            f"{x} {y + h - bl + (bl * kappa)}, "
            f"{x} {y + h - bl}"
        )

    seg.append(f"L {x} {y + tl}")

    if tl > 0:
        seg.append(
            f"C {x} {y + tl - (tl * kappa)}, "
            f"{x + tl - (tl * kappa)} {y}, "
            f"{x + tl} {y}"
        )

    seg.append("Z")

    if isinstance(builder, list):
        builder.extend(seg)
        return

    # Legacy path: replay onto a builder object with the old method names.
    for s in seg:
        op, _, rest = s.partition(" ")
        if op == "M":
            px, py = rest.split(" ")
            builder.move_to(float(px), float(py))
        elif op == "L":
            px, py = rest.split(" ")
            builder.line_to(float(px), float(py))
        elif op == "C":
            pts = [float(v) for v in rest.replace(",", "").split()]
            builder.cubic_to(pts[0], pts[1], pts[2], pts[3], pts[4], pts[5])
        elif op == "Z":
            builder.close()


def draw_manual_rounded_rect_path(rect: Rect, border_radius: BorderRadius) -> Path:
    """Special helper in absence of native per-corner rounded rect support."""
    segments: list = []
    _build_rounded_rect(segments, rect, border_radius)
    svg = " ".join(segments)
    if hasattr(Path, "from_svg"):
        # Newer Talon builds: builders are gone, parse the SVG instead.
        return Path.from_svg(svg)
    # Legacy runtime fallback: replay onto a builder object.
    path = PathBuilder() if PathBuilder else Path()
    _build_rounded_rect(path, rect, border_radius)
    return path.detach() if PathBuilder else path
