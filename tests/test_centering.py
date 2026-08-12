from __future__ import absolute_import

import math
import unittest

from tests import support  # noqa: F401
from glyphs_icon_grid.centering import (
    CENTER_MODE,
    ROOT_KEY,
    CenteringError,
    layer_content_bounds,
    prepare_reset_policy,
    prepare_set_policy,
    prepare_set_policy_for_advance,
    prepare_set_policy_for_layer_content,
    prepare_set_policy_for_paths,
    resolve_horizontal_center,
    selected_paths,
    write_root,
)


class Point(object):
    def __init__(self, x, y):
        self.x = x
        self.y = y


class Rect(object):
    def __init__(self, x, y, width, height):
        self.origin = Point(x, y)
        self.size = type("Size", (), {"width": width, "height": height})()


class Shape(object):
    def __init__(
        self,
        bounds=(0, 0, 0, 0),
        attributes=None,
        selected=False,
        node_selected=False,
    ):
        self.attributes = dict(attributes or {})
        self.bounds = Rect(*bounds)
        self.selected = selected
        self.nodes = [type("Node", (), {"selected": node_selected})()]


class Layer(object):
    def __init__(
        self,
        paths=None,
        components=None,
        shapes=None,
        width=1000,
        user_data=None,
    ):
        self.paths = list(paths or [])
        self.components = list(components or [])
        if shapes is not None:
            self.shapes = list(shapes)
        self.width = width
        self.userData = dict(user_data or {})


def active_root(x, extra=None, center_extra=None):
    center = {"mode": CENTER_MODE, "x": x}
    center.update(center_extra or {})
    value = {"schemaVersion": 1, "centerX": center}
    value.update(extra or {})
    return {ROOT_KEY: value}


class CenteringTests(unittest.TestCase):
    def test_absent_policy_keeps_unoverridden_advance_candidate(self):
        layer = Layer([Shape((100, 20, 200, 300))], width=900)
        result = resolve_horizontal_center(layer)
        self.assertEqual(result.state, "default")
        self.assertFalse(result.policy_present)
        self.assertFalse(result.use_explicit_center)
        self.assertEqual(result.resolved_x, 450.0)

    def test_stored_coordinate_is_fixed_when_artwork_and_width_change(self):
        path = Shape((100, 20, 200, 300), attributes={"com.litsquare.role": "body"})
        layer = Layer([path], width=1000, user_data=active_root(275))
        result = resolve_horizontal_center(layer)
        self.assertEqual(result.state, "valid")
        self.assertEqual(result.stored_x, 275.0)
        self.assertEqual(result.resolved_x, 275.0)
        self.assertTrue(result.use_explicit_center)

        path.bounds = Rect(700, -20, 80, 120)
        path.attributes["com.litsquare.role"] = "detail"
        layer.width = 1400
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 275.0)
        layer.paths = []
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 275.0)

    def test_coordinate_accepts_any_finite_real_but_not_boolean_or_nonfinite(self):
        for coordinate in (-120, 0, 1450.25):
            layer = Layer(user_data=active_root(coordinate))
            self.assertEqual(resolve_horizontal_center(layer).resolved_x, float(coordinate))
        for coordinate in (True, math.nan, math.inf, "not-a-number"):
            layer = Layer(user_data=active_root(coordinate))
            result = resolve_horizontal_center(layer)
            self.assertEqual(result.state, "invalid")
            self.assertFalse(result.use_explicit_center)
            self.assertTrue(result.fallback)

    def test_role_bounds_and_future_policies_are_not_resolved(self):
        obsolete = Layer(
            width=600,
            user_data={
                ROOT_KEY: {
                    "schemaVersion": 1,
                    "centerX": {"mode": "roleBounds", "role": "body"},
                }
            },
        )
        result = resolve_horizontal_center(obsolete)
        self.assertEqual(result.state, "invalid")
        self.assertEqual(result.resolved_x, 300.0)
        self.assertFalse(result.use_explicit_center)
        future = Layer(user_data={ROOT_KEY: {"schemaVersion": 2, "centerX": {}}})
        self.assertEqual(resolve_horizontal_center(future).state, "unsupported_schema")

    def test_selected_paths_snapshot_union_midpoint_without_role_mutation(self):
        direct = Shape(
            (100, 0, 200, 300),
            selected=True,
            attributes={"com.litsquare.role": "detail", "com.example.keep": 7},
        )
        via_node = Shape((500, 0, 100, 300), node_selected=True)
        invalid = Shape((math.nan, 0, 100, 300), selected=True)
        unselected = Shape((900, 0, 50, 50))
        layer = Layer([direct, via_node, invalid, unselected])
        self.assertEqual(selected_paths(layer), [direct, via_node, invalid])

        change = prepare_set_policy_for_paths(layer, selected_paths(layer))
        write_root(layer, change.after_present, change.after_value)
        self.assertEqual(layer.userData[ROOT_KEY]["centerX"], {"mode": "coordinate", "x": 350.0})
        self.assertEqual(direct.attributes["com.litsquare.role"], "detail")
        self.assertEqual(direct.attributes["com.example.keep"], 7)
        self.assertEqual(via_node.attributes, {})
        self.assertEqual(unselected.attributes, {})

        direct.bounds = Rect(-1000, 0, 10, 10)
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 350.0)

    def test_selected_path_snapshot_requires_one_finite_bound(self):
        with self.assertRaises(CenteringError):
            prepare_set_policy_for_paths(Layer(), [])
        invalid = Shape((math.nan, 0, 100, 100), selected=True)
        with self.assertRaises(CenteringError):
            prepare_set_policy_for_paths(Layer([invalid]), [invalid])

    def test_layer_content_unions_paths_and_components(self):
        path = Shape((100, 20, 200, 300))
        component = Shape((600, -10, 100, 50))
        layer = Layer(paths=[path], components=[component])
        self.assertEqual(layer_content_bounds(layer), (100.0, -10.0, 700.0, 320.0))
        change = prepare_set_policy_for_layer_content(layer)
        self.assertEqual(change.after_value["centerX"]["x"], 400.0)

        path.bounds = Rect(-500, 0, 20, 20)
        component.bounds = Rect(1200, 0, 20, 20)
        write_root(layer, change.after_present, change.after_value)
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 400.0)

    def test_layer_content_prefers_unified_shapes_and_rejects_empty_layer(self):
        unified_path = Shape((50, 0, 100, 100))
        unified_component = Shape((350, 0, 100, 100))
        ignored_proxy = Shape((-1000, 0, 10, 10))
        layer = Layer(
            paths=[ignored_proxy],
            components=[ignored_proxy],
            shapes=[unified_path, unified_component],
        )
        self.assertEqual(layer_content_bounds(layer), (50.0, 0.0, 450.0, 100.0))
        with self.assertRaises(CenteringError):
            prepare_set_policy_for_layer_content(Layer())

    def test_advance_snapshot_does_not_follow_width(self):
        layer = Layer(width=1043)
        change = prepare_set_policy_for_advance(layer)
        write_root(layer, change.after_present, change.after_value)
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 521.5)
        layer.width = 1200
        self.assertEqual(resolve_horizontal_center(layer).resolved_x, 521.5)

    def test_set_preserves_namespaces_unknown_fields_and_replaces_obsolete_role(self):
        path = Shape(
            (100, 0, 200, 200),
            attributes={"com.litsquare.role": "container", "mask": True},
        )
        layer = Layer(
            [path],
            user_data={
                "com.example.keep": {"value": 9},
                ROOT_KEY: {
                    "schemaVersion": 1,
                    "future": {"keep": True},
                    "centerX": {
                        "mode": "roleBounds",
                        "role": "body",
                        "futureOption": {"keep": True},
                    },
                },
            },
        )
        change = prepare_set_policy(layer, 321.25)
        write_root(layer, change.after_present, change.after_value)
        self.assertEqual(layer.userData["com.example.keep"], {"value": 9})
        self.assertEqual(layer.userData[ROOT_KEY]["future"], {"keep": True})
        self.assertEqual(
            layer.userData[ROOT_KEY]["centerX"],
            {"mode": "coordinate", "x": 321.25, "futureOption": {"keep": True}},
        )
        self.assertEqual(path.attributes, {"com.litsquare.role": "container", "mask": True})

    def test_set_rejects_nonfinite_coordinate_malformed_root_and_future_schema(self):
        for value in (True, None, math.nan, math.inf):
            with self.assertRaises(CenteringError):
                prepare_set_policy(Layer(), value)
        with self.assertRaises(CenteringError):
            prepare_set_policy(Layer(user_data={ROOT_KEY: {"centerX": {}}}), 200)
        with self.assertRaises(CenteringError):
            prepare_set_policy(
                Layer(user_data={ROOT_KEY: {"schemaVersion": 2, "centerX": {}}}),
                200,
            )

    def test_reset_removes_only_center_and_preserves_siblings_and_roles(self):
        path = Shape(attributes={"com.litsquare.role": "body"})
        layer = Layer([path], user_data=active_root(200, extra={"future": {"keep": True}}))
        change = prepare_reset_policy(layer)
        self.assertTrue(change.after_present)
        write_root(layer, change.after_present, change.after_value)
        self.assertEqual(layer.userData[ROOT_KEY], {"schemaVersion": 1, "future": {"keep": True}})
        self.assertEqual(path.attributes["com.litsquare.role"], "body")

    def test_reset_deletes_schema_only_root_and_can_remove_obsolete_center(self):
        layer = Layer(
            user_data={
                ROOT_KEY: {
                    "schemaVersion": 1,
                    "centerX": {"mode": "roleBounds", "role": "body"},
                }
            }
        )
        change = prepare_reset_policy(layer)
        self.assertFalse(change.after_present)
        write_root(layer, change.after_present, change.after_value)
        self.assertNotIn(ROOT_KEY, layer.userData)

    def test_reset_rejects_future_schema_and_misspelled_domain_is_ignored(self):
        future = Layer(user_data={ROOT_KEY: {"schemaVersion": 2, "centerX": {}}})
        with self.assertRaises(CenteringError):
            prepare_reset_policy(future)
        misspelled = Layer(
            width=700,
            user_data={
                "com.leetsquare.icongrid": {
                    "schemaVersion": 1,
                    "centerX": {"mode": "coordinate", "x": 100},
                }
            },
        )
        result = resolve_horizontal_center(misspelled)
        self.assertEqual(result.state, "default")
        self.assertEqual(result.resolved_x, 350.0)


if __name__ == "__main__":
    unittest.main()
