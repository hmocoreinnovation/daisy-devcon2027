# -*- coding: utf-8 -*-
"""
Herramienta de Medición de Distancias 2D con Snaps Inteligentes (Measurement Tool with Object Snaps)
Permite medir longitudes reales con dos clics derechos en Planta 2D, Cortes y Elevaciones.
- Snaps automáticos magnéticos a elementos: ejes, intersecciones, esquinas de muros, columnas, vanos, niveles.
- 1er clic derecho: Establece el punto de inicio (con snap si está cerca).
- 2do clic derecho: Fija el punto final (con snap si está cerca) y calcula la longitud en metros.
- Tecla Escape: Cancela o limpia la medición activa.
"""

import math
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QFontMetrics


class MeasurementTool2D:
    def __init__(self, coord_type: str = "XY"):
        """
        coord_type:
            - 'XY': Para vistas en Planta 2D (Dirección X vs Dirección Y)
            - 'XZ': Para Cortes y Elevaciones (Dirección X/Horizontal vs Z/Altura)
        """
        self.coord_type = coord_type
        self.p1_world: QPointF = None
        self.p2_world: QPointF = None
        self.p_curr_world: QPointF = None

        # Snapping Engine
        self.snap_points: list[tuple[float, float, str]] = []
        self.snap_segments: list[tuple[tuple[float, float], tuple[float, float], str]] = []
        self.current_snap_pt: QPointF = None  # Coordenadas de modelo del punto de snap
        self.current_snap_label: str = ""
        self.snap_enabled: bool = True
        self.snap_threshold_px: float = 22.0

    def set_snap_points(self, snap_points: list[tuple[float, float, str]], snap_segments: list = None):
        """Actualiza el catálogo de puntos y segmentos de referencia geométricos para snapping magnético."""
        self.snap_points = snap_points or []
        self.snap_segments = snap_segments or []

    def find_snap(self, screen_pos: QPointF, to_screen_fn) -> tuple[QPointF | None, str]:
        """
        Calcula la distancia en pantalla hacia todos los puntos y segmentos clave disponibles y retorna
        el más cercano si entra en el radio de atracción magnética (snap_threshold_px).
        Prioridad OSNAP:
        1. Vértices, Extremos, Puntos Medios y Centros.
        2. Bordes, Aristas y Líneas continuas (Nearest Edge).
        """
        if not self.snap_enabled or (not self.snap_points and not self.snap_segments) or to_screen_fn is None or screen_pos is None:
            self.current_snap_pt = None
            self.current_snap_label = ""
            return None, ""

        best_pt = None
        best_label = ""
        min_dist = self.snap_threshold_px

        sx = screen_pos.x()
        sy = screen_pos.y()

        # 1. Puntos discretos clave
        for wx, wy, label in self.snap_points:
            s_pt = to_screen_fn(QPointF(wx, wy))
            dist = math.hypot(s_pt.x() - sx, s_pt.y() - sy)
            if dist < min_dist:
                min_dist = dist
                best_pt = QPointF(wx, wy)
                best_label = label

        # 2. Segmentos y aristas de contorno (si no hay un vértice muy pegado)
        if (best_pt is None or min_dist > self.snap_threshold_px * 0.55) and self.snap_segments:
            seg_min_dist = self.snap_threshold_px
            best_seg_pt = None
            best_seg_label = ""
            for p1, p2, seg_lbl in self.snap_segments:
                s1 = to_screen_fn(QPointF(p1[0], p1[1]))
                s2 = to_screen_fn(QPointF(p2[0], p2[1]))
                dx = s2.x() - s1.x()
                dy = s2.y() - s1.y()
                l2 = dx * dx + dy * dy
                if l2 < 1e-4:
                    continue
                t = max(0.0, min(1.0, ((sx - s1.x()) * dx + (sy - s1.y()) * dy) / l2))
                proj_sx = s1.x() + t * dx
                proj_sy = s1.y() + t * dy
                dist = math.hypot(proj_sx - sx, proj_sy - sy)
                if dist < seg_min_dist:
                    seg_min_dist = dist
                    proj_wx = p1[0] + t * (p2[0] - p1[0])
                    proj_wy = p1[1] + t * (p2[1] - p1[1])
                    best_seg_pt = QPointF(proj_wx, proj_wy)
                    best_seg_label = seg_lbl

            if best_seg_pt is not None and (best_pt is None or seg_min_dist < min_dist * 0.5):
                best_pt = best_seg_pt
                best_label = best_seg_label

        self.current_snap_pt = best_pt
        self.current_snap_label = best_label
        return best_pt, best_label

    def handle_mouse_move(self, world_pos: QPointF, screen_pos: QPointF = None, to_screen_fn = None, ctrl_pressed: bool = False, force_snap: bool = True):
        """Actualiza el cursor flotante y evalúa snaps magnéticos en tiempo real."""
        effective_world = world_pos
        should_snap = (self.snap_enabled and (ctrl_pressed or force_snap or self.is_active()))
        if should_snap and screen_pos is not None and to_screen_fn is not None:
            snapped_pt, _ = self.find_snap(screen_pos, to_screen_fn)
            if snapped_pt is not None:
                effective_world = snapped_pt
            else:
                self.current_snap_pt = None
                self.current_snap_label = ""
        else:
            self.current_snap_pt = None
            self.current_snap_label = ""

        if self.p1_world is not None and self.p2_world is None:
            self.p_curr_world = QPointF(effective_world.x(), effective_world.y())

    def handle_right_click(self, world_pos: QPointF, screen_pos: QPointF = None, to_screen_fn = None, ctrl_pressed: bool = False) -> bool:
        """
        Procesa un clic para iniciar o finalizar la medición.
        Si está activado el snap o la tecla Ctrl presionada, se ancla magnéticamente.
        """
        effective_world = world_pos
        if self.snap_enabled or ctrl_pressed:
            if screen_pos is not None and to_screen_fn is not None:
                snapped_pt, _ = self.find_snap(screen_pos, to_screen_fn)
                if snapped_pt is not None:
                    effective_world = snapped_pt
            elif self.current_snap_pt is not None:
                effective_world = self.current_snap_pt
            elif self.current_snap_pt is not None:
                effective_world = self.current_snap_pt

        if self.p1_world is None or self.p2_world is not None:
            # Primer clic: Punto de inicio
            self.p1_world = QPointF(effective_world.x(), effective_world.y())
            self.p2_world = None
            self.p_curr_world = QPointF(effective_world.x(), effective_world.y())
            return True
        else:
            # Segundo clic: Punto de término
            self.p2_world = QPointF(effective_world.x(), effective_world.y())
            self.p_curr_world = None
            return True

    def clear(self):
        """Limpia la medición actual y reinicia los snaps."""
        self.p1_world = None
        self.p2_world = None
        self.p_curr_world = None
        self.current_snap_pt = None
        self.current_snap_label = ""

    def is_active(self) -> bool:
        """Indica si hay una medición en proceso o fijada."""
        return self.p1_world is not None

    def get_distance(self) -> float:
        """Retorna la distancia en metros entre p1 y p2 (o p_curr)."""
        if self.p1_world is None:
            return 0.0
        p2 = self.p2_world if self.p2_world is not None else self.p_curr_world
        if p2 is None:
            return 0.0
        return math.hypot(p2.x() - self.p1_world.x(), p2.y() - self.p1_world.y())

    def draw(self, painter: QPainter, to_screen_fn, viewport_rect: QRectF, is_light: bool = True):
        """Renderiza la línea de cota interactiva, los nodos de anclaje, los snaps y la etiqueta de longitud."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        brand_color = QColor("#E65A28")  # Naranja Corporativo Hermosillo
        badge_bg = QColor(24, 40, 58, 235)
        text_color = QColor("#FFFFFF")

        # -------------------------------------------------------------
        # A. DIBUJAR INDICADOR DE SNAP ACTIVO (Si el cursor está cerca de un elemento)
        # -------------------------------------------------------------
        if self.current_snap_pt is not None:
            snap_s = to_screen_fn(self.current_snap_pt)
            snap_color = QColor("#00E5FF") if self.p1_world is None else QColor("#FFB703")
            box_sz = 14.0

            # 1. Halo sombreado para garantizar visibilidad sobre fondos claros u oscuros
            painter.setPen(QPen(QColor(15, 23, 42, 210), 3.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(snap_s.x() - box_sz / 2.0, snap_s.y() - box_sz / 2.0, box_sz, box_sz))

            # 2. Marco del snap magnético tipo CAD/Revit
            painter.setPen(QPen(snap_color, 2.0))
            painter.setBrush(QBrush(QColor(snap_color.red(), snap_color.green(), snap_color.blue(), 50)))
            painter.drawRect(QRectF(snap_s.x() - box_sz / 2.0, snap_s.y() - box_sz / 2.0, box_sz, box_sz))

            # 3. Punto central
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(snap_s, 2.5, 2.5)

            # 4. Etiqueta flotante con el nombre del objeto detectado
            if self.current_snap_label:
                lbl_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
                painter.setFont(lbl_font)
                fm = QFontMetrics(lbl_font)
                text_tag = f" ⌖ {self.current_snap_label} "
                tw = fm.horizontalAdvance(text_tag) + 12
                th = 22
                tag_rect = QRectF(snap_s.x() + 10, snap_s.y() - th - 6, tw, th)

                # Mantener dentro de bordes del viewport
                if tag_rect.right() > viewport_rect.right() - 8:
                    tag_rect.moveRight(snap_s.x() - 10)
                if tag_rect.top() < viewport_rect.top() + 8:
                    tag_rect.moveTop(snap_s.y() + 10)

                painter.setPen(QPen(snap_color, 1.2))
                painter.setBrush(QBrush(QColor(18, 30, 44, 235)))
                painter.drawRoundedRect(tag_rect, 4, 4)

                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, text_tag)

        # -------------------------------------------------------------
        # B. DIBUJAR LÍNEA DE MEDICIÓN Y COTA (Si hay punto inicial definido)
        # -------------------------------------------------------------
        if self.p1_world is not None:
            p2_w = self.p2_world if self.p2_world is not None else self.p_curr_world
            if p2_w is not None:
                p1_s = to_screen_fn(self.p1_world)
                p2_s = to_screen_fn(p2_w)

                dx = p2_w.x() - self.p1_world.x()
                dy = p2_w.y() - self.p1_world.y()
                dist_m = math.hypot(dx, dy)
                is_completed = (self.p2_world is not None)

                # 1. Dibujar línea de medición (continua si fijada, discontinua si en proceso)
                pen_style = Qt.PenStyle.SolidLine if is_completed else Qt.PenStyle.DashLine
                line_pen = QPen(brand_color, 2.2 if is_completed else 1.8, pen_style)
                painter.setPen(line_pen)
                painter.drawLine(p1_s, p2_s)

                # 2. Marcas arquitectónicas en los extremos (ticks a 45° o perpendiculares)
                screen_len = math.hypot(p2_s.x() - p1_s.x(), p2_s.y() - p1_s.y())
                if screen_len > 1.0:
                    ux = (p2_s.x() - p1_s.x()) / screen_len
                    uy = (p2_s.y() - p1_s.y()) / screen_len
                    px = -uy
                    py = ux

                    tick_len = 7.0
                    tick_pen = QPen(brand_color, 2.2)
                    painter.setPen(tick_pen)

                    for pt in (p1_s, p2_s):
                        painter.drawLine(
                            QPointF(pt.x() - px * tick_len, pt.y() - py * tick_len),
                            QPointF(pt.x() + px * tick_len, pt.y() + py * tick_len)
                        )

                # 3. Nodos circulares en los puntos medidos
                painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
                painter.setBrush(QBrush(brand_color))
                painter.drawEllipse(p1_s, 4.5, 4.5)
                if is_completed or screen_len > 10:
                    painter.drawEllipse(p2_s, 4.5, 4.5)

                # 4. Etiqueta flotante con la distancia en metros
                if self.coord_type == "XY":
                    if abs(dx) > 0.20 and abs(dy) > 0.20:
                        dist_str = f"L = {dist_m:.2f} m  (ΔX: {abs(dx):.2f}m, ΔY: {abs(dy):.2f}m)"
                    else:
                        dist_str = f"L = {dist_m:.2f} m"
                else:  # XZ
                    if abs(dx) > 0.20 and abs(dy) > 0.20:
                        dist_str = f"L = {dist_m:.2f} m  (ΔX: {abs(dx):.2f}m, ΔH: {abs(dy):.2f}m)"
                    elif abs(dy) < 0.08:
                        dist_str = f"L = {dist_m:.2f} m (Horizontal)"
                    elif abs(dx) < 0.08:
                        dist_str = f"H = {dist_m:.2f} m (Altura)"
                    else:
                        dist_str = f"L = {dist_m:.2f} m"

                font = QFont("Segoe UI", 9, QFont.Weight.Bold)
                painter.setFont(font)
                fm = QFontMetrics(font)
                text_w = fm.horizontalAdvance(dist_str) + 18
                text_h = 24

                # Posición del badge cerca del punto medio de la línea
                mid_x = (p1_s.x() + p2_s.x()) / 2.0
                mid_y = (p1_s.y() + p2_s.y()) / 2.0

                badge_rect = QRectF(mid_x - text_w / 2.0, mid_y - text_h / 2.0 - 14, text_w, text_h)

                if badge_rect.left() < viewport_rect.left() + 10:
                    badge_rect.moveLeft(viewport_rect.left() + 10)
                if badge_rect.right() > viewport_rect.right() - 10:
                    badge_rect.moveRight(viewport_rect.right() - 10)
                if badge_rect.top() < viewport_rect.top() + 10:
                    badge_rect.moveTop(viewport_rect.top() + 10)

                painter.setPen(QPen(brand_color, 1.2))
                painter.setBrush(QBrush(badge_bg))
                painter.drawRoundedRect(badge_rect, 6, 6)

                painter.setPen(text_color)
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, dist_str)

                # 5. Barra de estado inferior discreta
                if viewport_rect.height() >= 320:
                    hint_text = (
                        f"Clic derecho: Fijar 2do punto | Snap Magnético Activo | Distancia: {dist_m:.2f} m | Esc: Cancelar"
                        if not is_completed else
                        f"Medición fijada: {dist_m:.2f} m | Clic derecho: Nueva medición con Snap | Esc: Borrar"
                    )
                    hint_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
                    painter.setFont(hint_font)
                    h_fm = QFontMetrics(hint_font)
                    hw = min(h_fm.horizontalAdvance(hint_text) + 24, viewport_rect.width() - 20)
                    hh = 26
                    hint_rect = QRectF(
                        (viewport_rect.width() - hw) / 2.0,
                        viewport_rect.bottom() - hh - 12,
                        hw,
                        hh
                    )

                    painter.setPen(QPen(brand_color if not is_completed else QColor("#38BDF8"), 1.2))
                    painter.setBrush(QBrush(QColor(15, 23, 42, 225)))
                    painter.drawRoundedRect(hint_rect, 5, 5)

                    painter.setPen(QColor("#FFFFFF"))
                    painter.drawText(hint_rect, Qt.AlignmentFlag.AlignCenter, hint_text)

        painter.restore()
