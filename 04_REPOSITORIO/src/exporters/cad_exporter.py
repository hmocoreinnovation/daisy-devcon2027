"""
Módulo de Exportación CAD Profesional (Autodesk DWG / DXF)
Compatible con Autodesk AutoCAD, Civil 3D y Revit.
Genera archivos CAD nativos y fieles a las normas Hermosillo:
- Configuración exacta de Layout1 (ARCH D 36x24 in / 90x60 cm, DWG To PDF, Extents, Center the plot).
- Membrete vectorial con textos confinados sin desbordes.
- Espacio Modelo con capas estándar BIM, bloques de ejes (HMO_GRID_BUBBLE), tags, cotas dobles,
  niveles tipo Revit con codo anticolisión (elbow) y simbología coordinada.
- Soporta láminas:
  * A100: Planta Arquitectónica General
  * A110: Planta de Cubierta
  * A120: Planta de Cimentación
  * A200: Elevaciones Arquitectónicas (Norte, Oeste, Este, Sur + Plano Llave)
  * A300: Secciones Arquitectónicas (Longitudinal y Transversal + Plano Llave)
"""

import math
import os
import subprocess
import tempfile
from typing import Dict, Any, Optional, List, Tuple

import ezdxf
from ezdxf import colors
from ezdxf.enums import TextEntityAlignment

from src.ui.title_block_vector import VECTOR_STROKES, VECTOR_FILLS
from src.ui.revit_symbology import get_active_sheet_symbols

MASTER_REFERENCE_DRAWINGS = [
    ("A100", "A100 - PLANTA ARQUITECTÓNICA", "A100 - ARCHITECTURAL PLAN"),
    ("A110", "A110 - PLANTA DE CUBIERTA", "A110 - ROOF PLAN"),
    ("A200", "A200 - ELEVACIONES ARQUITECTÓNICAS", "A200 - ARCHITECTURAL FACADES"),
    ("A300", "A300 - CORTES ARQUITECTÓNICOS", "A300 - ARCHITECTURAL SECTIONS"),
    ("A600", "A600 - TABLAS DE ESPECIFICACIONES", "A600 - SPECIFICATION SCHEDULES"),
]


def find_accoreconsole() -> Optional[str]:
    """Busca el ejecutable accoreconsole.exe de Autodesk AutoCAD o Civil 3D instalado dinámicamente."""
    # 1. Búsqueda directa en unidades C:, D:, E:, F: en rutas típicas de instalación
    drives = ["D:", "C:", "E:", "F:"]
    years = ["2027", "2026", "2025", "2024", "2023", "2022", "2021", "2020"]
    patterns = [
        r"{drive}\AutoDesk\AutoCAD {year}\accoreconsole.exe",
        r"{drive}\AutoDesk\Civil 3D {year}\accoreconsole.exe",
        r"{drive}\Program Files\Autodesk\AutoCAD {year}\accoreconsole.exe",
        r"{drive}\Program Files\Autodesk\Civil 3D {year}\accoreconsole.exe",
    ]
    for drive in drives:
        for year in years:
            for pat in patterns:
                p = pat.format(drive=drive, year=year)
                if os.path.exists(p):
                    return p

    # 2. Búsqueda dinámica en el Registro de Windows
    try:
        import winreg
        reg_roots = [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]
        for root in reg_roots:
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Autodesk\AutoCAD") as key:
                    num_subkeys = winreg.QueryInfoKey(key)[0]
                    for i in range(num_subkeys):
                        ver_key_name = winreg.EnumKey(key, i)
                        try:
                            with winreg.OpenKey(key, ver_key_name) as ver_key:
                                num_prods = winreg.QueryInfoKey(ver_key)[0]
                                for j in range(num_prods):
                                    prod_name = winreg.EnumKey(ver_key, j)
                                    try:
                                        with winreg.OpenKey(ver_key, prod_name) as prod_key:
                                            loc, _ = winreg.QueryValueEx(prod_key, "Location")
                                            cand = os.path.join(loc, "accoreconsole.exe")
                                            if os.path.exists(cand):
                                                return cand
                                    except Exception:
                                        pass
                        except Exception:
                            pass
            except Exception:
                pass
    except Exception:
        pass

    return None


def convert_dxf_to_native_dwg(dxf_path: str, dwg_path: str) -> bool:
    """Convierte un archivo DXF a un DWG binario nativo mediante Autodesk accoreconsole."""
    accore = find_accoreconsole()
    if not accore:
        return False

    if os.path.exists(dwg_path):
        try:
            os.remove(dwg_path)
        except:
            pass

    temp_scr = os.path.join(tempfile.gettempdir(), f"conv_{os.getpid()}_{hash(dwg_path) & 0xffff}.scr")
    dwg_norm = dwg_path.replace("\\", "/")
    dxf_norm = dxf_path.replace("\\", "/")

    script_content = f"""FILEDIA 0
EXPERT 5
DXFIN "{dxf_norm}"
LWDISPLAY ON
PSLTSCALE 0
LTSCALE 1.0
LAYOUT SET Layout1
ZOOM Extents
SAVEAS 2018 "{dwg_norm}"
QUIT Y
"""
    try:
        with open(temp_scr, "w", encoding="utf-8") as f:
            f.write(script_content)

        cmd = [accore, "/s", temp_scr]
        res = subprocess.run(cmd, capture_output=True, timeout=90)

        if os.path.exists(temp_scr):
            try:
                os.remove(temp_scr)
            except:
                pass

        return os.path.exists(dwg_path) and os.path.getsize(dwg_path) > 1000
    except Exception as e:
        print(f"[CAD Exporter] Error en conversión accoreconsole: {e}")
        if os.path.exists(temp_scr):
            try:
                os.remove(temp_scr)
            except:
                pass
        return False


def meters_to_feet_inches(meters: float) -> str:
    """Convierte metros a formato imperial arquitectónico: FT'-IN\"."""
    total_inches = meters * 39.3700787
    feet = int(total_inches // 12)
    inches = int(round(total_inches % 12))
    if inches == 12:
        feet += 1
        inches = 0
    return f"{feet}' - {inches}\""


def setup_cad_linetypes(doc):
    """Configura tipos de línea estándar CAD optimizados para escala 1:400."""
    linetypes = [
        ("CENTER", "Center ____ _ ____ _ ____ _ ____ _ ____", [3.0, -0.8, 0.8, -0.8]),
        ("DASHED", "Dashed __ __ __ __ __ __ __ __ __ __", [2.4, -0.8]),
        ("DASHDOT", "DashDot __ . __ . __ . __ . __ .", [2.4, -0.8, 0.0, -0.8]),
        ("PHANTOM", "Phantom ______ _ _ ______ _ _ ______", [4.0, -0.8, 0.8, -0.8, 0.8, -0.8]),
    ]
    for name, desc, pattern in linetypes:
        if name not in doc.linetypes:
            doc.linetypes.add(name, pattern=pattern, description=desc)


def setup_cad_blocks(doc):
    """Define todos los bloques CAD oficiales estándar para que se visualicen correctamente en AutoCAD y Revit."""
    # 1. Bloque de Burbuja de Ejes Estructurales (HMO_GRID_BUBBLE)
    if "HMO_GRID_BUBBLE" not in doc.blocks:
        b_gb = doc.blocks.new("HMO_GRID_BUBBLE")
        rg = 1.60
        b_gb.add_circle((0, 0), rg, dxfattribs={"layer": "0"})
        b_gb.add_attdef("TAG", (0, 0), height=1.30, dxfattribs={"layer": "0", "halign": 1, "valign": 2})
        b_gb.add_attdef("NAME", (0, 0), height=1.30, dxfattribs={"layer": "0", "halign": 1, "valign": 2})

    # 2. Bloque Tag de Muro (HMO_TAG_MURO)
    if "HMO_TAG_MURO" not in doc.blocks:
        b_tm = doc.blocks.new("HMO_TAG_MURO")
        hw, hh = 2.20, 0.90
        b_tm.add_lwpolyline([(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh), (-hw, -hh)], dxfattribs={"layer": "0"})
        b_tm.add_attdef("TAG", (0, 0), height=1.00, dxfattribs={"layer": "0", "halign": 1, "valign": 2})

    # 3. Bloque Tag de Firme / Interior (HMO_TAG_FIRME)
    if "HMO_TAG_FIRME" not in doc.blocks:
        b_tf = doc.blocks.new("HMO_TAG_FIRME")
        sf = 1.40
        b_tf.add_lwpolyline([(-sf, 0), (0, sf), (sf, 0), (0, -sf), (-sf, 0)], dxfattribs={"layer": "0"})
        b_tf.add_attdef("TAG", (0, 0), height=0.95, dxfattribs={"layer": "0", "halign": 1, "valign": 2})

    # 4. Bloque Cabezal de Corte (HMO_SEC_HEAD)
    if "HMO_SEC_HEAD" not in doc.blocks:
        b_sh = doc.blocks.new("HMO_SEC_HEAD")
        rs = 1.50
        b_sh.add_circle((0, 0), rs, dxfattribs={"layer": "0"})
        b_sh.add_line((-rs, 0), (rs, 0), dxfattribs={"layer": "0"})
        # Flecha indicadora de dirección
        b_sh.add_lwpolyline([(0, rs), (0.7, rs + 1.2), (-0.7, rs + 1.2), (0, rs)], dxfattribs={"layer": "0"})
        b_sh.add_attdef("DETAIL", (0, 0.65), height=0.90, dxfattribs={"layer": "0", "halign": 1, "valign": 2})
        b_sh.add_attdef("SHEET", (0, -0.65), height=0.70, dxfattribs={"layer": "0", "halign": 1, "valign": 2})

    # 5. Bloque Cabezal de Elevación (HMO_ELEV_MARK)
    if "HMO_ELEV_MARK" not in doc.blocks:
        b_em = doc.blocks.new("HMO_ELEV_MARK")
        re = 1.40
        b_em.add_circle((0, 0), re, dxfattribs={"layer": "0"})
        b_em.add_lwpolyline([(0, -re), (0.6, -re - 1.1), (-0.6, -re - 1.1), (0, -re)], dxfattribs={"layer": "0"})
        b_em.add_attdef("DETAIL", (0, 0.45), height=0.80, dxfattribs={"layer": "0", "halign": 1, "valign": 2})
        b_em.add_attdef("SHEET", (0, -0.45), height=0.65, dxfattribs={"layer": "0", "halign": 1, "valign": 2})

    # 6. Símbolo de Nivel Oficial Revit (HMO_LEVEL_TARGET)
    if "HMO_LEVEL_TARGET" not in doc.blocks:
        b_lt = doc.blocks.new("HMO_LEVEL_TARGET")
        rl = 0.80
        b_lt.add_circle((0, 0), rl, dxfattribs={"layer": "0"})
        b_lt.add_line((-rl * 1.3, 0), (rl * 1.3, 0), dxfattribs={"layer": "0"})
        b_lt.add_line((0, -rl * 1.3), (0, rl * 1.3), dxfattribs={"layer": "0"})
        # Cuadrantes opuestos rellenos
        b_lt.add_solid([(0, 0), (rl, 0), (rl * 0.7071, rl * 0.7071), (0, 0)], dxfattribs={"layer": "0"})
        b_lt.add_solid([(0, 0), (-rl, 0), (-rl * 0.7071, -rl * 0.7071), (0, 0)], dxfattribs={"layer": "0"})

    # 7. Bloques de Columnas Estructurales
    if "HMO_COL_RECT" not in doc.blocks:
        b_cr = doc.blocks.new("HMO_COL_RECT")
        b_cr.add_lwpolyline([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5), (-0.5, -0.5)], dxfattribs={"layer": "0"})

    if "HMO_COL_IPR" not in doc.blocks:
        b_ipr = doc.blocks.new("HMO_COL_IPR")
        # Perfil IPR con patines y alma
        bf = 0.50
        tf = 0.08
        d = 0.50
        tw = 0.05
        pts_ipr = [
            (-bf/2, -d/2), (bf/2, -d/2), (bf/2, -d/2 + tf), (tw/2, -d/2 + tf),
            (tw/2, d/2 - tf), (bf/2, d/2 - tf), (bf/2, d/2), (-bf/2, d/2),
            (-bf/2, d/2 - tf), (-tw/2, d/2 - tf), (-tw/2, -d/2 + tf), (-bf/2, -d/2 + tf),
            (-bf/2, -d/2)
        ]
        b_ipr.add_lwpolyline(pts_ipr, dxfattribs={"layer": "0"})


def _get_dim(s: str, default: float) -> float:
    """Extrae dimensión en metros de un nombre de elemento tipo HSS_0.50m."""
    try:
        parts = str(s).split("_")
        for p in parts:
            if "m" in p:
                return float(p.replace("m", "").strip())
    except:
        pass
    return default


def export_warehouse_to_cad(warehouse, filepath: str, sheet_info: Optional[Dict[str, Any]] = None) -> str:
    """
    Exporta el diseño paramétrico de la nave industrial a un archivo CAD (DXF o DWG binario nativo)
    compatible con Autodesk AutoCAD, Civil 3D y Revit.
    Configura fielmente el Layout1:
    - Page Setup: DWG To PDF.pc3, ARCH D (36.00 x 24.00 Inches), Extents, Center the plot, 1 in = 0.0254 unit.
    - Membrete y retícula con textos 100% contenidos sin desbordes.
    - Espacio Modelo con capas estándar BIM, bloques de ejes, tags, cotas dobles y niveles con codo anticolisión.
    """
    doc = ezdxf.new("R2018", setup=True)
    setup_cad_linetypes(doc)
    setup_cad_blocks(doc)
    # Configuración de estilos de texto estándar Arial para máxima legibilidad sin desbordes
    try:
        std_style = doc.styles.get("Standard")
        std_style.dxf.font = "Arial.ttf"
    except Exception:
        pass


    msp = doc.modelspace()

    # Variables de encabezado para visualización fiel de tipos de línea y calidades en AutoCAD
    try:
        doc.header['$LWDISPLAY'] = 1     # Activa visualización de espesor de línea en pantalla
        doc.header['$PSLTSCALE'] = 0     # Permite que la escala de tipos de línea en espacio modelo rija en viewport
        doc.header['$LTSCALE'] = 1.0     # Escala base estándar 1.0
    except Exception:
        pass

    # Definición de Capas Estándar CAD con Calidad de Línea (Lineweight en 1/100 mm)
    # y Colores Reglamentarios Hermosillo / Revit
    layers = [
        ("A-GRID", 1, "DASHDOT", 18),                    # Ejes arquitectónicos: Color 1 (Rojo), 0.18 mm
        ("S-GRID", 1, "DASHDOT", 18),                    # Ejes estructurales: Color 1 (Rojo), 0.18 mm
        ("A-GRID-BUBBLE", colors.WHITE, "CONTINUOUS", 25),# Burbujas de eje: Color Blanco, 0.25 mm
        ("S-GRID-BUBBLE", colors.WHITE, "CONTINUOUS", 25),
        ("A-WALL", colors.WHITE, "CONTINUOUS", 35),       # Terreno y muros en vista: 0.35 mm
        ("A-WALL-EXTR", colors.WHITE, "CONTINUOUS", 50),
        ("A-WALL-BACK", 8, "CONTINUOUS", 15),             # Muros en elevación y fondo: Color 8, 0.15 mm
        ("S-ROOF-PURL", 8, "CONTINUOUS", 18),             # Largueros / Polines C de cubierta: Color 4 (Cian), 0.18 mm
        ("S-ROOF-DECK", colors.WHITE, "CONTINUOUS", 25),  # Lámina de cubierta KR-18: 0.25 mm
  # Silueta cortada y pretiles: 0.50 mm (Calidad gruesa)
        ("A-WALL-JOINTS", 8, "CONTINUOUS", 15),           # Juntas de modulación tilt-up: Color 8 (Gris), 0.15 mm
        ("S-COLS", 3, "CONTINUOUS", 35),                  # Columnas estructurales: Color 3 (Verde), 0.35 mm
        ("S-COLS-SEC", 3, "CONTINUOUS", 25),              # Columnas secundarias: 0.25 mm
        ("S-SLAB", 8, "CONTINUOUS", 25),                  # Firme de concreto y terracería: 0.25 mm
        ("S-ROOF", colors.WHITE, "CONTINUOUS", 35),       # Armaduras y cuerdas de cubierta: 0.35 mm
        ("S-FOUND", 8, "DASHED", 25),                     # Cimentación (zapatas y pedestales): Color 8, 0.25 mm
        ("A-DOOR", colors.WHITE, "CONTINUOUS", 25),       # Puertas y cortinas: 0.25 mm
        ("A-ROOF-RIDGE", 8, "DASHED", 18),                # Cumbrera: 0.18 mm
        ("A-ROOF-KR18", 8, "CONTINUOUS", 15),             # Nervaduras KR-18: 0.15 mm
        ("A-ROOF-SLOP", colors.WHITE, "CONTINUOUS", 18),  # Flechas de pendiente: 0.18 mm
        ("A-ROOF-SKYL", colors.WHITE, "CONTINUOUS", 20),  # Domos: 0.20 mm
        ("A-ROOF-GUTR", colors.WHITE, "CONTINUOUS", 30),  # Canalón pluvial: 0.30 mm
        ("A-ROOF-BAP", colors.WHITE, "CONTINUOUS", 25),   # Bajantes pluviales: 0.25 mm
        ("A-DIMS", 8, "CONTINUOUS", 18),                  # Cotas: Color 8 (Gris), 0.18 mm
        ("A-ANNO", colors.WHITE, "CONTINUOUS", 20),
        ("A-ANNO-TAGS", colors.WHITE, "CONTINUOUS", 18),  # Tags de vanos y muros: 0.18 mm
        ("A-ANNO-SECT", 4, "DASHDOT", 35),                # Líneas de sección: Color 4 (Cyan), 0.35 mm
        ("A-ANNO-ELEV", 4, "CONTINUOUS", 25),
        ("A-ANNO-DIMS", 8, "DASHED", 18),                 # Niveles arquitectónicos: Color 8 (Gris), 0.18 mm
        ("A-ANNO-TEXT", colors.WHITE, "CONTINUOUS", 20),  # Textos generales y niveles: 0.20 mm
        ("A-ANNO-TITL", colors.WHITE, "CONTINUOUS", 35),  # Rótulos de vista: 0.35 mm
        ("A-BORD", colors.WHITE, "CONTINUOUS", 50),       # Margen exterior plano Arch D: 0.50 mm
        ("A-TTLB", colors.WHITE, "CONTINUOUS", 25),       # Cuadro de datos: 0.25 mm
        ("A-NOTE", colors.WHITE, "CONTINUOUS", 18),       # Notas generales: 0.18 mm
        ("A-TABL", colors.WHITE, "CONTINUOUS", 25),                  # Tablas laterales: Color 4 (Cyan), 0.18 mm
        ("A-WALL-PATT", 254, "CONTINUOUS", 13),           # Patrones de muro: 0.13 mm
        ("G-ANNO", 8, "CONTINUOUS", 18),
        ("G-ANNO-NPLT", 8, "CONTINUOUS", 18),
        ("Defpoints", 8, "CONTINUOUS", 0),
        ("VIEWPORT", colors.WHITE, "CONTINUOUS", 25),
    ]
    for name, col, ltype, lweight in layers:
        if name not in doc.layers:
            layer = doc.layers.add(name)
            layer.color = col
            if ltype != "CONTINUOUS" and ltype in doc.linetypes:
                layer.linetype = ltype
            layer.dxf.lineweight = lweight

    w = float(warehouse.width_x)
    l = float(warehouse.length_y)

    info = sheet_info or {}
    s_num = str(info.get("sheet_number") or info.get("sheet_type") or "A100").strip().upper()
    s_type = str(info.get("sheet_type") or s_num).strip().upper()
    s_title_in = str(info.get("sheet_title") or info.get("sheet_name") or "").strip().upper()

    is_a110 = ("110" in s_type or "110" in s_num or "ROOF" in s_title_in or "CUBIERTA" in s_title_in)
    is_a200 = ("200" in s_type or "200" in s_num or "FACADE" in s_title_in or "ELEVACI" in s_title_in or "FACHADA" in s_title_in)
    is_a300 = ("300" in s_type or "300" in s_num or "SECTI" in s_title_in or "CORTE" in s_title_in or "SECCI" in s_title_in)
    is_a120 = ("120" in s_type or "120" in s_num or "FOUND" in s_title_in or "CIMENTA" in s_title_in)
    is_a600 = ("600" in s_type or "600" in s_num or "SPEC" in s_title_in or "TABLA" in s_title_in)
    is_a100 = (not is_a110 and not is_a200 and not is_a300 and not is_a120 and not is_a600)
    is_roof_plan = is_a110
    is_planar = (is_a100 or is_a110 or is_a120)

    scale_denom = 400.0
    if sheet_info and "scale_str" in sheet_info:
        try:
            parts = str(sheet_info["scale_str"]).split(":")
            if len(parts) == 2:
                scale_denom = float(parts[1])
        except:
            scale_denom = 400.0
    elif sheet_info and "scale_denom" in sheet_info:
        try:
            scale_denom = float(sheet_info["scale_denom"])
        except:
            scale_denom = 400.0

    # Función auxiliar para tags con flecha de líder
    def add_tag_with_leader(target_pt, anchor_pt, tag_text, block_name="HMO_TAG_MURO", hw=2.20, hh=0.90, push_dir=(0.0, -1.0)):
        ax, ay = anchor_pt
        tx, ty = target_pt
        dx = push_dir[0]
        dy = push_dir[1]
        if dx != 0:
            border_pt = (ax - dx * hw, ay)
        else:
            border_pt = (ax, ay - dy * hh)

        msp.add_line(target_pt, border_pt, dxfattribs={"layer": "A-ANNO-TAGS"})
        arr_len = 0.50
        angle = math.atan2(ty - border_pt[1], tx - border_pt[0])
        a1 = angle + math.radians(160)
        a2 = angle - math.radians(160)
        p1 = (tx + arr_len * math.cos(a1), ty + arr_len * math.sin(a1))
        p2 = (tx + arr_len * math.cos(a2), ty + arr_len * math.sin(a2))
        msp.add_lwpolyline([p1, target_pt, p2], dxfattribs={"layer": "A-ANNO-TAGS"})

        ins = msp.add_blockref(block_name, (ax, ay), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins.add_auto_attribs({"TAG": tag_text})

    # =========================================================================
    # 1. MODELSPACE POR TIPO DE LÁMINA
    # =========================================================================

    if is_a110:
        # =====================================================================
        # MODELSPACE: PLANTA DE CUBIERTA A110 (ROOF PLAN)
        # =====================================================================
        # Ejes estructurales (A-GRID)
        grids = warehouse.calculate_grids()
        grids_x = grids["Grids_X"]
        grids_y = grids["Grids_Y"]
        ext_top = 24.8
        ext_left = 24.8
        ext_bottom = 1.8
        ext_right = 1.8

        for g in grids_x:
            x = float(g.coordinate)
            msp.add_line((x, -ext_bottom), (x, l + ext_top), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (x, l + ext_top), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        for g in grids_y:
            y = float(g.coordinate)
            msp.add_line((-ext_left, y), (w + ext_right, y), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (-ext_left, y), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        # Cotas dobles
        tick_len = 0.50
        y_dim_bay = l + 12.8
        y_dim_tot = l + 18.0
        if len(grids_x) > 1:
            x_first = grids_x[0].coordinate
            x_last = grids_x[-1].coordinate
            msp.add_line((x_first, y_dim_bay), (x_last, y_dim_bay), dxfattribs={"layer": "A-DIMS"})
            for i in range(len(grids_x) - 1):
                xa = grids_x[i].coordinate
                xb = grids_x[i + 1].coordinate
                msp.add_line((xa - tick_len, y_dim_bay - tick_len), (xa + tick_len, y_dim_bay + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xb - tick_len, y_dim_bay - tick_len), (xb + tick_len, y_dim_bay + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xa, l), (xa, y_dim_bay + 0.8), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xb, l), (xb, y_dim_bay + 0.8), dxfattribs={"layer": "A-DIMS"})
                dist_m = abs(xb - xa)
                mid_x = (xa + xb) / 2.0
                msp.add_text(f"{dist_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.85}).set_placement(
                    (mid_x, y_dim_bay + 0.45), align=TextEntityAlignment.BOTTOM_CENTER
                )
                msp.add_text(meters_to_feet_inches(dist_m), dxfattribs={"layer": "A-DIMS", "height": 0.70}).set_placement(
                    (mid_x, y_dim_bay - 0.40), align=TextEntityAlignment.TOP_CENTER
                )
            msp.add_line((x_first, y_dim_tot), (x_last, y_dim_tot), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_first - tick_len, y_dim_tot - tick_len), (x_first + tick_len, y_dim_tot + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_last - tick_len, y_dim_tot - tick_len), (x_last + tick_len, y_dim_tot + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_first, l), (x_first, y_dim_tot + 0.8), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_last, l), (x_last, y_dim_tot + 0.8), dxfattribs={"layer": "A-DIMS"})
            tot_w = abs(x_last - x_first)
            msp.add_text(f"{tot_w:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.95}).set_placement(
                (w / 2.0, y_dim_tot + 0.45), align=TextEntityAlignment.BOTTOM_CENTER
            )
            msp.add_text(meters_to_feet_inches(tot_w), dxfattribs={"layer": "A-DIMS", "height": 0.75}).set_placement(
                (w / 2.0, y_dim_tot - 0.40), align=TextEntityAlignment.TOP_CENTER
            )

        # Cotas en Y (Oeste)
        x_dim_bay = -12.8
        x_dim_tot = -18.0
        if len(grids_y) > 1:
            y_first = grids_y[0].coordinate
            y_last = grids_y[-1].coordinate
            msp.add_line((x_dim_bay, y_first), (x_dim_bay, y_last), dxfattribs={"layer": "A-DIMS"})
            for i in range(len(grids_y) - 1):
                ya = grids_y[i].coordinate
                yb = grids_y[i + 1].coordinate
                msp.add_line((x_dim_bay - tick_len, ya - tick_len), (x_dim_bay + tick_len, ya + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((x_dim_bay - tick_len, yb - tick_len), (x_dim_bay + tick_len, yb + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((0, ya), (x_dim_bay - 0.8, ya), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((0, yb), (x_dim_bay - 0.8, yb), dxfattribs={"layer": "A-DIMS"})
                dist_m = abs(yb - ya)
                mid_y = (ya + yb) / 2.0
                t1 = msp.add_text(f"{dist_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.85, "rotation": 90.0})
                t1.set_placement((x_dim_bay - 0.45, mid_y), align=TextEntityAlignment.BOTTOM_CENTER)
                t2 = msp.add_text(meters_to_feet_inches(dist_m), dxfattribs={"layer": "A-DIMS", "height": 0.70, "rotation": 90.0})
                t2.set_placement((x_dim_bay + 0.40, mid_y), align=TextEntityAlignment.TOP_CENTER)
            msp.add_line((x_dim_tot, y_first), (x_dim_tot, y_last), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_dim_tot - tick_len, y_first - tick_len), (x_dim_tot + tick_len, y_first + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_dim_tot - tick_len, y_last - tick_len), (x_dim_tot + tick_len, y_last + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((0, y_first), (x_dim_tot - 0.8, y_first), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((0, y_last), (x_dim_tot - 0.8, y_last), dxfattribs={"layer": "A-DIMS"})
            tot_l = abs(y_last - y_first)
            t_tot1 = msp.add_text(f"{tot_l:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.95, "rotation": 90.0})
            t_tot1.set_placement((x_dim_tot - 0.45, l / 2.0), align=TextEntityAlignment.BOTTOM_CENTER)
            t_tot2 = msp.add_text(meters_to_feet_inches(tot_l), dxfattribs={"layer": "A-DIMS", "height": 0.75, "rotation": 90.0})
            t_tot2.set_placement((x_dim_tot + 0.40, l / 2.0), align=TextEntityAlignment.TOP_CENTER)

        # Contorno exterior del pretil de cubierta
        pretil_th = 0.30
        msp.add_lwpolyline([(0, 0), (w, 0), (w, l), (0, l), (0, 0)], dxfattribs={"layer": "A-WALL-EXTR"})
        msp.add_lwpolyline([(pretil_th, pretil_th), (w - pretil_th, pretil_th), (w - pretil_th, l - pretil_th), (pretil_th, l - pretil_th), (pretil_th, pretil_th)], dxfattribs={"layer": "A-WALL-EXTR"})

        # Cumbrera central (Ridge)
        ridge_y = l / 2.0
        msp.add_line((pretil_th, ridge_y), (w - pretil_th, ridge_y), dxfattribs={"layer": "A-ROOF-RIDGE"})

        # Nervaduras KR-18 interrumpiéndose limpiamente en domos
        skylights = warehouse.calculate_skylights()
        step_kr18 = 0.61
        cur_x = pretil_th + step_kr18
        while cur_x < (w - pretil_th):
            blocked = []
            for sky in skylights:
                sx = float(sky["x"])
                sy = float(sky["y"])
                sw = float(sky.get("width", 1.50))
                sl = float(sky.get("length", 12.00))
                if (sx - sw / 2.0 - 0.10) <= cur_x <= (sx + sw / 2.0 + 0.10):
                    blocked.append((max(pretil_th, sy - sl / 2.0), min(l - pretil_th, sy + sl / 2.0)))
            if not blocked:
                msp.add_line((cur_x, pretil_th), (cur_x, l - pretil_th), dxfattribs={"layer": "A-ROOF-KR18"})
            else:
                blocked.sort(key=lambda item: item[0])
                prev_y = pretil_th
                for b_start, b_end in blocked:
                    if b_start > prev_y:
                        msp.add_line((cur_x, prev_y), (cur_x, b_start), dxfattribs={"layer": "A-ROOF-KR18"})
                    prev_y = max(prev_y, b_end)
                if prev_y < (l - pretil_th):
                    msp.add_line((cur_x, prev_y), (cur_x, l - pretil_th), dxfattribs={"layer": "A-ROOF-KR18"})
            cur_x += step_kr18

        # Domos / Domos translúcidos (Skylights) con cotas
        for sky in skylights:
            sx = float(sky["x"])
            sy = float(sky["y"])
            sw = float(sky.get("width", 1.50))
            sl = float(sky.get("length", 12.00))
            pts_sky = [(sx - sw/2, sy - sl/2), (sx + sw/2, sy - sl/2), (sx + sw/2, sy + sl/2), (sx - sw/2, sy + sl/2), (sx - sw/2, sy - sl/2)]
            msp.add_lwpolyline(pts_sky, dxfattribs={"layer": "A-ROOF-SKYL"})
            pts_inner = [(sx - sw/2 + 0.12, sy - sl/2 + 0.12), (sx + sw/2 - 0.12, sy - sl/2 + 0.12), (sx + sw/2 - 0.12, sy + sl/2 - 0.12), (sx - sw/2 + 0.12, sy + sl/2 - 0.12), (sx - sw/2 + 0.12, sy - sl/2 + 0.12)]
            msp.add_lwpolyline(pts_inner, dxfattribs={"layer": "A-ROOF-SKYL"})

        for sky in skylights:
            sx0 = float(sky["x"])
            sy0 = float(sky["y"])
            ins_sky = msp.add_blockref("HMO_TAG_MURO", (sx0, sy0), dxfattribs={"layer": "A-ANNO-TAGS", "xscale": 0.70, "yscale": 0.70})
            ins_sky.add_auto_attribs({"TAG": "SKY-01"})

        # Canalones perimetrales (Gutters) y Bajadas pluviales (BAP)
        gut_w = 0.50
        msp.add_lwpolyline([(pretil_th, pretil_th), (w - pretil_th, pretil_th), (w - pretil_th, pretil_th + gut_w), (pretil_th, pretil_th + gut_w), (pretil_th, pretil_th)], dxfattribs={"layer": "A-ROOF-GUTR"})
        msp.add_lwpolyline([(pretil_th, l - pretil_th - gut_w), (w - pretil_th, l - pretil_th - gut_w), (w - pretil_th, l - pretil_th), (pretil_th, l - pretil_th), (pretil_th, l - pretil_th - gut_w)], dxfattribs={"layer": "A-ROOF-GUTR"})

        baps = warehouse.calculate_pluvial_system().get("downspouts", [])
        for idx_bp, bp in enumerate(baps):
            bx = float(bp["x"])
            by = float(bp["y"])
            r_bap = 0.35
            msp.add_circle((bx, by), r_bap, dxfattribs={"layer": "A-ROOF-BAP"})
            msp.add_line((bx - r_bap, by), (bx + r_bap, by), dxfattribs={"layer": "A-ROOF-BAP"})
            msp.add_line((bx, by - r_bap), (bx, by + r_bap), dxfattribs={"layer": "A-ROOF-BAP"})
            tag_bp_y = by - 2.8 if by < (l / 2.0) else by + 2.8
            p_bap_border = (bx, by - r_bap) if by < (l / 2.0) else (bx, by + r_bap)
            p_bap_anchor = (bx, tag_bp_y)
            msp.add_line(p_bap_border, (bx, tag_bp_y + (0.9 if by < (l / 2.0) else -0.9)), dxfattribs={"layer": "A-ANNO-TAGS"})
            ins_bp = msp.add_blockref("HMO_TAG_MURO", p_bap_anchor, dxfattribs={"layer": "A-ANNO-TAGS", "xscale": 0.85, "yscale": 0.85})
            ins_bp.add_auto_attribs({"TAG": "BP-01"})

        # Pendientes de Cubierta (Slope) - Símbolo oficial
        slope_val = getattr(warehouse, 'slope_percent', 2.0)
        slope_txt = f"PENDIENTE {slope_val:.1f}%"
        arrow_xs = [w * 0.35, w * 0.70] if w >= 40.0 else [w * 0.50]
        sl_len = 4.5
        ah_sz = 1.2
        for ax in arrow_xs:
            yn_start = ridge_y + 1.5
            yn_end = yn_start + sl_len
            msp.add_line((ax, yn_start), (ax, yn_end), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax, yn_end), (ax - 0.45, yn_end - ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax, yn_end), (ax + 0.45, yn_end - ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax - 0.45, yn_end - ah_sz), (ax + 0.45, yn_end - ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_text(slope_txt, dxfattribs={"layer": "A-ROOF-SLOP", "height": 0.75}).set_placement(
                (ax + 0.80, yn_start + sl_len * 0.55), align=TextEntityAlignment.BOTTOM_LEFT
            )

            ys_start = ridge_y - 1.5
            ys_end = ys_start - sl_len
            msp.add_line((ax, ys_start), (ax, ys_end), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax, ys_end), (ax - 0.45, ys_end + ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax, ys_end), (ax + 0.45, ys_end + ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_line((ax - 0.45, ys_end + ah_sz), (ax + 0.45, ys_end + ah_sz), dxfattribs={"layer": "A-ROOF-SLOP"})
            msp.add_text(slope_txt, dxfattribs={"layer": "A-ROOF-SLOP", "height": 0.75}).set_placement(
                (ax + 0.80, ys_start - sl_len * 0.55), align=TextEntityAlignment.BOTTOM_LEFT
            )

        # Tags de Cubierta
        ins_r1 = msp.add_blockref("HMO_TAG_MURO", (w * 0.48, ridge_y + 3.2), dxfattribs={"layer": "A-ANNO-TAGS", "xscale": 0.80, "yscale": 0.80})
        ins_r1.add_auto_attribs({"TAG": "R-01"})
        ins_r2 = msp.add_blockref("HMO_TAG_MURO", (w * 0.48, ridge_y - 3.2), dxfattribs={"layer": "A-ANNO-TAGS", "xscale": 0.80, "yscale": 0.80})
        ins_r2.add_auto_attribs({"TAG": "R-01"})
        add_tag_with_leader((w * 0.12, l - 0.50), (w * 0.12, l + 3.8), "CP-01", block_name="HMO_TAG_MURO", push_dir=(0.0, 1.0))
        add_tag_with_leader((w * 0.12, 0.50), (w * 0.12, -3.8), "CP-01", block_name="HMO_TAG_MURO", push_dir=(0.0, -1.0))

        # Símbolos de corte
        y_cut1 = l * 0.50
        p_head1 = (-6.4, y_cut1)
        p_tail1 = (w + 8.8, y_cut1)
        msp.add_line(p_head1, p_tail1, dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHED"})
        ins_c1 = msp.add_blockref("HMO_SEC_HEAD", p_head1, dxfattribs={"layer": "A-ANNO-SECT", "rotation": 0.0})
        ins_c1.add_auto_attribs({"DETAIL": "1", "SHEET": "A300"})
        msp.add_line((p_tail1[0], p_tail1[1] - 1.4), (p_tail1[0], p_tail1[1] + 1.4), dxfattribs={"layer": "A-ANNO-SECT"})

        x_cut2 = w * 0.50 + 1.2
        p_head2 = (x_cut2, l + 6.4)
        p_tail2 = (x_cut2, -9.6)
        msp.add_line(p_head2, p_tail2, dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHED"})
        ins_c2 = msp.add_blockref("HMO_SEC_HEAD", p_head2, dxfattribs={"layer": "A-ANNO-SECT", "rotation": -90.0})
        ins_c2.add_auto_attribs({"DETAIL": "2", "SHEET": "A300"})
        msp.add_line((p_tail2[0] - 1.4, p_tail2[1]), (p_tail2[0] + 1.4, p_tail2[1]), dxfattribs={"layer": "A-ANNO-SECT"})

    elif is_a120:
        # =====================================================================
        # MODELSPACE: PLANTA DE CIMENTACIÓN A120 (FOUNDATION PLAN)
        # =====================================================================
        grids = warehouse.calculate_grids()
        grids_x = grids["Grids_X"]
        grids_y = grids["Grids_Y"]
        ext_top = 24.8
        ext_left = 24.8

        for g in grids_x:
            x = float(g.coordinate)
            msp.add_line((x, -1.8), (x, l + ext_top), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (x, l + ext_top), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        for g in grids_y:
            y = float(g.coordinate)
            msp.add_line((-ext_left, y), (w + 1.8, y), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (-ext_left, y), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        zc_w = 1.20
        msp.add_lwpolyline([(-zc_w/2, -zc_w/2), (w + zc_w/2, -zc_w/2), (w + zc_w/2, l + zc_w/2), (-zc_w/2, l + zc_w/2), (-zc_w/2, -zc_w/2)], dxfattribs={"layer": "S-FOUND"})
        cols_found = warehouse.calculate_columns()
        for col in cols_found:
            cx_c = float(col["x"])
            cy_c = float(col["y"])
            zw = 2.50
            msp.add_lwpolyline([(cx_c - zw/2, cy_c - zw/2), (cx_c + zw/2, cy_c - zw/2), (cx_c + zw/2, cy_c + zw/2), (cx_c - zw/2, cy_c + zw/2), (cx_c - zw/2, cy_c - zw/2)], dxfattribs={"layer": "S-FOUND"})
            dw = 0.80
            msp.add_lwpolyline([(cx_c - dw/2, cy_c - dw/2), (cx_c + dw/2, cy_c - dw/2), (cx_c + dw/2, cy_c + dw/2), (cx_c - dw/2, cy_c + dw/2), (cx_c - dw/2, cy_c - dw/2)], dxfattribs={"layer": "S-COLS"})
            ins_tag_z = msp.add_blockref("HMO_TAG_MURO", (cx_c + 1.8, cy_c + 1.8), dxfattribs={"layer": "A-ANNO-TAGS"})
            ins_tag_z.add_auto_attribs({"TAG": "Z-01"})

    elif is_a200:
        # =====================================================================
        # MODELSPACE: ELEVACIONES ARQUITECTÓNICAS A200 (ARCHITECTURAL FACADES)
        # =====================================================================
        # Centrado horizontal en x = 0.0 para escala y visualización idéntica a la App
        h_eaves = getattr(warehouse, "clear_height", 10.0)
        slope = getattr(warehouse, "slope_percent", 5.0) / 100.0
        h_ridge = h_eaves + (min(w, l) / 2.0) * slope
        h_parapet = getattr(warehouse, "parapet_height", 1.20)
        h_tot_long = h_eaves + h_parapet
        h_tot_gable = h_ridge + h_parapet

        y_step = 50.0  # Espaciado vertical óptimo para escala 1:400 en ARCH D
        y_norte = y_step * 3.0
        y_oeste = y_step * 2.0
        y_este = y_step * 1.0
        y_sur = 0.0

        pieces = max(1, getattr(warehouse, 'walls_per_bay', 2))
        is_tu = "tilt" in str(getattr(warehouse, 'wall_system', 'tilt')).lower()
        tu_off = float(getattr(warehouse, 'front_grid_offset', 0.0) or 0.0) if is_tu else 0.0
        openings_list = getattr(warehouse, 'openings', [])

        def draw_facade_view(view_idx, sheet_no, title_es, title_en, y_base, length_m, is_long_side, grid_key, facade_name):
            half_len = length_m / 2.0
            h_top_wall = h_tot_long if is_long_side else h_tot_gable

            # A) Línea de Terreno Natural limpia y continua
            msp.add_line((-half_len - 8.0, y_base), (half_len + 12.0, y_base), dxfattribs={"layer": "A-WALL"})

            # B) Silueta perimetral de muros y achurado sólido (TrueColor #CBD5E1 idéntico al PDF)
            if is_long_side:
                pts_wall = [(-half_len, y_base), (half_len, y_base), (half_len, y_base + h_top_wall), (-half_len, y_base + h_top_wall)]
                msp.add_lwpolyline(pts_wall + [(-half_len, y_base)], dxfattribs={"layer": "A-WALL-EXTR"})
                try:
                    hatch_wall = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT", "true_color": 0xCBD5E1})
                    hatch_wall.paths.add_polyline_path(pts_wall, is_closed=True)
                except Exception:
                    pass

                # Remate superior de pretil (Cap Flashing con espesor real 0.15m)
                cap_h = 0.15
                cap_poly = [(-half_len, y_base + h_top_wall - cap_h), (half_len, y_base + h_top_wall - cap_h), (half_len, y_base + h_top_wall), (-half_len, y_base + h_top_wall), (-half_len, y_base + h_top_wall - cap_h)]
                msp.add_lwpolyline(cap_poly, dxfattribs={"layer": "A-WALL-EXTR"})
                try:
                    h_cap = msp.add_hatch(dxfattribs={"layer": "A-WALL-EXTR", "true_color": 0x334155})
                    h_cap.paths.add_polyline_path(cap_poly[:-1], is_closed=True)
                except Exception:
                    pass

                # Canalón Pluvial continuo en Alero (Gutter con espesor real 0.35m y color marino)
                gut_depth = 0.35
                gut_top = y_base + h_eaves
                gut_bot = gut_top - gut_depth
                gut_poly = [(-half_len, gut_bot), (half_len, gut_bot), (half_len, gut_top), (-half_len, gut_top), (-half_len, gut_bot)]
                msp.add_lwpolyline(gut_poly, dxfattribs={"layer": "A-ROOF-GUTR"})
                try:
                    h_gut = msp.add_hatch(dxfattribs={"layer": "A-ROOF-GUTR", "true_color": 0x254467})
                    h_gut.paths.add_polyline_path(gut_poly[:-1], is_closed=True)
                except Exception:
                    pass
                msp.add_line((-half_len, gut_top + 0.05), (half_len, gut_top + 0.05), dxfattribs={"layer": "A-ROOF-GUTR"})

                # Líneas de referencia horizontales punteadas de niveles estructurales a través de la fachada
                msp.add_line((-half_len, y_base + h_eaves), (half_len, y_base + h_eaves), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
                msp.add_line((-half_len, y_base + h_eaves + 0.30), (half_len, y_base + h_eaves + 0.30), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
                msp.add_line((-half_len, y_base - 1.20), (half_len, y_base - 1.20), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
            else:
                # Pretil escalonado por panel idéntico a la App (SheetView & FacadesQuadView)
                f_grids_y = warehouse.calculate_grids().get("Grids_Y", [])
                panel_steps = []
                if len(f_grids_y) > 1:
                    for j in range(len(f_grids_y) - 1):
                        ya = f_grids_y[j].coordinate
                        yb = f_grids_y[j + 1].coordinate
                        step_p = (yb - ya) / float(pieces)
                        for p in range(pieces):
                            p_ya = ya + p * step_p
                            p_yb = ya + (p + 1) * step_p
                            xa_scr = p_ya - half_len
                            xb_scr = p_yb - half_len
                            x_crit = min(abs(xa_scr), abs(xb_scr))
                            z_roof_crit = h_ridge - (x_crit / half_len) * (half_len * slope)
                            z_top_p = z_roof_crit + h_parapet
                            panel_steps.append((xa_scr, xb_scr, z_top_p))
                else:
                    panel_steps = [(-half_len, half_len, h_top_wall)]

                stepped_pts = [(-half_len, y_base), (half_len, y_base)]
                for xa_scr, xb_scr, z_top_p in reversed(panel_steps):
                    stepped_pts.append((xb_scr, y_base + z_top_p))
                    stepped_pts.append((xa_scr, y_base + z_top_p))

                msp.add_lwpolyline(stepped_pts + [(-half_len, y_base)], dxfattribs={"layer": "A-WALL-EXTR"})
                try:
                    hatch_gable = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT", "true_color": 0xCBD5E1})
                    hatch_gable.paths.add_polyline_path(stepped_pts, is_closed=True)
                except Exception:
                    pass

                # Líneas de referencia horizontales punteadas en testeros
                msp.add_line((-half_len, y_base + h_eaves), (half_len, y_base + h_eaves), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
                msp.add_line((-half_len, y_base + h_ridge), (half_len, y_base + h_ridge), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
                msp.add_line((-half_len, y_base - 1.20), (half_len, y_base - 1.20), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})

            # C) Despiece y modulación de paneles verticales
            f_grids = warehouse.calculate_grids().get(grid_key, [])
            for ig in range(len(f_grids) - 1):
                xa = (f_grids[ig].coordinate - half_len) + (tu_off if ig > 0 else 0.0)
                xb = (f_grids[ig + 1].coordinate - half_len) + (tu_off if ig < len(f_grids) - 2 else 0.0)
                dx_pan = (xb - xa) / pieces
                for s in range(pieces):
                    if ig == 0 and s == 0:
                        continue
                    xp = xa + s * dx_pan
                    if is_long_side:
                        y_wall_top = y_base + h_top_wall
                    else:
                        dx_from_mid = abs(xp)
                        slope_h = (half_len - dx_from_mid) * (getattr(warehouse, 'slope_percent', 5.0) / 100.0)
                        y_wall_top = y_base + h_eaves + h_parapet + slope_h
                    msp.add_line((xp, y_base), (xp, y_wall_top), dxfattribs={"layer": "A-WALL-JOINTS"})

            # D) Vanos y Accesos (Puertas de Emergencia, Andenes, Rampas) desde warehouse.placed_wall_openings
            target_fac = facade_name.strip().upper()
            placed_ops = getattr(warehouse, 'placed_wall_openings', []) or getattr(warehouse, 'openings', []) or []
            for op in placed_ops:
                if isinstance(op, dict):
                    op_fac = str(op.get('facade', '') or op.get('wall_location', '')).strip().upper()
                    pos_x = float(op.get('dist', 0.0) or op.get('position_x', 0.0) or op.get('distance_along_wall', 0.0) or 0.0)
                    op_w = float(op.get('width_m', 0.0) or op.get('width', 2.80) or 2.80)
                    op_h = float(op.get('height_m', 0.0) or op.get('height', 3.00) or 3.00)
                    op_type = str(op.get('opening_type', '') or op.get('type', '')).upper()
                    base_off = 0.0 if op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT") else float(op.get('sill_m', 0.0))
                else:
                    op_fac = str(getattr(op, 'facade', '') or getattr(op, 'wall_location', '')).strip().upper()
                    pos_x = float(getattr(op, 'position_x', 0.0) or getattr(op, 'distance_along_wall', 0.0) or 0.0)
                    op_w = float(getattr(op, 'width', 2.80) or 2.80)
                    op_h = float(getattr(op, 'height', 3.00) or 3.00)
                    op_type = str(getattr(op, 'type', '') or getattr(op, 'opening_type', '')).upper()
                    base_off = 0.0 if op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT") else float(getattr(op, 'base_offset', 0.0) or 0.0)

                is_match = False
                if "SUR" in target_fac and ("SUR" in op_fac or "SOUTH" in op_fac or op_fac in ("A", "S")):
                    is_match = True
                elif "NORTE" in target_fac and ("NORTE" in op_fac or "NORTH" in op_fac or op_fac in ("N",)):
                    is_match = True
                elif ("PONIENTE" in target_fac or "OESTE" in target_fac) and ("PONIENTE" in op_fac or "OESTE" in op_fac or "WEST" in op_fac or op_fac in ("W", "1")):
                    is_match = True
                elif ("ORIENTE" in target_fac or "ESTE" in target_fac) and ("ORIENTE" in op_fac or "ESTE" in op_fac or "EAST" in op_fac or op_fac in ("E", "11")):
                    is_match = True

                if not is_match:
                    continue

                x_left = (pos_x - half_len) - op_w / 2.0
                y_bot = y_base + base_off
                door_poly = [
                    (x_left, y_bot), (x_left + op_w, y_bot),
                    (x_left + op_w, y_bot + op_h), (x_left, y_bot + op_h),
                    (x_left, y_bot)
                ]
                msp.add_lwpolyline(door_poly, dxfattribs={"layer": "A-DOOR"})

                if op_type == "DOCKS":
                    # Cortina seccional azul marino #1E3A8A
                    try:
                        h_dock = msp.add_hatch(dxfattribs={"layer": "A-DOOR", "true_color": 0x1E3A8A})
                        h_dock.paths.add_polyline_path(door_poly[:-1], is_closed=True)
                    except Exception:
                        pass
                    # Lamas seccionales horizontales
                    for s in range(1, 4):
                        slat_y = y_bot + s * (op_h / 4.0)
                        msp.add_line((x_left, slat_y), (x_left + op_w, slat_y), dxfattribs={"layer": "A-DOOR"})
                    # Foso de andén inferior a -1.20m
                    pit_poly = [(x_left - 0.15, y_base - 1.20), (x_left + op_w + 0.15, y_base - 1.20), (x_left + op_w + 0.15, y_base), (x_left - 0.15, y_base), (x_left - 0.15, y_base - 1.20)]
                    msp.add_lwpolyline(pit_poly, dxfattribs={"layer": "A-DOOR"})
                    try:
                        h_pit = msp.add_hatch(dxfattribs={"layer": "A-DOOR", "true_color": 0x0F172A})
                        h_pit.paths.add_polyline_path(pit_poly[:-1], is_closed=True)
                    except Exception:
                        pass
                elif op_type == "EMERGENCY_DOOR":
                    # Puerta de emergencia roja #EF4444 con barra de pánico
                    try:
                        h_door = msp.add_hatch(dxfattribs={"layer": "A-DOOR", "true_color": 0xEF4444})
                        h_door.paths.add_polyline_path(door_poly[:-1], is_closed=True)
                    except Exception:
                        pass
                    # Barra de pánico blanca/negra
                    msp.add_line((x_left + op_w * 0.15, y_bot + 1.0), (x_left + op_w * 0.85, y_bot + 1.0), dxfattribs={"layer": "A-DOOR"})
                    # Tag D-01
                    add_tag_with_leader((pos_x - half_len, y_bot), (pos_x - half_len, y_base - 1.8), "D-01", "HMO_TAG_PUERTA", push_dir=(0.0, -1.0))

            # D2) Tag oficial de Muro W-01 al centro de la fachada
            add_tag_with_leader((0.0, y_base + h_top_wall * 0.45), (0.0, y_base + h_top_wall * 0.45), "W-01", "HMO_TAG_MURO", push_dir=(0.0, 0.0))

            # D3) Bajantes Pluviales (BAP) con espesor real de tubería (Ø 8" / 0.20m), cuerpo sólido y abrazaderas
            if is_long_side:
                grids_dict = warehouse.calculate_grids()
                grids_axis = grids_dict.get("Grids_X", [])
                bap_w = 0.20
                half_bap = bap_w / 2.0
                for gx in grids_axis:
                    bx = gx.coordinate - half_len
                    # Tubería cilíndrica física con espesor real
                    bap_poly = [
                        (bx - half_bap, y_base), (bx + half_bap, y_base),
                        (bx + half_bap, y_base + h_eaves), (bx - half_bap, y_base + h_eaves),
                        (bx - half_bap, y_base)
                    ]
                    msp.add_lwpolyline(bap_poly, dxfattribs={"layer": "A-ROOF-BAP"})
                    try:
                        h_bap = msp.add_hatch(dxfattribs={"layer": "A-ROOF-BAP", "true_color": 0x475569})
                        h_bap.paths.add_polyline_path(bap_poly[:-1], is_closed=True)
                    except Exception:
                        pass

                    # Abrazaderas metálicas de sujeción (clamps) cada 2.50 m
                    n_clamps = int(h_eaves // 2.50)
                    for k in range(1, n_clamps + 1):
                        cy = y_base + k * 2.50
                        if cy < y_base + h_eaves - 0.40:
                            clamp_poly = [
                                (bx - half_bap - 0.05, cy - 0.05), (bx + half_bap + 0.05, cy - 0.05),
                                (bx + half_bap + 0.05, cy + 0.05), (bx - half_bap - 0.05, cy + 0.05),
                                (bx - half_bap - 0.05, cy - 0.05)
                            ]
                            msp.add_lwpolyline(clamp_poly, dxfattribs={"layer": "A-ROOF-BAP"})

                    # Tag oficial BP-01 bajo el terreno con directriz
                    add_tag_with_leader((bx, y_base), (bx, y_base - 1.8), "BP-01", "HMO_TAG_MURO", push_dir=(0.0, -1.0))

            # E) Ejes estructurales verticales con burbujas oficiales al Norte de la vista
            y_dim_line = y_base + h_top_wall + 4.2
            y_tot_dim = y_base + h_top_wall + 6.8
            y_bubble = y_base + h_top_wall + 9.6

            if len(f_grids) > 1:
                x_first = f_grids[0].coordinate - half_len
                x_last = f_grids[-1].coordinate - half_len

                # Línea de cotas parciales entre ejes (Doble cota métrica e imperial)
                msp.add_line((x_first, y_dim_line), (x_last, y_dim_line), dxfattribs={"layer": "A-DIMS"})
                for ig in range(len(f_grids)):
                    gx = f_grids[ig].coordinate - half_len
                    # Línea de eje vertical (ROJA, DASHDOT, layer S-GRID)
                    msp.add_line((gx, y_base), (gx, y_bubble - 1.6), dxfattribs={"layer": "S-GRID", "linetype": "DASHDOT"})
                    ins_gb = msp.add_blockref("HMO_GRID_BUBBLE", (gx, y_bubble), dxfattribs={"layer": "S-GRID-BUBBLE"})
                    ins_gb.add_auto_attribs({"TAG": f_grids[ig].name, "NAME": f_grids[ig].name})

                    if ig < len(f_grids) - 1:
                        gx_next = f_grids[ig + 1].coordinate - half_len
                        dx_bay = abs(gx_next - gx)
                        mid_gx = (gx + gx_next) / 2.0
                        msp.add_line((gx - 0.35, y_dim_line - 0.35), (gx + 0.35, y_dim_line + 0.35), dxfattribs={"layer": "A-DIMS"})
                        msp.add_line((gx_next - 0.35, y_dim_line - 0.35), (gx_next + 0.35, y_dim_line + 0.35), dxfattribs={"layer": "A-DIMS"})
                        # Cota dual: metros arriba, pies y pulgadas abajo
                        msp.add_text(f"{dx_bay:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.65}).set_placement((mid_gx, y_dim_line + 0.25), align=TextEntityAlignment.BOTTOM_CENTER)
                        msp.add_text(meters_to_feet_inches(dx_bay), dxfattribs={"layer": "A-DIMS", "height": 0.55}).set_placement((mid_gx, y_dim_line - 0.85), align=TextEntityAlignment.BOTTOM_CENTER)

                # Cota total acumulada (Doble cota)
                msp.add_line((x_first, y_tot_dim), (x_last, y_tot_dim), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((x_first - 0.4, y_tot_dim - 0.4), (x_first + 0.4, y_tot_dim + 0.4), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((x_last - 0.4, y_tot_dim - 0.4), (x_last + 0.4, y_tot_dim + 0.4), dxfattribs={"layer": "A-DIMS"})
                tot_len = abs(x_last - x_first)
                msp.add_text(f"{tot_len:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.80}).set_placement(((x_first + x_last)/2.0, y_tot_dim + 0.25), align=TextEntityAlignment.BOTTOM_CENTER)
                msp.add_text(meters_to_feet_inches(tot_len), dxfattribs={"layer": "A-DIMS", "height": 0.65}).set_placement(((x_first + x_last)/2.0, y_tot_dim - 0.90), align=TextEntityAlignment.BOTTOM_CENTER)

            # F) Marcadores de Niveles Oficiales al extremo derecho idénticos a la App
            raw_lvls = [
                ("NIVEL ANDÉN", y_base - 1.20, -1.20),
                ("NPT±0.00", y_base, 0.00),
                ("ALTURA LIBRE", y_base + h_eaves, h_eaves),
                ("NSC", y_base + h_ridge, h_ridge),
                ("NSM", y_base + h_top_wall, h_top_wall),
            ]

            sorted_lvls = sorted(raw_lvls, key=lambda it: it[1])
            min_gap_lvl = 0.85
            target_ys = [it[1] for it in sorted_lvls]
            for i in range(1, len(sorted_lvls)):
                if (target_ys[i] - target_ys[i - 1]) < min_gap_lvl:
                    target_ys[i] = target_ys[i - 1] + min_gap_lvl

            x_line_end = half_len + 3.0
            x_jog_mid = half_len + 4.5
            x_sym_col = half_len + 6.5

            for i, (l_name, raw_y, elev_val) in enumerate(sorted_lvls):
                tgt_y = target_ys[i]

                # Línea de referencia discontinua que cruza toda la fachada horizontalmente
                msp.add_line((-half_len - 3.0, raw_y), (x_line_end, raw_y), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})

                if abs(tgt_y - raw_y) > 0.15:
                    msp.add_line((x_line_end, raw_y), (x_jog_mid, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
                    msp.add_line((x_jog_mid, tgt_y), (x_sym_col, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
                else:
                    msp.add_line((x_line_end, raw_y), (x_sym_col, raw_y), dxfattribs={"layer": "A-ANNO-DIMS"})

                msp.add_blockref("HMO_LEVEL_TARGET", (x_sym_col, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
                elev_str = f"[+{elev_val:.2f} m]" if elev_val > 0 else (f"[{elev_val:.2f} m]" if elev_val < 0 else "[+0.00 m]")
                full_lbl = f"{l_name} {elev_str}"
                msp.add_text(full_lbl, dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.80}).set_placement(
                    (x_sym_col + 1.20, tgt_y - 0.28), align=TextEntityAlignment.LEFT
                )

            # G) Rótulo oficial de vista bajo la elevación (estilo idéntico a Revit y PDF)
            vt_x = -half_len + 8.0
            vt_y = y_base - 8.0
            r_vt = 2.0
            msp.add_circle((vt_x + r_vt, vt_y), r_vt, dxfattribs={"layer": "A-ANNO-TITL"})
            msp.add_line((vt_x, vt_y), (vt_x + 2 * r_vt, vt_y), dxfattribs={"layer": "A-ANNO-TITL"})
            msp.add_text(str(view_idx), dxfattribs={"layer": "A-ANNO-TITL", "height": 1.2}).set_placement((vt_x + r_vt, vt_y + 0.6), align=TextEntityAlignment.MIDDLE_CENTER)
            msp.add_text(sheet_no, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.9}).set_placement((vt_x + r_vt, vt_y - 0.9), align=TextEntityAlignment.MIDDLE_CENTER)
            msp.add_line((vt_x + 2 * r_vt + 1.2, vt_y), (vt_x + 55.0, vt_y), dxfattribs={"layer": "A-ANNO-TITL"})
            msp.add_text(title_es, dxfattribs={"layer": "A-ANNO-TITL", "height": 1.15}).set_placement((vt_x + 2 * r_vt + 1.6, vt_y + 0.45), align=TextEntityAlignment.BOTTOM_LEFT)
            msp.add_text(f"{title_en}   ESCALA 1:400", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.80}).set_placement((vt_x + 2 * r_vt + 1.6, vt_y - 1.25), align=TextEntityAlignment.TOP_LEFT)

        # 1. Elevación Norte
        draw_facade_view("1", "A200", "ELEVACIÓN NORTE", "NORTH ELEVATION", y_norte, w, True, "Grids_X", "Norte")
        # 2. Elevación Oeste (Poniente)
        draw_facade_view("2", "A200", "ELEVACIÓN OESTE", "WEST ELEVATION", y_oeste, l, False, "Grids_Y", "Poniente")
        # 3. Elevación Este (Oriente)
        draw_facade_view("3", "A200", "ELEVACIÓN ESTE", "EAST ELEVATION", y_este, l, False, "Grids_Y", "Oriente")
        # 4. Elevación Sur
        draw_facade_view("4", "A200", "ELEVACIÓN SUR", "SOUTH ELEVATION", y_sur, w, True, "Grids_X", "Sur")

    elif is_a300:
        # =====================================================================
        # MODELSPACE: SECCIONES ARQUITECTÓNICAS A300 (ARCHITECTURAL SECTIONS)
        # =====================================================================
        # Idéntico a la App (SheetView & ElevationView):
        # Vista 1 (Superior): SECCIÓN TRANSVERSAL (CROSS SECTION) con armadura a dos aguas y pretil escalonado
        # Vista 2 (Inferior): SECCIÓN LONGITUDINAL (LONGITUDINAL SECTION) a lo largo de bahías con ejes X (1..12)

        w_trans = min(w, l)
        w_long = max(w, l)
        half_tr = w_trans / 2.0
        half_long = w_long / 2.0

        z_altura_libre = float(getattr(warehouse, "clear_height", 10.0) or 10.0)
        struct_depth = float(getattr(warehouse, "main_beam_depth", 1.20) or 1.20)
        slope = float(getattr(warehouse, "slope_percent", 5.0) or 5.0) / 100.0
        rise = half_tr * slope
        ridge = z_altura_libre + struct_depth + rise      # NSC - ROOF PLAN (+13.08 m)
        eaves = ridge - rise                              # Alero (+11.20 m)
        parapet_h = float(getattr(warehouse, "parapet_height", 0.6096) or 0.6096)
        h_tot = ridge + parapet_h                         # NSM - NIVEL SUPERIOR DE MURO (+13.68 m)
        h_ridge = ridge
        h_eaves = eaves

        chord_th = 0.12
        purlin_h = 0.25
        z_deck_ridge = ridge
        z_deck_eaves = eaves + purlin_h
        z_truss_ridge = ridge - purlin_h
        z_truss_eaves = eaves

        # Separación vertical optimizada para escala 1:400 en lámina ARCH D
        y_sec1 = 95.0          # Vista 1 Superior: Sección Transversal
        y_sec2 = 10.0          # Vista 2 Inferior: Sección Longitudinal

        # ---------------------------------------------------------------------
        # VISTA 1: SECCIÓN TRANSVERSAL (CROSS SECTION) CON PROFUNDIDAD COMPLETA
        # ---------------------------------------------------------------------
        # A) Terreno Natural y Estratos de Terracería
        msp.add_line((-half_tr - 8.0, y_sec1), (half_tr + 12.0, y_sec1), dxfattribs={"layer": "A-WALL"})
        # Estrato de terracería compactada / sub-base (-1.20m a -0.20m) con achurado cruzado
        msp.add_lwpolyline([(-half_tr, y_sec1 - 1.20), (half_tr, y_sec1 - 1.20), (half_tr, y_sec1 - 0.20), (-half_tr, y_sec1 - 0.20), (-half_tr, y_sec1 - 1.20)], dxfattribs={"layer": "S-SLAB"})
        try:
            h_subbase1 = msp.add_hatch(dxfattribs={"layer": "S-SLAB", "color": 8})
            h_subbase1.set_pattern_fill("ANSI37", scale=1.5)
            h_subbase1.paths.add_polyline_path([(-half_tr, y_sec1 - 1.20), (half_tr, y_sec1 - 1.20), (half_tr, y_sec1 - 0.20), (-half_tr, y_sec1 - 0.20)], is_closed=True)
        except Exception:
            pass
        # Firme de concreto reforzado (-0.20m a 0.00m)
        msp.add_lwpolyline([(-half_tr, y_sec1 - 0.20), (half_tr, y_sec1 - 0.20), (half_tr, y_sec1), (-half_tr, y_sec1), (-half_tr, y_sec1 - 0.20)], dxfattribs={"layer": "S-SLAB"})
        try:
            h_firme1 = msp.add_hatch(dxfattribs={"layer": "S-SLAB", "true_color": 0xE2E8F0})
            h_firme1.paths.add_polyline_path([(-half_tr, y_sec1 - 0.20), (half_tr, y_sec1 - 0.20), (half_tr, y_sec1), (-half_tr, y_sec1)], is_closed=True)
        except Exception:
            pass

        # B) ELEMENTOS EN PROFUNDIDAD (DEPTH CUEING): Muro testero de fondo con pretil escalonado
        grids_y_sec = warehouse.calculate_grids().get("Grids_Y", [])
        pieces_bg = 2
        bg_panel_intervals = []
        if len(grids_y_sec) > 1:
            for gy_idx in range(len(grids_y_sec) - 1):
                y0_c = grids_y_sec[gy_idx].coordinate
                y1_c = grids_y_sec[gy_idx + 1].coordinate
                step_c = (y1_c - y0_c) / float(pieces_bg)
                for p_sub in range(pieces_bg):
                    p_ya = y0_c + p_sub * step_c
                    p_yb = y0_c + (p_sub + 1) * step_c
                    x_scr_a = -half_tr + p_ya
                    x_scr_b = -half_tr + p_yb
                    x_crit = min(abs(x_scr_a), abs(x_scr_b))
                    z_roof_crit = ridge - (x_crit / half_tr) * rise
                    z_p_top = z_roof_crit + parapet_h
                    bg_panel_intervals.append((x_scr_a, x_scr_b, z_p_top))
        else:
            bg_panel_intervals = [(-half_tr, half_tr, h_tot)]

        pts_bg_wall = [(-half_tr, y_sec1)]
        for x_a, x_b, z_top in bg_panel_intervals:
            pts_bg_wall.append((x_a, y_sec1 + z_top))
            pts_bg_wall.append((x_b, y_sec1 + z_top))
        pts_bg_wall.append((half_tr, y_sec1))
        pts_bg_wall.append((-half_tr, y_sec1))

        msp.add_lwpolyline(pts_bg_wall, dxfattribs={"layer": "A-WALL-BACK"})
        try:
            h_bg1 = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT", "true_color": 0xF1F5F9})
            h_bg1.paths.add_polyline_path(pts_bg_wall[:-1], is_closed=True)
        except Exception:
            pass

        # Líneas de remate horizontal y quiebres verticales del pretil escalonado en el fondo
        for i_p, (x_a, x_b, z_top) in enumerate(bg_panel_intervals):
            msp.add_line((x_a, y_sec1 + z_top), (x_b, y_sec1 + z_top), dxfattribs={"layer": "A-WALL-BACK"})
            if i_p < len(bg_panel_intervals) - 1:
                z_next = bg_panel_intervals[i_p + 1][2]
                if abs(z_next - z_top) > 0.001:
                    msp.add_line((x_b, y_sec1 + z_top), (x_b, y_sec1 + z_next), dxfattribs={"layer": "A-WALL-BACK"})

        # Juntas verticales de modulación de paneles tilt-up en el muro de fondo
        for i_p in range(len(bg_panel_intervals) - 1):
            x_j = bg_panel_intervals[i_p][1]
            z_j = min(bg_panel_intervals[i_p][2], bg_panel_intervals[i_p + 1][2])
            msp.add_line((x_j, y_sec1), (x_j, y_sec1 + z_j), dxfattribs={"layer": "A-WALL-JOINTS"})

        # Marcos estructurales intermedios en profundidad (Depth Cueing hacia el fondo)
        grids_x_all = warehouse.calculate_grids().get("Grids_X", [])
        if len(grids_x_all) > 2 and len(grids_y_sec) > 2:
            for bay_step in range(1, min(4, len(grids_x_all))):
                for gy in grids_y_sec[1:-1]:
                    yc_bg = gy.coordinate - half_tr
                    zc_bg = ridge - (abs(yc_bg) / half_tr) * rise
                    msp.add_line((yc_bg - 0.20, y_sec1), (yc_bg - 0.20, y_sec1 + zc_bg), dxfattribs={"layer": "A-WALL-JOINTS"})
                    msp.add_line((yc_bg + 0.20, y_sec1), (yc_bg + 0.20, y_sec1 + zc_bg), dxfattribs={"layer": "A-WALL-JOINTS"})
                # Cuerda inferior en profundidad
                msp.add_line((-half_tr, y_sec1 + z_altura_libre), (half_tr, y_sec1 + z_altura_libre), dxfattribs={"layer": "A-WALL-JOINTS"})

        # C) Muros perimetrales cortados (Left y Right cut walls)
        # Muro izquierdo cortado (Eje A)
        msp.add_lwpolyline([(-half_tr - 0.30, y_sec1), (-half_tr, y_sec1), (-half_tr, y_sec1 + z_deck_eaves), (-half_tr - 0.30, y_sec1 + z_deck_eaves), (-half_tr - 0.30, y_sec1)], dxfattribs={"layer": "A-WALL-EXTR"})
        # Muro derecho cortado (Eje F)
        msp.add_lwpolyline([(half_tr, y_sec1), (half_tr + 0.30, y_sec1), (half_tr + 0.30, y_sec1 + z_deck_eaves), (half_tr, y_sec1 + z_deck_eaves), (half_tr, y_sec1)], dxfattribs={"layer": "A-WALL-EXTR"})
        # Canalones pluviales en aleros
        msp.add_lwpolyline([(-half_tr - 0.30, y_sec1 + eaves - 0.35), (-half_tr - 0.30, y_sec1 + eaves), (-half_tr - 0.70, y_sec1 + eaves), (-half_tr - 0.70, y_sec1 + eaves - 0.35), (-half_tr - 0.30, y_sec1 + eaves - 0.35)], dxfattribs={"layer": "A-ROOF-GUTR"})
        msp.add_lwpolyline([(half_tr + 0.30, y_sec1 + eaves - 0.35), (half_tr + 0.30, y_sec1 + eaves), (half_tr + 0.70, y_sec1 + eaves), (half_tr + 0.70, y_sec1 + eaves - 0.35), (half_tr + 0.30, y_sec1 + eaves - 0.35)], dxfattribs={"layer": "A-ROOF-GUTR"})

        # D) Estructura de cubierta: Armadura a Dos Aguas con Celosía Warren y Cuerdas con Espesor
        # 1. Cuerda Inferior Horizontal
        poly_bc = [(-half_tr, y_sec1 + z_altura_libre), (half_tr, y_sec1 + z_altura_libre), (half_tr, y_sec1 + z_altura_libre + chord_th), (-half_tr, y_sec1 + z_altura_libre + chord_th), (-half_tr, y_sec1 + z_altura_libre)]
        msp.add_lwpolyline(poly_bc, dxfattribs={"layer": "S-ROOF"})
        try:
            h_bc = msp.add_hatch(dxfattribs={"layer": "S-ROOF", "true_color": 0x1E293B})
            h_bc.paths.add_polyline_path(poly_bc[:-1], is_closed=True)
        except Exception:
            pass

        # 2. Cuerda Superior Inclinada a Dos Aguas
        # Faldón izquierdo
        poly_tc_l = [(-half_tr, y_sec1 + z_truss_eaves), (0.0, y_sec1 + z_truss_ridge), (0.0, y_sec1 + z_truss_ridge - chord_th), (-half_tr, y_sec1 + z_truss_eaves - chord_th), (-half_tr, y_sec1 + z_truss_eaves)]
        msp.add_lwpolyline(poly_tc_l, dxfattribs={"layer": "S-ROOF"})
        # Faldón derecho
        poly_tc_r = [(0.0, y_sec1 + z_truss_ridge), (half_tr, y_sec1 + z_truss_eaves), (half_tr, y_sec1 + z_truss_eaves - chord_th), (0.0, y_sec1 + z_truss_ridge - chord_th), (0.0, y_sec1 + z_truss_ridge)]
        msp.add_lwpolyline(poly_tc_r, dxfattribs={"layer": "S-ROOF"})
        try:
            h_tcl = msp.add_hatch(dxfattribs={"layer": "S-ROOF", "true_color": 0x1E293B})
            h_tcl.paths.add_polyline_path(poly_tc_l[:-1], is_closed=True)
            h_tcr = msp.add_hatch(dxfattribs={"layer": "S-ROOF", "true_color": 0x1E293B})
            h_tcr.paths.add_polyline_path(poly_tc_r[:-1], is_closed=True)
        except Exception:
            pass

        # 3. Montantes y Diagonales de Celosía Warren
        n_pan_half = 15
        dx_pan = half_tr / float(n_pan_half)
        z_bot_inner = z_altura_libre + chord_th
        for k in range(-n_pan_half, n_pan_half + 1):
            xp = k * dx_pan
            zt_node = z_truss_ridge - (abs(xp) / half_tr) * (z_truss_ridge - z_truss_eaves) - chord_th
            if zt_node > z_bot_inner + 0.10:
                msp.add_line((xp, y_sec1 + z_bot_inner), (xp, y_sec1 + zt_node), dxfattribs={"layer": "S-ROOF"})
            # Diagonal Warren
            if k < n_pan_half:
                xp_next = (k + 1) * dx_pan
                zt_next = z_truss_ridge - (abs(xp_next) / half_tr) * (z_truss_ridge - z_truss_eaves) - chord_th
                if k % 2 == 0:
                    msp.add_line((xp, y_sec1 + z_bot_inner), (xp_next, y_sec1 + zt_next), dxfattribs={"layer": "S-ROOF"})
                else:
                    msp.add_line((xp, y_sec1 + zt_node), (xp_next, y_sec1 + z_bot_inner), dxfattribs={"layer": "S-ROOF"})

        # 4. Largueros / Polines C de cubierta (Purlins) apoyados sobre la cuerda superior
        joist_sp = 1.50
        n_purlins = int(w_trans / joist_sp)
        purlin_dx = w_trans / float(n_purlins)
        for s_idx in range(n_purlins + 1):
            x_pur = -half_tr + s_idx * purlin_dx
            zt_pur = z_truss_ridge - (abs(x_pur) / half_tr) * (z_truss_ridge - z_truss_eaves)
            pur_poly = [
                (x_pur - 0.06, y_sec1 + zt_pur), (x_pur + 0.06, y_sec1 + zt_pur),
                (x_pur + 0.06, y_sec1 + zt_pur + purlin_h), (x_pur - 0.06, y_sec1 + zt_pur + purlin_h),
                (x_pur - 0.06, y_sec1 + zt_pur)
            ]
            msp.add_lwpolyline(pur_poly, dxfattribs={"layer": "S-ROOF-PURL"})

        # 5. Lámina de cubierta KR-18 con cresta
        deck_poly = [
            (-half_tr - 0.15, y_sec1 + z_deck_eaves), (0.0, y_sec1 + z_deck_ridge), (half_tr + 0.15, y_sec1 + z_deck_eaves),
            (half_tr + 0.15, y_sec1 + z_deck_eaves + 0.06), (0.0, y_sec1 + z_deck_ridge + 0.06), (-half_tr - 0.15, y_sec1 + z_deck_eaves + 0.06),
            (-half_tr - 0.15, y_sec1 + z_deck_eaves)
        ]
        msp.add_lwpolyline(deck_poly, dxfattribs={"layer": "S-ROOF-DECK"})
        try:
            h_deck = msp.add_hatch(dxfattribs={"layer": "S-ROOF-DECK", "true_color": 0x1D3B5C})
            h_deck.paths.add_polyline_path(deck_poly[:-1], is_closed=True)
        except Exception:
            pass

        # E) Columnas interiores cortadas (TrueColor #10B981 con placas base, capitel y cimentación)
        for gy in grids_y_sec[1:-1]:
            yc = gy.coordinate - half_tr
            col_poly = [(yc - 0.25, y_sec1), (yc + 0.25, y_sec1), (yc + 0.25, y_sec1 + z_altura_libre), (yc - 0.25, y_sec1 + z_altura_libre)]
            msp.add_lwpolyline(col_poly + [(yc - 0.25, y_sec1)], dxfattribs={"layer": "S-COLS"})
            try:
                h_col = msp.add_hatch(dxfattribs={"layer": "S-COLS", "true_color": 0x10B981})
                h_col.paths.add_polyline_path(col_poly, is_closed=True)
            except Exception:
                pass
            # Placa de capitel bajo cuerda inferior
            msp.add_lwpolyline([(yc - 0.35, y_sec1 + z_altura_libre), (yc + 0.35, y_sec1 + z_altura_libre), (yc + 0.35, y_sec1 + z_altura_libre - 0.05), (yc - 0.35, y_sec1 + z_altura_libre - 0.05), (yc - 0.35, y_sec1 + z_altura_libre)], dxfattribs={"layer": "S-COLS"})
            # Placa base sobre firme
            msp.add_lwpolyline([(yc - 0.35, y_sec1), (yc + 0.35, y_sec1), (yc + 0.35, y_sec1 + 0.04), (yc - 0.35, y_sec1 + 0.04), (yc - 0.35, y_sec1)], dxfattribs={"layer": "S-COLS"})
            # Dado / Pedestal de concreto
            msp.add_lwpolyline([(yc - 0.40, y_sec1), (yc + 0.40, y_sec1), (yc + 0.40, y_sec1 - 0.80), (yc - 0.40, y_sec1 - 0.80), (yc - 0.40, y_sec1)], dxfattribs={"layer": "S-FOUND", "linetype": "DASHED"})
            # Zapata aislada
            msp.add_lwpolyline([(yc - 1.20, y_sec1 - 0.80), (yc + 1.20, y_sec1 - 0.80), (yc + 1.20, y_sec1 - 1.20), (yc - 1.20, y_sec1 - 1.20), (yc - 1.20, y_sec1 - 0.80)], dxfattribs={"layer": "S-FOUND"})

        # F) Ejes estructurales Y (A, B, C, D, E, F) en la parte superior
        y_dim1_s1 = y_sec1 + h_tot + 6.0
        y_dim2_s1 = y_sec1 + h_tot + 10.0
        y_bubble_s1 = y_sec1 + h_tot + 14.0

        for gy in grids_y_sec:
            yc = gy.coordinate - half_tr
            msp.add_line((yc, y_sec1 - 1.20), (yc, y_bubble_s1 - 1.6), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins_g = msp.add_blockref("HMO_GRID_BUBBLE", (yc, y_bubble_s1), dxfattribs={"layer": "A-GRID"})
            ins_g.add_auto_attribs({"TAG": gy.name, "NAME": gy.name, "GRID_ID": gy.name})

        # G) Cotas de bahías y cota total
        for i_g in range(len(grids_y_sec) - 1):
            x1 = grids_y_sec[i_g].coordinate - half_tr
            x2 = grids_y_sec[i_g + 1].coordinate - half_tr
            span_m = abs(x2 - x1)
            dim_dist = (x1 + x2) / 2.0
            msp.add_line((x1, y_dim1_s1), (x2, y_dim1_s1), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x1 - 0.3, y_dim1_s1 - 0.3), (x1 + 0.3, y_dim1_s1 + 0.3), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x2 - 0.3, y_dim1_s1 - 0.3), (x2 + 0.3, y_dim1_s1 + 0.3), dxfattribs={"layer": "A-DIMS"})
            msp.add_text(f"{span_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.65}).set_placement((dim_dist, y_dim1_s1 + 0.3), align=TextEntityAlignment.BOTTOM_CENTER)
            ft_val = span_m * 3.28084
            ft_i = int(ft_val)
            in_i = int(round((ft_val - ft_i) * 12))
            msp.add_text(f"{ft_i}' - {in_i}" + chr(34), dxfattribs={"layer": "A-DIMS", "height": 0.50}).set_placement((dim_dist, y_dim1_s1 - 0.6), align=TextEntityAlignment.TOP_CENTER)

        # Cota total
        x_first = grids_y_sec[0].coordinate - half_tr
        x_last = grids_y_sec[-1].coordinate - half_tr
        tot_m = abs(x_last - x_first)
        dim_tot_x = (x_first + x_last) / 2.0
        msp.add_line((x_first, y_dim2_s1), (x_last, y_dim2_s1), dxfattribs={"layer": "A-DIMS"})
        msp.add_line((x_first - 0.4, y_dim2_s1 - 0.4), (x_first + 0.4, y_dim2_s1 + 0.4), dxfattribs={"layer": "A-DIMS"})
        msp.add_line((x_last - 0.4, y_dim2_s1 - 0.4), (x_last + 0.4, y_dim2_s1 + 0.4), dxfattribs={"layer": "A-DIMS"})
        msp.add_text(f"{tot_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.75}).set_placement((dim_tot_x, y_dim2_s1 + 0.3), align=TextEntityAlignment.BOTTOM_CENTER)
        ft_val = tot_m * 3.28084
        ft_i = int(ft_val)
        in_i = int(round((ft_val - ft_i) * 12))
        msp.add_text(f"{ft_i}' - {in_i}" + chr(34), dxfattribs={"layer": "A-DIMS", "height": 0.50}).set_placement((dim_tot_x, y_dim2_s1 - 0.6), align=TextEntityAlignment.TOP_CENTER)

        # H) Tags arquitectónicos (W-01, R-01, F-01, pendiente)
        ins_w = msp.add_blockref("HMO_TAG_MURO", (0.0, y_sec1 + 5.0), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_w.add_auto_attribs({"TAG": "W-01"})
        ins_r = msp.add_blockref("HMO_TAG_MURO", (-half_tr * 0.72, y_sec1 + h_eaves + 1.5), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_r.add_auto_attribs({"TAG": "R-01"})
        ins_f1 = msp.add_blockref("HMO_TAG_FIRME", (half_tr * 0.25, y_sec1 + 1.8), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_f1.add_auto_attribs({"TAG": "F-01"})

        # Flechas de pendiente
        xp_slp1 = -half_tr * 0.45
        yp_slp1 = y_sec1 + z_deck_ridge - (abs(xp_slp1) / half_tr) * rise + 0.40
        msp.add_line((xp_slp1 - 2.5, yp_slp1), (xp_slp1 + 2.5, yp_slp1), dxfattribs={"layer": "A-ROOF-SLOP"})
        msp.add_line((xp_slp1 - 2.5, yp_slp1), (xp_slp1 - 1.7, yp_slp1 + 0.25), dxfattribs={"layer": "A-ROOF-SLOP"})
        msp.add_text("PENDIENTE 5.0%", dxfattribs={"layer": "A-ROOF-SLOP", "height": 0.55}).set_placement((xp_slp1, yp_slp1 + 0.15), align=TextEntityAlignment.BOTTOM_CENTER)

        xp_slp2 = half_tr * 0.45
        yp_slp2 = y_sec1 + z_deck_ridge - (abs(xp_slp2) / half_tr) * rise + 0.40
        msp.add_line((xp_slp2 - 2.5, yp_slp2), (xp_slp2 + 2.5, yp_slp2), dxfattribs={"layer": "A-ROOF-SLOP"})
        msp.add_line((xp_slp2 + 2.5, yp_slp2), (xp_slp2 + 1.7, yp_slp2 + 0.25), dxfattribs={"layer": "A-ROOF-SLOP"})
        msp.add_text("PENDIENTE 5.0%", dxfattribs={"layer": "A-ROOF-SLOP", "height": 0.55}).set_placement((xp_slp2, yp_slp2 + 0.15), align=TextEntityAlignment.BOTTOM_CENTER)

        # I) Niveles oficiales en extremo derecho
        raw_lvls_s1 = [
            ("NIVEL ANDÉN", y_sec1 - 1.20, -1.20),
            ("NPT±0.00", y_sec1, 0.00),
            ("ALTURA LIBRE", y_sec1 + z_altura_libre, z_altura_libre),
            ("NSC - ROOF LEVEL", y_sec1 + ridge, ridge),
            ("NSM - NIVEL SUPERIOR DE MURO", y_sec1 + h_tot, h_tot),
        ]
        sorted_s1 = sorted(raw_lvls_s1, key=lambda it: it[1])
        target_ys_s1 = [it[1] for it in sorted_s1]
        min_gap_s1 = 0.85
        for i in range(1, len(sorted_s1)):
            if (target_ys_s1[i] - target_ys_s1[i - 1]) < min_gap_s1:
                target_ys_s1[i] = target_ys_s1[i - 1] + min_gap_s1

        x_end_s1 = half_tr + 3.0
        x_jog_s1 = half_tr + 4.5
        x_sym_s1 = half_tr + 6.5
        for i, (l_name, raw_y, elev_val) in enumerate(sorted_s1):
            tgt_y = target_ys_s1[i]
            msp.add_line((-half_tr - 3.0, raw_y), (x_end_s1, raw_y), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
            if abs(tgt_y - raw_y) > 0.08:
                msp.add_line((x_end_s1, raw_y), (x_jog_s1, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
                msp.add_line((x_jog_s1, tgt_y), (x_sym_s1, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
            else:
                msp.add_line((x_end_s1, raw_y), (x_sym_s1, raw_y), dxfattribs={"layer": "A-ANNO-DIMS"})

            msp.add_blockref("HMO_LEVEL_TARGET", (x_sym_s1, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
            elev_str = f"[+{elev_val:.2f} m]" if elev_val > 0 else (f"[{elev_val:.2f} m]" if elev_val < 0 else "[+0.00 m]")
            msp.add_text(f"{l_name} {elev_str}", dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.70}).set_placement(
                (x_sym_s1 + 1.20, tgt_y - 0.25), align=TextEntityAlignment.LEFT
            )

        # J) Rótulo Oficial Vista 1
        vt_x1 = -half_tr + 8.0
        vt_y1 = y_sec1 - 8.0
        r_vt1 = 2.0
        msp.add_circle((vt_x1 + r_vt1, vt_y1), r_vt1, dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_line((vt_x1, vt_y1), (vt_x1 + 2 * r_vt1, vt_y1), dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_text("1", dxfattribs={"layer": "A-ANNO-TITL", "height": 1.2}).set_placement((vt_x1 + r_vt1, vt_y1 + 0.6), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_text("A300", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.9}).set_placement((vt_x1 + r_vt1, vt_y1 - 0.9), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_line((vt_x1 + 2 * r_vt1 + 1.2, vt_y1), (vt_x1 + 55.0, vt_y1), dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_text("SECCIÓN TRANSVERSAL", dxfattribs={"layer": "A-ANNO-TITL", "height": 1.1}).set_placement((vt_x1 + 2 * r_vt1 + 1.6, vt_y1 + 0.4), align=TextEntityAlignment.BOTTOM_LEFT)
        msp.add_text("CROSS SECTION", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.70}).set_placement((vt_x1 + 2 * r_vt1 + 1.6, vt_y1 - 1.2), align=TextEntityAlignment.TOP_LEFT)
        msp.add_text("ESCALA 1:400", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.75}).set_placement((vt_x1 + 55.0, vt_y1 - 1.2), align=TextEntityAlignment.TOP_RIGHT)

        # ---------------------------------------------------------------------
        # VISTA 2: SECCIÓN LONGITUDINAL (LONGITUDINAL SECTION) CON PROFUNDIDAD
        # ---------------------------------------------------------------------
        # A) Terreno Natural y Estratos de Terracería
        msp.add_line((-half_long - 8.0, y_sec2), (half_long + 12.0, y_sec2), dxfattribs={"layer": "A-WALL"})
        # Estrato de terracería compactada / sub-base (-1.20m a -0.20m) con achurado cruzado
        msp.add_lwpolyline([(-half_long, y_sec2 - 1.20), (half_long, y_sec2 - 1.20), (half_long, y_sec2 - 0.20), (-half_long, y_sec2 - 0.20), (-half_long, y_sec2 - 1.20)], dxfattribs={"layer": "S-SLAB"})
        try:
            h_subbase2 = msp.add_hatch(dxfattribs={"layer": "S-SLAB", "color": 8})
            h_subbase2.set_pattern_fill("ANSI37", scale=1.5)
            h_subbase2.paths.add_polyline_path([(-half_long, y_sec2 - 1.20), (half_long, y_sec2 - 1.20), (half_long, y_sec2 - 0.20), (-half_long, y_sec2 - 0.20)], is_closed=True)
        except Exception:
            pass
        # Firme de concreto reforzado (-0.20m a 0.00m)
        msp.add_lwpolyline([(-half_long, y_sec2 - 0.20), (half_long, y_sec2 - 0.20), (half_long, y_sec2), (-half_long, y_sec2), (-half_long, y_sec2 - 0.20)], dxfattribs={"layer": "S-SLAB"})
        try:
            h_firme2 = msp.add_hatch(dxfattribs={"layer": "S-SLAB", "true_color": 0xE2E8F0})
            h_firme2.paths.add_polyline_path([(-half_long, y_sec2 - 0.20), (half_long, y_sec2 - 0.20), (half_long, y_sec2), (-half_long, y_sec2)], is_closed=True)
        except Exception:
            pass

        # B) ELEMENTOS EN PROFUNDIDAD: Muro de fondo longitudinal en el alero
        z_bg_long_top = eaves
        pts_bg_long = [(-half_long, y_sec2), (half_long, y_sec2), (half_long, y_sec2 + z_bg_long_top), (-half_long, y_sec2 + z_bg_long_top), (-half_long, y_sec2)]
        msp.add_lwpolyline(pts_bg_long, dxfattribs={"layer": "A-WALL-BACK"})
        try:
            hatch_bg_l = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT", "true_color": 0xF1F5F9})
            hatch_bg_l.paths.add_polyline_path(pts_bg_long[:-1], is_closed=True)
        except Exception:
            pass
        msp.add_line((-half_long, y_sec2 + z_bg_long_top), (half_long, y_sec2 + z_bg_long_top), dxfattribs={"layer": "A-WALL-BACK"})

        # Juntas verticales de modulación de paneles en el muro de fondo longitudinal
        grids_x_sec = warehouse.calculate_grids().get("Grids_X", [])
        for gx in grids_x_sec:
            xc = gx.coordinate - half_long
            msp.add_line((xc, y_sec2), (xc, y_sec2 + z_bg_long_top), dxfattribs={"layer": "A-WALL-JOINTS"})

        # Marcos / Armaduras transversales visibles en profundidad (Depth Cueing cada crujía)
        for gx in grids_x_sec[1:-1]:
            xc = gx.coordinate - half_long
            # Cuerda transversal en profundidad
            msp.add_line((xc - 0.20, y_sec2), (xc - 0.20, y_sec2 + eaves + 0.50), dxfattribs={"layer": "A-WALL-JOINTS"})
            msp.add_line((xc + 0.20, y_sec2), (xc + 0.20, y_sec2 + eaves + 0.50), dxfattribs={"layer": "A-WALL-JOINTS"})

        # C) Muros testeros cortados en extremos (Ejes 1 y 12) que alcanzan cumbrera con pretil
        msp.add_lwpolyline([(-half_long - 0.30, y_sec2), (-half_long, y_sec2), (-half_long, y_sec2 + h_tot), (-half_long - 0.30, y_sec2 + h_tot), (-half_long - 0.30, y_sec2)], dxfattribs={"layer": "A-WALL-EXTR"})
        msp.add_lwpolyline([(half_long, y_sec2), (half_long + 0.30, y_sec2), (half_long + 0.30, y_sec2 + h_tot), (half_long, y_sec2 + h_tot), (half_long, y_sec2)], dxfattribs={"layer": "A-WALL-EXTR"})

        # D) Armadura longitudinal continua (Open Web Steel Joist)
        joist_top = y_sec2 + z_altura_libre + struct_depth
        joist_bot = y_sec2 + z_altura_libre
        # Cuerdas superior e inferior con espesor
        poly_j_bot = [(-half_long, joist_bot), (half_long, joist_bot), (half_long, joist_bot + chord_th), (-half_long, joist_bot + chord_th), (-half_long, joist_bot)]
        poly_j_top = [(-half_long, joist_top - chord_th), (half_long, joist_top - chord_th), (half_long, joist_top), (-half_long, joist_top), (-half_long, joist_top - chord_th)]
        msp.add_lwpolyline(poly_j_bot, dxfattribs={"layer": "S-ROOF"})
        msp.add_lwpolyline(poly_j_top, dxfattribs={"layer": "S-ROOF"})

        # Diagonales de alma abierta zigzagging entre columnas
        if len(grids_x_sec) > 1:
            for ig in range(len(grids_x_sec) - 1):
                x_b1 = grids_x_sec[ig].coordinate - half_long
                x_b2 = grids_x_sec[ig + 1].coordinate - half_long
                b_span = x_b2 - x_b1
                n_sub = 4
                s_step = b_span / float(n_sub)
                for s in range(n_sub):
                    sx1 = x_b1 + s * s_step
                    sx2 = x_b1 + (s + 1) * s_step
                    if s % 2 == 0:
                        msp.add_line((sx1, joist_bot + chord_th), (sx2, joist_top - chord_th), dxfattribs={"layer": "S-ROOF"})
                    else:
                        msp.add_line((sx1, joist_top - chord_th), (sx2, joist_bot + chord_th), dxfattribs={"layer": "S-ROOF"})
                    msp.add_line((sx2, joist_bot + chord_th), (sx2, joist_top - chord_th), dxfattribs={"layer": "S-ROOF"})

        # Lámina de cubierta superior
        deck_long = [(-half_long - 0.15, joist_top), (half_long + 0.15, joist_top), (half_long + 0.15, joist_top + 0.06), (-half_long - 0.15, joist_top + 0.06), (-half_long - 0.15, joist_top)]
        msp.add_lwpolyline(deck_long, dxfattribs={"layer": "S-ROOF-DECK"})

        # E) Columnas estructurales cortadas en ejes X (sin columnas perimetrales en Tilt-Up)
        is_tu_cad = "tilt" in str(getattr(warehouse, "wall_system", "tilt")).lower()
        col_grids_x = grids_x_sec[1:-1] if (is_tu_cad and len(grids_x_sec) > 2) else grids_x_sec
        for gx in col_grids_x:
            xc = gx.coordinate - half_long
            col_poly = [(xc - 0.25, y_sec2), (xc + 0.25, y_sec2), (xc + 0.25, y_sec2 + z_altura_libre), (xc - 0.25, y_sec2 + z_altura_libre)]
            msp.add_lwpolyline(col_poly + [(xc - 0.25, y_sec2)], dxfattribs={"layer": "S-COLS"})
            try:
                h_col = msp.add_hatch(dxfattribs={"layer": "S-COLS", "true_color": 0x10B981})
                h_col.paths.add_polyline_path(col_poly, is_closed=True)
            except Exception:
                pass
            msp.add_line((xc - 0.40, y_sec2 + z_altura_libre), (xc + 0.40, y_sec2 + z_altura_libre), dxfattribs={"layer": "S-COLS"})
            msp.add_line((xc - 0.35, y_sec2), (xc + 0.35, y_sec2), dxfattribs={"layer": "S-COLS"})

            # Dado y Zapata aislada en cimentación
            msp.add_lwpolyline([(xc - 0.40, y_sec2), (xc + 0.40, y_sec2), (xc + 0.40, y_sec2 - 0.80), (xc - 0.40, y_sec2 - 0.80), (xc - 0.40, y_sec2)], dxfattribs={"layer": "S-FOUND", "linetype": "DASHED"})
            msp.add_lwpolyline([(xc - 1.20, y_sec2 - 0.80), (xc + 1.20, y_sec2 - 0.80), (xc + 1.20, y_sec2 - 1.20), (xc - 1.20, y_sec2 - 1.20), (xc - 1.20, y_sec2 - 0.80)], dxfattribs={"layer": "S-FOUND"})

        # F) Ejes estructurales X (1 a 12) en la parte superior
        y_dim1_s2 = y_sec2 + h_tot + 6.0
        y_dim2_s2 = y_sec2 + h_tot + 10.0
        y_bubble_s2 = y_sec2 + h_tot + 14.0

        for gx in grids_x_sec:
            xc = gx.coordinate - half_long
            msp.add_line((xc, y_sec2 - 1.20), (xc, y_bubble_s2 - 1.6), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins_g = msp.add_blockref("HMO_GRID_BUBBLE", (xc, y_bubble_s2), dxfattribs={"layer": "A-GRID"})
            ins_g.add_auto_attribs({"TAG": gx.name, "NAME": gx.name, "GRID_ID": gx.name})

        # G) Cotas de bahías y cota total longitudinal
        for i_g in range(len(grids_x_sec) - 1):
            x1 = grids_x_sec[i_g].coordinate - half_long
            x2 = grids_x_sec[i_g + 1].coordinate - half_long
            span_m = abs(x2 - x1)
            dim_dist = (x1 + x2) / 2.0
            msp.add_line((x1, y_dim1_s2), (x2, y_dim1_s2), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x1 - 0.3, y_dim1_s2 - 0.3), (x1 + 0.3, y_dim1_s2 + 0.3), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x2 - 0.3, y_dim1_s2 - 0.3), (x2 + 0.3, y_dim1_s2 + 0.3), dxfattribs={"layer": "A-DIMS"})
            msp.add_text(f"{span_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.65}).set_placement((dim_dist, y_dim1_s2 + 0.3), align=TextEntityAlignment.BOTTOM_CENTER)
            ft_val = span_m * 3.28084
            ft_i = int(ft_val)
            in_i = int(round((ft_val - ft_i) * 12))
            msp.add_text(f"{ft_i}' - {in_i}" + chr(34), dxfattribs={"layer": "A-DIMS", "height": 0.50}).set_placement((dim_dist, y_dim1_s2 - 0.6), align=TextEntityAlignment.TOP_CENTER)

        # Cota total
        x_first = grids_x_sec[0].coordinate - half_long
        x_last = grids_x_sec[-1].coordinate - half_long
        tot_m = abs(x_last - x_first)
        dim_tot_x = (x_first + x_last) / 2.0
        msp.add_line((x_first, y_dim2_s2), (x_last, y_dim2_s2), dxfattribs={"layer": "A-DIMS"})
        msp.add_line((x_first - 0.4, y_dim2_s2 - 0.4), (x_first + 0.4, y_dim2_s2 + 0.4), dxfattribs={"layer": "A-DIMS"})
        msp.add_line((x_last - 0.4, y_dim2_s2 - 0.4), (x_last + 0.4, y_dim2_s2 + 0.4), dxfattribs={"layer": "A-DIMS"})
        msp.add_text(f"{tot_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.75}).set_placement((dim_tot_x, y_dim2_s2 + 0.3), align=TextEntityAlignment.BOTTOM_CENTER)
        ft_val = tot_m * 3.28084
        ft_i = int(ft_val)
        in_i = int(round((ft_val - ft_i) * 12))
        msp.add_text(f"{ft_i}' - {in_i}" + chr(34), dxfattribs={"layer": "A-DIMS", "height": 0.50}).set_placement((dim_tot_x, y_dim2_s2 - 0.6), align=TextEntityAlignment.TOP_CENTER)

        # H) Tags arquitectónicos
        ins_w2 = msp.add_blockref("HMO_TAG_MURO", (0.0, y_sec2 + 5.0), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_w2.add_auto_attribs({"TAG": "W-01"})
        ins_r2 = msp.add_blockref("HMO_TAG_MURO", (-half_long * 0.72, y_sec2 + z_altura_libre + struct_depth + 1.2), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_r2.add_auto_attribs({"TAG": "R-01"})
        ins_f2 = msp.add_blockref("HMO_TAG_FIRME", (half_long * 0.15, y_sec2 + 1.8), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_f2.add_auto_attribs({"TAG": "F-01"})

        # I) Niveles oficiales en extremo derecho
        raw_lvls_s2 = [
            ("NIVEL ANDÉN", y_sec2 - 1.20, -1.20),
            ("NPT±0.00", y_sec2, 0.00),
            ("ALTURA LIBRE", y_sec2 + z_altura_libre, z_altura_libre),
            ("NSC - ROOF LEVEL", y_sec2 + ridge, ridge),
            ("NSM - NIVEL SUPERIOR DE MURO", y_sec2 + h_tot, h_tot),
        ]
        sorted_s2 = sorted(raw_lvls_s2, key=lambda it: it[1])
        target_ys_s2 = [it[1] for it in sorted_s2]
        min_gap_s2 = 0.85
        for i in range(1, len(sorted_s2)):
            if (target_ys_s2[i] - target_ys_s2[i - 1]) < min_gap_s2:
                target_ys_s2[i] = target_ys_s2[i - 1] + min_gap_s2

        x_end_s2 = half_long + 4.0
        x_jog_s2 = half_long + 5.5
        x_sym_s2 = half_long + 7.5
        for i, (l_name, raw_y, elev_val) in enumerate(sorted_s2):
            tgt_y = target_ys_s2[i]
            msp.add_line((-half_long - 3.0, raw_y), (x_end_s2, raw_y), dxfattribs={"layer": "A-ANNO-DIMS", "linetype": "DASHED"})
            if abs(tgt_y - raw_y) > 0.08:
                msp.add_line((x_end_s2, raw_y), (x_jog_s2, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
                msp.add_line((x_jog_s2, tgt_y), (x_sym_s2, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
            else:
                msp.add_line((x_end_s2, raw_y), (x_sym_s2, raw_y), dxfattribs={"layer": "A-ANNO-DIMS"})

            msp.add_blockref("HMO_LEVEL_TARGET", (x_sym_s2, tgt_y), dxfattribs={"layer": "A-ANNO-DIMS"})
            elev_str = f"[+{elev_val:.2f} m]" if elev_val > 0 else (f"[{elev_val:.2f} m]" if elev_val < 0 else "[+0.00 m]")
            msp.add_text(f"{l_name} {elev_str}", dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.70}).set_placement(
                (x_sym_s2 + 1.20, tgt_y - 0.25), align=TextEntityAlignment.LEFT
            )

        # J) Rótulo Oficial Vista 2
        vt_x2 = -half_long + 8.0
        vt_y2 = y_sec2 - 8.0
        r_vt2 = 2.0
        msp.add_circle((vt_x2 + r_vt2, vt_y2), r_vt2, dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_line((vt_x2, vt_y2), (vt_x2 + 2 * r_vt2, vt_y2), dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_text("2", dxfattribs={"layer": "A-ANNO-TITL", "height": 1.2}).set_placement((vt_x2 + r_vt2, vt_y2 + 0.6), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_text("A300", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.9}).set_placement((vt_x2 + r_vt2, vt_y2 - 0.9), align=TextEntityAlignment.MIDDLE_CENTER)
        msp.add_line((vt_x2 + 2 * r_vt2 + 1.2, vt_y2), (vt_x2 + 55.0, vt_y2), dxfattribs={"layer": "A-ANNO-TITL"})
        msp.add_text("SECCIÓN LONGITUDINAL", dxfattribs={"layer": "A-ANNO-TITL", "height": 1.1}).set_placement((vt_x2 + 2 * r_vt2 + 1.6, vt_y2 + 0.4), align=TextEntityAlignment.BOTTOM_LEFT)
        msp.add_text("LONGITUDINAL SECTION", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.70}).set_placement((vt_x2 + 2 * r_vt2 + 1.6, vt_y2 - 1.2), align=TextEntityAlignment.TOP_LEFT)
        msp.add_text("ESCALA 1:400", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.75}).set_placement((vt_x2 + 55.0, vt_y2 - 1.2), align=TextEntityAlignment.TOP_RIGHT)

    else:
        # =====================================================================
        # MODELSPACE: PLANTA ARQUITECTÓNICA A100 (FLOOR PLAN)
        # =====================================================================
        grids = warehouse.calculate_grids()
        grids_x = grids["Grids_X"]
        grids_y = grids["Grids_Y"]
        ext_top = 24.8
        ext_left = 24.8
        ext_bottom = 1.8
        ext_right = 1.8

        for g in grids_x:
            x = float(g.coordinate)
            msp.add_line((x, -ext_bottom), (x, l + ext_top), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (x, l + ext_top), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        for g in grids_y:
            y = float(g.coordinate)
            msp.add_line((-ext_left, y), (w + ext_right, y), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
            ins = msp.add_blockref("HMO_GRID_BUBBLE", (-ext_left, y), dxfattribs={"layer": "A-GRID-BUBBLE"})
            ins.add_auto_attribs({"TAG": g.name, "NAME": g.name})

        # Cotas dobles
        tick_len = 0.50
        y_dim_bay = l + 12.8
        y_dim_tot = l + 18.0
        if len(grids_x) > 1:
            x_first = grids_x[0].coordinate
            x_last = grids_x[-1].coordinate
            msp.add_line((x_first, y_dim_bay), (x_last, y_dim_bay), dxfattribs={"layer": "A-DIMS"})
            for i in range(len(grids_x) - 1):
                xa = grids_x[i].coordinate
                xb = grids_x[i + 1].coordinate
                msp.add_line((xa - tick_len, y_dim_bay - tick_len), (xa + tick_len, y_dim_bay + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xb - tick_len, y_dim_bay - tick_len), (xb + tick_len, y_dim_bay + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xa, l), (xa, y_dim_bay + 0.8), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((xb, l), (xb, y_dim_bay + 0.8), dxfattribs={"layer": "A-DIMS"})
                dist_m = abs(xb - xa)
                mid_x = (xa + xb) / 2.0
                msp.add_text(f"{dist_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.85}).set_placement(
                    (mid_x, y_dim_bay + 0.45), align=TextEntityAlignment.BOTTOM_CENTER
                )
                msp.add_text(meters_to_feet_inches(dist_m), dxfattribs={"layer": "A-DIMS", "height": 0.70}).set_placement(
                    (mid_x, y_dim_bay - 0.40), align=TextEntityAlignment.TOP_CENTER
                )
            msp.add_line((x_first, y_dim_tot), (x_last, y_dim_tot), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_first - tick_len, y_dim_tot - tick_len), (x_first + tick_len, y_dim_tot + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_last - tick_len, y_dim_tot - tick_len), (x_last + tick_len, y_dim_tot + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_first, l), (x_first, y_dim_tot + 0.8), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_last, l), (x_last, y_dim_tot + 0.8), dxfattribs={"layer": "A-DIMS"})
            tot_w = abs(x_last - x_first)
            msp.add_text(f"{tot_w:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.95}).set_placement(
                (w / 2.0, y_dim_tot + 0.45), align=TextEntityAlignment.BOTTOM_CENTER
            )
            msp.add_text(meters_to_feet_inches(tot_w), dxfattribs={"layer": "A-DIMS", "height": 0.75}).set_placement(
                (w / 2.0, y_dim_tot - 0.40), align=TextEntityAlignment.TOP_CENTER
            )

        x_dim_bay = -12.8
        x_dim_tot = -18.0
        if len(grids_y) > 1:
            y_first = grids_y[0].coordinate
            y_last = grids_y[-1].coordinate
            msp.add_line((x_dim_bay, y_first), (x_dim_bay, y_last), dxfattribs={"layer": "A-DIMS"})
            for i in range(len(grids_y) - 1):
                ya = grids_y[i].coordinate
                yb = grids_y[i + 1].coordinate
                msp.add_line((x_dim_bay - tick_len, ya - tick_len), (x_dim_bay + tick_len, ya + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((x_dim_bay - tick_len, yb - tick_len), (x_dim_bay + tick_len, yb + tick_len), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((0, ya), (x_dim_bay - 0.8, ya), dxfattribs={"layer": "A-DIMS"})
                msp.add_line((0, yb), (x_dim_bay - 0.8, yb), dxfattribs={"layer": "A-DIMS"})
                dist_m = abs(yb - ya)
                mid_y = (ya + yb) / 2.0
                t1 = msp.add_text(f"{dist_m:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.85, "rotation": 90.0})
                t1.set_placement((x_dim_bay - 0.45, mid_y), align=TextEntityAlignment.BOTTOM_CENTER)
                t2 = msp.add_text(meters_to_feet_inches(dist_m), dxfattribs={"layer": "A-DIMS", "height": 0.70, "rotation": 90.0})
                t2.set_placement((x_dim_bay + 0.40, mid_y), align=TextEntityAlignment.TOP_CENTER)
            msp.add_line((x_dim_tot, y_first), (x_dim_tot, y_last), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_dim_tot - tick_len, y_first - tick_len), (x_dim_tot + tick_len, y_first + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((x_dim_tot - tick_len, y_last - tick_len), (x_dim_tot + tick_len, y_last + tick_len), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((0, y_first), (x_dim_tot - 0.8, y_first), dxfattribs={"layer": "A-DIMS"})
            msp.add_line((0, y_last), (x_dim_tot - 0.8, y_last), dxfattribs={"layer": "A-DIMS"})
            tot_l = abs(y_last - y_first)
            t_tot1 = msp.add_text(f"{tot_l:.2f} m", dxfattribs={"layer": "A-DIMS", "height": 0.95, "rotation": 90.0})
            t_tot1.set_placement((x_dim_tot - 0.45, l / 2.0), align=TextEntityAlignment.BOTTOM_CENTER)
            t_tot2 = msp.add_text(meters_to_feet_inches(tot_l), dxfattribs={"layer": "A-DIMS", "height": 0.75, "rotation": 90.0})
            t_tot2.set_placement((x_dim_tot + 0.40, l / 2.0), align=TextEntityAlignment.TOP_CENTER)

        # Muros perimetrales
        perimeter_walls = warehouse.calculate_perimeter_walls()
        for wall in perimeter_walls:
            for panel in wall.get("panels", []):
                poly = list(panel["poly"])
                poly_closed = poly + [poly[0]]
                msp.add_lwpolyline(poly_closed, dxfattribs={"layer": "A-WALL-EXTR"})
            for j_start, j_end in wall.get("joints", []):
                msp.add_line(j_start, j_end, dxfattribs={"layer": "A-WALL-JOINTS"})

        # Columnas estructurales
        columns = warehouse.calculate_columns()
        prim_spec = getattr(warehouse, 'selected_primary_col', 'HMO_HSS_COLUMN: HSS_0.50m')
        sec_spec = getattr(warehouse, 'selected_secundary_col', 'HMO_IPR_COLUMN: IPR_0.40m')
        prim_dim = _get_dim(prim_spec, 0.40)
        sec_dim = _get_dim(sec_spec, 0.30)
        is_prim_ipr = "ipr" in str(prim_spec).lower()
        is_sec_ipr = "ipr" in str(sec_spec).lower()

        for col in columns:
            cx_col = float(col["x"])
            cy_col = float(col["y"])
            is_prim = col.get("is_primary", True)
            sz = prim_dim if is_prim else sec_dim
            is_ipr = is_prim_ipr if is_prim else is_sec_ipr
            col_layer = "S-COLS" if is_prim else "S-COLS-SEC"
            blk_name = "HMO_COL_IPR" if is_ipr else "HMO_COL_RECT"
            msp.add_blockref(blk_name, (cx_col, cy_col), dxfattribs={
                "layer": col_layer,
                "xscale": sz,
                "yscale": sz
            })

        # Cumbrera
        if w <= l:
            msp.add_line((w / 2.0, 0), (w / 2.0, l), dxfattribs={"layer": "A-ROOF-RIDGE"})
        else:
            msp.add_line((0, l / 2.0), (w, l / 2.0), dxfattribs={"layer": "A-ROOF-RIDGE"})

        # Tags de Muro W-01 con líderes
        add_tag_with_leader((w * 0.30, l), (w * 0.30, l + 4.2), "W-01", block_name="HMO_TAG_MURO", push_dir=(0.0, 1.0))
        add_tag_with_leader((w * 0.70, 0), (w * 0.70, -4.2), "W-01", block_name="HMO_TAG_MURO", push_dir=(0.0, -1.0))
        add_tag_with_leader((0, l * 0.25), (-4.2, l * 0.25), "W-01", block_name="HMO_TAG_MURO", push_dir=(-1.0, 0.0))
        add_tag_with_leader((w, l * 0.50), (w + 4.2, l * 0.50), "W-01", block_name="HMO_TAG_MURO", push_dir=(1.0, 0.0))

        # Tag de Firme P-01
        ins_f = msp.add_blockref("HMO_TAG_FIRME", (w / 2.0, l / 2.0), dxfattribs={"layer": "A-ANNO-TAGS"})
        ins_f.add_auto_attribs({"TAG": "P-01"})

        # Símbolos de corte
        y_cut1 = l * 0.50
        p_head1 = (-6.4, y_cut1)
        p_tail1 = (w + 8.8, y_cut1)
        msp.add_line(p_head1, p_tail1, dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHED"})
        ins_c1 = msp.add_blockref("HMO_SEC_HEAD", p_head1, dxfattribs={"layer": "A-ANNO-SECT", "rotation": 0.0})
        ins_c1.add_auto_attribs({"DETAIL": "1", "SHEET": "A300"})
        msp.add_line((p_tail1[0], p_tail1[1] - 1.4), (p_tail1[0], p_tail1[1] + 1.4), dxfattribs={"layer": "A-ANNO-SECT"})

        x_cut2 = w * 0.50 + 1.2
        p_head2 = (x_cut2, l + 6.4)
        p_tail2 = (x_cut2, -9.6)
        msp.add_line(p_head2, p_tail2, dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHED"})
        ins_c2 = msp.add_blockref("HMO_SEC_HEAD", p_head2, dxfattribs={"layer": "A-ANNO-SECT", "rotation": -90.0})
        ins_c2.add_auto_attribs({"DETAIL": "2", "SHEET": "A300"})
        msp.add_line((p_tail2[0] - 1.4, p_tail2[1]), (p_tail2[0] + 1.4, p_tail2[1]), dxfattribs={"layer": "A-ANNO-SECT"})

        # Símbolos de elevación
        ins_e1 = msp.add_blockref("HMO_ELEV_MARK", (w * 0.44, l + 6.4), dxfattribs={"layer": "A-ANNO-ELEV", "rotation": 180.0})
        ins_e1.add_auto_attribs({"DETAIL": "1", "SHEET": "A200"})
        ins_e2 = msp.add_blockref("HMO_ELEV_MARK", (-6.4, l * 0.62), dxfattribs={"layer": "A-ANNO-ELEV", "rotation": -90.0})
        ins_e2.add_auto_attribs({"DETAIL": "2", "SHEET": "A200"})
        ins_e3 = msp.add_blockref("HMO_ELEV_MARK", (w + 8.8, l * 0.50), dxfattribs={"layer": "A-ANNO-ELEV", "rotation": 90.0})
        ins_e3.add_auto_attribs({"DETAIL": "3", "SHEET": "A200"})
        ins_e4 = msp.add_blockref("HMO_ELEV_MARK", (w * 0.50, -9.6), dxfattribs={"layer": "A-ANNO-ELEV", "rotation": 0.0})
        ins_e4.add_auto_attribs({"DETAIL": "4", "SHEET": "A200"})

    # =========================================================================
    # 2. ESPACIO PAPEL / LAYOUT1 (Lámina Oficial ARCH D 36x24 in / 90x60 cm)
    # =========================================================================
    lay = doc.layouts.get("Layout1")
    doc.header["$TILEMODE"] = 0
    doc.layouts.set_active_layout("Layout1")

    lay.page_setup(
        size=(36.0, 24.0),
        margins=(0, 0, 0, 0),
        units="inch",
        offset=(0.086615, -0.480315),
        rotation=0,
        scale=(1.0, 0.0254),
        name="ARCH D (36.00 x 24.00 Inches)",
        device="DWG To PDF.pc3"
    )
    lay.set_plot_type(1)  # 1 = Extents

    dxf_l = lay.dxf_layout.dxf
    dxf_l.page_setup_name = ""
    dxf_l.plot_configuration_file = "DWG To PDF.pc3"
    dxf_l.paper_size = "ARCH D (36.00 x 24.00 Inches)"
    dxf_l.plot_paper_units = 0
    dxf_l.scale_numerator = 1.0
    dxf_l.scale_denominator = 0.0254
    dxf_l.standard_scale_type = 16
    dxf_l.current_style_sheet = ""
    dxf_l.plot_layout_flags = 1 | 4 | 32 | 128 | 512
    dxf_l.shade_plot_mode = 0
    dxf_l.shade_plot_resolution_level = 0
    dxf_l.shade_plot_custom_dpi = 50

    scale_x = 900.0 / 914.4 / 1000.0
    scale_y = 600.0 / 609.6 / 1000.0

    def pt_to_cad(x_mm, y_mm):
        return (x_mm * scale_x, 0.600 - (y_mm * scale_y))

    # A) Bordes y márgenes de la lámina (0.90 x 0.60 m)
    lay.add_lwpolyline([(0, 0), (0.90, 0), (0.90, 0.60), (0, 0.60), (0, 0)], dxfattribs={"layer": "A-BORD"})
    lay.add_lwpolyline([(0.015, 0.010), (0.885, 0.010), (0.885, 0.590), (0.015, 0.590), (0.015, 0.010)], dxfattribs={"layer": "A-BORD"})

    # B) Trazos vectoriales del membrete oficial
    for stroke in VECTOR_STROKES:
        pts = stroke.get("pts", [])
        polyline_pts = []
        for cmd, pt in pts:
            if cmd == 'm' and pt:
                if len(polyline_pts) > 1:
                    lay.add_lwpolyline(polyline_pts, dxfattribs={"layer": "A-TTLB"})
                polyline_pts = [pt_to_cad(pt[0], pt[1])]
            elif cmd == 'l' and pt:
                polyline_pts.append(pt_to_cad(pt[0], pt[1]))
        if len(polyline_pts) > 1:
            lay.add_lwpolyline(polyline_pts, dxfattribs={"layer": "A-TTLB"})

    # C) Rellenos vectoriales
    for f in VECTOR_FILLS:
        col = f.get("color", [])
        if col and len(col) >= 3 and abs(col[0] - 0.902) < 0.05 and abs(col[1] - 0.353) < 0.05:
            continue
        pts = f.get("pts", [])
        poly_pts = []
        for cmd, pt in pts:
            if cmd in ('m', 'l') and pt:
                poly_pts.append(pt_to_cad(pt[0], pt[1]))
        if len(poly_pts) > 2:
            if poly_pts[0] != poly_pts[-1]:
                poly_pts.append(poly_pts[0])
            lay.add_lwpolyline(poly_pts, dxfattribs={"layer": "A-TTLB"})

    # C2) Isotipo Oficial Hermosillo
    logo_jpg = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "hermosillo_logo_cad.jpg"))
    if not os.path.exists(logo_jpg):
        logo_png = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "hermosillo_logo_trimmed.png"))
        if not os.path.exists(logo_png):
            logo_png = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "Hermosillo-All-Logos-RGB-15.png"))
        if os.path.exists(logo_png):
            try:
                from PIL import Image
                im_p = Image.open(logo_png)
                if im_p.mode == "RGBA":
                    bg = Image.new("RGB", im_p.size, (255, 255, 255))
                    bg.paste(im_p, mask=im_p.split()[3])
                else:
                    bg = im_p.convert("RGB")
                os.makedirs(os.path.dirname(logo_jpg), exist_ok=True)
                bg.save(logo_jpg, "JPEG", quality=95)
            except Exception as e:
                print(f"[CAD Exporter] Error preparando logo CAD: {e}")
    if os.path.exists(logo_jpg):
        try:
            from PIL import Image
            with Image.open(logo_jpg) as _im:
                _px_size = _im.size
            img_def = doc.add_image_def(filename=logo_jpg, size_in_pixel=_px_size)
            lay.add_image(image_def=img_def, insert=(0.7957, 0.5538, 0.0), size_in_units=(0.0256, 0.0208))
        except Exception as e:
            print(f"[CAD Exporter] Error insertando imagen de logo: {e}")

    # D) Rótulos fijos en márgenes
    for x_txt in (0.125, 0.35, 0.55, 0.70):
        lay.add_text("4  3  2  1", dxfattribs={"layer": "A-TTLB", "height": 0.0025}).set_placement(
            (x_txt, 0.592), align=TextEntityAlignment.MIDDLE_CENTER
        )
        lay.add_text("4  3  2  1", dxfattribs={"layer": "A-TTLB", "height": 0.0025}).set_placement(
            (x_txt, 0.006), align=TextEntityAlignment.MIDDLE_CENTER
        )

    for y_txt, lbl in [(0.52, "A"), (0.38, "B"), (0.24, "C"), (0.10, "D")]:
        lay.add_text(lbl, dxfattribs={"layer": "A-TTLB", "height": 0.0025}).set_placement(
            (0.008, y_txt), align=TextEntityAlignment.MIDDLE_CENTER
        )

    # E) Dirección Corporativa
    addr_lines = [
        (0.5720, "BLVD. ANTONIO L. RODRIGUEZ 2100,"),
        (0.5678, "EDIFICIO BH, PISO 16 - 01"),
        (0.5636, "COL. SANTA MARIA MTY, N.L. C.P. 64650"),
        (0.5594, "TEL: +52 (81) 8151-5000"),
        (0.5552, "WWW.HERMOSILLO.COM"),
    ]
    for y_m, line in addr_lines:
        lay.add_text(line, dxfattribs={"layer": "A-TTLB", "height": 0.0016}).set_placement(
            (0.8581, y_m), align=TextEntityAlignment.MIDDLE_CENTER
        )

    # F) Notas Generales (GENERAL NOTES)
    lay.add_text("GENERAL NOTES:", dxfattribs={"layer": "A-NOTE", "height": 0.0024}).set_placement(
        (0.787, 0.530), align=TextEntityAlignment.LEFT
    )
    sp_notes = [
        (0.522, "1. Dimensiones en metros."),
        (0.518, "2. Niveles en metros."),
        (0.514, "3. N.P.T. ±0.00 es igual a"),
        (0.510, "4. Es responsabilidad del contratista verificar en obra"),
        (0.506, "   especificaciones y cantidades antes de producción."),
        (0.502, "5. Contratista obligado a apegarse al proyecto ejecutivo."),
        (0.498, "6. En discrepancia, el idioma español y sistema"),
        (0.494, "   métrico rigen siempre lo especificado en plano."),
        (0.490, "7. Consultar discrepancias con depto de diseño."),
        (0.486, "8. Revisar siempre la escala indicada en plano."),
        (0.482, "9. Dibujo de uso exclusivo para lo que indique."),
    ]
    for y_m, note in sp_notes:
        lay.add_text(note, dxfattribs={"layer": "A-NOTE", "height": 0.0019}).set_placement(
            (0.787, y_m), align=TextEntityAlignment.LEFT
        )

    en_notes = [
        (0.445, "1. Dimensions in meters."),
        (0.441, "2. Levels in meters."),
        (0.437, "3. The dimensions in meters rule the drawing."),
        (0.433, "4. NPT +0.00 is equal to"),
        (0.429, "5. Contractor must verify on site all measurements."),
        (0.425, "6. All specifications shown are suggestions."),
        (0.421, "7. Contractor obliged to ensure correct execution."),
        (0.417, "8. In case of discrepancy, Spanish metric rules."),
        (0.413, "9. Consult discrepancies with design department."),
        (0.409, "10. Always check the scale indicated in drawing."),
        (0.405, "11. Drawing for exclusive use of indicated scope."),
    ]
    for y_m, note in en_notes:
        lay.add_text(note, dxfattribs={"layer": "A-NOTE", "height": 0.0016}).set_placement(
            (0.787, y_m), align=TextEntityAlignment.LEFT
        )

    # G) Tabla de Revisiones
    lay.add_text("REV #", dxfattribs={"layer": "A-TTLB", "height": 0.0018}).set_placement(
        (0.7903, 0.2689), align=TextEntityAlignment.MIDDLE_CENTER
    )
    lay.add_text("DATE", dxfattribs={"layer": "A-TTLB", "height": 0.0018}).set_placement(
        (0.8091, 0.2689), align=TextEntityAlignment.MIDDLE_CENTER
    )
    lay.add_text("REVISION TITLE", dxfattribs={"layer": "A-TTLB", "height": 0.0018}).set_placement(
        (0.8520, 0.2689), align=TextEntityAlignment.MIDDLE_CENTER
    )

    # H) Metadatos del Proyecto y Lámina
    proj_name = info.get("project_name") or getattr(warehouse, "project_name", "HMO_NAVE_INDUSTRIAL_01")
    clave = info.get("clave") or getattr(warehouse, "clave", "##")
    c_addr = info.get("client_address") or "DIRECCION DEL CLIENTE"
    p_no = info.get("project_number") or clave
    drawn = info.get("drawn_by") or "AC"
    checked = info.get("checked_by") or "CC"
    acc = info.get("acc_uploaded") or "NOT UPLOADED"
    s_title = info.get("sheet_title") or info.get("sheet_name") or ("ROOF PLAN" if is_roof_plan else ("ARCHITECTURAL FACADES" if is_a200 else ("ARCHITECTURAL SECTIONS" if is_a300 else "ARCHITECTURAL PLAN")))
    s_num = info.get("sheet_number") or "A100"
    rev = str(info.get("revision", "0"))

    # PROJECT TITLE
    lay.add_text("PROJECT TITLE:", dxfattribs={"layer": "A-TTLB", "height": 0.0018}).set_placement(
        (0.7865, 0.1895), align=TextEntityAlignment.LEFT
    )
    lay.add_text(proj_name, dxfattribs={"layer": "A-TTLB", "height": 0.0030}).set_placement(
        (0.8333, 0.1785), align=TextEntityAlignment.MIDDLE_CENTER
    )

    # Filas de Metadatos
    lay.add_text(f"PROJECT NO:  {p_no}", dxfattribs={"layer": "A-TTLB", "height": 0.0020}).set_placement(
        (0.7865, 0.1660), align=TextEntityAlignment.LEFT
    )
    lay.add_text(f"DRAWN BY:    {drawn}", dxfattribs={"layer": "A-TTLB", "height": 0.0020}).set_placement(
        (0.7865, 0.1609), align=TextEntityAlignment.LEFT
    )
    lay.add_text(f"CHECKED BY:  {checked}", dxfattribs={"layer": "A-TTLB", "height": 0.0020}).set_placement(
        (0.7865, 0.1556), align=TextEntityAlignment.LEFT
    )
    lay.add_text(f"ACC UPLOADED: {acc}", dxfattribs={"layer": "A-TTLB", "height": 0.0020}).set_placement(
        (0.7865, 0.1504), align=TextEntityAlignment.LEFT
    )

    # DIRECCIÓN CLIENTE
    lay.add_text(c_addr, dxfattribs={"layer": "A-TTLB", "height": 0.0028}).set_placement(
        (0.8333, 0.1235), align=TextEntityAlignment.MIDDLE_CENTER
    )

    # SHEET TITLE
    lay.add_text("SHEET TITLE:", dxfattribs={"layer": "A-TTLB", "height": 0.0018}).set_placement(
        (0.7865, 0.0935), align=TextEntityAlignment.LEFT
    )
    lay.add_text(s_title, dxfattribs={"layer": "A-TTLB", "height": 0.0032}).set_placement(
        (0.8333, 0.0765), align=TextEntityAlignment.MIDDLE_CENTER
    )

    # SHEET NO, REV y DWG CODE (centrado milimétrico en sus respectivas casillas de Arch D)
    lay.add_text("00", dxfattribs={"layer": "A-TTLB", "height": 0.0045}).set_placement(
        (0.8087, 0.0380), align=TextEntityAlignment.MIDDLE_CENTER
    )
    lay.add_text(s_num, dxfattribs={"layer": "A-TTLB", "height": 0.0060}).set_placement(
        (0.8583, 0.0460), align=TextEntityAlignment.MIDDLE_CENTER
    )
    lay.add_text(rev, dxfattribs={"layer": "A-TTLB", "height": 0.0028}).set_placement(
        (0.8583, 0.0260), align=TextEntityAlignment.MIDDLE_CENTER
    )

    # TABLAS LATERALES: ÁREAS, NOTAS, SIMBOLOGÍA Y PLANOS DE REFERENCIA
    tab_x = 0.6550
    tab_w = 0.1030

    if is_planar:
        # 1. TABLA DE ÁREAS (Sólo en plantas)
        y_ta = 0.2500
        h_ta = 0.0190
        lay.add_lwpolyline([(tab_x, y_ta), (tab_x + tab_w, y_ta), (tab_x + tab_w, y_ta - h_ta), (tab_x, y_ta - h_ta), (tab_x, y_ta)], dxfattribs={"layer": "A-TABL"})
        lay.add_line((tab_x, y_ta - 0.0065), (tab_x + tab_w, y_ta - 0.0065), dxfattribs={"layer": "A-TABL"})
        lay.add_text("TABLA DE AREAS / AREA SCHEDULES", dxfattribs={"layer": "A-TABL", "height": 0.0022}).set_placement(
            (tab_x + tab_w / 2.0, y_ta - 0.0042), align=TextEntityAlignment.MIDDLE_CENTER
        )
        lay.add_text(f"EDIFICIO PRINCIPAL (BUILDING 01)", dxfattribs={"layer": "A-TABL", "height": 0.0017}).set_placement(
            (tab_x + tab_w / 2.0, y_ta - 0.0095), align=TextEntityAlignment.MIDDLE_CENTER
        )
        area_m2 = w * l
        area_sqft = area_m2 * 10.7639
        lay.add_text("PLANTA BAJA", dxfattribs={"layer": "A-TABL", "height": 0.0018}).set_placement(
            (tab_x + 0.002, y_ta - 0.0155), align=TextEntityAlignment.LEFT
        )
        lay.add_text(f"{area_m2:,.2f} m2  <{area_sqft:,.0f} SF>", dxfattribs={"layer": "A-TABL", "height": 0.0018}).set_placement(
            (tab_x + tab_w - 0.002, y_ta - 0.0155), align=TextEntityAlignment.RIGHT
        )

        # 2. CUADRO DE NOTAS DE DISEÑO (PLANOS ARQUITECTÓNICOS DE PLANTA)
        y_tn = 0.2240
        h_tn = 0.0330
        lay.add_lwpolyline([(tab_x, y_tn), (tab_x + tab_w, y_tn), (tab_x + tab_w, y_tn - h_tn), (tab_x, y_tn - h_tn), (tab_x, y_tn)], dxfattribs={"layer": "A-TABL"})
        lay.add_line((tab_x, y_tn - 0.0065), (tab_x + tab_w, y_tn - 0.0065), dxfattribs={"layer": "A-TABL"})
        lay.add_text("NOTAS / NOTES", dxfattribs={"layer": "A-TABL", "height": 0.0022}).set_placement(
            (tab_x + tab_w / 2.0, y_tn - 0.0042), align=TextEntityAlignment.MIDDLE_CENTER
        )
        lay.add_text("1. REFERENCIAS DE DISEÑO EN BASE A PLANO ARCHITECTURAL PLAN", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0115), align=TextEntityAlignment.LEFT)
        lay.add_text("   PROPORCIONADO POR CLIENTE.", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0145), align=TextEntityAlignment.LEFT)
        lay.add_text("2. TIPOS DE MURO:", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0195), align=TextEntityAlignment.LEFT)
        ws_str = getattr(warehouse, 'wall_system', 'tilt').upper()
        lay.add_text(f"   W-01 MURO {ws_str} EN ESPESOR 9.25 IN", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0235), align=TextEntityAlignment.LEFT)
        y_sym_top = 0.1840
    else:
        # CUADRO DE NOTAS DE DISEÑO PARA A200 Y A300 (ELEVACIONES Y SECCIONES)
        y_tn = 0.2500
        h_tn = 0.0380
        lay.add_lwpolyline([(tab_x, y_tn), (tab_x + tab_w, y_tn), (tab_x + tab_w, y_tn - h_tn), (tab_x, y_tn - h_tn), (tab_x, y_tn)], dxfattribs={"layer": "A-TABL"})
        lay.add_line((tab_x, y_tn - 0.0065), (tab_x + tab_w, y_tn - 0.0065), dxfattribs={"layer": "A-TABL"})
        lay.add_text("NOTAS / NOTES", dxfattribs={"layer": "A-TABL", "height": 0.0022}).set_placement(
            (tab_x + tab_w / 2.0, y_tn - 0.0042), align=TextEntityAlignment.MIDDLE_CENTER
        )
        lay.add_text('1. REFERENCIA DE DISEÑO EN BASE A PLANO "2026-10-23_SD Set"', dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0115), align=TextEntityAlignment.LEFT)
        lay.add_text("   PROPORCIONADO POR CLIENTE (PROVIDED BY THE CLIENT).", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0145), align=TextEntityAlignment.LEFT)
        lay.add_text("2. LA CIMENTACION SOLAMENTE ES ILUSTRATIVA.", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0195), align=TextEntityAlignment.LEFT)
        lay.add_text("   (FOUNDATION IS FOR ILLUSTRATION PURPOSES ONLY).", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0225), align=TextEntityAlignment.LEFT)
        ws_str = getattr(warehouse, 'wall_system', 'tilt').upper()
        lay.add_text(f"3. SISTEMA DE MUROS: W-01 MURO {ws_str}.", dxfattribs={"layer": "A-TABL", "height": 0.0015}).set_placement((tab_x + 0.002, y_tn - 0.0275), align=TextEntityAlignment.LEFT)
        y_sym_top = y_tn - h_tn - 0.0060

    # 3. SIMBOLOGÍA / ICON LEGEND
    if is_a200:
        sheet_symbols = [
            ("±0.00", "NIVEL DE PISO TERMINADO"),
            ("NAL", "NIVEL DE ALTURA LIBRE"),
            ("NSC", "NIVEL SUPERIOR DE CUBIERTA"),
            ("NSM", "NIVEL SUPERIOR DE MURO"),
            ("A", "INDICA EJE"),
            ("A", "INDICA SECCIÓN"),
            ("D-00", "TIPO DE CORTINA"),
            ("W-01", "TIPO DE MURO"),
            ("D-00", "TIPO DE PUERTA"),
        ]
    elif is_a300:
        sheet_symbols = [
            ("±0.00", "NIVEL DE PISO TERMINADO"),
            ("NA", "NIVEL DE ARRASTRE"),
            ("NAL", "NIVEL DE ALTURA LIBRE"),
            ("NSC", "NIVEL SUPERIOR DE CUBIERTA"),
            ("A", "INDICA EJE"),
            ("A", "INDICA SECCIÓN"),
            ("5.0%", "PORCENTAJE DE PENDIENTE"),
            ("R-01", "TIPO DE CUBIERTA"),
            ("F-01", "TIPO DE FIRME"),
            ("W-01", "TIPO DE MURO"),
        ]
    else:
        raw_sym_items = get_active_sheet_symbols(s_num, warehouse)
        sheet_symbols = []
        seen_syms = set()
        for it in raw_sym_items:
            if isinstance(it.tag_txt, (tuple, list)):
                code = str(it.tag_txt[0])
            elif it.tag_txt:
                code = str(it.tag_txt)
            else:
                code = it.id.upper()

            if code == "SECCION":
                code = "1 / A300" if s_num in ("A100", "A110", "A120") else "A"
            elif code == "ELEVACION":
                code = "01 / A200"
            elif code == "PENDIENTE":
                code = f"{getattr(warehouse, 'slope_percent', 5.0):.1f}%"
            elif code == "W-00":
                code = "W-01"
            elif code == "F-00":
                code = "F-01"
            elif code == "R-00":
                code = "R-01"
            elif code == "BP-00":
                code = "BP-01"
            elif code == "CP-00":
                code = "CP-01"
            elif code == "A":
                code = "EJE"

            desc = it.desc_es.upper()
            if (code, desc) not in seen_syms:
                seen_syms.add((code, desc))
                sheet_symbols.append((code, desc))

    row_h_sym = 0.0055
    h_ts = 0.0080 + max(1, len(sheet_symbols)) * row_h_sym
    y_ts = y_sym_top
    lay.add_lwpolyline([(tab_x, y_ts), (tab_x + tab_w, y_ts), (tab_x + tab_w, y_ts - h_ts), (tab_x, y_ts - h_ts), (tab_x, y_ts)], dxfattribs={"layer": "A-TABL"})
    lay.add_line((tab_x, y_ts - 0.0065), (tab_x + tab_w, y_ts - 0.0065), dxfattribs={"layer": "A-TABL"})
    lay.add_text("SIMBOLOGIA / ICON LEGEND", dxfattribs={"layer": "A-TABL", "height": 0.0022}).set_placement(
        (tab_x + tab_w / 2.0, y_ts - 0.0042), align=TextEntityAlignment.MIDDLE_CENTER
    )

    for i, (sym_code, sym_desc) in enumerate(sheet_symbols):
        row_y = y_ts - 0.0065 - (i * row_h_sym) - (row_h_sym / 2.0)
        lay.add_line((tab_x, y_ts - 0.0065 - (i * row_h_sym)), (tab_x + tab_w, y_ts - 0.0065 - (i * row_h_sym)), dxfattribs={"layer": "A-TABL"})

        # Dibujo vectorial del símbolo exacto idéntico al PDF
        sym_cx = tab_x + 0.010
        if "NIVEL" in sym_desc:
            # Símbolo oficial Revit de nivel con línea y círculo con cuadrantes opuestos
            lay.add_line((tab_x + 0.002, row_y), (tab_x + 0.016, row_y), dxfattribs={"layer": "A-TABL"})
            lay.add_circle((tab_x + 0.013, row_y), 0.0014, dxfattribs={"layer": "A-TABL"})
            lay.add_line((tab_x + 0.013, row_y - 0.0019), (tab_x + 0.013, row_y + 0.0019), dxfattribs={"layer": "A-TABL"})
            lay.add_line((tab_x + 0.0111, row_y), (tab_x + 0.0149, row_y), dxfattribs={"layer": "A-TABL"})
            lay.add_solid([(tab_x + 0.013, row_y), (tab_x + 0.0144, row_y), (tab_x + 0.013, row_y + 0.0014), (tab_x + 0.013, row_y)], dxfattribs={"layer": "A-TABL"})
            lay.add_solid([(tab_x + 0.013, row_y), (tab_x + 0.0116, row_y), (tab_x + 0.013, row_y - 0.0014), (tab_x + 0.013, row_y)], dxfattribs={"layer": "A-TABL"})
            if "PISO" in sym_desc:
                lay.add_text("±0.00", dxfattribs={"layer": "A-TABL", "height": 0.0009}).set_placement((tab_x + 0.0025, row_y + 0.0004), align=TextEntityAlignment.BOTTOM_LEFT)
        elif "EJE" in sym_desc:
            # Burbuja de eje con línea de centro
            lay.add_line((tab_x + 0.002, row_y), (tab_x + 0.018, row_y), dxfattribs={"layer": "A-TABL", "linetype": "DASHDOT"})
            lay.add_circle((sym_cx, row_y), 0.0016, dxfattribs={"layer": "A-TABL"})
            lay.add_text("A", dxfattribs={"layer": "A-TABL", "height": 0.0013}).set_placement((sym_cx, row_y), align=TextEntityAlignment.MIDDLE_CENTER)
        elif "SECCIÓN" in sym_desc or "SECCION" in sym_desc:
            # Llamada de sección circular con flecha indicadora
            lay.add_circle((sym_cx - 0.0015, row_y), 0.0016, dxfattribs={"layer": "A-TABL"})
            lay.add_text("A", dxfattribs={"layer": "A-TABL", "height": 0.0013}).set_placement((sym_cx - 0.0015, row_y), align=TextEntityAlignment.MIDDLE_CENTER)
            tri_pts = [(sym_cx + 0.0001, row_y + 0.0012), (sym_cx + 0.0025, row_y), (sym_cx + 0.0001, row_y - 0.0012), (sym_cx + 0.0001, row_y + 0.0012)]
            lay.add_lwpolyline(tri_pts, dxfattribs={"layer": "A-TABL"})
            lay.add_solid([(sym_cx + 0.0001, row_y + 0.0012), (sym_cx + 0.0025, row_y), (sym_cx + 0.0001, row_y - 0.0012), (sym_cx + 0.0001, row_y + 0.0012)], dxfattribs={"layer": "A-TABL"})
        elif "CORTINA" in sym_desc:
            # Texto D-00 sin caja (ver Imagen 1)
            lay.add_text(sym_code, dxfattribs={"layer": "A-TABL", "height": 0.0014}).set_placement((tab_x + 0.005, row_y), align=TextEntityAlignment.LEFT)
        elif "MURO" in sym_desc or "PUERTA" in sym_desc or "CUBIERTA" in sym_desc or "FIRME" in sym_desc or "VENTANA" in sym_desc or "CANAL" in sym_desc:
            # Caja rectangular con tag adentro (W-01, D-00, R-01, F-01)
            bx_w = 0.0100
            bx_h = 0.0028
            rect_box = [
                (sym_cx - bx_w / 2.0, row_y - bx_h / 2.0),
                (sym_cx + bx_w / 2.0, row_y - bx_h / 2.0),
                (sym_cx + bx_w / 2.0, row_y + bx_h / 2.0),
                (sym_cx - bx_w / 2.0, row_y + bx_h / 2.0),
                (sym_cx - bx_w / 2.0, row_y - bx_h / 2.0)
            ]
            lay.add_lwpolyline(rect_box, dxfattribs={"layer": "A-TABL"})
            lay.add_text(sym_code, dxfattribs={"layer": "A-TABL", "height": 0.0012}).set_placement((sym_cx, row_y), align=TextEntityAlignment.MIDDLE_CENTER)
        elif "PENDIENTE" in sym_desc:
            lay.add_lwpolyline([(sym_cx - 0.004, row_y - 0.0012), (sym_cx + 0.004, row_y - 0.0012), (sym_cx + 0.004, row_y + 0.0012), (sym_cx - 0.004, row_y - 0.0012)], dxfattribs={"layer": "A-TABL"})
            lay.add_text(sym_code, dxfattribs={"layer": "A-TABL", "height": 0.0009}).set_placement((sym_cx, row_y + 0.0015), align=TextEntityAlignment.BOTTOM_CENTER)
        else:
            lay.add_text(sym_code, dxfattribs={"layer": "A-TABL", "height": 0.0013}).set_placement((sym_cx, row_y), align=TextEntityAlignment.MIDDLE_CENTER)

        lay.add_text(sym_desc, dxfattribs={"layer": "A-TABL", "height": 0.0014}).set_placement((tab_x + 0.021, row_y), align=TextEntityAlignment.LEFT)

    # 4. PLANOS DE REFERENCIA / REFERENCE DRAWINGS
    skey_current = "A110" if "110" in s_num else ("A120" if "120" in s_num else ("A200" if "200" in s_num else ("A300" if "300" in s_num else ("A600" if "600" in s_num else "A100"))))
    ref_items = [item for item in MASTER_REFERENCE_DRAWINGS if item[0] != skey_current]

    y_ref_top = y_ts - h_ts - 0.0060
    row_h_ref = 0.0050
    h_ref = 0.0070 + len(ref_items) * row_h_ref
    lay.add_lwpolyline([(tab_x, y_ref_top), (tab_x + tab_w, y_ref_top), (tab_x + tab_w, y_ref_top - h_ref), (tab_x, y_ref_top - h_ref), (tab_x, y_ref_top)], dxfattribs={"layer": "A-TABL"})
    lay.add_line((tab_x, y_ref_top - 0.0060), (tab_x + tab_w, y_ref_top - 0.0060), dxfattribs={"layer": "A-TABL"})
    lay.add_text("PLANOS REFERENCIA / REFERENCE DRAWINGS", dxfattribs={"layer": "A-TABL", "height": 0.0020}).set_placement(
        (tab_x + tab_w / 2.0, y_ref_top - 0.0038), align=TextEntityAlignment.MIDDLE_CENTER
    )
    for i, (r_key, r_es, r_en) in enumerate(ref_items):
        row_y = y_ref_top - 0.0060 - (i * row_h_ref) - (row_h_ref / 2.0)
        lay.add_line((tab_x, y_ref_top - 0.0060 - (i * row_h_ref)), (tab_x + tab_w, y_ref_top - 0.0060 - (i * row_h_ref)), dxfattribs={"layer": "A-TABL"})
        lay.add_text(r_key, dxfattribs={"layer": "A-TABL", "height": 0.0016}).set_placement((tab_x + 0.003, row_y), align=TextEntityAlignment.LEFT)
        lay.add_text(r_es.upper(), dxfattribs={"layer": "A-TABL", "height": 0.0014}).set_placement((tab_x + 0.020, row_y), align=TextEntityAlignment.LEFT)

    # I) PLANO LLAVE (KEY PLAN) EN LAYOUT1 PARA A200 Y A300
    if is_a200 or is_a300:
        kp_cx = tab_x + tab_w / 2.0  # 0.7065 m (centrado sobre la columna de tablas)
        kp_cy = 0.4700               # Posición óptima superior idéntica a la App y PDF
        kp_sc = 0.00035
        kp_w = w * kp_sc
        kp_l = l * kp_sc

        kp_x0 = kp_cx - kp_w / 2.0
        kp_y0 = kp_cy - kp_l / 2.0
        rect_kp = [
            (kp_x0, kp_y0), (kp_x0 + kp_w, kp_y0),
            (kp_x0 + kp_w, kp_y0 + kp_l), (kp_x0, kp_y0 + kp_l),
            (kp_x0, kp_y0)
        ]
        lay.add_lwpolyline(rect_kp, dxfattribs={"layer": "A-WALL-EXTR"})
        try:
            h_kp = lay.add_hatch(dxfattribs={"layer": "A-WALL-PATT", "true_color": 0xF1F5F9})
            h_kp.paths.add_polyline_path(rect_kp, is_closed=True)
        except Exception:
            pass

        # Columnas interiores esquemáticas (círculos turquesa)
        cols_kp = warehouse.calculate_columns()
        for c in cols_kp:
            ccx = kp_x0 + float(c["x"]) * kp_sc
            ccy = kp_y0 + float(c["y"]) * kp_sc
            lay.add_circle((ccx, ccy), 0.00045, dxfattribs={"layer": "S-COLS", "true_color": 0x0EA5E9})

        # Burbujas de esquinas (1, N, A, F)
        rb_kp = 0.0016
        gx_all = warehouse.calculate_grids().get("Grids_X", [])
        gy_all = warehouse.calculate_grids().get("Grids_Y", [])
        last_x_name = gx_all[-1].name if gx_all else "12"
        last_y_name = gy_all[-1].name if gy_all else "F"
        first_y_name = gy_all[0].name if gy_all else "A"

        # Eje 1 (Noroeste)
        lay.add_circle((kp_x0, kp_y0 + kp_l + 0.0040), rb_kp, dxfattribs={"layer": "A-GRID"})
        lay.add_text("1", dxfattribs={"layer": "A-GRID", "height": 0.0014}).set_placement((kp_x0, kp_y0 + kp_l + 0.0040), align=TextEntityAlignment.MIDDLE_CENTER)
        # Eje final X (Noreste)
        lay.add_circle((kp_x0 + kp_w, kp_y0 + kp_l + 0.0040), rb_kp, dxfattribs={"layer": "A-GRID"})
        lay.add_text(last_x_name, dxfattribs={"layer": "A-GRID", "height": 0.0012}).set_placement((kp_x0 + kp_w, kp_y0 + kp_l + 0.0040), align=TextEntityAlignment.MIDDLE_CENTER)
        # Eje final Y (Noroeste eje Y)
        lay.add_circle((kp_x0 - 0.0040, kp_y0 + kp_l), rb_kp, dxfattribs={"layer": "A-GRID"})
        lay.add_text(last_y_name, dxfattribs={"layer": "A-GRID", "height": 0.0014}).set_placement((kp_x0 - 0.0040, kp_y0 + kp_l), align=TextEntityAlignment.MIDDLE_CENTER)
        # Eje inicial Y (Suroeste eje Y)
        lay.add_circle((kp_x0 - 0.0040, kp_y0), rb_kp, dxfattribs={"layer": "A-GRID"})
        lay.add_text(first_y_name, dxfattribs={"layer": "A-GRID", "height": 0.0014}).set_placement((kp_x0 - 0.0040, kp_y0), align=TextEntityAlignment.MIDDLE_CENTER)

        # Cotas totales perimetrales en Plano Llave
        # Cota superior X
        lay.add_line((kp_x0, kp_y0 + kp_l + 0.0016), (kp_x0 + kp_w, kp_y0 + kp_l + 0.0016), dxfattribs={"layer": "A-DIMS"})
        lay.add_text(f"{w:.2f}m", dxfattribs={"layer": "A-DIMS", "height": 0.0012}).set_placement((kp_cx, kp_y0 + kp_l + 0.0022), align=TextEntityAlignment.BOTTOM_CENTER)
        # Cota lateral Y
        lay.add_line((kp_x0 - 0.0016, kp_y0), (kp_x0 - 0.0016, kp_y0 + kp_l), dxfattribs={"layer": "A-DIMS"})
        t_ky = lay.add_text(f"{l:.2f}m", dxfattribs={"layer": "A-DIMS", "height": 0.0012, "rotation": 90.0})
        t_ky.set_placement((kp_x0 - 0.0022, kp_cy), align=TextEntityAlignment.BOTTOM_CENTER)

        # Función auxiliar de llamadas azules de vista en Plano Llave
        def add_key_callout(call_x, call_y, num_str, dir_arrow="down"):
            r_c = 0.0022
            lay.add_circle((call_x, call_y), r_c, dxfattribs={"layer": "A-ANNO-ELEV"})
            try:
                import math
                h_c = lay.add_hatch(dxfattribs={"layer": "A-ANNO-ELEV", "true_color": 0x0284C7})
                c_pts = [(call_x + r_c * math.cos(2 * math.pi * k / 16.0), call_y + r_c * math.sin(2 * math.pi * k / 16.0)) for k in range(16)]
                h_c.paths.add_polyline_path(c_pts, is_closed=True)
            except Exception:
                pass
            # Flecha indicadora
            arr_pts = []
            if dir_arrow == "down":
                arr_pts = [(call_x, call_y - r_c - 0.0015), (call_x - 0.0012, call_y - r_c + 0.0002), (call_x + 0.0012, call_y - r_c + 0.0002), (call_x, call_y - r_c - 0.0015)]
            elif dir_arrow == "up":
                arr_pts = [(call_x, call_y + r_c + 0.0015), (call_x - 0.0012, call_y + r_c - 0.0002), (call_x + 0.0012, call_y + r_c - 0.0002), (call_x, call_y + r_c + 0.0015)]
            elif dir_arrow == "right":
                arr_pts = [(call_x + r_c + 0.0015, call_y), (call_x + r_c - 0.0002, call_y - 0.0012), (call_x + r_c - 0.0002, call_y + 0.0012), (call_x + r_c + 0.0015, call_y)]
            elif dir_arrow == "left":
                arr_pts = [(call_x - r_c - 0.0015, call_y), (call_x - r_c + 0.0002, call_y - 0.0012), (call_x - r_c + 0.0002, call_y + 0.0012), (call_x - r_c - 0.0015, call_y)]
            if arr_pts:
                lay.add_lwpolyline(arr_pts, dxfattribs={"layer": "A-ANNO-ELEV"})
            lay.add_text(num_str, dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.0016}).set_placement((call_x, call_y), align=TextEntityAlignment.MIDDLE_CENTER)

        # Llamadas de vista azules oficiales idénticas al PDF
        if is_a200:
            # 1: Norte (arriba, apunta abajo)
            add_key_callout(kp_cx, kp_y0 + kp_l + 0.0028, "1", "down")
            # 2: Oeste (izquierda, apunta derecha)
            add_key_callout(kp_x0 - 0.0028, kp_cy, "2", "right")
            # 3: Este (derecha, apunta izquierda)
            add_key_callout(kp_x0 + kp_w + 0.0028, kp_cy, "3", "left")
            # 4: Sur (abajo, apunta arriba)
            add_key_callout(kp_cx, kp_y0 - 0.0028, "4", "up")
        elif is_a300:
            # Líneas de corte de sección en Plano Llave
            # Corte 1 Transversal (Horizontal, apunta al Norte)
            lay.add_line((kp_x0 - 0.004, kp_cy), (kp_x0 + kp_w + 0.004, kp_cy), dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHDOT"})
            add_key_callout(kp_x0 - 0.004, kp_cy, "1", "up")
            add_key_callout(kp_x0 + kp_w + 0.004, kp_cy, "1", "up")
            # Corte 2 Longitudinal (Vertical, apunta al Oriente)
            lay.add_line((kp_cx, kp_y0 - 0.004), (kp_cx, kp_y0 + kp_l + 0.004), dxfattribs={"layer": "A-ANNO-SECT", "linetype": "DASHDOT"})
            add_key_callout(kp_cx, kp_y0 + kp_l + 0.004, "2", "right")
            add_key_callout(kp_cx, kp_y0 - 0.004, "2", "right")

        # Rótulo oficial de Plano Llave
        detail_kp = "5" if is_a200 else "3"
        sheet_kp = "A200" if is_a200 else "A300"
        vt_kp_y = kp_y0 - 0.0090
        lay.add_circle((kp_x0 + 0.0035, vt_kp_y), 0.0035, dxfattribs={"layer": "A-ANNO-TITL"})
        lay.add_line((kp_x0, vt_kp_y), (kp_x0 + 0.0070, vt_kp_y), dxfattribs={"layer": "A-ANNO-TITL"})
        lay.add_text(detail_kp, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0020}).set_placement((kp_x0 + 0.0035, vt_kp_y + 0.0011), align=TextEntityAlignment.MIDDLE_CENTER)
        lay.add_text(sheet_kp, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0016}).set_placement((kp_x0 + 0.0035, vt_kp_y - 0.0014), align=TextEntityAlignment.MIDDLE_CENTER)
        lay.add_line((kp_x0 + 0.0085, vt_kp_y), (kp_x0 + kp_w + 0.004, vt_kp_y), dxfattribs={"layer": "A-ANNO-TITL"})
        lay.add_text("PLANO LLAVE", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0020}).set_placement((kp_x0 + 0.0095, vt_kp_y + 0.0008), align=TextEntityAlignment.BOTTOM_LEFT)
        lay.add_text("KEY PLAN  ESC. 1:1000", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0015}).set_placement((kp_x0 + 0.0095, vt_kp_y - 0.0022), align=TextEntityAlignment.TOP_LEFT)

    # J) Configuración Dinámica de Viewport
    vp_cx = 0.335
    vp_cy = 0.300
    vp_w = 0.610
    vp_h = 0.540

    if is_a200:
        # Centrado horizontal y vertical exacto para abarcar las 4 elevaciones
        y_center_a200 = 75.0
        vp_target_center = (9.0, y_center_a200)
        vp_view_height = 216.0  # Escala 1:400 exacta en viewport de 0.54m (0.54 * 400 = 216m)
    elif is_a300:
        # Centrado simétrico de ambos cortes: Sección 2 a y=10, Sección 1 a y=95
        y_center_a300 = 60.5
        vp_target_center = (9.0, y_center_a300)
        vp_view_height = 216.0  # Escala 1:400 exacta en viewport de 0.54m (0.54 * 400 = 216m)
    else:
        vp_target_center = (w / 2.0, l / 2.0)
        vp_view_height = vp_h * scale_denom

    try:
        lay.add_viewport(
            center=(vp_cx, vp_cy),
            size=(vp_w, vp_h),
            view_center_point=vp_target_center,
            view_height=vp_view_height,
            status=2,
            dxfattribs={"layer": "Defpoints"}
        )
    except Exception as e_vp:
        print(f"[CAD Exporter] Advertencia viewport: {e_vp}")

    # K) Rótulo Oficial de Vista (View Title) en Layout1
    # ÚNICAMENTE para planos de vista única (A100, A110, A120).
    # En A200 y A300 cada elevación/sección ya tiene su propio rótulo en Espacio Modelo.
    if is_planar:
        title_x = 0.1479
        title_y = 0.1710
        r_tit = 0.0055
        lay.add_circle((title_x + r_tit, title_y), r_tit, dxfattribs={"layer": "A-ANNO-TITL"})
        lay.add_line((title_x, title_y), (title_x + 2 * r_tit, title_y), dxfattribs={"layer": "A-ANNO-TITL"})

        if is_a110:
            vt_title_es = "PLANTA DE CUBIERTA"
            vt_title_en = "ROOF PLAN"
        elif is_a120:
            vt_title_es = "PLANTA DE CIMENTACIÓN"
            vt_title_en = "FOUNDATION PLAN"
        else:
            vt_title_es = "PLANTA ARQUITECTÓNICA"
            vt_title_en = "OVERALL FLOOR PLAN"

        lay.add_text("1", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0030}).set_placement(
            (title_x + r_tit, title_y + 0.0018), align=TextEntityAlignment.MIDDLE_CENTER
        )
        lay.add_text(s_num, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0022}).set_placement(
            (title_x + r_tit, title_y - 0.0022), align=TextEntityAlignment.MIDDLE_CENTER
        )

        line_end_x = title_x + 0.140
        lay.add_line((title_x + 2 * r_tit + 0.004, title_y), (line_end_x, title_y), dxfattribs={"layer": "A-ANNO-TITL"})
        lay.add_text(vt_title_es, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0032}).set_placement(
            (title_x + 2 * r_tit + 0.005, title_y + 0.0010), align=TextEntityAlignment.BOTTOM_LEFT
        )
        lay.add_text(vt_title_en, dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0020}).set_placement(
            (title_x + 2 * r_tit + 0.005, title_y - 0.0030), align=TextEntityAlignment.TOP_LEFT
        )
        scale_str_clean = sheet_info.get("scale_str", "1:400") if sheet_info else "1:400"
        lay.add_text(f"ESCALA {scale_str_clean}", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0020}).set_placement(
            (line_end_x, title_y + 0.0010), align=TextEntityAlignment.BOTTOM_RIGHT
        )
        lay.add_text(f"SCALE {scale_str_clean}", dxfattribs={"layer": "A-ANNO-TITL", "height": 0.0016}).set_placement(
            (line_end_x, title_y - 0.0030), align=TextEntityAlignment.TOP_RIGHT
        )

    # =========================================================================
    # 3. GUARDADO Y CONVERSIÓN A DWG AUTODESK NATIVO
    # =========================================================================
    if filepath.lower().endswith(".dwg"):
        temp_dxf = os.path.join(tempfile.gettempdir(), f"temp_wh_{os.getpid()}_{hash(filepath) & 0xffff}.dxf")
        doc.saveas(temp_dxf)

        converted = convert_dxf_to_native_dwg(temp_dxf, filepath)
        try:
            if os.path.exists(temp_dxf):
                os.remove(temp_dxf)
        except:
            pass

        if not converted:
            dxf_fallback = os.path.splitext(filepath)[0] + ".dxf"
            doc.saveas(dxf_fallback)
            return dxf_fallback
        return filepath
    else:
        doc.saveas(filepath)
        return filepath
