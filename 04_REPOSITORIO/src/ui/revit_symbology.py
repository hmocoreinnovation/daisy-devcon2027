# -*- coding: utf-8 -*-
"""
Revit Symbology Registry & Vector Rendering Engine
Replicación vectorial fiel y exacta de la familia de Revit de simbología oficial Hermosillo
(SIMBOLOGÍA / ICON LEGEND), con filtrado dinámico por lámina/plano y presencia en el modelo.
"""

from typing import List, Dict, Any, Optional
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPolygonF, QPainterPath, QFontMetricsF
)


class SymbologyItem:
    def __init__(
        self,
        id_code: str,
        category: str,
        shape_type: str,
        tag_txt: Any,  # str or tuple (es, en)
        desc_es: str,
        desc_en: str,
        default_sheets: Optional[List[str]] = None,
        check_fn=None
    ):
        self.id = id_code
        self.category = category
        self.shape_type = shape_type
        self.tag_txt = tag_txt
        self.desc_es = desc_es
        self.desc_en = desc_en
        self.default_sheets = default_sheets or []
        self.check_fn = check_fn

    def is_used_on(self, sheet_type: str, warehouse=None) -> bool:
        st = (sheet_type or "A100").upper()
        if self.check_fn is not None and warehouse is not None:
            return self.check_fn(st, warehouse)
        for s in self.default_sheets:
            if s in st:
                return True
        return False


def _has_placed_opening(wh, *opening_types: str) -> bool:
    if wh is None or not getattr(wh, 'is_modeled', False):
        return False
    openings = getattr(wh, 'placed_wall_openings', None) or []
    target_types = {t.upper() for t in opening_types}
    for op in openings:
        otype = (getattr(op, 'opening_type', None) or (op.get('opening_type') if isinstance(op, dict) else '') or '').upper()
        if otype in target_types:
            return True
    return False


def _check_elevacion(st: str, wh) -> bool:
    if "A100" in st:
        return bool(getattr(wh, 'is_modeled', False))
    return False


def _check_seccion(st: str, wh) -> bool:
    if any(s in st for s in ("A100", "A110", "A120", "A200", "A300")):
        return bool(getattr(wh, 'is_modeled', False))
    return False


def _check_firme(st: str, wh) -> bool:
    if wh is None or not getattr(wh, 'is_modeled', False):
        return False
    if "A100" in st or "A300" in st:
        try:
            firmes = [f for f in wh.get_firmes() if f.get("visible", True) and len(f.get("points", [])) >= 3]
            return len(firmes) > 0
        except Exception:
            return True
    return False


def _check_muro(st: str, wh) -> bool:
    if wh is None or not getattr(wh, 'is_modeled', False):
        return False
    if any(s in st for s in ("A100", "A200", "A300")):
        try:
            return len(wh.calculate_perimeter_walls()) > 0
        except Exception:
            return True
    return False


def _check_doors(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "EMERGENCY_DOOR")
    return False


def _check_curtains(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "DOCKS", "RAPID_DOOR")
    return False


def _check_windows(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "WINDOW")
    return False


def _check_louvers(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "LOUVER")
    return False


def _check_canceleria(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "CURTAIN_WALL", "CANCELERIA")
    return False


def _check_dock_leveler(st: str, wh) -> bool:
    if "A100" in st:
        return _has_placed_opening(wh, "DOCK_LEVELER", "DOCKS")
    return False


def _check_skylights(st: str, wh) -> bool:
    if "A110" in st:
        return bool(getattr(wh, 'skylights_modeled', False) and getattr(wh, 'skylights', None))
    return False


def _check_catwalk(st: str, wh) -> bool:
    if "A110" in st or "A300" in st:
        return bool(getattr(wh, 'catwalk_modeled', False))
    return False


def _check_exhaust(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "EXHAUST")
    if "A110" in st:
        return getattr(wh, 'exhaust_count', 0) > 0 or _has_placed_opening(wh, "EXHAUST")
    return False


def _check_emergency_exit(st: str, wh) -> bool:
    if "C100" in st:
        return _has_placed_opening(wh, "EMERGENCY_DOOR")
    return False


def _check_openings(st: str, wh) -> bool:
    if "A100" in st or "A200" in st:
        return _has_placed_opening(wh, "KNOCK_OUT", "DOCK_LEVELER_KO")
    return False


# Catálogo oficial estricto con las 33 opciones de la familia oficial de Revit
REVIT_SYMBOLOGY_CATALOG: List[SymbologyItem] = [
    # =========================================================================
    # COLUMNA 1: NIVELES Y COTAS ALTIMÉTRICAS (5 opciones)
    # =========================================================================
    SymbologyItem("npt_ffl", "Niveles", "level_target", ("NPT", "FFL"), "NIVEL DE PISO TERMINADO", "FINISHED FLOOR LEVEL", ["A200", "A300"]),
    SymbologyItem("na_dl", "Niveles", "level_target", ("NA", "DL"), "NIVEL DE ARRASTRE", "DRAG LEVEL", ["A300"]),
    SymbologyItem("nal_ch", "Niveles", "level_target", ("NAL", "CH"), "NIVEL DE ALTURA LIBRE", "CLEAR HEIGHT", ["A200", "A300"]),
    SymbologyItem("nsc_trl", "Niveles", "level_target", ("NSC", "TRL"), "NIVEL SUPERIOR DE CUBIERTA", "TOP ROOF LEVEL", ["A200", "A300"]),
    SymbologyItem("nsm_twl", "Niveles", "level_target", ("NSM", "TWL"), "NIVEL SUPERIOR DE MURO", "TOP WALL LEVEL", ["A200"]),

    # =========================================================================
    # COLUMNA 2: VISTAS, SITIO Y ANOTACIONES (13 opciones)
    # =========================================================================
    SymbologyItem("eje", "Vistas", "grid_bubble", "A", "INDICA EJE", "INDICATES GRID", ["C100", "A100", "A110", "A120", "A200", "A300"]),
    SymbologyItem("elevacion", "Vistas", "elevation_callout", None, "INDICA ELEVACIÓN", "INDICATES ELEVATION", ["A100"], check_fn=_check_elevacion),
    SymbologyItem("seccion", "Vistas", "section_callout", None, "INDICA SECCIÓN", "INDICATES SECTION", ["A100", "A110", "A120", "A200", "A300"], check_fn=_check_seccion),
    SymbologyItem("vano", "Anotación", "opening_box", None, "INDICA VANO", "INDICATES OPENING", ["A100", "A200"], check_fn=_check_openings),
    SymbologyItem("limite_prop", "Sitio", "property_line", None, "LÍMITE DE PROPIEDAD", "PROPERTY LINE", ["C100"]),
    SymbologyItem("sl_00", "Seguridad", "text_only", "SL-00", "LINEA DE VIDA", "LIFE LINE", []),
    SymbologyItem("malla_ciclon", "Sitio", "cyclonic_mesh", None, "MALLA CICLÓNICA", "CYCLONIC MESH", ["C100"]),
    SymbologyItem("cw_00", "Cubierta", "rect", "CW-00", "PASO DE GATO", "ROOF CATWALK", ["A110", "A300"], check_fn=_check_catwalk),
    SymbologyItem("pendiente", "Cubierta", "slope_triangle", None, "PORCENTAJE DE PENDIENTE", "SLOPE PERCENTAGE", ["A110", "A300"]),
    SymbologyItem("emergencia", "Seguridad", "emergency_exit", None, "SALIDA DE EMERGENCIA", "EMERGENCY EXIT", ["C100"], check_fn=_check_emergency_exit),
    SymbologyItem("norte", "Sitio", "north_arrow", None, "NORTE", "NORTH", ["C100"]),
    SymbologyItem("barda", "Sitio", "fence_circles", None, "INDICA BARDA ARQUITECTÓNICA", "INDICATES ARCHITECTURAL FENCE", ["C100"]),
    SymbologyItem("acceso", "Sitio", "access_wedge", None, "ACCESO", "ACCESS", ["C100"]),

    # =========================================================================
    # COLUMNA 3: TAGS Y ELEMENTOS ARQUITECTÓNICOS (15 opciones)
    # =========================================================================
    SymbologyItem("v_00", "Tags", "hexagon", "V-00", "TIPO DE VENTANA", "WINDOW TYPE", ["A100", "A200"], check_fn=_check_windows),
    SymbologyItem("rl_00", "Tags", "rect", "RL-00", "TIPO DE BARANDAL", "RAILING TYPE", []),
    SymbologyItem("cl_00", "Tags", "rect", "CL-00", "TIPO DE CANCELERÍA", "CURTAIN WALL TYPE", ["A100", "A200"], check_fn=_check_canceleria),
    SymbologyItem("cortina_d00", "Tags", "pill", "D-00", "TIPO DE CORTINA", "CURTAIN TYPE", ["A100", "A200"], check_fn=_check_curtains),
    SymbologyItem("r_00", "Tags", "rect", "R-00", "TIPO DE CUBIERTA", "ROOF TYPE", ["A110", "A300"]),
    SymbologyItem("sky_00", "Tags", "hexagon", "SKY-00", "TIPO DE DOMO", "SKYLIGHT TYPE", ["A110"], check_fn=_check_skylights),
    SymbologyItem("ex_00", "Tags", "rect", "EX-00", "TIPO DE EQUIPO MECÁNICO", "MECHANICAL EQUIPMENT TYPE", ["A100", "A110", "A200"], check_fn=_check_exhaust),
    SymbologyItem("f_00", "Tags", "rect", "F-00", "TIPO DE FIRME", "FLOOR TYPE", ["A100", "A300"], check_fn=_check_firme),
    SymbologyItem("lo_00", "Tags", "rect", "LO-00", "TIPO DE LOUVER", "LOUVER TYPE", ["A100", "A200"], check_fn=_check_louvers),
    SymbologyItem("w_00", "Tags", "rect", "W-00", "TIPO DE MURO", "WALL TYPE", ["A100", "A200", "A300"], check_fn=_check_muro),
    SymbologyItem("d_00", "Tags", "pill", "D-00", "TIPO DE PUERTA", "DOOR TYPE", ["A100", "A200"], check_fn=_check_doors),
    SymbologyItem("dl_00", "Tags", "rect", "DL-00", "TIPO DE RAMPA NIVELADORA", "DOCK LEVELER TYPE", ["A100"], check_fn=_check_dock_leveler),
    SymbologyItem("bp_00", "Pluviales", "rect", "BP-00", "TIPO DE BAJANTE PLUVIAL", "DOWNSPOUT TYPE", ["A110"]),
    SymbologyItem("bo_00", "Sitio", "rect", "BO-00", "TIPO DE BOLARDO", "BOLLARD TYPE", []),
    SymbologyItem("cp_00", "Pluviales", "rect", "CP-00", "INDICA CANALÓN", "INDICATES GUTTER", ["A110"]),
]


def get_active_sheet_symbols(sheet_type: str, warehouse=None) -> List[SymbologyItem]:
    st = (sheet_type or "A100").upper()
    used: List[SymbologyItem] = []
    seen_ids = set()

    for item in REVIT_SYMBOLOGY_CATALOG:
        if item.id in seen_ids:
            continue
        if item.is_used_on(st, warehouse):
            used.append(item)
            seen_ids.add(item.id)

    if not used:
        used = [item for item in REVIT_SYMBOLOGY_CATALOG if any(s in st for s in item.default_sheets)]

    return used


def _make_sym_font(size_val: float, is_sheet: bool, bold: bool = True, italic: bool = False) -> QFont:
    f = QFont("Arial Narrow", -1, QFont.Weight.Bold if bold else QFont.Weight.Normal)
    if is_sheet:
        f.setPointSizeF(size_val)
    else:
        f.setPixelSize(int(size_val))
    f.setItalic(italic)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
    return f


def draw_vector_symbol(
    painter: QPainter,
    item: SymbologyItem,
    target_rect: QRectF,
    is_light: bool = True,
    scale_factor: float = 1.0
):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    cx = target_rect.center().x()
    cy = target_rect.center().y()
    w = target_rect.width()
    h = target_rect.height()

    main_color = QColor("#000000") if is_light else QColor("#FFFFFF")
    gray_color = QColor("#71717A")
    red_color = QColor("#DC2626")

    is_sheet = (h < 20.0)
    pen_w = 0.22 if is_sheet else 1.0
    pen_thin = 0.16 if is_sheet else 0.8
    pen_bold = 0.30 if is_sheet else 1.3

    painter.setPen(QPen(main_color, pen_w))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    stype = item.shape_type

    # 1. NIVEL TARGET OFICIAL REVIT
    if stype == "level_target":
        es_txt, en_txt = item.tag_txt if isinstance(item.tag_txt, (tuple, list)) else (str(item.tag_txt), "")
        line_len = min(w * 0.70, h * 2.2) if is_sheet else 48.0
        x_start = cx - line_len / 2.0
        tr_r = min(h * 0.28, 2.2) if is_sheet else 6.5
        x_end = x_start + line_len - tr_r * 2.2

        painter.setPen(QPen(main_color, pen_w))
        painter.drawLine(QPointF(x_start, cy), QPointF(x_end, cy))

        f_lvl = _make_sym_font(1.7 if is_sheet else 8, is_sheet=is_sheet, bold=True)
        painter.setFont(f_lvl)

        tx_w = max(6.0, x_end - x_start)
        f_h = 2.4 if is_sheet else 11.0
        painter.setPen(main_color)
        painter.drawText(QRectF(x_start, cy - f_h * 1.05, tx_w, f_h),
                         Qt.AlignmentFlag.AlignCenter, es_txt)
        painter.setPen(gray_color)
        painter.drawText(QRectF(x_start, cy + 0.1, tx_w, f_h),
                         Qt.AlignmentFlag.AlignCenter, en_txt)

        tcx = x_end + tr_r
        tcy = cy
        cross_ext = tr_r * 0.35

        painter.setPen(QPen(main_color, pen_thin))
        painter.drawLine(QPointF(tcx, tcy - tr_r - cross_ext), QPointF(tcx, tcy + tr_r + cross_ext))
        painter.drawLine(QPointF(tcx - tr_r - cross_ext, tcy), QPointF(tcx + tr_r + cross_ext, tcy))

        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(tcx, tcy), tr_r, tr_r)

        painter.setBrush(main_color)
        painter.drawPie(QRectF(tcx - tr_r, tcy - tr_r, 2 * tr_r, 2 * tr_r), 0 * 16, 90 * 16)
        painter.drawPie(QRectF(tcx - tr_r, tcy - tr_r, 2 * tr_r, 2 * tr_r), 180 * 16, 90 * 16)

    # 2. ETIQUETA RECTANGULAR
    elif stype == "rect":
        tag_str = str(item.tag_txt or "")
        tw = min(w * 0.65, max(10.0, len(tag_str) * 2.3)) if is_sheet else 44.0
        th = min(h * 0.55, 4.2) if is_sheet else 20.0
        tag_rect = QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th)

        painter.setPen(QPen(main_color, pen_w))
        painter.drawRect(tag_rect)

        f_tag = _make_sym_font(1.9 if is_sheet else 9, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_str)

    # 3. ETIQUETA OVAL / PÍLDORA
    elif stype == "pill":
        tag_str = str(item.tag_txt or "")
        tw = min(w * 0.65, max(11.0, len(tag_str) * 2.4)) if is_sheet else 46.0
        th = min(h * 0.55, 4.2) if is_sheet else 20.0
        tag_rect = QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th)
        r = th / 2.0

        painter.setPen(QPen(main_color, pen_w))
        painter.drawRoundedRect(tag_rect, r, r)

        f_tag = _make_sym_font(1.9 if is_sheet else 9, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_str)

    # 4. ETIQUETA HEXAGONAL
    elif stype == "hexagon":
        tag_str = str(item.tag_txt or "")
        tw = min(w * 0.68, max(12.0, len(tag_str) * 2.5)) if is_sheet else 48.0
        th = min(h * 0.55, 4.2) if is_sheet else 20.0
        pt_w = th * 0.38

        poly = QPolygonF([
            QPointF(cx - tw / 2.0, cy),
            QPointF(cx - tw / 2.0 + pt_w, cy - th / 2.0),
            QPointF(cx + tw / 2.0 - pt_w, cy - th / 2.0),
            QPointF(cx + tw / 2.0, cy),
            QPointF(cx + tw / 2.0 - pt_w, cy + th / 2.0),
            QPointF(cx - tw / 2.0 + pt_w, cy + th / 2.0)
        ])
        painter.setPen(QPen(main_color, pen_w))
        painter.drawPolygon(poly)

        f_tag = _make_sym_font(1.9 if is_sheet else 9, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 5. ETIQUETA ROMBO / DIAMOND (<SKY-00>)
    elif stype == "diamond":
        tag_str = str(item.tag_txt or "")
        tw = min(w * 0.70, 14.0) if is_sheet else 50.0
        th = min(h * 0.65, 4.8) if is_sheet else 22.0

        poly = QPolygonF([
            QPointF(cx, cy - th / 2.0),
            QPointF(cx + tw / 2.0, cy),
            QPointF(cx, cy + th / 2.0),
            QPointF(cx - tw / 2.0, cy)
        ])
        painter.setPen(QPen(main_color, pen_w))
        painter.drawPolygon(poly)

        f_tag = _make_sym_font(1.6 if is_sheet else 8, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 6. TRIÁNGULO INVERTIDO (WF-00)
    elif stype == "triangle_down":
        tag_str = str(item.tag_txt or "")
        tw = min(w * 0.60, 11.0) if is_sheet else 44.0
        th = min(h * 0.60, 4.6) if is_sheet else 20.0

        poly = QPolygonF([
            QPointF(cx - tw / 2.0, cy - th / 2.0),
            QPointF(cx + tw / 2.0, cy - th / 2.0),
            QPointF(cx, cy + th / 2.0)
        ])
        painter.setPen(QPen(main_color, pen_w))
        painter.drawPolygon(poly)

        f_tag = _make_sym_font(1.6 if is_sheet else 8, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th * 0.75), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 6b. TEXTO DIRECTO SIN BORDE (SL-00)
    elif stype == "text_only":
        tag_str = str(item.tag_txt or "")
        f_tag = _make_sym_font(2.1 if is_sheet else 10, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - w * 0.45, cy - h * 0.45, w * 0.9, h * 0.9), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 7. FLECHA / CUÑA DE ACCESO Y SALIDA DE EMERGENCIA
    elif stype in ("access_wedge", "emergency_exit"):
        tw = 11.0 if is_sheet else 40.0
        th = 3.6 if is_sheet else 14.0
        # Mitad izquierda: relleno blanco con borde fino
        poly_left = QPolygonF([
            QPointF(cx - tw / 2.0, cy + th / 2.0),
            QPointF(cx, cy - th / 2.0),
            QPointF(cx, cy + th * 0.25),
            QPointF(cx - tw * 0.2, cy + th * 0.08)
        ])
        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawPolygon(poly_left)

        # Mitad derecha: relleno negro sólido
        poly_right = QPolygonF([
            QPointF(cx, cy - th / 2.0),
            QPointF(cx + tw / 2.0, cy + th / 2.0),
            QPointF(cx + tw * 0.2, cy + th * 0.08),
            QPointF(cx, cy + th * 0.25)
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(main_color)
        painter.drawPolygon(poly_right)

    # 8. ARRANQUE DE DESPIECE
    elif stype == "start_point":
        sz = 4.2 if is_sheet else 16.0
        painter.setPen(QPen(main_color, pen_w))
        painter.drawRect(QRectF(cx - sz / 2.0, cy - sz / 2.0, sz, sz))
        painter.drawLine(QPointF(cx - sz * 0.7, cy), QPointF(cx + sz * 0.7, cy))
        painter.drawLine(QPointF(cx, cy - sz * 0.7), QPointF(cx, cy + sz * 0.7))
        d = sz * 0.25
        painter.drawLine(QPointF(cx - sz/2 - d, cy - sz/2), QPointF(cx - sz/2, cy - sz/2))
        painter.drawLine(QPointF(cx + sz/2, cy - sz/2), QPointF(cx + sz/2 + d, cy - sz/2))
        painter.drawLine(QPointF(cx - sz/2 - d, cy + sz/2), QPointF(cx - sz/2, cy + sz/2))
        painter.drawLine(QPointF(cx + sz/2, cy + sz/2), QPointF(cx + sz/2 + d, cy + sz/2))

    # 9. BARDA ARQUITECTÓNICA
    elif stype == "fence_circles":
        line_len = 14.0 if is_sheet else 50.0
        painter.setPen(QPen(main_color, pen_w))
        painter.drawLine(QPointF(cx - line_len / 2.0, cy), QPointF(cx + line_len / 2.0, cy))
        cr = 1.3 if is_sheet else 5.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(cx - line_len * 0.25, cy), cr, cr)
        painter.drawEllipse(QPointF(cx + line_len * 0.25, cy), cr, cr)

    # 10. CAMBIO DE MATERIAL EN MURO
    elif stype == "wall_mat_change":
        line_len = 5.5 if is_sheet else 20.0
        p1 = QPointF(cx - line_len * 0.35, cy + line_len * 0.35)
        p2 = QPointF(cx + line_len * 0.35, cy - line_len * 0.35)
        painter.setPen(QPen(main_color, pen_w))
        painter.drawLine(p1, p2)
        cr = 1.1 if is_sheet else 4.0
        painter.setBrush(main_color)
        painter.drawEllipse(p2, cr, cr)

    # 11. CAMBIO DE MATERIAL EN PISO
    elif stype == "floor_mat_change":
        sz = 3.2 if is_sheet else 12.0
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(45)
        painter.fillRect(QRectF(-sz / 2.0, -sz / 2.0, sz, sz), main_color)
        painter.restore()

    # 12. NO. COORDENADA (P-01)
    elif stype == "coord_target":
        sz = 3.6 if is_sheet else 14.0
        tag_str = str(item.tag_txt or "P-01")
        painter.save()
        painter.translate(cx - (2.0 if is_sheet else 8.0), cy)
        painter.rotate(45)
        painter.setPen(QPen(main_color, pen_thin))
        painter.drawRect(QRectF(-sz/2, -sz/2, sz, sz))
        painter.fillRect(QRectF(-sz/2, -sz/2, sz/2, sz/2), main_color)
        painter.fillRect(QRectF(0, 0, sz/2, sz/2), main_color)
        painter.restore()

        f_tag = _make_sym_font(1.6 if is_sheet else 8, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx + (1.0 if is_sheet else 4.0), cy - (2.0 if is_sheet else 8.0),
                                w * 0.4, 4.0 if is_sheet else 16.0),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, tag_str)

    # 13. CAMBIO DE NIVEL
    elif stype == "level_change":
        bw = 5.0 if is_sheet else 18.0
        bh = 2.4 if is_sheet else 9.0
        painter.fillRect(QRectF(cx - bw, cy - bh, bw, bh), main_color)
        painter.setPen(QPen(main_color, pen_w))
        painter.drawRect(QRectF(cx, cy, bw, bh))

    # 14. VISTA DE DETALLE
    elif stype == "detail_view":
        bw = 8.0 if is_sheet else 30.0
        bh = 4.5 if is_sheet else 18.0
        bracket_rect = QRectF(cx - bw / 2.0 - (2.0 if is_sheet else 8.0), cy - bh / 2.0, bw * 0.65, bh)
        painter.setPen(QPen(main_color, pen_thin, Qt.PenStyle.DashLine))
        painter.drawRoundedRect(bracket_rect, 1.0 if is_sheet else 4.0, 1.0 if is_sheet else 4.0)

        cr = 2.2 if is_sheet else 8.0
        bcx = cx + (3.0 if is_sheet else 12.0)
        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(bcx, cy), cr, cr)
        painter.drawLine(QPointF(bcx - cr, cy), QPointF(bcx + cr, cy))

        f_tag = _make_sym_font(1.4 if is_sheet else 7, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(bcx - cr, cy - cr, 2 * cr, cr), Qt.AlignmentFlag.AlignCenter, "1")
        painter.drawText(QRectF(bcx - cr, cy, 2 * cr, cr), Qt.AlignmentFlag.AlignCenter, "A101")

    # 15. EJE ESTRUCTURAL (grid_bubble)
    elif stype == "grid_bubble":
        r = 2.8 if is_sheet else 10.0
        tag_str = str(item.tag_txt or "A")
        cross_ext = r * 0.4

        painter.setPen(QPen(main_color, pen_thin))
        painter.drawLine(QPointF(cx, cy - r - cross_ext), QPointF(cx, cy + r + cross_ext))
        painter.drawLine(QPointF(cx - r - cross_ext, cy), QPointF(cx + r + cross_ext, cy))

        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        f_tag = _make_sym_font(2.4 if is_sheet else 11, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 16. INDICADOR DE ELEVACIÓN
    elif stype == "elevation_callout":
        r = 2.6 if is_sheet else 10.0
        arr_h = r * 0.85

        poly = QPolygonF([
            QPointF(cx, cy - r - arr_h),
            QPointF(cx + r * 0.8, cy - r * 0.35),
            QPointF(cx - r * 0.8, cy - r * 0.35)
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(main_color)
        painter.drawPolygon(poly)

        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(cx, cy), r, r)
        painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))

        f_tag = _make_sym_font(1.3 if is_sheet else 6, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - r, cy - r, 2 * r, r), Qt.AlignmentFlag.AlignCenter, "#")
        painter.drawText(QRectF(cx - r, cy, 2 * r, r), Qt.AlignmentFlag.AlignCenter, "A-200")

    # 17. INDICADOR DE SECCIÓN
    elif stype == "section_callout":
        r = 2.6 if is_sheet else 10.0
        bcx = cx - r * 0.6
        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(bcx, cy), r, r)
        painter.drawLine(QPointF(bcx - r, cy), QPointF(bcx + r, cy))

        flag = QPolygonF([
            QPointF(bcx + r, cy),
            QPointF(bcx + r + r * 1.4, cy - r * 0.85),
            QPointF(bcx + r + r * 1.4, cy + r * 0.85)
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(main_color)
        painter.drawPolygon(flag)

        f_tag = _make_sym_font(1.3 if is_sheet else 6, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(bcx - r, cy - r, 2 * r, r), Qt.AlignmentFlag.AlignCenter, "#")
        painter.drawText(QRectF(bcx - r, cy, 2 * r, r), Qt.AlignmentFlag.AlignCenter, "A-300")

    # 18. INDICA VANO
    elif stype == "opening_box":
        bw = 8.5 if is_sheet else 32.0
        bh = 4.2 if is_sheet else 16.0
        r_box = QRectF(cx - bw / 2.0, cy - bh / 2.0, bw, bh)
        painter.setPen(QPen(main_color, pen_w))
        painter.drawRect(r_box)
        painter.drawLine(r_box.topLeft(), r_box.bottomRight())
        painter.drawLine(r_box.bottomLeft(), r_box.topRight())

    # 19. LÍMITE DE PROPIEDAD
    elif stype == "property_line":
        line_len = 14.0 if is_sheet else 50.0
        painter.setPen(QPen(red_color, pen_bold, Qt.PenStyle.DashDotDotLine))
        painter.drawLine(QPointF(cx - line_len / 2.0, cy), QPointF(cx + line_len / 2.0, cy))

    # 20. MALLA CICLÓNICA
    elif stype == "cyclonic_mesh":
        line_len = 14.0 if is_sheet else 50.0
        painter.setPen(QPen(main_color, pen_w))
        painter.drawLine(QPointF(cx - line_len / 2.0, cy), QPointF(cx + line_len / 2.0, cy))
        xs = 1.1 if is_sheet else 4.0
        for offset in (-line_len * 0.25, 0, line_len * 0.25):
            px = cx + offset
            painter.drawLine(QPointF(px - xs, cy - xs), QPointF(px + xs, cy + xs))
            painter.drawLine(QPointF(px - xs, cy + xs), QPointF(px + xs, cy - xs))

    # 21. CÍRCULO NÚMERO
    elif stype == "circle_number":
        r = 2.6 if is_sheet else 10.0
        tag_str = str(item.tag_txt or "1")
        painter.setPen(QPen(main_color, pen_w))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        f_tag = _make_sym_font(2.1 if is_sheet else 9, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(main_color)
        painter.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, tag_str)

    # 22. NORTE
    elif stype == "north_arrow":
        r = 2.6 if is_sheet else 10.0
        painter.setPen(QPen(main_color, pen_thin))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(cx, cy), r, r)
        painter.drawLine(QPointF(cx, cy - r), QPointF(cx, cy + r))
        painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))

        poly = QPolygonF([
            QPointF(cx, cy - r * 1.3),
            QPointF(cx + r * 0.35, cy - r * 0.2),
            QPointF(cx, cy - r * 0.45)
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(main_color)
        painter.drawPolygon(poly)

    # 23. NUBE DE REVISIÓN
    elif stype == "revision_triangle":
        tw = 8.5 if is_sheet else 30.0
        th = 4.6 if is_sheet else 18.0
        poly = QPolygonF([
            QPointF(cx, cy - th / 2.0),
            QPointF(cx + tw / 2.0, cy + th / 2.0),
            QPointF(cx - tw / 2.0, cy + th / 2.0)
        ])
        painter.setPen(QPen(red_color, pen_w))
        painter.drawPolygon(poly)

        f_tag = _make_sym_font(1.6 if is_sheet else 8, is_sheet=is_sheet, bold=True)
        painter.setFont(f_tag)
        painter.setPen(red_color)
        painter.drawText(QRectF(cx - tw / 2.0, cy - th * 0.2, tw, th * 0.7),
                         Qt.AlignmentFlag.AlignCenter, "1")

    # 24. PENDIENTE (PORCENTAJE DE PENDIENTE - símbolo oficial de tabla de simbología)
    elif stype in ("slope_triangle", "slope_arrow"):
        f_top = _make_sym_font(1.35 if is_sheet else 7.2, is_sheet=is_sheet, bold=True)
        f_bot = _make_sym_font(1.15 if is_sheet else 6.2, is_sheet=is_sheet, bold=True)
        fm_top = QFontMetricsF(f_top)
        w_top = fm_top.horizontalAdvance("PENDIENTE")

        barb_w = 2.5 if is_sheet else 9.0
        barb_h = 1.05 if is_sheet else 3.8
        tw = max(12.0 if is_sheet else 44.0, w_top + barb_w + (1.4 if is_sheet else 5.0))
        x_start = cx - tw / 2.0
        x_end = cx + tw / 2.0
        y_line = cy + (0.35 if is_sheet else 1.5)

        # Línea horizontal base
        painter.setPen(QPen(main_color, pen_w))
        painter.drawLine(QPointF(x_start, y_line), QPointF(x_end, y_line))

        # Media punta de flecha sólida (cuña negra sobre el extremo izquierdo de la línea)
        wedge = QPolygonF([
            QPointF(x_start, y_line),
            QPointF(x_start + barb_w, y_line - barb_h),
            QPointF(x_start + barb_w, y_line),
        ])
        painter.setPen(QPen(main_color, pen_thin))
        painter.setBrush(QBrush(main_color))
        painter.drawPolygon(wedge)

        # Texto PENDIENTE arriba (a la derecha de la cuña)
        painter.setFont(f_top)
        painter.setPen(main_color)
        painter.drawText(
            QRectF(x_start + barb_w * 0.7, y_line - (2.4 if is_sheet else 9.5), tw - barb_w * 0.7, 2.2 if is_sheet else 8.5),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            "PENDIENTE"
        )

        # Texto SLOPE abajo en gris
        painter.setFont(f_bot)
        painter.setPen(gray_color)
        painter.drawText(
            QRectF(x_start, y_line + (0.15 if is_sheet else 0.8), tw, 2.0 if is_sheet else 7.5),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            "SLOPE"
        )

    # Fallback genérico
    else:
        tw = 8.0 if is_sheet else 30.0
        th = 4.0 if is_sheet else 16.0
        painter.drawRect(QRectF(cx - tw/2, cy - th/2, tw, th))

    painter.restore()
