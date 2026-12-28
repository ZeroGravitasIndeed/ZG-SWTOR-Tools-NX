import bpy
import addon_utils
from pathlib import Path

from .addon_checks import requirements_checks


ADDON_FOLDER     = Path(__file__).resolve().parent
ADDON_TEMP_FILES = ADDON_FOLDER / "addon_temp_files"
CHARACTER_JSON_PATH = ADDON_TEMP_FILES / "My Player Character.json"
        
Y_SCALING_GRAL = 0.9
Y_SCALING_INFO = 0.75
Y_SCALING_SPACER = 0.6


# Progress Bar
import zg_swtor_tools_nx.addon_utils_blender.progress_lib as progress_lib
# Unique task key; prefix with the add-on name to avoid collisions.
PROGRESS_BAR_TASKS_PREFIX = "zg_swtor_tools_nx.pcs_designer."






# ################################################################################
# 3D VIEWPORT SIDEBAR
# ################################################################################
# region



# ----------------------------------------------------------------------------
# Addon Status Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_status_3dview(bpy.types.Panel):
    
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "ZG SWTOR Tools NX Status"

    def draw(self, context):
        
        checks = requirements_checks()

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # ZG Status
        # region
        # ------------------------
        tool_section_zgstatus = layout.column(align=True)
        tool_section_zgstatus.scale_y = Y_SCALING_INFO


        # Status lines
        tool_section_zgstatus.alert = not checks["swtor_io_tools"]
        tool_section_zgstatus.label(text="• SWTOR I/O Tools Add-on: " + checks["swtor_io_tools_status"])

        tool_section_zgstatus.alert = not checks["resources"]
        tool_section_zgstatus.label(text="• SWTOR 'resources' Folder: " + checks["resources_status"])

        tool_section_zgstatus.alert = not checks["legacy_resources"]
        tool_section_zgstatus.label(text="• SWTOR Legacy 'resources': " + checks["legacy_resources_status"])
        
        
        # tool_section_zgstatus.alert = not checks["custom_shaders"]
        # tool_section_zgstatus.label(text="• ZG Custom Shaders: " + checks["custom_shaders_status"])
        
        
        # Visible explanation for items in red
        if (
            not checks["resources"]
            or not checks["custom_shaders"]
            or not checks["swtor_io_tools"]
            ):
                        
            tool_section_info = layout.column(align=True)
            tool_section_info.scale_y = Y_SCALING_INFO
            tool_section_info.label(text="Check tools in red's tooltips for info")
            tool_section_info.label(text="on any missing requirements.")
            
        
        # tool_section_iotoolspref.operator("zgswtor.open_gr2_addon_preferences", text="SWTOR I/O Tools Add-on's Prefs")        
        if checks["swtor_io_tools_status"] != "NOT INSTALLED":


            tool_section_iotoolspref = layout.box().column(align=False)
            tool_section_iotoolspref.separator(factor=Y_SCALING_SPACER)
            
            # tool_section_iotoolspref.alert = not checks["swtor_io_tools"]
            tool_section_iotoolspref.operator("zgswtor.open_gr2_addon_preferences", text="SWTOR I/O Tools Add-on's Prefs")

            if checks["swtor_io_tools"] == True:
                gr2_addon_prefs = bpy.context.preferences.addons["swtor_io_tools"].preferences

                tool_section_iotoolspref.scale_y = Y_SCALING_GRAL
                # tool_section_iotoolspref.label(text=".gr2 Models Import / Handling Settings:")
                split_row = tool_section_iotoolspref.split(factor=0.53)
                col1 = split_row.column()
                col2 = split_row.column()
                col1.prop(gr2_addon_prefs,"gr2_scale_object", text="Scale By")
                col2.prop(gr2_addon_prefs,"gr2_scale_factor", text="")
                col2.enabled = gr2_addon_prefs.gr2_scale_object

                tool_section_iotoolspref.prop(gr2_addon_prefs,"gr2_apply_axis_conversion")
                
                split_row = tool_section_iotoolspref.split(factor=0.53, align=True)
                col1 = split_row.column()
                col2 = split_row.column()
                col1.prop(gr2_addon_prefs,"gr2_import_skeleton_default", text="Import Skeletons")
                col2.prop(gr2_addon_prefs,"gr2_bind_to_skeleton_default", text="Bind To Them")

            



        # use swtor_ui_tools .gr2 import settings checkbox
        tool_section = layout.column()
        tool_section.scale_y = Y_SCALING_GRAL

        zg_swtor_tools_prefs = context.preferences.addons["zg_swtor_tools_nx"].preferences
        tool_section.prop(zg_swtor_tools_prefs,"use_gr2_scale_custom_prop", text="Use SWTOR Obj. Scale Data")
        # ------------------------
        # endregion







# ----------------------------------------------------------------------------
# region CHARACTER TOOLS TAB
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_character_designer(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Character Designer"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):

        checks = requirements_checks()        

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # region pcs_designer UI
        # ------------------------
        
        TASK_KEY = "zg_swtor_tools_nx.pcs_designer"

        # IF THERE IS NO PCS DESIGNER'S CACHE FILE,
        # SHOW PRE-PROCESS BUTTON
        if not checks['pcs_cache']:
            tool_section = layout.box()
            
            heading = tool_section.column()
            heading.label(text="PLAYER CHARACTER DESIGNER")
            
            info_col = tool_section.column()
            info_col.scale_y = Y_SCALING_INFO
            info_col.label(text="This tool needs to pre-process")
            info_col.label(text="the data in the Resources folder")
            info_col.label(text="(Player Character and Armor Gear)")
            info_col.label(text="Which will take a few minutes.")
            info_col.label()
            info_col.label(text="It'll save this data for future")
            info_col.label(text="sessions or when there is")
            info_col.label(text="a SWTOR Game Update.")
            info_col.label()
            
            process_button_col = tool_section.column()

            progress_col = tool_section.column()
            if not progress_lib.draw(progress_col, PROGRESS_BAR_TASKS_PREFIX + "pcs", type="BAR", hide_inactive=False):
                process_button_col.operator("zgswtor.process_swtor_data", text="Pre-Process  SWTOR Data")
                progress_col.label(text="pcs nodes")
            else:
                preprocess_button_col.label(text="PROCESSING…")

            if not progress_lib.draw(progress_col, PROGRESS_BAR_TASKS_PREFIX + "itm", type="BAR", hide_inactive=False):
                progress_col.label(text="itm nodes")

        else:
            
            tool_section = layout.box()
            
            _SLIDERS_SLOTS = (
                'appSlotHead',
                'appSlotAge',
                'appSlotComplexion',
                'appSlotEyeColor',
                'appSlotFaceHair',
                'appSlotFacePaint',
                'appSlotHair',
                'appSlotHairColor',
                'appSlotSkinColor',
            )

            pcs_sliders = context.scene.zgswtor_pcs_sliders
            pcs_sliders_labels = context.scene.zgswtor_pcs_sliders_labels
            pcs_sliders_limits = context.scene.zgswtor_pcs_sliders_limits
            pcs_slots = context.scene.zgswtor_pcs_slots
            pcs_dyes = context.scene.zgswtor_pcs_dyes

            heading = tool_section.column()
            heading.label(text="PLAYER CHARACTER DESIGNER")



            # JEDIPEDIA URL PARSING BLOCK
            col = tool_section.column()
            col.label(text="Optional: Process Jedipedia URL")
            col.prop(context.scene, "zgswtor_pcs_jedipedia_pc_url", text="")
            
            parse_button = tool_section.row()
            parse_button.operator("zgswtor.pcs_jedipedia_url_parser", text="Process URL")
            parse_button.scale_y = 0.9

            tool_section.separator(type="LINE", factor=0.4)


            
            # tool_section.separator(type="LINE", factor=0.4)


            # MENUS BLOCK
            
            split=tool_section.split(factor=0.35)
            split.enabled = checks["swtor_io_tools"] and checks["resources"]
            split.alert = not split.enabled

            
            split_col=split.column()
            split_col.label(text="Class")
            split_col.label(text="Gender")
            split_col.label(text="Species")
            # split_col.label(text="Body Type")
            
            split_col=split.column()
            split_col.prop(pcs_sliders, "pcs_class", text="")
            split_col.prop(pcs_sliders, "pcs_gender", text="")
            split_col.prop(pcs_sliders, "pcs_species", text="")
            # split_col.prop(sliders, "pcs_bodytype", text="")

            # tool_section.separator(type="LINE", factor=0.4)


            # SLIDERS BLOCK

            # I want to preserve some 100 px or so for the right-side half.
            sidebar_width_px = context.region.width
            
            fields_width_px = 110  # Desired width
            rightside_width_fac = (1 - (fields_width_px / sidebar_width_px) )
            split=tool_section.split(factor=rightside_width_fac)
            
            split.enabled = checks["swtor_io_tools"] and checks["resources"]
            split.alert = not split.enabled

            
            # Labels column.
            split_col=split.column()
            
            split.enabled = checks["swtor_io_tools"] and checks["resources"]
            split.alert = not split.enabled
            
            split_col.label(text="Body Type")
            
            labels_count = 0
            for slider_slot in _SLIDERS_SLOTS:
                slider_label = getattr(pcs_sliders_labels, slider_slot)
                if slider_label != "":
                    split_col.label(text=slider_label)
                    labels_count += 1

            # Fill empty slider menu lines to keep
            # the block's height constant and nice.
            # We are doing 10 lines instead of 9
            # to space Dark Side Corruption.
            if labels_count < 9:
                for l in range(9 - labels_count):
                    split_col.label(text="")
            
            split_col.label(text="Dark Side Corruption")

            
            # Sliders column
            split_col=split.column(align=False)
            
            # Body Type is its own block because it isn't
            # in the _SLIDERS_SLOTS list.
            split_col_row = split_col.row(align=True)
            split_col_row.prop(pcs_sliders, "pcs_bodytype", text="")
            split_col_row.label(text=" of 4")


            # Rest of sliders
            split_col_row = split_col.row(align=False)
            for slider_slot in _SLIDERS_SLOTS:
                slider_label = getattr(pcs_sliders_labels, slider_slot)
                slider_limit = getattr(pcs_sliders_limits, slider_slot)
                if slider_label != "":
                    split_col_row = split_col.row(align=True)
                    split_col_row.prop(pcs_sliders, slider_slot, text="")
                    split_col_row.label(text=f" of {slider_limit}")


            # Fill empty slider menu lines
            if labels_count < 9:
                for l in range(9 - labels_count):
                    split_col.label(text="")

            
            # Alignment is its own thing, too.
            # We are putting it at the bottom.
            split_col_row = split_col.row(align=True)
            split_col_row.prop(pcs_sliders, "pcs_alignment", text="")
            split_col_row.label(text="(0-5)")


            # Legacy/Modern assets checkbox.

            split = tool_section.split(factor=0.43, align=True)
            left_split, right_split = split, split
            left_split.prop(context.scene, "zgswtor_pcs_mixed_legacy_mode"  , text="Legacy Skins")
            right_split.prop(context.scene, "zgswtor_pcs_full_legacy_mode", text="Full Legacy Mode")
            split.enabled = checks["legacy_resources"]
            split.alert = not checks["legacy_resources"]


            # GARMENTS BLOCK

            _GARMENT_SLOTS = {
                'appSlotChest':  "Chest",
                'appSlotFace':   "Head",
                'appSlotLeg':    "Legs",
                'appSlotBoot':   "Boots",
                'appSlotWaist':  "Waist",
                'appSlotBracer': "Bracers",
                'appSlotHand':   "Hands",
            }

            tool_section.separator(type="LINE", factor=0.4)
            
            split=tool_section.split(factor=0.46,align=False)
            left_split, right_split = split, split
            
            left_split.operator("zgswtor.pcs_armor_set_loader",text="Load Armor Set")
            right_split.prop(pcs_slots, "armor_set", text="")
            
            
            split=tool_section.split(factor=0.2,align=True)
            left_split, right_split = split.column(align=True), split.column(align=True)
            
            # for slot_name in _GARMENT_SLOTS.keys():
                
            #     left_split.label(text=_GARMENT_SLOTS[slot_name])
            #     # left_split.separator(type="SPACE", factor=0.5)
                
            #     row = right_split.row()
            #     row.prop(pcs_slots, slot_name, text="")
            #     row.prop(pcs_dyes, slot_name, text="")
            #     # right_split.separator(type="SPACE", factor=0.5)
            
            split=tool_section.split(factor=rightside_width_fac)
            left_split, right_split = split.column(), split.column()

            for slot_name in _GARMENT_SLOTS.keys():
                
                split = left_split.split()
                split_labels, split_inputs = split, split
                split_labels.label(text=_GARMENT_SLOTS[slot_name])
                split_inputs.prop(pcs_slots, slot_name, text="")
                
                right_split.prop(pcs_dyes, slot_name, text="")
            
            
            
            
            # CHECKBOXES AND BUTTONS BLOCK

            tool_section.separator(type="LINE", factor=0.4)

            # Interactive Mode checkbox.
            split = tool_section.split(factor=rightside_width_fac)
            split_left, split_right = split.row(), split.row()
            
            split_left.enabled = checks["swtor_io_tools"] and checks["resources"]
            split_left.alert = not split.enabled

            split_left.prop(context.scene, "zgswtor_pcs_interactive_mode", text="Interactive Mode")
            split_left.enabled = checks["swtor_io_tools"] and checks["resources"]
            split_left.alert = not split.enabled



            # tool_section.separator(type="LINE", factor=0.4)
                    
            

        
            # Assemble button bound to the operator; scale_y enlarges it.
            split_right.scale_y = 1.8
            split_right.operator("zgswtor.pcs_designer", text="Assemble")
            split_right.enabled = not context.scene.zgswtor_pcs_interactive_mode
            
            # Save as JSON button
            save_json_row = tool_section.row()
            save_json_row.scale_y = 0.9
            # save_json_row.enabled = checks["swtor_io_tools"] and checks["resources"]
            # save_json_row.alert = not split.enabled

            save_json_row.operator("zgswtor.pcs_json_saver", text="Save as JSON file")
            save_json_row.enabled = CHARACTER_JSON_PATH.is_file()


            # ------------------------
            # endregion


        # tool_separator = layout.column()
        # tool_separator.separator()


        # # clear_bone_translations UI
        # # region
        # # ------------------------
        # tool_section = layout.box().column(align=True)
        # tool_section.operator("zgswtor.clear_bone_translations", text="Clear Bones' Translations")
        # # ------------------------
        # # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # region prefixer UI
        # ------------------------
        tool_section = layout.box()
        
        tool_section_info = tool_section.column(align=True)
        tool_section_info.scale_y = Y_SCALING_INFO
        tool_section_info.label(text="CHARACTER ASSETS PREFIXER")
        tool_section_info.separator()
        tool_section_info.label(text="Prefix Objects, Materials, Skeletons, and")
        tool_section_info.label(text="Collections too if selected from Outliner.")
        
        col=tool_section.column(align=False)
        col.operator("zgswtor.prefixer", text="Prefix Selected Items")
        col.prop(context.scene, "zgswtor_CP_prefix", text = "Prefix")
        col.prop(context.scene, "zgswtor_CP_prefix_mats_skeletons", text="Materials & Skeletons Too")
        # ------------------------
        # endregion

    # endregion






# ----------------------------------------------------------------------------
# Character Tools Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_character_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Character Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):

        checks = requirements_checks()        

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL



        # Pose Position / Reset Position UI
        # region
        # ------------------------
        # (this one is fully defined here, without
        # calling any Add-on operators)
        tool_section = layout.box().column(align=True)
        tool_section.label(text="ARMATURES IN SCENE")
        tool_section.separator(type="LINE")
        if context.scene.objects:
            armature_col = tool_section.column(align=True)
            armatures = []
            for obj in context.scene.objects:
                if obj.type == "ARMATURE":
                    armatures.append(obj)
                    tool_section.separator(factor=Y_SCALING_SPACER)
                    armature_col = tool_section.column(align=True)
                    armature_col.label(text=obj.name)
                    armature_buttons = armature_col.row(align=True)
                    armature_buttons.prop(obj.data, "pose_position", expand=True)
            if not armatures:
                armature_col.label(text="      No armatures present.")

        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # merge_phys_vertex_groups UI
        # region
        # ------------------------
        tool_section = layout.box()
        
        col = tool_section.column(align=True)

        col.label(text="PHYSICS BONES' VERT GROUP MERGER")
        col.separator(type="LINE")
        split = col.split(factor= 0.7, align=True)
        col_left, col_right = split.column(align=True), split.column(align=True)

        col_left.enabled = len(bpy.context.selected_objects) > 0
        merge_vg_sel = col_left.operator("zgswtor.merge_phys_vgs", text="Selected Objects")
        merge_vg_sel.use_selection_only = True

        col_right.enabled = len(bpy.data.objects) > 0
        merge_vg_sel = col_right.operator("zgswtor.merge_phys_vgs", text="All")
        merge_vg_sel.use_selection_only = False
                
        col.prop(context.scene, "zgswtor_MPVG_use_best_guess", text="Best-Guess Their Names")
        dimmable_field = col.row()
        dimmable_field.prop(context.scene, "zgswtor_MPVG_vg_names_common_part", text="Match")
        dimmable_field.enabled = not context.scene.zgswtor_MPVG_use_best_guess

        col.prop(context.scene, "zgswtor_MPVG_delete_originals", text="Delete Original Phys. VGs.")
        # ------------------------
        # endregion







# ----------------------------------------------------------------------------
# Objects Tools Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_objects_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Objects Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        
        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # quickscale UI
        # region
        # ------------------------
        tool_section = layout.box().column(align=False)
        row = tool_section.row(align=True).label(text="QUICKSCALE SELECTED OBJECTS")
        
        row = tool_section.row(align=True)
        row.operator("zgswtor.quickscale", text="Down").action = "DOWNSCALE"
        in_row = row.row()
        in_row.scale_x = 0.9  # for a non-50% contiguous row region
        in_row.prop(context.scene, "zgswtor_QS_quickscale_factor", text="",)
        row.operator("zgswtor.quickscale", text="Up").action = "UPSCALE"
        # ------------------------
        # endregion


        tool_section.separator(type="LINE")



        # Apply Transforms UI
        # region
        # ------------------------

        split = tool_section.split(factor= 0.75, align=False)
        
        col1 = split.column(align=True)
        row = col1.row(align=True)
        row.label(text="Apply")
        row.operator("zgswtor.apply_transforms", text="Rot.").action = 'ROTATION'
        row.operator("zgswtor.apply_transforms", text="Scale").action = 'SCALE'
        row = col1.row(align=True)
        row.operator("zgswtor.apply_transforms", text="Rotation + Scale").action = 'ROTATION_SCALE'
        
        col2 = split.column(align=True)
        col2.operator("zgswtor.apply_transforms", text="Pos.").action = 'LOCATION'
        col2.operator("zgswtor.apply_transforms", text="ALL").action = 'ALL'


        # tool_separator = layout.column()
        # tool_separator.separator()


        row = tool_section.row(align=True)
        row.prop(context.scene, "zgswtor_OAT_set_custom_props", text="Annotate Objects")


        # Show the active object's transforms data as a representative
        # of all selected objects to be affected by the previous tool
        # so that we can see that the tools have produced changes
        # (completely implemented here, no operators called).
        selected_obj = context.object
        
        tool_section.separator(type="LINE")
        col=tool_section.column(align=True)
        col.scale_y = Y_SCALING_INFO
        if selected_obj:
            col.separator()
            col.label(text="Active Object's Notes (representative):")
            
            row = col.row(align=True)
            row.enabled = False
            row.prop(selected_obj, "location", text="")

            row = col.row(align=True)
            row.enabled = False
            rotation_mode = selected_obj.rotation_mode
            if rotation_mode == 'QUATERNION':
                row.prop(selected_obj, "rotation_quaternion", text="")
            elif rotation_mode == 'AXIS_ANGLE':
                row.prop(selected_obj, "rotation_axis_angle", text="")
            else:
                row.prop(selected_obj, "rotation_euler", text="")
            
            row = col.row(align=True)
            row.enabled = False
            row.prop(selected_obj, "scale", text="")
            
            if 'gr2_axis_conversion' in selected_obj:
                col.label(text=f"gr2_axis_conversion: {selected_obj['gr2_axis_conversion']}")
            else:
                col.label(text="No gr2_axis_conversion info.")
            
            if 'gr2_scale' in selected_obj:
                col.label(text=f"gr2_scale: {selected_obj['gr2_scale']}")
            else:
                col.label(text="No gr2_scale info.")
        else:
            pass
        
        # ------------------------
        # endregion



        tool_separator = layout.column()
        tool_separator.separator()



        # remove_doubles UI
        # region
        # ------------------------
        tool_section = layout.box()
        
        col=tool_section.column(align=False)
        col.label(text="MERGE DOUBLE VERTICES")
        
        split = col.split(factor= 0.7, align=True)
        col_left, col_right = split.column(align=True), split.column(align=True)

        remove_doubles = col_left.operator("zgswtor.remove_doubles", text="Selected Objects")
        col_left.enabled = len(bpy.context.selected_objects) != 0
        remove_doubles.use_selection_only = True

        remove_doubles = col_right.operator("zgswtor.remove_doubles", text="All")
        col_right.enabled = len(bpy.data.objects) != 0
        remove_doubles.use_selection_only = False
        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # remove_doubles_edit_mode UI
        # region
        # ------------------------
        # col.separator(factor=1)
        
        col=tool_section.column(align=False)
        col.operator("zgswtor.remove_doubles_edit_mode", text="Selected Verts. (Edit Mode)")
        
        col_info=col.column(align=True)
        col_info.scale_y = Y_SCALING_INFO
        col_info.enabled = context.mode == 'EDIT_MESH'
        
        col_info.separator(factor=2)
        col_info.label(text="Use ONLY if merging vertices")
        col_info.label(text="creates NEW sharp edges:")
        col.enabled = context.mode == 'EDIT_MESH'
        btn_clear_sharp = col.operator("mesh.mark_sharp", text="Clear Sharps In Selected")
        btn_clear_sharp.clear = True
        col.prop(context.space_data.overlay, "show_edge_sharp", text="Display Sharp Edges", toggle=False)
        # ------------------------
        # endregion


        # tool_separator = layout.column()
        # tool_separator.separator()


        # set_modifiers UI
        # region
        # ------------------------
        tool_section = layout.box()
        col=tool_section.column(align=False)
        col.label(text="ADD MODIFIERS TO SELECTION")
        
        grid = col.grid_flow(row_major=True, columns=2, align=True)
        grid.operator("zgswtor.set_modifiers", text="SubD").action = "add_subd"
        grid.operator("zgswtor.set_modifiers", text="Multires").action = "add_multires"
        grid.operator("zgswtor.set_modifiers", text="Displace").action = "add_displace"
        grid.operator("zgswtor.set_modifiers", text="Solidify").action = "add_solidify"
        grid.operator("zgswtor.set_modifiers", text="Smooth Corrective").action = "add_smooth_corrective"
        shbutton=grid.row(align=True)
        shbutton.active = (bpy.context.scene.zgswtor_SM_shrinkwrap_target != None)
        shbutton.operator("zgswtor.set_modifiers", text="Shrinkwrap").action = "add_shrinkwrap"
        row = col.row(align=True)
        split = row.split(factor=0.57, align=True)
        split.label(text="Shrinkw. Target")
        split.prop(context.scene, "zgswtor_SM_shrinkwrap_target", text="")

        row = col.row()
        row.operator("zgswtor.set_modifiers", text="Remove These Modifiers").action = "remove_them"

        row = col.row()
        row.label(text="Set Armature as")
        in_row = row.row(align=True)  # for setting a non-50% contiguous row region
        in_row.scale_x = 0.55
        in_row.operator("zgswtor.set_modifiers", text="First").action = "armature_first"
        in_row.operator("zgswtor.set_modifiers", text="Last").action = "armature_last"

        row = col.row()
        row.label(text="Preserve Volume")
        in_row = row.row(align=True)  # for setting a non-50% contiguous row region
        in_row.scale_x = 0.55  # Percentage of a full half row
        in_row.operator("zgswtor.set_modifiers", text="On").action = "preserve_volume_on"
        in_row.operator("zgswtor.set_modifiers", text="Off").action = "preserve_volume_off"
        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # set_swtor_obj_custom_props UI
        # region
        # ------------------------
        tool_section = layout.box()

        col=tool_section.column(align=False)
        
        col.label(text="SET SCALE / AXIS PROPS MANUALLY")
        split = col.split(factor= 0.7, align=True)
        col_left, col_right = split.column(align=True), split.column(align=True)

        set_props = col_left.operator("zgswtor.set_swtor_obj_custom_props", text="Selected Objects")
        col_left.enabled = len(bpy.context.selected_objects) != 0
        set_props.use_selection_only = True
        set_props.delete_props = False

        set_props = col_right.operator("zgswtor.set_swtor_obj_custom_props", text="All")
        col_right.enabled = len(bpy.data.objects) != 0
        set_props.use_selection_only = False
        set_props.delete_props = False
        
        split = col.split(factor= 0.9, align=True)
        split.prop(context.scene, "OCP_gr2_axis_conversion")
        split = col.split(factor= 0.8, align=True)
        split.prop(context.scene, "OCP_gr2_scale")

        # Show object data related to this tool
        # (completely implemented here, no operators called)
        selected_obj = context.object
        
        col=tool_section.column(align=True)
        col.scale_y = Y_SCALING_INFO
        if selected_obj:
            col.label(text="Active Obj. Data (representative):")
                        
            if 'gr2_axis_conversion' in selected_obj:
                col.label(text=f"• gr2_axis_conversion: {selected_obj['gr2_axis_conversion']}")
            else:
                col.label(text="• No gr2_axis_conversion info.")
                
            if 'gr2_scale' in selected_obj:
                col.label(text=f"• gr2_scale: {selected_obj['gr2_scale']}")
            else:
                col.label(text="• No gr2_scale info.")

        else:
            pass

        col=tool_section.column(align=True)

        col.label(text="Clear Objetcs Properties")
        split = col.split(factor= 0.7, align=True)
        col_left, col_right = split.column(align=True), split.column(align=True)

        set_props = col_left.operator("zgswtor.set_swtor_obj_custom_props", text="Selected Objects")
        col_left.enabled = len(bpy.context.selected_objects) != 0
        set_props.use_selection_only = True
        set_props.delete_props = True

        set_props = col_right.operator("zgswtor.set_swtor_obj_custom_props", text="All")
        col_right.enabled = len(bpy.data.objects) != 0
        set_props.use_selection_only = False
        set_props.delete_props = True
        # ------------------------
        # endregion







# ----------------------------------------------------------------------------
# Area Tools Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_area_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Area Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):

        checks = requirements_checks()
        
        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # group_collections UI
        # region
        # ------------------------
        tool_section = layout.box().column(align=False)
        
        tool_section.label(text="GROUP COLLECTIONS OF AREAS")
        
        split = tool_section.split(factor= 0.75, align=True)
        col_left, col_right = split.column(align=True).row(align=True), split.column(align=True).row(align=True)
        group_selected = col_left.operator("zgswtor.group_collections", text="Selected Collections")
        group_selected.action = "GROUP_SEL"
        group_all = col_right.operator("zgswtor.group_collections", text="All")
        group_all.action = "GROUP_ALL"

        split = tool_section.split(factor= 0.60, align=True)
        col_left, col_right = split.column(align=True).row(align=True), split.column(align=True).row(align=True)
        col_left_split=col_left.split(factor=0.68, align=True)
        col_left_split.label(text="Separator")
        col_left_split.prop(context.scene, "zgswtor_ACGBN_coll_grouping_separator", text="")
        col_right.prop(context.scene, "zgswtor_ACGBN_coll_grouping_position", text="Pos.")
        
        tool_section.prop(context.scene, "zgswtor_ACGBN_disable_collections", text="Disable Collections After Grouping")
        
        tool_section.prop(context.scene, "zgswtor_ACGBN_sort_collections", text="Keep Collections Sorted")
        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # exclude_all_collections UI
        # region
        # ------------------------
        tool_section = layout.box().column(align=False)
        tool_section.label(text="Outliner Collections' Visibility")

        split = tool_section.split(factor= 0.75, align=True)
        col_left, col_right = split.column(align=True).row(align=True), split.column(align=True).row(align=True)
        disable_all = col_left.operator("zgswtor.exclude_include_collections", text="Disable Selected")
        disable_all.action = "DISABLE_SEL"
        disable_sel = col_right.operator("zgswtor.exclude_include_collections", text="All")
        disable_sel.action = "DISABLE_ALL"
        
        split = tool_section.split(factor= 0.75, align=True)
        col_left, col_right = split.column(align=True).row(align=True), split.column(align=True).row(align=True)
        disable_all = col_left.operator("zgswtor.exclude_include_collections", text="Enable Selected")
        disable_all.action = "ENABLE_SEL"
        disable_sel = col_right.operator("zgswtor.exclude_include_collections", text="All")
        disable_sel.action = "ENABLE_ALL"

        tool_section.prop(context.scene, "zgswtor_CEI_recursive", text="Include Their Offspring")
        # ------------------------
        # endregion








# ----------------------------------------------------------------------------
# Materials Tools Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_materials_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Materials Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):

        checks = requirements_checks()

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # set_backface_culling UI
        # region
        # ------------------------
        tool_section = layout.box()
        row = tool_section.row(align=True)
        row.operator("zgswtor.set_backface_culling", text="Set Backface Culling On").action="BACKFACE_CULLING_ON"
        
        in_row = row.row()  # for setting a non-50% contiguous row region
        in_row.scale_x = 0.35
        in_row.operator("zgswtor.set_backface_culling", text="Off").action="BACKFACE_CULLING_OFF"
        # ------------------------
        # endregion




        # # process_named_materials UI
        # # region
        # # ------------------------
        # tool_section = layout.box().column(align=True)
        # tool_section.enabled = checks["resources"] and checks["swtor_io_tools"]
        # tool_section.alert = tool_section.enabled is False

        # tool_section.label(text="Process Named Materials In")

        # split = tool_section.split(factor= 0.7, align=True)
        # col_left, col_right = split.column(align=True), split.column(align=True)

        # process_mats_sel = col_left.operator("zgswtor.process_named_mats", text="Selected Objects")
        # col_left.enabled = len(bpy.context.selected_objects) != 0
        # process_mats_sel.use_selection_only = True

        # process_mats_all = col_right.operator("zgswtor.process_named_mats", text="All")
        # col_right.enabled = len(bpy.data.objects) != 0
        # process_mats_all.use_selection_only = False

        # process_mats_sel = tool_section.prop(context.scene, "zgswtor_PNM_use_deprecated_materials", text="Use Deprecated Materials")
        # process_mats_sel = tool_section.prop(context.scene, "zgswtor_PNM_use_overwrite", text="Overwrite Materials")
        # process_mats_all = tool_section.prop(context.scene, "zgswtor_PNM_use_collect_colliders", text="Collect Collider Objects")
        # # ------------------------
        # # endregion




        # CUSTOM SWTOR SHADERS SECTION
        # add_custom_external_swtor_shaders UI
        # region
        # ------------------------
        # tool_section = layout.box().column(align=True)
        
        # tool_section.row(align=True).label(text="Convert To ZG Custom Shaders")
        # tool_section.row(align=True).label(text="(For Deprecated Shaders Only)")
        # # tool_section.operator("zgswtor.customize_swtor_shaders", text="Convert to Custom Shaders")
        
        # split = tool_section.split(factor= 0.7, align=True)

        # col_left, col_right = split.column(align=True), split.column(align=True)
        # col_left.alert = col_right.alert = not checks["swtor_io_tools"]

        # process_mats_sel = col_left.operator("zgswtor.customize_swtor_shaders", text="Selected Objects")
        # col_left.enabled = len(bpy.context.selected_objects) != 0
        # process_mats_sel.use_selection_only = True

        # process_mats_all = col_right.operator("zgswtor.customize_swtor_shaders", text="All")
        # col_right.enabled = len(bpy.data.objects) != 0
        # process_mats_all.use_selection_only = False
        
        # dimmable_row1 = tool_section.row(align=True)
        # dimmable_row1.enabled = context.scene.zgswtor_ACESS_enable_adding_custom_shaders
        # dimmable_row1.operator("zgswtor.add_custom_external_swtor_shaders", text="Just Add Shaders To Project")
        
        # dimmable_row2 = tool_section.row(align=True)
        # dimmable_row2.enabled = context.scene.zgswtor_ACESS_enable_linking_custom_shaders
        # dimmable_row2.prop(context.scene, "zgswtor_ACESS_use_linking", text="Link instead of Append")
        
        # dimmable_row3 = tool_section.row(align=True)
        # dimmable_row3.enabled = checks["swtor_io_tools"]
        # dimmable_row3.prop(context.scene, "zgswtor_CSS_preserve_atroxa_shaders", text="Preserve Original Shaders")
        # ------------------------
        # endregion




        # tool_section.separator(factor=1.4)

        # skinsettings_ng_in_3d_viewer UI
        # region
        # ------------------------
        # (belongs to the same Custom Shaders toolset)
        # tool_section.label(text="Apply Skin Settings Group to ZG Shaders")
        # tool_section.operator("zgswtor.skinsettings_ng_in_3d_viewer", text="Create & Apply To Selection")
        # split=tool_section.split(factor=0.52, align=True)
        # split.label(text="PC-NPC name")
        # split.prop(context.scene, "zgswtor_ASS_apply_skinsettings_name", text="")
        # tool_section.prop(context.scene, "zgswtor_ASS_apply_skinsettings_twilek", text="Override Twi'lek Gloss")
        # ------------------------
        # endregion




        # set_custom_shaders_values UI
        # region
        # ------------------------
        # (belongs to the same Custom Shaders toolset)

        # tool_section = layout.box().column(align=True)

        # tool_section.label(text="Modify Custom Mat. Settings")
        
        # tool_section.label(text="• Nodegroup-Level Settings:")
        # split=tool_section.split(factor=0.68)
        # split.scale_y = 0.7
        
        # col = split.column(align=True)
        # col.prop(context.scene, "zgswtor_SCSV_specular_checkbox", text="Specular Str.")
        # col.prop(context.scene, "zgswtor_SCSV_roughness_checkbox", text="Roughness Fac.")
        # col.prop(context.scene, "zgswtor_SCSV_emission_checkbox", text="Emission Str.")
        # col.prop(context.scene, "zgswtor_SCSV_saturation_checkbox", text="Emission Sat.")
        # col.prop(context.scene, "zgswtor_SCSV_normal_checkbox", text="Normal Str.")
        
        # col = split.column(align=True)
        # col.prop(context.scene, "zgswtor_SCSV_specular", text="")
        # col.prop(context.scene, "zgswtor_SCSV_roughness", text="")
        # col.prop(context.scene, "zgswtor_SCSV_emission", text="")
        # col.prop(context.scene, "zgswtor_SCSV_saturation", text="")
        # col.prop(context.scene, "zgswtor_SCSV_normal", text="")

        # tool_section.label(text="• Material-Level Settings:")
        # split=tool_section.split(factor=0.65)
        # split.scale_y = 0.7
        
        # col = split.column(align=True)
        # if checks["blender_version"] < 4.2:
        #     col.prop(context.scene, "zgswtor_SCSV_blend_mode_checkbox", text="Alpha Mode")
        # col.prop(context.scene, "zgswtor_SCSV_show_backface_checkbox", text="Show Backface")

        # col = split.column(align=True)
        # if checks["blender_version"] < 4.2:
        #     col.prop(context.scene, "zgswtor_SCSV_blend_mode", text="")
        # col.prop(context.scene, "zgswtor_SCSV_show_backface", text="")

        # tool_section.separator(factor=1)

        # split = tool_section.split(factor= 0.7, align=True)
        # col_left, col_right = split.column(align=True), split.column(align=True)

        # zgswtor_SCSV_to_selection = col_left.operator("zgswtor.set_custom_shaders_values", text="Selected Objects")
        # col_left.enabled = len(bpy.context.selected_objects) != 0
        # zgswtor_SCSV_to_selection.use_selection_only = True

        # zgswtor_SCSV_to_all = col_right.operator("zgswtor.set_custom_shaders_values", text="All")
        # col_right.enabled = len(bpy.data.objects) != 0
        # zgswtor_SCSV_to_all.use_selection_only = False
        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # deduplicate_images, deduplicate_nodegroups and deduplicate_materials UIs
        # region
        # ------------------------
        tool_section = layout.box().column(align=True)
        tool_section.operator("zgswtor.deduplicate_materials", text="Deduplicate All Materials")
        tool_section.operator("zgswtor.deduplicate_nodegroups", text="Deduplicate All Nodegroups")
        tool_section.operator("zgswtor.deduplicate_images", text="Deduplicate All Images")
        # Already existing Purge operator
        tool_section.operator("outliner.orphans_purge", text="Purge All Orphan Data").do_recursive=True
        # ------------------------
        # endregion


        tool_separator = layout.column()
        tool_separator.separator()


        # set_dds UIs
        # region
        # ------------------------
        tool_section = layout.box()
        col=tool_section.column(align=False)
        col.operator("zgswtor.set_dds", text="Set all .dds to Non-Color")
        # ------------------------
        # endregion








# ----------------------------------------------------------------------------
# Baking Tools Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_baking_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "SWTOR Baking Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):

        Y_SCALING_GRAL = 0.9
        Y_SCALING_INFO = 0.75
        Y_SCALING_SPACER = 0.3

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # correct_twilek_uv UI
        # region
        # ------------------------
        tool_section = layout.box()
        tool_section.operator("zgswtor.correct_twilek_uv", text="Correct Twi'lek eyes' UVs")
        # ------------------------
        # endregion




        # # bake_save_baked_images UI
        # # region
        # # ------------------------
        # tool_section = layout.box()
        # tool_heading = tool_section.column(align=True)
        # tool_heading.scale_y = Y_SCALING_INFO
        # tool_heading.label(text="Export All Images Having")
        # tool_heading.label(text="This Text Inside Their Names")
        # tool_heading.separator()
        # tool_heading.label(text="(No Text Exports All Images)")
        # tool_controls = tool_section.column(align=False)
        # tool_controls.scale_y = Y_SCALING_GRAL
        # tool_controls.prop(context.scene, "zgswtor_SBI_common_text_in_names", text="")
        # tool_controls.prop(context.scene, "zgswtor_SBI_case_sensitive", text="Match Upper/Lower Case")
        # tool_controls.operator("zgswtor.save_images_by_substring", text="Choose Destination Folder")
        # # ------------------------
        # # endregion

# endregion




# ################################################################################
# SHADER EDITOR SIDEBAR
# ################################################################################
# region




# ----------------------------------------------------------------------------
# Addon Status Tab
# ----------------------------------------------------------------------------

class ZGSWTOR_PT_status_node_editor(bpy.types.Panel):
    
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "ZG SWTOR"
    bl_label = "ZG SWTOR Tools Status"

    def draw(self, context):
        
        checks = requirements_checks()

        layout = self.layout
        layout.scale_y = Y_SCALING_GRAL




        # ZG Status report
        # region
        # ------------------------
        
        
        # Status lines
        tool_section_zgstatus = layout.column(align=True)
        tool_section_zgstatus.scale_y = Y_SCALING_INFO

        tool_section_zgstatus.alert = not checks["swtor_io_tools"]
        tool_section_zgstatus.label(text="• .gr2 Add-on: " + checks["swtor_io_tools_status"])

        tool_section_zgstatus.alert = not checks["resources"]
        tool_section_zgstatus.label(text="• 'resources' Folder: " + checks["resources_status"])

        tool_section_zgstatus.alert = not checks["custom_shaders"]
        tool_section_zgstatus.label(text="• Custom Shaders: " + checks["custom_shaders_status"])


        # Visible explanation for items in red
        if (
            not checks["resources"]
            or not checks["custom_shaders"]
            or not checks["swtor_io_tools"]
            ):
                        
            tool_section_info = layout.column(align=True)
            tool_section_info.scale_y = Y_SCALING_INFO
            tool_section_info.label(text="Tools showing up in red need")
            tool_section_info.label(text="to satisfy certain requirements")
            tool_section_info.label(text="(more info in their tooltips).")



        # .gr2 Prefs
        if checks["swtor_io_tools_status"] == "DISABLED":
            
            tool_section_gr2pref = layout.column(align=False)
            tool_section_gr2pref.scale_y = Y_SCALING_GRAL
            tool_section_gr2pref.separator(factor=Y_SCALING_SPACER)
            tool_section_gr2pref.operator("zgswtor.open_gr2_addon_preferences", text=".gr2 Add-on's Prefs")
        # ------------------------
        # endregion




# ----------------------------------------------------------------------------
# SWTOR Shader Editor Tools Tab
# ----------------------------------------------------------------------------

# class ZGSWTOR_PT_shader_tools(bpy.types.Panel):
#     bl_space_type = "NODE_EDITOR"
#     bl_region_type = "UI"
#     bl_category = "ZG SWTOR"
#     bl_label = "SWTOR Material Tools"

#     def draw(self, context):
                
#         checks = requirements_checks()

#         layout = self.layout




#         # process_named_materials UI
#         # region
#         # ------------------------
#         tool_section = layout.box().column(align=True)
        
#         tool_section.enabled = checks["resources"] and checks["swtor_io_tools"] and bpy.context.material != None
#         tool_section.alert = not checks["resources"] and checks["swtor_io_tools"]

#         tool_section.label(text="Named Materials Processor")
            
#         process_mats_sel = tool_section.operator("zgswtor.process_named_mats", text="Process This Material")
#         if bpy.context.material:
#             process_mats_sel.convert_this_material = bpy.context.material.name
#         process_mats_sel.use_overwrite = True
#         # ------------------------
#         # endregion



#         # skinsettings_ng_in_shader_editor UI
#         # region
#         # ------------------------
#         tool_section = layout.box().column(align=False)
#         tool_section.enabled = True
#         tool_section.alert = False

#         tool_section.operator("zgswtor.skinsettings_ng_in_shader_editor", text="Add New ZG Skin Settings Group").action="ADD_NEW_SKINSETTINGS"
#         row = tool_section.row()
#         in_row = row.row(align=False)  # for setting a non-50% contiguous row region
#         in_row.scale_x = 0.90  # Percentage of a full half row
#         in_row.label(text="PC-NPC Name")
#         row.prop(context.scene, "zgswtor_SSNG_use_skinsettings_name", text="")

#         # tool_section.operator("zgswtor.skinsettings_ng_in_shader_editor", text="Add existing Skin Settings Group").action="ADD_EXISTING_SKINSETTINGS"
#         # build skinsettings nodegroups list
#         # skinsettings_nodegroups = []
#         # for ng in bpy.data.node_groups:
#         #     if "Skin Settings" in ng.name and not "Template" in ng.name:
#         #         skinsettings_nodegroups.append(ng)
#         # Show list
#         # col = tool_section.column()
#         # for ng in skinsettings_nodegroups:
#         #     op = col.operator('matalogue.goto_group', text=ng.name, emboss=True, icon='NODETREE')
#         #     op.tree_type = "ShaderNodeTree"
#         #     op.tree = ng.name



#         tool_section.operator("zgswtor.skinsettings_ng_in_shader_editor", text="Copy ZG SkinB Data to Skin Settings Group").action="COPY_TO_SKINSETTINGS"
#         tool_section.operator("zgswtor.skinsettings_ng_in_shader_editor", text="Connect Skin Group to ZG SkinB Shader").action="CONNECT_SKINSETTINGS"
#         tool_section.prop(context.scene,"zgswtor_SSNG_use_skinsettings_twilek", text="Override Twi'lek GlossMap")
#         tool_section.operator("zgswtor.skinsettings_ng_in_shader_editor", text="Disconnect Skin Group from ZG SkinB Shader").action="DISCONNECT_SKINSETTINGS"

#         tool_section = layout.box()
#         row = tool_section.row(align=True)
#         row.operator("zgswtor.shaders_io_linker", text="Link Matching Inputs/Outputs")

#         tool_section = layout.box()
#         col = tool_section.column(align=True)
#         col.label(text="Copy Matching Inputs/Outputs' Values:")
#         col.operator("zgswtor.shaders_io_copier", text="From Nodegroup To Active Nodegroup").action = "ng_to_ng"
#         col.operator("zgswtor.shaders_io_copier", text="From Nodegroup To Settings Group").action = "ng_to_st"
#         col.operator("zgswtor.shaders_io_copier", text="From Settings Group To Nodegroup").action = "st_to_ng"
#         # ------------------------
#         # endregion

# endregion




# #############
# Registrations
# #############
# region

classes = [
    ZGSWTOR_PT_status_3dview,
    ZGSWTOR_PT_character_designer,
    ZGSWTOR_PT_character_tools,
    ZGSWTOR_PT_objects_tools,
    ZGSWTOR_PT_materials_tools,
    ZGSWTOR_PT_area_tools,
    # ZGSWTOR_PT_baking_tools,
    # ZGSWTOR_PT_status_node_editor,
    # ZGSWTOR_PT_shader_tools,
]

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
        
# endregion



    
if __name__ == "__main__":
    register()