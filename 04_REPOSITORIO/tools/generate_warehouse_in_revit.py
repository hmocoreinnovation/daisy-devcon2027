# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Generador Automatizado para Revit 2026
Ejecutable dentro de Revit (Dynamo / pyRevit / Macro / AddIn).
Implementa:
  1. Detección y uso de ejes base '1' y 'A'
  2. Selección de Sistema Constructivo:
     - TILT UP: Subdivisión precisa por crujía (w piezas por bahía)
       con juntas verticales y WallUtils.DisallowWallJoinAtEnd
     - PRECAST: Muros precolados
  3. Columnas estructurales en intersecciones de ejes
  4. Andenes de carga y puertas de emergencia
"""

import clr
import json
import os
import traceback

clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

clr.AddReference("RevitAPI")
import Autodesk.Revit.DB as DB
from Autodesk.Revit.DB import (
    XYZ, Line, FilteredElementCollector,
    Level, Grid, Wall, WallType,
    FamilySymbol, BuiltInCategory, BuiltInParameter
)

doc = DocumentManager.Instance.CurrentDBDocument

M_TO_FT = 3.280839895

def m_to_ft(val_m):
    return float(val_m) * M_TO_FT

def safe_name(elem):
    if elem is None:
        return ""
    try:
        p = elem.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_NAME)
        if p and p.AsString():
            return p.AsString().strip()
    except:
        pass
    try:
        p = elem.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM)
        if p and p.AsString():
            return p.AsString().strip()
    except:
        pass
    try:
        val = DB.Element.Name.GetValue(elem)
        if val:
            return str(val).strip()
    except:
        pass
    try:
        if hasattr(elem, "Name") and elem.Name:
            return str(elem.Name).strip()
    except:
        pass
    return ""

def safe_family_name(elem):
    if elem is None:
        return ""
    try:
        if hasattr(elem, "Family") and elem.Family:
            return safe_name(elem.Family)
    except:
        pass
    try:
        if hasattr(elem, "FamilyName") and elem.FamilyName:
            return str(elem.FamilyName).strip()
    except:
        pass
    try:
        p = elem.get_Parameter(BuiltInParameter.ALL_MODEL_FAMILY_NAME)
        if p and p.AsString():
            return p.AsString().strip()
    except:
        pass
    return ""

def find_level(name):
    levels = FilteredElementCollector(doc).OfClass(Level).ToElements()
    target = name.strip().upper()
    for l in levels:
        if safe_name(l).upper() == target:
            return l
    for l in levels:
        if target in safe_name(l).upper() or safe_name(l).upper() in target:
            return l
    return levels[0] if levels else None

def find_or_create_level(name, elev_m):
    existing = find_level(name)
    elev_ft = m_to_ft(elev_m)
    if existing:
        try:
            if abs(existing.Elevation - elev_ft) > 0.001:
                existing.Elevation = elev_ft
        except:
            pass
        return existing
    new_lvl = Level.Create(doc, elev_ft)
    try:
        new_lvl.Name = name
    except:
        pass
    return new_lvl

def find_wall_type(target_name, constructive_system="Tilt up"):
    wall_types = list(FilteredElementCollector(doc).OfClass(WallType))
    if not wall_types:
        return None
    
    clean_target = target_name.strip().upper()
    type_only = clean_target.split(":")[-1].strip()

    # 1. Coincidencia exacta
    for wt in wall_types:
        wn = safe_name(wt).upper()
        fn = safe_family_name(wt).upper()
        full = f"{fn}: {wn}".strip()
        if wn == clean_target or wn == type_only or full == clean_target:
            return wt

    # 2. Coincidencia por sistema constructivo
    keyword = "TILT" if "TILT" in constructive_system.upper() else "PRECAST"
    for wt in wall_types:
        wn = safe_name(wt).upper()
        if keyword in wn:
            return wt

    # 3. Fallback: primer Basic Wall
    for wt in wall_types:
        fn = safe_family_name(wt).upper()
        if "CURTAIN" not in fn:
            return wt

    return wall_types[0]

def find_family_symbol(target_name, category):
    symbols = list(
        FilteredElementCollector(doc)
        .OfCategory(category)
        .OfClass(FamilySymbol)
    )
    if not symbols:
        return None

    clean_target = target_name.strip().upper()
    type_only = clean_target.split(":")[-1].strip()
    fam_only = clean_target.split(":")[0].strip() if ":" in clean_target else ""

    for s in symbols:
        sn = safe_name(s).upper()
        fn = safe_family_name(s).upper()
        full = f"{fn}: {sn}".strip()
        if sn == clean_target or sn == type_only or full == clean_target:
            return s

    for s in symbols:
        sn = safe_name(s).upper()
        fn = safe_family_name(s).upper()
        if fam_only and fam_only in fn:
            return s
        if type_only and type_only in sn:
            return s

    return symbols[0]

def create_subdivided_wall_segments(p_start, p_end, n_segments, gap_ft):
    """
    Subdivide una línea entre ejes en n_segments paneles con una separación gap_ft.
    Algoritmo extraído directamente del script original de Dynamo.
    """
    if n_segments <= 1:
        return [Line.CreateBound(p_start, p_end)]

    vec = p_end - p_start
    total_len = vec.GetLength()
    dir_vec = vec.Normalize()

    n_gaps = n_segments - 1
    usable_len = total_len - (gap_ft * n_gaps)
    if usable_len <= 0:
        return [Line.CreateBound(p_start, p_end)]

    seg_len = usable_len / float(n_segments)
    segments = []

    curr_p = p_start
    for i in range(n_segments):
        next_p = curr_p + dir_vec * seg_len
        segments.append(Line.CreateBound(curr_p, next_p))
        # Saltar el gap para el siguiente panel
        curr_p = next_p + dir_vec * gap_ft

    return segments

def run_generator(json_path=None):
    report = []
    
    if not json_path or not os.path.exists(json_path):
        paths_to_check = [
            "warehouse_design.json",
            r"Y:\00_Admin\03. Core Innovation - BIM\00. Core Innovation\Z_Alejandro Sanchez\44_RVT_Warehouse 3.0\00_Antigravity\warehouse_design.json"
        ]
        for p in paths_to_check:
            if os.path.exists(p):
                json_path = p
                break

    if not json_path or not os.path.exists(json_path):
        return f"ERROR: No se encontró el archivo JSON en: {json_path}"

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    dims = data["Dimensions"]
    grids_data = data["Grids"]
    levels_data = data["Levels"]
    walls_data = data["WallSystem"]
    struct_data = data["Structure"]
    openings_data = data["OpeningsAndDoors"]

    system_choice = walls_data.get("ConstructiveSystem", "Tilt up")
    w_m = float(dims["Width_X"])
    l_m = float(dims["Length_Y"])
    w_ft = m_to_ft(w_m)
    l_ft = m_to_ft(l_m)

    TransactionManager.Instance.EnsureInTransaction(doc)

    # -------------------------------------------------------------
    # 1. NIVELES
    # -------------------------------------------------------------
    created_levels = {}
    try:
        for lvl_info in levels_data:
            lvl_name = lvl_info["Name"]
            lvl_elev = float(lvl_info["Elevation"])
            created_levels[lvl_name] = find_or_create_level(lvl_name, lvl_elev)
        report.append(f"✓ Niveles listos: {len(created_levels)}")
    except Exception as e:
        report.append(f"✗ Error en Niveles: {str(e)}")

    npt_level = find_level("NPT+0.00 - FLOOR PLAN") or find_level("NIVEL PISO TERMINADO") or find_level("NPT") or doc.ActiveView.GenLevel
    eaves_level = find_level("ALTURA LIBRE") or find_level("NIVEL ALERO") or find_level("EAVES") or npt_level
    parapet_level = find_level("NSM - NIVEL SUPERIOR MURO") or find_level("NIVEL PRETIL") or find_level("PARAPET") or eaves_level
    ridge_level = find_level("NSC - ROOF PLAN") or find_level("NIVEL CUMBRERA") or find_level("NSC") or parapet_level

    # -------------------------------------------------------------
    # 2. EJES (GRIDS) - ANCLADOS A '1' Y 'A'
    # -------------------------------------------------------------
    origin_x = 0.0
    origin_y = 0.0
    try:
        existing_grids = {safe_name(g).upper(): g for g in FilteredElementCollector(doc).OfClass(Grid).ToElements()}
        
        g1 = existing_grids.get("1")
        if g1 and hasattr(g1, "Curve") and g1.Curve:
            origin_x = g1.Curve.GetEndPoint(0).X
        
        ga = existing_grids.get("A")
        if ga and hasattr(ga, "Curve") and ga.Curve:
            origin_y = ga.Curve.GetEndPoint(0).Y

        ext_ft = m_to_ft(6.0)
        p_ymin = origin_y - ext_ft
        p_ymax = origin_y + l_ft + ext_ft
        p_xmin = origin_x - ext_ft
        p_xmax = origin_x + w_ft + ext_ft

        gx_count = 0
        for gx in grids_data["X"]:
            g_name = str(gx["Name"]).strip()
            if g_name.upper() in existing_grids:
                continue
            x_coord = origin_x + m_to_ft(gx["Coord"])
            line = Line.CreateBound(XYZ(x_coord, p_ymin, 0), XYZ(x_coord, p_ymax, 0))
            new_g = Grid.Create(doc, line)
            try: new_g.Name = g_name
            except: pass
            gx_count += 1

        gy_count = 0
        for gy in grids_data["Y"]:
            g_name = str(gy["Name"]).strip()
            if g_name.upper() in existing_grids:
                continue
            y_coord = origin_y + m_to_ft(gy["Coord"])
            line = Line.CreateBound(XYZ(p_xmin, y_coord, 0), XYZ(p_xmax, y_coord, 0))
            new_g = Grid.Create(doc, line)
            try: new_g.Name = g_name
            except: pass
            gy_count += 1

        report.append(f"✓ Ejes X: {gx_count} creados (Base '1' en X={origin_x:.2f})")
        report.append(f"✓ Ejes Y: {gy_count} creados (Base 'A' en Y={origin_y:.2f})")
    except Exception as e:
        report.append(f"✗ Error en Ejes: {str(e)}")

    # -------------------------------------------------------------
    # 3. MUROS (TILT UP / PRECAST CON DESPIECE POR BAHÍA)
    # -------------------------------------------------------------
    created_walls = []
    try:
        target_wt_name = walls_data.get("WallType", "HMO_TILT UP_7\"")
        wt = find_wall_type(target_wt_name, system_choice)
        if not wt:
            raise Exception("No se encontró tipo de muro en el proyecto")

        eaves_h_ft = m_to_ft(float(dims.get("ClearHeight", 10.0)))
        parapet_h_ft = m_to_ft(float(dims.get("ClearHeight", 10.0)) + float(dims.get("ParapetHeight", 1.20)))
        pieces_per_bay = max(1, int(walls_data.get("PiecesPerBay", 2)))
        is_tilt_up = "TILT" in system_choice.upper()
        if is_tilt_up:
            joint_gap_m = float(walls_data.get("TiltUpJoint", 0.019))
            lat_off_ft = m_to_ft(float(walls_data.get("LateralGridOffset", 0.0)))
            front_off_ft = 0.0
        else:
            joint_gap_m = float(walls_data.get("VerticalJoint", 0.019))
            # En Precast, el desfase frontal aplica para las 4 fachadas
            front_off_ft = m_to_ft(float(walls_data.get("FrontGridOffset", 0.4572)))
            lat_off_ft = front_off_ft
        gap_ft = m_to_ft(joint_gap_m)

        # A) Fachada Sur (Eje A desplazado hacia -Y, rematando en esquinas): Llega al Nivel Inferior de Cubierta / Alero
        coords_x = [origin_x + m_to_ft(g["Coord"]) for g in grids_data["X"]]
        sur_curves = []
        for i in range(len(coords_x) - 1):
            xa = (origin_x - lat_off_ft) if i == 0 else coords_x[i]
            xb = (origin_x + w_ft + lat_off_ft) if i == len(coords_x) - 2 else coords_x[i+1]
            p0 = XYZ(xa, origin_y - front_off_ft, 0)
            p1 = XYZ(xb, origin_y - front_off_ft, 0)
            sur_curves.extend(create_subdivided_wall_segments(p0, p1, pieces_per_bay, gap_ft))

        # B) Fachada Este (X_max desplazado hacia +X, rematando en esquinas): Cabecera que sube a Pretil
        coords_y = [origin_y + m_to_ft(g["Coord"]) for g in grids_data["Y"]]
        este_curves = []
        for j in range(len(coords_y) - 1):
            ya = (origin_y - front_off_ft) if j == 0 else coords_y[j]
            yb = (origin_y + l_ft + front_off_ft) if j == len(coords_y) - 2 else coords_y[j+1]
            p0 = XYZ(origin_x + w_ft + lat_off_ft, ya, 0)
            p1 = XYZ(origin_x + w_ft + lat_off_ft, yb, 0)
            este_curves.extend(create_subdivided_wall_segments(p0, p1, pieces_per_bay, gap_ft))

        # C) Fachada Norte (Y_max desplazado hacia +Y, rematando en esquinas): Llega al Nivel Inferior de Cubierta / Alero
        norte_curves = []
        for i in range(len(coords_x) - 1, 0, -1):
            xa = (origin_x + w_ft + lat_off_ft) if i == len(coords_x) - 1 else coords_x[i]
            xb = (origin_x - lat_off_ft) if i == 1 else coords_x[i-1]
            p0 = XYZ(xa, origin_y + l_ft + front_off_ft, 0)
            p1 = XYZ(xb, origin_y + l_ft + front_off_ft, 0)
            norte_curves.extend(create_subdivided_wall_segments(p0, p1, pieces_per_bay, gap_ft))

        # D) Fachada Oeste (X_0 desplazado hacia -X, rematando en esquinas): Cabecera que sube a Pretil
        oeste_curves = []
        for j in range(len(coords_y) - 1, 0, -1):
            ya = (origin_y + l_ft + front_off_ft) if j == len(coords_y) - 1 else coords_y[j]
            yb = (origin_y - front_off_ft) if j == 1 else coords_y[j-1]
            p0 = XYZ(origin_x - lat_off_ft, ya, 0)
            p1 = XYZ(origin_x - lat_off_ft, yb, 0)
            oeste_curves.extend(create_subdivided_wall_segments(p0, p1, pieces_per_bay, gap_ft))

        # Base Level & Top Level configurados desde la app / Dynamo
        wall_base_name = walls_data.get("BaseLevel", "NIVEL ANDEN")
        wall_top_name = walls_data.get("TopLevel", "NSM - NIVEL SUPERIOR MURO")
        base_level_elem = find_level(wall_base_name) or find_level("NIVEL ANDEN") or npt_level
        top_level_elem = find_level(wall_top_name) or parapet_level

        base_elev_ft = base_level_elem.Elevation
        if "NSM" in wall_top_name.upper() or "PRETIL" in wall_top_name.upper():
            sur_norte_top_level = eaves_level or top_level_elem
        else:
            sur_norte_top_level = top_level_elem

        sur_norte_h_ft = max(m_to_ft(2.0), sur_norte_top_level.Elevation - base_elev_ft)
        este_oeste_h_ft = max(m_to_ft(2.0), top_level_elem.Elevation - base_elev_ft)

        # Crear muros Norte y Sur (hasta Nivel Alero / inferior de cubierta o Top Level)
        for crv in (sur_curves + norte_curves):
            w = Wall.Create(doc, crv, wt.Id, base_level_elem.Id, sur_norte_h_ft, 0.0, False, False)
            try:
                DB.WallUtils.DisallowWallJoinAtEnd(w, 0)
                DB.WallUtils.DisallowWallJoinAtEnd(w, 1)
                p_loc = w.get_Parameter(BuiltInParameter.WALL_KEY_REF_PARAM)
                if p_loc and not p_loc.IsReadOnly:
                    p_loc.Set(3)  # FinishFaceInterior
                if sur_norte_top_level:
                    tp = w.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)
                    if tp and not tp.IsReadOnly:
                        tp.Set(sur_norte_top_level.Id)
            except:
                pass
            created_walls.append(w)

        # Crear muros Este y Oeste (cabeceras hasta Nivel Pretil o Top Level)
        for crv in (este_curves + oeste_curves):
            w = Wall.Create(doc, crv, wt.Id, base_level_elem.Id, este_oeste_h_ft, 0.0, False, False)
            try:
                DB.WallUtils.DisallowWallJoinAtEnd(w, 0)
                DB.WallUtils.DisallowWallJoinAtEnd(w, 1)
                p_loc = w.get_Parameter(BuiltInParameter.WALL_KEY_REF_PARAM)
                if p_loc and not p_loc.IsReadOnly:
                    p_loc.Set(3)  # FinishFaceInterior
                if top_level_elem:
                    tp = w.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)
                    if tp and not tp.IsReadOnly:
                        tp.Set(top_level_elem.Id)
            except:
                pass
            created_walls.append(w)

        # Si es Precast y existen niveles con corte activo (SplitsWall), subdividir verticalmente según el algoritmo de Dynamo
        if not is_tilt_up:
            split_level_names = {
                lvl_info["Name"] for lvl_info in levels_data if lvl_info.get("SplitsWall", False)
            }
            inter_levels = [
                lvl for name, lvl in created_levels.items()
                if lvl and (name in split_level_names or (not split_level_names and ("INTERMEDIO" in name.upper() or "INT" in name.upper())))
            ]
            if inter_levels:
                h_gap_m = float(walls_data.get("HorizontalJoint", 0.0127))
                h_gap_ft = m_to_ft(h_gap_m)
                levels_sorted = sorted(inter_levels, key=lambda l: l.Elevation)
                
                subdivided_precast_walls = []
                for wall in created_walls:
                    try:
                        curve = wall.Location.Curve
                        flipped = wall.Flipped
                        wall_type_id = wall.GetTypeId()
                        base_level_elem = doc.GetElement(wall.get_Parameter(BuiltInParameter.WALL_BASE_CONSTRAINT).AsElementId())
                        base_offset_val = wall.get_Parameter(BuiltInParameter.WALL_BASE_OFFSET).AsDouble()
                        unconnected_h = wall.get_Parameter(BuiltInParameter.WALL_USER_HEIGHT_PARAM).AsDouble()

                        wall_base_elev = base_level_elem.Elevation + base_offset_val
                        wall_top_elev = wall_base_elev + unconnected_h

                        valid_levels = [l for l in levels_sorted if wall_base_elev < l.Elevation < wall_top_elev]
                        if not valid_levels:
                            subdivided_precast_walls.append(wall)
                            continue

                        # 1. Panel Inferior (base hasta primer nivel intermedio)
                        first_lvl = valid_levels[0]
                        lower_h = first_lvl.Elevation - wall_base_elev
                        if lower_h > 0:
                            w_bot = Wall.Create(doc, curve, wall_type_id, base_level_elem.Id, lower_h, base_offset_val, flipped, False)
                            tp = w_bot.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)
                            if tp and not tp.IsReadOnly:
                                tp.Set(DB.ElementId.InvalidElementId)
                            DB.WallUtils.DisallowWallJoinAtEnd(w_bot, 0)
                            DB.WallUtils.DisallowWallJoinAtEnd(w_bot, 1)
                            subdivided_precast_walls.append(w_bot)

                        # 2. Paneles Intermedios (entre niveles sucesivos con gap horizontal)
                        for k in range(len(valid_levels) - 1):
                            base_lvl = valid_levels[k]
                            top_lvl = valid_levels[k + 1]
                            b_elev = base_lvl.Elevation + h_gap_ft
                            t_elev = top_lvl.Elevation
                            mid_h = t_elev - b_elev
                            if mid_h > 0:
                                w_mid = Wall.Create(doc, curve, wall_type_id, base_level_elem.Id, mid_h, b_elev - base_level_elem.Elevation, flipped, False)
                                tp = w_mid.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)
                                if tp and not tp.IsReadOnly:
                                    tp.Set(DB.ElementId.InvalidElementId)
                                DB.WallUtils.DisallowWallJoinAtEnd(w_mid, 0)
                                DB.WallUtils.DisallowWallJoinAtEnd(w_mid, 1)
                                subdivided_precast_walls.append(w_mid)

                        # 3. Panel Superior (desde último nivel intermedio + gap hasta pretil)
                        last_lvl = valid_levels[-1]
                        up_base = last_lvl.Elevation + h_gap_ft
                        up_h = wall_top_elev - up_base
                        if up_h > 0:
                            w_top = Wall.Create(doc, curve, wall_type_id, base_level_elem.Id, up_h, up_base - base_level_elem.Elevation, flipped, False)
                            tp = w_top.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE)
                            if tp and not tp.IsReadOnly:
                                tp.Set(DB.ElementId.InvalidElementId)
                            DB.WallUtils.DisallowWallJoinAtEnd(w_top, 0)
                            DB.WallUtils.DisallowWallJoinAtEnd(w_top, 1)
                            subdivided_precast_walls.append(w_top)

                        # Eliminar el muro original completo
                        doc.Delete(wall.Id)
                    except Exception as ex_sub:
                        subdivided_precast_walls.append(wall)

                created_walls = subdivided_precast_walls
        
        report.append(f"✓ Paneles de Muro creados ({system_choice}): {len(created_walls)} paneles (Tipo: {safe_name(wt)})")
    except Exception as e:
        report.append(f"✗ Error en Muros: {str(e)}\n{traceback.format_exc()}")

    # -------------------------------------------------------------
    # 4. COLUMNAS ESTRUCTURALES (TILT UP INTERIORES / PRECAST CON SECUNDARIAS)
    # -------------------------------------------------------------
    col_count = 0
    sec_col_count = 0
    try:
        col_type_name = struct_data.get("PrimaryColumnType", "HMO_HSS_COLUMN: HSS_0.50m")
        col_sym = find_family_symbol(col_type_name, BuiltInCategory.OST_StructuralColumns)
        
        sec_type_name = struct_data.get("SecundaryColumnType", "HMO_IPR_COLUMN: IPR_0.40m")
        sec_sym = find_family_symbol(sec_type_name, BuiltInCategory.OST_StructuralColumns) if sec_type_name else None

        if col_sym:
            if not col_sym.IsActive:
                col_sym.Activate()
                doc.Regenerate()

        if sec_sym and not sec_sym.IsActive:
            sec_sym.Activate()
            doc.Regenerate()

        is_tilt_up = "TILT" in system_choice.upper()
        grids_x = grids_data["X"]
        grids_y = grids_data["Y"]
        nx = len(grids_x)
        ny = len(grids_y)

        for i, gx in enumerate(grids_x):
            xc = origin_x + m_to_ft(gx["Coord"])
            is_edge_x = (i == 0 or i == nx - 1)
            for j, gy in enumerate(grids_y):
                yc = origin_y + m_to_ft(gy["Coord"])
                is_edge_y = (j == 0 or j == ny - 1)
                is_perimeter = is_edge_x or is_edge_y

                if is_tilt_up:
                    # En Tilt up: NO existen columnas secundarias ni columnas perimetrales
                    # (los paneles de Tilt-up son muros de carga portantes)
                    if is_perimeter:
                        continue
                    sym_to_place = col_sym
                else:
                    # En Precast: Columnas principales en esquinas e interior; secundarias en perímetro
                    if (is_edge_x and is_edge_y) or (not is_perimeter):
                        sym_to_place = col_sym
                    else:
                        sym_to_place = sec_sym if sec_sym else col_sym

                if sym_to_place:
                    col_inst = doc.Create.NewFamilyInstance(
                        XYZ(xc, yc, 0), sym_to_place, npt_level, DB.Structure.StructuralType.Column
                    )
                    try:
                        top_p = col_inst.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM)
                        if top_p and eaves_level:
                            top_p.Set(eaves_level.Id)
                    except:
                        pass

                    if sym_to_place == col_sym:
                        col_count += 1
                    else:
                        sec_col_count += 1

        # En Precast: Columnas secundarias adicionales en cada unión de paneles dentro de cada crujía
        if not is_tilt_up and pieces_per_bay > 1 and sec_sym:
            # Fachadas Sur (Y = origin_y) y Norte (Y = origin_y + l_ft)
            for i in range(len(coords_x) - 1):
                xa = coords_x[i]
                xb = coords_x[i+1]
                dx = (xb - xa) / pieces_per_bay
                for s in range(1, pieces_per_bay):
                    xs = xa + s * dx
                    # Columna secundaria en unión de muro Sur
                    c_sur = doc.Create.NewFamilyInstance(XYZ(xs, origin_y, 0), sec_sym, npt_level, DB.Structure.StructuralType.Column)
                    # Columna secundaria en unión de muro Norte
                    c_nor = doc.Create.NewFamilyInstance(XYZ(xs, origin_y + l_ft, 0), sec_sym, npt_level, DB.Structure.StructuralType.Column)
                    for c_inst in (c_sur, c_nor):
                        try:
                            top_p = c_inst.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM)
                            if top_p and eaves_level:
                                top_p.Set(eaves_level.Id)
                        except:
                            pass
                    sec_col_count += 2

            # Fachadas Poniente (X = origin_x) y Oriente (X = origin_x + w_ft)
            for j in range(len(coords_y) - 1):
                ya = coords_y[j]
                yb = coords_y[j+1]
                dy = (yb - ya) / pieces_per_bay
                for s in range(1, pieces_per_bay):
                    ys = ya + s * dy
                    # Columna secundaria en unión de muro Poniente
                    c_pon = doc.Create.NewFamilyInstance(XYZ(origin_x, ys, 0), sec_sym, npt_level, DB.Structure.StructuralType.Column)
                    # Columna secundaria en unión de muro Oriente
                    c_ori = doc.Create.NewFamilyInstance(XYZ(origin_x + w_ft, ys, 0), sec_sym, npt_level, DB.Structure.StructuralType.Column)
                    for c_inst in (c_pon, c_ori):
                        try:
                            top_p = c_inst.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM)
                            if top_p and parapet_level:
                                top_p.Set(parapet_level.Id)
                        except:
                            pass
                    sec_col_count += 2

        if is_tilt_up:
            report.append(f"✓ Columnas interiores ({system_choice}): {col_count} (Muros perimetrales son portantes, sin col. secundarias)")
        else:
            report.append(f"✓ Columnas ({system_choice}): {col_count} principales + {sec_col_count} secundarias (perimetrales y en uniones de muro)")
    except Exception as e:
        report.append(f"✗ Error en Columnas: {str(e)}\n{traceback.format_exc()}")

    # -------------------------------------------------------------
    # -------------------------------------------------------------
    # 5. VANOS, ANDENES, PUERTAS Y VENTANAS EN MUROS SELECCIONADOS
    # -------------------------------------------------------------
    def get_walls_for_facade(facade_key):
        f_clean = str(facade_key).strip().upper()
        if any(k in f_clean for k in ("PONIENTE", "OESTE", "WEST")) or f_clean in ("1", "W") or f_clean.startswith("EJE 1"):
            return [w for w in created_walls if abs(w.Location.Curve.GetEndPoint(0).X - origin_x) < 1.0 or abs(w.Location.Curve.GetEndPoint(1).X - origin_x) < 1.0]
        elif any(k in f_clean for k in ("ORIENTE", "ESTE", "EAST")):
            return [w for w in created_walls if abs(w.Location.Curve.GetEndPoint(0).X - (origin_x + w_ft)) < 1.0 or abs(w.Location.Curve.GetEndPoint(1).X - (origin_x + w_ft)) < 1.0]
        elif any(k in f_clean for k in ("SUR", "SOUTH")) or f_clean in ("A", "S") or f_clean.startswith("EJE A"):
            return [w for w in created_walls if abs(w.Location.Curve.GetEndPoint(0).Y - origin_y) < 1.0 or abs(w.Location.Curve.GetEndPoint(1).Y - origin_y) < 1.0]
        elif any(k in f_clean for k in ("NORTE", "NORTH")) or f_clean in ("N",):
            return [w for w in created_walls if abs(w.Location.Curve.GetEndPoint(0).Y - (origin_y + l_ft)) < 1.0 or abs(w.Location.Curve.GetEndPoint(1).Y - (origin_y + l_ft)) < 1.0]
        return created_walls

    def place_opening_instances(info, category, default_sym_name, name_label, z_elev_ft=0.0):
        if not info or not created_walls:
            return 0
        total_count = int(info.get("Count", 0))
        if total_count <= 0:
            return 0
        
        type_name = info.get("Type", default_sym_name)
        sym = find_family_symbol(type_name, category)
        if not sym:
            return 0
        
        if not sym.IsActive:
            sym.Activate()
            doc.Regenerate()

        facade = info.get("Facade", "Sur")
        target_walls = get_walls_for_facade(facade)
        if not target_walls:
            target_walls = created_walls

        placed = 0
        f_upper = str(facade).upper()
        start_off_ft = m_to_ft(float(info.get("StartOffset", 12.0))) if "StartOffset" in info else m_to_ft(6.0)
        spacing_ft = m_to_ft(float(info.get("Spacing", 3.60))) if "Spacing" in info else 0.0

        for idx in range(total_count):
            if "SUR" in f_upper:
                # Fachada Sur (Y = origin_y)
                wall_len = w_ft
                dist = start_off_ft + idx * spacing_ft if spacing_ft > 0 else (idx + 1) * wall_len / (total_count + 1)
                dist = min(wall_len - m_to_ft(2.0), max(m_to_ft(2.0), dist))
                pt = XYZ(origin_x + dist, origin_y, z_elev_ft)
            elif "NORTE" in f_upper:
                # Fachada Norte (Y = origin_y + l_ft)
                wall_len = w_ft
                dist = start_off_ft + idx * spacing_ft if spacing_ft > 0 else (idx + 1) * wall_len / (total_count + 1)
                dist = min(wall_len - m_to_ft(2.0), max(m_to_ft(2.0), dist))
                pt = XYZ(origin_x + dist, origin_y + l_ft, z_elev_ft)
            elif "PONIENTE" in f_upper or "OESTE" in f_upper:
                # Fachada Poniente (X = origin_x)
                wall_len = l_ft
                dist = start_off_ft + idx * spacing_ft if spacing_ft > 0 else (idx + 1) * wall_len / (total_count + 1)
                dist = min(wall_len - m_to_ft(2.0), max(m_to_ft(2.0), dist))
                pt = XYZ(origin_x, origin_y + dist, z_elev_ft)
            elif "ORIENTE" in f_upper or "ESTE" in f_upper:
                # Fachada Oriente (X = origin_x + w_ft)
                wall_len = l_ft
                dist = start_off_ft + idx * spacing_ft if spacing_ft > 0 else (idx + 1) * wall_len / (total_count + 1)
                dist = min(wall_len - m_to_ft(2.0), max(m_to_ft(2.0), dist))
                pt = XYZ(origin_x + w_ft, origin_y + dist, z_elev_ft)
            else:
                # Laterales o distribución general
                is_west = (idx % 2 == 0)
                dist = (idx // 2 + 1) * l_ft / ((total_count // 2) + 2)
                pt = XYZ(origin_x if is_west else origin_x + w_ft, origin_y + dist, z_elev_ft)

            try:
                host_wall = min(target_walls, key=lambda w: w.Location.Curve.Distance(pt))
                inst = doc.Create.NewFamilyInstance(pt, sym, host_wall, npt_level, DB.Structure.StructuralType.NonStructural)
                placed += 1
            except Exception as ex:
                pass

        report.append(f"✓ {name_label} colocados en {facade}: {placed}")
        return placed

    try:
        # A) Andenes de carga (Docks)
        place_opening_instances(openings_data.get("Docks"), BuiltInCategory.OST_Doors, "HMO_SECTIONAL CURTAIN", "Andenes de Carga")
        # B) Cortinas Rápidas / Rampa
        place_opening_instances(openings_data.get("RapidCurtains"), BuiltInCategory.OST_Doors, "HMO_OHC DOOR", "Cortinas Rampa")
        # C) Puertas de Emergencia
        place_opening_instances(openings_data.get("EmergencyDoors"), BuiltInCategory.OST_Doors, "HMO_METAL DOOR_SINGLE", "Puertas de Emergencia")
        # D) Paneles Knock-Out (KO)
        place_opening_instances(openings_data.get("KnockOut"), BuiltInCategory.OST_Doors, "HMO_KNOCK OUT", "Paneles KO")
        # E) Ventanas
        win_info = openings_data.get("Windows", {})
        win_sill_ft = m_to_ft(float(win_info.get("SillHeight", 4.50)))
        place_opening_instances(win_info, BuiltInCategory.OST_Windows, "HMO_WINDOW SIMPLE", "Ventanas", win_sill_ft)
        # F) Louvers
        louver_info = openings_data.get("Louvers", {})
        louver_sill_ft = m_to_ft(float(louver_info.get("SillHeight", 6.00)))
        place_opening_instances(louver_info, BuiltInCategory.OST_Windows, "HMO_WINDOW LOUVER", "Louvers", louver_sill_ft)

        # G) Vanos emplazados individualmente en muros desde la UI (PlacedWallOpenings)
        placed_ops = config.get("PlacedWallOpenings", [])
        placed_custom = 0
        for pop in placed_ops:
            try:
                facade = pop.get("facade", "Sur")
                dist_m = pop.get("dist", 0.0)
                dist_ft = m_to_ft(dist_m)
                sill_ft = m_to_ft(pop.get("sill_m", 0.0))
                fam_type_str = pop.get("family_type", "")

                sym = None
                for s in FilteredElementCollector(doc).OfClass(FamilySymbol):
                    fn = safe_name(s)
                    ff = safe_family_name(s)
                    full = f"{ff}: {fn}".lower()
                    if fam_type_str.lower() in full or (fam_type_str.split(":")[-1].strip().lower() in fn.lower()):
                        sym = s
                        break
                if not sym:
                    continue
                if not sym.IsActive:
                    sym.Activate()

                f_up = str(facade).strip().upper()
                if any(k in f_up for k in ("PONIENTE", "OESTE", "WEST")) or f_up in ("1", "W") or f_up.startswith("EJE 1"):
                    pt = XYZ(origin_x, origin_y + dist_ft, sill_ft)
                elif any(k in f_up for k in ("ORIENTE", "ESTE", "EAST")):
                    pt = XYZ(origin_x + w_ft, origin_y + dist_ft, sill_ft)
                elif any(k in f_up for k in ("SUR", "SOUTH")) or f_up in ("A", "S") or f_up.startswith("EJE A"):
                    pt = XYZ(origin_x + dist_ft, origin_y, sill_ft)
                elif any(k in f_up for k in ("NORTE", "NORTH")) or f_up in ("N",):
                    pt = XYZ(origin_x + dist_ft, origin_y + l_ft, sill_ft)
                else:
                    pt = XYZ(origin_x + w_ft, origin_y + dist_ft, sill_ft)

                target_walls = [w for w in created_walls if w.Location.Curve.Distance(pt) < m_to_ft(2.0)]
                if target_walls:
                    host_w = min(target_walls, key=lambda w: w.Location.Curve.Distance(pt))
                    doc.Create.NewFamilyInstance(pt, sym, host_w, npt_level, DB.Structure.StructuralType.NonStructural)
                    placed_custom += 1
            except:
                pass
        if placed_custom > 0:
            report.append(f"✓ Vanos individuales colocados: {placed_custom}")
    except Exception as e:
        report.append(f"✗ Error al insertar vanos en muros: {str(e)}")

    # -------------------------------------------------------------
    # 8. Canalones (Gutters) y Bajadas Pluviales (BAP)
    # -------------------------------------------------------------
    pluvials_data = config.get("Pluvials", {})
    bap_type_name = pluvials_data.get("BAPType", "HMO_DOWNSPOUT: 6\"x 6\"")
    gutter_type_name = pluvials_data.get("GutterType", "Gutter: HMO_GUTTER_25 x 25cm")

    # A) Canalones en Aleros (Gutters)
    if 'roof_elem' in locals() and roof_elem:
        try:
            gutter_collector = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Gutters).WhereElementIsElementType()
            gutter_type_elem = None
            for gt in gutter_collector:
                if gutter_type_name.lower() in gt.Name.lower():
                    gutter_type_elem = gt
                    break
            if not gutter_type_elem and gutter_collector.GetElementCount() > 0:
                gutter_type_elem = gutter_collector.FirstElement()

            if gutter_type_elem:
                opt = DB.Options()
                opt.ComputeReferences = True
                opt.IncludeNonVisibleObjects = True
                geom = roof_elem.get_Geometry(opt)
                eaves_edges = []
                for obj in geom:
                    if isinstance(obj, DB.Solid):
                        for face in obj.Faces:
                            for loop in face.EdgeLoops:
                                for edge in loop:
                                    crv = edge.AsCurve()
                                    if crv and isinstance(crv, DB.Line) and edge.Reference:
                                        if abs(crv.Length - w_ft) < m_to_ft(1.0):
                                            eaves_edges.append(edge)
                gutters_created = 0
                for edge in eaves_edges:
                    try:
                        doc.Create.NewGutter(gutter_type_elem.Id, edge.Reference)
                        gutters_created += 1
                    except:
                        pass
                report.append(f"✓ Canalones (Gutters) creados: {gutters_created}")
        except Exception as eg:
            report.append(f"✗ Nota canalones: {str(eg)}")

    # B) Bajadas Pluviales (BAP) en cada eje X estructural (según Dynamo)
    try:
        bap_sym = None
        for sym in FilteredElementCollector(doc).OfClass(FamilySymbol):
            full_name = f"{sym.Family.Name}: {sym.Name}"
            if bap_type_name.lower() in full_name.lower() or "downspout" in sym.Family.Name.lower():
                bap_sym = sym
                break
        
        if bap_sym:
            if not bap_sym.IsActive:
                bap_sym.Activate()
            
            bap_placed = 0
            npt_lvl = created_levels.get("NPT+0.00 - FLOOR PLAN") or doc.ActiveView.GenLevel
            grids_x_defs = grids.get("Grids_X", [])
            for gx_def in grids_x_defs:
                gx_coord = m_to_ft(gx_def.coordinate)
                # Fachada Sur (Y = origin_y)
                pt_s = XYZ(origin_x + gx_coord, origin_y, 0.0)
                try:
                    host_w = min(created_walls, key=lambda w: w.Location.Curve.Distance(pt_s))
                    doc.Create.NewFamilyInstance(pt_s, bap_sym, host_w, npt_lvl, DB.Structure.StructuralType.NonStructural)
                    bap_placed += 1
                except:
                    pass
                # Fachada Norte (Y = origin_y + l_ft)
                pt_n = XYZ(origin_x + gx_coord, origin_y + l_ft, 0.0)
                try:
                    host_w = min(created_walls, key=lambda w: w.Location.Curve.Distance(pt_n))
                    doc.Create.NewFamilyInstance(pt_n, bap_sym, host_w, npt_lvl, DB.Structure.StructuralType.NonStructural)
                    bap_placed += 1
                except:
                    pass
            report.append(f"✓ Bajantes Pluviales (BAP) colocadas: {bap_placed} (en cada eje de columna)")
    except Exception as eb:
        report.append(f"✗ Nota BAP: {str(eb)}")

    # -------------------------------------------------------------
    # 9. ESTRUCTURA DE CUBIERTA (Armaduras / Vigas I y Joists / Polines C)
    # -------------------------------------------------------------
    try:
        framing_count = 0
        sys_name = struct_data.get("RoofStructuralSystem", "Armaduras + Joist")
        is_truss = "Armadura" in sys_name
        is_joist = "Joist" in sys_name

        main_target = struct_data.get("TrussFramingType" if is_truss else "MainBeamType", "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m")
        main_sym = find_family_symbol(main_target, BuiltInCategory.OST_StructuralFraming)
        if not main_sym and is_truss:
            main_sym = find_family_symbol(main_target, BuiltInCategory.OST_Truss)

        sec_target = struct_data.get("SecondaryFramingType" if is_joist else "PerimetralFramingType", "HMO_JOIST: JOIST_H=0.50m")
        sec_sym = find_family_symbol(sec_target, BuiltInCategory.OST_StructuralFraming)

        if main_sym and hasattr(main_sym, "IsActive") and not main_sym.IsActive:
            main_sym.Activate()
            doc.Regenerate()
        if sec_sym and hasattr(sec_sym, "IsActive") and not sec_sym.IsActive:
            sec_sym.Activate()
            doc.Regenerate()

        roof_lvl = created_levels.get("NSC - ROOF PLAN") or created_levels.get("ALTURA LIBRE") or npt_level
        transverse_span_m = min(dims_data.get("Width_X", 120.0), dims_data.get("Length_Y", 60.0))
        half_span_m = transverse_span_m / 2.0
        slope_pct = float(dims_data.get("SlopePercent", 1.5))
        slope_rise_ft = m_to_ft(half_span_m * (slope_pct / 100.0))
        h_eaves_ft = m_to_ft(float(dims_data.get("ClearHeight", 10.0)))
        h_ridge_ft = h_eaves_ft + slope_rise_ft
        half_l = l_ft / 2.0

        # A) Marcos Principales Transversales en cada Grid X
        if main_sym:
            is_tu = "tilt" in system_choice.lower()
            grids_x_defs = grids.get("Grids_X", [])
            for i, gx_def in enumerate(grids_x_defs):
                # En sistema Tilt up: NO existen armaduras en los ejes pegados a la fachada (muros portantes)
                # Solo para Precast sí se modelan en los ejes perimetrales
                if is_tu and (i == 0 or i == len(grids_x_defs) - 1):
                    continue
                gx_val = origin_x + m_to_ft(gx_def.coordinate)
                # Faldón Sur: Alero Sur -> Cumbrera
                p_s = XYZ(gx_val, origin_y, h_eaves_ft)
                p_r = XYZ(gx_val, origin_y + half_l, h_ridge_ft)
                p_n = XYZ(gx_val, origin_y + l_ft, h_eaves_ft)

                c_south = Line.CreateBound(p_s, p_r)
                doc.Create.NewFamilyInstance(c_south, main_sym, roof_lvl, DB.Structure.StructuralType.Beam)
                c_north = Line.CreateBound(p_r, p_n)
                doc.Create.NewFamilyInstance(c_north, main_sym, roof_lvl, DB.Structure.StructuralType.Beam)
                framing_count += 2

        # B) Estructura Secundaria Longitudinal (Joists o Polines C)
        if sec_sym:
            joist_sp_m = float(struct_data.get("JoistSpacing", 1.50))
            joist_sp_ft = m_to_ft(joist_sp_m)
            n_j = max(2, int(round(half_l / max(2.0, joist_sp_ft))))
            dy_j = half_l / n_j

            for j in range(n_j):
                # Faldón Sur
                yj_s = origin_y + (j + 0.5) * dy_j
                zj_s = h_ridge_ft - (abs(yj_s - (origin_y + half_l)) / half_l) * slope_rise_ft
                line_s = Line.CreateBound(XYZ(origin_x, yj_s, zj_s), XYZ(origin_x + w_ft, yj_s, zj_s))
                doc.Create.NewFamilyInstance(line_s, sec_sym, roof_lvl, DB.Structure.StructuralType.Beam)
                framing_count += 1

                # Faldón Norte
                yj_n = origin_y + half_l + (j + 0.5) * dy_j
                zj_n = h_ridge_ft - (abs(yj_n - (origin_y + half_l)) / half_l) * slope_rise_ft
                line_n = Line.CreateBound(XYZ(origin_x, yj_n, zj_n), XYZ(origin_x + w_ft, yj_n, zj_n))
                doc.Create.NewFamilyInstance(line_n, sec_sym, roof_lvl, DB.Structure.StructuralType.Beam)
                framing_count += 1

        report.append(f"✓ Estructura de Cubierta ({sys_name}): {framing_count} vigas/elementos modelados")
    except Exception as es:
        report.append(f"✗ Nota Estructura de Cubierta: {str(es)}\n{traceback.format_exc()}")

    # -------------------------------------------------------------
    # 10. GENERACIÓN DE LÁMINA / SHEET CON HMO_TITLEBLOCK_v03
    # -------------------------------------------------------------
    try:
        tb_collector = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_TitleBlocks).WhereElementIsElementType()
        tb_type = None
        for tb in tb_collector:
            tb_name = tb.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM).AsString() or ""
            f_name = tb.FamilyName or ""
            if "HMO_TITLEBLOCK" in f_name.upper() or "HMO_TITLEBLOCK" in tb_name.upper() or ("90" in tb_name and "60" in tb_name):
                tb_type = tb
                break

        # Si no está en el proyecto, intentar cargar HMO_TITLEBLOCK_v03.rfa desde el directorio
        if not tb_type and json_path:
            script_dir = os.path.dirname(json_path)
            candidate_paths = [
                os.path.join(script_dir, "HMO_TITLEBLOCK_v03.rfa"),
                os.path.join(script_dir, "00_Antigravity", "HMO_TITLEBLOCK_v03.rfa")
            ]
            for p_cand in candidate_paths:
                if os.path.exists(p_cand):
                    load_success, fam = doc.LoadFamily(p_cand)
                    if load_success and fam:
                        for sym_id in fam.GetFamilySymbolIds():
                            tb_type = doc.GetElement(sym_id)
                            break
                    if tb_type:
                        break

        # Fallback al primer TitleBlock disponible
        if not tb_type and tb_collector.GetElementCount() > 0:
            tb_type = tb_collector.FirstElement()

        if tb_type:
            sheet_num = "ARQ-01"
            # Verificar si ya existe lámina con este número
            existing_sheet = None
            for s in FilteredElementCollector(doc).OfClass(ViewSheet):
                if s.SheetNumber == sheet_num:
                    existing_sheet = s
                    break

            sheet = existing_sheet if existing_sheet else ViewSheet.Create(doc, tb_type.Id)
            sheet.SheetNumber = sheet_num
            sheet.Name = "PLANO PRELIMINAR - PLANTA, FACHADA SUR Y CORTES"

            try:
                sheet.get_Parameter(BuiltInParameter.SHEET_ISSUE_DATE).Set(datetime.now().strftime("%d/%m/%Y"))
                sheet.get_Parameter(BuiltInParameter.SHEET_DESIGNED_BY).Set("ING. ALEJANDRO SÁNCHEZ")
                sheet.get_Parameter(BuiltInParameter.SHEET_DRAWN_BY).Set("HMO BIM CORE")
            except Exception:
                pass

            # Intentar montar vista de planta de nivel 1
            views_collector = FilteredElementCollector(doc).OfClass(ViewPlan)
            floor_plan_view = None
            for vp in views_collector:
                if not vp.IsTemplate and vp.ViewType == ViewType.FloorPlan and ("1" in vp.Name or "NIVEL" in vp.Name.upper() or "PISO" in vp.Name.upper()):
                    floor_plan_view = vp
                    break

            if floor_plan_view and Viewport.CanAddViewToSheet(doc, sheet.Id, floor_plan_view.Id):
                vp_center = XYZ(1.2, 1.2, 0.0)
                Viewport.Create(doc, sheet.Id, floor_plan_view.Id, vp_center)
                report.append("✓ Lámina ARQ-01 generada en Revit con HMO_TITLEBLOCK_v03 y vista montada")
            else:
                report.append("✓ Lámina ARQ-01 generada en Revit con HMO_TITLEBLOCK_v03")
    except Exception as e_sheet:
        report.append(f"✗ Nota Generación de Lámina: {str(e_sheet)}")

    TransactionManager.Instance.TransactionTaskDone()

    return "\n".join(report)

in_path = IN[0] if "IN" in globals() and len(IN) > 0 else None
OUT = run_generator(in_path)
