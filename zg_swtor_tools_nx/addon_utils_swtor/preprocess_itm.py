import os
from pathlib import Path
import zipfile
import json

ADDON_FOLDER     = Path(__file__).resolve().parent.parent.parent

itm_nodes_zip_filepath = r"SWTOR\ARMOR NAMES TO MODELS\itm_nodes.zip"

itm_stb_zip_filepath = r"SWTOR\ARMOR NAMES TO MODELS\itm.stb.json.zip"

destination_filepath = r"SWTOR\ARMOR NAMES TO MODELS\itm_armors.json"


itm_names = {}
with zipfile.ZipFile(itm_stb_zip_filepath, "r") as archive:
    with archive.open("itm.stb.json") as file:
        itm_names = json.load(file)



armor_itm_nodes = {}

with zipfile.ZipFile(itm_nodes_zip_filepath, "r") as archive:
    for file_path in archive.namelist():
        with archive.open(file_path) as file:
            json_data = json.load(file)
            if 'data' in json_data:
                json_data = json_data['data']
                if "itmAppearanceSpecByPlayerClass" in json_data:
                    itmNameEncoded = json_data['itmNameEncoded'].split("#")[1]
                    if itmNameEncoded in itm_names:
                        ingame_name = itm_names[itmNameEncoded]
                        useful_data = {
                            "slot": json_data['itmSlotTypes'][0],
                            "itmAppearanceSpecByPlayerClass": json_data['itmAppearanceSpecByPlayerClass'],
                            "itmAppearanceSpec": json_data['itmAppearanceSpec'],
                        }
                        if "itmGenderRequired" in json_data:
                            useful_data["itmGenderRequired"] = json_data['itmGenderRequired'],
                        if "itmIcon" in json_data:
                            useful_data["itmIcon"] = json_data['itmIcon'],
                        armor_itm_nodes[ingame_name] = useful_data



with open(destination_filepath, "w") as f:
    f.write( json.dumps(armor_itm_nodes, indent=4) )
    print("paths.json file saved")





pass