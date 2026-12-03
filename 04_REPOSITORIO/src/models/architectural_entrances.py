"""
Módulo de Biblioteca de Accesos Arquitectónicos para Naves Industriales.
Implementa familias paramétricas 3D para portales corporativos, marquesinas voladas,
cancelerías vidriadas y señalización exterior ("TENANT").
"""

from typing import Dict, Any, List, Tuple
import math
from PyQt6.QtGui import QColor, QPen


ENTRANCE_FAMILIES = [
    {
        "id": "tenant_portal_corner",
        "name": "Acceso Corporativo Esquina - Tenant Portal Modern",
        "category": "Portales Monumentales en Esquina",
        "tag": "⭐ Modelo de Referencia (Imagen)",
        "description": "Portal monumental en esquina con pórtico azul microperforado, faja blanca iluminada, rótulo TENANT 3D, marquesina volada y cancelería de cristal doble altura con puerta doble.",
        "icon": "building",
        "supports_corner": True,
        "supports_linear": False,
        "default_params": {
            "corner": "Esquina SO",
            "width_x": 12.0,
            "depth_y": 8.0,
            "height": 11.5,
            "canopy_height": 3.5,
            "canopy_projection": 1.8,
            "portal_depth": 0.45,
            "sign_text": "TENANT",
            "portal_color": "#1E3A5F",
            "canopy_color": "#1E293B",
            "spandrel_color": "#CBD5E1",
            "glass_color": "#93C5FD",
            "has_lighting": True,
            "has_logo": True,
        }
    },
    {
        "id": "tenant_portal_linear",
        "name": "Acceso Corporativo Frontal - Tenant Portal Lineal",
        "category": "Portales Monumentales Planos",
        "tag": "Fachada Plana",
        "description": "Misma identidad estética corporativa adaptada para fachadas planas. Incluye pórtico monumental con faja perimetral iluminada, marquesina volada y cancelería con puerta doble.",
        "icon": "layout-template",
        "supports_corner": False,
        "supports_linear": True,
        "default_params": {
            "facade": "Sur",
            "offset_dist": 24.0,
            "width_x": 12.0,
            "height": 11.5,
            "canopy_height": 3.5,
            "canopy_projection": 1.8,
            "portal_depth": 0.45,
            "sign_text": "TENANT",
            "portal_color": "#1E3A5F",
            "canopy_color": "#1E293B",
            "spandrel_color": "#CBD5E1",
            "glass_color": "#93C5FD",
            "has_lighting": True,
            "has_logo": True,
        }
    },
    {
        "id": "minimal_floating_canopy",
        "name": "Acceso Minimalista - Marquesina Flotante y Storefront",
        "category": "Marquesinas y Vidrio",
        "tag": "Minimalista",
        "description": "Cancelería de piso a techo con marquesina suspendida por tirantes de acero inoxidable y plafón de luz perimetral.",
        "icon": "store",
        "supports_corner": True,
        "supports_linear": True,
        "default_params": {
            "corner": "Esquina SO",
            "facade": "Sur",
            "offset_dist": 18.0,
            "width_x": 10.0,
            "depth_y": 6.0,
            "height": 8.5,
            "canopy_height": 3.4,
            "canopy_projection": 2.0,
            "portal_depth": 0.25,
            "sign_text": "ENTRANCE",
            "portal_color": "#262626",
            "canopy_color": "#171717",
            "spandrel_color": "#E2E8F0",
            "glass_color": "#93C5FD",
            "has_lighting": True,
            "has_logo": False,
        }
    },
    {
        "id": "corten_louver_portal",
        "name": "Acceso Industrial Contemporáneo - Envolvente Corten & Louvers",
        "category": "Celosías y Corten",
        "tag": "Industrial / Louvers",
        "description": "Pórtico arquitectónico con celosías / louvers verticales de control solar en tono terracota/corten y marquesina integrada.",
        "icon": "columns",
        "supports_corner": True,
        "supports_linear": True,
        "default_params": {
            "corner": "Esquina SO",
            "facade": "Sur",
            "offset_dist": 20.0,
            "width_x": 11.0,
            "depth_y": 7.0,
            "height": 10.5,
            "canopy_height": 3.6,
            "canopy_projection": 1.6,
            "portal_depth": 0.40,
            "sign_text": "CORPORATE",
            "portal_color": "#9A3412",
            "canopy_color": "#1E293B",
            "spandrel_color": "#94A3B8",
            "glass_color": "#93C5FD",
            "has_lighting": True,
            "has_logo": True,
        }
    }
]


def get_entrance_family_by_id(family_id: str) -> Dict[str, Any]:
    for fam in ENTRANCE_FAMILIES:
        if fam["id"] == family_id:
            return fam
    return ENTRANCE_FAMILIES[0]


def build_3d_letter_faces(letter: str, cx: float, cy: float, cz: float,
                          normal: Tuple[float, float, float],
                          tangent: Tuple[float, float, float],
                          scale: float = 0.50, depth: float = 0.08) -> List[Tuple[List[Tuple[float, float, float]], QColor, Tuple[float, float, float], Any, float, dict]]:
    """Construye las caras poligonales 3D para una letra mayúscula en relieve iluminado."""
    nx, ny, nz = normal
    tx, ty, tz = tangent
    # Vector vertical Z
    vx, vy, vz = 0.0, 0.0, 1.0

    # Plantillas de trazo simplificado para letras comunes
    # Definidas como listas de rectángulos relativos [u0, u1, v0, v1] donde u es tangencial y v es vertical [-0.5..0.5]
    boxes = []
    L = letter.upper()
    if L == 'T':
        boxes = [[-0.45, 0.45, 0.32, 0.50], [-0.10, 0.10, -0.50, 0.32]]
    elif L == 'E':
        boxes = [[-0.38, -0.18, -0.50, 0.50], [-0.18, 0.38, 0.32, 0.50], [-0.18, 0.28, -0.09, 0.09], [-0.18, 0.38, -0.50, -0.32]]
    elif L == 'N':
        boxes = [[-0.42, -0.22, -0.50, 0.50], [0.22, 0.42, -0.50, 0.50], [-0.22, 0.22, -0.10, 0.10]]
    elif L == 'A':
        boxes = [[-0.40, -0.20, -0.50, 0.35], [0.20, 0.40, -0.50, 0.35], [-0.30, 0.30, 0.32, 0.50], [-0.20, 0.20, -0.08, 0.08]]
    elif L == 'C':
        boxes = [[-0.40, -0.20, -0.50, 0.50], [-0.20, 0.40, 0.32, 0.50], [-0.20, 0.40, -0.50, -0.32]]
    elif L == 'O':
        boxes = [[-0.42, -0.22, -0.50, 0.50], [0.22, 0.42, -0.50, 0.50], [-0.22, 0.22, 0.32, 0.50], [-0.22, 0.22, -0.50, -0.32]]
    elif L == 'R':
        boxes = [[-0.40, -0.20, -0.50, 0.50], [-0.20, 0.35, 0.32, 0.50], [0.15, 0.35, 0.05, 0.32], [-0.20, 0.25, 0.05, 0.18], [0.05, 0.35, -0.50, 0.05]]
    elif L == 'P':
        boxes = [[-0.40, -0.20, -0.50, 0.50], [-0.20, 0.35, 0.32, 0.50], [0.15, 0.35, 0.05, 0.32], [-0.20, 0.25, 0.05, 0.18]]
    else:
        boxes = [[-0.35, 0.35, -0.50, 0.50]]

    faces = []
    col_front = QColor("#FFFFFF")
    col_side = QColor("#0F172A")
    pen_let = QPen(QColor("#E0F2FE"), 1.0)

    for u0, u1, v0, v1 in boxes:
        # Puntos base en el plano de fachada frontal exterior
        def get_pt(u, v, d):
            return (
                cx + u * scale * tx + (d) * nx,
                cy + u * scale * ty + (d) * ny,
                cz + v * scale * vz + (d) * nz
            )

        # Cara frontal
        p1 = get_pt(u0, v0, depth)
        p2 = get_pt(u1, v0, depth)
        p3 = get_pt(u1, v1, depth)
        p4 = get_pt(u0, v1, depth)
        faces.append(([p1, p2, p3, p4], col_front, (nx, ny, nz), pen_let, -50.0, {"type": "sign_letter"}))

        # Caras laterales del relieve
        p1_b = get_pt(u0, v0, 0.0)
        p2_b = get_pt(u1, v0, 0.0)
        p3_b = get_pt(u1, v1, 0.0)
        p4_b = get_pt(u0, v1, 0.0)

        faces.append(([p1, p2, p2_b, p1_b], col_side, (0, 0, -1), None, -49.0, {"type": "sign_relief"}))
        faces.append(([p2, p3, p3_b, p2_b], col_side, (tx, ty, 0), None, -49.0, {"type": "sign_relief"}))
        faces.append(([p3, p4, p4_b, p3_b], col_side, (0, 0, 1), None, -49.0, {"type": "sign_relief"}))
        faces.append(([p4, p1, p1_b, p4_b], col_side, (-tx, -ty, 0), None, -49.0, {"type": "sign_relief"}))

    return faces


def generate_architectural_entrance_faces(entrance: Dict[str, Any], warehouse: Any) -> List[Tuple[List[Tuple[float, float, float]], QColor, Tuple[float, float, float], Any, float, dict]]:
    """
    Genera la malla poligonal 3D completa de un acceso arquitectónico con base en los parámetros del modelo.
    Crea con precisión milimétrica:
    - Pórtico monumental azul microperforado
    - Faja perimetral blanca con iluminación indirecta continua
    - Rótulo 3D iluminado "TENANT"
    - Frisos horizontales modulados en panel compuesto plata
    - Marquesina volada perimetral con plafón iluminado
    - Storefront de cristal con parteluces y puerta doble comercial
    """
    faces: List[Tuple[List[Tuple[float, float, float]], QColor, Tuple[float, float, float], Any, float, dict]] = []

    fam_id = entrance.get("family_id", "tenant_portal_corner")
    fam = get_entrance_family_by_id(fam_id)
    params = dict(fam.get("default_params", {}))
    params.update(entrance.get("params", {}))

    w_tot = float(warehouse.width_x)
    l_tot = float(warehouse.length_y)

    corner = str(params.get("corner", "Esquina SO")).upper()
    is_corner = ("ESQUINA" in corner) or fam.get("supports_corner", True)
    
    width_x = float(params.get("width_x", 12.0))
    depth_y = float(params.get("depth_y", 8.0))
    h_portal = float(params.get("height", 11.5))
    h_canopy = float(params.get("canopy_height", 3.5))
    c_proj = float(params.get("canopy_projection", 1.8))
    p_depth = float(params.get("portal_depth", 0.45))
    sign_text = str(params.get("sign_text", "TENANT")).strip()

    col_portal = QColor(params.get("portal_color", "#1E3A5F"))
    col_canopy = QColor(params.get("canopy_color", "#1E293B"))
    col_spandrel = QColor(params.get("spandrel_color", "#CBD5E1"))
    col_glass = QColor(147, 197, 253, 195)
    col_white_glow = QColor("#FFFFFF")
    col_mullion = QColor("#0F172A")
    pen_mullion = QPen(col_mullion, 1.4)
    pen_portal = QPen(col_portal.darker(120), 1.2)
    pen_canopy = QPen(QColor("#0F172A"), 1.2)

    # Determinar sistema de coordenadas según la esquina seleccionada
    # Por default Esquina SO (x=0, y=0)
    if "SE" in corner or "SURESTE" in corner:
        # Esquina Sureste
        x0 = w_tot - width_x
        x1 = w_tot
        y0 = 0.0
        y1 = depth_y
        dir_x = -1.0
        dir_y = 1.0
        n_front = (0.0, -1.0, 0.0)
        n_side = (1.0, 0.0, 0.0)
    elif "NO" in corner or "NOROESTE" in corner:
        # Esquina Noroeste
        x0 = 0.0
        x1 = width_x
        y0 = l_tot - depth_y
        y1 = l_tot
        dir_x = 1.0
        dir_y = -1.0
        n_front = (0.0, 1.0, 0.0)
        n_side = (-1.0, 0.0, 0.0)
    elif "NE" in corner or "NORESTE" in corner:
        # Esquina Noreste
        x0 = w_tot - width_x
        x1 = w_tot
        y0 = l_tot - depth_y
        y1 = l_tot
        dir_x = -1.0
        dir_y = -1.0
        n_front = (0.0, 1.0, 0.0)
        n_side = (1.0, 0.0, 0.0)
    else:
        # Esquina Suroeste (SO) - Idéntica a la imagen de referencia
        x0 = 0.0
        x1 = width_x
        y0 = 0.0
        y1 = depth_y
        dir_x = 1.0
        dir_y = 1.0
        n_front = (0.0, -1.0, 0.0)
        n_side = (-1.0, 0.0, 0.0)

    # Offsets hacia afuera del volumen del edificio
    # Para SO: n_front es (0, -1, 0), n_side es (-1, 0, 0)
    fx_front = x1 - x0
    fy_side = y1 - y0

    # -------------------------------------------------------------
    # 1. PLANTA BAJA: CANCELERÍA VIDRIADA / STOREFRONT
    # -------------------------------------------------------------
    # Fachada Frontal (Sur)
    z_floor = 0.0
    z_glass_top = h_canopy
    z_transom = 2.40

    # Vidrio continuo frontal
    pts_glass_front = [
        (x0, y0, z_floor),
        (x1, y0, z_floor),
        (x1, y0, z_glass_top),
        (x0, y0, z_glass_top)
    ]
    faces.append((pts_glass_front, col_glass, n_front, pen_mullion, -10.0, {"type": "entrance_glass", "facade": "front"}))

    # Vidrio continuo lateral (Poniente)
    pts_glass_side = [
        (x0, y0, z_floor),
        (x0, y1, z_floor),
        (x0, y1, z_glass_top),
        (x0, y0, z_glass_top)
    ]
    faces.append((pts_glass_side, col_glass, n_side, pen_mullion, -10.0, {"type": "entrance_glass", "facade": "side"}))

    # Parteluces verticales en fachada frontal (cada ~1.20 m)
    num_mull_front = max(3, int(width_x / 1.30))
    dx_front = width_x / num_mull_front
    for mi in range(1, num_mull_front):
        mx = x0 + mi * dx_front
        pts_m = [(mx - 0.025, y0, z_floor), (mx + 0.025, y0, z_floor), (mx + 0.025, y0, z_glass_top), (mx - 0.025, y0, z_glass_top)]
        faces.append((pts_m, col_mullion, n_front, None, -12.0, {"type": "entrance_mullion"}))

    # Parteluces verticales en fachada lateral
    num_mull_side = max(2, int(depth_y / 1.30))
    dy_side = depth_y / num_mull_side
    for mi in range(1, num_mull_side):
        my = y0 + mi * dy_side
        pts_m = [(x0, my - 0.025, z_floor), (x0, my + 0.025, z_floor), (x0, my + 0.025, z_glass_top), (x0, my - 0.025, z_glass_top)]
        faces.append((pts_m, col_mullion, n_side, None, -12.0, {"type": "entrance_mullion"}))

    # Travesaño horizontal / Transom Bar
    pts_tr_front = [(x0, y0, z_transom - 0.03), (x1, y0, z_transom - 0.03), (x1, y0, z_transom + 0.03), (x0, y0, z_transom + 0.03)]
    faces.append((pts_tr_front, col_mullion, n_front, None, -12.0, {"type": "entrance_transom"}))
    pts_tr_side = [(x0, y0, z_transom - 0.03), (x0, y1, z_transom - 0.03), (x0, y1, z_transom + 0.03), (x0, y0, z_transom + 0.03)]
    faces.append((pts_tr_side, col_mullion, n_side, None, -12.0, {"type": "entrance_transom"}))

    # Puerta Doble Comercial de Cristal centrada en fachada frontal
    door_w = 2.00
    door_h = z_transom
    cx_door = (x0 + x1) / 2.0
    xd0 = cx_door - door_w / 2.0
    xd1 = cx_door + door_w / 2.0

    # Marco perimetral de puerta
    pts_df = [(xd0, y0, z_floor), (xd1, y0, z_floor), (xd1, y0, door_h), (xd0, y0, door_h)]
    faces.append((pts_df, QColor(125, 211, 252, 220), n_front, QPen(QColor("#0F172A"), 2.0), -15.0, {"type": "entrance_door"}))

    # Montante central divisorio entre hojas
    pts_dc = [(cx_door - 0.03, y0, z_floor), (cx_door + 0.03, y0, z_floor), (cx_door + 0.03, y0, door_h), (cx_door - 0.03, y0, door_h)]
    faces.append((pts_dc, col_mullion, n_front, None, -16.0, {"type": "entrance_door_post"}))

    # Jaladeras metálicas tubulares H en ambas hojas
    col_handle = QColor("#F8FAFC")
    pen_handle = QPen(QColor("#64748B"), 1.2)
    for hx in (cx_door - 0.12, cx_door + 0.12):
        pts_h = [(hx - 0.015, y0, 0.90), (hx + 0.015, y0, 0.90), (hx + 0.015, y0, 1.50), (hx - 0.015, y0, 1.50)]
        faces.append((pts_h, col_handle, n_front, pen_handle, -18.0, {"type": "entrance_door_handle"}))

    # Rayado de reflexión diagonal arquitectónica en los cristales
    col_refl = QColor(255, 255, 255, 45)
    for rx_i in range(num_mull_front):
        px_a = x0 + rx_i * dx_front + 0.20
        px_b = min(x1 - 0.1, px_a + 0.50)
        pts_ref = [(px_a, y0, z_floor + 0.40), (px_b, y0, z_floor + 0.40), (px_b + 0.35, y0, z_floor + 1.20), (px_a + 0.35, y0, z_floor + 1.20)]
        faces.append((pts_ref, col_refl, n_front, None, -14.0, {"type": "glass_reflection"}))

    # -------------------------------------------------------------
    # 2. MARQUESINA VOLADA INTERMEDIA (CANTILEVERED CANOPY)
    # -------------------------------------------------------------
    z_can_bot = h_canopy
    z_can_top = h_canopy + 0.50

    # Coordenadas proyectadas del voladizo exterior
    # La marquesina vuela c_proj hacia el frente (Sur) y hacia el costado (Poniente)
    cx_out = x0 + n_side[0] * c_proj
    cy_out = y0 + n_front[1] * c_proj

    # A) Plafón inferior blanco iluminado (Underside ceiling with continuous LED glow)
    # Ala frontal
    pts_soffit_front = [
        (x0, y0, z_can_bot),
        (x1 + 0.20, y0, z_can_bot),
        (x1 + 0.20, cy_out, z_can_bot),
        (cx_out, cy_out, z_can_bot)
    ]
    faces.append((pts_soffit_front, col_white_glow, (0, 0, -1), QPen(QColor("#E2E8F0"), 1.0), -20.0, {"type": "canopy_soffit"}))

    # Ala lateral
    pts_soffit_side = [
        (x0, y0, z_can_bot),
        (cx_out, cy_out, z_can_bot),
        (cx_out, y1 + 0.20, z_can_bot),
        (x0, y1 + 0.20, z_can_bot)
    ]
    faces.append((pts_soffit_side, col_white_glow, (0, 0, -1), QPen(QColor("#E2E8F0"), 1.0), -20.0, {"type": "canopy_soffit"}))

    # B) Faldón exterior perimetral (Dark anthracite fascia panels)
    # Faldón Frontal
    pts_fascia_front = [
        (cx_out, cy_out, z_can_bot),
        (x1 + 0.20, cy_out, z_can_bot),
        (x1 + 0.20, cy_out, z_can_top),
        (cx_out, cy_out, z_can_top)
    ]
    faces.append((pts_fascia_front, col_canopy, n_front, pen_canopy, -22.0, {"type": "canopy_fascia"}))

    # Juntas verticales modulares en faldón frontal
    num_f_panels = max(4, int((width_x + c_proj) / 1.20))
    f_step = (width_x + c_proj + 0.20) / num_f_panels
    for fi in range(1, num_f_panels):
        fx = cx_out + fi * f_step
        pts_fj = [(fx - 0.015, cy_out, z_can_bot), (fx + 0.015, cy_out, z_can_bot), (fx + 0.015, cy_out, z_can_top), (fx - 0.015, cy_out, z_can_top)]
        faces.append((pts_fj, QColor("#0F172A"), n_front, None, -23.0, {"type": "fascia_joint"}))

    # Faldón Lateral
    pts_fascia_side = [
        (cx_out, y1 + 0.20, z_can_bot),
        (cx_out, cy_out, z_can_bot),
        (cx_out, cy_out, z_can_top),
        (cx_out, y1 + 0.20, z_can_top)
    ]
    faces.append((pts_fascia_side, col_canopy, n_side, pen_canopy, -22.0, {"type": "canopy_fascia"}))

    # Faldón cabezal extremo frontal
    pts_fascia_end_front = [
        (x1 + 0.20, cy_out, z_can_bot),
        (x1 + 0.20, y0, z_can_bot),
        (x1 + 0.20, y0, z_can_top),
        (x1 + 0.20, cy_out, z_can_top)
    ]
    faces.append((pts_fascia_end_front, col_canopy, (1.0, 0.0, 0.0), pen_canopy, -22.0, {"type": "canopy_fascia"}))

    # Faldón cabezal extremo lateral
    pts_fascia_end_side = [
        (cx_out, y1 + 0.20, z_can_bot),
        (x0, y1 + 0.20, z_can_bot),
        (x0, y1 + 0.20, z_can_top),
        (cx_out, y1 + 0.20, z_can_top)
    ]
    faces.append((pts_fascia_end_side, col_canopy, (0.0, 1.0, 0.0), pen_canopy, -22.0, {"type": "canopy_fascia"}))

    # C) Cubierta superior impermeable de marquesina
    pts_roof_front = [(x0, y0, z_can_top), (x1 + 0.20, y0, z_can_top), (x1 + 0.20, cy_out, z_can_top), (cx_out, cy_out, z_can_top)]
    faces.append((pts_roof_front, QColor("#17202A"), (0, 0, 1), None, -21.0, {"type": "canopy_roof"}))
    pts_roof_side = [(x0, y0, z_can_top), (cx_out, cy_out, z_can_top), (cx_out, y1 + 0.20, z_can_top), (x0, y1 + 0.20, z_can_top)]
    faces.append((pts_roof_side, QColor("#17202A"), (0, 0, 1), None, -21.0, {"type": "canopy_roof"}))

    # -------------------------------------------------------------
    # 3. VOLUMEN SUPERIOR RETRANQUEADO (MODULAR HORIZONTAL SPANDREL PANELS)
    # -------------------------------------------------------------
    # Desde z_can_top (4.0m) hasta z_portal_frieze_bot (~9.0m)
    z_spandrel_bot = z_can_top
    z_frieze_bot = max(z_spandrel_bot + 2.0, h_portal - 2.50)

    # Panelado frontal
    pts_spandrel_front = [
        (x0, y0, z_spandrel_bot),
        (x1, y0, z_spandrel_bot),
        (x1, y0, z_frieze_bot),
        (x0, y0, z_frieze_bot)
    ]
    faces.append((pts_spandrel_front, col_spandrel, n_front, pen_mullion, -10.0, {"type": "entrance_spandrel"}))

    # Panelado lateral
    pts_spandrel_side = [
        (x0, y0, z_spandrel_bot),
        (x0, y1, z_spandrel_bot),
        (x0, y1, z_frieze_bot),
        (x0, y0, z_frieze_bot)
    ]
    faces.append((pts_spandrel_side, col_spandrel, n_side, pen_mullion, -10.0, {"type": "entrance_spandrel"}))

    # 4 Franjas horizontales modulares con juntas rehundidas oscuras
    num_bands = 4
    dh_band = (z_frieze_bot - z_spandrel_bot) / num_bands
    col_joint = QColor("#64748B")
    pen_joint = QPen(col_joint, 1.4)
    for bi in range(1, num_bands):
        zj = z_spandrel_bot + bi * dh_band
        # Junta frontal
        faces.append(([(x0, y0, zj - 0.02), (x1, y0, zj - 0.02), (x1, y0, zj + 0.02), (x0, y0, zj + 0.02)],
                      QColor("#475569"), n_front, None, -12.0, {"type": "spandrel_joint"}))
        # Junta lateral
        faces.append(([(x0, y0, zj - 0.02), (x0, y1, zj - 0.02), (x0, y1, zj + 0.02), (x0, y0, zj + 0.02)],
                      QColor("#475569"), n_side, None, -12.0, {"type": "spandrel_joint"}))

    # -------------------------------------------------------------
    # 4. MARCO PÓRTICO MONUMENTAL EXTERIOR (BLUE MICROPERFORATED PORTAL)
    # -------------------------------------------------------------
    # Extruido hacia el exterior por p_depth
    pylon_w = 1.30  # Ancho de pilares
    px_out = x0 + n_side[0] * p_depth
    py_out = y0 + n_front[1] * p_depth

    # A) PILAR VERTICAL LATERAL (Extremo en fachada poniente)
    y_pyl_start = y1 - pylon_w
    y_pyl_end = y1
    pts_pylon_side_ext = [
        (px_out, y_pyl_start, z_floor),
        (px_out, y_pyl_end, z_floor),
        (px_out, y_pyl_end, h_portal),
        (px_out, y_pyl_start, h_portal)
    ]
    faces.append((pts_pylon_side_ext, col_portal, n_side, pen_portal, -30.0, {"type": "portal_pylon_side"}))

    # Cara lateral de retorno hacia muro
    pts_pylon_side_ret = [
        (px_out, y_pyl_end, z_floor),
        (x0, y_pyl_end, z_floor),
        (x0, y_pyl_end, h_portal),
        (px_out, y_pyl_end, h_portal)
    ]
    faces.append((pts_pylon_side_ret, col_portal.darker(110), (0, 1, 0), pen_portal, -30.0, {"type": "portal_return"}))

    # Micro-perforación / cuadrícula modular en pilar lateral
    grid_col = col_portal.lighter(120)
    for y_step_i in range(1, 10):
        py_grid = y_pyl_start + y_step_i * (pylon_w / 10.0)
        faces.append(([(px_out, py_grid, z_floor), (px_out, py_grid, h_portal), (px_out, py_grid, h_portal), (px_out, py_grid, z_floor)],
                      grid_col, n_side, QPen(grid_col, 0.6), -31.0, {"type": "microperforation"}))

    # B) PILAR VERTICAL FRONTAL (Extremo en fachada sur)
    x_pyl_start = x1 - pylon_w
    x_pyl_end = x1
    pts_pylon_front_ext = [
        (x_pyl_start, py_out, z_floor),
        (x_pyl_end, py_out, z_floor),
        (x_pyl_end, py_out, h_portal),
        (x_pyl_start, py_out, h_portal)
    ]
    faces.append((pts_pylon_front_ext, col_portal, n_front, pen_portal, -30.0, {"type": "portal_pylon_front"}))

    # Cara lateral de retorno frontal
    pts_pylon_front_ret = [
        (x_pyl_end, py_out, z_floor),
        (x_pyl_end, y0, z_floor),
        (x_pyl_end, y0, h_portal),
        (x_pyl_end, py_out, h_portal)
    ]
    faces.append((pts_pylon_front_ret, col_portal.darker(110), (1, 0, 0), pen_portal, -30.0, {"type": "portal_return"}))

    # C) FRISO MONUMENTAL SUPERIOR (HIGH PARAPET FRIEZE WITH TENANT SIGN)
    # Cara frontal del friso
    pts_frieze_front = [
        (px_out, py_out, z_frieze_bot),
        (x_pyl_end, py_out, z_frieze_bot),
        (x_pyl_end, py_out, h_portal),
        (px_out, py_out, h_portal)
    ]
    faces.append((pts_frieze_front, col_portal, n_front, pen_portal, -32.0, {"type": "portal_frieze_front"}))

    # Cara lateral del friso
    pts_frieze_side = [
        (px_out, y_pyl_end, z_frieze_bot),
        (px_out, py_out, z_frieze_bot),
        (px_out, py_out, h_portal),
        (px_out, y_pyl_end, h_portal)
    ]
    faces.append((pts_frieze_side, col_portal, n_side, pen_portal, -32.0, {"type": "portal_frieze_side"}))

    # Tapa superior del friso (Roof copete)
    pts_frieze_top_front = [(x0, y0, h_portal), (x_pyl_end, y0, h_portal), (x_pyl_end, py_out, h_portal), (px_out, py_out, h_portal)]
    faces.append((pts_frieze_top_front, col_portal.darker(130), (0, 0, 1), pen_portal, -31.0, {"type": "portal_cap"}))
    pts_frieze_top_side = [(x0, y0, h_portal), (px_out, py_out, h_portal), (px_out, y_pyl_end, h_portal), (x0, y_pyl_end, h_portal)]
    faces.append((pts_frieze_top_side, col_portal.darker(130), (0, 0, 1), pen_portal, -31.0, {"type": "portal_cap"}))

    # -------------------------------------------------------------
    # 5. FAJA PERIMETRAL BLANCA ILUMINADA (INNER WHITE ILLUMINATED REVEAL)
    # -------------------------------------------------------------
    # Marco blanco con tira de iluminación continua indirecta que enmarca el portal
    band_w = 0.45
    col_light_strip = QColor("#FFFFFF")
    pen_light_strip = QPen(QColor("#E0F2FE"), 1.2)

    # Viga inferior del friso (Plafón blanco iluminado)
    pts_light_frieze_front = [
        (px_out, py_out, z_frieze_bot),
        (x_pyl_start, py_out, z_frieze_bot),
        (x_pyl_start, y0, z_frieze_bot),
        (x0, y0, z_frieze_bot)
    ]
    faces.append((pts_light_frieze_front, col_light_strip, (0, 0, -1), pen_light_strip, -35.0, {"type": "portal_light_band"}))

    # Faja frontal vertical blanca
    pts_light_vert_front = [
        (x_pyl_start - band_w, py_out + 0.01, z_spandrel_bot),
        (x_pyl_start, py_out + 0.01, z_spandrel_bot),
        (x_pyl_start, py_out + 0.01, z_frieze_bot),
        (x_pyl_start - band_w, py_out + 0.01, z_frieze_bot)
    ]
    faces.append((pts_light_vert_front, col_light_strip, n_front, pen_light_strip, -35.0, {"type": "portal_light_band"}))

    # Faja lateral vertical blanca
    pts_light_vert_side = [
        (px_out + 0.01, y_pyl_start - band_w, z_spandrel_bot),
        (px_out + 0.01, y_pyl_start, z_spandrel_bot),
        (px_out + 0.01, y_pyl_start, z_frieze_bot),
        (px_out + 0.01, y_pyl_start - band_w, z_frieze_bot)
    ]
    faces.append((pts_light_vert_side, col_light_strip, n_side, pen_light_strip, -35.0, {"type": "portal_light_band"}))

    # Faja frontal horizontal blanca superior
    pts_light_horiz_front = [
        (px_out, py_out + 0.01, z_frieze_bot),
        (x_pyl_start, py_out + 0.01, z_frieze_bot),
        (x_pyl_start, py_out + 0.01, z_frieze_bot + band_w),
        (px_out, py_out + 0.01, z_frieze_bot + band_w)
    ]
    faces.append((pts_light_horiz_front, col_light_strip, n_front, pen_light_strip, -35.0, {"type": "portal_light_band"}))

    # Faja lateral horizontal blanca superior
    pts_light_horiz_side = [
        (px_out + 0.01, y_pyl_start, z_frieze_bot),
        (px_out + 0.01, py_out, z_frieze_bot),
        (px_out + 0.01, py_out, z_frieze_bot + band_w),
        (px_out + 0.01, y_pyl_start, z_frieze_bot + band_w)
    ]
    faces.append((pts_light_horiz_side, col_light_strip, n_side, pen_light_strip, -35.0, {"type": "portal_light_band"}))

    # -------------------------------------------------------------
    # 6. RÓTULO 3D ILUMINADO "TENANT" & LOGOTIPO ARQUITECTÓNICO
    # -------------------------------------------------------------
    if sign_text:
        # Centrado en el friso monumental superior frontal
        z_text = z_frieze_bot + (h_portal - z_frieze_bot) * 0.52
        cx_text = (px_out + x_pyl_end) / 2.0
        n_chars = len(sign_text)
        char_scale = min(0.70, (width_x * 0.55) / max(1, n_chars))
        char_step = char_scale * 1.15
        x_start_text = cx_text - ((n_chars - 1) * char_step) / 2.0

        for ci, ch in enumerate(sign_text):
            if ch.strip():
                char_x = x_start_text + ci * char_step
                let_faces = build_3d_letter_faces(
                    letter=ch,
                    cx=char_x,
                    cy=py_out,
                    cz=z_text,
                    normal=n_front,
                    tangent=(1.0, 0.0, 0.0),
                    scale=char_scale,
                    depth=0.08
                )
                faces.extend(let_faces)

    # Logotipo "AV" en el pilar lateral (esquina superior izquierda como en la foto)
    if params.get("has_logo", True):
        z_logo = h_portal - 1.20
        y_logo = y_pyl_start + pylon_w * 0.45
        # Rombo / insignia blanca y naranja
        pts_logo_w1 = [
            (px_out - 0.02, y_logo - 0.20, z_logo - 0.25),
            (px_out - 0.02, y_logo - 0.05, z_logo - 0.25),
            (px_out - 0.02, y_logo + 0.10, z_logo + 0.25),
            (px_out - 0.02, y_logo - 0.05, z_logo + 0.25)
        ]
        faces.append((pts_logo_w1, QColor("#FFFFFF"), n_side, QPen(QColor("#E2E8F0"), 1.0), -38.0, {"type": "entrance_logo"}))

        pts_logo_o1 = [
            (px_out - 0.02, y_logo + 0.12, z_logo + 0.05),
            (px_out - 0.02, y_logo + 0.26, z_logo + 0.05),
            (px_out - 0.02, y_logo + 0.20, z_logo + 0.25),
            (px_out - 0.02, y_logo + 0.06, z_logo + 0.25)
        ]
        faces.append((pts_logo_o1, QColor("#F97316"), n_side, None, -39.0, {"type": "entrance_logo"}))

    return faces
