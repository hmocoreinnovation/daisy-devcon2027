# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Earthwork (Terracerías) Cut Hatches Provider
Renders architectural CAD cut hatches for Firme, Base, Sub-base, and Sub-rasante
matching HMO specifications and engineering drafting standards.
"""

import math
import random
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QPolygonF


def draw_hatch_firme(painter: QPainter, rect: QRectF, firme_type: str = "Concreto", is_dark: bool = False):
    """
    Dibuja el hatch en corte del Firme según su tipo:
    - 'Pavimento': Trama diagonal cruzada densa con matiz azulado oscuro.
    - 'Concreto': Agregados triangulares y puntos de grava/cemento (estándar CAD).
    - 'Pavimento de Concreto': Malla hexagonal / honeycomb interlocking.
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return

    painter.save()
    painter.setClipRect(rect)
    
    tipo_norm = firme_type.strip().lower()
    
    if "pavimento de concreto" in tipo_norm:
        # 1. PAVIMENTO DE CONCRETO: Malla hexagonal
        bg_col = QColor("#142233") if is_dark else QColor("#E2E8F0")
        line_col = QColor("#89A4C7") if is_dark else QColor("#475569")
        painter.fillRect(rect, bg_col)
        pen_hex = QPen(line_col, 0.4)
        pen_hex.setCosmetic(True)
        painter.setPen(pen_hex)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        r = 4.5
        h_dist = r * math.sqrt(3)
        v_dist = r * 1.5
        
        cols = int(rect.width() / h_dist) + 4
        rows = int(rect.height() / v_dist) + 4
        
        for row in range(-1, rows):
            y_c = rect.y() + row * v_dist
            x_offset = (h_dist / 2.0) if (row % 2 == 1) else 0.0
            for col in range(-1, cols):
                x_c = rect.x() + col * h_dist + x_offset
                hex_pts = [
                    QPointF(x_c + r * math.cos(math.pi / 6.0 + a * (math.pi / 3.0)),
                            y_c + r * math.sin(math.pi / 6.0 + a * (math.pi / 3.0)))
                    for a in range(6)
                ]
                painter.drawPolygon(QPolygonF(hex_pts))

    elif "pavimento" in tipo_norm:
        # 2. PAVIMENTO: Tejido entrelazado / Basketweave CAD a 45° y 135° con bandas de 4 líneas
        bg_col = QColor("#14202C") if is_dark else QColor("#D4D8DD")
        line_col = QColor("#7A9EBF") if is_dark else QColor("#5A6876")
        painter.fillRect(rect, bg_col)

        pen = QPen(line_col, 0.4, Qt.PenStyle.SolidLine)
        pen.setCosmetic(True)
        painter.setPen(pen)

        d = 4.2
        W = 3.0 * d
        period = 2.0 * W
        inv_sqrt2 = 0.7071067811865475

        corners = [
            (rect.left(), rect.top()),
            (rect.right(), rect.top()),
            (rect.left(), rect.bottom()),
            (rect.right(), rect.bottom())
        ]
        u_vals = [(x + y) * inv_sqrt2 for x, y in corners]
        v_vals = [(x - y) * inv_sqrt2 for x, y in corners]

        min_i = int(min(u_vals) // period) - 2
        max_i = int(max(u_vals) // period) + 2
        min_j = int(min(v_vals) // period) - 2
        max_j = int(max(v_vals) // period) + 2

        # 1. Bandas en u (Líneas a 135° a lo largo del eje v)
        for i in range(min_i, max_i + 1):
            u_base = i * period
            for k in range(4):
                u_line = u_base + k * d
                for j in range(min_j, max_j + 1):
                    v_cell = j * period
                    is_top = ((i + j) % 2 == 0)
                    v_start = v_cell if is_top else (v_cell + W)
                    v_end = (j + 1) * period

                    p1_x = (u_line + v_start) * inv_sqrt2
                    p1_y = (u_line - v_start) * inv_sqrt2
                    p2_x = (u_line + v_end) * inv_sqrt2
                    p2_y = (u_line - v_end) * inv_sqrt2
                    painter.drawLine(QPointF(p1_x, p1_y), QPointF(p2_x, p2_y))

        # 2. Bandas en v (Líneas a 45° a lo largo del eje u)
        for j in range(min_j, max_j + 1):
            v_base = j * period
            for k in range(4):
                v_line = v_base + k * d
                for i in range(min_i, max_i + 1):
                    u_cell = i * period
                    is_top = ((i + j) % 2 == 1)
                    u_start = u_cell if is_top else (u_cell + W)
                    u_end = (i + 1) * period

                    p1_x = (u_start + v_line) * inv_sqrt2
                    p1_y = (u_start - v_line) * inv_sqrt2
                    p2_x = (u_end + v_line) * inv_sqrt2
                    p2_y = (u_end - v_line) * inv_sqrt2
                    painter.drawLine(QPointF(p1_x, p1_y), QPointF(p2_x, p2_y))

    else:
        # 3. CONCRETO (Default): Puntos y agregados triangulares
        bg_col = QColor("#18283A") if is_dark else QColor("#E2E8F0")
        dot_col = QColor("#BFD1E5") if is_dark else QColor("#334155")
        tri_col = QColor("#60A5FA") if is_dark else QColor("#1E293B")
        tri_fill = QColor("#3F6183") if is_dark else QColor("#64748B")
        
        painter.fillRect(rect, bg_col)
        
        rng = random.Random(42)
        x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
        density = max(2, int(w * h / 320))
        
        # Puntos de arena/cemento
        pen_dot = QPen(dot_col, 0.6)
        pen_dot.setCosmetic(True)
        painter.setPen(pen_dot)
        for _ in range(density * 2):
            px = x0 + rng.random() * w
            py = y0 + rng.random() * h
            painter.drawPoint(QPointF(px, py))
            
        # Triángulos de agregados
        pen_tri = QPen(tri_col, 0.4)
        pen_tri.setCosmetic(True)
        painter.setPen(pen_tri)
        painter.setBrush(QBrush(tri_fill))
        max_sz = min(2.0, h * 0.35)
        min_sz = min(0.8, h * 0.20)
        for _ in range(density):
            px = x0 + rng.random() * w
            py = y0 + rng.random() * h
            sz = min_sz + rng.random() * max(0.1, max_sz - min_sz)
            tri = QPolygonF([
                QPointF(px, py - sz),
                QPointF(px + sz, py + sz * 0.7),
                QPointF(px - sz * 0.8, py + sz * 0.8)
            ])
            painter.drawPolygon(tri)

    # Borde de delimitación de la capa
    border_col = QColor("#3F6183") if is_dark else QColor("#334155")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen_b = QPen(border_col, 0.45)
    pen_b.setCosmetic(True)
    painter.setPen(pen_b)
    painter.drawRect(rect)
    painter.restore()


def draw_hatch_base(painter: QPainter, rect: QRectF, is_dark: bool = False):
    """
    Dibuja el hatch en corte de la BASE:
    Canto rodado / grava compactada con piedras poligonales densas.
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return

    painter.save()
    painter.setClipRect(rect)
    
    bg_col = QColor("#152435") if is_dark else QColor("#CBD5E1")
    stone_fill = QColor("#1D334B") if is_dark else QColor("#E2E8F0")
    stone_stroke = QColor("#6990AB") if is_dark else QColor("#475569")
    
    painter.fillRect(rect, bg_col)
    pen_st = QPen(stone_stroke, 0.4)
    pen_st.setCosmetic(True)
    painter.setPen(pen_st)
    painter.setBrush(QBrush(stone_fill))
    
    rng = random.Random(123)
    x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    
    # Determinar filas de piedras según la altura del estrato
    rows = max(1, int(h / 14.0))
    row_h = h / float(rows)
    scale_s = min(1.0, max(0.15, h / 10.0))
    
    for r_idx in range(rows):
        cur_y = y0 + r_idx * row_h + row_h / 2.0
        cur_x = x0 + (6.0 + (rng.random() * 4.0 if r_idx % 2 == 1 else 0.0)) * scale_s
        while cur_x < x0 + w:
            rad_x = (6.0 + rng.random() * 4.0) * scale_s
            rad_y = min(row_h * 0.42, (4.5 + rng.random() * 2.5) * scale_s)
            num_v = rng.randint(6, 8)
            pts = []
            for v in range(num_v):
                ang = v * (2.0 * math.pi / num_v) + (rng.random() - 0.5) * 0.35
                rx = rad_x * (0.8 + rng.random() * 0.35)
                ry = rad_y * (0.8 + rng.random() * 0.35)
                pts.append(QPointF(cur_x + rx * math.cos(ang), cur_y + ry * math.sin(ang)))
            painter.drawPolygon(QPolygonF(pts))
            cur_x += rad_x * 2.0 + (2.0 + rng.random() * 3.0) * scale_s

    border_col = QColor("#3F6183") if is_dark else QColor("#334155")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen_b = QPen(border_col, 0.45)
    pen_b.setCosmetic(True)
    painter.setPen(pen_b)
    painter.drawRect(rect)
    painter.restore()


def draw_hatch_subbase(painter: QPainter, rect: QRectF, is_dark: bool = False):
    """
    Dibuja el hatch en corte de la SUB-BASE:
    Líneas diagonales alternadas: una continua y una discontinua (dash line).
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return

    painter.save()
    painter.setClipRect(rect)
    
    bg_col = QColor("#121E2C") if is_dark else QColor("#DDE2E8")
    line_col = QColor("#6990AB") if is_dark else QColor("#475569")
    
    painter.fillRect(rect, bg_col)
    
    pen_solid = QPen(line_col, 0.4, Qt.PenStyle.SolidLine)
    pen_solid.setCosmetic(True)
    pen_dash = QPen(line_col, 0.4, Qt.PenStyle.DashLine)
    pen_dash.setCosmetic(True)
    
    x0, y0, x1, y1 = rect.x(), rect.y(), rect.right(), rect.bottom()
    h = rect.height()
    spacing = max(1.8, min(7.0, h * 1.6))
    
    start = x0 - h
    line_idx = 0
    while start < x1:
        painter.setPen(pen_dash if (line_idx % 2 == 1) else pen_solid)
        painter.drawLine(QPointF(start, y1), QPointF(start + h, y0))
        start += spacing
        line_idx += 1

    border_col = QColor("#3F6183") if is_dark else QColor("#334155")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen_b = QPen(border_col, 0.45)
    pen_b.setCosmetic(True)
    painter.setPen(pen_b)
    painter.drawRect(rect)
    painter.restore()


def draw_hatch_subrasante(painter: QPainter, rect: QRectF, is_dark: bool = False):
    """
    Dibuja el hatch en corte de la SUB-RASANTE:
    Líneas diagonales continuas paralelas a 45 grados (ANSI31).
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return

    painter.save()
    painter.setClipRect(rect)
    
    bg_col = QColor("#0F1A26") if is_dark else QColor("#E6EBF0")
    line_col = QColor("#6990AB") if is_dark else QColor("#475569")
    
    painter.fillRect(rect, bg_col)
    pen_sub = QPen(line_col, 0.4, Qt.PenStyle.SolidLine)
    pen_sub.setCosmetic(True)
    painter.setPen(pen_sub)
    
    x0, y0, x1, y1 = rect.x(), rect.y(), rect.right(), rect.bottom()
    h = rect.height()
    spacing = max(1.5, min(6.0, h * 1.4))
    
    start = x0 - h
    while start < x1:
        painter.drawLine(QPointF(start, y1), QPointF(start + h, y0))
        start += spacing

    border_col = QColor("#3F6183") if is_dark else QColor("#334155")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen_b = QPen(border_col, 0.45)
    pen_b.setCosmetic(True)
    painter.setPen(pen_b)
    painter.drawRect(rect)
    painter.restore()


def draw_hatch_terreno_natural(painter: QPainter, rect: QRectF, is_dark: bool = False):
    """
    Dibuja el hatch CAD estándar de TERRENO NATURAL exacto según la referencia:
    Patrón Parquet / Basketweave de 3 listones a 45 grados y 135 grados.
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return

    painter.save()
    painter.setClipRect(rect)

    bg_col = QColor("#14202C") if is_dark else QColor("#D4D8DD")
    line_col = QColor("#7A9EBF") if is_dark else QColor("#6B7A88")

    painter.fillRect(rect, bg_col)

    pen = QPen(line_col, 0.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
    pen.setCosmetic(True)
    painter.setPen(pen)

    S = max(4.5, min(24.0, rect.height() * 1.6))
    s_third = S / 3.0

    inv_sqrt2 = 0.70710678
    d1_x, d1_y = inv_sqrt2, -inv_sqrt2  # 45° (hacia arriba y derecha)
    d2_x, d2_y = inv_sqrt2, inv_sqrt2   # 135° (hacia abajo y derecha)

    corners = [
        (rect.left(), rect.top()),
        (rect.right(), rect.top()),
        (rect.left(), rect.bottom()),
        (rect.right(), rect.bottom())
    ]
    u_vals = [x * d1_x + y * d1_y for x, y in corners]
    v_vals = [x * d2_x + y * d2_y for x, y in corners]

    min_i = int(math.floor(min(u_vals) / S)) - 2
    max_i = int(math.ceil(max(u_vals) / S)) + 2
    min_j = int(math.floor(min(v_vals) / S)) - 2
    max_j = int(math.ceil(max(v_vals) / S)) + 2

    for i in range(min_i, max_i + 1):
        for j in range(min_j, max_j + 1):
            p0_x = (i * S) * d1_x + (j * S) * d2_x
            p0_y = (i * S) * d1_y + (j * S) * d2_y

            c0 = QPointF(p0_x, p0_y)
            c1 = QPointF(p0_x + S * d1_x, p0_y + S * d1_y)
            c3 = QPointF(p0_x + S * d2_x, p0_y + S * d2_y)

            painter.drawLine(c0, c1)
            painter.drawLine(c0, c3)

            if (i + j) % 2 == 0:
                l1_start = QPointF(p0_x + s_third * d2_x, p0_y + s_third * d2_y)
                l1_end = QPointF(l1_start.x() + S * d1_x, l1_start.y() + S * d1_y)
                painter.drawLine(l1_start, l1_end)

                l2_start = QPointF(p0_x + 2 * s_third * d2_x, p0_y + 2 * s_third * d2_y)
                l2_end = QPointF(l2_start.x() + S * d1_x, l2_start.y() + S * d1_y)
                painter.drawLine(l2_start, l2_end)
            else:
                l1_start = QPointF(p0_x + s_third * d1_x, p0_y + s_third * d1_y)
                l1_end = QPointF(l1_start.x() + S * d2_x, l1_start.y() + S * d2_y)
                painter.drawLine(l1_start, l1_end)

                l2_start = QPointF(p0_x + 2 * s_third * d1_x, p0_y + 2 * s_third * d1_y)
                l2_end = QPointF(l2_start.x() + S * d2_x, l2_start.y() + S * d2_y)
                painter.drawLine(l2_start, l2_end)

    border_col = QColor("#3F6183") if is_dark else QColor("#334155")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen_b = QPen(border_col, 0.45)
    pen_b.setCosmetic(True)
    painter.setPen(pen_b)
    painter.drawRect(rect)
    painter.restore()

from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QFont

class EarthworkPreviewWidget(QWidget):
    """Widget de previsualización gráfica de las capas de terracería con sus hatches."""
    def __init__(self, params_panel, parent=None):
        super().__init__(parent)
        self.params_panel = params_panel
        self.setFixedHeight(195)
        self.setMinimumWidth(200)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width() - 8
        h = self.height() - 8
        x0 = 4
        y0 = 4

        wh = self.params_panel.warehouse
        th_f = getattr(wh, 'firme_thickness', 0.15)
        th_b = getattr(wh, 'base_thickness', 0.20)
        th_sb = getattr(wh, 'subbase_thickness', 0.20)
        th_sr = getattr(wh, 'subrasante_thickness', 0.30)
        f_type = getattr(wh, 'firme_type', 'Concreto')

        is_dark = (getattr(self.params_panel, 'current_theme', 'dark') != 'light')

        font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(font)

        # Construir dinámicamente las capas: si el espesor es 0, no se dibuja esa capa
        layers = []
        if th_f > 0.001:
            layers.append(("FIRME", th_f, f"Firme: {th_f:.2f} m ({f_type})", draw_hatch_firme, [f_type]))
        if th_b > 0.001:
            layers.append(("BASE", th_b, f"Base: {th_b:.2f} m", draw_hatch_base, []))
        if th_sb > 0.001:
            layers.append(("SUB-BASE", th_sb, f"Sub-base: {th_sb:.2f} m", draw_hatch_subbase, []))
        if th_sr > 0.001:
            layers.append(("SUB-RASANTE", th_sr, f"Sub-rasante: {th_sr:.2f} m", draw_hatch_subrasante, []))
        layers.append(("TERRENO NATURAL", 0.25, "Terreno Natural (T.N.)", draw_hatch_terreno_natural, []))

        total = max(0.1, sum(ly[1] for ly in layers))
        n_layers = len(layers)
        min_h = max(24.0, min(36.0, h / n_layers))
        heights = []
        for _, thick, _, _, _ in layers:
            heights.append(max(min_h, (thick / total) * h))
        scale_sum = sum(heights)
        heights = [(lh / scale_sum) * h for lh in heights]

        cur_y = y0

        for i, (name, thick, label, draw_fn, extra_args) in enumerate(layers):
            layer_h = heights[i]
            rect = QRectF(x0, cur_y, w, layer_h)

            if extra_args:
                draw_fn(painter, rect, extra_args[0], is_dark)
            else:
                draw_fn(painter, rect, is_dark)

            # Draw tag label over layer with subtle backdrop
            text_rect = QRectF(x0 + 8, cur_y + (layer_h - 18) / 2.0, w - 16, 18)
            painter.fillRect(QRectF(x0 + 6, cur_y + (layer_h - 18) / 2.0 - 1, painter.fontMetrics().horizontalAdvance(label) + 12, 20),
                             QColor(16, 26, 38, 220) if is_dark else QColor(255, 255, 255, 220))
            painter.setPen(QColor("#FFFFFF") if is_dark else QColor("#0F172A"))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

            cur_y += layer_h

        painter.end()
