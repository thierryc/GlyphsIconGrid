"""Resolve and safely mutate fixed horizontal IconGrid positions."""

from __future__ import absolute_import

import copy
import math


ROOT_KEY = "com.litsquare.icongrid"
NOTIFICATION_NAME = "com.litsquare.icongrid.changed"
SCHEMA_VERSION = 1
CENTER_MODE = "coordinate"


class CenteringError(ValueError):
    """Raised when a namespaced centering change is not safe to apply."""


class HorizontalCenterResolution(object):
    """Immutable-by-convention horizontal centering result."""

    __slots__ = (
        "state",
        "root_state",
        "policy_present",
        "stored_x",
        "resolved_x",
        "fallback",
        "message",
    )

    def __init__(
        self,
        state,
        root_state,
        policy_present,
        stored_x,
        resolved_x,
        fallback,
        message=None,
    ):
        self.state = state
        self.root_state = root_state
        self.policy_present = bool(policy_present)
        self.stored_x = stored_x
        self.resolved_x = resolved_x
        self.fallback = bool(fallback)
        self.message = message

    @property
    def use_explicit_center(self):
        return self.state == "valid" and self.resolved_x is not None


class PolicyChange(object):
    """One proposed direct-layer user-data replacement."""

    __slots__ = (
        "before_present",
        "before_value",
        "after_present",
        "after_value",
        "changed",
    )

    def __init__(self, before_present, before_value, after_present, after_value):
        self.before_present = bool(before_present)
        self.before_value = _detached(before_value)
        self.after_present = bool(after_present)
        self.after_value = _detached(after_value)
        self.changed = (
            self.before_present != self.after_present
            or _plain(self.before_value) != _plain(self.after_value)
        )


def _value(value):
    return value() if callable(value) else value


def _sequence(value):
    try:
        return list(_value(value) or ())
    except Exception:
        return []


def _mapping_items(value):
    if isinstance(value, dict):
        return list(value.items())
    try:
        return list(value.items())
    except Exception:
        pass
    try:
        return [(key, value[key]) for key in value.keys()]
    except Exception:
        return None


def _mapping_value(mapping, key):
    if mapping is None:
        return False, None
    try:
        if key in mapping:
            return True, mapping[key]
    except Exception:
        pass
    try:
        value = mapping.objectForKey_(key)
        if value is not None:
            return True, value
    except Exception:
        pass
    return False, None


def _mapping_set(owner, attribute, key, value):
    mapping = _value(getattr(owner, attribute, None))
    if mapping is not None:
        try:
            mapping[key] = value
            return _mapping_value(mapping, key)[1]
        except Exception:
            pass
        for method_name in ("setObject_forKey_", "setValue_forKey_"):
            try:
                method = getattr(mapping, method_name, None)
                if callable(method):
                    method(value, key)
                    return _mapping_value(mapping, key)[1]
            except Exception:
                pass
    replacement = {}
    items = _mapping_items(mapping)
    if items is not None:
        replacement.update(items)
    replacement[key] = value
    setattr(owner, attribute, replacement)
    return _mapping_value(_value(getattr(owner, attribute, None)), key)[1]


def _mapping_delete(owner, attribute, key):
    mapping = _value(getattr(owner, attribute, None))
    if mapping is None:
        return
    try:
        del mapping[key]
        if not _mapping_value(mapping, key)[0]:
            return
    except Exception:
        pass
    for method_name in ("removeObjectForKey_", "removeObject_forKey_"):
        try:
            method = getattr(mapping, method_name, None)
            if callable(method):
                method(key)
                if not _mapping_value(mapping, key)[0]:
                    return
        except Exception:
            pass
    items = _mapping_items(mapping)
    if items is None:
        return
    replacement = dict(items)
    replacement.pop(key, None)
    setattr(owner, attribute, replacement)


def _plain(value):
    items = _mapping_items(value)
    if items is not None:
        return {str(key): _plain(item) for key, item in items}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _detached(value):
    try:
        return copy.deepcopy(value)
    except Exception:
        return _plain(value)


def _finite(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _point_xy(point):
    if point is None:
        return None
    try:
        x = _finite(_value(getattr(point, "x")))
        y = _finite(_value(getattr(point, "y")))
    except (AttributeError, TypeError):
        try:
            x = _finite(point[0])
            y = _finite(point[1])
        except (TypeError, IndexError):
            return None
    if x is None or y is None:
        return None
    return x, y


def _size_wh(size):
    if size is None:
        return None
    try:
        width = _finite(_value(getattr(size, "width")))
        height = _finite(_value(getattr(size, "height")))
    except (AttributeError, TypeError):
        return _point_xy(size)
    if width is None or height is None:
        return None
    return width, height


def shape_bounds(shape):
    """Return normalized finite ``(xmin, ymin, xmax, ymax)`` bounds."""

    try:
        bounds = _value(getattr(shape, "bounds"))
    except (AttributeError, TypeError):
        return None
    if bounds is None:
        return None
    items = _mapping_items(bounds)
    if items is not None:
        record = dict(items)
        x = _finite(record.get("x"))
        y = _finite(record.get("y"))
        width = _finite(record.get("width"))
        height = _finite(record.get("height"))
    else:
        origin = _value(getattr(bounds, "origin", None))
        size = _value(getattr(bounds, "size", None))
        origin_point = _point_xy(origin)
        size_point = _size_wh(size)
        if origin_point is not None and size_point is not None:
            x, y = origin_point
            width, height = size_point
        else:
            try:
                x = _finite(bounds[0])
                y = _finite(bounds[1])
                width = _finite(bounds[2])
                height = _finite(bounds[3])
            except (TypeError, IndexError):
                return None
    if None in (x, y, width, height):
        return None
    opposite_x = x + width
    opposite_y = y + height
    return min(x, opposite_x), min(y, opposite_y), max(x, opposite_x), max(y, opposite_y)


path_bounds = shape_bounds


def union_bounds(shapes):
    """Return the finite union bounds for any usable shapes."""

    valid = []
    for shape in _sequence(shapes):
        bounds = shape_bounds(shape)
        if bounds is not None:
            valid.append(bounds)
    if not valid:
        return None
    return (
        min(item[0] for item in valid),
        min(item[1] for item in valid),
        max(item[2] for item in valid),
        max(item[3] for item in valid),
    )


def bounds_center_x(bounds):
    if bounds is None:
        return None
    return (bounds[0] + bounds[2]) / 2.0


def path_is_selected(path):
    """Accept native path selection or any selected node on that path."""

    if bool(_value(getattr(path, "selected", False))):
        return True
    nodes = _sequence(getattr(path, "nodes", ()))
    return any(bool(_value(getattr(node, "selected", False))) for node in nodes)


def selected_paths(layer):
    """Return selected paths in stable layer order."""

    paths = _sequence(getattr(layer, "paths", ()))
    return [path for path in paths if path_is_selected(path)]


def selected_path_bounds(layer):
    return union_bounds(selected_paths(layer))


def layer_content_shapes(layer):
    """Return paths and components once, preferring Glyphs' unified shape list."""

    shapes = _sequence(getattr(layer, "shapes", None))
    if shapes:
        return shapes
    paths = _sequence(getattr(layer, "paths", ()))
    components = _sequence(getattr(layer, "components", ()))
    return paths + components


def layer_content_bounds(layer):
    return union_bounds(layer_content_shapes(layer))


def read_root(layer):
    user_data = _value(getattr(layer, "userData", None))
    present, value = _mapping_value(user_data, ROOT_KEY)
    return present, _detached(value) if present else None


def _schema_state(root_present, root):
    if not root_present:
        return "missing", None
    items = _mapping_items(root)
    if items is None:
        return "invalid", None
    mapping = dict(items)
    if not mapping:
        return "empty", mapping
    version = mapping.get("schemaVersion")
    if isinstance(version, bool) or not isinstance(version, int) or version <= 0:
        return "invalid", mapping
    if version > SCHEMA_VERSION:
        return "unsupported_schema", mapping
    if version != SCHEMA_VERSION:
        return "invalid", mapping
    return "valid", mapping


def _policy_x(policy):
    items = _mapping_items(policy)
    if items is None:
        return None
    mapping = dict(items)
    if mapping.get("mode") != CENTER_MODE:
        return None
    return _finite(mapping.get("x"))


def resolve_horizontal_center(layer, layer_width=None):
    """Resolve only a stored coordinate; artwork never participates."""

    width = _finite(layer_width)
    if width is None:
        width = _finite(_value(getattr(layer, "width", None)))
    advance_center = width / 2.0 if width is not None else None
    root_present, root = read_root(layer)
    root_state, root_mapping = _schema_state(root_present, root)
    policy_present = False
    policy = None
    if root_mapping is not None:
        policy_present, policy = _mapping_value(root_mapping, "centerX")

    if not policy_present:
        return HorizontalCenterResolution(
            "default", root_state, False, None, advance_center, False
        )
    if root_state == "unsupported_schema":
        return HorizontalCenterResolution(
            "unsupported_schema",
            root_state,
            True,
            None,
            advance_center,
            True,
            "Unsupported IconGrid centering schema; using configured position.",
        )
    stored_x = _policy_x(policy) if root_state == "valid" else None
    if stored_x is None:
        return HorizontalCenterResolution(
            "invalid",
            root_state,
            True,
            None,
            advance_center,
            True,
            "Invalid IconGrid horizontal center; using configured position.",
        )
    return HorizontalCenterResolution(
        "valid", root_state, True, stored_x, stored_x, False
    )


def _editable_root(layer):
    present, root = read_root(layer)
    state, mapping = _schema_state(present, root)
    if state in ("missing", "empty"):
        return present, root, {}
    if state == "unsupported_schema":
        raise CenteringError("Unsupported IconGrid centering schema is read-only.")
    if state != "valid":
        raise CenteringError("Invalid IconGrid centering data cannot be changed safely.")
    return present, root, dict(mapping)


def prepare_set_policy(layer, center_x):
    """Build a fixed-coordinate policy replacement without inspecting artwork."""

    coordinate = _finite(center_x)
    if coordinate is None:
        raise CenteringError("IconGrid horizontal center must be a finite number.")
    before_present, before_value, root = _editable_root(layer)
    policy_present, policy = _mapping_value(root, "centerX")
    policy_items = _mapping_items(policy) if policy_present else None
    next_policy = dict(policy_items) if policy_items is not None else {}
    next_policy.pop("role", None)
    next_policy["mode"] = CENTER_MODE
    next_policy["x"] = coordinate
    root["schemaVersion"] = SCHEMA_VERSION
    root["centerX"] = next_policy
    return PolicyChange(before_present, before_value, True, root)


def prepare_set_policy_for_paths(layer, paths):
    """Snapshot the union midpoint of the supplied paths."""

    bounds = union_bounds(paths)
    if bounds is None:
        raise CenteringError("Select at least one path with finite bounds.")
    return prepare_set_policy(layer, bounds_center_x(bounds))


def prepare_set_policy_for_layer_content(layer):
    """Snapshot the union midpoint of the layer's paths and components."""

    bounds = layer_content_bounds(layer)
    if bounds is None:
        raise CenteringError("The layer has no path or component with finite bounds.")
    return prepare_set_policy(layer, bounds_center_x(bounds))


def prepare_set_policy_for_advance(layer):
    """Snapshot the current advance-width midpoint."""

    width = _finite(_value(getattr(layer, "width", None)))
    if width is None:
        raise CenteringError("The layer advance width must be a finite number.")
    return prepare_set_policy(layer, width / 2.0)


def prepare_reset_policy(layer):
    """Build a centerX-only removal while preserving sibling data."""

    before_present, before_value = read_root(layer)
    if not before_present:
        return PolicyChange(False, None, False, None)
    state, root = _schema_state(True, before_value)
    if state == "unsupported_schema":
        raise CenteringError("Unsupported IconGrid centering schema is read-only.")
    if state != "valid":
        raise CenteringError("Invalid IconGrid centering data cannot be reset safely.")
    root = dict(root)
    root.pop("centerX", None)
    meaningful = {key: value for key, value in root.items() if key != "schemaVersion"}
    if not meaningful:
        return PolicyChange(True, before_value, False, None)
    return PolicyChange(True, before_value, True, root)


def write_root(layer, present, value):
    """Write one namespaced root and return verified detached readback."""

    if present:
        _mapping_set(layer, "userData", ROOT_KEY, _detached(value))
    else:
        _mapping_delete(layer, "userData", ROOT_KEY)
    read_present, read_value = read_root(layer)
    if read_present != bool(present):
        raise RuntimeError("IconGrid centering user data did not survive readback.")
    if present and _plain(read_value) != _plain(value):
        raise RuntimeError("IconGrid centering user data readback did not match the write.")
    return read_present, read_value


__all__ = [
    "CENTER_MODE",
    "CenteringError",
    "HorizontalCenterResolution",
    "NOTIFICATION_NAME",
    "PolicyChange",
    "ROOT_KEY",
    "SCHEMA_VERSION",
    "bounds_center_x",
    "layer_content_bounds",
    "layer_content_shapes",
    "path_bounds",
    "path_is_selected",
    "prepare_reset_policy",
    "prepare_set_policy",
    "prepare_set_policy_for_advance",
    "prepare_set_policy_for_layer_content",
    "prepare_set_policy_for_paths",
    "read_root",
    "resolve_horizontal_center",
    "selected_path_bounds",
    "selected_paths",
    "shape_bounds",
    "union_bounds",
    "write_root",
]
