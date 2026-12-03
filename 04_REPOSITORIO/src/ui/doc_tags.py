# -*- coding: utf-8 -*-
"""
Documentación de Planos: Tags (claves) de elementos por categoría.

- Registro de tipos por categoría con claves consecutivas que inician en 01
  usando el prefijo oficial de la tabla de simbología (W-01, D-01, V-01, F-01, R-01, ...).
- Dibujo vectorial de tags estilo Revit: caja/forma según simbología + línea líder
  con punta de flecha abierta apuntando al elemento.

Este registro es la fuente única de claves para las vistas de planos y para la
futura lámina A600 (Tablas de Especificaciones).
"""

import math
from typing import Dict, List, Optional, Tuple, Any

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QFontMetricsF, QPolygonF


# Prefijo -> (forma de la simbología, descripción ES, descripción EN)
TAG_CATEGORIES: Dict[str, Tuple[str, str, str]] = {
    "W":   ("rect",    "TIPO DE MURO", "WALL TYPE"),
    "D":   ("pill",    "TIPO DE PUERTA / CORTINA", "DOOR / CURTAIN TYPE"),
    "V":   ("hexagon", "TIPO DE VENTANA", "WINDOW TYPE"),
    "LO":  ("rect",    "TIPO DE LOUVER", "LOUVER TYPE"),
    "EX":  ("rect",    "TIPO DE EQUIPO MECÁNICO", "MECHANICAL EQUIPMENT TYPE"),
    "DL":  ("rect",    "TIPO DE RAMPA NIVELADORA", "DOCK LEVELER TYPE"),
    "F":   ("rect",    "TIPO DE FIRME", "FLOOR TYPE"),
    "R":   ("rect",    "TIPO DE CUBIERTA", "ROOF TYPE"),
    "SKY": ("hexagon", "TIPO DE DOMO", "SKYLIGHT TYPE"),
    "CW":  ("rect",    "PASO DE GATO", "ROOF CATWALK"),
    "BP":  ("rect",    "TIPO DE BAJANTE PLUVIAL", "DOWNSPOUT TYPE"),
    "CP":  ("rect",    "CANALÓN", "GUTTER"),
    "KO":  ("rect",    "PANEL KNOCK-OUT", "KNOCK-OUT PANEL"),
}

# Orden de numeración dentro del prefijo D (puertas y cortinas comparten prefijo en la simbología)
_OPENING_PREFIX = {
    "EMERGENCY_DOOR": "D",
    "DOCKS": "D",
    "RAPID_DOOR": "D",
    "WINDOW": "V",
    "LOUVER": "LO",
    "EXHAUST": "EX",
    "KNOCK_OUT": "KO",
    "KNOCKOUT": "KO",
    "KO": "KO",
}
_OPENING_ORDER = ["EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "WINDOW", "LOUVER", "EXHAUST", "KNOCK_OUT"]


def _fmt_key(prefix: str, n: int) -> str:
    return f"{prefix}-{n:02d}"


def wall_system_kind(wh) -> str:
    ws = str(getattr(wh, 'wall_system', 'tilt')).lower()
    if "tilt" in ws:
        return "tilt"
    if "precast" in ws:
        return "precast"
    return "lamina"


class DocTagRegistry:
    """Calcula los tipos de cada categoría del modelo y les asigna claves consecutivas (01, 02, ...)."""

    def __init__(self, wh):
        self.wh = wh
        self.types: Dict[str, List[Dict[str, Any]]] = {p: [] for p in TAG_CATEGORIES}
        self._opening_keys: Dict[tuple, str] = {}
        self._firme_keys: Dict[tuple, str] = {}
        self._sky_keys: Dict[tuple, str] = {}
        self._dl_keys: Dict[tuple, str] = {}
        self.wall_keys: Dict[str, str] = {}   # rol ("main", "lower", "upper") -> clave
        if wh is not None:
            self._build()

    # ------------------------------------------------------------------
    def _add(self, prefix: str, sig: tuple, family: str, desc: str) -> str:
        key = _fmt_key(prefix, len(self.types[prefix]) + 1)
        self.types[prefix].append({"key": key, "prefix": prefix, "sig": sig, "family": family, "desc": desc})
        return key

    def _build(self):
        wh = self.wh

        # 1. Muros
        kind = wall_system_kind(wh)
        wall_fam = str(getattr(wh, 'selected_wall_type', 'Basic Wall'))
        if kind in ("tilt", "precast"):
            self.wall_keys["main"] = self._add("W", ("main", wall_fam), wall_fam,
                                                "Muro Tilt-Up" if kind == "tilt" else "Muro Precast")
        else:
            is_panel = "panel" in str(getattr(wh, 'lamina_wall_subtype', 'Lámina')).lower()
            if not is_panel:
                self.wall_keys["lower"] = self._add("W", ("lower", wall_fam), wall_fam, "Muro de Block")
                self.wall_keys["upper"] = self._add("W", ("upper", "lamina"), "Lámina Metálica", "Cerramiento de Lámina")
            else:
                self.wall_keys["upper"] = self._add("W", ("upper", "panel"), "Multipanel", "Cerramiento de Multipanel")

        # 2. Vanos (puertas, cortinas, ventanas, louvers, extractores)
        ops = list(getattr(wh, 'placed_wall_openings', []) or [])
        ops_sorted = sorted(
            [o for o in ops if o.get("opening_type") in _OPENING_PREFIX],
            key=lambda o: _OPENING_ORDER.index(o.get("opening_type"))
        )
        for op in ops_sorted:
            sig = self._opening_sig(op)
            if sig not in self._opening_keys:
                prefix = _OPENING_PREFIX[op.get("opening_type")]
                if prefix == "KO" or op.get("opening_type") in ("KNOCK_OUT", "KNOCKOUT", "KO"):
                    self._opening_keys[sig] = self._add("KO", sig, str(op.get("family_type", "HMO_KNOCK OUT")), "Panel Knock-Out")
                else:
                    self._opening_keys[sig] = self._add(prefix, sig, str(op.get("family_type", "")), str(op.get("label", "")))

        # 3. Rampas niveladoras (una por ancho de andén / rampa niveladora)
        for op in ops:
            if op.get("opening_type") in ("DOCKS", "DOCK_LEVELER"):
                sig = (round(float(op.get("width_m", 2.00)), 2),)
                if sig not in self._dl_keys:
                    self._dl_keys[sig] = self._add("DL", sig, "Rampa Niveladora", f"Ancho {sig[0]:.2f} m")

        # 4. Firmes
        try:
            firmes = wh.get_firmes() if hasattr(wh, 'get_firmes') else list(getattr(wh, 'firmes', []) or [])
        except Exception:
            firmes = list(getattr(wh, 'firmes', []) or [])
        for fm in firmes:
            sig = self._firme_sig(fm)
            if sig not in self._firme_keys:
                self._firme_keys[sig] = self._add("F", sig, str(fm.get("floor_type", "")), str(fm.get("name", "")))

        # 5. Cubierta
        self.roof_key = self._add("R", ("roof",), str(getattr(wh, 'selected_roof_type', 'Basic Roof')), "Cubierta")

        # 6. Domos
        try:
            skys = wh.calculate_skylights() if hasattr(wh, 'calculate_skylights') else []
        except Exception:
            skys = []
        for sk in skys:
            sig = self._sky_sig(sk)
            if sig not in self._sky_keys:
                self._sky_keys[sig] = self._add("SKY", sig, "Domo", f"{sig[0]:.2f} x {sig[1]:.2f} m")

        # 7. Pluviales y Paso de Gato
        self.bp_key = self._add("BP", ("bap",), str(getattr(wh, 'bap_type', 'Downspout')), "Bajante Pluvial")
        self.cp_key = self._add("CP", ("gutter",), str(getattr(wh, 'gutter_type', 'Gutter')), "Canalón")
        if getattr(wh, 'catwalk_modeled', False):
            cw_w = float(getattr(wh, 'catwalk_width', 0.60))
            self.cw_key = self._add("CW", ("catwalk", round(cw_w, 2)), "Paso de Gato Metálico", f"Ancho {cw_w:.2f} m")
        else:
            self.cw_key = None

    # ------------------------------------------------------------------
    @staticmethod
    def _opening_sig(op) -> tuple:
        return (
            op.get("opening_type", ""),
            str(op.get("family_type", "")),
            round(float(op.get("width_m", 0.0)), 2),
            round(float(op.get("height_m", 0.0)), 2),
        )

    @staticmethod
    def _firme_sig(fm) -> tuple:
        return (str(fm.get("floor_type", "")), round(float(fm.get("thickness", 0.15)), 3))

    @staticmethod
    def _sky_sig(sk) -> tuple:
        return (round(float(sk.get("width", 0.0)), 2), round(float(sk.get("length", 0.0)), 2))

    def opening_key(self, op) -> Optional[str]:
        k = self._opening_keys.get(self._opening_sig(op))
        if k:
            return k
        op_t = str(op.get("opening_type", "")).upper()
        if op_t in ("KNOCK_OUT", "KNOCKOUT", "KO"):
            if self.types["KO"]:
                return self.types["KO"][0]["key"]
            return "KO-01"
        return None

    def firme_key(self, fm) -> Optional[str]:
        return self._firme_keys.get(self._firme_sig(fm))

    def skylight_key(self, sk) -> Optional[str]:
        return self._sky_keys.get(self._sky_sig(sk))

    def dock_leveler_key(self, op) -> Optional[str]:
        return self._dl_keys.get((round(float(op.get("width_m", 2.74)), 2),))

    def all_types(self) -> List[Dict[str, Any]]:
        out = []
        for p in TAG_CATEGORIES:
            out.extend(self.types[p])
        return out


def shape_for_key(key: str) -> str:
    prefix = key.split("-")[0] if key else ""
    return TAG_CATEGORIES.get(prefix, ("rect", "", ""))[0]


def segments_intersect(p1: QPointF, p2: QPointF, q1: QPointF, q2: QPointF) -> bool:
    """Verifica si dos segmentos de línea se cruzan o se solapan colinealmente."""
    if max(p1.x(), p2.x()) < min(q1.x(), q2.x()) - 1e-4:
        return False
    if min(p1.x(), p2.x()) > max(q1.x(), q2.x()) + 1e-4:
        return False
    if max(p1.y(), p2.y()) < min(q1.y(), q2.y()) - 1e-4:
        return False
    if min(p1.y(), p2.y()) > max(q1.y(), q2.y()) + 1e-4:
        return False

    def ccw(a: QPointF, b: QPointF, c: QPointF) -> float:
        return (c.y() - a.y()) * (b.x() - a.x()) - (b.y() - a.y()) * (c.x() - a.x())

    d1 = ccw(p1, p2, q1)
    d2 = ccw(p1, p2, q2)
    d3 = ccw(q1, q2, p1)
    d4 = ccw(q1, q2, p2)

    if ((d1 > 1e-5 and d2 < -1e-5) or (d1 < -1e-5 and d2 > 1e-5)) and \
       ((d3 > 1e-5 and d4 < -1e-5) or (d3 < -1e-5 and d4 > 1e-5)):
        return True

    # Segmentos colineales horizontales que se enciman
    if abs(p1.y() - p2.y()) < 1e-4 and abs(q1.y() - q2.y()) < 1e-4 and abs(p1.y() - q1.y()) < 0.4:
        if max(min(p1.x(), p2.x()), min(q1.x(), q2.x())) < min(max(p1.x(), p2.x()), max(q1.x(), q2.x())) - 0.2:
            return True

    # Segmentos colineales verticales que se enciman
    if abs(p1.x() - p2.x()) < 1e-4 and abs(q1.x() - q2.x()) < 1e-4 and abs(p1.x() - q1.x()) < 0.4:
        if max(min(p1.y(), p2.y()), min(q1.y(), q2.y())) < min(max(p1.y(), p2.y()), max(q1.y(), q2.y())) - 0.2:
            return True

    return False


# ======================================================================
# DIBUJO DE TAGS
# ======================================================================
class TagPlacer:
    """Evita que los tags y sus líderes se encimen con otros tags, entre sí o con otra simbología."""

    def __init__(self):
        self.rects: List[QRectF] = []
        self.no_box_zones: List[QRectF] = []
        self.no_box_polys: List[QPolygonF] = []
        self.segments: List[Tuple[QPointF, QPointF]] = []

    def reserve_segment(self, p1: QPointF, p2: QPointF):
        self.segments.append((p1, p2))

    def free(self, rect: QRectF) -> bool:
        if any(rect.intersects(r) for r in self.rects):
            return False
        if any(rect.intersects(r) for r in self.no_box_zones):
            return False
        if self.no_box_polys:
            corners = [
                rect.center(),
                rect.topLeft(),
                rect.topRight(),
                rect.bottomLeft(),
                rect.bottomRight(),
            ]
            for poly in self.no_box_polys:
                if any(poly.containsPoint(pt, Qt.FillRule.OddEvenFill) for pt in corners):
                    return False
        for s1, s2 in self.segments:
            sx1, sy1 = min(s1.x(), s2.x()), min(s1.y(), s2.y())
            sx2, sy2 = max(s1.x(), s2.x()), max(s1.y(), s2.y())
            s_rect = QRectF(sx1 - 0.1, sy1 - 0.1, max(0.2, sx2 - sx1 + 0.2), max(0.2, sy2 - sy1 + 0.2))
            if rect.intersects(s_rect):
                return False
        return True

    def segment_free(self, p1: QPointF, p2: QPointF, pad: float = 0.20) -> bool:
        x1, y1 = min(p1.x(), p2.x()) - pad, min(p1.y(), p2.y()) - pad
        x2, y2 = max(p1.x(), p2.x()) + pad, max(p1.y(), p2.y()) + pad
        seg_r = QRectF(x1, y1, max(0.1, x2 - x1), max(0.1, y2 - y1))
        if any(seg_r.intersects(r) for r in self.rects):
            return False
        for s1, s2 in self.segments:
            if segments_intersect(p1, p2, s1, s2):
                return False
        return True

    def reserve(self, rect: QRectF):
        self.rects.append(rect)

    def reserve_no_box_zone(self, rect: QRectF):
        self.no_box_zones.append(rect)

    def reserve_no_box_poly(self, poly: QPolygonF):
        self.no_box_polys.append(poly)


TAG_TEXT_HEIGHT_MM = 2.5   # Texto de tags: Arial Narrow 2.5 mm


def _tag_font(is_sheet: bool) -> QFont:
    f = QFont("Arial Narrow", -1, QFont.Weight.Bold)
    if is_sheet:
        f.setPointSizeF(TAG_TEXT_HEIGHT_MM)
    else:
        f.setPixelSize(10)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
    return f


def tag_box_size(painter: QPainter, text: str, shape: str, is_sheet: bool) -> Tuple[float, float]:
    f = _tag_font(is_sheet)
    fm = QFontMetricsF(f, painter.device()) if painter.device() is not None else QFontMetricsF(f)
    tw = fm.horizontalAdvance(text)
    th = fm.height()
    pad_x = 0.9 if is_sheet else 4.0
    pad_y = 0.35 if is_sheet else 2.0
    w = tw + pad_x * 2.0
    h = th + pad_y * 2.0
    if shape == "hexagon":
        w += h * 0.85
    elif shape == "pill":
        w += h * 0.5
    elif shape == "diamond":
        w = w * 1.55
        h = h * 2.0
    return w, h


def _build_orthogonal_leader(
    tx: float, ty: float, ax: float, ay: float, hw: float, hh: float,
    push_dir: Tuple[float, float]
) -> List[QPointF]:
    cdx = tx - ax
    cdy = ty - ay
    if abs(cdx) <= hw and abs(cdy) <= hh:
        return []
    if math.hypot(cdx, cdy) <= 1e-6:
        return []
    pts: List[QPointF] = [QPointF(tx, ty)]
    vertical_first = abs(push_dir[1]) >= abs(push_dir[0])
    if vertical_first:
        # Destino: borde superior o inferior de la caja del tag (evita atravesar horizontalmente las cajas)
        y_edge = ay - hh if cdy < 0 else ay + hh
        if abs(cdx) <= hw * 0.85:
            pts.append(QPointF(tx, y_edge))
        else:
            y_elbow = ty + (y_edge - ty) * 0.45
            pts.append(QPointF(tx, y_elbow))
            pts.append(QPointF(ax, y_elbow))
            pts.append(QPointF(ax, y_edge))
    else:
        # Destino: borde lateral izquierdo o derecho de la caja del tag
        x_edge = ax - hw if cdx < 0 else ax + hw
        if abs(cdy) <= hh * 0.85:
            pts.append(QPointF(x_edge, ty))
        else:
            x_elbow = tx + (x_edge - tx) * 0.45
            pts.append(QPointF(x_elbow, ty))
            pts.append(QPointF(x_elbow, ay))
            pts.append(QPointF(x_edge, ay))
    return pts


def draw_doc_tag(
    painter: QPainter,
    target: Optional[QPointF],
    anchor: QPointF,
    text: str,
    is_sheet: bool = True,
    shape: Optional[str] = None,
    counter_rotation: float = 0.0,
    placer: Optional[TagPlacer] = None,
    push_dir: Tuple[float, float] = (0.0, -1.0),
) -> QRectF:
    """
    Dibuja un tag estilo Revit: forma con la clave + línea líder ortogonal con flecha abierta hacia `target`.
    - anchor: centro del tag (coordenadas locales del painter).
    - target: punto del elemento al que apunta la flecha (None = tag sin líder).
    - placer/push_dir: evita traslapes desplazando el tag lateralmente o hacia afuera.
    """
    shape = shape or shape_for_key(text)
    w, h = tag_box_size(painter, text, shape, is_sheet)
    hw, hh = w / 2.0, h / 2.0
    pad_box = 0.75 if is_sheet else 3.0

    # Resolver traslapes buscando primero desplazamientos laterales (en la misma franja) y luego hacia afuera
    ax0, ay0 = anchor.x(), anchor.y()
    ax, ay = ax0, ay0
    if placer is not None:
        dx, dy = push_dir
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        tx_d, ty_d = -dy, dx
        step_out = h + (1.2 if is_sheet else 5.0)
        step_tang = w * 0.50 + (0.6 if is_sheet else 2.5)

        candidates = []
        for k_out in (0, 1, 2, 3, 4):
            for k_tang in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8, 9, -9, 10, -10):
                candidates.append((k_out, k_tang))

        # Priorizar cercanía al elemento antes de alejarlo lateralmente a otra zona
        candidates.sort(key=lambda c: c[0] * 1.15 + abs(c[1]) * 1.0)

        chosen = None
        fallback = None
        for k_out, k_tang in candidates:
            cx_try = ax0 + dx * (k_out * step_out) + tx_d * (k_tang * step_tang)
            cy_try = ay0 + dy * (k_out * step_out) + ty_d * (k_tang * step_tang)
            r_try = QRectF(cx_try - hw, cy_try - hh, w, h).adjusted(-pad_box, -pad_box, pad_box, pad_box)
            if not placer.free(r_try):
                continue
            if fallback is None:
                fallback = (cx_try, cy_try)
            if target is not None:
                pts_try = _build_orthogonal_leader(target.x(), target.y(), cx_try, cy_try, hw, hh, (dx, dy))
                leader_ok = True
                for i in range(len(pts_try) - 1):
                    if not placer.segment_free(pts_try[i], pts_try[i + 1], pad=0.15 if is_sheet else 1.0):
                        leader_ok = False
                        break
                if not leader_ok:
                    continue
            chosen = (cx_try, cy_try)
            break

        if chosen is not None:
            ax, ay = chosen
        elif fallback is not None:
            ax, ay = fallback

    rect = QRectF(ax - hw, ay - hh, w, h)
    if placer is not None:
        placer.reserve(rect.adjusted(-pad_box, -pad_box, pad_box, pad_box))

    ink = QColor("#000000")
    pen_w = 0.18 if is_sheet else 1.0

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # 1. Línea líder ORTOGONAL (sin diagonales) + flecha abierta
    if target is not None:
        tx, ty = target.x(), target.y()
        pts = _build_orthogonal_leader(tx, ty, ax, ay, hw, hh, push_dir)
        if len(pts) >= 2:
            if placer is not None:
                for i in range(len(pts) - 1):
                    placer.reserve_segment(pts[i], pts[i + 1])
            pen_l = QPen(ink, pen_w)
            pen_l.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen_l.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            painter.setPen(pen_l)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF(pts))

            # Flecha abierta en el elemento, alineada con el primer tramo (siempre ortogonal)
            p1 = pts[1]
            sdx, sdy = p1.x() - tx, p1.y() - ty
            if math.hypot(sdx, sdy) > 1e-9:
                ah_len = 1.4 if is_sheet else 7.5
                ang = math.atan2(sdy, sdx)
                spread = math.radians(20.0)
                for s in (-spread, spread):
                    painter.drawLine(target, QPointF(tx + math.cos(ang + s) * ah_len,
                                                     ty + math.sin(ang + s) * ah_len))

    # 2. Forma del tag (contra-rotada para que siempre se lea horizontal)
    painter.translate(ax, ay)
    if counter_rotation:
        painter.rotate(-counter_rotation)
    local = QRectF(-w / 2.0, -h / 2.0, w, h)
    painter.setPen(QPen(ink, pen_w))
    painter.setBrush(QBrush(QColor("#FFFFFF")))

    if shape == "pill":
        painter.drawRoundedRect(local, h / 2.0, h / 2.0)
    elif shape == "hexagon":
        pt = h * 0.38
        painter.drawPolygon(QPolygonF([
            QPointF(local.left(), 0.0), QPointF(local.left() + pt, local.top()),
            QPointF(local.right() - pt, local.top()), QPointF(local.right(), 0.0),
            QPointF(local.right() - pt, local.bottom()), QPointF(local.left() + pt, local.bottom()),
        ]))
    elif shape == "diamond":
        painter.drawPolygon(QPolygonF([
            QPointF(0.0, local.top()), QPointF(local.right(), 0.0),
            QPointF(0.0, local.bottom()), QPointF(local.left(), 0.0),
        ]))
    elif shape == "text_only":
        pass
    else:
        painter.drawRect(local)

    painter.setFont(_tag_font(is_sheet))
    painter.setPen(ink)
    painter.drawText(local, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()
    return rect

