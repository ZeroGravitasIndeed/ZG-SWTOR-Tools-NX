"""Reusable inline-search selectors for Blender 4.5+.

Each selector is configured with a plain mapping:
    display_name -> stored_value

The display name is what prop_search matches and stores on the Scene.
The stored value can be resolved with resolve_selection(selector_id, name).

Add/remove selector definitions in SELECTORS to support multiple menus.
"""

import bpy
from bpy.app.handlers import persistent
from bpy.props import CollectionProperty, StringProperty
from bpy.types import Panel, PropertyGroup


# ---------------------------------------------------------------------------
# Configuration: replace these examples with your own plain dictionaries.
# ---------------------------------------------------------------------------

SELECTORS = {
    "furniture": {
        "label": "Furniture",
        "items": {
            "Wooden Chair": "assets.furniture.chairs.wooden_chair",
            "Steel Table": "assets.furniture.tables.steel_table",
        },
    },
    "materials": {
        "label": "Materials",
        "items": {
            "Oak": "materials.wood.oak",
            "Concrete": "materials.masonry.concrete",
        },
    },
}

# Blender property names must be valid and unique. These names are generated
# from selector IDs; use simple IDs containing letters, digits, and underscores.


# ---------------------------------------------------------------------------
# Generic selector implementation
# ---------------------------------------------------------------------------

class SearchEntry(PropertyGroup):
    """Collection item consumed by UILayout.prop_search."""
    value: StringProperty(name="Value")


def _scene_property(selector_id):
    return f"search_{selector_id}"


def _collection_property(selector_id):
    return f"search_items_{selector_id}"


def resolve_selection(selector_id, display_name):
    """Return the configured value for a selection, or None if invalid."""
    selector = SELECTORS.get(selector_id)
    if not selector or not isinstance(display_name, str):
        return None
    return selector["items"].get(display_name)


def _populate_collections():
    """Populate WindowManager collections outside draw()/registration context."""
    for wm in bpy.data.window_managers:
        for selector_id, selector in SELECTORS.items():
            collection = getattr(wm, _collection_property(selector_id))
            items = selector["items"]

            # Rebuild if count differs or entries no longer match the config.
            if (len(collection) == len(items) and
                    all(entry.name == name and entry.value == value
                        for entry, (name, value) in zip(collection, items.items()))):
                continue

            collection.clear()
            for display_name, value in items.items():
                entry = collection.add()
                entry.name = display_name
                entry.value = value


def _populate_once():
    _populate_collections()
    return None


@persistent
def _on_load_post(_dummy):
    _populate_collections()


class VIEW3D_PT_inline_search_selectors(Panel):
    """Example sidebar panel drawing one collapsible inline selector per config."""
    bl_label = "Search Selectors"
    bl_idname = "VIEW3D_PT_inline_search_selectors"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Selectors"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        wm = context.window_manager

        for selector_id, selector in SELECTORS.items():
            header, body = layout.panel(
                f"inline_search_{selector_id}",
                default_closed=(selector_id != next(iter(SELECTORS))),
            )
            header.label(text=selector["label"])

            if body is None:
                continue

            scene_prop = _scene_property(selector_id)
            collection_prop = _collection_property(selector_id)

            body.prop_search(
                scene,
                scene_prop,
                wm,
                collection_prop,
                text="",
                icon="VIEWZOOM",
            )

            selected_name = getattr(scene, scene_prop)
            selected_value = resolve_selection(selector_id, selected_name)
            if selected_value is not None:
                column = body.column(align=True)
                column.label(text=f"Selected: {selected_name}")
                column.label(text=f"Value: {selected_value}")


_CLASSES = (
    SearchEntry,
    VIEW3D_PT_inline_search_selectors,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)

    # Scene properties persist in the .blend; WindowManager collections are
    # session data and are rebuilt from SELECTORS.
    for selector_id in SELECTORS:
        setattr(
            bpy.types.Scene,
            _scene_property(selector_id),
            StringProperty(name=SELECTORS[selector_id]["label"]),
        )
        setattr(
            bpy.types.WindowManager,
            _collection_property(selector_id),
            CollectionProperty(type=SearchEntry),
        )

    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)

    if not bpy.app.timers.is_registered(_populate_once):
        bpy.app.timers.register(_populate_once, first_interval=0.0)


def unregister():
    if bpy.app.timers.is_registered(_populate_once):
        bpy.app.timers.unregister(_populate_once)

    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)

    for selector_id in reversed(tuple(SELECTORS)):
        delattr(bpy.types.WindowManager, _collection_property(selector_id))
        delattr(bpy.types.Scene, _scene_property(selector_id))

    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
