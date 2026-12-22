"""Small Tk and TkinterMapView fakes shared by adapter tests."""

import sys
import types
from unittest.mock import Mock


class FakeWidget:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.options = dict(kwargs)
        self.value = ""
        self.rows = {}
        self.callbacks = {}
        self.cancelled = []
        self.protocols = {}
        self.destroyed = False
        self.title_text = None
        self.geometry_text = None
        self._next_row = 0
        self._next_after_id = 0

    def pack(self, *args, **kwargs):
        return self

    def grid(self, *args, **kwargs):
        return self

    def config(self, **kwargs):
        self.options.update(kwargs)

    configure = config

    def insert(self, index, value):
        self.value = str(value)

    def delete(self, first, last=None):
        self.value = ""

    def get(self):
        return self.value

    def heading(self, *args, **kwargs):
        pass

    def column(self, *args, **kwargs):
        pass

    def yview(self, *args):
        pass

    def set(self, *args):
        pass

    def get_children(self):
        return tuple(self.rows)

    def after(self, delay, callback, *args):
        self._next_after_id += 1
        callback_id = f"after-{self._next_after_id}"
        self.callbacks[callback_id] = (delay, callback, args)
        return callback_id

    def after_cancel(self, callback_id):
        self.cancelled.append(callback_id)
        self.callbacks.pop(callback_id, None)

    def protocol(self, name, callback):
        self.protocols[name] = callback

    def title(self, value):
        self.title_text = value

    def geometry(self, value):
        self.geometry_text = value

    def destroy(self):
        self.destroyed = True


class FakeTk(FakeWidget):
    pass


class FakeEntry(FakeWidget):
    pass


class FakeTree(FakeWidget):
    def insert(self, parent, where, values):
        self._next_row += 1
        row_id = str(self._next_row)
        self.rows[row_id] = values
        return row_id

    def delete(self, *items):
        if not items:
            self.rows.clear()
            return
        for item in items:
            self.rows.pop(item, None)


class FakeMarker:
    def __init__(self):
        self.position = None

    def set_position(self, latitude, longitude):
        self.position = (latitude, longitude)


class FakePolygon:
    def __init__(self):
        self.deleted = False

    def delete(self):
        self.deleted = True


class FakeMap(FakeWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.position = None
        self.zoom = None
        self.click_command = None
        self.marker = FakeMarker()
        self.polygon_calls = []
        self.polygons = []
        self.bounds = None

    def set_position(self, latitude, longitude):
        self.position = (latitude, longitude)

    def set_zoom(self, zoom):
        self.zoom = zoom

    def add_left_click_map_command(self, callback):
        self.click_command = callback

    def set_marker(self, latitude, longitude, text=None):
        self.marker = FakeMarker()
        self.marker.set_position(latitude, longitude)
        return self.marker

    def set_polygon(self, position_list, **kwargs):
        polygon = FakePolygon()
        self.polygon_calls.append((position_list, kwargs))
        self.polygons.append(polygon)
        return polygon

    def fit_bounding_box(self, top_left, bottom_right):
        self.bounds = (top_left, bottom_right)


def install_fake_tk():
    tk = types.ModuleType("tkinter")
    tk.Tk = FakeTk
    tk.Misc = FakeWidget
    tk.messagebox = types.SimpleNamespace(showerror=Mock())
    tk.ttk = types.SimpleNamespace(
        Frame=FakeWidget,
        LabelFrame=FakeWidget,
        Label=FakeWidget,
        Entry=FakeEntry,
        Button=FakeWidget,
        Treeview=FakeTree,
        Scrollbar=FakeWidget,
    )
    sys.modules["tkinter"] = tk
    sys.modules["tkinter.messagebox"] = tk.messagebox
    sys.modules["tkinter.ttk"] = tk.ttk

    map_module = types.ModuleType("tkintermapview")
    map_module.TkinterMapView = FakeMap
    sys.modules["tkintermapview"] = map_module
    return tk, map_module


tk, map_module = install_fake_tk()
