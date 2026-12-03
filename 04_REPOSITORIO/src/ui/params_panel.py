from src.ui.lucide_icons import get_lucide_icon
from src.ui.assets import create_hatch_pixmap
import os
from PyQt6.QtWidgets import (
    QGridLayout, QDialog,
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QSizePolicy,
    QDoubleSpinBox, QSpinBox, QComboBox, QGroupBox,
    QScrollArea, QFormLayout, QFrame,
    QPushButton, QToolButton, QStackedWidget, QButtonGroup, QRadioButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QCheckBox,
    QColorDialog, QFileDialog, QMessageBox
)
from PyQt6.QtGui import QColor
from PyQt6.QtSvgWidgets import QSvgWidget
from src.models.config_manager import (
    DEFAULT_EXTERIOR_COLORS, DEFAULT_DISCIPLINES_CONFIG, ROOM_TYPES_CONFIG_META,
    load_disciplines_config, save_disciplines_config, export_disciplines_config,
    import_disciplines_config
)
from PyQt6.QtCore import QSize, pyqtSignal, Qt
from src.models.warehouse_data import LevelDefinition
from src.ui.lucide_icons import get_lucide_icon
from src.ui.earthwork_hatches import EarthworkPreviewWidget
from src.ui.theme import (
    CHEVRON_DARK_PATH, CHEVRON_DARK_HOVER_PATH, CHEVRON_DARK_ON_PATH,
    CHEVRON_LIGHT_PATH, CHEVRON_LIGHT_HOVER_PATH, CHEVRON_LIGHT_ON_PATH,
    CHEVRON_UP_DARK_PATH, CHEVRON_DOWN_DARK_PATH
)

class ParamsPanel(QWidget):
    params_changed = pyqtSignal()
    collapse_requested = pyqtSignal()
    exterior_mode_toggled = pyqtSignal(bool)
    interior_mode_toggled = pyqtSignal(bool)
    annotation_visibility_toggled = pyqtSignal(str, bool)
    exterior_colors_updated = pyqtSignal(dict)
    interior_colors_updated = pyqtSignal(dict)
    disciplines_config_saved = pyqtSignal(dict)
    open_full_config_requested = pyqtSignal()
    open_auto_requested = pyqtSignal()
    start_polyline_tracing_requested = pyqtSignal()
    start_rect_tracing_requested = pyqtSignal()
    clear_tracing_requested = pyqtSignal()
    undo_last_point_requested = pyqtSignal()
    apply_trace_rect_requested = pyqtSignal(float, float)
    model_warehouse_requested = pyqtSignal()
    nave_tab_toggled = pyqtSignal(bool)
    # Señales para Trazado Manual de Firmes (By Sketch)
    start_firme_polyline_tracing_requested = pyqtSignal()
    start_firme_draw_mode_requested = pyqtSignal(str)
    start_firme_rect_tracing_requested = pyqtSignal()
    clear_firme_tracing_requested = pyqtSignal()
    undo_firme_point_requested = pyqtSignal()
    apply_firme_sketch_requested = pyqtSignal()
    restore_firme_to_nave_requested = pyqtSignal()
    firme_tab_toggled = pyqtSignal(bool)
    firme_selected = pyqtSignal(str)
    # Señales para Cimentación de Columnas
    cimentacion_tab_toggled = pyqtSignal(bool)
    foundation_columns_selection_changed = pyqtSignal(list)
    foundation_placement_applied = pyqtSignal()
    # Señales para Puertas y Sembrado de Vanos
    puertas_tab_toggled = pyqtSignal(bool)
    accesos_tab_toggled = pyqtSignal(bool)
    batch_place_emergency_door_requested = pyqtSignal()
    batch_place_dock_requested = pyqtSignal()
    batch_place_rapid_door_requested = pyqtSignal()
    batch_place_knockout_requested = pyqtSignal()
    batch_place_dock_leveler_requested = pyqtSignal()
    batch_place_dock_leveler_ko_requested = pyqtSignal()
    batch_place_window_requested = pyqtSignal()
    batch_place_extractor_requested = pyqtSignal()
    batch_convert_full_sheet_requested = pyqtSignal()
    batch_clear_openings_requested = pyqtSignal()
    open_wall_opening_editor_requested = pyqtSignal()
    start_grid_editing_requested = pyqtSignal()
    reset_grids_requested = pyqtSignal()
    roof_tab_selected = pyqtSignal()
    dibujo_tab_selected = pyqtSignal()
    # Señales para Herramientas de Dibujo y Anotaciones
    draw_tool_selected = pyqtSignal(str)
    draw_color_changed = pyqtSignal(str)
    draw_text_changed = pyqtSignal(str)
    draw_arrow_toggled = pyqtSignal(bool)
    draw_line_style_changed = pyqtSignal(str)
    draw_region_type_changed = pyqtSignal(str)
    draw_text_type_changed = pyqtSignal(str)
    draw_shape_changed = pyqtSignal(str)
    annotation_selected_in_panel = pyqtSignal(str)
    annotation_shared_toggled = pyqtSignal(str)
    annotation_deleted = pyqtSignal(str)
    annotations_cleared = pyqtSignal()

    @staticmethod
    def _setup_full_width_combo(cb):
        cb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        cb.setMinimumContentsLength(5)
        return cb

    @staticmethod
    def _setup_full_width_spin(sp):
        sp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return sp

    def __init__(self, warehouse, catalog_manager, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.catalog = catalog_manager
        self.current_theme = "light"
        self._is_loading = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(8)

        # El selector de sistema constructivo se configuró en el diálogo inicial de proyecto y en Info Proyecto
        self.system_card = None

        # ==============================================================
        # COLUMNA VERTICAL DE PESTAÑAS (IZQUIERDA) + CONTENIDO (DERECHA)
        # ==============================================================
        body_layout = QHBoxLayout()
        body_layout.setSpacing(6)
        body_layout.setContentsMargins(0, 0, 0, 0)

        # 1. Columna Vertical de Botones de Navegación (Icono arriba, texto abajo)
        self.nav_col = QFrame()
        self.nav_col.setFixedWidth(78)
        nav_col = self.nav_col
        nav_col.setStyleSheet("""
            QFrame {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
            }
            QToolButton#navButton, QPushButton#navButton {
                background-color: transparent;
                color: #BFD1E5;
                border: none;
                border-radius: 6px;
                padding: 5px 1px 4px 1px;
                margin: 2px 3px;
                text-align: center;
                font-size: 9px;
                font-weight: 600;
            }
            QToolButton#navButton:hover, QPushButton#navButton:hover {
                background-color: #254467;
                color: #FFFFFF;
            }
            QToolButton#navButton[active="true"], QPushButton#navButton[active="true"] {
                background-color: #E65A28;
                color: #FFFFFF;
                font-weight: bold;
            }
        """)
        nav_vbox = QVBoxLayout(nav_col)
        nav_vbox.setContentsMargins(0, 6, 0, 6)
        nav_vbox.setSpacing(3)

        self.nav_buttons = []
        self._tabs_info = [
            ("Ejes", 0, "ruler"),
            ("Niveles", 1, "layers"),
            ("Nave", 2, "warehouse"),
            ("Muros", 3, "brick-wall"),
            ("Firmes", 4, "layout-grid"),
            ("Cubierta", 5, "home"),
            ("Cimentación", 6, "foundation"),
            ("Estructura", 7, "construction"),
            ("Puertas", 8, "door-closed"),
            ("Pluviales", 9, "droplets"),
            ("Terracerías", 10, "shovel"),
            ("Interiores", 11, "door-open"),
            ("Exteriores", 12, "building-2"),
            ("Accesos", 13, "portal"),
            ("Dibujo", 14, "pen-tool"),
            ("Auto", 15, "sparkles"),
            ("Configuración", 16, "settings")
        ]

        for title, idx, icon_name in self._tabs_info:
            btn = QToolButton()
            btn.setText(title)
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setIcon(get_lucide_icon(icon_name, "#FFFFFF" if idx == 0 else "#89A4C7", 18))
            btn.setIconSize(QSize(18, 18))
            btn.setObjectName("navButton")
            btn.setFixedWidth(72)
            btn.setProperty("active", "true" if idx == 0 else "false")
            btn.clicked.connect(lambda checked, i=idx: self._switch_tab(i))
            nav_vbox.addWidget(btn)
            self.nav_buttons.append(btn)

        nav_vbox.addStretch()
        body_layout.addWidget(nav_col)

        # 2. Contenedor de Páginas (QStackedWidget)
        self.stack = QStackedWidget()
        stack_style = """
            QStackedWidget {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
            }
            QScrollArea, QScrollArea > QWidget > QWidget {
                background-color: #18283A;
                border: none;
            }
            QGroupBox {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                margin-top: 22px;
                font-weight: bold;
                font-size: 12px;
                color: #BFD1E5;
                padding: 12px 8px 8px 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                padding: 3px 10px;
                background-color: #E65A28;
                border-radius: 5px;
                border: 1px solid #E65A28;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
            }
            QLabel {
                color: #F1F5F9;
                font-size: 12px;
                background-color: transparent;
            }
            QLineEdit, QComboBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 4px 8px;
                min-height: 24px;
                selection-background-color: #E65A28;
                selection-color: #FFFFFF;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1.5px solid #E65A28;
                background-color: #142233;
            }
            QLineEdit:disabled, QComboBox:disabled {
                background-color: #0c1520;
                color: #557086;
                border: 1px dashed #22374d;
            }
            QDoubleSpinBox, QSpinBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding-top: 4px;
                padding-bottom: 4px;
                padding-left: 8px;
                padding-right: 56px;
                min-height: 24px;
                selection-background-color: #E65A28;
                selection-color: #FFFFFF;
            }
            QDoubleSpinBox:focus, QSpinBox:focus {
                border: 1.5px solid #E65A28;
                background-color: #142233;
            }
            QDoubleSpinBox:disabled, QSpinBox:disabled {
                background-color: #0c1520;
                color: #557086;
                border: 1px dashed #22374d;
            }
            QSpinBox::up-button, QDoubleSpinBox::up-button {
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 28px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
                margin: 2px 0px;
            }
            QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {
                background-color: #E65A28;
                border-color: #E65A28;
            }
            QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed {
                background-color: #C04318;
            }
            QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
                image: url("__CHEVRON_UP_DARK__");
                width: 14px;
                height: 14px;
            }
            QSpinBox::down-button, QDoubleSpinBox::down-button {
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 2px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
                margin: 2px 0px;
            }
            QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
                background-color: #E65A28;
                border-color: #E65A28;
            }
            QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
                background-color: #C04318;
            }
            QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
                image: url("__CHEVRON_DOWN_DARK__");
                width: 14px;
                height: 14px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 26px;
                border-left: 1px solid #3F6183;
                background-color: #142233;
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
            }
            QComboBox::drop-down:hover {
                background-color: #254467;
            }
            QComboBox::down-arrow {
                image: url(__CHEVRON_DARK__);
                width: 14px;
                height: 14px;
            }
            QComboBox::down-arrow:hover {
                image: url(__CHEVRON_DARK_HOVER__);
            }
            QComboBox::down-arrow:on {
                image: url(__CHEVRON_DARK_ON__);
            }
            QComboBox QAbstractItemView {
                background-color: #18283A;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                selection-background-color: #E65A28;
                selection-color: #FFFFFF;
            }
        """
        stack_style = stack_style.replace("__CHEVRON_DARK__", CHEVRON_DARK_PATH) \
                                 .replace("__CHEVRON_DARK_HOVER__", CHEVRON_DARK_HOVER_PATH) \
                                 .replace("__CHEVRON_DARK_ON__", CHEVRON_DARK_ON_PATH) \
                                 .replace("__CHEVRON_UP_DARK__", CHEVRON_UP_DARK_PATH) \
                                 .replace("__CHEVRON_DOWN_DARK__", CHEVRON_DOWN_DARK_PATH)
        self.stack.setStyleSheet(stack_style)

        self.scroll_areas = []
        self._page_geom = self._create_geom_page()
        self._page_levels = self._create_levels_page()
        self._page_nave = self._create_nave_page()
        self._page_walls = self._create_walls_page()
        self._page_firmes = self._create_firmes_page()
        self._page_roof = self._create_roof_page()
        self._page_cimentacion = self._create_cimentacion_page()
        self._page_struct = self._create_structure_page()
        self._page_puertas = self._create_puertas_page()
        self._page_pluvials = self._create_pluvials_page()
        self._page_earthwork = self._create_earthwork_page()
        self._page_interiores = self._create_interiores_page()
        self._page_exteriores = self._create_exteriores_page()
        self._page_dibujo = self._create_dibujo_page()
        self._page_accesos = self._create_accesos_page()
        self._page_auto = self._create_auto_page()
        self._page_config = self._create_config_page()

        self.stack.addWidget(self._page_geom)        # Index 0: Ejes
        self.stack.addWidget(self._page_levels)      # Index 1: Niveles
        self.stack.addWidget(self._page_nave)        # Index 2: Nave
        self.stack.addWidget(self._page_walls)       # Index 3: Muros
        self.stack.addWidget(self._page_firmes)      # Index 4: Firmes
        self.stack.addWidget(self._page_roof)        # Index 5: Cubierta
        self.stack.addWidget(self._page_cimentacion) # Index 6: Cimentación
        self.stack.addWidget(self._page_struct)      # Index 7: Estructura
        self.stack.addWidget(self._page_puertas)     # Index 8: Puertas
        self.stack.addWidget(self._page_pluvials)    # Index 9: Pluviales
        self.stack.addWidget(self._page_earthwork)   # Index 10: Terracerías
        self.stack.addWidget(self._page_interiores)  # Index 11: Interiores
        self.stack.addWidget(self._page_exteriores)  # Index 12: Exteriores
        self.stack.addWidget(self._page_accesos)     # Index 13: Accesos
        self.stack.addWidget(self._page_dibujo)      # Index 14: Dibujo
        self.stack.addWidget(self._page_auto)        # Index 15: Auto
        self.stack.addWidget(self._page_config)      # Index 16: Configuraciones

        self.pages = [self._page_geom, self._page_levels, self._page_nave, self._page_walls, self._page_firmes, self._page_roof, self._page_cimentacion, self._page_struct, self._page_puertas, self._page_pluvials, self._page_earthwork, self._page_interiores, self._page_exteriores, self._page_accesos, self._page_dibujo, self._page_auto, self._page_config]

        body_layout.addWidget(self.stack, stretch=1)
        layout.addLayout(body_layout, stretch=1)
        self._refresh_grid_editor_table()
        self._is_loading = False
        self._on_update()
        if hasattr(self, '_on_sky_calculate_clicked'):
            self._on_sky_calculate_clicked()

    def _switch_tab(self, index):
        if isinstance(index, str):
            for i, info in enumerate(self._tabs_info):
                if info[0].lower() == index.lower():
                    index = i
                    break
            else:
                index = 0
        tab_name = self._tabs_info[index][0] if 0 <= index < len(self._tabs_info) else ""
        if tab_name == "Configuración":
            self.cimentacion_tab_toggled.emit(False)
            self.puertas_tab_toggled.emit(False)
            self.accesos_tab_toggled.emit(False)
            self.open_full_config_requested.emit()
            return
        if tab_name == "Auto":
            self.cimentacion_tab_toggled.emit(False)
            self.puertas_tab_toggled.emit(False)
            self.accesos_tab_toggled.emit(False)
            self._last_active_tab = index
            self.stack.setCurrentIndex(index)
            self.open_auto_requested.emit()
            if hasattr(self, 'draw_tool_selected'):
                self.draw_tool_selected.emit("")
            return
        self._last_active_tab = index
        self.stack.setCurrentIndex(index)
        is_nave = (tab_name == "Nave")
        is_firme = (tab_name == "Firmes")
        is_cimentacion = (tab_name == "Cimentación")
        is_puertas = (tab_name == "Puertas")
        is_accesos = (tab_name == "Accesos")
        is_int = (tab_name == "Interiores")
        is_ext = (tab_name == "Exteriores")
        self.nave_tab_toggled.emit(is_nave)
        if is_firme:
            self.firme_tab_toggled.emit(True)
            self.update_firme_ui()
        else:
            self.firme_tab_toggled.emit(False)
        # Modo Cimentación: solo activo estrictamente si se está en la pestaña Cimentación
        self.cimentacion_tab_toggled.emit(is_cimentacion)
        if is_cimentacion:
            self.update_foundation_ui()
        # Modo Puertas: solo activo estrictamente si se está en la pestaña Puertas
        self.puertas_tab_toggled.emit(is_puertas)
        # Modo Accesos: activa automáticamente vista en perspectiva 3D
        self.accesos_tab_toggled.emit(is_accesos)
        if is_accesos:
            self.update_accesos_ui()
        if not is_ext:
            self.exterior_mode_toggled.emit(False)
        if not is_int:
            self.interior_mode_toggled.emit(False)
        if is_int:
            self.interior_mode_toggled.emit(True)
        if tab_name == "Cubierta":
            self.roof_tab_selected.emit()
            if hasattr(self, '_on_sky_calculate_clicked') and not getattr(self, '_is_loading', False):
                self._on_sky_calculate_clicked()
        if is_ext:
            self.exterior_mode_toggled.emit(True)
        if is_int:
            self.refresh_interior_rooms_table()
            if hasattr(self, 'btn_toggle_grids_int'):
                self.btn_toggle_grids_int.setChecked(True)
            if hasattr(self, 'btn_toggle_cotas_int'):
                self.btn_toggle_cotas_int.setChecked(True)
            if hasattr(self, 'btn_toggle_elev_int'):
                self.btn_toggle_elev_int.setChecked(False)
            if hasattr(self, 'btn_toggle_sec_int'):
                self.btn_toggle_sec_int.setChecked(False)
        if is_ext:
            self.refresh_exterior_rooms_table()
            if hasattr(self, 'btn_toggle_grids'):
                self.btn_toggle_grids.setChecked(True)
            if hasattr(self, 'btn_toggle_cotas'):
                self.btn_toggle_cotas.setChecked(True)
            # Por default en modo exteriores, secciones y elevaciones permanecen apagadas
            if hasattr(self, 'btn_toggle_elev'):
                self.btn_toggle_elev.setChecked(False)
            if hasattr(self, 'btn_toggle_sec'):
                self.btn_toggle_sec.setChecked(False)
        if tab_name == "Dibujo":
            self.refresh_annotations_table()
            self.dibujo_tab_selected.emit()
        else:
            # Desactivar inmediatamente cualquier herramienta de dibujo al salir de la pestaña Dibujo
            if hasattr(self, 'draw_tool_selected'):
                self.draw_tool_selected.emit("")
            if hasattr(self, '_update_draw_tool_button_styles'):
                self._update_draw_tool_button_styles("select")
        for i, btn in enumerate(self.nav_buttons):
            is_active = (i == index)
            btn.setProperty("active", "true" if is_active else "false")
            if hasattr(self, '_tabs_info') and i < len(self._tabs_info):
                icon_color = "#FFFFFF" if is_active else "#89A4C7"
                btn.setIcon(get_lucide_icon(self._tabs_info[i][2], icon_color, 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _create_system_selector(self):
        card = QFrame()
        self.system_card = card
        card.setStyleSheet("""
            QFrame {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(10, 8, 10, 8)
        vbox.setSpacing(8)

        # Nombre del Proyecto
        proj_layout = QHBoxLayout()
        proj_layout.setSpacing(8)
        lbl_proj = QLabel("Proyecto:")
        lbl_proj.setStyleSheet("font-size: 11.5px; font-weight: bold; color: #CBD5E1;")
        self.txt_proj = QLineEdit(self.warehouse.project_name)
        self.txt_proj.setStyleSheet("""
            QLineEdit {
                background-color: #0F172A;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
                font-weight: 500;
            }
            QLineEdit:focus {
                border-color: #0284C7;
            }
        """)
        self.txt_proj.textChanged.connect(self._on_update)
        proj_layout.addWidget(lbl_proj)
        proj_layout.addWidget(self.txt_proj)
        vbox.addLayout(proj_layout)

        # Divisor sutil entre Proyecto y Sistema Constructivo
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #254467;")
        vbox.addWidget(sep)

        top_header_layout = QHBoxLayout()
        lbl = QLabel("PASO 1: SISTEMA CONSTRUCTIVO DE MUROS")
        lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #E65A28; letter-spacing: 0.5px;")
        top_header_layout.addWidget(lbl)
        top_header_layout.addStretch()
        vbox.addLayout(top_header_layout)

        rb_layout = QHBoxLayout()
        rb_layout.setSpacing(16)

        self.rb_tilt_up = QRadioButton("Tilt up")
        self.rb_precast = QRadioButton("Precast")
        self._apply_radio_theme()

        if "precast" in self.warehouse.wall_system.lower():
            self.rb_precast.setChecked(True)
        else:
            self.rb_tilt_up.setChecked(True)

        self.sys_group = QButtonGroup(self)
        self.sys_group.addButton(self.rb_tilt_up)
        self.sys_group.addButton(self.rb_precast)

        self.rb_tilt_up.toggled.connect(self._on_system_toggle)

        rb_layout.addWidget(self.rb_tilt_up)
        rb_layout.addWidget(self.rb_precast)
        vbox.addLayout(rb_layout)

        return card

    def _apply_radio_theme(self):
        text_color = "#FFFFFF"
        hover_bg = "#254467"
        ind_bg = "#101A26"
        ind_border = "#6990AB"

        rb_style = f"""
            QRadioButton {{
                color: {text_color};
                font-size: 13px;
                font-weight: bold;
                spacing: 8px;
                padding: 6px 12px;
                border-radius: 6px;
                background-color: transparent;
            }}
            QRadioButton:hover {{
                background-color: {hover_bg};
            }}
            QRadioButton::indicator {{
                width: 18px;
                height: 18px;
                border-radius: 10px;
                border: 2px solid {ind_border};
                background-color: {ind_bg};
            }}
            QRadioButton::indicator:hover {{
                border-color: #E65A28;
            }}
            QRadioButton::indicator:checked {{
                border: 2px solid #E65A28;
                background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 #ffffff, stop:0.45 #E65A28, stop:0.6 #E65A28, stop:0.75 transparent);
            }}
        """
        for rb_name in ('rb_tilt_up', 'rb_precast', 'rb_sky_percent', 'rb_sky_count'):
            if hasattr(self, rb_name):
                rb = getattr(self, rb_name)
                if rb:
                    rb.setStyleSheet(rb_style)

    def _on_system_toggle(self, checked):
        if self.rb_tilt_up.isChecked():
            self.warehouse.wall_system = "Tilt up"
            tilt_types = [w for w in self.catalog.get_list("WallTypes") if "TILT" in w.upper()]
            if tilt_types and hasattr(self, 'cb_wall_type'):
                self.cb_wall_type.setCurrentText(tilt_types[0])
            if hasattr(self, 'grp_tilt_up'):
                self.grp_tilt_up.setVisible(True)
                self.grp_precast.setVisible(False)
            if hasattr(self, 'w_sec_col'):
                self.w_sec_col.setVisible(False)
                self.lbl_sec_col_label.setVisible(False)
                self.lbl_tu_struct_note.setVisible(True)
        else:
            self.warehouse.wall_system = "Precast"
            precast_types = [w for w in self.catalog.get_list("WallTypes") if "PRECAST" in w.upper()]
            if precast_types and hasattr(self, 'cb_wall_type'):
                self.cb_wall_type.setCurrentText(precast_types[0])
            if hasattr(self, 'grp_tilt_up'):
                self.grp_tilt_up.setVisible(False)
                self.grp_precast.setVisible(True)
            if hasattr(self, 'w_sec_col'):
                self.w_sec_col.setVisible(True)
                self.lbl_sec_col_label.setVisible(True)
                self.lbl_tu_struct_note.setVisible(False)

        if hasattr(self, 'tbl_levels'):
            is_precast = "precast" in self.warehouse.wall_system.lower()
            self.tbl_levels.setColumnHidden(3, not is_precast)

        self.update_foundation_ui()
        self._on_update()

    def _create_scroll_wrapper(self, content_widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background-color: #18283A; border: none; }")
        content_widget.setStyleSheet("background-color: #18283A;")
        scroll.setWidget(content_widget)
        if not hasattr(self, 'scroll_areas'):
            self.scroll_areas = []
        self.scroll_areas.append((scroll, content_widget))
        return scroll

    def _create_walls_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        # Familia y Niveles de Muro
        gb_wall = QGroupBox("Tipo y Niveles de Muro (Ambos Sistemas)")
        fl_wall = QFormLayout(gb_wall)
        fl_wall.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_wall.setVerticalSpacing(8)

        # 0. Selector Yes/No antes de Familia: Lámina vs Panel (Específico Lámina/Panel)
        self.w_wall_subtype_choice = QWidget()
        l_lp_choice = QHBoxLayout(self.w_wall_subtype_choice)
        l_lp_choice.setContentsMargins(0, 0, 0, 0)
        l_lp_choice.setSpacing(16)

        chk_lp_style = """
            QCheckBox {
                color: #FFFFFF;
                font-size: 11px;
                font-weight: bold;
                spacing: 6px;
            }
            QCheckBox:hover {
                color: #38BDF8;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1.5px solid #3F6183;
                background-color: #121E2C;
            }
            QCheckBox::indicator:hover {
                border-color: #38BDF8;
            }
            QCheckBox::indicator:checked {
                background-color: #E65A28;
                border-color: #E65A28;
            }
        """
        cur_lam_sub = getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')
        self.chk_wall_lamina = QCheckBox("Lámina")
        self.chk_wall_panel = QCheckBox("Panel")
        self.chk_wall_lamina.setStyleSheet(chk_lp_style)
        self.chk_wall_panel.setStyleSheet(chk_lp_style)
        self.chk_wall_lamina.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_wall_panel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_wall_lamina.setChecked(cur_lam_sub != "Panel")
        self.chk_wall_panel.setChecked(cur_lam_sub == "Panel")

        self.grp_wall_subtypes = QButtonGroup(self)
        self.grp_wall_subtypes.setExclusive(True)
        self.grp_wall_subtypes.addButton(self.chk_wall_lamina)
        self.grp_wall_subtypes.addButton(self.chk_wall_panel)

        self.chk_wall_lamina.toggled.connect(self._on_wall_subtype_toggled)
        self.chk_wall_panel.toggled.connect(self._on_wall_subtype_toggled)

        l_lp_choice.addWidget(self.chk_wall_lamina)
        l_lp_choice.addWidget(self.chk_wall_panel)
        l_lp_choice.addStretch()

        self.lbl_wall_subtype_choice = QLabel("Tipo Muro (Yes/No):")
        fl_wall.addRow(self.lbl_wall_subtype_choice, self.w_wall_subtype_choice)

        self.cb_wall_type = self._setup_full_width_combo(QComboBox())
        wall_list = list(self.catalog.get_list("WallTypes"))
        # Incluir tipos de muro registrados en este proyecto específico
        if hasattr(self.warehouse, 'project_wall_types') and self.warehouse.project_wall_types:
            for w in self.warehouse.project_wall_types:
                nm = w.get("nombre") if isinstance(w, dict) else str(w)
                if nm and nm not in wall_list:
                    wall_list.append(nm)
        self.cb_wall_type.addItems(wall_list)
        ws_init = getattr(self.warehouse, 'wall_system', '').lower()
        if "lam" in ws_init or "panel" in ws_init:
            def_wall_type = 'Basic Wall: HMO_BLOCK_6"'
            if not self.warehouse.selected_wall_type or "TILT" in self.warehouse.selected_wall_type or "PRECAST" in self.warehouse.selected_wall_type:
                self.warehouse.selected_wall_type = def_wall_type
        if self.warehouse.selected_wall_type in self.catalog.get_list("WallTypes"):
            self.cb_wall_type.setCurrentText(self.warehouse.selected_wall_type)
        self.cb_wall_type.currentTextChanged.connect(self._on_update)
        fl_wall.addRow("Familia Muro:", self.cb_wall_type)

        # Herramienta para agregar nuevos tipos de muros con nombre y espesor
        self.btn_add_wall_type = QPushButton("  + Agregar Tipo de Muro...")
        self.btn_add_wall_type.setToolTip("Crea un nuevo tipo de muro especificando su nombre y espesor")
        self.btn_add_wall_type.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_wall_type.setIcon(get_lucide_icon("plus", "#E65A28", 14))
        self.btn_add_wall_type.setStyleSheet("""
            QPushButton {
                background-color: #121E2C;
                color: #FFFFFF;
                border: 1px dashed #E65A28;
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 11px;
                font-weight: 600;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
            }
            QPushButton:pressed {
                background-color: #C04318;
            }
        """)
        self.btn_add_wall_type.clicked.connect(self._show_add_wall_type_dialog)
        fl_wall.addRow("", self.btn_add_wall_type)

        self.cb_grout = self._setup_full_width_combo(QComboBox())
        self.grout_options = [
            ("5 cm (0.050 m)", 0.05),
            ("4 cm (0.040 m)", 0.04),
            ("3 cm (0.030 m)", 0.03),
            ("2 cm (0.020 m)", 0.02)
        ]
        for label, val in self.grout_options:
            self.cb_grout.addItem(label, val)
        self.cb_grout.currentIndexChanged.connect(self._on_update)
        self.lbl_grout = QLabel("Espesor Grout:")
        fl_wall.addRow(self.lbl_grout, self.cb_grout)

        # Base level wall & Top level wall (exactos de Dynamo para ambos sistemas)
        self.cb_wall_base_level = self._setup_full_width_combo(QComboBox())
        self.cb_wall_base_level.setToolTip("Nivel de desplante / Base level wall desde donde nacen los muros")
        self.cb_wall_base_level.currentIndexChanged.connect(self._on_update)
        fl_wall.addRow("Nivel Desplante (Base):", self.cb_wall_base_level)

        self.cb_wall_top_level = self._setup_full_width_combo(QComboBox())
        self.cb_wall_top_level.setToolTip("Nivel superior / Top level wall hasta donde llegan los muros")
        self.cb_wall_top_level.currentIndexChanged.connect(self._on_update)
        fl_wall.addRow("Nivel Superior (Top):", self.cb_wall_top_level)

        self._populate_wall_levels_combos()

        form_layout.addWidget(gb_wall)

        # -------------------------------------------------------------
        # Grupo Tilt Up (Parámetros exactos de Dynamo)
        # -------------------------------------------------------------
        self.grp_tilt_up = QGroupBox("Parámetros Tilt up (Muros Portantes)")
        fl_tu = QFormLayout(self.grp_tilt_up)
        fl_tu.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_tu.setVerticalSpacing(8)

        self.sp_walls_bay = self._setup_full_width_spin(QSpinBox())
        self.sp_walls_bay.setRange(1, 5)
        self.sp_walls_bay.setValue(self.warehouse.walls_per_bay)
        self.sp_walls_bay.valueChanged.connect(self._on_update)
        fl_tu.addRow("Piezas por Bahía (w):", self.sp_walls_bay)

        self.cb_tilt_joint = self._setup_full_width_combo(QComboBox())
        self.tilt_joint_options = [
            ("3/4\" (0.0190 m)", 0.019),
            ("1/2\" (0.0127 m)", 0.0127),
            ("5/8\" (0.0158 m)", 0.0158),
            ("1\" (0.0254 m)", 0.0254),
            ("2\" (0.0508 m)", 0.0508)
        ]
        for label, val in self.tilt_joint_options:
            self.cb_tilt_joint.addItem(label, val)
        self.cb_tilt_joint.currentIndexChanged.connect(self._on_update)
        fl_tu.addRow("Junta Tilt-Up:", self.cb_tilt_joint)

        self.cb_tu_grid_offset = self._setup_full_width_combo(QComboBox())
        self.tu_grid_offset_options = [
            ("Sin desfase (0.00 m)", 0.0),
            ("1' (0.3048 m)", 0.3048),
            ("1-1/2' (0.4572 m)", 0.4572),
            ("2' (0.6096 m)", 0.6096)
        ]
        for label, val in self.tu_grid_offset_options:
            self.cb_tu_grid_offset.addItem(label, val)
        self.cb_tu_grid_offset.currentIndexChanged.connect(self._on_update)
        fl_tu.addRow("Desfase del Eje (Ejes Centrales):", self.cb_tu_grid_offset)

        self.lbl_tu_note = QLabel("<i>* Aplica en los ejes centrales (no esquinas): la junta entre paneles queda desfasada esta dimensión respecto al eje.</i>")
        self.lbl_tu_note.setWordWrap(True)
        self.lbl_tu_note.setStyleSheet("color: #94A3B8; font-size: 11px;")
        fl_tu.addRow(self.lbl_tu_note)

        form_layout.addWidget(self.grp_tilt_up)

        # -------------------------------------------------------------
        # Grupo Precast (Parámetros exactos de Dynamo)
        # -------------------------------------------------------------
        self.grp_precast = QGroupBox("Parámetros Precast (Paneles Prefabricados)")
        fl_pc = QFormLayout(self.grp_precast)
        fl_pc.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_pc.setVerticalSpacing(8)

        self.sp_pc_walls_bay = self._setup_full_width_spin(QSpinBox())
        self.sp_pc_walls_bay.setRange(1, 5)
        self.sp_pc_walls_bay.setValue(self.warehouse.walls_per_bay)
        self.sp_pc_walls_bay.valueChanged.connect(self._on_update)
        fl_pc.addRow("Piezas por Bahía (w):", self.sp_pc_walls_bay)

        self.cb_pc_v_joint = self._setup_full_width_combo(QComboBox())
        self.pc_v_joint_options = [
            ("3/4\" (0.0190 m)", 0.019),
            ("1/2\" (0.0127 m)", 0.0127),
            ("5/8\" (0.0158 m)", 0.0158),
            ("1\" (0.0254 m)", 0.0254),
            ("2\" (0.0508 m)", 0.0508)
        ]
        for label, val in self.pc_v_joint_options:
            self.cb_pc_v_joint.addItem(label, val)
        self.cb_pc_v_joint.currentIndexChanged.connect(self._on_update)
        fl_pc.addRow("Junta Vertical:", self.cb_pc_v_joint)

        self.cb_pc_h_joint = self._setup_full_width_combo(QComboBox())
        self.pc_h_joint_options = [
            ("1 cm (0.0100 m)", 0.01),
            ("1/2\" (0.0127 m)", 0.0127),
            ("3/4\" (0.0190 m)", 0.019),
            ("1\" (0.0254 m)", 0.0254)
        ]
        for label, val in self.pc_h_joint_options:
            self.cb_pc_h_joint.addItem(label, val)
        self.cb_pc_h_joint.currentIndexChanged.connect(self._on_update)
        fl_pc.addRow("Junta Horizontal:", self.cb_pc_h_joint)

        self.cb_pc_front_offset = self._setup_full_width_combo(QComboBox())
        self.front_offset_options = [
            ("1-1/2' (0.457 m) [HMO Default]", 0.4572),
            ("1' (0.305 m)", 0.3048),
            ("2' (0.610 m)", 0.6096),
            ("Sin desfase (0.00 m)", 0.0)
        ]
        for label, val in self.front_offset_options:
            self.cb_pc_front_offset.addItem(label, val)
        self.cb_pc_front_offset.currentIndexChanged.connect(self._on_update)
        fl_pc.addRow("Desfase Ejes (Front Grid offset):", self.cb_pc_front_offset)

        form_layout.addWidget(self.grp_precast)

        # 3. Parámetros Específicos de Lámina / Panel (Muro de Block Inferior + Lámina/Panel Superior)
        self.grp_lamina_panel = QGroupBox("Parámetros Lámina / Panel")
        fl_lp = QFormLayout(self.grp_lamina_panel)
        fl_lp.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_lp.setVerticalSpacing(8)

        self.lbl_lp_desc = QLabel(
            "Sistema compuesto: Muro de block perimetral inferior (0.20 m a 4.00 m) "
            "y cierre superior de Lámina o Panel que remata igual que Tilt-up / Precast."
        )
        self.lbl_lp_desc.setWordWrap(True)
        self.lbl_lp_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_lp.addRow(self.lbl_lp_desc)

        # Parámetro Altura Muro de Block (Aplica únicamente si es Panel)
        self.lbl_block_wall_h = QLabel("Altura Muro de Block (0.20m - 4.00m):")
        self.sp_block_wall_h = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_block_wall_h.setRange(0.20, 4.00)
        self.sp_block_wall_h.setDecimals(2)
        self.sp_block_wall_h.setSingleStep(0.10)
        self.sp_block_wall_h.setValue(float(getattr(self.warehouse, 'block_wall_height', 2.40)))
        self.sp_block_wall_h.setSuffix(" m")
        self.sp_block_wall_h.setToolTip("Altura del muro de block perimetral inferior (puede variar de 20 cm a 3-4 m de altura)")
        self.sp_block_wall_h.valueChanged.connect(self._on_update)
        fl_lp.addRow(self.lbl_block_wall_h, self.sp_block_wall_h)

        # Parámetros para dimensionar la Dala de Desplante (Aplica únicamente si es Lámina)
        self.lbl_dala_depth = QLabel("Peralte Dala Desplante:")
        self.sp_dala_depth = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_dala_depth.setRange(0.10, 1.50)
        self.sp_dala_depth.setDecimals(2)
        self.sp_dala_depth.setSingleStep(0.05)
        self.sp_dala_depth.setValue(float(getattr(self.warehouse, 'dala_height', 0.30)))
        self.sp_dala_depth.setSuffix(" m")
        self.sp_dala_depth.setToolTip("Peralte de la dala de desplante de concreto sobre la que apoya la lámina")
        self.sp_dala_depth.valueChanged.connect(self._on_update)
        fl_lp.addRow(self.lbl_dala_depth, self.sp_dala_depth)

        self.lbl_dala_width = QLabel("Ancho Dala Desplante:")
        self.sp_dala_width = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_dala_width.setRange(0.10, 1.00)
        self.sp_dala_width.setDecimals(2)
        self.sp_dala_width.setSingleStep(0.05)
        self.sp_dala_width.setValue(float(getattr(self.warehouse, 'dala_width', 0.20)))
        self.sp_dala_width.setSuffix(" m")
        self.sp_dala_width.setToolTip("Ancho de la dala de desplante de concreto")
        self.sp_dala_width.valueChanged.connect(self._on_update)
        fl_lp.addRow(self.lbl_dala_width, self.sp_dala_width)

        self.cb_lamina_subtype = self._setup_full_width_combo(QComboBox())
        self.cb_lamina_subtype.addItem("Lámina Metálica Acanalada (Parte Superior)", "Lámina")
        self.cb_lamina_subtype.addItem("Panel Aislado Multipanel (Parte Superior)", "Panel")
        cur_sub = getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina')
        idx_sub = self.cb_lamina_subtype.findData(cur_sub)
        if idx_sub >= 0:
            self.cb_lamina_subtype.setCurrentIndex(idx_sub)
        self.cb_lamina_subtype.currentIndexChanged.connect(self._on_lamina_combo_changed)
        self.lbl_lamina_subtype = QLabel("Cerramiento Superior:")
        fl_lp.addRow(self.lbl_lamina_subtype, self.cb_lamina_subtype)

        # Opciones de desfase perimetral para Lámina/Panel: 6" reemplazada por 2'
        self.cb_lp_front_offset = self._setup_full_width_combo(QComboBox())
        self.lp_offset_options = [
            ("Sin desfase - A Eje (0.00 m)", 0.0),
            ("1' (0.305 m)", 0.3048),
            ("1-1/2' (0.457 m)", 0.4572),
            ("2' (0.610 m)", 0.6096),
        ]
        for label, val in self.lp_offset_options:
            self.cb_lp_front_offset.addItem(label, val)
        idx_def_lp = self.cb_lp_front_offset.findData(0.3048)
        if idx_def_lp >= 0:
            self.cb_lp_front_offset.setCurrentIndex(idx_def_lp)
        self.cb_lp_front_offset.currentIndexChanged.connect(self._on_update)
        fl_lp.addRow("Desfase Ejes Perimetrales:", self.cb_lp_front_offset)

        form_layout.addWidget(self.grp_lamina_panel)

        ws_low = self.warehouse.wall_system.lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        is_lam = not is_tu and not is_pc
        self.grp_tilt_up.setVisible(is_tu)
        self.grp_precast.setVisible(is_pc)
        self.grp_lamina_panel.setVisible(is_lam)
        self._update_lamina_panel_controls()

        form_layout.addStretch()
        return self._create_scroll_wrapper(content)

    def _show_add_wall_type_dialog(self):
        """Abre diálogo para definir un nuevo Tipo de Muro exclusivo del proyecto actual."""
        try:
            from src.ui.wall_type_dialog import AddWallTypeDialog
            dlg = AddWallTypeDialog(self)
            if dlg.exec():
                name, thickness_m = dlg.get_data()
                if not name:
                    return

                # Registrar de forma exclusiva en el modelo de este proyecto (NO en archivo global de usuario)
                if not hasattr(self.warehouse, 'project_wall_types') or self.warehouse.project_wall_types is None:
                    self.warehouse.project_wall_types = []

                # Actualizar o agregar a nivel proyecto
                existing = [w for w in self.warehouse.project_wall_types if (w.get("nombre") if isinstance(w, dict) else str(w)) == name]
                if not existing:
                    self.warehouse.project_wall_types.append({"nombre": name, "espesor_m": thickness_m})

                # Añadir a cb_wall_type para este proyecto y seleccionarlo
                self.cb_wall_type.blockSignals(True)
                if self.cb_wall_type.findText(name) == -1:
                    self.cb_wall_type.addItem(name)
                self.cb_wall_type.setCurrentText(name)
                self.cb_wall_type.blockSignals(False)

                self.warehouse.selected_wall_type = name

                # Actualizar parámetros y emitir señal de cambio
                self._on_update()
                self.params_changed.emit()
        except Exception as e:
            print(f"[ParamsPanel] Error al agregar tipo de muro: {e}")

    def _create_roof_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        # 1. Sistema de Cubierta Metálica
        gb_roof = QGroupBox("Sistema de Cubierta Metálica")
        fl_roof = QFormLayout(gb_roof)
        fl_roof.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_roof.setVerticalSpacing(8)

        self.cb_roof_panel = self._setup_full_width_combo(QComboBox())
        self.cb_roof_panel.addItems(self.catalog.get_list("RoofTypes"))
        if getattr(self.warehouse, 'selected_roof_type', '') in self.catalog.get_list("RoofTypes"):
            self.cb_roof_panel.setCurrentText(self.warehouse.selected_roof_type)
        self.cb_roof_panel.currentTextChanged.connect(self._on_roof_panel_changed)
        fl_roof.addRow("Tipo de Cubierta:", self.cb_roof_panel)

        self.sp_roof_slope = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_roof_slope.setRange(0.5, 15.0)
        self.sp_roof_slope.setSingleStep(0.5)
        self.sp_roof_slope.setValue(getattr(self.warehouse, 'slope_percent', 5.0))
        self.sp_roof_slope.setSuffix(" %")
        self.sp_roof_slope.valueChanged.connect(self._on_update)
        fl_roof.addRow("Pendiente de Cubierta:", self.sp_roof_slope)

        # Tipo de Skylight: ubicado debajo de Pendiente de Cubierta
        self.cb_sky_type = self._setup_full_width_combo(QComboBox())
        sky_types = [
            ("Tipo Domo (Termoformado con bordillo)", "domo"),
            ("Tipo Lámina Traslúcida (Engargolada en cubierta)", "lamina"),
        ]
        for label, data in sky_types:
            self.cb_sky_type.addItem(label, data)

        current_sky_type = getattr(self.warehouse, 'skylight_type', 'domo')
        idx_t = self.cb_sky_type.findData(current_sky_type)
        if idx_t >= 0:
            self.cb_sky_type.setCurrentIndex(idx_t)
        self.cb_sky_type.currentIndexChanged.connect(self._on_sky_type_changed)
        fl_roof.addRow("Tipo de Skylight:", self.cb_sky_type)

        form_layout.addWidget(gb_roof)

        # 2. Selector de Pestañas: Skylights / Domos Translúcidos | Paso de Gato
        roof_tabs_bar = QHBoxLayout()
        roof_tabs_bar.setContentsMargins(6, 8, 6, 0)
        roof_tabs_bar.setSpacing(6)

        roof_tab_btn_style = """
            QPushButton {
                background-color: #101A26;
                color: #89A4C7;
                border: 1px solid #254467;
                border-radius: 5px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1F344D;
                color: #FFFFFF;
                border-color: #3F6183;
            }
            QPushButton:checked {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                font-weight: bold;
            }
        """

        self.btn_roof_tab_sky = QPushButton("Skylights / Domos Translúcidos")
        self.btn_roof_tab_sky.setCheckable(True)
        self.btn_roof_tab_sky.setChecked(True)
        self.btn_roof_tab_sky.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_roof_tab_sky.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_roof_tab_sky.setStyleSheet(roof_tab_btn_style)

        self.btn_roof_tab_catwalk = QPushButton("Paso de Gato")
        self.btn_roof_tab_catwalk.setCheckable(True)
        self.btn_roof_tab_catwalk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_roof_tab_catwalk.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_roof_tab_catwalk.setStyleSheet(roof_tab_btn_style)

        self.grp_roof_subtabs = QButtonGroup(self)
        self.grp_roof_subtabs.setExclusive(True)
        self.grp_roof_subtabs.addButton(self.btn_roof_tab_sky, 0)
        self.grp_roof_subtabs.addButton(self.btn_roof_tab_catwalk, 1)

        roof_tabs_bar.addWidget(self.btn_roof_tab_sky, 3)
        roof_tabs_bar.addWidget(self.btn_roof_tab_catwalk, 2)
        form_layout.addLayout(roof_tabs_bar)

        self.roof_sub_stack = QStackedWidget()
        self.roof_sub_stack.setStyleSheet("QStackedWidget { background: transparent; border: none; }")
        self.grp_roof_subtabs.idClicked.connect(self.roof_sub_stack.setCurrentIndex)

        # Página 0: Skylights / Domos Translúcidos
        page_sky = QWidget()
        page_sky_layout = QVBoxLayout(page_sky)
        page_sky_layout.setContentsMargins(0, 0, 0, 0)
        page_sky_layout.setSpacing(10)

        gb_sky = QFrame()
        gb_sky.setObjectName("skyParamsCard")
        gb_sky.setStyleSheet("""
            QFrame#skyParamsCard {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        fl_sky = QFormLayout(gb_sky)
        fl_sky.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_sky.setVerticalSpacing(8)

        # Criterio Normativo de Diseño (FM Global vs Norma Oficial NOM) con casillas de selección
        cur_norm = getattr(self.warehouse, 'skylight_norm', 'FM')
        self.chk_norm_fm = QCheckBox("FM Global")
        self.chk_norm_nom = QCheckBox("NOM")
        
        chk_style = """
            QCheckBox {
                color: #F1F5F9;
                font-size: 12px;
                font-weight: 600;
                spacing: 8px;
                padding: 4px 6px;
                background-color: transparent;
            }
            QCheckBox:hover {
                color: #FFFFFF;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1.5px solid #6990AB;
                background-color: #101A26;
            }
            QCheckBox::indicator:hover {
                border-color: #E65A28;
                background-color: #142233;
            }
            QCheckBox::indicator:checked {
                border-color: #E65A28;
                background-color: #E65A28;
            }
        """
        self.chk_norm_fm.setStyleSheet(chk_style)
        self.chk_norm_nom.setStyleSheet(chk_style)

        self.chk_norm_fm.setChecked(cur_norm == "FM")
        self.chk_norm_nom.setChecked(cur_norm == "NOM")
        
        # Grupo exclusivo para casillas de selección
        self.norm_btn_group = QButtonGroup(self)
        self.norm_btn_group.setExclusive(True)
        self.norm_btn_group.addButton(self.chk_norm_fm)
        self.norm_btn_group.addButton(self.chk_norm_nom)

        chk_box = QVBoxLayout()
        chk_box.setSpacing(6)
        chk_box.addWidget(self.chk_norm_fm)
        chk_box.addWidget(self.chk_norm_nom)

        fl_sky.addRow("Criterio de Diseño:", chk_box)

        # Warning cuando el cálculo FM (H/6) es menor a 3.0 m
        self.lbl_fm_warning = QLabel()
        self.lbl_fm_warning.setWordWrap(True)
        self.lbl_fm_warning.setStyleSheet("""
            QLabel {
                color: #FCD34D;
                background-color: rgba(245, 158, 11, 0.16);
                border: 1px solid #F59E0B;
                border-radius: 6px;
                padding: 6px 8px;
                font-size: 11px;
                font-weight: 500;
            }
        """)
        self.lbl_fm_warning.setVisible(False)
        fl_sky.addRow(self.lbl_fm_warning)

        self.chk_norm_fm.toggled.connect(self._on_sky_norm_changed)
        self.chk_norm_nom.toggled.connect(self._on_sky_norm_changed)

        # Botones de Selección para Distribución de Skylights
        btn_sel_style = """
            QPushButton {
                background-color: #142233;
                color: #A0B2C6;
                border: 1px solid #2C4258;
                border-radius: 4px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1F344D;
                color: #FFFFFF;
                border-color: #4A6E94;
            }
            QPushButton:checked {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                font-weight: bold;
            }
        """

        # 1. Sky por bahía (1 Sky / 2 Sky)
        self.btn_sky_per_bay_1 = QPushButton("1 Sky")
        self.btn_sky_per_bay_2 = QPushButton("2 Sky")
        for b in (self.btn_sky_per_bay_1, self.btn_sky_per_bay_2):
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setStyleSheet(btn_sel_style)

        self.grp_sky_per_bay = QButtonGroup(self)
        self.grp_sky_per_bay.setExclusive(True)
        self.grp_sky_per_bay.addButton(self.btn_sky_per_bay_1)
        self.grp_sky_per_bay.addButton(self.btn_sky_per_bay_2)

        layout_sky_per_bay = QHBoxLayout()
        layout_sky_per_bay.setContentsMargins(0, 0, 0, 0)
        layout_sky_per_bay.setSpacing(6)
        layout_sky_per_bay.addWidget(self.btn_sky_per_bay_1)
        layout_sky_per_bay.addWidget(self.btn_sky_per_bay_2)

        # 2. Bahías alternas (Todas / Alternas)
        self.btn_sky_bays_all = QPushButton("Todas")
        self.btn_sky_bays_alt = QPushButton("Alternas")
        for b in (self.btn_sky_bays_all, self.btn_sky_bays_alt):
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setStyleSheet(btn_sel_style)

        self.grp_sky_bays = QButtonGroup(self)
        self.grp_sky_bays.setExclusive(True)
        self.grp_sky_bays.addButton(self.btn_sky_bays_all)
        self.grp_sky_bays.addButton(self.btn_sky_bays_alt)

        layout_sky_bays = QHBoxLayout()
        layout_sky_bays.setContentsMargins(0, 0, 0, 0)
        layout_sky_bays.setSpacing(6)
        layout_sky_bays.addWidget(self.btn_sky_bays_all)
        layout_sky_bays.addWidget(self.btn_sky_bays_alt)

        # Inicializar estado según el patrón actual del modelo
        cur_pat = getattr(self.warehouse, 'skylight_pattern', 'all_single')
        self._sync_sky_pattern_buttons(cur_pat)

        self.btn_sky_per_bay_1.toggled.connect(self._on_sky_pattern_changed)
        self.btn_sky_per_bay_2.toggled.connect(self._on_sky_pattern_changed)
        self.btn_sky_bays_all.toggled.connect(self._on_sky_pattern_changed)
        self.btn_sky_bays_alt.toggled.connect(self._on_sky_pattern_changed)

        fl_sky.addRow("Sky por bahía:", layout_sky_per_bay)
        fl_sky.addRow("Bahías alternas:", layout_sky_bays)

        # 3. Ubicación Sky (Alineación cumbrera / Centrado)
        self.btn_sky_loc_facade = QPushButton("Alineación cumbrera")
        self.btn_sky_loc_centered = QPushButton("Centrado")
        self.btn_sky_loc_facade.setToolTip("Alinear domos y franjas de iluminación hacia la cumbrera central")
        self.btn_sky_loc_centered.setToolTip("Centrar domos en el espacio disponible de cada faldón")
        for b in (self.btn_sky_loc_facade, self.btn_sky_loc_centered):
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setStyleSheet(btn_sel_style)

        self.grp_sky_loc = QButtonGroup(self)
        self.grp_sky_loc.setExclusive(True)
        self.grp_sky_loc.addButton(self.btn_sky_loc_facade)
        self.grp_sky_loc.addButton(self.btn_sky_loc_centered)

        layout_sky_loc = QHBoxLayout()
        layout_sky_loc.setContentsMargins(0, 0, 0, 0)
        layout_sky_loc.setSpacing(6)
        layout_sky_loc.addWidget(self.btn_sky_loc_facade)
        layout_sky_loc.addWidget(self.btn_sky_loc_centered)

        cur_loc = getattr(self.warehouse, 'skylight_placement', 'ridge')
        if cur_loc == 'centered':
            self.btn_sky_loc_centered.setChecked(True)
        else:
            self.btn_sky_loc_facade.setChecked(True)

        self.btn_sky_loc_facade.toggled.connect(self._on_sky_placement_changed)
        self.btn_sky_loc_centered.toggled.connect(self._on_sky_placement_changed)

        fl_sky.addRow("Ubicación Sky:", layout_sky_loc)

        # Modo de Cálculo (Porcentaje o Cantidad) con casillas de selección
        cur_mode = getattr(self.warehouse, 'skylight_mode', 'percent')
        self.chk_mode_percent = QCheckBox("Por Porcentaje (%)")
        self.chk_mode_count = QCheckBox("Por Cantidad")
        self.chk_mode_percent.setStyleSheet(chk_style)
        self.chk_mode_count.setStyleSheet(chk_style)

        self.chk_mode_percent.setChecked(cur_mode == 'percent')
        self.chk_mode_count.setChecked(cur_mode == 'count')

        self.mode_btn_group = QButtonGroup(self)
        self.mode_btn_group.setExclusive(True)
        self.mode_btn_group.addButton(self.chk_mode_percent)
        self.mode_btn_group.addButton(self.chk_mode_count)

        chk_mode_box = QVBoxLayout()
        chk_mode_box.setSpacing(6)
        chk_mode_box.addWidget(self.chk_mode_percent)
        chk_mode_box.addWidget(self.chk_mode_count)
        fl_sky.addRow("Modo de Cálculo:", chk_mode_box)

        # Controles Paramétricos con Casillas de Bloqueo y Botón Calcular
        self.sp_sky_percent = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_sky_percent.setRange(0.1, 25.0)
        self.sp_sky_percent.setSingleStep(0.25)
        self.sp_sky_percent.setValue(getattr(self.warehouse, 'skylight_percent', 5.0))
        self.sp_sky_percent.setSuffix(" %")

        self.sp_sky_count = self._setup_full_width_spin(QSpinBox())
        self.sp_sky_count.setRange(1, 500)
        self.sp_sky_count.setSingleStep(1)
        self.sp_sky_count.setValue(getattr(self.warehouse, 'skylight_count', 16))

        self.sp_sky_width = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_sky_width.setRange(0.10, 5.00)
        self.sp_sky_width.setSingleStep(0.05)
        self.sp_sky_width.setDecimals(2)
        self.sp_sky_width.setValue(getattr(self.warehouse, 'skylight_width', 1.50))
        self.sp_sky_width.setSuffix(" m")
        self.sp_sky_width.setKeyboardTracking(False)

        max_allowed_len = self.warehouse.get_max_skylight_length() if hasattr(self.warehouse, 'get_max_skylight_length') else 24.0
        self.sp_sky_length = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_sky_length.setRange(0.50, max_allowed_len)
        self.sp_sky_length.setSingleStep(0.25)
        self.sp_sky_length.setValue(min(getattr(self.warehouse, 'skylight_length', 24.00), max_allowed_len))
        self.sp_sky_length.setSuffix(" m")
        self.sp_sky_length.setKeyboardTracking(False)

        # Casillas de Bloqueo al costado de Ancho y Largo
        lock_chk_style = """
            QCheckBox {
                color: #89A4C7;
                font-size: 11px;
                font-weight: 600;
                spacing: 5px;
            }
            QCheckBox:hover {
                color: #FFFFFF;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
                border-radius: 3px;
                border: 1.5px solid #3F6183;
                background-color: #101A26;
            }
            QCheckBox::indicator:hover {
                border-color: #E65A28;
            }
            QCheckBox::indicator:checked {
                border-color: #E65A28;
                background-color: #E65A28;
            }
        """
        self.chk_lock_width = QCheckBox("Bloquear")
        self.chk_lock_width.setStyleSheet(lock_chk_style)
        self.chk_lock_width.setChecked(getattr(self.warehouse, 'skylight_lock_width', False))
        self.chk_lock_width.setToolTip("Bloquear ancho de skylights durante el cálculo paramétrico")

        self.chk_lock_length = QCheckBox("Bloquear")
        self.chk_lock_length.setStyleSheet(lock_chk_style)
        self.chk_lock_length.setChecked(getattr(self.warehouse, 'skylight_lock_length', False))
        self.chk_lock_length.setToolTip("Bloquear largo de skylights durante el cálculo paramétrico")

        # Layout horizontal para Ancho + Casilla de Bloqueo
        w_layout = QHBoxLayout()
        w_layout.setContentsMargins(0, 0, 0, 0)
        w_layout.setSpacing(8)
        w_layout.addWidget(self.sp_sky_width, 1)
        w_layout.addWidget(self.chk_lock_width, 0)

        # Layout horizontal para Largo + Casilla de Bloqueo
        l_layout = QHBoxLayout()
        l_layout.setContentsMargins(0, 0, 0, 0)
        l_layout.setSpacing(8)
        l_layout.addWidget(self.sp_sky_length, 1)
        l_layout.addWidget(self.chk_lock_length, 0)

        fl_sky.addRow("Porcentaje de iluminación natural (Sky):", self.sp_sky_percent)
        fl_sky.addRow("Cantidad de Domos:", self.sp_sky_count)
        fl_sky.addRow("Ancho de Skylight (x):", w_layout)
        fl_sky.addRow("Largo de Skylight (y):", l_layout)

        # Botón Calcular
        self.btn_sky_calculate = QPushButton("  Calcular Parámetros de Skylights")
        self.btn_sky_calculate.setIcon(get_lucide_icon("sparkles", "#FFFFFF", 16))
        self.btn_sky_calculate.setStyleSheet("""
            QPushButton {
                background: #E65A28;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 12px;
                border: none;
                border-radius: 6px;
                padding: 8px 14px;
                min-height: 22px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FF6E38, stop:1 #FF8F5E);
            }
            QPushButton:pressed {
                background-color: #CC4A1B;
            }
        """)
        self.btn_sky_calculate.clicked.connect(self._on_sky_calculate_clicked)
        fl_sky.addRow("", self.btn_sky_calculate)

        # Aviso de Viabilidad de Diseño
        self.lbl_sky_viability = QLabel()
        self.lbl_sky_viability.setWordWrap(True)
        self.lbl_sky_viability.setStyleSheet("""
            QLabel {
                color: #FCA5A5;
                background-color: rgba(239, 68, 68, 0.16);
                border: 1px solid #EF4444;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 500;
            }
        """)
        self.lbl_sky_viability.setVisible(False)
        fl_sky.addRow(self.lbl_sky_viability)

        # Botones de Acción: Limpiar y Modelar Skylights
        sky_actions_layout = QHBoxLayout()
        sky_actions_layout.setSpacing(8)

        self.btn_sky_clear = QPushButton(" Limpiar")
        self.btn_sky_clear.setIcon(get_lucide_icon("rotate-cw", "#94A3B8", 14))
        self.btn_sky_clear.setToolTip("Restablecer parámetros de diseño de skylights a sus valores por defecto")
        self.btn_sky_clear.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                font-weight: 600;
                font-size: 11px;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 7px 12px;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #254467;
                color: #FFFFFF;
                border-color: #6990AB;
            }
            QPushButton:pressed {
                background-color: #101A26;
            }
        """)
        self.btn_sky_clear.clicked.connect(self._on_sky_clear_clicked)

        self.btn_sky_model = QPushButton(" Modelar")
        self.btn_sky_model.setIcon(get_lucide_icon("check", "#FFFFFF", 14))
        self.btn_sky_model.setToolTip("Plasmara y modelara definitivamente los skylights en la cubierta 2D y 3D")
        self.btn_sky_model.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
                border: 1px solid #10B981;
                border-radius: 6px;
                padding: 7px 14px;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #10B981;
                border-color: #34D399;
            }
            QPushButton:pressed {
                background-color: #047857;
            }
        """)
        self.btn_sky_model.clicked.connect(self._on_sky_model_clicked)

        sky_actions_layout.addWidget(self.btn_sky_clear, 1)
        sky_actions_layout.addWidget(self.btn_sky_model, 1)
        fl_sky.addRow("", sky_actions_layout)

        # Conexiones de casillas
        self.chk_mode_percent.toggled.connect(self._on_sky_mode_changed)
        self.chk_mode_count.toggled.connect(self._on_sky_mode_changed)
        self.chk_lock_width.toggled.connect(self._on_sky_lock_changed)
        self.chk_lock_length.toggled.connect(self._on_sky_lock_changed)

        self._update_sky_fields_locked_visuals()

        page_sky_layout.addWidget(gb_sky)

        # 3. Métricas y Resumen de Distribución
        gb_kpi = QGroupBox("Métricas y Distribución de Domos")
        fl_kpi = QVBoxLayout(gb_kpi)
        fl_kpi.setSpacing(6)

        self.lbl_sky_info = QLabel()
        self.lbl_sky_info.setStyleSheet("color: #0284C7; font-size: 11px; font-weight: bold; background: rgba(2, 132, 199, 0.08); padding: 8px; border-radius: 6px; border: 1px solid rgba(2, 132, 199, 0.2);")
        self.lbl_sky_info.setWordWrap(True)
        fl_kpi.addWidget(self.lbl_sky_info)

        lbl_dist_hint = QLabel("💡 <b>Distribución BIM:</b> Los domos se modelan rigurosamente entre los ejes estructurales, centrados en X y en Y.")
        lbl_dist_hint.setStyleSheet("color: #64748B; font-size: 10px; font-style: italic;")
        lbl_dist_hint.setWordWrap(True)
        fl_kpi.addWidget(lbl_dist_hint)

        page_sky_layout.addWidget(gb_kpi)
        page_sky_layout.addStretch()

        # Página 1: Paso de Gato
        page_catwalk = QWidget()
        page_catwalk_layout = QVBoxLayout(page_catwalk)
        page_catwalk_layout.setContentsMargins(0, 0, 0, 0)
        page_catwalk_layout.setSpacing(10)

        gb_catwalk = QFrame()
        gb_catwalk.setObjectName("catwalkParamsCard")
        gb_catwalk.setStyleSheet("""
            QFrame#catwalkParamsCard {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        fl_cw = QFormLayout(gb_catwalk)
        fl_cw.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_cw.setContentsMargins(10, 12, 10, 12)
        fl_cw.setVerticalSpacing(8)

        # 1. Ancho de Paso de Gato (Default 0.60m)
        self.sp_catwalk_width = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_catwalk_width.setRange(0.30, 3.00)
        self.sp_catwalk_width.setSingleStep(0.05)
        self.sp_catwalk_width.setDecimals(2)
        self.sp_catwalk_width.setValue(float(getattr(self.warehouse, 'catwalk_width', 0.60)))
        self.sp_catwalk_width.setSuffix(" m")
        self.sp_catwalk_width.setToolTip("Ancho del paso de gato sobre la cubierta (0.60 m por defecto)")
        fl_cw.addRow("Ancho de Paso de Gato:", self.sp_catwalk_width)

        # 2. Aviso / Indicador de Separación Normativa (1.20m en área restringida y línea central > 25,000 m²)
        sep_cw_val = self.warehouse.get_catwalk_separation_distance() if hasattr(self.warehouse, 'get_catwalk_separation_distance') else 1.20
        area_cw_thr = self.warehouse.get_catwalk_central_area_threshold() if hasattr(self.warehouse, 'get_catwalk_central_area_threshold') else 25000.0
        self.lbl_catwalk_sep_badge = QLabel(
            f"<b>NORMA DE PASO DE GATO:</b> Recorre <b>todo el perímetro de la cubierta</b> a <b>{sep_cw_val:.2f} m</b> del borde "
            f"(en área restringida). Si la nave supera <b>{area_cw_thr:,.0f} m²</b>, se agrega automáticamente una "
            f"<b>línea vertical central</b> libre de colisión con skylights. "
            f"<i>Configurable en Configuraciones → Cubierta.</i>"
        )
        self.lbl_catwalk_sep_badge.setWordWrap(True)
        self.lbl_catwalk_sep_badge.setStyleSheet("""
            QLabel {
                background-color: rgba(56, 189, 248, 0.10);
                color: #BAE6FD;
                border: 1px solid #0284C7;
                border-radius: 5px;
                padding: 6px 8px;
                font-size: 10px;
                margin-top: 2px;
                margin-bottom: 2px;
            }
        """)
        fl_cw.addRow(self.lbl_catwalk_sep_badge)

        # 3. Botones de Acción (Limpiar y Modelar al final)
        cw_actions_layout = QHBoxLayout()
        cw_actions_layout.setContentsMargins(0, 8, 0, 2)
        cw_actions_layout.setSpacing(8)

        self.btn_catwalk_clear = QPushButton(" Limpiar")
        self.btn_catwalk_clear.setIcon(get_lucide_icon("rotate-ccw", "#94A3B8", 13))
        self.btn_catwalk_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_catwalk_clear.setToolTip("Eliminar el paso de gato modelado y restablecer ancho a 0.60 m")
        self.btn_catwalk_clear.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #CBD5E1;
                font-weight: bold;
                font-size: 11px;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 10px;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #FFFFFF;
                border-color: #475569;
            }
            QPushButton:pressed {
                background-color: #0F172A;
            }
        """)
        self.btn_catwalk_clear.clicked.connect(self._on_catwalk_clear_clicked)

        self.btn_catwalk_model = QPushButton(" Modelar")
        self.btn_catwalk_model.setIcon(get_lucide_icon("hammer", "#FFFFFF", 14))
        self.btn_catwalk_model.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_catwalk_model.setToolTip("Generar y plasmar el modelo del paso de gato en la cubierta de la nave")
        self.btn_catwalk_model.clicked.connect(self._on_catwalk_model_clicked)

        cw_actions_layout.addWidget(self.btn_catwalk_clear, 1)
        cw_actions_layout.addWidget(self.btn_catwalk_model, 1)
        fl_cw.addRow("", cw_actions_layout)

        self.sp_catwalk_width.valueChanged.connect(self._on_catwalk_width_changed)
        self._update_catwalk_model_button_style()

        page_catwalk_layout.addWidget(gb_catwalk)

        # Métricas y Resumen de Paso de Gato
        gb_cw_kpi = QGroupBox("Métricas de Paso de Gato")
        fl_cw_kpi = QVBoxLayout(gb_cw_kpi)
        fl_cw_kpi.setSpacing(6)

        self.lbl_catwalk_info = QLabel()
        self.lbl_catwalk_info.setStyleSheet("color: #0284C7; font-size: 11px; font-weight: bold; background: rgba(2, 132, 199, 0.08); padding: 8px; border-radius: 6px; border: 1px solid rgba(2, 132, 199, 0.2);")
        self.lbl_catwalk_info.setWordWrap(True)
        fl_cw_kpi.addWidget(self.lbl_catwalk_info)

        page_catwalk_layout.addWidget(gb_cw_kpi)
        page_catwalk_layout.addStretch()

        self.roof_sub_stack.addWidget(page_sky)
        self.roof_sub_stack.addWidget(page_catwalk)
        form_layout.addWidget(self.roof_sub_stack)

        # Conexiones Paramétricas Bidireccionales
        self.sp_sky_percent.valueChanged.connect(self._on_sky_percent_changed)
        self.sp_sky_count.valueChanged.connect(self._on_sky_count_changed)
        self.sp_sky_width.valueChanged.connect(self._on_sky_dims_changed)
        self.sp_sky_length.valueChanged.connect(self._on_sky_dims_changed)

        form_layout.addStretch()
        return self._create_scroll_wrapper(content)

    def _on_sky_norm_changed(self):
        if getattr(self, '_is_loading', False):
            return
        norm = "NOM" if hasattr(self, 'chk_norm_nom') and self.chk_norm_nom.isChecked() else "FM"
        self.warehouse.skylight_norm = norm
        # Actualizar el rango máximo del largo según la normativa seleccionada
        max_len = self.warehouse.get_max_skylight_length()
        current_l = self.sp_sky_length.value()
        self.sp_sky_length.blockSignals(True)
        self.sp_sky_length.setMaximum(max_len)
        if current_l > max_len:
            self.sp_sky_length.setValue(max_len)
            self.warehouse.skylight_length = max_len
        self.sp_sky_length.blockSignals(False)
        self._on_update()

    def _on_roof_panel_changed(self):
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'cb_roof_panel'):
            self.warehouse.selected_roof_type = self.cb_roof_panel.currentText()
        if getattr(self.warehouse, 'skylight_type', 'domo') == "lamina":
            self._sync_sky_type_ui()
            self._on_sky_calculate_clicked()
        self._on_update()

    def _sync_sky_type_ui(self):
        """Sincroniza el estado de los controles de skylight según si es Domo o Lámina Traslúcida"""
        t = getattr(self.warehouse, 'skylight_type', 'domo')
        if hasattr(self, 'cb_sky_type'):
            t = self.cb_sky_type.currentData() or t

        if t == "lamina":
            if not hasattr(self, '_user_skylight_lock_width'):
                self._user_skylight_lock_width = getattr(self.warehouse, 'skylight_lock_width', False)
            eff_w = self.warehouse.get_effective_roof_sheet_width()
            self.warehouse.skylight_width = eff_w
            self.warehouse.skylight_lock_width = True

            if hasattr(self, 'sp_sky_width'):
                self.sp_sky_width.blockSignals(True)
                self.sp_sky_width.setRange(0.10, 5.00)
                self.sp_sky_width.setValue(eff_w)
                self.sp_sky_width.setEnabled(False)
                rt = getattr(self.warehouse, 'selected_roof_type', 'KR-18')
                self.sp_sky_width.setToolTip(f"Ancho efectivo de lámina ({eff_w:.4f} m) bloqueado por el tipo de cubierta '{rt}'. Solo se ajusta el largo.")
                self.sp_sky_width.blockSignals(False)

            if hasattr(self, 'chk_lock_width'):
                self.chk_lock_width.blockSignals(True)
                self.chk_lock_width.setChecked(True)
                self.chk_lock_width.setEnabled(False)
                self.chk_lock_width.setToolTip("Bloqueado: toma automáticamente el ancho efectivo de la lámina de cubierta seleccionada.")
                self.chk_lock_width.blockSignals(False)
        else:
            prev_lock = getattr(self, '_user_skylight_lock_width', False)
            self.warehouse.skylight_lock_width = prev_lock
            if hasattr(self, 'sp_sky_width'):
                self.sp_sky_width.setEnabled(not prev_lock)
                self.sp_sky_width.setToolTip("Ancho del domo termoformado (m)")
            if hasattr(self, 'chk_lock_width'):
                self.chk_lock_width.setEnabled(True)
                self.chk_lock_width.setChecked(prev_lock)
                self.chk_lock_width.setToolTip("Bloquear ancho de skylights durante el cálculo paramétrico")

        self._update_sky_fields_locked_visuals()

    def _on_sky_type_changed(self):
        if getattr(self, '_is_loading', False):
            return
        t = self.cb_sky_type.currentData() or "domo"
        self.warehouse.skylight_type = t
        self._sync_sky_type_ui()
        if t == "lamina":
            self._on_sky_calculate_clicked()
        self._on_update()

    def _get_current_sky_pattern(self) -> str:
        """Determina el código de patrón de acomodo a partir de los botones de selección activos"""
        is_2_sky = hasattr(self, 'btn_sky_per_bay_2') and self.btn_sky_per_bay_2.isChecked()
        is_all_bays = hasattr(self, 'btn_sky_bays_all') and self.btn_sky_bays_all.isChecked()
        if is_all_bays:
            return "all_double" if is_2_sky else "all_single"
        else:
            return "alternate_double" if is_2_sky else "alternate_single"

    def _sync_sky_pattern_buttons(self, pattern_code: str):
        """Sincroniza los botones de selección según el código de patrón"""
        if not hasattr(self, 'btn_sky_per_bay_1'):
            return
        prev_sync = getattr(self, '_syncing_sky', False)
        self._syncing_sky = True
        try:
            if pattern_code == "alternate_double":
                self.btn_sky_per_bay_2.setChecked(True)
                self.btn_sky_bays_alt.setChecked(True)
            elif pattern_code == "alternate_single":
                self.btn_sky_per_bay_1.setChecked(True)
                self.btn_sky_bays_alt.setChecked(True)
            elif pattern_code == "all_double":
                self.btn_sky_per_bay_2.setChecked(True)
                self.btn_sky_bays_all.setChecked(True)
            else:  # all_single default
                self.btn_sky_per_bay_1.setChecked(True)
                self.btn_sky_bays_all.setChecked(True)
        finally:
            self._syncing_sky = prev_sync

    def _on_sky_pattern_changed(self):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        pat = self._get_current_sky_pattern()
        if pat == getattr(self.warehouse, 'skylight_pattern', None):
            return
        self.warehouse.skylight_pattern = pat
        if hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked():
            self._on_sky_calculate_clicked()
        else:
            self._on_update()

    def _on_sky_placement_changed(self):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        is_centered = hasattr(self, 'btn_sky_loc_centered') and self.btn_sky_loc_centered.isChecked()
        new_loc = "centered" if is_centered else "ridge"
        if getattr(self.warehouse, 'skylight_placement', None) == new_loc:
            return
        self.warehouse.skylight_placement = new_loc
        self._on_update()

    def _on_sky_lock_changed(self):
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'chk_lock_width'):
            self.warehouse.skylight_lock_width = self.chk_lock_width.isChecked()
        if hasattr(self, 'chk_lock_length'):
            self.warehouse.skylight_lock_length = self.chk_lock_length.isChecked()
        self._update_sky_fields_locked_visuals()

    def _update_sky_fields_locked_visuals(self):
        """Aplica el estilo tenue con !important a cualquier parámetro que esté bloqueado"""
        dim_style = """
            QDoubleSpinBox, QSpinBox, QLineEdit {
                border: 1.5px dashed #22374d !important;
                background-color: #0c1520 !important;
                color: #557086 !important;
            }
            QDoubleSpinBox:disabled, QSpinBox:disabled, QLineEdit:disabled {
                border: 1.5px dashed #22374d !important;
                background-color: #0c1520 !important;
                color: #557086 !important;
            }
        """
        active_style = """
            QDoubleSpinBox, QSpinBox, QLineEdit {
                border: 1px solid #3F6183 !important;
                background-color: #101A26 !important;
                color: #FFFFFF !important;
            }
        """

        is_mode_pct = hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked()

        # 1. Porcentaje vs Cantidad (controlado por el Modo de Diseño)
        if hasattr(self, 'sp_sky_percent'):
            self.sp_sky_percent.setEnabled(is_mode_pct)
            self.sp_sky_percent.setStyleSheet(active_style if is_mode_pct else dim_style)
        if hasattr(self, 'sp_sky_count'):
            self.sp_sky_count.setEnabled(not is_mode_pct)
            self.sp_sky_count.setStyleSheet(dim_style if is_mode_pct else active_style)

        # 2. Ancho bloqueado
        if hasattr(self, 'sp_sky_width'):
            is_sky_lamina = (getattr(self.warehouse, 'skylight_type', 'domo') == 'lamina')
            is_w_locked = is_sky_lamina or (hasattr(self, 'chk_lock_width') and self.chk_lock_width.isChecked())
            self.sp_sky_width.setEnabled(not is_w_locked)
            self.sp_sky_width.setStyleSheet(dim_style if is_w_locked else active_style)

        # 3. Largo bloqueado
        if hasattr(self, 'chk_lock_length') and hasattr(self, 'sp_sky_length'):
            is_l_locked = self.chk_lock_length.isChecked()
            self.sp_sky_length.setEnabled(not is_l_locked)
            self.sp_sky_length.setStyleSheet(dim_style if is_l_locked else active_style)

    def _on_sky_clear_clicked(self):
        """Restablece los valores por defecto de diseño de skylights"""
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return

        self._syncing_sky = True
        try:
            # Valores por defecto de diseño
            self.warehouse.skylight_percent = 5.0
            self.warehouse.skylight_width = 1.50
            self.warehouse.skylight_length = 24.00
            self.warehouse.skylight_pattern = "all_single"
            self.warehouse.skylight_mode = "percent"
            self.warehouse.skylight_lock_width = False
            self.warehouse.skylight_lock_length = False
            self.warehouse.skylights_modeled = False

            if hasattr(self, 'sp_sky_percent'):
                self.sp_sky_percent.setValue(5.0)
            if hasattr(self, 'sp_sky_width'):
                self.sp_sky_width.setValue(1.50)
            if hasattr(self, 'sp_sky_length'):
                max_len = self.warehouse.get_max_skylight_length() if hasattr(self.warehouse, 'get_max_skylight_length') else 24.0
                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(min(24.00, max_len))
                self.sp_sky_length.blockSignals(False)
            self._sync_sky_pattern_buttons("alternate_single")
            self.warehouse.skylight_placement = "facade"
            if hasattr(self, 'btn_sky_loc_facade'):
                self.btn_sky_loc_facade.setChecked(True)
            if hasattr(self, 'chk_mode_percent'):
                self.chk_mode_percent.setChecked(True)
            if hasattr(self, 'chk_lock_width'):
                self.chk_lock_width.setChecked(False)
            if hasattr(self, 'chk_lock_length'):
                self.chk_lock_length.setChecked(False)

            self._update_sky_fields_locked_visuals()
            self._update_sky_model_button_style()
        finally:
            self._syncing_sky = False
            self._on_sky_calculate_clicked()

    def _check_skylight_viability(self) -> tuple:
        """
        Evalúa si la configuración actual de skylights es físicamente viable y cumple con la meta:
        1. Largo de skylight no debe exceder el largo máximo permitido por la geometría y restricciones (cumbrera/perímetro).
        2. En modo porcentaje, el área real generada en cubierta debe cumplir la meta requerida (m2).
        3. En modo cantidad, la cantidad real de domos colocados debe coincidir con lo configurado.
        """
        max_len = self.warehouse.get_max_skylight_length() if hasattr(self.warehouse, 'get_max_skylight_length') else 24.0
        if hasattr(self, 'sp_sky_length'):
            cur_l = min(self.sp_sky_length.value(), max_len)
            self.warehouse.skylight_length = cur_l
        else:
            cur_l = min(float(getattr(self.warehouse, 'skylight_length', max_len)), max_len)
            self.warehouse.skylight_length = cur_l

        if hasattr(self, 'sp_sky_width'):
            cur_w = self.sp_sky_width.value()
            self.warehouse.skylight_width = cur_w
        else:
            cur_w = float(getattr(self.warehouse, 'skylight_width', 1.50))

        # 1. Restricción física de largo
        if cur_l > max_len + 0.05:
            return False, f"El largo ({cur_l:.2f} m) excede la restricción máxima física de cubierta ({max_len:.2f} m)."

        if cur_w < 0.10 or cur_w > 5.00:
            return False, f"El ancho ({cur_w:.2f} m) está fuera del rango constructivo permitido (0.10 - 5.00 m)."

        area_tot = float(self.warehouse.width_x) * float(self.warehouse.length_y)
        skys = self.warehouse.calculate_skylights()
        n_real = len(skys)

        if n_real == 0:
            return False, "No se generaron domos viables con la configuración y restricciones actuales."

        area_actual = n_real * cur_w * cur_l

        is_mode_pct = hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked()
        if is_mode_pct:
            target_pct = float(getattr(self.warehouse, 'skylight_percent', 5.0))
            target_area = area_tot * (target_pct / 100.0)
            # Verificamos si se cumplen los m2 requeridos con tolerancia de 1 m2 o 0.05%
            if area_actual < target_area - 1.0:
                deficit = target_area - area_actual
                return False, (
                    f"No se cumplen los m² de iluminación requeridos: cubre {area_actual:.1f} m² de {target_area:.1f} m² "
                    f"({(area_actual/max(1.0, area_tot))*100.0:.2f}% de {target_pct:.2f}%). Faltan {deficit:.1f} m². "
                    "Aumente el ancho o seleccione más domos por bahía."
                )

        return True, "Diseño viable y conforme a restricciones."

    def _on_sky_model_clicked(self):
        """Modela y cierra la edición de los skylights plasmándolos en el modelo de cubierta"""
        if getattr(self, '_is_loading', False):
            return
        is_viable, _ = self._check_skylight_viability()
        if not is_viable:
            self.warehouse.skylights_modeled = False
            self._update_sky_model_button_style()
            return
        self.warehouse.skylights_modeled = True
        self._update_sky_model_button_style()
        self._on_update()

    def _update_sky_model_button_style(self):
        """Actualiza el texto, estado y apariencia del botón Modelar según la viabilidad del diseño"""
        if not hasattr(self, 'btn_sky_model'):
            return

        is_viable, reason = self._check_skylight_viability()

        if hasattr(self, 'lbl_sky_viability'):
            if not is_viable:
                self.lbl_sky_viability.setText(f"<b>⚠️ DISEÑO NO VIABLE:</b> {reason}")
                self.lbl_sky_viability.setVisible(True)
            else:
                self.lbl_sky_viability.setVisible(False)

        if not is_viable:
            self.warehouse.skylights_modeled = False
            self.btn_sky_model.setEnabled(False)
            self.btn_sky_model.setText(" No Viable")
            self.btn_sky_model.setIcon(get_lucide_icon("alert-triangle", "#F87171", 14))
            self.btn_sky_model.setToolTip(f"Diseño no viable: {reason}")
            self.btn_sky_model.setStyleSheet("""
                QPushButton:disabled {
                    background-color: #1E293B;
                    color: #94A3B8;
                    font-weight: bold;
                    font-size: 11px;
                    border: 1.5px dashed #EF4444;
                    border-radius: 6px;
                    padding: 7px 14px;
                    min-height: 20px;
                }
            """)
            return

        # Si el diseño ES viable:
        self.btn_sky_model.setEnabled(True)
        is_modeled = getattr(self.warehouse, 'skylights_modeled', False)
        if is_modeled:
            self.btn_sky_model.setText(" Modelado")
            self.btn_sky_model.setIcon(get_lucide_icon("check", "#FFFFFF", 14))
            self.btn_sky_model.setToolTip("El diseño es viable y está modelado en la cubierta.")
            self.btn_sky_model.setStyleSheet("""
                QPushButton {
                    background-color: #059669;
                    color: #FFFFFF;
                    font-weight: bold;
                    font-size: 11px;
                    border: 1px solid #10B981;
                    border-radius: 6px;
                    padding: 7px 14px;
                    min-height: 20px;
                }
                QPushButton:hover {
                    background-color: #10B981;
                }
            """)
        else:
            self.btn_sky_model.setText(" Modelar")
            self.btn_sky_model.setIcon(get_lucide_icon("sparkles", "#FFFFFF", 14))
            self.btn_sky_model.setToolTip("El diseño es viable y cumple los m² requeridos. Pulse para modelar.")
            self.btn_sky_model.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #3B82F6);
                    color: #FFFFFF;
                    font-weight: bold;
                    font-size: 11px;
                    border: 1px solid #60A5FA;
                    border-radius: 6px;
                    padding: 7px 14px;
                    min-height: 20px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1D4ED8, stop:1 #2563EB);
                }
            """)

    def _on_catwalk_width_changed(self):
        """Actualiza el ancho del paso de gato y refresca las vistas"""
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'sp_catwalk_width'):
            self.warehouse.catwalk_width = float(self.sp_catwalk_width.value())
        self._update_catwalk_model_button_style()
        self._on_update()

    def _on_catwalk_model_clicked(self):
        """Genera y plasma el modelo del paso de gato en la cubierta de la nave"""
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'sp_catwalk_width'):
            self.warehouse.catwalk_width = float(self.sp_catwalk_width.value())
        self.warehouse.catwalk_modeled = True
        self._update_catwalk_model_button_style()
        self._on_update()

    def _on_catwalk_clear_clicked(self):
        """Limpia el modelo del paso de gato y restablece el ancho a 0.60 m por defecto"""
        if getattr(self, '_is_loading', False):
            return
        self.warehouse.catwalk_modeled = False
        self.warehouse.catwalk_width = 0.60
        if hasattr(self, 'sp_catwalk_width'):
            self.sp_catwalk_width.blockSignals(True)
            self.sp_catwalk_width.setValue(0.60)
            self.sp_catwalk_width.blockSignals(False)
        self._update_catwalk_model_button_style()
        self._on_update()

    def _update_catwalk_model_button_style(self):
        """Actualiza el texto, ícono y estilo del botón Modelar en la pestaña Paso de Gato"""
        if not hasattr(self, 'btn_catwalk_model'):
            return
        is_modeled = getattr(self.warehouse, 'catwalk_modeled', False)
        if is_modeled:
            self.btn_catwalk_model.setText(" Modelado")
            self.btn_catwalk_model.setIcon(get_lucide_icon("check", "#FFFFFF", 14))
            self.btn_catwalk_model.setToolTip("El paso de gato está modelado sobre la cubierta de la nave.")
            self.btn_catwalk_model.setStyleSheet("""
                QPushButton {
                    background-color: #059669;
                    color: #FFFFFF;
                    font-weight: bold;
                    font-size: 11px;
                    border: 1px solid #10B981;
                    border-radius: 6px;
                    padding: 7px 14px;
                    min-height: 20px;
                }
                QPushButton:hover {
                    background-color: #10B981;
                }
            """)
        else:
            self.btn_catwalk_model.setText(" Modelar")
            self.btn_catwalk_model.setIcon(get_lucide_icon("sparkles", "#FFFFFF", 14))
            self.btn_catwalk_model.setToolTip("Generar el modelo del paso de gato en la cubierta con los parámetros configurados.")
            self.btn_catwalk_model.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #3B82F6);
                    color: #FFFFFF;
                    font-weight: bold;
                    font-size: 11px;
                    border: 1px solid #60A5FA;
                    border-radius: 6px;
                    padding: 7px 14px;
                    min-height: 20px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1D4ED8, stop:1 #2563EB);
                }
            """)

    def _on_sky_calculate_clicked(self):
        """
        Calcula y ajusta los parámetros de skylight.
        Reglas:
        - El largo nunca puede exceder la restricción física de la cubierta (max_len).
        - Si el ancho está bloqueado y el largo requerido excede max_len, el largo se limita a max_len
          y el diseño se marcará como NO VIABLE (botón Modelar desactivado).
        - Si ninguno está bloqueado y el largo requerido excede max_len, se fija el largo a max_len
          y se ajusta el ancho para intentar cumplir la meta de iluminación en m2.
        - La cantidad de domos se sincroniza con el patrón activo.
        """
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return

        self._syncing_sky = True
        try:
            area_tot = float(self.warehouse.width_x) * float(self.warehouse.length_y)
            is_mode_pct = hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked()
            is_sky_lamina = (getattr(self.warehouse, 'skylight_type', 'domo') == 'lamina')
            if is_sky_lamina:
                eff_w = self.warehouse.get_effective_roof_sheet_width()
                self.warehouse.skylight_width = eff_w
                self.sp_sky_width.blockSignals(True)
                self.sp_sky_width.setValue(eff_w)
                self.sp_sky_width.blockSignals(False)

            is_w_locked = is_sky_lamina or (hasattr(self, 'chk_lock_width') and self.chk_lock_width.isChecked())
            is_l_locked = hasattr(self, 'chk_lock_length') and self.chk_lock_length.isChecked()

            max_len = self.warehouse.get_max_skylight_length() if hasattr(self.warehouse, 'get_max_skylight_length') else 24.0

            w = self.sp_sky_width.value()
            l = min(self.sp_sky_length.value(), max_len)

            if is_mode_pct:
                pct = self.sp_sky_percent.value()
                target_area = area_tot * (pct / 100.0)
                current_skys = self.warehouse.calculate_skylights()
                n = len(current_skys) if len(current_skys) > 0 else max(1, self.sp_sky_count.value())
            else:
                n = max(1, self.sp_sky_count.value())
                self.warehouse.skylight_count = n
                pct = float(getattr(self.warehouse, 'skylight_percent', 5.0))
                target_area = area_tot * (pct / 100.0)

            # Área requerida por domo para cumplir exactamente con la meta
            req_area_per_sky = target_area / max(1, n)

            is_sky_domo = (getattr(self.warehouse, 'skylight_type', 'domo') == 'domo')

            if is_sky_domo:
                # EN CONFIGURACIÓN TIPO DOMO:
                # El usuario puede ingresar libremente el ancho que requiera (ej. 0.60 m).
                # El ancho NUNCA debe ser sobreescrito automáticamente por el cálculo.
                adj_w = w
                if is_l_locked:
                    eff_l = min(l, max_len)
                    adj_l = round(eff_l, 2)
                else:
                    calc_l = req_area_per_sky / max(0.10, adj_w)
                    adj_l = min(max_len, max(0.50, round(calc_l, 2)))

                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(adj_l)
                self.warehouse.skylight_length = adj_l
                self.sp_sky_length.blockSignals(False)

                self.warehouse.skylight_width = adj_w

                if is_mode_pct:
                    actual_pct = (n * adj_w * adj_l / max(1.0, area_tot)) * 100.0
                    if calc_l > max_len or abs(actual_pct - pct) > 0.05:
                        self.warehouse.skylight_percent = round(actual_pct, 2)
                        self.sp_sky_percent.blockSignals(True)
                        self.sp_sky_percent.setValue(round(actual_pct, 2))
                        self.sp_sky_percent.blockSignals(False)

            elif is_l_locked and not is_w_locked:
                eff_l = min(l, max_len)
                calc_w = req_area_per_sky / max(0.10, eff_l)
                adj_w = min(5.0, max(0.30, round(calc_w, 2)))
                self.sp_sky_width.blockSignals(True)
                self.sp_sky_width.setValue(adj_w)
                self.warehouse.skylight_width = adj_w
                self.sp_sky_width.blockSignals(False)

                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(round(eff_l, 2))
                self.warehouse.skylight_length = round(eff_l, 2)
                self.sp_sky_length.blockSignals(False)

            elif is_w_locked and not is_l_locked:
                calc_l = req_area_per_sky / max(0.10, w)
                adj_l = min(calc_l, max_len)
                adj_l = max(0.50, round(adj_l, 2))

                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(adj_l)
                self.warehouse.skylight_length = adj_l
                self.sp_sky_length.blockSignals(False)

            elif is_w_locked and is_l_locked:
                eff_l = min(l, max_len)
                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(round(eff_l, 2))
                self.warehouse.skylight_length = round(eff_l, 2)
                self.sp_sky_length.blockSignals(False)

            else:
                calc_l = req_area_per_sky / max(0.10, w)
                adj_l = max(0.50, min(round(calc_l, 2), max_len))
                adj_w = w

                if sender != self.sp_sky_length:
                    self.sp_sky_length.blockSignals(True)
                    self.sp_sky_length.setMaximum(max_len)
                    self.sp_sky_length.setValue(adj_l)
                    self.sp_sky_length.blockSignals(False)
                self.warehouse.skylight_length = adj_l

                if sender != self.sp_sky_width:
                    self.sp_sky_width.blockSignals(True)
                    self.sp_sky_width.setValue(adj_w)
                    self.sp_sky_width.blockSignals(False)
                self.warehouse.skylight_width = adj_w

            self.warehouse.skylight_width = self.sp_sky_width.value()
            self.warehouse.skylight_length = self.sp_sky_length.value()
            self.warehouse.skylight_count = n
            if is_mode_pct and hasattr(self, 'sp_sky_count'):
                self.sp_sky_count.blockSignals(True)
                self.sp_sky_count.setValue(n)
                self.sp_sky_count.blockSignals(False)

            if not is_mode_pct:
                actual_pct = (n * self.sp_sky_width.value() * self.sp_sky_length.value() / max(1.0, area_tot)) * 100.0
                self.warehouse.skylight_percent = round(actual_pct, 2)
                self.sp_sky_percent.blockSignals(True)
                self.sp_sky_percent.setValue(round(actual_pct, 2))
                self.sp_sky_percent.blockSignals(False)

            self._update_sky_fields_locked_visuals()
            self._on_update()
        finally:
            self._syncing_sky = False
            self._update_sky_model_button_style()

    def _on_sky_mode_changed(self):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        is_mode_pct = hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked()
        self.warehouse.skylight_mode = "percent" if is_mode_pct else "count"

        # Bloquear o habilitar según el modo seleccionado
        self._update_sky_fields_locked_visuals()

        if is_mode_pct:
            self.sp_sky_percent.setToolTip("Porcentaje meta de iluminación natural (Sky): editable.")
            self.sp_sky_count.setToolTip("Bloqueado: La cantidad se calcula automáticamente en base al porcentaje de iluminación natural (Sky) y dimensiones.")
        else:
            self.sp_sky_percent.setToolTip("Bloqueado: El porcentaje se calcula automáticamente en base a la cantidad de domos y dimensiones.")
            self.sp_sky_count.setToolTip("Cantidad total deseada de domos translúcidos: editable.")

        self._on_sky_calculate_clicked()

    def _on_sky_percent_changed(self, val):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        self.warehouse.skylight_percent = val
        self.warehouse.skylight_mode = "percent"
        self._on_sky_calculate_clicked()

    def _on_sky_count_changed(self, val):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        self.warehouse.skylight_count = val
        self.warehouse.skylight_mode = "count"
        self._on_sky_calculate_clicked()

    def _on_sky_dims_changed(self):
        if getattr(self, '_is_loading', False) or getattr(self, '_syncing_sky', False):
            return
        sender = self.sender()
        is_mode_pct = hasattr(self, 'chk_mode_percent') and self.chk_mode_percent.isChecked()
        is_l_locked = hasattr(self, 'chk_lock_length') and self.chk_lock_length.isChecked()

        if is_mode_pct:
            # En modo porcentaje: el que se debe ajustar es el largo, siempre
            if sender == self.sp_sky_width:
                # Modificó el ancho -> recalcular el largo automáticamente
                self._on_sky_calculate_clicked()
                return
            elif sender == self.sp_sky_length and not is_l_locked:
                # Modificó el largo manualmente -> actualizar porcentaje resultante
                self._syncing_sky = True
                try:
                    w = self.sp_sky_width.value()
                    max_len = self.warehouse.get_max_skylight_length()
                    l = min(self.sp_sky_length.value(), max_len)
                    if self.sp_sky_length.value() > max_len:
                        self.sp_sky_length.blockSignals(True)
                        self.sp_sky_length.setValue(max_len)
                        self.sp_sky_length.blockSignals(False)
                    self.warehouse.skylight_width = w
                    self.warehouse.skylight_length = l
                    n = self.sp_sky_count.value()
                    area_tot = float(self.warehouse.width_x) * float(self.warehouse.length_y)
                    pct = ((n * w * l) / max(1.0, area_tot)) * 100.0
                    self.sp_sky_percent.blockSignals(True)
                    self.sp_sky_percent.setValue(round(pct, 2))
                    self.warehouse.skylight_percent = round(pct, 2)
                    self.sp_sky_percent.blockSignals(False)
                    self._on_update()
                finally:
                    self._syncing_sky = False
                    self._update_sky_model_button_style()
                return
        else:
            # En modo cantidad: si cambia ancho se ajusta largo
            if sender == self.sp_sky_width:
                self._on_sky_calculate_clicked()
                return

        self._on_update()

    def _populate_wall_levels_combos(self):
        """Puebla los selectores de Nivel Desplante (Base) y Nivel Superior (Top) para los muros"""
        if not hasattr(self, 'cb_wall_base_level') or not hasattr(self, 'cb_wall_top_level'):
            return

        self.cb_wall_base_level.blockSignals(True)
        self.cb_wall_top_level.blockSignals(True)

        current_base = getattr(self.warehouse, 'wall_base_level', 'NIVEL ANDEN')
        current_top = getattr(self.warehouse, 'wall_top_level', 'NSM - NIVEL SUPERIOR MURO')

        self.cb_wall_base_level.clear()
        self.cb_wall_top_level.clear()

        levels = self.warehouse.calculate_levels()
        for lvl in levels:
            label = f"{lvl.name} ({lvl.elevation:+.2f} m)"
            self.cb_wall_base_level.addItem(label, lvl.name)
            self.cb_wall_top_level.addItem(label, lvl.name)

        # Seleccionar base level actual
        base_idx = -1
        for i in range(self.cb_wall_base_level.count()):
            val = self.cb_wall_base_level.itemData(i)
            if val and (val == current_base or current_base in val or val in current_base):
                base_idx = i
                break
        if base_idx >= 0:
            self.cb_wall_base_level.setCurrentIndex(base_idx)
        elif self.cb_wall_base_level.count() > 0:
            self.cb_wall_base_level.setCurrentIndex(0)

        # Seleccionar top level actual
        top_idx = -1
        for i in range(self.cb_wall_top_level.count()):
            val = self.cb_wall_top_level.itemData(i)
            if val and (val == current_top or current_top in val or val in current_top):
                top_idx = i
                break
        if top_idx >= 0:
            self.cb_wall_top_level.setCurrentIndex(top_idx)
        elif self.cb_wall_top_level.count() > 0:
            self.cb_wall_top_level.setCurrentIndex(self.cb_wall_top_level.count() - 1)

        if self.cb_wall_base_level.count() > 0:
            self.warehouse.wall_base_level = self.cb_wall_base_level.currentData() or self.warehouse.wall_base_level
        if self.cb_wall_top_level.count() > 0:
            self.warehouse.wall_top_level = self.cb_wall_top_level.currentData() or self.warehouse.wall_top_level

        self.cb_wall_base_level.blockSignals(False)
        self.cb_wall_top_level.blockSignals(False)

    def _create_geom_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        badge_style = """
            QLabel {
                background-color: #F1F5F9;
                color: #0F172A;
                border: 1.5px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: bold;
            }
        """

        # 2. Ejes Verticales (Dirección X: 1, 2, 3...)
        gb_ejes_x = QGroupBox("Ejes Verticales (Dirección X: 1, 2, 3...)")
        fl_ejes_x = QFormLayout(gb_ejes_x)

        self.sp_grids_x = QSpinBox()
        self.sp_grids_x.setRange(2, 100)
        self.sp_grids_x.setValue(self.warehouse.num_bays_x + 1)
        self.sp_grids_x.setSingleStep(1)
        self.sp_grids_x.setToolTip("Número total de ejes verticales (X). Ej: 11 ejes = 10 bahías / crujías")
        self.sp_grids_x.valueChanged.connect(self._on_update)
        fl_ejes_x.addRow("Cantidad de Ejes:", self.sp_grids_x)

        self.sp_bay_x = QDoubleSpinBox()
        self.sp_bay_x.setRange(3.0, 50.0)
        self.sp_bay_x.setValue(self.warehouse.bay_spacing_x)
        self.sp_bay_x.setSingleStep(0.50)
        self.sp_bay_x.setDecimals(2)
        self.sp_bay_x.setSuffix(" m")
        self.sp_bay_x.valueChanged.connect(self._on_update)
        fl_ejes_x.addRow("Distancia entre Ejes:", self.sp_bay_x)

        self.lbl_result_x = QLabel()
        self.lbl_result_x.setStyleSheet(badge_style)
        init_bays_x = max(1, self.sp_grids_x.value() - 1)
        self.lbl_result_x.setText(f"<b>{init_bays_x * self.sp_bay_x.value():.2f} m</b>  ({init_bays_x} bahías × {self.sp_bay_x.value():.2f} m)")
        fl_ejes_x.addRow("Largo Resultante:", self.lbl_result_x)

        form_layout.addWidget(gb_ejes_x)

        # 3. Ejes Horizontales (Dirección Y: A, B, C...)
        gb_ejes_y = QGroupBox("Ejes Horizontales (Dirección Y: A, B, C...)")
        fl_ejes_y = QFormLayout(gb_ejes_y)

        self.sp_grids_y = QSpinBox()
        self.sp_grids_y.setRange(2, 50)
        self.sp_grids_y.setValue(self.warehouse.num_bays_y + 1)
        self.sp_grids_y.setSingleStep(1)
        self.sp_grids_y.setToolTip("Número total de ejes horizontales (Y). Ej: 5 ejes = 4 bahías / crujías")
        self.sp_grids_y.valueChanged.connect(self._on_update)
        fl_ejes_y.addRow("Cantidad de Ejes:", self.sp_grids_y)

        self.sp_bay_y = QDoubleSpinBox()
        self.sp_bay_y.setRange(3.0, 50.0)
        self.sp_bay_y.setValue(self.warehouse.bay_spacing_y)
        self.sp_bay_y.setSingleStep(0.50)
        self.sp_bay_y.setDecimals(2)
        self.sp_bay_y.setSuffix(" m")
        self.sp_bay_y.valueChanged.connect(self._on_update)
        fl_ejes_y.addRow("Distancia entre Ejes:", self.sp_bay_y)

        self.lbl_result_y = QLabel()
        self.lbl_result_y.setStyleSheet(badge_style)
        init_bays_y = max(1, self.sp_grids_y.value() - 1)
        self.lbl_result_y.setText(f"<b>{init_bays_y * self.sp_bay_y.value():.2f} m</b>  ({init_bays_y} bahías × {self.sp_bay_y.value():.2f} m)")
        fl_ejes_y.addRow("Ancho Resultante:", self.lbl_result_y)

        form_layout.addWidget(gb_ejes_y)

        # 4. Alturas y Niveles
        gb_alt = QGroupBox("Alturas & Cubierta")
        fl_alt = QFormLayout(gb_alt)

        # Altura Libre Alero y Pendiente se gestionan en Niveles y Cubierta respectivamente

        self.sp_parapet = QDoubleSpinBox()
        self.sp_parapet.setRange(0.0, 5.0)
        self.sp_parapet.setValue(self.warehouse.parapet_height)
        self.sp_parapet.setSingleStep(0.1)
        self.sp_parapet.valueChanged.connect(self._on_update)
        fl_alt.addRow("Altura Pretil (m):", self.sp_parapet)

        btn_go_levels = QPushButton("  Ver y Editar Niveles del Proyecto")
        btn_go_levels.setIcon(get_lucide_icon("layers", "#BFD1E5", 16))
        btn_go_levels.setIconSize(QSize(16, 16))
        btn_go_levels.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_go_levels.setStyleSheet("""
            QPushButton {
                background-color: #121E2C;
                color: #BFD1E5;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: bold;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #254467;
                border-color: #E65A28;
                color: #FFFFFF;
            }
        """)
        btn_go_levels.clicked.connect(lambda: self._switch_tab(1))
        fl_alt.addRow("", btn_go_levels)

        form_layout.addWidget(gb_alt)

        # 5. Editor Manual de Ejes (Ajuste Individual de Medidas y Crujías)
        gb_grid_editor = self._create_grid_editor_section()
        form_layout.addWidget(gb_grid_editor)

        form_layout.addStretch()

        return self._create_scroll_wrapper(content)


    # ==============================================================
    # EDITOR MANUAL DE EJES Y CRUJÍAS (AJUSTE INDIVIDUAL)
    # ==============================================================
    def _create_grid_editor_section(self):
        gb = QGroupBox("Editor Particular de Ejes")
        l = QVBoxLayout(gb)
        l.setContentsMargins(10, 14, 10, 10)
        l.setSpacing(10)

        lbl_desc = QLabel(
            "Ajuste interactivamente en la planta 2D la posición de cualquier eje particular mediante cotas temporales estilo Revit:"
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        l.addWidget(lbl_desc)

        # Botón principal para abrir editor en la vista 2D
        self.btn_edit_grids_2d = QPushButton("  Editar Ejes en Planta 2D")
        self.btn_edit_grids_2d.setIcon(get_lucide_icon("edit-3", "#FFFFFF", 16))
        self.btn_edit_grids_2d.setIconSize(QSize(16, 16))
        self.btn_edit_grids_2d.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_edit_grids_2d.setCheckable(True)
        self.btn_edit_grids_2d.setStyleSheet('''
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #FF6E38;
                border-color: #FFA07A;
            }
            QPushButton:checked {
                background-color: #0284C7;
                border-color: #38BDF8;
                color: #FFFFFF;
            }
        ''')
        self.btn_edit_grids_2d.clicked.connect(self._on_toggle_grid_editor_clicked)
        l.addWidget(self.btn_edit_grids_2d)

        # Botón secundario para restablecer a modulación equidistante
        self.btn_reset_grids = QPushButton("  Restablecer a Modulación Uniforme")
        self.btn_reset_grids.setIcon(get_lucide_icon("rotate-ccw", "#CBD5E1", 14))
        self.btn_reset_grids.setIconSize(QSize(14, 14))
        self.btn_reset_grids.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_grids.setToolTip("Restablecer todos los ejes a su modulación equidistante uniforme original")
        self.btn_reset_grids.setStyleSheet('''
            QPushButton {
                background-color: #121E2C;
                color: #CBD5E1;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: 500;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #254467;
                border-color: #E65A28;
                color: #FFFFFF;
            }
        ''')
        self.btn_reset_grids.clicked.connect(self._on_reset_grids_clicked)
        l.addWidget(self.btn_reset_grids)

        # Etiqueta de estado interactivo
        self.lbl_grid_editor_status = QLabel("ℹ️ Haga clic en 'Editar Ejes en Planta 2D' y seleccione cualquier eje para ajustar su cota.")
        self.lbl_grid_editor_status.setWordWrap(True)
        self.lbl_grid_editor_status.setStyleSheet('''
            QLabel {
                background-color: #101A26;
                color: #94A3B8;
                border: 1px dashed #254467;
                border-radius: 5px;
                padding: 6px 8px;
                font-size: 10.5px;
            }
        ''')
        l.addWidget(self.lbl_grid_editor_status)

        return gb

    def _on_toggle_grid_editor_clicked(self):
        self.start_grid_editing_requested.emit()

    def set_grid_editor_active(self, active: bool):
        """Actualiza el aspecto del botón de editor de ejes según su estado en el Viewport 2D"""
        if hasattr(self, 'btn_edit_grids_2d'):
            self.btn_edit_grids_2d.blockSignals(True)
            self.btn_edit_grids_2d.setChecked(active)
            if active:
                self.btn_edit_grids_2d.setText("  Finalizar Edición de Ejes")
                self.btn_edit_grids_2d.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
            else:
                self.btn_edit_grids_2d.setText("  Editar Ejes en Planta 2D")
                self.btn_edit_grids_2d.setIcon(get_lucide_icon("edit-3", "#FFFFFF", 16))
            self.btn_edit_grids_2d.blockSignals(False)

        if hasattr(self, 'lbl_grid_editor_status'):
            if active:
                self.lbl_grid_editor_status.setText("🟢 <b>MODO EDITOR ACTIVO:</b> En la Planta 2D dé clic sobre cualquier eje para ajustar su cota temporal.")
                self.lbl_grid_editor_status.setStyleSheet('''
                    QLabel {
                        background-color: #0c2338;
                        color: #38BDF8;
                        border: 1px solid #0284C7;
                        border-radius: 5px;
                        padding: 6px 8px;
                        font-size: 11px;
                        font-weight: 500;
                    }
                ''')
            else:
                self.lbl_grid_editor_status.setText("ℹ️ Haga clic en 'Editar Ejes en Planta 2D' y seleccione cualquier eje para ajustar su cota.")
                self.lbl_grid_editor_status.setStyleSheet('''
                    QLabel {
                        background-color: #101A26;
                        color: #94A3B8;
                        border: 1px dashed #254467;
                        border-radius: 5px;
                        padding: 6px 8px;
                        font-size: 10.5px;
                    }
                ''')

    def _refresh_grid_editor_table(self):
        """No-op de compatibilidad: el editor de ejes ahora es interactivo en Planta 2D"""
        pass

    def _on_reset_grids_clicked(self):
        if not self.warehouse:
            return
        self.warehouse.reset_grids()
        self._sync_grid_results_labels()
        self.set_grid_editor_active(False)
        self.reset_grids_requested.emit()
        self._on_update()

    def _on_grid_bay_changed(self, bay_idx: int, new_val: float):
        if not self.warehouse or getattr(self, '_updating_grid_table', False) or getattr(self, '_is_loading', False):
            return
        is_x = self.rb_grid_edit_x.isChecked()
        orientation = "X" if is_x else "Y"
        shift = self.chk_shift_grids.isChecked()
        self.warehouse.set_bay_spacing(orientation, bay_idx, new_val, shift_subsequent=shift)
        self._refresh_grid_editor_table()
        self._sync_grid_results_labels()
        self._on_update()

    def _on_reset_grids_clicked(self):
        if not self.warehouse or getattr(self, '_updating_grid_table', False) or getattr(self, '_is_loading', False):
            return
        is_x = self.rb_grid_edit_x.isChecked()
        orientation = "X" if is_x else "Y"
        self.warehouse.reset_grids(orientation)
        self._refresh_grid_editor_table()
        self._sync_grid_results_labels()
        self._on_update()

    def _sync_grid_results_labels(self):
        if not self.warehouse:
            return
        grids = self.warehouse.calculate_grids()
        gx = grids.get("Grids_X", [])
        gy = grids.get("Grids_Y", [])
        if gx and hasattr(self, 'lbl_result_x'):
            w_tot = gx[-1].coordinate - gx[0].coordinate
            self.lbl_result_x.setText(f"<b>{w_tot:.2f} m</b>  ({len(gx)-1} bahías)")
        if gy and hasattr(self, 'lbl_result_y'):
            l_tot = gy[-1].coordinate - gy[0].coordinate
            self.lbl_result_y.setText(f"<b>{l_tot:.2f} m</b>  ({len(gy)-1} bahías)")

    def _create_levels_page(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 1. Card de Encabezado y Acciones
        hdr_frame = QFrame()
        self.levels_hdr_frame = hdr_frame
        hdr_frame.setStyleSheet("""
            QFrame {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 4px;
            }
        """)
        hdr_layout = QVBoxLayout(hdr_frame)
        hdr_layout.setContentsMargins(10, 10, 10, 10)
        hdr_layout.setSpacing(8)

        title_lbl = QLabel("NIVELES DEL PROYECTO (REVIT TEMPLATE)")
        title_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #E65A28;")
        hdr_layout.addWidget(title_lbl)

        sub_lbl = QLabel("Extrae, sincroniza y ajusta las cotas de nivel del proyecto. Al editar valores o agregar niveles intermedios, se actualizan las elevaciones 2D, el 3D y el archivo de Revit.")
        sub_lbl.setStyleSheet("font-size: 10px; color: #BFD1E5;")
        sub_lbl.setWordWrap(True)
        hdr_layout.addWidget(sub_lbl)

        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(6)

        btn_sync = QPushButton("  Sincronizar de Plantilla / Revit")
        btn_sync.setIcon(get_lucide_icon("refresh-cw", "#FFFFFF", 16))
        btn_sync.setIconSize(QSize(16, 16))
        btn_sync.setToolTip("Carga los niveles extraídos del template abierto en Revit (hmo_template_catalog.json)")
        btn_sync.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_sync.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #ffffff;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3F6183;
                border-color: #E65A28;
            }
        """)
        btn_sync.clicked.connect(self._sync_levels_from_catalog)
        btn_layout.addWidget(btn_sync)

        btn_row2 = QHBoxLayout()
        btn_row2.setSpacing(6)

        btn_add = QPushButton("  Agregar Nivel")
        btn_add.setIcon(get_lucide_icon("plus", "#FFFFFF", 16))
        btn_add.setIconSize(QSize(16, 16))
        btn_add.setToolTip("Agrega un nuevo nivel intermedio (e.g. Mezzanine, Tapanco)")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet("""
            QPushButton {
                background-color: #3F6183;
                color: #ffffff;
                border: 1px solid #6990AB;
                border-radius: 5px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6990AB;
                border-color: #E65A28;
            }
        """)
        btn_add.clicked.connect(self._add_level_row)
        btn_row2.addWidget(btn_add)

        btn_reset = QPushButton("  Recalcular Automático")
        btn_reset.setIcon(get_lucide_icon("rotate-cw", "#BFD1E5", 16))
        btn_reset.setIconSize(QSize(16, 16))
        btn_reset.setToolTip("Restaura los niveles calculados automáticamente a partir de altura libre y pendiente")
        btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #BFD1E5;
                border: 1px solid #254467;
                border-radius: 5px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #254467;
            }
        """)
        btn_reset.clicked.connect(self._reset_levels_auto)
        btn_row2.addWidget(btn_reset)

        btn_layout.addLayout(btn_row2)
        hdr_layout.addLayout(btn_layout)
        layout.addWidget(hdr_frame)

        # 2. Resumen KPI de Cotas Principales (Grid 2x2)
        kpi_frame = QFrame()
        self.levels_kpi_frame = kpi_frame
        kpi_frame.setStyleSheet("""
            QFrame {
                background-color: #101A26;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 2px;
            }
        """)
        from PyQt6.QtWidgets import QGridLayout
        kpi_grid = QGridLayout(kpi_frame)
        kpi_grid.setContentsMargins(8, 6, 8, 6)
        kpi_grid.setHorizontalSpacing(10)
        kpi_grid.setVerticalSpacing(4)

        self.lbl_kpi_npt = QLabel("NPT: 0.00 m")
        self.lbl_kpi_npt.setStyleSheet("color: #BFD1E5; font-size: 11px; font-weight: bold;")
        kpi_grid.addWidget(self.lbl_kpi_npt, 0, 0)

        self.lbl_kpi_eaves = QLabel("Alero: 10.00 m")
        self.lbl_kpi_eaves.setStyleSheet("color: #E65A28; font-size: 11px; font-weight: bold;")
        kpi_grid.addWidget(self.lbl_kpi_eaves, 0, 1)

        self.lbl_kpi_ridge = QLabel("Cumbrera: 10.90 m")
        self.lbl_kpi_ridge.setStyleSheet("color: #6990AB; font-size: 11px; font-weight: bold;")
        kpi_grid.addWidget(self.lbl_kpi_ridge, 1, 0)

        self.lbl_kpi_parapet = QLabel("Pretil: 11.20 m")
        self.lbl_kpi_parapet.setStyleSheet("color: #3F6183; font-size: 11px; font-weight: bold;")
        kpi_grid.addWidget(self.lbl_kpi_parapet, 1, 1)

        layout.addWidget(kpi_frame)

        # 3. Tabla de Niveles
        self.tbl_levels = QTableWidget()
        self.tbl_levels.setColumnCount(5)
        self.tbl_levels.setHorizontalHeaderLabels(["#", "Nombre del Nivel", "Elevación (m)", "Corta Muro", "Acc."])
        self.tbl_levels.verticalHeader().setVisible(False)
        self.tbl_levels.setCornerButtonEnabled(False)
        self.tbl_levels.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tbl_levels.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tbl_levels.setStyleSheet("""
            QTableWidget {
                background-color: #121E2C;
                border: 1px solid #254467;
                border-radius: 6px;
                color: #FFFFFF;
                gridline-color: #254467;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #18283A;
                color: #BFD1E5;
                font-weight: bold;
                padding: 5px;
                border: 1px solid #254467;
                font-size: 11px;
            }
            QTableWidget::item {
                padding: 2px;
            }
        """)

        header = self.tbl_levels.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_levels.setColumnWidth(0, 28)
        self.tbl_levels.setColumnWidth(2, 85)
        self.tbl_levels.setColumnWidth(3, 80)
        self.tbl_levels.setColumnWidth(4, 30)

        is_precast = "precast" in self.warehouse.wall_system.lower()
        self.tbl_levels.setColumnHidden(3, not is_precast)

        layout.addWidget(self.tbl_levels, stretch=1)
        self._populate_levels_table()

        return self._create_scroll_wrapper(content)

    def _populate_levels_table(self):
        if not hasattr(self, 'tbl_levels'):
            return

        self.tbl_levels.blockSignals(True)
        self.tbl_levels.clearContents()
        levels = self.warehouse.calculate_levels()
        self.tbl_levels.setRowCount(len(levels))

        for row, lvl in enumerate(levels):
            # 0. Índice con QLabel
            lbl_idx = QLabel(f"{row+1:02d}")
            lbl_idx.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_idx.setStyleSheet("color: #6990AB; font-size: 11px; font-weight: bold; background: transparent;")
            self.tbl_levels.setCellWidget(row, 0, lbl_idx)

            # 1. Nombre editable
            txt_name = QLineEdit(lvl.name)
            txt_name.setStyleSheet("""
                QLineEdit {
                    background-color: #101A26;
                    color: #FFFFFF;
                    border: 1px solid #3F6183;
                    border-radius: 4px;
                    padding: 3px 6px;
                    font-size: 11px;
                    font-weight: 500;
                }
                QLineEdit:focus {
                    border: 1px solid #E65A28;
                }
            """)
            txt_name.textChanged.connect(lambda text, r=row: self._on_level_name_changed(r, text))
            self.tbl_levels.setCellWidget(row, 1, txt_name)

            # 2. Elevación editable con SpinBox
            sp_elev = QDoubleSpinBox()
            sp_elev.setRange(-100.0, 100.0)
            sp_elev.setDecimals(2)
            sp_elev.setSingleStep(0.10)
            sp_elev.setSuffix(" m")
            sp_elev.setValue(lvl.elevation)
            sp_elev.setStyleSheet("""
                QDoubleSpinBox {
                    background-color: #101A26;
                    color: #BFD1E5;
                    border: 1px solid #3F6183;
                    border-radius: 4px;
                    padding: 2px 4px;
                    font-size: 11px;
                    font-weight: bold;
                }
                QDoubleSpinBox:focus {
                    border: 1px solid #E65A28;
                }
            """)
            sp_elev.valueChanged.connect(lambda val, r=row: self._on_level_elevation_changed(r, val))
            self.tbl_levels.setCellWidget(row, 2, sp_elev)

            # 3. Casilla Corta Muro (Precast: corte horizontal + junta)
            chk_container = QWidget()
            chk_container.setStyleSheet("background: transparent;")
            chk_layout = QHBoxLayout(chk_container)
            chk_layout.setContentsMargins(0, 0, 0, 0)
            chk_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk_split = QCheckBox()
            chk_split.setCursor(Qt.CursorShape.PointingHandCursor)
            chk_split.setToolTip("Si está activa, este nivel corta horizontalmente el muro y coloca una junta horizontal (Precast).")
            chk_split.setChecked(bool(getattr(lvl, 'splits_wall', False)))
            chk_split.setStyleSheet("""
                QCheckBox {
                    background: transparent;
                }
                QCheckBox::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 3px;
                    border: 1px solid #3F6183;
                    background-color: #101A26;
                }
                QCheckBox::indicator:hover {
                    border-color: #E65A28;
                }
                QCheckBox::indicator:checked {
                    background-color: #E65A28;
                    border-color: #E65A28;
                }
            """)
            chk_split.stateChanged.connect(lambda state, r=row: self._on_level_split_changed(r, state == 2 or state == Qt.CheckState.Checked.value))
            chk_layout.addWidget(chk_split)
            self.tbl_levels.setCellWidget(row, 3, chk_container)

            # 4. Botón Eliminar
            btn_del = QPushButton()
            btn_del.setIcon(get_lucide_icon("trash-2", "#f87171", 16))
            btn_del.setIconSize(QSize(16, 16))
            btn_del.setToolTip("Eliminar este nivel")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setStyleSheet("""
                QPushButton {
                    background-color: #3b1d24;
                    color: #f87171;
                    border: 1px solid #ef4444;
                    border-radius: 4px;
                    font-size: 11px;
                    padding: 2px 0px;
                }
                QPushButton:hover {
                    background-color: #ef4444;
                    color: #ffffff;
                }
            """)
            btn_del.clicked.connect(lambda checked, r=row: self._on_delete_level(r))
            self.tbl_levels.setCellWidget(row, 4, btn_del)

        is_precast = "precast" in self.warehouse.wall_system.lower()
        self.tbl_levels.setColumnHidden(3, not is_precast)

        self.tbl_levels.blockSignals(False)
        self._update_level_kpi_badges()
        self._populate_wall_levels_combos()

    def _update_level_kpi_badges(self):
        if not hasattr(self, 'lbl_kpi_npt'):
            return
        levels = self.warehouse.calculate_levels()
        for lvl in levels:
            upper_n = lvl.name.upper()
            if "NPT" in upper_n or "PISO TERMINADO" in upper_n:
                self.lbl_kpi_npt.setText(f"NPT: {lvl.elevation:+.2f} m")
            elif "ALTURA LIBRE" in upper_n:
                self.lbl_kpi_eaves.setText(f"Alt. Libre: {lvl.elevation:+.2f} m")
            elif "ALERO" in upper_n or "EAVES" in upper_n:
                self.lbl_kpi_eaves.setText(f"Alero: {lvl.elevation:+.2f} m")
            elif "NSC" in upper_n or "CUMBRERA" in upper_n or "ROOF" in upper_n:
                self.lbl_kpi_ridge.setText(f"NSC Cubierta: {lvl.elevation:+.2f} m")
            elif "NSM" in upper_n or "PRETIL" in upper_n or "SUPERIOR MURO" in upper_n or "PARAPET" in upper_n:
                self.lbl_kpi_parapet.setText(f"Pretil: {lvl.elevation:+.2f} m")

    def _on_level_name_changed(self, row, text):
        sp_elev = self.tbl_levels.cellWidget(row, 2)
        elev = sp_elev.value() if sp_elev else 0.0
        curr_split = False
        if self.warehouse.custom_levels and 0 <= row < len(self.warehouse.custom_levels):
            curr_split = self.warehouse.custom_levels[row].splits_wall
        self.warehouse.set_custom_level(row, text, elev, curr_split)
        self._update_level_kpi_badges()
        self._populate_wall_levels_combos()
        if hasattr(self, 'tbl_grids') and not getattr(self, '_updating_grid_table', False):
            self._refresh_grid_editor_table()
        self.params_changed.emit()

    def _on_level_elevation_changed(self, row, val):
        txt_name = self.tbl_levels.cellWidget(row, 1)
        name = txt_name.text() if txt_name else f"NIVEL {row+1}"
        curr_split = False
        if self.warehouse.custom_levels and 0 <= row < len(self.warehouse.custom_levels):
            curr_split = self.warehouse.custom_levels[row].splits_wall
        self.warehouse.set_custom_level(row, name, val, curr_split)
        self._update_level_kpi_badges()
        self._populate_wall_levels_combos()
        self.params_changed.emit()

    def _on_level_split_changed(self, row, is_checked):
        levels = self.warehouse.calculate_levels()
        if 0 <= row < len(levels):
            lvl = levels[row]
            self.warehouse.set_custom_level(row, lvl.name, lvl.elevation, splits_wall=bool(is_checked))
        self.params_changed.emit()

    def _on_delete_level(self, row):
        self.warehouse.remove_custom_level(row)
        self._populate_levels_table()
        self.params_changed.emit()

    def _add_level_row(self):
        current_levels = self.warehouse.calculate_levels()
        if current_levels:
            next_elev = round(current_levels[-1].elevation + 1.0, 2)
        else:
            next_elev = 5.0
        self.warehouse.add_custom_level(f"NIVEL INTERMEDIO {len(current_levels)+1:02d}", next_elev)
        self._populate_levels_table()
        self.params_changed.emit()

    def _sync_levels_from_catalog(self):
        self.catalog.load_catalog()
        cat_lvls = self.catalog.get_levels()
        self.warehouse.load_levels_from_catalog(cat_lvls)
        self._populate_levels_table()
        self.params_changed.emit()

    def _reset_levels_auto(self):
        self.warehouse.reset_levels_to_auto()
        self._populate_levels_table()
        self.params_changed.emit()

    def _create_structure_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)
        form_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Columnas
        gb_cols = QGroupBox("Columnas (Template HMO)")
        gb_cols.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        fl_cols = QFormLayout(gb_cols)
        fl_cols.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_cols.setVerticalSpacing(8)

        self.cb_prim_col = self._setup_full_width_combo(QComboBox())
        self.cb_prim_col.addItems(self.catalog.get_list("PrimaryColumnTypes"))
        if self.warehouse.selected_primary_col in self.catalog.get_list("PrimaryColumnTypes"):
            self.cb_prim_col.setCurrentText(self.warehouse.selected_primary_col)
        self.cb_prim_col.currentTextChanged.connect(self._on_update)
        fl_cols.addRow("Columna Principal:", self.cb_prim_col)

        # Columna Secundaria (Exclusiva para Precast)
        self.w_sec_col = QWidget()
        self.w_sec_col.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        w_sec_l = QHBoxLayout(self.w_sec_col)
        w_sec_l.setContentsMargins(0, 0, 0, 0)
        self.cb_sec_col = self._setup_full_width_combo(QComboBox())
        self.cb_sec_col.addItems(self.catalog.get_list("SecundaryColumnTypes"))
        if self.warehouse.selected_secundary_col in self.catalog.get_list("SecundaryColumnTypes"):
            self.cb_sec_col.setCurrentText(self.warehouse.selected_secundary_col)
        self.cb_sec_col.currentTextChanged.connect(self._on_update)
        w_sec_l.addWidget(self.cb_sec_col)

        self.lbl_sec_col_label = QLabel("Columna Secundaria:")
        fl_cols.addRow(self.lbl_sec_col_label, self.w_sec_col)

        # Nota para Tilt up
        self.lbl_tu_struct_note = QLabel("ℹ En sistema Tilt up los muros perimetrales son portantes (no existe columna secundaria).")
        self.lbl_tu_struct_note.setStyleSheet("color: #38bdf8; font-size: 11px; font-style: italic; padding: 4px;")
        self.lbl_tu_struct_note.setWordWrap(True)
        fl_cols.addRow(self.lbl_tu_struct_note)

        is_tu = "tilt" in self.warehouse.wall_system.lower()
        self.w_sec_col.setVisible(not is_tu)
        self.lbl_sec_col_label.setVisible(not is_tu)
        self.lbl_tu_struct_note.setVisible(is_tu)

        form_layout.addWidget(gb_cols)

        # 2. Marco Principal (Transversal) y Estructura Secundaria
        gb_framing = QGroupBox("Estructura de Cubierta (Marcos y Viguetas)")
        gb_framing.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        fl_framing = QFormLayout(gb_framing)
        fl_framing.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_framing.setVerticalSpacing(8)

        # Sistema Estructural de Cubierta
        self.cb_roof_system = self._setup_full_width_combo(QComboBox())
        self.cb_roof_system.addItems([
            "Armaduras + Joist",
            "Armaduras + Polín C"
        ])
        cur_sys = getattr(self.warehouse, 'roof_structural_system', "Armaduras + Joist")
        self.cb_roof_system.setCurrentText(cur_sys)
        self.cb_roof_system.currentTextChanged.connect(self._on_roof_system_changed)
        fl_framing.addRow("Sistema Estructural:", self.cb_roof_system)

        # Marco Principal (Armadura / Viga IPR)
        self.lbl_main_beam = QLabel("Armadura Principal:" if "Armadura" in cur_sys else "Viga IPR Principal:")
        self.cb_main_beam = self._setup_full_width_combo(QComboBox())
        self._populate_main_beam_combo()
        self.cb_main_beam.currentTextChanged.connect(self._on_update)
        fl_framing.addRow(self.lbl_main_beam, self.cb_main_beam)
        self.cb_truss = self.cb_main_beam  # Compatibilidad

        # Peralte Marco Principal
        self.sp_main_depth = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_main_depth.setRange(0.30, 3.50)
        self.sp_main_depth.setSingleStep(0.05)
        self.sp_main_depth.setDecimals(2)
        self.sp_main_depth.setSuffix(" m")
        self.sp_main_depth.setValue(getattr(self.warehouse, 'main_beam_depth', 1.20))
        self.sp_main_depth.valueChanged.connect(self._on_update)
        fl_framing.addRow("Peralte Marco Principal:", self.sp_main_depth)

        form_layout.addWidget(gb_framing)
        form_layout.addStretch()

        return self._create_scroll_wrapper(content)

    def _create_firmes_page(self):
        """Pestaña Firmes: modelado y configuración de múltiples firmes y losas de piso."""
        content = QWidget()
        content.setMinimumWidth(0)
        form_layout = QVBoxLayout(content)
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(8, 8, 8, 8)

        # 0. Header con Icono y Descripción
        header_card = QWidget()
        header_card.setMinimumWidth(0)
        header_card.setStyleSheet("""
            QWidget {
                background-color: #101A26;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(10, 8, 10, 8)
        h_layout.setSpacing(8)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(24, 24)
        icon_lbl.setPixmap(get_lucide_icon("layout-grid", "#E65A28", 20).pixmap(20, 20))
        h_layout.addWidget(icon_lbl)
        
        v_title = QVBoxLayout()
        v_title.setSpacing(2)
        lbl_title = QLabel("Firmes y Losas de Concreto")
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF; border: none;")
        lbl_sub = QLabel("Modelado de múltiples firmes con espesores y trazado independiente")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 10.5px; color: #89A4C7; border: none;")
        v_title.addWidget(lbl_title)
        v_title.addWidget(lbl_sub)
        h_layout.addLayout(v_title, stretch=1)
        form_layout.addWidget(header_card)

        # 0.b Firme de la Nave Principal
        gb_nave_firme = QGroupBox("🏢 Firme de la Nave")
        gb_nave_firme.setMinimumWidth(0)
        fl_nave_firme = QFormLayout(gb_nave_firme)
        fl_nave_firme.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_nave_firme.setVerticalSpacing(6)

        self.sp_nave_firme_thickness = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_nave_firme_thickness.setRange(0.05, 1.50)
        self.sp_nave_firme_thickness.setSingleStep(0.01)
        self.sp_nave_firme_thickness.setDecimals(2)
        self.sp_nave_firme_thickness.setSuffix(" m")
        self.sp_nave_firme_thickness.setValue(getattr(self.warehouse, 'firme_thickness', 0.15))
        self.sp_nave_firme_thickness.valueChanged.connect(self._on_nave_firme_thickness_changed)
        fl_nave_firme.addRow("Espesor del Firme de la Nave:", self.sp_nave_firme_thickness)

        lbl_nave_note = QLabel("ℹ️ El Tipo de Firme de la Nave se define en Configuración del Proyecto ⚙️")
        lbl_nave_note.setWordWrap(True)
        lbl_nave_note.setStyleSheet("font-size: 10px; color: #89A4C7; font-style: italic;")
        fl_nave_firme.addRow(lbl_nave_note)
        form_layout.addWidget(gb_nave_firme)

        # 1. Firmes Modelados Independientes By Sketch
        gb_firmes_list = QGroupBox("📐 Firmes Independientes (By Sketch)")
        gb_firmes_list.setMinimumWidth(0)
        vb_flist = QVBoxLayout(gb_firmes_list)
        vb_flist.setContentsMargins(6, 12, 6, 6)
        vb_flist.setSpacing(4)

        self.tbl_firmes = QTableWidget()
        self.tbl_firmes.setMinimumWidth(0)
        self.tbl_firmes.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.tbl_firmes.setColumnCount(5)
        self.tbl_firmes.setHorizontalHeaderLabels(["Nombre", "Tipo", "Esp.", "Área", "Vol."])
        self.tbl_firmes.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tbl_firmes.setWordWrap(False)
        self.tbl_firmes.setTextElideMode(Qt.TextElideMode.ElideRight)
        hdr_f = self.tbl_firmes.horizontalHeader()
        hdr_f.setMinimumSectionSize(20)
        hdr_f.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr_f.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr_f.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        hdr_f.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        hdr_f.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_firmes.setColumnWidth(2, 34)
        self.tbl_firmes.setColumnWidth(3, 44)
        self.tbl_firmes.setColumnWidth(4, 40)
        self.tbl_firmes.verticalHeader().setVisible(False)
        self.tbl_firmes.verticalHeader().setDefaultSectionSize(26)
        self.tbl_firmes.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_firmes.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl_firmes.setMaximumHeight(125)
        self.tbl_firmes.setMinimumHeight(88)
        self.tbl_firmes.setStyleSheet("""
            QTableWidget {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 6px;
                font-size: 10px;
            }
            QTableWidget::item {
                padding: 2px 3px;
            }
            QHeaderView::section {
                background-color: #18283A;
                color: #89A4C7;
                font-weight: bold;
                font-size: 9.5px;
                border: 1px solid #254467;
                padding: 2px 2px;
            }
            QTableWidget::item:selected {
                background-color: #1E3A5F;
                color: #38BDF8;
                font-weight: bold;
            }
        """)
        self.tbl_firmes.itemSelectionChanged.connect(self._on_firme_table_selection_changed)
        vb_flist.addWidget(self.tbl_firmes)

        # Botones de gestión de firmes
        h_firme_btns = QHBoxLayout()
        h_firme_btns.setSpacing(3)
        h_firme_btns.setContentsMargins(0, 0, 0, 0)

        btn_add_firme = QPushButton("➕ Agregar")
        btn_add_firme.setToolTip("Agregar un nuevo firme independiente")
        btn_add_firme.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        btn_add_firme.setStyleSheet("""
            QPushButton {
                background-color: #1E3A5F;
                border: 1px solid #38BDF8;
                border-radius: 4px;
                color: #FFFFFF;
                font-weight: bold;
                padding: 5px 4px;
                font-size: 9.5px;
            }
            QPushButton:hover { background-color: #2563EB; }
        """)
        btn_add_firme.clicked.connect(self._on_add_new_firme)
        h_firme_btns.addWidget(btn_add_firme)

        btn_nave_firme = QPushButton("🔄 A Nave")
        btn_nave_firme.setToolTip("Ajusta el perímetro del firme seleccionado al contorno interior de la nave")
        btn_nave_firme.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        btn_nave_firme.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 4px;
                color: #93C5FD;
                padding: 5px 4px;
                font-size: 9.5px;
            }
            QPushButton:hover { background-color: #254467; color: #FFFFFF; }
        """)
        btn_nave_firme.clicked.connect(self._on_reset_firme_to_nave)
        h_firme_btns.addWidget(btn_nave_firme)

        btn_del_firme = QPushButton("🗑️ Eliminar")
        btn_del_firme.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        btn_del_firme.setStyleSheet("""
            QPushButton {
                background-color: #2A1719;
                border: 1px solid #7F1D1D;
                border-radius: 4px;
                color: #F87171;
                font-weight: bold;
                padding: 5px 4px;
                font-size: 9.5px;
            }
            QPushButton:hover { background-color: #7F1D1D; color: #FFFFFF; }
        """)
        btn_del_firme.clicked.connect(self._on_delete_selected_firme)
        h_firme_btns.addWidget(btn_del_firme)

        vb_flist.addLayout(h_firme_btns)
        form_layout.addWidget(gb_firmes_list)

        # 2. Propiedades del Firme Seleccionado
        gb_props = QGroupBox("Propiedades del Firme Seleccionado")
        gb_props.setMinimumWidth(0)
        fl_props = QFormLayout(gb_props)
        fl_props.setContentsMargins(6, 12, 6, 6)
        fl_props.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_props.setVerticalSpacing(4)

        self.txt_firme_name = QLineEdit()
        self.txt_firme_name.setMinimumWidth(0)
        self.txt_firme_name.setPlaceholderText("Nombre del firme (e.g. Firme Nave, Andenes...)")
        self.txt_firme_name.setStyleSheet("""
            QLineEdit {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 11px;
            }
            QLineEdit:focus { border-color: #38BDF8; }
        """)
        self.txt_firme_name.textChanged.connect(self._on_firme_name_changed)
        fl_props.addRow("Nombre del Firme:", self.txt_firme_name)

        self.cb_floor = self._setup_full_width_combo(QComboBox())
        self.cb_floor.setMinimumWidth(0)
        self.cb_floor.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cb_floor.setMinimumContentsLength(8)
        floor_types = self.catalog.get_list("FloorTypes") if self.catalog else []
        self.cb_floor.addItems(floor_types)
        if getattr(self.warehouse, 'selected_floor_type', '') in floor_types:
            self.cb_floor.setCurrentText(self.warehouse.selected_floor_type)
        elif 'Floor: HMO_CONCRETE PAVEMENT_6"' in floor_types:
            self.cb_floor.setCurrentText('Floor: HMO_CONCRETE PAVEMENT_6"')
        elif floor_types:
            self.cb_floor.setCurrentIndex(0)
        self.cb_floor.currentTextChanged.connect(self._on_firme_floor_type_changed)
        fl_props.addRow("Tipo de Losa de Piso:", self.cb_floor)

        self.sp_firme_thickness = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_firme_thickness.setMinimumWidth(0)
        self.sp_firme_thickness.setRange(0.05, 1.50)
        self.sp_firme_thickness.setSingleStep(0.01)
        self.sp_firme_thickness.setDecimals(2)
        self.sp_firme_thickness.setSuffix(" m")
        self.sp_firme_thickness.setValue(getattr(self.warehouse, 'firme_thickness', 0.15))
        self.sp_firme_thickness.valueChanged.connect(self._on_firme_thickness_spin_changed)
        fl_props.addRow("Espesor del Firme:", self.sp_firme_thickness)

        self.sp_firme_elevation = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_firme_elevation.setMinimumWidth(0)
        self.sp_firme_elevation.setRange(-5.00, 10.00)
        self.sp_firme_elevation.setSingleStep(0.05)
        self.sp_firme_elevation.setDecimals(2)
        self.sp_firme_elevation.setSuffix(" m")
        self.sp_firme_elevation.setValue(0.0)
        self.sp_firme_elevation.valueChanged.connect(self._on_firme_elevation_changed)
        fl_props.addRow("Elevación Z (NPT):", self.sp_firme_elevation)

        form_layout.addWidget(gb_props)

        # 3. Módulo de Trazado Manual (By Sketch)
        gb_sketch = QGroupBox("Trazado Manual del Firme (By Sketch)")
        gb_sketch.setMinimumWidth(0)
        vb_sketch = QVBoxLayout(gb_sketch)
        vb_sketch.setContentsMargins(6, 12, 6, 6)
        vb_sketch.setSpacing(6)

        lbl_sketch_hint = QLabel("💡 Selecciona un firme arriba y traza su perímetro directamente en la Planta 2D (con líneas magenta estilo Revit). Cada firme puede tener su propia forma y medidas.")
        lbl_sketch_hint.setWordWrap(True)
        lbl_sketch_hint.setMinimumWidth(0)
        lbl_sketch_hint.setStyleSheet("""
            background-color: rgba(217, 70, 239, 0.10);
            border: 1px solid rgba(217, 70, 239, 0.35);
            border-radius: 6px;
            color: #F0ABFC;
            font-size: 10.5px;
            padding: 6px;
        """)
        vb_sketch.addWidget(lbl_sketch_hint)

        # Paleta de Herramientas de Boceto estilo Revit Draw Panel (Línea libre, Rectángulo, Círculo, Polígono, Arco, Pick Walls)
        lbl_palette = QLabel("📐 Opciones de Líneas By Sketch:")
        lbl_palette.setStyleSheet("font-size: 11px; font-weight: bold; color: #E2E8F0;")
        vb_sketch.addWidget(lbl_palette)

        grid_tools = QGridLayout()
        grid_tools.setSpacing(3)
        grid_tools.setContentsMargins(0, 0, 0, 0)

        btn_tool_style = """
            QPushButton {
                background-color: #162436;
                border: 1px solid #2A4365;
                border-radius: 5px;
                color: #FFFFFF;
                font-weight: 600;
                padding: 5px 2px;
                font-size: 9.5px;
            }
            QPushButton:hover {
                background-color: #1E3A5F;
                border-color: #D946EF;
                color: #F0ABFC;
            }
            QPushButton:pressed {
                background-color: #D946EF;
                color: #FFFFFF;
            }
        """

        self.btn_firme_polyline = QPushButton("📏 Línea")
        self.btn_firme_polyline.setToolTip("Trazo punto por punto con líneas libres en cualquier ángulo (sin restricción ortogonal)")
        self.btn_firme_polyline.setStyleSheet(btn_tool_style)
        self.btn_firme_polyline.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("polyline"))
        grid_tools.addWidget(self.btn_firme_polyline, 0, 0)

        self.btn_firme_rect = QPushButton("🔲 Rect.")
        self.btn_firme_rect.setToolTip("Trazo por dos esquinas opuestas")
        self.btn_firme_rect.setStyleSheet(btn_tool_style)
        self.btn_firme_rect.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("rectangle"))
        grid_tools.addWidget(self.btn_firme_rect, 0, 1)

        self.btn_firme_circle = QPushButton("⭕ Círculo")
        self.btn_firme_circle.setToolTip("Trazo de losa circular por centro y radio")
        self.btn_firme_circle.setStyleSheet(btn_tool_style)
        self.btn_firme_circle.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("circle"))
        grid_tools.addWidget(self.btn_firme_circle, 1, 0)

        self.btn_firme_polygon = QPushButton("⬡ Polígono")
        self.btn_firme_polygon.setToolTip("Trazo de polígono regular circunscrito")
        self.btn_firme_polygon.setStyleSheet(btn_tool_style)
        self.btn_firme_polygon.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("polygon"))
        grid_tools.addWidget(self.btn_firme_polygon, 1, 1)

        self.btn_firme_arc = QPushButton("⌒ Arco 3 Pts")
        self.btn_firme_arc.setToolTip("Trazo por inicio, fin y curvatura")
        self.btn_firme_arc.setStyleSheet(btn_tool_style)
        self.btn_firme_arc.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("arc"))
        grid_tools.addWidget(self.btn_firme_arc, 2, 0)

        self.btn_firme_pick = QPushButton("🧱 Pick Walls")
        self.btn_firme_pick.setToolTip("Seleccionar contorno de muros interiores de la nave")
        self.btn_firme_pick.setStyleSheet(btn_tool_style)
        self.btn_firme_pick.clicked.connect(lambda: self.start_firme_draw_mode_requested.emit("pick_walls"))
        grid_tools.addWidget(self.btn_firme_pick, 2, 1)

        vb_sketch.addLayout(grid_tools)

        # Acciones de control de trazo
        h_sketch_actions = QHBoxLayout()
        h_sketch_actions.setSpacing(4)
        h_sketch_actions.setContentsMargins(0, 0, 0, 0)

        self.btn_firme_undo = QPushButton("↩️ Deshacer")
        self.btn_firme_undo.setToolTip("Deshacer último vértice del boceto de firme (Ctrl+Z)")
        self.btn_firme_undo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_firme_undo.setStyleSheet("""
            QPushButton {
                background-color: #101A26;
                border: 1px solid #334155;
                border-radius: 5px;
                color: #CBD5E1;
                padding: 5px 6px;
                font-size: 10px;
            }
            QPushButton:hover { background-color: #1E293B; }
        """)
        self.btn_firme_undo.clicked.connect(self.undo_firme_point_requested.emit)
        h_sketch_actions.addWidget(self.btn_firme_undo)

        self.btn_firme_clear = QPushButton("🗑️ Limpiar")
        self.btn_firme_clear.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_firme_clear.setStyleSheet("""
            QPushButton {
                background-color: #101A26;
                border: 1px solid #334155;
                border-radius: 5px;
                color: #CBD5E1;
                padding: 5px 6px;
                font-size: 10px;
            }
            QPushButton:hover { background-color: #1E293B; }
        """)
        self.btn_firme_clear.clicked.connect(self.clear_firme_tracing_requested.emit)
        h_sketch_actions.addWidget(self.btn_firme_clear)

        vb_sketch.addLayout(h_sketch_actions)

        self.btn_firme_apply = QPushButton("✅ Finalizar / Asignar Firme")
        self.btn_firme_apply.setToolTip("Finalizar trazado por boceto y asignarlo al firme seleccionado")
        self.btn_firme_apply.setStyleSheet("""
            QPushButton {
                background-color: #C026D3;
                border: 1px solid #E879F9;
                border-radius: 6px;
                color: #FFFFFF;
                font-weight: bold;
                padding: 7px 8px;
                font-size: 11px;
            }
            QPushButton:hover { background-color: #D946EF; }
            QPushButton:pressed { background-color: #A21CAF; }
        """)
        self.btn_firme_apply.clicked.connect(self.apply_firme_sketch_requested.emit)
        vb_sketch.addWidget(self.btn_firme_apply)
        vb_sketch.addWidget(self.btn_firme_apply)

        # 4. Card de Métricas y Estado del Firme
        card_firme_metrics = QWidget()
        card_firme_metrics.setStyleSheet("""
            QWidget {
                background-color: #0c1520;
                border: 1px solid #1E293B;
                border-radius: 6px;
            }
            QLabel {
                font-size: 11px;
                background-color: transparent;
            }
        """)
        vb_metrics = QVBoxLayout(card_firme_metrics)
        vb_metrics.setContentsMargins(10, 8, 10, 8)
        vb_metrics.setSpacing(4)

        self.lbl_firme_status = QLabel("Firme Seleccionado: Firme 1")
        self.lbl_firme_status.setStyleSheet("color: #38BDF8; font-weight: bold;")
        vb_metrics.addWidget(self.lbl_firme_status)

        self.lbl_firme_vertices = QLabel("Vértices del firme: 0 puntos")
        self.lbl_firme_vertices.setStyleSheet("color: #94A3B8;")
        vb_metrics.addWidget(self.lbl_firme_vertices)

        self.lbl_firme_area = QLabel("Área del firme: 0.00 m²")
        self.lbl_firme_area.setStyleSheet("color: #F1F5F9; font-weight: bold;")
        vb_metrics.addWidget(self.lbl_firme_area)

        self.lbl_firme_vol = QLabel("Volumen Concreto: 0.00 m³")
        self.lbl_firme_vol.setStyleSheet("color: #CBD5E1;")
        vb_metrics.addWidget(self.lbl_firme_vol)

        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #1E293B;")
        vb_metrics.addWidget(div)

        self.lbl_firmes_total_area = QLabel("Área Total Firmes: 0.00 m²")
        self.lbl_firmes_total_area.setStyleSheet("color: #4ADE80; font-weight: bold;")
        vb_metrics.addWidget(self.lbl_firmes_total_area)

        self.lbl_firmes_total_vol = QLabel("Volumen Total Concreto: 0.00 m³")
        self.lbl_firmes_total_vol.setStyleSheet("color: #86EFAC;")
        vb_metrics.addWidget(self.lbl_firmes_total_vol)

        vb_sketch.addWidget(card_firme_metrics)
        form_layout.addWidget(gb_sketch)
        form_layout.addStretch()

        return self._create_scroll_wrapper(content)

    def _get_active_firme_id(self) -> str:
        if not hasattr(self, "current_firme_id") or not self.current_firme_id:
            firmes = self.warehouse.get_firmes() if self.warehouse else []
            self.current_firme_id = firmes[0]["id"] if firmes else "firme_1"
        return self.current_firme_id

    def _on_firme_table_selection_changed(self):
        if not self.warehouse or not hasattr(self, 'tbl_firmes'):
            return
        rows = self.tbl_firmes.selectedIndexes()
        if not rows:
            return
        row = rows[0].row()
        firmes = self.warehouse.get_firmes()
        if 0 <= row < len(firmes):
            f = firmes[row]
            self.current_firme_id = f.get("id")
            
            # Sincronizar campos de edición
            if hasattr(self, 'txt_firme_name'):
                self.txt_firme_name.blockSignals(True)
                self.txt_firme_name.setText(f.get("name", ""))
                self.txt_firme_name.blockSignals(False)
            if hasattr(self, 'cb_floor'):
                self.cb_floor.blockSignals(True)
                self.cb_floor.setCurrentText(f.get("floor_type", self.warehouse.selected_floor_type))
                self.cb_floor.blockSignals(False)
            if hasattr(self, 'sp_firme_thickness'):
                self.sp_firme_thickness.blockSignals(True)
                self.sp_firme_thickness.setValue(float(f.get("thickness", 0.15)))
                self.sp_firme_thickness.blockSignals(False)
            if hasattr(self, 'sp_firme_elevation'):
                self.sp_firme_elevation.blockSignals(True)
                self.sp_firme_elevation.setValue(float(f.get("elevation", 0.0)))
                self.sp_firme_elevation.blockSignals(False)
            
            pts = f.get("points", [])
            area, perim, _ = self.warehouse.calc_firme_metrics(pts)
            self.update_firme_trace_info(pts, area, perim)
            self.firme_selected.emit(self.current_firme_id)

    def _on_add_new_firme(self):
        if not self.warehouse:
            return
        new_f = self.warehouse.add_firme()
        self.current_firme_id = new_f["id"]
        self.update_firme_ui()
        self._on_update()
        self.firme_selected.emit(self.current_firme_id)

    def _on_reset_firme_to_nave(self):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        wall_pts = self.warehouse.get_interior_wall_contour()
        if not wall_pts:
            wall_pts = [[0.0, 0.0], [self.warehouse.width_x, 0.0], [self.warehouse.width_x, self.warehouse.length_y], [0.0, self.warehouse.length_y]]
        self.warehouse.update_firme(active_id, points=[list(p) for p in wall_pts], is_custom_sketch=False)
        self.update_firme_ui()
        self._on_update()
        self.restore_firme_to_nave_requested.emit()

    def _on_delete_selected_firme(self):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        self.warehouse.remove_firme(active_id)
        firmes = self.warehouse.get_firmes()
        self.current_firme_id = firmes[0]["id"] if firmes else None
        self.update_firme_ui()
        self._on_update()
        if self.current_firme_id:
            self.firme_selected.emit(self.current_firme_id)

    def _on_firme_name_changed(self, text: str):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        self.warehouse.update_firme(active_id, name=text.strip())
        self._refresh_firme_table_data()

    def _on_firme_floor_type_changed(self, text: str):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        self.warehouse.update_firme(active_id, floor_type=text)
        self.warehouse.selected_floor_type = text
        self._refresh_firme_table_data()
        self._on_update()


    def _on_nave_firme_thickness_changed(self, val: float):
        if not self.warehouse:
            return
        v = round(float(val), 3)
        self.warehouse.firme_thickness = v
        if hasattr(self, 'sp_firme_thick'):
            self.sp_firme_thick.blockSignals(True)
            self.sp_firme_thick.setValue(v)
            self.sp_firme_thick.blockSignals(False)
        nave_f = self.warehouse.get_nave_firme()
        if nave_f:
            self.warehouse.update_firme(nave_f["id"], thickness=v)
        self.update_firme_ui()
        self._on_update()

    def _on_firme_thickness_spin_changed(self, val: float):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        self.warehouse.update_firme(active_id, thickness=val)
        self.warehouse.firme_thickness = val
        self._refresh_firme_table_data()
        self._on_update()

    def _on_firme_elevation_changed(self, val: float):
        if not self.warehouse:
            return
        active_id = self._get_active_firme_id()
        self.warehouse.update_firme(active_id, elevation=val)
        self._refresh_firme_table_data()
        self._on_update()

    def _on_start_firme_polyline(self):
        if self.warehouse:
            self.warehouse.floor_mode = "sketch"
        self.start_firme_polyline_tracing_requested.emit()

    def _on_start_firme_rect(self):
        if self.warehouse:
            self.warehouse.floor_mode = "sketch"
        self.start_firme_rect_tracing_requested.emit()

    def _refresh_firme_table_data(self):
        if not hasattr(self, 'tbl_firmes') or not self.warehouse:
            return
        firmes = self.warehouse.get_firmes()
        self.tbl_firmes.blockSignals(True)
        self.tbl_firmes.setRowCount(len(firmes))
        
        sel_row = 0
        active_id = getattr(self, "current_firme_id", None)
        
        for r, f in enumerate(firmes):
            f_id = f.get("id")
            if f_id == active_id:
                sel_row = r
            
            pts = f.get("points", [])
            area, _, _ = self.warehouse.calc_firme_metrics(pts)
            th = float(f.get("thickness", 0.15))
            vol = area * th
            
            f_name = f.get("name", f"Firme {r+1}")
            f_type = f.get("floor_type", "Losa")
            if ":" in f_type:
                f_type = f_type.split(":")[-1].strip()
            
            it_name = QTableWidgetItem(f_name)
            it_name.setToolTip(f_name)
            it_type = QTableWidgetItem(f_type)
            it_type.setToolTip(f_type)
            it_th = QTableWidgetItem(f"{th:.2f}m")
            it_th.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_th.setToolTip(f"Espesor: {th:.2f} m")
            it_area = QTableWidgetItem(f"{area:,.0f} m²")
            it_area.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            it_area.setToolTip(f"Área: {area:,.2f} m²")
            it_vol = QTableWidgetItem(f"{vol:,.0f} m³")
            it_vol.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            it_vol.setToolTip(f"Volumen: {vol:,.2f} m³")
            
            self.tbl_firmes.setItem(r, 0, it_name)
            self.tbl_firmes.setItem(r, 1, it_type)
            self.tbl_firmes.setItem(r, 2, it_th)
            self.tbl_firmes.setItem(r, 3, it_area)
            self.tbl_firmes.setItem(r, 4, it_vol)
            
        if firmes:
            self.tbl_firmes.selectRow(sel_row)
        self.tbl_firmes.blockSignals(False)

    def update_firme_trace_info(self, points, area_m2: float, perim_m: float):
        n = len(points) if points else 0
        active_id = getattr(self, 'current_firme_id', None)
        f_name = "Firme"
        f_th = 0.15
        if self.warehouse and active_id:
            f = self.warehouse.get_firme_by_id(active_id)
            if f:
                f_name = f.get("name", "Firme")
                f_th = float(f.get("thickness", 0.15))
                
        vol = area_m2 * f_th
        if hasattr(self, 'lbl_firme_status'):
            self.lbl_firme_status.setText(f"🏷️ Firme Activo: {f_name}")
        if hasattr(self, 'lbl_firme_vertices'):
            self.lbl_firme_vertices.setText(f"Vértices del firme: {n} puntos")
        if hasattr(self, 'lbl_firme_area'):
            self.lbl_firme_area.setText(f"Área del firme: {area_m2:,.2f} m²")
        if hasattr(self, 'lbl_firme_vol'):
            self.lbl_firme_vol.setText(f"Volumen Concreto: {vol:,.2f} m³")
            
        if hasattr(self, 'lbl_firmes_total_area') and hasattr(self, 'lbl_firmes_total_vol') and self.warehouse:
            tot_a, tot_v = self.warehouse.get_total_firmes_area_and_volume()
            self.lbl_firmes_total_area.setText(f"Área Total Firmes: {tot_a:,.2f} m²")
            self.lbl_firmes_total_vol.setText(f"Volumen Total Concreto: {tot_v:,.2f} m³")
            
        self._refresh_firme_table_data()

    def update_firme_ui(self):
        if not self.warehouse:
            return
        self.warehouse._ensure_default_firmes()
        firmes = self.warehouse.get_firmes()
        
        active_id = getattr(self, 'current_firme_id', None)
        if not active_id or not self.warehouse.get_firme_by_id(active_id):
            active_id = firmes[0]["id"] if firmes else "firme_1"
            self.current_firme_id = active_id
            
        cur_f = self.warehouse.get_firme_by_id(active_id)
        if cur_f:
            if hasattr(self, 'txt_firme_name'):
                self.txt_firme_name.blockSignals(True)
                self.txt_firme_name.setText(cur_f.get("name", ""))
                self.txt_firme_name.blockSignals(False)
            if hasattr(self, 'cb_floor'):
                self.cb_floor.blockSignals(True)
                self.cb_floor.setCurrentText(cur_f.get("floor_type", self.warehouse.selected_floor_type))
                self.cb_floor.blockSignals(False)
            if hasattr(self, 'sp_firme_thickness'):
                self.sp_firme_thickness.blockSignals(True)
                self.sp_firme_thickness.setValue(float(cur_f.get("thickness", 0.15)))
                self.sp_firme_thickness.blockSignals(False)
            if hasattr(self, 'sp_firme_elevation'):
                self.sp_firme_elevation.blockSignals(True)
                self.sp_firme_elevation.setValue(float(cur_f.get("elevation", 0.0)))
                self.sp_firme_elevation.blockSignals(False)
                
            pts = cur_f.get("points", [])
            area, perim, _ = self.warehouse.calc_firme_metrics(pts)
            self.update_firme_trace_info(pts, area, perim)
        else:
            self._refresh_firme_table_data()

    def _create_cimentacion_page(self):
        """Pestaña Cimentación: configuración en dos partes (1. Columnas y 2. Muros) y modelado explícito."""
        content = QWidget()
        content.setMinimumWidth(0)
        form_layout = QVBoxLayout(content)
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(8, 8, 8, 8)

        # 0. Header con Icono y Descripción
        header_card = QWidget()
        header_card.setMinimumWidth(0)
        header_card.setStyleSheet("""
            QWidget {
                background-color: #101A26;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(8, 8, 8, 8)
        h_layout.setSpacing(8)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_lucide_icon("foundation", "#E65A28", 22).pixmap(22, 22))
        h_layout.addWidget(icon_lbl)
        
        v_title = QVBoxLayout()
        v_title.setSpacing(2)
        lbl_title = QLabel("Cimentación de Nave Industrial")
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        lbl_sub = QLabel("Diseño y modelado por partes: Columnas y Muros Perimetrales")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("font-size: 11px; color: #89A4C7;")
        v_title.addWidget(lbl_title)
        v_title.addWidget(lbl_sub)
        h_layout.addLayout(v_title)
        h_layout.addStretch()
        form_layout.addWidget(header_card)

        # Selector de Parte: 1. Columnas vs 2. Muros
        parts_nav = QHBoxLayout()
        parts_nav.setSpacing(6)
        self.btn_part_cols = QPushButton("🏛️ Columnas")
        self.btn_part_cols.setToolTip("Cimentación de Columnas")
        self.btn_part_walls = QPushButton("🧱 Muros")
        self.btn_part_walls.setToolTip("Cimentación de Muros")
        for b in [self.btn_part_cols, self.btn_part_walls]:
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(0)
            b.setMinimumHeight(34)

        self.btn_part_cols.clicked.connect(lambda: self._switch_cimentacion_part(0))
        self.btn_part_walls.clicked.connect(lambda: self._switch_cimentacion_part(1))
        parts_nav.addWidget(self.btn_part_cols)
        parts_nav.addWidget(self.btn_part_walls)
        form_layout.addLayout(parts_nav)

        # Stack de Partes de Cimentación
        self.stack_cim_parts = QStackedWidget()
        self.stack_cim_parts.setMinimumWidth(0)

        # ==============================================================
        # PARTE 1: CIMENTACIÓN DE COLUMNAS
        # ==============================================================
        page_cols = QWidget()
        page_cols.setMinimumWidth(0)
        v_cols = QVBoxLayout(page_cols)
        v_cols.setSpacing(10)
        v_cols.setContentsMargins(0, 0, 0, 0)
        v_cols.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 1.1 Parámetros Generales de Columnas
        gb_gen_cols = QGroupBox("1. Parámetros Generales de Columnas")
        gb_gen_cols.setMinimumWidth(0)
        gb_gen_cols.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        vb_gen_cols = QVBoxLayout(gb_gen_cols)
        vb_gen_cols.setSpacing(8)
        vb_gen_cols.setAlignment(Qt.AlignmentFlag.AlignTop)

        lbl_type_hint = QLabel("Tipo de Cimentación de Columnas:")
        lbl_type_hint.setWordWrap(True)
        lbl_type_hint.setStyleSheet("font-size: 11px; font-weight: bold; color: #CBD5E1;")
        vb_gen_cols.addWidget(lbl_type_hint)

        type_buttons_layout = QHBoxLayout()
        type_buttons_layout.setSpacing(6)
        self.btn_found_isolated = QPushButton("🏗️ Zapata Aislada")
        self.btn_found_piles = QPushButton("🔩 Pilotes")
        for b in [self.btn_found_isolated, self.btn_found_piles]:
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(0)
            b.setMinimumHeight(34)
        self.btn_found_isolated.clicked.connect(lambda: self._on_foundation_type_clicked("isolated"))
        self.btn_found_piles.clicked.connect(lambda: self._on_foundation_type_clicked("piles"))
        type_buttons_layout.addWidget(self.btn_found_isolated)
        type_buttons_layout.addWidget(self.btn_found_piles)
        vb_gen_cols.addLayout(type_buttons_layout)

        # Form de generales: Resistencia y Nivel de Desplante
        fl_gen_cols = QFormLayout()
        fl_gen_cols.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_gen_cols.setVerticalSpacing(8)

        self.cb_iso_grade = self._setup_full_width_combo(QComboBox())
        self.cb_iso_grade.addItems(["f'c = 250 kg/cm²", "f'c = 300 kg/cm²", "f'c = 350 kg/cm²"])
        self.cb_iso_grade.setCurrentText(getattr(self.warehouse, 'foundation_concrete_grade', "f'c = 250 kg/cm²"))
        self.cb_iso_grade.currentTextChanged.connect(self._on_foundation_param_changed)
        fl_gen_cols.addRow("Resistencia del Concreto:", self.cb_iso_grade)

        self.sp_iso_elev = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_elev.setMinimumWidth(0)
        self.sp_iso_elev.setRange(-10.00, 0.00)
        self.sp_iso_elev.setSingleStep(0.10)
        self.sp_iso_elev.setDecimals(2)
        self.sp_iso_elev.setSuffix(" m")
        self.sp_iso_elev.setValue(getattr(self.warehouse, 'foundation_isolated_elevation', -1.50))
        self.sp_iso_elev.valueChanged.connect(self._on_foundation_param_changed)
        fl_gen_cols.addRow("Nivel de Desplante Base (m):", self.sp_iso_elev)

        vb_gen_cols.addLayout(fl_gen_cols)

        # Asignación de Columnas (Selector de 3 opciones: Principales, Secundarias, Ambas)
        self.box_col_scope = QWidget()
        self.box_col_scope.setMinimumWidth(0)
        self.box_col_scope.setStyleSheet("background-color: #0B131E; border: 1px solid #1E293B; border-radius: 6px; padding: 6px;")
        vb_scope = QVBoxLayout(self.box_col_scope)
        vb_scope.setSpacing(6)
        vb_scope.setContentsMargins(4, 4, 4, 4)

        self.lbl_col_scope_hint = QLabel("Asignación de Columnas a Diseñar:")
        self.lbl_col_scope_hint.setWordWrap(True)
        self.lbl_col_scope_hint.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8; border: none; background: transparent;")
        vb_scope.addWidget(self.lbl_col_scope_hint)

        scope_btns_layout = QHBoxLayout()
        scope_btns_layout.setSpacing(4)
        self.btn_scope_primary = QPushButton("🏢 Principales")
        self.btn_scope_secondary = QPushButton("🏛️ Secundarias")
        self.btn_scope_both = QPushButton("🌐 Ambas")

        for b in [self.btn_scope_primary, self.btn_scope_secondary, self.btn_scope_both]:
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(0)
            b.setMinimumHeight(28)

        self.btn_scope_primary.clicked.connect(lambda: self._set_column_scope("primary"))
        self.btn_scope_secondary.clicked.connect(lambda: self._set_column_scope("secondary"))
        self.btn_scope_both.clicked.connect(lambda: self._set_column_scope("both"))
        scope_btns_layout.addWidget(self.btn_scope_primary)
        scope_btns_layout.addWidget(self.btn_scope_secondary)
        scope_btns_layout.addWidget(self.btn_scope_both)
        vb_scope.addLayout(scope_btns_layout)

        vb_gen_cols.addWidget(self.box_col_scope)
        # Solo visible para Precast (se oculta en Tilt-Up)
        is_precast = "precast" in getattr(self.warehouse, 'wall_system', '').lower()
        self.box_col_scope.setVisible(is_precast)
        v_cols.addWidget(gb_gen_cols)

        # 1.2 Parámetros de Diseño Geométrico e Imágenes de Apoyo
        gb_params_cols = QGroupBox("2. Parámetros de Diseño e Imagen de Apoyo")
        gb_params_cols.setMinimumWidth(0)
        gb_params_cols.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        vb_params_cols = QVBoxLayout(gb_params_cols)
        vb_params_cols.setSpacing(8)

        self.foundation_param_stack = QStackedWidget()
        self.foundation_param_stack.setMinimumWidth(0)

        # ---- Página 0: Zapata Aislada ----
        p_iso = QWidget()
        p_iso.setMinimumWidth(0)
        fl_iso = QFormLayout(p_iso)
        fl_iso.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_iso.setVerticalSpacing(8)

        self.sp_iso_b = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_b.setMinimumWidth(0)
        self.sp_iso_b.setRange(0.80, 10.00)
        self.sp_iso_b.setSingleStep(0.10)
        self.sp_iso_b.setDecimals(2)
        self.sp_iso_b.setSuffix(" m")
        self.sp_iso_b.setValue(getattr(self.warehouse, 'foundation_isolated_width', 2.50))
        self.sp_iso_b.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Ancho de Zapata B (m):", self.sp_iso_b)

        self.sp_iso_l = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_l.setMinimumWidth(0)
        self.sp_iso_l.setRange(0.80, 10.00)
        self.sp_iso_l.setSingleStep(0.10)
        self.sp_iso_l.setDecimals(2)
        self.sp_iso_l.setSuffix(" m")
        self.sp_iso_l.setValue(getattr(self.warehouse, 'foundation_isolated_length', 2.50))
        self.sp_iso_l.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Largo de Zapata L (m):", self.sp_iso_l)

        self.sp_iso_h = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_h.setMinimumWidth(0)
        self.sp_iso_h.setRange(0.25, 3.00)
        self.sp_iso_h.setSingleStep(0.05)
        self.sp_iso_h.setDecimals(2)
        self.sp_iso_h.setSuffix(" m")
        self.sp_iso_h.setValue(getattr(self.warehouse, 'foundation_isolated_depth', 0.60))
        self.sp_iso_h.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Peralte de Zapata H (m):", self.sp_iso_h)

        # Pedestal / Dado
        self.chk_iso_pedestal = QCheckBox("Incluir Pedestal (Dado de Concreto)")
        self.chk_iso_pedestal.setChecked(getattr(self.warehouse, 'foundation_has_pedestal', True))
        self.chk_iso_pedestal.toggled.connect(self._on_foundation_param_changed)
        fl_iso.addRow(self.chk_iso_pedestal)

        self.sp_iso_pw = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_pw.setMinimumWidth(0)
        self.sp_iso_pw.setRange(0.30, 2.50)
        self.sp_iso_pw.setSingleStep(0.05)
        self.sp_iso_pw.setDecimals(2)
        self.sp_iso_pw.setSuffix(" m")
        self.sp_iso_pw.setValue(getattr(self.warehouse, 'foundation_pedestal_width', 0.60))
        self.sp_iso_pw.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Ancho Dado (m):", self.sp_iso_pw)

        self.sp_iso_pl = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_pl.setMinimumWidth(0)
        self.sp_iso_pl.setRange(0.30, 2.50)
        self.sp_iso_pl.setSingleStep(0.05)
        self.sp_iso_pl.setDecimals(2)
        self.sp_iso_pl.setSuffix(" m")
        self.sp_iso_pl.setValue(getattr(self.warehouse, 'foundation_pedestal_length', 0.60))
        self.sp_iso_pl.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Largo Dado (m):", self.sp_iso_pl)

        self.sp_iso_ph = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_iso_ph.setMinimumWidth(0)
        self.sp_iso_ph.setRange(0.30, 5.00)
        self.sp_iso_ph.setSingleStep(0.05)
        self.sp_iso_ph.setDecimals(2)
        self.sp_iso_ph.setSuffix(" m")
        self.sp_iso_ph.setValue(getattr(self.warehouse, 'foundation_pedestal_height', 0.90))
        self.sp_iso_ph.valueChanged.connect(self._on_foundation_param_changed)
        fl_iso.addRow("Altura Dado (m):", self.sp_iso_ph)

        # Diagrama de Referencia Visual
        self.diag_card_iso = self._create_diagram_card("foundation_isolated_diagram.svg", "Referencia Visual: Zapata Aislada con Dado")
        fl_iso.addRow(self.diag_card_iso)

        self.foundation_param_stack.addWidget(p_iso) # Index 0

        # ---- Página 1: Pilotes con Cabezal ----
        p_piles = QWidget()
        p_piles.setMinimumWidth(0)
        fl_piles = QFormLayout(p_piles)
        fl_piles.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_piles.setVerticalSpacing(8)

        self.sp_pile_diam = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_pile_diam.setMinimumWidth(0)
        self.sp_pile_diam.setRange(0.30, 2.50)
        self.sp_pile_diam.setSingleStep(0.05)
        self.sp_pile_diam.setDecimals(2)
        self.sp_pile_diam.setSuffix(" m")
        self.sp_pile_diam.setValue(getattr(self.warehouse, 'foundation_pile_diameter', 0.60))
        self.sp_pile_diam.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Diámetro del Pilote (m):", self.sp_pile_diam)

        self.sp_pile_depth = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_pile_depth.setMinimumWidth(0)
        self.sp_pile_depth.setRange(3.00, 60.00)
        self.sp_pile_depth.setSingleStep(0.50)
        self.sp_pile_depth.setDecimals(2)
        self.sp_pile_depth.setSuffix(" m")
        self.sp_pile_depth.setValue(getattr(self.warehouse, 'foundation_pile_depth', 12.00))
        self.sp_pile_depth.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Profundidad / Longitud Pilote (m):", self.sp_pile_depth)

        self.sp_pile_cnt = self._setup_full_width_spin(QSpinBox())
        self.sp_pile_cnt.setMinimumWidth(0)
        self.sp_pile_cnt.setRange(1, 9)
        self.sp_pile_cnt.setValue(getattr(self.warehouse, 'foundation_pile_count', 4))
        self.sp_pile_cnt.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Cantidad de Pilotes por Cabezal:", self.sp_pile_cnt)

        self.sp_cap_w = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cap_w.setMinimumWidth(0)
        self.sp_cap_w.setRange(1.00, 8.00)
        self.sp_cap_w.setSingleStep(0.10)
        self.sp_cap_w.setDecimals(2)
        self.sp_cap_w.setSuffix(" m")
        self.sp_cap_w.setValue(getattr(self.warehouse, 'foundation_pile_cap_width', 2.20))
        self.sp_cap_w.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Ancho de Cabezal (m):", self.sp_cap_w)

        self.sp_cap_l = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cap_l.setMinimumWidth(0)
        self.sp_cap_l.setRange(1.00, 8.00)
        self.sp_cap_l.setSingleStep(0.10)
        self.sp_cap_l.setDecimals(2)
        self.sp_cap_l.setSuffix(" m")
        self.sp_cap_l.setValue(getattr(self.warehouse, 'foundation_pile_cap_length', 2.20))
        self.sp_cap_l.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Largo de Cabezal (m):", self.sp_cap_l)

        self.sp_cap_h = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cap_h.setMinimumWidth(0)
        self.sp_cap_h.setRange(0.40, 3.00)
        self.sp_cap_h.setSingleStep(0.05)
        self.sp_cap_h.setDecimals(2)
        self.sp_cap_h.setSuffix(" m")
        self.sp_cap_h.setValue(getattr(self.warehouse, 'foundation_pile_cap_depth', 0.80))
        self.sp_cap_h.valueChanged.connect(self._on_foundation_param_changed)
        fl_piles.addRow("Peralte de Cabezal (m):", self.sp_cap_h)

        # Diagrama de Referencia Visual
        self.diag_card_piles = self._create_diagram_card("foundation_piles_diagram.svg", "Referencia Visual: Cabezal y Pilotes")
        fl_piles.addRow(self.diag_card_piles)

        self.foundation_param_stack.addWidget(p_piles) # Index 1

        vb_params_cols.addWidget(self.foundation_param_stack)
        v_cols.addWidget(gb_params_cols)

        # 1.3 Botón Modelar Columnas (Hasta abajo)
        self.btn_model_col_fdn = QPushButton("🚀 Modelar Cimentación de Columnas")
        self.btn_model_col_fdn.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 13px;
                border: 1.5px solid #E65A28;
                border-radius: 8px;
                padding: 10px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #FF6E38;
            }
            QPushButton:pressed {
                background-color: #C2410C;
            }
        """)
        self.btn_model_col_fdn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_model_col_fdn.clicked.connect(self._on_model_col_foundation_clicked)
        v_cols.addWidget(self.btn_model_col_fdn)
        v_cols.addStretch()

        self.stack_cim_parts.addWidget(page_cols) # Index 0: Columnas

        # ==============================================================
        # PARTE 2: CIMENTACIÓN DE MUROS (TILT-UP VS PRECAST)
        # ==============================================================
        page_walls = QWidget()
        page_walls.setMinimumWidth(0)
        v_walls = QVBoxLayout(page_walls)
        v_walls.setSpacing(10)
        v_walls.setContentsMargins(0, 0, 0, 0)
        v_walls.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.stack_walls_subparts = QStackedWidget()
        self.stack_walls_subparts.setMinimumWidth(0)

        # -------------------------------------------------------------
        # Sub-página 0: Tilt-Up (Zapata Corrida Perimetral)
        # -------------------------------------------------------------
        w_walls_tu = QWidget()
        w_walls_tu.setMinimumWidth(0)
        v_tu = QVBoxLayout(w_walls_tu)
        v_tu.setSpacing(10)
        v_tu.setContentsMargins(0, 0, 0, 0)
        v_tu.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 2.1 Parámetros Generales de Muros (Tilt-Up)
        gb_gen_walls = QGroupBox("1. Parámetros Generales de Muros")
        gb_gen_walls.setMinimumWidth(0)
        gb_gen_walls.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        vb_gen_walls = QVBoxLayout(gb_gen_walls)
        vb_gen_walls.setSpacing(8)
        vb_gen_walls.setAlignment(Qt.AlignmentFlag.AlignTop)

        fl_gen_walls = QFormLayout()
        fl_gen_walls.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_gen_walls.setVerticalSpacing(8)

        self.cb_wall_f_grade = self._setup_full_width_combo(QComboBox())
        self.cb_wall_f_grade.addItems(["f'c = 250 kg/cm²", "f'c = 300 kg/cm²", "f'c = 350 kg/cm²"])
        self.cb_wall_f_grade.setCurrentText(getattr(self.warehouse, 'wall_foundation_concrete_grade', "f'c = 250 kg/cm²"))
        self.cb_wall_f_grade.currentTextChanged.connect(self._on_foundation_param_changed)
        fl_gen_walls.addRow("Resistencia del Concreto:", self.cb_wall_f_grade)

        self.sp_wall_f_elev = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_wall_f_elev.setMinimumWidth(0)
        self.sp_wall_f_elev.setRange(-10.00, 0.00)
        self.sp_wall_f_elev.setSingleStep(0.10)
        self.sp_wall_f_elev.setDecimals(2)
        self.sp_wall_f_elev.setSuffix(" m")
        self.sp_wall_f_elev.setValue(getattr(self.warehouse, 'wall_foundation_elevation', -1.20))
        self.sp_wall_f_elev.valueChanged.connect(self._on_foundation_param_changed)
        fl_gen_walls.addRow("Nivel de Desplante Base (m):", self.sp_wall_f_elev)

        vb_gen_walls.addLayout(fl_gen_walls)
        v_tu.addWidget(gb_gen_walls)

        # 2.2 Parámetros de Diseño de Zapata Corrida para Muros (Tilt-Up)
        gb_params_walls = QGroupBox("2. Parámetros de Diseño de Zapata de Muro")
        gb_params_walls.setMinimumWidth(0)
        gb_params_walls.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        vb_params_walls = QVBoxLayout(gb_params_walls)
        vb_params_walls.setSpacing(8)

        fl_dim_walls = QFormLayout()
        fl_dim_walls.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_dim_walls.setVerticalSpacing(8)

        self.sp_wall_f_w = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_wall_f_w.setMinimumWidth(0)
        self.sp_wall_f_w.setRange(0.50, 4.00)
        self.sp_wall_f_w.setSingleStep(0.10)
        self.sp_wall_f_w.setDecimals(2)
        self.sp_wall_f_w.setSuffix(" m")
        self.sp_wall_f_w.setValue(getattr(self.warehouse, 'wall_foundation_width', 1.20))
        self.sp_wall_f_w.valueChanged.connect(self._on_foundation_param_changed)
        fl_dim_walls.addRow("Ancho de Zapata Corrida B (m):", self.sp_wall_f_w)

        self.sp_wall_f_h = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_wall_f_h.setMinimumWidth(0)
        self.sp_wall_f_h.setRange(0.20, 2.00)
        self.sp_wall_f_h.setSingleStep(0.05)
        self.sp_wall_f_h.setDecimals(2)
        self.sp_wall_f_h.setSuffix(" m")
        self.sp_wall_f_h.setValue(getattr(self.warehouse, 'wall_foundation_depth', 0.40))
        self.sp_wall_f_h.valueChanged.connect(self._on_foundation_param_changed)
        fl_dim_walls.addRow("Peralte de Zapata Corrida H (m):", self.sp_wall_f_h)

        vb_params_walls.addLayout(fl_dim_walls)

        # Diagrama de Referencia Visual
        self.diag_card_wall = self._create_diagram_card("foundation_strip_diagram.svg", "Referencia Visual: Zapata Corrida Perimetral para Muros")
        vb_params_walls.addWidget(self.diag_card_wall)

        v_tu.addWidget(gb_params_walls)

        # 2.3 Botón Modelar Muros Tilt-Up
        self.btn_model_wall_fdn = QPushButton("🚀 Modelar Cimentación de Muros")
        self.btn_model_wall_fdn.setStyleSheet("""
            QPushButton {
                background-color: #8B5CF6;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 13px;
                border: 1.5px solid #A855F7;
                border-radius: 8px;
                padding: 10px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #A855F7;
            }
            QPushButton:pressed {
                background-color: #6D28D9;
            }
        """)
        self.btn_model_wall_fdn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_model_wall_fdn.clicked.connect(self._on_model_wall_foundation_clicked)
        v_tu.addWidget(self.btn_model_wall_fdn)
        v_tu.addStretch()

        self.stack_walls_subparts.addWidget(w_walls_tu) # Index 0: Tilt-Up

        # -------------------------------------------------------------
        # Sub-página 1: Precast (Apoyo Directo en Zapatas de Columnas)
        # -------------------------------------------------------------
        w_walls_pc = QWidget()
        w_walls_pc.setMinimumWidth(0)
        v_pc = QVBoxLayout(w_walls_pc)
        v_pc.setSpacing(10)
        v_pc.setContentsMargins(0, 0, 0, 0)
        v_pc.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Card Informativa Precast
        card_pc_info = QWidget()
        card_pc_info.setMinimumWidth(0)
        card_pc_info.setStyleSheet("""
            QWidget {
                background-color: #0B131E;
                border: 1px solid #0284C7;
                border-radius: 8px;
            }
        """)
        vb_pc_info = QVBoxLayout(card_pc_info)
        vb_pc_info.setContentsMargins(10, 10, 10, 10)
        vb_pc_info.setSpacing(6)

        lbl_pc_title = QLabel("⚡ Apoyo de Muros en Zapatas (Precast)")
        lbl_pc_title.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold; background: transparent; border: none;")
        lbl_pc_title.setWordWrap(True)
        vb_pc_info.addWidget(lbl_pc_title)

        lbl_pc_desc = QLabel(
            "En el sistema Precast, por norma y cálculo estructural, los muros de fachada descansan "
            "directamente en la cimentación de las columnas de los ejes perimetrales. "
            "No se construye cimentación corrida. Al modelar, los paneles ajustarán su nivel base "
            "(top base) exactamente sobre la cara superior de las zapatas."
        )
        lbl_pc_desc.setStyleSheet("color: #94A3B8; font-size: 11px; background: transparent; border: none;")
        lbl_pc_desc.setWordWrap(True)
        vb_pc_info.addWidget(lbl_pc_desc)
        v_pc.addWidget(card_pc_info)

        # Grupo: Nivel Superior de Zapata
        gb_pc_walls = QGroupBox("1. Nivel Superior de Zapata (Desplante de Muro)")
        gb_pc_walls.setMinimumWidth(0)
        vb_pc_walls = QVBoxLayout(gb_pc_walls)
        vb_pc_walls.setSpacing(8)

        fl_pc_walls = QFormLayout()
        fl_pc_walls.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_pc_walls.setVerticalSpacing(8)

        lbl_support_col = QLabel("🏛️ Zapatas Aisladas de Ejes Perimetrales")
        lbl_support_col.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        lbl_support_col.setWordWrap(True)
        fl_pc_walls.addRow("Cimentación de Apoyo:", lbl_support_col)

        self.sp_pc_wall_top_base = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_pc_wall_top_base.setMinimumWidth(0)
        self.sp_pc_wall_top_base.setRange(-10.00, 0.00)
        self.sp_pc_wall_top_base.setSingleStep(0.05)
        self.sp_pc_wall_top_base.setDecimals(2)
        self.sp_pc_wall_top_base.setSuffix(" m")
        default_top_z = self.warehouse.get_top_of_perimeter_footing_elevation() if (self.warehouse and hasattr(self.warehouse, 'get_top_of_perimeter_footing_elevation')) else -0.90
        self.sp_pc_wall_top_base.setValue(default_top_z)
        fl_pc_walls.addRow("Nivel Superior de Zapata (N.S.Z.):", self.sp_pc_wall_top_base)

        z_init_desp = getattr(self.warehouse, 'foundation_isolated_elevation', -1.50) if self.warehouse else -1.50
        h_init_depth = getattr(self.warehouse, 'foundation_isolated_depth', 0.60) if self.warehouse else 0.60
        self.lbl_pc_calc_hint = QLabel(f"Calculado: Desplante ({z_init_desp:.2f}m) + Peralte H ({h_init_depth:.2f}m) = {default_top_z:.2f} m.")
        self.lbl_pc_calc_hint.setStyleSheet("color: #38BDF8; font-size: 10px; font-style: italic;")
        self.lbl_pc_calc_hint.setWordWrap(True)
        fl_pc_walls.addRow(self.lbl_pc_calc_hint)

        vb_pc_walls.addLayout(fl_pc_walls)
        v_pc.addWidget(gb_pc_walls)

        # Diagrama de Referencia Visual Precast
        self.diag_card_pc_wall = self._create_diagram_card("foundation_precast_wall_diagram.svg", "Referencia Visual: Muro Precolado Perimetral")
        v_pc.addWidget(self.diag_card_pc_wall)

        # Botón Modelar Apoyo Precast
        self.btn_model_pc_wall = QPushButton("🚀 Ajustar Muros a Nivel Superior de Zapata")
        self.btn_model_pc_wall.setStyleSheet("""
            QPushButton {
                background-color: #0284C7;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 13px;
                border: 1.5px solid #38BDF8;
                border-radius: 8px;
                padding: 10px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #0369A1;
            }
            QPushButton:pressed {
                background-color: #075985;
            }
        """)
        self.btn_model_pc_wall.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_model_pc_wall.clicked.connect(self._on_model_precast_wall_support_clicked)
        v_pc.addWidget(self.btn_model_pc_wall)
        v_pc.addStretch()

        self.stack_walls_subparts.addWidget(w_walls_pc) # Index 1: Precast

        v_walls.addWidget(self.stack_walls_subparts)
        v_walls.addStretch()

        self.stack_cim_parts.addWidget(page_walls) # Index 1: Muros

        form_layout.addWidget(self.stack_cim_parts)

        # ==============================================================
        # 3. RESUMEN Y CUANTIFICACIÓN GLOBAL DE CIMENTACIÓN
        # ==============================================================
        gb_summary = QGroupBox("3. Resumen y Cuantificación de Cimentación")
        gb_summary.setMinimumWidth(0)
        vb_summary = QVBoxLayout(gb_summary)
        vb_summary.setSpacing(6)

        self.lbl_found_count = QLabel("Columnas Modeladas: 0 elementos")
        self.lbl_found_count.setWordWrap(True)
        self.lbl_found_count.setStyleSheet("color: #4ADE80; font-weight: bold; font-size: 11px;")
        vb_summary.addWidget(self.lbl_found_count)

        self.lbl_found_wall = QLabel("Cimentación de Muros: Sin modelar")
        self.lbl_found_wall.setWordWrap(True)
        self.lbl_found_wall.setStyleSheet("color: #94A3B8; font-weight: bold; font-size: 11px;")
        vb_summary.addWidget(self.lbl_found_wall)

        self.lbl_found_volume = QLabel("Volumen Total Estimado: 0.00 m³")
        self.lbl_found_volume.setWordWrap(True)
        self.lbl_found_volume.setStyleSheet("color: #F1F5F9; font-weight: bold; font-size: 11px;")
        vb_summary.addWidget(self.lbl_found_volume)

        btn_clear = QPushButton("🗑️ Limpiar Cimentaciones")
        btn_clear.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #EF4444;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 5px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7F1D1D;
                color: #FFFFFF;
                border-color: #DC2626;
            }
        """)
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.clicked.connect(self._on_clear_all_clicked)
        vb_summary.addWidget(btn_clear)

        form_layout.addWidget(gb_summary)
        form_layout.addStretch()

        self._switch_cimentacion_part(0)
        self._update_foundation_type_buttons_style("isolated")
        self._set_column_scope("both")
        return self._create_scroll_wrapper(content)

    def _switch_cimentacion_part(self, idx: int):
        if hasattr(self, 'stack_cim_parts'):
            self.stack_cim_parts.setCurrentIndex(idx)
        active_s = """
            QPushButton {
                background-color: #E65A28;
                border: 1.5px solid #E65A28;
                border-radius: 6px;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
            }
        """
        inactive_s = """
            QPushButton {
                background-color: #101A26;
                border: 1px solid #334155;
                border-radius: 6px;
                color: #94A3B8;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #FFFFFF;
                border-color: #64748B;
            }
        """
        if hasattr(self, 'btn_part_cols') and hasattr(self, 'btn_part_walls'):
            self.btn_part_cols.setChecked(idx == 0)
            self.btn_part_walls.setChecked(idx == 1)
            self.btn_part_cols.setStyleSheet(active_s if idx == 0 else inactive_s)
            self.btn_part_walls.setStyleSheet(active_s if idx == 1 else inactive_s)

    def _set_column_scope(self, scope: str):
        self.column_design_scope = scope
        active_s = "QPushButton { background-color: #0284C7; color: #FFFFFF; font-weight: bold; border: 1px solid #38BDF8; border-radius: 5px; font-size: 10px; padding: 3px 2px; }"
        inactive_s = "QPushButton { background-color: #101A26; color: #94A3B8; border: 1px solid #334155; border-radius: 5px; font-size: 10px; padding: 3px 2px; } QPushButton:hover { background-color: #1E293B; color: #FFFFFF; }"
        if hasattr(self, 'btn_scope_primary'):
            self.btn_scope_primary.setChecked(scope == "primary")
            self.btn_scope_secondary.setChecked(scope == "secondary")
            self.btn_scope_both.setChecked(scope == "both")
            self.btn_scope_primary.setStyleSheet(active_s if scope == "primary" else inactive_s)
            self.btn_scope_secondary.setStyleSheet(active_s if scope == "secondary" else inactive_s)
            self.btn_scope_both.setStyleSheet(active_s if scope == "both" else inactive_s)

    def _on_model_col_foundation_clicked(self):
        if not self.warehouse:
            return
        is_precast = "precast" in getattr(self.warehouse, 'wall_system', '').lower()
        scope = getattr(self, 'column_design_scope', 'both')
        cfg = self.warehouse.get_current_foundation_config()
        if is_precast:
            if scope == "primary":
                self.warehouse.assign_foundation_to_all(primary_only=True, config=cfg)
                msg = "Cimentación modelada en Columnas Principales (Interiores y Perimetrales en Ejes)."
            elif scope == "secondary":
                self.warehouse.assign_foundation_to_all(secondary_only=True, config=cfg)
                msg = "Cimentación modelada en Columnas Secundarias (Intermedias de Fachada)."
            else:
                self.warehouse.assign_foundation_to_all(config=cfg)
                msg = "Cimentación modelada en Todas las Columnas."
        else:
            self.warehouse.assign_foundation_to_all(config=cfg)
            msg = "Cimentación modelada en Columnas de la Nave."

        self.update_foundation_ui()
        self.foundation_placement_applied.emit()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit(f"✅ {msg}", 4000)

    def _on_model_wall_foundation_clicked(self):
        if not self.warehouse:
            return
        is_precast = "precast" in getattr(self.warehouse, 'wall_system', '').lower()
        if is_precast:
            self._on_model_precast_wall_support_clicked()
            return
        cfg = {
            "width": self.sp_wall_f_w.value() if hasattr(self, 'sp_wall_f_w') else 1.20,
            "depth": self.sp_wall_f_h.value() if hasattr(self, 'sp_wall_f_h') else 0.40,
            "elevation": self.sp_wall_f_elev.value() if hasattr(self, 'sp_wall_f_elev') else -1.20,
            "concrete_grade": self.cb_wall_f_grade.currentText() if hasattr(self, 'cb_wall_f_grade') else "f'c = 250 kg/cm²"
        }
        self.warehouse.model_wall_foundation(cfg)
        self.update_foundation_ui()
        self.foundation_placement_applied.emit()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit("✅ Cimentación corrida para muros modelada exitosamente.", 4000)

    def _on_precast_wall_param_changed(self):
        if not self.warehouse or getattr(self, '_is_loading', False):
            return

    def _on_model_precast_wall_support_clicked(self):
        if not self.warehouse:
            return
        top_z = self.sp_pc_wall_top_base.value() if hasattr(self, 'sp_pc_wall_top_base') else self.warehouse.get_top_of_perimeter_footing_elevation()
        self.warehouse.model_precast_wall_support(top_z)
        self.update_foundation_ui()
        self.foundation_placement_applied.emit()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit(f"✅ Muros Precast ajustados en su base al Nivel Superior de Zapata ({top_z:.2f} m).", 4000)

    def _create_diagram_card(self, filename: str, caption: str) -> QWidget:
        """Crea una tarjeta con diagrama vectorial SVG de referencia dimensional para la cimentación."""
        card = QWidget()
        card.setMinimumWidth(0)
        card.setStyleSheet("""
            QWidget {
                background-color: #070D15;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        v = QVBoxLayout(card)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(4)

        lbl_title = QLabel(f"📐 {caption}")
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet("color: #E65A28; font-size: 11px; font-weight: bold; border: none; background: transparent;")
        v.addWidget(lbl_title)

        diag_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "diagrams", filename))
        if os.path.exists(diag_path):
            svg_w = QSvgWidget(diag_path)
            svg_w.setFixedHeight(220)
            svg_w.setMinimumWidth(0)
            svg_w.setStyleSheet("border: none; background: transparent;")
            v.addWidget(svg_w)

        lbl_disclaimer = QLabel("Nota: IMAGEN SOLAMENTE ILUSTRATIVA.")
        lbl_disclaimer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_disclaimer.setStyleSheet("color: #94A3B8; font-size: 10px; font-style: italic; border: none; background: transparent; padding-top: 3px; padding-bottom: 2px;")
        v.addWidget(lbl_disclaimer)

        return card

    def _on_foundation_type_clicked(self, ftype: str):
        if not self.warehouse:
            return
        self.warehouse.foundation_active_type = ftype
        self._update_foundation_type_buttons_style(ftype)
        if hasattr(self, 'foundation_param_stack'):
            idx = 0 if ftype == "isolated" else 1
            self.foundation_param_stack.setCurrentIndex(idx)

    def _update_foundation_type_buttons_style(self, ftype: str):
        active_style = """
            QPushButton {
                background-color: #E65A28;
                border: 1.5px solid #E65A28;
                border-radius: 6px;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
            }
        """
        inactive_style = """
            QPushButton {
                background-color: #101A26;
                border: 1px solid #334155;
                border-radius: 6px;
                color: #94A3B8;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #FFFFFF;
                border-color: #64748B;
            }
        """
        if hasattr(self, 'btn_found_isolated'):
            self.btn_found_isolated.setStyleSheet(active_style if ftype == "isolated" else inactive_style)
            self.btn_found_piles.setStyleSheet(active_style if ftype == "piles" else inactive_style)

    def _on_foundation_param_changed(self):
        if not self.warehouse or getattr(self, '_is_loading', False):
            return
        # Zapata aislada:
        if hasattr(self, 'sp_iso_b'):
            self.warehouse.foundation_isolated_width = self.sp_iso_b.value()
            self.warehouse.foundation_isolated_length = self.sp_iso_l.value()
            self.warehouse.foundation_isolated_depth = self.sp_iso_h.value()
            self.warehouse.foundation_isolated_elevation = self.sp_iso_elev.value()
            self.warehouse.foundation_concrete_grade = self.cb_iso_grade.currentText()
            self.warehouse.foundation_has_pedestal = self.chk_iso_pedestal.isChecked()
            self.warehouse.foundation_pedestal_width = self.sp_iso_pw.value()
            self.warehouse.foundation_pedestal_length = self.sp_iso_pl.value()
            self.warehouse.foundation_pedestal_height = self.sp_iso_ph.value()
        # Pilotes:
        if hasattr(self, 'sp_pile_diam'):
            self.warehouse.foundation_pile_diameter = self.sp_pile_diam.value()
            self.warehouse.foundation_pile_depth = self.sp_pile_depth.value()
            self.warehouse.foundation_pile_count = self.sp_pile_cnt.value()
            self.warehouse.foundation_pile_cap_width = self.sp_cap_w.value()
            self.warehouse.foundation_pile_cap_length = self.sp_cap_l.value()
            self.warehouse.foundation_pile_cap_depth = self.sp_cap_h.value()
        # Cimentación corrida columnas:
        if hasattr(self, 'sp_strip_w'):
            self.warehouse.foundation_strip_width = self.sp_strip_w.value()
            self.warehouse.foundation_strip_depth = self.sp_strip_h.value()
            self.warehouse.foundation_strip_alignment = self.cb_strip_align.currentText()
        # Cimentación de muros:
        if hasattr(self, 'sp_wall_f_w'):
            self.warehouse.wall_foundation_width = self.sp_wall_f_w.value()
            self.warehouse.wall_foundation_depth = self.sp_wall_f_h.value()
            self.warehouse.wall_foundation_elevation = self.sp_wall_f_elev.value()
            self.warehouse.wall_foundation_concrete_grade = self.cb_wall_f_grade.currentText()

    def set_selected_foundation_columns(self, col_ids: list):
        self.selected_foundation_columns = list(col_ids)

    def _on_clear_all_clicked(self):
        if not self.warehouse:
            return
        self.warehouse.clear_all_foundations()
        self.set_selected_foundation_columns([])
        self.update_foundation_ui()
        self.foundation_placement_applied.emit()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit("🗑️ Todas las cimentaciones han sido eliminadas.", 3000)

    def update_foundation_ui(self):
        if not self.warehouse:
            return
        metrics = self.warehouse.get_foundation_metrics()
        ftype = getattr(self.warehouse, 'foundation_active_type', 'isolated')
        if ftype not in ("isolated", "piles"):
            ftype = "isolated"
            self.warehouse.foundation_active_type = "isolated"
        self._update_foundation_type_buttons_style(ftype)
        if hasattr(self, 'foundation_param_stack'):
            idx = 0 if ftype == "isolated" else 1
            self.foundation_param_stack.setCurrentIndex(idx)

        # Ajuste de visibilidad y textos según sistema constructivo (Precast vs Tilt-Up)
        is_precast = "precast" in getattr(self.warehouse, 'wall_system', '').lower()
        if hasattr(self, 'stack_walls_subparts'):
            self.stack_walls_subparts.setCurrentIndex(1 if is_precast else 0)

        if hasattr(self, 'box_col_scope'):
            self.box_col_scope.setVisible(is_precast)
        if hasattr(self, 'lbl_col_scope_hint'):
            self.lbl_col_scope_hint.setWordWrap(True)
            if is_precast:
                self.lbl_col_scope_hint.setText("⚡ Sistema Precast: Asigna zapatas diferentes a columnas principales y secundarias:")
            else:
                self.lbl_col_scope_hint.setText("Asignación de Columnas a Diseñar:")

        if hasattr(self, 'lbl_found_count'):
            tot = metrics.get("total_count", 0)
            iso = metrics.get("isolated_count", 0)
            pil = metrics.get("piles_count", 0)
            strp = metrics.get("strip_count", 0)
            parts = []
            if iso: parts.append(f"{iso} zapata(s)")
            if pil: parts.append(f"{pil} pilote(s)")
            if strp: parts.append(f"{strp} corrida(s)")
            sub_txt = f" ({', '.join(parts)})" if parts else ""
            self.lbl_found_count.setText(f"Columnas Modeladas: {tot} elementos{sub_txt}")

        if hasattr(self, 'lbl_found_wall'):
            if is_precast:
                top_z = self.warehouse.get_top_of_perimeter_footing_elevation()
                if hasattr(self, 'sp_pc_wall_top_base'):
                    self.sp_pc_wall_top_base.blockSignals(True)
                    if not getattr(self.warehouse, 'precast_walls_adjusted_to_footing', False):
                        self.sp_pc_wall_top_base.setValue(top_z)
                    else:
                        self.sp_pc_wall_top_base.setValue(getattr(self.warehouse, 'base_level_offset', top_z))
                    self.sp_pc_wall_top_base.blockSignals(False)

                if hasattr(self, 'lbl_pc_calc_hint'):
                    iso_desp = float(getattr(self.warehouse, 'foundation_isolated_elevation', -1.50))
                    iso_h = float(getattr(self.warehouse, 'foundation_isolated_depth', 0.60))
                    self.lbl_pc_calc_hint.setText(f"Cálculo automático: Desplante ({iso_desp:.2f} m) + Peralte H ({iso_h:.2f} m) = {top_z:.2f} m.")

                adjusted = getattr(self.warehouse, 'precast_walls_adjusted_to_footing', False)
                if adjusted:
                    cur_offset = getattr(self.warehouse, 'base_level_offset', top_z)
                    self.lbl_found_wall.setText(f"Muros Precast: Apoyados en Zapatas (Base a {cur_offset:.2f} m)")
                    self.lbl_found_wall.setStyleSheet("color: #10B981; font-weight: bold; font-size: 11px;")
                else:
                    self.lbl_found_wall.setText(f"Muros Precast: Sin cimentación corrida (N.S.Z. = {top_z:.2f} m)")
                    self.lbl_found_wall.setStyleSheet("color: #F59E0B; font-weight: bold; font-size: 11px;")
            else:
                w_mod = metrics.get("wall_foundation_modeled", False)
                if w_mod:
                    w_len = metrics.get("wall_foundation_length_m", 0.0)
                    self.lbl_found_wall.setText(f"Cimentación de Muros: Modelada ({w_len:.1f} m perimetrales)")
                    self.lbl_found_wall.setStyleSheet("color: #A855F7; font-weight: bold; font-size: 11px;")
                else:
                    self.lbl_found_wall.setText("Cimentación de Muros: Sin modelar")
                    self.lbl_found_wall.setStyleSheet("color: #94A3B8; font-weight: bold; font-size: 11px;")

        if hasattr(self, 'lbl_found_volume'):
            vol = metrics.get("total_concrete_volume_m3", 0.0)
            self.lbl_found_volume.setText(f"Volumen Total Estimado: {vol:,.2f} m³ de concreto")

    def _populate_main_beam_combo(self):
        sys_choice = self.cb_roof_system.currentText() if hasattr(self, 'cb_roof_system') else "Armaduras + Joist"
        is_truss = "Armadura" in sys_choice
        self.cb_main_beam.clear()
        if is_truss:
            items = self.catalog.get_list("TrussFramingTypes")
            self.cb_main_beam.addItems(items)
            cur = getattr(self.warehouse, 'selected_truss_framing', '')
            if cur in items:
                self.cb_main_beam.setCurrentText(cur)
        else:
            items = self.catalog.get_list("MainBeamTypes")
            self.cb_main_beam.addItems(items)
            cur = getattr(self.warehouse, 'selected_main_beam', '')
            if cur in items:
                self.cb_main_beam.setCurrentText(cur)

    def _populate_sec_beam_combo(self):
        if not hasattr(self, 'cb_sec_beam'):
            return
        sys_choice = self.cb_roof_system.currentText() if hasattr(self, 'cb_roof_system') else "Armaduras + Joist"
        is_joist = "Joist" in sys_choice
        self.cb_sec_beam.clear()
        if is_joist:
            items = self.catalog.get_list("JoistTypes")
            self.cb_sec_beam.addItems(items)
            cur = getattr(self.warehouse, 'selected_secondary_framing', '')
            if cur in items:
                self.cb_sec_beam.setCurrentText(cur)
        else:
            items = self.catalog.get_list("PerimetralFramingTypes")
            self.cb_sec_beam.addItems(items)
            cur = getattr(self.warehouse, 'selected_secondary_framing', '')
            if cur in items:
                self.cb_sec_beam.setCurrentText(cur)

    def _on_roof_system_changed(self, text):
        is_truss = "Armadura" in text
        is_joist = "Joist" in text
        if hasattr(self, 'lbl_main_beam'):
            self.lbl_main_beam.setText("Armadura Principal:" if is_truss else "Viga IPR Principal:")
        if hasattr(self, 'lbl_sec_beam'):
            self.lbl_sec_beam.setText("Vigueta (Joist):" if is_joist else "Polín C (Secundario):")
        if hasattr(self, 'sp_joist_heel'):
            self.sp_joist_heel.setEnabled(is_joist)

        if hasattr(self, 'cb_main_beam'):
            self.cb_main_beam.blockSignals(True)
            self._populate_main_beam_combo()
            if is_truss and self.sp_main_depth.value() < 0.80:
                self.sp_main_depth.setValue(1.20)
            elif not is_truss and self.sp_main_depth.value() > 0.90:
                self.sp_main_depth.setValue(0.60)
            self.cb_main_beam.blockSignals(False)

        if hasattr(self, 'cb_sec_beam'):
            self.cb_sec_beam.blockSignals(True)
            self._populate_sec_beam_combo()
            if is_joist and self.sp_sec_depth.value() < 0.30:
                self.sp_sec_depth.setValue(0.50)
            elif not is_joist and self.sp_sec_depth.value() > 0.30:
                self.sp_sec_depth.setValue(0.20)
            self.cb_sec_beam.blockSignals(False)

        self._on_update()

    def _create_openings_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        # Andenes (Docks)
        gb_docks = QGroupBox("Andenes de Carga (Docks)")
        fl_docks = QFormLayout(gb_docks)

        self.cb_dock_type = QComboBox()
        self.cb_dock_type.addItems(self.catalog.get_list("DockTypes"))
        if self.warehouse.dock_curtain_type in self.catalog.get_list("DockTypes"):
            self.cb_dock_type.setCurrentText(self.warehouse.dock_curtain_type)
        self.cb_dock_type.currentTextChanged.connect(self._on_update)
        fl_docks.addRow("Tipo de Andén:", self.cb_dock_type)

        self.sp_docks_count = QSpinBox()
        self.sp_docks_count.setRange(0, 40)
        self.sp_docks_count.setValue(self.warehouse.dock_count)
        self.sp_docks_count.valueChanged.connect(self._on_update)
        fl_docks.addRow("Número Andenes:", self.sp_docks_count)

        self.sp_dock_spacing = QDoubleSpinBox()
        self.sp_dock_spacing.setRange(2.5, 10.0)
        self.sp_dock_spacing.setValue(self.warehouse.dock_spacing)
        self.sp_dock_spacing.setSingleStep(0.2)
        self.sp_dock_spacing.valueChanged.connect(self._on_update)
        fl_docks.addRow("Separación (m):", self.sp_dock_spacing)

        self.cb_dock_facade = QComboBox()
        self.cb_dock_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_dock_facade.addItem("Fachada Norte", "Norte")
        self.cb_dock_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_dock_facade.addItem("Fachada Oriente", "Oriente")
        idx = self.cb_dock_facade.findData(self.warehouse.dock_facade)
        if idx >= 0:
            self.cb_dock_facade.setCurrentIndex(idx)
        self.cb_dock_facade.currentIndexChanged.connect(self._on_update)
        fl_docks.addRow("Muro / Fachada Receptor:", self.cb_dock_facade)

        self.sp_dock_start = QDoubleSpinBox()
        self.sp_dock_start.setRange(2.0, 100.0)
        self.sp_dock_start.setValue(self.warehouse.dock_offset_start)
        self.sp_dock_start.setSingleStep(1.0)
        self.sp_dock_start.valueChanged.connect(self._on_update)
        fl_docks.addRow("Desfase Inicial (m):", self.sp_dock_start)

        form_layout.addWidget(gb_docks)

        # Puertas & Cortinas
        gb_doors = QGroupBox("Puertas de Emergencia & Cortinas")
        fl_doors = QFormLayout(gb_doors)

        self.cb_emerg_door = QComboBox()
        self.cb_emerg_door.addItems(self.catalog.get_list("EmergencyDoorTypes"))
        if self.warehouse.emergency_door_type in self.catalog.get_list("EmergencyDoorTypes"):
            self.cb_emerg_door.setCurrentText(self.warehouse.emergency_door_type)
        self.cb_emerg_door.currentTextChanged.connect(self._on_update)
        fl_doors.addRow("Puerta Emergencia:", self.cb_emerg_door)

        self.sp_emerg_count = QSpinBox()
        self.sp_emerg_count.setRange(0, 20)
        self.sp_emerg_count.setValue(self.warehouse.emergency_doors_count)
        self.sp_emerg_count.valueChanged.connect(self._on_update)
        fl_doors.addRow("Cant. Puertas Emerg.:", self.sp_emerg_count)

        self.cb_emerg_facade = QComboBox()
        self.cb_emerg_facade.addItem("Laterales (Poniente + Oriente)", "Laterales")
        self.cb_emerg_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_emerg_facade.addItem("Fachada Oriente", "Oriente")
        self.cb_emerg_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_emerg_facade.addItem("Fachada Norte", "Norte")
        idx = self.cb_emerg_facade.findData(self.warehouse.emergency_door_facade)
        if idx >= 0:
            self.cb_emerg_facade.setCurrentIndex(idx)
        self.cb_emerg_facade.currentIndexChanged.connect(self._on_update)
        fl_doors.addRow("Muro Receptor Puertas:", self.cb_emerg_facade)

        self.cb_rapid = QComboBox()
        self.cb_rapid.addItems(self.catalog.get_list("RapidCurtainTypes"))
        if self.warehouse.rapid_curtain_type in self.catalog.get_list("RapidCurtainTypes"):
            self.cb_rapid.setCurrentText(self.warehouse.rapid_curtain_type)
        self.cb_rapid.currentTextChanged.connect(self._on_update)
        fl_doors.addRow("Cortina Rampa:", self.cb_rapid)

        self.sp_rapid_count = QSpinBox()
        self.sp_rapid_count.setRange(0, 10)
        self.sp_rapid_count.setValue(self.warehouse.rapid_curtains_count)
        self.sp_rapid_count.valueChanged.connect(self._on_update)
        fl_doors.addRow("Cant. Cortinas Rampa:", self.sp_rapid_count)

        self.cb_rapid_facade = QComboBox()
        self.cb_rapid_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_rapid_facade.addItem("Fachada Norte", "Norte")
        self.cb_rapid_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_rapid_facade.addItem("Fachada Oriente", "Oriente")
        idx = self.cb_rapid_facade.findData(self.warehouse.rapid_curtain_facade)
        if idx >= 0:
            self.cb_rapid_facade.setCurrentIndex(idx)
        self.cb_rapid_facade.currentIndexChanged.connect(self._on_update)
        fl_doors.addRow("Muro Receptor Cortina:", self.cb_rapid_facade)

        self.cb_ko = QComboBox()
        self.cb_ko.addItems(self.catalog.get_list("KOTypes"))
        if self.warehouse.ko_type in self.catalog.get_list("KOTypes"):
            self.cb_ko.setCurrentText(self.warehouse.ko_type)
        self.cb_ko.currentTextChanged.connect(self._on_update)
        fl_doors.addRow("Paneles KO:", self.cb_ko)

        self.sp_ko_count = QSpinBox()
        self.sp_ko_count.setRange(0, 20)
        self.sp_ko_count.setValue(self.warehouse.ko_count)
        self.sp_ko_count.valueChanged.connect(self._on_update)
        fl_doors.addRow("Cant. Paneles KO:", self.sp_ko_count)

        self.cb_ko_facade = QComboBox()
        self.cb_ko_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_ko_facade.addItem("Fachada Norte", "Norte")
        self.cb_ko_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_ko_facade.addItem("Fachada Oriente", "Oriente")
        idx = self.cb_ko_facade.findData(self.warehouse.ko_facade)
        if idx >= 0:
            self.cb_ko_facade.setCurrentIndex(idx)
        self.cb_ko_facade.currentIndexChanged.connect(self._on_update)
        fl_doors.addRow("Muro Receptor KO:", self.cb_ko_facade)

        form_layout.addWidget(gb_doors)

        # Ventanas & Louvers
        gb_vent = QGroupBox("Ventanas, Louvers & Extractores")
        fl_vent = QFormLayout(gb_vent)

        self.cb_win = QComboBox()
        self.cb_win.addItems(self.catalog.get_list("WindowTypes"))
        if self.warehouse.window_type in self.catalog.get_list("WindowTypes"):
            self.cb_win.setCurrentText(self.warehouse.window_type)
        self.cb_win.currentTextChanged.connect(self._on_update)
        fl_vent.addRow("Ventana:", self.cb_win)

        self.sp_win_count = QSpinBox()
        self.sp_win_count.setRange(0, 30)
        self.sp_win_count.setValue(self.warehouse.window_count)
        self.sp_win_count.valueChanged.connect(self._on_update)
        fl_vent.addRow("Cant. Ventanas:", self.sp_win_count)

        self.cb_win_facade = QComboBox()
        self.cb_win_facade.addItem("Fachada Norte", "Norte")
        self.cb_win_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_win_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_win_facade.addItem("Fachada Oriente", "Oriente")
        self.cb_win_facade.addItem("Todas las Fachadas", "Todas")
        idx = self.cb_win_facade.findData(self.warehouse.window_facade)
        if idx >= 0:
            self.cb_win_facade.setCurrentIndex(idx)
        self.cb_win_facade.currentIndexChanged.connect(self._on_update)
        fl_vent.addRow("Muro Receptor Ventanas:", self.cb_win_facade)

        self.sp_win_sill = QDoubleSpinBox()
        self.sp_win_sill.setRange(0.5, 10.0)
        self.sp_win_sill.setValue(self.warehouse.window_sill_height)
        self.sp_win_sill.valueChanged.connect(self._on_update)
        fl_vent.addRow("Antepecho Ventana (m):", self.sp_win_sill)

        self.cb_louver = QComboBox()
        self.cb_louver.addItems(self.catalog.get_list("LouverTypes"))
        if self.warehouse.louver_type in self.catalog.get_list("LouverTypes"):
            self.cb_louver.setCurrentText(self.warehouse.louver_type)
        self.cb_louver.currentTextChanged.connect(self._on_update)
        fl_vent.addRow("Louver:", self.cb_louver)

        self.sp_louver_count = QSpinBox()
        self.sp_louver_count.setRange(0, 30)
        self.sp_louver_count.setValue(self.warehouse.louver_count)
        self.sp_louver_count.valueChanged.connect(self._on_update)
        fl_vent.addRow("Cant. Louvers:", self.sp_louver_count)

        self.cb_louver_facade = QComboBox()
        self.cb_louver_facade.addItem("Fachada Sur (Eje A)", "Sur")
        self.cb_louver_facade.addItem("Fachada Norte", "Norte")
        self.cb_louver_facade.addItem("Fachada Poniente (Eje 1)", "Poniente")
        self.cb_louver_facade.addItem("Fachada Oriente", "Oriente")
        idx = self.cb_louver_facade.findData(self.warehouse.louver_facade)
        if idx >= 0:
            self.cb_louver_facade.setCurrentIndex(idx)
        self.cb_louver_facade.currentIndexChanged.connect(self._on_update)
        fl_vent.addRow("Muro Receptor Louvers:", self.cb_louver_facade)

        form_layout.addWidget(gb_vent)
        form_layout.addStretch()

        return self._create_scroll_wrapper(content)

    def _create_puertas_page(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Card de Sembrado de Vanos y Elementos
        card_vanos = QFrame()
        card_vanos.setObjectName("cardPuertasVanos")
        card_vanos.setStyleSheet("""
            QFrame#cardPuertasVanos {
                background-color: #142233;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        layout_vanos = QVBoxLayout(card_vanos)
        layout_vanos.setContentsMargins(10, 10, 10, 10)
        layout_vanos.setSpacing(8)

        lbl_header = QLabel("SEMBRAR VANOS Y ELEMENTOS")
        lbl_header.setStyleSheet("""
            color: #FA6A36;
            font-size: 12px;
            font-weight: bold;
            border-bottom: 1.5px solid #FA6A36;
            padding-bottom: 4px;
            margin-bottom: 4px;
        """)
        layout_vanos.addWidget(lbl_header)

        self.lbl_puertas_batch_target = QLabel("Selecciona muros para habilitar")
        self.lbl_puertas_batch_target.setStyleSheet("font-size: 11px; color: #E65A28; font-weight: bold;")
        self.lbl_puertas_batch_target.setWordWrap(True)
        layout_vanos.addWidget(self.lbl_puertas_batch_target)

        btn_style = """
            QPushButton {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 7px 10px;
                font-weight: 600;
                font-size: 12px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #1E334D;
                border-color: #FF6E38;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                background-color: rgba(16, 26, 38, 0.5);
                color: #557086;
                border: 1px dashed #22374d;
            }
        """

        # 0. Herramienta exclusiva para Sistema Lámina / Panel: Convertir Panel a Todo Lámina (Sin Muro de Block)
        self.btn_puertas_full_sheet = QPushButton(" Convertir Panel a Todo Lámina (Sin Block)")
        self.btn_puertas_full_sheet.setIcon(get_lucide_icon("layers", "#38BDF8", 16))
        self.btn_puertas_full_sheet.setIconSize(QSize(16, 16))
        self.btn_puertas_full_sheet.setToolTip(
            "Convierte todo el panel seleccionado en lámina desde el firme, quitando la parte del muro de block (requerido para instalar Docks)"
        )
        self.btn_puertas_full_sheet.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_full_sheet.setStyleSheet("""
            QPushButton {
                background-color: rgba(14, 116, 144, 0.25);
                color: #38BDF8;
                border: 1.5px solid #0284C7;
                border-radius: 6px;
                padding: 7px 10px;
                font-weight: 700;
                font-size: 12px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: rgba(2, 132, 199, 0.40);
                border-color: #38BDF8;
                color: #FFFFFF;
            }
        """)
        self.btn_puertas_full_sheet.setVisible(False)
        self.btn_puertas_full_sheet.clicked.connect(self.batch_convert_full_sheet_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_full_sheet)

        # 1. Puerta de Emergencia
        self.btn_puertas_emergency = QPushButton(" Puerta de Emergencia")
        self.btn_puertas_emergency.setIcon(get_lucide_icon("door-open", "#CBD5E1", 16))
        self.btn_puertas_emergency.setIconSize(QSize(16, 16))
        self.btn_puertas_emergency.setToolTip("Emplaza puerta de emergencia metálica en los muros seleccionados")
        self.btn_puertas_emergency.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_emergency.setStyleSheet(btn_style)
        self.btn_puertas_emergency.setEnabled(False)
        self.btn_puertas_emergency.clicked.connect(self.batch_place_emergency_door_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_emergency)

        # 2. Cortina Seccional (Dock)
        self.btn_puertas_dock = QPushButton(" Cortina Seccional (Dock)")
        self.btn_puertas_dock.setIcon(get_lucide_icon("warehouse", "#CBD5E1", 16))
        self.btn_puertas_dock.setIconSize(QSize(16, 16))
        self.btn_puertas_dock.setToolTip("Emplaza andén con cortina seccional en todos los muros seleccionados")
        self.btn_puertas_dock.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_dock.setStyleSheet(btn_style)
        self.btn_puertas_dock.setEnabled(False)
        self.btn_puertas_dock.clicked.connect(self.batch_place_dock_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_dock)

        # 3. Cortina Rápida / Rampa
        self.btn_puertas_rapid = QPushButton(" Cortina Rápida / Rampa")
        self.btn_puertas_rapid.setIcon(get_lucide_icon("chevrons-up", "#CBD5E1", 16))
        self.btn_puertas_rapid.setIconSize(QSize(16, 16))
        self.btn_puertas_rapid.setToolTip("Emplaza cortina rápida (4.80×4.80m) en los muros seleccionados")
        self.btn_puertas_rapid.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_rapid.setStyleSheet(btn_style)
        self.btn_puertas_rapid.setEnabled(False)
        self.btn_puertas_rapid.clicked.connect(self.batch_place_rapid_door_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_rapid)

        # 4. Panel Knock-Out (KO)
        self.btn_puertas_ko = QPushButton(" Panel Knock-Out (KO)")
        self.btn_puertas_ko.setIcon(get_lucide_icon("square-dashed", "#CBD5E1", 16))
        self.btn_puertas_ko.setIconSize(QSize(16, 16))
        self.btn_puertas_ko.setToolTip("Emplaza panel knock-out en los muros seleccionados")
        self.btn_puertas_ko.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_ko.setStyleSheet(btn_style)
        self.btn_puertas_ko.setEnabled(False)
        self.btn_puertas_ko.clicked.connect(self.batch_place_knockout_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_ko)

        # 4.1 Dock Leveler (Rampa Niveladora - Host: Firme)
        self.btn_puertas_dock_leveler = QPushButton(" Dock Leveler (Rampa Niveladora)")
        self.btn_puertas_dock_leveler.setIcon(get_lucide_icon("layers", "#CBD5E1", 16))
        self.btn_puertas_dock_leveler.setIconSize(QSize(16, 16))
        self.btn_puertas_dock_leveler.setToolTip("Emplaza Dock Leveler en el firme, alineado al centro de los muros seleccionados")
        self.btn_puertas_dock_leveler.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_dock_leveler.setStyleSheet(btn_style)
        self.btn_puertas_dock_leveler.setEnabled(False)
        self.btn_puertas_dock_leveler.clicked.connect(self.batch_place_dock_leveler_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_dock_leveler)

        # 4.2 KO de Dock Leveler (Host: Firme)
        self.btn_puertas_dock_leveler_ko = QPushButton(" KO de Dock Leveler")
        self.btn_puertas_dock_leveler_ko.setIcon(get_lucide_icon("square-dashed", "#EF4444", 16))
        self.btn_puertas_dock_leveler_ko.setIconSize(QSize(16, 16))
        self.btn_puertas_dock_leveler_ko.setToolTip("Emplaza KO de Dock Leveler en el firme, alineado al centro de los muros seleccionados")
        self.btn_puertas_dock_leveler_ko.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_dock_leveler_ko.setStyleSheet(btn_style)
        self.btn_puertas_dock_leveler_ko.setEnabled(False)
        self.btn_puertas_dock_leveler_ko.clicked.connect(self.batch_place_dock_leveler_ko_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_dock_leveler_ko)

        # 5. Ventana (Definir Altura...)
        self.btn_puertas_window = QPushButton(" Ventana (Definir Altura...)")
        self.btn_puertas_window.setIcon(get_lucide_icon("app-window", "#CBD5E1", 16))
        self.btn_puertas_window.setIconSize(QSize(16, 16))
        self.btn_puertas_window.setToolTip("Define antepecho y emplaza ventanas en todos los muros seleccionados")
        self.btn_puertas_window.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_window.setStyleSheet(btn_style)
        self.btn_puertas_window.setEnabled(False)
        self.btn_puertas_window.clicked.connect(self.batch_place_window_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_window)

        # 6. Extractor de Muro
        self.btn_puertas_extractor = QPushButton(" Extractor de Muro")
        self.btn_puertas_extractor.setIcon(get_lucide_icon("fan", "#CBD5E1", 16))
        self.btn_puertas_extractor.setIconSize(QSize(16, 16))
        self.btn_puertas_extractor.setToolTip("Define altura y emplaza extractores de muro en los muros seleccionados")
        self.btn_puertas_extractor.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_extractor.setStyleSheet(btn_style)
        self.btn_puertas_extractor.setEnabled(False)
        self.btn_puertas_extractor.clicked.connect(self.batch_place_extractor_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_extractor)

        # 7. Quitar Vanos en Seleccionados
        self.btn_puertas_clear = QPushButton(" Quitar Vanos en Seleccionados")
        self.btn_puertas_clear.setIcon(get_lucide_icon("trash-2", "#EF4444", 16))
        self.btn_puertas_clear.setIconSize(QSize(16, 16))
        self.btn_puertas_clear.setToolTip("Quita todos los vanos asignados a los muros seleccionados")
        self.btn_puertas_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_clear.setStyleSheet("""
            QPushButton {
                background-color: rgba(239, 68, 68, 0.15);
                color: #EF4444;
                border: 1px solid #EF4444;
                border-radius: 6px;
                padding: 7px 10px;
                font-weight: 600;
                font-size: 12px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: rgba(239, 68, 68, 0.28);
                border-color: #F87171;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                background-color: rgba(239, 68, 68, 0.05);
                color: #7F1D1D;
                border: 1px dashed rgba(239, 68, 68, 0.2);
            }
        """)
        self.btn_puertas_clear.setEnabled(False)
        self.btn_puertas_clear.clicked.connect(self.batch_clear_openings_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_clear)

        # 8. Herramienta de Edición de Posición Horizontal en Elevación (Activa solo al seleccionar 1 muro con vano insertado)
        self.btn_puertas_edit_position = QPushButton(" Editar Ubicación de Vano en Muro")
        self.btn_puertas_edit_position.setIcon(get_lucide_icon("move-horizontal", "#38BDF8", 16))
        self.btn_puertas_edit_position.setIconSize(QSize(16, 16))
        self.btn_puertas_edit_position.setToolTip(
            "Abre el editor interno en elevación para ajustar interactivamente la ubicación horizontal del vano sobre el muro seleccionado."
        )
        self.btn_puertas_edit_position.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_puertas_edit_position.setStyleSheet("""
            QPushButton {
                background-color: rgba(56, 189, 248, 0.15);
                color: #38BDF8;
                border: 1.5px solid #0284C7;
                border-radius: 6px;
                padding: 7px 10px;
                font-weight: 700;
                font-size: 12px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: rgba(56, 189, 248, 0.30);
                border-color: #38BDF8;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                background-color: rgba(16, 26, 38, 0.5);
                color: #557086;
                border: 1px dashed #22374d;
            }
        """)
        self.btn_puertas_edit_position.setEnabled(False)
        self.btn_puertas_edit_position.clicked.connect(self.open_wall_opening_editor_requested.emit)
        layout_vanos.addWidget(self.btn_puertas_edit_position)

        layout.addWidget(card_vanos)

        # Guía de Uso
        gb_help = QGroupBox("Instrucciones")
        gb_help.setStyleSheet("""
            QGroupBox {
                background-color: #142233;
                border: 1px solid #254467;
                border-radius: 8px;
                margin-top: 18px;
                padding: 10px;
                font-weight: bold;
                font-size: 11px;
                color: #BFD1E5;
            }
        """)
        fl_help = QVBoxLayout(gb_help)
        fl_help.setSpacing(6)
        lbl_help_1 = QLabel("1. Haz clic sobre los muros en la vista 3D en perspectiva para seleccionarlos.")
        lbl_help_1.setStyleSheet("color: #94A3B8; font-size: 11px;")
        lbl_help_1.setWordWrap(True)
        lbl_help_2 = QLabel("2. Mantén la tecla Shift presionada mientras haces clic para multiselección.")
        lbl_help_2.setStyleSheet("color: #94A3B8; font-size: 11px;")
        lbl_help_2.setWordWrap(True)
        lbl_help_3 = QLabel("3. Haz clic en la herramienta deseada arriba para sembrar o quitar los vanos o dock levelers (host en el firme, alineados al centro del muro).")
        lbl_help_3.setStyleSheet("color: #94A3B8; font-size: 11px;")
        lbl_help_3.setWordWrap(True)
        fl_help.addWidget(lbl_help_1)
        fl_help.addWidget(lbl_help_2)
        fl_help.addWidget(lbl_help_3)
        layout.addWidget(gb_help)

        layout.addStretch()
        return self._create_scroll_wrapper(content)

    def update_puertas_selection_ui(self, count: int, wall_ids: list):
        """Actualiza el estado de la página Puertas según la cantidad de muros seleccionados en el viewport 3D."""
        self._selected_wall_ids_cache = list(wall_ids or [])
        has_walls = (count > 0)
        if hasattr(self, 'lbl_puertas_batch_target'):
            if has_walls:
                ids_preview = ", ".join(wall_ids[:3])
                if len(wall_ids) > 3:
                    ids_preview += f" (+{len(wall_ids)-3} más)"
                self.lbl_puertas_batch_target.setText(f"{count} muro(s) seleccionado(s):\n{ids_preview}")
                self.lbl_puertas_batch_target.setStyleSheet("font-size: 11px; color: #10B981; font-weight: bold;")
            else:
                self.lbl_puertas_batch_target.setText("Selecciona muros para habilitar")
                self.lbl_puertas_batch_target.setStyleSheet("font-size: 11px; color: #E65A28; font-weight: bold;")

        for btn_name in ('btn_puertas_emergency', 'btn_puertas_dock', 'btn_puertas_rapid',
                        'btn_puertas_ko', 'btn_puertas_dock_leveler', 'btn_puertas_dock_leveler_ko',
                        'btn_puertas_window', 'btn_puertas_extractor', 'btn_puertas_clear'):
            btn = getattr(self, btn_name, None)
            if btn:
                btn.setEnabled(has_walls)

        # Habilitar Editor de Ubicación SOLO cuando se seleccione 1 muro que ya tenga al menos un vano insertado
        has_wall_with_opening = False
        if count == 1 and self.warehouse and wall_ids:
            target_wid = wall_ids[0]
            placed_ops = getattr(self.warehouse, 'placed_wall_openings', []) or []
            has_wall_with_opening = any(op.get("wall_id") == target_wid for op in placed_ops)

        if hasattr(self, 'btn_puertas_edit_position') and self.btn_puertas_edit_position:
            self.btn_puertas_edit_position.setEnabled(has_wall_with_opening)
            if has_wall_with_opening:
                self.btn_puertas_edit_position.setToolTip(f"Editar ubicación de vano(s) en el muro seleccionado ({wall_ids[0]})")
            else:
                if count == 1:
                    self.btn_puertas_edit_position.setToolTip("El muro seleccionado no tiene ningún vano insertado.")
                else:
                    self.btn_puertas_edit_position.setToolTip("Selecciona un solo muro con vano insertado para habilitar el editor de ubicación.")

        if hasattr(self, 'btn_puertas_full_sheet') and self.btn_puertas_full_sheet:
            ws_low = str(getattr(self.warehouse, 'wall_system', 'tilt')).lower() if self.warehouse else 'tilt'
            is_lam_sys = ("tilt" not in ws_low) and ("precast" not in ws_low)
            show_full_sheet_tool = bool(is_lam_sys and has_walls)
            self.btn_puertas_full_sheet.setVisible(show_full_sheet_tool)
            self.btn_puertas_full_sheet.setEnabled(show_full_sheet_tool)
            if show_full_sheet_tool and self.warehouse and hasattr(self.warehouse, 'is_wall_full_sheet'):
                all_full = bool(wall_ids) and all(self.warehouse.is_wall_full_sheet(wid) for wid in wall_ids)
                if all_full:
                    self.btn_puertas_full_sheet.setText(" Restaurar Muro de Block en Panel")
                    self.btn_puertas_full_sheet.setIcon(get_lucide_icon("refresh-cw", "#F59E0B", 16))
                    self.btn_puertas_full_sheet.setToolTip("Restaura la parte inferior de muro de block en los paneles seleccionados")
                else:
                    self.btn_puertas_full_sheet.setText(" Convertir Panel a Todo Lámina (Sin Block)")
                    self.btn_puertas_full_sheet.setIcon(get_lucide_icon("layers", "#38BDF8", 16))
                    self.btn_puertas_full_sheet.setToolTip(
                        "Convierte todo el panel seleccionado en lámina desde el firme, quitando la parte del muro de block (requerido para instalar Docks)"
                    )

    def _create_pluvials_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        gb_gut = QGroupBox("Canalones & Bajadas Pluviales")
        fl_gut = QFormLayout(gb_gut)

        self.cb_gutter = QComboBox()
        self.cb_gutter.addItems(self.catalog.get_list("GutterTypes"))
        if self.warehouse.gutter_type in self.catalog.get_list("GutterTypes"):
            self.cb_gutter.setCurrentText(self.warehouse.gutter_type)
        self.cb_gutter.currentTextChanged.connect(self._on_update)
        fl_gut.addRow("Tipo Canalón:", self.cb_gutter)

        self.sp_gutter_depth = QDoubleSpinBox()
        self.sp_gutter_depth.setRange(0.10, 1.50)
        self.sp_gutter_depth.setValue(self.warehouse.gutter_depth)
        self.sp_gutter_depth.setSingleStep(0.05)
        self.sp_gutter_depth.valueChanged.connect(self._on_update)
        fl_gut.addRow("Profundidad (m):", self.sp_gutter_depth)

        self.cb_bap = QComboBox()
        self.cb_bap.addItems(self.catalog.get_list("BAPTypes"))
        if self.warehouse.bap_type in self.catalog.get_list("BAPTypes"):
            self.cb_bap.setCurrentText(self.warehouse.bap_type)
        self.cb_bap.currentTextChanged.connect(self._on_update)
        fl_gut.addRow("Tipo BAP:", self.cb_bap)

        lbl_bap_loc = QLabel("En cada eje de columna (Norte y Sur)")
        lbl_bap_loc.setStyleSheet("color: #6990AB; font-size: 11px; font-weight: 600;")
        fl_gut.addRow("Ubicación BAP:", lbl_bap_loc)

        form_layout.addWidget(gb_gut)
        form_layout.addStretch()

        return self._create_scroll_wrapper(content)

    def _create_earthwork_page(self):
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(10)

        # 1. Firme (Losa / Pavimento) - 2 Parámetros: Tipo y Espesor
        gb_firme = QGroupBox("Firme (Losa / Pavimento)")
        fl_firme = QFormLayout(gb_firme)
        fl_firme.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_firme.setVerticalSpacing(8)

        self.cb_firme_type = self._setup_full_width_combo(QComboBox())
        self.cb_firme_type.addItems(["Concreto", "Pavimento", "Pavimento de Concreto"])
        current_firme = getattr(self.warehouse, 'firme_type', "Concreto")
        if current_firme in ["Concreto", "Pavimento", "Pavimento de Concreto"]:
            self.cb_firme_type.setCurrentText(current_firme)
        self.cb_firme_type.currentTextChanged.connect(self._on_update)
        fl_firme.addRow("Tipo de Firme:", self.cb_firme_type)

        self.sp_firme_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_firme_thick.setRange(0.00, 1.00)
        self.sp_firme_thick.setSpecialValueText("0.00 m (Sin firme)")
        self.sp_firme_thick.setToolTip("Espesor de firme. 0.00 m omite la capa de firme.")
        self.sp_firme_thick.setSingleStep(0.01)
        self.sp_firme_thick.setDecimals(2)
        self.sp_firme_thick.setSuffix(" m")
        self.sp_firme_thick.setValue(getattr(self.warehouse, 'firme_thickness', 0.15))
        self.sp_firme_thick.valueChanged.connect(self._on_update)
        fl_firme.addRow("Espesor Firme:", self.sp_firme_thick)

        form_layout.addWidget(gb_firme)

        # 2. Capas de Terracería Subyacentes (Base, Sub-base, Sub-rasante) - 3 Parámetros de espesor (0 = sin capa)
        gb_layers = QGroupBox("Capas de Terracería Subyacentes")
        fl_layers = QFormLayout(gb_layers)
        fl_layers.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_layers.setVerticalSpacing(8)

        self.sp_base_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_base_thick.setRange(0.00, 1.50)
        self.sp_base_thick.setSpecialValueText("0.00 m (Sin base)")
        self.sp_base_thick.setToolTip("Espesor de base. 0.00 m omite esta capa.")
        self.sp_base_thick.setSingleStep(0.01)
        self.sp_base_thick.setDecimals(2)
        self.sp_base_thick.setSuffix(" m")
        self.sp_base_thick.setValue(getattr(self.warehouse, 'base_thickness', 0.20))
        self.sp_base_thick.valueChanged.connect(self._on_update)
        fl_layers.addRow("Espesor Base:", self.sp_base_thick)

        self.sp_subbase_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_subbase_thick.setRange(0.00, 1.50)
        self.sp_subbase_thick.setSpecialValueText("0.00 m (Sin sub-base)")
        self.sp_subbase_thick.setToolTip("Espesor de sub-base. 0.00 m omite esta capa.")
        self.sp_subbase_thick.setSingleStep(0.01)
        self.sp_subbase_thick.setDecimals(2)
        self.sp_subbase_thick.setSuffix(" m")
        self.sp_subbase_thick.setValue(getattr(self.warehouse, 'subbase_thickness', 0.20))
        self.sp_subbase_thick.valueChanged.connect(self._on_update)
        fl_layers.addRow("Espesor Sub-base:", self.sp_subbase_thick)

        self.sp_subrasante_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_subrasante_thick.setRange(0.00, 2.00)
        self.sp_subrasante_thick.setSpecialValueText("0.00 m (Sin sub-rasante)")
        self.sp_subrasante_thick.setToolTip("Espesor de sub-rasante. 0.00 m omite esta capa.")
        self.sp_subrasante_thick.setSingleStep(0.01)
        self.sp_subrasante_thick.setDecimals(2)
        self.sp_subrasante_thick.setSuffix(" m")
        self.sp_subrasante_thick.setValue(getattr(self.warehouse, 'subrasante_thickness', 0.30))
        self.sp_subrasante_thick.valueChanged.connect(self._on_update)
        fl_layers.addRow("Espesor Sub-rasante:", self.sp_subrasante_thick)

        form_layout.addWidget(gb_layers)

        # 3. Resumen y Visualización de Corte
        gb_preview = QGroupBox("Estratigrafía en Corte (Hatch CAD)")
        v_prev = QVBoxLayout(gb_preview)
        v_prev.setContentsMargins(8, 12, 8, 8)
        v_prev.setSpacing(6)

        self.lbl_earthwork_total = QLabel()
        init_tot = getattr(self.warehouse, 'firme_thickness', 0.15) + getattr(self.warehouse, 'base_thickness', 0.20) + getattr(self.warehouse, 'subbase_thickness', 0.20) + getattr(self.warehouse, 'subrasante_thickness', 0.30)
        self.lbl_earthwork_total.setText(f"<b>Espesor Total Estrato:</b> {init_tot:.2f} m ({int(round(init_tot*100))} cm)")
        self.lbl_earthwork_total.setStyleSheet("""
            QLabel {
                background-color: #101A26;
                color: #38BDF8;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 6px 10px;
                font-weight: bold;
                font-size: 11px;
            }
        """)
        v_prev.addWidget(self.lbl_earthwork_total)

        self.earthwork_preview = EarthworkPreviewWidget(self)
        v_prev.addWidget(self.earthwork_preview)

        form_layout.addWidget(gb_preview)
        form_layout.addStretch()

        return self._create_scroll_wrapper(content)


    # ==============================================================
    # PÁGINA: CUARTOS EXTERIORES (NAVE BLOQUEADA)
    # ==============================================================
    def _create_interiores_page(self):
        """Página del panel lateral para Gestión y Cuantificación de Cuartos Interiores"""
        content = QWidget()
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(12)

        # 1. Tarjeta informativa
        card_info = QFrame()
        card_info.setStyleSheet("""
            QFrame {
                background-color: #101A26;
                border: 1.5px solid #0284C7;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        ci_layout = QVBoxLayout(card_info)
        ci_layout.setContentsMargins(8, 6, 8, 6)
        ci_layout.setSpacing(4)

        h_title = QHBoxLayout()
        h_title.setSpacing(6)
        lbl_lock_icon = QLabel()
        lbl_lock_icon.setPixmap(get_lucide_icon("door-open", "#0284C7", 16).pixmap(16, 16))
        h_title.addWidget(lbl_lock_icon)
        lbl_info_title = QLabel("CUARTOS INTERIORES DE LA NAVE")
        lbl_info_title.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 11px; letter-spacing: 0.5px;")
        h_title.addWidget(lbl_info_title, stretch=1)
        ci_layout.addLayout(h_title)

        lbl_desc = QLabel("Los cuartos interiores (Oficinas, Baños, Mezzanine, Cuarto eléctrico, Bodega, Cuarto general) solo se pueden colocar dentro del perímetro de la nave.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #89A4C7; font-size: 10px; line-height: 13px;")
        ci_layout.addWidget(lbl_desc)
        vbox.addWidget(card_info)

        # 2. Resumen y Tabla de Cuartos Interiores Colocados
        gb_rooms = QGroupBox("Cuartos Interiores Colocados")
        gb_layout = QVBoxLayout(gb_rooms)
        gb_layout.setContentsMargins(10, 14, 10, 10)
        gb_layout.setSpacing(8)

        metrics_row = QHBoxLayout()
        self.lbl_int_count = QLabel("Total: 0 cuartos")
        self.lbl_int_count.setStyleSheet("color: #38BDF8; font-weight: bold; font-size: 11px;")
        metrics_row.addWidget(self.lbl_int_count)

        self.lbl_int_area = QLabel("Área Total: 0.00 m²")
        self.lbl_int_area.setStyleSheet("color: #10B981; font-weight: bold; font-size: 11px;")
        metrics_row.addWidget(self.lbl_int_area)
        metrics_row.addStretch()
        gb_layout.addLayout(metrics_row)

        self.tbl_interior_rooms = QTableWidget()
        self.tbl_interior_rooms.setColumnCount(5)
        self.tbl_interior_rooms.setHorizontalHeaderLabels(["Nombre", "Medidas", "Área", "Posición", ""])
        self.tbl_interior_rooms.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_interior_rooms.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_interior_rooms.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_interior_rooms.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_interior_rooms.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_interior_rooms.verticalHeader().setVisible(False)
        self.tbl_interior_rooms.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_interior_rooms.setMaximumHeight(125)
        self.tbl_interior_rooms.setMinimumHeight(85)
        self.tbl_interior_rooms.setStyleSheet("""
            QTableWidget {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 6px;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #18283A;
                color: #89A4C7;
                font-weight: bold;
                border: 1px solid #254467;
                padding: 4px;
            }
        """)
        gb_layout.addWidget(self.tbl_interior_rooms)

        actions_row = QHBoxLayout()
        btn_clear_int = QPushButton(" Limpiar todos los cuartos")
        btn_clear_int.setIcon(get_lucide_icon("trash-2", "#EF4444", 13))
        btn_clear_int.setIconSize(QSize(13, 13))
        btn_clear_int.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #EF4444;
                border: 1px solid #7F1D1D;
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7F1D1D;
                color: #FFFFFF;
            }
        """)
        btn_clear_int.clicked.connect(self._clear_all_interior_rooms)
        actions_row.addWidget(btn_clear_int)
        actions_row.addStretch()
        gb_layout.addLayout(actions_row)
        vbox.addWidget(gb_rooms)

        # 3. Instrucciones
        gb_instr = QGroupBox("Guía Rápida")
        gi_layout = QVBoxLayout(gb_instr)
        gi_layout.setContentsMargins(8, 12, 8, 8)
        gi_layout.setSpacing(6)
        tips = [
            "• Arrastre desde la biblioteca derecha hacia el interior de la nave.",
            "• O presione '+ Insertar' y haga clic dentro de la nave.",
            "• Restricción: Los cuartos interiores solo se pueden colocar dentro de la nave.",
            "• En la planta, arrastre con el ratón para reposicionar.",
            "• Presione tecla 'R' para girar 90° el cuarto seleccionado.",
            "• Presione 'Supr' / 'Delete' para eliminar el cuarto seleccionado."
        ]
        for tip in tips:
            lbl_tip = QLabel(tip)
            lbl_tip.setWordWrap(True)
            lbl_tip.setStyleSheet("color: #89A4C7; font-size: 11px;")
            gi_layout.addWidget(lbl_tip)

        vbox.addWidget(gb_instr)

        # 4. Apagar Anotaciones
        gb_annot = QGroupBox("Anotaciones")
        ga_layout = QVBoxLayout(gb_annot)
        ga_layout.setContentsMargins(10, 14, 10, 10)
        ga_layout.setSpacing(8)

        lbl_annot_hint = QLabel("Encienda o apague las anotaciones en el plano:")
        lbl_annot_hint.setWordWrap(True)
        lbl_annot_hint.setStyleSheet("color: #89A4C7; font-size: 11px;")
        ga_layout.addWidget(lbl_annot_hint)

        btn_grid_layout = QGridLayout()
        btn_grid_layout.setSpacing(6)

        btn_toggle_style = """
            QPushButton {
                background-color: #1E293B;
                color: #64748B;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 7px 10px;
                font-weight: bold;
                font-size: 11px;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #243447;
                border-color: #38BDF8;
                color: #CBD5E1;
            }
            QPushButton:checked {
                background-color: #0284C7;
                color: #FFFFFF;
                border: 1px solid #38BDF8;
            }
            QPushButton:checked:hover {
                background-color: #0369A1;
                border-color: #7DD3FC;
            }
        """

        self.btn_toggle_grids_int = QPushButton(" Grids")
        self.btn_toggle_grids_int.setIcon(get_lucide_icon("grid", "#CBD5E1", 13))
        self.btn_toggle_grids_int.setIconSize(QSize(13, 13))
        self.btn_toggle_grids_int.setCheckable(True)
        self.btn_toggle_grids_int.setChecked(True)
        self.btn_toggle_grids_int.setStyleSheet(btn_toggle_style)
        self.btn_toggle_grids_int.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("grids", chk))

        self.btn_toggle_cotas_int = QPushButton(" Cotas")
        self.btn_toggle_cotas_int.setIcon(get_lucide_icon("ruler", "#CBD5E1", 13))
        self.btn_toggle_cotas_int.setIconSize(QSize(13, 13))
        self.btn_toggle_cotas_int.setCheckable(True)
        self.btn_toggle_cotas_int.setChecked(True)
        self.btn_toggle_cotas_int.setStyleSheet(btn_toggle_style)
        self.btn_toggle_cotas_int.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("cotas", chk))

        self.btn_toggle_elev_int = QPushButton(" Elevaciones")
        self.btn_toggle_elev_int.setIcon(get_lucide_icon("compass", "#CBD5E1", 13))
        self.btn_toggle_elev_int.setIconSize(QSize(13, 13))
        self.btn_toggle_elev_int.setCheckable(True)
        self.btn_toggle_elev_int.setChecked(False)
        self.btn_toggle_elev_int.setStyleSheet(btn_toggle_style)
        self.btn_toggle_elev_int.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("elevaciones", chk))

        self.btn_toggle_sec_int = QPushButton(" Secciones")
        self.btn_toggle_sec_int.setIcon(get_lucide_icon("split", "#CBD5E1", 13))
        self.btn_toggle_sec_int.setIconSize(QSize(13, 13))
        self.btn_toggle_sec_int.setCheckable(True)
        self.btn_toggle_sec_int.setChecked(False)
        self.btn_toggle_sec_int.setStyleSheet(btn_toggle_style)
        self.btn_toggle_sec_int.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("secciones", chk))

        btn_grid_layout.addWidget(self.btn_toggle_grids_int, 0, 0)
        btn_grid_layout.addWidget(self.btn_toggle_cotas_int, 0, 1)
        btn_grid_layout.addWidget(self.btn_toggle_elev_int, 1, 0)
        btn_grid_layout.addWidget(self.btn_toggle_sec_int, 1, 1)
        ga_layout.addLayout(btn_grid_layout)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)
        quick_btn_style = """
            QPushButton {
                background-color: #0F172A;
                color: #89A4C7;
                border: 1px solid #1E293B;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """
        btn_all_on = QPushButton(" Mostrar Todas")
        btn_all_on.setIcon(get_lucide_icon("eye", "#38BDF8", 12))
        btn_all_on.setIconSize(QSize(12, 12))
        btn_all_on.setStyleSheet(quick_btn_style)
        btn_all_on.clicked.connect(lambda: [b.setChecked(True) for b in [self.btn_toggle_grids_int, self.btn_toggle_cotas_int, self.btn_toggle_elev_int, self.btn_toggle_sec_int]])

        btn_all_off = QPushButton(" Apagar Todas")
        btn_all_off.setIcon(get_lucide_icon("eye-off", "#89A4C7", 12))
        btn_all_off.setIconSize(QSize(12, 12))
        btn_all_off.setStyleSheet(quick_btn_style)
        btn_all_off.clicked.connect(lambda: [b.setChecked(False) for b in [self.btn_toggle_grids_int, self.btn_toggle_cotas_int, self.btn_toggle_elev_int, self.btn_toggle_sec_int]])

        quick_row.addWidget(btn_all_on)
        quick_row.addWidget(btn_all_off)
        ga_layout.addLayout(quick_row)

        vbox.addWidget(gb_annot)
        vbox.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def refresh_interior_rooms_table(self):
        """Actualiza los datos de la tabla de cuartos interiores"""
        if not hasattr(self, 'tbl_interior_rooms') or not self.warehouse:
            return

        rooms = getattr(self.warehouse, 'interior_rooms', [])
        self.tbl_interior_rooms.setRowCount(len(rooms))
        total_area = 0.0

        for r_idx, room in enumerate(rooms):
            r_id = room.get("id", "")
            name = room.get("name", "Cuarto Interior")
            w_m = float(room.get("width_m", 0.0))
            l_m = float(room.get("length_m", 0.0))
            x_m = float(room.get("x_m", 0.0))
            y_m = float(room.get("y_m", 0.0))
            area = w_m * l_m
            dim_str = f"{w_m:.2f} × {l_m:.2f} m"
            total_area += area

            item_name = QTableWidgetItem(name)
            item_name.setFlags(item_name.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_dims = QTableWidgetItem(dim_str)
            item_dims.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_dims.setFlags(item_dims.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_area = QTableWidgetItem(f"{area:.1f} m²")
            item_area.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_area.setFlags(item_area.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_pos = QTableWidgetItem(f"({x_m:.1f}, {y_m:.1f})")
            item_pos.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_pos.setFlags(item_pos.flags() & ~Qt.ItemFlag.ItemIsEditable)

            btn_del = QPushButton()
            btn_del.setIcon(get_lucide_icon("trash-2", "#EF4444", 12))
            btn_del.setIconSize(QSize(12, 12))
            btn_del.setToolTip("Eliminar cuarto")
            btn_del.setFixedSize(22, 22)
            btn_del.setStyleSheet("""
                QPushButton {
                    background-color: #254467;
                    color: #EF4444;
                    border: none;
                    border-radius: 3px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #EF4444;
                    color: #FFFFFF;
                }
            """)
            btn_del.clicked.connect(lambda checked, rid=r_id: self._remove_interior_room(rid))

            cell_widget = QWidget()
            c_layout = QHBoxLayout(cell_widget)
            c_layout.setContentsMargins(0, 0, 0, 0)
            c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c_layout.addWidget(btn_del)

            self.tbl_interior_rooms.setItem(r_idx, 0, item_name)
            self.tbl_interior_rooms.setItem(r_idx, 1, item_dims)
            self.tbl_interior_rooms.setItem(r_idx, 2, item_area)
            self.tbl_interior_rooms.setItem(r_idx, 3, item_pos)
            self.tbl_interior_rooms.setCellWidget(r_idx, 4, cell_widget)

        self.lbl_int_count.setText(f"Total: {len(rooms)} cuartos")
        self.lbl_int_area.setText(f"Área Total: {total_area:.2f} m²")

    def _remove_interior_room(self, room_id: str):
        if self.warehouse:
            self.warehouse.remove_interior_room(room_id)
            self.refresh_interior_rooms_table()
            self.params_changed.emit()

    def _clear_all_interior_rooms(self):
        if self.warehouse:
            self.warehouse.clear_interior_rooms()
            self.refresh_interior_rooms_table()
            self.params_changed.emit()

    def _create_auto_page(self):
        """Página del panel lateral para el Modo Auto (Modelado Autónomo desde Planos)."""
        content = QWidget()
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(10)

        card_info = QFrame()
        card_info.setStyleSheet("""
            QFrame {
                background: rgba(230, 90, 40, 0.08);
                border: 1px solid rgba(230, 90, 40, 0.35);
                border-radius: 8px;
                padding: 8px;
            }
        """)
        info_l = QVBoxLayout(card_info)
        info_l.setContentsMargins(6, 6, 6, 6)
        info_l.setSpacing(4)
        lbl_head = QLabel("🤖 <b>Modelado Autónomo (Auto)</b>")
        lbl_head.setStyleSheet("color: #E65A28; font-size: 12px; font-weight: bold;")
        info_l.addWidget(lbl_head)
        lbl_desc = QLabel("Importe planos en formato PDF para escanear y generar automáticamente el modelo de la nave con sus ejes, cotas y niveles ajustados a la información de los planos.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        info_l.addWidget(lbl_desc)
        vbox.addWidget(card_info)

        btn_open = QPushButton("⚡ Abrir Display de Planos Auto")
        btn_open.setFixedHeight(40)
        btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1.5px solid #FF7744;
                border-radius: 6px;
                font-weight: bold;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background-color: #FF6633;
                border-color: #FFAA88;
            }
        """)
        btn_open.clicked.connect(self.open_auto_requested.emit)
        vbox.addWidget(btn_open)

        vbox.addStretch()
        return self._create_scroll_wrapper(content)

    def _create_dibujo_page(self):
        """Página interactiva para herramientas de Dibujo (Región, Línea, Texto y Compartir a Plano)
        con estilos de línea y regiones oficiales extraídos de Revit HMO y texto estándar 2.50mm."""
        content = QWidget()
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(8)

        # 1. Tarjeta informativa
        card_info = QFrame()
        card_info.setStyleSheet("""
            QFrame {
                background: rgba(2, 132, 199, 0.08);
                border: 1px solid rgba(2, 132, 199, 0.35);
                border-radius: 8px;
                padding: 6px;
            }
        """)
        info_layout = QVBoxLayout(card_info)
        info_layout.setContentsMargins(6, 6, 6, 6)
        info_layout.setSpacing(3)
        lbl_head = QLabel("✏️ <b>Módulo de Dibujo y Anotaciones (Revit)</b>")
        lbl_head.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        info_layout.addWidget(lbl_head)
        lbl_desc = QLabel("Trace regiones de relleno, líneas con estilos HMO y textos estandarizados (2.50 mm). Seleccione un elemento y pulse <b>'Compartir'</b> para enviarlo al plano oficial.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #94A3B8; font-size: 10.5px; border: none; background: transparent;")
        info_layout.addWidget(lbl_desc)
        vbox.addWidget(card_info)

        # 2. Selector Principal de Modo de Dibujo
        lbl_tools = QLabel("Herramienta de Anotación:")
        lbl_tools.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 12px;")
        vbox.addWidget(lbl_tools)

        tools_box = QHBoxLayout()
        tools_box.setSpacing(6)

        self.btn_draw_region = QPushButton("⬛ Región")
        self.btn_draw_line = QPushButton("↗ Línea")
        self.btn_draw_text = QPushButton("🔤 Texto")
        self.btn_draw_select = QPushButton("🖱 Selección")

        self.draw_tool_buttons = {
            "region": self.btn_draw_region,
            "line": self.btn_draw_line,
            "text": self.btn_draw_text,
            "select": self.btn_draw_select,
        }

        for tname, btn in self.draw_tool_buttons.items():
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.clicked.connect(lambda checked, t=tname: self._on_draw_tool_btn_clicked(t))
            tools_box.addWidget(btn)

        self.btn_draw_select.setChecked(True)
        self._update_draw_tool_button_styles("select")
        vbox.addLayout(tools_box)

        # -------------------------------------------------------------
        # 3. Galería de Trazo Revit (Draw Palette)
        # -------------------------------------------------------------
        self.box_draw_shapes = QWidget()
        box_shapes_layout = QVBoxLayout(self.box_draw_shapes)
        box_shapes_layout.setContentsMargins(0, 4, 0, 0)
        box_shapes_layout.setSpacing(4)

        lbl_gallery = QLabel("Galería de Trazo (Revit Draw):")
        lbl_gallery.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        box_shapes_layout.addWidget(lbl_gallery)

        shape_row = QHBoxLayout()
        shape_row.setSpacing(5)

        self.btn_shape_line = QPushButton("╱ Línea")
        self.btn_shape_rect = QPushButton("▭ Rectángulo")
        self.btn_shape_poly = QPushButton("⬡ Polígono")
        self.btn_shape_circle = QPushButton("◯ Círculo")

        self.draw_shape_buttons = {
            "line": self.btn_shape_line,
            "rect": self.btn_shape_rect,
            "polygon": self.btn_shape_poly,
            "circle": self.btn_shape_circle,
        }

        for sname, sbtn in self.draw_shape_buttons.items():
            sbtn.setCheckable(True)
            sbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            sbtn.setFixedHeight(28)
            sbtn.clicked.connect(lambda checked, s=sname: self._on_draw_shape_btn_clicked(s))
            shape_row.addWidget(sbtn)

        box_shapes_layout.addLayout(shape_row)
        self.box_draw_shapes.setVisible(False)
        vbox.addWidget(self.box_draw_shapes)

        # -------------------------------------------------------------
        # 4. Estilos de Línea de Revit (Line Styles - Sin nativas)
        # -------------------------------------------------------------
        self.box_line_style = QWidget()
        box_ls_layout = QVBoxLayout(self.box_line_style)
        box_ls_layout.setContentsMargins(0, 2, 0, 0)
        box_ls_layout.setSpacing(4)

        lbl_ls = QLabel("Estilo de Línea (Revit):")
        lbl_ls.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        box_ls_layout.addWidget(lbl_ls)

        self.combo_draw_line_style = QComboBox()
        raw_styles = self.catalog.get_list("LineStyles") if hasattr(self, 'catalog') and self.catalog else []
        filtered_styles = [s for s in raw_styles if not (s.startswith("<") and s.endswith(">"))]
        if not filtered_styles:
            filtered_styles = [
                "HMO_Continua_1_Black", "HMO_Continua_3_Black", "HMO_Continua_5_Black",
                "HMO_Demolish_1_Red", "HMO_Demolish_5_Red",
                "HMO_Hidden_1_Black", "HMO_Hidden_1_Gray", "HMO_Hidden_3_Black", "HMO_Hidden_5_Black",
                "HMO_BREAK_LINE", "HMO_LIFELINE"
            ]
        self.combo_draw_line_style.addItems(filtered_styles)
        self.combo_draw_line_style.setStyleSheet("""
            QComboBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 5px 8px;
                min-height: 24px;
                font-size: 11px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #101A26;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                border: 1px solid #3F6183;
            }
        """)
        self.lbl_ls_config_info = QLabel("Grosor: 1 | Patrón: Sólido | Color: Negro")
        self.lbl_ls_config_info.setStyleSheet("color: #38BDF8; font-size: 10px; font-style: italic; padding: 2px 4px;")
        self.combo_draw_line_style.currentTextChanged.connect(self._on_draw_line_style_combo_changed)
        box_ls_layout.addWidget(self.combo_draw_line_style)
        box_ls_layout.addWidget(self.lbl_ls_config_info)
        self.box_line_style.setVisible(False)
        vbox.addWidget(self.box_line_style)

        # -------------------------------------------------------------
        # 5. Regiones de Relleno (Filled Region Types de Revit)
        # -------------------------------------------------------------
        self.box_region_type = QWidget()
        box_rg_layout = QVBoxLayout(self.box_region_type)
        box_rg_layout.setContentsMargins(0, 2, 0, 0)
        box_rg_layout.setSpacing(4)

        lbl_rg = QLabel("Tipo de Región de Relleno (Revit):")
        lbl_rg.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        box_rg_layout.addWidget(lbl_rg)

        self.combo_draw_region_type = QComboBox()
        raw_regions = self.catalog.get_list("FilledRegionTypes") if hasattr(self, 'catalog') and self.catalog else []
        if not raw_regions:
            raw_regions = [
                "HMO_DIAGONAL CROSSHATCH (COARSE)", "HMO_Diagonal Down (Fine)",
                "HMO_CONCRETO", "HMO_SOLID_BLACK", "HMO_SOLID_GRAY",
                "HMO_TIERRA", "HMO_ARENA", "HMO_CROSSWALK", "HMO_AISLANTE"
            ]
        from PyQt6.QtGui import QIcon
        self.combo_draw_region_type.setIconSize(QSize(20, 20))
        for rname in raw_regions:
            swatch = create_hatch_pixmap(rname, color=QColor("#FFFFFF"), bg_color=QColor("#18283A"), size=24)
            self.combo_draw_region_type.addItem(QIcon(swatch), rname)
        self.combo_draw_region_type.setStyleSheet("""
            QComboBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 5px 8px;
                min-height: 24px;
                font-size: 11px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #101A26;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                border: 1px solid #3F6183;
            }
        """)
        self.lbl_rg_config_info = QLabel("Patrón: Diagonal Cruzado | Máscara: Sí")
        self.lbl_rg_config_info.setStyleSheet("color: #38BDF8; font-size: 10px; font-style: italic; padding: 2px 4px;")
        self.combo_draw_region_type.currentTextChanged.connect(self._on_draw_region_type_combo_changed)
        box_rg_layout.addWidget(self.combo_draw_region_type)
        box_rg_layout.addWidget(self.lbl_rg_config_info)
        self.box_region_type.setVisible(False)
        vbox.addWidget(self.box_region_type)

        # -------------------------------------------------------------
        # 6. Configuración de Texto (Estándar Único: 2.50 mm)
        # -------------------------------------------------------------
        self.box_text_config = QWidget()
        box_txt_layout = QVBoxLayout(self.box_text_config)
        box_txt_layout.setContentsMargins(0, 2, 0, 0)
        box_txt_layout.setSpacing(5)

        badge_row = QHBoxLayout()
        lbl_size_title = QLabel("Tamaño de Texto:")
        lbl_size_title.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        badge_row.addWidget(lbl_size_title)

        lbl_size_val = QLabel("2.50 mm (Estándar App / HMO - Bloqueado)")
        lbl_size_val.setStyleSheet("""
            QLabel {
                background-color: rgba(230, 90, 40, 0.15);
                color: #FF7744;
                border: 1px solid #E65A28;
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 10.5px;
                font-weight: bold;
            }
        """)
        badge_row.addWidget(lbl_size_val)
        badge_row.addStretch()
        box_txt_layout.addLayout(badge_row)

        lbl_tt = QLabel("Tipo de Texto (Revit Text Note):")
        lbl_tt.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: bold;")
        box_txt_layout.addWidget(lbl_tt)

        self.combo_draw_text_type = QComboBox()
        raw_texts = self.catalog.get_list("TextTypes") if hasattr(self, 'catalog') and self.catalog else []
        if not raw_texts:
            raw_texts = [
                "HMO_2.50mm_Arial Narrow_W0.85_Opaco",
                "HMO_2.50mm_Arial Narrow_W0.85_Transparente",
                "HMO_TEXT NOTE ESP-ENG_2.5mm"
            ]
        self.combo_draw_text_type.addItems(raw_texts)
        self.combo_draw_text_type.setStyleSheet("""
            QComboBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 5px 8px;
                min-height: 24px;
                font-size: 11px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #101A26;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                border: 1px solid #3F6183;
            }
        """)
        self.combo_draw_text_type.currentTextChanged.connect(self.draw_text_type_changed.emit)
        box_txt_layout.addWidget(self.combo_draw_text_type)
        self.box_text_config.setVisible(False)
        vbox.addWidget(self.box_text_config)

        # -------------------------------------------------------------
        # 7. Contenido / Etiqueta del Trazo
        # -------------------------------------------------------------
        self.lbl_note_content = QLabel("Contenido / Etiqueta:")
        self.lbl_note_content.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 11.5px; margin-top: 4px;")
        vbox.addWidget(self.lbl_note_content)

        self.txt_draw_label = QLineEdit()
        self.txt_draw_label.setPlaceholderText("Texto de anotación o descripción...")
        self.txt_draw_label.setText("Nota de diseño")
        self.txt_draw_label.setStyleSheet("""
            QLineEdit {
                background-color: #121E2C;
                color: #FFFFFF;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 10px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #E65A28;
            }
        """)
        self.txt_draw_label.textChanged.connect(self._on_draw_label_text_changed)
        vbox.addWidget(self.txt_draw_label)

        # Selector de color
        self.lbl_col = QLabel("Color de Trazo:")
        self.lbl_col.setStyleSheet("color: #94A3B8; font-size: 11px;")
        vbox.addWidget(self.lbl_col)

        color_row = QHBoxLayout()
        color_row.setSpacing(6)
        self._draw_color_buttons = []
        preset_colors = [
            ("#E65A28", "Naranja"),
            ("#0284C7", "Azul"),
            ("#10B981", "Verde"),
            ("#F59E0B", "Amarillo"),
            ("#EF4444", "Rojo"),
            ("#94A3B8", "Gris")
        ]
        self._current_draw_color = "#E65A28"

        for hex_code, col_name in preset_colors:
            cbtn = QPushButton()
            cbtn.setFixedSize(28, 28)
            cbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            cbtn.setToolTip(col_name)
            is_active = (hex_code == self._current_draw_color)
            border_str = "2.5px solid #FFFFFF" if is_active else "1px solid rgba(255,255,255,0.2)"
            cbtn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {hex_code};
                    border: {border_str};
                    border-radius: 14px;
                }}
            """)
            cbtn.clicked.connect(lambda _, c=hex_code: self._set_current_draw_color(c))
            color_row.addWidget(cbtn)
            self._draw_color_buttons.append((cbtn, hex_code))

        color_row.addStretch()
        vbox.addLayout(color_row)

        # Opciones adicionales: Flecha para línea
        self.chk_draw_arrow = QCheckBox("Línea con flecha en extremo")
        self.chk_draw_arrow.setChecked(False)
        self.chk_draw_arrow.setStyleSheet("color: #E2E8F0; font-size: 11px;")
        self.chk_draw_arrow.toggled.connect(self.draw_arrow_toggled.emit)
        self.chk_draw_arrow.setVisible(False)
        vbox.addWidget(self.chk_draw_arrow)

        # -------------------------------------------------------------
        # 8. Tabla de Anotaciones Creadas
        # -------------------------------------------------------------
        lbl_list = QLabel("Elementos Dibujados en el Proyecto:")
        lbl_list.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 12px; margin-top: 6px;")
        vbox.addWidget(lbl_list)

        self.table_annotations = QTableWidget(0, 3)
        self.table_annotations.setHorizontalHeaderLabels(["Tipo", "Descripción / Nota", "Destino"])
        self.table_annotations.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_annotations.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_annotations.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_annotations.verticalHeader().setVisible(False)
        self.table_annotations.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_annotations.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table_annotations.setMinimumHeight(110)
        self.table_annotations.setMaximumHeight(135)
        self.table_annotations.setStyleSheet("""
            QTableWidget {
                background-color: #0E1726;
                color: #FFFFFF;
                border: 1px solid #1E293B;
                border-radius: 6px;
                gridline-color: #1E293B;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #1A2634;
                color: #94A3B8;
                font-weight: bold;
                border: 1px solid #1E293B;
                padding: 4px;
            }
            QTableWidget::item:selected {
                background-color: #0284C7;
                color: #FFFFFF;
            }
        """)
        self.table_annotations.itemSelectionChanged.connect(self._on_annotation_table_selection_changed)
        vbox.addWidget(self.table_annotations)

        # 9. Botón Compartir (Se activa al seleccionar un elemento)
        self.btn_share_annot = QPushButton("Compartir")
        self.btn_share_annot.setFixedHeight(38)
        self.btn_share_annot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_share_annot.setEnabled(False)
        self.btn_share_annot.clicked.connect(self._on_share_annotation_clicked)
        vbox.addWidget(self.btn_share_annot)

        # Botones secundarios: Eliminar y Limpiar
        btn_action_box = QHBoxLayout()
        btn_action_box.setSpacing(8)

        self.btn_delete_annot = QPushButton("Eliminar Seleccionado")
        self.btn_delete_annot.setFixedHeight(32)
        self.btn_delete_annot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete_annot.setEnabled(False)
        self.btn_delete_annot.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #EF4444;
                border: 1px solid #EF4444;
                border-radius: 6px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover:enabled {
                background-color: #EF4444;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                border-color: #334155;
                color: #475569;
            }
        """)
        self.btn_delete_annot.clicked.connect(self._on_delete_annotation_clicked)
        btn_action_box.addWidget(self.btn_delete_annot)

        self.btn_clear_annots = QPushButton("Limpiar Todo")
        self.btn_clear_annots.setFixedHeight(32)
        self.btn_clear_annots.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_annots.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #94A3B8;
                border: 1px solid #334155;
                border-radius: 6px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #FFFFFF;
            }
        """)
        self.btn_clear_annots.clicked.connect(self._on_clear_annotations_clicked)
        btn_action_box.addWidget(self.btn_clear_annots)

        vbox.addLayout(btn_action_box)

        self._update_share_btn_state(None)
        self._current_draw_shape = "line"
        self._set_active_shape("line")

        vbox.addStretch()
        return self._create_scroll_wrapper(content)

    def _on_draw_tool_btn_clicked(self, tname: str):
        self._update_draw_tool_button_styles(tname)
        tool_val = None if tname == "select" else tname
        self.draw_tool_selected.emit(tool_val if tool_val else "")

        # Dynamic control visibility according to tool
        is_region = (tname == "region")
        is_line = (tname == "line")
        is_text = (tname == "text")
        is_draw = is_region or is_line

        if hasattr(self, 'box_draw_shapes'):
            self.box_draw_shapes.setVisible(is_draw)
        if hasattr(self, 'box_line_style'):
            self.box_line_style.setVisible(is_draw)
        if hasattr(self, 'box_region_type'):
            self.box_region_type.setVisible(is_region)
        if hasattr(self, 'box_text_config'):
            self.box_text_config.setVisible(is_text)
        if hasattr(self, 'chk_draw_arrow'):
            self.chk_draw_arrow.setVisible(is_line)

        if is_region:
            self._set_active_shape("rect")
            if hasattr(self, 'txt_draw_label'):
                self.txt_draw_label.setText("Región de Relleno")
        elif is_line:
            self._set_active_shape("line")
            if hasattr(self, 'txt_draw_label'):
                self.txt_draw_label.setText("Línea de detalle")
        elif is_text:
            if hasattr(self, 'txt_draw_label'):
                self.txt_draw_label.setText("Nota técnica")


    def _on_draw_line_style_combo_changed(self, style_name: str):
        cfg = {}
        if hasattr(self, 'catalog') and self.catalog:
            configs = self.catalog.get("LineStyleConfigs", {}) if hasattr(self.catalog, "get") else getattr(self.catalog, "catalog", {}).get("LineStyleConfigs", {})
            cfg = configs.get(style_name, {})
        if cfg and hasattr(self, 'lbl_ls_config_info'):
            w = cfg.get("weight", 1)
            pat = cfg.get("pattern", "SolidLine").replace("Line", "")
            lbl = cfg.get("label", style_name)
            self.lbl_ls_config_info.setText(f"Revit HMO: Grosor {w} | Patrón: {pat} | {lbl}")
        self.draw_line_style_changed.emit(style_name)

    def _on_draw_region_type_combo_changed(self, region_name: str):
        cfg = {}
        if hasattr(self, 'catalog') and self.catalog:
            configs = self.catalog.get("FilledRegionConfigs", {}) if hasattr(self.catalog, "get") else getattr(self.catalog, "catalog", {}).get("FilledRegionConfigs", {})
            cfg = configs.get(region_name, {})
        if cfg and hasattr(self, 'lbl_rg_config_info'):
            pat = cfg.get("foreground_pattern", "")
            mask = "Opaco (Máscara)" if cfg.get("masking", True) else "Transparente"
            lbl = cfg.get("label", region_name)
            self.lbl_rg_config_info.setText(f"Revit HMO: {pat} | {mask}")
        self.draw_region_type_changed.emit(region_name)

    def _on_draw_shape_btn_clicked(self, sname: str):
        self._set_active_shape(sname)
        self.draw_shape_changed.emit(sname)

    def _set_active_shape(self, sname: str):
        self._current_draw_shape = sname
        for name, btn in getattr(self, 'draw_shape_buttons', {}).items():
            btn.blockSignals(True)
            btn.setChecked(name == sname)
            btn.blockSignals(False)
            if name == sname:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #0284C7;
                        color: #FFFFFF;
                        border: 1px solid #38BDF8;
                        border-radius: 4px;
                        font-weight: bold;
                        font-size: 11px;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #121E2C;
                        color: #94A3B8;
                        border: 1px solid #254467;
                        border-radius: 4px;
                        font-weight: normal;
                        font-size: 11px;
                    }
                    QPushButton:hover {
                        border-color: #0284C7;
                        color: #FFFFFF;
                    }
                """)

    def _update_draw_tool_button_styles(self, active_tool: str):
        for tname, btn in getattr(self, 'draw_tool_buttons', {}).items():
            btn.blockSignals(True)
            btn.setChecked(tname == active_tool)
            btn.blockSignals(False)
            if tname == active_tool:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #E65A28;
                        color: #FFFFFF;
                        border: 1.5px solid #FF7744;
                        border-radius: 6px;
                        font-weight: bold;
                        font-size: 12px;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #121E2C;
                        color: #CBD5E1;
                        border: 1px solid #334155;
                        border-radius: 6px;
                        font-weight: normal;
                        font-size: 12px;
                    }
                    QPushButton:hover {
                        border-color: #E65A28;
                        color: #FFFFFF;
                    }
                """)

    def _on_draw_label_text_changed(self, text: str):
        self.draw_text_changed.emit(text)

    def _set_current_draw_color(self, hex_code: str):
        self._current_draw_color = hex_code
        for cbtn, code in getattr(self, '_draw_color_buttons', []):
            is_active = (code == hex_code)
            border_str = "2.5px solid #FFFFFF" if is_active else "1px solid rgba(255,255,255,0.2)"
            cbtn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {code};
                    border: {border_str};
                    border-radius: 14px;
                }}
            """)
        self.draw_color_changed.emit(hex_code)

    def refresh_annotations_table(self):
        """Actualiza la lista de anotaciones dibujadas en la tabla."""
        if not hasattr(self, 'table_annotations'):
            return
        wh = self.warehouse
        annots = getattr(wh, 'drawing_annotations', []) if wh else []

        self.table_annotations.blockSignals(True)
        self.table_annotations.setRowCount(len(annots))

        type_icons = {
            "region": ("⬛", "Región"),
            "line": ("↗", "Línea"),
            "text": ("🔤", "Texto")
        }

        selected_id = getattr(self, '_selected_annotation_id', None)
        selected_row = -1

        for r, annot in enumerate(annots):
            aid = annot.get("id", "")
            atype = annot.get("type", "region")
            icon_str, type_str = type_icons.get(atype, ("✏️", atype.capitalize()))
            txt = annot.get("text", "")
            shared = annot.get("shared_to_sheet", False)

            item_type = QTableWidgetItem(f"{icon_str} {type_str}")
            item_type.setData(Qt.ItemDataRole.UserRole, aid)
            item_type.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_txt = QTableWidgetItem(txt)
            item_txt.setData(Qt.ItemDataRole.UserRole, aid)

            status_str = "✓ En Plano" if shared else "👁 Solo Preview"
            item_status = QTableWidgetItem(status_str)
            item_status.setData(Qt.ItemDataRole.UserRole, aid)
            item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if shared:
                item_status.setForeground(QColor("#10B981"))
            else:
                item_status.setForeground(QColor("#94A3B8"))

            self.table_annotations.setItem(r, 0, item_type)
            self.table_annotations.setItem(r, 1, item_txt)
            self.table_annotations.setItem(r, 2, item_status)

            if aid == selected_id:
                selected_row = r

        self.table_annotations.blockSignals(False)

        if selected_row >= 0:
            self.table_annotations.selectRow(selected_row)
        else:
            self._update_share_btn_state(None)

    def _on_annotation_table_selection_changed(self):
        selected_items = self.table_annotations.selectedItems()
        if not selected_items:
            self._update_share_btn_state(None)
            self.annotation_selected_in_panel.emit("")
            return
        row = selected_items[0].row()
        item = self.table_annotations.item(row, 0)
        annot_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        self._update_share_btn_state(annot_id)
        if annot_id:
            self.annotation_selected_in_panel.emit(annot_id)

    def _update_share_btn_state(self, annot_id):
        """Actualiza el botón de Compartir y Eliminar según la selección actual."""
        if not hasattr(self, 'btn_share_annot'):
            return
        self._selected_annotation_id = annot_id
        if not annot_id or not self.warehouse:
            self.btn_share_annot.setEnabled(False)
            self.btn_delete_annot.setEnabled(False)
            self.btn_share_annot.setText("Compartir (Seleccione elemento)")
            self.btn_share_annot.setStyleSheet("""
                QPushButton {
                    background-color: #1E293B;
                    color: #64748B;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 8px 14px;
                    font-weight: bold;
                    font-size: 12px;
                }
            """)
            return

        annot = self.warehouse.get_drawing_annotation(annot_id)
        if not annot:
            self.btn_share_annot.setEnabled(False)
            self.btn_delete_annot.setEnabled(False)
            return

        self.btn_share_annot.setEnabled(True)
        self.btn_delete_annot.setEnabled(True)
        is_shared = annot.get("shared_to_sheet", False)

        if is_shared:
            self.btn_share_annot.setText("✓ Compartido en Plano (Clic para Retirar)")
            self.btn_share_annot.setStyleSheet("""
                QPushButton {
                    background-color: #064E3B;
                    color: #34D399;
                    border: 1.5px solid #10B981;
                    border-radius: 6px;
                    padding: 8px 14px;
                    font-weight: bold;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background-color: #047857;
                    color: #FFFFFF;
                }
            """)
        else:
            self.btn_share_annot.setText("📤 Compartir a Vista de Plano")
            self.btn_share_annot.setStyleSheet("""
                QPushButton {
                    background-color: #E65A28;
                    color: #FFFFFF;
                    border: 1px solid #FF7744;
                    border-radius: 6px;
                    padding: 8px 14px;
                    font-weight: bold;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background-color: #FF6633;
                }
            """)

    def _on_share_annotation_clicked(self):
        annot_id = getattr(self, '_selected_annotation_id', None)
        if not annot_id or not self.warehouse:
            return
        new_state = self.warehouse.toggle_annotation_shared(annot_id)
        self.refresh_annotations_table()
        self._update_share_btn_state(annot_id)
        self.annotation_shared_toggled.emit(annot_id)
        self.params_changed.emit()

    def _on_delete_annotation_clicked(self):
        annot_id = getattr(self, '_selected_annotation_id', None)
        if not annot_id or not self.warehouse:
            return
        self.warehouse.remove_drawing_annotation(annot_id)
        self._selected_annotation_id = None
        self.refresh_annotations_table()
        self._update_share_btn_state(None)
        self.annotation_deleted.emit(annot_id)
        self.params_changed.emit()

    def _on_clear_annotations_clicked(self):
        if not self.warehouse:
            return
        self.warehouse.clear_drawing_annotations()
        self._selected_annotation_id = None
        self.refresh_annotations_table()
        self._update_share_btn_state(None)
        self.annotations_cleared.emit()
        self.params_changed.emit()

    def select_annotation_from_viewport(self, annot_id: str):
        """Sincroniza la selección de la tabla y botón de compartir cuando se hace clic en el viewport."""
        self._selected_annotation_id = annot_id if annot_id else None
        if not hasattr(self, 'table_annotations'):
            return
        self.table_annotations.blockSignals(True)
        found_row = -1
        for r in range(self.table_annotations.rowCount()):
            item = self.table_annotations.item(r, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == annot_id:
                found_row = r
                break
        if found_row >= 0:
            self.table_annotations.selectRow(found_row)
        else:
            self.table_annotations.clearSelection()
        self.table_annotations.blockSignals(False)
        self._update_share_btn_state(annot_id)

    def on_annotation_added(self, annot: dict):
        self.refresh_annotations_table()
        self.select_annotation_from_viewport(annot.get("id"))

    def _create_exteriores_page(self):
        """Página de Cuartos Exteriores con bloqueo de nave y tabla interactiva."""
        content = QWidget()
        vbox = QVBoxLayout(content)
        vbox.setContentsMargins(10, 10, 10, 10)
        vbox.setSpacing(12)

        # 1. Tarjeta informativa de bloqueo de nave
        lock_card = QFrame()
        lock_card.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1.5px solid #E65A28;
                border-radius: 8px;
                padding: 6px;
            }
        """)
        lc_layout = QVBoxLayout(lock_card)
        lc_layout.setContentsMargins(8, 8, 8, 8)
        lc_layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        lbl_lock_icon = QLabel()
        lbl_lock_icon.setPixmap(get_lucide_icon("lock", "#E65A28", 20).pixmap(20, 20))
        header_row.addWidget(lbl_lock_icon)

        lbl_lock_title = QLabel("MODELO DE LA NAVE BLOQUEADO")
        lbl_lock_title.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 12px; letter-spacing: 0.5px;")
        header_row.addWidget(lbl_lock_title, stretch=1)
        lc_layout.addLayout(header_row)

        lbl_lock_desc = QLabel(
            "Nave bloqueada contra ediciones. Utilice la biblioteca a la derecha para arrastrar o insertar cuartos exteriores."
        )
        lbl_lock_desc.setWordWrap(True)
        lbl_lock_desc.setStyleSheet("color: #BFD1E5; font-size: 11px; line-height: 14px;")
        lc_layout.addWidget(lbl_lock_desc)
        vbox.addWidget(lock_card)

        # 2. GroupBox: Cuartos Exteriores Colocados
        gb_rooms = QGroupBox("Cuartos Exteriores Colocados")
        gb_layout = QVBoxLayout(gb_rooms)
        gb_layout.setContentsMargins(8, 12, 8, 8)
        gb_layout.setSpacing(8)

        # Métricas
        metrics_row = QHBoxLayout()
        self.lbl_ext_count = QLabel("Total: 0 cuartos")
        self.lbl_ext_count.setStyleSheet("color: #38BDF8; font-weight: bold; font-size: 11px;")
        metrics_row.addWidget(self.lbl_ext_count)

        self.lbl_ext_area = QLabel("Área Total: 0.00 m²")
        self.lbl_ext_area.setStyleSheet("color: #10B981; font-weight: bold; font-size: 11px;")
        metrics_row.addWidget(self.lbl_ext_area)
        metrics_row.addStretch()
        gb_layout.addLayout(metrics_row)

        # Tabla
        self.tbl_exterior_rooms = QTableWidget()
        self.tbl_exterior_rooms.setColumnCount(5)
        self.tbl_exterior_rooms.setHorizontalHeaderLabels(["Nombre", "Medidas", "Área", "Posición", ""])
        self.tbl_exterior_rooms.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_exterior_rooms.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_exterior_rooms.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_exterior_rooms.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_exterior_rooms.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_exterior_rooms.verticalHeader().setVisible(False)
        self.tbl_exterior_rooms.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_exterior_rooms.setMaximumHeight(125)
        self.tbl_exterior_rooms.setMinimumHeight(85)
        self.tbl_exterior_rooms.setStyleSheet("""
            QTableWidget {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 6px;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #18283A;
                color: #89A4C7;
                font-weight: bold;
                border: 1px solid #254467;
                padding: 4px;
            }
        """)
        gb_layout.addWidget(self.tbl_exterior_rooms)

        # Botón limpiar
        actions_row = QHBoxLayout()
        btn_clear_ext = QPushButton(" Limpiar todos los cuartos")
        btn_clear_ext.setIcon(get_lucide_icon("trash-2", "#EF4444", 13))
        btn_clear_ext.setIconSize(QSize(13, 13))
        btn_clear_ext.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #EF4444;
                border: 1px solid #7F1D1D;
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7F1D1D;
                color: #FFFFFF;
            }
        """)
        btn_clear_ext.clicked.connect(self._clear_all_exterior_rooms)
        actions_row.addWidget(btn_clear_ext)
        actions_row.addStretch()
        gb_layout.addLayout(actions_row)
        vbox.addWidget(gb_rooms)

        # 3. Instrucciones
        gb_instr = QGroupBox("Guía Rápida")
        gi_layout = QVBoxLayout(gb_instr)
        gi_layout.setContentsMargins(8, 12, 8, 8)
        gi_layout.setSpacing(6)
        tips = [
            "• Arrastre desde la biblioteca o use '+ Insertar'.",
            "• Arrastre el elemento en planta para moverlo.",
            "• Tecla 'R' para girar 90° | 'Supr' para eliminar."
        ]
        for tip in tips:
            lbl_tip = QLabel(tip)
            lbl_tip.setWordWrap(True)
            lbl_tip.setStyleSheet("color: #89A4C7; font-size: 11px;")
            gi_layout.addWidget(lbl_tip)

        vbox.addWidget(gb_instr)

        # 4. Apagar Anotaciones (Grids, Cotas, Elevaciones, Secciones)
        gb_annot = QGroupBox("Anotaciones")
        ga_layout = QVBoxLayout(gb_annot)
        ga_layout.setContentsMargins(10, 14, 10, 10)
        ga_layout.setSpacing(8)

        lbl_annot_hint = QLabel("Encienda o apague las anotaciones en el plano:")
        lbl_annot_hint.setWordWrap(True)
        lbl_annot_hint.setStyleSheet("color: #89A4C7; font-size: 11px;")
        ga_layout.addWidget(lbl_annot_hint)

        btn_grid_layout = QGridLayout()
        btn_grid_layout.setSpacing(6)

        btn_toggle_style = """
            QPushButton {
                background-color: #1E293B;
                color: #64748B;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 7px 10px;
                font-weight: bold;
                font-size: 11px;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #243447;
                border-color: #38BDF8;
                color: #CBD5E1;
            }
            QPushButton:checked {
                background-color: #0284C7;
                color: #FFFFFF;
                border: 1px solid #38BDF8;
            }
            QPushButton:checked:hover {
                background-color: #0369A1;
                border-color: #7DD3FC;
            }
        """

        self.btn_toggle_grids = QPushButton(" Grids")
        self.btn_toggle_grids.setIcon(get_lucide_icon("grid", "#CBD5E1", 13))
        self.btn_toggle_grids.setIconSize(QSize(13, 13))
        self.btn_toggle_grids.setCheckable(True)
        self.btn_toggle_grids.setChecked(True)
        self.btn_toggle_grids.setStyleSheet(btn_toggle_style)
        self.btn_toggle_grids.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("grids", chk))

        self.btn_toggle_cotas = QPushButton(" Cotas")
        self.btn_toggle_cotas.setIcon(get_lucide_icon("ruler", "#CBD5E1", 13))
        self.btn_toggle_cotas.setIconSize(QSize(13, 13))
        self.btn_toggle_cotas.setCheckable(True)
        self.btn_toggle_cotas.setChecked(True)
        self.btn_toggle_cotas.setStyleSheet(btn_toggle_style)
        self.btn_toggle_cotas.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("cotas", chk))

        self.btn_toggle_elev = QPushButton(" Elevaciones")
        self.btn_toggle_elev.setIcon(get_lucide_icon("compass", "#CBD5E1", 13))
        self.btn_toggle_elev.setIconSize(QSize(13, 13))
        self.btn_toggle_elev.setCheckable(True)
        self.btn_toggle_elev.setChecked(False)
        self.btn_toggle_elev.setStyleSheet(btn_toggle_style)
        self.btn_toggle_elev.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("elevaciones", chk))

        self.btn_toggle_sec = QPushButton(" Secciones")
        self.btn_toggle_sec.setIcon(get_lucide_icon("split", "#CBD5E1", 13))
        self.btn_toggle_sec.setIconSize(QSize(13, 13))
        self.btn_toggle_sec.setCheckable(True)
        self.btn_toggle_sec.setChecked(False)
        self.btn_toggle_sec.setStyleSheet(btn_toggle_style)
        self.btn_toggle_sec.toggled.connect(lambda chk: self.annotation_visibility_toggled.emit("secciones", chk))

        btn_grid_layout.addWidget(self.btn_toggle_grids, 0, 0)
        btn_grid_layout.addWidget(self.btn_toggle_cotas, 0, 1)
        btn_grid_layout.addWidget(self.btn_toggle_elev, 1, 0)
        btn_grid_layout.addWidget(self.btn_toggle_sec, 1, 1)
        ga_layout.addLayout(btn_grid_layout)

        # Fila de acciones rápidas (Todas ON / Todas OFF)
        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)

        quick_btn_style = """
            QPushButton {
                background-color: #0F172A;
                color: #89A4C7;
                border: 1px solid #1E293B;
                border-radius: 4px;
                padding: 5px 8px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """

        btn_all_on = QPushButton(" Mostrar Todas")
        btn_all_on.setIcon(get_lucide_icon("eye", "#38BDF8", 12))
        btn_all_on.setIconSize(QSize(12, 12))
        btn_all_on.setStyleSheet(quick_btn_style)
        def _set_all_on():
            for b in [self.btn_toggle_grids, self.btn_toggle_cotas, self.btn_toggle_elev, self.btn_toggle_sec]:
                b.setChecked(True)
        btn_all_on.clicked.connect(_set_all_on)

        btn_all_off = QPushButton(" Apagar Todas")
        btn_all_off.setIcon(get_lucide_icon("eye-off", "#89A4C7", 12))
        btn_all_off.setIconSize(QSize(12, 12))
        btn_all_off.setStyleSheet(quick_btn_style)
        def _set_all_off():
            for b in [self.btn_toggle_grids, self.btn_toggle_cotas, self.btn_toggle_elev, self.btn_toggle_sec]:
                b.setChecked(False)
        btn_all_off.clicked.connect(_set_all_off)

        quick_row.addWidget(btn_all_on)
        quick_row.addWidget(btn_all_off)
        ga_layout.addLayout(quick_row)

        vbox.addWidget(gb_annot)
        vbox.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def refresh_exterior_rooms_table(self):
        """Actualiza los datos de la tabla de cuartos exteriores"""
        if not hasattr(self, 'tbl_exterior_rooms') or not self.warehouse:
            return

        rooms = getattr(self.warehouse, 'exterior_rooms', [])
        self.tbl_exterior_rooms.setRowCount(len(rooms))
        total_area = 0.0

        for r_idx, room in enumerate(rooms):
            r_id = room.get("id", "")
            name = room.get("name", "Cuarto Exterior")
            w_m = float(room.get("width_m", 0.0))
            l_m = float(room.get("length_m", 0.0))
            x_m = float(room.get("x_m", 0.0))
            y_m = float(room.get("y_m", 0.0))
            shape = room.get("shape", "rectangle")
            if shape == "circle":
                diam = float(room.get("diameter_m", room.get("width_m", 12.0)))
                area = 3.14159265 * (diam / 2.0) ** 2
                dim_str = f"Ø {diam:.2f} m (Firme)"
            else:
                area = w_m * l_m
                dim_str = f"{w_m:.2f} × {l_m:.2f} m"
            total_area += area

            item_name = QTableWidgetItem(name)
            item_name.setFlags(item_name.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_dims = QTableWidgetItem(dim_str)
            item_dims.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_dims.setFlags(item_dims.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_area = QTableWidgetItem(f"{area:.1f} m²")
            item_area.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_area.setFlags(item_area.flags() & ~Qt.ItemFlag.ItemIsEditable)

            item_pos = QTableWidgetItem(f"({x_m:.1f}, {y_m:.1f})")
            item_pos.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_pos.setFlags(item_pos.flags() & ~Qt.ItemFlag.ItemIsEditable)

            btn_del = QPushButton()
            btn_del.setIcon(get_lucide_icon("trash-2", "#EF4444", 12))
            btn_del.setIconSize(QSize(12, 12))
            btn_del.setToolTip("Eliminar cuarto")
            btn_del.setFixedSize(22, 22)
            btn_del.setStyleSheet("""
                QPushButton {
                    background-color: #254467;
                    color: #EF4444;
                    border: none;
                    border-radius: 3px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #EF4444;
                    color: #FFFFFF;
                }
            """)
            btn_del.clicked.connect(lambda checked, rid=r_id: self._remove_exterior_room(rid))

            cell_widget = QWidget()
            c_layout = QHBoxLayout(cell_widget)
            c_layout.setContentsMargins(0, 0, 0, 0)
            c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c_layout.addWidget(btn_del)

            self.tbl_exterior_rooms.setItem(r_idx, 0, item_name)
            self.tbl_exterior_rooms.setItem(r_idx, 1, item_dims)
            self.tbl_exterior_rooms.setItem(r_idx, 2, item_area)
            self.tbl_exterior_rooms.setItem(r_idx, 3, item_pos)
            self.tbl_exterior_rooms.setCellWidget(r_idx, 4, cell_widget)

        self.lbl_ext_count.setText(f"Total: {len(rooms)} cuartos")
        self.lbl_ext_area.setText(f"Área Total: {total_area:.2f} m²")

    def _remove_exterior_room(self, room_id: str):
        if self.warehouse:
            self.warehouse.remove_exterior_room(room_id)
            self.refresh_exterior_rooms_table()
            self.params_changed.emit()

    def _clear_all_exterior_rooms(self):
        if self.warehouse:
            self.warehouse.clear_exterior_rooms()
            self.refresh_exterior_rooms_table()
            self.params_changed.emit()


    # ==============================================================
    # PÁGINA NAVE (TRAZADO Y MODELADO)
    # ==============================================================
    def _create_nave_page(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Header Card
        card_header = QFrame()
        card_header.setObjectName("paramCard")
        l_hdr = QVBoxLayout(card_header)
        l_hdr.setContentsMargins(12, 12, 12, 12)
        l_hdr.setSpacing(8)

        title_box = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_lucide_icon("warehouse", "#E65A28", 22).pixmap(22, 22))
        title_lbl = QLabel("Trazado y Perímetro de Nave")
        title_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #FFFFFF;")
        title_box.addWidget(icon_lbl)
        title_box.addWidget(title_lbl)
        title_box.addStretch()
        l_hdr.addLayout(title_box)

        lbl_desc = QLabel("Trace en planta el perímetro con líneas o rectángulo. Al terminar, pulse 'Modelar Nave' para generar muros, estructura, losa y ejes.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        l_hdr.addWidget(lbl_desc)

        # Status badge
        self.lbl_nave_status = QLabel("🟠 ESTADO: EN PROCESO DE TRAZADO (Sin Modelar)")
        self.lbl_nave_status.setStyleSheet("""
            background-color: rgba(230, 90, 40, 0.15);
            border: 1px solid #E65A28;
            border-radius: 6px;
            color: #FFA07A;
            font-size: 11px;
            font-weight: bold;
            padding: 8px;
        """)
        self.lbl_nave_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l_hdr.addWidget(self.lbl_nave_status)

        layout.addWidget(card_header)

        # Tools Card
        card_tools = QFrame()
        card_tools.setObjectName("paramCard")
        l_tools = QVBoxLayout(card_tools)
        l_tools.setContentsMargins(12, 12, 12, 12)
        l_tools.setSpacing(10)

        lbl_tools_title = QLabel("HERRAMIENTAS DE TRAZADO INTERACTIVO")
        lbl_tools_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8; letter-spacing: 0.5px;")
        l_tools.addWidget(lbl_tools_title)

        btn_poly = QPushButton(" Trazar con Líneas (Polilínea)")
        btn_poly.setIcon(get_lucide_icon("pencil", "#FFFFFF", 16))
        btn_poly.setStyleSheet(self._btn_secondary_style())
        btn_poly.setMinimumHeight(36)
        btn_poly.clicked.connect(self.start_polyline_tracing_requested.emit)
        l_tools.addWidget(btn_poly)

        btn_rect = QPushButton(" Trazar Rectángulo (2 Clics)")
        btn_rect.setIcon(get_lucide_icon("square", "#FFFFFF", 16))
        btn_rect.setStyleSheet(self._btn_secondary_style())
        btn_rect.setMinimumHeight(36)
        btn_rect.clicked.connect(self.start_rect_tracing_requested.emit)
        l_tools.addWidget(btn_rect)

        row_actions = QHBoxLayout()
        btn_undo = QPushButton(" Deshacer")
        btn_undo.setIcon(get_lucide_icon("undo-2", "#CBD5E1", 14))
        btn_undo.setStyleSheet(self._btn_secondary_style())
        btn_undo.setMinimumHeight(32)
        btn_undo.setToolTip("Deshacer último vértice colocado en el trazo (Ctrl+Z)")
        btn_undo.clicked.connect(self.undo_last_point_requested.emit)
        row_actions.addWidget(btn_undo)

        btn_clear = QPushButton(" Limpiar")
        btn_clear.setIcon(get_lucide_icon("trash-2", "#F87171", 14))
        btn_clear.setStyleSheet(self._btn_secondary_style())
        btn_clear.setMinimumHeight(32)
        btn_clear.clicked.connect(self.clear_tracing_requested.emit)
        row_actions.addWidget(btn_clear)
        l_tools.addLayout(row_actions)

        layout.addWidget(card_tools)

        # Quick Dimensions Card
        card_quick = QFrame()
        card_quick.setObjectName("paramCard")
        l_quick = QVBoxLayout(card_quick)
        l_quick.setContentsMargins(12, 12, 12, 12)
        l_quick.setSpacing(8)

        lbl_quick_title = QLabel("MEDIDAS DIRECTAS (RECTÁNGULO)")
        lbl_quick_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8; letter-spacing: 0.5px;")
        l_quick.addWidget(lbl_quick_title)

        grid_dims = QGridLayout()
        grid_dims.setSpacing(8)

        lbl_w = QLabel("Ancho X (m):")
        lbl_w.setStyleSheet("color: #CBD5E1; font-size: 11px;")
        self.spin_nave_w = QDoubleSpinBox()
        self.spin_nave_w.setRange(10.0, 1000.0)
        self.spin_nave_w.setValue(120.0)
        self.spin_nave_w.setSingleStep(1.0)
        self.spin_nave_w.setSuffix(" m")
        self._setup_full_width_spin(self.spin_nave_w)
        grid_dims.addWidget(lbl_w, 0, 0)
        grid_dims.addWidget(self.spin_nave_w, 0, 1)

        lbl_l = QLabel("Largo Y (m):")
        lbl_l.setStyleSheet("color: #CBD5E1; font-size: 11px;")
        self.spin_nave_l = QDoubleSpinBox()
        self.spin_nave_l.setRange(10.0, 1000.0)
        self.spin_nave_l.setValue(60.0)
        self.spin_nave_l.setSingleStep(1.0)
        self.spin_nave_l.setSuffix(" m")
        self._setup_full_width_spin(self.spin_nave_l)
        grid_dims.addWidget(lbl_l, 1, 0)
        grid_dims.addWidget(self.spin_nave_l, 1, 1)

        l_quick.addLayout(grid_dims)

        btn_apply_rect = QPushButton(" Aplicar Medidas al Trazo")
        btn_apply_rect.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
        btn_apply_rect.setStyleSheet(self._btn_secondary_style())
        btn_apply_rect.setMinimumHeight(36)
        btn_apply_rect.clicked.connect(self._on_apply_rect_clicked)
        l_quick.addWidget(btn_apply_rect)

        layout.addWidget(card_quick)

        # Summary Card
        card_summary = QFrame()
        card_summary.setObjectName("paramCard")
        l_sum = QVBoxLayout(card_summary)
        l_sum.setContentsMargins(12, 12, 12, 12)
        l_sum.setSpacing(6)

        lbl_sum_title = QLabel("RESUMEN DEL TRAZO ACTUAL")
        lbl_sum_title.setStyleSheet("font-size: 11px; font-weight: bold; color: #89A4C7;")
        l_sum.addWidget(lbl_sum_title)

        self.lbl_trace_summary = QLabel("Vértices: 0 | Dimensiones: 0.00 m × 0.00 m | Área: 0.0 m²")
        self.lbl_trace_summary.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: 500;")
        self.lbl_trace_summary.setWordWrap(True)
        l_sum.addWidget(self.lbl_trace_summary)

        layout.addWidget(card_summary)

        layout.addStretch()

        # BIG MODELAR NAVE BUTTON
        self.btn_modelar_nave = QPushButton("🔨 MODELAR NAVE")
        self.btn_modelar_nave.setIcon(get_lucide_icon("hammer", "#FFFFFF", 20))
        self.btn_modelar_nave.setIconSize(QSize(20, 20))
        self.btn_modelar_nave.setFixedHeight(48)
        self.btn_modelar_nave.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_modelar_nave.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 2px solid #E65A28;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
                letter-spacing: 0.5px;
            }
            QPushButton:hover {
                background-color: #FF6B35;
                border-color: #FFFFFF;
            }
            QPushButton:pressed {
                background-color: #C84618;
            }
        """)
        self.btn_modelar_nave.clicked.connect(self.model_warehouse_requested.emit)
        layout.addWidget(self.btn_modelar_nave)

        return self._create_scroll_wrapper(widget)

    def _btn_secondary_style(self):
        return """
            QPushButton {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 7px 12px;
                min-height: 28px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #334155;
                border-color: #38BDF8;
                color: #FFFFFF;
            }
            QPushButton:pressed {
                background-color: #0F172A;
            }
        """

    def _on_apply_rect_clicked(self):
        w = self.spin_nave_w.value()
        l = self.spin_nave_l.value()
        self.apply_trace_rect_requested.emit(w, l)

    def update_trace_info(self, points, width_m: float, length_m: float):
        if not hasattr(self, 'lbl_trace_summary'):
            return
        n = len(points)
        area = width_m * length_m
        if n >= 3:
            poly_area = 0.5 * abs(sum(points[i][0] * points[(i+1)%n][1] - points[(i+1)%n][0] * points[i][1] for i in range(n)))
            area = poly_area
        self.lbl_trace_summary.setText(f"Vértices: {n} | Dimensiones: {width_m:.2f} m × {length_m:.2f} m | Área: {area:,.1f} m²")
        if hasattr(self, 'spin_nave_w') and width_m > 0:
            self.spin_nave_w.blockSignals(True)
            self.spin_nave_w.setValue(width_m)
            self.spin_nave_w.blockSignals(False)
        if hasattr(self, 'spin_nave_l') and length_m > 0:
            self.spin_nave_l.blockSignals(True)
            self.spin_nave_l.setValue(length_m)
            self.spin_nave_l.blockSignals(False)

    def update_nave_modeled_status(self, is_modeled: bool):
        if hasattr(self, 'lbl_nave_status'):
            if is_modeled:
                self.lbl_nave_status.setText("🟢 ESTADO: NAVE MODELADA Y GENERADA")
                self.lbl_nave_status.setStyleSheet("""
                    background-color: rgba(34, 197, 94, 0.15);
                    border: 1px solid #22C55E;
                    border-radius: 6px;
                    color: #4ADE80;
                    font-size: 11px;
                    font-weight: bold;
                    padding: 8px;
                """)
                if hasattr(self, 'btn_modelar_nave'):
                    self.btn_modelar_nave.setText("🔄 ACTUALIZAR MODELADO DE NAVE")
            else:
                self.lbl_nave_status.setText("🟠 ESTADO: EN PROCESO DE TRAZADO (Sin Modelar)")
                self.lbl_nave_status.setStyleSheet("""
                    background-color: rgba(230, 90, 40, 0.15);
                    border: 1px solid #E65A28;
                    border-radius: 6px;
                    color: #FFA07A;
                    font-size: 11px;
                    font-weight: bold;
                    padding: 8px;
                """)
                if hasattr(self, 'btn_modelar_nave'):
                    self.btn_modelar_nave.setText("🔨 MODELAR NAVE")

    def _create_accesos_page(self):
        """Pestaña Accesos: Biblioteca de modelos 3D y familias de accesos arquitectónicos corporativos."""
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setSpacing(12)
        form_layout.setContentsMargins(10, 10, 10, 10)

        # 0. Header con Icono y Título
        header_card = QWidget()
        header_card.setStyleSheet("""
            QWidget {
                background-color: #101A26;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(10, 10, 10, 10)
        h_layout.setSpacing(10)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_lucide_icon("building", "#E65A28", 22).pixmap(22, 22))
        h_layout.addWidget(icon_lbl)

        v_title = QVBoxLayout()
        v_title.setSpacing(2)
        lbl_title = QLabel("Biblioteca de Accesos Arquitectónicos")
        lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #FFFFFF;")
        lbl_sub = QLabel("Modelos 3D de portales corporativos, marquesinas y cancelería")
        lbl_sub.setStyleSheet("font-size: 11px; color: #89A4C7;")
        v_title.addWidget(lbl_title)
        v_title.addWidget(lbl_sub)
        h_layout.addLayout(v_title)
        h_layout.addStretch()
        form_layout.addWidget(header_card)

        # 1. Catálogo de Modelos (Familias)
        acc_cfg = load_disciplines_config().get("accesos", {})
        gb_cat = QGroupBox("1. Catálogo de Modelos (Familias de Acceso)")
        vb_cat = QVBoxLayout(gb_cat)
        vb_cat.setSpacing(8)

        self.cb_entrance_fam = self._setup_full_width_combo(QComboBox())
        from src.models.architectural_entrances import ENTRANCE_FAMILIES
        for fam in ENTRANCE_FAMILIES:
            self.cb_entrance_fam.addItem(f"{fam['name']} ({fam['tag']})", fam["id"])
        fam_name = str(acc_cfg.get("familia_nombre", ""))
        if fam_name:
            idx = self.cb_entrance_fam.findText(fam_name, Qt.MatchFlag.MatchContains)
            if idx >= 0: self.cb_entrance_fam.setCurrentIndex(idx)
        self.cb_entrance_fam.currentIndexChanged.connect(self._on_entrance_family_changed)
        vb_cat.addWidget(self.cb_entrance_fam)

        self.lbl_entrance_fam_desc = QLabel()
        self.lbl_entrance_fam_desc.setWordWrap(True)
        self.lbl_entrance_fam_desc.setStyleSheet("color: #94A3B8; font-size: 11px; padding: 6px; background-color: #0B131E; border-radius: 6px; border: 1px solid #1E293B;")
        vb_cat.addWidget(self.lbl_entrance_fam_desc)
        form_layout.addWidget(gb_cat)

        # 2. Ubicación y Emplazamiento
        gb_loc = QGroupBox("2. Ubicación y Emplazamiento")
        fl_loc = QFormLayout(gb_loc)
        fl_loc.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_loc.setVerticalSpacing(8)

        self.cb_entrance_loc = self._setup_full_width_combo(QComboBox())
        self.cb_entrance_loc.addItems([
            "Esquina Suroeste (SO) [Recomendado]",
            "Esquina Sureste (SE)",
            "Esquina Noroeste (NO)",
            "Esquina Noreste (NE)"
        ])
        loc_name = str(acc_cfg.get("esquina_emplazamiento", ""))
        if loc_name:
            idx = self.cb_entrance_loc.findText(loc_name)
            if idx >= 0: self.cb_entrance_loc.setCurrentIndex(idx)
        fl_loc.addRow("Esquina de Emplazamiento:", self.cb_entrance_loc)
        form_layout.addWidget(gb_loc)

        # 3. Parámetros Geométricos
        gb_geom = QGroupBox("3. Dimensiones del Portal y Marquesina")
        fl_geom = QFormLayout(gb_geom)
        fl_geom.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_geom.setVerticalSpacing(8)

        self.sp_entrance_w = QDoubleSpinBox()
        self.sp_entrance_w.setRange(4.00, 30.00)
        self.sp_entrance_w.setSingleStep(0.50)
        self.sp_entrance_w.setDecimals(2)
        self.sp_entrance_w.setSuffix(" m")
        self.sp_entrance_w.setValue(float(acc_cfg.get("ancho_fachada_x_m", 12.00)))
        fl_geom.addRow("Ancho Fachada Principal X (m):", self.sp_entrance_w)

        self.sp_entrance_d = QDoubleSpinBox()
        self.sp_entrance_d.setRange(3.00, 25.00)
        self.sp_entrance_d.setSingleStep(0.50)
        self.sp_entrance_d.setDecimals(2)
        self.sp_entrance_d.setSuffix(" m")
        self.sp_entrance_d.setValue(float(acc_cfg.get("retorno_fachada_y_m", 8.00)))
        fl_geom.addRow("Retorno Fachada Lateral Y (m):", self.sp_entrance_d)

        self.sp_entrance_h = QDoubleSpinBox()
        self.sp_entrance_h.setRange(5.00, 25.00)
        self.sp_entrance_h.setSingleStep(0.50)
        self.sp_entrance_h.setDecimals(2)
        self.sp_entrance_h.setSuffix(" m")
        self.sp_entrance_h.setValue(float(acc_cfg.get("altura_total_portico_m", 11.50)))
        fl_geom.addRow("Altura Total de Pórtico (m):", self.sp_entrance_h)

        self.sp_entrance_canopy_proj = QDoubleSpinBox()
        self.sp_entrance_canopy_proj.setRange(0.60, 4.00)
        self.sp_entrance_canopy_proj.setSingleStep(0.10)
        self.sp_entrance_canopy_proj.setDecimals(2)
        self.sp_entrance_canopy_proj.setSuffix(" m")
        self.sp_entrance_canopy_proj.setValue(float(acc_cfg.get("vuelo_marquesina_m", 1.80)))
        fl_geom.addRow("Vuelo de Marquesina Volada (m):", self.sp_entrance_canopy_proj)

        self.sp_entrance_canopy_h = QDoubleSpinBox()
        self.sp_entrance_canopy_h.setRange(2.40, 6.00)
        self.sp_entrance_canopy_h.setSingleStep(0.10)
        self.sp_entrance_canopy_h.setDecimals(2)
        self.sp_entrance_canopy_h.setSuffix(" m")
        self.sp_entrance_canopy_h.setValue(float(acc_cfg.get("altura_libre_marquesina_m", 3.50)))
        fl_geom.addRow("Altura Libre a Marquesina (m):", self.sp_entrance_canopy_h)

        form_layout.addWidget(gb_geom)

        # 4. Rótulo 3D y Acabados
        gb_fin = QGroupBox("4. Rótulo 3D, Iluminación y Acabados")
        fl_fin = QFormLayout(gb_fin)
        fl_fin.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_fin.setVerticalSpacing(8)

        self.txt_entrance_sign = QLineEdit(str(acc_cfg.get("texto_rotulo_3d", "TENANT")))
        self.txt_entrance_sign.setPlaceholderText("ej. TENANT o NOMBRE EMPRESA")
        fl_fin.addRow("Texto Rótulo Iluminado 3D:", self.txt_entrance_sign)

        self.cb_entrance_col_portal = self._setup_full_width_combo(QComboBox())
        self.cb_entrance_col_portal.addItem("Azul Corporativo / Cobalto (#1E3A5F)", "#1E3A5F")
        self.cb_entrance_col_portal.addItem("Gris Grafito Oscuro (#262626)", "#262626")
        self.cb_entrance_col_portal.addItem("Blanco Puro (#F8FAFC)", "#F8FAFC")
        self.cb_entrance_col_portal.addItem("Acero Corten / Terracota (#9A3412)", "#9A3412")
        fl_fin.addRow("Color Marco Pórtico:", self.cb_entrance_col_portal)

        self.cb_entrance_col_canopy = self._setup_full_width_combo(QComboBox())
        self.cb_entrance_col_canopy.addItem("Antracita Compuesto (#1E293B)", "#1E293B")
        self.cb_entrance_col_canopy.addItem("Negro Mate (#171717)", "#171717")
        self.cb_entrance_col_canopy.addItem("Plata Metálico (#94A3B8)", "#94A3B8")
        fl_fin.addRow("Color Faldón Marquesina:", self.cb_entrance_col_canopy)

        self.chk_entrance_light = QCheckBox("Iluminación LED indirecta en faja y plafón")
        self.chk_entrance_light.setChecked(True)
        fl_fin.addRow(self.chk_entrance_light)

        self.chk_entrance_logo = QCheckBox("Logotipo arquitectónico 'AV' en pilar")
        self.chk_entrance_logo.setChecked(True)
        fl_fin.addRow(self.chk_entrance_logo)

        form_layout.addWidget(gb_fin)

        # Botón Emplazar / Actualizar
        self.btn_place_entrance = QPushButton("🚀 Emplazar / Actualizar Acceso 3D")
        self.btn_place_entrance.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 13px;
                border: 1.5px solid #E65A28;
                border-radius: 8px;
                padding: 10px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #FF6E38;
            }
            QPushButton:pressed {
                background-color: #C2410C;
            }
        """)
        self.btn_place_entrance.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_place_entrance.clicked.connect(self._on_place_entrance_clicked)
        form_layout.addWidget(self.btn_place_entrance)

        # Botón Quitar
        self.btn_clear_entrance = QPushButton("🗑️ Quitar Acceso del Modelo")
        self.btn_clear_entrance.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #EF4444;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 8px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7F1D1D;
                color: #FFFFFF;
                border-color: #DC2626;
            }
        """)
        self.btn_clear_entrance.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_entrance.clicked.connect(self._on_clear_entrance_clicked)
        form_layout.addWidget(self.btn_clear_entrance)

        # Resumen
        gb_res = QGroupBox("5. Resumen de Acceso Emplazado")
        vb_res = QVBoxLayout(gb_res)
        self.lbl_entrance_summary = QLabel("Sin accesos arquitectónicos emplazados")
        self.lbl_entrance_summary.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: bold;")
        vb_res.addWidget(self.lbl_entrance_summary)
        form_layout.addWidget(gb_res)

        form_layout.addStretch()

        self._on_entrance_family_changed(0)
        return self._create_scroll_wrapper(content)

    def _on_entrance_family_changed(self, idx: int):
        from src.models.architectural_entrances import ENTRANCE_FAMILIES
        if 0 <= idx < len(ENTRANCE_FAMILIES):
            fam = ENTRANCE_FAMILIES[idx]
            if hasattr(self, 'lbl_entrance_fam_desc'):
                self.lbl_entrance_fam_desc.setText(f"ℹ {fam['description']}")
            d = fam.get("default_params", {})
            if hasattr(self, 'sp_entrance_w'):
                self.sp_entrance_w.setValue(d.get("width_x", 12.0))
            if hasattr(self, 'sp_entrance_d'):
                self.sp_entrance_d.setValue(d.get("depth_y", 8.0))
            if hasattr(self, 'sp_entrance_h'):
                self.sp_entrance_h.setValue(d.get("height", 11.5))
            if hasattr(self, 'sp_entrance_canopy_proj'):
                self.sp_entrance_canopy_proj.setValue(d.get("canopy_projection", 1.8))
            if hasattr(self, 'sp_entrance_canopy_h'):
                self.sp_entrance_canopy_h.setValue(d.get("canopy_height", 3.5))
            if hasattr(self, 'txt_entrance_sign'):
                self.txt_entrance_sign.setText(d.get("sign_text", "TENANT"))

    def _on_place_entrance_clicked(self):
        if not self.warehouse:
            return
        from src.models.architectural_entrances import ENTRANCE_FAMILIES
        fam_idx = self.cb_entrance_fam.currentIndex()
        fam = ENTRANCE_FAMILIES[fam_idx] if 0 <= fam_idx < len(ENTRANCE_FAMILIES) else ENTRANCE_FAMILIES[0]

        loc_str = self.cb_entrance_loc.currentText()
        corner_key = "Esquina SO"
        if "SE" in loc_str or "Sureste" in loc_str:
            corner_key = "Esquina SE"
        elif "NO" in loc_str or "Noroeste" in loc_str:
            corner_key = "Esquina NO"
        elif "NE" in loc_str or "Noreste" in loc_str:
            corner_key = "Esquina NE"

        entrance_data = {
            "id": "Acceso_Corporativo_Principal",
            "family_id": fam["id"],
            "family_name": fam["name"],
            "params": {
                "corner": corner_key,
                "width_x": self.sp_entrance_w.value(),
                "depth_y": self.sp_entrance_d.value(),
                "height": self.sp_entrance_h.value(),
                "canopy_height": self.sp_entrance_canopy_h.value(),
                "canopy_projection": self.sp_entrance_canopy_proj.value(),
                "portal_depth": 0.45,
                "sign_text": self.txt_entrance_sign.text().strip() or "TENANT",
                "portal_color": self.cb_entrance_col_portal.currentData() or "#1E3A5F",
                "canopy_color": self.cb_entrance_col_canopy.currentData() or "#1E293B",
                "spandrel_color": "#CBD5E1",
                "has_lighting": self.chk_entrance_light.isChecked(),
                "has_logo": self.chk_entrance_logo.isChecked(),
            }
        }
        self.warehouse.add_architectural_entrance(entrance_data)
        self.update_accesos_ui()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit(f"✅ {fam['name']} emplazado exitosamente en {corner_key}", 4000)

    def _on_clear_entrance_clicked(self):
        if not self.warehouse:
            return
        self.warehouse.clear_architectural_entrances()
        self.update_accesos_ui()
        self._on_update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit("🗑️ Accesos arquitectónicos removidos del modelo", 3000)

    def update_accesos_ui(self):
        if not self.warehouse or not hasattr(self, 'lbl_entrance_summary'):
            return
        entrances = self.warehouse.get_architectural_entrances()
        if not entrances:
            self.lbl_entrance_summary.setText("Sin accesos arquitectónicos emplazados")
            self.lbl_entrance_summary.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: bold;")
        else:
            e = entrances[0]
            p = e.get("params", {})
            self.lbl_entrance_summary.setText(
                f"✅ {e.get('family_name', 'Acceso')}\n"
                f"• Ubicación: {p.get('corner', 'Esquina SO')}\n"
                f"• Dimensiones: {p.get('width_x', 12.0):.1f}m (X) x {p.get('depth_y', 8.0):.1f}m (Y)\n"
                f"• Altura Pórtico: {p.get('height', 11.5):.1f}m | Marquesina: {p.get('canopy_projection', 1.8):.1f}m vuelo\n"
                f"• Rótulo 3D: \"{p.get('sign_text', 'TENANT')}\""
            )
            self.lbl_entrance_summary.setStyleSheet("color: #4ADE80; font-size: 11px; font-weight: bold;")

    def _create_config_page(self):
        """Página de Configuraciones Generales dividida por disciplinas (Dimensiones, Niveles, Muros, Estructura, Pluviales, Terracerías, Exteriores)."""
        content = QWidget()
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(10, 10, 10, 10)
        form_layout.setSpacing(12)

        # Cargar configuración persistente inicial
        self.disciplines_config = load_disciplines_config()
        self.exterior_colors = dict(self.disciplines_config.get("exteriores", DEFAULT_EXTERIOR_COLORS))
        self.color_buttons = {}

        lbl_info = QLabel("Configuraciones Generales de Proyecto y Disciplinas (Espesores, Estándares, Colores)")
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet("color: #89A4C7; font-size: 11px; padding: 2px 4px 6px 4px; font-weight: 600;")
        form_layout.addWidget(lbl_info)

        # 1. Disciplina: Dimensiones
        gb_dim = QGroupBox("Dimensiones")
        fl_dim = QFormLayout(gb_dim)
        fl_dim.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_dim.setVerticalSpacing(8)
        lbl_dim_desc = QLabel("Parámetros y espesores generales para modulación y ejes:")
        lbl_dim_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_dim.addRow(lbl_dim_desc)
        self.sp_cfg_dim_offset = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_dim_offset.setRange(0.0, 5.0)
        self.sp_cfg_dim_offset.setSingleStep(0.05)
        self.sp_cfg_dim_offset.setValue(float(self.disciplines_config.get("dimensiones", {}).get("holgura_offset_m", 0.50)))
        self.sp_cfg_dim_offset.setSuffix(" m")
        fl_dim.addRow("Holgura Estándar Ejes:", self.sp_cfg_dim_offset)
        form_layout.addWidget(gb_dim)

        # 2. Disciplina: Niveles
        gb_niv = QGroupBox("Niveles")
        fl_niv = QFormLayout(gb_niv)
        fl_niv.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_niv.setVerticalSpacing(8)
        lbl_niv_desc = QLabel("Cotas base, tolerancias y niveles globales de desplante:")
        lbl_niv_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_niv.addRow(lbl_niv_desc)
        self.sp_cfg_niv_cero = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_niv_cero.setRange(-5.0, 5.0)
        self.sp_cfg_niv_cero.setSingleStep(0.10)
        self.sp_cfg_niv_cero.setValue(float(self.disciplines_config.get("niveles", {}).get("nivel_cero_m", 0.00)))
        self.sp_cfg_niv_cero.setSuffix(" m")
        fl_niv.addRow("Nivel Cero Proyecto (N.P.T.):", self.sp_cfg_niv_cero)
        form_layout.addWidget(gb_niv)

        # 3. Disciplina: Muros
        gb_mur = QGroupBox("Muros")
        fl_mur = QFormLayout(gb_mur)
        fl_mur.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_mur.setVerticalSpacing(8)
        lbl_mur_desc = QLabel("Espesores nominales, juntas de panel y especificaciones de muro:")
        lbl_mur_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_mur.addRow(lbl_mur_desc)
        self.sp_cfg_mur_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_mur_thick.setRange(0.10, 0.60)
        self.sp_cfg_mur_thick.setSingleStep(0.01)
        self.sp_cfg_mur_thick.setValue(float(self.disciplines_config.get("muros", {}).get("espesor_nominal_m", 0.18)))
        self.sp_cfg_mur_thick.setSuffix(" m (7.0\")")
        fl_mur.addRow("Espesor Nominal Panel:", self.sp_cfg_mur_thick)

        self.sp_cfg_mur_vano_lateral = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_mur_vano_lateral.setRange(0.10, 2.00)
        self.sp_cfg_mur_vano_lateral.setSingleStep(0.05)
        self.sp_cfg_mur_vano_lateral.setValue(float(self.disciplines_config.get("muros", {}).get("restriccion_vano_lateral_m", 0.60)))
        self.sp_cfg_mur_vano_lateral.setSuffix(" m")
        fl_mur.addRow("Restricción Lateral Vanos (Tilt-up / Precast):", self.sp_cfg_mur_vano_lateral)

        self.sp_cfg_mur_vano_inter = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_mur_vano_inter.setRange(0.10, 2.00)
        self.sp_cfg_mur_vano_inter.setSingleStep(0.05)
        self.sp_cfg_mur_vano_inter.setValue(float(self.disciplines_config.get("muros", {}).get("restriccion_entre_vanos_m", 0.60)))
        self.sp_cfg_mur_vano_inter.setSuffix(" m")
        fl_mur.addRow("Separación Mínima Entre Vanos (Tilt-up / Precast):", self.sp_cfg_mur_vano_inter)
        form_layout.addWidget(gb_mur)

        # 4. Disciplina: Estructura
        gb_est = QGroupBox("Estructura")
        fl_est = QFormLayout(gb_est)
        fl_est.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_est.setVerticalSpacing(8)
        lbl_est_desc = QLabel("Columnas intermedias perimetrales (Lámina/Panel), placas base y peraltes estructurales:")
        lbl_est_desc.setWordWrap(True)
        lbl_est_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_est.addRow(lbl_est_desc)
        self.sp_cfg_est_max_col_span = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_est_max_col_span.setRange(1.50, 30.00)
        self.sp_cfg_est_max_col_span.setDecimals(2)
        self.sp_cfg_est_max_col_span.setSingleStep(0.50)
        self.sp_cfg_est_max_col_span.setValue(float(self.disciplines_config.get("estructura", {}).get("longitud_max_col_secundaria_m", 6.00)))
        self.sp_cfg_est_max_col_span.setSuffix(" m")
        self.sp_cfg_est_max_col_span.setToolTip("Longitud máxima permisible de claro entre ejes antes de dividir e insertar una o más columnas secundarias intermedias en el perímetro (Lámina/Panel)")
        fl_est.addRow("Long. Máx. Permisible Col. Intermedia:", self.sp_cfg_est_max_col_span)
        self.sp_cfg_est_plate = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_est_plate.setRange(0.01, 0.10)
        self.sp_cfg_est_plate.setSingleStep(0.005)
        self.sp_cfg_est_plate.setValue(float(self.disciplines_config.get("estructura", {}).get("espesor_placa_m", 0.025)))
        self.sp_cfg_est_plate.setSuffix(" m (1\")")
        fl_est.addRow("Espesor Placa Base:", self.sp_cfg_est_plate)
        form_layout.addWidget(gb_est)

        # 5. Disciplina: Pluviales
        gb_plu = QGroupBox("Pluviales")
        fl_plu = QFormLayout(gb_plu)
        fl_plu.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_plu.setVerticalSpacing(8)
        lbl_plu_desc = QLabel("Calibres de lámina, espesores de canalón y bajadas pluviales:")
        lbl_plu_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_plu.addRow(lbl_plu_desc)
        self.sp_cfg_plu_calibre = self._setup_full_width_spin(QSpinBox())
        self.sp_cfg_plu_calibre.setRange(16, 28)
        self.sp_cfg_plu_calibre.setValue(int(self.disciplines_config.get("pluviales", {}).get("calibre_lamina", 22)))
        self.sp_cfg_plu_calibre.setPrefix("Cal. ")
        fl_plu.addRow("Calibre Lámina Canalón:", self.sp_cfg_plu_calibre)
        form_layout.addWidget(gb_plu)

        # 6. Disciplina: Terracerías
        gb_ter = QGroupBox("Terracerías")
        fl_ter = QFormLayout(gb_ter)
        fl_ter.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        fl_ter.setVerticalSpacing(8)
        lbl_ter_desc = QLabel("Criterios de espesor mínimo, mejoramiento y capas de terracería:")
        lbl_ter_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic;")
        fl_ter.addRow(lbl_ter_desc)
        self.sp_cfg_ter_min_thick = self._setup_full_width_spin(QDoubleSpinBox())
        self.sp_cfg_ter_min_thick.setRange(0.05, 1.00)
        self.sp_cfg_ter_min_thick.setSingleStep(0.05)
        self.sp_cfg_ter_min_thick.setValue(float(self.disciplines_config.get("terracerias", {}).get("espesor_minimo_m", 0.15)))
        self.sp_cfg_ter_min_thick.setSuffix(" m")
        fl_ter.addRow("Espesor Mínimo Capa:", self.sp_cfg_ter_min_thick)
        form_layout.addWidget(gb_ter)

        # 7. Disciplina: Exteriores (Cuartos y Firmes)
        gb_ext = QGroupBox("Exteriores (Cuartos y Firmes)")
        vbox_ext = QVBoxLayout(gb_ext)
        vbox_ext.setSpacing(6)
        lbl_ext_desc = QLabel("Asignación de colores por tipo de cuarto en planta:")
        lbl_ext_desc.setStyleSheet("color: #89A4C7; font-size: 10px; font-style: italic; margin-bottom: 4px;")
        vbox_ext.addWidget(lbl_ext_desc)

        for item in ROOM_TYPES_CONFIG_META:
            tid = item["type_id"]
            name = item["name"]
            icon = item["icon"]
            cur_col = self.exterior_colors.get(tid, item["default_color"])

            row_w = QFrame()
            row_w.setStyleSheet("background-color: #121E2C; border-radius: 6px; padding: 2px 6px; border: 1px solid #1E293B;")
            row_lay = QHBoxLayout(row_w)
            row_lay.setContentsMargins(6, 4, 6, 4)
            row_lay.setSpacing(8)

            icon_lbl = QLabel()
            icon_lbl.setPixmap(get_lucide_icon(icon, cur_col, 16).pixmap(16, 16))
            row_lay.addWidget(icon_lbl)

            name_lbl = QLabel(name)
            name_lbl.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 600;")
            row_lay.addWidget(name_lbl, stretch=1)

            btn_col = QPushButton()
            btn_col.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_col.setFixedSize(84, 24)
            self._update_color_btn_style(btn_col, cur_col)
            btn_col.clicked.connect(lambda checked=False, t=tid, b=btn_col, l=icon_lbl, n=name, ic=icon: self._pick_room_color(t, b, l, n, ic))
            row_lay.addWidget(btn_col)

            self.color_buttons[tid] = (btn_col, icon_lbl, icon)
            vbox_ext.addWidget(row_w)

        form_layout.addWidget(gb_ext)

        # 8. Contenedor de Botones de Gestión (Importar, Exportar, Default, Guardar)
        gb_actions = QFrame()
        gb_actions.setStyleSheet("""
            QFrame {
                background-color: #101A26;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        act_layout = QVBoxLayout(gb_actions)
        act_layout.setContentsMargins(8, 8, 8, 8)
        act_layout.setSpacing(6)

        # Fila Importar / Exportar
        row_io = QHBoxLayout()
        row_io.setSpacing(6)

        btn_import = QPushButton(" Importar...")
        btn_import.setIcon(get_lucide_icon("download", "#89A4C7", 14))
        btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_import.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #254467;
                border-radius: 4px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_import.clicked.connect(self._import_configurations)
        row_io.addWidget(btn_import)

        btn_export = QPushButton(" Exportar...")
        btn_export.setIcon(get_lucide_icon("upload", "#89A4C7", 14))
        btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #254467;
                border-radius: 4px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_export.clicked.connect(self._export_configurations)
        row_io.addWidget(btn_export)
        act_layout.addLayout(row_io)

        # Fila Restablecer por Defecto
        btn_default = QPushButton(" Restablecer por Defecto")
        btn_default.setIcon(get_lucide_icon("rotate-ccw", "#94A3B8", 14))
        btn_default.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_default.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #94A3B8;
                border: 1px solid #334155;
                border-radius: 4px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #F87171;
                border-color: #EF4444;
            }
        """)
        btn_default.clicked.connect(self._reset_default_configurations)
        act_layout.addWidget(btn_default)

        # Fila Guardar Configuraciones (Hasta abajo, destacado)
        btn_save = QPushButton(" Guardar Configuraciones")
        btn_save.setIcon(get_lucide_icon("save", "#FFFFFF", 16))
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #FF6E38;
                border-color: #FF8555;
            }
            QPushButton:pressed {
                background-color: #CC4B1E;
            }
        """)
        btn_save.clicked.connect(self._save_configurations)
        act_layout.addWidget(btn_save)

        # Estado feedback
        self.lbl_cfg_status = QLabel("")
        self.lbl_cfg_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cfg_status.setStyleSheet("color: #10B981; font-size: 10px; font-weight: bold;")
        act_layout.addWidget(self.lbl_cfg_status)

        form_layout.addWidget(gb_actions)

        return self._create_scroll_wrapper(content)

    def _update_color_btn_style(self, btn: QPushButton, hex_color: str):
        btn.setText(hex_color.upper())
        c = QColor(hex_color)
        text_color = "#0F172A" if c.lightness() > 140 else "#FFFFFF"
        border_color = "#FFFFFF" if c.lightness() < 90 else "#334155"
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {hex_color};
                color: {text_color};
                font-family: monospace;
                font-size: 10px;
                font-weight: bold;
                border: 1.5px solid {border_color};
                border-radius: 4px;
                padding: 2px 4px;
            }}
            QPushButton:hover {{
                border: 2px solid #E65A28;
            }}
        """)

    def _pick_room_color(self, type_id: str, btn: QPushButton, icon_lbl: QLabel, name: str, icon_name: str):
        cur_hex = self.exterior_colors.get(type_id, "#38BDF8")
        dlg = QColorDialog(QColor(cur_hex), self)
        dlg.setWindowTitle(f"Color en Planta - {name}")
        if dlg.exec():
            col = dlg.selectedColor()
            if col.isValid():
                new_hex = col.name().upper()
                self.exterior_colors[type_id] = new_hex
                self._update_color_btn_style(btn, new_hex)
                icon_lbl.setPixmap(get_lucide_icon(icon_name, new_hex, 16).pixmap(16, 16))
                self.exterior_colors_updated.emit(self.exterior_colors)
                self.lbl_cfg_status.setText(f"Color de {name} actualizado")
                self.lbl_cfg_status.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 600;")

    def _get_current_config_dict(self) -> dict:
        return {
            "dimensiones": {
                "holgura_offset_m": round(self.sp_cfg_dim_offset.value(), 3)
            },
            "niveles": {
                "nivel_cero_m": round(self.sp_cfg_niv_cero.value(), 3)
            },
            "muros": {
                "espesor_nominal_m": round(self.sp_cfg_mur_thick.value(), 3),
                "restriccion_vano_lateral_m": round(self.sp_cfg_mur_vano_lateral.value(), 3) if hasattr(self, 'sp_cfg_mur_vano_lateral') else 0.60,
                "restriccion_entre_vanos_m": round(self.sp_cfg_mur_vano_inter.value(), 3) if hasattr(self, 'sp_cfg_mur_vano_inter') else 0.60
            },
            "estructura": {
                "longitud_max_col_secundaria_m": round(self.sp_cfg_est_max_col_span.value(), 2) if hasattr(self, 'sp_cfg_est_max_col_span') else 6.00,
                "espesor_placa_m": round(self.sp_cfg_est_plate.value(), 3)
            },
            "pluviales": {
                "calibre_lamina": int(self.sp_cfg_plu_calibre.value())
            },
            "terracerias": {
                "espesor_minimo_m": round(self.sp_cfg_ter_min_thick.value(), 3)
            },
            "exteriores": dict(self.exterior_colors)
        }

    def _save_configurations(self):
        cfg = self._get_current_config_dict()
        ok = save_disciplines_config(cfg)
        if ok:
            self.lbl_cfg_status.setText("✓ Modificaciones guardadas correctamente")
            self.lbl_cfg_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
            self.exterior_colors_updated.emit(self.exterior_colors)
            self.disciplines_config_saved.emit(cfg)
            QMessageBox.information(
                self,
                "Configuraciones Guardadas",
                "Las modificaciones dentro de las configuraciones y colores exteriores se han guardado exitosamente."
            )
        else:
            self.lbl_cfg_status.setText("⚠ Error al guardar configuraciones")
            self.lbl_cfg_status.setStyleSheet("color: #EF4444; font-size: 11px; font-weight: bold;")

    def _reset_default_configurations(self):
        self.sp_cfg_dim_offset.setValue(0.50)
        self.sp_cfg_niv_cero.setValue(0.00)
        self.sp_cfg_mur_thick.setValue(0.18)
        if hasattr(self, 'sp_cfg_mur_vano_lateral'):
            self.sp_cfg_mur_vano_lateral.setValue(0.60)
        if hasattr(self, 'sp_cfg_mur_vano_inter'):
            self.sp_cfg_mur_vano_inter.setValue(0.60)
        if hasattr(self, 'sp_cfg_est_max_col_span'):
            self.sp_cfg_est_max_col_span.setValue(6.00)
        self.sp_cfg_est_plate.setValue(0.025)
        self.sp_cfg_plu_calibre.setValue(22)
        self.sp_cfg_ter_min_thick.setValue(0.15)
        self.exterior_colors = dict(DEFAULT_EXTERIOR_COLORS)
        for tid, (btn, icon_lbl, icon_name) in getattr(self, 'color_buttons', {}).items():
            col = self.exterior_colors.get(tid, "#38BDF8")
            self._update_color_btn_style(btn, col)
            icon_lbl.setPixmap(get_lucide_icon(icon_name, col, 16).pixmap(16, 16))
        self.exterior_colors_updated.emit(self.exterior_colors)
        self.lbl_cfg_status.setText("↺ Valores por defecto restablecidos. Guarde para conservar.")
        self.lbl_cfg_status.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 600;")

    def _export_configurations(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Configuraciones de Usuario",
            "configuracion_nave.json",
            "Archivos JSON (*.json)"
        )
        if path:
            cfg = self._get_current_config_dict()
            if export_disciplines_config(path, cfg):
                self.lbl_cfg_status.setText(f"✓ Exportado a: {os.path.basename(path)}")
                self.lbl_cfg_status.setStyleSheet("color: #10B981; font-size: 10px; font-weight: bold;")
                QMessageBox.information(
                    self,
                    "Exportar Configuraciones",
                    f"Configuraciones exportadas exitosamente en:\n{path}"
                )

    def _import_configurations(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Configuraciones de Otro Usuario",
            "",
            "Archivos JSON (*.json)"
        )
        if path:
            try:
                imported = import_disciplines_config(path)
                self.sp_cfg_dim_offset.setValue(imported.get("dimensiones", {}).get("holgura_offset_m", 0.50))
                self.sp_cfg_niv_cero.setValue(imported.get("niveles", {}).get("nivel_cero_m", 0.00))
                self.sp_cfg_mur_thick.setValue(imported.get("muros", {}).get("espesor_nominal_m", 0.18))
                if hasattr(self, 'sp_cfg_mur_vano_lateral'):
                    self.sp_cfg_mur_vano_lateral.setValue(imported.get("muros", {}).get("restriccion_vano_lateral_m", 0.60))
                if hasattr(self, 'sp_cfg_mur_vano_inter'):
                    self.sp_cfg_mur_vano_inter.setValue(imported.get("muros", {}).get("restriccion_entre_vanos_m", 0.60))
                if hasattr(self, 'sp_cfg_est_max_col_span'):
                    self.sp_cfg_est_max_col_span.setValue(imported.get("estructura", {}).get("longitud_max_col_secundaria_m", 6.00))
                self.sp_cfg_est_plate.setValue(imported.get("estructura", {}).get("espesor_placa_m", 0.025))
                self.sp_cfg_plu_calibre.setValue(imported.get("pluviales", {}).get("calibre_lamina", 22))
                self.sp_cfg_ter_min_thick.setValue(imported.get("terracerias", {}).get("espesor_minimo_m", 0.15))
                new_colors = imported.get("exteriores", {})
                for tid, col in new_colors.items():
                    self.exterior_colors[tid] = col
                    if hasattr(self, 'color_buttons') and tid in self.color_buttons:
                        btn, icon_lbl, icon_name = self.color_buttons[tid]
                        self._update_color_btn_style(btn, col)
                        icon_lbl.setPixmap(get_lucide_icon(icon_name, col, 16).pixmap(16, 16))
                save_disciplines_config(imported)
                self.exterior_colors_updated.emit(self.exterior_colors)
                self.disciplines_config_saved.emit(imported)
                self.lbl_cfg_status.setText(f"✓ Importado desde: {os.path.basename(path)}")
                self.lbl_cfg_status.setStyleSheet("color: #10B981; font-size: 10px; font-weight: bold;")
                QMessageBox.information(
                    self,
                    "Importar Configuraciones",
                    f"Configuraciones importadas y aplicadas exitosamente desde:\n{path}"
                )
            except Exception as e:
                self.lbl_cfg_status.setText("⚠ Error al importar archivo")
                self.lbl_cfg_status.setStyleSheet("color: #EF4444; font-size: 10px; font-weight: bold;")
                QMessageBox.critical(self, "Error al Importar", f"No se pudo importar la configuración:\n{str(e)}")


    def _on_lamina_combo_changed(self):
        """Sincroniza el selector Yes/No cuando se cambia el combo de Cerramiento Superior"""
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'cb_lamina_subtype') and hasattr(self, 'chk_wall_lamina') and hasattr(self, 'chk_wall_panel'):
            sub_val = self.cb_lamina_subtype.currentData() or "Lámina"
            is_lam = (sub_val != "Panel")
            self.chk_wall_lamina.blockSignals(True)
            self.chk_wall_panel.blockSignals(True)
            self.chk_wall_lamina.setChecked(is_lam)
            self.chk_wall_panel.setChecked(not is_lam)
            self.chk_wall_lamina.blockSignals(False)
            self.chk_wall_panel.blockSignals(False)
            self.warehouse.lamina_wall_subtype = "Lámina" if is_lam else "Panel"
            self._update_lamina_panel_controls()
        self._on_update()

    def _on_wall_subtype_toggled(self):
        """Maneja el selector Yes/No entre Lámina y Panel antes de la familia de muro"""
        if getattr(self, '_is_loading', False):
            return
        is_lam = self.chk_wall_lamina.isChecked() if hasattr(self, 'chk_wall_lamina') else True
        self.warehouse.lamina_wall_subtype = "Lámina" if is_lam else "Panel"
        if hasattr(self, 'cb_lamina_subtype'):
            idx = self.cb_lamina_subtype.findData(self.warehouse.lamina_wall_subtype)
            if idx >= 0 and self.cb_lamina_subtype.currentIndex() != idx:
                self.cb_lamina_subtype.blockSignals(True)
                self.cb_lamina_subtype.setCurrentIndex(idx)
                self.cb_lamina_subtype.blockSignals(False)
        self._update_lamina_panel_controls()
        self._on_update()

    def _update_lamina_panel_controls(self):
        """Actualiza la visibilidad de grout, selector Lámina/Panel y controles de Dala vs Block"""
        ws_low = (getattr(self.warehouse, 'wall_system', '') or '').lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        is_lam_sys = not is_tu and not is_pc

        # 1. Selector Yes/No (Lámina vs Panel) visible solo en Lámina/Panel
        if hasattr(self, 'lbl_wall_subtype_choice'):
            self.lbl_wall_subtype_choice.setVisible(is_lam_sys)
        if hasattr(self, 'w_wall_subtype_choice'):
            self.w_wall_subtype_choice.setVisible(is_lam_sys)

        # 2. Espesor Grout: se elimina/oculta en Lámina/Panel, se conserva en Tilt-up y Precast
        if hasattr(self, 'lbl_grout'):
            self.lbl_grout.setVisible(not is_lam_sys)
        if hasattr(self, 'cb_grout'):
            self.cb_grout.setVisible(not is_lam_sys)

        # 3. En Lámina/Panel: si es Lámina lleva Muro de Block (0.20m - 4.00m); si es Panel lleva Dala de Desplante
        if is_lam_sys and hasattr(self, 'chk_wall_lamina'):
            is_lamina = self.chk_wall_lamina.isChecked()
            if hasattr(self, 'lbl_block_wall_h'):
                self.lbl_block_wall_h.setVisible(is_lamina)
            if hasattr(self, 'sp_block_wall_h'):
                self.sp_block_wall_h.setVisible(is_lamina)
            if hasattr(self, 'lbl_dala_depth'):
                self.lbl_dala_depth.setVisible(not is_lamina)
            if hasattr(self, 'sp_dala_depth'):
                self.sp_dala_depth.setVisible(not is_lamina)
            if hasattr(self, 'lbl_dala_width'):
                self.lbl_dala_width.setVisible(not is_lamina)
            if hasattr(self, 'sp_dala_width'):
                self.sp_dala_width.setVisible(not is_lamina)
            if hasattr(self, 'lbl_lp_desc'):
                if is_lamina:
                    self.lbl_lp_desc.setText(
                        "Sistema compuesto: Muro de block perimetral inferior (0.20 m a 4.00 m) "
                        "y cierre superior de Lámina Metálica Acanalada que remata en alero/pretil."
                    )
                else:
                    self.lbl_lp_desc.setText(
                        "Sistema Panel: Muro sobre Dala de Desplante de concreto "
                        "y cerramiento de Panel Aislado Multipanel continua hasta el remate superior (alero/pretil)."
                    )

    def _on_update(self):
        if getattr(self, '_is_loading', False):
            return
        if hasattr(self, 'txt_proj'):
            self.warehouse.project_name = self.txt_proj.text()
        num_grids_x = self.sp_grids_x.value()
        num_grids_y = self.sp_grids_y.value()
        bay_x = self.sp_bay_x.value()
        bay_y = self.sp_bay_y.value()

        num_bays_x = max(1, num_grids_x - 1)
        num_bays_y = max(1, num_grids_y - 1)

        self.warehouse.num_bays_x = num_bays_x
        self.warehouse.num_bays_y = num_bays_y
        self.warehouse.bay_spacing_x = bay_x
        self.warehouse.bay_spacing_y = bay_y
        self.warehouse.width_x = round(num_bays_x * bay_x, 3)
        self.warehouse.length_y = round(num_bays_y * bay_y, 3)
        if hasattr(self, 'sp_off_x'):
            self.warehouse.grid_offset_lateral = self.sp_off_x.value()
        if hasattr(self, 'sp_off_y'):
            self.warehouse.grid_offset_front = self.sp_off_y.value()

        if hasattr(self, 'lbl_result_x'):
            self.lbl_result_x.setText(f"<b>{self.warehouse.width_x:.2f} m</b>  ({num_bays_x} bahías × {bay_x:.2f} m)")
        if hasattr(self, 'lbl_result_y'):
            self.lbl_result_y.setText(f"<b>{self.warehouse.length_y:.2f} m</b>  ({num_bays_y} bahías × {bay_y:.2f} m)")

        if hasattr(self, 'sp_clear_h'):
            self.warehouse.clear_height = self.sp_clear_h.value()
        if hasattr(self, 'sp_slope'):
            self.warehouse.slope_percent = self.sp_slope.value()
        self.warehouse.parapet_height = self.sp_parapet.value()
        self.warehouse.roof_type_shape = "Dos Aguas"

        self.warehouse.selected_wall_type = self.cb_wall_type.currentText()
        if hasattr(self, 'cb_grout'):
            self.warehouse.grout_thickness = self.cb_grout.currentData() or 0.05

        if hasattr(self, 'cb_wall_base_level') and self.cb_wall_base_level.count() > 0:
            base_data = self.cb_wall_base_level.currentData()
            if base_data:
                self.warehouse.wall_base_level = base_data
        if hasattr(self, 'cb_wall_top_level') and self.cb_wall_top_level.count() > 0:
            top_data = self.cb_wall_top_level.currentData()
            if top_data:
                self.warehouse.wall_top_level = top_data

        ws_curr = (self.warehouse.wall_system or "Tilt up").lower()
        if hasattr(self, 'rb_tilt_up') and self.rb_tilt_up and self.system_card is not None and self.system_card.isVisible():
            if self.rb_tilt_up.isChecked():
                self.warehouse.wall_system = "Tilt up"
            else:
                self.warehouse.wall_system = "Precast"
            ws_curr = (self.warehouse.wall_system or "Tilt up").lower()

        is_tu_sys = "tilt" in ws_curr
        is_pc_sys = "precast" in ws_curr
        is_lam_sys = not is_tu_sys and not is_pc_sys
        if hasattr(self, 'grp_tilt_up'):
            self.grp_tilt_up.setVisible(is_tu_sys)
        if hasattr(self, 'grp_precast'):
            self.grp_precast.setVisible(is_pc_sys)
        if hasattr(self, 'grp_lamina_panel'):
            self.grp_lamina_panel.setVisible(is_lam_sys)
        if hasattr(self, 'w_sec_col'):
            self.w_sec_col.setVisible(not is_tu_sys)

        if is_tu_sys:
            self.warehouse.walls_per_bay = self.sp_walls_bay.value()
            if hasattr(self, 'cb_tilt_joint'):
                self.warehouse.tilt_up_joint = self.cb_tilt_joint.currentData() or 0.019
            if hasattr(self, 'cb_tu_grid_offset'):
                tu_off = self.cb_tu_grid_offset.currentData() if self.cb_tu_grid_offset.currentData() is not None else 0.4572
                self.warehouse.front_grid_offset = tu_off
                self.warehouse.lateral_grid_offset = tu_off
            self.warehouse.selected_secundary_col = ""  # No secundaria en Tilt up
        elif is_pc_sys:
            if hasattr(self, 'sp_pc_walls_bay'):
                self.warehouse.walls_per_bay = self.sp_pc_walls_bay.value()
            if hasattr(self, 'cb_pc_v_joint'):
                self.warehouse.vertical_joint = self.cb_pc_v_joint.currentData() or 0.019
            if hasattr(self, 'cb_pc_h_joint'):
                self.warehouse.horizontal_joint = self.cb_pc_h_joint.currentData() or 0.0127
            if hasattr(self, 'cb_pc_front_offset'):
                self.warehouse.front_grid_offset = self.cb_pc_front_offset.currentData() if self.cb_pc_front_offset.currentData() is not None else 0.4572
            self.warehouse.lateral_grid_offset = 0.0  # En precast NO existe desfase lateral X
            if hasattr(self, 'sp_interior_levels'):
                self.warehouse.interior_levels_count = self.sp_interior_levels.value()
            if hasattr(self, 'cb_sec_col'):
                self.warehouse.selected_secundary_col = self.cb_sec_col.currentText()
        else:
            # Sistema Lámina / Panel:
            self.warehouse.walls_per_bay = 1
            is_lam_chosen = self.chk_wall_lamina.isChecked() if hasattr(self, 'chk_wall_lamina') else True
            self.warehouse.lamina_wall_subtype = "Lámina" if is_lam_chosen else "Panel"
            if is_lam_chosen:
                if hasattr(self, 'sp_block_wall_h'):
                    self.warehouse.block_wall_height = self.sp_block_wall_h.value()
            else:
                if hasattr(self, 'sp_dala_depth'):
                    self.warehouse.dala_height = self.sp_dala_depth.value()
                if hasattr(self, 'sp_dala_width'):
                    self.warehouse.dala_width = self.sp_dala_width.value()
            if hasattr(self, 'cb_lp_front_offset'):
                lp_off = self.cb_lp_front_offset.currentData()
                self.warehouse.front_grid_offset = lp_off if lp_off is not None else 0.3048
            else:
                self.warehouse.front_grid_offset = 0.3048
            self.warehouse.lateral_grid_offset = 0.0
            if hasattr(self, 'cb_sec_col'):
                self.warehouse.selected_secundary_col = self.cb_sec_col.currentText()
            if hasattr(self, 'sp_cfg_est_max_col_span'):
                try:
                    cfg_est = load_disciplines_config().get("estructura", {})
                    if "longitud_max_col_secundaria_m" in cfg_est:
                        self.warehouse.max_secondary_col_span = float(cfg_est["longitud_max_col_secundaria_m"])
                except Exception:
                    pass

        self.warehouse.selected_primary_col = self.cb_prim_col.currentText()
        if hasattr(self, 'cb_roof_system'):
            self.warehouse.roof_structural_system = self.cb_roof_system.currentText()
        if hasattr(self, 'cb_main_beam'):
            if "Armadura" in getattr(self.warehouse, 'roof_structural_system', "Armaduras"):
                self.warehouse.selected_truss_framing = self.cb_main_beam.currentText()
            else:
                self.warehouse.selected_main_beam = self.cb_main_beam.currentText()
        if hasattr(self, 'sp_main_depth'):
            self.warehouse.main_beam_depth = self.sp_main_depth.value()
        if hasattr(self, 'cb_sec_beam'):
            self.warehouse.selected_secondary_framing = self.cb_sec_beam.currentText()
        if hasattr(self, 'sp_joist_spacing'):
            self.warehouse.joist_spacing = self.sp_joist_spacing.value()
        if hasattr(self, 'sp_sec_depth'):
            self.warehouse.secondary_beam_depth = self.sp_sec_depth.value()
        if hasattr(self, 'sp_joist_heel'):
            self.warehouse.joist_angle_height = self.sp_joist_heel.value()
        if hasattr(self, 'cb_perim_beam'):
            self.warehouse.selected_perimetral_framing = self.cb_perim_beam.currentText()
        if hasattr(self, 'cb_floor'):
            self.warehouse.selected_floor_type = self.cb_floor.currentText()

        # Sincronizar el contorno del firme principal con el paño interior del muro (block / dala / precast / tilt-up)
        nave_f = self.warehouse.get_nave_firme() if hasattr(self.warehouse, 'get_nave_firme') else None
        if nave_f and not nave_f.get("is_custom_sketch", False) and hasattr(self.warehouse, 'sync_nave_firme_with_walls'):
            self.warehouse.sync_nave_firme_with_walls()
            self._refresh_firme_table_data()

        if hasattr(self, 'cb_dock_type'):
            self.warehouse.dock_curtain_type = self.cb_dock_type.currentText()
            self.warehouse.dock_count = self.sp_docks_count.value()
            self.warehouse.dock_spacing = self.sp_dock_spacing.value()
            self.warehouse.dock_facade = self.cb_dock_facade.currentData() or "Sur"
            self.warehouse.dock_offset_start = self.sp_dock_start.value()

        if hasattr(self, 'cb_emerg_door'):
            self.warehouse.emergency_door_type = self.cb_emerg_door.currentText()
            self.warehouse.emergency_doors_count = self.sp_emerg_count.value()
            if hasattr(self, 'cb_emerg_facade'):
                self.warehouse.emergency_door_facade = self.cb_emerg_facade.currentData() or "Laterales"

        if hasattr(self, 'cb_rapid'):
            self.warehouse.rapid_curtain_type = self.cb_rapid.currentText()
            self.warehouse.rapid_curtains_count = self.sp_rapid_count.value()
            if hasattr(self, 'cb_rapid_facade'):
                self.warehouse.rapid_curtain_facade = self.cb_rapid_facade.currentData() or "Sur"

        if hasattr(self, 'cb_ko'):
            self.warehouse.ko_type = self.cb_ko.currentText()
            self.warehouse.ko_count = self.sp_ko_count.value()
            if hasattr(self, 'cb_ko_facade'):
                self.warehouse.ko_facade = self.cb_ko_facade.currentData() or "Sur"

        if hasattr(self, 'cb_win'):
            self.warehouse.window_type = self.cb_win.currentText()
            self.warehouse.window_count = self.sp_win_count.value()
            self.warehouse.window_sill_height = self.sp_win_sill.value()
            if hasattr(self, 'cb_win_facade'):
                self.warehouse.window_facade = self.cb_win_facade.currentData() or "Norte"

        if hasattr(self, 'cb_louver'):
            self.warehouse.louver_type = self.cb_louver.currentText()
            self.warehouse.louver_count = self.sp_louver_count.value()
            if hasattr(self, 'cb_louver_facade'):
                self.warehouse.louver_facade = self.cb_louver_facade.currentData() or "Sur"

        # Roof & Skylights
        if hasattr(self, 'sp_sky_width'):
            if hasattr(self, 'chk_norm_nom'):
                self.warehouse.skylight_norm = "NOM" if self.chk_norm_nom.isChecked() else "FM"
            if hasattr(self, 'chk_mode_percent'):
                is_pct_mode = self.chk_mode_percent.isChecked()
                self.warehouse.skylight_mode = "percent" if is_pct_mode else "count"
                self.sp_sky_percent.setEnabled(is_pct_mode)
                self.sp_sky_count.setEnabled(not is_pct_mode)
            max_len = self.warehouse.get_max_skylight_length()
            current_l = self.sp_sky_length.value()
            self.sp_sky_length.blockSignals(True)
            self.sp_sky_length.setMaximum(max_len)
            if current_l > max_len:
                self.sp_sky_length.setValue(max_len)
                self.warehouse.skylight_length = max_len
            self.sp_sky_length.blockSignals(False)

            if hasattr(self, 'cb_roof_panel'):
                self.warehouse.selected_roof_type = self.cb_roof_panel.currentText()
            if hasattr(self, 'cb_sky_type'):
                self.warehouse.skylight_type = self.cb_sky_type.currentData() or "domo"

            if getattr(self.warehouse, 'skylight_type', 'domo') == "lamina":
                self.warehouse.skylight_width = self.warehouse.get_effective_roof_sheet_width()
            else:
                self.warehouse.skylight_width = self.sp_sky_width.value()
            self.warehouse.skylight_length = self.sp_sky_length.value()
            if hasattr(self, 'btn_sky_per_bay_1'):
                self.warehouse.skylight_pattern = self._get_current_sky_pattern()
            elif hasattr(self, 'cb_sky_pattern') and self.cb_sky_pattern:
                self.warehouse.skylight_pattern = self.cb_sky_pattern.currentData() or "all_single"
            if hasattr(self, 'btn_sky_loc_centered'):
                self.warehouse.skylight_placement = "centered" if self.btn_sky_loc_centered.isChecked() else "ridge"
            self.warehouse.skylight_percent = self.sp_sky_percent.value()
            self.warehouse.skylight_count = self.sp_sky_count.value()

            if hasattr(self, 'cb_roof_panel'):
                self.warehouse.selected_roof_type = self.cb_roof_panel.currentText()
            if hasattr(self, 'sp_roof_slope'):
                self.warehouse.slope_percent = self.sp_roof_slope.value()

            skys = self.warehouse.calculate_skylights()
            real_count = len(skys)
            if is_pct_mode:
                self.warehouse.skylight_count = real_count
                if hasattr(self, 'sp_sky_count') and not getattr(self, '_syncing_sky', False):
                    self.sp_sky_count.blockSignals(True)
                    self.sp_sky_count.setValue(real_count)
                    self.sp_sky_count.blockSignals(False)
            else:
                self.warehouse.skylight_count = self.sp_sky_count.value()

            area_tot = float(self.warehouse.width_x) * float(self.warehouse.length_y)
            area_one = float(self.warehouse.skylight_width) * float(self.warehouse.skylight_length)
            area_all = len(skys) * area_one
            pct_actual = (area_all / max(1.0, area_tot)) * 100.0

            pattern_labels = {
                "alternate_single": "Bahías Alternas (1 Domo - Uno sí, uno libre)",
                "alternate_double": "Bahías Alternas (2 Domos Laterales - Uno sí, uno libre)",
                "all_single": "Todos los Ejes (1 Domo Centrado)",
                "all_double": "Todos los Ejes (2 Domos Laterales)",
            }
            pat_text = pattern_labels.get(getattr(self.warehouse, 'skylight_pattern', 'all_single'), "Estándar")
            d_restr = self.warehouse.get_skylight_restriction_distance()
            norm_code = getattr(self.warehouse, 'skylight_norm', 'FM')

            # Manejo del Warning de FM Global si H/6 < 3.0 m
            if hasattr(self, 'lbl_fm_warning'):
                if norm_code == "FM":
                    raw_fm = self.warehouse.get_fm_raw_distance() if hasattr(self.warehouse, 'get_fm_raw_distance') else d_restr
                    if raw_fm < 3.00:
                        self.lbl_fm_warning.setText(
                            f"<b>AVISO FM GLOBAL:</b> El cálculo H/6 ({raw_fm:.2f} m) es menor a 3.00 m. Por criterio de diseño se aplica la restricción mínima de <b>3.00 m</b>."
                        )
                        self.lbl_fm_warning.setVisible(True)
                    else:
                        self.lbl_fm_warning.setVisible(False)
                else:
                    self.lbl_fm_warning.setVisible(False)

            if norm_code == "FM":
                raw_fm = self.warehouse.get_fm_raw_distance() if hasattr(self.warehouse, 'get_fm_raw_distance') else d_restr
                if raw_fm < 3.00:
                    norm_desc = f"FM Global ({d_restr:.2f} m [Mínimo normativo, H/6 = {raw_fm:.2f} m])"
                else:
                    norm_desc = f"FM Global ({d_restr:.2f} m [H/6])"
            else:
                norm_desc = f"NOM (Fija = {d_restr:.2f} m)"

            is_viable, v_reason = self._check_skylight_viability()
            is_sky_modeled = getattr(self.warehouse, 'skylights_modeled', False)
            if not is_viable:
                status_badge = "<span style='color: #EF4444; font-weight: bold;'>DISEÑO NO VIABLE</span>"
            elif is_sky_modeled:
                status_badge = "<span style='color: #10B981; font-weight: bold;'>MODELADO (Activo en 2D/3D)</span>"
            else:
                status_badge = "<span style='color: #F59E0B; font-weight: bold;'>VIABLE - PENDIENTE DE MODELAR (Pulse 'Modelar')</span>"

            loc_desc = "Centrado al espacio disponible" if getattr(self.warehouse, 'skylight_placement', 'ridge') == 'centered' else "Alineado a cumbrera central"
            if hasattr(self, 'lbl_sky_info'):
                self.lbl_sky_info.setText(
                    f"• <b>Estado en Modelo:</b> {status_badge}<br>"
                    f"• <b>Tipo de Skylight:</b> {'Tipo Domo (Termoformado con bordillo)' if getattr(self.warehouse, 'skylight_type', 'domo') == 'domo' else 'Tipo Lámina Traslúcida (Engargolada)'}<br>"
                    f"• <b>Ubicación en Cubierta:</b> {loc_desc}<br>"
                    f"• <b>Criterio Normativo:</b> {norm_desc}<br>"
                    f"• <b>Restricción de Borde/Cumbrera:</b> {d_restr:.2f} m (Largo máx: {max_len:.2f} m)<br>"
                    f"• <b>Patrón Activo:</b> {pat_text}<br>"
                    f"• <b>Total Domos Generados:</b> {len(skys)} piezas<br>"
                    f"• <b>Dimensiones por Domo:</b> {self.warehouse.skylight_width:.2f} × {self.warehouse.skylight_length:.2f} m ({area_one:.2f} m²)<br>"
                    f"• <b>Área Total de Domos:</b> {area_all:.1f} m² ({pct_actual:.2f}% de iluminación natural)"
                )
            self._update_sky_model_button_style()

        # Paso de Gato (Catwalk)
        if hasattr(self, 'sp_catwalk_width'):
            self.warehouse.catwalk_width = float(self.sp_catwalk_width.value())
            sep_cw = self.warehouse.get_catwalk_separation_distance() if hasattr(self.warehouse, 'get_catwalk_separation_distance') else 1.20
            area_cw_thr = self.warehouse.get_catwalk_central_area_threshold() if hasattr(self.warehouse, 'get_catwalk_central_area_threshold') else 25000.0
            if hasattr(self, 'lbl_catwalk_sep_badge'):
                self.lbl_catwalk_sep_badge.setText(
                    f"<b>NORMA DE PASO DE GATO:</b> Recorre <b>todo el perímetro de la cubierta</b> a <b>{sep_cw:.2f} m</b> del borde "
                    f"(en área restringida). Si la nave supera <b>{area_cw_thr:,.0f} m²</b>, se agrega automáticamente una "
                    f"<b>línea vertical central</b> libre de colisión con skylights. "
                    f"<i>Configurable en Configuraciones → Cubierta.</i>"
                )
            cws = self.warehouse.calculate_catwalks() if hasattr(self.warehouse, 'calculate_catwalks') else []
            cw_total_len = sum(float(c.get("length", 0.0)) for c in cws)
            has_central_cw = any(c.get("facade") == "CENTRAL" or c.get("is_central") for c in cws)
            is_cw_modeled = getattr(self.warehouse, 'catwalk_modeled', False)
            cw_status_badge = (
                "<span style='color: #10B981; font-weight: bold;'>MODELADO (Activo en Cubierta y Cortes)</span>"
                if is_cw_modeled else
                "<span style='color: #F59E0B; font-weight: bold;'>PENDIENTE DE MODELAR (Pulse 'Modelar')</span>"
            )
            tramos_desc = f"{len(cws)} tramos (Anillo Perimetral + Línea Central >{area_cw_thr:,.0f} m²)" if has_central_cw else f"{len(cws)} tramos (Anillo Perimetral Continuo)"
            if hasattr(self, 'lbl_catwalk_info'):
                self.lbl_catwalk_info.setText(
                    f"• <b>Estado en Modelo:</b> {cw_status_badge}<br>"
                    f"• <b>Cuantificación Total:</b> <b>{cw_total_len:,.2f} ml</b> (Metros Lineales)<br>"
                    f"• <b>Especificación de Dimensión (Ancho):</b> {self.warehouse.catwalk_width:.2f} m<br>"
                    f"• <b>Separación desde Borde / Canalón:</b> {sep_cw:.2f} m (en área restringida)<br>"
                    f"• <b>Configuración de Tramos:</b> {tramos_desc}"
                )
            self._update_catwalk_model_button_style()

        self.warehouse.gutter_type = self.cb_gutter.currentText()
        self.warehouse.gutter_depth = self.sp_gutter_depth.value()
        self.warehouse.bap_type = self.cb_bap.currentText()

        if hasattr(self, 'tbl_levels') and self.warehouse.custom_levels is None:
            self._populate_levels_table()

        # Terracerías
        if hasattr(self, 'cb_firme_type'):
            self.warehouse.firme_type = self.cb_firme_type.currentText()
        if hasattr(self, 'sp_nave_firme_thickness'):
            self.warehouse.firme_thickness = self.sp_nave_firme_thickness.value()
            if hasattr(self, 'sp_firme_thick'):
                self.sp_firme_thick.blockSignals(True)
                self.sp_firme_thick.setValue(self.warehouse.firme_thickness)
                self.sp_firme_thick.blockSignals(False)
        elif hasattr(self, 'sp_firme_thick'):
            self.warehouse.firme_thickness = self.sp_firme_thick.value()
        if hasattr(self, 'sp_base_thick'):
            self.warehouse.base_thickness = self.sp_base_thick.value()
        if hasattr(self, 'sp_subbase_thick'):
            self.warehouse.subbase_thickness = self.sp_subbase_thick.value()
        if hasattr(self, 'sp_subrasante_thick'):
            self.warehouse.subrasante_thickness = self.sp_subrasante_thick.value()

        if hasattr(self, 'lbl_earthwork_total'):
            tot = self.warehouse.firme_thickness + self.warehouse.base_thickness + self.warehouse.subbase_thickness + self.warehouse.subrasante_thickness
            self.lbl_earthwork_total.setText(f"<b>Espesor Total Estrato:</b> {tot:.2f} m ({int(round(tot*100))} cm)")
        if hasattr(self, 'earthwork_preview'):
            self.earthwork_preview.update()

        self.params_changed.emit()


    def set_theme(self, theme_name: str):
        self.current_theme = theme_name
        bg_surface = "#18283A"
        bg_card = "#18283A"
        border_col = "#254467"
        text_col = "#F1F5F9"

        if hasattr(self, 'nav_col') and self.nav_col:
            self.nav_col.setStyleSheet("""
                QFrame {
                    background-color: #18283A;
                    border: 1px solid #254467;
                    border-radius: 8px;
                }
                QToolButton#navButton, QPushButton#navButton {
                    background-color: transparent;
                    color: #BFD1E5;
                    border: none;
                    border-radius: 6px;
                    padding: 5px 1px 4px 1px;
                    margin: 2px 3px;
                    text-align: center;
                    font-size: 10px;
                    font-weight: 600;
                }
                QToolButton#navButton:hover, QPushButton#navButton:hover {
                    background-color: #254467;
                    color: #FFFFFF;
                }
                QToolButton#navButton[active="true"], QPushButton#navButton[active="true"] {
                    background-color: #E65A28;
                    color: #FFFFFF;
                    font-weight: bold;
                }
            """)
        if hasattr(self, 'system_card') and self.system_card:
            self.system_card.setStyleSheet("""
                QFrame {
                    background-color: #18283A;
                    border: 1px solid #254467;
                    border-radius: 8px;
                    padding: 6px;
                }
            """)
        if hasattr(self, 'stack') and self.stack:
            stack_style = """
                QStackedWidget {
                    background-color: #18283A;
                    border: 1px solid #254467;
                    border-radius: 8px;
                }
                QScrollArea, QScrollArea > QWidget > QWidget {
                    background-color: #18283A;
                    border: none;
                }
                QGroupBox {
                    background-color: #18283A;
                    border: 1px solid #254467;
                    border-radius: 8px;
                    margin-top: 22px;
                    font-weight: bold;
                    font-size: 12px;
                    color: #BFD1E5;
                    padding: 12px 8px 8px 8px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    subcontrol-position: top left;
                    left: 10px;
                    padding: 3px 10px;
                    background-color: #E65A28;
                    border-radius: 5px;
                    border: 1px solid #E65A28;
                    color: #FFFFFF;
                    font-weight: bold;
                    font-size: 11px;
                }
                QLabel {
                    color: #F1F5F9;
                    font-size: 12px;
                    background-color: transparent;
                }
                QRadioButton {
                    color: #F1F5F9;
                    font-size: 12px;
                    font-weight: bold;
                    spacing: 6px;
                    padding: 3px 6px;
                    background-color: transparent;
                }
                QRadioButton:hover {
                    background-color: #254467;
                    border-radius: 4px;
                }
                QRadioButton::indicator {
                    width: 16px;
                    height: 16px;
                    border-radius: 8px;
                    border: 2px solid #6990AB;
                    background-color: #101A26;
                }
                QRadioButton::indicator:hover {
                    border-color: #E65A28;
                }
                QRadioButton::indicator:checked {
                    border: 2px solid #E65A28;
                    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 #ffffff, stop:0.45 #E65A28, stop:0.6 #E65A28, stop:0.75 transparent);
                }
                QLineEdit, QComboBox {
                    background-color: #101A26;
                    color: #FFFFFF;
                    border: 1px solid #3F6183;
                    border-radius: 6px;
                    padding: 4px 8px;
                    min-height: 24px;
                    selection-background-color: #E65A28;
                    selection-color: #FFFFFF;
                }
                QLineEdit:focus, QComboBox:focus {
                    border: 1.5px solid #E65A28;
                    background-color: #142233;
                }
                QDoubleSpinBox, QSpinBox {
                    background-color: #101A26;
                    color: #FFFFFF;
                    border: 1px solid #3F6183;
                    border-radius: 6px;
                    padding-top: 4px;
                    padding-bottom: 4px;
                    padding-left: 8px;
                    padding-right: 56px;
                    min-height: 24px;
                    selection-background-color: #E65A28;
                    selection-color: #FFFFFF;
                }
                QDoubleSpinBox:focus, QSpinBox:focus {
                    border: 1.5px solid #E65A28;
                    background-color: #142233;
                }
                QDoubleSpinBox:disabled, QSpinBox:disabled {
                    background-color: #0c1520;
                    color: #557086;
                    border: 1px dashed #22374d;
                }
                QSpinBox::up-button, QDoubleSpinBox::up-button {
                    subcontrol-origin: border;
                    subcontrol-position: center right;
                    right: 28px;
                    width: 24px;
                    height: 24px;
                    background-color: #162436;
                    border: 1px solid #3F6183;
                    border-radius: 4px;
                    margin: 2px 0px;
                }
                QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {
                    background-color: #E65A28;
                    border-color: #E65A28;
                }
                QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed {
                    background-color: #C04318;
                }
                QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
                    image: url("__CHEVRON_UP_DARK__");
                    width: 14px;
                    height: 14px;
                }
                QSpinBox::down-button, QDoubleSpinBox::down-button {
                    subcontrol-origin: border;
                    subcontrol-position: center right;
                    right: 2px;
                    width: 24px;
                    height: 24px;
                    background-color: #162436;
                    border: 1px solid #3F6183;
                    border-radius: 4px;
                    margin: 2px 0px;
                }
                QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
                    background-color: #E65A28;
                    border-color: #E65A28;
                }
                QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
                    background-color: #C04318;
                }
                QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
                    image: url("__CHEVRON_DOWN_DARK__");
                    width: 14px;
                    height: 14px;
                }
                QComboBox::drop-down {
                    subcontrol-origin: padding;
                    subcontrol-position: top right;
                    width: 26px;
                    border-left: 1px solid #3F6183;
                    background-color: #142233;
                    border-top-right-radius: 6px;
                    border-bottom-right-radius: 6px;
                }
                QComboBox::drop-down:hover {
                    background-color: #254467;
                }
                QComboBox::down-arrow {
                    image: url("__CHEVRON_DARK__");
                    width: 14px;
                    height: 14px;
                }
                QComboBox::down-arrow:hover {
                    image: url("__CHEVRON_DARK_HOVER__");
                }
                QComboBox::down-arrow:on {
                    image: url("__CHEVRON_DARK_ON__");
                }
                QComboBox QAbstractItemView {
                    background-color: #18283A;
                    color: #FFFFFF;
                    border: 1px solid #3F6183;
                    selection-background-color: #E65A28;
                    selection-color: #FFFFFF;
                }
            """
            stack_style = stack_style.replace("__CHEVRON_DARK__", CHEVRON_DARK_PATH) \
                                     .replace("__CHEVRON_DARK_HOVER__", CHEVRON_DARK_HOVER_PATH) \
                                     .replace("__CHEVRON_DARK_ON__", CHEVRON_DARK_ON_PATH) \
                                     .replace("__CHEVRON_UP_DARK__", CHEVRON_UP_DARK_PATH) \
                                     .replace("__CHEVRON_DOWN_DARK__", CHEVRON_DOWN_DARK_PATH)
            self.stack.setStyleSheet(stack_style)

        # Update all stack pages and scroll wrappers
        for page in getattr(self, 'pages', []):
            page.setStyleSheet("background-color: #18283A;")

        for scroll, content in getattr(self, 'scroll_areas', []):
            scroll.setStyleSheet("QScrollArea { background-color: #18283A; border: none; }")
            content.setStyleSheet("background-color: #18283A;")

        if hasattr(self, 'levels_hdr_frame') and self.levels_hdr_frame:
            self.levels_hdr_frame.setStyleSheet("QFrame { background-color: #18283A; border: 1px solid #254467; border-radius: 8px; padding: 4px; }")

        if hasattr(self, 'levels_kpi_frame') and self.levels_kpi_frame:
            self.levels_kpi_frame.setStyleSheet("QFrame { background-color: #101A26; border: 1px solid #254467; border-radius: 6px; padding: 2px; }")

        if hasattr(self, 'tbl_levels') and self.tbl_levels:
            tbl_bg = "#101A26"
            hdr_bg = "#18283A"
            hdr_fg = "#BFD1E5"
            item_fg = "#FFFFFF"
            border_col = "#254467"
            self.tbl_levels.setStyleSheet(f"""
                QTableWidget {{
                    background-color: {tbl_bg};
                    border: 1px solid {border_col};
                    border-radius: 6px;
                    color: {item_fg};
                    gridline-color: {border_col};
                    font-size: 11px;
                }}
                QHeaderView::section {{
                    background-color: {hdr_bg};
                    color: {hdr_fg};
                    font-weight: bold;
                    padding: 5px;
                    border: 1px solid {border_col};
                    font-size: 11px;
                }}
                QTableWidget::item {{
                    padding: 2px;
                }}
            """)

        badge_bg = "#101A26"
        badge_fg = "#F8FAFC"
        badge_bdr = "#3F6183"
        b_style = f"QLabel {{ background-color: {badge_bg}; color: {badge_fg}; border: 1.5px solid {badge_bdr}; border-radius: 6px; padding: 6px 10px; font-size: 11px; font-weight: bold; }}"
        if hasattr(self, 'lbl_result_x') and self.lbl_result_x:
            self.lbl_result_x.setStyleSheet(b_style)
        if hasattr(self, 'lbl_result_y') and self.lbl_result_y:
            self.lbl_result_y.setStyleSheet(b_style)

        self._apply_radio_theme()

    def set_warehouse(self, new_warehouse):
        """Actualiza el panel con un nuevo modelo de almacén al abrir o crear un proyecto."""
        self._is_loading = True
        self.warehouse = new_warehouse
        is_mod = getattr(self.warehouse, 'is_modeled', True)
        self.update_nave_modeled_status(is_mod)
        if hasattr(self.warehouse, 'traced_perimeter_points') and self.warehouse.traced_perimeter_points:
            w = float(self.warehouse.width_x)
            l = float(self.warehouse.length_y)
            self.update_trace_info(self.warehouse.traced_perimeter_points, w, l)
        self.blockSignals(True)
        try:
            # 1. Sistema constructivo
            ws_low = self.warehouse.wall_system.lower()
            is_tu = "tilt" in ws_low
            is_pc = "precast" in ws_low
            is_lam = not is_tu and not is_pc
            if hasattr(self, 'rb_tilt_up') and hasattr(self, 'rb_precast'):
                if is_tu:
                    self.rb_tilt_up.setChecked(True)
                else:
                    self.rb_precast.setChecked(True)
            if hasattr(self, 'grp_tilt_up'):
                self.grp_tilt_up.setVisible(is_tu)
            if hasattr(self, 'grp_precast'):
                self.grp_precast.setVisible(is_pc)
            if hasattr(self, 'grp_lamina_panel'):
                self.grp_lamina_panel.setVisible(is_lam)
            if hasattr(self, 'w_sec_col'):
                self.w_sec_col.setVisible(not is_tu)
            if is_lam:
                is_lam_sub = getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina') == 'Lámina'
                if hasattr(self, 'chk_wall_lamina') and hasattr(self, 'chk_wall_panel'):
                    self.chk_wall_lamina.blockSignals(True)
                    self.chk_wall_panel.blockSignals(True)
                    self.chk_wall_lamina.setChecked(is_lam_sub)
                    self.chk_wall_panel.setChecked(not is_lam_sub)
                    self.chk_wall_lamina.blockSignals(False)
                    self.chk_wall_panel.blockSignals(False)
                if hasattr(self, 'sp_dala_depth'):
                    self.sp_dala_depth.setValue(float(getattr(self.warehouse, 'dala_height', 0.30)))
                if hasattr(self, 'sp_dala_width'):
                    self.sp_dala_width.setValue(float(getattr(self.warehouse, 'dala_width', 0.20)))
                if hasattr(self, 'sp_block_wall_h'):
                    self.sp_block_wall_h.setValue(float(getattr(self.warehouse, 'block_wall_height', 2.40)))
                if hasattr(self, 'cb_lp_front_offset'):
                    f_off_lp = float(getattr(self.warehouse, 'front_grid_offset', 0.3048))
                    best_idx = self.cb_lp_front_offset.findData(0.3048)
                    for i in range(self.cb_lp_front_offset.count()):
                        d_val = self.cb_lp_front_offset.itemData(i)
                        if d_val is not None and abs(float(d_val) - f_off_lp) < 0.01:
                            best_idx = i
                            break
                    if best_idx >= 0:
                        self.cb_lp_front_offset.setCurrentIndex(best_idx)
                        self.warehouse.front_grid_offset = float(self.cb_lp_front_offset.itemData(best_idx))
                if not self.warehouse.selected_wall_type or "TILT" in self.warehouse.selected_wall_type or "PRECAST" in self.warehouse.selected_wall_type:
                    self.warehouse.selected_wall_type = 'Basic Wall: HMO_BLOCK_6"'
                    if hasattr(self, 'cb_wall_type'):
                        self.cb_wall_type.setCurrentText('Basic Wall: HMO_BLOCK_6"')
            else:
                if hasattr(self, 'sp_block_wall_h'):
                    self.sp_block_wall_h.setValue(float(getattr(self.warehouse, 'block_wall_height', 2.40)))
            if hasattr(self, 'cb_lamina_subtype'):
                idx_s = self.cb_lamina_subtype.findData(getattr(self.warehouse, 'lamina_wall_subtype', 'Lámina'))
                if idx_s >= 0:
                    self.cb_lamina_subtype.setCurrentIndex(idx_s)
            self._update_lamina_panel_controls()

            # 2. Proyecto y Dimensiones
            if hasattr(self, 'txt_proj'):
                self.txt_proj.setText(self.warehouse.project_name)
            if hasattr(self, 'sp_grids_x'):
                self.sp_grids_x.setValue(self.warehouse.num_bays_x + 1)
            if hasattr(self, 'sp_grids_y'):
                self.sp_grids_y.setValue(self.warehouse.num_bays_y + 1)
            if hasattr(self, 'sp_bay_x'):
                self.sp_bay_x.setValue(self.warehouse.bay_spacing_x)
            if hasattr(self, 'sp_bay_y'):
                self.sp_bay_y.setValue(self.warehouse.bay_spacing_y)
            if hasattr(self, 'sp_clear_h'):
                self.sp_clear_h.setValue(self.warehouse.clear_height)
            if hasattr(self, 'sp_slope'):
                self.sp_slope.setValue(self.warehouse.slope_percent)
            if hasattr(self, 'sp_parapet'):
                self.sp_parapet.setValue(self.warehouse.parapet_height)

            # 3. Muros
            if hasattr(self, 'sp_walls_bay'):
                self.sp_walls_bay.setValue(self.warehouse.walls_per_bay)
            if hasattr(self, 'sp_pc_walls_bay'):
                self.sp_pc_walls_bay.setValue(self.warehouse.walls_per_bay)
            if hasattr(self, 'cb_wall_type'):
                self.cb_wall_type.setCurrentText(self.warehouse.selected_wall_type)
            if hasattr(self, 'cb_wall_base_level'):
                idx = self.cb_wall_base_level.findData(self.warehouse.wall_base_level)
                if idx >= 0:
                    self.cb_wall_base_level.setCurrentIndex(idx)
            if hasattr(self, 'cb_wall_top_level'):
                idx = self.cb_wall_top_level.findData(self.warehouse.wall_top_level)
                if idx >= 0:
                    self.cb_wall_top_level.setCurrentIndex(idx)
            if hasattr(self, 'sp_grout'):
                self.sp_grout.setValue(self.warehouse.grout_thickness)
            if hasattr(self, 'sp_tu_joint'):
                self.sp_tu_joint.setValue(self.warehouse.tilt_up_joint)
            if hasattr(self, 'cb_tu_grid_offset'):
                off_m = getattr(self.warehouse, 'front_grid_offset', 0.4572)
                for idx_i in range(self.cb_tu_grid_offset.count()):
                    val = self.cb_tu_grid_offset.itemData(idx_i)
                    if val is not None and abs(val - off_m) < 0.05:
                        self.cb_tu_grid_offset.setCurrentIndex(idx_i)
                        break

            # 4. Estructura
            if hasattr(self, 'cb_prim_col'):
                self.cb_prim_col.setCurrentText(self.warehouse.selected_primary_col)
            if hasattr(self, 'cb_sec_col'):
                self.cb_sec_col.setCurrentText(self.warehouse.selected_secundary_col)
            if hasattr(self, 'cb_roof_system'):
                self.cb_roof_system.setCurrentText(self.warehouse.roof_structural_system)
            if hasattr(self, 'cb_floor'):
                self.cb_floor.setCurrentText(self.warehouse.selected_floor_type)

            # 5. Niveles
            if hasattr(self, 'tbl_levels'):
                self._populate_levels_table()

            # 5.5 Roof & Skylights
            if hasattr(self, 'cb_roof_panel'):
                self.cb_roof_panel.setCurrentText(getattr(self.warehouse, 'selected_roof_type', ''))
            if hasattr(self, 'sp_roof_slope'):
                self.sp_roof_slope.setValue(getattr(self.warehouse, 'slope_percent', 5.0))
            if hasattr(self, 'chk_norm_fm') and hasattr(self, 'chk_norm_nom'):
                is_nom = (getattr(self.warehouse, 'skylight_norm', 'FM') == 'NOM')
                self.chk_norm_nom.setChecked(is_nom)
                self.chk_norm_fm.setChecked(not is_nom)
            if hasattr(self, 'sp_sky_width'):
                max_len = self.warehouse.get_max_skylight_length()
                cur_l = min(float(getattr(self.warehouse, 'skylight_length', 12.00)), max_len)
                self.warehouse.skylight_length = cur_l
                self.sp_sky_length.blockSignals(True)
                self.sp_sky_length.setMaximum(max_len)
                self.sp_sky_length.setValue(cur_l)
                self.sp_sky_length.blockSignals(False)
                cur_w = float(getattr(self.warehouse, 'skylight_width', 1.50))
                self.warehouse.skylight_width = cur_w
                self.sp_sky_width.blockSignals(True)
                self.sp_sky_width.setValue(cur_w)
                self.sp_sky_width.blockSignals(False)
                sky_tp = getattr(self.warehouse, 'skylight_type', 'domo')
                if hasattr(self, 'cb_sky_type'):
                    idx_tp = self.cb_sky_type.findData(sky_tp)
                    if idx_tp >= 0:
                        self.cb_sky_type.setCurrentIndex(idx_tp)
                pat = getattr(self.warehouse, 'skylight_pattern', 'all_single')
                if hasattr(self, 'btn_sky_per_bay_1'):
                    self._sync_sky_pattern_buttons(pat)
                elif hasattr(self, 'cb_sky_pattern') and self.cb_sky_pattern:
                    idx = self.cb_sky_pattern.findData(pat)
                    if idx >= 0:
                        self.cb_sky_pattern.setCurrentIndex(idx)
                cur_loc = getattr(self.warehouse, 'skylight_placement', 'ridge')
                if hasattr(self, 'btn_sky_loc_facade') and hasattr(self, 'btn_sky_loc_centered'):
                    if cur_loc == "centered":
                        self.btn_sky_loc_centered.setChecked(True)
                    else:
                        self.btn_sky_loc_facade.setChecked(True)
                self.sp_sky_percent.setValue(getattr(self.warehouse, 'skylight_percent', 5.0))
                self.sp_sky_count.setValue(getattr(self.warehouse, 'skylight_count', 16))
                self._sync_sky_type_ui()
                self._update_sky_fields_locked_visuals()
                self._update_sky_model_button_style()

            if hasattr(self, 'sp_catwalk_width'):
                self.sp_catwalk_width.blockSignals(True)
                self.sp_catwalk_width.setValue(float(getattr(self.warehouse, 'catwalk_width', 0.60)))
                self.sp_catwalk_width.blockSignals(False)
                self._update_catwalk_model_button_style()

            # 6. Pluviales
            if hasattr(self, 'cb_gutter'):
                self.cb_gutter.setCurrentText(self.warehouse.gutter_type)
            if hasattr(self, 'sp_gutter_depth'):
                self.sp_gutter_depth.setValue(self.warehouse.gutter_depth)
            if hasattr(self, 'cb_bap'):
                self.cb_bap.setCurrentText(self.warehouse.bap_type)

            # 7. Vanos
            if hasattr(self, 'sp_docks_count'):
                self.sp_docks_count.setValue(self.warehouse.dock_count)
            if hasattr(self, 'sp_emerg_count'):
                self.sp_emerg_count.setValue(self.warehouse.emergency_doors_count)
            if hasattr(self, 'sp_win_count'):
                self.sp_win_count.setValue(self.warehouse.window_count)

            # 8. Terracerías
            if hasattr(self, 'cb_firme_type'):
                self.cb_firme_type.setCurrentText(getattr(self.warehouse, 'firme_type', 'Concreto'))
            if hasattr(self, 'sp_firme_thick'):
                self.sp_firme_thick.setValue(getattr(self.warehouse, 'firme_thickness', 0.15))
            if hasattr(self, 'sp_base_thick'):
                self.sp_base_thick.setValue(getattr(self.warehouse, 'base_thickness', 0.20))
            if hasattr(self, 'sp_subbase_thick'):
                self.sp_subbase_thick.setValue(getattr(self.warehouse, 'subbase_thickness', 0.20))
            if hasattr(self, 'sp_subrasante_thick'):
                self.sp_subrasante_thick.setValue(getattr(self.warehouse, 'subrasante_thickness', 0.30))
            if hasattr(self, 'lbl_earthwork_total'):
                tot = (getattr(self.warehouse, 'firme_thickness', 0.15) + 
                       getattr(self.warehouse, 'base_thickness', 0.20) + 
                       getattr(self.warehouse, 'subbase_thickness', 0.20) + 
                       getattr(self.warehouse, 'subrasante_thickness', 0.30))
                self.lbl_earthwork_total.setText(f"<b>Espesor Total Estrato:</b> {tot:.2f} m ({int(round(tot*100))} cm)")
            if hasattr(self, 'earthwork_preview'):
                self.earthwork_preview.update()
            if hasattr(self, 'tbl_grids'):
                self._refresh_grid_editor_table()
            if hasattr(self, 'table_annotations'):
                self.refresh_annotations_table()
            self.update_firme_ui()
            self.update_foundation_ui()

        finally:
            self.blockSignals(False)
            self._is_loading = False
            if hasattr(self, '_on_sky_calculate_clicked'):
                self._on_sky_calculate_clicked()

    def reload_catalog_combos(self):
        def update_cb(cb, key):
            curr = cb.currentText()
            cb.clear()
            items = list(self.catalog.get_list(key))
            if key == "WallTypes" and hasattr(self.warehouse, 'project_wall_types') and self.warehouse.project_wall_types:
                for w in self.warehouse.project_wall_types:
                    nm = w.get("nombre") if isinstance(w, dict) else str(w)
                    if nm and nm not in items:
                        items.append(nm)
            cb.addItems(items)
            if curr in items:
                cb.setCurrentText(curr)

        if hasattr(self, 'cb_wall_type'): update_cb(self.cb_wall_type, "WallTypes")
        if hasattr(self, 'cb_prim_col'): update_cb(self.cb_prim_col, "PrimaryColumnTypes")
        if hasattr(self, 'cb_sec_col'): update_cb(self.cb_sec_col, "SecundaryColumnTypes")
        if hasattr(self, 'cb_truss'): update_cb(self.cb_truss, "TrussFramingTypes")
        if hasattr(self, 'cb_perim_beam'): update_cb(self.cb_perim_beam, "PerimetralFramingTypes")
        if hasattr(self, 'cb_sec_beam'): update_cb(self.cb_sec_beam, "PerimetralFramingTypes")
        if hasattr(self, 'cb_roof_panel'): update_cb(self.cb_roof_panel, "RoofTypes")
        if hasattr(self, 'cb_floor'): update_cb(self.cb_floor, "FloorTypes")
        if hasattr(self, 'cb_dock_type'): update_cb(self.cb_dock_type, "DockTypes")
        if hasattr(self, 'cb_emerg_door'): update_cb(self.cb_emerg_door, "EmergencyDoorTypes")
        if hasattr(self, 'cb_rapid'): update_cb(self.cb_rapid, "RapidCurtainTypes")
        if hasattr(self, 'cb_ko'): update_cb(self.cb_ko, "KOTypes")
        if hasattr(self, 'cb_win'): update_cb(self.cb_win, "WindowTypes")
        if hasattr(self, 'cb_louver'): update_cb(self.cb_louver, "LouverTypes")
        if hasattr(self, 'cb_gutter'): update_cb(self.cb_gutter, "GutterTypes")
        if hasattr(self, 'cb_bap'): update_cb(self.cb_bap, "BAPTypes")

        if hasattr(self, 'tbl_levels'):
            self._populate_levels_table()
        self._populate_wall_levels_combos()
