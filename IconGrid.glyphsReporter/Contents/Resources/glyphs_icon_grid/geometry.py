"""Deterministic IconGrid geometry with no Glyphs or AppKit dependencies."""

from __future__ import absolute_import

import math
from collections import namedtuple


_EPSILON = 1e-9
_MIN_GRID_OVERFLOW_CELLS = 4
_MAX_GRID_OVERFLOW_CELLS = 8
_MAX_STEM_SPACED_RING_COUNT = 2
_MAX_RING_COUNT = 128


class Canvas(namedtuple("CanvasBase", "xmin ymin xmax ymax")):
    __slots__ = ()

    @property
    def width(self):
        return self.xmax - self.xmin

    @property
    def height(self):
        return self.ymax - self.ymin

    @property
    def center(self):
        return ((self.xmin + self.xmax) / 2.0, (self.ymin + self.ymax) / 2.0)

    def as_tuple(self):
        return tuple(self)


Line = namedtuple("Line", "x1 y1 x2 y2")
Circle = namedtuple("Circle", "cx cy radius")
Keyline = namedtuple("Keyline", "name shape x y width height")
GuideRef = namedtuple("GuideRef", "kind index")


class GridGeometry(object):
    __slots__ = (
        "canvas",
        "grid_bounds",
        "live_area",
        "center",
        "live_radius",
        "minor_lines",
        "major_lines",
        "axis_lines",
        "frames",
        "rings",
        "spokes",
        "keylines",
    )

    def __init__(
        self,
        canvas,
        grid_bounds,
        live_area,
        minor_lines,
        major_lines,
        axis_lines,
        frames,
        rings,
        spokes,
        keylines,
    ):
        self.canvas = canvas
        self.grid_bounds = grid_bounds
        self.live_area = live_area
        self.center = canvas.center
        self.live_radius = min(live_area.width, live_area.height) / 2.0
        self.minor_lines = minor_lines
        self.major_lines = major_lines
        self.axis_lines = axis_lines
        self.frames = frames
        self.rings = rings
        self.spokes = spokes
        self.keylines = keylines

    def all_grid_lines(self):
        return self.minor_lines + self.major_lines + self.axis_lines


def _finite_positive(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _origin_parts(origin):
    if origin == "center":
        return "center", "center"
    return origin.split("-", 1)


def canvas_for_origin(width, height, origin, anchor_width=None):
    """Place a fixed canvas against an advance-width horizontal anchor."""
    width = float(width)
    height = float(height)
    anchor_width = width if anchor_width is None else float(anchor_width)
    vertical, horizontal = _origin_parts(origin)
    horizontal_factor = {"left": 0.0, "center": 0.5, "right": 1.0}[horizontal]
    vertical_factor = {"bottom": 0.0, "center": 0.5, "top": 1.0}[vertical]
    horizontal_anchor = horizontal_factor * anchor_width
    xmin = horizontal_anchor - horizontal_factor * width
    ymin = -vertical_factor * height
    return Canvas(xmin, ymin, xmin + width, ymin + height)


def _near(a, b):
    return abs(a - b) <= _EPSILON


def _grid_positions(
    start,
    end,
    step,
    major_every,
    center,
    mode,
    include_boundaries=False,
):
    phase = 0.0 if mode == "even" else 0.5
    minimum_index = int(math.ceil((start - center) / step - phase - _EPSILON))
    maximum_index = int(math.floor((end - center) / step - phase + _EPSILON))
    minor = []
    major = []
    axes = []
    for index in range(minimum_index, maximum_index + 1):
        position = center + (index + phase) * step
        is_axis = mode == "even" and index == 0
        is_boundary = _near(position, start) or _near(position, end)
        if is_boundary and not is_axis and not include_boundaries:
            continue
        if is_axis:
            axes.append(position)
        elif mode == "odd":
            cadence = index + 1 if index >= 0 else -index
            if major_every and cadence % major_every == 0:
                major.append(position)
            else:
                minor.append(position)
        elif major_every and abs(index) % major_every == 0:
            major.append(position)
        else:
            minor.append(position)
    return minor, major, axes


def _rect_keyline(name, cx, cy, width, height):
    return Keyline(name, "rect", cx - width / 2.0, cy - height / 2.0, width, height)


def build_geometry(width, config, center_x=None):
    layer_width = _finite_positive(width)
    height = _finite_positive(getattr(config, "height", None))
    grid_width = _finite_positive(getattr(config, "width", height))
    if layer_width is None or height is None or grid_width is None:
        return None

    canvas = canvas_for_origin(
        grid_width, height, config.origin, anchor_width=layer_width
    )
    baseline_offset = float(getattr(config, "baseline_offset", 0.0))
    canvas = Canvas(
        canvas.xmin,
        canvas.ymin - baseline_offset,
        canvas.xmax,
        canvas.ymax - baseline_offset,
    )
    requested_center_x = _finite_number(center_x)
    if requested_center_x is not None:
        offset_x = requested_center_x - canvas.center[0]
        canvas = Canvas(
            canvas.xmin + offset_x,
            canvas.ymin,
            canvas.xmax + offset_x,
            canvas.ymax,
        )
    grid_size = _finite_positive(getattr(config, "grid_size", None))
    if grid_size is None:
        step_x = grid_width / float(config.columns)
        step_y = height / float(config.rows)
    else:
        step_x = grid_size
        step_y = grid_size
    overflow_cells = _MIN_GRID_OVERFLOW_CELLS
    metric_top = _finite_number(getattr(config, "metric_top", None))
    metric_bottom = _finite_number(getattr(config, "metric_bottom", None))
    required_overflow = step_y
    if metric_top is not None:
        required_overflow = max(required_overflow, metric_top - canvas.ymax + step_y)
    if metric_bottom is not None:
        required_overflow = max(required_overflow, canvas.ymin - metric_bottom + step_y)
    overflow_cells = min(
        _MAX_GRID_OVERFLOW_CELLS,
        max(
            overflow_cells,
            int(math.ceil(max(0.0, required_overflow - _EPSILON) / step_y)),
        ),
    )
    grid_bounds = Canvas(
        canvas.xmin - overflow_cells * step_x,
        canvas.ymin - overflow_cells * step_y,
        canvas.xmax + overflow_cells * step_x,
        canvas.ymax + overflow_cells * step_y,
    )
    center_x, center_y = canvas.center
    grid_mode = getattr(config, "grid_mode", "odd")

    vertical_minor_x, vertical_major_x, vertical_axis_x = _grid_positions(
        grid_bounds.xmin,
        grid_bounds.xmax,
        step_x,
        config.major_every,
        center_x,
        grid_mode,
        include_boundaries=True,
    )
    horizontal_minor_y, horizontal_major_y, horizontal_axis_y = _grid_positions(
        grid_bounds.ymin,
        grid_bounds.ymax,
        step_y,
        config.major_every,
        center_y,
        grid_mode,
        include_boundaries=True,
    )
    vertical_minor = [Line(x, grid_bounds.ymin, x, grid_bounds.ymax) for x in vertical_minor_x]
    vertical_major = [Line(x, grid_bounds.ymin, x, grid_bounds.ymax) for x in vertical_major_x]
    vertical_axes = [Line(x, grid_bounds.ymin, x, grid_bounds.ymax) for x in vertical_axis_x]
    horizontal_minor = [Line(grid_bounds.xmin, y, grid_bounds.xmax, y) for y in horizontal_minor_y]
    horizontal_major = [Line(grid_bounds.xmin, y, grid_bounds.xmax, y) for y in horizontal_major_y]
    horizontal_axes = [Line(grid_bounds.xmin, y, grid_bounds.xmax, y) for y in horizontal_axis_y]

    live_diameter = _finite_positive(getattr(config, "live_diameter", None))
    if live_diameter is not None:
        live_diameter = min(live_diameter, grid_width, height)
        live_area = Canvas(
            center_x - live_diameter / 2.0,
            center_y - live_diameter / 2.0,
            center_x + live_diameter / 2.0,
            center_y + live_diameter / 2.0,
        )
    else:
        padding = max(0.0, float(getattr(config, "padding", 0.0)))
        inset_x = min(padding * step_x, grid_width / 2.0)
        inset_y = min(padding * step_y, height / 2.0)
        live_area = Canvas(
            canvas.xmin + inset_x,
            canvas.ymin + inset_y,
            canvas.xmax - inset_x,
            canvas.ymax - inset_y,
        )
    live_radius = max(0.0, min(live_area.width, live_area.height) / 2.0)
    rings = []
    if grid_size is not None and live_radius > 0:
        ring_count = min(
            _MAX_RING_COUNT,
            _MAX_STEM_SPACED_RING_COUNT,
            int(math.floor((live_radius + _EPSILON) / grid_size)),
        )
        rings = [
            Circle(center_x, center_y, grid_size * index)
            for index in range(1, ring_count + 1)
        ]
    elif config.rings > 0 and live_radius > 0:
        rings = [
            Circle(center_x, center_y, live_radius * index / float(config.rings))
            for index in range(1, config.rings + 1)
        ]

    spokes = []
    if config.spokes > 0 and live_radius > 0:
        for index in range(config.spokes):
            angle = 2.0 * math.pi * index / float(config.spokes)
            spokes.append(
                Line(
                    center_x,
                    center_y,
                    center_x + math.cos(angle) * live_radius,
                    center_y + math.sin(angle) * live_radius,
                )
            )

    keylines = []
    if config.show_keylines and live_radius > 0:
        diameter = live_radius * 2.0
        keylines = [
            Keyline("circle", "circle", center_x - live_radius, center_y - live_radius, diameter, diameter),
            _rect_keyline("square", center_x, center_y, diameter * 0.9, diameter * 0.9),
            _rect_keyline("portrait", center_x, center_y, diameter * 0.8, diameter),
            _rect_keyline("landscape", center_x, center_y, diameter, diameter * 0.8),
        ]

    return GridGeometry(
        canvas=canvas,
        grid_bounds=grid_bounds,
        live_area=live_area,
        minor_lines=vertical_minor + horizontal_minor,
        major_lines=vertical_major + horizontal_major,
        axis_lines=vertical_axes + horizontal_axes,
        frames=[canvas, live_area],
        rings=rings,
        spokes=spokes,
        keylines=keylines,
    )


def line_width_for_scale(screen_pixels, scale):
    pixels = _finite_positive(screen_pixels) or 1.0
    resolved_scale = _finite_positive(scale) or 1.0
    return pixels / resolved_scale


def _finite_point(point):
    if point is None:
        return None
    try:
        x, y = point
        x = float(x)
        y = float(y)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(x) or not math.isfinite(y):
        return None
    return x, y


def _distance_to_segment(point, line):
    px, py = point
    dx = line.x2 - line.x1
    dy = line.y2 - line.y1
    length_squared = dx * dx + dy * dy
    if length_squared <= _EPSILON:
        return math.hypot(px - line.x1, py - line.y1)
    projection = ((px - line.x1) * dx + (py - line.y1) * dy) / length_squared
    projection = min(1.0, max(0.0, projection))
    closest_x = line.x1 + projection * dx
    closest_y = line.y1 + projection * dy
    return math.hypot(px - closest_x, py - closest_y)


def _frame_edges(frame):
    return (
        Line(frame.xmin, frame.ymin, frame.xmax, frame.ymin),
        Line(frame.xmax, frame.ymin, frame.xmax, frame.ymax),
        Line(frame.xmax, frame.ymax, frame.xmin, frame.ymax),
        Line(frame.xmin, frame.ymax, frame.xmin, frame.ymin),
    )


def _distance_to_frame(point, frame):
    return min(_distance_to_segment(point, edge) for edge in _frame_edges(frame))


def _distance_to_circle(point, circle):
    return abs(math.hypot(point[0] - circle.cx, point[1] - circle.cy) - circle.radius)


def _keyline_primitive(keyline):
    if keyline.shape == "circle":
        return Circle(
            keyline.x + keyline.width / 2.0,
            keyline.y + keyline.height / 2.0,
            min(keyline.width, keyline.height) / 2.0,
        )
    return Canvas(keyline.x, keyline.y, keyline.x + keyline.width, keyline.y + keyline.height)


def _signature_number(value):
    return round(float(value), 12)


def _line_signature(line):
    start = (_signature_number(line.x1), _signature_number(line.y1))
    end = (_signature_number(line.x2), _signature_number(line.y2))
    if end < start:
        start, end = end, start
    return ("line",) + start + end


def _circle_signature(circle):
    return (
        "circle",
        _signature_number(circle.cx),
        _signature_number(circle.cy),
        _signature_number(circle.radius),
    )


def _frame_signature(frame):
    return ("frame",) + tuple(_signature_number(value) for value in frame)


def _guide_catalog(geometry):
    for kind, items in (
        ("minor", geometry.minor_lines),
        ("major", geometry.major_lines),
        ("axis", geometry.axis_lines),
        ("frame", geometry.frames),
        ("ring", geometry.rings),
        ("spoke", geometry.spokes),
        ("keyline", geometry.keylines),
    ):
        for index, item in enumerate(items):
            primitive = _keyline_primitive(item) if kind == "keyline" else item
            if isinstance(primitive, Line):
                signature = _line_signature(primitive)
                distance = _distance_to_segment
            elif isinstance(primitive, Circle):
                signature = _circle_signature(primitive)
                distance = _distance_to_circle
            else:
                signature = _frame_signature(primitive)
                distance = _distance_to_frame
            yield GuideRef(kind, index), primitive, signature, distance


def build_guide_catalog(geometry):
    """Return an immutable, visually deduplicated guide hit-test catalog."""

    if geometry is None:
        return ()

    catalog = []
    seen = set()
    for reference, primitive, signature, distance in _guide_catalog(geometry):
        if signature in seen:
            continue
        catalog.append((reference, primitive, distance))
        seen.add(signature)
    return tuple(catalog)


def hit_test_guide_catalog(catalog, points, tolerance, max_points=None):
    """Return catalog references near any finite point, bounded when requested."""

    try:
        resolved_tolerance = float(tolerance)
    except (TypeError, ValueError, OverflowError):
        return ()
    if not math.isfinite(resolved_tolerance) or resolved_tolerance < 0:
        return ()

    resolved_points = []
    seen_points = set()
    try:
        candidates = iter(points)
    except TypeError:
        return ()
    for point in candidates:
        resolved_point = _finite_point(point)
        if resolved_point is None or resolved_point in seen_points:
            continue
        resolved_points.append(resolved_point)
        seen_points.add(resolved_point)
        if max_points is not None and len(resolved_points) > max_points:
            return ()
    if not resolved_points:
        return ()

    hits = []
    threshold = resolved_tolerance + _EPSILON
    try:
        entries = iter(catalog)
    except TypeError:
        return ()
    for reference, primitive, distance in entries:
        if any(distance(point, primitive) <= threshold for point in resolved_points):
            hits.append(reference)
    return tuple(hits)


def hit_test_guides_for_points(geometry, points, tolerance, max_points=None):
    """Return visible-guide references near any point without rescanning the catalog."""

    return hit_test_guide_catalog(
        build_guide_catalog(geometry),
        points,
        tolerance,
        max_points=max_points,
    )


def hit_test_guides(geometry, point, tolerance):
    """Return stable visible-guide references within a glyph-unit tolerance."""

    return hit_test_guides_for_points(geometry, (point,), tolerance)


def _round(value):
    return round(float(value), 6)


def snapshot(geometry):
    """Return stable plain data suitable for regression tests."""
    return {
        "canvas": [_round(value) for value in geometry.canvas],
        "gridBounds": [_round(value) for value in geometry.grid_bounds],
        "liveArea": [_round(value) for value in geometry.live_area],
        "center": [_round(value) for value in geometry.center],
        "minor": [[_round(value) for value in line] for line in geometry.minor_lines],
        "major": [[_round(value) for value in line] for line in geometry.major_lines],
        "axes": [[_round(value) for value in line] for line in geometry.axis_lines],
        "rings": [[_round(circle.cx), _round(circle.cy), _round(circle.radius)] for circle in geometry.rings],
        "spokes": [[_round(value) for value in line] for line in geometry.spokes],
        "keylines": [
            [shape.name, shape.shape, _round(shape.x), _round(shape.y), _round(shape.width), _round(shape.height)]
            for shape in geometry.keylines
        ],
    }
