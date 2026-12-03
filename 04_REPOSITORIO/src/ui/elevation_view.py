import math
from src.ui.lucide_icons import get_lucide_icon
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QComboBox, QHBoxLayout, QVBoxLayout, QGridLayout, QFrame, QLabel, QSizePolicy
)
from PyQt6.QtCore import QTimer, QSize, Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetricsF, QPolygonF,
    QWheelEvent, QMouseEvent, QPainterPath, QCursor
)
from src.ui.measurement_tool import MeasurementTool2D
from src.ui.earthwork_hatches import (
    draw_hatch_firme, draw_hatch_base, draw_hatch_subbase, draw_hatch_subrasante, draw_hatch_terreno_natural
)

class ElevationView(QWidget):
    """
    Visor interactivo de Elevaciones, Cortes y Niveles de la Nave Industrial.
    Permite paneo completo (arrastre con mouse), zoom libre (rueda o botones +/-),
    centrado automático y selección de vistas (Corte Transversal, Corte Longitudinal, Fachadas).
    """

    def __init__(self, parent=None, fixed_view_mode=None):
        super().__init__(parent)
        self.warehouse = None
        self.fixed_view_mode = fixed_view_mode
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Herramienta de medición interactiva con clic derecho (Dirección Horizontal vs Altura Z)
        self.measurement_tool = MeasurementTool2D(coord_type="XZ")

        # Transformación interactiva (Pan & Zoom)
        self.scale_factor: float = 12.0
        self.pan_offset: QPointF = QPointF(0, 0)
        self.is_panning: bool = False
        self.last_mouse_pos: QPointF = QPointF()
        self.has_initial_fit: bool = False
        self.is_light: bool = True

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        # Barra de herramientas flotante superior
        self._init_toolbar()
        if self.fixed_view_mode is not None:
            self.cb_view.setCurrentIndex(int(self.fixed_view_mode))
            self.toolbar.setVisible(False)

    def _init_toolbar(self):
        self.toolbar = QFrame(self)
        self.toolbar.setStyleSheet("""
            QFrame {
                background-color: rgba(18, 30, 44, 0.95);
                border: 1px solid #254467;
                border-radius: 8px;
            }
        """)
        tb_layout = QHBoxLayout(self.toolbar)
        tb_layout.setContentsMargins(8, 5, 8, 5)
        tb_layout.setSpacing(6)

        btn_style = """
            QPushButton {
                background-color: rgba(37, 68, 103, 0.90);
                color: #BFD1E5;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #E65A28;
                color: #ffffff;
            }
        """

        # Selector de Vista
        lbl_v = QLabel("Vista:", self.toolbar)
        lbl_v.setStyleSheet("color: #BFD1E5; font-size: 11px; font-weight: bold; background: transparent; border: none;")
        tb_layout.addWidget(lbl_v)

        self.cb_view = QComboBox(self.toolbar)
        self.cb_view.addItems([
            "Corte Transversal (Claro / Dos Aguas)",
            "Corte Longitudinal (Crujías / Ejes 1-N)",
            "Fachada Sur (Andenes y Accesos)",
            "Fachada Norte (Ventilación e Ilum.)"
        ])
        self.cb_view.setStyleSheet("""
            QComboBox {
                background-color: #18283A;
                color: #ffffff;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 3px 8px;
                font-size: 11px;
                font-weight: 500;
                min-width: 220px;
            }
            QComboBox QAbstractItemView {
                background-color: #18283A;
                color: #ffffff;
                selection-background-color: #E65A28;
            }
        """)
        self.cb_view.currentIndexChanged.connect(self._on_view_changed)
        tb_layout.addWidget(self.cb_view)

        # Botón Centrar / Ajustar Vista
        self.btn_fit = QPushButton(" Centrar Vista", self.toolbar)
        self.btn_fit.setIcon(get_lucide_icon("focus", "#CBD5E1", 16))
        self.btn_fit.setIconSize(QSize(16, 16))
        self.btn_fit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fit.setStyleSheet(btn_style)
        self.btn_fit.clicked.connect(self.fit_to_view)
        tb_layout.addWidget(self.btn_fit)

        # Botones Zoom
        self.btn_zin = QPushButton(self.toolbar)
        self.btn_zin.setIcon(get_lucide_icon("zoom-in", "#CBD5E1", 16))
        self.btn_zin.setIconSize(QSize(16, 16))
        self.btn_zin.setToolTip("Acercar Zoom")
        self.btn_zin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zin.setStyleSheet(btn_style)
        self.btn_zin.setToolTip("Acercar Zoom")
        self.btn_zin.clicked.connect(lambda: self._zoom(1.25))
        tb_layout.addWidget(self.btn_zin)

        self.btn_zout = QPushButton(self.toolbar)
        self.btn_zout.setIcon(get_lucide_icon("zoom-out", "#CBD5E1", 16))
        self.btn_zout.setIconSize(QSize(16, 16))
        self.btn_zout.setToolTip("Alejar Zoom")
        self.btn_zout.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zout.setStyleSheet(btn_style)
        self.btn_zout.setToolTip("Alejar Zoom")
        self.btn_zout.clicked.connect(lambda: self._zoom(0.80))
        tb_layout.addWidget(self.btn_zout)

    def set_theme(self, theme_name: str):
        """Ajusta colores y tema visual en Elevación / Cortes (light o dark)"""
        self.current_theme = theme_name
        self.is_light = (theme_name == "light")
        self._update_toolbar_style()
        self.update()

    def _update_toolbar_style(self):
        is_light = getattr(self, 'is_light', True)
        if is_light:
            self.toolbar.setStyleSheet("""
                QFrame {
                    background-color: rgba(255, 255, 255, 0.95);
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                }
            """)
            btn_style = """
                QPushButton {
                    background-color: rgba(255, 255, 255, 0.95);
                    color: #1E293B;
                    border: 1px solid #CBD5E1;
                    border-radius: 5px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #F1F5F9;
                    border-color: #E65A28;
                    color: #E65A28;
                }
            """
        else:
            self.toolbar.setStyleSheet("""
                QFrame {
                    background-color: rgba(18, 30, 44, 0.95);
                    border: 1px solid #254467;
                    border-radius: 8px;
                }
            """)
            btn_style = """
                QPushButton {
                    background-color: rgba(37, 68, 103, 0.90);
                    color: #BFD1E5;
                    border: 1px solid #3F6183;
                    border-radius: 5px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #E65A28;
                    border-color: #E65A28;
                    color: #ffffff;
                }
            """
        for btn in (getattr(self, 'btn_fit', None), getattr(self, 'btn_zin', None), getattr(self, 'btn_zout', None)):
            if btn:
                btn.setStyleSheet(btn_style)

    def _draw_cad_grid(self, painter: QPainter):
        is_light = getattr(self, 'is_light', True)
        pen_col = QColor("#E2E8F0") if is_light else QColor("#152230")
        painter.setPen(QPen(pen_col, 1, Qt.PenStyle.SolidLine))
        grid_size = 40
        w = self.width()
        h = self.height()
        for x in range(0, w, grid_size):
            painter.drawLine(x, 0, x, h)
        for y in range(0, h, grid_size):
            painter.drawLine(0, y, w, y)

    def set_warehouse(self, warehouse):
        self.warehouse = warehouse
        if not self.has_initial_fit:
            self.fit_to_view()
        self.update()

    def _on_view_changed(self):
        self.fit_to_view()
        self.update()

    def _zoom(self, factor: float):
        old_scale = self.scale_factor
        self.scale_factor = max(1.5, min(120.0, self.scale_factor * factor))
        center_screen = QPointF(self.width() / 2.0, self.height() / 2.0)
        self.pan_offset = center_screen - (center_screen - self.pan_offset) * (self.scale_factor / old_scale)
        self.update()

    def fit_to_view(self):
        if not self.warehouse:
            return

        view_mode = self.cb_view.currentIndex()
        # 0: Corte Transversal (Y axis), 1: Corte Longitudinal (X axis), 2: Fachada Sur (X axis), 3: Fachada Norte (X axis)
        if view_mode == 0:
            building_w = min(self.warehouse.width_x, self.warehouse.length_y)
        else:
            building_w = max(self.warehouse.width_x, self.warehouse.length_y)

        levels = self.warehouse.calculate_levels()
        min_elev = min(l.elevation for l in levels) - 1.0
        max_elev = max(l.elevation for l in levels) + 1.5
        building_h = max(6.0, max_elev - min_elev)

        # Margen para acomodar burbujas de ejes y etiquetas de niveles a la derecha
        is_embedded = (getattr(self, 'fixed_view_mode', None) is not None)
        margin_w = 240 if is_embedded else 400
        margin_h = 110 if is_embedded else 320

        avail_w = max(80, self.width() - margin_w)
        avail_h = max(60, self.height() - margin_h)

        scale_x = avail_w / max(1.0, building_w)
        scale_y = avail_h / max(1.0, building_h)
        self.scale_factor = min(scale_x, scale_y)

        # Centrar Nave: desplazar verticalmente para que el centro de la nave esté en pantalla
        z_mid = (max_elev + min_elev) / 2.0
        # Desplazamiento horizontal para compensar texto de niveles a la derecha
        x_shift = -80.0 if is_embedded else -120.0
        y_shift = 24.0 if is_embedded else 60.0

        self.pan_offset = QPointF(x_shift, (z_mid * self.scale_factor) + y_shift)
        self.has_initial_fit = True
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.fit_to_view)
        QTimer.singleShot(50, self.fit_to_view)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.toolbar.move(14, 14)
        if not self.has_initial_fit and self.width() > 200:
            self.fit_to_view()

    # ==============================================================
    # INTERACCIÓN CON RATÓN (PANEO Y ZOOM)
    # ==============================================================
    def wheelEvent(self, event: QWheelEvent):
        zoom_in_factor = 1.15
        zoom_out_factor = 1.0 / zoom_in_factor

        old_scale = self.scale_factor
        if event.angleDelta().y() > 0:
            self.scale_factor *= zoom_in_factor
        else:
            self.scale_factor *= zoom_out_factor

        self.scale_factor = max(1.5, min(150.0, self.scale_factor))

        # Zoom centrado en la posición del puntero del ratón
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
        """Genera puntos magnéticos de referencia (Snaps) para Cortes y Elevaciones:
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

        levels = self.warehouse.calculate_levels()
        view_mode = self.cb_view.currentIndex()
        grids_dict = self.warehouse.calculate_grids()

        # Determinar dimensiones y lista de ejes según el tipo de corte o fachada
        if view_mode == 0:
            # 1. Corte Transversal (Dirección Y / Claro / Dos Aguas)
            w = min(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_Y" if self.warehouse.length_y <= self.warehouse.width_x else "Grids_X"
            grids_list = grids_dict.get(grids_key, [])
        elif view_mode == 1:
            # 2. Corte Longitudinal (Dirección X / Bahías)
            w = max(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_X" if self.warehouse.width_x >= self.warehouse.length_y else "Grids_Y"
            grids_list = grids_dict.get(grids_key, [])
        elif view_mode == 2:
            # 3. Fachada Sur
            w = self.warehouse.width_x
            grids_list = grids_dict.get("Grids_X", [])
        else:
            # 4. Fachada Norte
            w = self.warehouse.width_x
            grids_list = grids_dict.get("Grids_X", [])

        half_w = float(w) / 2.0
        eave_h = float(self.warehouse.clear_height)
        parapet_h = eave_h + float(getattr(self.warehouse, 'parapet_height', 1.20))
        slope_m = (float(w) / 2.0) * (float(self.warehouse.slope_percent) / 100.0)
        ridge_h = eave_h + slope_m
        found = float(self.warehouse.get_level_elevation(
            getattr(self.warehouse, 'wall_base_level', 'Nivel Anden'),
            default=getattr(self.warehouse, 'base_level_offset', -1.20)
        ))

        # ==============================================================
        # 1. CHOQUES CON LOS EJES
        # ==============================================================
        col_grids_fg = grids_list[1:-1] if ("tilt" in str(getattr(self.warehouse, 'wall_system', 'tilt')).lower() and len(grids_list) > 2) else grids_list
        for g in col_grids_fg:
            xm = -half_w + float(g.coordinate)
            # A. Choque Eje con N.P.T. 0.00
            add_pt(xm, 0.00, f"Choque Eje {g.name} con NPT 0.00")
            # B. Choque Eje con Nivel Cimentación
            add_pt(xm, found, f"Choque Eje {g.name} con Cimentación")
            # C. Choque Eje con Nivel Alero
            add_pt(xm, eave_h, f"Choque Eje {g.name} con Alero")
            # D. Choque Eje con Cubierta
            if view_mode == 0:
                zg_roof = eave_h + (1.0 - abs(xm) / half_w) * slope_m
                add_pt(xm, zg_roof, f"Choque Eje {g.name} con Cubierta")
                zg_parapet = max(eave_h, zg_roof) + float(getattr(self.warehouse, 'parapet_height', 1.20))
                add_pt(xm, zg_parapet, f"Choque Eje {g.name} con Pretil")
            else:
                add_pt(xm, eave_h, f"Choque Eje {g.name} con Cubierta")
                add_pt(xm, parapet_h, f"Choque Eje {g.name} con Pretil")
            # E. Choque Eje con cada Nivel de la nave
            for lvl in levels:
                elev = float(lvl.elevation)
                if abs(elev) > 0.01 and abs(elev - eave_h) > 0.01 and abs(elev - found) > 0.01:
                    add_pt(xm, elev, f"Choque Eje {g.name} con {lvl.name}")

        # ==============================================================
        # 2. ESQUINAS DEL MODELO
        # ==============================================================
        wall_th = 0.30  # Espesor de muro de concreto exterior
        x_ext_l = -half_w - wall_th
        x_ext_r = half_w + wall_th

        # A. Esquinas Exteriores del Modelo (Paño exterior)
        add_pt(x_ext_l, 0.00, "Esquina Exterior Base Izq NPT")
        add_pt(x_ext_r, 0.00, "Esquina Exterior Base Der NPT")
        add_pt(x_ext_l, found, "Esquina Exterior Cimentación Izq")
        add_pt(x_ext_r, found, "Esquina Exterior Cimentación Der")
        add_pt(x_ext_l, eave_h, "Esquina Exterior Alero Izquierdo")
        add_pt(x_ext_r, eave_h, "Esquina Exterior Alero Derecho")
        add_pt(x_ext_l, parapet_h, "Esquina Exterior Pretil Izquierdo")
        add_pt(x_ext_r, parapet_h, "Esquina Exterior Pretil Derecho")

        # B. Esquinas Interiores del Modelo (Paño interior / eje perimetral)
        add_pt(-half_w, 0.00, "Esquina Interior Base Izq")
        add_pt(half_w, 0.00, "Esquina Interior Base Der")
        add_pt(-half_w, eave_h, "Esquina Interior Alero Izq")
        add_pt(half_w, eave_h, "Esquina Interior Alero Der")

        if view_mode == 0:
            add_pt(0.00, ridge_h, "Vértice Cumbrera")
            add_pt(0.00, ridge_h + float(getattr(self.warehouse, 'parapet_height', 1.20)), "Vértice Pretil Cumbrera")

        # C. Esquinas de Columnas (Cortes 0 y 1 - en Tilt-Up sin columnas en ejes perimetrales)
        if view_mode in (0, 1):
            col_w = 0.50
            is_tu = "tilt" in getattr(self.warehouse, 'wall_system', 'tilt').lower()
            col_grids_snap = grids_list[1:-1] if (is_tu and len(grids_list) > 2) else (grids_list if not is_tu else [])
            for g in col_grids_snap:
                xm = -half_w + float(g.coordinate)
                zg = (eave_h + (1.0 - abs(xm) / half_w) * slope_m) if view_mode == 0 else eave_h
                add_pt(xm - col_w / 2.0, 0.00, f"Esquina Base Columna {g.name}")
                add_pt(xm + col_w / 2.0, 0.00, f"Esquina Base Columna {g.name}")
                add_pt(xm - col_w / 2.0, zg, f"Esquina Capitel Columna {g.name}")
                add_pt(xm + col_w / 2.0, zg, f"Esquina Capitel Columna {g.name}")

        # D. Esquinas de Vanos y Aberturas Visibles en la Vista
        facade_targets = []
        if view_mode == 0:
            facade_targets = ["PONIENTE", "OESTE", "WEST", "1", "W", "ORIENTE", "ESTE", "EAST", "E"]
        elif view_mode == 1:
            facade_targets = ["NORTE", "NORTH", "N", "SUR", "SOUTH", "A", "S"]
        elif view_mode == 2:
            facade_targets = ["SUR", "SOUTH", "A", "S"]
        elif view_mode == 3:
            facade_targets = ["NORTE", "NORTH", "N"]

        perim_walls_snap = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
        for op in getattr(self.warehouse, 'placed_wall_openings', []):
            resolved_pos = (
                self.warehouse.resolve_opening_position(op, perim_walls_snap)
                if hasattr(self.warehouse, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).strip().upper()}
            )
            facade = str(resolved_pos.get("facade") or op.get("facade", "")).strip().upper()
            if any(t in facade for t in facade_targets):
                op_dist = float(resolved_pos.get("dist", op.get("dist", 0.0)))
                x_center = -half_w + op_dist
                wm = float(op.get("width_m", 1.20))
                op_type = str(op.get("opening_type", ""))
                if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                    sill, z_top_op = -0.45, 0.00
                elif op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT"):
                    sill = 0.00
                    z_top_op = float(op.get("height_m", 2.20))
                else:
                    sill = float(op.get("sill_height_m", op.get("sill_m", 0.0)))
                    z_top_op = sill + float(op.get("height_m", 1.20))
                op_name = op.get("name") or op.get("label") or op.get("opening_type", "Vano")
                add_pt(x_center - wm / 2.0, sill, f"Esquina Inf. Izq. {op_name}")
                add_pt(x_center + wm / 2.0, sill, f"Esquina Inf. Der. {op_name}")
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

    # ==============================================================
    # RENDERIZADO Y DIBUJO BIM
    # ==============================================================
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fondo CAD según tema (Light / Dark)
        is_light = getattr(self, 'is_light', True)
        painter.fillRect(self.rect(), QColor("#FFFFFF") if is_light else QColor("#0E1724"))
        if getattr(self, 'show_background_grid', True):
            self._draw_cad_grid(painter)

        if not self.warehouse:
            painter.setPen(QColor("#6990AB"))
            painter.setFont(QFont("Segoe UI", 14))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No hay modelo cargado")
            painter.end()
            return

        # Centro base de coordenadas
        cx = self.width() / 2.0 + self.pan_offset.x()
        cy = self.height() / 2.0 + self.pan_offset.y()
        scale = self.scale_factor

        def to_screen(x_m, z_m):
            return QPointF(cx + x_m * scale, cy - z_m * scale)

        view_mode = self.cb_view.currentIndex()
        levels = self.warehouse.calculate_levels()

        # Si la nave no está modelada aún, mostrar estrictamente los grids (ejes) y niveles por default
        if not getattr(self.warehouse, 'is_modeled', True):
            parapet_z = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=self.warehouse.clear_height + 2.0)
            bot_z = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
            grids_dict = self.warehouse.calculate_grids()
            if view_mode == 0:
                w = min(self.warehouse.width_x, self.warehouse.length_y)
                grids_key = "Grids_Y" if self.warehouse.length_y <= self.warehouse.width_x else "Grids_X"
                grids = grids_dict.get(grids_key, [])
                self._draw_grid_verticals(painter, to_screen, scale, -w/2.0, grids, parapet_z + 1.0, bot_z, total_w=w)
            elif view_mode == 1:
                w = max(self.warehouse.width_x, self.warehouse.length_y)
                grids_key = "Grids_X" if self.warehouse.width_x >= self.warehouse.length_y else "Grids_Y"
                grids = grids_dict.get(grids_key, [])
                self._draw_grid_verticals(painter, to_screen, scale, -w/2.0, grids, parapet_z + 1.0, bot_z, total_w=w)
            else:
                w = self.warehouse.width_x
                self._draw_grid_verticals(painter, to_screen, scale, -w/2.0, self.warehouse.grids_x, parapet_z + 1.0, bot_z, total_w=w)
            self._draw_levels(painter, to_screen, scale, w, levels)
            self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
            painter.end()
            return

        if view_mode == 0:
            # 1. Corte Transversal (Dirección Y / Claro / Dos Aguas)
            w = min(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_Y" if self.warehouse.length_y <= self.warehouse.width_x else "Grids_X"
            self._draw_transverse_section(painter, to_screen, scale, w, grids_key, levels)
        elif view_mode == 1:
            # 2. Corte Longitudinal (Dirección X / Bahías)
            w = max(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_X" if self.warehouse.width_x >= self.warehouse.length_y else "Grids_Y"
            self._draw_longitudinal_section(painter, to_screen, scale, w, grids_key, levels)
        elif view_mode == 2:
            # 3. Fachada Sur (Andenes)
            w = self.warehouse.width_x
            self._draw_south_facade(painter, to_screen, scale, w, levels)
        elif view_mode == 3:
            # 4. Fachada Norte (Ventilación)
            w = self.warehouse.width_x
            self._draw_north_facade(painter, to_screen, scale, w, levels)

        # 5. Medición interactiva de distancias (2 clics derechos)
        self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)

        painter.end()

    def _draw_levels(self, painter: QPainter, to_screen, scale, w, levels):
        """Dibuja líneas y símbolos de nivel al estilo Revit con desfasamiento inteligente (elbow)"""
        painter.save()
        is_sheet = getattr(self, 'is_sheet_mode', False)
        is_light = getattr(self, 'is_light', True)
        pen_w = 0.35 if is_sheet else 1.0
        level_pen = QPen(QColor("#475569") if is_light else QColor("#94A3B8"), pen_w, Qt.PenStyle.DashLine)
        if is_sheet:
            level_pen.setDashPattern([3.175 / 0.35, 1.588 / 0.35])
        else:
            level_pen.setDashPattern([6.0, 3.0])
        level_pen.setCosmetic(True)
        painter.setPen(level_pen)

        ext_left = -w / 2.0 - (2.0 if is_sheet else 4.0)
        ext_right = w / 2.0 + (2.0 if is_sheet else 3.0)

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
            label_text = f"{lvl.name} [{lvl.elevation:+.2f} m]" if is_sheet else f"{lvl.name}  [{lvl.elevation:+.2f} m]"
            badge_w = 95.0 if is_sheet else 220.0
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


    def _draw_earthwork_strata(self, painter: QPainter, to_screen, scale, x_left_m, x_right_m):
        """Dibuja en corte las capas de terracería y firme con sus hatches CAD correspondientes (soporta espesor 0 = omitir capa)"""
        th_firme = getattr(self.warehouse, 'firme_thickness', 0.15)
        th_base = getattr(self.warehouse, 'base_thickness', 0.20)
        th_subbase = getattr(self.warehouse, 'subbase_thickness', 0.20)
        th_subrasante = getattr(self.warehouse, 'subrasante_thickness', 0.30)
        firme_type = getattr(self.warehouse, 'firme_type', 'Concreto')
        is_dark = not getattr(self, "is_light", True)

        z_top = 0.0

        # 1. Firme: solo si tiene espesor > 0
        if th_firme > 0.001:
            z_bot = z_top - th_firme
            p0 = to_screen(x_left_m, z_top)
            p1 = to_screen(x_right_m, z_bot)
            r_firme = QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y())
            draw_hatch_firme(painter, r_firme, firme_type, is_dark)
            z_top = z_bot

        # 2. Base: solo si tiene espesor > 0
        if th_base > 0.001:
            z_bot = z_top - th_base
            p0 = to_screen(x_left_m, z_top)
            p1 = to_screen(x_right_m, z_bot)
            r_base = QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y())
            draw_hatch_base(painter, r_base, is_dark)
            z_top = z_bot

        # 3. Sub-base: solo si tiene espesor > 0
        if th_subbase > 0.001:
            z_bot = z_top - th_subbase
            p0 = to_screen(x_left_m, z_top)
            p1 = to_screen(x_right_m, z_bot)
            r_subbase = QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y())
            draw_hatch_subbase(painter, r_subbase, is_dark)
            z_top = z_bot

        # 4. Sub-rasante: solo si tiene espesor > 0
        if th_subrasante > 0.001:
            z_bot = z_top - th_subrasante
            p0 = to_screen(x_left_m, z_top)
            p1 = to_screen(x_right_m, z_bot)
            r_subrasante = QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y())
            draw_hatch_subrasante(painter, r_subrasante, is_dark)
            z_top = z_bot

        # 5. Terreno Natural: Inmediatamente abajo de la última capa existente
        found = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
        depth_tn = max(0.60, abs(found - z_top) + 0.40 if found < z_top else 0.60)
        z_bot = z_top - depth_tn
        p0 = to_screen(x_left_m, z_top)
        p1 = to_screen(x_right_m, z_bot)
        r_tn = QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y())
        draw_hatch_terreno_natural(painter, r_tn, is_dark)

    def _draw_foundation_element(self, painter: QPainter, to_screen, scale, center_x_m: float, elev_nd: float, depth_h: float, width_b: float, dado_w: float = None, is_sheet: bool = False, is_wall: bool = False):
        """Dibuja en corte técnico o elevación una zapata aislada con dado de concreto o zapata corrida de muro."""
        top_z = elev_nd + depth_h
        bot_z = elev_nd
        
        # 1. Dado / Pedestal de concreto si aplica (desde 0.00 hasta parte superior de zapata)
        if dado_w and dado_w > 0.05 and top_z < -0.05:
            pt_dado_top = to_screen(center_x_m, 0.0)
            pt_dado_bot = to_screen(center_x_m, top_z)
            dw_px = dado_w * scale
            r_dado = QRectF(pt_dado_top.x() - dw_px / 2.0, pt_dado_top.y(), dw_px, pt_dado_bot.y() - pt_dado_top.y())
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            pen_dado = QPen(QColor("#475569"), 0.45 if is_sheet else 1.2)
            if is_sheet: pen_dado.setCosmetic(True)
            painter.setPen(pen_dado)
            painter.drawRect(r_dado)

        # 2. Cuerpo de la Zapata (Aislada o Corrida)
        pt_zap_top = to_screen(center_x_m, top_z)
        pt_zap_bot = to_screen(center_x_m, bot_z)
        bw_px = width_b * scale
        h_px = pt_zap_bot.y() - pt_zap_top.y()
        r_zap = QRectF(pt_zap_top.x() - bw_px / 2.0, pt_zap_top.y(), bw_px, h_px)

        zap_bg = QColor("#C8CDD5") if is_wall else QColor("#94A3B8")
        painter.setBrush(QBrush(zap_bg))
        pen_zap = QPen(QColor("#334155"), 0.5 if is_sheet else 1.4)
        if is_sheet: pen_zap.setCosmetic(True)
        painter.setPen(pen_zap)
        painter.drawRect(r_zap)

        # 3. Achurado estructural de concreto (líneas diagonales a 45°)
        pen_hatch = QPen(QColor("#64748B"), 0.3 if is_sheet else 0.8)
        if is_sheet: pen_hatch.setCosmetic(True)
        painter.setPen(pen_hatch)
        step_px = 2.0 if is_sheet else 8.0
        x_st = r_zap.left() - r_zap.height()
        while x_st < r_zap.right():
            p1 = QPointF(max(r_zap.left(), x_st), r_zap.bottom() if x_st >= r_zap.left() else r_zap.bottom() - (r_zap.left() - x_st))
            p2 = QPointF(min(r_zap.right(), x_st + r_zap.height()), r_zap.top() if x_st + r_zap.height() <= r_zap.right() else r_zap.top() + ((x_st + r_zap.height()) - r_zap.right()))
            if p1.x() <= r_zap.right() and p2.x() >= r_zap.left():
                painter.drawLine(p1, p2)
            x_st += step_px

    def _draw_transverse_section(self, painter: QPainter, to_screen, scale, w, grids_key, levels):
        """Corte transversal con pendiente de cubierta a dos aguas, cercha y columnas"""
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        half_w = w / 2.0
        rise = half_w * (self.warehouse.slope_percent / 100.0)
        ridge = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=(z_altura_libre + struct_depth + rise))
        eaves = ridge - rise
        z_deck_ridge = ridge
        z_deck_eaves = eaves + purlin_h
        ws_low_sec = getattr(self.warehouse, 'wall_system', 'tilt').lower()
        is_tu_sec = "tilt" in ws_low_sec
        is_pc_sec = "precast" in ws_low_sec
        is_lam_sec = not is_tu_sec and not is_pc_sec
        off_in_sec = 0.0 if is_tu_sec else float(getattr(self.warehouse, 'front_grid_offset', 0.3048 if is_lam_sec else 0.4572) or 0.0)

        deck_th_m = 0.05
        wall_th_m = 0.20 if is_lam_sec else 0.30
        wall_th = wall_th_m * scale
        x_wl_in = -half_w - off_in_sec
        x_wl_out = x_wl_in - wall_th_m
        x_wr_in = half_w + off_in_sec
        x_wr_out = x_wr_in + wall_th_m
        slope_drop = (off_in_sec + wall_th_m) * (self.warehouse.slope_percent / 100.0)
        parapet = max(eaves, ridge) + self.warehouse.parapet_height
        found = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)

        is_sheet = getattr(self, 'is_sheet_mode', False)
        pw_main = 0.45 if is_sheet else 1.2
        pw_sub = 0.30 if is_sheet else 0.8

        # 1. Terreno natural / Cimentación
        ext_grnd = 2.0 if is_sheet else 8.0
        p_grnd_l = to_screen(x_wl_out - ext_grnd, found)
        p_grnd_r = to_screen(x_wr_out + ext_grnd, found)
        pen_grnd = QPen(QColor("#3F6183"), 0.5 if is_sheet else 1.5, Qt.PenStyle.DashLine)
        if is_sheet: pen_grnd.setCosmetic(True)
        painter.setPen(pen_grnd)
        painter.drawLine(p_grnd_l, p_grnd_r)

        # -------------------------------------------------------------
        # PROFUNDIDAD DE CAMPO (DEPTH CUEING): Elementos en vista hacia el fondo
        # -------------------------------------------------------------
        z_truss_eaves = eaves
        z_truss_ridge = ridge - purlin_h

        def get_truss_top_z_bg(x_val):
            dist = abs(x_val)
            return z_truss_ridge - (dist / half_w) * (z_truss_ridge - z_truss_eaves)

        grids_dict = self.warehouse.calculate_grids()
        grids_x_all = grids_dict.get("Grids_X", [])
        grids_y_all = grids_dict.get("Grids_Y", [])

        # A) Muro de Fondo en vista (Fachada Transversal Oriente/Poniente al fondo de la nave con Pretil Escalonado y Juntas)
        parapet_h_sec = float(getattr(self.warehouse, 'parapet_height', 0.6096) or 0.6096)
        current_grids_sec = grids_dict.get(grids_key, [])
        pieces_bg = max(1, getattr(self.warehouse, 'walls_per_bay', 2))

        # Construir intervalos horizontales y cota escalonada de cada panel de fondo
        bg_panel_intervals = []
        for gy_idx in range(len(current_grids_sec) - 1):
            y0_c = current_grids_sec[gy_idx].coordinate
            y1_c = current_grids_sec[gy_idx + 1].coordinate
            step_c = (y1_c - y0_c) / float(pieces_bg)
            for p_sub in range(pieces_bg):
                p_ya = y0_c + p_sub * step_c
                p_yb = y0_c + (p_sub + 1) * step_c
                x_scr_a = -half_w + p_ya
                x_scr_b = -half_w + p_yb
                # Punto más cercano a la cumbrera (X = 0)
                x_crit = min(abs(x_scr_a), abs(x_scr_b))
                z_roof_crit = ridge - (x_crit / half_w) * rise
                # Pretil escalonado: la parte más cercana al roof respeta exactamente parapet_height
                z_p_top = z_roof_crit + parapet_h_sec
                bg_panel_intervals.append((x_scr_a, x_scr_b, z_p_top))

        # Polígono general del muro de fondo con silueta escalonada
        pts_bg_wall = [to_screen(x_wl_in, 0.0)]
        for x_a, x_b, z_top in bg_panel_intervals:
            pts_bg_wall.append(to_screen(x_a, z_top))
            pts_bg_wall.append(to_screen(x_b, z_top))
        pts_bg_wall.append(to_screen(x_wr_in, 0.0))

        poly_bg_wall = QPolygonF(pts_bg_wall)
        painter.setBrush(QBrush(QColor("#F1F5F9") if getattr(self, 'is_light', True) else QColor("#18283A")))
        pen_bg_wall = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#475569"), 0.45 if is_sheet else 1.2)
        if is_sheet: pen_bg_wall.setCosmetic(True)
        painter.setPen(pen_bg_wall)
        painter.drawPolygon(poly_bg_wall)

        # Líneas de remate de pretil escalonado superior (remarcadas)
        pen_bg_pretil = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#64748B"), 0.50 if is_sheet else 1.3)
        if is_sheet: pen_bg_pretil.setCosmetic(True)
        painter.setPen(pen_bg_pretil)
        for i_p, (x_a, x_b, z_top) in enumerate(bg_panel_intervals):
            # Línea horizontal del panel
            painter.drawLine(to_screen(x_a, z_top), to_screen(x_b, z_top))
            # Quiebre vertical entre escalones
            if i_p < len(bg_panel_intervals) - 1:
                z_next_top = bg_panel_intervals[i_p + 1][2]
                if abs(z_next_top - z_top) > 0.001:
                    painter.drawLine(to_screen(x_b, z_top), to_screen(x_b, z_next_top))

        # Despiece vertical real de paneles en el muro de fondo (juntas verticales remarcadas)
        pen_bg_joint = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#64748B"), 0.45 if is_sheet else 1.2)
        if is_sheet: pen_bg_joint.setCosmetic(True)
        painter.setPen(pen_bg_joint)

        for i_p in range(len(bg_panel_intervals) - 1):
            x_j = bg_panel_intervals[i_p][1]
            z_j = min(bg_panel_intervals[i_p][2], bg_panel_intervals[i_p + 1][2])
            painter.drawLine(to_screen(x_j, z_j), to_screen(x_j, 0.0))

        # B) Columnas y Marcos Interiores en profundidad (Depth Cueing según distancia)
        other_grids = grids_x_all if grids_key == "Grids_Y" else grids_y_all
        current_grids = grids_dict.get(grids_key, [])
        is_tu = "tilt" in getattr(self.warehouse, 'wall_system', 'tilt').lower()
        col_grids_trans = current_grids[1:-1] if (is_tu and len(current_grids) > 2) else (current_grids if not is_tu else [])

        if len(other_grids) > 1 and len(col_grids_trans) > 0:
            total_bays = max(1, len(other_grids) - 1)
            # Dibujar marcos de fondo en orden inverso (del más lejano al más cercano)
            for bay_step in range(min(total_bays, 5), 0, -1):
                factor = bay_step / float(min(total_bays, 5))
                if is_sheet:
                    # Degradado claro: desde gris visible #64748B (cercano) hasta #CBD5E1 (lejano)
                    val = int(100 + factor * (205 - 100))
                    col_gray = QColor(val, val, val)
                    pen_cue = QPen(col_gray, max(0.30, 0.65 - factor * 0.30))
                else:
                    val = int(90 - factor * 45)
                    col_gray = QColor(val, val + 10, val + 20)
                    pen_cue = QPen(col_gray, max(0.8, 1.8 - factor * 0.8))
                pen_cue.setCosmetic(True)
                painter.setPen(pen_cue)
                painter.setBrush(QBrush(col_gray))

                col_w_depth = max(1.2 if is_sheet else 3.5, (0.50 - factor * 0.15) * scale)
                for g_col in col_grids_trans:
                    xg_d = -half_w + g_col.coordinate
                    zg_d = get_truss_top_z_bg(xg_d)
                    pt_top_d = to_screen(xg_d, zg_d)
                    pt_bot_d = to_screen(xg_d, 0.0)
                    r_depth_col = QRectF(pt_top_d.x() - col_w_depth / 2.0, pt_top_d.y(), col_w_depth, pt_bot_d.y() - pt_top_d.y())
                    painter.drawRect(r_depth_col)

                # Cuerda inferior y superior del marco en profundidad
                p_mc_bl = to_screen(x_wl_in, z_altura_libre)
                p_mc_br = to_screen(x_wr_in, z_altura_libre)
                painter.drawLine(p_mc_bl, p_mc_br)
                p_mc_tl = to_screen(x_wl_in, eaves)
                p_mc_tr = to_screen(x_wr_in, eaves)
                p_mc_tm = to_screen(0.0, ridge - purlin_h)
                painter.drawLine(p_mc_tl, p_mc_tm)
                painter.drawLine(p_mc_tm, p_mc_tr)

        # Capas de Firme y Terracerías (NPT Z=0 hacia abajo, hasta el paño interior del muro con desfase)
        self._draw_earthwork_strata(painter, to_screen, scale, x_wl_in, x_wr_in)

        # 2. Muros Perimetrales en Fachadas Sur y Norte (respetando Desfase Ejes Perimetrales)
        p_wl_top_in = to_screen(x_wl_in, z_deck_eaves - off_in_sec * (self.warehouse.slope_percent / 100.0))
        p_wl_top_out = to_screen(x_wl_out, z_deck_eaves - slope_drop)
        p_wl_bot_out = to_screen(x_wl_out, found)
        p_wl_bot_in = to_screen(x_wl_in, found)

        p_wr_top_in = to_screen(x_wr_in, z_deck_eaves - off_in_sec * (self.warehouse.slope_percent / 100.0))
        p_wr_top_out = to_screen(x_wr_out, z_deck_eaves - slope_drop)
        p_wr_bot_out = to_screen(x_wr_out, found)
        p_wr_bot_in = to_screen(x_wr_in, found)

        if is_lam_sec:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            lam_th_m = 0.08
            if not is_panel_sub:
                # Sistema Lámina: Muro de Block inferior (con murete de desplante si found < 0) + Lámina superior desde blk_h
                blk_h = min(z_deck_eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                z_blk_base = 0.0 if (found < -0.02 and blk_h > 0.05) else found
                if found < z_blk_base - 0.02:
                    # Murete de cimentación / andén bajo NPT 0.00
                    painter.setBrush(QBrush(QColor("#94A3B8")))
                    pen_m = QPen(QColor("#475569"), pw_main)
                    if is_sheet: pen_m.setCosmetic(True)
                    painter.setPen(pen_m)
                    p_fl_top_in = to_screen(x_wl_in, z_blk_base)
                    p_fl_top_out = to_screen(x_wl_out, z_blk_base)
                    painter.drawPolygon(QPolygonF([p_fl_top_in, p_fl_top_out, p_wl_bot_out, p_wl_bot_in]))
                    p_fr_top_in = to_screen(x_wr_in, z_blk_base)
                    p_fr_top_out = to_screen(x_wr_out, z_blk_base)
                    painter.drawPolygon(QPolygonF([p_fr_top_in, p_fr_top_out, p_wr_bot_out, p_wr_bot_in]))

                p_bl_bot_in = to_screen(x_wl_in, z_blk_base)
                p_bl_bot_out = to_screen(x_wl_out, z_blk_base)
                p_bl_top_in = to_screen(x_wl_in, blk_h)
                p_bl_top_out = to_screen(x_wl_out, blk_h)

                p_br_bot_in = to_screen(x_wr_in, z_blk_base)
                p_br_bot_out = to_screen(x_wr_out, z_blk_base)
                p_br_top_in = to_screen(x_wr_in, blk_h)
                p_br_top_out = to_screen(x_wr_out, blk_h)

                painter.setBrush(QBrush(QColor("#BCC5D1")))
                pen_blk = QPen(QColor("#475569"), pw_main)
                if is_sheet: pen_blk.setCosmetic(True)
                painter.setPen(pen_blk)
                painter.drawPolygon(QPolygonF([p_bl_top_in, p_bl_top_out, p_bl_bot_out, p_bl_bot_in]))
                painter.drawPolygon(QPolygonF([p_br_top_in, p_br_top_out, p_br_bot_out, p_br_bot_in]))

                # Hiladas de block
                pen_hil = QPen(QColor("#64748B"), pw_sub)
                if is_sheet: pen_hil.setCosmetic(True)
                painter.setPen(pen_hil)
                z_cur = z_blk_base + 0.20
                while z_cur < blk_h - 0.05:
                    painter.drawLine(to_screen(x_wl_out, z_cur), to_screen(x_wl_in, z_cur))
                    painter.drawLine(to_screen(x_wr_in, z_cur), to_screen(x_wr_out, z_cur))
                    z_cur += 0.20

                # Dala de cerramiento en la parte superior del muro de block
                d_cap_h = min(0.15, max(0.05, blk_h * 0.25))
                painter.setBrush(QBrush(QColor("#64748B")))
                pen_cap = QPen(QColor("#334155"), pw_main)
                if is_sheet: pen_cap.setCosmetic(True)
                painter.setPen(pen_cap)
                p_dl_bot = to_screen(x_wl_out, blk_h - d_cap_h)
                painter.drawRect(QRectF(p_bl_top_out.x(), p_bl_top_out.y(), wall_th, p_dl_bot.y() - p_bl_top_out.y()))
                p_dr_bot = to_screen(x_wr_in, blk_h - d_cap_h)
                painter.drawRect(QRectF(p_br_top_in.x(), p_br_top_in.y(), wall_th, p_dr_bot.y() - p_br_top_in.y()))
                lower_h = blk_h
            else:
                # Sistema Panel: Dala de Desplante de concreto en la base + Panel superior
                dala_h = float(getattr(self.warehouse, 'dala_height', 0.30))
                lower_h = max(found + 0.10, found + dala_h)
                painter.setBrush(QBrush(QColor("#94A3B8")))
                pen_dala = QPen(QColor("#334155"), pw_main)
                if is_sheet: pen_dala.setCosmetic(True)
                painter.setPen(pen_dala)
                p_dl_top = to_screen(x_wl_out, lower_h)
                painter.drawRect(QRectF(p_dl_top.x(), p_dl_top.y(), wall_th, p_wl_bot_out.y() - p_dl_top.y()))
                p_dr_top = to_screen(x_wr_in, lower_h)
                painter.drawRect(QRectF(p_dr_top.x(), p_dr_top.y(), wall_th, p_wr_bot_out.y() - p_dr_top.y()))

            # Parte Superior: Lámina / Panel que arranca EXCLUSIVAMENTE a partir de la parte superior del muro de block / dala (lower_h)
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            pen_up = QPen(QColor("#334155"), pw_main)
            if is_sheet: pen_up.setCosmetic(True)
            painter.setPen(pen_up)
            p_ll_bot_in = to_screen(x_wl_out + lam_th_m, lower_h)
            p_ll_bot_out = to_screen(x_wl_out, lower_h)
            p_ll_top_in = to_screen(x_wl_out + lam_th_m, z_deck_eaves - slope_drop)
            painter.drawPolygon(QPolygonF([p_ll_top_in, p_wl_top_out, p_ll_bot_out, p_ll_bot_in]))

            p_lr_bot_in = to_screen(x_wr_out - lam_th_m, lower_h)
            p_lr_bot_out = to_screen(x_wr_out, lower_h)
            p_lr_top_in = to_screen(x_wr_out - lam_th_m, z_deck_eaves - slope_drop)
            painter.drawPolygon(QPolygonF([p_lr_top_in, p_wr_top_out, p_lr_bot_out, p_lr_bot_in]))
        else:
            wall_color = QColor("#D4D8DD")  # Concreto gris claro
            painter.setBrush(QBrush(wall_color))
            pen_wall = QPen(QColor("#708090"), pw_main)
            if is_sheet: pen_wall.setCosmetic(True)
            painter.setPen(pen_wall)

            # Muro izquierdo (Fachada Sur / Eje A) -> remata con la cubierta
            poly_wall_l = QPolygonF([p_wl_top_in, p_wl_top_out, p_wl_bot_out, p_wl_bot_in])
            painter.drawPolygon(poly_wall_l)

            # Muro derecho (Fachada Norte / Eje E) -> remata con la cubierta
            poly_wall_r = QPolygonF([p_wr_top_in, p_wr_top_out, p_wr_bot_out, p_wr_bot_in])
            painter.drawPolygon(poly_wall_r)

        # Cimentación corrida bajo muros perimetrales en Fachadas Sur y Norte
        if getattr(self.warehouse, 'wall_foundation_modeled', False):
            fw = float(getattr(self.warehouse, 'wall_foundation_width', 1.20))
            fdepth = float(getattr(self.warehouse, 'wall_foundation_depth', 0.40))
            felev = float(getattr(self.warehouse, 'wall_foundation_elevation', -1.20))
            self._draw_foundation_element(painter, to_screen, scale, (x_wl_in + x_wl_out) / 2.0, felev, fdepth, fw, is_sheet=is_sheet, is_wall=True)
            self._draw_foundation_element(painter, to_screen, scale, (x_wr_in + x_wr_out) / 2.0, felev, fdepth, fw, is_sheet=is_sheet, is_wall=True)

        # Juntas horizontales en corte de muros si es Precast y splits_wall está activo
        if is_pc_sec:
            pen_hj = QPen(QColor("#506070"), 0.5 if is_sheet else 1.5)
            if is_sheet: pen_hj.setCosmetic(True)
            painter.setPen(pen_hj)
            for lvl in levels:
                if getattr(lvl, 'splits_wall', False) and 0.1 < lvl.elevation < z_deck_eaves - 0.1:
                    pt_l = to_screen(x_wl_in, lvl.elevation)
                    painter.drawLine(QPointF(pt_l.x() - wall_th, pt_l.y()), QPointF(pt_l.x(), pt_l.y()))
                    pt_r = to_screen(x_wr_in, lvl.elevation)
                    painter.drawLine(QPointF(pt_r.x(), pt_r.y()), QPointF(pt_r.x() + wall_th, pt_r.y()))

        # Canalones Pluviales (Gutters) en aleros Sur y Norte
        gut_w = 0.40 * scale
        gut_h = 0.35 * scale
        painter.setBrush(QBrush(QColor("#254467")))
        pen_gut_sec = QPen(QColor("#6990AB"), pw_sub)
        if is_sheet: pen_gut_sec.setCosmetic(True)
        painter.setPen(pen_gut_sec)
        painter.drawRect(QRectF(p_wl_top_out.x() - gut_w, p_wl_top_out.y(), gut_w, gut_h))
        painter.drawRect(QRectF(p_wr_top_out.x(), p_wr_top_out.y(), gut_w, gut_h))

        # Remate de Alero / Botaguas metálico (flashing) sellando muro, cubierta y canalón
        flashing_pen = QPen(QColor("#60A5FA"), pw_main)
        if is_sheet: flashing_pen.setCosmetic(True)
        painter.setPen(flashing_pen)
        painter.setBrush(QBrush(QColor("#1D3B5C")))
        fl_w = 0.10 * scale
        fl_h = 0.08 * scale
        painter.drawRect(QRectF(p_wl_top_out.x() - fl_w / 2.0, p_wl_top_out.y() - fl_h / 2.0, fl_w, fl_h))
        painter.drawRect(QRectF(p_wr_top_out.x() - fl_w / 2.0, p_wr_top_out.y() - fl_h / 2.0, fl_w, fl_h))

        if not is_lam_sec:
            # Bajadas Pluviales (BAP) pegadas a la cara exterior de los muros de fachada (solo en concreto continuo)
            bap_sec_w = 0.18 * scale
            p_bap_bot_l = to_screen(x_wl_out, 0.0)
            p_bap_bot_r = to_screen(x_wr_out, 0.0)
            painter.setBrush(QBrush(QColor("#6990AB")))
            pen_bap_sec = QPen(QColor("#BFD1E5"), pw_sub)
            if is_sheet: pen_bap_sec.setCosmetic(True)
            painter.setPen(pen_bap_sec)
            painter.drawRect(QRectF(p_wl_top_out.x() - bap_sec_w, p_wl_top_out.y() + gut_h, bap_sec_w, p_bap_bot_l.y() - p_wl_top_out.y() - gut_h))
            painter.drawRect(QRectF(p_wr_top_out.x(), p_wr_top_out.y() + gut_h, bap_sec_w, p_bap_bot_r.y() - p_wr_top_out.y() - gut_h))

        # 3. Vanos en elevación de muro de fondo (Fachadas Transversales Poniente / Oriente)
        self._draw_section_openings(painter, to_screen, scale, half_w, ("PONIENTE", "ORIENTE"))

        # 4. ESTRUCTURA DE CUBIERTA Y PERFILES REALISTAS (SEGÚN SISTEMA Y CATÁLOGO SELECCIONADO)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        is_truss = "armadura" in sys_name.lower()
        is_joist = "joist" in sys_name.lower()
        is_polin = "polin" in sys_name.lower() or "polín" in sys_name.lower()

        main_d = getattr(self.warehouse, 'main_beam_depth', 1.20)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        struct_depth = main_d if is_truss else sec_d
        joist_sp = max(1.0, getattr(self.warehouse, 'joist_spacing', 1.50))

        # Colores y plumas estructurales profesionales de acero arquitectónico
        steel_fill = QColor("#1E293B")       # Acero estructural oscuro
        steel_border = QColor("#94A3B8")     # Borde plateado nítido
        steel_pen = QPen(steel_border, 0.45 if is_sheet else 1.3)
        if is_sheet: steel_pen.setCosmetic(True)
        gusset_fill = QColor("#334155")      # Placas de conexión / cartelas
        purlin_col = QColor("#0F172A")       # Perfiles secundarios
        purlin_pen = QPen(QColor("#38BDF8"), 0.4 if is_sheet else 1.2)  # Perfil C cian metálico
        if is_sheet: purlin_pen.setCosmetic(True)
        roof_sheet_fill = QColor("#1D3B5C")  # Lámina engargolada KR-18
        roof_sheet_pen = QPen(QColor("#60A5FA"), 0.45 if is_sheet else 1.3)
        if is_sheet: roof_sheet_pen.setCosmetic(True)

        chord_th = 0.12  # Espesor real de cuerdas estructurales (12 cm)
        x_left = -half_w
        x_right = half_w

        # Alturas de la armadura / estructura principal
        z_truss_eaves = eaves
        purlin_h = min(0.30, max(0.15, sec_d))
        z_truss_ridge = ridge - purlin_h

        def get_truss_top_z(x_val):
            dist = abs(x_val)
            return z_truss_ridge - (dist / half_w) * (z_truss_ridge - z_truss_eaves)

        def get_deck_top_z(x_val):
            dist = abs(x_val)
            return z_deck_ridge - (dist / half_w) * (z_deck_ridge - z_deck_eaves)

        # -------------------------------------------------------------
        # A) MARCO PRINCIPAL (ARMADURA O VIGA IPR)
        # -------------------------------------------------------------
        if is_truss:
            # 1. Cuerda Inferior Horizontal a paño exacto de ALTURA LIBRE
            p_bot_bl = to_screen(x_left, z_altura_libre)
            p_bot_br = to_screen(x_right, z_altura_libre)
            p_bot_tr = to_screen(x_right, z_altura_libre + chord_th)
            p_bot_tl = to_screen(x_left, z_altura_libre + chord_th)

            poly_bottom_chord = QPolygonF([p_bot_bl, p_bot_br, p_bot_tr, p_bot_tl])
            painter.setBrush(QBrush(steel_fill))
            painter.setPen(steel_pen)
            painter.drawPolygon(poly_bottom_chord)

            # 2. Cuerda Superior Inclinada a Dos Aguas
            # Faldón izquierdo
            p_top_l0 = to_screen(x_left, z_truss_eaves)
            p_top_l1 = to_screen(0.0, z_truss_ridge)
            p_top_l1_in = to_screen(0.0, z_truss_ridge - chord_th)
            p_top_l0_in = to_screen(x_left, z_truss_eaves - chord_th)
            poly_top_l = QPolygonF([p_top_l0, p_top_l1, p_top_l1_in, p_top_l0_in])

            # Faldón derecho
            p_top_r0 = to_screen(0.0, z_truss_ridge)
            p_top_r1 = to_screen(x_right, z_truss_eaves)
            p_top_r1_in = to_screen(x_right, z_truss_eaves - chord_th)
            p_top_r0_in = to_screen(0.0, z_truss_ridge - chord_th)
            poly_top_r = QPolygonF([p_top_r0, p_top_r1, p_top_r1_in, p_top_r0_in])

            painter.drawPolygon(poly_top_l)
            painter.drawPolygon(poly_top_r)

            # 3. Montantes Verticales y Diagonales con Espesor Real de Acero
            z_bot_inner = z_altura_libre + chord_th
            n_panels_half = max(5, int(round(half_w / 2.50)))
            dx_panel = half_w / n_panels_half

            panel_x = [i * dx_panel for i in range(-n_panels_half, n_panels_half + 1)]

            # Diagonales de celosía tipo Warren alternada con grosor real
            pen_diag = QPen(steel_border, 0.55 if is_sheet else 2.0)
            if is_sheet: pen_diag.setCosmetic(True)
            painter.setPen(pen_diag)
            for k in range(len(panel_x) - 1):
                x0 = panel_x[k]
                x1 = panel_x[k + 1]
                zt0 = get_truss_top_z(x0) - chord_th
                zt1 = get_truss_top_z(x1) - chord_th

                if k % 2 == 0:
                    p_d0 = to_screen(x0, z_bot_inner)
                    p_d1 = to_screen(x1, zt1)
                else:
                    p_d0 = to_screen(x0, zt0)
                    p_d1 = to_screen(x1, z_bot_inner)

                painter.drawLine(p_d0, p_d1)

            # Montantes verticales con cartelas en nodos
            for xp in panel_x:
                zt = get_truss_top_z(xp) - chord_th
                if zt > z_bot_inner + 0.12:
                    pt_b = to_screen(xp, z_bot_inner)
                    pt_t = to_screen(xp, zt)
                    pen_vert = QPen(steel_border, 0.6 if is_sheet else 2.2)
                    if is_sheet: pen_vert.setCosmetic(True)
                    painter.setPen(pen_vert)
                    painter.drawLine(pt_b, pt_t)

                    # Cartela metálica de unión en la cuerda inferior
                    pt_cart = to_screen(xp, z_bot_inner)
                    r_c = (0.18 * scale) if is_sheet else 3.5
                    painter.setBrush(QBrush(gusset_fill))
                    pen_cart = QPen(steel_border, 0.3 if is_sheet else 0.8)
                    if is_sheet: pen_cart.setCosmetic(True)
                    painter.setPen(pen_cart)
                    painter.drawRect(QRectF(pt_cart.x() - r_c, pt_cart.y() - r_c * 1.2, r_c * 2, r_c * 1.2))

        else:
            # Viga IPR continua con alma y patines
            flange_th = 0.035
            p_web_l = [
                to_screen(x_left, z_altura_libre),
                to_screen(0.0, z_altura_libre),
                to_screen(0.0, get_truss_top_z(0.0)),
                to_screen(x_left, get_truss_top_z(x_left))
            ]
            p_web_r = [
                to_screen(0.0, z_altura_libre),
                to_screen(x_right, z_altura_libre),
                to_screen(x_right, get_truss_top_z(x_right)),
                to_screen(0.0, get_truss_top_z(0.0))
            ]
            painter.setBrush(QBrush(steel_fill))
            painter.setPen(steel_pen)
            painter.drawPolygon(QPolygonF(p_web_l))
            painter.drawPolygon(QPolygonF(p_web_r))

            # Rigidizadores verticales en el alma de viga IPR cada 3 metros
            stiff_spacing = 3.0
            n_stiff = int(w / stiff_spacing)
            pen_stiff = QPen(steel_border, 0.5 if is_sheet else 1.8)
            if is_sheet: pen_stiff.setCosmetic(True)
            painter.setPen(pen_stiff)
            for s_idx in range(1, n_stiff):
                xs = x_left + s_idx * stiff_spacing
                painter.drawLine(to_screen(xs, z_altura_libre), to_screen(xs, get_truss_top_z(xs)))

        # -------------------------------------------------------------
        # B) COLUMNAS EN EJES INTERIORES
        # Constructivamente: llegan hasta abajo de la cubierta y soportan la estructura
        # -------------------------------------------------------------
        grids_dict = self.warehouse.calculate_grids()
        grids_list = grids_dict.get(grids_key, [])
        is_tu = "tilt" in getattr(self.warehouse, 'wall_system', 'tilt').lower()
        col_grids_trans = grids_list[1:-1] if (is_tu and len(grids_list) > 2) else (grids_list if not is_tu else [])

        col_w_m = 0.50
        col_w = max(1.0 if is_sheet else 4.5, col_w_m * scale)
        cap_th_m = 0.04

        for g in col_grids_trans:
            # Centrado respecto a eje
            xg = -half_w + g.coordinate
            # Altura constructiva: la columna sube hasta abajo de la cubierta en esta coordenada X
            zg = get_truss_top_z(xg)
            pt_top = to_screen(xg, zg)
            pt_bot = to_screen(xg, 0.0)

            # 1. Cuerpo principal continuo de la columna
            r_col = QRectF(pt_top.x() - col_w / 2.0, pt_top.y(), col_w, pt_bot.y() - pt_top.y())
            painter.setBrush(QBrush(QColor("#10b981")))
            pen_col = QPen(QColor("#059669"), 0.45 if is_sheet else 1.3)
            if is_sheet: pen_col.setCosmetic(True)
            painter.setPen(pen_col)
            painter.drawRect(r_col)

            # Detalle de patines de columna si es de acero IPR
            prim_spec = str(getattr(self.warehouse, 'selected_primary_col', ''))
            if "ipr" in prim_spec.lower():
                tf_px = max(0.35 if is_sheet else 2.0, col_w * 0.16)
                pen_ipr = QPen(QColor("#047857"), 0.35 if is_sheet else 1.0)
                if is_sheet: pen_ipr.setCosmetic(True)
                painter.setPen(pen_ipr)
                painter.drawLine(QPointF(r_col.left() + tf_px, r_col.top()), QPointF(r_col.left() + tf_px, r_col.bottom()))
                painter.drawLine(QPointF(r_col.right() - tf_px, r_col.top()), QPointF(r_col.right() - tf_px, r_col.bottom()))

            # 2. Placa capitel de remate superior (soporte de cubierta/armadura en zg)
            p_cap = to_screen(xg, zg)
            cap_w_px = col_w + max(0.4 if is_sheet else 2.5, 0.15 * scale)
            cap_h_px = max(0.35 if is_sheet else 3.0, cap_th_m * scale)
            painter.setBrush(QBrush(QColor("#475569")))
            pen_cp = QPen(QColor("#CBD5E1"), 0.3 if is_sheet else 0.8)
            if is_sheet: pen_cp.setCosmetic(True)
            painter.setPen(pen_cp)
            painter.drawRect(QRectF(p_cap.x() - cap_w_px / 2.0, p_cap.y(), cap_w_px, cap_h_px))

            # 3. Cartelas laterales de conexión donde la cuerda inferior se une a la columna en ALTURA LIBRE
            p_bchord = to_screen(xg, z_altura_libre)
            cart_w = max(0.4 if is_sheet else 3.5, 0.12 * scale)
            cart_h = max(0.5 if is_sheet else 4.5, 0.16 * scale)
            painter.setBrush(QBrush(gusset_fill))
            pen_crt = QPen(steel_border, 0.3 if is_sheet else 0.8)
            if is_sheet: pen_crt.setCosmetic(True)
            painter.setPen(pen_crt)
            painter.drawRect(QRectF(r_col.left() - cart_w, p_bchord.y() - cart_h, cart_w, cart_h))
            painter.drawRect(QRectF(r_col.right(), p_bchord.y() - cart_h, cart_w, cart_h))

            # 4. Cimentación de Columna en corte transversal (Zapata aislada y Dado de concreto)
            foundations_map = getattr(self.warehouse, 'column_foundations', {})
            fdn_cfg = None
            for cid_k, cfg_k in foundations_map.items():
                if g.name in cid_k:
                    fdn_cfg = cfg_k
                    break

            if fdn_cfg:
                bw = float(fdn_cfg.get("width_b", fdn_cfg.get("width", 2.50)))
                depth = float(fdn_cfg.get("depth_h", fdn_cfg.get("depth", 0.60)))
                elev = float(fdn_cfg.get("elevation", -1.50))
                dw = float(fdn_cfg.get("pedestal_width", 0.60)) if fdn_cfg.get("has_pedestal", True) else None
                self._draw_foundation_element(painter, to_screen, scale, xg, elev, depth, bw, dado_w=dw, is_sheet=is_sheet, is_wall=False)

        # B.2) Columnas Secundarias / Intermedias Perimetrales (Precast y Lámina/Panel)
        if not is_tu and len(grids_list) >= 2:
            sec_w = max(0.7 if is_sheet else 3.5, 0.32 * scale)
            painter.setBrush(QBrush(QColor("#6990AB")))
            pen_sc = QPen(QColor("#3F6183"), 0.4 if is_sheet else 1.0)
            if is_sheet: pen_sc.setCosmetic(True)
            painter.setPen(pen_sc)
            max_span_t = max(1.0, float(getattr(self.warehouse, 'max_secondary_col_span', 6.00) or 6.00))
            for idx_g in range(len(grids_list) - 1):
                c0 = float(grids_list[idx_g].coordinate)
                c1 = float(grids_list[idx_g + 1].coordinate)
                span_g = c1 - c0
                if is_lam_sec:
                    n_sub = int(math.ceil((span_g - 1e-3) / max_span_t)) if span_g > max_span_t + 1e-3 else 1
                else:
                    n_sub = max(1, int(getattr(self.warehouse, 'walls_per_bay', 2)))
                for s_idx in range(1, n_sub):
                    x_sec = -half_w + c0 + s_idx * (span_g / float(n_sub))
                    z_sec = get_truss_top_z(x_sec)
                    pt_st = to_screen(x_sec, z_sec)
                    pt_sb = to_screen(x_sec, 0.0)
                    painter.drawRect(QRectF(pt_st.x() - sec_w / 2.0, pt_st.y(), sec_w, pt_sb.y() - pt_st.y()))

        # -------------------------------------------------------------
        # C) ESTRUCTURA SECUNDARIA (PERFILES CANAL C O ZAPATAS DE JOIST)
        # Apoyada sobre la estructura principal y remates de columna
        # -------------------------------------------------------------
        n_sec = max(4, int(w / joist_sp))
        sec_dx = w / n_sec
        purlin_w_px = max(0.5 if is_sheet else 4.0, 0.12 * scale)
        purlin_h_px = max(0.75 if is_sheet else 7.0, purlin_h * scale)

        for s_i in range(n_sec + 1):
            x_p = x_left + s_i * sec_dx
            z_sup = get_truss_top_z(x_p)
            p_pur_top = to_screen(x_p, z_sup + purlin_h)

            if is_polin:
                # Perfil C laminado en frío ([) con labio rigidizador
                painter.setPen(purlin_pen)
                painter.setBrush(QBrush(purlin_col))
                rect_c = QRectF(p_pur_top.x() - purlin_w_px / 2.0, p_pur_top.y(), purlin_w_px, purlin_h_px)
                painter.drawRect(rect_c)
                pen_lip = QPen(QColor("#94A3B8"), 0.3 if is_sheet else 1.0)
                if is_sheet: pen_lip.setCosmetic(True)
                painter.setPen(pen_lip)
                lip_off = 0.3 if is_sheet else 2.0
                painter.drawLine(QPointF(rect_c.left() + purlin_w_px * 0.7, rect_c.top() + lip_off), QPointF(rect_c.left() + purlin_w_px * 0.7, rect_c.top() + purlin_h_px * 0.25))
                painter.drawLine(QPointF(rect_c.left() + purlin_w_px * 0.7, rect_c.bottom() - lip_off), QPointF(rect_c.left() + purlin_w_px * 0.7, rect_c.bottom() - purlin_h_px * 0.25))
            else:
                # Asiento / Zapata de Joist (Zapata tipo "T" de ángulo)
                painter.setPen(steel_pen)
                painter.setBrush(QBrush(QColor("#254467")))
                rect_j = QRectF(p_pur_top.x() - purlin_w_px / 2.0, p_pur_top.y(), purlin_w_px, purlin_h_px)
                painter.drawRect(rect_j)
                pen_j_mid = QPen(QColor("#38BDF8"), 0.35 if is_sheet else 1.2)
                if is_sheet: pen_j_mid.setCosmetic(True)
                painter.setPen(pen_j_mid)
                painter.drawLine(QPointF(rect_j.center().x(), rect_j.top()), QPointF(rect_j.center().x(), rect_j.bottom()))

        # -------------------------------------------------------------
        # D) CUBIERTA REALISTA (LÁMINA KR-18 CON CRESTAS ENGARGOLADAS)
        # Fachadas Norte y Sur: cubierta a paño exterior de muro (con remate a canalón/alero)
        # -------------------------------------------------------------
        p_d_l0 = to_screen(x_wl_out - 0.05, z_deck_eaves - slope_drop)
        p_d_r0 = to_screen(0.0, z_deck_ridge)
        p_d_r1 = to_screen(x_wr_out + 0.05, z_deck_eaves - slope_drop)
        p_d_r1_top = to_screen(x_wr_out + 0.05, z_deck_eaves - slope_drop + deck_th_m)
        p_d_r0_top = to_screen(0.0, z_deck_ridge + deck_th_m)
        p_d_l0_top = to_screen(x_wl_out - 0.05, z_deck_eaves - slope_drop + deck_th_m)

        poly_deck = QPolygonF([p_d_l0, p_d_r0, p_d_r1, p_d_r1_top, p_d_r0_top, p_d_l0_top])
        painter.setBrush(QBrush(roof_sheet_fill))
        painter.setPen(roof_sheet_pen)
        painter.drawPolygon(poly_deck)

        # Crestas de engargolado KR-18 (ribs cada 1.0 m para escala visual limpia)
        n_ribs = int(w / 1.0)
        pen_rib = QPen(QColor("#7DD3FC"), 0.3 if is_sheet else 0.8)
        if is_sheet: pen_rib.setCosmetic(True)
        painter.setPen(pen_rib)
        for r_i in range(n_ribs + 1):
            xr = x_left + r_i * (w / n_ribs)
            zr = get_deck_top_z(xr) + deck_th_m
            pt_rib_b = to_screen(xr, zr)
            pt_rib_t = to_screen(xr, zr + 0.06)
            painter.drawLine(pt_rib_b, pt_rib_t)

        # D.2) PASO DE GATO (CATWALK) SOBRE LA CUBIERTA (a 1.20 m del paño exterior de cubierta / canalón)
        if getattr(self.warehouse, 'catwalk_modeled', False):
            cw_w = max(0.20, float(getattr(self.warehouse, 'catwalk_width', 0.60) or 0.60))
            sep_cw = (
                self.warehouse.get_catwalk_separation_distance()
                if hasattr(self.warehouse, 'get_catwalk_separation_distance')
                else float(getattr(self.warehouse, 'catwalk_separation', 1.20) or 1.20)
            )
            cw_h = 0.12
            pen_cw_sec = QPen(QColor("#0F172A") if getattr(self, 'is_light', True) else QColor("#E2E8F0"), 0.45 if is_sheet else 1.4)
            if is_sheet:
                pen_cw_sec.setCosmetic(True)
            brush_cw_sec = QBrush(QColor("#94A3B8"))
            painter.setPen(pen_cw_sec)
            painter.setBrush(brush_cw_sec)

            for xa, xb in ((x_wl_out + sep_cw, x_wl_out + sep_cw + cw_w), (x_wr_out - sep_cw - cw_w, x_wr_out - sep_cw)):
                za = get_deck_top_z(xa) + deck_th_m
                zb = get_deck_top_z(xb) + deck_th_m
                poly_cw = QPolygonF([
                    to_screen(xa, za),
                    to_screen(xb, zb),
                    to_screen(xb, zb + cw_h),
                    to_screen(xa, za + cw_h),
                ])
                painter.drawPolygon(poly_cw)

        # -------------------------------------------------------------
        # Símbolo Oficial de Pendiente sobre la cubierta (acorde a simbología)
        # -------------------------------------------------------------
        is_light = getattr(self, 'is_light', True)
        main_sl_col = QColor('#000000') if is_light else QColor('#BFD1E5')
        gray_sl_col = QColor('#71717A') if is_light else QColor('#94A3B8')
        f_sl_top = QFont('Arial Narrow', -1, QFont.Weight.Bold)
        f_sl_bot = QFont('Arial Narrow', -1, QFont.Weight.Bold)
        if is_sheet:
            f_sl_top.setPointSizeF(2.5)
            f_sl_bot.setPointSizeF(2.0)
        else:
            f_sl_top.setPixelSize(11)
            f_sl_bot.setPixelSize(9)
        f_sl_top.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_sl_bot.setHintingPreference(QFont.HintingPreference.PreferNoHinting)

        z_slope_lbl = get_deck_top_z(-half_w * 0.42) + (0.65 if is_sheet else 1.10)
        p_callout = to_screen(-half_w * 0.42, z_slope_lbl)
        sl_txt = f"PENDIENTE {self.warehouse.slope_percent:.1f}%"
        fm_sl = QFontMetricsF(f_sl_top, painter.device()) if painter.device() else QFontMetricsF(f_sl_top)
        barb_w = 2.6 if is_sheet else 9.0
        barb_h = 1.1 if is_sheet else 4.0
        tw_sl = max(14.0 if is_sheet else 54.0, fm_sl.horizontalAdvance(sl_txt) + barb_w + (1.6 if is_sheet else 6.0))
        x_s = p_callout.x() - tw_sl / 2.0
        x_e = p_callout.x() + tw_sl / 2.0
        y_l = p_callout.y()

        painter.save()
        painter.setPen(QPen(main_sl_col, 0.22 if is_sheet else 1.1))
        painter.drawLine(QPointF(x_s, y_l), QPointF(x_e, y_l))
        wedge = QPolygonF([
            QPointF(x_s, y_l),
            QPointF(x_s + barb_w, y_l - barb_h),
            QPointF(x_s + barb_w, y_l),
        ])
        painter.setBrush(QBrush(main_sl_col))
        painter.drawPolygon(wedge)

        th_sl = fm_sl.height()
        painter.setFont(f_sl_top)
        painter.setPen(main_sl_col)
        painter.drawText(QRectF(x_s + barb_w * 0.6, y_l - th_sl - (0.15 if is_sheet else 1.0), tw_sl - barb_w * 0.6, th_sl),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, sl_txt)
        painter.setFont(f_sl_bot)
        painter.setPen(gray_sl_col)
        painter.drawText(QRectF(x_s, y_l + (0.15 if is_sheet else 1.0), tw_sl, th_sl * 0.85),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "SLOPE")
        painter.restore()

        # Símbolo Oficial de Pendiente en el faldón derecho (descendiendo hacia la derecha / Eje F)
        z_slope_lbl2 = get_deck_top_z(half_w * 0.42) + (0.65 if is_sheet else 1.10)
        p_callout2 = to_screen(half_w * 0.42, z_slope_lbl2)
        x_s2 = p_callout2.x() - tw_sl / 2.0
        x_e2 = p_callout2.x() + tw_sl / 2.0
        y_l2 = p_callout2.y()

        painter.save()
        painter.setPen(QPen(main_sl_col, 0.22 if is_sheet else 1.1))
        painter.drawLine(QPointF(x_s2, y_l2), QPointF(x_e2, y_l2))
        wedge2 = QPolygonF([
            QPointF(x_e2, y_l2),
            QPointF(x_e2 - barb_w, y_l2 - barb_h),
            QPointF(x_e2 - barb_w, y_l2),
        ])
        painter.setBrush(QBrush(main_sl_col))
        painter.drawPolygon(wedge2)

        painter.setFont(f_sl_top)
        painter.setPen(main_sl_col)
        painter.drawText(QRectF(x_s2, y_l2 - th_sl - (0.15 if is_sheet else 1.0), tw_sl - barb_w * 0.6, th_sl),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sl_txt)
        painter.setFont(f_sl_bot)
        painter.setPen(gray_sl_col)
        painter.drawText(QRectF(x_s2, y_l2 + (0.15 if is_sheet else 1.0), tw_sl - barb_w * 0.6, th_sl * 0.85),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "SLOPE")
        painter.restore()

        # 5. Ejes y Niveles
        self._draw_grid_verticals(painter, to_screen, scale, -half_w, grids_list, parapet, found, total_w=w)
        self._draw_levels(painter, to_screen, scale, w, levels)


    def _draw_longitudinal_section(self, painter: QPainter, to_screen, scale, w, grids_key, levels):
        """Corte longitudinal a lo largo de las bahías / crujías con todas las columnas sincronizado con el proyecto"""
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))

        # La dimensión transversal perpendicular al corte es trans_w:
        trans_w = min(self.warehouse.width_x, self.warehouse.length_y)
        rise = (trans_w / 2.0) * (self.warehouse.slope_percent / 100.0)
        ridge = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=(z_altura_libre + struct_depth + rise))
        eaves = ridge - rise
        parapet_h = float(getattr(self.warehouse, 'parapet_height', 0.6096) or 0.6096)

        # Cotas exactas sincronizadas con el proyecto:
        # 1. En el plano de corte longitudinal (Cumbrera / Eje C):
        z_roof_cut = ridge                             # NSC - ROOF PLAN (+13.07 m)
        z_truss_top_cut = ridge - purlin_h             # Cuerda superior de estructura cortada
        z_parapet_cut = ridge + parapet_h              # NSM - NIVEL SUPERIOR MURO (+13.68 m) para muros testeros cortados
        z_truss_bot_cut = z_altura_libre               # ALTURA LIBRE (+10.00 m)

        # 2. En el muro de fondo en vista (Fachada Norte en el Alero / Eje F):
        # La Fachada Norte está en el alero, por lo que su cubierta está a cota 'eaves' (+11.20 m) y su pretil a 'parapet_eaves' (+11.81 m)
        z_bg_wall_top = eaves  # En caras Norte y Sur el muro termina en el alero, no sobrepasa la cubierta (sin pretil)              # Pretil del muro de fondo Norte (+11.81 m)

        found = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
        half_w = w / 2.0

        ws_low_long = getattr(self.warehouse, 'wall_system', 'tilt').lower()
        is_tu_long = "tilt" in ws_low_long
        is_pc_long = "precast" in ws_low_long
        is_lam_long = not is_tu_long and not is_pc_long
        off_in_long = 0.0 if is_tu_long else float(getattr(self.warehouse, 'front_grid_offset', 0.3048 if is_lam_long else 0.4572) or 0.0)
        wall_th_m = 0.20 if is_lam_long else 0.30
        wall_th = wall_th_m * scale
        x_wl_in = -half_w - off_in_long
        x_wl_out = x_wl_in - wall_th_m
        x_wr_in = half_w + off_in_long
        x_wr_out = x_wr_in + wall_th_m

        is_sheet = getattr(self, 'is_sheet_mode', False)
        pw_main = 0.45 if is_sheet else 1.2
        pw_sub = 0.30 if is_sheet else 0.7

        # Terreno
        ext_grnd = 2.0 if is_sheet else 8.0
        pen_grnd = QPen(QColor("#3F6183"), 0.5 if is_sheet else 1.5, Qt.PenStyle.DashLine)
        if is_sheet: pen_grnd.setCosmetic(True)
        painter.setPen(pen_grnd)
        painter.drawLine(to_screen(x_wl_out - ext_grnd, found), to_screen(x_wr_out + ext_grnd, found))

        # -------------------------------------------------------------
        # PROFUNDIDAD DE CAMPO (DEPTH CUEING): Elementos en vista hacia el fondo
        # -------------------------------------------------------------
        grids_dict = self.warehouse.calculate_grids()
        grids_x_all = grids_dict.get("Grids_X", [])
        grids_y_all = grids_dict.get("Grids_Y", [])

        # A) Muro de Fondo en vista (Fachada Longitudinal Norte al fondo de la nave a cota de Alero con Pretil y Juntas)
        # La fachada posterior en el alero sube hasta su pretil z_bg_wall_top (+11.81 m), quedando por debajo de la cumbrera
        p_bg_wall_l = to_screen(x_wl_in, z_bg_wall_top)
        p_bg_wall_r = to_screen(x_wr_in, z_bg_wall_top)
        p_bg_wall_bl = to_screen(x_wl_in, 0.0)
        p_bg_wall_br = to_screen(x_wr_in, 0.0)
        poly_bg_wall_long = QPolygonF([p_bg_wall_bl, p_bg_wall_l, p_bg_wall_r, p_bg_wall_br])
        painter.setBrush(QBrush(QColor("#F1F5F9") if getattr(self, 'is_light', True) else QColor("#18283A")))
        pen_bg_wall_long = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#475569"), 0.45 if is_sheet else 1.2)
        if is_sheet: pen_bg_wall_long.setCosmetic(True)
        painter.setPen(pen_bg_wall_long)
        painter.drawPolygon(poly_bg_wall_long)

        # Línea de pretil superior del muro de fondo (remarcada)
        pen_bg_pretil = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#64748B"), 0.50 if is_sheet else 1.3)
        if is_sheet: pen_bg_pretil.setCosmetic(True)
        painter.setPen(pen_bg_pretil)
        painter.drawLine(p_bg_wall_l, p_bg_wall_r)

        # Despiece vertical real de paneles en el muro de fondo (juntas verticales remarcadas)
        pen_bg_joint = QPen(QColor("#475569") if getattr(self, 'is_light', True) else QColor("#64748B"), 0.45 if is_sheet else 1.2)
        if is_sheet: pen_bg_joint.setCosmetic(True)
        painter.setPen(pen_bg_joint)

        perim_walls_bg_l = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
        bg_wall_long = None
        for pw in perim_walls_bg_l:
            if pw.get("facade") in ("NORTE", "SUR", "NORTH", "SOUTH"):
                bg_wall_long = pw
                break

        if bg_wall_long and bg_wall_long.get("joints"):
            for j_pair in bg_wall_long["joints"]:
                x_coord = float(j_pair[0][0])
                x_bg_screen = -half_w + x_coord
                if -half_w + 0.1 < x_bg_screen < half_w - 0.1:
                    painter.drawLine(to_screen(x_bg_screen, z_bg_wall_top), to_screen(x_bg_screen, 0.0))
        else:
            pieces_bg_l = max(1, getattr(self.warehouse, 'walls_per_bay', 2))
            grids_x_all = grids_dict.get("Grids_X", [])
            for gx_idx in range(len(grids_x_all) - 1):
                x0_c = grids_x_all[gx_idx].coordinate
                x1_c = grids_x_all[gx_idx + 1].coordinate
                step_c = (x1_c - x0_c) / float(pieces_bg_l)
                for p_sub in range(1, pieces_bg_l):
                    xj_c = x0_c + p_sub * step_c
                    xj_scr = -half_w + xj_c
                    painter.drawLine(to_screen(xj_scr, z_bg_wall_top), to_screen(xj_scr, 0.0))
                if gx_idx < len(grids_x_all) - 2:
                    xg_scr = -half_w + x1_c
                    painter.drawLine(to_screen(xg_scr, z_bg_wall_top), to_screen(xg_scr, 0.0))

        # Vanos en elevación de muro de fondo (Fachadas Longitudinales Norte / Sur)
        self._draw_section_openings(painter, to_screen, scale, half_w, ("NORTE", "SUR"))

        # B) Líneas de Columnas paralelas en profundidad (Crujías transversales hacia el fondo)
        trans_grids = grids_y_all if grids_key == "Grids_X" else grids_x_all
        current_long_grids = grids_dict.get(grids_key, [])
        is_tu = "tilt" in getattr(self.warehouse, 'wall_system', 'tilt').lower()
        col_grids_long_bg = current_long_grids[1:-1] if (is_tu and len(current_long_grids) > 2) else (current_long_grids if not is_tu else [])

        if len(trans_grids) > 1 and len(col_grids_long_bg) > 0:
            total_trans_bays = max(1, len(trans_grids) - 1)
            for bay_step in range(min(total_trans_bays, 4), 0, -1):
                factor = bay_step / float(min(total_trans_bays, 4))
                # La cota de cubierta desciende gradualmente desde cumbrera hacia el alero en el fondo
                z_frame_top = ridge - factor * rise - purlin_h
                if is_sheet:
                    val = int(120 + factor * (210 - 120))
                    col_gray = QColor(val, val, val)
                    pen_cue = QPen(col_gray, max(0.25, 0.55 - factor * 0.25))
                else:
                    val = int(90 - factor * 45)
                    col_gray = QColor(val, val + 10, val + 20)
                    pen_cue = QPen(col_gray, max(0.8, 1.8 - factor * 0.8))
                pen_cue.setCosmetic(True)
                painter.setPen(pen_cue)
                painter.setBrush(QBrush(col_gray))

                col_w_depth = max(1.2 if is_sheet else 3.0, (0.45 - factor * 0.12) * scale)
                for g_col in col_grids_long_bg:
                    xg_d = -half_w + g_col.coordinate
                    pt_top_d = to_screen(xg_d, z_frame_top)
                    pt_bot_d = to_screen(xg_d, 0.0)
                    r_depth_col = QRectF(pt_top_d.x() - col_w_depth / 2.0, pt_top_d.y(), col_w_depth, pt_bot_d.y() - pt_top_d.y())
                    painter.drawRect(r_depth_col)

                # Cuerda inferior y superior de trabes / armaduras en vista al fondo
                painter.drawLine(to_screen(x_wl_in, z_altura_libre), to_screen(x_wr_in, z_altura_libre))
                painter.drawLine(to_screen(x_wl_in, z_frame_top), to_screen(x_wr_in, z_frame_top))

        # Capas de Firme y Terracerías (NPT Z=0 hacia abajo, hasta el paño interior del muro con desfase)
        self._draw_earthwork_strata(painter, to_screen, scale, x_wl_in, x_wr_in)

        # Muros extremos cortados en cumbrera (respetando Desfase Ejes Perimetrales y cota z_parapet_cut)
        p_wl_top = to_screen(x_wl_in, z_parapet_cut)
        p_wl_bot = to_screen(x_wl_in, found)
        p_wr_top = to_screen(x_wr_in, z_parapet_cut)
        p_wr_bot = to_screen(x_wr_in, found)

        if is_lam_long:
            is_panel_sub_l = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            if is_panel_sub_l:
                blk_h = max(found + 0.10, found + float(getattr(self.warehouse, 'dala_height', 0.30)))
                z_blk_base_l = found
            else:
                blk_h = min(z_parapet_cut - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                z_blk_base_l = 0.0 if (found < -0.02 and blk_h > 0.05) else found
                if found < z_blk_base_l - 0.02:
                    p_fl_top = to_screen(x_wl_in, z_blk_base_l)
                    p_fr_top = to_screen(x_wr_in, z_blk_base_l)
                    painter.setBrush(QBrush(QColor("#94A3B8")))
                    pen_fl = QPen(QColor("#475569"), pw_main)
                    if is_sheet: pen_fl.setCosmetic(True)
                    painter.setPen(pen_fl)
                    painter.drawRect(QRectF(p_fl_top.x() - wall_th, p_fl_top.y(), wall_th, p_wl_bot.y() - p_fl_top.y()))
                    painter.drawRect(QRectF(p_fr_top.x(), p_fr_top.y(), wall_th, p_wr_bot.y() - p_fr_top.y()))

            p_bl_bot = to_screen(x_wl_in, z_blk_base_l)
            p_br_bot = to_screen(x_wr_in, z_blk_base_l)
            p_bl_top = to_screen(x_wl_in, blk_h)
            p_br_top = to_screen(x_wr_in, blk_h)
            # Parte Inferior: Muro de Block o Dala en extremos
            painter.setBrush(QBrush(QColor("#94A3B8") if is_panel_sub_l else QColor("#BCC5D1")))
            pen_bl = QPen(QColor("#475569"), pw_main)
            if is_sheet: pen_bl.setCosmetic(True)
            painter.setPen(pen_bl)
            painter.drawRect(QRectF(p_bl_top.x() - wall_th, p_bl_top.y(), wall_th, p_bl_bot.y() - p_bl_top.y()))
            painter.drawRect(QRectF(p_br_top.x(), p_br_top.y(), wall_th, p_br_bot.y() - p_br_top.y()))

            if not is_panel_sub_l:
                # Hiladas horizontales de block
                pen_hl = QPen(QColor("#64748B"), pw_sub)
                if is_sheet: pen_hl.setCosmetic(True)
                painter.setPen(pen_hl)
                z_cur = z_blk_base_l + 0.20
                while z_cur < blk_h - 0.05:
                    py_c = to_screen(0.0, z_cur).y()
                    painter.drawLine(QPointF(p_bl_top.x() - wall_th, py_c), QPointF(p_bl_top.x(), py_c))
                    painter.drawLine(QPointF(p_br_top.x(), py_c), QPointF(p_br_top.x() + wall_th, py_c))
                    z_cur += 0.20

                # Dala de cerramiento sobre block
                d_cap_h_l = min(0.15, max(0.05, blk_h * 0.25))
                painter.setBrush(QBrush(QColor("#64748B")))
                pen_cl = QPen(QColor("#334155"), pw_main)
                if is_sheet: pen_cl.setCosmetic(True)
                painter.setPen(pen_cl)
                p_dl_bot_l = to_screen(x_wl_in, blk_h - d_cap_h_l)
                painter.drawRect(QRectF(p_bl_top.x() - wall_th, p_bl_top.y(), wall_th, p_dl_bot_l.y() - p_bl_top.y()))
                p_dr_bot_l = to_screen(x_wr_in, blk_h - d_cap_h_l)
                painter.drawRect(QRectF(p_br_top.x(), p_br_top.y(), wall_th, p_dr_bot_l.y() - p_br_top.y()))

            # Parte Superior: Lámina / Panel desde blk_h hasta z_parapet_cut (arranca exclusivamente sobre el muro de block/dala)
            lam_th_px = max(0.4 if is_sheet else 2.5, 0.08 * scale)
            painter.setBrush(QBrush(QColor("#CBD5E1")))
            pen_upl = QPen(QColor("#334155"), pw_main)
            if is_sheet: pen_upl.setCosmetic(True)
            painter.setPen(pen_upl)
            painter.drawRect(QRectF(p_wl_top.x() - wall_th, p_wl_top.y(), lam_th_px, p_bl_top.y() - p_wl_top.y()))
            painter.drawRect(QRectF(p_wr_top.x() + wall_th - lam_th_px, p_wr_top.y(), lam_th_px, p_br_top.y() - p_wr_top.y()))

            # Línea horizontal de cerramiento / transición entre muro de block y lámina/panel al fondo
            pen_trans = QPen(QColor("#475569"), pw_main, Qt.PenStyle.DashLine)
            if is_sheet: pen_trans.setCosmetic(True)
            painter.setPen(pen_trans)
            painter.drawLine(to_screen(x_wl_in, blk_h), to_screen(x_wr_in, blk_h))
        else:
            wall_color = QColor("#D4D8DD")  # Concreto gris claro
            painter.setBrush(QBrush(wall_color))
            pen_wall = QPen(QColor("#708090"), pw_main)
            if is_sheet: pen_wall.setCosmetic(True)
            painter.setPen(pen_wall)
            painter.drawRect(QRectF(p_wl_top.x() - wall_th, p_wl_top.y(), wall_th, p_wl_bot.y() - p_wl_top.y()))
            painter.drawRect(QRectF(p_wr_top.x(), p_wr_top.y(), wall_th, p_wr_bot.y() - p_wr_top.y()))

        # Cimentación corrida bajo muros perimetrales longitudinales
        if getattr(self.warehouse, 'wall_foundation_modeled', False):
            fw = float(getattr(self.warehouse, 'wall_foundation_width', 1.20))
            fdepth = float(getattr(self.warehouse, 'wall_foundation_depth', 0.40))
            felev = float(getattr(self.warehouse, 'wall_foundation_elevation', -1.20))
            self._draw_foundation_element(painter, to_screen, scale, (x_wl_in + x_wl_out) / 2.0, felev, fdepth, fw, is_sheet=is_sheet, is_wall=True)
            self._draw_foundation_element(painter, to_screen, scale, (x_wr_in + x_wr_out) / 2.0, felev, fdepth, fw, is_sheet=is_sheet, is_wall=True)

        # Cubierta longitudinal en cumbrera con espesor real de 7-12 cm (remata exactamente en el paño interior de los muros perimetrales)
        roof_thick_z = max(0.12, (0.6 if is_sheet else 4.0) / scale)
        p_long_bot_l = to_screen(x_wl_in, z_roof_cut)
        p_long_bot_r = to_screen(x_wr_in, z_roof_cut)
        p_long_top_r = to_screen(x_wr_in, z_roof_cut + roof_thick_z)
        p_long_top_l = to_screen(x_wl_in, z_roof_cut + roof_thick_z)
        poly_roof_long = QPolygonF([p_long_bot_l, p_long_bot_r, p_long_top_r, p_long_top_l])
        # Cubierta KR-18 sin background tosco oscuro: relleno neutro arquitectónico claro y perfil nítido
        painter.setBrush(QBrush(QColor("#E2E8F0") if is_sheet else QColor("#334155")))
        pen_roof_long = QPen(QColor("#475569") if is_sheet else QColor("#6990AB"), pw_main)
        if is_sheet: pen_roof_long.setCosmetic(True)
        painter.setPen(pen_roof_long)
        painter.drawPolygon(poly_roof_long)

        # Paso de Gato (Catwalk) sobre la cubierta en cumbrera si está modelado
        if getattr(self.warehouse, 'catwalk_modeled', False):
            sep_cw_l = self.warehouse.get_catwalk_separation_distance() if hasattr(self.warehouse, 'get_catwalk_separation_distance') else float(getattr(self.warehouse, 'catwalk_separation', 1.20))
            cw_w_l = max(0.30, float(getattr(self.warehouse, 'catwalk_width', 0.60)))
            cw_h_l = 0.12
            pen_cw_l = QPen(QColor("#1E293B" if is_sheet else "#F8FAFC"), 0.35 if is_sheet else 1.0)
            if is_sheet: pen_cw_l.setCosmetic(True)
            painter.setPen(pen_cw_l)
            painter.setBrush(QBrush(QColor("#94A3B8" if is_sheet else "#334155")))
            p_cwr_0 = to_screen(x_wr_in - sep_cw_l - cw_w_l, z_roof_cut + roof_thick_z)
            p_cwr_1 = to_screen(x_wr_in - sep_cw_l, z_roof_cut + roof_thick_z + cw_h_l)
            painter.drawRect(QRectF(p_cwr_0.x(), p_cwr_1.y(), p_cwr_1.x() - p_cwr_0.x(), p_cwr_0.y() - p_cwr_1.y()))
            p_cwl_0 = to_screen(x_wl_in + sep_cw_l, z_roof_cut + roof_thick_z)
            p_cwl_1 = to_screen(x_wl_in + sep_cw_l + cw_w_l, z_roof_cut + roof_thick_z + cw_h_l)
            painter.drawRect(QRectF(p_cwl_0.x(), p_cwl_1.y(), p_cwl_1.x() - p_cwl_0.x(), p_cwl_0.y() - p_cwl_1.y()))

        # Columnas Principales en el eje longitudinal cortado (Eje C / Cumbrera)
        grids_dict = self.warehouse.calculate_grids()
        grids_list = grids_dict.get(grids_key, [])
        col_w_m = 0.50
        col_w = max(1.0 if is_sheet else 4.5, col_w_m * scale)
        cap_th_m = 0.04

        col_grids_fg = grids_list[1:-1] if ("tilt" in str(getattr(self.warehouse, 'wall_system', 'tilt')).lower() and len(grids_list) > 2) else grids_list
        for g in col_grids_fg:
            xg = -half_w + g.coordinate
            # La columna sube en cumbrera hasta la cuerda superior de la armadura / viga longitudinal
            pt_top = to_screen(xg, z_truss_top_cut)
            pt_bot = to_screen(xg, 0.0)

            # 1. Cuerpo principal continuo de la columna
            r_col = QRectF(pt_top.x() - col_w / 2.0, pt_top.y(), col_w, pt_bot.y() - pt_top.y())
            painter.setBrush(QBrush(QColor("#10b981")))
            pen_col = QPen(QColor("#059669"), 0.45 if is_sheet else 1.3)
            if is_sheet: pen_col.setCosmetic(True)
            painter.setPen(pen_col)
            painter.drawRect(r_col)

            # Detalle de patines de columna si es de acero IPR
            prim_spec = str(getattr(self.warehouse, 'selected_primary_col', ''))
            if "ipr" in prim_spec.lower():
                tf_px = max(0.35 if is_sheet else 2.0, col_w * 0.16)
                pen_ipr = QPen(QColor("#047857"), 0.35 if is_sheet else 1.0)
                if is_sheet: pen_ipr.setCosmetic(True)
                painter.setPen(pen_ipr)
                painter.drawLine(QPointF(r_col.left() + tf_px, r_col.top()), QPointF(r_col.left() + tf_px, r_col.bottom()))
                painter.drawLine(QPointF(r_col.right() - tf_px, r_col.top()), QPointF(r_col.right() - tf_px, r_col.bottom()))

            # 2. Placa capitel de remate superior (soporte de estructura en z_truss_top_cut)
            p_cap = to_screen(xg, z_truss_top_cut)
            cap_w_px = col_w + max(0.4 if is_sheet else 2.5, 0.15 * scale)
            cap_h_px = max(0.35 if is_sheet else 3.0, cap_th_m * scale)
            painter.setBrush(QBrush(QColor("#475569")))
            pen_cp = QPen(QColor("#CBD5E1"), 0.3 if is_sheet else 0.8)
            if is_sheet: pen_cp.setCosmetic(True)
            painter.setPen(pen_cp)
            painter.drawRect(QRectF(p_cap.x() - cap_w_px / 2.0, p_cap.y(), cap_w_px, cap_h_px))

            # 3. Cartelas laterales de conexión donde la cuerda inferior se une a la columna en ALTURA LIBRE
            p_bchord = to_screen(xg, z_altura_libre)
            cart_w = max(0.4 if is_sheet else 3.5, 0.12 * scale)
            cart_h = max(0.5 if is_sheet else 4.5, 0.16 * scale)
            painter.setBrush(QBrush(QColor("#334155")))
            pen_crt = QPen(QColor("#94A3B8"), 0.3 if is_sheet else 0.8)
            if is_sheet: pen_crt.setCosmetic(True)
            painter.setPen(pen_crt)
            painter.drawRect(QRectF(r_col.left() - cart_w, p_bchord.y() - cart_h, cart_w, cart_h))
            painter.drawRect(QRectF(r_col.right(), p_bchord.y() - cart_h, cart_w, cart_h))

            # 4. Cimentación de Columna en corte longitudinal (Zapata aislada y Dado de concreto)
            foundations_map = getattr(self.warehouse, 'column_foundations', {})
            fdn_cfg = None
            for cid_k, cfg_k in foundations_map.items():
                if g.name in cid_k:
                    fdn_cfg = cfg_k
                    break

            if fdn_cfg:
                bw = float(fdn_cfg.get("width_b", fdn_cfg.get("width", 2.50)))
                depth = float(fdn_cfg.get("depth_h", fdn_cfg.get("depth", 0.60)))
                elev = float(fdn_cfg.get("elevation", -1.50))
                dw = float(fdn_cfg.get("pedestal_width", 0.60)) if fdn_cfg.get("has_pedestal", True) else None
                self._draw_foundation_element(painter, to_screen, scale, xg, elev, depth, bw, dado_w=dw, is_sheet=is_sheet, is_wall=False)

        # Columnas Secundarias / Intermedias Perimetrales en Corte Longitudinal (Precast y Lámina/Panel)
        if not is_tu_long and len(grids_list) >= 2:
            sec_w = max(0.7 if is_sheet else 3.2, 0.30 * scale)
            painter.setBrush(QBrush(QColor("#6990AB")))
            pen_scl = QPen(QColor("#3F6183"), 0.4 if is_sheet else 1.0)
            if is_sheet: pen_scl.setCosmetic(True)
            painter.setPen(pen_scl)
            max_span_l = max(1.0, float(getattr(self.warehouse, 'max_secondary_col_span', 6.00) or 6.00))
            for idx_g in range(len(grids_list) - 1):
                c0 = float(grids_list[idx_g].coordinate)
                c1 = float(grids_list[idx_g + 1].coordinate)
                span_g = c1 - c0
                if is_lam_long:
                    n_sub = int(math.ceil((span_g - 1e-3) / max_span_l)) if span_g > max_span_l + 1e-3 else 1
                else:
                    n_sub = max(1, int(getattr(self.warehouse, 'walls_per_bay', 2)))
                for s_idx in range(1, n_sub):
                    x_sec = -half_w + c0 + s_idx * (span_g / float(n_sub))
                    pt_st = to_screen(x_sec, z_truss_top_cut)
                    pt_sb = to_screen(x_sec, 0.0)
                    painter.drawRect(QRectF(pt_st.x() - sec_w / 2.0, pt_st.y(), sec_w, pt_sb.y() - pt_st.y()))

        # -------------------------------------------------------------
        # ESTRUCTURA DE CUBIERTA EN CORTE LONGITUDINAL (Trabes, Joists y Armaduras)
        # -------------------------------------------------------------
        chord_th_l = 0.12  # Cuerdas superior e inferior de 12 cm
        steel_border = QColor("#334155") if is_sheet else QColor("#94A3B8")
        steel_pen = QPen(steel_border, 0.45 if is_sheet else 1.3)
        if is_sheet: steel_pen.setCosmetic(True)

        # Cuerda inferior continua a paño exacto de ALTURA LIBRE (+10.00 m)
        p_cbot_bl = to_screen(x_wl_in, z_altura_libre)
        p_cbot_br = to_screen(x_wr_in, z_altura_libre)
        p_cbot_tr = to_screen(x_wr_in, z_altura_libre + chord_th_l)
        p_cbot_tl = to_screen(x_wl_in, z_altura_libre + chord_th_l)
        poly_chord_bot = QPolygonF([p_cbot_bl, p_cbot_br, p_cbot_tr, p_cbot_tl])

        # Cuerda superior continua en la cumbrera z_truss_top_cut
        p_ctop_bl = to_screen(x_wl_in, z_truss_top_cut - chord_th_l)
        p_ctop_br = to_screen(x_wr_in, z_truss_top_cut - chord_th_l)
        p_ctop_tr = to_screen(x_wr_in, z_truss_top_cut)
        p_ctop_tl = to_screen(x_wl_in, z_truss_top_cut)
        poly_chord_top = QPolygonF([p_ctop_bl, p_ctop_br, p_ctop_tr, p_ctop_tl])

        chord_fill = QColor("#CBD5E1") if is_sheet else QColor("#1E293B")
        painter.setBrush(QBrush(chord_fill))
        painter.setPen(steel_pen)
        painter.drawPolygon(poly_chord_bot)
        painter.drawPolygon(poly_chord_top)

        # Celosía / diagonales y montantes en cada claro entre ejes de columnas (sin relleno de fondo)
        if len(grids_list) >= 2:
            pen_truss_web = QPen(steel_border, 0.40 if is_sheet else 1.2)
            if is_sheet: pen_truss_web.setCosmetic(True)
            painter.setPen(pen_truss_web)
            z_inner_bot = z_altura_libre + chord_th_l
            z_inner_top = z_truss_top_cut - chord_th_l
            for i_g in range(len(grids_list) - 1):
                x0_b = -half_w + grids_list[i_g].coordinate
                x1_b = -half_w + grids_list[i_g + 1].coordinate
                span_bay = x1_b - x0_b
                n_sub_truss = max(3, int(round(span_bay / 2.50)))
                dx_tr = span_bay / float(n_sub_truss)
                for k_tr in range(n_sub_truss):
                    xk0 = x0_b + k_tr * dx_tr
                    xk1 = xk0 + dx_tr
                    if k_tr % 2 == 0:
                        painter.drawLine(to_screen(xk0, z_inner_bot), to_screen(xk1, z_inner_top))
                    else:
                        painter.drawLine(to_screen(xk0, z_inner_top), to_screen(xk1, z_inner_bot))
                    painter.drawLine(to_screen(xk1, z_inner_bot), to_screen(xk1, z_inner_top))
                # Montante vertical sobre el eje inicial
                painter.drawLine(to_screen(x0_b, z_inner_bot), to_screen(x0_b, z_inner_top))

        self._draw_grid_verticals(painter, to_screen, scale, -half_w, grids_list, z_parapet_cut, found, total_w=w)
        self._draw_levels(painter, to_screen, scale, w, levels)


    def _draw_south_facade(self, painter: QPainter, to_screen, scale, w, levels):
        """Fachada exterior Sur con andenes de carga (docks), rampa y puertas"""
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        eaves = z_altura_libre + struct_depth + purlin_h
        found = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
        half_w = w / 2.0

        is_sheet = getattr(self, 'is_sheet_mode', False)
        # Terreno
        painter.setPen(QPen(QColor("#3F6183"), 1.0 if is_sheet else 1.5, Qt.PenStyle.DashLine))
        painter.drawLine(to_screen(-half_w - 8, found), to_screen(half_w + 8, found))

        # Muro frontal completo (remata exactamente con la cubierta en alero desde desplante)
        ws_low_sf = getattr(self.warehouse, 'wall_system', 'tilt').lower()
        is_lam_sf = ("tilt" not in ws_low_sf) and ("precast" not in ws_low_sf)
        p0 = to_screen(-half_w, eaves)
        p1 = to_screen(half_w, found)
        if is_lam_sf:
            is_panel_sub = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            if not is_panel_sub:
                blk_h = min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                p_blk = to_screen(-half_w, blk_h)
                # Parte superior: Lámina
                painter.setBrush(QBrush(QColor("#E2E8F0")))
                painter.setPen(QPen(QColor("#64748B"), 1.0 if is_sheet else 1.5))
                painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p_blk.y() - p0.y()))
                # Parte inferior: Muro de Block
                painter.setBrush(QBrush(QColor("#B8C2CC")))
                painter.setPen(QPen(QColor("#475569"), 1.0 if is_sheet else 1.5))
                painter.drawRect(QRectF(p0.x(), p_blk.y(), p1.x() - p0.x(), p1.y() - p_blk.y()))
                # Hiladas horizontales del muro de block
                painter.setPen(QPen(QColor("#788696"), 0.35 if is_sheet else 0.8))
                z_c = max(0.0, found) + 0.40
                while z_c < blk_h - 0.05:
                    painter.drawLine(to_screen(-half_w, z_c), to_screen(half_w, z_c))
                    z_c += 0.40
            else:
                # Sistema Panel: Solo Dala de Desplante de concreto + Panel Aislado Multipanel
                dala_h = float(getattr(self.warehouse, 'dala_height', 0.30))
                p_dala = to_screen(-half_w, max(found + 0.10, found + dala_h))
                # Parte superior: Panel Aislado Multipanel
                painter.setBrush(QBrush(QColor("#E2E8F0")))
                painter.setPen(QPen(QColor("#64748B"), 1.0 if is_sheet else 1.5))
                painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p_dala.y() - p0.y()))
                # Parte inferior: Dala de Desplante
                painter.setBrush(QBrush(QColor("#94A3B8")))
                painter.setPen(QPen(QColor("#475569"), 1.0 if is_sheet else 1.5))
                painter.drawRect(QRectF(p0.x(), p_dala.y(), p1.x() - p0.x(), p1.y() - p_dala.y()))
        else:
            wall_color = QColor("#D4D8DD")  # Concreto gris claro
            painter.setBrush(QBrush(wall_color))
            painter.setPen(QPen(QColor("#708090"), 1.0 if is_sheet else 1.5))
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y()))

        # Canalón Pluvial (Gutter) en Alero
        gut_depth = float(getattr(self.warehouse, 'gutter_depth', 0.35) or 0.35)
        gutter_h = max(0.4, gut_depth * scale) if is_sheet else max(3.0, gut_depth * scale)
        p_gut_0 = to_screen(-half_w, eaves)
        p_gut_1 = to_screen(half_w, eaves)
        painter.setBrush(QBrush(QColor("#254467")))
        pen_gut = QPen(QColor("#6990AB"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_gut.setCosmetic(True)
        painter.setPen(pen_gut)
        painter.drawRect(QRectF(p_gut_0.x(), p_gut_0.y(), p_gut_1.x() - p_gut_0.x(), gutter_h))

        # Despiece de Paneles (juntas verticales respetando Desfase del Eje en Tilt-up)
        grids_dict = self.warehouse.calculate_grids()
        grids_x = grids_dict.get("Grids_X", [])
        panels_per_bay = getattr(self.warehouse, 'walls_per_bay', 2)
        is_tu_sf = "tilt" in ws_low_sf
        tu_off_sf = float(getattr(self.warehouse, 'front_grid_offset', 0.0) or 0.0) if is_tu_sf else 0.0
        pen_pbay = QPen(QColor("#708090"), 0.35 if is_sheet else 1.2)
        if is_sheet: pen_pbay.setCosmetic(True)
        painter.setPen(pen_pbay)

        for i in range(len(grids_x) - 1):
            x_start = -half_w + grids_x[i].coordinate + (tu_off_sf if i > 0 else 0.0)
            x_end = -half_w + grids_x[i + 1].coordinate + (tu_off_sf if i < len(grids_x) - 2 else 0.0)
            bay_w = x_end - x_start
            sub_w = bay_w / float(panels_per_bay)
            for s in range(1, panels_per_bay):
                x_joint = x_start + s * sub_w
                painter.drawLine(to_screen(x_joint, eaves), to_screen(x_joint, 0.0))
            if i < len(grids_x) - 2:
                painter.drawLine(to_screen(x_end, eaves), to_screen(x_end, 0.0))

        # Si es Precast, juntas horizontales según casilla Corta Muro (splits_wall)
        if "precast" in self.warehouse.wall_system.lower():
            h_joint_pen = QPen(QColor("#506070"), 0.35 if is_sheet else 1.8, Qt.PenStyle.SolidLine)
            if is_sheet: h_joint_pen.setCosmetic(True)
            painter.setPen(h_joint_pen)
            for lvl in levels:
                if getattr(lvl, 'splits_wall', False) and 0.1 < lvl.elevation < eaves - 0.1:
                    painter.drawLine(to_screen(-half_w, lvl.elevation), to_screen(half_w, lvl.elevation))

        # Bajadas Pluviales (BAP) verticales en cada eje X
        bap_diam = float(getattr(self.warehouse, 'bap_diameter', 0.20) or 0.20)
        bap_w_px = max(0.35, bap_diam * scale) if is_sheet else max(2.5, bap_diam * scale)
        painter.setBrush(QBrush(QColor("#6990AB")))
        pen_bap_x = QPen(QColor("#BFD1E5"), 0.20 if is_sheet else 1.2)
        if is_sheet: pen_bap_x.setCosmetic(True)
        painter.setPen(pen_bap_x)
        for gx in grids_x:
            pt_top = to_screen(-half_w + gx.coordinate, eaves)
            pt_bot = to_screen(-half_w + gx.coordinate, 0.0)
            painter.drawRect(QRectF(pt_top.x() - bap_w_px / 2.0, pt_top.y() + gutter_h, bap_w_px, pt_bot.y() - pt_top.y() - gutter_h))

        # Vanos emplazados individualmente en muros de Fachada Sur
        self._draw_section_openings(painter, to_screen, scale, half_w, ("SUR",))

        self._draw_grid_verticals(painter, to_screen, scale, -half_w, grids_x, eaves, 0.0, total_w=w)
        self._draw_levels(painter, to_screen, scale, w, levels)


    def _draw_north_facade(self, painter: QPainter, to_screen, scale, w, levels):
        """Fachada exterior Norte con ventanas y louvers (remata exactamente con la cubierta en alero)"""
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(self.warehouse, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        purlin_h = min(0.30, max(0.15, sec_d))
        eaves = z_altura_libre + struct_depth + purlin_h
        half_w = w / 2.0

        is_sheet = getattr(self, 'is_sheet_mode', False)
        # Terreno
        painter.setPen(QPen(QColor("#3F6183"), 1.0 if is_sheet else 1.5, Qt.PenStyle.DashLine))
        painter.drawLine(to_screen(-half_w - 8, 0.0), to_screen(half_w + 8, 0.0))

        # Muro frontal completo (remata con la cubierta)
        ws_low_nf = getattr(self.warehouse, 'wall_system', 'tilt').lower()
        is_lam_nf = ("tilt" not in ws_low_nf) and ("precast" not in ws_low_nf)
        p0 = to_screen(-half_w, eaves)
        p1 = to_screen(half_w, 0.0)
        if is_lam_nf:
            is_panel_sub_n = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = float(getattr(self.warehouse, 'dala_height', 0.30)) if is_panel_sub_n else min(eaves - 0.15, max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            p_blk = to_screen(-half_w, blk_h)
            painter.setBrush(QBrush(QColor("#E2E8F0")))
            painter.setPen(QPen(QColor("#64748B"), 1.0 if is_sheet else 1.5))
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p_blk.y() - p0.y()))
            painter.setBrush(QBrush(QColor("#94A3B8") if is_panel_sub_n else QColor("#B8C2CC")))
            painter.setPen(QPen(QColor("#475569"), 1.0 if is_sheet else 1.5))
            painter.drawRect(QRectF(p0.x(), p_blk.y(), p1.x() - p0.x(), p1.y() - p_blk.y()))
        else:
            painter.setBrush(QBrush(QColor("#18283A")))
            painter.setPen(QPen(QColor("#3F6183"), 1.0 if is_sheet else 1.5))
            painter.drawRect(QRectF(p0.x(), p0.y(), p1.x() - p0.x(), p1.y() - p0.y()))

        # Canalón Pluvial (Gutter) en Alero
        gut_depth = float(getattr(self.warehouse, 'gutter_depth', 0.35) or 0.35)
        gutter_h = max(0.4, gut_depth * scale) if is_sheet else max(3.0, gut_depth * scale)
        p_gut_0 = to_screen(-half_w, eaves)
        p_gut_1 = to_screen(half_w, eaves)
        painter.setBrush(QBrush(QColor("#254467")))
        pen_gut = QPen(QColor("#6990AB"), 0.35 if is_sheet else 1.0)
        if is_sheet: pen_gut.setCosmetic(True)
        painter.setPen(pen_gut)
        painter.drawRect(QRectF(p_gut_0.x(), p_gut_0.y(), p_gut_1.x() - p_gut_0.x(), gutter_h))

        # Despiece de Paneles (juntas verticales y horizontales si es Precast)
        grids_dict = self.warehouse.calculate_grids()
        grids_x = grids_dict.get("Grids_X", [])
        panels_per_bay = getattr(self.warehouse, 'walls_per_bay', 2)
        is_tu_nf = "tilt" in ws_low_nf
        tu_off_nf = float(getattr(self.warehouse, 'front_grid_offset', 0.0) or 0.0) if is_tu_nf else 0.0
        pen_pbay = QPen(QColor("#254467"), 0.35 if is_sheet else 1.2)
        if is_sheet: pen_pbay.setCosmetic(True)
        painter.setPen(pen_pbay)

        for i in range(len(grids_x) - 1):
            x_start = -half_w + grids_x[i].coordinate + (tu_off_nf if i > 0 else 0.0)
            x_end = -half_w + grids_x[i + 1].coordinate + (tu_off_nf if i < len(grids_x) - 2 else 0.0)
            bay_w = x_end - x_start
            sub_w = bay_w / float(panels_per_bay)
            for s in range(1, panels_per_bay):
                x_joint = x_start + s * sub_w
                painter.drawLine(to_screen(x_joint, eaves), to_screen(x_joint, 0.0))
            if i < len(grids_x) - 2:
                painter.drawLine(to_screen(x_end, eaves), to_screen(x_end, 0.0))

        # Si es Precast, juntas horizontales según casilla Corta Muro (splits_wall)
        if "precast" in self.warehouse.wall_system.lower():
            h_joint_pen = QPen(QColor("#254467"), 0.35 if is_sheet else 1.8, Qt.PenStyle.SolidLine)
            if is_sheet: h_joint_pen.setCosmetic(True)
            painter.setPen(h_joint_pen)
            for lvl in levels:
                if getattr(lvl, 'splits_wall', False) and 0.1 < lvl.elevation < eaves - 0.1:
                    painter.drawLine(to_screen(-half_w, lvl.elevation), to_screen(half_w, lvl.elevation))

        # Bajadas Pluviales (BAP) verticales en cada eje X
        bap_diam = float(getattr(self.warehouse, 'bap_diameter', 0.20) or 0.20)
        bap_w_px = max(0.35, bap_diam * scale) if is_sheet else max(2.5, bap_diam * scale)
        painter.setBrush(QBrush(QColor("#6990AB")))
        pen_bap_x = QPen(QColor("#BFD1E5"), 0.20 if is_sheet else 1.2)
        if is_sheet: pen_bap_x.setCosmetic(True)
        painter.setPen(pen_bap_x)
        for gx in grids_x:
            pt_top = to_screen(-half_w + gx.coordinate, eaves)
            pt_bot = to_screen(-half_w + gx.coordinate, 0.0)
            painter.drawRect(QRectF(pt_top.x() - bap_w_px / 2.0, pt_top.y() + gutter_h, bap_w_px, pt_bot.y() - pt_top.y() - gutter_h))

        # Vanos emplazados individualmente en muros de Fachada Norte
        self._draw_section_openings(painter, to_screen, scale, half_w, ("NORTE",))

        self._draw_grid_verticals(painter, to_screen, scale, -half_w, grids_x, eaves, 0.0, total_w=w)
        self._draw_levels(painter, to_screen, scale, w, levels)

    def _draw_section_openings(self, painter: QPainter, to_screen, scale: float, half_extent: float, facade_targets: tuple):
        """
        Dibuja de manera unificada y 100% sincronizada todos los vanos y dock levelers
        sobre la sección o fachada correspondiente, respetando siempre su nivel de desplante
        en metros (NPT+0.00 para puertas, bajo firme para dock levelers, y antepecho real para ventanas).
        """
        placed = getattr(self.warehouse, 'placed_wall_openings', [])
        has_full_sheet = bool(getattr(self.warehouse, 'full_sheet_wall_ids', None))
        if not placed and not has_full_sheet:
            return
        perim_walls = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
        targets_up = tuple(str(t).strip().upper() for t in facade_targets)
        is_sheet_op = getattr(self, 'is_sheet_mode', False)

        painter.save()
        ws_low_op = str(getattr(self.warehouse, 'wall_system', 'tilt')).lower()
        is_lam_op = ("tilt" not in ws_low_op) and ("precast" not in ws_low_op)
        if is_lam_op and has_full_sheet and hasattr(self.warehouse, 'is_wall_full_sheet'):
            is_panel_sub_op = "panel" in str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h_op = float(getattr(self.warehouse, 'dala_height', 0.30)) if is_panel_sub_op else max(0.20, float(getattr(self.warehouse, 'block_wall_height', 2.40)))
            l_tot_op = float(self.warehouse.length_y)
            step_m_op = 1.20 if is_panel_sub_op else 1.00
            pen_rib_op = QPen(QColor("#94A3B8"), 0.25 if is_sheet_op else 0.75)
            if is_sheet_op:
                pen_rib_op.setCosmetic(True)
            for wall in perim_walls:
                w_fac = str(wall.get("facade", "")).upper()
                if not any(t in w_fac for t in targets_up):
                    continue
                seg_idx = wall.get("segment_index", 0)
                for panel in wall.get("panels", []):
                    p_idx = panel.get("panel_index", 0)
                    wid = f"{w_fac}_Seg{seg_idx+1}_Panel{p_idx+1}"
                    if self.warehouse.is_wall_full_sheet(wid):
                        pi0, pi1 = panel["poly"][0], panel["poly"][1]
                        if w_fac in ("NORTE", "SUR"):
                            u0 = min(float(pi0[0]), float(pi1[0])) - half_extent
                            u1 = max(float(pi0[0]), float(pi1[0])) - half_extent
                        else:
                            u0 = min(l_tot_op - float(pi0[1]), l_tot_op - float(pi1[1])) - half_extent
                            u1 = max(l_tot_op - float(pi0[1]), l_tot_op - float(pi1[1])) - half_extent
                        p_tl = to_screen(u0, blk_h_op + 0.02)
                        p_br = to_screen(u1, 0.0)
                        painter.setBrush(QBrush(QColor("#CBD5E1")))
                        pen_fs = QPen(QColor("#475569"), 0.45 if is_sheet_op else 1.1)
                        if is_sheet_op:
                            pen_fs.setCosmetic(True)
                        painter.setPen(pen_fs)
                        painter.drawRect(QRectF(p_tl.x(), p_tl.y(), p_br.x() - p_tl.x(), p_br.y() - p_tl.y()))
                        painter.setPen(pen_rib_op)
                        xr = u0 + step_m_op
                        while xr < u1 - 0.05:
                            painter.drawLine(to_screen(xr, 0.0), to_screen(xr, blk_h_op + 0.02))
                            xr += step_m_op
        for op in placed:
            resolved_pos = (
                self.warehouse.resolve_opening_position(op, perim_walls)
                if hasattr(self.warehouse, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).strip().upper()}
            )
            f_up = str(resolved_pos.get("facade") or op.get("facade", "")).strip().upper()
            is_match = False
            for t_clean in targets_up:
                if "SUR" in t_clean and ("SUR" in f_up or "SOUTH" in f_up or f_up in ("A", "S") or f_up.startswith("EJE A")):
                    is_match = True
                elif "NORTE" in t_clean and ("NORTE" in f_up or "NORTH" in f_up or f_up in ("N",) or f_up.startswith("EJE E")):
                    is_match = True
                elif "PONIENTE" in t_clean and ("PONIENTE" in f_up or "OESTE" in f_up or "WEST" in f_up or f_up in ("1", "W")):
                    is_match = True
                elif "ORIENTE" in t_clean and ("ORIENTE" in f_up or "ESTE" in f_up or "EAST" in f_up or f_up in ("11", "E")):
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

            p_top_l = to_screen(x_m - wm / 2.0, sm + hm)
            p_bot_r = to_screen(x_m + wm / 2.0, sm)
            w_px = p_bot_r.x() - p_top_l.x()
            h_px = p_bot_r.y() - p_top_l.y()
            rect_op = QRectF(p_top_l.x(), p_top_l.y(), w_px, h_px)

            if op_type == "EMERGENCY_DOOR":
                painter.setBrush(QBrush(QColor("#EF4444")))
                p_op = QPen(QColor("#FFFFFF"), 0.45 if is_sheet_op else 1.3)
                if is_sheet_op: p_op.setCosmetic(True)
                painter.setPen(p_op)
                painter.drawRect(rect_op)
                p_bar_l = to_screen(x_m - wm * 0.35, 1.0)
                p_bar_r = to_screen(x_m + wm * 0.35, 1.0)
                p_bar = QPen(QColor("#FFFFFF"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_bar.setCosmetic(True)
                painter.setPen(p_bar)
                painter.drawLine(p_bar_l, p_bar_r)

            elif op_type == "DOCKS":
                painter.setBrush(QBrush(QColor("#1E3A8A")))
                p_dock = QPen(QColor("#38BDF8"), 0.4 if is_sheet_op else 1.2)
                if is_sheet_op: p_dock.setCosmetic(True)
                painter.setPen(p_dock)
                painter.drawRect(rect_op)
                p_lama = QPen(QColor("#2563EB"), 0.3 if is_sheet_op else 0.8)
                if is_sheet_op: p_lama.setCosmetic(True)
                painter.setPen(p_lama)
                for s in range(1, 4):
                    pz = sm + s * (hm / 4.0)
                    painter.drawLine(to_screen(x_m - wm / 2.0, pz), to_screen(x_m + wm / 2.0, pz))

            elif op_type == "RAPID_DOOR":
                painter.setBrush(QBrush(QColor("#7E22CE")))
                p_rap = QPen(QColor("#C084FC"), 0.4 if is_sheet_op else 1.2)
                if is_sheet_op: p_rap.setCosmetic(True)
                painter.setPen(p_rap)
                painter.drawRect(rect_op)

            elif op_type == "KNOCK_OUT":
                painter.setBrush(QBrush(QColor(245, 158, 11, 35)))
                p_ko = QPen(QColor("#EF4444"), 0.4 if is_sheet_op else 1.4, Qt.PenStyle.DashLine)
                if is_sheet_op: p_ko.setCosmetic(True)
                painter.setPen(p_ko)
                painter.drawRect(rect_op)
                painter.drawLine(rect_op.topLeft(), rect_op.bottomRight())
                painter.drawLine(rect_op.bottomLeft(), rect_op.topRight())
                w_pit_m = min(2.15, wm * 0.72)
                p_pit_tl = to_screen(x_m - w_pit_m / 2.0, 0.0)
                p_pit_br = to_screen(x_m + w_pit_m / 2.0, -0.45)
                painter.drawPolyline([
                    QPointF(p_pit_tl.x(), p_pit_tl.y()),
                    QPointF(p_pit_tl.x(), p_pit_br.y()),
                    QPointF(p_pit_br.x(), p_pit_br.y()),
                    QPointF(p_pit_br.x(), p_pit_tl.y()),
                ])

            elif op_type == "WINDOW":
                painter.setBrush(QBrush(QColor("#38BDF8")))
                p_win = QPen(QColor("#BAE6FD"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_win.setCosmetic(True)
                painter.setPen(p_win)
                painter.drawRect(rect_op)
                if wm >= 1.5:
                    p_mul = QPen(QColor("#0284C7"), 0.3 if is_sheet_op else 0.8)
                    if is_sheet_op: p_mul.setCosmetic(True)
                    painter.setPen(p_mul)
                    mid_pt_x = (p_top_l.x() + p_bot_r.x()) / 2.0
                    painter.drawLine(QPointF(mid_pt_x, p_top_l.y()), QPointF(mid_pt_x, p_bot_r.y()))

            elif op_type == "LOUVER":
                painter.setBrush(QBrush(QColor("#64748B")))
                p_louv = QPen(QColor("#94A3B8"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_louv.setCosmetic(True)
                painter.setPen(p_louv)
                painter.drawRect(rect_op)
                p_bl = QPen(QColor("#334155"), 0.3 if is_sheet_op else 0.8)
                if is_sheet_op: p_bl.setCosmetic(True)
                painter.setPen(p_bl)
                for s in range(1, 5):
                    pz = sm + s * (hm / 5.0)
                    painter.drawLine(to_screen(x_m - wm / 2.0, pz), to_screen(x_m + wm / 2.0, pz))

            elif op_type == "EXHAUST":
                painter.setBrush(QBrush(QColor("#059669")))
                p_ex = QPen(QColor("#10B981"), 0.35 if is_sheet_op else 1.2)
                if is_sheet_op: p_ex.setCosmetic(True)
                painter.setPen(p_ex)
                painter.drawRect(rect_op)
                painter.setBrush(QBrush(QColor("#064E3B")))
                r_c = min(w_px, h_px) * 0.4
                painter.drawEllipse(rect_op.center(), r_c, r_c)

            else:
                c_hex = op.get("color_hex", "#38bdf8")
                painter.setBrush(QBrush(QColor(c_hex)))
                p_def = QPen(QColor("#FFFFFF"), 0.35 if is_sheet_op else 1.0)
                if is_sheet_op: p_def.setCosmetic(True)
                painter.setPen(p_def)
                painter.drawRect(rect_op)

        painter.restore()


    def _draw_grid_verticals(self, painter: QPainter, to_screen, scale, x_offset, grids_list, parapet_z, bot_z, total_w=None):
        """Lineas de ejes estructurales verticales con burbujas en la parte superior y cotas estilo Revit/planta."""
        if not grids_list:
            return

        painter.save()
        is_sheet = getattr(self, 'is_sheet_mode', False)
        is_light = getattr(self, 'is_light', True)
        grid_pen = QPen(QColor("#DC2626"), 0.4 if is_sheet else 1.0, Qt.PenStyle.DashDotLine)
        grid_pen.setCosmetic(True)

        dim_pen = QPen(QColor("#0F172A") if is_light else QColor("#CBD5E1"), 0.5 if is_sheet else 1.0)
        dim_pen.setCosmetic(True)

        witness_pen = QPen(QColor("#94A3B8"), 0.3 if is_sheet else 0.8)
        witness_pen.setCosmetic(True)

        text_col = QColor("#0F172A") if is_light else QColor("#CBD5E1")
        bg_col = QColor("#FFFFFF") if is_light else QColor("#18283A")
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

        y_bldg_top = to_screen(0, parapet_z).y()
        y_int = y_bldg_top - (24.0 if is_sheet else 110.0)
        y_tot = y_bldg_top - (35.0 if is_sheet else 160.0)
        y_bubble = y_bldg_top - (46.0 if is_sheet else 210.0)
        tick_sz = 1.2 if is_sheet else 3.5
        radius = 4.5 if is_sheet else 13.0

        # 1. Ejes verticales (Lineas rojas desde la burbuja superior hasta la cimentacion)
        painter.setPen(grid_pen)
        grid_xs = []
        col_grids_fg = grids_list[1:-1] if ("tilt" in str(getattr(self.warehouse, 'wall_system', 'tilt')).lower() and len(grids_list) > 2) else grids_list
        for g in col_grids_fg:
            xm = x_offset + g.coordinate
            xs = to_screen(xm, 0).x()
            pt_bot = to_screen(xm, bot_z - 0.8)
            grid_xs.append((xs, g))
            painter.drawLine(QPointF(xs, y_bubble), QPointF(xs, pt_bot.y()))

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
        font = QFont("Arial" if is_sheet else "Segoe UI", -1, QFont.Weight.Bold)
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

    def _draw_dimension_line(self, painter: QPainter, to_screen, x0_m, x1_m, z_m, label, witness_top_z=None):
        """Cota horizontal con terminaciones a 45° tipo Revit/AutoCAD"""
        painter.save()
        is_light = getattr(self, 'is_light', True)
        dim_pen = QPen(QColor("#64748B") if is_light else QColor("#6990AB"), 1)
        dim_pen.setCosmetic(True)
        painter.setPen(dim_pen)

        pt0 = to_screen(x0_m, z_m)
        pt1 = to_screen(x1_m, z_m)

        # Líneas de referencia verticales (witness lines)
        if witness_top_z is not None:
            w0 = to_screen(x0_m, witness_top_z)
            w1 = to_screen(x1_m, witness_top_z)
            witness_pen = QPen(QColor("#CBD5E1") if is_light else QColor("#3F6183"), 1, Qt.PenStyle.DashLine)
            painter.setPen(witness_pen)
            painter.drawLine(w0, QPointF(pt0.x(), pt0.y() + 6))
            painter.drawLine(w1, QPointF(pt1.x(), pt1.y() + 6))
            painter.setPen(dim_pen)

        # Línea de cota horizontal
        painter.drawLine(pt0, pt1)

        # Ticks a 45° en extremos
        tick_len = 5
        painter.drawLine(QPointF(pt0.x() - tick_len, pt0.y() + tick_len), QPointF(pt0.x() + tick_len, pt0.y() - tick_len))
        painter.drawLine(QPointF(pt1.x() - tick_len, pt1.y() + tick_len), QPointF(pt1.x() + tick_len, pt1.y() - tick_len))

        # Texto con cápsula/badge para no traslaparse con otros elementos
        mid_x = (pt0.x() + pt1.x()) / 2.0
        badge_w = 170
        badge_h = 22
        badge_rect = QRectF(mid_x - badge_w / 2.0, pt0.y() - badge_h / 2.0, badge_w, badge_h)
        badge_bg = QColor("#FFFFFF") if is_light else QColor("#18283A")
        badge_bdr = QColor("#CBD5E1") if is_light else QColor("#254467")
        badge_fg = QColor("#0F172A") if is_light else QColor("#BFD1E5")
        painter.setBrush(QBrush(badge_bg))
        painter.setPen(QPen(badge_bdr, 1))
        painter.drawRoundedRect(badge_rect, 4, 4)

        painter.setPen(badge_fg)
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()

    def render_section_to_sheet(self, painter: QPainter, center_x: float, ground_y: float, scale_factor: float, section_type: str = "transverse", is_light: bool = True):
        """Renderiza una sección oficial (transversal o longitudinal) a escala milimétrica de lámina."""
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
            parapet_z = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=self.warehouse.clear_height + 2.0)
            bot_z = self.warehouse.get_level_elevation(self.warehouse.wall_base_level, default=self.warehouse.base_level_offset)
            grids_dict = self.warehouse.calculate_grids()
            if section_type.lower().startswith("trans"):
                w = min(self.warehouse.width_x, self.warehouse.length_y)
                grids_key = "Grids_Y" if self.warehouse.length_y <= self.warehouse.width_x else "Grids_X"
                grids = grids_dict.get(grids_key, [])
            else:
                w = max(self.warehouse.width_x, self.warehouse.length_y)
                grids_key = "Grids_X" if self.warehouse.width_x >= self.warehouse.length_y else "Grids_Y"
                grids = grids_dict.get(grids_key, [])
            self._draw_grid_verticals(painter, to_screen, scale_factor, -w/2.0, grids, parapet_z + 1.0, bot_z, total_w=w)
            self._draw_levels(painter, to_screen, scale_factor, w, levels)
            painter.restore()
            self.is_sheet_mode = old_sheet
            self.is_light = old_light
            return

        if section_type.lower().startswith("trans"):
            w = min(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_Y" if self.warehouse.length_y <= self.warehouse.width_x else "Grids_X"
            self._draw_transverse_section(painter, to_screen, scale_factor, w, grids_key, levels)
        else:
            w = max(self.warehouse.width_x, self.warehouse.length_y)
            grids_key = "Grids_X" if self.warehouse.width_x >= self.warehouse.length_y else "Grids_Y"
            self._draw_longitudinal_section(painter, to_screen, scale_factor, w, grids_key, levels)

        # Tags de Documentación (R, F, W)
        if getattr(self, 'show_doc_tags', True):
            try:
                self._draw_doc_tags_section(painter, to_screen, w, section_type.lower().startswith("trans"))
            except Exception as e_tag:
                print("[ElevationView] Error dibujando tags de documentación:", e_tag)
        painter.restore()

        self.is_sheet_mode = old_sheet
        self.is_light = old_light

    def _draw_doc_tags_section(self, painter: QPainter, to_screen, w: float, is_trans: bool):
        """Tags de documentación en corte: cubierta, firme y muros perimetrales."""
        from src.ui.doc_tags import DocTagRegistry, TagPlacer, draw_doc_tag
        wh = self.warehouse
        reg = DocTagRegistry(wh)
        is_sheet = getattr(self, 'is_sheet_mode', False)
        placer = TagPlacer()
        L = 8.0 if is_sheet else 34.0
        half_w = w / 2.0

        z_libre = wh.get_level_elevation("ALTURA LIBRE", default=wh.clear_height)
        sys_name = getattr(wh, 'roof_structural_system', "Armaduras + Joist")
        struct_depth = getattr(wh, 'main_beam_depth', 1.20) if "Armadura" in sys_name else getattr(wh, 'secondary_beam_depth', 0.50)
        slope = wh.slope_percent / 100.0
        rise = half_w * slope if is_trans else (min(wh.width_x, wh.length_y) / 2.0 * slope)
        ridge = wh.get_level_elevation("NSC - ROOF PLAN", default=(z_libre + struct_depth + rise))
        eaves = ridge - rise
        found = wh.get_level_elevation(wh.wall_base_level, default=wh.base_level_offset)

        parapet_h = getattr(wh, 'parapet_height', 0.6096)
        parapet_z = ridge + parapet_h
        y_bldg_top = to_screen(0, parapet_z).y()
        # Tags de cubierta alineados en la parte superior, por fuera del modelo (sin meterse a la nave)
        y_tag_roof = y_bldg_top - (8.5 if is_sheet else 40.0)

        # 1. Cubierta: líder vertical apuntando a la cubierta desde arriba por fuera del modelo
        x_r = -half_w * 0.65
        z_r = (eaves + (half_w - abs(x_r)) * slope) if is_trans else ridge
        tgt_r = to_screen(x_r, z_r)
        anc_r = QPointF(tgt_r.x(), y_tag_roof)
        draw_doc_tag(painter, tgt_r, anc_r, reg.roof_key, is_sheet, placer=placer, push_dir=(0.0, -1.0))

        # 1.b Paso de Gato (Catwalk): tag CW-01 con líder vertical desde arriba
        if getattr(wh, 'catwalk_modeled', False):
            cw_key = getattr(reg, 'cw_key', None) or "CW-01"
            cw_w = max(0.20, float(getattr(wh, 'catwalk_width', 0.60) or 0.60))
            sep_cw = (
                wh.get_catwalk_separation_distance()
                if hasattr(wh, 'get_catwalk_separation_distance')
                else float(getattr(wh, 'catwalk_separation', 1.20) or 1.20)
            )
            if is_trans:
                x_cw_tag = -half_w + sep_cw + cw_w / 2.0
                z_cw_tag = (eaves + (half_w - abs(x_cw_tag)) * slope) + 0.15
            else:
                x_cw_tag = -half_w * 0.35
                z_cw_tag = ridge + 0.15
            tgt_cw = to_screen(x_cw_tag, z_cw_tag)
            anc_cw = QPointF(tgt_cw.x(), y_tag_roof)
            draw_doc_tag(painter, tgt_cw, anc_cw, cw_key, is_sheet, placer=placer, push_dir=(0.0, -1.0))

        # 2. Firme: líder vertical recto desde arriba hacia la losa
        firmes = wh.get_firmes() if hasattr(wh, 'get_firmes') else getattr(wh, 'firmes', [])
        f_key = reg.firme_key(firmes[0]) if firmes else None
        if f_key:
            x_f = half_w * 0.35
            tgt_f = to_screen(x_f, -0.05)
            anc_f = QPointF(tgt_f.x(), to_screen(x_f, z_libre * 0.25).y())
            draw_doc_tag(painter, tgt_f, anc_f, f_key, is_sheet, placer=placer, push_dir=(0.0, -1.0))

        # 3. Muros: al centro sobre el muro del fondo (mismo criterio que en elevaciones, sin líder)
        keys = reg.wall_keys
        items = []
        z_wall_center = (max(0.0, float(found)) + eaves) / 2.0
        if "main" in keys:
            items.append((keys["main"], z_wall_center))
        else:
            is_panel = "panel" in str(getattr(wh, 'lamina_wall_subtype', 'Lámina')).lower()
            blk_h = (found + float(getattr(wh, 'dala_height', 0.30))) if is_panel else min(eaves - 0.15, max(0.20, float(getattr(wh, 'block_wall_height', 2.40))))
            if "lower" in keys:
                items.append((keys["lower"], (max(0.0, float(found)) + blk_h) / 2.0))
            if "upper" in keys:
                items.append((keys["upper"], (blk_h + eaves) / 2.0))
        
        # Centrado en el claro horizontal (x = 0.0 o bay más céntrico libre de vanos)
        x_wall_cand = 0.0
        for key, z in items:
            anc = to_screen(x_wall_cand, z)
            draw_doc_tag(painter, target=None, anchor=anc, text=key, is_sheet=is_sheet, placer=None)

        # 4. Vanos en muro de fondo (alineados en la parte inferior como en las elevaciones)
        lowest_z = min(0.0, float(found))
        tag_row_y = to_screen(0.0, lowest_z).y() + (6.5 if is_sheet else 32.0)

        facade_targets = ("PONIENTE", "ORIENTE", "OESTE", "ESTE", "WEST", "EAST") if is_trans else ("NORTE", "SUR", "NORTH", "SOUTH")
        perim_walls_op = wh.calculate_perimeter_walls() if hasattr(wh, 'calculate_perimeter_walls') else []

        bottom_ops = []
        top_ops = []
        for op in getattr(wh, 'placed_wall_openings', []) or []:
            resolved_pos = (
                wh.resolve_opening_position(op, perim_walls_op)
                if hasattr(wh, 'resolve_opening_position')
                else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "")).strip().upper()}
            )
            f_up = str(resolved_pos.get("facade") or op.get("facade", "")).strip().upper()
            if not any(t in f_up for t in facade_targets):
                continue
            op_type = str(op.get("opening_type", ""))
            if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                continue
            key = reg.opening_key(op)
            if not key:
                continue
            dist = float(resolved_pos.get("dist", op.get("dist", 0.0)))
            x_m = -half_w + dist
            sm = 0.0 if op_type in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT", "KNOCKOUT", "KO") else float(op.get("sill_m", 0.0))
            hm = float(op.get("height_m", 2.2))

            op_t_upper = op_type.upper()
            if op_t_upper in ("WINDOW", "LOUVER", "EXHAUST", "EXTRACTOR") or "WINDOW" in op_t_upper or "EXHAUST" in op_t_upper or "LOUVER" in op_t_upper or key.startswith("V-") or key.startswith("EX-") or key.startswith("LO-"):
                top_ops.append({
                    "x_m": x_m,
                    "z_tgt": sm + hm * 0.50,
                    "key": key,
                })
            else:
                bottom_ops.append({
                    "x_m": x_m,
                    "z_tgt": sm + hm * 0.35,
                    "key": key,
                })

        # Tags superiores de vanos (Ventanas y Extractores) alineados con los tags arriba de la cubierta (y_tag_roof)
        top_ops.sort(key=lambda item: item["x_m"])
        for elem in top_ops:
            tgt = to_screen(elem["x_m"], elem["z_tgt"])
            anc = QPointF(tgt.x(), y_tag_roof)
            draw_doc_tag(painter, tgt, anc, elem["key"], is_sheet, placer=placer, push_dir=(0.0, -1.0))

        bottom_ops.sort(key=lambda item: item["x_m"])
        tier_last_sec = {}
        min_sp_sec = 8.5 if is_sheet else 36.0
        step_t_sec = 5.0 if is_sheet else 22.0

        for elem in bottom_ops:
            c_tier = 0
            x_coord = to_screen(elem["x_m"], 0.0).x()
            for t in (0, 1):
                if abs(x_coord - tier_last_sec.get(t, -999999.0)) >= min_sp_sec:
                    c_tier = t
                    break
            else:
                c_tier = 1
            tier_last_sec[c_tier] = x_coord

            tgt = to_screen(elem["x_m"], elem["z_tgt"])
            anc = QPointF(tgt.x(), tag_row_y + c_tier * step_t_sec)
            draw_doc_tag(painter, tgt, anc, elem["key"], is_sheet, placer=placer, push_dir=(0.0, 1.0))


class SectionCardWidget(QFrame):
    """
    Tarjeta individual para mostrar un corte (Transversal o Longitudinal) con su barra de título y controles de zoom/encuadre.
    """
    def __init__(self, view_mode: int, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(120, 100)
        self.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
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

        btn_style = """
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
        """

        btn_center = QPushButton(" Centrar", header_frame)
        btn_center.setIcon(get_lucide_icon("focus", "#BFD1E5", 12))
        btn_center.setIconSize(QSize(12, 12))
        btn_center.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_center.setStyleSheet(btn_style)
        h_layout.addWidget(btn_center)

        btn_zin = QPushButton(header_frame)
        btn_zin.setIcon(get_lucide_icon("zoom-in", "#BFD1E5", 12))
        btn_zin.setIconSize(QSize(12, 12))
        btn_zin.setToolTip("Acercar Zoom")
        btn_zin.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_zin.setStyleSheet(btn_style)
        h_layout.addWidget(btn_zin)

        btn_zout = QPushButton(header_frame)
        btn_zout.setIcon(get_lucide_icon("zoom-out", "#BFD1E5", 12))
        btn_zout.setIconSize(QSize(12, 12))
        btn_zout.setToolTip("Alejar Zoom")
        btn_zout.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_zout.setStyleSheet(btn_style)
        h_layout.addWidget(btn_zout)

        self.header_frame = header_frame
        self.lbl_title = lbl_title
        self.btn_center = btn_center
        self.btn_zin = btn_zin
        self.btn_zout = btn_zout
        layout.addWidget(header_frame)

        self.canvas = ElevationView(self, fixed_view_mode=view_mode)
        btn_center.clicked.connect(self.canvas.fit_to_view)
        btn_zin.clicked.connect(lambda: self.canvas._zoom(1.25))
        btn_zout.clicked.connect(lambda: self.canvas._zoom(0.80))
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

    def set_warehouse(self, warehouse):
        self.canvas.set_warehouse(warehouse)

    def fit_to_view(self):
        self.canvas.fit_to_view()


class SectionsDualView(QWidget):
    """
    Contenedor principal de la pestaña 'Cortes' dividido en dos vistas simultáneas:
    1. Corte Transversal (Claro / Dos Aguas)
    2. Corte Longitudinal (Crujías / Ejes 1-N)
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

        title = QLabel("CORTES (2 Vistas Simultáneas: Transversal y Longitudinal)", top_bar)
        title.setStyleSheet("font-size: 12px; font-weight: bold; color: #FFFFFF; background: transparent; border: none;")
        tb_layout.addWidget(title)

        hint = QLabel("• Arrastre para mover | Rueda para zoom | Doble clic para encuadrar", top_bar)
        hint.setStyleSheet("font-size: 10px; color: #64748B; background: transparent; border: none;")
        tb_layout.addWidget(hint)

        tb_layout.addStretch()

        btn_fit_all = QPushButton(" Centrar Ambos Cortes", top_bar)
        btn_fit_all.setIcon(get_lucide_icon("maximize-2", "#FFFFFF", 13))
        btn_fit_all.setIconSize(QSize(13, 13))
        btn_fit_all.setCursor(Qt.CursorShape.PointingHandCursor)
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

        # 1. Corte Transversal (Arriba)
        self.card_transversal = SectionCardWidget(0, "Corte Transversal", "Claro Principal / Armadura a Dos Aguas", self)
        grid_layout.addWidget(self.card_transversal, 0, 0)

        # 2. Corte Longitudinal (Abajo)
        self.card_longitudinal = SectionCardWidget(1, "Corte Longitudinal", "Crujías / Ejes Estructurales 1-N", self)
        grid_layout.addWidget(self.card_longitudinal, 1, 0)

        grid_layout.setRowStretch(0, 1)
        grid_layout.setRowStretch(1, 1)

        main_layout.addWidget(grid_widget, stretch=1)

    def set_warehouse(self, warehouse):
        self.warehouse = warehouse
        self.card_transversal.set_warehouse(warehouse)
        self.card_longitudinal.set_warehouse(warehouse)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.fit_all)
        QTimer.singleShot(50, self.fit_all)

    def fit_to_view(self):
        self.fit_all()

    def fit_all(self):
        self.card_transversal.fit_to_view()
        self.card_longitudinal.fit_to_view()

    def set_theme(self, theme_name: str):
        self.is_light = (theme_name == "light")
        for card in (self.card_transversal, self.card_longitudinal):
            if hasattr(card, 'set_theme'):
                card.set_theme(theme_name)

    def render_section_to_sheet(self, painter: QPainter, center_x: float, ground_y: float, scale_factor: float, section_type: str = "transverse", is_light: bool = True):
        """Delega el renderizado en lámina A300 al lienzo de corte."""
        self.card_transversal.canvas.render_section_to_sheet(
            painter, center_x, ground_y, scale_factor, section_type=section_type, is_light=is_light
        )
