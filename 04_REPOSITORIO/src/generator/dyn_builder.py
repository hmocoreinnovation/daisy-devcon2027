# -*- coding: utf-8 -*-
"""
Generador del Script Dynamo (.dyn) para HMO Warehouse 3.0.
Toma como plantilla maestra el script oficial de Hermosillo:
'reference/HMO_Dynamo_ARQ_2.0_all warehose_4.0.dyn'

MODO 100% AUTOMATICO / MODELADO DE EJES PREVIO:
1. Modela en Revit los EJES (GRIDS) exactos configurados en la app (nombres '1, 2, 3...' y 'A, B, C...').
2. Resuelve o genera los NIVELES (N.P.T. y N.L.C.) si no existen.
3. Inyecta todos los parametros del diseno (sistema constructivo, juntas, holguras, pendiente, familias y tipos).
4. Ejecuta de forma completamente desatendida y silenciosa sin abrir ningun cuadro de dialogo.
"""

import os
import sys
import json
import logging

logger = logging.getLogger("dyn_builder")

# Mapeo exacto de IDs de nodos del script maestro (32 caracteres hexadecimales)
MASTER_NODE_IDS = {
    # Opciones de sistema y geometria
    "wall_system": "5e17e80e86dc4fa58cfdd3400224b2dd",        # Radio button: 0=Tilt up, 1=Precast
    "slope_percent": "25e3ebf0ab4a45f3bf0b79f1f810a362",      # TextBox: "%"
    "parapet_height": "183cf8289c9544b79d8950a5c9dfd44c",     # Dropdown
    "walls_per_bay": "db94d13df13b488db741672634a03bae",      # Slider: 1; 5; {val}; 1;
    "vertical_joint": "5fabeaeaa424447cb4bdc82c5d965bec",     # Dropdown
    "horizontal_joint": "3af0f97e25c947d6a9b17b15509dae5c",   # Dropdown
    "tilt_up_joint": "08c4f29ac45d4fff9fe48ed84c24d3f0",      # Dropdown
    "grout_thickness": "81c3f0a33aae40bc843c1578dee175d7",    # Dropdown
    "front_grid_offset": "796ae54940734483ba51773a6fdb01b2",  # Dropdown
    "lateral_grid_offset": "ebfc447198014b8e9f853b8ca4c71a31",# Dropdown
    "gutter_depth": "98f2050b11dd4eb99d0aa8b708473c50",      # TextBox

    # Familias y Tipos del Catalogo HMO
    "wall_type": "f851e7f7ad2b450b8878d3e545733e70",
    "roof_type": "53a1dd7500794c28b1e6e7ec75961dc2",
    "floor_type": "a8f3670ac6364fdc9dbeb3c06d684501",
    "primary_column": "7cc8ac580e574a4b852e2aca7a4f0739",
    "secundary_column": "6388e7d7f22b474291a67ecbbc316537",
    "truss_framing": "17c4562150b34cea834b0c6e80f98da5",
    "joist_framing": "b3bdc54c9cb54c5ca72bb2c14f6ec5ad",
    "perimetral_framing": "6322a9cf995447bebe8e84138e372927",

    # Alturas de antepecho (Sills)
    "window_sill": "7def836e6878443186afe19a017493ce",
    "louver_sill": "1e4048de00a14815b4abd621061ecdc3",
    "exhaust_sill": "d55d6e3baa004f97ab94b090a2e56146",

    # Tipos de vanos y accesorios
    "gutter_type": "a7ede68501b94d518cd3879c100b9b60",
    "bap_type": "04d46634c8204d53b6ff40ab10956d97",
    "dock_type": "e4d9eb6e41514f0eab1bf5296fc7d58d",
    "emergency_door_type": "7704c163a53d425da3bc2f3348520414",
    "rapid_curtain_type": "ec2a9c869adb4e90a5e6d25bac3cee1d",
    "ko_type": "736318e7866e4472b6c5b0aaa31e0c2e",
    "window_type": "5c033171923448b4baa3830e44f39208",
    "louver_type": "909ea2fa45db41a1b1c5d7fbbe284d2c",
    "exhaust_type": "9776015848474334bb33f108b85b97b1"
}

OLD_FORM_EXEC = """    if IN[2]:
        form.Show()
        CustomMessageLoop(form)
        OUT = form.values, True, form.cancelled
    else:
        OUT = ['Set toggle to true!'], False, False"""

NEW_FORM_EXEC = """    if IN[2]:
        # MODO AUTOMATICO 100% DESATENDIDO (HMO WAREHOUSE 3.0)
        # Sin cuadros emergentes; extrae automaticamente los valores pre-configurados y elementos del modelo
        form.cancelled = False
        form.values = [form._extract_value(f) for f in form.output]
        OUT = form.values, True, False
    else:
        OUT = ['Set toggle to true!'], False, False"""

OLD_BUTTON_HANDLING = """        if ftype == 'Button':
            tag = f.Tag
            if isinstance(tag, list):
                try:
                    return [e for e in tag if e.__class__.__name__ != "Category"]
                except:
                    return tag
            else:
                try:
                    return [] if tag.__class__.__name__ == "Category" else tag
                except:
                    return tag"""

OLD_RADIO_HANDLING = """            if default_key is not None and str(lbl) == str(default_key):
                rb.Checked = True
            elif i == 0 and default_key is None:
                rb.Checked = True"""

NEW_RADIO_HANDLING = """            if default_key is not None and (str(lbl).lower() == str(default_key).lower() or (isinstance(default_key, int) and i == default_key) or str(default_key) == str(i)):
                rb.Checked = True
            elif i == 0 and default_key is None:
                rb.Checked = True"""

def get_catalog_index(category_items, selected_name):
    """Encuentra el indice 0-based de una familia/tipo en la lista del catalogo HMO."""
    if not category_items or not selected_name:
        return 0
    clean_sel = selected_name.strip().lower()
    short_sel = clean_sel.split(":")[-1].strip() if ":" in clean_sel else clean_sel
    
    for idx, item in enumerate(category_items):
        item_name = item.get("name", "").strip().lower() if isinstance(item, dict) else str(item).strip().lower()
        item_short = item_name.split(":")[-1].strip() if ":" in item_name else item_name
        if clean_sel == item_name or short_sel == item_short or short_sel in item_name or item_short in clean_sel:
            return idx
    return 0

def get_numeric_index(options_list, target_val, tolerance=0.015):
    """Encuentra el indice de una opcion en la lista estandar por proximidad numerica."""
    if not options_list:
        return 0
    try:
        t_val = float(target_val)
    except (ValueError, TypeError):
        return 0

    best_idx = 0
    best_diff = 999999.0
    for idx, opt in enumerate(options_list):
        try:
            o_val = float(opt)
            diff = abs(o_val - t_val)
            if diff < best_diff:
                best_diff = diff
                best_idx = idx
        except (ValueError, TypeError):
            continue
    return best_idx

def generate_dynamo_file(json_config_path, output_dyn_path, warehouse=None, catalog=None):
    """
    Inyecta los parametros del diseno en la plantilla maestra de Dynamo,
    agrega el modelado automatico previo de ejes (Grids) y niveles en Revit,
    y genera el archivo .dyn para ejecucion directa y desatendida.
    """
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    ref_candidates = [
        os.path.join(root_dir, "reference", "HMO_Dynamo_ARQ_2.0_all warehose_4.0.dyn"),
        os.path.join(root_dir, "reference", "HMO_Dynamo_ARQ_2.0_all_warehouse_4.0.dyn"),
    ]
    ref_dyn_path = None
    for c in ref_candidates:
        if os.path.exists(c):
            ref_dyn_path = c
            break

    if not ref_dyn_path:
        ref_dir = os.path.join(root_dir, "reference")
        if os.path.exists(ref_dir):
            for fname in os.listdir(ref_dir):
                if fname.lower().endswith(".dyn") and "hmo_dynamo" in fname.lower():
                    ref_dyn_path = os.path.join(ref_dir, fname)
                    break

    if not ref_dyn_path or not os.path.exists(ref_dyn_path):
        raise FileNotFoundError(f"No se encontro la plantilla maestra de Dynamo en: {ref_candidates[0]}")

    model_data = {}
    if warehouse is not None:
        if hasattr(warehouse, "to_dict"):
            model_data = warehouse.to_dict()
        elif hasattr(warehouse, "to_revit_dict"):
            model_data = warehouse.to_revit_dict()
    elif json_config_path and os.path.exists(json_config_path):
        with open(json_config_path, "r", encoding="utf-8") as f_json:
            model_data = json.load(f_json)

    cat_data = {}
    if catalog is not None:
        if hasattr(catalog, "catalog"):
            cat_data = catalog.catalog
        elif hasattr(catalog, "data"):
            cat_data = catalog.data
        elif isinstance(catalog, dict):
            cat_data = catalog
        else:
            cat_data = {}
    else:
        cat_path = os.path.join(root_dir, "hmo_template_catalog.json")
        if os.path.exists(cat_path):
            with open(cat_path, "r", encoding="utf-8") as f_cat:
                cat_data = json.load(f_cat)

    wall_system_val = str(model_data.get("ConstructiveSystem") or getattr(warehouse, "wall_system", "Tilt up"))
    is_precast = "precast" in wall_system_val.lower()

    width_x_val = float(model_data.get("Dimensions", {}).get("Width_X", getattr(warehouse, "width_x", 120.0)))
    length_y_val = float(model_data.get("Dimensions", {}).get("Length_Y", getattr(warehouse, "length_y", 60.0)))
    clear_height_val = float(model_data.get("Dimensions", {}).get("ClearHeight", getattr(warehouse, "clear_height", 10.0)))

    grids_dict = model_data.get("Grids", {})
    x_grids = grids_dict.get("X", [])
    y_grids = grids_dict.get("Y", [])

    if not x_grids:
        n_bays_x = int(model_data.get("Dimensions", {}).get("NumBays_X", getattr(warehouse, "bays_x", 10)))
        bay_w = width_x_val / max(1, n_bays_x)
        x_grids = [{"Name": str(i + 1), "Coord": round(i * bay_w, 3)} for i in range(n_bays_x + 1)]

    if not y_grids:
        n_bays_y = int(model_data.get("Dimensions", {}).get("NumBays_Y", getattr(warehouse, "bays_y", 4)))
        bay_l = length_y_val / max(1, n_bays_y)
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        y_grids = [{"Name": letters[i % len(letters)], "Coord": round(i * bay_l, 3)} for i in range(n_bays_y + 1)]

    slope_val = float(model_data.get("Dimensions", {}).get("SlopePercent", getattr(warehouse, "slope_percent", 3.0)))
    gutter_depth_val = float(model_data.get("Pluvials", {}).get("GutterDepth", getattr(warehouse, "gutter_depth", 0.35)))
    pieces_val = int(model_data.get("WallSystem", {}).get("PiecesPerBay", getattr(warehouse, "walls_per_bay", 2)))
    pieces_clamped = max(1, min(5, pieces_val))

    v_opts = [0.0127, 0.0158, 0.0190, 0.0254, 0.0508]
    v_joint_val = float(model_data.get("WallSystem", {}).get("VerticalJoint", getattr(warehouse, "vertical_joint", 0.019)))
    v_idx = get_numeric_index(v_opts, v_joint_val)

    tu_joint_val = float(model_data.get("WallSystem", {}).get("TiltUpJoint", getattr(warehouse, "tilt_up_joint", 0.019)))
    tu_idx = get_numeric_index(v_opts, tu_joint_val)

    grout_opts = [0.02, 0.03, 0.04, 0.05]
    grout_val = float(model_data.get("WallSystem", {}).get("GroutThickness", getattr(warehouse, "grout_thickness", 0.05)))
    grout_idx = get_numeric_index(grout_opts, grout_val)

    front_off_opts = [0.0, 0.3048, 0.4572, 0.6096]
    front_off_val = float(model_data.get("Dimensions", {}).get("GridOffsetFront", getattr(warehouse, "front_grid_offset", 0.45)))
    front_idx = get_numeric_index(front_off_opts, front_off_val)

    lat_off_opts = [0.0, 0.30, 0.45, 0.60]
    lat_off_val = float(model_data.get("Dimensions", {}).get("GridOffsetLateral", getattr(warehouse, "lateral_grid_offset", 0.45)))
    lat_idx = get_numeric_index(lat_off_opts, lat_off_val)

    parapet_opts = [0.3048, 0.4572, 0.6096, 1.20]
    parapet_val = float(model_data.get("Dimensions", {}).get("ParapetHeight", getattr(warehouse, "parapet_height", 0.6096)))
    parapet_idx = get_numeric_index(parapet_opts, parapet_val)

    win_sill = float(model_data.get("OpeningsAndDoors", {}).get("Windows", {}).get("SillHeight", getattr(warehouse, "window_sill_height", 4.5)))
    lvr_sill = float(model_data.get("OpeningsAndDoors", {}).get("Louvers", {}).get("SillHeight", getattr(warehouse, "louver_sill_height", 6.0)))
    exh_sill = 6.0

    wall_type_name = str(model_data.get("WallSystem", {}).get("WallType", getattr(warehouse, "selected_wall_type", "")))
    roof_type_name = str(model_data.get("Structure", {}).get("RoofType", getattr(warehouse, "selected_roof_type", "")))
    floor_type_name = str(model_data.get("Structure", {}).get("FloorType", getattr(warehouse, "selected_floor_type", "")))
    prim_col_name = str(model_data.get("Structure", {}).get("PrimaryColumnType", getattr(warehouse, "selected_primary_col", "")))
    sec_col_name = str(model_data.get("Structure", {}).get("SecundaryColumnType", getattr(warehouse, "selected_secundary_col", "")))
    truss_name = str(model_data.get("Structure", {}).get("TrussFramingType", getattr(warehouse, "selected_truss_framing", "")))
    joist_name = str(model_data.get("Structure", {}).get("SecondaryFramingType", getattr(warehouse, "selected_secondary_framing", "")))
    perim_name = str(model_data.get("Structure", {}).get("PerimetralFramingType", getattr(warehouse, "selected_perimetral_framing", "")))

    gutter_type_name = str(model_data.get("Pluvials", {}).get("GutterType", getattr(warehouse, "gutter_type", "")))
    bap_type_name = str(model_data.get("Pluvials", {}).get("BAPType", getattr(warehouse, "bap_type", "")))

    dock_name = str(model_data.get("OpeningsAndDoors", {}).get("Docks", {}).get("Type", getattr(warehouse, "dock_curtain_type", "")))
    emerg_name = str(model_data.get("OpeningsAndDoors", {}).get("EmergencyDoors", {}).get("Type", getattr(warehouse, "emergency_door_type", "")))
    rapid_name = str(model_data.get("OpeningsAndDoors", {}).get("RapidCurtains", {}).get("Type", getattr(warehouse, "rapid_curtain_type", "")))
    ko_name = str(model_data.get("OpeningsAndDoors", {}).get("KnockOut", {}).get("Type", getattr(warehouse, "ko_type", "")))
    win_name = str(model_data.get("OpeningsAndDoors", {}).get("Windows", {}).get("Type", getattr(warehouse, "window_type", "")))
    lvr_name = str(model_data.get("OpeningsAndDoors", {}).get("Louvers", {}).get("Type", getattr(warehouse, "louver_type", "")))
    exh_name = str(model_data.get("OpeningsAndDoors", {}).get("Exhaust", {}).get("Type", getattr(warehouse, "exhaust_type", "")))

    wt_idx = get_catalog_index(cat_data.get("WallTypes", []), wall_type_name)
    rt_idx = get_catalog_index(cat_data.get("RoofTypes", []), roof_type_name)
    ft_idx = get_catalog_index(cat_data.get("FloorTypes", []), floor_type_name)
    pc_idx = get_catalog_index(cat_data.get("PrimaryColumnTypes", []), prim_col_name)
    sc_idx = get_catalog_index(cat_data.get("SecundaryColumnTypes", []), sec_col_name)
    tr_idx = get_catalog_index(cat_data.get("TrussFramingTypes", []), truss_name)
    j_idx = get_catalog_index(cat_data.get("JoistTypes", []), joist_name)
    pf_idx = get_catalog_index(cat_data.get("PerimetralFramingTypes", []), perim_name)

    gt_idx = get_catalog_index(cat_data.get("GutterTypes", []), gutter_type_name)
    bp_idx = get_catalog_index(cat_data.get("BAPTypes", []), bap_type_name)
    dk_idx = get_catalog_index(cat_data.get("DockTypes", []), dock_name)
    ed_idx = get_catalog_index(cat_data.get("EmergencyDoorTypes", []), emerg_name)
    rc_idx = get_catalog_index(cat_data.get("RapidCurtainTypes", []), rapid_name)
    ko_idx = get_catalog_index(cat_data.get("KOTypes", []), ko_name)
    wn_idx = get_catalog_index(cat_data.get("WindowTypes", []), win_name)
    lv_idx = get_catalog_index(cat_data.get("LouverTypes", []), lvr_name)
    ex_idx = get_catalog_index(cat_data.get("ExhaustTypes", []), exh_name)

    with open(ref_dyn_path, "r", encoding="utf-8") as f_ref:
        dyn_data = json.load(f_ref)

    nodes_by_id = {n["Id"]: n for n in dyn_data.get("Nodes", [])}

    def set_node_code(nid, new_code):
        if nid in nodes_by_id:
            nodes_by_id[nid]["Code"] = new_code
            return True
        return False

    chosen_system = "Precast" if is_precast else "Tilt up"
    set_node_code(MASTER_NODE_IDS["wall_system"], f'DefaultValueIndex_: string = "{chosen_system}";')
    set_node_code(MASTER_NODE_IDS["slope_percent"], f'DefaultText: string = "{slope_val:.1f}";')
    set_node_code(MASTER_NODE_IDS["parapet_height"], f"DefaultValueIndex: int = {parapet_idx};")
    set_node_code(MASTER_NODE_IDS["walls_per_bay"], f"1;\n5;\n{pieces_clamped};\n1;")
    set_node_code(MASTER_NODE_IDS["vertical_joint"], f"DefaultValueIndex: int = {v_idx};")
    set_node_code(MASTER_NODE_IDS["horizontal_joint"], "DefaultValueIndex: int = 0;")
    set_node_code(MASTER_NODE_IDS["tilt_up_joint"], f"DefaultValueIndex: int = {tu_idx};")
    set_node_code(MASTER_NODE_IDS["grout_thickness"], f"DefaultValueIndex: int = {grout_idx};")
    set_node_code(MASTER_NODE_IDS["front_grid_offset"], f"DefaultValueIndex: int = {front_idx};")
    set_node_code(MASTER_NODE_IDS["lateral_grid_offset"], f"DefaultValueIndex: int = {lat_idx};")
    set_node_code(MASTER_NODE_IDS["gutter_depth"], f'DefaultText: string = "{gutter_depth_val:.2f}";')

    set_node_code(MASTER_NODE_IDS["wall_type"], f"DefaultValueIndex: int = {wt_idx};")
    set_node_code(MASTER_NODE_IDS["roof_type"], f"DefaultValueIndex: int = {rt_idx};")
    set_node_code(MASTER_NODE_IDS["floor_type"], f"DefaultValueIndex: int = {ft_idx};")
    set_node_code(MASTER_NODE_IDS["primary_column"], f"DefaultValueIndex: int = {pc_idx};")
    set_node_code(MASTER_NODE_IDS["secundary_column"], f"DefaultValueIndex: int = {sc_idx};")
    set_node_code(MASTER_NODE_IDS["truss_framing"], f"DefaultValueIndex: int = {tr_idx};")
    set_node_code(MASTER_NODE_IDS["joist_framing"], f"DefaultValueIndex: int = {j_idx};")
    set_node_code(MASTER_NODE_IDS["perimetral_framing"], f"DefaultValueIndex: int = {pf_idx};")

    set_node_code(MASTER_NODE_IDS["window_sill"], f'DefaultText: string = "{win_sill:.2f}";')
    set_node_code(MASTER_NODE_IDS["louver_sill"], f'DefaultText: string = "{lvr_sill:.2f}";')
    set_node_code(MASTER_NODE_IDS["exhaust_sill"], f'DefaultText: string = "{exh_sill:.2f}";')

    set_node_code(MASTER_NODE_IDS["gutter_type"], f"DefaultValueIndex: int = {gt_idx};")
    set_node_code(MASTER_NODE_IDS["bap_type"], f"DefaultValueIndex: int = {bp_idx};")
    set_node_code(MASTER_NODE_IDS["dock_type"], f"DefaultValueIndex: int = {dk_idx};")
    set_node_code(MASTER_NODE_IDS["emergency_door_type"], f"DefaultValueIndex: int = {ed_idx};")
    set_node_code(MASTER_NODE_IDS["rapid_curtain_type"], f"DefaultValueIndex: int = {rc_idx};")
    set_node_code(MASTER_NODE_IDS["ko_type"], f"DefaultValueIndex: int = {ko_idx};")
    set_node_code(MASTER_NODE_IDS["window_type"], f"DefaultValueIndex: int = {wn_idx};")
    set_node_code(MASTER_NODE_IDS["louver_type"], f"DefaultValueIndex: int = {lv_idx};")
    set_node_code(MASTER_NODE_IDS["exhaust_type"], f"DefaultValueIndex: int = {ex_idx};")

        # Alturas y Niveles calculados para el modelo Revit
    struct_sys_val = str(model_data.get("Structure", {}).get("RoofStructuralSystem", getattr(warehouse, "roof_structural_system", "Armaduras + Joist")))
    is_truss_sys = "armadura" in struct_sys_val.lower()
    main_depth_val = float(model_data.get("Structure", {}).get("MainBeamDepth", getattr(warehouse, "main_beam_depth", 1.20)))
    sec_depth_val = float(model_data.get("Structure", {}).get("SecondaryBeamDepth", getattr(warehouse, "secondary_beam_depth", 0.50)))
    struct_depth_val = main_depth_val if is_truss_sys else sec_depth_val

    # Nivel de Altura Libre = clear_height_val (nivel inferior de la estructura de cubierta)
    # Nivel Alero (eaves) = clear_height_val + struct_depth_val
    # Nivel NSC - ROOF PLAN = eaves + slope_rise
    trans_span = min(width_x_val, length_y_val)
    slope_rise_val = (trans_span / 2.0) * (slope_val / 100.0)
    eaves_val = clear_height_val + struct_depth_val
    ridge_val = eaves_val + slope_rise_val
    parapet_val_total = max(eaves_val, ridge_val) + parapet_val
    base_offset_val = float(model_data.get("Dimensions", {}).get("BaseLevelOffset", getattr(warehouse, "base_level_offset", -1.20)))

    # Generacion de codigo para modelar automaticamente los ejes y niveles
    x_grids_repr = json.dumps(x_grids)
    y_grids_repr = json.dumps(y_grids)

    dynamic_btn_code = (
        "        if ftype == 'Button':\n"
        "            tag = f.Tag\n"
        "            if not tag:\n"
        "                try:\n"
        "                    from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory, Grid, Level, Line, XYZ\n"
        "                    from RevitServices.Transactions import TransactionManager\n"
        "                    lbl = (str(getattr(f, 'Name', '')) + ' ' + str(getattr(f, 'Text', ''))).lower()\n"
        "                    if 'grid' in lbl:\n"
        "                        TransactionManager.Instance.EnsureInTransaction(doc)\n"
        "                        existing_grids = list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Grids).WhereElementIsNotElementType().ToElements())\n"
        "                        existing_by_name = {}\n"
        "                        for eg in existing_grids:\n"
        "                            try: existing_by_name[str(eg.Name).strip()] = eg\n"
        "                            except: pass\n"
        f"                        w_m = {width_x_val:.3f}\n"
        f"                        l_m = {length_y_val:.3f}\n"
        "                        ext_ft = 4.0 / 0.3048\n"
        "                        w_ft = w_m / 0.3048\n"
        "                        l_ft = l_m / 0.3048\n"
        f"                        x_grid_defs = {x_grids_repr}\n"
        f"                        y_grid_defs = {y_grids_repr}\n"
        "                        resolved_grids = []\n"
        "                        for item in x_grid_defs:\n"
        "                            g_name = str(item.get('Name', '')).strip()\n"
        "                            coord_m = float(item.get('Coord', 0.0))\n"
        "                            x_ft = coord_m / 0.3048\n"
        "                            p1 = XYZ(x_ft, -ext_ft, 0.0)\n"
        "                            p2 = XYZ(x_ft, l_ft + ext_ft, 0.0)\n"
        "                            line = Line.CreateBound(p1, p2)\n"
        "                            if g_name in existing_by_name:\n"
        "                                resolved_grids.append(existing_by_name[g_name])\n"
        "                            else:\n"
        "                                try:\n"
        "                                    new_g = Grid.Create(doc, line)\n"
        "                                    try: new_g.Name = g_name\n"
        "                                    except: pass\n"
        "                                    resolved_grids.append(new_g)\n"
        "                                except: pass\n"
        "                        for item in y_grid_defs:\n"
        "                            g_name = str(item.get('Name', '')).strip()\n"
        "                            coord_m = float(item.get('Coord', 0.0))\n"
        "                            y_ft = coord_m / 0.3048\n"
        "                            p1 = XYZ(-ext_ft, y_ft, 0.0)\n"
        "                            p2 = XYZ(w_ft + ext_ft, y_ft, 0.0)\n"
        "                            line = Line.CreateBound(p1, p2)\n"
        "                            if g_name in existing_by_name:\n"
        "                                resolved_grids.append(existing_by_name[g_name])\n"
        "                            else:\n"
        "                                try:\n"
        "                                    new_g = Grid.Create(doc, line)\n"
        "                                    try: new_g.Name = g_name\n"
        "                                    except: pass\n"
        "                                    resolved_grids.append(new_g)\n"
        "                                except: pass\n"
        "                        TransactionManager.Instance.TransactionTaskDone()\n"
        "                        if resolved_grids: tag = resolved_grids\n"
        "                        else: tag = list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Grids).WhereElementIsNotElementType().ToElements())\n"
        "                    elif 'level' in lbl or 'interior' in lbl:\n"
        "                        lvls = sorted(list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Levels).WhereElementIsNotElementType().ToElements()), key=lambda l: l.Elevation)\n"
        "                        if not lvls:\n"
        "                            TransactionManager.Instance.EnsureInTransaction(doc)\n"
        f"                            lvl_anden = Level.Create(doc, {base_offset_val:.3f} / 0.3048)\n"
        "                            try: lvl_anden.Name = 'NIVEL ANDEN'\n"
        "                            except: pass\n"
        "                            lvl_base = Level.Create(doc, 0.0)\n"
        "                            try: lvl_base.Name = 'NPT+0.00 - FLOOR PLAN'\n"
        "                            except: pass\n"
        f"                            lvl_clear = Level.Create(doc, {clear_height_val:.3f} / 0.3048)\n"
        "                            try: lvl_clear.Name = 'ALTURA LIBRE'\n"
        "                            except: pass\n"
        f"                            lvl_roof = Level.Create(doc, {ridge_val:.3f} / 0.3048)\n"
        "                            try: lvl_roof.Name = 'NSC - ROOF PLAN'\n"
        "                            except: pass\n"
        f"                            lvl_top = Level.Create(doc, {parapet_val_total:.3f} / 0.3048)\n"
        "                            try: lvl_top.Name = 'NSM - NIVEL SUPERIOR MURO'\n"
        "                            except: pass\n"
        "                            TransactionManager.Instance.TransactionTaskDone()\n"
        "                            lvls = [lvl_anden, lvl_base, lvl_clear, lvl_roof, lvl_top]\n"
        "                        \n"
        "                        lvl_by_name = {}\n"
        "                        for l in lvls:\n"
        "                            try: lvl_by_name[str(l.Name).strip().upper()] = l\n"
        "                            except: pass\n"
        "\n"
        "                        # 1. Cubierta (Roof level) -> SIEMPRE ANCLADO AL NIVEL 'NSC - ROOF PLAN'\n"
        "                        if 'roof' in lbl or 'cubierta' in lbl:\n"
        "                            roof_lvl = None\n"
        "                            for k, l in lvl_by_name.items():\n"
        "                                if 'NSC' in k or 'ROOF PLAN' in k or 'CUBIERTA' in k:\n"
        "                                    roof_lvl = l\n"
        "                                    break\n"
        "                            if not roof_lvl:\n"
        f"                                target_z = {ridge_val:.3f} / 0.3048\n"
        "                                roof_lvl = min(lvls, key=lambda l: abs(l.Elevation - target_z)) if lvls else None\n"
        "                            if not roof_lvl and len(lvls) >= 2:\n"
        "                                roof_lvl = lvls[-2] if len(lvls) >= 3 else lvls[-1]\n"
        "                            tag = roof_lvl\n"
        "\n"
        "                        # 2. Altura Libre / Estructura -> ANCLADO AL NIVEL INFERIOR DE LA ESTRUCTURA ('ALTURA LIBRE')\n"
        "                        elif 'clear' in lbl or 'altura' in lbl or 'libre' in lbl or 'framing' in lbl or 'joist' in lbl or 'truss' in lbl:\n"
        "                            clear_lvl = None\n"
        "                            for k, l in lvl_by_name.items():\n"
        "                                if 'ALTURA LIBRE' in k or 'CLEAR' in k or 'N.L.C.' in k:\n"
        "                                    clear_lvl = l\n"
        "                                    break\n"
        "                            if not clear_lvl:\n"
        f"                                target_z = {clear_height_val:.3f} / 0.3048\n"
        "                                clear_lvl = min(lvls, key=lambda l: abs(l.Elevation - target_z)) if lvls else None\n"
        "                            if not clear_lvl and len(lvls) >= 3:\n"
        "                                clear_lvl = lvls[2] if len(lvls) >= 4 else lvls[1]\n"
        "                            tag = clear_lvl\n"
        "\n"
        "                        # 3. Muros Superior -> NSM - NIVEL SUPERIOR MURO\n"
        "                        elif 'top' in lbl:\n"
        "                            top_lvl = None\n"
        "                            for k, l in lvl_by_name.items():\n"
        "                                if 'NSM' in k or 'SUPERIOR MURO' in k or 'PARAPET' in k:\n"
        "                                    top_lvl = l\n"
        "                                    break\n"
        "                            tag = top_lvl if top_lvl else (lvls[-1] if lvls else None)\n"
        "\n"
        "                        # 4. Muros Base / Piso -> NPT+0.00 o NIVEL ANDEN\n"
        "                        elif 'base' in lbl or 'floor' in lbl or 'piso' in lbl:\n"
        "                            base_lvl = None\n"
        "                            for k, l in lvl_by_name.items():\n"
        "                                if 'NPT' in k or 'FLOOR PLAN' in k:\n"
        "                                    base_lvl = l\n"
        "                                    break\n"
        "                            tag = base_lvl if base_lvl else (lvls[0] if lvls else None)\n"
        "\n"
        "                        elif 'interior' in lbl:\n"
        "                            tag = lvls[1:-1] if len(lvls) > 2 else lvls\n"
        "                        else:\n"
        "                            tag = lvls\n"
        "                    elif 'wall' in lbl:\n"
        "                        tag = list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Walls).WhereElementIsNotElementType().ToElements())\n"
        "                except:\n"
        "                    pass\n"
        "            if isinstance(tag, list):\n"
        "                try:\n"
        "                    return [e for e in tag if e.__class__.__name__ != 'Category']\n"
        "                except:\n"
        "                    return tag\n"
        "            else:\n"
        "                try:\n"
        "                    return [] if tag.__class__.__name__ == 'Category' else tag\n"
        "                except:\n"
        "                    return tag"
    )

    patched_forms = 0
    for node in dyn_data.get("Nodes", []):
        code = node.get("Code", "")
        if "MultiInputForm" in code and "CustomMessageLoop" in code:
            if OLD_FORM_EXEC in code:
                code = code.replace(OLD_FORM_EXEC, NEW_FORM_EXEC)
            if OLD_BUTTON_HANDLING in code:
                code = code.replace(OLD_BUTTON_HANDLING, dynamic_btn_code)
            if OLD_RADIO_HANDLING in code:
                code = code.replace(OLD_RADIO_HANDLING, NEW_RADIO_HANDLING)
            node["Code"] = code
            patched_forms += 1

    proj_name = str(model_data.get("ProjectMetadata", {}).get("ProjectName", getattr(warehouse, "project_name", "HMO_Warehouse")))
    dyn_data["Description"] = f"HMO Warehouse 3.0 - Automatizado con Ejes de {width_x_val:.1f}m x {length_y_val:.1f}m ('{proj_name}', {chosen_system})"
    dyn_data["Name"] = os.path.splitext(os.path.basename(output_dyn_path))[0]

    out_dir = os.path.dirname(os.path.abspath(output_dyn_path))
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    with open(output_dyn_path, "w", encoding="utf-8") as f_out:
        json.dump(dyn_data, f_out, indent=2, ensure_ascii=False)

    print(f"[DynBuilder] Script Dynamo generado exitosamente con modelado de ejes en: {output_dyn_path}")
    print(f"[DynBuilder] Ejes X: {len(x_grids)} | Ejes Y: {len(y_grids)} | Formularios automaticos: {patched_forms}")
    return output_dyn_path
