# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Mapeador de Parámetros BIM desde JSON (OpenAI) hacia WarehouseModel
Aplica todos los elementos extraídos por el prompt de OpenAI al modelo de datos de Python.
"""

from typing import Dict, Any
from src.models.warehouse_data import WarehouseModel, GridDefinition, LevelDefinition


def apply_ai_extraction_to_warehouse(data: Dict[str, Any], warehouse: WarehouseModel) -> WarehouseModel:
    """
    Toma el diccionario JSON devuelto por OpenAI (o el analizador local) y actualiza
    todos los campos de WarehouseModel: dimensiones, ejes, niveles, muros, cubierta,
    firme, skylights, pluviales y vanos (puertas, andenes, ventanas, extractores).
    """
    if not data or not warehouse:
        return warehouse

    # 1. Dimensiones Generales
    dims = data.get("warehouse_dimensions", {})
    if "width_x" in dims and dims["width_x"] > 0:
        warehouse.width_x = float(dims["width_x"])
    if "length_y" in dims and dims["length_y"] > 0:
        warehouse.length_y = float(dims["length_y"])
    if "clear_height" in dims and dims["clear_height"] > 0:
        warehouse.clear_height = float(dims["clear_height"])

    # 2. Ejes X (1, 2, 3...)
    gx = data.get("grids_x", [])
    if gx and len(gx) >= 2:
        warehouse.custom_grids_x = [
            GridDefinition(name=str(g["name"]), coordinate=float(g.get("cumulative", 0.0)), orientation="X")
            for g in gx
        ]
        warehouse.num_bays_x = len(gx) - 1

    # 3. Ejes Y (A, B, C...)
    gy = data.get("grids_y", [])
    if gy and len(gy) >= 2:
        warehouse.custom_grids_y = [
            GridDefinition(name=str(g["name"]), coordinate=float(g.get("cumulative", 0.0)), orientation="Y")
            for g in gy
        ]
        warehouse.num_bays_y = len(gy) - 1

    # 4. Niveles de Proyecto
    levels = data.get("levels", [])
    if levels:
        warehouse.custom_levels = [
            LevelDefinition(name=str(lev["name"]), elevation=float(lev.get("elevation", 0.0)))
            for lev in levels
        ]

    # 5. Sistema de Muros
    walls = data.get("walls", {})
    if walls:
        if "wall_system" in walls:
            warehouse.wall_system = str(walls["wall_system"])
        if "walls_per_bay" in walls:
            warehouse.walls_per_bay = int(walls["walls_per_bay"])
        if "joint_vertical" in walls:
            warehouse.vertical_joint = float(walls["joint_vertical"])

    # 6. Cubierta
    roof = data.get("roof", {})
    if roof:
        if "shape" in roof:
            warehouse.roof_type_shape = str(roof["shape"])
        if "slope_percent" in roof:
            warehouse.slope_percent = float(roof["slope_percent"])
        if "parapet_height" in roof:
            warehouse.parapet_height = float(roof["parapet_height"])
        if "structural_system" in roof:
            warehouse.roof_structural_system = str(roof["structural_system"])
        if "main_beam_depth" in roof:
            warehouse.main_beam_depth = float(roof["main_beam_depth"])
        if "secondary_beam_depth" in roof:
            warehouse.secondary_beam_depth = float(roof["secondary_beam_depth"])

    # 7. Firme y Terracerías
    floor = data.get("floor", {})
    if floor:
        if "firme_type" in floor:
            warehouse.firme_type = str(floor["firme_type"])
        if "thickness" in floor:
            warehouse.firme_thickness = float(floor["thickness"])

    # 8. Skylights / Iluminación Natural
    sky = data.get("skylights", {})
    if sky:
        if "type" in sky:
            warehouse.skylight_type = str(sky["type"]).lower()
        if "pattern" in sky:
            warehouse.skylight_pattern = str(sky["pattern"])
        if "placement" in sky:
            warehouse.skylight_placement = str(sky["placement"])
        if "percent" in sky:
            warehouse.skylight_percent = float(sky["percent"])
        if "count" in sky:
            warehouse.skylight_count = int(sky["count"])
        if "width" in sky:
            warehouse.skylight_width = float(sky["width"])
        if "length" in sky:
            warehouse.skylight_length = float(sky["length"])
        warehouse.skylights_modeled = True

    # 9. Pluviales (Canalones y Bajantes)
    pluv = data.get("pluvials", {})
    if pluv:
        if "gutter_type" in pluv:
            warehouse.gutter_type = str(pluv["gutter_type"])
        if "bap_type" in pluv:
            warehouse.bap_type = str(pluv["bap_type"])
        if "gutter_depth" in pluv:
            warehouse.gutter_depth = float(pluv["gutter_depth"])

    # 10. Vanos y Fachadas (Docks, Puertas, Ventanas, Louvers, Extractores)
    openings = data.get("openings", {})
    if openings:
        # Andenes (Docks)
        docks = openings.get("docks", {})
        if docks:
            warehouse.dock_count = int(docks.get("count", 0))
            if "type" in docks: warehouse.dock_curtain_type = str(docks["type"])
            if "facade" in docks: warehouse.dock_facade = str(docks["facade"])
            if "spacing" in docks: warehouse.dock_spacing = float(docks["spacing"])

        # Puertas de Emergencia
        em_doors = openings.get("emergency_doors", {})
        if em_doors:
            warehouse.emergency_doors_count = int(em_doors.get("count", 0))
            if "type" in em_doors: warehouse.emergency_door_type = str(em_doors["type"])
            if "facade" in em_doors: warehouse.emergency_door_facade = str(em_doors["facade"])

        # Cortinas Rápidas
        rc = openings.get("rapid_curtains", {})
        if rc:
            warehouse.rapid_curtains_count = int(rc.get("count", 0))
            if "type" in rc: warehouse.rapid_curtain_type = str(rc["type"])
            if "facade" in rc: warehouse.rapid_curtain_facade = str(rc["facade"])

        # Knock-outs
        ko = openings.get("knock_outs", {})
        if ko:
            warehouse.ko_count = int(ko.get("count", 0))
            if "type" in ko: warehouse.ko_type = str(ko["type"])
            if "facade" in ko: warehouse.ko_facade = str(ko["facade"])

        # Ventanas
        win = openings.get("windows", {})
        if win:
            warehouse.window_count = int(win.get("count", 0))
            if "type" in win: warehouse.window_type = str(win["type"])
            if "facade" in win: warehouse.window_facade = str(win["facade"])
            if "sill_height" in win: warehouse.window_sill_height = float(win["sill_height"])

        # Louvers
        louv = openings.get("louvers", {})
        if louv:
            warehouse.louver_count = int(louv.get("count", 0))
            if "type" in louv: warehouse.louver_type = str(louv["type"])
            if "facade" in louv: warehouse.louver_facade = str(louv["facade"])
            if "sill_height" in louv: warehouse.louver_sill_height = float(louv["sill_height"])

        # Extractores
        ex = openings.get("exhausts", {})
        if ex:
            warehouse.exhaust_count = int(ex.get("count", 0))
            if "type" in ex: warehouse.exhaust_type = str(ex["type"])
            if "facade" in ex: warehouse.exhaust_facade = str(ex["facade"])

    # Disparar cálculos internos derivados
    warehouse.calculate_grids()
    return warehouse

