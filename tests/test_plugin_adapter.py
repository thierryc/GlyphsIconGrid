from __future__ import absolute_import

import importlib.util
import os
import sys
import types
import unittest

from tests import support


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_PATH = os.path.join(
    ROOT, "IconGrid.glyphsReporter", "Contents", "Resources", "plugin.py"
)


class FakePath(object):
    instances = []

    def __init__(self):
        self.operations = []
        self.width = None
        self.stroked = False
        self.__class__.instances.append(self)

    @classmethod
    def bezierPath(cls):
        return cls()

    def moveToPoint_(self, point):
        self.operations.append(("move", point))

    def lineToPoint_(self, point):
        self.operations.append(("line", point))

    def appendBezierPathWithRect_(self, rect):
        self.operations.append(("rect", rect))

    def appendBezierPathWithOvalInRect_(self, rect):
        self.operations.append(("oval", rect))

    def setLineWidth_(self, width):
        self.width = width

    def stroke(self):
        self.stroked = True

    def fill(self):
        self.operations.append(("fill",))


class FakeColor(object):
    set_values = []

    def __init__(self, value="semantic", alpha=1.0):
        self.value = value
        self.alpha = alpha

    @classmethod
    def controlAccentColor(cls):
        return cls()

    @classmethod
    def gridColor(cls):
        return cls("grid")

    @classmethod
    def whiteColor(cls):
        return cls("white")

    @classmethod
    def systemOrangeColor(cls):
        return cls("orange")

    @classmethod
    def colorWithCalibratedRed_green_blue_alpha_(cls, red, green, blue, alpha):
        return cls((red, green, blue), alpha)

    def colorWithAlphaComponent_(self, alpha):
        return self.__class__(self.value, alpha)

    def set(self):
        self.__class__.set_values.append((self.value, self.alpha))
        return None


class FakeGlyphsApplication(object):
    def __init__(self):
        self.callbacks = []
        self.redraw_count = 0

    def localize(self, values):
        return values["en"]

    def addCallback(self, callback, operation):
        entry = (callback, operation)
        if entry not in self.callbacks:
            self.callbacks.append(entry)

    def removeCallback(self, callback, operation=None):
        self.callbacks = [
            entry
            for entry in self.callbacks
            if not (
                entry[0] == callback
                and (operation is None or entry[1] == operation)
            )
        ]

    def redraw(self):
        self.redraw_count += 1


FAKE_GLYPHS = FakeGlyphsApplication()


class FakeReporterPlugin(object):
    def __init__(self):
        self.controller = None
        self.messages = []
        self.scale = 2.0
        self.drawn_text = []

    def getScale(self):
        return self.scale

    def logToConsole(self, message):
        self.messages.append(message)

    def drawTextAtPoint(self, *arguments):
        self.drawn_text.append(arguments)


class FakeMenuItem(object):
    def __init__(self):
        self.title = ""
        self.action = None
        self.target = None
        self.enabled = True
        self.submenu = None

    @classmethod
    def alloc(cls):
        return cls()

    @classmethod
    def separatorItem(cls):
        item = cls()
        item.title = "separator"
        item.enabled = False
        return item

    def initWithTitle_action_keyEquivalent_(self, title, action, key):
        self.title = title
        self.action = action
        return self

    def setTarget_(self, target):
        self.target = target

    def setEnabled_(self, enabled):
        self.enabled = bool(enabled)

    def setSubmenu_(self, submenu):
        self.submenu = submenu


class FakeMenu(object):
    def __init__(self):
        self.title = ""
        self.items = []

    @classmethod
    def alloc(cls):
        return cls()

    def initWithTitle_(self, title):
        self.title = title
        return self

    def addItem_(self, item):
        self.items.append(item)


class FakeNotificationCenter(object):
    notifications = []

    @classmethod
    def defaultCenter(cls):
        return cls()

    def postNotificationName_object_userInfo_(self, name, owner, info):
        self.__class__.notifications.append((name, owner, info))


class FakeUndoManager(object):
    def __init__(self):
        self.depth = 0
        self.group_count = 0
        self.handlers = []
        self.action_names = []

    def beginUndoGrouping(self):
        self.depth += 1
        self.group_count += 1

    def endUndoGrouping(self):
        self.depth -= 1

    def registerUndoWithTarget_handler_(self, target, handler):
        self.handlers.append((target, handler))

    def setActionName_(self, name):
        self.action_names.append(name)

    def undo(self):
        target, handler = self.handlers.pop()
        handler(target)


class Parameter(object):
    def __init__(self, name, value, active=True):
        self.name = name
        self.value = value
        self.active = active


class StemDefinition(object):
    def __init__(self, name, horizontal=False):
        self.name = name
        self.horizontal = horizontal


class MetricDefinition(object):
    def __init__(self, metric_type, metric_id, predicate=None):
        self.type = metric_type
        self.id = metric_id
        self.identifier = metric_id
        self.filter = predicate


class MetricValue(object):
    def __init__(self, position, overshoot=0):
        self.position = position
        self.overshoot = overshoot


class FakeGraphicView(object):
    def __init__(self, layer, window):
        self.layer = layer
        self._window = window
        self.invalidation_requests = []

    def activeLayer(self):
        return self.layer

    def getActiveLocation_(self, event):
        return event.point

    def window(self):
        return self._window

    def setNeedsDisplay_(self, value):
        self.invalidation_requests.append(bool(value))


class FakeController(object):
    def __init__(self, draw_tool, event_tool, layer):
        self.draw_tool = draw_tool
        self.event_tool = event_tool
        self.graphic_view = FakeGraphicView(layer, self)

    def view(self):
        return self

    def window(self):
        return self

    def windowController(self):
        return self

    def toolDrawDelegate(self):
        return self.draw_tool

    def toolEventDelegate(self):
        return self.event_tool

    def toolEventDelegateSelected(self):
        return self.draw_tool

    def graphicView(self):
        return self.graphic_view


class FakeMouseEvent(object):
    def __init__(self, point, window=None):
        self.point = point
        self._window = window

    def window(self):
        return self._window


class FakeNotification(object):
    def __init__(self, point, window=None):
        self.event = FakeMouseEvent(point, window=window)

    def object(self):
        return self.event


class FakeTool(object):
    def __init__(self, class_name, dragging=False, drag_start=(0.0, 0.0), group_id=None):
        self.class_name = class_name
        self.dragging = dragging
        self.dragStart = drag_start
        self.currentTool = None
        self.kvc_values = {}
        self.groupID = group_id if group_id is not None else {
            "GlyphsToolSelect": 10,
            "GlyphsToolText": 20,
            "GlyphsToolDraw": 30,
            "PenTool": 30,
            "GlyphsToolPrimitives": 50,
            "GlyphsToolPrimitivesRect": 50,
            "GlyphsToolPrimitivesCircle": 50,
            "AnnotationTool": 50,
            "GlyphsToolHand": 70,
            "GlyphsToolZoom": 70,
        }.get(class_name, 10)

    def isKindOfClass_(self, class_name):
        if self.class_name == class_name:
            return True
        return (
            self.class_name in ("GlyphsToolPrimitivesRect", "GlyphsToolPrimitivesCircle")
            and class_name == "GlyphsToolPrimitives"
        )

    def className(self):
        return self.class_name

    def valueForKey_(self, key):
        if key not in self.kvc_values:
            raise KeyError(key)
        return self.kvc_values[key]


class FakeDragPoints(object):
    def __init__(self, points=None):
        self.points = list(points or [])

    def count(self):
        return len(self.points)

    def lastPoint(self):
        return self.points[-1]


class FakeNode(object):
    def __init__(self, point):
        self.position = point

    def isKindOfClass_(self, class_name):
        return class_name == "GSNode"


class FakeAnchor(object):
    def __init__(self, point):
        self.position = point

    def isKindOfClass_(self, class_name):
        return class_name == "GSAnchor"


class SemanticPoint(object):
    def __init__(self, x, y):
        self.x = x
        self.y = y


class SemanticRect(object):
    def __init__(self, x, y, width, height):
        self.origin = SemanticPoint(x, y)
        self.size = type("Size", (), {"width": width, "height": height})()


class SemanticPath(object):
    def __init__(self, role, bounds, selected=False):
        self.attributes = {}
        if role is not None:
            self.attributes["com.litsquare.role"] = role
        self.bounds = SemanticRect(*bounds)
        self.selected = selected
        self.nodes = []


class SemanticComponent(object):
    def __init__(self, bounds):
        self.bounds = SemanticRect(*bounds)


class FreshNodeProxy(object):
    """Model fresh PyObjC wrappers for one retained native GSNode."""

    def __init__(self, token, state):
        self.token = token
        self.state = state

    @property
    def position(self):
        return self.state["position"]

    def isKindOfClass_(self, class_name):
        return class_name == "GSNode"

    def __hash__(self):
        return hash(self.token)

    def __eq__(self, other):
        return isinstance(other, FreshNodeProxy) and self.token == other.token


def owner(**values):
    result = type("Owner", (), {})()
    result.customParameters = [Parameter(name, value) for name, value in values.items()]
    return result


def layer_fixture(
    font_parameters=None,
    master_parameters=None,
    width=1000,
    selection=None,
    stem_definitions=None,
    stem_values=None,
    metric_definitions=None,
    metric_values=None,
    paths=None,
    components=None,
    shapes=None,
    user_data=None,
):
    font = owner(**(font_parameters or {}))
    font.upm = 1000
    font.stems = list(stem_definitions or [])
    font.metrics = list(metric_definitions or [])
    document = type("Document", (), {})()
    document.undoManager = FakeUndoManager()
    font.parent = document
    master = owner(**(master_parameters or {}))
    master.ascender = 800
    master.capHeight = 700
    master.xHeight = 500
    master.descender = -200
    master.stems = stem_values or {}
    master.metrics = metric_values or {}
    glyph = type("Glyph", (), {"parent": font})()
    attributes = {
        "parent": glyph,
        "master": master,
        "width": width,
        "selection": list(selection or []),
        "paths": list(paths or []),
        "components": list(components or []),
        "userData": dict(user_data or {}),
        "change_depth": 0,
        "change_count": 0,
        "beginChanges": lambda self: setattr(self, "change_depth", self.change_depth + 1),
        "endChanges": lambda self: (
            setattr(self, "change_depth", self.change_depth - 1),
            setattr(self, "change_count", self.change_count + 1),
        ),
    }
    if shapes is not None:
        attributes["shapes"] = list(shapes)
    layer = type(
        "Layer",
        (),
        attributes,
    )()
    return layer


class PluginAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_modules = {
            name: sys.modules.get(name)
            for name in ("objc", "AppKit", "Foundation", "GlyphsApp", "GlyphsApp.plugins")
        }
        objc = types.ModuleType("objc")
        objc.python_method = lambda function: function
        appkit = types.ModuleType("AppKit")
        appkit.NSBezierPath = FakePath
        appkit.NSColor = FakeColor
        appkit.NSMakeRect = lambda x, y, width, height: (x, y, width, height)
        appkit.NSClassFromString = lambda name: name
        appkit.NSMenu = FakeMenu
        appkit.NSMenuItem = FakeMenuItem
        foundation = types.ModuleType("Foundation")
        foundation.NSNotificationCenter = FakeNotificationCenter
        glyphs = types.ModuleType("GlyphsApp")
        glyphs.Glyphs = FAKE_GLYPHS
        glyphs.GSMetricsTypeMidHeight = 5
        glyphs.MOUSEMOVED = "mouseMovedNotification"
        plugins = types.ModuleType("GlyphsApp.plugins")
        plugins.ReporterPlugin = FakeReporterPlugin
        sys.modules.update({
            "objc": objc,
            "AppKit": appkit,
            "Foundation": foundation,
            "GlyphsApp": glyphs,
            "GlyphsApp.plugins": plugins,
        })
        spec = importlib.util.spec_from_file_location("icon_grid_test_plugin", PLUGIN_PATH)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("icon_grid_test_plugin", None)
        for name, module in cls.original_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def setUp(self):
        FakePath.instances = []
        FakeColor.set_values = []
        FakeNotificationCenter.notifications = []
        FAKE_GLYPHS.callbacks = []
        FAKE_GLYPHS.redraw_count = 0
        self.plugin = self.module.GlyphsIconGridReporter()
        self.plugin.settings()

    def configure_tool(
        self,
        layer,
        dragging=False,
        class_name="GlyphsToolSelect",
        scale=2.0,
        controller_as_method=False,
        draw_class_name=None,
    ):
        self.plugin.scale = scale
        event_tool = FakeTool(class_name, dragging)
        draw_tool = FakeTool(draw_class_name or class_name, False)
        controller = FakeController(draw_tool, event_tool, layer)
        self.plugin.controller = (lambda: controller) if controller_as_method else controller
        return controller

    def test_menu_has_no_additional_ui(self):
        self.assertEqual(self.plugin.menuName, "Icon Grid")
        self.assertFalse(hasattr(self.plugin, "generalContextMenus"))

    def test_context_submenu_exposes_fixed_position_presets(self):
        selected = SemanticPath("detail", (100, 0, 200, 300), selected=True)
        component = SemanticComponent((600, 0, 100, 100))
        layer = layer_fixture(paths=[selected], components=[component])
        self.configure_tool(layer)
        menu = self.plugin.conditionalContextMenus()[0]["menu"]
        self.assertEqual(menu.title, "Icon Grid")
        self.assertEqual(
            [item.title for item in menu.submenu.items],
            [
                "Center on Selected Paths",
                "Center on Layer Content",
                "Center in Advance Width",
                "separator",
                "Reset Horizontal Center",
            ],
        )
        self.assertTrue(menu.submenu.items[0].enabled)
        self.assertTrue(menu.submenu.items[1].enabled)
        self.assertTrue(menu.submenu.items[2].enabled)
        self.assertFalse(menu.submenu.items[4].enabled)

        layer.userData["com.litsquare.icongrid"] = {
            "schemaVersion": 1,
            "centerX": {"mode": "coordinate", "x": 200},
        }
        refreshed = self.plugin.conditionalContextMenus()[0]["menu"]
        self.assertTrue(refreshed.submenu.items[4].enabled)

    def test_selected_path_set_and_reset_are_namespaced_verified_and_undoable(self):
        selected = SemanticPath("detail", (100, 0, 200, 300), selected=True)
        selected.attributes["container"] = "preserve"
        layer = layer_fixture(paths=[selected], user_data={"com.example.keep": 7})
        self.configure_tool(layer)
        manager = layer.parent.parent.parent.undoManager

        self.plugin.centerOnSelectedPaths_(None)
        self.assertEqual(
            layer.userData["com.litsquare.icongrid"],
            {
                "schemaVersion": 1,
                "centerX": {"mode": "coordinate", "x": 200.0},
            },
        )
        self.assertEqual(layer.userData["com.example.keep"], 7)
        self.assertEqual(selected.attributes["com.litsquare.role"], "detail")
        self.assertEqual(selected.attributes["container"], "preserve")
        self.assertNotIn("com.litsquare.icongrid.centerX", selected.attributes)
        self.assertEqual(manager.group_count, 1)
        self.assertEqual(manager.depth, 0)
        self.assertEqual(layer.change_depth, 0)
        self.assertEqual(layer.change_count, 1)
        self.assertEqual(FAKE_GLYPHS.redraw_count, 1)
        self.assertEqual(
            FakeNotificationCenter.notifications[-1][0],
            "com.litsquare.icongrid.changed",
        )

        manager.undo()
        self.assertNotIn("com.litsquare.icongrid", layer.userData)
        self.assertEqual(selected.attributes["com.litsquare.role"], "detail")
        manager.undo()
        self.assertIn("com.litsquare.icongrid", layer.userData)
        self.assertEqual(selected.attributes["com.litsquare.role"], "detail")

        self.plugin.resetHorizontalCenter_(None)
        self.assertNotIn("com.litsquare.icongrid", layer.userData)
        self.assertEqual(selected.attributes["com.litsquare.role"], "detail")
        self.assertEqual(FakeNotificationCenter.notifications[-1][2]["action"], "reset")

    def test_layer_content_and_advance_presets_store_snapshots(self):
        path = SemanticPath("body", (100, 0, 200, 300))
        component = SemanticComponent((600, 0, 100, 100))
        layer = layer_fixture(paths=[path], components=[component], width=1043)
        self.configure_tool(layer)
        self.plugin.centerOnLayerContent_(None)
        self.assertEqual(
            layer.userData["com.litsquare.icongrid"]["centerX"],
            {"mode": "coordinate", "x": 400.0},
        )
        component.bounds = SemanticRect(900, 0, 100, 100)
        self.assertEqual(path.attributes["com.litsquare.role"], "body")
        self.plugin.centerInAdvanceWidth_(None)
        self.assertEqual(
            layer.userData["com.litsquare.icongrid"]["centerX"],
            {"mode": "coordinate", "x": 521.5},
        )
        layer.width = 1200
        self.plugin._centering_render_cache = None
        _config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(geometry.center[0], 521.5)

    def test_context_set_is_disabled_and_safe_without_selected_paths(self):
        unselected = SemanticPath(None, (100, 0, 200, 300))
        layer = layer_fixture(paths=[unselected])
        self.configure_tool(layer)
        menu = self.plugin.conditionalContextMenus()[0]["menu"]
        self.assertFalse(menu.submenu.items[0].enabled)
        self.assertTrue(menu.submenu.items[1].enabled)
        self.assertTrue(menu.submenu.items[2].enabled)
        self.plugin.centerOnSelectedPaths_(None)
        self.assertEqual(unselected.attributes, {})
        self.assertEqual(layer.userData, {})
        self.assertTrue(any("finite bounds" in message.lower() for message in self.plugin.messages))

        empty = layer_fixture()
        self.configure_tool(empty)
        empty_menu = self.plugin.conditionalContextMenus()[0]["menu"]
        self.assertFalse(empty_menu.submenu.items[0].enabled)
        self.assertFalse(empty_menu.submenu.items[1].enabled)
        self.assertTrue(empty_menu.submenu.items[2].enabled)

    def test_background_batches_and_strokes_geometry(self):
        self.plugin.background(layer_fixture())
        stroked = [path for path in FakePath.instances if path.stroked]
        self.assertGreaterEqual(len(stroked), 4)
        self.assertTrue(all(path.width > 0 for path in stroked))
        self.assertTrue(any(operation[0] == "oval" for path in stroked for operation in path.operations))
        self.assertTrue(
            all(value == (10.0 / 255.0, 132.0 / 255.0, 1.0) for value, _alpha in FakeColor.set_values)
        )

    def test_fixed_center_does_not_move_with_artwork_and_draws_status(self):
        path = SemanticPath("body", (100, 20, 200, 300))
        layer = layer_fixture(
            paths=[path],
            user_data={
                "com.litsquare.icongrid": {
                    "schemaVersion": 1,
                    "centerX": {"mode": "coordinate", "x": 200},
                }
            },
            metric_definitions=[MetricDefinition(5, "mid-height")],
            metric_values={"mid-height": MetricValue(353)},
        )
        self.configure_tool(layer)
        _config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(geometry.center, (200.0, 353.0))

        self.plugin.foreground(layer)
        labels = [args for args in self.plugin.drawn_text if args[0] == "Horizontal center · x 200"]
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0][2], 10.0)
        self.assertEqual(labels[0][3].value, (10.0 / 255.0, 132.0 / 255.0, 1.0))
        self.assertTrue(any(path.stroked for path in FakePath.instances))
        self.assertFalse(any(("fill",) in path.operations for path in FakePath.instances))

        path.bounds = SemanticRect(300, 20, 200, 300)
        path.attributes["com.litsquare.role"] = "detail"
        self.plugin._centering_render_cache = None
        _config, moved = self.plugin._geometry_for_layer(layer)
        self.assertEqual(moved.center, (200.0, 353.0))

    def test_invalid_policy_uses_configured_position_and_draws_amber_warning(self):
        layer = layer_fixture(
            width=800,
            font_parameters={"IconGrid.width": 600, "IconGrid.origin": "bottom-left"},
            user_data={
                "com.litsquare.icongrid": {
                    "schemaVersion": 1,
                    "centerX": {"mode": "roleBounds", "role": "body"},
                }
            },
        )
        self.configure_tool(layer)
        _config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(geometry.center[0], 300.0)
        self.plugin.foreground(layer)
        self.assertTrue(
            any(
                args[0] == "Horizontal center setting invalid · using configured position"
                for args in self.plugin.drawn_text
            )
        )
        self.assertTrue(any(value == "orange" for value, _alpha in FakeColor.set_values))
        self.assertFalse(any(("fill",) in path.operations for path in FakePath.instances))

    def test_invalid_parameters_warn_once_across_redraws(self):
        layer = layer_fixture(font_parameters={"IconGrid.columns": "invalid"})
        self.plugin.background(layer)
        self.plugin.background(layer)
        matching = [message for message in self.plugin.messages if "IconGrid.columns" in message]
        self.assertEqual(len(matching), 1)

    def test_master_grid_size_reaches_the_rendered_geometry(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.gridSize": 40,
                "IconGrid.gridMode": "even",
            },
            master_parameters={
                "IconGrid.gridSize": 72,
                "IconGrid.gridMode": "odd",
            },
        )
        config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(config.grid_size, 72.0)
        self.assertEqual(config.grid_mode, "odd")
        self.assertEqual(geometry.axis_lines, [])
        self.assertTrue(all(ring.radius % 72.0 == 0 for ring in geometry.rings))

    def test_master_h_stem_is_the_default_rendered_grid_size(self):
        layer = layer_fixture(
            stem_definitions=[
                StemDefinition("e Horizontal Stem", horizontal=True),
                StemDefinition("H Vertical Stem"),
                StemDefinition("H Horizontal Stem", horizontal=True),
            ],
            stem_values={
                "e Horizontal Stem": 62,
                "H Vertical Stem": 90,
                "H Horizontal Stem": 84,
            },
        )
        config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(config.grid_size, 84.0)
        self.assertEqual(geometry.center, (500.0, 350.0))
        self.assertEqual(len(geometry.rings), 2)
        self.assertTrue(all(ring.radius % 84.0 == 0 for ring in geometry.rings))

    def test_master_mid_height_centers_the_complete_rendered_geometry(self):
        layer = layer_fixture(
            metric_definitions=[
                MetricDefinition(5, "filtered", predicate="category == symbol"),
                MetricDefinition(5, "mid-height"),
            ],
            metric_values={
                "filtered": MetricValue(400),
                "mid-height": MetricValue(353, overshoot=12),
            },
        )
        config, geometry = self.plugin._geometry_for_layer(layer)
        self.assertEqual(config.baseline_offset, 147.0)
        self.assertEqual(geometry.canvas.as_tuple(), (0.0, -147.0, 1000.0, 853.0))
        self.assertEqual(geometry.center, (500.0, 353.0))
        self.assertTrue(all(ring.cy == 353.0 for ring in geometry.rings))
        self.assertTrue(all(spoke.y1 == 353.0 for spoke in geometry.spokes))
        self.assertTrue(
            all(keyline.y + keyline.height / 2.0 == 353.0 for keyline in geometry.keylines)
        )

    def test_missing_layer_is_safe_noop(self):
        self.assertIsNone(self.plugin.background(None))
        self.assertEqual(FakePath.instances, [])

    def test_creation_hover_callback_lifecycle_is_idempotent(self):
        self.plugin.willActivate()
        self.plugin.willActivate()
        self.assertEqual(len(FAKE_GLYPHS.callbacks), 1)
        self.assertEqual(FAKE_GLYPHS.callbacks[0][1], "mouseMovedNotification")

        self.plugin._creation_hover_layer = object()
        self.plugin._creation_hover_point = (100.0, 200.0)
        self.plugin._creation_hover_hits = (object(),)
        self.plugin._hover_render_cache = (object(), object(), object(), (), 2.0)
        self.plugin.willDeactivate()
        self.assertEqual(FAKE_GLYPHS.callbacks, [])
        self.assertIsNone(self.plugin._creation_hover_layer)
        self.assertIsNone(self.plugin._creation_hover_point)
        self.assertEqual(self.plugin._creation_hover_hits, ())
        self.assertIsNone(self.plugin._hover_render_cache)

    def test_draw_rectangle_and_circle_hover_while_idle(self):
        for class_name in (
            "GlyphsToolDraw",
            "GlyphsToolPrimitives",
            "GlyphsToolPrimitivesRect",
            "GlyphsToolPrimitivesCircle",
        ):
            with self.subTest(class_name=class_name):
                self.setUp()
                layer = layer_fixture(
                    font_parameters={
                        "IconGrid.columns": 10,
                        "IconGrid.rows": 10,
                        "IconGrid.padding": 2,
                        "IconGrid.rings": 0,
                        "IconGrid.spokes": 0,
                        "IconGrid.showKeylines": False,
                        "IconGrid.origin": "bottom-left",
                    }
                )
                controller = self.configure_tool(
                    layer,
                    dragging=False,
                    class_name=class_name,
                )
                self.plugin.background(layer)
                FakePath.instances = []
                self.plugin.willActivate()
                self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
                self.assertEqual(controller.graphic_view.invalidation_requests, [True])
                self.assertEqual(FAKE_GLYPHS.redraw_count, 0)
                self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
                self.assertEqual(controller.graphic_view.invalidation_requests, [True])
                self.plugin._mouse_moved(FakeNotification((199.1, 237.3)))
                self.assertEqual(controller.graphic_view.invalidation_requests, [True])

                self.plugin.background(layer)
                self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

                self.plugin._mouse_moved(FakeNotification((201.1, 237.3)))
                self.assertEqual(
                    controller.graphic_view.invalidation_requests,
                    [True, True],
                )
                self.assertEqual(FAKE_GLYPHS.redraw_count, 0)
                FakePath.instances = []
                self.plugin.background(layer)
                self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_shape_drag_mouse_moves_never_request_global_redraw(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            }
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolPrimitivesCircle",
        )
        self.plugin.willActivate()
        self.plugin.background(layer)
        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
        self.assertEqual(controller.graphic_view.invalidation_requests, [True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

        controller.event_tool.dragging = True
        controller.event_tool.kvc_values["selectionDrag"] = (200.9, 237.3)
        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
        self.plugin._mouse_moved(FakeNotification((300.0, 300.0)))

        self.assertEqual(controller.graphic_view.invalidation_requests, [True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)
        self.assertIsNone(self.plugin._creation_hover_point)
        self.assertEqual(self.plugin._creation_hover_hits, ())

        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_ten_thousand_hover_events_use_one_cached_render(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            }
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolPrimitivesCircle",
        )
        self.plugin.background(layer)
        cached_render = self.plugin._hover_render_cache
        geometry_calls = []

        def unexpected_geometry_resolution(callback_layer):
            geometry_calls.append(callback_layer)
            raise AssertionError("mouse callbacks must use the cached render")

        self.plugin._geometry_for_layer = unexpected_geometry_resolution
        self.plugin.willActivate()
        for index in range(10000):
            x = 199.1 if index % 2 else 200.9
            self.plugin._mouse_moved(FakeNotification((x, 237.3)))

        self.assertEqual(geometry_calls, [])
        self.assertIs(self.plugin._hover_render_cache, cached_render)
        self.assertEqual(controller.graphic_view.invalidation_requests, [True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

    def test_hover_invalidates_only_the_active_edit_view(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            }
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolDraw",
        )
        self.plugin.background(layer)

        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
        self.plugin._mouse_moved(FakeNotification((201.1, 237.3)))
        self.assertEqual(controller.graphic_view.invalidation_requests, [True, True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

        controller.graphic_view.setNeedsDisplay_ = None
        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))
        self.assertEqual(controller.graphic_view.invalidation_requests, [True, True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

    def test_other_window_events_clear_hover_once_without_global_redraw(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            }
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolDraw",
        )
        self.plugin.background(layer)
        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))

        other_window = object()
        self.plugin._mouse_moved(
            FakeNotification((200.9, 237.3), window=other_window)
        )
        self.plugin._mouse_moved(
            FakeNotification((200.9, 237.3), window=other_window)
        )

        self.assertEqual(controller.graphic_view.invalidation_requests, [True, True])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)
        self.assertIsNone(self.plugin._creation_hover_point)

    def test_missing_and_invalid_cached_scales_fail_closed(self):
        layer = layer_fixture()
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolPrimitivesRect",
        )
        del self.plugin.scale
        self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
        self.assertEqual(controller.graphic_view.invalidation_requests, [])

        for scale in (0, -1, None, float("nan"), float("inf")):
            with self.subTest(scale=scale):
                self.plugin.scale = scale
                self.plugin.background(layer)
                self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
                self.assertIsNone(self.plugin._hover_render_cache)

        self.assertEqual(controller.graphic_view.invalidation_requests, [])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

    def test_hover_observer_contains_and_warns_once_for_runtime_errors(self):
        layer = layer_fixture()
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolDraw",
        )

        def fail(_controller, _notification):
            raise RuntimeError("simulated callback failure")

        self.plugin._handle_mouse_moved = fail
        self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
        self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))

        matching = [
            message
            for message in self.plugin.messages
            if "Hover callback" in message
        ]
        self.assertEqual(len(matching), 1)
        self.assertEqual(controller.graphic_view.invalidation_requests, [])
        self.assertEqual(FAKE_GLYPHS.redraw_count, 0)

    def test_creation_hover_never_changes_edit_node_behavior(self):
        node = FakeNode((250.0, 237.3))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[node],
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolDraw",
        )
        self.plugin.willActivate()
        self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

        controller.event_tool = FakeTool("GlyphsToolSelect", False)
        controller.draw_tool = controller.event_tool
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

        node.position = (200.0, 237.3)
        controller.event_tool.dragging = True
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_active_shape_endpoint_wins_over_cached_idle_hover(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            }
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolPrimitivesRect",
        )
        self.plugin.willActivate()
        self.plugin._mouse_moved(FakeNotification((200.9, 237.3)))

        controller.event_tool.dragging = True
        controller.event_tool.kvc_values["selectionDrag"] = (201.1, 237.3)
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))
        self.assertIsNone(self.plugin._creation_hover_point)

        controller.event_tool.dragging = False
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_pencil_annotation_and_other_layers_ignore_creation_hover(self):
        for class_name in ("PenTool", "AnnotationTool", "GlyphsToolSelect"):
            with self.subTest(class_name=class_name):
                self.setUp()
                layer = layer_fixture()
                self.configure_tool(layer, dragging=False, class_name=class_name)
                self.plugin.willActivate()
                self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
                self.plugin.background(layer)
                self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

        self.setUp()
        active_layer = layer_fixture()
        other_layer = layer_fixture()
        self.configure_tool(
            active_layer,
            dragging=False,
            class_name="GlyphsToolDraw",
        )
        self.plugin.willActivate()
        self.plugin._mouse_moved(FakeNotification((200.0, 237.3)))
        self.plugin.background(other_layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_dragging_selected_node_highlights_guides_last_at_constant_screen_width(self):
        node = FakeNode((850.0, 500.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.width": 1000,
                "IconGrid.height": 1000,
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 1,
                "IconGrid.rings": 4,
                "IconGrid.spokes": 0,
                "IconGrid.origin": "bottom-left",
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        FakePath.instances = []
        FakeColor.set_values = []

        node.position = (900.0, 500.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)

        highlighted = FakePath.instances[-1]
        self.assertTrue(highlighted.stroked)
        self.assertEqual(highlighted.width, 0.7)
        self.assertTrue(any(operation[0] == "oval" for operation in highlighted.operations))
        self.assertTrue(any(operation[0] == "rect" for operation in highlighted.operations))
        self.assertAlmostEqual(FakeColor.set_values[-1][1], 0.448)

    def test_draw_tool_uses_newly_selected_node_for_alignment(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.width": 1000,
                "IconGrid.height": 1000,
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[],
        )
        controller = self.configure_tool(layer, dragging=False, class_name="GlyphsToolDraw")
        self.plugin.background(layer)
        FakePath.instances = []

        layer.selection.append(FakeNode((200.0, 200.0)))
        controller.event_tool.dragging = True
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_draw_tool_uses_live_drag_point_before_a_node_is_selected(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[],
        )
        controller = self.configure_tool(
            layer,
            dragging=True,
            class_name="GlyphsToolDraw",
        )
        controller.event_tool.dragStart = (250.0, 237.3)
        controller.event_tool.kvc_values["dragCurrent"] = (200.9, 237.3)
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_rectangle_and_circle_use_only_the_active_native_drag_endpoint(self):
        for class_name in ("GlyphsToolPrimitivesRect", "GlyphsToolPrimitivesCircle"):
            self.setUp()
            layer = layer_fixture(
                font_parameters={
                    "IconGrid.columns": 10,
                    "IconGrid.rows": 10,
                    "IconGrid.padding": 2,
                    "IconGrid.rings": 0,
                    "IconGrid.spokes": 0,
                    "IconGrid.showKeylines": False,
                    "IconGrid.origin": "bottom-left",
                },
                selection=[],
            )
            controller = self.configure_tool(layer, dragging=False, class_name=class_name)
            controller.event_tool.dragStart = (250.0, 237.3)
            controller.event_tool.kvc_values["selectionDrag"] = (200.9, 237.3)

            self.plugin.background(layer)
            self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

            controller.event_tool.dragging = True
            controller.event_tool.kvc_values["selectionDrag"] = (201.1, 237.3)
            FakePath.instances = []
            self.plugin.background(layer)
            self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

            controller.event_tool.kvc_values["selectionDrag"] = (200.9, 237.3)
            FakePath.instances = []
            self.plugin.background(layer)
            self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_pencil_uses_live_stroke_points_and_clears_after_mouse_up(self):
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            },
            selection=[],
        )
        controller = self.configure_tool(layer, dragging=False, class_name="PenTool")
        drag_points = FakeDragPoints([(200.9, 237.3)])
        controller.event_tool.kvc_values["dragPoints"] = drag_points

        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

        drag_points.points.append((200.9, 237.3))
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

        drag_points.points = []
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_annotation_drag_keeps_grid_but_never_highlights(self):
        node = FakeNode((250.0, 237.3))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False, class_name="AnnotationTool")
        self.plugin.background(layer)

        node.position = (200.0, 237.3)
        controller.event_tool.dragging = True
        controller.event_tool.kvc_values["selectionDrag"] = (200.0, 237.3)
        FakePath.instances = []
        self.plugin.background(layer)

        self.assertTrue(any(path.stroked for path in FakePath.instances))
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_selected_node_without_active_drag_does_not_highlight(self):
        layer = layer_fixture(selection=[FakeNode((0.0, 100.0))])
        self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_lasso_drag_with_static_selected_nodes_does_not_highlight(self):
        node = FakeNode((0.0, 100.0))
        layer = layer_fixture(selection=[node])
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        FakePath.instances = []

        controller.event_tool.dragging = True
        self.plugin.background(layer)
        layer.selection.append(FakeNode((100.0, 100.0)))
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_only_nodes_that_move_can_highlight_a_guide(self):
        moving = FakeNode((250.0, 250.0))
        stationary = FakeNode((400.0, 250.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[moving, stationary],
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        FakePath.instances = []

        moving.position = (200.0, 250.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)

        highlighted = [path for path in FakePath.instances if path.width == 0.7][-1]
        highlighted_points = [point for operation, point in highlighted.operations if operation != "rect"]
        self.assertTrue(any(point[0] == 200.0 for point in highlighted_points))
        self.assertFalse(any(point[0] == 400.0 for point in highlighted_points))

    def test_alignment_highlight_is_suppressed_above_sixty_four_moving_nodes(self):
        nodes = [
            FakeNode((250.0, float(index * 10)))
            for index in range(65)
        ]
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=nodes,
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)

        for node in nodes:
            node.position = (200.0, node.position[1])
        controller.event_tool.dragging = True
        FakePath.instances = []
        self.plugin.background(layer)

        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_alignment_highlight_accepts_sixty_four_moving_nodes(self):
        nodes = [
            FakeNode((250.0, float(index * 10)))
            for index in range(64)
        ]
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=nodes,
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)

        for node in nodes:
            node.position = (200.0, node.position[1])
        controller.event_tool.dragging = True
        FakePath.instances = []
        self.plugin.background(layer)

        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_dragging_without_selected_node_ignores_cursor_and_non_nodes(self):
        for selection in ([], [FakeAnchor((0.0, 100.0))]):
            FakePath.instances = []
            layer = layer_fixture(selection=selection)
            self.configure_tool(layer, dragging=True)
            self.plugin.background(layer)
            self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_alignment_highlight_can_be_disabled_by_custom_parameter(self):
        node = FakeNode((50.0, 100.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.width": 1000,
                "IconGrid.height": 1000,
                "IconGrid.alignmentHighlight": False,
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        FakePath.instances = []

        node.position = (0.0, 100.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

    def test_callable_controller_shape_supports_drag_alignment(self):
        node = FakeNode((250.0, 200.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.width": 1000,
                "IconGrid.height": 1000,
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False, controller_as_method=True)
        self.plugin.background(layer)
        FakePath.instances = []

        node.position = (200.0, 200.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_active_event_tool_controls_temporary_drag_state(self):
        node = FakeNode((250.0, 200.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            },
            selection=[node],
        )
        controller = self.configure_tool(
            layer,
            dragging=False,
            class_name="GlyphsToolSelect",
            draw_class_name="GlyphsToolDraw",
        )
        self.plugin.background(layer)
        FakePath.instances = []

        node.position = (200.0, 200.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_native_node_identity_survives_fresh_python_proxies(self):
        state = {"position": (250.0, 200.0)}
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.padding": 2,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
            },
        )
        layer.__class__.selection = property(
            lambda _layer: [FreshNodeProxy("native-node-1", state)]
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)
        FakePath.instances = []

        state["position"] = (200.0, 200.0)
        controller.event_tool.dragging = True
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_new_drag_session_resets_prior_alignment_without_mouseup_draw(self):
        node = FakeNode((250.0, 200.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)

        node.position = (200.0, 200.0)
        controller.event_tool.dragging = True
        controller.event_tool.dragStart = (250.0, 200.0)
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

        controller.event_tool.dragStart = (200.0, 200.0)
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

        node.position = (100.0, 200.0)
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

    def test_default_alignment_tolerance_is_strict_and_scale_independent(self):
        node = FakeNode((250.0, 250.0))
        layer = layer_fixture(
            font_parameters={
                "IconGrid.columns": 10,
                "IconGrid.rows": 10,
                "IconGrid.rings": 0,
                "IconGrid.spokes": 0,
                "IconGrid.showKeylines": False,
                "IconGrid.origin": "bottom-left",
                "IconGrid.gridMode": "even",
            },
            selection=[node],
        )
        controller = self.configure_tool(layer, dragging=False)
        self.plugin.background(layer)

        node.position = (201.1, 250.0)
        controller.event_tool.dragging = True
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 0.7 for path in FakePath.instances))

        node.position = (200.9, 250.0)
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 0.7 for path in FakePath.instances))

        controller.event_tool.dragging = False
        node.position = (250.0, 250.0)
        self.plugin.scale = 1.0
        self.plugin.background(layer)

        node.position = (202.1, 250.0)
        controller.event_tool.dragging = True
        controller.event_tool.dragStart = (250.0, 250.0)
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertFalse(any(path.width == 1.4 for path in FakePath.instances))

        node.position = (201.9, 250.0)
        FakePath.instances = []
        self.plugin.background(layer)
        self.assertTrue(any(path.width == 1.4 for path in FakePath.instances))

    def test_hand_tool_suppresses_grid_and_alignment(self):
        layer = layer_fixture(selection=[FakeNode((0.0, 100.0))])
        self.configure_tool(layer, dragging=True, class_name="GlyphsToolHand")
        self.plugin.background(layer)
        self.assertEqual(FakePath.instances, [])


if __name__ == "__main__":
    unittest.main()
