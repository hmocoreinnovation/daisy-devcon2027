import math
from typing import List, Tuple, Dict, Any, Optional
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QHBoxLayout, QVBoxLayout, QCheckBox, QMenu,
    QInputDialog, QMessageBox, QScrollArea, QFrame, QLabel
)
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtCore import QTimer, QSize, Qt, QPointF, QRectF, pyqtSignal, QPoint
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPolygonF, QWheelEvent, QMouseEvent
from src.ui.lucide_icons import get_lucide_icon, get_lucide_pixmap
from src.models.config_manager import load_disciplines_config

class Viewport3D(QOpenGLWidget):
    @staticmethod
    def _parse_family_and_type(raw: str) -> Tuple[str, str]:
        if not raw:
            return ("", "")
        raw = str(raw).strip()
        if ":" in raw:
            parts = raw.split(":", 1)
            return (parts[0].strip(), parts[1].strip())
        return (raw, raw)

    """
    Viewport 3D interactivo acelerado por hardware GPU dedicado (OpenGL / Direct3D RHI),
    con proyección isométrica / perspectiva, cámara orbital libre (360° azimut, 0-89° elevación),
    ordenamiento por profundidad (Painter's Algorithm), sombreado con iluminación direccional
    y controles de visualización de estructura/cubierta.
    Soporta Selección Individual de Muros en 3D para emplazamiento interactivo de vanos.
    """
    model_modified = pyqtSignal()
    gpu_ready = pyqtSignal(str)
    column_foundation_clicked = pyqtSignal(str, bool)
    wall_selection_changed = pyqtSignal(int, list)

    def initializeGL(self):
        """Inicializa el contexto OpenGL en la GPU dedicada (NVIDIA T600) y detecta el adaptador activo."""
        try:
            import ctypes
            gl32 = ctypes.windll.opengl32
            glGetString = gl32.glGetString
            glGetString.restype = ctypes.c_char_p
            glGetString.argtypes = [ctypes.c_uint]
            renderer = glGetString(0x1F01)
            if renderer:
                self.gpu_renderer_name = renderer.decode('utf-8', 'ignore')
                self.gpu_ready.emit(self.gpu_renderer_name)
        except Exception:
            pass

    def __init__(self, parent=None):
        super().__init__(parent)

        self.gpu_renderer_name = self._detect_hardware_gpu()
        self.warehouse = None
        self.catalog = None
        self.selected_wall = None
        self.selected_elements = []
        self.selected_element_ids = set()
        self.selected_foundation_columns: set[str] = set()
        self.is_cimentacion_mode_active: bool = False
        self.is_puertas_mode_active: bool = False
        self.show_foundations: bool = True
        self.rendered_polygons = []
        self.press_pos = QPointF()

        # Cache de geometría 3D para alto rendimiento (60+ FPS sin recálculos por frame)
        self._mesh_dirty = True
        self._cached_faces = []
        self._model_center = (40.0, 60.0, 5.0)

        # Camera orbital parameters
        self.azimuth_deg = -35.0    # Horizontal rotation around Z
        self.elevation_deg = 28.0   # Vertical elevation angle
        self.zoom_scale = 3.8       # Screen pixels per meter
        self.pan_offset = QPointF(0, 30)

        # Mouse interaction states
        self.last_mouse_pos = QPointF()
        self.is_orbiting = False
        self.is_panning = False

        # Rendering options
        self.show_structure = True
        self.show_roof = True
        self.show_walls = True
        self.show_columns = True
        self.show_openings = True
        self.show_pluvials = True
        self.show_emergency_radius = True
        self.is_light_theme = True

        # Resaltado interactivo de conceptos de presupuestos
        self.highlight_category: str = ""
        self.highlight_element: str = ""
        self.is_monochromatic: bool = False

        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

        # Construir barra de herramientas y panel inspector lateral derecho
        self._setup_sidebar()
        self._update_sidebar_style()
        self._update_properties_panel()

    def _detect_hardware_gpu(self) -> str:
        """Detecta el adaptador de video y chip gráfico físico (GPU) en Windows."""
        try:
            import winreg
            gpus = []
            base_path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    subkey_name = winreg.EnumKey(key, i)
                    try:
                        with winreg.OpenKey(key, subkey_name) as subkey:
                            desc, _ = winreg.QueryValueEx(subkey, "DriverDesc")
                            if desc and desc not in gpus:
                                gpus.append(desc)
                    except Exception:
                        pass
            if gpus:
                # Priorizar GPU dedicada si existe (NVIDIA o AMD)
                dedicated = [g for g in gpus if any(k in g.lower() for k in ("nvidia", "geforce", "quadro", "t600", "rtx", "amd", "radeon"))]
                return dedicated[0] if dedicated else gpus[0]
        except Exception:
            pass
        return "GPU Hardware Acelerada"

    def set_warehouse(self, warehouse):
        is_new = (self.warehouse is not warehouse)
        self.warehouse = warehouse
        if is_new:
            self.selected_element_ids.clear()
            self.selected_elements.clear()
            self.selected_wall = None
            self.fit_to_view()
        self._mesh_dirty = True
        self._update_properties_panel()
        self.update()

    def set_catalog(self, catalog):
        self.catalog = catalog

    def invalidate_geometry_cache(self):
        """Marca la malla 3D como sucia para forzar el re-cálculo en el siguiente renderizado."""
        self._mesh_dirty = True

    def set_selected_foundation_columns(self, col_ids: list):
        """Actualiza la selección de columnas para cimentación y recrea la malla 3D."""
        self.selected_foundation_columns = set(col_ids) if col_ids else set()
        self._mesh_dirty = True
        self.update()

    def set_cimentacion_mode_active(self, active: bool):
        """Activa o desactiva la vista y selección de cimentaciones en 3D."""
        self.is_cimentacion_mode_active = bool(active)
        self._mesh_dirty = True
        self.update()

    def set_puertas_mode(self, active: bool):
        """Activa o desactiva el modo de selección e implantación de puertas/vanos en 3D."""
        self.is_puertas_mode_active = bool(active)
        if active:
            # Requisito: En los 3 sistemas constructivos, al entrar en la herramienta de puertas,
            # la estructura y la cimentación estarán OFF por default en la barra de vista y visibilidad.
            if hasattr(self, 'btn_toggle_structure') and self.btn_toggle_structure:
                self.btn_toggle_structure.setChecked(False)
                self.show_structure = False
                self.show_columns = False
                self.btn_toggle_structure.setText(" Estructura: OFF")
            if hasattr(self, 'btn_toggle_foundations') and self.btn_toggle_foundations:
                self.btn_toggle_foundations.setChecked(False)
                self.show_foundations = False
                self.btn_toggle_foundations.setText(" Cimentación: OFF")
            self._mesh_dirty = True
        else:
            # Deseleccionar muros al salir del modo Puertas
            self.selected_elements = [e for e in self.selected_elements if e.get("type") != "wall"]
            self.selected_element_ids = {e.get("wall_id") or e.get("id") or e.get("name") for e in self.selected_elements if e.get("type") != "wall"}
            self.selected_wall = None
        walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        wall_ids = [w.get("wall_id") or w.get("id") or "Muro" for w in walls]
        self.wall_selection_changed.emit(len(walls), wall_ids)
        self._update_properties_panel()
        self.update()

    def _on_select_mode_toggled(self, checked):
        if not checked:
            self.selected_wall = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def reset_camera(self):
        self.azimuth_deg = -35.0
        self.elevation_deg = 28.0
        self.pan_offset = QPointF(0, 30)
        self.fit_to_view()
        self.update()

    def _toggle_structure(self):
        self.show_structure = self.btn_toggle_structure.isChecked()
        self.show_columns = self.show_structure
        self.btn_toggle_structure.setText(f" Estructura: {'ON' if self.show_structure else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_roof(self):
        self.show_roof = self.btn_toggle_roof.isChecked()
        self.btn_toggle_roof.setText(f" Techo: {'ON' if self.show_roof else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_walls(self):
        self.show_walls = self.btn_toggle_walls.isChecked()
        self.btn_toggle_walls.setText(f" Muros: {'ON' if self.show_walls else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_foundations(self):
        self.show_foundations = self.btn_toggle_foundations.isChecked()
        self.btn_toggle_foundations.setText(f" Cimentación: {'ON' if self.show_foundations else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_openings(self):
        self.show_openings = self.btn_toggle_openings.isChecked()
        self.btn_toggle_openings.setText(f" Puertas: {'ON' if self.show_openings else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_pluvials(self):
        self.show_pluvials = self.btn_toggle_pluvials.isChecked()
        self.btn_toggle_pluvials.setText(f" Pluviales: {'ON' if self.show_pluvials else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def _toggle_emergency_radius(self):
        self.show_emergency_radius = self.btn_toggle_radius.isChecked()
        self.btn_toggle_radius.setText(f" Radio 40m: {'ON' if self.show_emergency_radius else 'OFF'}")
        self._mesh_dirty = True
        self.update()

    def set_theme(self, theme_name: str):
        """Ajusta colores y tema visual en 3D (light o dark)"""
        self.is_light_theme = (theme_name == "light")
        self._mesh_dirty = True
        self._update_sidebar_style()
        self._update_sidebar_toggle_style()
        self.update()

    def _setup_sidebar(self):
        """Construye la barra de herramientas y panel de control/propiedades del lado derecho."""
        self.sidebar_scroll = QScrollArea(self)
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.sidebar_scroll.setObjectName("sidebar3D")

        self.sidebar_content = QWidget()
        self.sidebar_layout = QVBoxLayout(self.sidebar_content)
        self.sidebar_layout.setContentsMargins(8, 8, 8, 8)
        self.sidebar_layout.setSpacing(10)

        # -------------------------------------------------------------
        # 1. BLOQUE DE VISTA Y VISIBILIDAD (ENCENDER / APAGAR ELEMENTOS)
        # -------------------------------------------------------------
        self.card_view = QFrame()
        self.card_view.setObjectName("cardView")
        layout_view = QVBoxLayout(self.card_view)
        layout_view.setContentsMargins(8, 8, 8, 8)
        layout_view.setSpacing(5)

        lbl_view_title = QLabel("VISTA Y VISIBILIDAD")
        lbl_view_title.setObjectName("sectionHeader")
        layout_view.addWidget(lbl_view_title)

        cam_row = QHBoxLayout()
        cam_row.setSpacing(4)
        self.btn_reset = QPushButton(" Isométrica")
        self.btn_reset.setIcon(get_lucide_icon("home", "#CBD5E1", 16))
        self.btn_reset.setIconSize(QSize(16, 16))
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self.reset_camera)
        cam_row.addWidget(self.btn_reset)

        self.btn_fit = QPushButton(" Centrar")
        self.btn_fit.setIcon(get_lucide_icon("focus", "#CBD5E1", 16))
        self.btn_fit.setIconSize(QSize(16, 16))
        self.btn_fit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fit.clicked.connect(self.fit_to_view)
        cam_row.addWidget(self.btn_fit)
        layout_view.addLayout(cam_row)

        self.btn_toggle_structure = QPushButton(" Estructura: ON")
        self.btn_toggle_structure.setIcon(get_lucide_icon("construction", "#CBD5E1", 16))
        self.btn_toggle_structure.setIconSize(QSize(16, 16))
        self.btn_toggle_structure.setCheckable(True)
        self.btn_toggle_structure.setChecked(True)
        self.btn_toggle_structure.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_structure.clicked.connect(self._toggle_structure)
        layout_view.addWidget(self.btn_toggle_structure)

        self.btn_toggle_roof = QPushButton(" Techo: ON")
        self.btn_toggle_roof.setIcon(get_lucide_icon("warehouse", "#CBD5E1", 16))
        self.btn_toggle_roof.setIconSize(QSize(16, 16))
        self.btn_toggle_roof.setCheckable(True)
        self.btn_toggle_roof.setChecked(True)
        self.btn_toggle_roof.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_roof.clicked.connect(self._toggle_roof)
        layout_view.addWidget(self.btn_toggle_roof)

        self.btn_toggle_walls = QPushButton(" Muros: ON")
        self.btn_toggle_walls.setIcon(get_lucide_icon("brick-wall", "#CBD5E1", 16))
        self.btn_toggle_walls.setIconSize(QSize(16, 16))
        self.btn_toggle_walls.setCheckable(True)
        self.btn_toggle_walls.setChecked(True)
        self.btn_toggle_walls.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_walls.clicked.connect(self._toggle_walls)
        layout_view.addWidget(self.btn_toggle_walls)

        self.btn_toggle_foundations = QPushButton(" Cimentación: ON")
        self.btn_toggle_foundations.setIcon(get_lucide_icon("foundation", "#CBD5E1", 16))
        self.btn_toggle_foundations.setIconSize(QSize(16, 16))
        self.btn_toggle_foundations.setCheckable(True)
        self.btn_toggle_foundations.setChecked(True)
        self.btn_toggle_foundations.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_foundations.clicked.connect(self._toggle_foundations)
        layout_view.addWidget(self.btn_toggle_foundations)

        self.btn_toggle_openings = QPushButton(" Puertas: ON")
        self.btn_toggle_openings.setIcon(get_lucide_icon("door-closed", "#CBD5E1", 16))
        self.btn_toggle_openings.setIconSize(QSize(16, 16))
        self.btn_toggle_openings.setCheckable(True)
        self.btn_toggle_openings.setChecked(True)
        self.btn_toggle_openings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_openings.clicked.connect(self._toggle_openings)
        layout_view.addWidget(self.btn_toggle_openings)

        self.btn_toggle_pluvials = QPushButton(" Pluviales: ON")
        self.btn_toggle_pluvials.setIcon(get_lucide_icon("droplets", "#CBD5E1", 16))
        self.btn_toggle_pluvials.setIconSize(QSize(16, 16))
        self.btn_toggle_pluvials.setCheckable(True)
        self.btn_toggle_pluvials.setChecked(True)
        self.btn_toggle_pluvials.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_pluvials.clicked.connect(self._toggle_pluvials)
        layout_view.addWidget(self.btn_toggle_pluvials)

        self.btn_toggle_radius = QPushButton(" Radio 40m: ON")
        self.btn_toggle_radius.setIcon(get_lucide_icon("shield-alert", "#CBD5E1", 16))
        self.btn_toggle_radius.setIconSize(QSize(16, 16))
        self.btn_toggle_radius.setCheckable(True)
        self.btn_toggle_radius.setChecked(True)
        self.btn_toggle_radius.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_radius.clicked.connect(self._toggle_emergency_radius)
        layout_view.addWidget(self.btn_toggle_radius)

        self.sidebar_layout.addWidget(self.card_view)

        # -------------------------------------------------------------
        # 2. BLOQUE DE PROPIEDADES DE ELEMENTOS
        # -------------------------------------------------------------
        self.card_props = QFrame()
        self.card_props.setObjectName("cardProps")
        layout_props = QVBoxLayout(self.card_props)
        layout_props.setContentsMargins(8, 8, 8, 8)
        layout_props.setSpacing(6)

        lbl_props_header = QLabel("PROPIEDADES DEL ELEMENTO")
        lbl_props_header.setObjectName("sectionHeader")
        layout_props.addWidget(lbl_props_header)

        self.lbl_prop_title = QLabel("Ningún elemento seleccionado")
        self.lbl_prop_title.setStyleSheet("font-weight: bold; font-size: 11px;")
        self.lbl_prop_title.setWordWrap(True)
        layout_props.addWidget(self.lbl_prop_title)

        self.lbl_prop_info = QLabel("Haz clic en un elemento para inspeccionar sus propiedades.\n\n Mantén presionado SHIFT para seleccionar múltiples elementos.")
        self.lbl_prop_info.setStyleSheet("font-size: 11px; line-height: 1.35;")
        self.lbl_prop_info.setWordWrap(True)
        layout_props.addWidget(self.lbl_prop_info)

        self.btn_clear_sel = QPushButton(" Limpiar Selección")
        self.btn_clear_sel.setIcon(get_lucide_icon("x", "#CBD5E1", 16))
        self.btn_clear_sel.setIconSize(QSize(16, 16))
        self.btn_clear_sel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_sel.clicked.connect(self.clear_selection)
        self.btn_clear_sel.setVisible(False)
        layout_props.addWidget(self.btn_clear_sel)

        self.sidebar_layout.addWidget(self.card_props)

        self.sidebar_layout.addStretch()
        self.sidebar_scroll.setWidget(self.sidebar_content)

        # Pestaña anclada para desplegar o contraer la barra lateral (como la pestaña de la barra izquierda)
        self.btn_sidebar_toggle = QPushButton(self)
        self.btn_sidebar_toggle.setIcon(get_lucide_icon("chevron-left", "#254467", 13))
        self.btn_sidebar_toggle.setIconSize(QSize(13, 13))
        self.btn_sidebar_toggle.setFixedSize(20, 64)
        self.btn_sidebar_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sidebar_toggle.setToolTip("Contraer barra de herramientas 3D")
        self.btn_sidebar_toggle.clicked.connect(self.toggle_sidebar)
        self._update_sidebar_toggle_style()

        # Barra de herramientas lateral contraída por default
        self.sidebar_scroll.setVisible(False)
        self._reposition_sidebar_toggle_tab()

    def toggle_sidebar(self):
        """Conmuta la visibilidad de la barra de herramientas derecha en 3D"""
        if not hasattr(self, 'sidebar_scroll'):
            return
        make_visible = self.sidebar_scroll.isHidden()
        self.sidebar_scroll.setVisible(make_visible)
        self._reposition_sidebar_toggle_tab()
        self.fit_to_view()
        self.update()

    def _reposition_sidebar_toggle_tab(self):
        """Ubica la pestaña de contraer/desplegar anclada al borde izquierdo de la barra lateral derecha"""
        if not hasattr(self, 'btn_sidebar_toggle') or not hasattr(self, 'sidebar_scroll'):
            return

        is_visible = not self.sidebar_scroll.isHidden()
        self.btn_sidebar_toggle.setText("▶" if is_visible else "◀")
        self.btn_sidebar_toggle.setToolTip(
            "Contraer barra de herramientas 3D" if is_visible else "Desplegar barra de herramientas 3D"
        )

        tab_w = self.btn_sidebar_toggle.width()
        tab_h = self.btn_sidebar_toggle.height()

        if is_visible:
            # Anclada al borde izquierdo de la barra lateral
            x = self.sidebar_scroll.x() - tab_w + 1
            y = self.sidebar_scroll.y() + (self.sidebar_scroll.height() - tab_h) // 2
        else:
            # Barra contraída: anclada al borde derecho del viewport
            x = self.width() - tab_w
            y = (self.height() - tab_h) // 2

        self.btn_sidebar_toggle.move(x, y)
        self.btn_sidebar_toggle.raise_()

    def _update_sidebar_toggle_style(self):
        """Estilo visual de la pestaña de contraer/desplegar adaptado al tema actual (Light / Dark)"""
        if not hasattr(self, 'btn_sidebar_toggle'):
            return
        is_light = getattr(self, 'is_light_theme', True)
        bg_col = "#FFFFFF" if is_light else "#18283A"
        border_col = "#CBD5E1" if is_light else "#254467"
        text_col = "#254467" if is_light else "#BFD1E5"

        self.btn_sidebar_toggle.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg_col};
                color: {text_col};
                border: 1.5px solid {border_col};
                border-right: none;
                border-top-left-radius: 8px;
                border-bottom-left-radius: 8px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding-right: 1px;
            }}
            QPushButton:hover {{
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }}
        """)

    def _update_sidebar_style(self):
        """Aplica el tema visual (Light / Dark) a la barra lateral de herramientas 3D."""
        if not hasattr(self, 'sidebar_scroll') or not self.sidebar_scroll:
            return

        is_light = getattr(self, 'is_light_theme', True)
        if is_light:
            bg_sidebar = "rgba(248, 250, 252, 0.96)"
            border_sidebar = "#CBD5E1"
            bg_card = "#FFFFFF"
            border_card = "#CBD5E1"
            text_header = "#254467"
            text_body = "#334155"
            btn_bg = "#FFFFFF"
            btn_border = "#CBD5E1"
            btn_text = "#1E293B"
            btn_hover_bg = "#F1F5F9"
            btn_hover_border = "#E65A28"
            btn_hover_text = "#E65A28"
            btn_checked_bg = "#E65A28"
            btn_checked_text = "#FFFFFF"
        else:
            bg_sidebar = "rgba(14, 23, 36, 0.95)"
            border_sidebar = "#254467"
            bg_card = "#18283A"
            border_card = "#254467"
            text_header = "#FA6A36"
            text_body = "#BFD1E5"
            btn_bg = "rgba(37, 68, 103, 0.92)"
            btn_border = "#3F6183"
            btn_text = "#BFD1E5"
            btn_hover_bg = "#3F6183"
            btn_hover_border = "#E65A28"
            btn_hover_text = "#FFFFFF"
            btn_checked_bg = "#E65A28"
            btn_checked_text = "#FFFFFF"

        self.sidebar_scroll.setStyleSheet(f"""
            QScrollArea#sidebar3D {{
                background-color: {bg_sidebar};
                border: 1px solid {border_sidebar};
                border-radius: 8px;
            }}
            QScrollArea#sidebar3D > QWidget > QWidget {{
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: {border_sidebar};
                min-height: 20px;
                border-radius: 3px;
            }}
        """)

        card_qss = f"""
            QFrame {{
                background-color: {bg_card};
                border: 1px solid {border_card};
                border-radius: 6px;
            }}
            QLabel#sectionHeader {{
                color: {text_header};
                font-size: 11px;
                font-weight: bold;
                border-bottom: 1.5px solid {text_header};
                padding-bottom: 3px;
                margin-bottom: 2px;
            }}
            QLabel {{
                color: {text_body};
            }}
            QPushButton {{
                background-color: {btn_bg};
                color: {btn_text};
                border: 1px solid {btn_border};
                border-radius: 5px;
                padding: 4px 7px;
                font-weight: 600;
                font-size: 11px;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {btn_hover_bg};
                border-color: {btn_hover_border};
                color: {btn_hover_text};
            }}
            QPushButton:checked {{
                background-color: {btn_checked_bg};
                color: {btn_checked_text};
                border-color: #FF6E38;
            }}
            QPushButton:disabled {{
                background-color: rgba(148, 163, 184, 0.12);
                color: #94A3B8;
                border-color: rgba(148, 163, 184, 0.2);
            }}
        """
        self.card_view.setStyleSheet(card_qss)
        self.card_props.setStyleSheet(card_qss)
        if hasattr(self, 'card_vanos'):
            self.card_vanos.setStyleSheet(card_qss)

    def _update_properties_panel(self):
        """Actualiza el texto y estado del panel de propiedades según los elementos seleccionados."""
        if not hasattr(self, 'lbl_prop_title'):
            return

        total_sel = len(self.selected_elements)
        self.btn_clear_sel.setVisible(total_sel > 0)

        if total_sel == 0:
            self.lbl_prop_title.setText("Ningún elemento seleccionado")
            self.lbl_prop_info.setText("Haz clic en un elemento para ver su información.\n\n Mantén presionado SHIFT para seleccionar varios muros o elementos.")
            has_walls = False
            if hasattr(self, 'lbl_batch_target'):
                self.lbl_batch_target.setText("Selecciona muros para habilitar")
        elif total_sel == 1:
            elem = self.selected_elements[0]
            e_type = elem.get("type", "Elemento")
            if e_type == "wall":
                facade = elem.get("facade", "")
                bay = elem.get("bay", elem.get("segment", 0)) + 1
                piece = elem.get("piece", elem.get("panel", 0)) + 1
                w_len = elem.get("width", 0.0)
                w_id = elem.get("wall_id", "")
                is_tu = "tilt" in (self.warehouse.wall_system.lower() if self.warehouse else "tilt")
                sys_name = "Tilt-up" if is_tu else "Precast"
                h_eaves = getattr(self.warehouse, 'clear_height', 10.0)
                parapet = getattr(self.warehouse, 'parapet_height', 1.2)
                h_tot = h_eaves + parapet
                th = getattr(self.warehouse, 'wall_thickness', 0.20) * 100.0

                ops = self.warehouse.get_openings_on_wall(w_id) if hasattr(self.warehouse, 'get_openings_on_wall') else []
                ops_str = "\n".join([f"  • {op.get('label', op.get('opening_type'))}" for op in ops]) if ops else "  (Sin vanos)"

                self.lbl_prop_title.setText(f"Muro: {w_id}")
                self.lbl_prop_info.setText(
                    f"• Fachada: {facade}\n"
                    f"• Bahía / Eje: {bay} (Pieza {piece})\n"
                    f"• Dimensiones: {w_len:.2f}m × {h_tot:.2f}m\n"
                    f"• Espesor: {th:.0f} cm ({sys_name})\n\n"
                    f"Vanos Instalados:\n{ops_str}"
                )
                has_walls = True
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText(f"Aplicará a: {w_id}")
            elif e_type == "column":
                self.lbl_prop_title.setText(f"{elem.get('name', 'Columna')}")
                self.lbl_prop_info.setText(
                    f"• Tipo: Columna Estructural\n"
                    f"• Sección: {elem.get('size', '50×50 cm')}\n"
                    f"• Altura: {elem.get('height', '10.00 m')}\n"
                    f"• Material: Concreto Armado / Acero"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Solo aplicable a muros")
            elif e_type == "roof":
                slope = getattr(self.warehouse, 'slope_percent', 3.0) if self.warehouse else 3.0
                self.lbl_prop_title.setText(f"{elem.get('name', 'Cubierta')}")
                self.lbl_prop_info.setText(
                    f"• Tipo: Cubierta Metálica Engargolada\n"
                    f"• Pendiente: {slope:.1f}%\n"
                    f"• Sistema: Lámina KR-18 Cal. 24\n"
                    f"• Cumbrera central a dos aguas"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Solo aplicable a muros")
            elif e_type == "structure":
                self.lbl_prop_title.setText(f"{elem.get('name', 'Estructura')}")
                self.lbl_prop_info.setText(
                    f"• Tipo: Armadura / Joist de Acero\n"
                    f"• Perfiles: Ángulos y Canal estructural\n"
                    f"• Apoyo: Sobre columnas y trabes"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Solo aplicable a muros")
            elif e_type == "pluvial":
                self.lbl_prop_title.setText(f"{elem.get('name', 'Pluviales')}")
                self.lbl_prop_info.setText(
                    f"• Tipo: Canalón Pluvial Galvanizado\n"
                    f"• Bajadas BAP perimetrales\n"
                    f"• Desalojo pluvial por gravedad"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Solo aplicable a muros")
            elif e_type == "opening":
                self.lbl_prop_title.setText(f"Vano: {elem.get('label', elem.get('op_type', 'Vano'))}")
                self.lbl_prop_info.setText(
                    f"• Tipo: {elem.get('op_type')}\n"
                    f"• Muro anfitrión: {elem.get('wall_id')}\n"
                    f"• Medidas: {elem.get('width', 0):.2f}m × {elem.get('height', 0):.2f}m"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Vano existente seleccionado")
            elif e_type == "slab":
                f_name = elem.get("name", "Firme de Concreto")
                f_th = float(elem.get("thickness", 0.15))
                f_elev = float(elem.get("elevation", 0.0))
                f_area = float(elem.get("area", 0.0))
                f_vol = float(elem.get("volume", f_area * f_th))
                fam = elem.get("family", "Floor")
                ftype = elem.get("family_type", "Firme Concreto")
                self.lbl_prop_title.setText(f"{f_name}")
                self.lbl_prop_info.setText(
                    f"• Categoría: Suelos (Floors / Slabs)\n"
                    f"• Familia: {fam}\n"
                    f"• Tipo: {ftype}\n"
                    f"• Espesor: {f_th:.2f} m ({f_th * 100:.0f} cm)\n"
                    f"• Elevación: {f_elev:+.2f} m\n"
                    f"• Área: {f_area:,.2f} m²\n"
                    f"• Volumen: {f_vol:,.2f} m³\n"
                    f"• Estado: Modelado 3D Sólido"
                )
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Firme seleccionado")
            else:
                self.lbl_prop_title.setText(f"Elemento 3D ({e_type})")
                self.lbl_prop_info.setText("Elemento arquitectónico del modelo BIM.")
                has_walls = False
                if hasattr(self, 'lbl_batch_target'):
                    self.lbl_batch_target.setText("Solo aplicable a muros")
        else:
            walls = [e for e in self.selected_elements if e.get("type") == "wall"]
            others = [e for e in self.selected_elements if e.get("type") != "wall"]
            total_w = sum(w.get("width", 0.0) for w in walls)
            facades_counts = {}
            for w in walls:
                f = w.get("facade", "Muro")
                facades_counts[f] = facades_counts.get(f, 0) + 1
            facades_str = ", ".join([f"{k} ({v})" for k, v in facades_counts.items()])

            self.lbl_prop_title.setText(f"Multiselección ({total_sel} elementos)")
            self.lbl_prop_info.setText(
                f"• Muros seleccionados: {len(walls)}\n"
                f"• Distribución: {facades_str if facades_str else 'N/A'}\n"
                f"• Longitud total: {total_w:.2f} m\n"
                + (f"• Otros elementos: {len(others)}\n" if others else "")
                + "\nAl hacer clic en una opción abajo, se sembrará en TODOS los muros seleccionados simultáneamente."
            )
            has_walls = (len(walls) > 0)
            if hasattr(self, 'lbl_batch_target'):
                self.lbl_batch_target.setText(f"Aplicará a {len(walls)} muro(s) seleccionado(s)" if has_walls else " No hay muros seleccionados")

        if hasattr(self, 'btn_batch_emergency'):
            self.btn_batch_emergency.setEnabled(has_walls)
            self.btn_batch_dock.setEnabled(has_walls)
            self.btn_batch_rapid.setEnabled(has_walls)
            self.btn_batch_ko.setEnabled(has_walls)
            self.btn_batch_window.setEnabled(has_walls)
            self.btn_batch_extractor.setEnabled(has_walls)
            self.btn_batch_clear.setEnabled(has_walls)

    def clear_selection(self):
        """Limpia la selección actual de elementos."""
        self.selected_element_ids.clear()
        self.selected_elements.clear()
        self.selected_wall = None
        self.wall_selection_changed.emit(0, [])
        self._update_properties_panel()
        self.update()
        self.selected_wall = None
        self._update_properties_panel()
        self.update()

    def fit_to_view(self):
        if not self.warehouse:
            return
        w = self.warehouse.width_x
        l = self.warehouse.length_y
        h = self.warehouse.clear_height + self.warehouse.parapet_height

        diag_m = math.sqrt(w*w + l*l + h*h)
        sidebar_w = 270 if hasattr(self, 'sidebar_scroll') and not self.sidebar_scroll.isHidden() else 0
        avail_w = max(200.0, self.width() - sidebar_w) - 60
        avail_h = self.height() - 60
        avail = min(avail_w, avail_h)
        self.zoom_scale = max(0.8, min(40.0, avail / max(10.0, diag_m)))
        self.pan_offset = QPointF(0, 20)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'sidebar_scroll'):
            sidebar_w = 270
            margin = 8
            self.sidebar_scroll.setGeometry(self.width() - sidebar_w - margin, margin, sidebar_w, self.height() - margin * 2)
            self._reposition_sidebar_toggle_tab()

    def showEvent(self, event):
        super().showEvent(event)
        self._reposition_sidebar_toggle_tab()
        QTimer.singleShot(0, self.fit_to_view)
        QTimer.singleShot(50, self.fit_to_view)

    def mousePressEvent(self, event: QMouseEvent):
        self.last_mouse_pos = event.position()
        self.press_pos = event.position()
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_orbiting = True
        elif event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self.is_panning = True

    def mouseMoveEvent(self, event: QMouseEvent):
        delta = event.position() - self.last_mouse_pos
        self.last_mouse_pos = event.position()

        if self.is_orbiting:
            self.azimuth_deg = (self.azimuth_deg + delta.x() * 0.5) % 360
            self.elevation_deg = max(5.0, min(88.0, self.elevation_deg + delta.y() * 0.5))
            self.update()
        elif self.is_panning:
            self.pan_offset += delta
            self.update()
        else:
            # Hover interactivo si el cursor pasa sobre un elemento seleccionable (filtrado según modo activo)
            pos = event.position()
            is_over_interactive = False
            is_puertas = getattr(self, 'is_puertas_mode_active', False)
            is_cimentacion = getattr(self, 'is_cimentacion_mode_active', False)
            if is_puertas or is_cimentacion:
                for item in reversed(getattr(self, 'rendered_polygons', [])):
                    if len(item) >= 5:
                        depth, poly, brush, pen, meta = item
                        if meta:
                            m_type = meta.get("type")
                            if (is_puertas and m_type in ("wall", "opening")) or (is_cimentacion and m_type in ("column", "foundation")):
                                if poly.boundingRect().contains(pos):
                                    if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
                                        is_over_interactive = True
                                        break
            if is_over_interactive:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event: QMouseEvent):
        drag_dist = (event.position() - self.press_pos).manhattanLength()
        self.is_orbiting = False
        self.is_panning = False

        if drag_dist < 6:
            if event.button() == Qt.MouseButton.LeftButton:
                is_shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self._handle_element_click(event.position(), is_shift)
            elif event.button() == Qt.MouseButton.RightButton and getattr(self, 'is_puertas_mode_active', False):
                hit_wall = self._find_wall_at_point(event.position())
                if hit_wall:
                    self._show_wall_openings_menu(hit_wall, event.globalPosition().toPoint())

    def _handle_element_click(self, pos: QPointF, is_shift: bool):
        """Busca el elemento visible más cercano a la cámara bajo el cursor y actualiza la selección."""
        is_puertas = getattr(self, 'is_puertas_mode_active', False)
        is_cimentacion = getattr(self, 'is_cimentacion_mode_active', False)
        if not is_puertas and not is_cimentacion:
            return

        hit_meta = None
        for item in reversed(getattr(self, 'rendered_polygons', [])):
            if len(item) >= 5:
                depth, poly, brush, pen, meta = item
                if meta and poly.boundingRect().contains(pos):
                    if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
                        if is_puertas:
                            if meta.get("type") == "wall":
                                hit_meta = meta
                                break
                            elif meta.get("type") == "opening":
                                w_id = meta.get("wall_id")
                                for w_item in getattr(self, 'rendered_polygons', []):
                                    if len(w_item) >= 5 and w_item[4] and w_item[4].get("type") == "wall" and w_item[4].get("wall_id") == w_id:
                                        hit_meta = w_item[4]
                                        break
                                if hit_meta:
                                    break
                        if is_cimentacion and meta.get("type") in ("column", "foundation"):
                            hit_meta = meta
                            break

        if hit_meta:
            elem_id = hit_meta.get("wall_id") or hit_meta.get("id") or hit_meta.get("name") or str(id(hit_meta))
            if is_shift:
                # Multi-selección acumulativa con Shift
                if elem_id in self.selected_element_ids:
                    self.selected_element_ids.remove(elem_id)
                    self.selected_elements = [e for e in self.selected_elements if (e.get("wall_id") or e.get("id") or e.get("name")) != elem_id]
                else:
                    self.selected_element_ids.add(elem_id)
                    self.selected_elements.append(hit_meta)
            else:
                # Selección individual única
                self.selected_element_ids = {elem_id}
                self.selected_elements = [hit_meta]

            walls = [e for e in self.selected_elements if e.get("type") == "wall"]
            self.selected_wall = walls[0] if walls else None

            # Disparo interactivo de selección de cimentación / columna si corresponde (solo en modo Cimentación)
            if is_cimentacion and hit_meta.get("type") in ("column", "foundation"):
                cid = hit_meta.get("column_id") or hit_meta.get("id")
                if cid:
                    self.column_foundation_clicked.emit(cid, is_shift)
        else:
            # Clic en el vacío: limpiar selección si no se presionó Shift
            if not is_shift:
                self.selected_element_ids.clear()
                self.selected_elements.clear()
                self.selected_wall = None

        walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        wall_ids = [w.get("wall_id") or w.get("id") or "Muro" for w in walls]
        self.wall_selection_changed.emit(len(walls), wall_ids)

        self._update_properties_panel()
        self.update()

    def _find_wall_at_point(self, pos: QPointF):
        """Busca si el punto corresponde a un muro o vano"""
        for item in reversed(getattr(self, 'rendered_polygons', [])):
            if len(item) >= 5:
                depth, poly, brush, pen, meta = item
                if meta and poly.boundingRect().contains(pos):
                    if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
                        if meta.get("type") == "wall":
                            return meta
                        elif meta.get("type") == "opening":
                            w_id = meta.get("wall_id")
                            for w_item in getattr(self, 'rendered_polygons', []):
                                if len(w_item) >= 5 and w_item[4] and w_item[4].get("type") == "wall" and w_item[4].get("wall_id") == w_id:
                                    return w_item[4]
        return None

    def _batch_place_dock(self):
        """Emplaza andén con cortina seccional en todos los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D (Shift+Clic para multiselección).")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("cortina_dock_ancho_m", 2.80))
        h_m = float(p_cfg.get("cortina_dock_alto_m", 3.20))

        dock_types = self.catalog.get_list("DockTypes") if self.catalog else ["HMO_SECTIONAL CURTAIN: Sectional curtain_9' x 10'"]
        fam = dock_types[0] if dock_types else "HMO_SECTIONAL CURTAIN: Sectional curtain_9' x 10'"

        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="DOCKS",
                fam_type=fam,
                w_m=w_m,
                h_m=h_m,
                sill_m=0.0,
                col_hex="#eab308",
                label="Andén de Carga"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_dock_leveler(self):
        """Emplaza Dock Leveler (Rampa Niveladora) en el firme alineado al centro de los muros seleccionados."""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Dock Leveler", "Selecciona uno o más muros en el modelo 3D (Shift+Clic para multiselección).")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("dock_leveler_ancho_m", 1.83))
        l_m = float(p_cfg.get("dock_leveler_largo_m", 2.44))

        fam = "HMO_DOCK LEVELER: 6.5' x 8'_Mechanical"
        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="DOCK_LEVELER",
                fam_type=fam,
                w_m=w_m,
                h_m=l_m,
                sill_m=0.0,
                col_hex="#0f172a",
                label="Dock Leveler (Host: Firme)"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_dock_leveler_ko(self):
        """Emplaza KO de Dock Leveler en el firme alineado al centro de los muros seleccionados."""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar KO de Dock Leveler", "Selecciona uno o más muros en el modelo 3D (Shift+Clic para multiselección).")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("dock_leveler_ancho_m", 1.83))
        l_m = float(p_cfg.get("dock_leveler_largo_m", 2.44))

        fam = "HMO_DOCK LEVELER KO: 6.5' x 8'_KnockOut"
        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="DOCK_LEVELER_KO",
                fam_type=fam,
                w_m=w_m,
                h_m=l_m,
                sill_m=0.0,
                col_hex="#ef4444",
                label="KO de Dock Leveler (Host: Firme)"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_rapid_door(self):
        """Emplaza cortina rápida en los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D.")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("cortina_rapida_ancho_m", 4.80))
        h_m = float(p_cfg.get("cortina_rapida_alto_m", 4.80))

        fam = "HMO_OHC DOOR: Rapid curtain_16' x 16'"
        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="RAPID_DOOR",
                fam_type=fam,
                w_m=w_m,
                h_m=h_m,
                sill_m=0.0,
                col_hex="#a855f7",
                label="Cortina Rampa"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_emergency_door(self):
        """Emplaza puerta de emergencia metálica en los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D.")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("puerta_emergencia_ancho_m", 1.20))
        h_m = float(p_cfg.get("puerta_emergencia_alto_m", 2.20))

        fam = "HMO_METAL DOOR_SINGLE: 3' x 7'_Emergency"
        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="EMERGENCY_DOOR",
                fam_type=fam,
                w_m=w_m,
                h_m=h_m,
                sill_m=0.0,
                col_hex="#ef4444",
                label="Puerta de Emergencia"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_window(self):
        """Permite ingresar la altura de antepecho y sembrar ventanas en todos los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D.")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("ventana_ancho_m", 1.50))
        h_m = float(p_cfg.get("ventana_alto_m", 1.20))
        cfg_sill = float(p_cfg.get("ventana_antepecho_m", 4.50))

        min_sill = 0.50
        max_h = max(2.0, getattr(self.warehouse, 'clear_height', 10.0) - 1.50)
        default_sill = min(max(cfg_sill, min_sill), max_h)

        dlg = QInputDialog(self)
        dlg.setWindowTitle("Altura de Ventana")
        dlg.setLabelText(f"Introduce la altura de desplante / antepecho de la ventana en metros (sobre 0.00):\n(Se aplicará a {len(selected_walls)} muro(s) seleccionado(s))")
        dlg.setInputMode(QInputDialog.InputMode.DoubleInput)
        dlg.setDoubleRange(min_sill, max_h)
        dlg.setDoubleValue(default_sill)
        dlg.setDoubleDecimals(2)

        if dlg.exec():
            chosen_sill = dlg.doubleValue()
            fam = "HMO_WINDOW SIMPLE: 1.00 x 1.00m_Simple"
            for wall_data in selected_walls:
                self._place_opening(
                    wall_data=wall_data,
                    op_type="WINDOW",
                    fam_type=fam,
                    w_m=w_m,
                    h_m=h_m,
                    sill_m=chosen_sill,
                    col_hex="#38bdf8",
                    label=f"Ventana (a +{chosen_sill:.2f}m)"
                )
            self._update_properties_panel()
            self.update()

    def _batch_place_knockout(self):
        """Emplaza panel knock-out en los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D.")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("knockout_ancho_m", 2.80))
        h_m = float(p_cfg.get("knockout_alto_m", 3.20))

        fam = "HMO_KNOCK OUT: KO_9' x 10'"
        for wall_data in selected_walls:
            self._place_opening(
                wall_data=wall_data,
                op_type="KNOCK_OUT",
                fam_type=fam,
                w_m=w_m,
                h_m=h_m,
                sill_m=0.0,
                col_hex="#f97316",
                label="Knock Out"
            )

        self._update_properties_panel()
        self.update()

    def _batch_place_extractor(self):
        """Permite ingresar la altura de desplante y sembrar extractores de muro en todos los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Sembrar Vanos", "Selecciona uno o más muros en el modelo 3D.")
            return

        p_cfg = load_disciplines_config().get("puertas", {})
        w_m = float(p_cfg.get("extractor_ancho_m", 1.20))
        h_m = float(p_cfg.get("extractor_alto_m", 1.20))
        cfg_sill = float(p_cfg.get("extractor_desplante_m", 5.50))

        min_sill = 1.00
        max_h = max(2.50, getattr(self.warehouse, 'clear_height', 10.0) - 1.40)
        default_sill = min(max(cfg_sill, min_sill), max_h)

        dlg = QInputDialog(self)
        dlg.setWindowTitle("Altura de Extractor")
        dlg.setLabelText(f"Introduce la altura de desplante del extractor en metros (sobre 0.00):\n(Se aplicará a {len(selected_walls)} muro(s) seleccionado(s))")
        dlg.setInputMode(QInputDialog.InputMode.DoubleInput)
        dlg.setDoubleRange(min_sill, max_h)
        dlg.setDoubleValue(default_sill)
        dlg.setDoubleDecimals(2)

        if dlg.exec():
            chosen_sill = dlg.doubleValue()
            fam = "HMO_EXHAUST WALL: 3'-3-1/2\"_Wall"
            for wall_data in selected_walls:
                self._place_opening(
                    wall_data=wall_data,
                    op_type="EXHAUST",
                    fam_type=fam,
                    w_m=1.20,
                    h_m=1.20,
                    sill_m=chosen_sill,
                    col_hex="#10b981",
                    label=f"Extractor (a +{chosen_sill:.2f}m)"
                )
            self._update_properties_panel()
            self.update()

    def _batch_convert_wall_full_sheet(self):
        """Convierte los paneles seleccionados en todo lámina (quitando el muro de block inferior) o restaura el block si ya están convertidos."""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls or not self.warehouse:
            return

        wall_ids = [w.get("wall_id") for w in selected_walls if w.get("wall_id")]
        if not wall_ids:
            return

        all_already_full = all(self.warehouse.is_wall_full_sheet(wid) for wid in wall_ids)
        target_state = not all_already_full
        for wid in wall_ids:
            self.warehouse.set_wall_full_sheet(wid, target_state)

        self._mesh_dirty = True
        self.model_modified.emit()
        self.wall_selection_changed.emit(len(selected_walls), wall_ids)
        self._update_properties_panel()
        self.update()

    def _toggle_single_wall_full_sheet(self, wall_id: str):
        """Alterna el estado de todo lámina (sin block) para un panel individual."""
        if not wall_id or not self.warehouse:
            return
        self.warehouse.toggle_wall_full_sheet(wall_id)
        self._mesh_dirty = True
        self.model_modified.emit()
        walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        wall_ids = [w.get("wall_id") or w.get("id") or "Muro" for w in walls]
        self.wall_selection_changed.emit(len(walls), wall_ids)
        self._update_properties_panel()
        self.update()

    def _batch_clear_openings(self):
        """Quita todos los vanos asignados a los muros seleccionados"""
        selected_walls = [e for e in self.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            return

        for wall_data in selected_walls:
            w_id = wall_data.get("wall_id")
            if w_id and self.warehouse:
                self.warehouse.remove_wall_opening(w_id)

        self._mesh_dirty = True
        self.model_modified.emit()
        self._update_properties_panel()
        self.update()

    def _show_wall_openings_menu(self, wall_data: dict, global_pos: QPoint):
        """Despliega un submenú contextual para emplazar vanos en el elemento de muro tocado."""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #121E2C;
                color: #FFFFFF;
                border: 2px solid #E65A28;
                border-radius: 8px;
                padding: 6px;
                font-size: 11px;
            }
            QMenu::item {
                padding: 6px 18px 6px 12px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #254467;
                color: #E65A28;
                font-weight: bold;
            }
            QMenu::separator {
                height: 1px;
                background-color: #3F6183;
                margin: 4px 6px;
            }
        """)

        facade = wall_data.get("facade", "")
        bay = wall_data.get("bay", wall_data.get("segment", 0)) + 1
        piece = wall_data.get("piece", wall_data.get("panel", 0)) + 1
        w_len = wall_data.get("width", 0.0)
        wall_id = wall_data.get("wall_id", "")
        ws_low_menu = (self.warehouse.wall_system.lower() if self.warehouse else "tilt")
        is_tilt_up = "tilt" in ws_low_menu
        is_precast_menu = "precast" in ws_low_menu

        # Encabezado informativo del elemento de muro
        is_lam_menu = not is_tilt_up and not is_precast_menu
        is_full_sheet_cur = bool(self.warehouse.is_wall_full_sheet(wall_id)) if (self.warehouse and hasattr(self.warehouse, 'is_wall_full_sheet')) else False
        if is_lam_menu and is_full_sheet_cur:
            sys_info = f"Lámina / Panel (Todo {getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')} • Sin Block)"
        else:
            sys_info = "Tilt-up" if is_tilt_up else ("Precast" if is_precast_menu else f"Lámina / Panel (Block {getattr(self.warehouse, 'block_wall_height', 2.40):.2f}m + {getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')})")
        title_act = menu.addAction(f"Fachada {facade} • Crujía {bay} • Pieza {piece} ({w_len:.2f} m)\n   Sistema: {sys_info}")
        title_act.setEnabled(False)
        menu.addSeparator()

        if is_lam_menu:
            if is_full_sheet_cur:
                act_fs = menu.addAction(get_lucide_icon("refresh-cw", "#F59E0B", 16), "Restaurar Muro de Block en este Panel")
            else:
                act_fs = menu.addAction(get_lucide_icon("layers", "#38BDF8", 16), "Convertir Panel a Todo Lámina (Sin Block)")
            act_fs.triggered.connect(lambda chk, wid=wall_id: self._toggle_single_wall_full_sheet(wid))
            menu.addSeparator()

        # Si ya tiene vanos asignados en este muro, mostrarlos individualmente
        current_ops = self.warehouse.get_openings_on_wall(wall_id) if hasattr(self.warehouse, 'get_openings_on_wall') else []
        if current_ops:
            for cop in current_ops:
                op_t = cop.get('opening_type', '')
                lbl = cop.get('label', op_t)
                cur_lbl = menu.addAction(f"Vano: {lbl}")
                cur_lbl.setEnabled(False)
                del_act = menu.addAction(get_lucide_icon("trash-2", "#EF4444", 16), f"Quitar {lbl}")
                del_act.triggered.connect(lambda chk, ot=op_t: self._remove_opening_from_wall(wall_id, ot))

            if len(current_ops) > 1:
                del_all = menu.addAction(get_lucide_icon("trash-2", "#EF4444", 16), "Quitar TODOS los vanos de este panel")
                del_all.triggered.connect(lambda: self._remove_opening_from_wall(wall_id))
            menu.addSeparator()

        p_cfg = load_disciplines_config().get("puertas", {})
        cfg_emerg_w = float(p_cfg.get("puerta_emergencia_ancho_m", 1.20))
        cfg_emerg_h = float(p_cfg.get("puerta_emergencia_alto_m", 2.20))
        cfg_dock_w = float(p_cfg.get("cortina_dock_ancho_m", 2.80))
        cfg_dock_h = float(p_cfg.get("cortina_dock_alto_m", 3.20))
        cfg_rapid_w = float(p_cfg.get("cortina_rapida_ancho_m", 4.80))
        cfg_rapid_h = float(p_cfg.get("cortina_rapida_alto_m", 4.80))
        cfg_ko_w = float(p_cfg.get("knockout_ancho_m", 2.80))
        cfg_ko_h = float(p_cfg.get("knockout_alto_m", 3.20))
        cfg_dl_w = float(p_cfg.get("dock_leveler_ancho_m", 1.83))
        cfg_dl_l = float(p_cfg.get("dock_leveler_largo_m", 2.44))
        cfg_win_w = float(p_cfg.get("ventana_ancho_m", 1.50))
        cfg_win_h = float(p_cfg.get("ventana_alto_m", 1.20))
        cfg_ext_w = float(p_cfg.get("extractor_ancho_m", 1.20))
        cfg_ext_h = float(p_cfg.get("extractor_alto_m", 1.20))

        # 1. Puerta de Emergencia
        emerg_menu = menu.addMenu(get_lucide_icon("door-open", "#89A4C7", 16), "Emplazar Puerta de Emergencia")
        emerg_types = self.catalog.get_list("EmergencyDoorTypes") if self.catalog else [
            "HMO_METAL DOOR_SINGLE: 3' x 7'_Emergency",
            "HMO_METAL DOOR_DOUBLE: 6' x 7'_Emergency",
            "HMO_METAL DOOR_SINGLE: 3' x 7'"
        ]
        for et in emerg_types:
            act = emerg_menu.addAction(et)
            w_m = (cfg_emerg_w * 1.67) if "DOUBLE" in et.upper() else cfg_emerg_w
            act.triggered.connect(lambda chk, w=wall_data, t=et, wm=w_m, hm=cfg_emerg_h: self._place_opening(
                w, "EMERGENCY_DOOR", t, wm, hm, 0.0, "#ef4444", f"Puerta Emergencia ({t.split(':')[-1].strip()})"
            ))

        # 2. Andenes de Carga (Docks)
        docks_menu = menu.addMenu(get_lucide_icon("warehouse", "#89A4C7", 16), "Emplazar Andén de Carga (Dock)")
        dock_types = self.catalog.get_list("DockTypes") if self.catalog else [
            "HMO_SECTIONAL CURTAIN: Sectional curtain_9' x 10'",
            "HMO_SECTIONAL CURTAIN: Sectional curtain_12' x 14'"
        ]
        for dt in dock_types:
            act = docks_menu.addAction(dt)
            w_m, h_m = (3.65, 4.25) if "12" in dt else (cfg_dock_w, cfg_dock_h)
            act.triggered.connect(lambda chk, w=wall_data, t=dt, wm=w_m, hm=h_m: self._place_opening(
                w, "DOCKS", t, wm, hm, 0.0, "#eab308", f"Andén ({t.split(':')[-1].strip()})"
            ))

        # 3. Cortina Rápida / Rampa
        rapid_menu = menu.addMenu(get_lucide_icon("chevrons-up", "#89A4C7", 16), "Emplazar Cortina Rápida / Rampa")
        rapid_types = self.catalog.get_list("RapidCurtainTypes") if self.catalog else [
            "HMO_OHC DOOR: Rapid curtain_16' x 16'"
        ]
        for rt in rapid_types:
            act = rapid_menu.addAction(rt)
            act.triggered.connect(lambda chk, w=wall_data, t=rt: self._place_opening(
                w, "RAPID_DOOR", t, cfg_rapid_w, cfg_rapid_h, 0.0, "#a855f7", f"Cortina Rampa ({t.split(':')[-1].strip()})"
            ))

        # 4. Knock-Out (KO)
        ko_menu = menu.addMenu(get_lucide_icon("square-dashed", "#89A4C7", 16), "Emplazar Panel Knock-Out (KO)")
        ko_types = self.catalog.get_list("KOTypes") if self.catalog else [
            "HMO_KNOCK OUT: KO_9' x 10'",
            "HMO_KNOCK OUT: KO_12' x 14'"
        ]
        for kt in ko_types:
            act = ko_menu.addAction(kt)
            w_m, h_m = (3.65, 4.25) if "12" in kt else (cfg_ko_w, cfg_ko_h)
            act.triggered.connect(lambda chk, w=wall_data, t=kt, wm=w_m, hm=h_m: self._place_opening(
                w, "KNOCK_OUT", t, wm, hm, 0.0, "#f97316", f"Knock Out ({t.split(':')[-1].strip()})"
            ))

        # 4.5 Dock Leveler & KO de Dock Leveler (Host: Firme, alineado al centro del muro)
        dl_act = menu.addAction(get_lucide_icon("arrow-up-down", "#E65A28", 16), "Emplazar Dock Leveler (Host: Firme)")
        dl_act.triggered.connect(lambda chk, w=wall_data: self._place_opening(
            w, "DOCK_LEVELER", "HMO_DOCK LEVELER: 6.5' x 8'_Mechanical", cfg_dl_w, cfg_dl_l, 0.0, "#0f172a", "Dock Leveler (Host: Firme)"
        ))

        dl_ko_act = menu.addAction(get_lucide_icon("square-dashed", "#EF4444", 16), "Emplazar KO de Dock Leveler (Host: Firme)")
        dl_ko_act.triggered.connect(lambda chk, w=wall_data: self._place_opening(
            w, "DOCK_LEVELER_KO", "HMO_DOCK LEVELER KO: 6.5' x 8'_KnockOut", cfg_dl_w, cfg_dl_l, 0.0, "#ef4444", "KO de Dock Leveler (Host: Firme)"
        ))

        menu.addSeparator()

        # 5. Ventana (Permite introducir altura de desplante / antepecho)
        win_menu = menu.addMenu(get_lucide_icon("app-window", "#89A4C7", 16), "Emplazar Ventana (Definir Altura)")
        win_types = self.catalog.get_list("WindowTypes") if self.catalog else [
            "HMO_WINDOW SIMPLE: 1.00 x 1.00m_Simple",
            "HMO_WINDOW SIMPLE: 1.00 x 1.00m_Duovent"
        ]
        for wt in win_types:
            act = win_menu.addAction(wt)
            act.triggered.connect(lambda chk, w=wall_data, t=wt: self._prompt_and_place_window(
                w, "WINDOW", t, cfg_win_w, cfg_win_h, "#38bdf8", f"Ventana ({t.split(':')[-1].strip()})"
            ))

        # 6. Louver de Ventilación (Permite introducir altura)
        louver_menu = menu.addMenu(get_lucide_icon("wind", "#89A4C7", 16), "Emplazar Louver de Ventilación (Definir Altura)")
        louver_types = self.catalog.get_list("LouverTypes") if self.catalog else [
            "HMO_WINDOW LOUVER: 36\"x 48\""
        ]
        for lt in louver_types:
            act = louver_menu.addAction(lt)
            act.triggered.connect(lambda chk, w=wall_data, t=lt: self._prompt_and_place_window(
                w, "LOUVER", t, cfg_win_w, cfg_win_h, "#6990AB", f"Louver ({t.split(':')[-1].strip()})"
            ))

        # 7. Extractor de Muro
        ex_menu = menu.addMenu(get_lucide_icon("fan", "#89A4C7", 16), "Emplazar Extractor de Muro")
        ex_types = self.catalog.get_list("ExhaustTypes") if self.catalog else [
            "HMO_EXHAUST WALL: 3'-3-1/2\"_Wall"
        ]
        for xt in ex_types:
            act = ex_menu.addAction(xt)
            act.triggered.connect(lambda chk, w=wall_data, t=xt: self._prompt_and_place_window(
                w, "EXHAUST", t, cfg_ext_w, cfg_ext_h, "#10b981", f"Extractor ({t.split(':')[-1].strip()})"
            ))

        menu.exec(global_pos)

    def _prompt_and_place_window(self, wall_data, op_type, fam_type, w_m, h_m, col_hex, label):
        """Permite al usuario ingresar numéricamente la altura de antepecho / desplante del vano sobre 0.00."""
        if not self.warehouse:
            return

        # Si ya existe una puerta en este muro, la altura mínima debe ser superior a la puerta para no colisionar
        wall_id = wall_data.get("wall_id", "")
        current_ops = self.warehouse.get_openings_on_wall(wall_id) if hasattr(self.warehouse, 'get_openings_on_wall') else []
        existing_door = next((op for op in current_ops if op.get("opening_type") in ("EMERGENCY_DOOR", "DOCKS", "RAPID_DOOR", "KNOCK_OUT")), None)

        door_top = 0.0
        if existing_door:
            door_top = existing_door.get("sill_m", 0.0) + existing_door.get("height_m", 2.20)
            min_sill = max(0.50, round(door_top + 0.30, 2))
        else:
            min_sill = 0.50

        p_cfg = load_disciplines_config().get("puertas", {})
        default_sill_cfg = float(p_cfg.get("ventana_antepecho_m", 4.50)) if op_type == "WINDOW" else float(p_cfg.get("extractor_desplante_m", 5.50))
        max_h = max(min_sill + 0.50, getattr(self.warehouse, 'clear_height', 10.0) - h_m - 0.20)
        default_sill = max(min_sill, default_sill_cfg)
        default_sill = min(default_sill, max_h)

        dlg = QInputDialog(self)
        dlg.setWindowTitle("Definir Altura de Vano")
        if existing_door:
            dlg.setLabelText(f"Introduce la altura de desplante / antepecho de la ventana en metros (NPT + Z, sobre 0.00):\n(Centrada sobre la puerta existente. Altura mínima: {min_sill:.2f} m - Máxima: {max_h:.2f} m)")
        else:
            dlg.setLabelText(f"Introduce la altura de desplante / antepecho de la ventana en metros (NPT + Z, sobre 0.00):\n(Centrada en el muro. Rango recomendado: {min_sill:.2f} m - {max_h:.2f} m)")
        dlg.setInputMode(QInputDialog.InputMode.DoubleInput)
        dlg.setDoubleRange(min_sill, max_h)
        dlg.setDoubleValue(default_sill)
        dlg.setDoubleDecimals(2)
        dlg.setStyleSheet("""
            QDialog {
                background-color: #121E2C;
                color: #FFFFFF;
                border: 2px solid #E65A28;
                border-radius: 8px;
            }
            QLabel {
                color: #BFD1E5;
                font-size: 11px;
                font-weight: bold;
            }
            QDoubleSpinBox {
                background-color: #18283A;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 6px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 6px 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
        """)

        if dlg.exec():
            chosen_sill = dlg.doubleValue()
            self._place_opening(
                wall_data=wall_data,
                op_type=op_type,
                fam_type=fam_type,
                w_m=w_m,
                h_m=h_m,
                sill_m=chosen_sill,
                col_hex=col_hex,
                label=f"{label} (a +{chosen_sill:.2f}m)"
            )

    def _place_opening(self, wall_data, op_type, fam_type, w_m, h_m, sill_m, col_hex, label):
        if not self.warehouse or not wall_data:
            return
        try:
            w_width = float(wall_data.get("width", 6.0))
            bay = int(wall_data.get("bay", wall_data.get("segment", 0)))
            piece = int(wall_data.get("piece", wall_data.get("panel", 0)))
            facade = str(wall_data.get("facade", "SUR"))
            wall_id = str(wall_data.get("wall_id", f"{facade}_Seg{bay+1}_Panel{piece+1}"))
            dist = float(wall_data.get("center_dist", 0.0))

            self.warehouse.place_wall_opening(
                wall_id=wall_id,
                facade=facade,
                bay=bay,
                piece=piece,
                opening_type=op_type,
                family_type=fam_type,
                dist=dist,
                width_m=w_m,
                height_m=h_m,
                sill_m=sill_m,
                color_hex=col_hex,
                label=label,
                wall_width=w_width
            )
            self._mesh_dirty = True
            self.model_modified.emit()
            self.update()
        except Exception as e:
            print(f"Error al sembrar vano: {e}")

    def _remove_opening_from_wall(self, wall_id, opening_type=None):
        if not self.warehouse:
            return
        self.warehouse.remove_wall_opening(wall_id, opening_type)
        self._mesh_dirty = True
        self.model_modified.emit()
        self.update()

    def wheelEvent(self, event: QWheelEvent):
        factor = 1.15 if event.angleDelta().y() > 0 else 0.87
        self.zoom_scale = max(0.5, min(50.0, self.zoom_scale * factor))
        self.update()

    # -------------------------------------------------------------
    # 3D Math & Projection Engine
    # -------------------------------------------------------------
    def _project_point(self, x: float, y: float, z: float, cx: float, cy: float, cz: float) -> Tuple[float, float, float]:
        """
        Transforma un punto 3D del modelo a coordenadas de pantalla 2D y calcula la profundidad.
        Retorna (screen_x, screen_y, depth).
        """
        # Centrar con respecto al origen del modelo
        dx = x - cx
        dy = y - cy
        dz = z - cz

        rad_az = math.radians(self.azimuth_deg)
        rad_el = math.radians(self.elevation_deg)

        cos_a = math.cos(rad_az)
        sin_a = math.sin(rad_az)
        cos_e = math.cos(rad_el)
        sin_e = math.sin(rad_el)

        # 1. Rotación alrededor de Z (Azimut)
        x1 = dx * cos_a - dy * sin_a
        y1 = dx * sin_a + dy * cos_a
        z1 = dz

        # 2. Rotación alrededor de X (Elevación)
        x2 = x1
        y2 = y1 * cos_e - z1 * sin_e
        z2 = y1 * sin_e + z1 * cos_e

        # 3. Proyección con centro de pantalla considerando la barra lateral derecha
        sidebar_w = 270 if hasattr(self, 'sidebar_scroll') and not self.sidebar_scroll.isHidden() else 0
        avail_w = max(200.0, self.width() - sidebar_w)
        screen_center_x = avail_w / 2.0 + self.pan_offset.x()
        screen_center_y = self.height() / 2.0 + self.pan_offset.y()

        sx = screen_center_x + x2 * self.zoom_scale
        sy = screen_center_y - z2 * self.zoom_scale

        depth = y2  # Profundidad a lo largo del eje de cámara (mayor y2 = más lejos)
        return (sx, sy, depth)

    def _build_geometry_mesh(self):
        """Construye y cachea la geometría 3D del almacén (Slab, Muros, Vanos, Columnas, Estructura, Cubierta, Pluviales).
        Se ejecuta SOLO cuando cambia el modelo o las opciones de visibilidad, garantizando 60+ FPS sin recálculos por cuadro."""
        if not self.warehouse or not getattr(self.warehouse, 'is_modeled', True):
            self._cached_faces = []
            self._mesh_dirty = False
            return

        is_light = getattr(self, 'is_light_theme', True)
        w = self.warehouse.width_x
        l = self.warehouse.length_y
        # Altura libre anclada al nivel inferior de la estructura de cubierta
        z_altura_libre = self.warehouse.get_level_elevation("ALTURA LIBRE", default=self.warehouse.clear_height)
        sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        is_truss = "Armadura" in sys_name
        is_joist = "Joist" in sys_name
        main_d = getattr(self.warehouse, 'main_beam_depth', 1.20)
        sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
        struct_depth = main_d if is_truss else sec_d

        transverse_span = min(w, l)
        half_span = transverse_span / 2.0
        slope_rise = half_span * (self.warehouse.slope_percent / 100.0)
        # Cumbrera anclada estrictamente a NSC - ROOF PLAN
        h_ridge = self.warehouse.get_level_elevation("NSC - ROOF PLAN", default=(z_altura_libre + struct_depth + slope_rise))
        h_eaves = h_ridge - slope_rise
        parapet = self.warehouse.parapet_height

        # Polígono perimetral canonical en coordenadas 3D de la nave (y_3d = l - y_canvas)
        raw_traced = list(self.warehouse.traced_perimeter_points) if getattr(self.warehouse, 'traced_perimeter_points', None) else []
        if len(raw_traced) >= 3:
            perim_poly = [(pt[0], l - pt[1]) for pt in raw_traced]
            if len(perim_poly) >= 4 and math.isclose(perim_poly[0][0], perim_poly[-1][0], abs_tol=1e-3) and math.isclose(perim_poly[0][1], perim_poly[-1][1], abs_tol=1e-3):
                perim_poly.pop()
        else:
            perim_poly = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]

        ridge_y = l / 2.0
        def get_roof_z(y_val):
            dist = min(ridge_y, abs(y_val - ridge_y))
            return h_ridge - (dist / max(1e-4, ridge_y)) * slope_rise

        # Desfaces y coordenadas perimetrales globales (disponibles para muros, vanos, estructura, cubierta y pluviales)
        is_tu_global = "tilt" in self.warehouse.wall_system.lower()
        is_precast = "precast" in self.warehouse.wall_system.lower()
        if not is_tu_global:
            front_off = getattr(self.warehouse, 'front_grid_offset', 0.3048 if not is_precast else 0.4572)
            lat_off = front_off
        else:
            # En Tilt Up: sin desfase perimetral hacia afuera en esquinas ni fachadas Este/Oeste
            lat_off = 0.0
            front_off = 0.0

        y_sur = -front_off
        y_norte = l + front_off
        x_poniente = -lat_off
        x_oriente = w + lat_off

        cx = w / 2.0
        cy = l / 2.0
        cz = (h_ridge + parapet) / 3.0
        self._model_center = (cx, cy, cz)

        faces = []

        def add_face(pts3d, base_color: QColor, normal3d: Tuple[float, float, float], pen: QPen = None, depth_bias: float = 0.0, meta: dict = None):
            """Registra una cara poligonal o polilínea 3D cruda en la malla cacheada."""
            faces.append((pts3d, base_color, normal3d, pen, depth_bias, meta))

        def add_box_3d(x0, x1, y0, y1, z0, z1, color, pen=None, depth_bias=0.10, meta=None):
            add_face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], color, (0, 0, 1), pen, depth_bias, meta)
            add_face([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], color, (0, 0, -1), pen, depth_bias, meta)
            add_face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], color, (0, -1, 0), pen, depth_bias, meta)
            add_face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], color, (1, 0, 0), pen, depth_bias, meta)
            add_face([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], color, (0, 1, 0), pen, depth_bias, meta)
            add_face([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], color, (-1, 0, 0), pen, depth_bias, meta)

        def get_y_intervals_at_x(poly, x, eps=0.08):
            """Calcula de forma geométrica y estructuralmente robusta los intervalos interiores
            en X, realizando unión envolvente en ejes con recortes o chipotes."""
            if not poly or len(poly) < 3:
                return [(y_sur, y_norte)]
            def get_single(px):
                n = len(poly)
                y_int = []
                for i in range(n):
                    x1, y1 = poly[i]
                    x2, y2 = poly[(i + 1) % n]
                    if (x1 <= px < x2) or (x2 <= px < x1):
                        if abs(x2 - x1) > 1e-7:
                            t = (px - x1) / (x2 - x1)
                            y_int.append(y1 + t * (y2 - y1))
                y_int.sort()
                pairs = []
                for i in range(0, len(y_int) - 1, 2):
                    pairs.append((y_int[i], y_int[i+1]))
                return pairs

            pairs_l = get_single(x - eps)
            pairs_r = get_single(x + eps)
            all_pairs = pairs_l + pairs_r
            if not all_pairs:
                all_pairs = get_single(x)
            if not all_pairs:
                return []

            all_pairs.sort(key=lambda p: p[0])
            merged = [all_pairs[0]]
            for cur_s, cur_e in all_pairs[1:]:
                last_s, last_e = merged[-1]
                if cur_s <= last_e + 0.15:
                    merged[-1] = (last_s, max(last_e, cur_e))
                else:
                    merged.append((cur_s, cur_e))
            return merged

        def get_x_intervals_at_y(poly, y, eps=0.08):
            """Calcula de forma geométrica y estructuralmente robusta los intervalos interiores
            en Y (joists / polines), realizando unión envolvente en recortes o chipotes."""
            if not poly or len(poly) < 3:
                return [(x_poniente, x_oriente)]
            def get_single(py):
                n = len(poly)
                x_int = []
                for i in range(n):
                    x1, y1 = poly[i]
                    x2, y2 = poly[(i + 1) % n]
                    if (y1 <= py < y2) or (y2 <= py < y1):
                        if abs(y2 - y1) > 1e-7:
                            t = (py - y1) / (y2 - y1)
                            x_int.append(x1 + t * (x2 - x1))
                x_int.sort()
                pairs = []
                for i in range(0, len(x_int) - 1, 2):
                    pairs.append((x_int[i], x_int[i+1]))
                return pairs

            pairs_d = get_single(y - eps)
            pairs_u = get_single(y + eps)
            all_pairs = pairs_d + pairs_u
            if not all_pairs:
                all_pairs = get_single(y)
            if not all_pairs:
                return []

            all_pairs.sort(key=lambda p: p[0])
            merged = [all_pairs[0]]
            for cur_s, cur_e in all_pairs[1:]:
                last_s, last_e = merged[-1]
                if cur_s <= last_e + 0.15:
                    merged[-1] = (last_s, max(last_e, cur_e))
                else:
                    merged.append((cur_s, cur_e))
            return merged

        # ---------------------------------------------------------
        # 1. Losas de piso (Slabs) en Z=0 o Z=elevation (Múltiples Firmes con Espesor 3D)
        # ---------------------------------------------------------
        firmes = self.warehouse.get_firmes() if hasattr(self.warehouse, 'get_firmes') else []
        if firmes and any(len(f.get("points", [])) >= 3 for f in firmes):
            for idx, f in enumerate(firmes):
                pts = f.get("points", [])
                if len(pts) >= 3:
                    f_name = f.get("name", f"Firme {idx+1}")
                    f_elev = float(f.get("elevation", 0.0))
                    f_type = f.get("floor_type") or getattr(self.warehouse, 'selected_floor_type', 'Floor: HMO_CONCRETE PAVEMENT_6"')
                    f_thick = max(0.05, float(f.get("thickness", getattr(self.warehouse, 'firme_thickness', 0.15))))
                    f_col_hex = f.get("color", "#38BDF8")
                    base_c = QColor(f_col_hex)
                    fl_fam, fl_type = self._parse_family_and_type(f_type)

                    z_top = f_elev
                    z_bot = f_elev - f_thick

                    fa, fp, _ = self.warehouse.calc_firme_metrics(pts) if hasattr(self.warehouse, 'calc_firme_metrics') else (0.0, 0.0, 0.0)
                    f_vol = fa * f_thick
                    meta_info = {
                        "type": "slab",
                        "name": f_name,
                        "family": fl_fam,
                        "family_type": fl_type,
                        "thickness": f_thick,
                        "elevation": f_elev,
                        "area": fa,
                        "volume": f_vol,
                        "color": f_col_hex,
                        "firme_id": f.get("id"),
                    }

                    # 1. Cara Superior (Top face)
                    slab_top_pts = [(pt[0], l - pt[1], z_top) for pt in pts]
                    if is_light:
                        if idx == 0:
                            top_col = QColor(241, 245, 249)
                        else:
                            top_col = QColor(
                                int(241 * 0.85 + base_c.red() * 0.15),
                                int(245 * 0.85 + base_c.green() * 0.15),
                                int(249 * 0.85 + base_c.blue() * 0.15)
                            )
                    else:
                        if idx == 0:
                            top_col = QColor(30, 41, 59)
                        else:
                            top_col = QColor(
                                max(15, min(80, base_c.red() // 4)),
                                max(20, min(90, base_c.green() // 4)),
                                max(30, min(110, base_c.blue() // 4))
                            )
                    slab_pen = QPen(base_c, 1.2)
                    add_face(slab_top_pts, top_col, (0, 0, 1), slab_pen, depth_bias=100000.0 - (idx * 10.0), meta=meta_info)

                    # 2. Cara Inferior (Bottom face)
                    slab_bot_pts = [(pt[0], l - pt[1], z_bot) for pt in reversed(pts)]
                    bot_col = QColor(203, 213, 225) if is_light else QColor(15, 23, 42)
                    add_face(slab_bot_pts, bot_col, (0, 0, -1), slab_pen, depth_bias=100000.0 - (idx * 10.0) - 1.0, meta=meta_info)

                    # 3. Cantos Laterales Perimetrales (Volumen 3D con espesor modelado)
                    side_col = QColor(218, 225, 233) if is_light else QColor(22, 33, 48)
                    side_pen = QPen(base_c, 1.0)
                    n_pts = len(pts)
                    for i in range(n_pts):
                        p1 = pts[i]
                        p2 = pts[(i + 1) % n_pts]
                        side_pts = [
                            (p1[0], l - p1[1], z_top),
                            (p2[0], l - p2[1], z_top),
                            (p2[0], l - p2[1], z_bot),
                            (p1[0], l - p1[1], z_bot),
                        ]
                        dx = p2[0] - p1[0]
                        dy = -(p2[1] - p1[1])
                        nx, ny = -dy, dx
                        hyp = math.hypot(nx, ny)
                        norm = (nx / hyp, ny / hyp, 0.0) if hyp > 1e-6 else (0, 0, 1)
                        add_face(side_pts, side_col, norm, side_pen, depth_bias=100000.0 - (idx * 10.0) - 2.0, meta=meta_info)
        else:
            int_pts = self.warehouse.get_interior_wall_contour() if hasattr(self.warehouse, 'get_interior_wall_contour') else []
            if len(int_pts) >= 3:
                base_poly = int_pts
            else:
                raw_traced = list(self.warehouse.traced_perimeter_points) if getattr(self.warehouse, 'traced_perimeter_points', None) else []
                if len(raw_traced) >= 3:
                    base_poly = raw_traced
                else:
                    base_poly = [[0, 0], [w, 0], [w, l], [0, l]]

            f_thick = max(0.05, float(getattr(self.warehouse, 'firme_thickness', 0.15)))
            z_top = 0.0
            z_bot = -f_thick
            fl_raw = getattr(self.warehouse, 'selected_floor_type', '')
            fl_fam, fl_type = self._parse_family_and_type(fl_raw)
            meta_info = {"type": "slab", "name": "Firme / Losa de Concreto", "family": fl_fam, "family_type": fl_type, "thickness": f_thick, "elevation": 0.0}

            slab_top_pts = [(pt[0], l - pt[1], z_top) for pt in base_poly]
            top_col = QColor(241, 245, 249) if is_light else QColor(18, 30, 44)
            slab_pen = QPen(QColor("#CBD5E1") if is_light else QColor("#254467"), 1.2)
            add_face(slab_top_pts, top_col, (0, 0, 1), slab_pen, depth_bias=100000.0, meta=meta_info)

            slab_bot_pts = [(pt[0], l - pt[1], z_bot) for pt in reversed(base_poly)]
            bot_col = QColor(203, 213, 225) if is_light else QColor(15, 23, 42)
            add_face(slab_bot_pts, bot_col, (0, 0, -1), slab_pen, depth_bias=99999.0, meta=meta_info)

            side_col = QColor(218, 225, 233) if is_light else QColor(22, 33, 48)
            n_pts = len(base_poly)
            for i in range(n_pts):
                p1 = base_poly[i]
                p2 = base_poly[(i + 1) % n_pts]
                side_pts = [
                    (p1[0], l - p1[1], z_top),
                    (p2[0], l - p2[1], z_top),
                    (p2[0], l - p2[1], z_bot),
                    (p1[0], l - p1[1], z_bot),
                ]
                dx = p2[0] - p1[0]
                dy = -(p2[1] - p1[1])
                nx, ny = -dy, dx
                hyp = math.hypot(nx, ny)
                norm = (nx / hyp, ny / hyp, 0.0) if hyp > 1e-6 else (0, 0, 1)
                add_face(side_pts, side_col, norm, slab_pen, depth_bias=99998.0, meta=meta_info)

        # ---------------------------------------------------------
        # 1.5 Proyección 3D de Radio Reglamentario 40m de Puertas de Emergencia
        # REQUISITO NORMATIVO: Estrictamente confinado dentro del perímetro interior real de la nave (incluyendo resaques)
        # ---------------------------------------------------------
        if getattr(self, 'show_emergency_radius', True):
            placed_ops = getattr(self.warehouse, 'placed_wall_openings', [])
            emergency_doors = [op for op in placed_ops if op.get("opening_type") == "EMERGENCY_DOOR"]
            r_norm = 40.0  # 40 metros de radio reglamentario
            radius_col = QColor(239, 68, 68, 55 if not is_light else 65)
            radius_pen = QPen(QColor("#EF4444"), 1.5, Qt.PenStyle.DashLine)

            # Construir mapa de paneles de muro para ubicar cada puerta exactamente sobre su muro anfitrión (con resaques)
            early_panels = {}
            if hasattr(self.warehouse, 'calculate_perimeter_walls'):
                for _w_e in self.warehouse.calculate_perimeter_walls():
                    _fac_e = str(_w_e.get("facade", "")).upper()
                    for _p_e in _w_e.get("panels", []):
                        _pi0_e, _pi1_e, _po1_e, _po0_e = _p_e["poly"]
                        _wid_e = f"{_w_e['facade']}_Seg{_w_e['segment_index']+1}_Panel{_p_e['panel_index']+1}"
                        early_panels[_wid_e] = {
                            "facade": _fac_e,
                            "pi_x": (_pi0_e[0] + _pi1_e[0]) * 0.5,
                            "pi_y": l - (_pi0_e[1] + _pi1_e[1]) * 0.5,
                            "u_center": (_pi0_e[0] + _pi1_e[0]) * 0.5 if _fac_e in ("NORTE", "SUR") else (l - (_pi0_e[1] + _pi1_e[1]) * 0.5),
                        }

            # Polígono interior real de la nave en coordenadas 3D (x, l - y)
            int_pts_2d_rad = self.warehouse.get_interior_wall_contour() if hasattr(self.warehouse, 'get_interior_wall_contour') else []
            if len(int_pts_2d_rad) >= 3:
                clip_poly_3d = [(float(pt[0]), l - float(pt[1])) for pt in int_pts_2d_rad]
            else:
                clip_poly_3d = list(perim_poly)
            clip_qpoly_3d = QPolygonF([QPointF(px, py) for px, py in clip_poly_3d])

            def _is_pt_inside_nave(pt_xy) -> bool:
                return clip_qpoly_3d.containsPoint(QPointF(pt_xy[0], pt_xy[1]), Qt.FillRule.OddEvenFill)

            def _find_boundary_intersection(pt_in, pt_out):
                lo_x, lo_y = pt_in
                hi_x, hi_y = pt_out
                for _ in range(10):
                    mx = (lo_x + hi_x) * 0.5
                    my = (lo_y + hi_y) * 0.5
                    if _is_pt_inside_nave((mx, my)):
                        lo_x, lo_y = mx, my
                    else:
                        hi_x, hi_y = mx, my
                return (lo_x, lo_y)

            for op in emergency_doors:
                f_facade = str(op.get("facade", "Sur")).strip().upper()
                dist_m = float(op.get("dist", 0.0))
                w_id_op = str(op.get("wall_id", ""))
                p_match = early_panels.get(w_id_op)
                if not p_match and early_panels:
                    fac_key = "SUR"
                    if any(k in f_facade for k in ("PONIENTE", "OESTE", "WEST")) or f_facade in ("1", "W"):
                        fac_key = "PONIENTE"
                    elif any(k in f_facade for k in ("ORIENTE", "ESTE", "EAST")):
                        fac_key = "ORIENTE"
                    elif any(k in f_facade for k in ("NORTE", "NORTH")) or f_facade in ("N",):
                        fac_key = "NORTE"
                    cands = [v for v in early_panels.values() if v["facade"] == fac_key]
                    if cands:
                        p_match = min(cands, key=lambda v: abs(v["u_center"] - dist_m))

                if p_match:
                    cx_d = p_match["pi_x"]
                    cy_d = p_match["pi_y"]
                elif any(k in f_facade for k in ("PONIENTE", "OESTE", "WEST")) or f_facade in ("1", "W"):
                    cx_d, cy_d = 0.0, dist_m
                elif any(k in f_facade for k in ("ORIENTE", "ESTE", "EAST")):
                    cx_d, cy_d = w, dist_m
                elif any(k in f_facade for k in ("SUR", "SOUTH")) or f_facade in ("A", "S"):
                    cx_d, cy_d = dist_m, 0.0
                elif any(k in f_facade for k in ("NORTE", "NORTH")) or f_facade in ("N",):
                    cx_d, cy_d = dist_m, l
                else:
                    continue

                # Muestrear circunferencia y recortar estrictamente los arcos interiores al polígono real de la nave
                num_steps = 180
                circle_pts = [
                    (
                        cx_d + r_norm * math.cos(2.0 * math.pi * step / num_steps),
                        cy_d + r_norm * math.sin(2.0 * math.pi * step / num_steps),
                    )
                    for step in range(num_steps + 1)
                ]

                arcs_inside = []
                cur_arc = []
                for idx_s in range(num_steps):
                    pa = circle_pts[idx_s]
                    pb = circle_pts[idx_s + 1]
                    in_a = _is_pt_inside_nave(pa)
                    in_b = _is_pt_inside_nave(pb)
                    if in_a and in_b:
                        pm = ((pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5)
                        if _is_pt_inside_nave(pm):
                            if not cur_arc:
                                cur_arc.append(pa)
                            cur_arc.append(pb)
                        else:
                            p_exit = _find_boundary_intersection(pa, pm)
                            if not cur_arc:
                                cur_arc.append(pa)
                            cur_arc.append(p_exit)
                            if len(cur_arc) >= 2:
                                arcs_inside.append(cur_arc)
                            p_enter = _find_boundary_intersection(pb, pm)
                            cur_arc = [p_enter, pb]
                    elif in_a and not in_b:
                        p_exit = _find_boundary_intersection(pa, pb)
                        if not cur_arc:
                            cur_arc.append(pa)
                        cur_arc.append(p_exit)
                        if len(cur_arc) >= 2:
                            arcs_inside.append(cur_arc)
                        cur_arc = []
                    elif not in_a and in_b:
                        p_enter = _find_boundary_intersection(pb, pa)
                        cur_arc = [p_enter, pb]

                if len(cur_arc) >= 2:
                    arcs_inside.append(cur_arc)

                for arc_pts in arcs_inside:
                    poly_3d = [(pt[0], pt[1], 0.03) for pt in arc_pts]
                    add_face(
                        poly_3d,
                        radius_col,
                        (0, 0, 1),
                        radius_pen,
                        depth_bias=85000.0,
                        meta={"type": "emergency_radius", "is_polyline": True, "no_brush": True},
                    )

        # ---------------------------------------------------------
        # 2. Ejes en el piso
        # ---------------------------------------------------------
        grids = self.warehouse.calculate_grids()

        # ---------------------------------------------------------
        # 3. Columnas Estructurales 3D (Principales y Secundarias)
        # ---------------------------------------------------------
        wall_th = 0.20  # Espesor real de muro perimetral
        columns = self.warehouse.calculate_columns()
        sel_found_cols = getattr(self, 'selected_foundation_columns', set())
        if self.show_columns:
            prim_raw = getattr(self.warehouse, 'selected_primary_col', '')
            prim_fam, prim_type = self._parse_family_and_type(prim_raw)
            sec_raw = getattr(self.warehouse, 'selected_secundary_col', '')
            sec_fam, sec_type = self._parse_family_and_type(sec_raw)

            import re
            m_prim = re.search(r'(\d+(?:\.\d+)?)\s*m', prim_raw)
            prim_col_size = float(m_prim.group(1)) if m_prim else 0.40
            m_sec = re.search(r'(\d+(?:\.\d+)?)\s*m', sec_raw)
            sec_col_size = float(m_sec.group(1)) if m_sec else 0.36
            is_tu = "tilt" in self.warehouse.wall_system.lower()
            grids_x = grids["Grids_X"]
            grids_y = grids["Grids_Y"]
            nx = len(grids_x)
            ny = len(grids_y)

            def get_col_top_z(y_coord):
                # Constructivamente: las columnas estructurales suben hasta abajo de la cubierta
                return get_roof_z(y_coord) - 0.20

            perim_qpoly = QPolygonF([QPointF(p[0], p[1]) for p in perim_poly])

            def fit_column(xc, yc, size):
                hs = size / 2.0
                eps = 0.05
                # Si centrada cabe completamente en el polígono, mantener centrada
                corners = [
                    QPointF(xc - hs, yc - hs),
                    QPointF(xc + hs, yc - hs),
                    QPointF(xc + hs, yc + hs),
                    QPointF(xc - hs, yc + hs)
                ]
                if all(perim_qpoly.containsPoint(c, Qt.FillRule.WindingFill) for c in corners):
                    return (xc - hs, xc + hs, yc - hs, yc + hs)

                # Si penetra algún muro perimetral o esquina exterior, buscar el desplazamiento que la inserte al interior
                shifts = [
                    (hs + eps, 0), (-hs - eps, 0), (0, hs + eps), (0, -hs - eps),
                    (hs + eps, hs + eps), (hs + eps, -hs - eps), (-hs - eps, hs + eps), (-hs - eps, -hs - eps),
                    (size + eps, 0), (-size - eps, 0), (0, size + eps), (0, -size - eps),
                    (size + eps, size + eps), (size + eps, -size - eps), (-size - eps, size + eps), (-size - eps, -size - eps)
                ]
                for sx, sy in shifts:
                    cx = xc + sx
                    cy = yc + sy
                    corners = [
                        QPointF(cx - hs, cy - hs),
                        QPointF(cx + hs, cy - hs),
                        QPointF(cx + hs, cy + hs),
                        QPointF(cx - hs, cy + hs)
                    ]
                    if all(perim_qpoly.containsPoint(c, Qt.FillRule.WindingFill) for c in corners):
                        return (cx - hs, cx + hs, cy - hs, cy + hs)

                return (xc - hs, xc + hs, yc - hs, yc + hs)

            def draw_col_3d(xc, yc, z_top, size, color, pen=None, col_id="Col", col_name="Columna", is_primary=True, clean_cid=""):
                x0, x1, y0, y1 = fit_column(xc, yc, size)
                c_fam = prim_fam if is_primary else sec_fam
                c_type = prim_type if is_primary else sec_type
                c_meta = {
                    "type": "column",
                    "column_id": clean_cid or col_id,
                    "family": c_fam,
                    "family_type": c_type,
                    "id": clean_cid or col_id,
                    "name": col_name,
                    "size": f"{size*100:.0f}×{size*100:.0f} cm",
                    "height": f"{z_top:.2f} m",
                    "is_primary": bool(is_primary),
                    "column_part": "shaft",
                }
                c_meta_base_shaft = dict(c_meta, column_part="shaft_base")

                # Placa Base 3D y pernos de anclaje en el desplante de cada columna (z=0.00 a z=0.08m)
                c_xc = (x0 + x1) / 2.0
                c_yc = (y0 + y1) / 2.0
                bp_half = size * 0.72
                bp_meta = {
                    "type": "column",
                    "column_id": clean_cid or col_id,
                    "family": "HMO_CONEXION: Placa Base",
                    "family_type": "Placa Base A36 con 4 Pernos A325",
                    "id": clean_cid or col_id,
                    "name": "Placas Base y Anclajes de Columnas",
                    "is_primary": bool(is_primary),
                    "column_part": "base_plate",
                }
                bp_col = QColor("#475569")
                bp_pen = QPen(QColor("#1E293B"), 1.1)
                add_box_3d(c_xc - bp_half, c_xc + bp_half, c_yc - bp_half, c_yc + bp_half, 0.0, 0.08, bp_col, bp_pen, depth_bias=0.11, meta=bp_meta)
                
                is_ipr = "ipr" in str(prim_raw if is_primary else sec_raw).lower()
                if is_ipr:
                    d = size
                    bf = size * 0.85
                    tf = max(0.024, size * 0.08)
                    tw = max(0.016, size * 0.05)
                    
                    xl = c_xc - bf / 2.0
                    xr = c_xc + bf / 2.0
                    xwl = c_xc - tw / 2.0
                    xwr = c_xc + tw / 2.0
                    
                    ys = c_yc - d / 2.0
                    ysi = ys + tf
                    yni = c_yc + d / 2.0 - tf
                    yn = c_yc + d / 2.0
                    
                    z_blk_split = min(z_top, max(0.30, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                    col_cuts = [0.0]
                    zc_step = 0.60
                    while col_cuts[-1] + zc_step < z_blk_split - 0.05:
                        col_cuts.append(col_cuts[-1] + zc_step)
                    if z_blk_split > col_cuts[-1] + 0.05:
                        col_cuts.append(z_blk_split)
                    if z_top > col_cuts[-1] + 0.05:
                        col_cuts.append(z_top)
                    col_z_bands = [(col_cuts[k], col_cuts[k+1]) for k in range(len(col_cuts) - 1)]

                    # 12 Caras verticales perimetrales del perfil IPR
                    for z0, z1 in col_z_bands:
                        band_meta = c_meta_base_shaft if z0 < 0.05 else c_meta
                        # 1. Cara Sur del Patín Sur
                        add_face([(xl, ys, z0), (xr, ys, z0), (xr, ys, z1), (xl, ys, z1)], color, (0, -1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 2. Cara Este del Patín Sur
                        add_face([(xr, ys, z0), (xr, ysi, z0), (xr, ysi, z1), (xr, ys, z1)], color, (1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 3. Cara Norte interior del Patín Sur (lado Este)
                        add_face([(xr, ysi, z0), (xwr, ysi, z0), (xwr, ysi, z1), (xr, ysi, z1)], color, (0, 1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 4. Cara Este del Alma
                        add_face([(xwr, ysi, z0), (xwr, yni, z0), (xwr, yni, z1), (xwr, ysi, z1)], color, (1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 5. Cara Sur interior del Patín Norte (lado Este)
                        add_face([(xwr, yni, z0), (xr, yni, z0), (xr, yni, z1), (xwr, yni, z1)], color, (0, -1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 6. Cara Este del Patín Norte
                        add_face([(xr, yni, z0), (xr, yn, z0), (xr, yn, z1), (xr, yni, z1)], color, (1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 7. Cara Norte del Patín Norte
                        add_face([(xr, yn, z0), (xl, yn, z0), (xl, yn, z1), (xr, yn, z1)], color, (0, 1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 8. Cara Oeste del Patín Norte
                        add_face([(xl, yn, z0), (xl, yni, z0), (xl, yni, z1), (xl, yn, z1)], color, (-1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 9. Cara Sur interior del Patín Norte (lado Oeste)
                        add_face([(xl, yni, z0), (xwl, yni, z0), (xwl, yni, z1), (xl, yni, z1)], color, (0, -1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 10. Cara Oeste del Alma
                        add_face([(xwl, yni, z0), (xwl, ysi, z0), (xwl, ysi, z1), (xwl, yni, z1)], color, (-1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 11. Cara Norte interior del Patín Sur (lado Oeste)
                        add_face([(xwl, ysi, z0), (xl, ysi, z0), (xl, ysi, z1), (xwl, ysi, z1)], color, (0, 1, 0), pen, depth_bias=0.12, meta=band_meta)
                        # 12. Cara Oeste del Patín Sur
                        add_face([(xl, ysi, z0), (xl, ys, z0), (xl, ys, z1), (xl, ysi, z1)], color, (-1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                    
                    # 3 Caras superiores (Capitel)
                    add_face([(xl, ys, z_top), (xr, ys, z_top), (xr, ysi, z_top), (xl, ysi, z_top)], color, (0, 0, 1), pen, depth_bias=0.12, meta=c_meta)
                    add_face([(xwl, ysi, z_top), (xwr, ysi, z_top), (xwr, yni, z_top), (xwl, yni, z_top)], color, (0, 0, 1), pen, depth_bias=0.12, meta=c_meta)
                    add_face([(xl, yni, z_top), (xr, yni, z_top), (xr, yn, z_top), (xl, yn, z_top)], color, (0, 0, 1), pen, depth_bias=0.12, meta=c_meta)
                else:
                    z_blk_split = min(z_top, max(0.30, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                    col_cuts = [0.0]
                    zc_step = 0.60
                    while col_cuts[-1] + zc_step < z_blk_split - 0.05:
                        col_cuts.append(col_cuts[-1] + zc_step)
                    if z_blk_split > col_cuts[-1] + 0.05:
                        col_cuts.append(z_blk_split)
                    if z_top > col_cuts[-1] + 0.05:
                        col_cuts.append(z_top)
                    col_z_bands = [(col_cuts[k], col_cuts[k+1]) for k in range(len(col_cuts) - 1)]
                    # Bias positivo moderado (+0.12) para que las columnas estructurales interiores queden detrás de muros frontales
                    for z0, z1 in col_z_bands:
                        band_meta = c_meta_base_shaft if z0 < 0.05 else c_meta
                        add_face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], color, (0, -1, 0), pen, depth_bias=0.12, meta=band_meta)
                        add_face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], color, (1, 0, 0), pen, depth_bias=0.12, meta=band_meta)
                        add_face([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], color, (0, 1, 0), pen, depth_bias=0.12, meta=band_meta)
                        add_face([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], color, (-1, 0, 0), pen, depth_bias=0.12, meta=band_meta)

            prim_col_color = QColor("#10b981")
            sec_col_color = QColor("#6990AB")  # State Blue para secundarias
            col_pen = QPen(QColor("#18283A"), 1.0)

            # 3.1 Columnas Estructurales completas (Principales y Secundarias de calculate_columns)
            for col in columns:
                cx = col["x"]
                cy = col["y"]
                is_prim = col.get("is_primary", True)
                top_z = get_col_top_z(cy)
                sz = prim_col_size if is_prim else sec_col_size
                clean_cid = self.warehouse.get_column_id(col)
                if clean_cid in sel_found_cols:
                    color = QColor("#F97316")
                else:
                    color = prim_col_color if is_prim else sec_col_color
                cid = f"Col_{col.get('grid_x', '')}_{col.get('grid_y', '')}" if col.get('grid_x') else f"ColSec_{col.get('name', 'Sec')}"
                draw_col_3d(cx, cy, top_z, sz, color, col_pen, col_id=cid, col_name=col.get("name", "Columna"), is_primary=is_prim, clean_cid=clean_cid)

        # 3.2 Cimentaciones Estructurales 3D (Zapatas aisladas, pilotes, cimentación corrida)
        if getattr(self, 'show_foundations', True):
            foundations_map = getattr(self.warehouse, 'column_foundations', {})
            found_pen = QPen(QColor("#475569"), 1.0)
            found_sel_pen = QPen(QColor("#EA580C"), 2.0)

            # 3.2.1 Cimentación Corrida Perimetral para Muros 3D (sigue el perímetro exacto de muros)
            if getattr(self.warehouse, 'wall_foundation_modeled', False) or getattr(self, 'is_monochromatic', False):
                fw_segments = self.warehouse.calculate_wall_foundations() if hasattr(self.warehouse, 'calculate_wall_foundations') else []
                wf_col = QColor("#8B5CF6")
                wf_pen = QPen(QColor("#7C3AED"), 1.2)
                fw = float(getattr(self.warehouse, 'wall_foundation_width', 1.20))
                wf_meta = {
                    "type": "foundation",
                    "sub_type": "strip_wall",
                    "name": "Zapata Corrida Perimetral de Muro",
                    "family": "HMO_STRUCTURAL FOUNDATION: Cimentación Corrida",
                    "family_type": f"Zapata Corrida Perimetral B={fw:.2f}m",
                    "element": "Zapata Corrida Perimetral de Muro",
                }

                for seg in fw_segments:
                    poly_2d = seg["polygon"]  # [p_ext_start, p_ext_end, p_int_end, p_int_start]
                    felev = seg["elevation"]
                    fdepth = seg["depth"]
                    z0 = felev
                    z1 = felev + fdepth

                    # Mapear a 3D canonical: (x, l - y)
                    p_ext_s_3d = (poly_2d[0][0], l - poly_2d[0][1])
                    p_ext_e_3d = (poly_2d[1][0], l - poly_2d[1][1])
                    p_int_e_3d = (poly_2d[2][0], l - poly_2d[2][1])
                    p_int_s_3d = (poly_2d[3][0], l - poly_2d[3][1])

                    # Cara Superior (+Z)
                    top_pts = [
                        (p_ext_s_3d[0], p_ext_s_3d[1], z1),
                        (p_ext_e_3d[0], p_ext_e_3d[1], z1),
                        (p_int_e_3d[0], p_int_e_3d[1], z1),
                        (p_int_s_3d[0], p_int_s_3d[1], z1),
                    ]
                    add_face(top_pts, wf_col, (0, 0, 1), wf_pen, depth_bias=0.08, meta=wf_meta)

                    # Cara Inferior (-Z)
                    bot_pts = [
                        (p_ext_s_3d[0], p_ext_s_3d[1], z0),
                        (p_int_s_3d[0], p_int_s_3d[1], z0),
                        (p_int_e_3d[0], p_int_e_3d[1], z0),
                        (p_ext_e_3d[0], p_ext_e_3d[1], z0),
                    ]
                    add_face(bot_pts, wf_col, (0, 0, -1), wf_pen, depth_bias=0.08, meta=wf_meta)

                    # Cara Exterior
                    ext_pts = [
                        (p_ext_s_3d[0], p_ext_s_3d[1], z0),
                        (p_ext_e_3d[0], p_ext_e_3d[1], z0),
                        (p_ext_e_3d[0], p_ext_e_3d[1], z1),
                        (p_ext_s_3d[0], p_ext_s_3d[1], z1),
                    ]
                    add_face(ext_pts, wf_col, (0, 1, 0), wf_pen, depth_bias=0.08, meta=wf_meta)

                    # Cara Interior
                    int_pts = [
                        (p_int_e_3d[0], p_int_e_3d[1], z0),
                        (p_int_s_3d[0], p_int_s_3d[1], z0),
                        (p_int_s_3d[0], p_int_s_3d[1], z1),
                        (p_int_e_3d[0], p_int_e_3d[1], z1),
                    ]
                    add_face(int_pts, wf_col, (0, -1, 0), wf_pen, depth_bias=0.08, meta=wf_meta)

            default_col_fnd_cfg = self.warehouse.get_current_foundation_config("isolated") if (not foundations_map and getattr(self, 'is_monochromatic', False) and hasattr(self.warehouse, 'get_current_foundation_config')) else None
            for col in columns:
                clean_cid = self.warehouse.get_column_id(col)
                cfg = foundations_map.get(clean_cid) or default_col_fnd_cfg
                if not cfg:
                    continue

                cx = col["x"]
                cy = col["y"]
                is_sel = clean_cid in sel_found_cols
                ftype = cfg.get("type", "isolated")
                
                b_pen = found_sel_pen if is_sel else found_pen
                b_col = QColor("#FB923C") if is_sel else QColor("#94A3B8")
                p_col = QColor("#F97316") if is_sel else QColor("#64748B")

                if ftype == "isolated":
                    bw = float(cfg.get("width", cfg.get("width_b", 2.50)))
                    bl = float(cfg.get("length", cfg.get("length_l", 2.50)))
                    depth = float(cfg.get("depth", cfg.get("depth_h", 0.60)))
                    elev = float(cfg.get("elevation", cfg.get("elevation_z", -1.50)))
                    footing_meta = {
                        "type": "foundation",
                        "sub_type": "isolated_footing",
                        "column_id": clean_cid,
                        "foundation_type": ftype,
                        "id": clean_cid,
                        "name": "Zapata Aislada de Concreto Armado",
                        "family": "HMO_STRUCTURAL FOUNDATION: Zapata Aislada",
                        "family_type": f"Zapata Aislada {bw:.2f}x{bl:.2f}x{depth:.2f}m",
                        "element": "Zapata Aislada de Concreto Armado",
                    }
                    add_box_3d(cx - bw/2.0, cx + bw/2.0, cy - bl/2.0, cy + bl/2.0, elev, elev + depth, b_col, b_pen, depth_bias=0.10, meta=footing_meta)
                    if cfg.get("has_pedestal", True):
                        pw = cfg.get("pedestal_width", 0.60)
                        pl = cfg.get("pedestal_length", 0.60)
                        ph = 0.0 - (elev + depth)
                        pedestal_meta = {
                            "type": "foundation",
                            "sub_type": "pedestal",
                            "column_id": clean_cid,
                            "foundation_type": ftype,
                            "id": clean_cid,
                            "name": "Pedestal / Dado de Concreto para Columna",
                            "family": "HMO_STRUCTURAL FOUNDATION: Pedestal Concreto",
                            "family_type": f"Dado/Pedestal {pw:.2f}x{pl:.2f}x{ph:.2f}m",
                            "element": "Pedestal / Dado de Concreto para Columna",
                        }
                        add_box_3d(cx - pw/2.0, cx + pw/2.0, cy - pl/2.0, cy + pl/2.0, elev + depth, 0.0, p_col, b_pen, depth_bias=0.11, meta=pedestal_meta)

                elif ftype == "piles":
                    cw = cfg.get("cap_width", 2.20)
                    cl = cfg.get("cap_length", 2.20)
                    cdepth = cfg.get("cap_depth", 0.80)
                    cap_meta = {
                        "type": "foundation",
                        "sub_type": "pile_cap",
                        "column_id": clean_cid,
                        "foundation_type": ftype,
                        "id": clean_cid,
                        "name": "Cabezal de Pilotes",
                        "family": "HMO_STRUCTURAL FOUNDATION: Cabezal Pilotes",
                        "family_type": f"Cabezal {cw:.2f}x{cl:.2f}x{cdepth:.2f}m",
                        "element": "Cabezal de Pilotes",
                    }
                    add_box_3d(cx - cw/2.0, cx + cw/2.0, cy - cl/2.0, cy + cl/2.0, -cdepth, 0.0, b_col, b_pen, depth_bias=0.10, meta=cap_meta)
                    
                    pdiam = cfg.get("pile_diameter", 0.60)
                    pdepth = cfg.get("pile_depth", 12.0)
                    pcount = cfg.get("pile_count", 4)
                    r_p = pdiam / 2.0
                    off_x = max(r_p + 0.10, (cw / 2.0) - r_p - 0.15)
                    off_y = max(r_p + 0.10, (cl / 2.0) - r_p - 0.15)
                    if pcount == 1:
                        p_offs = [(0, 0)]
                    elif pcount == 2:
                        p_offs = [(0, -off_y * 0.6), (0, off_y * 0.6)]
                    elif pcount == 3:
                        p_offs = [(0, -off_y * 0.7), (-off_x * 0.7, off_y * 0.5), (off_x * 0.7, off_y * 0.5)]
                    else:
                        p_offs = [(-off_x, -off_y), (off_x, -off_y), (-off_x, off_y), (off_x, off_y)]

                    pile_meta = {
                        "type": "foundation",
                        "sub_type": "pile",
                        "column_id": clean_cid,
                        "foundation_type": ftype,
                        "id": clean_cid,
                        "name": "Pilote de Cimentación Profunda",
                        "family": "HMO_STRUCTURAL FOUNDATION: Pilotes",
                        "family_type": f"Pilote D={pdiam:.2f}m L={pdepth:.2f}m",
                        "element": "Pilote de Cimentación Profunda",
                    }
                    for ox, oy in p_offs:
                        px = cx + ox
                        py = cy + oy
                        add_box_3d(px - r_p, px + r_p, py - r_p, py + r_p, -cdepth - pdepth, -cdepth, p_col, b_pen, depth_bias=0.09, meta=pile_meta)

                elif ftype == "strip":
                    sw = cfg.get("width", 1.50)
                    sdepth = cfg.get("depth", 0.40)
                    selev = cfg.get("elevation", -1.20)
                    strip_meta = {
                        "type": "foundation",
                        "sub_type": "strip_column",
                        "column_id": clean_cid,
                        "foundation_type": ftype,
                        "id": clean_cid,
                        "name": "Zapata Corrida para Columna",
                        "family": "HMO_STRUCTURAL FOUNDATION: Cimentación Corrida",
                        "family_type": f"Zapata Corrida B={sw:.2f}m",
                        "element": "Zapata Corrida para Columna",
                    }
                    add_box_3d(cx - sw/2.0, cx + sw/2.0, cy - sw/2.0, cy + sw/2.0, selev, selev + sdepth, b_col, b_pen, depth_bias=0.10, meta=strip_meta)

        # ---------------------------------------------------------
        # 4. Muros Perimetrales 3D con Despiece de Paneles (Piezas y Divisiones)
        # ---------------------------------------------------------
        perimeter_walls = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
        panel_outer_faces = {}
        for _wall in perimeter_walls:
            _facade = _wall["facade"]
            _nx, _ny = _wall["normal"]
            _norm_out = (_nx, -_ny, 0.0)
            for _panel in _wall.get("panels", []):
                _pi0, _pi1, _po1, _po0 = _panel["poly"]
                _pi0_3d = (_pi0[0], l - _pi0[1])
                _pi1_3d = (_pi1[0], l - _pi1[1])
                _po0_3d = (_po0[0], l - _po0[1])
                _po1_3d = (_po1[0], l - _po1[1])
                _wid = f"{_facade}_Seg{_wall['segment_index']+1}_Panel{_panel['panel_index']+1}"
                panel_outer_faces[_wid] = {
                    "pi0": _pi0_3d,
                    "pi1": _pi1_3d,
                    "po0": _po0_3d,
                    "po1": _po1_3d,
                    "norm": _norm_out,
                    "facade": _facade,
                    "y_outer": (_po0_3d[1] + _po1_3d[1]) / 2.0,
                    "x_outer": (_po0_3d[0] + _po1_3d[0]) / 2.0
                }
        if self.show_walls:
            # Niveles de desplante (Base) y superior (Top) configurados en el modelo
            base_lvl_name = getattr(self.warehouse, 'wall_base_level', 'NIVEL ANDEN')
            top_lvl_name = getattr(self.warehouse, 'wall_top_level', 'NSM - NIVEL SUPERIOR MURO')
            z_wall_base = self.warehouse.get_level_elevation(base_lvl_name, default=self.warehouse.base_level_offset)
            z_wall_top = self.warehouse.get_level_elevation(top_lvl_name, default=(h_ridge + parapet))

            # Alturas para coronamiento de muros
            if "ALERO" in top_lvl_name.upper() or "EAVES" in top_lvl_name.upper() or "ALTURA LIBRE" in top_lvl_name.upper():
                h_wall_south_north = z_wall_top
                h_wall_eaves_side = z_wall_top
                h_wall_ridge = z_wall_top
            elif "NSM" in top_lvl_name.upper() or "PRETIL" in top_lvl_name.upper():
                h_wall_south_north = h_eaves  # Fachadas Norte y Sur llegan al alero / canalón
                h_wall_eaves_side = h_eaves + parapet
                h_wall_ridge = h_ridge + parapet
            else:
                h_wall_south_north = min(z_wall_top, h_eaves) if z_wall_top <= h_eaves else z_wall_top
                h_wall_eaves_side = z_wall_top
                h_wall_ridge = z_wall_top

            pieces_per_bay = max(1, getattr(self.warehouse, 'walls_per_bay', 2))

            # Cortes horizontales si es precolado (Precast) según casilla 'Corta Muro' (splits_wall)
            levels = self.warehouse.calculate_levels()
            cutting_levels = [l for l in levels if getattr(l, 'splits_wall', False)] if is_precast else []
            inter_elevs = sorted([l.elevation for l in cutting_levels])

            # Colores de paneles de concreto arquitectónico (Gris Claro Simulación Concreto 100% Opaco)
            color_a = QColor(222, 226, 232, 255)       # Concreto gris claro base
            color_b = QColor(210, 215, 222, 255)       # Tono modular alternado para paneles
            cap_color = QColor(230, 234, 240, 255)     # Coronamiento superior iluminado
            joint_pen = QPen(QColor(70, 82, 96), 1.5)  # Junta de calafateo nítida entre paneles
            wall_th = 0.20                             # Espesor real de panel de muro (20 cm)

            grids_x = grids["Grids_X"]
            grids_y = grids["Grids_Y"]

            # Helper para obtener cortes verticales en Precast (inicia en z_wall_base)
            def get_z_slices(z_top_val):
                cuts = [z_wall_base]
                for elev in inter_elevs:
                    if z_wall_base + 0.05 < elev < z_top_val - 0.05:
                        cuts.append(elev)
                cuts.append(z_top_val)
                return sorted(list(set(cuts)))

            # A) Muros Perimetrales Generados a partir del Perimetro Trazado
            w_raw = getattr(self.warehouse, 'selected_wall_type', '')
            w_fam, w_type = self._parse_family_and_type(w_raw)
            if not w_type:
                w_type = f"HMO_{self.warehouse.wall_system.upper().replace(' ', '_')}_{int(wall_th*100)}cm"

            # Perfil superior en hastiales (cabeceras Este y Oeste)
            def gable_top_z(y_val):
                y_c = max(0.0, min(l, y_val))
                dist_to_ridge = abs(y_c - l / 2.0)
                return h_wall_eaves_side + (1.0 - dist_to_ridge / max(1e-4, l / 2.0)) * slope_rise

            perimeter_walls = self.warehouse.calculate_perimeter_walls()
            panel_idx = 0
            panel_outer_faces = {}

            ws_low_3d = self.warehouse.wall_system.lower()
            is_tu_3d = "tilt" in ws_low_3d
            is_lam_3d = not is_tu_3d and not is_precast
            block_h_cfg = max(0.20, min(4.00, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
            lam_subtype = str(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina'))

            for wall in perimeter_walls:
                facade = wall["facade"]
                nx, ny = wall["normal"]
                # En 3D canonical: Y es invertido con respecto a pantalla 2D (y_3d = l - y_screen)
                nx_3d = nx
                ny_3d = -ny
                norm_out = (nx_3d, ny_3d, 0.0)
                norm_in = (-nx_3d, -ny_3d, 0.0)

                for panel in wall.get("panels", []):
                    pi0, pi1, po1, po0 = panel["poly"]
                    col = color_a if (panel_idx % 2 == 0) else color_b

                    # Mapear coordenadas 2D a 3D canonical:
                    pi0_3d = (pi0[0], l - pi0[1])
                    pi1_3d = (pi1[0], l - pi1[1])
                    po0_3d = (po0[0], l - po0[1])
                    po1_3d = (po1[0], l - po1[1])

                    w_id_panel = f"{facade}_Seg{wall['segment_index']+1}_Panel{panel['panel_index']+1}"
                    panel_outer_faces[w_id_panel] = {
                        "pi0": pi0_3d,
                        "pi1": pi1_3d,
                        "po0": po0_3d,
                        "po1": po1_3d,
                        "norm": norm_out,
                        "facade": facade,
                        "y_outer": (po0_3d[1] + po1_3d[1]) / 2.0,
                        "x_outer": (po0_3d[0] + po1_3d[0]) / 2.0
                    }

                    if facade in ("NORTE", "SUR"):
                        # Fachadas Norte y Sur: rematan exactamente con la cubierta, NO suben y NO tienen pretil
                        z_top0 = get_roof_z(pi0_3d[1])
                        z_top1 = get_roof_z(pi1_3d[1])
                    else:
                        z_top0 = gable_top_z(pi0_3d[1])
                        z_top1 = gable_top_z(pi1_3d[1])

                    min_top = min(z_top0, z_top1)
                    cuts = get_z_slices(min_top)

                    meta_w = {
                        "type": "wall",
                        "family": w_fam,
                        "family_type": w_type,
                        "facade": facade,
                        "segment": wall["segment_index"],
                        "panel": panel["panel_index"],
                        "bay": wall["segment_index"],
                        "piece": panel["panel_index"],
                        "wall_id": f"{facade}_Seg{wall['segment_index']+1}_Panel{panel['panel_index']+1}",
                        "center_dist": panel["center"][0] if facade in ("NORTE", "SUR") else (l - panel["center"][1]),
                        "width": panel["width"]
                    }

                    if is_lam_3d:
                        is_panel_sub = "panel" in lam_subtype.lower()
                        is_full_sheet_panel = (
                            bool(self.warehouse.is_wall_full_sheet(w_id_panel))
                            if hasattr(self.warehouse, 'is_wall_full_sheet')
                            else False
                        )
                        if is_full_sheet_panel:
                            # Panel convertido a Todo Lámina (sin muro de block inferior):
                            # Si el desplante está bajo NPT (ej. Nivel Andén -1.20m), conservar únicamente el murete bajo 0.00
                            z_sheet_start = max(0.0, z_wall_base) if z_wall_base < 0.0 else z_wall_base
                            if z_wall_base < z_sheet_start - 0.02:
                                fnd_col = QColor(156, 166, 178, 255)
                                fnd_pen = QPen(QColor(71, 85, 105), 1.3)
                                pts_fnd_ext = [(po0_3d[0], po0_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_sheet_start), (po0_3d[0], po0_3d[1], z_sheet_start)]
                                pts_fnd_int = [(pi1_3d[0], pi1_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_sheet_start), (pi1_3d[0], pi1_3d[1], z_sheet_start)]
                                add_face(pts_fnd_ext, fnd_col, norm_out, fnd_pen, meta=meta_w)
                                add_face(pts_fnd_int, fnd_col, norm_in, fnd_pen, meta=meta_w)
                            z_lower_top = z_sheet_start
                            meta_upper = dict(meta_w, family_type=f"{lam_subtype} Completa (Sin Block)", wall_part="upper", is_full_sheet=True)
                        elif not is_panel_sub:
                            # 1. PARTE INFERIOR (LÁMINA): Muro de Block Perimetral (desde NPT/base hasta block_h_cfg)
                            z_blk_top = min(min_top, block_h_cfg)
                            z_blk_start = max(0.0, z_wall_base) if z_blk_top > 0.05 else z_wall_base

                            # Si el desplante está bajo NPT (ej. Nivel Andén -1.20m), dibujar murete de cimentación/andén debajo de Z=0.00
                            if z_wall_base < z_blk_start - 0.02:
                                fnd_col = QColor(156, 166, 178, 255)
                                fnd_pen = QPen(QColor(71, 85, 105), 1.3)
                                pts_fnd_ext = [(po0_3d[0], po0_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_blk_start), (po0_3d[0], po0_3d[1], z_blk_start)]
                                pts_fnd_int = [(pi1_3d[0], pi1_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_blk_start), (pi1_3d[0], pi1_3d[1], z_blk_start)]
                                add_face(pts_fnd_ext, fnd_col, norm_out, fnd_pen, meta=meta_w)
                                add_face(pts_fnd_int, fnd_col, norm_in, fnd_pen, meta=meta_w)

                            # Muro de Block de concreto con hiladas horizontales visibles y Dala de Cerramiento superior
                            dala_cap_h = min(0.18, max(0.08, (z_blk_top - z_blk_start) * 0.12))
                            z_courses_top = max(z_blk_start, z_blk_top - dala_cap_h)
                            course_step = 0.60  # Franjas de hiladas de block en 3D
                            block_col_1 = QColor(200, 192, 180, 255)  # Tono mampostería de block de concreto
                            block_col_2 = QColor(188, 180, 168, 255)
                            block_pen = QPen(QColor(92, 86, 78), 1.3)
                            meta_blk = dict(meta_w, family_type=f"Muro de Block H={block_h_cfg:.2f}m", wall_part="block")

                            z_c0 = z_blk_start
                            c_idx = 0
                            while z_c0 < z_courses_top - 0.02:
                                z_c1 = min(z_courses_top, z_c0 + course_step)
                                b_col = block_col_1 if (c_idx % 2 == 0) else block_col_2
                                pts_c_ext = [(po0_3d[0], po0_3d[1], z_c0), (po1_3d[0], po1_3d[1], z_c0), (po1_3d[0], po1_3d[1], z_c1), (po0_3d[0], po0_3d[1], z_c1)]
                                pts_c_int = [(pi1_3d[0], pi1_3d[1], z_c0), (pi0_3d[0], pi0_3d[1], z_c0), (pi0_3d[0], pi0_3d[1], z_c1), (pi1_3d[0], pi1_3d[1], z_c1)]
                                add_face(pts_c_ext, b_col, norm_out, block_pen, meta=meta_blk)
                                add_face(pts_c_int, b_col, norm_in, block_pen, meta=meta_blk)
                                z_c0 = z_c1
                                c_idx += 1

                            # Dala / Cerramiento de concreto armado rematando el Muro de Block
                            dala_top_col = QColor(125, 136, 150, 255)
                            dala_top_pen = QPen(QColor(51, 65, 85), 1.4)
                            if z_blk_top > z_courses_top + 0.01:
                                pts_dc_ext = [(po0_3d[0], po0_3d[1], z_courses_top), (po1_3d[0], po1_3d[1], z_courses_top), (po1_3d[0], po1_3d[1], z_blk_top), (po0_3d[0], po0_3d[1], z_blk_top)]
                                pts_dc_int = [(pi1_3d[0], pi1_3d[1], z_courses_top), (pi0_3d[0], pi0_3d[1], z_courses_top), (pi0_3d[0], pi0_3d[1], z_blk_top), (pi1_3d[0], pi1_3d[1], z_blk_top)]
                                add_face(pts_dc_ext, dala_top_col, norm_out, dala_top_pen, meta=meta_blk)
                                add_face(pts_dc_int, dala_top_col, norm_in, dala_top_pen, meta=meta_blk)

                            pts_blk_cap = [(pi0_3d[0], pi0_3d[1], z_blk_top), (pi1_3d[0], pi1_3d[1], z_blk_top), (po1_3d[0], po1_3d[1], z_blk_top), (po0_3d[0], po0_3d[1], z_blk_top)]
                            add_face(pts_blk_cap, QColor(108, 120, 135, 255), (0, 0, 1), dala_top_pen, meta=meta_blk)
                            z_lower_top = z_blk_top
                            meta_upper = dict(meta_w, family_type=f"Lámina Superior (Sobre Block {block_h_cfg:.2f}m)", wall_part="upper")
                        else:
                            # 1. PARTE INFERIOR (PANEL): Dala de Desplante de concreto
                            dala_h = float(getattr(self.warehouse, 'dala_height', 0.30))
                            z_dala_top = min(min_top, z_wall_base + dala_h)
                            dala_col = QColor(165, 175, 188, 255)
                            dala_pen = QPen(QColor(71, 85, 105), 1.5)
                            dala_cap_col = QColor(145, 158, 173, 255)
                            meta_dala = dict(meta_w, family_type=f"Dala de Desplante H={dala_h:.2f}m", wall_part="dala")

                            pts_dala_ext = [(po0_3d[0], po0_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_wall_base), (po1_3d[0], po1_3d[1], z_dala_top), (po0_3d[0], po0_3d[1], z_dala_top)]
                            pts_dala_int = [(pi1_3d[0], pi1_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_wall_base), (pi0_3d[0], pi0_3d[1], z_dala_top), (pi1_3d[0], pi1_3d[1], z_dala_top)]
                            add_face(pts_dala_ext, dala_col, norm_out, dala_pen, meta=meta_dala)
                            add_face(pts_dala_int, dala_col, norm_in, dala_pen, meta=meta_dala)

                            pts_dala_cap = [(pi0_3d[0], pi0_3d[1], z_dala_top), (pi1_3d[0], pi1_3d[1], z_dala_top), (po1_3d[0], po1_3d[1], z_dala_top), (po0_3d[0], po0_3d[1], z_dala_top)]
                            add_face(pts_dala_cap, dala_cap_col, (0, 0, 1), dala_pen, meta=meta_dala)
                            z_lower_top = z_dala_top
                            meta_upper = dict(meta_w, family_type=f"Panel Aislado Multipanel (Sobre Dala {dala_h:.2f}m)", wall_part="upper")

                        # 2. PARTE SUPERIOR: Lámina o Panel que arranca de la parte superior del muro de block / dala
                        lam_col_a = QColor(235, 241, 248, 255) if is_panel_sub else QColor(216, 226, 238, 255)
                        lam_col_b = QColor(224, 232, 242, 255) if is_panel_sub else QColor(200, 213, 228, 255)
                        lam_pen = QPen(QColor(100, 116, 139) if is_panel_sub else QColor(71, 85, 105), 1.1)

                        # Remeter ligeramente el paño de lámina sobre el muro de block para apreciar el escalón de la dala
                        inset_ext = 0.0 if is_panel_sub else 0.05
                        po0_lam = (po0_3d[0] - norm_out[0] * inset_ext, po0_3d[1] - norm_out[1] * inset_ext)
                        po1_lam = (po1_3d[0] - norm_out[0] * inset_ext, po1_3d[1] - norm_out[1] * inset_ext)

                        p_width = max(0.5, float(panel.get("width", 6.0)))
                        mod_w = 1.20 if is_panel_sub else 1.00
                        n_mods = max(1, min(16, int(round(p_width / mod_w))))
                        for m_i in range(n_mods):
                            t0 = m_i / float(n_mods)
                            t1 = (m_i + 1) / float(n_mods)
                            xo0 = po0_lam[0] + t0 * (po1_lam[0] - po0_lam[0])
                            yo0 = po0_lam[1] + t0 * (po1_lam[1] - po0_lam[1])
                            xo1 = po0_lam[0] + t1 * (po1_lam[0] - po0_lam[0])
                            yo1 = po0_lam[1] + t1 * (po1_lam[1] - po0_lam[1])

                            xi0 = pi0_3d[0] + t0 * (pi1_3d[0] - pi0_3d[0])
                            yi0 = pi0_3d[1] + t0 * (pi1_3d[1] - pi0_3d[1])
                            xi1 = pi0_3d[0] + t1 * (pi1_3d[0] - pi0_3d[0])
                            yi1 = pi0_3d[1] + t1 * (pi1_3d[1] - pi0_3d[1])

                            zt0 = z_top0 + t0 * (z_top1 - z_top0)
                            zt1 = z_top0 + t1 * (z_top1 - z_top0)
                            m_col = lam_col_a if (m_i % 2 == 0) else lam_col_b

                            pts_lam_ext = [(xo0, yo0, z_lower_top), (xo1, yo1, z_lower_top), (xo1, yo1, zt1), (xo0, yo0, zt0)]
                            pts_lam_int = [(xi1, yi1, z_lower_top), (xi0, yi0, z_lower_top), (xi0, yi0, zt0), (xi1, yi1, zt1)]
                            add_face(pts_lam_ext, m_col, norm_out, lam_pen, meta=meta_upper)
                            add_face(pts_lam_int, m_col, norm_in, lam_pen, meta=meta_upper)

                        # Coronamiento / Botaguas superior de lámina/panel
                        meta_cap_lam = dict(meta_upper, wall_part="cap")
                        pts_cap = [(pi0_3d[0], pi0_3d[1], z_top0), (pi1_3d[0], pi1_3d[1], z_top1), (po1_lam[0], po1_lam[1], z_top1), (po0_lam[0], po0_lam[1], z_top0)]
                        add_face(pts_cap, QColor(148, 163, 184, 255), (0, 0, 1), lam_pen, meta=meta_cap_lam)
                    else:
                        meta_panel_c = dict(meta_w, wall_part="panel")
                        meta_cap_c = dict(meta_w, wall_part="cap")
                        # Tiers inferiores de concreto (Tilt-up / Precast)
                        for t in range(len(cuts) - 1):
                            z0 = cuts[t]
                            z1 = cuts[t + 1]
                            # Cara exterior
                            pts_ext = [(po0_3d[0], po0_3d[1], z0), (po1_3d[0], po1_3d[1], z0), (po1_3d[0], po1_3d[1], z1), (po0_3d[0], po0_3d[1], z1)]
                            add_face(pts_ext, col, norm_out, joint_pen, meta=meta_panel_c)
                            # Cara interior
                            pts_int = [(pi1_3d[0], pi1_3d[1], z0), (pi0_3d[0], pi0_3d[1], z0), (pi0_3d[0], pi0_3d[1], z1), (pi1_3d[0], pi1_3d[1], z1)]
                            add_face(pts_int, col, norm_in, joint_pen, meta=meta_panel_c)

                        # Tier superior que llega al coronamiento / pretil
                        z_base_top = cuts[-1]
                        pts_top_ext = [(po0_3d[0], po0_3d[1], z_base_top), (po1_3d[0], po1_3d[1], z_base_top), (po1_3d[0], po1_3d[1], z_top1), (po0_3d[0], po0_3d[1], z_top0)]
                        pts_top_int = [(pi1_3d[0], pi1_3d[1], z_base_top), (pi0_3d[0], pi0_3d[1], z_base_top), (pi0_3d[0], pi0_3d[1], z_top0), (pi1_3d[0], pi1_3d[1], z_top1)]
                        add_face(pts_top_ext, col, norm_out, joint_pen, meta=meta_panel_c)
                        add_face(pts_top_int, col, norm_in, joint_pen, meta=meta_panel_c)

                        # Coronamiento superior
                        pts_cap = [(pi0_3d[0], pi0_3d[1], z_top0), (pi1_3d[0], pi1_3d[1], z_top1), (po1_3d[0], po1_3d[1], z_top1), (po0_3d[0], po0_3d[1], z_top0)]
                        add_face(pts_cap, cap_color, (0, 0, 1), joint_pen, meta=meta_cap_c)

                        # Cantos laterales del panel (para cerrar el espesor del muro en juntas verticales y esquinas separadas)
                        z_bot_c = cuts[0]
                        pts_side0 = [(pi0_3d[0], pi0_3d[1], z_bot_c), (po0_3d[0], po0_3d[1], z_bot_c), (po0_3d[0], po0_3d[1], z_top0), (pi0_3d[0], pi0_3d[1], z_top0)]
                        pts_side1 = [(po1_3d[0], po1_3d[1], z_bot_c), (pi1_3d[0], pi1_3d[1], z_bot_c), (pi1_3d[0], pi1_3d[1], z_top1), (po1_3d[0], po1_3d[1], z_top1)]
                        add_face(pts_side0, col, (norm_out[1], -norm_out[0], 0.0), joint_pen, meta=meta_panel_c)
                        add_face(pts_side1, col, (-norm_out[1], norm_out[0], 0.0), joint_pen, meta=meta_panel_c)

                    panel_idx += 1

        # ---------------------------------------------------------
        # 5. Vanos 3D en Muros (Emplazados Individualmente por Selección 3D)
        # ---------------------------------------------------------
        if self.show_openings:
            def _resolve_panel_geom_3d(w_id: str, f_up: str, u_ref: float):
                p_g = panel_outer_faces.get(w_id)
                if p_g:
                    return p_g
                if not panel_outer_faces:
                    return None
                fac_k = "SUR"
                if any(k in f_up for k in ("PONIENTE", "OESTE", "WEST")) or f_up in ("1", "W") or f_up.startswith("EJE 1"):
                    fac_k = "PONIENTE"
                elif any(k in f_up for k in ("ORIENTE", "ESTE", "EAST")):
                    fac_k = "ORIENTE"
                elif any(k in f_up for k in ("NORTE", "NORTH")) or f_up in ("N",):
                    fac_k = "NORTE"
                cands = [v for v in panel_outer_faces.values() if str(v.get("facade", "")).upper() == fac_k]
                if not cands:
                    return None
                if fac_k in ("NORTE", "SUR"):
                    return min(cands, key=lambda v: abs(v["x_outer"] - u_ref))
                return min(cands, key=lambda v: abs(v["y_outer"] - u_ref))

            def make_opening_face(pts_2d, f_clean, depth_bias, color, pen=None, meta=None):
                """Convierte polígonos 2D locales (u, z) a coordenadas 3D según la fachada exterior del muro anfitrión."""
                f_up = str(f_clean).strip().upper()
                w_id = meta.get("wall_id", "") if meta else ""
                u_avg = sum(pt[0] for pt in pts_2d) / max(1, len(pts_2d)) if pts_2d else 0.0
                panel_geom = _resolve_panel_geom_3d(w_id, f_up, u_avg)

                if any(k in f_up for k in ("PONIENTE", "OESTE", "WEST")) or f_up in ("1", "W") or f_up.startswith("EJE 1"):
                    xp = (panel_geom["x_outer"] - 0.015) if panel_geom else (x_poniente - wall_th - 0.015)
                    pts3d = [(xp, u, z) for (u, z) in reversed(pts_2d)]
                    norm = (-1.0, 0.0, 0.0)
                elif any(k in f_up for k in ("ORIENTE", "ESTE", "EAST")):
                    xo = (panel_geom["x_outer"] + 0.015) if panel_geom else (x_oriente + wall_th + 0.015)
                    pts3d = [(xo, u, z) for (u, z) in pts_2d]
                    norm = (1.0, 0.0, 0.0)
                elif any(k in f_up for k in ("SUR", "SOUTH")) or f_up in ("A", "S") or f_up.startswith("EJE A"):
                    ys = (panel_geom["y_outer"] - 0.015) if panel_geom else (y_sur - wall_th - 0.015)
                    pts3d = [(u, ys, z) for (u, z) in pts_2d]
                    norm = (0.0, -1.0, 0.0)
                elif any(k in f_up for k in ("NORTE", "NORTH")) or f_up in ("N",):
                    yn = (panel_geom["y_outer"] + 0.015) if panel_geom else (y_norte + wall_th + 0.015)
                    pts3d = [(u, yn, z) for (u, z) in reversed(pts_2d)]
                    norm = (0.0, 1.0, 0.0)
                else:
                    return
                add_face(pts3d, color, norm, pen, depth_bias=depth_bias, meta=meta)

            def add_rect(u0, u1, z0, z1, f_clean, depth_bias, color, pen=None, meta=None):
                """Añade un rectángulo alineado en el espacio local (u, z)."""
                pts_2d = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
                make_opening_face(pts_2d, f_clean, depth_bias, color, pen, meta)

            def add_circle(uc, zc, radius, f_clean, depth_bias, color, pen=None, segments=18, meta=None):
                """Añade un polígono circular regular en el espacio local (u, z)."""
                pts_2d = []
                for i in range(segments):
                    ang = 2.0 * math.pi * i / segments
                    pts_2d.append((uc + radius * math.cos(ang), zc + radius * math.sin(ang)))
                make_opening_face(pts_2d, f_clean, depth_bias, color, pen, meta)

            # Renderizado detallado y realista de cada familia de vanos
            perim_walls_3d = self.warehouse.calculate_perimeter_walls() if hasattr(self.warehouse, 'calculate_perimeter_walls') else []
            for op in getattr(self.warehouse, 'placed_wall_openings', []):
                resolved_pos = (
                    self.warehouse.resolve_opening_position(op, perim_walls_3d)
                    if hasattr(self.warehouse, 'resolve_opening_position')
                    else {"dist": float(op.get("dist", 0.0)), "facade": str(op.get("facade", "Sur")).upper()}
                )
                f_clean = str(resolved_pos.get("facade") or op.get("facade", "Sur")).upper()
                dist = float(resolved_pos.get("dist", op.get("dist", 0.0)))
                wm = float(op.get("width_m", 1.20))
                hm = float(op.get("height_m", 2.20))
                sm = float(op.get("sill_m", 0.0))
                op_type = op.get("opening_type", "")
                wall_id = op.get("wall_id", "")

                u0 = dist - wm / 2.0
                u1 = dist + wm / 2.0
                z0 = max(0.0, sm)
                z1 = z0 + hm
                uc = dist
                zc = z0 + hm / 2.0

                op_fam, op_type_name = self._parse_family_and_type(op.get("family_type", ""))
                base_meta = {"type": "opening", "family": op_fam, "family_type": op_type_name, "op_type": op_type, "wall_id": wall_id}

                # -------------------------------------------------------------
                # A) EXTRACTOR INDUSTRIAL DE PARED (EXHAUST)
                # -------------------------------------------------------------
                if op_type == "EXHAUST":
                    # 1. Marco exterior cuadrado de lámina galvanizada
                    col_housing = QColor("#334155")
                    pen_housing = QPen(QColor("#1E293B"), 1.8)
                    add_rect(u0, u1, z0, z1, f_clean, -20.0, col_housing, pen_housing, base_meta)

                    # 2. Visera / alero deflector superior contra lluvia
                    col_visor = QColor("#64748B")
                    pen_visor = QPen(QColor("#1E293B"), 1.2)
                    add_rect(u0 - 0.05, u1 + 0.05, z1 - 0.06, z1 + 0.08, f_clean, -22.0, col_visor, pen_visor, base_meta)

                    # 3. Cavidad oscura interior de succión (paso en muro)
                    col_cavity = QColor("#0B0F17")
                    flange = 0.07 * min(wm, hm)
                    add_rect(u0 + flange, u1 - flange, z0 + flange, z1 - flange, f_clean, -22.0, col_cavity, None, base_meta)

                    # 4. Aro / tobera circular venturi del ventilador
                    r_shroud = min(wm, hm) * 0.42
                    col_shroud = QColor("#090D16")
                    pen_shroud = QPen(QColor("#94A3B8"), 2.4)
                    add_circle(uc, zc, r_shroud, f_clean, -24.0, col_shroud, pen_shroud, segments=20, meta=base_meta)

                    # 5. Aspas aerodinámicas radiales del ventilador (5 aspas)
                    r_hub = r_shroud * 0.28
                    r_blade = r_shroud - 0.02
                    col_blade = QColor("#CBD5E1")
                    pen_blade = QPen(QColor("#475569"), 1.0)
                    for k in range(5):
                        ang = k * (2.0 * math.pi / 5.0) + 0.25
                        # Polígono cuadrilátero aerodinámico para cada aspa
                        blade_pts = [
                            (uc + r_hub * math.cos(ang - 0.24), zc + r_hub * math.sin(ang - 0.24)),
                            (uc + r_blade * math.cos(ang - 0.38), zc + r_blade * math.sin(ang - 0.38)),
                            (uc + r_blade * math.cos(ang + 0.25), zc + r_blade * math.sin(ang + 0.25)),
                            (uc + r_hub * math.cos(ang + 0.20), zc + r_hub * math.sin(ang + 0.20))
                        ]
                        make_opening_face(blade_pts, f_clean, -26.0, col_blade, pen_blade, base_meta)

                    # 6. Buje / motor central cilíndrico
                    col_hub = QColor("#1E293B")
                    pen_hub = QPen(QColor("#475569"), 1.4)
                    add_circle(uc, zc, r_hub, f_clean, -28.0, col_hub, pen_hub, segments=14, meta=base_meta)
                    # Perno central plateado
                    add_circle(uc, zc, max(0.03, r_hub * 0.32), f_clean, -29.0, QColor("#E2E8F0"), QPen(QColor("#94A3B8"), 1.0), segments=10, meta=base_meta)

                    # 7. Varillas protectoras de rejilla horizontal
                    col_rod = QColor("#64748B")
                    pen_rod = QPen(QColor("#334155"), 0.8)
                    for dy_factor in (-0.50, 0.0, 0.50):
                        rz = zc + r_shroud * dy_factor
                        r_span = math.sqrt(max(0.01, r_shroud**2 - (rz - zc)**2))
                        add_rect(uc - r_span, uc + r_span, rz - 0.015, rz + 0.015, f_clean, -30.0, col_rod, pen_rod, base_meta)

                # -------------------------------------------------------------
                # B) CORTINA SECCIONAL / ANDÉN DE CARGA (DOCKS)
                # -------------------------------------------------------------
                elif op_type == "DOCKS":
                    # 1. Sello perimetral de andén (Dock Shelter de goma y lona negra/antracita)
                    pad_w = 0.26
                    head_h = 0.34
                    col_shelter = QColor("#1E293B")
                    pen_shelter = QPen(QColor("#0F172A"), 1.5)

                    # Almohadillas laterales y cabezal superior
                    add_rect(u0 - pad_w, u0, z0, z1 + head_h, f_clean, -20.0, col_shelter, pen_shelter, base_meta)
                    add_rect(u1, u1 + pad_w, z0, z1 + head_h, f_clean, -20.0, col_shelter, pen_shelter, base_meta)
                    add_rect(u0 - pad_w, u1 + pad_w, z1, z1 + head_h, f_clean, -20.0, col_shelter, pen_shelter, base_meta)
                    # Bisel de sombra en el cabezal superior
                    add_rect(u0 - pad_w, u1 + pad_w, z1 + head_h - 0.08, z1 + head_h, f_clean, -21.0, QColor("#334155"), None, base_meta)

                    # Franjas verticales amarillas de aproximación para camiones
                    col_yellow = QColor("#FACC15")
                    pen_yellow = QPen(QColor("#CA8A04"), 1.0)
                    stripe_w = 0.08
                    add_rect(u0 - pad_w/2.0 - stripe_w/2.0, u0 - pad_w/2.0 + stripe_w/2.0, z0 + 0.15, z1, f_clean, -23.0, col_yellow, pen_yellow, base_meta)
                    add_rect(u1 + pad_w/2.0 - stripe_w/2.0, u1 + pad_w/2.0 + stripe_w/2.0, z0 + 0.15, z1, f_clean, -23.0, col_yellow, pen_yellow, base_meta)

                    # 2. Hoja seccional dividida en paneles horizontales articulados
                    num_panels = 4 if hm < 3.6 else 5
                    ph = hm / num_panels
                    pen_panel = QPen(QColor("#64748B"), 1.6)

                    for j in range(num_panels):
                        pz0 = z0 + j * ph
                        pz1 = z0 + (j + 1) * ph
                        col_p = QColor("#F8FAFC") if j % 2 == 0 else QColor("#F1F5F9")
                        add_rect(u0, u1, pz0, pz1, f_clean, -22.0, col_p, pen_panel, base_meta)

                        # Canales horizontales estampados sutiles dentro de cada panel
                        add_rect(u0 + 0.05, u1 - 0.05, pz0 + ph * 0.33 - 0.01, pz0 + ph * 0.33 + 0.01, f_clean, -23.0, QColor("#E2E8F0"), None, base_meta)
                        add_rect(u0 + 0.05, u1 - 0.05, pz0 + ph * 0.66 - 0.01, pz0 + ph * 0.66 + 0.01, f_clean, -23.0, QColor("#E2E8F0"), None, base_meta)

                    # 3. Mirillas / Ventanas de inspección en el 3er panel (desde abajo)
                    win_tier = 2
                    wz0 = z0 + win_tier * ph + ph * 0.22
                    wz1 = z0 + (win_tier + 1) * ph - ph * 0.22
                    num_lites = 2 if wm < 3.2 else 3
                    lite_w = 0.52
                    lite_step = wm / (num_lites + 1)

                    col_glass = QColor("#38BDF8")
                    pen_lite_frame = QPen(QColor("#0F172A"), 1.4)
                    for li in range(num_lites):
                        lcx = u0 + (li + 1) * lite_step
                        lu0 = lcx - lite_w / 2.0
                        lu1 = lcx + lite_w / 2.0
                        # Marco de hule negro
                        add_rect(lu0 - 0.04, lu1 + 0.04, wz0 - 0.03, wz1 + 0.03, f_clean, -24.0, QColor("#0F172A"), pen_lite_frame, base_meta)
                        # Vidrio reflectante azul
                        add_rect(lu0, lu1, wz0, wz1, f_clean, -25.0, col_glass, QPen(QColor("#0284C7"), 1.0), base_meta)
                        # Brillo diagonal / reflejo
                        add_rect(lu0 + 0.06, lu1 - 0.12, wz1 - 0.08, wz1 - 0.03, f_clean, -26.0, QColor("#BAE6FD"), None, base_meta)

                    # 4. Topes de andén (Dock Bumpers) de hule pesado en la base a nivel 0.00
                    col_bumper = QColor("#090D16")
                    pen_bumper = QPen(QColor("#334155"), 1.2)
                    add_rect(u0 - 0.24, u0 - 0.04, z0, z0 + 0.35, f_clean, -24.0, col_bumper, pen_bumper, base_meta)
                    add_rect(u1 + 0.04, u1 + 0.24, z0, z0 + 0.35, f_clean, -24.0, col_bumper, pen_bumper, base_meta)
                    # Placa frontal de impacto de acero
                    add_rect(u0 - 0.22, u0 - 0.06, z0 + 0.04, z0 + 0.31, f_clean, -25.0, QColor("#94A3B8"), None, base_meta)
                    add_rect(u1 + 0.06, u1 + 0.22, z0 + 0.04, z0 + 0.31, f_clean, -25.0, QColor("#94A3B8"), None, base_meta)

                # -------------------------------------------------------------
                # C) CORTINA RÁPIDA / RAMPA INDUSTRIAL (RAPID_DOOR)
                # -------------------------------------------------------------
                elif op_type == "RAPID_DOOR":
                    # 1. Cajón / Tambor enrollador superior de acero (Roll Hood Box)
                    col_hood = QColor("#334155")
                    pen_hood = QPen(QColor("#1E293B"), 1.8)
                    add_rect(u0 - 0.20, u1 + 0.20, z1 - 0.06, z1 + 0.46, f_clean, -24.0, col_hood, pen_hood, base_meta)
                    # Bisel de iluminación del tambor
                    add_rect(u0 - 0.20, u1 + 0.20, z1 + 0.36, z1 + 0.46, f_clean, -25.0, QColor("#475569"), None, base_meta)
                    # Caja motorreductor lateral
                    add_rect(u1 + 0.20, u1 + 0.42, z1, z1 + 0.38, f_clean, -25.0, QColor("#1E293B"), QPen(QColor("#0F172A"), 1.2), base_meta)

                    # 2. Guías laterales verticales de acero (Side Tracks)
                    col_track = QColor("#1E293B")
                    pen_track = QPen(QColor("#334155"), 1.6)
                    add_rect(u0 - 0.16, u0, z0, z1, f_clean, -23.0, col_track, pen_track, base_meta)
                    add_rect(u1, u1 + 0.16, z0, z1, f_clean, -23.0, col_track, pen_track, base_meta)
                    # Reflectores de seguridad amarillos
                    for rz_ref in (z0 + 0.90, z0 + 2.00):
                        add_rect(u0 - 0.13, u0 - 0.03, rz_ref, rz_ref + 0.14, f_clean, -25.0, QColor("#F59E0B"), None, base_meta)
                        add_rect(u1 + 0.03, u1 + 0.13, rz_ref, rz_ref + 0.14, f_clean, -25.0, QColor("#F59E0B"), None, base_meta)

                    # 3. Lona vinílica de PVC reforzada (Azul industrial vibrante)
                    col_pvc = QColor("#1D4ED8")
                    pen_pvc = QPen(QColor("#1E40AF"), 1.4)
                    add_rect(u0, u1, z0 + 0.28, z1, f_clean, -22.0, col_pvc, pen_pvc, base_meta)

                    # 4. Costillas de aluminio rigidizadoras cortaviento
                    num_struts = max(3, int(hm / 0.95))
                    strut_step = (hm - 0.40) / num_struts
                    col_strut = QColor("#E2E8F0")
                    pen_strut = QPen(QColor("#64748B"), 1.0)
                    for si in range(1, num_struts):
                        sz = z0 + 0.28 + si * strut_step
                        add_rect(u0, u1, sz - 0.03, sz + 0.03, f_clean, -25.0, col_strut, pen_strut, base_meta)

                    # 5. Franja panorámica transparente de visión (PVC cristalino)
                    vz0 = z0 + max(1.20, hm * 0.32)
                    vz1 = vz0 + 0.76
                    col_crystal = QColor(125, 211, 252, 235)
                    pen_crystal = QPen(QColor("#38BDF8"), 1.5)
                    add_rect(u0 + 0.08, u1 - 0.08, vz0, vz1, f_clean, -26.0, col_crystal, pen_crystal, base_meta)

                    # Costuras / divisiones verticales de termosoldadura en el PVC transparente
                    seam_step = (wm - 0.16) / 4.0
                    for sm_i in range(1, 4):
                        su = u0 + 0.08 + sm_i * seam_step
                        add_rect(su - 0.02, su + 0.02, vz0, vz1, f_clean, -27.0, QColor("#0284C7"), None, base_meta)
                    # Brillo reflectante horizontal
                    add_rect(u0 + 0.15, u1 - 0.30, vz1 - 0.12, vz1 - 0.05, f_clean, -28.0, QColor("#F0F9FF"), None, base_meta)

                    # 6. Zócalo inferior de seguridad con franjas diagonales de advertencia (Chevron)
                    col_base_yellow = QColor("#FACC15")
                    add_rect(u0, u1, z0 + 0.05, z0 + 0.28, f_clean, -26.0, col_base_yellow, QPen(QColor("#CA8A04"), 1.0), base_meta)

                    # Franjas diagonales negras de seguridad
                    num_stripes = max(4, int(wm / 0.28))
                    stripe_dx = wm / num_stripes
                    col_black_stripe = QColor("#0F172A")
                    for sti in range(num_stripes):
                        if sti % 2 == 1:
                            su_left = u0 + sti * stripe_dx
                            su_right = min(u1, su_left + stripe_dx * 0.65)
                            # Paralelogramo inclinado
                            pts_stripe = [
                                (su_left, z0 + 0.05),
                                (su_right, z0 + 0.05),
                                (min(u1, su_right + 0.08), z0 + 0.28),
                                (su_left + 0.08, z0 + 0.28)
                            ]
                            make_opening_face(pts_stripe, f_clean, -27.0, col_black_stripe, None, base_meta)

                    # Hule perimetral inferior de sello contra piso
                    add_rect(u0, u1, z0, z0 + 0.05, f_clean, -27.0, QColor("#090D16"), None, base_meta)

                # -------------------------------------------------------------
                # D) PUERTA DE EMERGENCIA (EMERGENCY_DOOR)
                # -------------------------------------------------------------
                elif op_type == "EMERGENCY_DOOR":
                    # Marco perimetral blanco
                    add_rect(u0 - 0.05, u1 + 0.05, z0, z1 + 0.05, f_clean, -20.0, QColor("#E2E8F0"), QPen(QColor("#94A3B8"), 1.4), base_meta)
                    # Hoja roja de alta visibilidad
                    add_rect(u0, u1, z0, z1, f_clean, -22.0, QColor("#DC2626"), QPen(QColor("#991B1B"), 1.5), base_meta)
                    # Mirilla de inspección angosta
                    add_rect(uc - 0.12, uc + 0.12, z0 + 1.25, z0 + 1.85, f_clean, -24.0, QColor("#38BDF8"), QPen(QColor("#0F172A"), 1.2), base_meta)
                    # Barra antipánico horizontal
                    add_rect(u0 + 0.12, u1 - 0.12, z0 + 0.96, z0 + 1.04, f_clean, -25.0, QColor("#F1F5F9"), QPen(QColor("#64748B"), 1.0), base_meta)
                    add_rect(uc - 0.18, uc + 0.18, z0 + 0.98, z0 + 1.02, f_clean, -26.0, QColor("#FACC15"), None, base_meta)

                # -------------------------------------------------------------
                # E) VENTANAS (WINDOW)
                # -------------------------------------------------------------
                elif op_type == "WINDOW":
                    # Marco exterior de aluminio oscuro
                    add_rect(u0, u1, z0, z1, f_clean, -20.0, QColor("#1E293B"), QPen(QColor("#0F172A"), 1.6), base_meta)
                    # Cristal con tinte reflectante
                    add_rect(u0 + 0.06, u1 - 0.06, z0 + 0.06, z1 - 0.06, f_clean, -22.0, QColor("#38BDF8"), QPen(QColor("#0284C7"), 1.2), base_meta)
                    # Parteluz vertical central (mullion)
                    add_rect(uc - 0.025, uc + 0.025, z0 + 0.06, z1 - 0.06, f_clean, -24.0, QColor("#F1F5F9"), QPen(QColor("#94A3B8"), 1.0), base_meta)
                    # Brillo reflectante
                    add_rect(u0 + 0.12, u1 - 0.20, z1 - 0.18, z1 - 0.10, f_clean, -25.0, QColor("#BAE6FD"), None, base_meta)

                # -------------------------------------------------------------
                # F) LOUVER DE VENTILACIÓN Y EXTRACTOR DE MURO (LOUVER / EXHAUST)
                # -------------------------------------------------------------
                elif op_type in ("LOUVER", "EXHAUST"):
                    # Marco exterior
                    add_rect(u0, u1, z0, z1, f_clean, -20.0, QColor("#334155"), QPen(QColor("#1E293B"), 1.6), base_meta)
                    # Cavidad interior oscura
                    add_rect(u0 + 0.06, u1 - 0.06, z0 + 0.06, z1 - 0.06, f_clean, -22.0, QColor("#0F172A"), None, base_meta)
                    if op_type == "EXHAUST":
                        # Carcasa circular de extractor con rotor central
                        r_fan = min(wm, hm) * 0.38
                        zc = (z0 + z1) / 2.0
                        add_circle(uc, zc, r_fan, f_clean, -23.0, QColor("#10B981"), QPen(QColor("#059669"), 1.4), segments=20, meta=base_meta)
                        add_circle(uc, zc, r_fan * 0.32, f_clean, -24.0, QColor("#047857"), None, segments=12, meta=base_meta)
                    else:
                        # Lamas horizontales de ventilación
                        nl = max(4, int(hm / 0.14))
                        l_step = (hm - 0.12) / nl
                        for li in range(nl):
                            lz = z0 + 0.06 + li * l_step
                            add_rect(u0 + 0.06, u1 - 0.06, lz, lz + l_step * 0.55, f_clean, -24.0, QColor("#64748B"), QPen(QColor("#1E293B"), 0.8), base_meta)

                # -------------------------------------------------------------
                # G) KNOCK-OUT (KNOCK_OUT)
                # -------------------------------------------------------------
                elif op_type == "KNOCK_OUT":
                    # Representación idéntica a detalle constructivo: marco punteado rojo con "X" interior y fosa inferior
                    pen_ko = QPen(QColor("#EF4444"), 2.0, Qt.PenStyle.DashLine)
                    pen_ko.setDashPattern([6, 4])

                    # 1. Marco rectangular perimetral punteado en rojo (sin relleno opaco, deja ver el concreto del muro)
                    ko_rect_meta = {"type": "opening", "op_type": "KNOCK_OUT", "wall_id": wall_id, "no_brush": True}
                    add_rect(u0, u1, z0, z1, f_clean, -24.0, QColor(0, 0, 0, 0), pen_ko, ko_rect_meta)

                    # 2. Aspas diagonales en "X" punteadas en rojo de esquina a esquina
                    ko_line_meta = {"type": "opening", "op_type": "KNOCK_OUT", "wall_id": wall_id, "is_polyline": True, "no_brush": True}
                    # Diagonal 1: esquina inferior-izquierda a superior-derecha
                    make_opening_face([(u0, z0), (u1, z1)], f_clean, -25.0, QColor(0, 0, 0, 0), pen_ko, ko_line_meta)
                    # Diagonal 2: esquina superior-izquierda a inferior-derecha
                    make_opening_face([(u0, z1), (u1, z0)], f_clean, -25.0, QColor(0, 0, 0, 0), pen_ko, ko_line_meta)

                    # 3. Fosa / caja inferior de andén bajo el nivel 0.00 punteada en rojo
                    w_pit = min(2.15, wm * 0.72)
                    u_pit0 = uc - w_pit / 2.0
                    u_pit1 = uc + w_pit / 2.0
                    z_pit = z0 - 0.45
                    pit_pts = [(u_pit0, z0), (u_pit0, z_pit), (u_pit1, z_pit), (u_pit1, z0)]
                    make_opening_face(pit_pts, f_clean, -25.0, QColor(0, 0, 0, 0), pen_ko, ko_line_meta)

                # -------------------------------------------------------------
                # G.2) DOCK LEVELER Y KO DE DOCK LEVELER (HOST: FIRME, ALINEADO AL CENTRO DEL MURO)
                # -------------------------------------------------------------
                elif op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                    panel_geom = _resolve_panel_geom_3d(wall_id, f_clean, uc)
                    if panel_geom:
                        p_ref0 = panel_geom["po0"] if self.show_walls else panel_geom["pi0"]
                        p_ref1 = panel_geom["po1"] if self.show_walls else panel_geom["pi1"]
                        pf_x = (p_ref0[0] + p_ref1[0]) * 0.5
                        pf_y = (p_ref0[1] + p_ref1[1]) * 0.5
                        nx_out, ny_out, _ = panel_geom["norm"]
                        in_x, in_y = -nx_out, -ny_out
                        r_x, r_y = -ny_out, nx_out
                    else:
                        f_up = str(f_clean).strip().upper()
                        if any(k in f_up for k in ("PONIENTE", "OESTE", "WEST")) or f_up in ("1", "W"):
                            pf_x = (x_poniente - wall_th) if self.show_walls else x_poniente
                            pf_y = uc
                            nx_out, ny_out = -1.0, 0.0
                        elif any(k in f_up for k in ("ORIENTE", "ESTE", "EAST")):
                            pf_x = (x_oriente + wall_th) if self.show_walls else x_oriente
                            pf_y = uc
                            nx_out, ny_out = 1.0, 0.0
                        elif any(k in f_up for k in ("NORTE", "NORTH")) or f_up in ("N",):
                            pf_x = uc
                            pf_y = (y_norte + wall_th) if self.show_walls else y_norte
                            nx_out, ny_out = 0.0, 1.0
                        else:
                            pf_x = uc
                            pf_y = (y_sur - wall_th) if self.show_walls else y_sur
                            nx_out, ny_out = 0.0, -1.0
                        in_x, in_y = -nx_out, -ny_out
                        r_x, r_y = -ny_out, nx_out

                    def dl_pt(u_loc: float, v_in: float, z_val: float):
                        return (
                            pf_x + u_loc * r_x + v_in * in_x,
                            pf_y + u_loc * r_y + v_in * in_y,
                            z_val,
                        )

                    hw_in = wm * 0.50
                    L_in = hm
                    ft = 0.11
                    hw_out = hw_in + ft
                    L_out = L_in + ft
                    hw_wing = hw_out + 0.34
                    wing_d = 0.10
                    z_slab = 0.015
                    z_pit = -0.42
                    z_pit_out = -0.52
                    norm_front = (nx_out, ny_out, 0.0)
                    norm_up = (0.0, 0.0, 1.0)

                    # Polígono de 12 vértices del marco en U con alas en T sobre el firme
                    t_frame_uv = [
                        (-hw_wing, 0.0),
                        (-hw_wing, wing_d),
                        (-hw_out, wing_d),
                        (-hw_out, L_out),
                        (hw_out, L_out),
                        (hw_out, wing_d),
                        (hw_wing, wing_d),
                        (hw_wing, 0.0),
                        (hw_in, 0.0),
                        (hw_in, L_in),
                        (-hw_in, L_in),
                        (-hw_in, 0.0),
                    ]
                    t_frame_3d = [dl_pt(u_p, v_p, z_slab + 0.005) for (u_p, v_p) in t_frame_uv]

                    if op_type == "DOCK_LEVELER":
                        pen_dl = QPen(QColor("#0F172A"), 1.5)
                        col_frame = QColor(248, 250, 252, 249)
                        col_deck = QColor(252, 253, 255, 249)
                        col_gap = QColor(148, 163, 184, 249)
                        col_collar = QColor(241, 245, 249, 255)
                        col_bumper = QColor(245, 247, 250, 255)
                        col_bracket = QColor(238, 242, 246, 255)

                        # 1. Fondo de fosa en el firme (remetido perimetral oscuro para notar la holgura lateral)
                        pit_top_3d = [
                            dl_pt(-hw_in, 0.0, z_slab),
                            dl_pt(hw_in, 0.0, z_slab),
                            dl_pt(hw_in, L_in, z_slab),
                            dl_pt(-hw_in, L_in, z_slab),
                        ]
                        add_face(pit_top_3d, col_gap, norm_up, pen_dl, depth_bias=-21.0, meta=base_meta)

                        # 2. Marco perimetral en U con alas frontales tipo T sobre el firme
                        add_face(t_frame_3d, col_frame, norm_up, pen_dl, depth_bias=-23.0, meta=base_meta)

                        # Reborde frontal vertical de las alas T sobre el canto del firme
                        for uw0, uw1 in ((-hw_wing, -hw_in), (hw_in, hw_wing)):
                            wing_front_3d = [
                                dl_pt(uw0, 0.0, z_slab - 0.045),
                                dl_pt(uw1, 0.0, z_slab - 0.045),
                                dl_pt(uw1, 0.0, z_slab + 0.005),
                                dl_pt(uw0, 0.0, z_slab + 0.005),
                            ]
                            add_face(wing_front_3d, col_collar, norm_front, pen_dl, depth_bias=-24.5, meta=base_meta)

                        # 3. Placa niveladora interior (Deck Plate) con holgura lateral y bisel frontal
                        gap = 0.048
                        hw_deck = hw_in - gap
                        v_deck_back = L_in
                        v_deck_front = 0.038
                        deck_top_3d = [
                            dl_pt(-hw_deck, v_deck_front, z_slab + 0.008),
                            dl_pt(hw_deck, v_deck_front, z_slab + 0.008),
                            dl_pt(hw_deck, v_deck_back, z_slab + 0.008),
                            dl_pt(-hw_deck, v_deck_back, z_slab + 0.008),
                        ]
                        add_face(deck_top_3d, col_deck, norm_up, pen_dl, depth_bias=-24.0, meta=base_meta)

                        # Barra de bisagra superior frontal (lip hinge)
                        lip_top_3d = [
                            dl_pt(-hw_deck, 0.0, z_slab + 0.004),
                            dl_pt(hw_deck, 0.0, z_slab + 0.004),
                            dl_pt(hw_deck, v_deck_front, z_slab + 0.008),
                            dl_pt(-hw_deck, v_deck_front, z_slab + 0.008),
                        ]
                        add_face(lip_top_3d, col_frame, norm_up, pen_dl, depth_bias=-24.5, meta=base_meta)

                        # 4. Collarín / Fosa vertical frontal continua en U en el canto del firme (sin costuras)
                        u_collar_3d = [
                            dl_pt(-hw_out, 0.0, z_slab),
                            dl_pt(-hw_out, 0.0, z_pit_out),
                            dl_pt(hw_out, 0.0, z_pit_out),
                            dl_pt(hw_out, 0.0, z_slab),
                            dl_pt(hw_in, 0.0, z_slab),
                            dl_pt(hw_in, 0.0, z_pit),
                            dl_pt(-hw_in, 0.0, z_pit),
                            dl_pt(-hw_in, 0.0, z_slab),
                        ]
                        add_face(u_collar_3d, col_collar, norm_front, pen_dl, depth_bias=-24.2, meta=base_meta)

                        # Cavidad interior de la fosa en el frente
                        add_face([
                            dl_pt(-hw_in, 0.0, z_pit),
                            dl_pt(hw_in, 0.0, z_pit),
                            dl_pt(hw_in, 0.0, z_slab),
                            dl_pt(-hw_in, 0.0, z_slab),
                        ], col_gap, norm_front, pen_dl, depth_bias=-24.5, meta=base_meta)

                        # 5. Ceja frontal abatible vertical (Hinged Lip Plate) y barras superior/inferior dentro de la boca
                        add_face([
                            dl_pt(-hw_deck, -0.01, z_slab - 0.045),
                            dl_pt(hw_deck, -0.01, z_slab - 0.045),
                            dl_pt(hw_deck, -0.01, z_slab + 0.004),
                            dl_pt(-hw_deck, -0.01, z_slab + 0.004),
                        ], col_frame, norm_front, pen_dl, depth_bias=-25.5, meta=base_meta)
                        add_face([
                            dl_pt(-hw_deck, -0.01, z_pit + 0.055),
                            dl_pt(hw_deck, -0.01, z_pit + 0.055),
                            dl_pt(hw_deck, -0.01, z_slab - 0.045),
                            dl_pt(-hw_deck, -0.01, z_slab - 0.045),
                        ], col_deck, norm_front, pen_dl, depth_bias=-25.8, meta=base_meta)
                        add_face([
                            dl_pt(-hw_deck, -0.005, z_pit + 0.015),
                            dl_pt(hw_deck, -0.005, z_pit + 0.015),
                            dl_pt(hw_deck, -0.005, z_pit + 0.055),
                            dl_pt(-hw_deck, -0.005, z_pit + 0.055),
                        ], col_frame, norm_front, pen_dl, depth_bias=-25.5, meta=base_meta)

                        # 6. Dos Topes Exteriores 3D Opacos (Dock Bumpers) con back-face culling real (alpha=255)
                        def add_dl_box(u_a, u_b, v_front_out, v_back_in, z_a, z_b, b_col, b_bias):
                            # Cara frontal (v = v_front_out, hacia afuera)
                            add_face([
                                dl_pt(u_a, v_front_out, z_a),
                                dl_pt(u_b, v_front_out, z_a),
                                dl_pt(u_b, v_front_out, z_b),
                                dl_pt(u_a, v_front_out, z_b),
                            ], b_col, norm_front, pen_dl, depth_bias=b_bias - 0.5, meta=base_meta)
                            # Cara superior (z = z_b)
                            add_face([
                                dl_pt(u_a, v_front_out, z_b),
                                dl_pt(u_b, v_front_out, z_b),
                                dl_pt(u_b, v_back_in, z_b),
                                dl_pt(u_a, v_back_in, z_b),
                            ], b_col, norm_up, pen_dl, depth_bias=b_bias - 0.4, meta=base_meta)
                            # Cara inferior (z = z_a)
                            add_face([
                                dl_pt(u_a, v_back_in, z_a),
                                dl_pt(u_b, v_back_in, z_a),
                                dl_pt(u_b, v_front_out, z_a),
                                dl_pt(u_a, v_front_out, z_a),
                            ], b_col, (0.0, 0.0, -1.0), pen_dl, depth_bias=b_bias - 0.1, meta=base_meta)
                            # Cara lateral izquierda (u = u_a)
                            add_face([
                                dl_pt(u_a, v_back_in, z_a),
                                dl_pt(u_a, v_front_out, z_a),
                                dl_pt(u_a, v_front_out, z_b),
                                dl_pt(u_a, v_back_in, z_b),
                            ], b_col, (-r_x, -r_y, 0.0), pen_dl, depth_bias=b_bias - 0.3, meta=base_meta)
                            # Cara lateral derecha (u = u_b)
                            add_face([
                                dl_pt(u_b, v_front_out, z_a),
                                dl_pt(u_b, v_back_in, z_a),
                                dl_pt(u_b, v_back_in, z_b),
                                dl_pt(u_b, v_front_out, z_b),
                            ], b_col, (r_x, r_y, 0.0), pen_dl, depth_bias=b_bias - 0.3, meta=base_meta)

                        zb_bot = z_pit + 0.11
                        zb_top = z_slab - 0.045
                        # Tope izquierdo: soporte escalonado exterior + bloque principal
                        add_dl_box(-hw_in - 0.33, -hw_in - 0.27, -0.055, 0.0, zb_bot - 0.015, zb_top, col_bracket, -26.5)
                        add_dl_box(-hw_in - 0.27, -hw_in - 0.02, -0.145, 0.0, zb_bot, zb_top, col_bumper, -27.5)
                        # Tope derecho: soporte escalonado exterior + bloque principal
                        add_dl_box(hw_in + 0.27, hw_in + 0.33, -0.055, 0.0, zb_bot - 0.015, zb_top, col_bracket, -26.5)
                        add_dl_box(hw_in + 0.02, hw_in + 0.27, -0.145, 0.0, zb_bot, zb_top, col_bumper, -27.5)

                    else:
                        # DOCK_LEVELER_KO: Representación en rojo sobre el firme con diagonales parciales al centro
                        pen_dl_ko = QPen(QColor("#EF4444"), 1.8)
                        ko_poly_meta = dict(base_meta, no_brush=True)
                        ko_line_meta = dict(base_meta, is_polyline=True, no_brush=True)

                        # 1. Marco en U con alas en T en color rojo sobre el firme (interior transparente)
                        add_face(t_frame_3d, QColor(0, 0, 0, 0), norm_up, pen_dl_ko, depth_bias=-24.0, meta=ko_poly_meta)

                        # 2. Cuatro segmentos diagonales rojos desde las 4 esquinas interiores hacia el centro (36%)
                        v_front_in = wing_d
                        vc_mid = (v_front_in + L_in) * 0.50
                        diag_frac = 0.36
                        for u_c, v_c in ((-hw_in, v_front_in), (hw_in, v_front_in), (-hw_in, L_in), (hw_in, L_in)):
                            u_end = u_c + (0.0 - u_c) * diag_frac
                            v_end = v_c + (vc_mid - v_c) * diag_frac
                            add_face(
                                [dl_pt(u_c, v_c, z_slab + 0.008), dl_pt(u_end, v_end, z_slab + 0.008)],
                                QColor(0, 0, 0, 0), norm_up, pen_dl_ko, depth_bias=-25.0, meta=ko_line_meta
                            )

                        # 3. Líneas frontales de KO en la boca del firme y fosa frontal punteada en rojo
                        seg_w = hw_in * 0.62
                        for u_s0, u_s1 in ((-hw_in, -hw_in + seg_w), (hw_in - seg_w, hw_in)):
                            add_face(
                                [dl_pt(u_s0, 0.0, z_slab + 0.008), dl_pt(u_s1, 0.0, z_slab + 0.008)],
                                QColor(0, 0, 0, 0), norm_up, pen_dl_ko, depth_bias=-25.0, meta=ko_line_meta
                            )
                            add_face(
                                [dl_pt(u_s0, wing_d, z_slab + 0.008), dl_pt(u_s1, wing_d, z_slab + 0.008)],
                                QColor(0, 0, 0, 0), norm_up, pen_dl_ko, depth_bias=-25.0, meta=ko_line_meta
                            )
                        add_face([
                            dl_pt(-hw_in, 0.0, z_slab),
                            dl_pt(-hw_in, 0.0, z_pit),
                            dl_pt(hw_in, 0.0, z_pit),
                            dl_pt(hw_in, 0.0, z_slab),
                        ], QColor(0, 0, 0, 0), norm_front, pen_dl_ko, depth_bias=-25.0, meta=ko_line_meta)

                # -------------------------------------------------------------
                # H) OTROS TIPOS GENÉRICOS
                # -------------------------------------------------------------
                else:
                    c_hex = op.get("color_hex", "#38bdf8")
                    op_col = QColor(c_hex)
                    op_pen = QPen(QColor("#FFFFFF"), 1.5)
                    add_rect(u0, u1, z0, z1, f_clean, -20.0, op_col, op_pen, base_meta)

        # ---------------------------------------------------------
        # 5.5 Estructura de Cubierta 3D (Marcos Principales y Joists / Polines C)
        # ---------------------------------------------------------
        if getattr(self, 'show_structure', True):
            sys_name = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
            is_truss = "Armadura" in sys_name
            is_joist = "Joist" in sys_name
            main_d = getattr(self.warehouse, 'main_beam_depth', 1.20)
            sec_d = getattr(self.warehouse, 'secondary_beam_depth', 0.50)
            joist_sp = max(0.80, getattr(self.warehouse, 'joist_spacing', 1.50))

            # Colores estructurales profesionales
            main_col = QColor(44, 62, 80, 240)    # Acero oscuro estructural principal
            main_pen = QPen(QColor("#94A3B8"), 1.2)  # Borde plateado
            sec_col = QColor(71, 85, 105, 235)   # Acero secundario Slate
            sec_pen = QPen(QColor("#64748B"), 1.0)
            web_pen = QPen(QColor(100, 116, 139, 190), 0.85)  # Acero estructural nítido y elegante

            # A) MARCOS PRINCIPALES TRANSVERSALES (Armaduras o Vigas IPR en cada eje X adaptadas al polígono)
            grids_x = grids["Grids_X"]
            main_bw = 0.24  # Ancho de cuerda / patín en X
            chord_h = 0.08  # Peralte de cuerda superior/inferior
            is_tu = "tilt" in self.warehouse.wall_system.lower()

            main_raw = self.warehouse.selected_truss_framing if is_truss else self.warehouse.selected_main_beam
            fr_fam, fr_type = self._parse_family_and_type(main_raw)
            sec_raw = self.warehouse.selected_secondary_framing if is_joist else self.warehouse.selected_perimetral_framing
            sec_fam, sec_type = self._parse_family_and_type(sec_raw)
            perim_raw = getattr(self.warehouse, 'selected_perimetral_framing', '')
            perim_fam, perim_type = self._parse_family_and_type(perim_raw)
            t_meta = {"type": "structure", "family": fr_fam, "family_type": fr_type, "structure_role": "main_frame"}

            for i, gx_obj in enumerate(grids_x):
                # En sistema Tilt up: NO existe armadura en los ejes pegados a la fachada (i==0 o i==len-1)
                # Solo en Precast sí existe armadura en todos los ejes perimetrales
                if is_tu and (i == 0 or i == len(grids_x) - 1):
                    continue

                gx = gx_obj.coordinate
                x_left = gx - main_bw / 2.0
                x_right = gx + main_bw / 2.0

                y_ints = get_y_intervals_at_x(perim_poly, gx) if (perim_poly and len(perim_poly) >= 3) else [(y_sur, y_norte)]
                for y_int_start, y_int_end in y_ints:
                    y_t_sur = y_int_start + wall_th + 0.05
                    y_t_norte = y_int_end - wall_th - 0.05
                    if y_t_norte - y_t_sur < 2.0:
                        continue

                    # 1 & 3: Cuerda Sur (si el intervalo incluye y < ridge_y)
                    if y_t_sur < ridge_y:
                        ys_end = min(ridge_y, y_t_norte)
                        zs_eaves = get_roof_z(y_t_sur)
                        zs_ridge = get_roof_z(ys_end)
                        zb_s_eaves = zs_eaves - main_d
                        zb_s_ridge = zs_ridge - main_d

                        # Top chord Sur
                        add_face([(x_left, y_t_sur, zs_eaves), (x_right, y_t_sur, zs_eaves),
                                  (x_right, ys_end, zs_ridge), (x_left, ys_end, zs_ridge)],
                                 main_col, (0, -0.2, 0.98), main_pen, meta=t_meta)
                        add_face([(x_left, ys_end, zs_ridge - chord_h), (x_right, ys_end, zs_ridge - chord_h),
                                  (x_right, y_t_sur, zs_eaves - chord_h), (x_left, y_t_sur, zs_eaves - chord_h)],
                                 main_col, (0, 0.2, -0.98), main_pen, meta=t_meta)
                        add_face([(x_left, y_t_sur, zs_eaves - chord_h), (x_left, ys_end, zs_ridge - chord_h),
                                  (x_left, ys_end, zs_ridge), (x_left, y_t_sur, zs_eaves)],
                                 main_col, (-1, 0, 0), main_pen, meta=t_meta)
                        add_face([(x_right, y_t_sur, zs_eaves), (x_right, ys_end, zs_ridge),
                                  (x_right, ys_end, zs_ridge - chord_h), (x_right, y_t_sur, zs_eaves - chord_h)],
                                 main_col, (1, 0, 0), main_pen, meta=t_meta)

                        # Bottom chord Sur
                        add_face([(x_left, y_t_sur, zb_s_eaves + chord_h), (x_right, y_t_sur, zb_s_eaves + chord_h),
                                  (x_right, ys_end, zb_s_ridge + chord_h), (x_left, ys_end, zb_s_ridge + chord_h)],
                                 main_col, (0, -0.2, 0.98), main_pen, meta=t_meta)
                        add_face([(x_left, ys_end, zb_s_ridge), (x_right, ys_end, zb_s_ridge),
                                  (x_right, y_t_sur, zb_s_eaves), (x_left, y_t_sur, zb_s_eaves)],
                                 main_col, (0, 0.2, -0.98), main_pen, meta=t_meta)
                        add_face([(x_left, y_t_sur, zb_s_eaves), (x_left, ys_end, zb_s_ridge),
                                  (x_left, ys_end, zb_s_ridge + chord_h), (x_left, y_t_sur, zb_s_eaves + chord_h)],
                                 main_col, (-1, 0, 0), main_pen, meta=t_meta)
                        add_face([(x_right, y_t_sur, zb_s_eaves + chord_h), (x_right, ys_end, zb_s_ridge + chord_h),
                                  (x_right, ys_end, zb_s_ridge), (x_right, y_t_sur, zb_s_eaves)],
                                 main_col, (1, 0, 0), main_pen, meta=t_meta)

                        # Montantes y celosía Sur
                        if is_truss:
                            span_s = ys_end - y_t_sur
                            pan_count = max(2, int(round(span_s / 3.0)))
                            dy_pan = span_s / pan_count
                            for p in range(pan_count + 1):
                                yp = y_t_sur + p * dy_pan
                                zt = get_roof_z(yp) - chord_h
                                zb = zt - main_d + chord_h
                                add_face([(gx, yp, zb), (gx, yp, zt)], sec_col, (0, 1, 0), sec_pen, meta={"type": "structure", "family": fr_fam, "family_type": fr_type, "is_polyline": True, "structure_role": "main_frame"})
                                if p < pan_count:
                                    yp_next = y_t_sur + (p + 1) * dy_pan
                                    zt_next = get_roof_z(yp_next) - chord_h
                                    add_face([(gx, yp, zb), (gx, yp_next, zt_next)], sec_col, (-1, 0, 0), sec_pen, meta={"type": "structure", "family": fr_fam, "family_type": fr_type, "is_polyline": True, "structure_role": "main_frame"})
                        else:
                            add_face([(gx, y_t_sur, zb_s_eaves + chord_h), (gx, ys_end, zb_s_ridge + chord_h),
                                      (gx, ys_end, zs_ridge - chord_h), (gx, y_t_sur, zs_eaves - chord_h)],
                                     sec_col, (-1, 0, 0), sec_pen, meta=t_meta)

                    # 2 & 4: Cuerda Norte (si el intervalo incluye y > ridge_y)
                    if y_t_norte > ridge_y:
                        yn_start = max(ridge_y, y_t_sur)
                        zn_ridge = get_roof_z(yn_start)
                        zn_eaves = get_roof_z(y_t_norte)
                        zb_n_ridge = zn_ridge - main_d
                        zb_n_eaves = zn_eaves - main_d

                        # Top chord Norte
                        add_face([(x_left, yn_start, zn_ridge), (x_right, yn_start, zn_ridge),
                                  (x_right, y_t_norte, zn_eaves), (x_left, y_t_norte, zn_eaves)],
                                 main_col, (0, 0.2, 0.98), main_pen, meta=t_meta)
                        add_face([(x_left, y_t_norte, zn_eaves - chord_h), (x_right, y_t_norte, zn_eaves - chord_h),
                                  (x_right, yn_start, zn_ridge - chord_h), (x_left, yn_start, zn_ridge - chord_h)],
                                 main_col, (0, -0.2, -0.98), main_pen, meta=t_meta)
                        add_face([(x_left, yn_start, zn_ridge - chord_h), (x_left, y_t_norte, zn_eaves - chord_h),
                                  (x_left, y_t_norte, zn_eaves), (x_left, yn_start, zn_ridge)],
                                 main_col, (-1, 0, 0), main_pen, meta=t_meta)
                        add_face([(x_right, yn_start, zn_ridge), (x_right, y_t_norte, zn_eaves),
                                  (x_right, y_t_norte, zn_eaves - chord_h), (x_right, yn_start, zn_ridge - chord_h)],
                                 main_col, (1, 0, 0), main_pen, meta=t_meta)

                        # Bottom chord Norte
                        add_face([(x_left, yn_start, zb_n_ridge + chord_h), (x_right, yn_start, zb_n_ridge + chord_h),
                                  (x_right, y_t_norte, zb_n_eaves + chord_h), (x_left, y_t_norte, zb_n_eaves + chord_h)],
                                 main_col, (0, 0.2, 0.98), main_pen, meta=t_meta)
                        add_face([(x_left, y_t_norte, zb_n_eaves), (x_right, y_t_norte, zb_n_eaves),
                                  (x_right, yn_start, zb_n_ridge), (x_left, yn_start, zb_n_ridge)],
                                 main_col, (0, -0.2, -0.98), main_pen, meta=t_meta)
                        add_face([(x_left, yn_start, zb_n_ridge), (x_left, y_t_norte, zb_n_eaves),
                                  (x_left, y_t_norte, zb_n_eaves + chord_h), (x_left, yn_start, zb_n_ridge + chord_h)],
                                 main_col, (-1, 0, 0), main_pen, meta=t_meta)
                        add_face([(x_right, yn_start, zb_n_ridge + chord_h), (x_right, y_t_norte, zb_n_eaves + chord_h),
                                  (x_right, y_t_norte, zb_n_eaves), (x_right, yn_start, zb_n_ridge)],
                                 main_col, (1, 0, 0), main_pen, meta=t_meta)

                        # Montantes y celosía Norte
                        if is_truss:
                            span_n = y_t_norte - yn_start
                            pan_count_n = max(2, int(round(span_n / 3.0)))
                            dy_pan_n = span_n / pan_count_n
                            for p in range(pan_count_n + 1):
                                yp = yn_start + p * dy_pan_n
                                zt = get_roof_z(yp) - chord_h
                                zb = zt - main_d + chord_h
                                add_face([(gx, yp, zb), (gx, yp, zt)], sec_col, (0, 1, 0), sec_pen, meta={"type": "structure", "family": fr_fam, "family_type": fr_type, "is_polyline": True, "structure_role": "main_frame"})
                                if p < pan_count_n:
                                    yp_next = yn_start + (p + 1) * dy_pan_n
                                    zt_next = get_roof_z(yp_next) - chord_h
                                    zb_next = zt_next - main_d + chord_h
                                    add_face([(gx, yp, zt), (gx, yp_next, zb_next)], sec_col, (-1, 0, 0), sec_pen, meta={"type": "structure", "family": fr_fam, "family_type": fr_type, "is_polyline": True, "structure_role": "main_frame"})
                        else:
                            add_face([(gx, yn_start, zb_n_ridge + chord_h), (gx, y_t_norte, zb_n_eaves + chord_h),
                                      (gx, y_t_norte, zn_eaves - chord_h), (gx, yn_start, zn_ridge - chord_h)],
                                     sec_col, (-1, 0, 0), sec_pen, meta=t_meta)

            # B) ESTRUCTURA SECUNDARIA (Joists de alma abierta o Polines C longitudinales adaptados)
            n_j = max(2, int(round(ridge_y / joist_sp)))
            dy_j = ridge_y / n_j
            y_joists = [y_sur + (j + 0.5) * dy_j for j in range(n_j)]
            y_joists += [ridge_y + (j + 0.5) * dy_j for j in range(n_j)]

            j_bw = 0.08  # Ancho de cuerda / patín en Y
            j_ch = 0.04  # Altura de cuerda en Z

            for yj in y_joists:
                zj_top = get_roof_z(yj)
                zj_bot = zj_top - sec_d
                yj_f = yj - j_bw / 2.0
                yj_b = yj + j_bw / 2.0

                x_ints = get_x_intervals_at_y(perim_poly, yj) if (perim_poly and len(perim_poly) >= 3) else [(x_poniente, x_oriente)]
                for x_int_start, x_int_end in x_ints:
                    xj_min = x_int_start + wall_th + 0.05
                    xj_max = x_int_end - wall_th - 0.05
                    if xj_max - xj_min < 2.0:
                        continue

                    # 1. Cuerda Superior continua
                    add_face([(xj_min, yj_f, zj_top), (xj_max, yj_f, zj_top),
                              (xj_max, yj_b, zj_top), (xj_min, yj_b, zj_top)],
                             sec_col, (0, 0, 1), sec_pen, meta={"type": "structure", "family": sec_fam, "family_type": sec_type, "structure_role": "joist"})

                    # 2. Cuerda Inferior continua
                    add_face([(xj_min, yj_f, zj_bot), (xj_max, yj_f, zj_bot),
                              (xj_max, yj_b, zj_bot), (xj_min, yj_b, zj_bot)],
                             sec_col, (0, 0, -1), sec_pen, meta={"type": "structure", "family": sec_fam, "family_type": sec_type, "structure_role": "joist"})

                    # 3. Celosía abierta de Joist o alma continua de Polín C
                    if is_joist:
                        span_tot = xj_max - xj_min
                        sub_n = max(4, int(round(span_tot / 1.5)))
                        dx_sub = span_tot / sub_n
                        zigzag_pts = []
                        for s in range(sub_n + 1):
                            xs = xj_min + s * dx_sub
                            zs = (zj_top - j_ch) if (s % 2 == 0) else (zj_bot + j_ch)
                            zigzag_pts.append((xs, yj, zs))
                        add_face(zigzag_pts, sec_col, (0, 1, 0), web_pen, depth_bias=2.0, meta={"type": "structure", "family": sec_fam, "family_type": sec_type, "is_polyline": True, "structure_role": "joist"})
                    else:
                        add_face([(xj_min, yj, zj_bot), (xj_max, yj, zj_bot),
                                  (xj_max, yj, zj_top), (xj_min, yj, zj_top)],
                                 sec_col, (0, -1, 0), sec_pen, meta={"type": "structure", "family": sec_fam, "family_type": sec_type, "structure_role": "joist"})

            # C) VIGAS PERIMETRALES Y PUNTALES DE ALERO (adaptadas a cada tramo y resaque real de muro)
            for w_elem in perimeter_walls:
                p1_w = w_elem["p1"]
                p2_w = w_elem["p2"]
                dx_w = p2_w[0] - p1_w[0]
                dy_w = p2_w[1] - p1_w[1]
                if abs(dy_w) < 0.5:  # Tramo horizontal (Norte, Sur o resaque horizontal)
                    xb_min = min(p1_w[0], p2_w[0]) + wall_th + 0.05
                    xb_max = max(p1_w[0], p2_w[0]) - wall_th - 0.05
                    if xb_max - xb_min < 2.0:
                        continue
                    y_w_3d = l - p1_w[1]
                    ny_3d = -w_elem["normal"][1]
                    y_beam = y_w_3d - 0.15 if ny_3d > 0 else y_w_3d + 0.15
                    z_beam_top = get_roof_z(y_w_3d)
                    z_beam_bot = z_beam_top - 0.20
                    norm_face = (0, -1, 0) if ny_3d < 0 else (0, 1, 0)
                    add_face([(xb_min, y_beam, z_beam_bot), (xb_max, y_beam, z_beam_bot),
                              (xb_max, y_beam, z_beam_top), (xb_min, y_beam, z_beam_top)],
                             main_col, norm_face, main_pen, meta={"type": "structure", "family": perim_fam, "family_type": perim_type, "structure_role": "eave_strut", "name": "Viga de Borde / Eave Strut"})

            # D) SISTEMA DE CONTRAVENTEOS DE CUBIERTA (X-BRACING)
            if len(grids_x) >= 2:
                num_b_x = len(grids_x) - 1
                bracing_bays = sorted(list({0, max(0, num_b_x - 1), num_b_x // 2}))
                brace_pen = QPen(QColor("#64748B"), 1.3, Qt.PenStyle.DashLine)
                brace_meta = {
                    "type": "structure",
                    "family": "HMO_ESTRUCTURAL: X-Bracing",
                    "family_type": "Contraventeo Horizontal de Cubierta",
                    "structure_role": "bracing",
                    "name": "Sistema de Contraventeo en Cruz (X-Bracing)",
                    "is_polyline": True,
                    "no_brush": True,
                }
                for b_idx in bracing_bays:
                    if 0 <= b_idx < len(grids_x) - 1:
                        bx0 = grids_x[b_idx].coordinate
                        bx1 = grids_x[b_idx + 1].coordinate
                        bx_mid = (bx0 + bx1) * 0.5
                        y_ints_b = get_y_intervals_at_x(perim_poly, bx_mid) if (perim_poly and len(perim_poly) >= 3) else [(y_sur, y_norte)]
                        for y_int_s, y_int_n in y_ints_b:
                            if y_int_s < ridge_y:
                                y_a = y_int_s + 0.4
                                y_b = min(ridge_y, y_int_n) - 0.2
                                if y_b - y_a > 1.0:
                                    za = get_roof_z(y_a) - 0.08
                                    zb = get_roof_z(y_b) - 0.08
                                    add_face([(bx0, y_a, za), (bx1, y_b, zb)], sec_col, (0, 0, 1), brace_pen, depth_bias=-0.05, meta=brace_meta)
                                    add_face([(bx0, y_b, zb), (bx1, y_a, za)], sec_col, (0, 0, 1), brace_pen, depth_bias=-0.05, meta=brace_meta)
                            if y_int_n > ridge_y:
                                y_a = max(ridge_y, y_int_s) + 0.2
                                y_b = y_int_n - 0.4
                                if y_b - y_a > 1.0:
                                    za = get_roof_z(y_a) - 0.08
                                    zb = get_roof_z(y_b) - 0.08
                                    add_face([(bx0, y_a, za), (bx1, y_b, zb)], sec_col, (0, 0, 1), brace_pen, depth_bias=-0.05, meta=brace_meta)
                                    add_face([(bx0, y_b, zb), (bx1, y_a, za)], sec_col, (0, 0, 1), brace_pen, depth_bias=-0.05, meta=brace_meta)

        # ---------------------------------------------------------
        # 6. Cubierta a Dos Aguas 3D adaptada al perimetro real
        # ---------------------------------------------------------
        if self.show_roof:
            alpha_roof = 120 if getattr(self, 'show_structure', True) else 235
            roof_color = QColor(63, 97, 131, alpha_roof)     # Medium Blue #3F6183
            roof_pen = QPen(QColor(105, 144, 171, 160), 0.8) # State Blue #6990AB

            rf_raw = getattr(self.warehouse, 'selected_roof_type', '')
            rf_fam, rf_type = self._parse_family_and_type(rf_raw)
            rf_meta = {"type": "roof", "family": rf_fam, "family_type": rf_type}

            raw_pts = list(self.warehouse.traced_perimeter_points) if getattr(self.warehouse, 'traced_perimeter_points', None) else []
            if len(raw_pts) < 3:
                perim_poly = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
            else:
                perim_poly = [(p[0], l - p[1]) for p in raw_pts]
                if len(perim_poly) >= 4 and math.isclose(perim_poly[0][0], perim_poly[-1][0], abs_tol=1e-3) and math.isclose(perim_poly[0][1], perim_poly[-1][1], abs_tol=1e-3):
                    perim_poly.pop()

            ridge_y = l / 2.0

            def roof_z(y_val):
                return h_ridge - (abs(y_val - ridge_y) / max(1.0, ridge_y)) * slope_rise

            # Subdivisión bay-por-bay para ordenamiento de profundidad 3D impecable (elimina cuñas diagonales)
            raw_x = [g.coordinate for g in grids["Grids_X"]] + [p[0] for p in perim_poly]
            raw_x = sorted(list(set([round(x, 3) for x in raw_x])))
            all_x = []
            for x_val in raw_x:
                if not all_x or abs(x_val - all_x[-1]) > 0.05:
                    all_x.append(x_val)

            for i in range(len(all_x) - 1):
                x0 = all_x[i]
                x1 = all_x[i + 1]
                x_mid = (x0 + x1) / 2.0
                y_ints = get_y_intervals_at_x(perim_poly, x_mid)
                for y_start, y_end in y_ints:
                    # Faldón Sur (y < ridge_y)
                    if y_start < ridge_y:
                        ys_end = min(ridge_y, y_end)
                        pts3d = [
                            (x0, y_start, roof_z(y_start)),
                            (x1, y_start, roof_z(y_start)),
                            (x1, ys_end, roof_z(ys_end)),
                            (x0, ys_end, roof_z(ys_end))
                        ]
                        add_face(pts3d, roof_color, (0.0, -0.2, 0.98), roof_pen, meta=rf_meta)
                    # Faldón Norte (y > ridge_y)
                    if y_end > ridge_y:
                        yn_start = max(ridge_y, y_start)
                        pts3d = [
                            (x0, yn_start, roof_z(yn_start)),
                            (x1, yn_start, roof_z(yn_start)),
                            (x1, y_end, roof_z(y_end)),
                            (x0, y_end, roof_z(y_end))
                        ]
                        add_face(pts3d, roof_color, (0.0, 0.2, 0.98), roof_pen, meta=rf_meta)

            # 6.5 Skylights 3D (Domos abovedados con bordillo o Láminas translúcidas sobre la cubierta)
            if hasattr(self.warehouse, 'calculate_skylights'):
                skylights = self.warehouse.calculate_skylights()
                is_modeled_sky = getattr(self.warehouse, 'skylights_modeled', False)
                sky_type = getattr(self.warehouse, 'skylight_type', 'domo')

                if is_modeled_sky:
                    sky_col = QColor(186, 230, 253, 210)
                    sky_pen = QPen(QColor("#0284C7"), 0.8)
                    kerb_col = QColor(203, 213, 225, 255)
                    kerb_pen = QPen(QColor("#475569"), 0.8)
                else:
                    # Color y trazo de PREVIEW preliminar en 3D
                    sky_col = QColor(254, 215, 170, 140)
                    sky_pen = QPen(QColor("#EA580C"), 0.8)
                    kerb_col = QColor(245, 158, 11, 100)
                    kerb_pen = QPen(QColor("#D97706"), 0.8)

                for sky in skylights:
                    sx = sky["x"]
                    sy = l - sky["y"]
                    sw = sky["width"]
                    sl = sky["length"]
                    x_a, x_b = sx - sw / 2.0, sx + sw / 2.0
                    y_a, y_b = sy - sl / 2.0, sy + sl / 2.0
                    z_base_a = roof_z(y_a) + 0.02
                    z_base_b = roof_z(y_b) + 0.02

                    if sky_type == "domo":
                        # DOMO TERMOFORMADO ABOVEDADO CON BORDILLO / MARCO PERIMETRAL
                        h_kerb = 0.18      # Altura del bordillo de apoyo
                        h_arch = 0.22      # Flecha del arco de la cúpula
                        kerb_thick = 0.08  # Espesor del marco perimetral

                        # 1. Bordillo perimetral (caras laterales)
                        add_face([(x_a, y_a, z_base_a), (x_b, y_a, z_base_a), (x_b, y_a, z_base_a + h_kerb), (x_a, y_a, z_base_a + h_kerb)],
                                 kerb_col, (0, -1, 0), kerb_pen, meta={"type": "skylight_kerb"})
                        add_face([(x_a, y_b, z_base_b), (x_b, y_b, z_base_b), (x_b, y_b, z_base_b + h_kerb), (x_a, y_b, z_base_b + h_kerb)],
                                 kerb_col, (0, 1, 0), kerb_pen, meta={"type": "skylight_kerb"})
                        add_face([(x_a, y_a, z_base_a), (x_a, y_b, z_base_b), (x_a, y_b, z_base_b + h_kerb), (x_a, y_a, z_base_a + h_kerb)],
                                 kerb_col, (-1, 0, 0), kerb_pen, meta={"type": "skylight_kerb"})
                        add_face([(x_b, y_a, z_base_a), (x_b, y_b, z_base_b), (x_b, y_b, z_base_b + h_kerb), (x_b, y_a, z_base_a + h_kerb)],
                                 kerb_col, (1, 0, 0), kerb_pen, meta={"type": "skylight_kerb"})

                        # 2. Cúpula termoformada abovedada (segmentada en arco longitudinal)
                        n_seg = 6
                        # Puntos de la cúpula a lo largo de X
                        pts_arch_a = []
                        pts_arch_b = []
                        for s_idx in range(n_seg + 1):
                            t = s_idx / float(n_seg)
                            x_curr = x_a + t * sw
                            # Altura de bóveda parabólica/circular
                            z_rel = math.sin(t * math.pi) * h_arch
                            pts_arch_a.append((x_curr, y_a, z_base_a + h_kerb + z_rel))
                            pts_arch_b.append((x_curr, y_b, z_base_b + h_kerb + z_rel))

                        # Caras de la bóveda translúcida
                        for s_idx in range(n_seg):
                            p1 = pts_arch_a[s_idx]
                            p2 = pts_arch_a[s_idx + 1]
                            p3 = pts_arch_b[s_idx + 1]
                            p4 = pts_arch_b[s_idx]
                            add_face([p1, p2, p3, p4], sky_col, (0.0, 0.0, 1.0), sky_pen,
                                     meta={"type": "skylight", "name": sky.get("id", "Domo")})

                        # Tapas frontales en extremos Y de la bóveda
                        p_cen_a = (sx, y_a, z_base_a + h_kerb + h_arch)
                        for s_idx in range(n_seg):
                            add_face([pts_arch_a[s_idx], pts_arch_a[s_idx + 1], p_cen_a],
                                     sky_col, (0, -1, 0), sky_pen, meta={"type": "skylight_end"})
                        p_cen_b = (sx, y_b, z_base_b + h_kerb + h_arch)
                        for s_idx in range(n_seg):
                            add_face([pts_arch_b[s_idx], pts_arch_b[s_idx + 1], p_cen_b],
                                     sky_col, (0, 1, 0), sky_pen, meta={"type": "skylight_end"})
                    else:
                        # TIPO LÁMINA TRASLÚCIDA ENGARGOLADA (Modelada en el mismo paño de la cubierta)
                        z_a = roof_z(y_a) + 0.003
                        z_b = roof_z(y_b) + 0.003
                        pts_sky = [
                            (x_a, y_a, z_a),
                            (x_b, y_a, z_a),
                            (x_b, y_b, z_b),
                            (x_a, y_b, z_b)
                        ]
                        norm = (0.0, -1.0, 1.0) if y_a < (l / 2.0) else (0.0, 1.0, 1.0)
                        if is_modeled_sky:
                            col_lamina_3d = QColor(220, 245, 255, 235)  # Translúcido blanco opalino / celeste
                            pen_lamina_3d = QPen(QColor("#0284C7"), 0.8)
                        else:
                            col_lamina_3d = QColor(254, 215, 170, 160)  # Naranja / ámbar preview
                            pen_lamina_3d = QPen(QColor("#EA580C"), 0.8)
                        add_face(pts_sky, col_lamina_3d, norm, pen_lamina_3d, meta={"type": "skylight", "name": sky.get("id", "Lámina Traslúcida")})

            # 6.6 Paso de Gato (Catwalk) 3D sobre la cubierta (perimetral continuo)
            if getattr(self.warehouse, 'catwalk_modeled', False) and hasattr(self.warehouse, 'calculate_catwalks'):
                catwalks_3d = self.warehouse.calculate_catwalks()
                cw_col_top = QColor(148, 163, 184, 240)
                cw_col_side = QColor(100, 116, 139, 245)
                cw_pen = QPen(QColor("#334155"), 0.9)
                cw_h = 0.08
                cw_w_m = float(getattr(self.warehouse, 'catwalk_width', 0.60))
                for cw in catwalks_3d:
                    cw_meta = {
                        "type": "catwalk",
                        "family": "HMO_CUBIERTA: Paso de Gato",
                        "family_type": f"Paso de Gato Metálico A={cw_w_m:.2f} m",
                        "name": f"Paso de Gato ({cw.get('id', 'CW-01')})",
                    }
                    poly_2d = cw.get("polygon", [])
                    if len(poly_2d) >= 4:
                        outer_e = cw.get("outer_edge", [poly_2d[0], poly_2d[1]])
                        inner_e = cw.get("inner_edge", [poly_2d[3], poly_2d[2]])
                        o1, o2 = outer_e[0], outer_e[1]
                        i1, i2 = inner_e[0], inner_e[1]
                        # Subdividir en sub-tramos para seguir el quiebre de cumbrera (y_2d = l / 2.0)
                        n_sub = max(1, int(round(max(abs(o2[1] - o1[1]), abs(i2[1] - i1[1])) / 4.0)))
                        for s_idx in range(n_sub):
                            t0 = s_idx / float(n_sub)
                            t1 = (s_idx + 1) / float(n_sub)
                            p_o0 = (o1[0] + t0 * (o2[0] - o1[0]), l - (o1[1] + t0 * (o2[1] - o1[1])))
                            p_o1 = (o1[0] + t1 * (o2[0] - o1[0]), l - (o1[1] + t1 * (o2[1] - o1[1])))
                            p_i1 = (i1[0] + t1 * (i2[0] - i1[0]), l - (i1[1] + t1 * (i2[1] - i1[1])))
                            p_i0 = (i1[0] + t0 * (i2[0] - i1[0]), l - (i1[1] + t0 * (i2[1] - i1[1])))
                            pts_top = [
                                (p_o0[0], p_o0[1], roof_z(p_o0[1]) + 0.02 + cw_h),
                                (p_o1[0], p_o1[1], roof_z(p_o1[1]) + 0.02 + cw_h),
                                (p_i1[0], p_i1[1], roof_z(p_i1[1]) + 0.02 + cw_h),
                                (p_i0[0], p_i0[1], roof_z(p_i0[1]) + 0.02 + cw_h),
                            ]
                            add_face(pts_top, cw_col_top, (0.0, 0.0, 1.0), cw_pen, meta=cw_meta)
                            for e_a, e_b in ((p_o0, p_o1), (p_i0, p_i1)):
                                za0_e = roof_z(e_a[1]) + 0.02
                                zb0_e = roof_z(e_b[1]) + 0.02
                                add_face([
                                    (e_a[0], e_a[1], za0_e),
                                    (e_b[0], e_b[1], zb0_e),
                                    (e_b[0], e_b[1], zb0_e + cw_h),
                                    (e_a[0], e_a[1], za0_e + cw_h),
                                ], cw_col_side, (0.0, 1.0, 0.0), cw_pen, meta=cw_meta)

        # ---------------------------------------------------------
        # 7. Canalones (Gutters) y Bajadas Pluviales (BAP) 3D Adaptados
        # ---------------------------------------------------------
        if getattr(self, 'show_pluvials', True):
            gut_raw = getattr(self.warehouse, 'gutter_type', '')
            gut_fam, gut_type = self._parse_family_and_type(gut_raw)
            bap_raw = getattr(self.warehouse, 'bap_type', '')
            bap_fam, bap_type = self._parse_family_and_type(bap_raw)
            gut_depth = getattr(self.warehouse, 'gutter_depth', 0.35)
            gut_w = 0.35
            bap_w = 0.20
            top_bap_z = h_eaves - gut_depth
            bot_bap_z = 0.0

            gut_col = QColor(37, 68, 103, 240)    # Azul Oscuro #254467
            gut_pen = QPen(QColor("#6990AB"), 1.0)  # State Blue #6990AB
            bap_col = QColor(105, 144, 171, 245)  # State Blue #6990AB
            bap_pen = QPen(QColor("#BFD1E5"), 1.2)  # Pale Blue #BFD1E5

            pluvial_data = self.warehouse.calculate_pluvial_system()

            # A) CANALONES (GUTTERS) en todos los muros y resaques Norte / Sur
            # Colocados exactamente a la altura de coronamiento de cubierta del muro correspondiente
            for g in pluvial_data.get("gutters", []):
                p1 = g["p1_ext"]
                p2 = g["p2_ext"]
                nx, ny = g["normal"]
                g_meta = {"type": "pluvial", "family": gut_fam, "family_type": gut_type, "pluvial_role": "gutter", "segment": g["wall_index"]}

                p1_3d = (p1[0], l - p1[1])
                p2_3d = (p2[0], l - p2[1])
                nx_3d = nx
                ny_3d = -ny

                # Cota exacta de la cubierta en esta fachada Norte/Sur:
                y_gut = (p1_3d[1] + p2_3d[1]) / 2.0
                z_roof_gut = get_roof_z(y_gut)
                z_gut_bot = z_roof_gut - gut_depth

                p1_out = (p1_3d[0] + nx_3d * gut_w, p1_3d[1] + ny_3d * gut_w)
                p2_out = (p2_3d[0] + nx_3d * gut_w, p2_3d[1] + ny_3d * gut_w)

                # 1. Cara inferior (fondo del canalon)
                pts_bot = [(p1_3d[0], p1_3d[1], z_gut_bot), (p2_3d[0], p2_3d[1], z_gut_bot), (p2_out[0], p2_out[1], z_gut_bot), (p1_out[0], p1_out[1], z_gut_bot)]
                add_face(pts_bot, gut_col, (0, 0, -1), gut_pen, meta=g_meta)

                # 2. Cara frontal exterior (vertedor/goteron a nivel de cubierta)
                pts_front = [(p1_out[0], p1_out[1], z_gut_bot), (p2_out[0], p2_out[1], z_gut_bot), (p2_out[0], p2_out[1], z_roof_gut), (p1_out[0], p1_out[1], z_roof_gut)]
                add_face(pts_front, gut_col, (nx_3d, ny_3d, 0), gut_pen, meta=g_meta)

                # 3. Tapas en extremos (cabezales del canalon)
                pts_cap1 = [(p1_3d[0], p1_3d[1], z_gut_bot), (p1_out[0], p1_out[1], z_gut_bot), (p1_out[0], p1_out[1], z_roof_gut), (p1_3d[0], p1_3d[1], z_roof_gut)]
                pts_cap2 = [(p2_out[0], p2_out[1], z_gut_bot), (p2_3d[0], p2_3d[1], z_gut_bot), (p2_3d[0], p2_3d[1], z_roof_gut), (p2_out[0], p2_out[1], z_roof_gut)]
                add_face(pts_cap1, gut_col, (-ny_3d, nx_3d, 0), gut_pen, meta=g_meta)
                add_face(pts_cap2, gut_col, (ny_3d, -nx_3d, 0), gut_pen, meta=g_meta)

            # B) BAJADAS PLUVIALES (BAPs) a lo largo de cada canalon y resaque
            for bap in pluvial_data.get("downspouts", []):
                bx = bap["x"]
                by = bap["y"]
                nx, ny = bap["normal"]
                bx_3d = bx
                by_3d = l - by
                nx_3d = nx
                ny_3d = -ny
                ux_3d, uy_3d = -ny_3d, nx_3d  # Tangente del muro
                hw = bap_w / 2.0
                b_meta = {"type": "pluvial", "family": bap_fam, "family_type": bap_type, "pluvial_role": "downspout", "segment": bap["wall_index"]}

                # Cota superior de bajada pluvial conectada al fondo del canalón correspondiente
                top_bap_z = get_roof_z(by_3d) - gut_depth

                p_in_l = (bx_3d - ux_3d * hw, by_3d - uy_3d * hw)
                p_in_r = (bx_3d + ux_3d * hw, by_3d + uy_3d * hw)
                p_out_l = (p_in_l[0] + nx_3d * bap_w, p_in_l[1] + ny_3d * bap_w)
                p_out_r = (p_in_r[0] + nx_3d * bap_w, p_in_r[1] + ny_3d * bap_w)

                z_bap_split = min(top_bap_z, max(0.30, float(getattr(self.warehouse, 'block_wall_height', 2.40))))
                bap_bands = [(bot_bap_z, z_bap_split), (z_bap_split, top_bap_z)] if 0.10 < z_bap_split < top_bap_z - 0.10 else [(bot_bap_z, top_bap_z)]
                for zb0, zb1 in bap_bands:
                    pts_ext = [(p_out_l[0], p_out_l[1], zb0), (p_out_r[0], p_out_r[1], zb0), (p_out_r[0], p_out_r[1], zb1), (p_out_l[0], p_out_l[1], zb1)]
                    add_face(pts_ext, bap_col, (nx_3d, ny_3d, 0), bap_pen, meta=b_meta)

                    pts_lat1 = [(p_in_l[0], p_in_l[1], zb0), (p_out_l[0], p_out_l[1], zb0), (p_out_l[0], p_out_l[1], zb1), (p_in_l[0], p_in_l[1], zb1)]
                    add_face(pts_lat1, bap_col, (-ux_3d, -uy_3d, 0), bap_pen, meta=b_meta)

                    pts_lat2 = [(p_out_r[0], p_out_r[1], zb0), (p_in_r[0], p_in_r[1], zb0), (p_in_r[0], p_in_r[1], zb1), (p_out_r[0], p_out_r[1], zb1)]
                    add_face(pts_lat2, bap_col, (ux_3d, uy_3d, 0), bap_pen, meta=b_meta)

        # ---------------------------------------------------------
        # 8. ACCESOS ARQUITECTÓNICOS (FAMILIAS 3D: PORTALES MONUMENTALES, MARQUESINAS, CANCELERÍA)
        # ---------------------------------------------------------
        if hasattr(self.warehouse, 'get_architectural_entrances'):
            try:
                from src.models.architectural_entrances import generate_architectural_entrance_faces
                for entrance in self.warehouse.get_architectural_entrances():
                    ent_faces = generate_architectural_entrance_faces(entrance, self.warehouse)
                    faces.extend(ent_faces)
            except Exception as e:
                print(f"[Viewport3D] Error al generar mallas de accesos arquitectónicos: {e}")

        self._cached_faces = faces
        self._mesh_dirty = False

    def set_monochromatic(self, enabled: bool):
        """Activa o desactiva el renderizado monocromático en el modelo 3D."""
        self.is_monochromatic = enabled
        self.update()

    def set_highlight_concept(self, category: str, element: str = ""):
        """Configura el concepto de presupuesto a iluminar/resaltar en la vista 3D."""
        self.highlight_category = category or ""
        self.highlight_element = element or ""
        self.update()

    def _is_face_matching_concept(self, meta: Optional[dict], cat: str, elem: str) -> bool:
        if not meta:
            return False

        elem_clean = (elem or "").strip().lower()
        cat_clean = (cat or "").strip().lower()
        mtype = meta.get("type", "")

        # 0. Aislamiento estricto por disciplina/categoría cuando la categoría está definida
        is_cat_found = any(k in cat_clean for k in ("cimentación", "cimentacion", "subestructura"))
        is_cat_wall = any(k in cat_clean for k in ("muro", "panel", "pretil")) and not is_cat_found
        is_cat_col = any(k in cat_clean for k in ("vertical", "columna")) and not is_cat_found
        is_cat_roof_struct = any(k in cat_clean for k in ("marcos", "joist", "armadura", "estructura de cubierta"))
        is_cat_roof = any(k in cat_clean for k in ("cubierta", "iluminación", "iluminacion", "techo", "aislamiento", "domo", "skylight")) and not is_cat_roof_struct
        is_cat_terracerias = any(k in cat_clean for k in ("terracería", "terraceria", "suelo"))
        is_cat_slab = any(k in cat_clean for k in ("firme", "pavimento")) or is_cat_terracerias
        is_cat_pluvial = any(k in cat_clean for k in ("pluvial", "drenaje", "canalon", "canalón", "bap"))
        is_cat_openings = any(k in cat_clean for k in ("vano", "puerta", "andén", "anden", "cortina", "ventana", "acceso")) and not is_cat_wall

        if is_cat_found and mtype != "foundation":
            return False
        if is_cat_wall and mtype != "wall":
            return False
        if is_cat_col and mtype != "column":
            return False
        if is_cat_roof_struct and mtype != "structure":
            return False
        if is_cat_roof and mtype not in ("roof", "catwalk", "skylight", "skylight_kerb", "skylight_end"):
            return False
        if is_cat_slab and mtype != "slab":
            return False
        if is_cat_pluvial and mtype != "pluvial":
            return False
        if is_cat_openings and mtype not in ("opening", "emergency_radius"):
            return False

        is_cat_all = (
            not elem_clean
            or elem_clean == cat_clean
            or "categoría" in elem_clean
            or "categoria" in elem_clean
        )

        # 1. Manejo especializado de TERRACERÍAS, FIRMES Y PAVIMENTOS (mtype == "slab")
        if mtype == "slab":
            if is_cat_terracerias or is_cat_all or elem_clean in ("firmes y pavimentos de concreto", "pavimentos"):
                return True

            # Corte y sellado de juntas en firmes resalta el firme donde se ubican las juntas
            if "junta" in elem_clean or "sellado" in elem_clean:
                return True

            meta_id = str(meta.get("firme_id") or "").strip().lower()
            meta_name = str(meta.get("name") or "").strip().lower()

            if meta_id and meta_id in elem_clean:
                return True

            if meta_name:
                if meta_name in elem_clean:
                    return True
                import re
                meta_num = re.search(r'firme\s*(\d+)', meta_name)
                elem_num = re.search(r'firme\s*(\d+)', elem_clean)
                if meta_num and elem_num:
                    return meta_num.group(1) == elem_num.group(1)
                elif elem_num and meta_num:
                    return False

            f_type = str(meta.get("family_type") or "").strip().lower()
            if f_type and (elem_clean == f_type or f_type in elem_clean):
                return True

            return True

        # 2. Manejo especializado de CIMENTACIÓN Y SUBESTRUCTURA (mtype == "foundation")
        if mtype == "foundation":
            sub_t = meta.get("sub_type", "")
            if is_cat_all or elem_clean in ("cimentación y subestructura", "cimentacion y subestructura"):
                return True
            if any(k in elem_clean for k in ("pedestal", "dado")):
                return sub_t == "pedestal"
            if any(k in elem_clean for k in ("corrida", "perimetral", "muro")):
                return sub_t == "strip_wall"
            if any(k in elem_clean for k in ("aislada", "isolated")) or ("zapata" in elem_clean and not any(k in elem_clean for k in ("corrida", "dado", "pedestal"))):
                return sub_t in ("isolated_footing", "strip_column")
            if any(k in elem_clean for k in ("pilote", "pile", "cabezal")):
                return sub_t in ("pile", "pile_cap")
            return True

        # 3. Manejo especializado de MUROS PERIMETRALES (mtype == "wall")
        if mtype == "wall":
            if is_cat_all:
                return True
            w_part = meta.get("wall_part", "")
            if "block" in elem_clean or "rodapié" in elem_clean or "rodapie" in elem_clean:
                return w_part == "block" if w_part else True
            if "dala de desplante" in elem_clean or "sistema panel" in elem_clean:
                return w_part == "dala" if w_part else True
            if any(k in elem_clean for k in ("forro superior", "forro perimetral", "cerramiento superior")):
                return w_part in ("upper", "cap") if w_part else True
            if any(k in elem_clean for k in ("remate perimetral", "tapajuntas", "coronamiento pretil")):
                return w_part == "cap" if w_part else True
            return True

        # 4. Manejo especializado de ESTRUCTURA METÁLICA VERTICAL (mtype == "column")
        if mtype == "column":
            if is_cat_all:
                return True
            c_part = meta.get("column_part", "shaft")
            is_prim = meta.get("is_primary", True)
            if any(k in elem_clean for k in ("placa base", "placas base", "anclaje", "pernos")):
                return c_part in ("base_plate", "shaft_base")
            if "principal" in elem_clean:
                return bool(is_prim) and c_part != "base_plate"
            if "secundaria" in elem_clean:
                return (not bool(is_prim)) and c_part != "base_plate"
            return True

        # 5. Manejo especializado de ESTRUCTURA DE CUBIERTA (Marcos, Joists, Vigas de borde, Contraventeo)
        if mtype == "structure":
            s_role = meta.get("structure_role", "")
            if is_cat_all or elem_clean in ("estructura de cubierta (marcos & joists)", "estructura de cubierta"):
                return True
            if any(k in elem_clean for k in ("borde", "eave", "strut", "perimetral de borde")):
                return s_role == "eave_strut"
            if any(k in elem_clean for k in ("marco", "armadura", "principal", "truss", "frame")):
                return s_role == "main_frame"
            if any(k in elem_clean for k in ("joist", "larguero", "secundari", "vigueta", "polin", "polín")):
                return s_role == "joist"
            if any(k in elem_clean for k in ("contraventeo", "x-bracing", "bracing")):
                return s_role == "bracing"
            return False

        # 6. Manejo especializado de CUBIERTA Y AISLAMIENTO vs ILUMINACIÓN CENITAL (Domos) vs PASO DE GATO
        if is_cat_roof or mtype in ("roof", "catwalk", "skylight", "skylight_kerb", "skylight_end"):
            if is_cat_all:
                if any(k in cat_clean for k in ("iluminación", "iluminacion", "skylight", "domo")):
                    return mtype in ("skylight", "skylight_kerb", "skylight_end")
                if any(k in cat_clean for k in ("cubierta y aislamiento",)):
                    return mtype in ("roof", "catwalk")
                return mtype in ("roof", "catwalk", "skylight", "skylight_kerb", "skylight_end")

            if any(k in elem_clean for k in ("paso de gato", "catwalk")):
                return mtype == "catwalk"

            if any(k in elem_clean for k in ("skylight", "domo", "traslúcida", "traslucida", "cenital")):
                return mtype in ("skylight", "skylight_kerb", "skylight_end")

            if any(k in elem_clean for k in ("cubierta", "lámina", "lamina", "kr-18", "techo", "roof", "aislamiento", "mbi")):
                return mtype == "roof"

            return False

        # 7. Manejo especializado de DRENAJE PLUVIAL (Canalones vs Bajantes BAP)
        if mtype == "pluvial":
            p_role = meta.get("pluvial_role", "")
            if is_cat_all:
                return True
            if any(k in elem_clean for k in ("canalón", "canalon", "gutter")):
                return p_role == "gutter"
            if any(k in elem_clean for k in ("bap", "bajada", "bajante", "downspout")):
                return p_role == "downspout"
            return False

        # 8. Manejo especializado de VANOS, PUERTAS & ANDENES
        if mtype == "opening":
            if is_cat_all:
                return True
            op_type = meta.get("op_type", "")
            if ("ko de dock leveler" in elem_clean or ("dock leveler" in elem_clean and ("ko" in elem_clean or "knock" in elem_clean))):
                return op_type == "DOCK_LEVELER_KO"
            if any(k in elem_clean for k in ("dock leveler", "rampa niveladora")):
                return op_type == "DOCK_LEVELER"
            if any(k in elem_clean for k in ("andén", "anden", "dock", "seccional", "sectional", "niveladora", "fosa")) and op_type == "DOCKS":
                return True
            if any(k in elem_clean for k in ("emergencia", "peatonal", "single")) and op_type == "EMERGENCY_DOOR":
                return True
            if any(k in elem_clean for k in ("rápida", "rapida", "rampa", "roll", "ohc")) and op_type == "RAPID_DOOR":
                return True
            if any(k in elem_clean for k in ("knock", "ko")) and op_type == "KNOCK_OUT":
                return True
            if any(k in elem_clean for k in ("ventana", "window", "vidrio")) and op_type == "WINDOW":
                return True
            if any(k in elem_clean for k in ("louver", "rejilla")) and op_type == "LOUVER":
                return True
            if any(k in elem_clean for k in ("extractor", "exhaust")) and op_type == "EXHAUST":
                return True
            return False
        if any(k in elem_clean for k in ("emergencia", "peatonal")) and mtype == "emergency_radius":
            return True

        # 9. Respaldo general por nombre, tipo o familia
        meta_name = str(meta.get("name") or "").strip().lower()
        if meta_name and elem_clean and (meta_name == elem_clean or meta_name in elem_clean or elem_clean in meta_name):
            return True
        f_type = str(meta.get("family_type") or "").strip().lower()
        if f_type and elem_clean and (f_type == elem_clean or f_type in elem_clean or elem_clean in f_type):
            return True
        f_fam = str(meta.get("family") or "").strip().lower()
        if f_fam and elem_clean and (f_fam == elem_clean or f_fam in elem_clean or elem_clean in f_fam):
            return True

        return False

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self.render_scene(painter, self.width(), self.height(), include_sidebar_margin=True)
        finally:
            painter.end()

    def render_scene(self, painter: QPainter, width: int = None, height: int = None, include_sidebar_margin: bool = False):
        w_view = width if width is not None else self.width()
        h_view = height if height is not None else self.height()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fondo adaptable según tema (Light / Dark)
        is_light = getattr(self, 'is_light_theme', True)
        painter.fillRect(QRectF(0, 0, w_view, h_view), QColor("#F8FAFC") if is_light else QColor("#0E1724"))

        if not self.warehouse:
            painter.setPen(QColor("#6990AB"))
            painter.setFont(QFont("Segoe UI", 14))
            painter.drawText(QRectF(0, 0, w_view, h_view), Qt.AlignmentFlag.AlignCenter, "No hay modelo cargado")
            return

        if not getattr(self.warehouse, 'is_modeled', True):
            painter.setPen(QColor("#64748B" if is_light else "#89A4C7"))
            painter.setFont(QFont("Segoe UI", 12, QFont.Weight.Medium))
            painter.drawText(QRectF(0, 0, w_view, h_view), Qt.AlignmentFlag.AlignCenter, "📐 Nave en proceso de trazado en Planta 2D.\nPulse 'Modelar Nave' para generar la vista 3D y elementos BIM.")
            self._draw_3d_compass(painter, w_view, h_view)
            return

        if self._mesh_dirty or not self._cached_faces:
            self._build_geometry_mesh()

        cx, cy, cz = getattr(self, '_model_center', (self.warehouse.width_x / 2.0, self.warehouse.length_y / 2.0, 5.0))

        # Constantes trigonométricas y dimensiones precalculadas una sola vez por cuadro
        rad_az = math.radians(self.azimuth_deg)
        rad_el = math.radians(self.elevation_deg)
        cos_a = math.cos(rad_az)
        sin_a = math.sin(rad_az)
        cos_e = math.cos(rad_el)
        sin_e = math.sin(rad_el)

        sidebar_w = 270 if (include_sidebar_margin and hasattr(self, 'sidebar_scroll') and not self.sidebar_scroll.isHidden()) else 0
        avail_w = max(200.0, w_view - sidebar_w)
        screen_center_x = avail_w / 2.0 + self.pan_offset.x()
        screen_center_y = h_view / 2.0 + self.pan_offset.y()
        zoom = self.zoom_scale
        selected_ids = getattr(self, 'selected_element_ids', set())
        is_light = getattr(self, 'is_light_theme', True)

        # Sombra de contacto / Ground drop shadow arquitectónica
        ext_pts = self.warehouse.get_exterior_wall_contour() if (self.warehouse and hasattr(self.warehouse, 'get_exterior_wall_contour')) else []
        if len(ext_pts) >= 3:
            shadow_pts = []
            l = float(self.warehouse.length_y)
            for pt in ext_pts:
                x_3d = pt[0] + 0.80
                y_3d = (l - pt[1]) - 0.80
                dx = x_3d - cx
                dy = y_3d - cy
                dz = -0.05 - cz
                x1 = dx * cos_a - dy * sin_a
                y1 = dx * sin_a + dy * cos_a
                y2 = y1 * cos_e - dz * sin_e
                z2 = y1 * sin_e + dz * cos_e
                shadow_pts.append(QPointF(screen_center_x + x1 * zoom, screen_center_y - z2 * zoom))
            painter.setBrush(QBrush(QColor(15, 23, 42, 22) if is_light else QColor(0, 0, 0, 50)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF(shadow_pts))

        opaque_polys = []
        trans_polys = []
        matched_polys = []

        highlight_cat = getattr(self, 'highlight_category', "") or ""
        highlight_elem = getattr(self, 'highlight_element', "") or ""
        has_highlight = bool(highlight_cat.strip() or highlight_elem.strip())

        for face in self._cached_faces:
            pts3d, base_color, normal3d, pen, depth_bias, meta = face

            nx, ny, nz = normal3d
            is_poly = bool(meta and meta.get("is_polyline"))
            a = base_color.alpha()

            # Normal en coordenadas de cámara (eje +y2 apunta hacia el interior de la pantalla)
            nx1 = nx * cos_a - ny * sin_a
            ny1 = nx * sin_a + ny * cos_a
            nz1 = nz
            ny2 = ny1 * cos_e - nz1 * sin_e

            # Back-face culling para sólidos opacos cerrados (muros, columnas, vigas, pluviales)
            # Elimina z-fighting interior/exterior y optimiza el renderizado
            if not is_poly and a >= 250 and ny2 > 0.02:
                continue

            # Iluminación de estudio BIM dinámica (Sol Directo + Bóveda Celeste)
            n_dot_l = max(0.0, nx * 0.453 - ny * 0.403 + nz * 0.795)
            sky_amb = 0.52 + 0.18 * max(0.0, nz)
            illum = sky_amb + 0.38 * n_dot_l
            illum = min(1.08, max(0.48, illum))

            if meta and meta.get("type") == "opening":
                illum = 1.0

            r = int(min(255, max(0, base_color.red() * illum)))
            g = int(min(255, max(0, base_color.green() * illum)))
            b = int(min(255, max(0, base_color.blue() * illum)))

            is_selected = False
            elem_id = (meta.get("wall_id") or meta.get("id") or meta.get("name")) if meta else None
            if elem_id and elem_id in selected_ids:
                is_selected = True

            # Resaltado / Iluminación de concepto de presupuestos
            is_concept_match = False
            if has_highlight:
                is_concept_match = self._is_face_matching_concept(meta, highlight_cat, highlight_elem)

            # Conversión monocromática arquitectónica (estilo maqueta BIM / clay render)
            lum = int(0.299 * r + 0.587 * g + 0.114 * b)
            is_mono = getattr(self, 'is_monochromatic', False)

            if is_selected:
                edge_pen = QPen(QColor("#E65A28"), 3.2)
                shaded_brush = QBrush(QColor(min(255, r + 50), min(255, g + 35), min(255, b + 15), 255))
            elif is_concept_match:
                edge_pen = QPen(QColor("#C2410C"), 1.8) if not is_poly else QPen(QColor("#E65A28"), 2.4)
                hl_r = min(255, int(lum * 0.22 + 230 * 0.78))
                hl_g = min(255, int(lum * 0.22 + 90 * 0.78))
                hl_b = min(255, int(lum * 0.22 + 40 * 0.78))
                if meta and meta.get("no_brush"):
                    shaded_brush = QBrush(Qt.BrushStyle.NoBrush)
                else:
                    shaded_brush = QBrush(QColor(hl_r, hl_g, hl_b, 248))
            elif has_highlight:
                dim_lum = min(230, int(lum * 0.85 + 30))
                dim_a = 28 if meta and meta.get("type") in ("roof", "catwalk", "skylight", "wall", "slab") else 38
                if meta and meta.get("no_brush"):
                    shaded_brush = QBrush(Qt.BrushStyle.NoBrush)
                else:
                    shaded_brush = QBrush(QColor(dim_lum, dim_lum, dim_lum, dim_a))
                edge_pen = QPen(QColor(max(90, dim_lum - 35), max(90, dim_lum - 35), max(90, dim_lum - 35), 55), 0.7)
            elif is_mono:
                if meta and meta.get("no_brush"):
                    shaded_brush = QBrush(Qt.BrushStyle.NoBrush)
                else:
                    m_val = min(242, max(45, lum))
                    shaded_brush = QBrush(QColor(m_val, m_val, m_val, a))
                edge_pen = QPen(QColor(max(30, lum - 35), max(30, lum - 35), max(30, lum - 35)), 1.0)
            else:
                if meta and meta.get("no_brush"):
                    shaded_brush = QBrush(Qt.BrushStyle.NoBrush)
                else:
                    shaded_brush = QBrush(QColor(r, g, b, a))
                edge_pen = pen if pen else QPen(QColor(max(0, r - 30), max(0, g - 30), max(0, b - 30)), 1.0)

            if is_mono and not is_concept_match and not is_selected and meta and meta.get("type") == "emergency_radius":
                edge_pen = QPen(QColor(160, 160, 160), 1.2, Qt.PenStyle.DashLine)

            effective_depth_bias = 0.0
            if depth_bias > 50000.0 and not is_concept_match:
                effective_depth_bias = depth_bias
            elif meta and meta.get("type") == "opening":
                effective_depth_bias = -4.0 + (depth_bias + 20.0) * 0.05
            elif meta and meta.get("type") == "column":
                effective_depth_bias = 0.65
            elif is_concept_match:
                effective_depth_bias = -0.10

            screen_pts = []
            depth_sum = 0.0
            for pt in pts3d:
                dx = pt[0] - cx
                dy = pt[1] - cy
                dz = pt[2] - cz
                x1 = dx * cos_a - dy * sin_a
                y1 = dx * sin_a + dy * cos_a
                y2 = y1 * cos_e - dz * sin_e
                z2 = y1 * sin_e + dz * cos_e
                screen_pts.append(QPointF(screen_center_x + x1 * zoom, screen_center_y - z2 * zoom))
                depth_sum += y2

            avg_depth = (depth_sum / max(1, len(pts3d))) + effective_depth_bias
            item = (avg_depth, QPolygonF(screen_pts), shaded_brush, edge_pen, meta)

            if is_concept_match:
                matched_polys.append(item)
            elif a < 240 and not is_poly:
                trans_polys.append(item)
            else:
                opaque_polys.append(item)

        # Depth Sorting: cuando hay un concepto de cuantificaciones seleccionado,
        # los elementos no seleccionados forman una maqueta fantasma translúcida de fondo
        # y los elementos seleccionados se dibujan encima (ordenados por profundidad entre sí)
        if has_highlight and matched_polys:
            bg_polys = opaque_polys + trans_polys
            bg_polys.sort(key=lambda item: item[0], reverse=True)
            matched_polys.sort(key=lambda item: item[0], reverse=True)
            all_polys = bg_polys + matched_polys
        else:
            all_polys = opaque_polys + trans_polys + matched_polys
            all_polys.sort(key=lambda item: item[0], reverse=True)

        self.rendered_polygons = all_polys

        for item in all_polys:
            poly = item[1]
            brush = item[2]
            pen = item[3]
            meta = item[4]
            painter.setBrush(brush)
            painter.setPen(pen)
            if meta and meta.get("is_polyline"):
                painter.drawPolyline(poly)
            else:
                painter.drawPolygon(poly)

        if has_highlight:
            label_txt = (highlight_elem.split("|")[0].strip() if "|" in highlight_elem else highlight_elem.strip()) or highlight_cat.strip()
            if label_txt:
                painter.save()
                badge_str = f"● Seleccionado: {label_txt}"
                painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
                fm = painter.fontMetrics()
                bw_hl = min(w_view - 140, fm.horizontalAdvance(badge_str) + 22)
                hl_rect = QRectF(12, 12, bw_hl, 24)
                painter.setPen(QPen(QColor("#E65A28"), 1.3))
                painter.setBrush(QBrush(QColor(230, 90, 40, 235)))
                painter.drawRoundedRect(hl_rect, 6, 6)
                painter.setPen(QColor("#FFFFFF"))
                elided = fm.elidedText(badge_str, Qt.TextElideMode.ElideRight, int(bw_hl - 16))
                painter.drawText(hl_rect, Qt.AlignmentFlag.AlignCenter, elided)
                painter.restore()

        self._draw_3d_compass(painter, w_view, h_view)

    def _draw_3d_compass(self, painter: QPainter, width: int = None, height: int = None):
        w_view = width if width is not None else self.width()
        h_view = height if height is not None else self.height()
        painter.save()
        box_size = 90
        pad = 14
        rect = QRectF(w_view - box_size - pad, pad, box_size, box_size)

        is_light = getattr(self, 'is_light_theme', True)

        painter.setBrush(QBrush(QColor(255, 255, 255, 230) if is_light else QColor(24, 40, 58, 220)))
        painter.setPen(QPen(QColor("#CBD5E1") if is_light else QColor("#254467"), 1))
        painter.drawRoundedRect(rect, 6, 6)

        center_x = rect.center().x()
        center_y = rect.center().y()

        rad_az = math.radians(self.azimuth_deg)
        rad_el = math.radians(self.elevation_deg)

        axis_len = 28.0

        def project_vector(vx, vy, vz):
            x1 = vx * math.cos(rad_az) - vy * math.sin(rad_az)
            y1 = vx * math.sin(rad_az) + vy * math.cos(rad_az)
            z1 = vz

            x2 = x1
            y2 = y1 * math.cos(rad_el) - z1 * math.sin(rad_el)
            z2 = y1 * math.sin(rad_el) + z1 * math.cos(rad_el)

            return (center_x + x2 * axis_len, center_y - z2 * axis_len)

        # X Axis (Orange - Oriente)
        px = project_vector(1, 0, 0)
        painter.setPen(QPen(QColor("#E65A28"), 2))
        painter.drawLine(QPointF(center_x, center_y), QPointF(px[0], px[1]))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.drawText(int(px[0] + 3), int(px[1] + 3), "X")

        # Y Axis (Green - Norte)
        py = project_vector(0, 1, 0)
        painter.setPen(QPen(QColor("#10b981"), 2))
        painter.drawLine(QPointF(center_x, center_y), QPointF(py[0], py[1]))
        painter.drawText(int(py[0] + 3), int(py[1] + 3), "N")

        # Z Axis (State Blue - Altura)
        pz = project_vector(0, 0, 1)
        painter.setPen(QPen(QColor("#6990AB"), 2))
        painter.drawLine(QPointF(center_x, center_y), QPointF(pz[0], pz[1]))
        painter.drawText(int(pz[0] + 3), int(pz[1] + 3), "Z")

        # Instrucciones de mouse
        painter.setFont(QFont("Segoe UI", 7))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(int(rect.x() + 6), int(rect.bottom() - 4), "Rotar: Click Izq")

        painter.restore()

        # Badge indicador de aceleración por GPU (Hardware)
        badge_text = f"GPU: {self.gpu_renderer_name}"
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        fm = painter.fontMetrics()
        bw = fm.horizontalAdvance(badge_text) + 20
        bh = 24
        bx = w_view - bw - 14
        by = 14
        badge_rect = QRectF(bx, by, bw, bh)
        painter.setPen(QPen(QColor("#10b981"), 1.2))
        painter.setBrush(QBrush(QColor(16, 185, 129, 45)))
        painter.drawRoundedRect(badge_rect, 12, 12)
        painter.setPen(QColor("#34d399"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)
