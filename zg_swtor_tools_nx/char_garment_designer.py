'''
Assembler of SWTOR armor gear
'''

import bpy

from bpy.props import IntProperty, EnumProperty, PointerProperty, StringProperty, BoolProperty
from bpy.types import Operator, PropertyGroup













# #############################################################################
# region MAIN OPERATOR
# #############################################################################

class ZGSWTOR_PCS_OT_garment(Operator):
    bl_label = "Assemble Player Character's Armor"
    bl_idname = "zgswtor.garment_designer"
    bl_description = (
        "Assembles a SWTOR Player Character's armor gear.\n"
        "\n"
        "\n"
        "Requires:\n"
        "• Setting in the SWTOR IO Tools preferences panel's Resources Directory field\n"
        "   the path to a SWTOR assets extraction's 'resources' folder.\n"
        "   Filling the Legacy Resources Directory field is optional.\n"
    )
    bl_options = {'REGISTER', 'UNDO'}


    @classmethod
    def poll(cls, context):
        checks = requirements_checks()
        return checks["resources"]


    def execute(self, context):
        
        bpy.context.window.cursor_set("WAIT")

        # generate_character(self, context)

        bpy.context.window.cursor_set("DEFAULT")

        return {"FINISHED"}

# endregion ###################################################################





# #############################################################################
# region REGISTRATIONS
# #############################################################################

# Registration order: property group before anything that references it.
classes = (
    ZGSWTOR_PCS_OT_garment,
)


def register():
    
    # global _SWTOR_DATA
    
    # if not _SWTOR_DATA:
    #     load_swtor_bundled_data()

    
    for cls in classes:
        bpy.utils.register_class(cls)


    bpy.types.Scene.zgswtor_pcs_garment_fqn = StringProperty(
        name="Interactive Mode",
        description=(
            "In Interactive Mode the character is regenerated at every settings change\n"
            "instead of waiting for clicking on the 'Assemble' button for confirmation"
        ),
        default=False,
        update=sliders_values_limiter,
    )
    
    
def unregister():
    # Remove the scene attribute first, then unregister classes in reverse.
    # del bpy.types.Scene.zgswtor_pcs_sliders

    
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

    if on_document_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(on_document_load)
        
# Allows running the file directly from Blender's Text Editor for testing.
if __name__ == "__main__":
    register()
    
# endregion ###################################################################