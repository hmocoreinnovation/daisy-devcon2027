# -*- coding: utf-8 -*-
"""
Componente de 4 Vistas Simultáneas de Fachadas (Fachadas Quad View).
Divide la pantalla en 4 cuadrantes (2x2) interactivos para ver simultáneamente:
1. Fachada Sur (Frontal: Andenes de carga, rampas, accesos, bajadas pluviales)
2. Fachada Norte (Posterior: Ventilación, louvers, iluminación natural, bajadas pluviales)
3. Fachada Poniente (Lateral Oeste: Hastial a dos aguas, cumbrera, pendiente, pretil perimetral)
4. Fachada Oriente (Lateral Este: Hastial a dos aguas, cumbrera, pendiente, pretil perimetral)
Totalmente coordinado con 3D, Planta 2D y Corte Transversal a través de warehouse.placed_wall_openings.
"""

import math
from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QSizePolicy
)
from PyQt6.QtCore import QTimer, Qt, QRectF, QPointF, QSize
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPolygonF,
    QWheelEvent, QMouseEvent, QCursor, QFontMetricsF
)
from src.ui.measurement_tool import MeasurementTool2D
from src.ui.lucide_icons import get_lucide_icon


class SingleFacadeCanvas(QWidget):
    """
    Mini lienzo interactivo para una sola elevación de fachada con soporte BIM completo.
    Soporta pan, zoom con rueda o botones, centrado inteligente y gráficos técnicos coordinados.
    """
    def __init__(self, facade_type: str, title: str, parent=None):
        super().__init__(parent)

        self.facade_type = facade_type  # 'Sur', 'Norte', 'Poniente', 'Oriente'
        self.title = title
        self.warehouse = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Herramienta de medición interactiva con clic derecho (X horizontal vs Z altura)
        self.measurement_tool = MeasurementTool2D(coord_type="XZ")

        self.scale_factor: float = 6.0
        self.pan_offset: QPointF = QPointF(0, 0)
        self.is_panning: bool = False
        self.last_mouse_pos: QPointF = QPointF()
        self.has_initial_fit: bool = False

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setMinimumSize(100, 80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.is_light: bool = True

    def set_theme(self, theme_name: str):
        self.is_light = (theme_name == "light")
        self.update()

    def set_warehouse(self, warehouse):
        self.warehouse = warehouse
        self.fit_to_view()
        self.update()

    def fit_to_view(self):
        if not self.warehouse:
            return

        if self.facade_type in ('Sur', 'Norte'):
            building_w = self.warehouse.width_x
        else:
            building_w = self.warehouse.length_y

        eaves = self.warehouse.clear_height
        half_w = building_w / 2.0
        rise = half_w * (self.warehouse.slope_percent / 100.0)
        ridge = eaves + rise
        parapet = ridge + getattr(self.warehouse, 'parapet_height', 0.6096)
        found = self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        )

        total_h = max(6.0, parapet - found + 7.5)
        total_w = building_w + 24.0

        avail_w = max(50, self.width() - 36)
        avail_h = max(50, self.height() - 40)

        scale_x = avail_w / max(1.0, total_w)
        scale_y = avail_h / max(1.0, total_h)
        self.scale_factor = max(1.0, min(scale_x, scale_y))

        z_mid = (parapet + found) / 2.0
        x_shift = -18.0

        self.pan_offset = QPointF(x_shift, (z_mid * self.scale_factor) + 30.0)
        self.has_initial_fit = True
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.has_initial_fit and self.width() > 100:
            self.fit_to_view()

    def wheelEvent(self, event: QWheelEvent):
        factor = 1.15 if event.angleDelta().y() > 0 else 0.85
        old_scale = self.scale_factor
        self.scale_factor = max(1.0, min(100.0, self.scale_factor * factor))

        mouse_pos = event.position()
        center_screen = QPointF(self.width() / 2.0, self.height() / 2.0) + self.pan_offset
        new_center = mouse_pos - (mouse_pos - center_screen) * (self.scale_factor / old_scale)
        self.pan_offset = new_center - QPointF(self.width() / 2.0, self.height() / 2.0)
        self.update()

    def _screen_to_world(self, screen_pos: QPointF) -> QPointF:
        """Convierte coordenadas de pantalla a coordenadas del modelo (X horizontal vs Z altura)"""
        cx = self.width() / 2.0 + self.pan_offset.x()
        cy = self.height() / 2.0 + self.pan_offset.y()
        scale = max(0.001, self.scale_factor)
        x_m = (screen_pos.x() - cx) / scale
        z_m = (cy - screen_pos.y()) / scale
        return QPointF(x_m, z_m)

    def _world_to_screen(self, world_pos: QPointF) -> QPointF:
        """Convierte coordenadas del modelo en metros a coordenadas de pantalla"""
        cx = self.width() / 2.0 + self.pan_offset.x()
        cy = self.height() / 2.0 + self.pan_offset.y()
        scale = self.scale_factor
        return QPointF(cx + world_pos.x() * scale, cy - world_pos.y() * scale)

    def _update_snap_points(self):
        """Genera puntos magnéticos de referencia (Snaps) para la Elevación / Fachada activa:
        Exclusivamente en cada esquina del modelo y en todos los choques con los ejes.
        """
        if not self.warehouse:
            self.measurement_tool.set_snap_points([])
            return

        pts = []
        seen = set()

        def add_pt(wx: float, wz: float, label: str):
            key = (round(wx, 3), round(wz, 3))
            if key not in seen:
                seen.add(key)
                pts.append((wx, wz, label))

        is_long = self.facade_type in ('Sur', 'Norte')
        w = float(self.warehouse.width_x if is_long else self.warehouse.length_y)
        grids_key = "Grids_X" if is_long else "Grids_Y"
        grids_list = self.warehouse.calculate_grids().get(grids_key, [])

        half_w = w / 2.0
        eaves = float(self.warehouse.clear_height)
        found = float(self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        ))
        parapet_h = eaves + float(getattr(self.warehouse, 'parapet_height', 1.20))
        slope_m = (w / 2.0) * (float(self.warehouse.slope_percent) / 100.0)
        ridge_h = eaves + slope_m
        levels = self.warehouse.calculate_levels()

        # ==============================================================
        # 1. CHOQUES CON LOS EJES
        # ==============================================================
        for g in grids_list:
            xm = -half_w + float(g.coordinate)
            # A. Choque Eje con N.P.T. 0.00
            add_pt(xm, 0.00, f"Choque Eje {g.name} con NPT 0.00")
            # B. Choque Eje con Nivel Cimentación
            add_pt(xm, found, f"Choque Eje {g.name} con Cimentación")
            # C. Choque Eje con Nivel Alero
            add_pt(xm, eaves, f"Choque Eje {g.name} con Alero")
            # D. Choque Eje con Cubierta y Pretil
            if not is_long:
                zg_roof = eaves + (1.0 - abs(xm) / half_w) * slope_m
                add_pt(xm, zg_roof, f"Choque Eje {g.name} con Cubierta")
                zg_parapet = max(eaves, zg_roof) + float(getattr(self.warehouse, 'parapet_height', 1.20))
                add_pt(xm, zg_parapet, f"Choque Eje {g.name} con Pretil")
            else:
                add_pt(xm, eaves, f"Choque Eje {g.name} con Cubierta")
                add_pt(xm, parapet_h, f"Choque Eje {g.name} con Pretil")
            # E. Choque Eje con cada Nivel
            for lvl in levels:
                elev = float(lvl.elevation)
                if abs(elev) > 0.01 and abs(elev - eaves) > 0.01 and abs(elev - found) > 0.01:
                    add_pt(xm, elev, f"Choque Eje {g.name} con {lvl.name}")

        # ==============================================================
        # 2. ESQUINAS DEL MODELO
        # ==============================================================
        # 2. ESQUINAS DEL MODELO
        # ==============================================================
        wall_th = 0.30  # Espesor de muro exterior
        x_ext_l = -half_w - wall_th
        x_ext_r = half_w + wall_th

        # A. Esquinas Exteriores de Fachada (Paño exterior)
        add_pt(x_ext_l, 0.00, "Esquina Exterior Base Izq NPT")
        add_pt(x_ext_r, 0.00, "Esquina Exterior Base Der NPT")
        add_pt(x_ext_l, found, "Esquina Exterior Cimentación Izq")
        add_pt(x_ext_r, found, "Esquina Exterior Cimentación Der")
        add_pt(x_ext_l, eaves, "Esquina Exterior Alero Izquierdo")
        add_pt(x_ext_r, eaves, "Esquina Exterior Alero Derecho")
        add_pt(x_ext_l, parapet_h, "Esquina Exterior Pretil Izquierdo")
        add_pt(x_ext_r, parapet_h, "Esquina Exterior Pretil Derecho")

        # B. Esquinas Interiores de Fachada (Paño interior / eje perimetral)
        add_pt(-half_w, 0.00, "Esquina Interior Base Izq")
        add_pt(half_w, 0.00, "Esquina Interior Base Der")
        add_pt(-half_w, eaves, "Esquina Interior Alero Izq")
        add_pt(half_w, eaves, "Esquina Interior Alero Der")

        if not is_long:
            add_pt(0.0, ridge_h, "Vértice Cumbrera")
            add_pt(0.0, ridge_h + float(getattr(self.warehouse, 'parapet_height', 1.20)), "Vértice Pretil Cumbrera")

        # B. Esquinas de Vanos y Aberturas (4 esquinas exactas por vano)
        target_f = self.facade_type.upper()
        perim_walls_snap = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
        for op in getattr(self.warehouse, 'placed_wall_openings', []):
            resolved_pos = (
                self.warehouse.resolve_opening_position(op, perim_walls_snap)
                if hasattr(self.warehouse, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).strip().upper()}
            )
            f_clean = str(resolved_pos.get("facade") or op.get("facade", "")).strip().upper()
            match = False
            if target_f == "SUR" and (any(k in f_clean for k in ("SUR", "SOUTH")) or f_clean in ("A", "S")):
                match = True
            elif target_f == "NORTE" and (any(k in f_clean for k in ("NORTE", "NORTH")) or f_clean in ("N",)):
                match = True
            elif target_f == "PONIENTE" and (any(k in f_clean for k in ("PONIENTE", "OESTE", "WEST")) or f_clean in ("1", "W")):
                match = True
            elif target_f == "ORIENTE" and (any(k in f_clean for k in ("ORIENTE", "ESTE", "EAST")) or f_clean in ("E",)):
                match = True

            if match:
                op_dist = float(resolved_pos.get("dist", op.get("dist", 0.0)))
                x_center = op_dist - half_w
                wm = float(op.get("width_m", 1.20))
                op_type = str(op.get("opening_type", ""))
                if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                    z_bot_op, z_top_op = -0.45, 0.00
                elif op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT"):
                    z_bot_op = 0.00
                    z_top_op = float(op.get("height_m", 2.20))
                else:
                    z_bot_op = float(op.get("sill_height_m", op.get("sill_m", 0.0)))
                    z_top_op = z_bot_op + float(op.get("height_m", 1.20))
                op_name = op.get("name") or op.get("label") or op.get("opening_type", "Vano")

                add_pt(x_center - wm / 2.0, z_bot_op, f"Esquina Inf. Izq. {op_name}")
                add_pt(x_center + wm / 2.0, z_bot_op, f"Esquina Inf. Der. {op_name}")
                add_pt(x_center - wm / 2.0, z_top_op, f"Esquina Sup. Izq. {op_name}")
                add_pt(x_center + wm / 2.0, z_top_op, f"Esquina Sup. Der. {op_name}")

        self.measurement_tool.set_snap_points(pts)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.RightButton:
            # Medición de distancias con clic derecho y Snap Magnético (requiere tecla Ctrl)
            ctrl_pressed = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            world_pt = self._screen_to_world(event.position())
            self._update_snap_points()
            self.measurement_tool.handle_right_click(world_pt, event.position(), self._world_to_screen, ctrl_pressed=ctrl_pressed)
            self.update()
            return

        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.is_panning = True
            self.last_mouse_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.is_panning:
            delta = event.position() - self.last_mouse_pos
            self.pan_offset += delta
            self.last_mouse_pos = event.position()
            self.update()
        else:
            self._update_snap_points()
            world_pt = self._screen_to_world(event.position())
            ctrl_pressed = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            self.measurement_tool.handle_mouse_move(world_pt, event.position(), self._world_to_screen, ctrl_pressed=ctrl_pressed)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.is_panning = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.fit_to_view()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self.measurement_tool.is_active():
                self.measurement_tool.clear()
                self.update()
                return
        if event.key() == Qt.Key.Key_Control:
            cursor_pos = self.mapFromGlobal(QCursor.pos())
            if self.rect().contains(cursor_pos):
                self._update_snap_points()
                world_pt = self._screen_to_world(QPointF(cursor_pos))
                self.measurement_tool.handle_mouse_move(world_pt, QPointF(cursor_pos), self._world_to_screen, ctrl_pressed=True)
                self.update()
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Control:
            cursor_pos = self.mapFromGlobal(QCursor.pos())
            if self.rect().contains(cursor_pos):
                self._update_snap_points()
                world_pt = self._screen_to_world(QPointF(cursor_pos))
                self.measurement_tool.handle_mouse_move(world_pt, QPointF(cursor_pos), self._world_to_screen, ctrl_pressed=False)
                self.update()
        super().keyReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            is_light = getattr(self, 'is_light', True)
            painter.fillRect(self.rect(), QColor("#FFFFFF") if is_light else QColor("#0A111C"))

            # Rejilla CAD milimétrica
            if getattr(self, 'show_background_grid', True):
                painter.save()
                grid_pen = QPen(QColor("#E2E8F0") if is_light else QColor("#132030"), 1)
                painter.setPen(grid_pen)
                step = 28
                for x in range(0, self.width(), step):
                    painter.drawLine(x, 0, x, self.height())
                for y in range(0, self.height(), step):
                    painter.drawLine(0, y, self.width(), y)
                painter.restore()

            if not self.warehouse:
                painter.setPen(QColor("#6990AB"))
                painter.setFont(QFont("Segoe UI", 10))
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sin modelo de nave")
                return

            cx = self.width() / 2.0 + self.pan_offset.x()
            cy = self.height() / 2.0 + self.pan_offset.y()
            scale = self.scale_factor

            def to_screen(x_m, z_m):
                return QPointF(cx + x_m * scale, cy - z_m * scale)

            levels = self.warehouse.calculate_levels()

            # Si la nave no está modelada, solo dibujar ejes HUD y niveles
            if not getattr(self.warehouse, 'is_modeled', True):
                w = self.warehouse.width_x if self.facade_type in ('Sur', 'Norte') else self.warehouse.length_y
                axis_key = "X" if self.facade_type in ('Sur', 'Norte') else "Y"
                parapet_z = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=self.warehouse.clear_height + 2.0)
                bot_z = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
                self._draw_grids_hud(painter, to_screen, scale, -w/2.0, axis_key, parapet_z + 1.0, bot_z, total_w=w)
                self._draw_levels_hud(painter, to_screen, scale, w / 2.0, levels)
                self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
                return

            if self.facade_type == 'Sur':
                self._draw_south(painter, to_screen, scale, levels)
            elif self.facade_type == 'Norte':
                self._draw_north(painter, to_screen, scale, levels)
            elif self.facade_type == 'Poniente':
                self._draw_gable_facade(painter, to_screen, scale, levels, is_poniente=True)
            elif self.facade_type == 'Oriente':
                self._draw_gable_facade(painter, to_screen, scale, levels, is_poniente=False)

            # Medición interactiva de distancias (2 clics derechos)
            self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
        except Exception as e:
            import logging
            logging.error(f"Error en paintEvent de Fachada {getattr(self, 'facade_type', '')}: {e}", exc_info=True)
        finally:
            painter.end()

    def _draw_levels(self, painter: QPainter, to_screen, scale, w, levels):
        """Método de compatibilidad para dibujar niveles HUD"""
        self._draw_levels_hud(painter, to_screen, scale, w / 2.0, levels)

    def _draw_south(self, painter: QPainter, to_screen, scale, levels):
        is_sheet = getattr(self, 'is_sheet_mode', False)
        w = self.warehouse.width_x
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        eaves = z_altura_libre + struct_depth + purlin_h
        found = self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        )
        half_w = w / 2.0

        # Terreno
        pen_terr = QPen(QColor("#3F6183"), 0.5 if is_sheet else 1.2, Qt.PenStyle.DashLine)
        if is_sheet: pen_terr.setCosmetic(True)
        painter.setPen(pen_terr)
        ext_terr = 1.0 if is_sheet else 6.0
        painter.drawLine(to_screen(-half_w - ext_terr, found), to_screen(half_w + ext_terr, found))

        # Muro frontal (remata con la cubierta en alero)
        ws_low = self.warehouse.wall_system.lower()
        is_lam = ("tilt" not in ws_low) and ("precast" not in ws_low)
        p0 = to_screen(-half_w, eaves)
        p1 = to_screen(half_w, found)
        pen_wall = QPen(QColor("#64748B"), 0.6 if is_sheet else 1.2)
        if is_sheet: pen_wall.setCosmetic(True)

        if is_lam:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30))) if is_panel_sub else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            p_blk = to_screen(-half_w, blk_h)
            # Parte superior: Lámina o Panel
            painter.setBrush(QBrush(QColor("#E2E8F0")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p_blk.y() - p0.y()))
            # Parte inferior: Muro de Block o Dala
            painter.setBrush(QBrush(QColor("#94A3B8") if is_panel_sub else QColor("#B8C2CC")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p_blk.y(), p1.x() - p0.x(), p1.y() - p_blk.y()))
            # Cerramiento / Dala sobre block
            pen_dala = QPen(QColor("#334155"), 0.8 if is_sheet else 1.6)
            if is_sheet: pen_dala.setCosmetic(True)
            painter.setPen(pen_dala)
            painter.drawLine(to_screen(-half_w, blk_h), to_screen(half_w, blk_h))
        else:
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y()))

        # Cimentación corrida bajo muro frontal
        self._draw_wall_foundation_strip(painter, to_screen, scale, half_w, found, is_sheet)

        # Canalón Pluvial (Gutter) en Alero
        gut_depth = float(getattr(self.warehouse, 'gutter_depth', 0.35) or 0.35)
        gut_h = max(0.4, gut_depth * scale) if is_sheet else max(3.0, gut_depth * scale)
        p_gut = to_screen(-half_w, eaves)
        painter.setBrush(QBrush(QColor("#254467")))
        pen_gut = QPen(QColor("#6990AB"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_gut.setCosmetic(True)
        painter.setPen(pen_gut)
        painter.drawRect(QRectF(p_gut.x(), p_gut.y(), (half_w * 2.0) * scale, gut_h))

        # Paneles modulares
        self._draw_facade_panels_x(painter, to_screen, half_w, eaves, found)

        # Bajadas Pluviales (BAP)
        self._draw_bap_x(painter, to_screen, scale, half_w, eaves, gut_h)

        # Vanos coordinados desde warehouse.placed_wall_openings
        self._draw_facade_openings(painter, to_screen, scale, half_w, "Sur")

        # Niveles & Ejes X (1 al 11)
        self._draw_levels_hud(painter, to_screen, scale, half_w, levels)
        self._draw_grids_hud(painter, to_screen, scale, -half_w, 'X', eaves, found, total_w=w)

    def _draw_north(self, painter: QPainter, to_screen, scale, levels):
        is_sheet = getattr(self, 'is_sheet_mode', False)
        w = self.warehouse.width_x
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        eaves = z_altura_libre + struct_depth + purlin_h
        found = self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        )
        half_w = w / 2.0

        # Terreno
        pen_terr = QPen(QColor("#3F6183"), 0.5 if is_sheet else 1.2, Qt.PenStyle.DashLine)
        if is_sheet: pen_terr.setCosmetic(True)
        painter.setPen(pen_terr)
        ext_terr = 1.0 if is_sheet else 6.0
        painter.drawLine(to_screen(-half_w - ext_terr, found), to_screen(half_w + ext_terr, found))

        # Muro posterior (remata con la cubierta en alero)
        ws_low = self.warehouse.wall_system.lower()
        is_lam = ("tilt" not in ws_low) and ("precast" not in ws_low)
        p0 = to_screen(-half_w, eaves)
        p1 = to_screen(half_w, found)
        pen_wall = QPen(QColor("#64748B"), 0.6 if is_sheet else 1.2)
        if is_sheet: pen_wall.setCosmetic(True)

        if is_lam:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30))) if is_panel_sub else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            p_blk = to_screen(-half_w, blk_h)
            painter.setBrush(QBrush(QColor("#E2E8F0")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p_blk.y() - p0.y()))
            painter.setBrush(QBrush(QColor("#94A3B8") if is_panel_sub else QColor("#B8C2CC")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p_blk.y(), p1.x() - p0.x(), p1.y() - p_blk.y()))
            pen_dala = QPen(QColor("#334155"), 0.8 if is_sheet else 1.6)
            if is_sheet: pen_dala.setCosmetic(True)
            painter.setPen(pen_dala)
            painter.drawLine(to_screen(-half_w, blk_h), to_screen(half_w, blk_h))
        else:
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y()))

        # Cimentación corrida bajo muro posterior
        self._draw_wall_foundation_strip(painter, to_screen, scale, half_w, found, is_sheet)

        # Canalón Pluvial en Alero
        gut_depth = float(getattr(self.warehouse, 'gutter_depth', 0.35) or 0.35)
        gut_h = max(0.4, gut_depth * scale) if is_sheet else max(3.0, gut_depth * scale)
        p_gut = to_screen(-half_w, eaves)
        painter.setBrush(QBrush(QColor("#254467")))
        pen_gut = QPen(QColor("#6990AB"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_gut.setCosmetic(True)
        painter.setPen(pen_gut)
        painter.drawRect(QRectF(p_gut.x(), p_gut.y(), (half_w * 2.0) * scale, gut_h))

        # Paneles
        self._draw_facade_panels_x(painter, to_screen, half_w, eaves, found)

        # Bajadas Pluviales
        self._draw_bap_x(painter, to_screen, scale, half_w, eaves, gut_h)

        # Vanos coordinados desde warehouse.placed_wall_openings
        self._draw_facade_openings(painter, to_screen, scale, half_w, "Norte")

        # Niveles & Ejes X (1 al 11)
        self._draw_levels_hud(painter, to_screen, scale, half_w, levels)
        self._draw_grids_hud(painter, to_screen, scale, -half_w, 'X', eaves, found, total_w=w)

    def _draw_gable_facade(self, painter: QPainter, to_screen, scale, levels, is_poniente=True):
        is_sheet = getattr(self, 'is_sheet_mode', False)
        l = self.warehouse.length_y
        eaves = self.warehouse.clear_height
        half_l = l / 2.0
        rise = half_l * (self.warehouse.slope_percent / 100.0)
        ridge = eaves + rise
        parapet_h = getattr(self.warehouse, 'parapet_height', 0.6096)
        found = self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        )

        # Terreno
        pen_terr = QPen(QColor("#3F6183"), 0.5 if is_sheet else 1.2, Qt.PenStyle.DashLine)
        if is_sheet: pen_terr.setCosmetic(True)
        painter.setPen(pen_terr)
        ext_terr = 1.0 if is_sheet else 6.0
        painter.drawLine(to_screen(-half_l - ext_terr, found), to_screen(half_l + ext_terr, found))

        # Polígono de muro a dos aguas con pretil escalonado por panel
        ws_low = self.warehouse.wall_system.lower()
        is_lam = ("tilt" not in ws_low) and ("precast" not in ws_low)
        pen_wall = QPen(QColor("#64748B"), 0.6 if is_sheet else 1.2)
        if is_sheet: pen_wall.setCosmetic(True)

        grids_dict = self.warehouse.calculate_grids()
        grids_y = grids_dict.get("Grids_Y", [])
        pieces = max(1, getattr(self.warehouse, 'walls_per_bay', 2))

        # Calcular intervalos y alturas de pretil escalonado por panel
        # En el punto más cercano al roof (cumbrera), respeta como mínimo parapet_height
        panel_steps = []
        for j in range(len(grids_y) - 1):
            ya = grids_y[j].coordinate
            yb = grids_y[j + 1].coordinate
            step = (yb - ya) / float(pieces)
            for p in range(pieces):
                p_ya = ya + p * step
                p_yb = ya + (p + 1) * step
                y_scr_a = -half_l + p_ya
                y_scr_b = -half_l + p_yb
                y_crit = min(abs(y_scr_a), abs(y_scr_b))
                z_roof_crit = ridge - (y_crit / half_l) * rise
                z_top_p = z_roof_crit + parapet_h
                panel_steps.append((y_scr_a, y_scr_b, z_top_p))

        if is_lam:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30))) if is_panel_sub else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            # Parte superior: Lámina o Panel
            pts_upper = [to_screen(-half_l, blk_h)]
            for ya_s, yb_s, z_t in panel_steps:
                pts_upper.append(to_screen(ya_s, z_t))
                pts_upper.append(to_screen(yb_s, z_t))
            pts_upper.append(to_screen(half_l, blk_h))

            painter.setBrush(QBrush(QColor("#E2E8F0")))
            painter.setPen(pen_wall)
            painter.drawPolygon(QPolygonF(pts_upper))

            # Parte inferior: Muro de Block o Dala (de found hasta blk_h)
            p_bl0 = to_screen(-half_l, blk_h)
            p_bl1 = to_screen(half_l, found)
            painter.setBrush(QBrush(QColor("#94A3B8") if is_panel_sub else QColor("#B8C2CC")))
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p_bl0.x(), p_bl0.y(), p_bl1.x() - p_bl0.x(), p_bl1.y() - p_bl0.y()))

            pen_dala = QPen(QColor("#334155"), 0.8 if is_sheet else 1.6)
            if is_sheet: pen_dala.setCosmetic(True)
            painter.setPen(pen_dala)
            painter.drawLine(to_screen(-half_l, blk_h), to_screen(half_l, blk_h))
        else:
            pts = [to_screen(-half_l, found)]
            for ya_s, yb_s, z_t in panel_steps:
                pts.append(to_screen(ya_s, z_t))
                pts.append(to_screen(yb_s, z_t))
            pts.append(to_screen(half_l, found))

            poly = QPolygonF(pts)
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            painter.setPen(pen_wall)
            painter.drawPolygon(poly)

        # Cimentación corrida bajo muro testero
        self._draw_wall_foundation_strip(painter, to_screen, scale, half_l, found, is_sheet)

        # Remate de pretil escalonado superior
        pen_pretil = QPen(QColor("#0284C7"), 0.6 if is_sheet else 2.0)
        if is_sheet: pen_pretil.setCosmetic(True)
        painter.setPen(pen_pretil)
        for i_p, (ya_s, yb_s, z_t) in enumerate(panel_steps):
            painter.drawLine(to_screen(ya_s, z_t), to_screen(yb_s, z_t))
            if i_p < len(panel_steps) - 1:
                z_next_t = panel_steps[i_p + 1][2]
                if abs(z_next_t - z_t) > 0.001:
                    painter.drawLine(to_screen(yb_s, z_t), to_screen(yb_s, z_next_t))

        # Símbolo de pendiente suprimido en elevaciones según requerimiento

        # Paneles a lo largo de Y
        self._draw_facade_panels_y(painter, to_screen, half_l, eaves, found, rise, parapet_h)

        # Vanos coordinados desde warehouse.placed_wall_openings
        facade_name = "Poniente" if is_poniente else "Oriente"
        self._draw_facade_openings(painter, to_screen, scale, half_l, facade_name)

        # Niveles & Ejes Y (A al E)
        self._draw_levels_hud(painter, to_screen, scale, half_l, levels)
        self._draw_grids_hud(painter, to_screen, scale, -half_l, 'Y', ridge + parapet_h, found, total_w=l)

    def _draw_wall_foundation_strip(self, painter: QPainter, to_screen, scale: float, half_span: float, found_z: float, is_sheet: bool):
        """Dibuja la proyección técnica de la cimentación corrida bajo los muros perimetrales en fachada."""
        if not getattr(self.warehouse, 'wall_foundation_modeled', False):
            return
        f_depth = float(getattr(self.warehouse, 'wall_foundation_depth', 0.40))
        f_elev = float(getattr(self.warehouse, 'wall_foundation_elevation', -1.20))
        top_z = f_elev + f_depth
        bot_z = f_elev
        p_top = to_screen(-half_span, top_z)
        p_bot = to_screen(half_span, bot_z)
        r_f = QRectF(p_top.x(), p_top.y(), p_bot.x() - p_top.x(), p_bot.y() - p_top.y())

        painter.save()
        painter.setBrush(QBrush(QColor("#C8CDD5")))
        pen = QPen(QColor("#475569"), 0.6 if is_sheet else 1.2, Qt.PenStyle.SolidLine)
        if is_sheet: pen.setCosmetic(True)
        painter.setPen(pen)
        painter.drawRect(r_f)

        # Achurado 45° diagonal sutil
        pen_hatch = QPen(QColor("#94A3B8"), 0.4 if is_sheet else 0.8)
        if is_sheet: pen_hatch.setCosmetic(True)
        painter.setPen(pen_hatch)
        step = 8.0 if is_sheet else 12.0
        x_st = r_f.left() - r_f.height()
        while x_st < r_f.right():
            p1 = QPointF(max(r_f.left(), x_st), r_f.bottom() if x_st >= r_f.left() else r_f.bottom() - (r_f.left() - x_st))
            p2 = QPointF(min(r_f.right(), x_st + r_f.height()), r_f.top() if x_st + r_f.height() <= r_f.right() else r_f.top() + ((x_st + r_f.height()) - r_f.right()))
            if p1.x() <= r_f.right() and p2.x() >= r_f.left():
                painter.drawLine(p1, p2)
            x_st += step
        painter.restore()

    def _draw_facade_panels_x(self, painter: QPainter, to_screen, half_w, eaves, found):
        grids_dict = self.warehouse.calculate_grids()
        grids_x = grids_dict.get("Grids_X", [])
        ws_low = self.warehouse.wall_system.lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        is_lam = not is_tu and not is_pc
        is_sheet = getattr(self, 'is_sheet_mode', False)

        if is_lam:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30))) if is_panel_sub else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            if not is_panel_sub:
                # 1. Hiladas horizontales en muro de block inferior
                pen_blk = QPen(QColor("#788696"), 0.25 if is_sheet else 0.7)
                if is_sheet: pen_blk.setCosmetic(True)
                painter.setPen(pen_blk)
                z_c = max(0.0, found) + 0.40
                while z_c < blk_h - 0.05:
                    painter.drawLine(to_screen(-half_w, z_c), to_screen(half_w, z_c))
                    z_c += 0.40

            # 2. Acanalado / Modulación vertical en la parte superior de Lámina o Panel (desde blk_h hasta eaves)
            pen_lam = QPen(QColor("#94A3B8"), 0.25 if is_sheet else 0.75)
            if is_sheet: pen_lam.setCosmetic(True)
            painter.setPen(pen_lam)
            step_m = 1.20 if is_panel_sub else 1.00
            x_cur = -half_w + step_m
            while x_cur < half_w - 0.10:
                painter.drawLine(to_screen(x_cur, blk_h), to_screen(x_cur, eaves))
                x_cur += step_m

            # 3. Paneles convertidos a Todo Lámina (Sin Muro de Block) en esta fachada
            if hasattr(self.warehouse, 'is_wall_full_sheet') and getattr(self.warehouse, 'full_sheet_wall_ids', None):
                target_fac = str(getattr(self, 'facade_type', 'Sur')).strip().upper()
                z_sheet_bot = max(0.0, found) if found < 0.0 else found
                for wall in (self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []):
                    w_fac = str(wall.get("facade", "")).upper()
                    if w_fac != target_fac:
                        continue
                    seg_idx = wall.get("segment_index", 0)
                    for panel in wall.get("panels", []):
                        p_idx = panel.get("panel_index", 0)
                        wid = f"{w_fac}_Seg{seg_idx+1}_Panel{p_idx+1}"
                        if self.warehouse.is_wall_full_sheet(wid):
                            pi0, pi1 = panel["poly"][0], panel["poly"][1]
                            u0 = min(float(pi0[0]), float(pi1[0])) - half_w
                            u1 = max(float(pi0[0]), float(pi1[0])) - half_w
                            p_tl = to_screen(u0, blk_h + 0.02)
                            p_br = to_screen(u1, z_sheet_bot)
                            painter.setBrush(QBrush(QColor("#E2E8F0")))
                            pen_fs = QPen(QColor("#64748B"), 0.5 if is_sheet else 1.1)
                            if is_sheet: pen_fs.setCosmetic(True)
                            painter.setPen(pen_fs)
                            painter.drawRect(QRectF(p_tl.x(), p_tl.y(), p_br.x() - p_tl.x(), p_br.y() - p_tl.y()))
                            painter.setPen(pen_lam)
                            xr = u0 + step_m
                            while xr < u1 - 0.05:
                                painter.drawLine(to_screen(xr, z_sheet_bot), to_screen(xr, blk_h + 0.02))
                                xr += step_m
            return

        pieces = max(1, getattr(self.warehouse, 'walls_per_bay', 2))
        tu_off = getattr(self.warehouse, 'front_grid_offset', 0.0) if is_tu else 0.0

        pen_pj = QPen(QColor("#64748B"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_pj.setCosmetic(True)
        painter.setPen(pen_pj)
        for i in range(len(grids_x) - 1):
            xa = grids_x[i].coordinate
            if is_tu and i > 0:
                xa += tu_off
            xb = grids_x[i + 1].coordinate
            if is_tu and i < len(grids_x) - 2:
                xb += tu_off
            step = (xb - xa) / pieces
            for p in range(1, pieces):
                jx = -half_w + xa + p * step
                painter.drawLine(to_screen(jx, found), to_screen(jx, eaves))
            if i < len(grids_x) - 2:
                jx_grid = -half_w + xb
                painter.drawLine(to_screen(jx_grid, found), to_screen(jx_grid, eaves))

    def _draw_facade_panels_y(self, painter: QPainter, to_screen, half_l, eaves, found, rise, parapet_h):
        grids_dict = self.warehouse.calculate_grids()
        grids_y = grids_dict.get("Grids_Y", [])
        ws_low = self.warehouse.wall_system.lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        is_lam = not is_tu and not is_pc
        is_sheet = getattr(self, "is_sheet_mode", False)
        ridge = eaves + rise
        pieces = max(1, getattr(self.warehouse, 'walls_per_bay', 2))

        # Mapa de intervalos de paneles y su cota de pretil escalonado
        panel_steps = []
        for j in range(len(grids_y) - 1):
            ya = grids_y[j].coordinate
            yb = grids_y[j + 1].coordinate
            step = (yb - ya) / float(pieces)
            for p in range(pieces):
                p_ya = ya + p * step
                p_yb = ya + (p + 1) * step
                y_scr_a = -half_l + p_ya
                y_scr_b = -half_l + p_yb
                y_crit = min(abs(y_scr_a), abs(y_scr_b))
                z_roof_crit = ridge - (y_crit / half_l) * rise
                z_top_p = z_roof_crit + parapet_h
                panel_steps.append((y_scr_a, y_scr_b, z_top_p))

        def top_z(y_m):
            for ya_s, yb_s, z_t in panel_steps:
                if ya_s - 0.05 <= y_m <= yb_s + 0.05:
                    return z_t
            dist_ridge = abs(y_m)
            frac = 1.0 - (dist_ridge / half_l)
            return eaves + frac * rise + parapet_h

        if is_lam:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30))) if is_panel_sub else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            if not is_panel_sub:
                pen_blk = QPen(QColor("#788696"), 0.25 if is_sheet else 0.7)
                if is_sheet: pen_blk.setCosmetic(True)
                painter.setPen(pen_blk)
                z_c = max(0.0, found) + 0.40
                while z_c < blk_h - 0.05:
                    painter.drawLine(to_screen(-half_l, z_c), to_screen(half_l, z_c))
                    z_c += 0.40

            pen_lam = QPen(QColor("#94A3B8"), 0.25 if is_sheet else 0.75)
            if is_sheet: pen_lam.setCosmetic(True)
            painter.setPen(pen_lam)
            step_m = 1.20 if is_panel_sub else 1.00
            y_cur = -half_l + step_m
            while y_cur < half_l - 0.10:
                painter.drawLine(to_screen(y_cur, blk_h), to_screen(y_cur, top_z(y_cur)))
                y_cur += step_m

            if hasattr(self.warehouse, 'is_wall_full_sheet') and getattr(self.warehouse, 'full_sheet_wall_ids', None):
                target_fac = str(getattr(self, 'facade_type', 'Poniente')).strip().upper()
                z_sheet_bot = max(0.0, found) if found < 0.0 else found
                l_tot = float(self.warehouse.length_y)
                for wall in (self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []):
                    w_fac = str(wall.get("facade", "")).upper()
                    if w_fac != target_fac:
                        continue
                    seg_idx = wall.get("segment_index", 0)
                    for panel in wall.get("panels", []):
                        p_idx = panel.get("panel_index", 0)
                        wid = f"{w_fac}_Seg{seg_idx+1}_Panel{p_idx+1}"
                        if self.warehouse.is_wall_full_sheet(wid):
                            pi0, pi1 = panel["poly"][0], panel["poly"][1]
                            u0 = min(l_tot - float(pi0[1]), l_tot - float(pi1[1])) - half_l
                            u1 = max(l_tot - float(pi0[1]), l_tot - float(pi1[1])) - half_l
                            p_tl = to_screen(u0, blk_h + 0.02)
                            p_br = to_screen(u1, z_sheet_bot)
                            painter.setBrush(QBrush(QColor("#E2E8F0")))
                            pen_fs = QPen(QColor("#64748B"), 0.5 if is_sheet else 1.1)
                            if is_sheet: pen_fs.setCosmetic(True)
                            painter.setPen(pen_fs)
                            painter.drawRect(QRectF(p_tl.x(), p_tl.y(), p_br.x() - p_tl.x(), p_br.y() - p_tl.y()))
                            painter.setPen(pen_lam)
                            yr = u0 + step_m
                            while yr < u1 - 0.05:
                                painter.drawLine(to_screen(yr, z_sheet_bot), to_screen(yr, blk_h + 0.02))
                                yr += step_m
            return

        pieces = max(1, getattr(self.warehouse, 'walls_per_bay', 2))
        tu_off = getattr(self.warehouse, 'front_grid_offset', 0.0) if is_tu else 0.0

        pen_side_pj = QPen(QColor("#64748B"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_side_pj.setCosmetic(True)
        painter.setPen(pen_side_pj)
        for j in range(len(grids_y) - 1):
            ya = grids_y[j].coordinate
            if is_tu and j > 0:
                ya += tu_off
            yb = grids_y[j + 1].coordinate
            if is_tu and j < len(grids_y) - 2:
                yb += tu_off
            step = (yb - ya) / pieces
            for p in range(1, pieces):
                jy_coord = ya + p * step
                jy_scr = -half_l + jy_coord
                tz = top_z(jy_scr)
                painter.drawLine(to_screen(jy_scr, found), to_screen(jy_scr, tz))
            if j < len(grids_y) - 2:
                jy_grid = -half_l + yb
                tz = top_z(jy_grid)
                painter.drawLine(to_screen(jy_grid, found), to_screen(jy_grid, tz))

    def _draw_bap_x(self, painter: QPainter, to_screen, scale, half_w, eaves, gut_h):
        grids_dict = self.warehouse.calculate_grids()
        grids_x = grids_dict.get("Grids_X", [])
        is_s = getattr(self, "is_sheet_mode", False)
        bap_diam = float(getattr(self.warehouse, 'bap_diameter', 0.20) or 0.20)
        bap_w = max(0.35, bap_diam * scale) if is_s else max(2.5, bap_diam * scale)
        painter.save()
        painter.setBrush(QBrush(QColor("#475569")))
        pen_bap = QPen(QColor("#94A3B8"), 0.20 if is_s else 0.8)
        if is_s: pen_bap.setCosmetic(True)
        painter.setPen(pen_bap)
        for gx in grids_x:
            pt_top = to_screen(-half_w + gx.coordinate, eaves)
            pt_bot = to_screen(-half_w + gx.coordinate, 0.0)
            painter.drawRect(QRectF(pt_top.x() - bap_w / 2.0, pt_top.y() + gut_h, bap_w, pt_bot.y() - pt_top.y() - gut_h))
        painter.restore()

    def _draw_facade_openings(self, painter: QPainter, to_screen, scale, half_extent, facade_target):
        """
        Dibuja los vanos reales emplazados en esta fachada específica desde warehouse.placed_wall_openings.
        Sincronización 100% coordinada con 3D, Planta 2D y Cortes.
        """
        placed = getattr(self.warehouse, 'placed_wall_openings', [])
        f_target_clean = facade_target.strip().upper()
        perim_walls = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []

        painter.save()
        for op in placed:
            resolved_pos = (
                self.warehouse.resolve_opening_position(op, perim_walls)
                if hasattr(self.warehouse, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).strip().upper()}
            )
            f_up = str(resolved_pos.get("facade") or op.get("facade", "")).strip().upper()
            is_match = False
            if "SUR" in f_target_clean and ("SUR" in f_up or "SOUTH" in f_up or f_up in ("A", "S") or f_up.startswith("EJE A")):
                is_match = True
            elif "NORTE" in f_target_clean and ("NORTE" in f_up or "NORTH" in f_up or f_up in ("N",) or f_up.startswith("EJE E")):
                is_match = True
            elif "PONIENTE" in f_target_clean and ("PONIENTE" in f_up or "OESTE" in f_up or "WEST" in f_up or f_up in ("1", "W")):
                is_match = True
            elif "ORIENTE" in f_target_clean and ("ORIENTE" in f_up or "ESTE" in f_up or "EAST" in f_up or f_up in ("11", "E")):
                is_match = True

            if not is_match:
                continue

            dist = float(resolved_pos.get("dist", op.get("dist", 0.0)))
            x_m = -half_extent + dist
            wm = float(op.get("width_m", 1.20))
            hm = float(op.get("height_m", 2.20))
            op_type = str(op.get("opening_type", ""))
            if op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT", "DOCK_LEVELER", "DOCK_LEVELER_KO"):
                sm = 0.0
            else:
                sm = float(op.get("sill_m", 0.0))

            is_sheet_op = getattr(self, 'is_sheet_mode', False)

            if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                p_pit_tl = to_screen(x_m - wm / 2.0, 0.0)
                p_pit_br = to_screen(x_m + wm / 2.0, -0.45)
                r_pit = QRectF(p_pit_tl.x(), p_pit_tl.y(), p_pit_br.x() - p_pit_tl.x(), p_pit_br.y() - p_pit_tl.y())
                if op_type == "DOCK_LEVELER":
                    painter.setBrush(QBrush(QColor("#CBD5E1")))
                    p_dl = QPen(QColor("#0F172A"), 0.45 if is_sheet_op else 1.3)
                    if is_sheet_op: p_dl.setCosmetic(True)
                    painter.setPen(p_dl)
                    painter.drawRect(r_pit)
                    # Placa niveladora y topes laterales (bumpers)
                    p_lip_tl = to_screen(x_m - wm / 2.0 - 0.18, 0.0)
                    p_lip_br = to_screen(x_m + wm / 2.0 + 0.18, -0.06)
                    painter.setBrush(QBrush(QColor("#334155")))
                    painter.drawRect(QRectF(p_lip_tl.x(), p_lip_tl.y(), p_lip_br.x() - p_lip_tl.x(), p_lip_br.y() - p_lip_tl.y()))
                else:
                    painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
                    p_dl_ko = QPen(QColor("#EF4444"), 0.45 if is_sheet_op else 1.3, Qt.PenStyle.DashLine)
                    if is_sheet_op: p_dl_ko.setCosmetic(True)
                    painter.setPen(p_dl_ko)
                    painter.drawRect(r_pit)
                    painter.drawLine(r_pit.topLeft(), r_pit.bottomRight())
                    painter.drawLine(r_pit.bottomLeft(), r_pit.topRight())
                continue

            # Coordenadas de pantalla
            p_top_l = to_screen(x_m - wm / 2.0, sm + hm)
            p_bot_r = to_screen(x_m + wm / 2.0, sm)
            w_px = p_bot_r.x() - p_top_l.x()
            h_px = p_bot_r.y() - p_top_l.y()
            rect_op = QRectF(p_top_l.x(), p_top_l.y(), w_px, h_px)

            if op_type == "EMERGENCY_DOOR":
                # Puerta de emergencia roja con marco blanco
                painter.setBrush(QBrush(QColor("#EF4444")))
                p_op = QPen(QColor("#FFFFFF"), 0.4 if is_sheet_op else 1.2)
                if is_sheet_op: p_op.setCosmetic(True)
                painter.setPen(p_op)
                painter.drawRect(rect_op)
                # Manija de barra de pánico
                p_bar_l = to_screen(x_m - wm * 0.35, 1.0)
                p_bar_r = to_screen(x_m + wm * 0.35, 1.0)
                p_bar = QPen(QColor("#FFFFFF"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_bar.setCosmetic(True)
                painter.setPen(p_bar)
                painter.drawLine(p_bar_l, p_bar_r)

            elif op_type == "DOCKS":
                # Cortina seccional azul marino
                painter.setBrush(QBrush(QColor("#1E3A8A")))
                p_dock = QPen(QColor("#38BDF8"), 0.4 if is_sheet_op else 1.2)
                if is_sheet_op: p_dock.setCosmetic(True)
                painter.setPen(p_dock)
                painter.drawRect(rect_op)
                # Líneas de lamas seccionales horizontales
                p_lama = QPen(QColor("#2563EB"), 0.3 if is_sheet_op else 0.8)
                if is_sheet_op: p_lama.setCosmetic(True)
                painter.setPen(p_lama)
                for s in range(1, 4):
                    pz = sm + s * (hm / 4.0)
                    painter.drawLine(to_screen(x_m - wm / 2.0, pz), to_screen(x_m + wm / 2.0, pz))
                # Foso inferior de andén
                p_pit_l = to_screen(x_m - wm / 2.0 - 0.1, 0.0)
                p_pit_r = to_screen(x_m + wm / 2.0 + 0.1, -1.20)
                painter.setBrush(QBrush(QColor("#0F172A")))
                p_pit = QPen(QColor("#475569"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_pit.setCosmetic(True)
                painter.setPen(p_pit)
                painter.drawRect(QRectF(p_pit_l.x(), p_pit_l.y(), p_pit_r.x() - p_pit_l.x(), p_pit_r.y() - p_pit_l.y()))

            elif op_type == "RAPID_DOOR":
                # Cortina rápida de rampa púrpura
                painter.setBrush(QBrush(QColor("#7E22CE")))
                p_rap = QPen(QColor("#C084FC"), 0.4 if is_sheet_op else 1.2)
                if is_sheet_op: p_rap.setCosmetic(True)
                painter.setPen(p_rap)
                painter.drawRect(rect_op)

            elif op_type == "KNOCK_OUT":
                # Panel Knock-Out punteado con X
                painter.setBrush(QBrush(QColor(245, 158, 11, 40)))
                p_ko = QPen(QColor("#F97316"), 0.35 if is_sheet_op else 1.2, Qt.PenStyle.DashLine)
                if is_sheet_op: p_ko.setCosmetic(True)
                painter.setPen(p_ko)
                painter.drawRect(rect_op)
                painter.drawLine(rect_op.topLeft(), rect_op.bottomRight())
                painter.drawLine(rect_op.bottomLeft(), rect_op.topRight())

            elif op_type == "WINDOW":
                # Ventana con cristal azul cielo y marco
                painter.setBrush(QBrush(QColor("#38BDF8")))
                painter.setPen(QPen(QColor("#BAE6FD"), 1.0))
                painter.drawRect(rect_op)
                # Parteluz en cruz si es ancha
                if wm >= 1.5:
                    painter.setPen(QPen(QColor("#0284C7"), 0.8))
                    mid_pt_x = (p_top_l.x() + p_bot_r.x()) / 2.0
                    painter.drawLine(QPointF(mid_pt_x, p_top_l.y()), QPointF(mid_pt_x, p_bot_r.y()))

            elif op_type == "LOUVER":
                # Louver de ventilación con lamas horizontales
                painter.setBrush(QBrush(QColor("#64748B")))
                painter.setPen(QPen(QColor("#94A3B8"), 1.0))
                painter.drawRect(rect_op)
                painter.setPen(QPen(QColor("#334155"), 0.8))
                for s in range(1, 5):
                    pz = sm + s * (hm / 5.0)
                    painter.drawLine(to_screen(x_m - wm / 2.0, pz), to_screen(x_m + wm / 2.0, pz))

            elif op_type == "EXHAUST":
                # Extractor centrífugo circular de muro
                painter.setBrush(QBrush(QColor("#059669")))
                painter.setPen(QPen(QColor("#10B981"), 1.0 if is_sheet_op else 1.2))
                painter.drawRect(rect_op)
                painter.setBrush(QBrush(QColor("#064E3B")))
                r_c = min(w_px, h_px) * 0.4
                painter.drawEllipse(rect_op.center(), r_c, r_c)

            else:
                c_hex = op.get("color_hex", "#38bdf8")
                painter.setBrush(QBrush(QColor(c_hex)))
                painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
                painter.drawRect(rect_op)

        painter.restore()

    def _draw_levels_hud(self, painter: QPainter, to_screen, scale, half_w, levels):
        """Dibuja líneas y símbolos de nivel al estilo Revit con desfasamiento inteligente (elbow),
        100% idéntica a la vista de cortes (ElevationView)."""
        painter.save()
        is_sheet = getattr(self, 'is_sheet_mode', False)
        is_light = getattr(self, 'is_light', True)
        # Revit official line pattern: Hidden 1/8" (trazo discontinuo dash 1/8" ~ 3.2mm)
        pen_w = 0.35 if is_sheet else 1.0
        level_pen = QPen(QColor("#475569") if is_light else QColor("#94A3B8"), pen_w, Qt.PenStyle.DashLine)
        if is_sheet:
            level_pen.setDashPattern([3.175 / 0.35, 1.588 / 0.35])
        else:
            level_pen.setDashPattern([6.0, 3.0])
        level_pen.setCosmetic(True)
        painter.setPen(level_pen)

        ext_left = -half_w - (2.0 if is_sheet else 4.0)
        ext_right = half_w + (2.0 if is_sheet else 3.0)

        # Ordenar niveles de menor a mayor elevación (de abajo hacia arriba en Z)
        sorted_lvls = sorted(levels, key=lambda l: l.elevation)
        if not sorted_lvls:
            painter.restore()
            return

        circ_r = 2.2 if is_sheet else 5.2
        min_head_gap = 6.8 if is_sheet else 22.0

        # Coordenadas Y base en pantalla (Z creciente = Y decreciente hacia arriba)
        raw_ys = [to_screen(ext_right, lvl.elevation).y() for lvl in sorted_lvls]
        target_ys = list(raw_ys)

        # Desplazamiento inteligente de abajo hacia arriba para evitar colisión de símbolos y textos
        for i in range(1, len(sorted_lvls)):
            prev_y = target_ys[i - 1]
            curr_y = target_ys[i]
            if (prev_y - curr_y) < min_head_gap:
                target_ys[i] = prev_y - min_head_gap

        # Alineación horizontal de símbolos en una columna vertical ordenada
        max_end_x = max(to_screen(ext_right, lvl.elevation).x() for lvl in sorted_lvls)
        jog_dx1 = 1.8 if is_sheet else 5.0
        jog_dx2 = 4.2 if is_sheet else 12.0
        circle_cx = max_end_x + jog_dx2 + circ_r + (1.2 if is_sheet else 4.0)

        for i, lvl in enumerate(sorted_lvls):
            p_start = to_screen(ext_left, lvl.elevation)
            raw_y = raw_ys[i]
            target_y = target_ys[i]
            p_end_pt = QPointF(max_end_x, raw_y)

            # 1. Línea de nivel principal discontinua estilo Revit
            painter.setPen(level_pen)
            painter.drawLine(p_start, p_end_pt)

            # 2. Quiebre (elbow de Revit) si hubo desplazamiento vertical
            has_elbow = abs(target_y - raw_y) > (0.4 if is_sheet else 1.5)
            line_pen = QPen(QColor("#475569") if is_light else QColor("#94A3B8"), pen_w, Qt.PenStyle.SolidLine)
            line_pen.setCosmetic(True)
            painter.setPen(line_pen)

            if has_elbow:
                pt_jog1 = QPointF(max_end_x + jog_dx1, raw_y)
                pt_jog2 = QPointF(max_end_x + jog_dx2, target_y)
                # Tramo horizontal desde el corte hasta el quiebre
                painter.drawLine(p_end_pt, pt_jog1)
                # Tramo inclinado del codo (elbow)
                painter.drawLine(pt_jog1, pt_jog2)
                # Tramo horizontal hacia el símbolo de nivel
                painter.drawLine(pt_jog2, QPointF(circle_cx - circ_r, target_y))
            else:
                # Tramo horizontal continuo directo al símbolo
                painter.drawLine(p_end_pt, QPointF(circle_cx - circ_r, raw_y))

            # 3. Target circular de nivel oficial tipo Revit (círculo con cuadrantes opuestos sombreados)
            center_pt = QPointF(circle_cx, target_y)
            painter.save()
            painter.setPen(QPen(QColor("#0F172A") if is_light else QColor("#94A3B8"), 0.45 if is_sheet else 1.2))
            painter.setBrush(QBrush(QColor("#FFFFFF") if is_light else QColor("#18283A")))
            painter.drawEllipse(center_pt, circ_r, circ_r)
            # Cuadrantes sombreados tipo Revit: superior-izquierdo (90°) e inferior-derecho (270°)
            painter.setBrush(QBrush(QColor("#0F172A") if is_light else QColor("#94A3B8")))
            painter.drawPie(QRectF(center_pt.x() - circ_r, center_pt.y() - circ_r, circ_r * 2.0, circ_r * 2.0), 90 * 16, 90 * 16)
            painter.drawPie(QRectF(center_pt.x() - circ_r, center_pt.y() - circ_r, circ_r * 2.0, circ_r * 2.0), 270 * 16, 90 * 16)

            # 4. Etiqueta de Nivel tipo Revit sin fondo (100% transparente)
            badge_fg = QColor("#0F172A") if is_light else QColor("#BFD1E5")
            clean_name = lvl.name.replace(" - FLOOR PLAN", "").replace(" - ROOF PLAN", "").replace(" - NIVEL SUPERIOR MURO", "")
            label_text = f"{clean_name} [{lvl.elevation:+.2f} m]" if is_sheet else f"{lvl.name}  [{lvl.elevation:+.2f} m]"
            badge_w = 44.0 if is_sheet else 185.0
            badge_h = 4.2 if is_sheet else 18.0
            rect_badge = QRectF(circle_cx + circ_r + (1.2 if is_sheet else 4.0), target_y - badge_h / 2.0, badge_w, badge_h)

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(badge_fg)
            f_lvl_e = QFont("Arial Narrow" if is_sheet else "Segoe UI", -1, QFont.Weight.Bold)
            f_lvl_e.setPointSizeF(2.8 if is_sheet else 8.0)
            f_lvl_e.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            painter.setFont(f_lvl_e)
            painter.drawText(rect_badge, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label_text)
            painter.restore()

        painter.restore()

    def _draw_grids_hud(self, painter: QPainter, to_screen, scale, x_origin, axis_key, top_z, bot_z, total_w=None):
        grids_dict = self.warehouse.calculate_grids()
        grids_list = grids_dict.get(f"Grids_{axis_key}", [])
        if not grids_list:
            return

        painter.save()
        is_sheet = getattr(self, 'is_sheet_mode', False)
        is_light = getattr(self, 'is_light', True)
        grid_pen = QPen(QColor("#DC2626"), 0.4 if is_sheet else 1.0, Qt.PenStyle.DashDotLine)
        grid_pen.setCosmetic(True)

        dim_pen = QPen(QColor("#0F172A") if is_light else QColor("#CBD5E1"), 0.5 if is_sheet else 1.0)
        dim_pen.setCosmetic(True)

        witness_pen = QPen(QColor("#94A3B8"), 0.3 if is_sheet else 0.6)
        witness_pen.setCosmetic(True)

        text_col = QColor("#0F172A") if is_light else QColor("#CBD5E1")
        bg_col = QColor("#FFFFFF") if is_light else QColor("#0A111C")
        f_imp = QFont("Arial Narrow", -1)
        f_imp.setPointSizeF(2.7 if is_sheet else 7.5)
        f_imp.setHintingPreference(QFont.HintingPreference.PreferNoHinting)

        f_met = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_met.setPointSizeF(2.9 if is_sheet else 8.0)
        f_met.setHintingPreference(QFont.HintingPreference.PreferNoHinting)

        def meters_to_feet_inches(meters: float) -> str:
            total_inches = meters / 0.0254
            feet = int(total_inches // 12)
            inches = int(round(total_inches % 12))
            if inches == 12:
                feet += 1
                inches = 0
            return f"{feet}' - {inches}\""

        def draw_dim_text(rect: QRectF, font: QFont, text: str):
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(text)
            th = fm.height()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(text_col)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

        y_bldg_top = to_screen(0, top_z).y()
        y_int = y_bldg_top - (24.0 if is_sheet else 110.0)
        y_tot = y_bldg_top - (35.0 if is_sheet else 160.0)
        y_bubble = y_bldg_top - (46.0 if is_sheet else 210.0)
        tick_sz = 1.2 if is_sheet else 3.5
        radius = 4.5 if is_sheet else 13.0

        # 1. Ejes verticales (Lineas rojas desde la burbuja superior hasta el desplante)
        painter.setPen(grid_pen)
        grid_xs = []
        for g in grids_list:
            gx = x_origin + g.coordinate
            xs = to_screen(gx, 0).x()
            pt_bot = to_screen(gx, bot_z)
            grid_xs.append((xs, g))
            painter.drawLine(QPointF(xs, y_bubble), QPointF(xs, pt_bot.y() + (2.0 if is_sheet else 6.0)))

        # 2. Burbujas oficiales Revit en la parte SUPERIOR
        for xs, g in grid_xs:
            self._draw_revit_bubble_top(painter, xs, y_bubble, g.name, radius, is_light)

        # 3. Hilera 1: Cotas intermedias entre ejes consecutivos
        if len(grid_xs) > 1:
            x_first = grid_xs[0][0]
            x_last = grid_xs[-1][0]
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(x_first, y_int), QPointF(x_last, y_int))

            for i in range(len(grid_xs) - 1):
                xa = grid_xs[i][0]
                xb = grid_xs[i+1][0]
                painter.setPen(dim_pen)
                painter.drawLine(QPointF(xa - tick_sz, y_int - tick_sz), QPointF(xa + tick_sz, y_int + tick_sz))
                painter.drawLine(QPointF(xb - tick_sz, y_int - tick_sz), QPointF(xb + tick_sz, y_int + tick_sz))

                painter.setPen(witness_pen)
                painter.drawLine(QPointF(xa, y_int - (1.0 if is_sheet else 4.0)), QPointF(xa, y_bldg_top))
                painter.drawLine(QPointF(xb, y_int - (1.0 if is_sheet else 4.0)), QPointF(xb, y_bldg_top))

                dist_m = abs(grids_list[i+1].coordinate - grids_list[i].coordinate)
                str_met = f"{dist_m:.2f} m"
                str_imp = meters_to_feet_inches(dist_m)
                mid_x = (xa + xb) / 2.0

                bw = 25.0 if is_sheet else 90.0
                bh = 3.2 if is_sheet else 12.0
                draw_dim_text(QRectF(mid_x - bw/2.0, y_int - bh - (0.6 if is_sheet else 5.0), bw, bh), f_met, str_met)
                draw_dim_text(QRectF(mid_x - bw/2.0, y_int + (0.6 if is_sheet else 5.0), bw, bh), f_imp, str_imp)

        # 4. Hilera 2: Cota total acumulada
        tot_w_m = total_w if total_w is not None else (abs(grids_list[-1].coordinate - grids_list[0].coordinate) if len(grids_list) > 1 else 0.0)
        if tot_w_m > 0:
            x_start = to_screen(-tot_w_m / 2.0, 0).x()
            x_end = to_screen(tot_w_m / 2.0, 0).x()

            painter.setPen(dim_pen)
            painter.drawLine(QPointF(x_start, y_tot), QPointF(x_end, y_tot))
            painter.drawLine(QPointF(x_start - tick_sz, y_tot - tick_sz), QPointF(x_start + tick_sz, y_tot + tick_sz))
            painter.drawLine(QPointF(x_end - tick_sz, y_tot - tick_sz), QPointF(x_end + tick_sz, y_tot + tick_sz))

            painter.setPen(witness_pen)
            painter.drawLine(QPointF(x_start, y_tot - (1.0 if is_sheet else 4.0)), QPointF(x_start, y_bldg_top))
            painter.drawLine(QPointF(x_end, y_tot - (1.0 if is_sheet else 4.0)), QPointF(x_end, y_bldg_top))

            str_tot_met = f"{tot_w_m:.2f} m"
            str_tot_imp = meters_to_feet_inches(tot_w_m)
            mid_tot = (x_start + x_end) / 2.0

            bw_tot = 30.0 if is_sheet else 120.0
            bh_tot = 3.2 if is_sheet else 12.0
            draw_dim_text(QRectF(mid_tot - bw_tot/2.0, y_tot - bh_tot - (0.6 if is_sheet else 5.0), bw_tot, bh_tot), f_met, str_tot_met)
            draw_dim_text(QRectF(mid_tot - bw_tot/2.0, y_tot + (0.6 if is_sheet else 5.0), bw_tot, bh_tot), f_imp, str_tot_imp)

        painter.restore()

    def _draw_revit_bubble_top(self, painter: QPainter, bx, by, name, radius, is_light):
        """Dibuja la burbuja de eje oficial de Revit HMO: doble circulo concentrico y 4 ticks en cruz (100% idéntica a la vista en planta)."""
        is_sheet = getattr(self, 'is_sheet_mode', False)
        radius = 4.5 if is_sheet else 13.0
        tick_len = 1.4 if is_sheet else 4.5
        painter.save()

        line_col = QColor("#0F172A") if is_light else QColor("#94A3B8")
        bg_col = QColor("#FFFFFF") if is_light else QColor("#18283A")
        text_col = QColor("#0F172A") if is_light else QColor("#FFFFFF")

        # 1. 4 marcas en cruz (crosshairs ticks) en cuadrantes N, S, W, E
        tick_pen = QPen(line_col, 0.4 if is_sheet else 1.2)
        tick_pen.setCosmetic(True)
        painter.setPen(tick_pen)
        painter.drawLine(QPointF(bx, by - radius), QPointF(bx, by - radius - tick_len))
        painter.drawLine(QPointF(bx, by + radius), QPointF(bx, by + radius + tick_len))
        painter.drawLine(QPointF(bx - radius, by), QPointF(bx - radius - tick_len, by))
        painter.drawLine(QPointF(bx + radius, by), QPointF(bx + radius + tick_len, by))

        # 2. Circulo exterior con relleno blanco solido
        outer_pen = QPen(line_col, 0.5 if is_sheet else 1.2)
        outer_pen.setCosmetic(True)
        painter.setPen(outer_pen)
        painter.setBrush(QBrush(bg_col))
        painter.drawEllipse(QPointF(bx, by), radius, radius)

        # 3. Circulo interior concentrico (doble anillo oficial Revit)
        r_inner = radius - (0.75 if is_sheet else 1.8)
        inner_pen = QPen(line_col, 0.4 if is_sheet else 1.0)
        inner_pen.setCosmetic(True)
        painter.setPen(inner_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(bx, by), r_inner, r_inner)

        # 4. Texto del eje (1, 2, 3... A, B, C...)
        painter.save()
        painter.translate(bx, by)
        painter.setPen(text_col)
        font = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            font.setPointSizeF(3.0)
        else:
            font.setPointSize(9)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        painter.setFont(font)
        rect = QRectF(-r_inner, -r_inner, r_inner * 2, r_inner * 2)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(name))
        painter.restore()

        painter.restore()

    def _draw_dim_hud(self, painter: QPainter, to_screen, x0, x1, z_pos, label):
        painter.save()
        dim_pen = QPen(QColor("#64748B"), 1)
        dim_pen.setCosmetic(True)
        painter.setPen(dim_pen)

        pt0 = to_screen(x0, z_pos)
        pt1 = to_screen(x1, z_pos)

        painter.drawLine(pt0, pt1)

        painter.drawLine(QPointF(pt0.x() - 4, pt0.y() + 4), QPointF(pt0.x() + 4, pt0.y() - 4))
        painter.drawLine(QPointF(pt1.x() - 4, pt1.y() + 4), QPointF(pt1.x() + 4, pt1.y() - 4))

        mid_x = (pt0.x() + pt1.x()) / 2.0
        badge_w = 120
        badge_h = 16
        b_rect = QRectF(mid_x - badge_w / 2.0, pt0.y() - badge_h / 2.0, badge_w, badge_h)
        painter.setBrush(QBrush(QColor("#0F172A")))
        painter.setPen(QPen(QColor("#254467"), 1))
        painter.drawRoundedRect(b_rect, 3, 3)

        painter.setPen(QColor("#38BDF8"))
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()


    def render_facade_to_sheet(self, painter: QPainter, center_x: float, ground_y: float, scale_factor: float, is_light: bool = True):
        """Renderiza la elevación de fachada a escala milimétrica de lámina."""
        if not self.warehouse:
            return
        old_sheet = getattr(self, 'is_sheet_mode', False)
        old_light = getattr(self, 'is_light', True)

        self.is_sheet_mode = True
        self.is_light = is_light

        def to_screen(x_m, z_m):
            return QPointF(center_x + x_m * scale_factor, ground_y - z_m * scale_factor)

        levels = self.warehouse.calculate_levels()

        painter.save()
        if not getattr(self.warehouse, 'is_modeled', True):
            w = self.warehouse.width_x if self.facade_type in ('Sur', 'Norte') else self.warehouse.length_y
            axis_key = "X" if self.facade_type in ('Sur', 'Norte') else "Y"
            parapet_z = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=self.warehouse.clear_height + 2.0)
            bot_z = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
            self._draw_grids_hud(painter, to_screen, scale_factor, -w/2.0, axis_key, parapet_z + 1.0, bot_z, total_w=w)
            self._draw_levels_hud(painter, to_screen, scale_factor, w / 2.0, levels)
            painter.restore()
            self.is_sheet_mode = old_sheet
            return

        if self.facade_type == 'Sur':
            self._draw_south(painter, to_screen, scale_factor, levels)
        elif self.facade_type == 'Norte':
            self._draw_north(painter, to_screen, scale_factor, levels)
        elif self.facade_type == 'Poniente':
            self._draw_gable_facade(painter, to_screen, scale_factor, levels, is_poniente=True)
        elif self.facade_type == 'Oriente':
            self._draw_gable_facade(painter, to_screen, scale_factor, levels, is_poniente=False)

        # Tags de Documentación (W, D, V, LO, EX)
        if getattr(self, 'show_doc_tags', True):
            try:
                self._draw_doc_tags_facade(painter, to_screen, scale_factor)
            except Exception as e_tag:
                print("[Facades] Error dibujando tags de documentación:", e_tag)
        painter.restore()

        self.is_sheet_mode = old_sheet
        self.is_light = old_light

    def _draw_doc_tags_facade(self, painter: QPainter, to_screen, scale: float):
        """Tags de documentación en elevación:
        - Muros y Canalón (Gutter): líderes horizontales en el extremo izquierdo exterior.
        - Vanos (D, V, LO, EX, KO-00) y Bajantes Pluviales (BP-01): alineados en la parte inferior, por fuera del dibujo."""
        from src.ui.doc_tags import DocTagRegistry, TagPlacer, draw_doc_tag
        wh = self.warehouse
        reg = DocTagRegistry(wh)
        is_sheet = getattr(self, 'is_sheet_mode', False)
        placer = TagPlacer()
        L = 8.0 if is_sheet else 34.0

        is_long = self.facade_type in ('Sur', 'Norte')
        span = wh.width_x if is_long else wh.length_y
        half = span / 2.0
        found = wh.get_level_elevation(getattr(wh, 'wall_base_level', 'Nivel Anden'),
                                       default=getattr(wh, 'base_level_offset', -1.20))
        z_altura_libre = wh.get_level_elevation("ALTURA LIBRE", default=wh.clear_height)
        sys_name = getattr(wh, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(wh, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(wh, 'secondary_beam_depth', 0.50)
        sec_d = getattr(wh, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        eaves = z_altura_libre + struct_depth + purlin_h
        rise = half * (wh.slope_percent / 100.0) if not is_long else 0.0
        ridge = eaves + rise
        parapet_h = getattr(wh, 'parapet_height', 0.6096)

        # 1. Muros: al centro sobre un muro del CENTRO de la vista (para que quede lo mejor centrado el tag), SIN línea de referencia (4 elevaciones)
        pieces = max(1, getattr(wh, 'walls_per_bay', 2))
        grids_dict = wh.calculate_grids()
        grids_axis = grids_dict.get("Grids_X" if is_long else "Grids_Y", [])
        num_bays = max(1, len(grids_axis) - 1)
        bay_w = span / num_bays
        panel_w = bay_w / pieces

        # Listar centros de todos los paneles y ordenar por cercanía al centro de la vista (x = 0.0)
        panels_candidates = []
        for i in range(len(grids_axis) - 1):
            xa = grids_axis[i].coordinate
            xb = grids_axis[i + 1].coordinate
            dx = (xb - xa) / pieces
            for s in range(pieces):
                u_m = -half + xa + (s + 0.5) * dx
                panels_candidates.append(u_m)
        panels_candidates.sort(key=lambda u: abs(u))

        # Seleccionar el panel más céntrico libre de vanos
        placed_ops = getattr(wh, 'placed_wall_openings', []) or []
        target_f = self.facade_type.upper()
        aliases = {
            "SUR": ("SUR", "SOUTH"), "NORTE": ("NORTE", "NORTH"),
            "PONIENTE": ("PONIENTE", "OESTE", "WEST"), "ORIENTE": ("ORIENTE", "ESTE", "EAST"),
        }.get(target_f, (target_f,))

        def panel_has_op(u_cand):
            for op in placed_ops:
                op_f = str(op.get("facade", "")).upper()
                if any(a in op_f for a in aliases):
                    d_m = float(op.get("dist", 0.0)) - half
                    if abs(u_cand - d_m) < (panel_w * 0.45):
                        return True
            return False

        x_wall_cand = panels_candidates[0] if panels_candidates else 0.0
        for cand in panels_candidates:
            if not panel_has_op(cand):
                x_wall_cand = cand
                break

        z_wall_center = (found + (ridge + parapet_h if not is_long else eaves)) / 2.0
        keys = reg.wall_keys
        wall_items = []
        if "main" in keys:
            wall_items.append((keys["main"], z_wall_center))
        else:
            is_panel = "panel" in str(getattr(wh, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = (found + float(getattr(wh, 'dala_height', 0.30))) if is_panel else min(eaves - 0.15, max(0.20, float(getattr(wh, 'block_wall_height', 2.40))))
            if "lower" in keys:
                wall_items.append((keys["lower"], (found + blk_h) / 2.0))
            if "upper" in keys:
                wall_items.append((keys["upper"], (blk_h + (ridge + parapet_h if not is_long else eaves)) / 2.0))

        for key, z in wall_items:
            anc = to_screen(x_wall_cand, z)
            draw_doc_tag(painter, target=None, anchor=anc, text=key, is_sheet=is_sheet, placer=None)

        # 3. Listas para agrupar tags inferiores y superiores
        lowest_z = min(0.0, float(found))
        tag_row_y = to_screen(0.0, lowest_z).y() + (6.5 if is_sheet else 32.0)

        bottom_elements = []
        top_elements = []

        # 2. Canalón (Gutter): se coloca arriba alineado con los otros tags sobre el roof (solo Sur y Norte)
        gut_depth = float(getattr(wh, 'gutter_depth', 0.35) or 0.35)
        if self.facade_type in ('Sur', 'Norte') and gut_depth > 0.0:
            cp_key = getattr(reg, 'cp_key', None) or "CP-01"
            # Apuntar al canalón cerca del extremo izquierdo (-half + span * 0.03)
            top_elements.append({
                "x_m": -half + span * 0.03,
                "z_tgt": eaves + gut_depth * 0.5,
                "key": cp_key,
            })

        # 3.1 Bajantes pluviales (BAP) en fachadas Sur y Norte
        if self.facade_type in ('Sur', 'Norte'):
            grids_dict = wh.calculate_grids()
            grids_axis = grids_dict.get("Grids_X" if is_long else "Grids_Y", [])
            bp_key = getattr(reg, 'bp_key', None) or "BP-01"
            for gx in grids_axis:
                x_bap = -half + gx.coordinate
                bottom_elements.append({
                    "x_m": x_bap,
                    "z_tgt": 0.40,
                    "key": bp_key,
                })

        # 3.2 Vanos coordinados de esta fachada (puertas, ventanas, extractores, louvers, knockout)
        target_f = self.facade_type.upper()
        aliases = {
            "SUR": ("SUR", "SOUTH"), "NORTE": ("NORTE", "NORTH"),
            "PONIENTE": ("PONIENTE", "OESTE", "WEST"), "ORIENTE": ("ORIENTE", "ESTE", "EAST"),
        }.get(target_f, (target_f,))
        perim_walls_tag = wh.calculate_perimeter_walls() if hasattr(wh, 'calculate_perimeter_walls') else []
        for op in getattr(wh, 'placed_wall_openings', []) or []:
            resolved_pos = (
                wh.resolve_opening_position(op, perim_walls_tag)
                if hasattr(wh, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).upper()}
            )
            f_up = str(resolved_pos.get("facade") or op.get("facade", "")).upper()
            if target_f == "ORIENTE" and any(k in f_up for k in ("PONIENTE", "OESTE", "WEST")):
                continue
            if not any(a in f_up for a in aliases):
                continue
            op_type = str(op.get("opening_type", ""))
            if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                continue
            key = reg.opening_key(op)
            if not key:
                continue
            x_m = -half + float(resolved_pos.get("dist", op.get("dist", 0.0)))
            sm = 0.0 if op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT", "KNOCKOUT", "KO") else float(op.get("sill_m", 0.0))
            hm = float(op.get("height_m", 2.2))

            op_t_upper = op_type.upper()
            if op_t_upper in ("WINDOW", "LOUVER", "EXHAUST", "EXTRACTOR") or "WINDOW" in op_t_upper or "EXHAUST" in op_t_upper or "LOUVER" in op_t_upper or key.startswith("V-") or key.startswith("EX-") or key.startswith("LO-"):
                top_elements.append({
                    "x_m": x_m,
                    "z_tgt": sm + hm * 0.50,
                    "key": key,
                })
            else:
                bottom_elements.append({
                    "x_m": x_m,
                    "z_tgt": sm + hm * 0.35,
                    "key": key,
                })

        # Tags superiores (Ventanas y Extractores) alineados arriba de la cubierta con líder vertical apuntando hacia abajo
        parapet_top_z = ridge + parapet_h if not is_long else (eaves + parapet_h)
        y_bldg_top = to_screen(0.0, parapet_top_z).y()
        y_tag_top = y_bldg_top - (8.5 if is_sheet else 40.0)

        top_elements.sort(key=lambda item: item["x_m"])
        for elem in top_elements:
            tgt = to_screen(elem["x_m"], elem["z_tgt"])
            anc = QPointF(tgt.x(), y_tag_top)
            draw_doc_tag(painter, tgt, anc, elem["key"], is_sheet, placer=placer, push_dir=(0.0, -1.0))

        # Tags inferiores (Puertas, Cortinas, Knockouts, Bajantes) alineados por debajo del dibujo
        bottom_elements.sort(key=lambda item: item["x_m"])
        for elem in bottom_elements:
            tgt = to_screen(elem["x_m"], elem["z_tgt"])
            anc = QPointF(tgt.x(), tag_row_y)
            draw_doc_tag(painter, tgt, anc, elem["key"], is_sheet, placer=placer, push_dir=(0.0, 1.0))


class FacadeCardWidget(QFrame):
    """
    Tarjeta contenedora para un cuadrante de fachada con barra superior y lienzo.
    """
    def __init__(self, facade_type: str, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(100, 80)
        self.setStyleSheet("""
            QFrame {
                background-color: #0E1724;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        header_frame = QFrame(self)
        header_frame.setStyleSheet("""
            QFrame {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 2px 6px;
            }
        """)
        h_layout = QHBoxLayout(header_frame)
        h_layout.setContentsMargins(6, 3, 6, 3)
        h_layout.setSpacing(8)

        lbl_title = QLabel(f"{title}", header_frame)
        lbl_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #FFFFFF; background: transparent; border: none;")
        h_layout.addWidget(lbl_title)

        lbl_sub = QLabel(f"•  {subtitle}", header_frame)
        lbl_sub.setStyleSheet("font-size: 10px; color: #38BDF8; background: transparent; border: none;")
        h_layout.addWidget(lbl_sub)

        h_layout.addStretch()

        btn_center = QPushButton(" Centrar", header_frame)
        btn_center.setIcon(get_lucide_icon("focus", "#BFD1E5", 12))
        btn_center.setIconSize(QSize(12, 12))
        btn_center.setStyleSheet("""
            QPushButton {
                background-color: rgba(37, 68, 103, 0.90);
                color: #BFD1E5;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #E65A28;
                color: #FFFFFF;
            }
        """)
        self.header_frame = header_frame
        self.lbl_title = lbl_title
        self.btn_center = btn_center
        btn_center.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_center.clicked.connect(self._on_center_clicked)
        h_layout.addWidget(btn_center)
        layout.addWidget(header_frame)

        self.canvas = SingleFacadeCanvas(facade_type, title, self)
        layout.addWidget(self.canvas, stretch=1)

    def set_theme(self, theme_name: str):
        is_light = (theme_name == "light")
        if is_light:
            self.setStyleSheet("""
                QFrame {
                    background-color: #FFFFFF;
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                }
            """)
            self.header_frame.setStyleSheet("""
                QFrame {
                    background-color: #F8FAFC;
                    border: 1px solid #E2E8F0;
                    border-radius: 6px;
                    padding: 2px 6px;
                }
            """)
            self.lbl_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #0F172A; background: transparent; border: none;")
        else:
            self.setStyleSheet("""
                QFrame {
                    background-color: #0E1724;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                }
            """)
            self.header_frame.setStyleSheet("""
                QFrame {
                    background-color: #18283A;
                    border: 1px solid #254467;
                    border-radius: 6px;
                    padding: 2px 6px;
                }
            """)
            self.lbl_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #FFFFFF; background: transparent; border: none;")

        if hasattr(self, 'canvas') and self.canvas:
            self.canvas.set_theme(theme_name)

    def _on_center_clicked(self):
        self.canvas.fit_to_view()

    def set_warehouse(self, warehouse):
        self.canvas.set_warehouse(warehouse)

    def fit_to_view(self):
        self.canvas.fit_to_view()


class FacadesQuadView(QWidget):
    """
    Contenedor principal con 4 mini pantallas (2x2) para ver simultáneamente las 4 elevaciones de fachada.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.warehouse = None

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        top_bar = QFrame(self)
        top_bar.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 4px 10px;
            }
        """)
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(6, 4, 6, 4)
        tb_layout.setSpacing(10)

        title = QLabel("ELEVACIONES DE FACHADA (4 Vistas Simultaneas)", top_bar)
        title.setStyleSheet("font-size: 12px; font-weight: bold; color: #FFFFFF; background: transparent; border: none;")
        tb_layout.addWidget(title)

        hint = QLabel("• Arrastre para mover | Rueda para zoom | Doble clic para encuadrar", top_bar)
        hint.setStyleSheet("font-size: 10px; color: #64748B; background: transparent; border: none;")
        tb_layout.addWidget(hint)

        tb_layout.addStretch()

        btn_fit_all = QPushButton(" Centrar las 4 Fachadas", top_bar)
        btn_fit_all.setIcon(get_lucide_icon("maximize-2", "#FFFFFF", 13))
        btn_fit_all.setIconSize(QSize(13, 13))
        btn_fit_all.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #FF7744;
                border-radius: 5px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #FF7744;
            }
        """)
        btn_fit_all.clicked.connect(self.fit_all)
        tb_layout.addWidget(btn_fit_all)

        main_layout.addWidget(top_bar)

        grid_widget = QWidget(self)
        grid_layout = QGridLayout(grid_widget)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setSpacing(8)

        # 1. Fachada Sur (Frontal)
        self.card_sur = FacadeCardWidget('Sur', 'Fachada Sur (Frontal)', 'Andenes & Accesos Eje A', self)
        grid_layout.addWidget(self.card_sur, 0, 0)

        # 2. Fachada Norte (Posterior)
        self.card_norte = FacadeCardWidget('Norte', 'Fachada Norte (Posterior)', 'Ventilacion & Louvers Eje Final', self)
        grid_layout.addWidget(self.card_norte, 0, 1)

        # 3. Fachada Poniente (Lateral Oeste)
        self.card_poniente = FacadeCardWidget('Poniente', 'Fachada Poniente (Lateral Oeste)', 'Hastial a Dos Aguas Eje 1', self)
        grid_layout.addWidget(self.card_poniente, 1, 0)

        # 4. Fachada Oriente (Lateral Este)
        self.card_oriente = FacadeCardWidget('Oriente', 'Fachada Oriente (Lateral Este)', 'Hastial a Dos Aguas Eje Final', self)
        grid_layout.addWidget(self.card_oriente, 1, 1)

        main_layout.addWidget(grid_widget, stretch=1)

    def set_warehouse(self, warehouse):
        self.warehouse = warehouse
        self.card_sur.set_warehouse(warehouse)
        self.card_norte.set_warehouse(warehouse)
        self.card_poniente.set_warehouse(warehouse)
        self.card_oriente.set_warehouse(warehouse)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.fit_all)
        QTimer.singleShot(50, self.fit_all)

    def fit_all(self):
        self.card_sur.fit_to_view()
        self.card_norte.fit_to_view()
        self.card_poniente.fit_to_view()
        self.card_oriente.fit_to_view()

    def set_theme(self, theme_name: str):
        """Ajusta tema visual en las 4 fachadas"""
        self.is_light = (theme_name == "light")
        for card in (self.card_sur, self.card_norte, self.card_poniente, self.card_oriente):
            if hasattr(card, 'set_theme'):
                card.set_theme(theme_name)
