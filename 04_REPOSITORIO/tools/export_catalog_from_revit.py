# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Extractor de Catálogo de Familias y Tipos de Revit
Ejecutable en Dynamo (nodo Python Script) o en pyRevit / RevitPythonShell.
Lee el documento activo (Template HMO) y genera hmo_template_catalog.json
"""

import clr
import json
import os

clr.AddReference("RevitServices")
from RevitServices.Persistence import DocumentManager

clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import (
    FilteredElementCollector,
    FamilySymbol,
    WallType,
    RoofType,
    FloorType,
    BuiltInCategory
)
try:
    from Autodesk.Revit.DB.Architecture import GutterType
except:
    GutterType = None

doc = DocumentManager.Instance.CurrentDBDocument

def get_type_names(collector, filter_func=None):
    names = []
    for elem in collector:
        try:
            name = elem.Name
            family_name = getattr(elem, "FamilyName", "")
            full_name = f"{family_name}: {name}" if family_name and family_name != name else name
            if filter_func is None or filter_func(full_name):
                if full_name not in names:
                    names.append(full_name)
        except Exception:
            pass
    return sorted(names)

catalog = {}

# 1. Muros
wall_collector = FilteredElementCollector(doc).OfClass(WallType).ToElements()
catalog["WallTypes"] = get_type_names(wall_collector)

# 2. Columnas Estructurales
col_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_StructuralColumns)
    .ToElements()
)
all_cols = get_type_names(col_collector)
catalog["PrimaryColumnTypes"] = all_cols
catalog["SecundaryColumnTypes"] = all_cols

# 3. Armaduras, Joists y Vigas (Structural Framing)
framing_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_StructuralFraming)
    .ToElements()
)
all_framing = get_type_names(framing_collector)
catalog["TrussFramingTypes"] = [f for f in all_framing if any(k in f.upper() for k in ["ARMADURA", "JOIST", "TRUSS", "LH", "DLH"])] or all_framing
catalog["PerimetralFramingTypes"] = [f for f in all_framing if any(k in f.upper() for k in ["VIGA", "W", "POLIN", "C"])] or all_framing

# 4. Cubiertas (Roofs)
roof_collector = FilteredElementCollector(doc).OfClass(RoofType).ToElements()
catalog["RoofTypes"] = get_type_names(roof_collector)

# 5. Pisos (Floors)
floor_collector = FilteredElementCollector(doc).OfClass(FloorType).ToElements()
catalog["FloorTypes"] = get_type_names(floor_collector)

# 6. Puertas, Andenes, Cortinas, KO
door_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_Doors)
    .ToElements()
)
all_doors = get_type_names(door_collector)
catalog["DockTypes"] = [d for d in all_doors if any(k in d.upper() for k in ["DOCK", "ANDEN", "CORTINA", "SECCIONAL"])] or all_doors
catalog["EmergencyDoorTypes"] = [d for d in all_doors if any(k in d.upper() for k in ["EMERGENCIA", "METAL", "SINGLE", "DOOR"])] or all_doors
catalog["RapidCurtainTypes"] = [d for d in all_doors if any(k in d.upper() for k in ["RAMPA", "RAPID", "ENROLLABLE"])] or all_doors
catalog["KOTypes"] = [d for d in all_doors if any(k in d.upper() for k in ["KO", "KNOCK"])] or all_doors

# 7. Ventanas y Louvers
win_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_Windows)
    .ToElements()
)
all_windows = get_type_names(win_collector)
catalog["WindowTypes"] = all_windows
catalog["LouverTypes"] = [w for w in all_windows if "LOUVER" in w.upper()] or all_windows

# 8. Equipamiento Mecánico (Extractores)
mech_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_MechanicalEquipment)
    .ToElements()
)
catalog["ExhaustTypes"] = get_type_names(mech_collector)

# 9. Canalones (Gutters)
if GutterType:
    gutter_collector = FilteredElementCollector(doc).OfClass(GutterType).ToElements()
    catalog["GutterTypes"] = get_type_names(gutter_collector)
else:
    catalog["GutterTypes"] = []

# 10. Bajadas Pluviales (BAP - Specialty Equipment)
spec_collector = (
    FilteredElementCollector(doc)
    .OfClass(FamilySymbol)
    .OfCategory(BuiltInCategory.OST_SpecialityEquipment)
    .ToElements()
)
catalog["BAPTypes"] = get_type_names(spec_collector)

# 11. Grids (Ejes)
try:
    grid_collector = FilteredElementCollector(doc).OfClass(GridType).ToElements()
    catalog["GridTypes"] = get_type_names(grid_collector)
except Exception:
    catalog["GridTypes"] = []

# 12. Viewports (Tipos de Viewport y Ttulos de Vista)
try:
    vp_collector = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Viewports).WhereElementIsElementType().ToElements()
    catalog["ViewportTypes"] = get_type_names(vp_collector)
except Exception:
    catalog["ViewportTypes"] = []

# 13. Secciones (Cortes)
try:
    sec_collector = [vft for vft in FilteredElementCollector(doc).OfClass(ViewFamilyType).ToElements() if vft.ViewFamily == ViewFamily.Section]
    catalog["SectionTypes"] = get_type_names(sec_collector)
except Exception:
    catalog["SectionTypes"] = []

# 14. Elevaciones (Fachadas)
try:
    elev_collector = [vft for vft in FilteredElementCollector(doc).OfClass(ViewFamilyType).ToElements() if vft.ViewFamily == ViewFamily.Elevation]
    catalog["ElevationTypes"] = get_type_names(elev_collector)
except Exception:
    catalog["ElevationTypes"] = []

# 15. Estilos de Línea (Line Styles - excluyendo nativas de Revit) y sus configuraciones
try:
    from Autodesk.Revit.DB import GraphicsStyleType
    cat_lines = doc.Settings.Categories.get_Item(BuiltInCategory.OST_Lines)
    native_styles = {
        "<Thin Lines>", "<Medium Lines>", "<Wide Lines>", "<Invisible lines>",
        "<Overhead>", "<Hidden>", "<Demolished>", "<Beyond>", "<Centerline>",
        "<Axis>", "<Path of Travel>", "<Lines>", "<Sketch>", "<Area Boundary>",
        "<Room Separation>", "<Space Separation>", "<Insulation Batting Lines>",
        "Thin Lines", "Medium Lines", "Wide Lines", "Invisible lines", "Overhead",
        "Hidden", "Demolished", "Beyond", "Centerline", "Axis", "Path of Travel"
    }
    line_styles = []
    line_configs = {}
    if cat_lines and hasattr(cat_lines, "SubCategories"):
        for sc in cat_lines.SubCategories:
            sname = sc.Name
            if (sname.startswith("<") and sname.endswith(">")) or sname in native_styles:
                continue
            line_styles.append(sname)
            try:
                weight = sc.GetLineWeight(GraphicsStyleType.Projection) or 1
                color = f"#{sc.LineColor.Red:02X}{sc.LineColor.Green:02X}{sc.LineColor.Blue:02X}"
                pat_id = sc.GetLinePatternId(GraphicsStyleType.Projection)
                pat_elem = doc.GetElement(pat_id) if pat_id and pat_id.IntegerValue != -1 else None
                pat_name = pat_elem.Name if pat_elem else "Solid"
                line_configs[sname] = {
                    "weight": weight,
                    "color_sheet": color,
                    "pattern": pat_name
                }
            except Exception:
                pass
    catalog["LineStyles"] = sorted(line_styles)
    catalog["LineStyleConfigs"] = line_configs
except Exception:
    catalog["LineStyles"] = []
    catalog["LineStyleConfigs"] = {}

# 16. Regiones de Relleno (Filled Region Types) y sus configuraciones de patrón
try:
    from Autodesk.Revit.DB import FilledRegionType, ElementId
    fr_collector = FilteredElementCollector(doc).OfClass(FilledRegionType).ToElements()
    catalog["FilledRegionTypes"] = get_type_names(fr_collector)
    fr_configs = {}
    for fr in fr_collector:
        try:
            fname = fr.Name
            fg_id = fr.ForegroundPatternId
            fg_elem = doc.GetElement(fg_id) if fg_id != ElementId.InvalidElementId else None
            fg_name = fg_elem.Name if fg_elem else ""
            fg_col = f"#{fr.ForegroundPatternColor.Red:02X}{fr.ForegroundPatternColor.Green:02X}{fr.ForegroundPatternColor.Blue:02X}"
            fr_configs[fname] = {
                "foreground_pattern": fg_name,
                "color_sheet": fg_col,
                "masking": fr.IsMasking
            }
        except Exception:
            pass
    catalog["FilledRegionConfigs"] = fr_configs
except Exception:
    catalog["FilledRegionTypes"] = []
    catalog["FilledRegionConfigs"] = {}

# 17. Textos (Text Note Types - estandarizado 2.50 mm)
try:
    from Autodesk.Revit.DB import TextNoteType
    txt_collector = FilteredElementCollector(doc).OfClass(TextNoteType).ToElements()
    all_texts = get_type_names(txt_collector)
    catalog["TextTypes"] = [t for t in all_texts if "2.5" in t] or all_texts
except Exception:
    catalog["TextTypes"] = []

# Guardar en archivo JSON en el directorio de trabajo
current_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:\\"
output_path = os.path.join(current_dir, "..", "hmo_template_catalog.json")

try:
    with open(output_path, "w") as f:
        json.dump(catalog, f, indent=2)
    OUT = f"Catálogo exportado exitosamente a: {output_path}"
except Exception as e:
    OUT = f"Error al guardar catálogo: {str(e)}"
