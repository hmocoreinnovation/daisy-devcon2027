# -*- coding: utf-8 -*-
"""
Editor Interno de Ubicación de Vanos en Muro — Vista en Elevación
Permite editar interactivamente la posición horizontal de vanos sobre un muro seleccionado
con cotado dinámico estilo Revit, restricción visual obligatoria (hatch rojo diagonal)
para paños laterales (0.60 m) y entre vanos (0.60 m) en sistemas Tilt-up y Precast.
Soporta sembrar un segundo vano en el mismo muro con validación previa de espacio físico disponible.
"""

import math
from typing import List, Dict, Any, Optional

from PyQt6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QDoubleSpinBox, QComboBox, QFrame, QGroupBox, QMessageBox, QRadioButton,
    QButtonGroup, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QPointF, QRectF, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPolygonF, QMouseEvent,
    QPainterPath, QCursor
)
from src.ui.lucide_icons import get_lucide_icon


def are_openings_vertically_conflicting(op1: Dict[str, Any], op2: Dict[str, Any]) -> bool:
    """
    Determina si dos vanos comparten un rango vertical de cota (sill / antepecho a dintel).
    - Un elemento a nivel de piso (puerta, dock, cortina, knockout con sill < 2.50 m)
      NO interfiere horizontalmente con vanos altos (ventanas, extractores con sill >= 2.50 m).
    - Dos ventanas o extractores altos SÍ interfieren entre sí.
    - Dos puertas a nivel de piso SÍ interfieren entre sí.
    - Si sus intervalos verticales [sill, sill + height] se traslapan en altura, hay conflicto vertical.
    """
    s1 = float(op1.get("sill_m", 0.0) or 0.0)
    h1 = float(op1.get("height_m", 2.5) or 2.5)
    top1 = s1 + h1

    s2 = float(op2.get("sill_m", 0.0) or 0.0)
    h2 = float(op2.get("height_m", 2.5) or 2.5)
    top2 = s2 + h2

    # Si hay una clara separación vertical entre uno y otro (ej: ventana arriba de puerta)
    # se permite un margen de 0.05 m
    if top1 <= (s2 + 0.05) or top2 <= (s1 + 0.05):
        return False

    return True


class WallElevationCanvas(QWidget):
    """
    Canvas interactivo que dibuja el muro en elevación completa en primer plano,
    con zonas restringidas en achurado rojo diagonal a paños laterales (0.60m)
    y entre vanos contiguos (0.60m).
    Permite arrastre horizontal del vano con el ratón respetando estrictamente
    las restricciones normativas de Tilt-up y Precast.
    """
    offset_changed = pyqtSignal(float, float, float)  # (offset_x, dist_left, dist_right)
    opening_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.wall_id: str = ""
        self.facade: str = "SUR"
        self.wall_width: float = 6.00
        self.wall_height: float = 10.00
        self.wall_system: str = "tilt"
        self.is_tilt_or_precast: bool = True
        self.restriction_lat: float = 0.60    # Metros a paño lateral
        self.restriction_inter: float = 0.60  # Metros entre vanos contiguos

        self.openings: List[Dict[str, Any]] = []
        self.active_opening_idx: int = 0
        self.current_offset_x: float = 0.0

        # Estados de interacción con ratón
        self.is_dragging: bool = False
        self.drag_start_x: float = 0.0
        self.drag_start_offset: float = 0.0
        self.hovered_opening_idx: int = -1
        self.rendered_op_rects: List[tuple[int, QRectF]] = []

        self.setMouseTracking(True)
        self.setMinimumSize(600, 320)

    def set_data(self, wall_id: str, facade: str, wall_width: float, wall_height: float,
                 wall_system: str, restriction_lat: float, restriction_inter: float,
                 openings: List[Dict[str, Any]], active_idx: int = 0):
        self.wall_id = wall_id
        self.facade = facade
        self.wall_width = max(1.0, float(wall_width))
        self.wall_height = max(2.0, float(wall_height))
        self.wall_system = str(wall_system or "tilt").lower()
        self.is_tilt_or_precast = ("tilt" in self.wall_system or "precast" in self.wall_system)
        self.restriction_lat = max(0.0, float(restriction_lat if self.is_tilt_or_precast else 0.0))
        self.restriction_inter = max(0.0, float(restriction_inter if self.is_tilt_or_precast else 0.0))
        self.openings = list(openings or [])
        self.active_opening_idx = max(0, min(len(self.openings) - 1, active_idx)) if self.openings else 0
        if self.openings:
            self.current_offset_x = float(self.openings[self.active_opening_idx].get("offset_x", 0.0) or 0.0)
        else:
            self.current_offset_x = 0.0
        self.update()

    def set_active_opening_index(self, idx: int):
        if 0 <= idx < len(self.openings):
            self.active_opening_idx = idx
            self.current_offset_x = float(self.openings[idx].get("offset_x", 0.0) or 0.0)
            self._notify_offset_changed()
            self.update()

    def get_allowable_range(self) -> tuple[float, float]:
        """
        Calcula el rango permisible [min_offset, max_offset] respecto al centro del muro,
        considerando tanto los paños laterales como la separación mínima con otros vanos presentes.
        """
        if not self.openings or self.active_opening_idx >= len(self.openings):
            return (0.0, 0.0)
        op = self.openings[self.active_opening_idx]
        w_m = float(op.get("width_m", 2.0))
        r_lat = self.restriction_lat if self.is_tilt_or_precast else 0.0
        r_int = self.restriction_inter if self.is_tilt_or_precast else 0.0

        # Límites por paños del muro
        min_center = r_lat + w_m / 2.0
        max_center = self.wall_width - r_lat - w_m / 2.0

        # Si hay otros vanos en el mismo muro, se restringe la distancia con ellos
        # ÚNICAMENTE si existe conflicto o traslape vertical entre ambos
        curr_center = self.wall_width / 2.0 + self.current_offset_x
        for other_idx, other_op in enumerate(self.openings):
            if other_idx == self.active_opening_idx:
                continue
            # Si no hay conflicto vertical (ej: ventana arriba de puerta), no restringe horizontalmente
            if not are_openings_vertically_conflicting(op, other_op):
                continue
            other_w = float(other_op.get("width_m", 2.0))
            other_off = float(other_op.get("offset_x", 0.0) or 0.0)
            other_center = self.wall_width / 2.0 + other_off
            other_left = other_center - other_w / 2.0
            other_right = other_center + other_w / 2.0

            if other_center < curr_center or (abs(other_center - curr_center) < 1e-4 and other_idx < self.active_opening_idx):
                min_center = max(min_center, other_right + r_int + w_m / 2.0)
            elif other_center > curr_center or (abs(other_center - curr_center) < 1e-4 and other_idx > self.active_opening_idx):
                max_center = min(max_center, other_left - r_int - w_m / 2.0)

        min_off = min_center - self.wall_width / 2.0
        max_off = max_center - self.wall_width / 2.0

        if min_off > max_off:
            return (min_off, min_off)
        return (min_off, max_off)

    def set_offset_x(self, new_offset: float):
        min_off, max_off = self.get_allowable_range()
        clamped = max(min_off, min(max_off, new_offset)) if min_off <= max_off else min_off
        self.current_offset_x = round(clamped, 3)
        if self.openings and 0 <= self.active_opening_idx < len(self.openings):
            self.openings[self.active_opening_idx]["offset_x"] = self.current_offset_x
        self._notify_offset_changed()
        self.update()

    def _notify_offset_changed(self):
        if not self.openings or self.active_opening_idx >= len(self.openings):
            self.offset_changed.emit(0.0, 0.0, 0.0)
            return
        op = self.openings[self.active_opening_idx]
        w_m = float(op.get("width_m", 2.0))
        op_left = self.wall_width / 2.0 + self.current_offset_x - w_m / 2.0
        op_right = self.wall_width / 2.0 + self.current_offset_x + w_m / 2.0
        d_left = max(0.0, op_left)
        d_right = max(0.0, self.wall_width - op_right)
        self.offset_changed.emit(self.current_offset_x, d_left, d_right)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fondo del canvas
        painter.fillRect(self.rect(), QColor("#0D1520"))

        margin_l = 85
        margin_r = 85
        margin_t = 50
        margin_b = 65

        avail_w = self.width() - margin_l - margin_r
        avail_h = self.height() - margin_t - margin_b

        if avail_w <= 10 or avail_h <= 10 or self.wall_width <= 0:
            return

        scale_x = avail_w / self.wall_width
        scale_y = avail_h / max(1.0, self.wall_height)
        scale = min(scale_x, scale_y)

        wall_px_w = self.wall_width * scale
        wall_px_h = self.wall_height * scale

        origin_x = margin_l + (avail_w - wall_px_w) / 2.0
        ground_y = self.height() - margin_b
        top_y = ground_y - wall_px_h

        def to_screen(x_m: float, z_m: float) -> QPointF:
            return QPointF(origin_x + x_m * scale, ground_y - z_m * scale)

        # -----------------------------------------------------------------
        # 1. Terreno y Nivel Firme (NPT 0.00)
        # -----------------------------------------------------------------
        p_ground_pen = QPen(QColor("#475569"), 2.0)
        painter.setPen(p_ground_pen)
        painter.drawLine(QPointF(origin_x - 45, ground_y), QPointF(origin_x + wall_px_w + 45, ground_y))

        # Achurado bajo el firme
        sub_pen = QPen(QColor("#334155"), 1.0)
        painter.setPen(sub_pen)
        sx = origin_x - 40
        while sx < origin_x + wall_px_w + 40:
            painter.drawLine(QPointF(sx, ground_y), QPointF(sx - 12, ground_y + 14))
            sx += 14

        # Texto NPT ±0.00
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(QPen(QColor("#94A3B8")))
        painter.drawText(QPointF(origin_x - 75, ground_y + 4), "NPT ±0.00")

        # -----------------------------------------------------------------
        # 2. Panel de Muro (Primer Plano)
        # -----------------------------------------------------------------
        wall_rect = QRectF(origin_x, top_y, wall_px_w, wall_px_h)
        if self.is_tilt_or_precast:
            wall_brush = QBrush(QColor("#1E2D3D"))
            wall_pen = QPen(QColor("#3B82F6"), 1.8)
        else:
            wall_brush = QBrush(QColor("#1A2836"))
            wall_pen = QPen(QColor("#0284C7"), 1.8)

        painter.setBrush(wall_brush)
        painter.setPen(wall_pen)
        painter.drawRect(wall_rect)

        # Nervaduras si es sistema Lámina/Panel
        if not self.is_tilt_or_precast:
            rib_pen = QPen(QColor("#24384C"), 1.0)
            painter.setPen(rib_pen)
            mod_px = 1.00 * scale
            rx = origin_x + mod_px
            while rx < origin_x + wall_px_w - 2:
                painter.drawLine(QPointF(rx, top_y), QPointF(rx, ground_y))
                rx += mod_px

        # Corona / Pretil superior
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        painter.setPen(QPen(QColor("#94A3B8")))
        painter.drawText(QPointF(origin_x - 75, top_y + 4), f"+{self.wall_height:.2f} m")
        painter.drawText(QPointF(origin_x + wall_px_w + 10, top_y + 4), "N.S.M.")

        # -----------------------------------------------------------------
        # 3. ZONAS RESTRINGIDAS LATERALES (Hatch Rojo Diagonal)
        # Obligatorio para Tilt-up y Precast (0.60 m a paños laterales)
        # -----------------------------------------------------------------
        def draw_diagonal_red_hatch(z_rect: QRectF, label_tag: str):
            painter.save()
            painter.setClipRect(z_rect)
            painter.fillRect(z_rect, QColor(239, 68, 68, 45))
            hatch_pen = QPen(QColor(239, 68, 68, 200), 1.5, Qt.PenStyle.SolidLine)
            painter.setPen(hatch_pen)
            step = 13.0
            x_cur = z_rect.left() - z_rect.height()
            while x_cur < z_rect.right() + z_rect.height():
                painter.drawLine(
                    QPointF(x_cur, z_rect.bottom()),
                    QPointF(x_cur + z_rect.height(), z_rect.top())
                )
                x_cur += step
            painter.restore()

            # Texto vertical rotado
            painter.save()
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.setPen(QPen(QColor("#FECACA")))
            mid_x = z_rect.center().x()
            mid_y = z_rect.center().y()
            painter.translate(mid_x, mid_y)
            painter.rotate(-90)
            painter.drawText(QRectF(-130, -14, 260, 28), Qt.AlignmentFlag.AlignCenter, label_tag)
            painter.restore()

        if self.is_tilt_or_precast and self.restriction_lat > 0.0:
            r_lat_px = self.restriction_lat * scale
            rect_left_r = QRectF(origin_x, top_y, r_lat_px, wall_px_h)
            rect_right_r = QRectF(origin_x + wall_px_w - r_lat_px, top_y, r_lat_px, wall_px_h)

            for z_rect in (rect_left_r, rect_right_r):
                draw_diagonal_red_hatch(z_rect, f"⛔ RESTRICCIÓN ({self.restriction_lat:.2f} m)")
                # Línea de límite vertical punteada roja
                bound_pen = QPen(QColor("#EF4444"), 2.0, Qt.PenStyle.DashLine)
                painter.setPen(bound_pen)
                x_bound = z_rect.right() if z_rect == rect_left_r else z_rect.left()
                painter.drawLine(QPointF(x_bound, top_y), QPointF(x_bound, ground_y))

                # Placa superior con la dimensión
                painter.fillRect(QRectF(z_rect.left() + 2, top_y + 4, z_rect.width() - 4, 18), QColor("#7F1D1D"))
                painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
                painter.setPen(QPen(QColor("#FFFFFF")))
                painter.drawText(QRectF(z_rect.left() + 2, top_y + 4, z_rect.width() - 4, 18), Qt.AlignmentFlag.AlignCenter, f"{self.restriction_lat:.2f} m")

        # -----------------------------------------------------------------
        # 4. Vanos del Muro (Openings)
        # -----------------------------------------------------------------
        self.rendered_op_rects = []

        # Preparar posiciones actuales de todos los vanos
        op_positions = []
        for idx, op in enumerate(self.openings):
            is_active = (idx == self.active_opening_idx)
            w_m = float(op.get("width_m", 2.0))
            h_m = float(op.get("height_m", 2.5))
            sill_m = float(op.get("sill_m", 0.0))
            op_type = str(op.get("opening_type", ""))

            off_x = self.current_offset_x if is_active else float(op.get("offset_x", 0.0) or 0.0)
            center_x_local = self.wall_width / 2.0 + off_x
            op_left = center_x_local - w_m / 2.0
            op_right = center_x_local + w_m / 2.0

            p_tl = to_screen(op_left, sill_m + h_m)
            p_br = to_screen(op_right, sill_m)
            op_rect = QRectF(p_tl, p_br)
            self.rendered_op_rects.append((idx, op_rect))
            op_positions.append({
                "idx": idx,
                "op": op,
                "w_m": w_m,
                "h_m": h_m,
                "sill_m": sill_m,
                "op_type": op_type,
                "left_m": op_left,
                "right_m": op_right,
                "rect": op_rect,
                "is_active": is_active
            })

        # -----------------------------------------------------------------
        # 4.1 ZONA RESTRINGIDA ENTRE VANOS (Hatch Rojo Diagonal)
        # Cuando coexisten vanos en el mismo muro en Tilt-up / Precast
        # SOLO si existe interferencia/traslape vertical de alturas
        # -----------------------------------------------------------------
        if self.is_tilt_or_precast and self.restriction_inter > 0.0 and len(op_positions) >= 2:
            r_int = self.restriction_inter
            active_op_data = next((p for p in op_positions if p["is_active"]), None)
            if active_op_data:
                for other_p in op_positions:
                    if other_p["is_active"]:
                        continue
                    # Si no interfiere verticalmente (ej: extractor arriba de puerta), no hay franja roja
                    if not are_openings_vertically_conflicting(active_op_data["op"], other_p["op"]):
                        continue

                    # Determinar zona prohibida alrededor del vano fijo (other_p)
                    # Si el vano activo está a la izquierda del fijo
                    if active_op_data["left_m"] < other_p["left_m"]:
                        z_left_m = max(active_op_data["right_m"], other_p["left_m"] - r_int)
                        z_right_m = other_p["left_m"]
                        bound_is_left = True
                    else:
                        z_left_m = other_p["right_m"]
                        z_right_m = min(active_op_data["left_m"], other_p["right_m"] + r_int)
                        bound_is_left = False

                    if z_right_m > z_left_m + 0.005:
                        px_z_l = to_screen(z_left_m, 0.0).x()
                        px_z_r = to_screen(z_right_m, 0.0).x()
                        rect_inter_hatch = QRectF(px_z_l, top_y, px_z_r - px_z_l, wall_px_h)

                        draw_diagonal_red_hatch(rect_inter_hatch, f"⛔ MÍN. {r_int:.2f} m ENTRE VANOS")

                        bound_pen = QPen(QColor("#EF4444"), 2.0, Qt.PenStyle.DashLine)
                        painter.setPen(bound_pen)
                        x_bound = px_z_l if bound_is_left else px_z_r
                        painter.drawLine(QPointF(x_bound, top_y), QPointF(x_bound, ground_y))

        # Dibujar los vanos
        for p_data in op_positions:
            self._draw_opening_elevation(
                painter,
                p_data["rect"],
                p_data["op_type"],
                p_data["is_active"],
                p_data["op"].get("label", "Vano")
            )

        # -----------------------------------------------------------------
        # 5. Cotado Inteligente Dinámico Estilo Revit
        # -----------------------------------------------------------------
        dim_y = ground_y + 26
        dim_tick = 6

        def draw_dimension(x1_m: float, x2_m: float, label: str, is_warning: bool = False):
            pt1 = to_screen(x1_m, 0.0)
            pt2 = to_screen(x2_m, 0.0)
            px1 = pt1.x()
            px2 = pt2.x()
            if abs(px2 - px1) < 2:
                return

            col = QColor("#EF4444") if is_warning else QColor("#38BDF8")
            pen_dim = QPen(col, 1.5)

            # Líneas de referencia verticales desde el desplante
            p_ref = QPen(QColor(col.red(), col.green(), col.blue(), 130), 1.0, Qt.PenStyle.DotLine)
            painter.setPen(p_ref)
            painter.drawLine(QPointF(px1, ground_y + 2), QPointF(px1, dim_y + dim_tick + 2))
            painter.drawLine(QPointF(px2, ground_y + 2), QPointF(px2, dim_y + dim_tick + 2))

            # Línea base horizontal de cota
            painter.setPen(pen_dim)
            painter.drawLine(QPointF(px1, dim_y), QPointF(px2, dim_y))
            # Ticks a 45 grados estilo Revit
            painter.drawLine(QPointF(px1 - dim_tick, dim_y + dim_tick), QPointF(px1 + dim_tick, dim_y - dim_tick))
            painter.drawLine(QPointF(px2 - dim_tick, dim_y + dim_tick), QPointF(px2 + dim_tick, dim_y - dim_tick))

            # Texto numérico de cota situado debajo de la línea
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.setPen(QPen(col))
            txt_w = max(44.0, abs(px2 - px1))
            txt_rect = QRectF((px1 + px2) / 2.0 - txt_w / 2.0, dim_y + 3, txt_w, 16)
            painter.drawText(txt_rect, Qt.AlignmentFlag.AlignCenter, label)

        if len(op_positions) == 1:
            p_data = op_positions[0]
            op_left = p_data["left_m"]
            op_right = p_data["right_m"]
            w_m = p_data["w_m"]
            d_left = max(0.0, op_left)
            d_right = max(0.0, self.wall_width - op_right)

            warn_left = (self.is_tilt_or_precast and d_left <= self.restriction_lat + 0.005)
            warn_right = (self.is_tilt_or_precast and d_right <= self.restriction_lat + 0.005)

            draw_dimension(0.0, op_left, f"{d_left:.2f} m", warn_left)
            draw_dimension(op_left, op_right, f"{w_m:.2f} m", False)
            draw_dimension(op_right, self.wall_width, f"{d_right:.2f} m", warn_right)

        elif len(op_positions) >= 2:
            op_sorted = sorted(op_positions, key=lambda item: item["left_m"])
            prev_right = 0.0
            for i, p_data in enumerate(op_sorted):
                curr_left = p_data["left_m"]
                curr_right = p_data["right_m"]
                w_m = p_data["w_m"]
                dist_seg = max(0.0, curr_left - prev_right)

                is_lateral = (i == 0)
                # Solo advertir si es lateral, o si entre el vano actual y el anterior hay interferencia vertical
                conflicts_with_prev = True
                if not is_lateral:
                    prev_p = op_sorted[i - 1]
                    conflicts_with_prev = are_openings_vertically_conflicting(p_data["op"], prev_p["op"])

                warn_seg = (self.is_tilt_or_precast and conflicts_with_prev and dist_seg <= (self.restriction_lat if is_lateral else self.restriction_inter) + 0.005)
                draw_dimension(prev_right, curr_left, f"{dist_seg:.2f} m", warn_seg)
                draw_dimension(curr_left, curr_right, f"{w_m:.2f} m", False)
                prev_right = curr_right

            final_d = max(0.0, self.wall_width - prev_right)
            warn_final = (self.is_tilt_or_precast and final_d <= self.restriction_lat + 0.005)
            draw_dimension(prev_right, self.wall_width, f"{final_d:.2f} m", warn_final)

        # Cota superior de Ancho Total del Muro
        top_dim_y = top_y - 25
        pen_top = QPen(QColor("#94A3B8"), 1.2)
        painter.setPen(pen_top)
        painter.drawLine(QPointF(origin_x, top_dim_y), QPointF(origin_x + wall_px_w, top_dim_y))
        painter.drawLine(QPointF(origin_x - 6, top_dim_y + 6), QPointF(origin_x + 6, top_dim_y - 6))
        painter.drawLine(QPointF(origin_x + wall_px_w - 6, top_dim_y + 6), QPointF(origin_x + wall_px_w + 6, top_dim_y - 6))
        lbl_tot = f"ANCHO MURO: {self.wall_width:.2f} m"
        painter.fillRect(QRectF(origin_x + wall_px_w / 2.0 - 65, top_dim_y - 18, 130, 16), QColor("#0D1520"))
        painter.setPen(QPen(QColor("#CBD5E1")))
        painter.drawText(QRectF(origin_x + wall_px_w / 2.0 - 65, top_dim_y - 18, 130, 16), Qt.AlignmentFlag.AlignCenter, lbl_tot)

    def _draw_opening_elevation(self, painter: QPainter, rect: QRectF, op_type: str, is_active: bool, label: str):
        painter.save()

        if op_type in ("DOCKS", "RAPID_DOOR"):
            painter.fillRect(rect, QColor("#0F172A"))
            pen_frame = QPen(QColor("#F59E0B") if op_type == "DOCKS" else QColor("#A855F7"), 2.2)
            painter.setPen(pen_frame)
            painter.drawRect(rect)
            lama_pen = QPen(QColor("#334155"), 1.0)
            painter.setPen(lama_pen)
            step_y = 12.0
            cy = rect.top() + step_y
            while cy < rect.bottom() - 4:
                painter.drawLine(QPointF(rect.left() + 4, cy), QPointF(rect.right() - 4, cy))
                cy += step_y

        elif op_type == "EMERGENCY_DOOR":
            painter.fillRect(rect, QColor("#1E293B"))
            pen_door = QPen(QColor("#EF4444"), 2.2)
            painter.setPen(pen_door)
            painter.drawRect(rect)
            bar_y = rect.bottom() - rect.height() * 0.45
            bar_pen = QPen(QColor("#F87171"), 3.5)
            painter.setPen(bar_pen)
            painter.drawLine(QPointF(rect.left() + 10, bar_y), QPointF(rect.right() - 10, bar_y))

        elif op_type == "KNOCK_OUT":
            painter.fillRect(rect, QColor(245, 158, 11, 35))
            pen_ko = QPen(QColor("#F97316"), 2.0, Qt.PenStyle.DashLine)
            painter.setPen(pen_ko)
            painter.drawRect(rect)
            painter.drawLine(rect.topLeft(), rect.bottomRight())
            painter.drawLine(rect.bottomLeft(), rect.topRight())

        elif op_type in ("WINDOW", "LOUVER"):
            painter.fillRect(rect, QColor("#0369A1") if op_type == "WINDOW" else QColor("#334155"))
            pen_win = QPen(QColor("#38BDF8"), 2.0)
            painter.setPen(pen_win)
            painter.drawRect(rect)
            if op_type == "WINDOW":
                mx = rect.center().x()
                my = rect.center().y()
                painter.drawLine(QPointF(mx, rect.top()), QPointF(mx, rect.bottom()))
                painter.drawLine(QPointF(rect.left(), my), QPointF(rect.right(), my))

        else:
            painter.fillRect(rect, QColor("#1E293B"))
            painter.setPen(QPen(QColor("#38BDF8"), 2.0))
            painter.drawRect(rect)

        # Destacar vano activo con halo y manija de arrastre
        if is_active:
            glow_pen = QPen(QColor(56, 189, 248, 130), 6.0)
            painter.setPen(glow_pen)
            painter.drawRect(rect)
            act_pen = QPen(QColor("#38BDF8"), 2.5)
            painter.setPen(act_pen)
            painter.drawRect(rect)

            # Manija compacta y estilizada ubicada ARRIBA del vano para no tapar la ventana ni el extractor
            handle_w = 64.0
            handle_h = 16.0
            hy = rect.top() - handle_h - 4.0
            if hy < 20.0:
                hy = rect.bottom() + 4.0
            handle_rect = QRectF(rect.center().x() - handle_w / 2.0, hy, handle_w, handle_h)
            self._active_handle_rect = handle_rect

            painter.setBrush(QBrush(QColor(2, 132, 199, 230)))
            painter.setPen(QPen(QColor("#FFFFFF"), 0.8))
            painter.drawRoundedRect(handle_rect, 4.0, 4.0)
            painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
            painter.setPen(QPen(QColor("#FFFFFF")))
            painter.drawText(handle_rect, Qt.AlignmentFlag.AlignCenter, "⟷ Arrastrar")

        painter.restore()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            # Detectar si se hizo clic en algún vano o en la manija superior para seleccionarlo/arrastrarlo
            for idx, rect in self.rendered_op_rects:
                in_handle = (idx == self.active_opening_idx and hasattr(self, '_active_handle_rect') and self._active_handle_rect.contains(pos))
                if rect.contains(pos) or in_handle:
                    if idx != self.active_opening_idx:
                        self.set_active_opening_index(idx)
                        self.opening_selected.emit(idx)
                    self.is_dragging = True
                    self.drag_start_x = pos.x()
                    self.drag_start_offset = self.current_offset_x
                    self.setCursor(Qt.CursorShape.SizeHorCursor)
                    return

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.is_dragging:
            avail_w = self.width() - 170
            scale = avail_w / self.wall_width if self.wall_width > 0 else 50.0
            dx_px = event.position().x() - self.drag_start_x
            dx_m = dx_px / max(1.0, scale)
            target_offset = self.drag_start_offset + dx_m
            self.set_offset_x(target_offset)
        else:
            pos = event.position()
            hover_idx = -1
            for idx, rect in self.rendered_op_rects:
                in_h = (idx == self.active_opening_idx and hasattr(self, '_active_handle_rect') and self._active_handle_rect.contains(pos))
                if rect.contains(pos) or in_h:
                    hover_idx = idx
                    break
            if hover_idx != self.hovered_opening_idx:
                self.hovered_opening_idx = hover_idx
                self.setCursor(Qt.CursorShape.SizeHorCursor if hover_idx >= 0 else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self.is_dragging:
            self.is_dragging = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()


class AddSecondOpeningDialog(QDialog):
    """Diálogo para seleccionar el tipo de vano adicional a sembrar en el muro."""
    def __init__(self, parent=None, wall_width=6.0, r_lat=0.6, r_inter=0.6, existing_openings=None, existing_op=None):
        super().__init__(parent)
        self.wall_width = wall_width
        self.r_lat = r_lat
        self.r_inter = r_inter
        if existing_openings is not None:
            self.existing_openings = list(existing_openings)
        elif existing_op:
            self.existing_openings = [existing_op]
        else:
            self.existing_openings = []
        self.selected_type_data = None

        nth_str = "Segundo" if len(self.existing_openings) == 1 else ("Tercer" if len(self.existing_openings) == 2 else "Adicional")
        self.setWindowTitle(f"Sembrar {nth_str} Vano en este Muro")
        self.setFixedSize(500, 440)
        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F8FAFC;
            }
            QLabel { color: #E2E8F0; }
        """)

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        lbl_head = QLabel("➕ SELECCIONA EL TIPO DE VANO A SEMBRAR")
        lbl_head.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold;")
        layout.addWidget(lbl_head)

        restr_txt = f"• Separación a paños laterales: <b>{self.r_lat:.2f} m</b>\n• Separación entre vanos: <b>{self.r_inter:.2f} m</b>" if (self.r_lat > 0 or self.r_inter > 0) else "• Sistema Lámina/Panel: Ubicación libre sobre el muro"
        lbl_desc = QLabel(
            f"El ancho del muro es de <b>{self.wall_width:.2f} m</b>. Vanos existentes en el muro: <b>{len(self.existing_openings)}</b>.\n"
            f"{restr_txt}"
        )
        lbl_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(lbl_desc)

        low_existing = [op for op in self.existing_openings if float(op.get("sill_m", 0.0) or 0.0) < 2.50]
        high_existing = [op for op in self.existing_openings if float(op.get("sill_m", 0.0) or 0.0) >= 2.50]

        # Opciones disponibles
        candidates = [
            ("EMERGENCY_DOOR", "Puerta de Emergencia Metálica", 1.20, 2.10, 0.0, "door-open", "#EF4444"),
            ("WINDOW", "Ventana de Iluminación / Fachada", 1.20, 1.20, 4.50, "app-window", "#38BDF8"),
            ("EXHAUST", "Extractor Industrial de Pared", 1.00, 1.00, 5.00, "fan", "#10B981"),
            ("DOCKS", "Cortina Seccional (Andén)", 2.80, 3.20, 0.0, "warehouse", "#F59E0B"),
            ("KNOCK_OUT", "Panel Knock-Out (KO)", 2.80, 3.20, 0.0, "square-dashed", "#F97316"),
            ("RAPID_DOOR", "Cortina Rápida / Rampa", 4.80, 4.80, 0.0, "chevrons-up", "#A855F7"),
        ]

        self.btn_group = QButtonGroup(self)
        box_opts = QFrame()
        box_opts.setStyleSheet("background-color: #1E293B; border-radius: 8px; border: 1px solid #334155; padding: 6px;")
        opts_lay = QVBoxLayout(box_opts)
        opts_lay.setSpacing(8)

        first_checked = False
        for idx, (op_type, name, w_cand, h_cand, sill_cand, icon_name, col_hex) in enumerate(candidates):
            # Evaluar espacio solo con respecto a vanos en el mismo rango vertical
            is_cand_high = (sill_cand >= 2.50)
            same_level_existing = high_existing if is_cand_high else low_existing
            w_same_level = sum(float(op.get("width_m", 2.0)) for op in same_level_existing)
            n_same_level = len(same_level_existing)

            needed = (2 * self.r_lat) + w_same_level + (n_same_level * self.r_inter) + w_cand
            fits = (self.wall_width >= needed - 1e-4)

            rb = QRadioButton(f"{name} ({w_cand:.2f}×{h_cand:.2f} m)")
            rb.setEnabled(fits)
            if fits:
                rb.setStyleSheet("QRadioButton { color: #FFFFFF; font-size: 11px; font-weight: bold; }")
                if not first_checked:
                    rb.setChecked(True)
                    first_checked = True
            else:
                rb.setStyleSheet("QRadioButton { color: #64748B; font-size: 11px; font-style: italic; }")
                rb.setText(f"{name} ({w_cand:.2f} m) — ⛔ Espacio Insuficiente ({needed:.2f}m req.)")

            rb.setProperty("type_data", {
                "opening_type": op_type,
                "label": name,
                "width_m": w_cand,
                "height_m": h_cand,
                "sill_m": sill_cand,
                "color_hex": col_hex
            })
            self.btn_group.addButton(rb, idx)
            opts_lay.addWidget(rb)

        layout.addWidget(box_opts)

        # Control interactivo de Altura / Antepecho (Sill) respecto a NPT
        h_sill_card = QFrame()
        h_sill_card.setStyleSheet("background-color: #1E293B; border-radius: 8px; border: 1px solid #334155; padding: 6px;")
        l_sill = QHBoxLayout(h_sill_card)
        l_sill.setContentsMargins(10, 6, 10, 6)
        l_sill.setSpacing(10)

        lbl_sill_prompt = QLabel("📏 Altura de Desplante (Sill a NPT):")
        lbl_sill_prompt.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        l_sill.addWidget(lbl_sill_prompt)

        self.sp_dialog_sill = QDoubleSpinBox()
        self.sp_dialog_sill.setRange(0.00, 15.00)
        self.sp_dialog_sill.setSingleStep(0.25)
        self.sp_dialog_sill.setDecimals(2)
        self.sp_dialog_sill.setSuffix(" m")
        self.sp_dialog_sill.setValue(4.50)
        self.sp_dialog_sill.setStyleSheet("""
            QDoubleSpinBox {
                background-color: #0F172A;
                color: #38BDF8;
                border: 1px solid #38BDF8;
                border-radius: 4px;
                padding: 4px 8px;
                font-weight: bold;
                font-size: 11px;
            }
        """)
        l_sill.addWidget(self.sp_dialog_sill)
        l_sill.addStretch()

        self.btn_group.idToggled.connect(self._on_candidate_toggled)
        layout.addWidget(h_sill_card)

        # Botones Cancelar / Sembrar
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setStyleSheet("background-color: #334155; color: #CBD5E1; border-radius: 6px; padding: 6px 14px;")
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_box.addStretch(1)

        btn_ok = QPushButton("Sembrar en Muro")
        btn_ok.setStyleSheet("background-color: #0284C7; color: #FFFFFF; font-weight: bold; border-radius: 6px; padding: 6px 18px;")
        btn_ok.setEnabled(first_checked)
        btn_ok.clicked.connect(self._on_confirm)
        btn_box.addWidget(btn_ok)

        layout.addLayout(btn_box)
        self._update_sill_visibility_for_active()

    def _on_candidate_toggled(self, id_val, checked):
        if checked:
            self._update_sill_visibility_for_active()

    def _update_sill_visibility_for_active(self):
        checked = self.btn_group.checkedButton()
        if checked:
            data = checked.property("type_data") or {}
            def_sill = float(data.get("sill_m", 0.0))
            self.sp_dialog_sill.setValue(def_sill)
            # Para puertas que van al piso mostrar 0.00m pero permitir ajustar si se desea
            if def_sill == 0.0:
                self.sp_dialog_sill.setEnabled(False)
            else:
                self.sp_dialog_sill.setEnabled(True)

    def _on_confirm(self):
        checked = self.btn_group.checkedButton()
        if checked:
            self.selected_type_data = dict(checked.property("type_data") or {})
            # Sobrescribir con la altura de desplante elegida por el usuario
            self.selected_type_data["sill_m"] = self.sp_dialog_sill.value()
            self.accept()
        else:
            self.reject()


class WallOpeningEditorDialog(QDialog):
    """
    Diálogo modal de edición de ubicación de vanos en muro.
    Integra el canvas de elevación con controles numéricos de precisión,
    validación en tiempo real de restricciones laterales y entre vanos (0.60m)
    y la capacidad de sembrar y ajustar vanos adicionales en el mismo muro
    (hasta 2 en Tilt-Up/Precast, y hasta 3 en Lámina/Panel).
    """
    def __init__(self, parent=None, warehouse=None, wall_data=None, openings=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.wall_data = dict(wall_data or {})
        self.openings = [dict(op) for op in (openings or [])]

        self.wall_id = str(self.wall_data.get("wall_id", "Muro"))
        self.facade = str(self.wall_data.get("facade", "SUR")).upper()
        self.wall_width = float(self.wall_data.get("width", 6.00))
        self.wall_height = float(getattr(self.warehouse, 'clear_height', 10.0)) + float(getattr(self.warehouse, 'parapet_height', 1.20))
        self.wall_system = str(getattr(self.warehouse, 'wall_system', 'tilt')).lower()
        self.is_tilt_or_precast = ("tilt" in self.wall_system or "precast" in self.wall_system)

        # Restricciones configurables (default 0.60 m)
        if hasattr(self.warehouse, 'get_opening_lateral_clearance'):
            self.restriction_lat = float(self.warehouse.get_opening_lateral_clearance())
        else:
            self.restriction_lat = 0.60

        if hasattr(self.warehouse, 'get_opening_inter_clearance'):
            self.restriction_inter = float(self.warehouse.get_opening_inter_clearance())
        else:
            self.restriction_inter = 0.60

        self.setWindowTitle(f"Editor de Ubicación de Vanos — Muro {self.wall_id}")
        self.setMinimumSize(920, 740)
        self.resize(950, 770)
        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F8FAFC;
            }
            QLabel {
                color: #E2E8F0;
            }
        """)

        self._build_ui()

    @property
    def max_openings_allowed(self) -> int:
        """
        Permite insertar vanos adicionales en el muro:
        - Si coexisten vanos en diferentes cotas verticales (ej: ventana o extractor alto sobre puerta baja),
          se permite sembrar hasta 4 vanos en el muro (ej: 2 puertas abajo + 2 ventanas/extractores arriba).
        - Para vanos en el mismo nivel: hasta 2 vanos en Tilt-Up/Precast y hasta 3 en Lámina.
        """
        return 4

    def can_add_another_opening(self) -> bool:
        """Determina si es viable agregar un vano adicional en este muro respetando las cotas y restricciones."""
        if len(self.openings) >= self.max_openings_allowed:
            return False
        # Si no hay vanos o solo hay 1, o si hay espacio físico a paños (al menos 1.00m + 2*r_lat)
        r_lat = self.restriction_lat if self.is_tilt_or_precast else 0.0
        w_min = 1.00  # Ancho de un extractor (1.00m) o ventana (1.20m)
        if self.wall_width < (2 * r_lat + w_min):
            return False

        # Si ya hay vanos, verificar si al menos en la zona alta (ventanas/extractores) o baja (puertas)
        # cabe un nuevo vano
        low_openings = [op for op in self.openings if float(op.get("sill_m", 0.0) or 0.0) < 2.50]
        high_openings = [op for op in self.openings if float(op.get("sill_m", 0.0) or 0.0) >= 2.50]

        # Cabe en la parte alta (ventana o extractor)?
        r_int = self.restriction_inter if self.is_tilt_or_precast else 0.0
        w_high_tot = sum(float(o.get("width_m", 1.20)) for o in high_openings)
        space_high = (2 * r_lat) + w_high_tot + (len(high_openings) * r_int) + w_min
        can_high = (self.wall_width >= space_high - 1e-4)

        # Cabe en la parte baja (puerta)?
        w_low_tot = sum(float(o.get("width_m", 1.20)) for o in low_openings)
        space_low = (2 * r_lat) + w_low_tot + (len(low_openings) * r_int) + w_min
        can_low = (self.wall_width >= space_low - 1e-4)

        return can_high or can_low

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 16, 18, 16)
        root_layout.setSpacing(10)

        # -------------------------------------------------------------
        # Header Info Card
        # -------------------------------------------------------------
        header_card = QFrame()
        header_card.setStyleSheet("""
            QFrame {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(12, 8, 12, 8)
        h_layout.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_title = QLabel("📐 EDITOR DE UBICACIÓN DE VANOS (ELEVACIÓN)")
        lbl_title.setStyleSheet("color: #38BDF8; font-size: 13px; font-weight: bold;")
        title_col.addWidget(lbl_title)

        sys_label = "Tilt-up (Concreto)" if "tilt" in self.wall_system else ("Precast (Prefabricado)" if "precast" in self.wall_system else "Lámina / Panel")
        lbl_sub = QLabel(f"Muro: <b>{self.wall_id}</b> | Fachada: <b>{self.facade}</b> | Ancho: <b>{self.wall_width:.2f} m</b> | Altura: <b>{self.wall_height:.2f} m</b> | Sistema: <b>{sys_label}</b>")
        lbl_sub.setStyleSheet("color: #94A3B8; font-size: 11px;")
        title_col.addWidget(lbl_sub)
        h_layout.addLayout(title_col, stretch=1)

        # Botón para Sembrar Vano Adicional
        can_add = self.can_add_another_opening()
        self.btn_add_opening = QPushButton(" + Sembrar Otro Vano en este Muro")
        self.btn_add_opening.setIcon(get_lucide_icon("plus-circle", "#FFFFFF" if can_add else "#64748B", 16))
        self.btn_add_opening.setEnabled(can_add)
        self.btn_add_opening.setCursor(Qt.CursorShape.PointingHandCursor if can_add else Qt.CursorShape.ForbiddenCursor)
        if can_add:
            self.btn_add_opening.setStyleSheet("""
                QPushButton {
                    background-color: #059669;
                    color: #FFFFFF;
                    border: 1px solid #10B981;
                    border-radius: 6px;
                    padding: 8px 14px;
                    font-weight: bold;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #10B981;
                    border-color: #34D399;
                }
            """)
            self.btn_add_opening.setToolTip("Sembrar otro vano en este muro (Espacio disponible para sembrado)")
        else:
            self.btn_add_opening.setStyleSheet("""
                QPushButton {
                    background-color: rgba(30, 41, 59, 0.6);
                    color: #64748B;
                    border: 1px dashed #334155;
                    border-radius: 6px;
                    padding: 8px 14px;
                    font-size: 11px;
                }
            """)
            if len(self.openings) >= self.max_openings_allowed:
                self.btn_add_opening.setToolTip(f"El muro ya cuenta con {self.max_openings_allowed} vanos sembrados (máximo permitido).")
            else:
                self.btn_add_opening.setToolTip(f"No hay espacio suficiente en este muro ({self.wall_width:.2f}m) para sembrar otro vano.")

        self.btn_add_opening.clicked.connect(self._on_add_opening_clicked)
        h_layout.addWidget(self.btn_add_opening)

        # Badge de Restricciones
        badge_frame = QFrame()
        b_layout = QVBoxLayout(badge_frame)
        b_layout.setContentsMargins(8, 4, 8, 4)
        if self.is_tilt_or_precast:
            badge_frame.setStyleSheet("background-color: rgba(239, 68, 68, 0.15); border: 1.5px solid #EF4444; border-radius: 6px;")
            lbl_badge = QLabel(f"⛔ Restricción a Paños: {self.restriction_lat:.2f} m | Entre Vanos: {self.restriction_inter:.2f} m")
            lbl_badge.setStyleSheet("color: #F87171; font-weight: bold; font-size: 10px;")
            lbl_badge_desc = QLabel("Áreas achuradas en rojo no permitidas")
            lbl_badge_desc.setStyleSheet("color: #FCA5A5; font-size: 9px;")
        else:
            badge_frame.setStyleSheet("background-color: rgba(56, 189, 248, 0.15); border: 1.5px solid #0284C7; border-radius: 6px;")
            lbl_badge = QLabel("✓ Sistema Lámina/Panel")
            lbl_badge.setStyleSheet("color: #38BDF8; font-weight: bold; font-size: 11px;")
            lbl_badge_desc = QLabel("Ubicación libre sobre el muro")
            lbl_badge_desc.setStyleSheet("color: #BAE6FD; font-size: 10px;")
        b_layout.addWidget(lbl_badge)
        b_layout.addWidget(lbl_badge_desc)
        h_layout.addWidget(badge_frame)

        root_layout.addWidget(header_card)

        # -------------------------------------------------------------
        # Selector de Vano y Botón Eliminar si hay más de 1
        # -------------------------------------------------------------
        self.row_selector = QWidget()
        sel_row = QHBoxLayout(self.row_selector)
        sel_row.setContentsMargins(0, 0, 0, 0)
        sel_row.setSpacing(10)

        lbl_sel = QLabel("Vano a Editar:")
        lbl_sel.setStyleSheet("font-weight: bold; font-size: 11px; color: #CBD5E1;")
        sel_row.addWidget(lbl_sel)

        self.cb_openings = QComboBox()
        self.cb_openings.setStyleSheet("""
            QComboBox {
                background-color: #1E293B;
                color: #FFFFFF;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
            }
        """)
        self.cb_openings.currentIndexChanged.connect(self._on_combo_opening_changed)
        sel_row.addWidget(self.cb_openings, stretch=1)

        self.btn_delete_opening = QPushButton(" Quitar este Vano")
        self.btn_delete_opening.setIcon(get_lucide_icon("trash-2", "#EF4444", 14))
        self.btn_delete_opening.setStyleSheet("""
            QPushButton {
                background-color: rgba(239, 68, 68, 0.15);
                color: #EF4444;
                border: 1px solid #EF4444;
                border-radius: 6px;
                padding: 5px 10px;
                font-weight: 600;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: rgba(239, 68, 68, 0.30);
                color: #FFFFFF;
            }
        """)
        self.btn_delete_opening.clicked.connect(self._on_delete_active_opening)
        sel_row.addWidget(self.btn_delete_opening)
        self.row_selector.setVisible(len(self.openings) > 1)
        root_layout.addWidget(self.row_selector)

        # -------------------------------------------------------------
        # Canvas Central de Elevación
        # -------------------------------------------------------------
        self.canvas = WallElevationCanvas(self)
        self.canvas.set_data(
            wall_id=self.wall_id,
            facade=self.facade,
            wall_width=self.wall_width,
            wall_height=self.wall_height,
            wall_system=self.wall_system,
            restriction_lat=self.restriction_lat,
            restriction_inter=self.restriction_inter,
            openings=self.openings,
            active_idx=0
        )
        self.canvas.offset_changed.connect(self._on_canvas_offset_changed)
        self.canvas.opening_selected.connect(self._on_canvas_opening_selected)
        root_layout.addWidget(self.canvas, stretch=1)
        self._refresh_combobox_items()

        # -------------------------------------------------------------
        # Panel de Controles Numéricos de Precisión y Cotas
        # -------------------------------------------------------------
        ctrl_card = QFrame()
        ctrl_card.setStyleSheet("""
            QFrame {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        c_layout = QVBoxLayout(ctrl_card)
        c_layout.setContentsMargins(12, 8, 12, 8)
        c_layout.setSpacing(6)

        inputs_row = QHBoxLayout()
        inputs_row.setSpacing(14)

        spin_style = """
            QDoubleSpinBox {
                background-color: #0F172A;
                color: #38BDF8;
                border: 1.5px solid #38BDF8;
                border-radius: 6px;
                padding: 4px 8px;
                font-weight: bold;
                font-size: 12px;
            }
            QDoubleSpinBox:focus {
                border-color: #F59E0B;
            }
        """

        col_left = QVBoxLayout()
        col_left.setSpacing(2)
        lbl_left = QLabel("Distancia a Paño Izquierdo:")
        lbl_left.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.sp_left = QDoubleSpinBox()
        self.sp_left.setStyleSheet(spin_style)
        self.sp_left.setRange(0.00, self.wall_width)
        self.sp_left.setSingleStep(0.05)
        self.sp_left.setSuffix(" m")
        self.sp_left.valueChanged.connect(self._on_spin_left_changed)
        col_left.addWidget(lbl_left)
        col_left.addWidget(self.sp_left)
        inputs_row.addLayout(col_left)

        col_center = QVBoxLayout()
        col_center.setSpacing(2)
        lbl_center = QLabel("Desfase respecto al Centro (±):")
        lbl_center.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.sp_center = QDoubleSpinBox()
        self.sp_center.setStyleSheet(spin_style)
        self.sp_center.setRange(-self.wall_width / 2.0, self.wall_width / 2.0)
        self.sp_center.setSingleStep(0.05)
        self.sp_center.setSuffix(" m")
        self.sp_center.valueChanged.connect(self._on_spin_center_changed)
        col_center.addWidget(lbl_center)
        col_center.addWidget(self.sp_center)
        inputs_row.addLayout(col_center)

        col_right = QVBoxLayout()
        col_right.setSpacing(2)
        lbl_right = QLabel("Distancia a Paño Derecho:")
        lbl_right.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.sp_right = QDoubleSpinBox()
        self.sp_right.setStyleSheet(spin_style)
        self.sp_right.setRange(0.00, self.wall_width)
        self.sp_right.setSingleStep(0.05)
        self.sp_right.setSuffix(" m")
        self.sp_right.valueChanged.connect(self._on_spin_right_changed)
        col_right.addWidget(lbl_right)
        col_right.addWidget(self.sp_right)
        inputs_row.addLayout(col_right)

        btn_quick_style = """
            QPushButton {
                background-color: #334155;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 5px 8px;
                font-weight: 600;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #475569;
                border-color: #38BDF8;
            }
        """
        col_quick = QVBoxLayout()
        col_quick.setSpacing(2)
        lbl_q = QLabel("Alineación Rápida:")
        lbl_q.setStyleSheet("color: #94A3B8; font-size: 11px;")
        q_row = QHBoxLayout()
        q_row.setSpacing(4)

        self.btn_limit_left = QPushButton("⇤ Límite Izq.")
        self.btn_limit_left.setStyleSheet(btn_quick_style)
        self.btn_limit_left.clicked.connect(self._on_align_limit_left)
        q_row.addWidget(self.btn_limit_left)

        self.btn_center_fast = QPushButton("⧏ Centrar ⧐")
        self.btn_center_fast.setStyleSheet(btn_quick_style)
        self.btn_center_fast.clicked.connect(self._on_center_fast)
        q_row.addWidget(self.btn_center_fast)

        self.btn_limit_right = QPushButton("Límite Der. ⇥")
        self.btn_limit_right.setStyleSheet(btn_quick_style)
        self.btn_limit_right.clicked.connect(self._on_align_limit_right)
        q_row.addWidget(self.btn_limit_right)

        col_quick.addWidget(lbl_q)
        col_quick.addLayout(q_row)
        inputs_row.addLayout(col_quick)

        c_layout.addLayout(inputs_row)

        self.lbl_status = QLabel("✓ Posición válida.")
        self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
        c_layout.addWidget(self.lbl_status)

        root_layout.addWidget(ctrl_card)

        # -------------------------------------------------------------
        # Botones de Acción (Cancelar / Aplicar y Guardar)
        # -------------------------------------------------------------
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.btn_cancel = QPushButton(" Cancelar")
        self.btn_cancel.setIcon(get_lucide_icon("x", "#94A3B8", 16))
        self.btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #CBD5E1;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 7px 16px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #FFFFFF;
            }
        """)
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        btn_row.addStretch(1)

        self.btn_apply = QPushButton(" Aplicar y Guardar Ubicación")
        self.btn_apply.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
        self.btn_apply.setStyleSheet("""
            QPushButton {
                background-color: #0284C7;
                color: #FFFFFF;
                border: 1px solid #38BDF8;
                border-radius: 6px;
                padding: 7px 20px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #0369A1;
                border-color: #7DD3FC;
            }
        """)
        self.btn_apply.clicked.connect(self._apply_and_save)
        btn_row.addWidget(self.btn_apply)

        root_layout.addLayout(btn_row)

        self.canvas._notify_offset_changed()

    def _refresh_combobox_items(self):
        if not hasattr(self, 'cb_openings'):
            return
        self.cb_openings.blockSignals(True)
        self.cb_openings.clear()
        for idx, op in enumerate(self.openings):
            lbl = op.get("label") or op.get("opening_type") or op.get("name", f"Vano {idx+1}")
            wm = float(op.get("width_m", 2.0))
            self.cb_openings.addItem(f"{idx+1}. {lbl} (Ancho: {wm:.2f} m)", idx)
        if hasattr(self, 'canvas') and 0 <= self.canvas.active_opening_idx < self.cb_openings.count():
            self.cb_openings.setCurrentIndex(self.canvas.active_opening_idx)
        self.cb_openings.blockSignals(False)

    def _on_combo_opening_changed(self, idx: int):
        self.canvas.set_active_opening_index(idx)

    def _on_canvas_opening_selected(self, idx: int):
        self.cb_openings.blockSignals(True)
        self.cb_openings.setCurrentIndex(idx)
        self.cb_openings.blockSignals(False)

    def _on_add_opening_clicked(self):
        """Abre el diálogo para seleccionar y sembrar un vano adicional en este muro con ajuste inteligente."""
        dlg = AddSecondOpeningDialog(
            parent=self,
            wall_width=self.wall_width,
            r_lat=self.restriction_lat if self.is_tilt_or_precast else 0.0,
            r_inter=self.restriction_inter if self.is_tilt_or_precast else 0.0,
            existing_openings=self.openings
        )
        if dlg.exec():
            type_data = dlg.selected_type_data
            if not type_data:
                return

            w_cand = float(type_data.get("width_m", 1.20))
            r_lat = self.restriction_lat if self.is_tilt_or_precast else 0.0
            r_int = self.restriction_inter if self.is_tilt_or_precast else 0.0

            facade = str(self.wall_data.get("facade", "SUR")).upper()
            bay = int(self.wall_data.get("bay", 0))
            piece = int(self.wall_data.get("piece", 0))

            new_op = {
                "id": f"{self.wall_id}_{type_data['opening_type']}_{len(self.openings) + 1}",
                "wall_id": self.wall_id,
                "facade": facade,
                "bay": bay,
                "piece": piece,
                "opening_type": type_data["opening_type"],
                "family_type": type_data["label"],
                "host": "MURO",
                "dist": 0.0,
                "offset_x": 0.0,
                "width_m": w_cand,
                "height_m": float(type_data.get("height_m", 2.10)),
                "sill_m": float(type_data.get("sill_m", 0.0)),
                "color_hex": type_data.get("color_hex", "#38BDF8"),
                "label": type_data.get("label", "Vano Adicional"),
                "wall_width": self.wall_width
            }

            all_ops = list(self.openings) + [new_op]

            # Distribuir por grupos verticales para no forzar espacio horizontal entre vanos a diferente altura:
            is_new_high = (float(new_op.get("sill_m", 0.0)) >= 2.50)
            same_level_ops = [o for o in all_ops if (float(o.get("sill_m", 0.0) or 0.0) >= 2.50) == is_new_high]
            other_level_ops = [o for o in all_ops if (float(o.get("sill_m", 0.0) or 0.0) >= 2.50) != is_new_high]

            N_same = len(same_level_ops)
            total_w_same = sum(float(o.get("width_m", 2.0)) for o in same_level_ops)
            avail_span = self.wall_width - 2.0 * r_lat
            free_margin = max(0.0, avail_span - total_w_same)
            gap = max(r_int, free_margin / float(N_same + 1)) if N_same > 0 else 0.0

            curr_x = r_lat + (gap if free_margin > 0 else 0.0)
            for op_item in same_level_ops:
                w_item = float(op_item.get("width_m", 2.0))
                center_x = curr_x + w_item / 2.0
                op_item["offset_x"] = round(center_x - self.wall_width / 2.0, 3)
                curr_x += w_item + gap

            # Mantener la lista completa
            self.openings = all_ops
            new_idx = self.openings.index(new_op)

            self.canvas.set_data(
                wall_id=self.wall_id,
                facade=self.facade,
                wall_width=self.wall_width,
                wall_height=self.wall_height,
                wall_system=self.wall_system,
                restriction_lat=self.restriction_lat,
                restriction_inter=self.restriction_inter,
                openings=self.openings,
                active_idx=new_idx
            )

            self.row_selector.setVisible(True)
            self._refresh_combobox_items()

            can_still_add = self.can_add_another_opening()
            self.btn_add_opening.setEnabled(can_still_add)
            if not can_still_add:
                if len(self.openings) >= self.max_openings_allowed:
                    self.btn_add_opening.setToolTip(f"El muro ya cuenta con {self.max_openings_allowed} vanos sembrados (máximo permitido).")
                else:
                    self.btn_add_opening.setToolTip(f"No hay espacio suficiente en este muro ({self.wall_width:.2f}m) para sembrar otro vano.")
            else:
                self.btn_add_opening.setToolTip("Sembrar otro vano en este muro (Espacio disponible para sembrado)")

            nth_str = "Segundo" if len(self.openings) == 2 else ("Tercer" if len(self.openings) == 3 else f"#{len(self.openings)}")
            self.lbl_status.setText(f"✓ {nth_str} vano sembrado exitosamente ({new_op['label']}). {len(self.openings)} vanos coordinados.")
            self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")

    def _on_delete_active_opening(self):
        """Elimina el vano activo en el muro cuando hay más de uno."""
        if len(self.openings) <= 1:
            return
        idx = self.canvas.active_opening_idx
        if not (0 <= idx < len(self.openings)):
            idx = 0
        removed = self.openings.pop(idx)

        # Si queda 1 vano, centrarlo
        if len(self.openings) == 1:
            self.openings[0]["offset_x"] = 0.0

        self.canvas.set_data(
            wall_id=self.wall_id,
            facade=self.facade,
            wall_width=self.wall_width,
            wall_height=self.wall_height,
            wall_system=self.wall_system,
            restriction_lat=self.restriction_lat,
            restriction_inter=self.restriction_inter,
            openings=self.openings,
            active_idx=0
        )

        self.row_selector.setVisible(len(self.openings) > 1)
        self._refresh_combobox_items()

        can_add = self.can_add_another_opening()
        self.btn_add_opening.setEnabled(can_add)
        if can_add:
            self.btn_add_opening.setToolTip("Sembrar otro vano en este muro (Espacio disponible para sembrado)")
        else:
            if len(self.openings) >= self.max_openings_allowed:
                self.btn_add_opening.setToolTip(f"El muro ya cuenta con {self.max_openings_allowed} vanos sembrados (máximo permitido).")
            else:
                self.btn_add_opening.setToolTip(f"No hay espacio suficiente en este muro ({self.wall_width:.2f}m) para sembrar otro vano.")

        self.lbl_status.setText(f"✓ Vano {removed.get('label', '')} eliminado del muro.")
        self.lbl_status.setStyleSheet("color: #F59E0B; font-size: 11px; font-weight: bold;")

    def _on_canvas_offset_changed(self, offset_x: float, dist_left: float, dist_right: float):
        self.sp_left.blockSignals(True)
        self.sp_center.blockSignals(True)
        self.sp_right.blockSignals(True)

        self.sp_left.setValue(dist_left)
        self.sp_center.setValue(offset_x)
        self.sp_right.setValue(dist_right)

        self.sp_left.blockSignals(False)
        self.sp_center.blockSignals(False)
        self.sp_right.blockSignals(False)

        min_off, max_off = self.canvas.get_allowable_range()
        if self.is_tilt_or_precast:
            if min_off > max_off:
                self.lbl_status.setText(f"⛔ El ancho del vano excede el espacio permisible con las restricciones.")
                self.lbl_status.setStyleSheet("color: #EF4444; font-size: 11px; font-weight: bold;")
            elif abs(offset_x - min_off) < 0.005 or abs(offset_x - max_off) < 0.005:
                self.lbl_status.setText(f"⚠️ En el límite de restricción (0.60 m a paño o vano adyacente). No se permite acercar más.")
                self.lbl_status.setStyleSheet("color: #F59E0B; font-size: 11px; font-weight: bold;")
            else:
                self.lbl_status.setText(f"✓ Posición válida (Separación a paño izquierdo: {dist_left:.2f} m | paño derecho: {dist_right:.2f} m).")
                self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
        else:
            self.lbl_status.setText(f"✓ Sistema Lámina/Panel: Ubicación libre sobre el muro.")
            self.lbl_status.setStyleSheet("color: #38BDF8; font-size: 11px; font-weight: bold;")

    def _on_spin_center_changed(self, val: float):
        self.canvas.set_offset_x(val)

    def _on_spin_left_changed(self, val: float):
        if not self.openings or self.canvas.active_opening_idx >= len(self.openings):
            return
        op = self.openings[self.canvas.active_opening_idx]
        w_m = float(op.get("width_m", 2.0))
        offset_x = val - self.wall_width / 2.0 + w_m / 2.0
        self.canvas.set_offset_x(offset_x)

    def _on_spin_right_changed(self, val: float):
        if not self.openings or self.canvas.active_opening_idx >= len(self.openings):
            return
        op = self.openings[self.canvas.active_opening_idx]
        w_m = float(op.get("width_m", 2.0))
        offset_x = self.wall_width / 2.0 - val - w_m / 2.0
        self.canvas.set_offset_x(offset_x)

    def _on_center_fast(self):
        min_off, max_off = self.canvas.get_allowable_range()
        mid = (min_off + max_off) / 2.0
        self.canvas.set_offset_x(mid)

    def _on_align_limit_left(self):
        min_off, _ = self.canvas.get_allowable_range()
        self.canvas.set_offset_x(min_off)

    def _on_align_limit_right(self):
        _, max_off = self.canvas.get_allowable_range()
        self.canvas.set_offset_x(max_off)

    def _apply_and_save(self):
        """Guarda la nueva posición de los vanos en el modelo WarehouseData."""
        if not self.warehouse:
            self.accept()
            return

        placed_ops = getattr(self.warehouse, 'placed_wall_openings', [])

        # 1. Remover vanos antiguos de este muro que ya no existan en self.openings
        kept_ids = {op.get("id") for op in self.openings if op.get("id")}
        self.warehouse.placed_wall_openings = [
            op for op in placed_ops
            if not (op.get("wall_id") == self.wall_id and op.get("id") not in kept_ids)
        ]
        placed_ops = self.warehouse.placed_wall_openings

        # 2. Actualizar o insertar vanos de self.openings
        for ed_op in self.openings:
            op_id = ed_op.get("id")
            off_x = float(ed_op.get("offset_x", 0.0) or 0.0)
            existing = next((o for o in placed_ops if o.get("id") == op_id), None)
            if existing:
                existing["offset_x"] = off_x
                if existing.get("opening_type") == "DOCKS":
                    for dl_op in placed_ops:
                        if dl_op.get("wall_id") == self.wall_id and dl_op.get("opening_type") in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                            dl_op["offset_x"] = off_x
            else:
                # Vano nuevo agregado en este muro
                new_dict = dict(ed_op)
                new_dict["offset_x"] = off_x
                placed_ops.append(new_dict)

        # 3. Resolver posiciones actualizadas en todo el modelo
        try:
            self.warehouse.calculate_perimeter_walls()
            for op in placed_ops:
                self.warehouse.resolve_opening_position(op)
            if hasattr(self.warehouse, '_sync_counts_from_openings'):
                self.warehouse._sync_counts_from_openings()
        except Exception as e:
            print(f"Error al sincronizar vanos: {e}")

        self.accept()
