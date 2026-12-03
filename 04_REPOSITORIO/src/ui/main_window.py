from src.ui.auto_plan_view import AutoPlanView
from src.ui.full_config_widget import FullConfigWidget
import os
import json
import time
from PyQt6.QtWidgets import (
    QMainWindow, QButtonGroup, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QStackedWidget,
    QLabel, QPushButton, QFileDialog, QMessageBox, QTabWidget,
    QFrame, QTextEdit, QStatusBar, QMenu, QDialog, QApplication
)
from PyQt6.QtCore import Qt, QPoint, QEvent, QTimer, QSize
from PyQt6.QtGui import QFont, QIcon, QAction

from src.models.warehouse_data import WarehouseModel
from src.models.catalog_manager import CatalogManager
from src.services.undo_manager import UndoManager
from src.ui.params_panel import ParamsPanel
from src.ui.viewport_2d import Viewport2D
from src.ui.exterior_rooms_library import ExteriorRoomsLibraryWidget
from src.ui.interior_rooms_library import InteriorRoomsLibraryWidget
from src.ui.column_foundation_detail_panel import ColumnFoundationDetailPanel
from src.ui.elevation_view import ElevationView, SectionsDualView
from src.ui.project_info_dialog import ProjectInfoDialog
from src.ui.facades_quad_view import FacadesQuadView
from src.ui.viewport_3d import Viewport3D
from src.ui.quantities_view import QuantitiesView
from src.ui.sheet_view import SheetView
from src.ui.theme import MODERN_DARK_QSS, MODERN_LIGHT_QSS
from src.ui.options_dialog import OptionsDialog, load_user_preferences, save_user_preferences
from src.ui.welcome_screen import WelcomeScreen, add_recent_file
from src.ui.template_manager import CreateTemplateDialog, TemplateManagerDialog, apply_template_to_warehouse
from src.ui.team_dialog import TeamSelectionDialog
from src.ui.assets import get_app_icon, get_logo_pixmap
from src.ui.lucide_icons import get_lucide_icon, get_lucide_pixmap

class ResizableContainer(QWidget):
    """Contenedor flexible que no propaga un minimumSizeHint excesivo a su QSplitter padre."""
    def minimumSizeHint(self):
        return QSize(200, 150)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        parent = self.window()
        if hasattr(parent, '_reposition_collapse_tab'):
            parent._reposition_collapse_tab()


class FlexibleStackedWidget(QStackedWidget):
    """QStackedWidget que sólo reporta el minimumSizeHint de la página ACTIVA acotado,
    evitando que páginas ocultas (como Planos o Presupuestos con tablas) bloqueen
    el redimensionamiento de Diseño."""
    def minimumSizeHint(self):
        cur = self.currentWidget()
        if cur:
            ms = cur.minimumSizeHint()
            return QSize(min(ms.width(), 350), min(ms.height(), 250))
        return QSize(200, 150)


class ResizableEditorWidget(QWidget):
    """Widget de edición que respeta los límites de la ventana principal."""
    def minimumSizeHint(self):
        return QSize(350, 250)

    def showEvent(self, event):
        super().showEvent(event)
        parent = self.window()
        if hasattr(parent, '_ensure_editor_layout_and_collapse_tab'):
            parent._ensure_editor_layout_and_collapse_tab()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        parent = self.window()
        if hasattr(parent, '_reposition_collapse_tab'):
            parent._reposition_collapse_tab()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Core Inn. - Diseño paramétrico")
        self.setWindowIcon(get_app_icon())

        # Forzar icono nativo Win32 (HICON) en la barra de tareas y título para Windows 11
        try:
            import ctypes
            from src.ui.assets import get_icon_path
            ico_path = get_icon_path()
            if ico_path and ico_path.lower().endswith(".ico") and os.path.exists(ico_path):
                hwnd = int(self.winId())
                IMAGE_ICON = 1
                LR_LOADFROMFILE = 0x00000010
                hicon_big = ctypes.windll.user32.LoadImageW(None, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
                hicon_small = ctypes.windll.user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
                if hicon_big:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon_big)   # WM_SETICON, ICON_BIG
                if hicon_small:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon_small) # WM_SETICON, ICON_SMALL
        except Exception:
            pass

        # Dimensionado responsivo adaptado a laptops y monitores
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            target_w = min(1440, max(1000, int(avail.width() * 0.94)))
            target_h = min(900, max(640, int(avail.height() * 0.92)))
            self.resize(target_w, target_h)
            self.move(avail.x() + (avail.width() - target_w) // 2,
                      avail.y() + (avail.height() - target_h) // 2)
        else:
            self.resize(1280, 760)

        # Cargar preferencias y definir Tema Claro (Light) por Defecto
        self.user_prefs = load_user_preferences()
        self.current_theme = self.user_prefs.get("theme", "light")

        # Core Data Models
        self.active_team = "Presupuestos"
        self.catalog = CatalogManager("hmo_template_catalog.json")
        self.warehouse = WarehouseModel()
        try:
            from src.models.config_manager import load_disciplines_config
            _cfg_init = load_disciplines_config()
            _est_init = _cfg_init.get("estructura", {})
            if "longitud_max_col_secundaria_m" in _est_init:
                self.warehouse.max_secondary_col_span = float(_est_init["longitud_max_col_secundaria_m"])
        except Exception:
            pass
        self.warehouse.is_modeled = False
        self.warehouse.traced_perimeter_points = []
        self.current_project_path = None

        # Gestor de Historial de Deshacer / Rehacer (Ctrl+Z / Ctrl+Y)
        self.undo_manager = UndoManager(max_history=50)
        self.undo_manager.set_initial_state(self.warehouse, "Estado Inicial")
        self._last_undo_time = 0.0
        self._last_redo_time = 0.0
        self._params_undo_timer = QTimer(self)
        self._params_undo_timer.setSingleShot(True)
        self._params_undo_timer.setInterval(600)
        self._params_undo_timer.timeout.connect(self._on_params_undo_timeout)

        # Filtro de eventos global para capturar Ctrl+Z y Ctrl+Y en cualquier parte de la aplicación
        app_inst = QApplication.instance()
        if app_inst:
            app_inst.installEventFilter(self)

        self._setup_ui()
        self._apply_theme(self.current_theme)
        self._update_all()

    def _setup_ui(self):
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.main_stack = QStackedWidget()
        self.main_stack.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.main_stack.setStyleSheet("QStackedWidget { background-color: #BFD1E5; }")
        self.setCentralWidget(self.main_stack)
        self.main_stack.currentChanged.connect(self._on_main_stack_changed)

        # ==============================================================
        # PÁGINA 0: PANTALLA DE INICIO (WELCOME SCREEN)
        # ==============================================================
        self.welcome_screen = WelcomeScreen(self)
        self.welcome_screen.new_project_requested.connect(self._start_new_project_from_welcome)
        self.welcome_screen.open_project_requested.connect(self._open_project_path)
        self.main_stack.addWidget(self.welcome_screen)

        # ==============================================================
        # PÁGINA 1: ESPACIO DE TRABAJO Y MODELADO (EDITOR VIEW)
        # ==============================================================
        editor_widget = ResizableEditorWidget()
        editor_widget.setObjectName("editorWidget")
        editor_widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        editor_widget.setStyleSheet("QWidget#editorWidget { background-color: #BFD1E5; }")
        self.editor_widget = editor_widget
        main_layout = QVBoxLayout(editor_widget)
        main_layout.setContentsMargins(12, 10, 12, 8)
        main_layout.setSpacing(10)

        # 1. Header & Actions Bar
        header_bar = self._create_header_bar()
        main_layout.addWidget(header_bar)

        # 2. Main Content Splitter (Left: Controls, Right: Visualizers + Metrics)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(True)
        splitter = self.splitter

        # Left: Params Panel
        self.params_panel = ParamsPanel(self.warehouse, self.catalog)
        self.params_panel.params_changed.connect(self._update_all)
        self.params_panel.collapse_requested.connect(self.toggle_params_panel)
        self.params_panel.exterior_mode_toggled.connect(self._on_exterior_mode_toggled)
        self.params_panel.setMinimumWidth(380)
        splitter.addWidget(self.params_panel)

        # Right: Dashboard & Viewports
        right_container = ResizableContainer()
        self.right_container = right_container
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(4, 0, 0, 0)
        right_layout.setSpacing(6)

        # Pestaña anclada a la línea divisoria del display con la vista previa
        self.btn_collapse_tab = QPushButton(editor_widget)
        self.btn_collapse_tab.setIcon(get_lucide_icon("chevron-left", "#CBD5E1", 13))
        self.btn_collapse_tab.setIconSize(QSize(13, 13))
        self.btn_collapse_tab.setFixedSize(20, 64)
        self.btn_collapse_tab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_tab.setToolTip("Contraer panel de parámetros (Ctrl+B)")
        self.btn_collapse_tab.clicked.connect(self.toggle_params_panel)
        self._update_collapse_tab_style()

        self.splitter.splitterMoved.connect(lambda pos, idx: self._reposition_collapse_tab())
        editor_widget.installEventFilter(self)
        self.splitter.installEventFilter(self)
        right_container.installEventFilter(self)

        # Viewport Tabs (2D Plan, Elevation Section, JSON Config)
        self.viewport_tabs = QTabWidget()
        self.viewport_tabs.setTabsClosable(True)
        self.viewport_tabs.setMovable(True)
        self.viewport_tabs.tabCloseRequested.connect(self._on_tab_close_requested)

        self.viewport_2d = Viewport2D()
        self.viewport_2d.underlay_changed.connect(self._update_editar_menu_state)

        # Barras laterales de bibliotecas de cuartos interiores y exteriores
        self.exterior_library = ExteriorRoomsLibraryWidget()
        self.exterior_library.hide()

        self.interior_library = InteriorRoomsLibraryWidget()
        self.interior_library.hide()

        self.planta_2d_container = QWidget()
        planta_layout = QHBoxLayout(self.planta_2d_container)
        planta_layout.setContentsMargins(0, 0, 0, 0)
        planta_layout.setSpacing(0)
        planta_layout.addWidget(self.viewport_2d, stretch=1)
        planta_layout.addWidget(self.interior_library, stretch=0)
        planta_layout.addWidget(self.exterior_library, stretch=0)

        # 0. Cimentación Preliminar (ubicada antes de la de Planta 2D)
        self.viewport_cimentacion = Viewport2D(is_foundation_mode=True)
        self.viewport_cimentacion.underlay_changed.connect(self._update_editar_menu_state)

        # Panel lateral desplegable en corte de cimentación y columna
        self.cimentacion_detail_panel = ColumnFoundationDetailPanel(self.warehouse)
        self.cimentacion_detail_panel.hide()
        self.cimentacion_detail_panel.model_column_requested.connect(self._on_single_column_modeled)
        self.cimentacion_detail_panel.close_requested.connect(self._on_close_cimentacion_detail)

        self.cimentacion_container = QWidget()
        cim_layout = QHBoxLayout(self.cimentacion_container)
        cim_layout.setContentsMargins(0, 0, 0, 0)
        cim_layout.setSpacing(0)
        cim_layout.addWidget(self.viewport_cimentacion, stretch=1)
        cim_layout.addWidget(self.cimentacion_detail_panel, stretch=0)

        self.viewport_tabs.addTab(self.cimentacion_container, get_lucide_icon("construction", "#0284C7", 16), "Cimentación")

        # 1. Planta
        self.viewport_tabs.addTab(self.planta_2d_container, get_lucide_icon("layout-grid", "#0284C7", 16), "Planta 2D Interactiva")

        # 2. Roof
        self.viewport_roof = Viewport2D(is_roof_mode=True)
        self.viewport_tabs.addTab(self.viewport_roof, get_lucide_icon("layers", "#0284C7", 16), "Roof")

        # 3. Elevaciones
        self.facades_quad_view = FacadesQuadView()
        self.viewport_tabs.addTab(self.facades_quad_view, get_lucide_icon("building-2", "#0284C7", 16), "Elevaciones")

        # 4. Cortes
        self.elevation_view = SectionsDualView()
        self.viewport_tabs.addTab(self.elevation_view, get_lucide_icon("split", "#0284C7", 16), "Cortes")

        # 5. Perspectiva 3D
        self.viewport_3d = Viewport3D()
        self.viewport_3d.set_catalog(self.catalog)
        self.viewport_3d.model_modified.connect(self._update_all)
        self.viewport_tabs.addTab(self.viewport_3d, get_lucide_icon("box", "#0284C7", 16), "Perspectiva 3D")

        self.json_preview = QTextEdit()
        self.json_preview.setReadOnly(True)
        self.json_preview.setFont(QFont("Consolas", 10))
        self.viewport_tabs.addTab(self.json_preview, get_lucide_icon("file-text", "#0284C7", 16), "Configuración JSON para Revit")

        self.viewport_tabs.currentChanged.connect(self._on_tab_changed)
        self.viewport_tabs.setCurrentWidget(self.planta_2d_container)

        # Conexiones Biblioteca Cuartos Exteriores e Interiores
        self.exterior_library.room_placement_requested.connect(self.viewport_2d.start_click_placement)
        self.exterior_library.close_requested.connect(lambda: self.exterior_library.hide())
        self.viewport_2d.exterior_room_modified.connect(self.params_panel.refresh_exterior_rooms_table)
        self.viewport_2d.exterior_room_modified.connect(self._update_all)
        self.viewport_2d.exterior_room_modified.connect(lambda: self.record_undo_state("Modificar Cuarto Exterior"))

        self.interior_library.room_placement_requested.connect(self.viewport_2d.start_click_placement)
        self.interior_library.close_requested.connect(lambda: self.interior_library.hide())
        self.viewport_2d.interior_room_modified.connect(self.params_panel.refresh_interior_rooms_table)
        self.viewport_2d.interior_room_modified.connect(self._update_all)
        self.viewport_2d.interior_room_modified.connect(lambda: self.record_undo_state("Modificar Cuarto Interior"))

        self.params_panel.params_changed.connect(self._schedule_params_undo_record)

        # Conexiones Deshacer / Rehacer desde Viewport 2D
        self.viewport_2d.undo_requested.connect(self.undo)
        self.viewport_2d.redo_requested.connect(self.redo)

        self.params_panel.annotation_visibility_toggled.connect(self.viewport_2d.set_annotation_visibility)
        self.params_panel.exterior_mode_toggled.connect(self._on_exterior_mode_toggled)
        self.params_panel.interior_mode_toggled.connect(self._on_interior_mode_toggled)
        self.params_panel.exterior_colors_updated.connect(self._on_exterior_colors_updated)
        self.params_panel.interior_colors_updated.connect(self._on_interior_colors_updated)
        self.params_panel.disciplines_config_saved.connect(self._on_disciplines_config_saved)
        self.params_panel.open_full_config_requested.connect(self._open_full_config)
        self.params_panel.roof_tab_selected.connect(self._on_roof_tab_selected)

        # Conexiones de trazado interactivo y modelado de Nave
        self.params_panel.nave_tab_toggled.connect(self._on_nave_tab_toggled)
        self.params_panel.start_polyline_tracing_requested.connect(self._on_start_polyline_tracing)
        self.params_panel.start_rect_tracing_requested.connect(self._on_start_rect_tracing)
        self.params_panel.clear_tracing_requested.connect(lambda: (self.viewport_2d.clear_tracing(), self.record_undo_state("Limpiar Trazo Nave")))
        self.params_panel.undo_last_point_requested.connect(self.undo)
        self.params_panel.apply_trace_rect_requested.connect(lambda w, l: (self.viewport_2d.apply_trace_rect(w, l), self.record_undo_state("Trazado Rectangular Nave")))
        self.params_panel.model_warehouse_requested.connect(self.viewport_2d.model_from_trace)
        self.viewport_2d.warehouse_modeled.connect(lambda: self.record_undo_state("Modelar Nave"))
        self.viewport_2d.trace_updated.connect(self.params_panel.update_trace_info)

        # Conexiones de trazado manual de Firmes (By Sketch)
        self.params_panel.firme_tab_toggled.connect(self._on_firme_tab_toggled)
        self.params_panel.firme_selected.connect(self.viewport_2d.set_active_firme)
        self.params_panel.start_firme_polyline_tracing_requested.connect(self._on_start_firme_polyline_tracing)
        self.params_panel.start_firme_rect_tracing_requested.connect(self._on_start_firme_rect_tracing)
        self.params_panel.start_firme_draw_mode_requested.connect(self._on_start_firme_draw_mode)
        self.params_panel.clear_firme_tracing_requested.connect(lambda: (self.viewport_2d.clear_firme_tracing(), self.record_undo_state("Limpiar Boceto Firme")))
        self.params_panel.undo_firme_point_requested.connect(self.undo)
        self.params_panel.apply_firme_sketch_requested.connect(lambda: (self.viewport_2d.apply_firme_sketch(), self.record_undo_state("Asignar Firme")))
        self.params_panel.restore_firme_to_nave_requested.connect(lambda: (self.viewport_2d.restore_firme_to_nave(), self.record_undo_state("Restaurar Firme a Muros")))
        self.viewport_2d.firme_trace_updated.connect(self.params_panel.update_firme_trace_info)

        # Conexiones del Módulo de Cimentación
        self.params_panel.cimentacion_tab_toggled.connect(self._on_cimentacion_tab_toggled)
        self.params_panel.foundation_columns_selection_changed.connect(self._on_foundation_selection_changed_from_panel)
        self.params_panel.foundation_placement_applied.connect(self._update_all)
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.column_foundation_clicked.connect(self._on_column_foundation_clicked)
            self.viewport_cimentacion.status_message_requested.connect(
                lambda msg, dur: self.status_bar.showMessage(msg, dur) if hasattr(self, 'status_bar') else None
            )
        self.viewport_2d.column_foundation_clicked.connect(self._on_column_foundation_clicked)
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.column_foundation_clicked.connect(self._on_column_foundation_clicked)

        # Conexiones del Módulo de Puertas y Sembrado de Vanos
        self.params_panel.puertas_tab_toggled.connect(self._on_puertas_tab_toggled)
        self.params_panel.accesos_tab_toggled.connect(self._on_accesos_tab_toggled)
        if hasattr(self, 'viewport_3d'):
            self.params_panel.batch_place_emergency_door_requested.connect(self.viewport_3d._batch_place_emergency_door)
            self.params_panel.batch_place_dock_requested.connect(self.viewport_3d._batch_place_dock)
            self.params_panel.batch_place_dock_leveler_requested.connect(self.viewport_3d._batch_place_dock_leveler)
            self.params_panel.batch_place_dock_leveler_ko_requested.connect(self.viewport_3d._batch_place_dock_leveler_ko)
            self.params_panel.batch_place_rapid_door_requested.connect(self.viewport_3d._batch_place_rapid_door)
            self.params_panel.batch_place_knockout_requested.connect(self.viewport_3d._batch_place_knockout)
            self.params_panel.batch_place_window_requested.connect(self.viewport_3d._batch_place_window)
            self.params_panel.batch_place_extractor_requested.connect(self.viewport_3d._batch_place_extractor)
            self.params_panel.batch_convert_full_sheet_requested.connect(self.viewport_3d._batch_convert_wall_full_sheet)
            self.params_panel.batch_clear_openings_requested.connect(self.viewport_3d._batch_clear_openings)
            self.params_panel.open_wall_opening_editor_requested.connect(self._on_open_wall_opening_editor)
            self.viewport_3d.wall_selection_changed.connect(self.params_panel.update_puertas_selection_ui)

        self.viewport_2d.warehouse_modeled.connect(self._on_warehouse_modeled)
        self.params_panel.start_grid_editing_requested.connect(self._on_start_grid_editing)
        self.params_panel.reset_grids_requested.connect(self._update_all)
        self.viewport_2d.grid_editor_toggled.connect(self.params_panel.set_grid_editor_active)
        self.viewport_2d.grid_modified.connect(self._update_all)

        # Conexiones de Herramientas de Dibujo y Anotaciones
        self.params_panel.dibujo_tab_selected.connect(self._on_dibujo_tab_selected)
        self.params_panel.draw_tool_selected.connect(self._on_draw_tool_selected)
        self.params_panel.draw_color_changed.connect(self._on_draw_color_changed)
        self.params_panel.draw_text_changed.connect(self._on_draw_text_changed)
        self.params_panel.draw_arrow_toggled.connect(self._on_draw_arrow_toggled)
        self.params_panel.draw_line_style_changed.connect(self._on_draw_line_style_changed)
        self.params_panel.draw_region_type_changed.connect(self._on_draw_region_type_changed)
        self.params_panel.draw_text_type_changed.connect(self._on_draw_text_type_changed)
        self.params_panel.draw_shape_changed.connect(self._on_draw_shape_changed)
        self.params_panel.annotation_selected_in_panel.connect(self._on_annotation_selected_in_panel)
        self.params_panel.annotation_shared_toggled.connect(self._on_annotation_shared_toggled)
        self.params_panel.annotation_deleted.connect(self._on_annotation_deleted)
        self.params_panel.annotations_cleared.connect(self._on_annotations_cleared)

        self.viewport_2d.annotation_selected.connect(self.params_panel.select_annotation_from_viewport)
        self.viewport_2d.annotation_added.connect(self.params_panel.on_annotation_added)
        self.viewport_2d.annotation_added.connect(self._update_all)
        self.viewport_2d.annotation_modified.connect(self.params_panel.refresh_annotations_table)
        self.viewport_2d.annotation_modified.connect(self._update_all)

        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.annotation_selected.connect(self.params_panel.select_annotation_from_viewport)
            self.viewport_roof.annotation_added.connect(self.params_panel.on_annotation_added)
            self.viewport_roof.annotation_added.connect(self._update_all)
            self.viewport_roof.annotation_modified.connect(self.params_panel.refresh_annotations_table)
            self.viewport_roof.annotation_modified.connect(self._update_all)

        self.viewport_2d.status_message_requested.connect(
            lambda msg, dur: self.status_bar.showMessage(msg, dur) if hasattr(self, 'status_bar') else None
        )

        # -------------------------------------------------------------
        # Departamento: Presupuestos (Vista 3D Preliminar + Pestaña Cuantificaciones)
        # -------------------------------------------------------------
        self.presupuestos_widget = QWidget()
        presupuestos_layout = QVBoxLayout(self.presupuestos_widget)
        presupuestos_layout.setContentsMargins(0, 0, 0, 0)
        presupuestos_layout.setSpacing(0)

        self.presupuestos_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.presupuestos_splitter.setChildrenCollapsible(False)

        # Panel izquierdo: Vista preliminar 3D del modelo
        panel_3d = QWidget()
        panel_3d_layout = QVBoxLayout(panel_3d)
        panel_3d_layout.setContentsMargins(0, 0, 0, 0)
        panel_3d_layout.setSpacing(4)

        header_3d = QFrame(panel_3d)
        header_3d.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 4px 8px;
            }
        """)
        h3d_layout = QHBoxLayout(header_3d)
        h3d_layout.setContentsMargins(6, 2, 6, 2)
        lbl_3d = QLabel(" VISTA PRELIMINAR 3D DEL MODELO", header_3d)
        lbl_3d.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 11px; background: transparent; border: none;")
        h3d_layout.addWidget(lbl_3d)
        h3d_layout.addStretch()

        btn_fit_3d = QPushButton(" Centrar 3D", header_3d)
        btn_fit_3d.setIcon(get_lucide_icon("focus", "#FFFFFF", 13))
        btn_fit_3d.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 10px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
        """)
        h3d_layout.addWidget(btn_fit_3d)
        panel_3d_layout.addWidget(header_3d)

        self.viewport_3d_presupuestos = Viewport3D()
        self.viewport_3d_presupuestos.is_monochromatic = True
        self.viewport_3d_presupuestos.set_catalog(self.catalog)
        self.viewport_3d_presupuestos.set_warehouse(self.warehouse)
        btn_fit_3d.clicked.connect(self.viewport_3d_presupuestos.fit_to_view)
        panel_3d_layout.addWidget(self.viewport_3d_presupuestos, stretch=1)

        self.presupuestos_splitter.addWidget(panel_3d)

        # Panel derecho: Pestañas de Presupuestos (con Cuantificaciones BIM)
        self.tabs_presupuestos = QTabWidget()
        self.tabs_presupuestos.setMovable(True)
        self.quantities_view = QuantitiesView()
        self.quantities_view.concept_selected.connect(self.viewport_3d_presupuestos.set_highlight_concept)
        self.tabs_presupuestos.addTab(self.quantities_view, get_lucide_icon("bar-chart-3", "#0284C7", 16), "Cuantificaciones BIM")
        self.presupuestos_splitter.addWidget(self.tabs_presupuestos)

        self.presupuestos_splitter.setStretchFactor(0, 1)
        self.presupuestos_splitter.setStretchFactor(1, 2)
        self.presupuestos_splitter.setSizes([480, 720])

        presupuestos_layout.addWidget(self.presupuestos_splitter)

        # -------------------------------------------------------------
        # Pestañas Departamento: Planos (A100, A110, A200, A300)
        # -------------------------------------------------------------
        self.tabs_planos = QTabWidget()
        self.tabs_planos.setMovable(True)

        # Plano C100 desactivado / oculto de momento a solicitud del usuario
        self.sheet_view_c100 = SheetView(sheet_type="C100")
        self.sheet_view_c100.set_catalog(self.catalog)
        self.sheet_view_c100.canvas.source_viewport = self.viewport_2d
        # self.tabs_planos.addTab(self.sheet_view_c100, get_lucide_icon("file-text", "#0284C7", 16), "C100 - Planta de Conjunto")

        self.sheet_view_a100 = SheetView(sheet_type="A100")
        self.sheet_view_a100.set_catalog(self.catalog)
        self.sheet_view_a100.canvas.source_viewport = self.viewport_2d
        self.tabs_planos.addTab(self.sheet_view_a100, get_lucide_icon("file-text", "#0284C7", 16), "A100 - Planta Arquitectónica")

        self.sheet_view_a110 = SheetView(sheet_type="A110")
        self.sheet_view_a110.set_catalog(self.catalog)
        self.sheet_view_a110.canvas.source_viewport = getattr(self, 'viewport_roof', self.viewport_2d)
        self.tabs_planos.addTab(self.sheet_view_a110, get_lucide_icon("file-text", "#0284C7", 16), "A110 - Planta de Cubierta")

        self.sheet_view_a200 = SheetView(sheet_type="A200")
        self.sheet_view_a200.set_catalog(self.catalog)
        self.sheet_view_a200.canvas.source_viewport = self.viewport_2d
        self.sheet_view_a200.canvas.source_facades = self.facades_quad_view
        self.sheet_view_a200.canvas.source_facades = self.facades_quad_view
        self.tabs_planos.addTab(self.sheet_view_a200, get_lucide_icon("file-text", "#0284C7", 16), "A200 - Elevaciones")

        self.sheet_view_a300 = SheetView(sheet_type="A300")
        self.sheet_view_a300.set_catalog(self.catalog)
        self.sheet_view_a300.canvas.source_viewport = self.viewport_2d
        self.sheet_view_a300.canvas.source_elevation = self.elevation_view
        self.sheet_view_a300.canvas.source_elevation = self.elevation_view
        self.tabs_planos.addTab(self.sheet_view_a300, get_lucide_icon("file-text", "#0284C7", 16), "A300 - Cortes")

        # A600 - Tablas de Especificaciones (lámina vacía por ahora; se detallará posteriormente)
        self.sheet_view_a600 = SheetView(sheet_type="A600")
        self.sheet_view_a600.set_catalog(self.catalog)
        self.sheet_view_a600.canvas.source_viewport = self.viewport_2d
        self.tabs_planos.addTab(self.sheet_view_a600, get_lucide_icon("file-spreadsheet", "#0284C7", 16), "A600 - Especificaciones")

        # C100 desactivado de momento; el plano inicial por defecto es A100
        self.sheet_views = [self.sheet_view_a100, self.sheet_view_a110, self.sheet_view_a200, self.sheet_view_a300, self.sheet_view_a600]
        self.sheet_view = self.sheet_view_a100
        self.tabs_planos.currentChanged.connect(self._on_planos_tab_changed)
        for sv in self.sheet_views:
            sv.sync_requested.connect(lambda: self._sync_planos_with_model(show_msg=True))

        # Stack de displays por departamento (Diseño, Presupuestos, Planos)
        self.dept_display_stack = FlexibleStackedWidget()
        self.dept_display_stack.addWidget(self.viewport_tabs)         # 0: Diseño
        self.dept_display_stack.addWidget(self.presupuestos_widget)   # 1: Presupuestos (3D + Cuantificaciones)
        self.dept_display_stack.addWidget(self.tabs_planos)           # 2: Planos

        # Inicializar menú y visibilidad de pestañas en Vista (Diseño)
        self._populate_tabs_menu()

        right_layout.addWidget(self.dept_display_stack, stretch=1)
        splitter.addWidget(right_container)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        # Proporción adecuada para laptops y pantallas amplias:
        # Panel lateral cómodo (~460px) para acomodar holgadamente las tablas de herramientas sin desbordes
        left_w = 460
        right_w = max(500, self.width() - left_w - 40)
        splitter.setSizes([left_w, right_w])
        self.editor_content_stack = QStackedWidget()
        self.editor_content_stack.addWidget(self.splitter)  # Index 0: Modelo & Viewports
        self.full_config_widget = FullConfigWidget()
        self.editor_content_stack.addWidget(self.full_config_widget)  # Index 1: Pantalla Completa Configuraciones
        self.full_config_widget.back_to_model_requested.connect(self._close_full_config)
        self.full_config_widget.exterior_colors_updated.connect(self._on_exterior_colors_updated)
        self.full_config_widget.interior_colors_updated.connect(self._on_interior_colors_updated)
        self.full_config_widget.disciplines_config_saved.connect(self._on_disciplines_config_saved)
        self.editor_content_stack.currentChanged.connect(lambda _: self._reposition_collapse_tab())

        # Display independiente para Modo Auto (Modelado desde Planos PDF)
        self.auto_plan_view = AutoPlanView(warehouse=self.warehouse, parent=self)
        self.editor_content_stack.addWidget(self.auto_plan_view)  # Index 2: Display Independiente Auto
        self.params_panel.open_auto_requested.connect(self._open_auto_display)
        self.auto_plan_view.back_to_model_requested.connect(self._close_auto_display)
        self.auto_plan_view.model_generated.connect(self._on_model_generated_from_auto)
        main_layout.addWidget(self.editor_content_stack, stretch=1)

        self.main_stack.addWidget(editor_widget)

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Listo | Core Inn. - Diseño paramétrico")

        # Indicador de Aceleración por GPU
        gpu_name = getattr(self.viewport_3d, 'gpu_renderer_name', 'GPU Hardware')
        self.lbl_gpu = QLabel(f"GPU: {gpu_name}")
        self.lbl_gpu.setStyleSheet("""
            QLabel {
                color: #34d399;
                background-color: rgba(16, 185, 129, 0.15);
                border: 1px solid #10b981;
                border-radius: 4px;
                padding: 2px 8px;
                font-weight: bold;
                font-size: 11px;
            }
        """)
        self.status_bar.addPermanentWidget(self.lbl_gpu)
        if hasattr(self.viewport_3d, 'gpu_ready'):
            self.viewport_3d.gpu_ready.connect(lambda name: self.lbl_gpu.setText(f"GPU: {name}"))

        # Iniciar en la Pantalla de Inicio
        self.main_stack.setCurrentIndex(0)


    def _create_header_bar(self):
        header = QFrame()
        header.setObjectName("appHeader")
        self.header_frame = header
        header.setStyleSheet("""
            QFrame#appHeader {
                background-color: #18283A;
                border-radius: 8px;
                border: 1px solid #254467;
                padding: 6px 12px;
            }
            QLabel {
                background: transparent;
                border: none;
                color: #FFFFFF;
            }
        """)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)

        # Title & File Menu Box (Top Left)
        title_box = QVBoxLayout()
        title_box.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_header_logo = QLabel()
        h_pix = get_logo_pixmap(height=22)
        if h_pix and not h_pix.isNull():
            self.lbl_header_logo.setPixmap(h_pix)
            self.lbl_header_logo.setStyleSheet("background: transparent; border: none; padding: 0px;")
            title_row.addWidget(self.lbl_header_logo)

        self.lbl_title = QLabel("Core Inn. - Diseño paramétrico")
        lbl_title = self.lbl_title
        lbl_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #18283A;")
        title_row.addWidget(lbl_title)
        title_row.addStretch()

        title_box.addLayout(title_row)

        # Fila de menús desplegables: Archivo y Vista
        menu_bar_layout = QHBoxLayout()
        menu_bar_layout.setSpacing(6)
        menu_bar_layout.setContentsMargins(0, 0, 0, 0)

        # Botón de Archivo
        btn_archivo = QPushButton(" Archivo ▾")
        btn_archivo.setIcon(get_lucide_icon("folder", "#FFFFFF", 14))
        btn_archivo.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 10px;
                font-weight: bold;
                font-size: 11px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }
            QPushButton::menu-indicator {
                image: none;
                width: 0px;
            }
        """)
        btn_archivo.setFixedWidth(102)
        menu_bar_layout.addWidget(btn_archivo)

        # Botón de Vista (Templates y Prototipos Reutilizables)
        btn_vista = QPushButton(" Vista ▾")
        btn_vista.setIcon(get_lucide_icon("eye", "#FFFFFF", 14))
        btn_vista.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 10px;
                font-weight: bold;
                font-size: 11px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }
            QPushButton::menu-indicator {
                image: none;
                width: 0px;
            }
        """)
        btn_vista.setFixedWidth(92)
        menu_bar_layout.addWidget(btn_vista)

        # Botón de Editar (Manipulación y Movimiento de Planos Importados)
        btn_editar = QPushButton(" Editar ▾")
        btn_editar.setIcon(get_lucide_icon("edit-3", "#FFFFFF", 14))
        btn_editar.setIconSize(QSize(14, 14))
        btn_editar.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 10px;
                font-weight: bold;
                font-size: 11px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }
            QPushButton::menu-indicator {
                image: none;
                width: 0px;
            }
        """)
        btn_editar.setFixedWidth(92)
        menu_bar_layout.addWidget(btn_editar)

        # Botón de Información Proyecto
        self.btn_info_proyecto = QPushButton("  Información Proyecto")
        self.btn_info_proyecto.setIcon(get_lucide_icon("building", "#FFFFFF", 14))
        self.btn_info_proyecto.setIconSize(QSize(14, 14))
        self.btn_info_proyecto.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 12px;
                font-weight: bold;
                font-size: 11px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }
        """)
        self.btn_info_proyecto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_info_proyecto.clicked.connect(self._open_project_info_dialog)
        menu_bar_layout.addWidget(self.btn_info_proyecto)

        # Badge selector interactivo de Equipo de Trabajo (Oculto - perfil unificado)
        self.btn_team_badge = QPushButton(" Equipo: Presupuestos ▾")
        self.btn_team_badge.setIcon(get_lucide_icon("briefcase", "#E65A28", 14))
        self.btn_team_badge.setToolTip("Equipo de trabajo activo")
        self.btn_team_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_team_badge.clicked.connect(self._change_active_team)
        self._update_team_badge_style()
        self.btn_team_badge.setVisible(False)
        menu_bar_layout.addWidget(self.btn_team_badge)

        menu_bar_layout.addStretch()

        title_box.addLayout(menu_bar_layout)
        layout.addLayout(title_box)

        menu_archivo = QMenu(btn_archivo)
        menu_archivo.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                color: #1E293B;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px;
            }
            QMenu::item {
                padding: 8px 24px 8px 12px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 500;
                color: #1E293B;
            }
            QMenu::item:selected {
                background-color: #E65A28;
                color: #FFFFFF;
            }
            QMenu::separator {
                height: 1px;
                background-color: #E2E8F0;
                margin: 4px 8px;
            }
        """)

        act_inicio = menu_archivo.addAction(get_lucide_icon("building-2", "#38BDF8", 16), "Pantalla de Inicio")
        act_inicio.triggered.connect(self._go_to_welcome_screen)

        act_nuevo = menu_archivo.addAction(get_lucide_icon("file-plus", "#38BDF8", 16), "Nuevo Proyecto")
        act_nuevo.setShortcut("Ctrl+N")
        act_nuevo.triggered.connect(self._new_project)

        act_abrir = menu_archivo.addAction(get_lucide_icon("folder-open", "#38BDF8", 16), "Abrir Proyecto...")
        act_abrir.setShortcut("Ctrl+O")
        act_abrir.triggered.connect(self._load_project)

        menu_archivo.addSeparator()

        act_guardar = menu_archivo.addAction(get_lucide_icon("file-text", "#38BDF8", 16), "Guardar")
        act_guardar.setShortcut("Ctrl+S")
        act_guardar.triggered.connect(self._save_project)

        act_guardar_como = menu_archivo.addAction(get_lucide_icon("file-text", "#38BDF8", 16), "Guardar Como...")
        act_guardar_como.setShortcut("Ctrl+Shift+S")
        act_guardar_como.triggered.connect(self._save_project_as)

        menu_archivo.addSeparator()

        # Herramientas de Importación dentro del Menú Archivo
        menu_importar = menu_archivo.addMenu(get_lucide_icon("folder-open", "#89A4C7", 16), "Importar")
        menu_importar.setStyleSheet(menu_archivo.styleSheet())
        act_imp_dwg = menu_importar.addAction(get_lucide_icon("layers", "#38BDF8", 16), "Plano AutoCAD DWG / DXF (Centro a Centro)...")
        act_imp_dwg.triggered.connect(lambda: getattr(self, 'viewport_2d', None) and self.viewport_2d._import_dwg_dialog())
        act_imp_pdf = menu_importar.addAction(get_lucide_icon("file-text", "#CBD5E1", 16), "Plano de Referencia PDF...")
        act_imp_pdf.triggered.connect(lambda: getattr(self, 'viewport_2d', None) and self.viewport_2d._import_pdf_dialog())

        # Herramientas de Exportación unificadas dentro del Menú Archivo
        menu_exportar = menu_archivo.addMenu(get_lucide_icon("file-down", "#89A4C7", 16), "Exportar")
        menu_exportar.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                color: #1E293B;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px;
            }
            QMenu::item {
                padding: 8px 24px 8px 12px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 500;
                color: #1E293B;
            }
            QMenu::item:selected {
                background-color: #E65A28;
                color: #FFFFFF;
            }
            QMenu::separator {
                height: 1px;
                background-color: #E2E8F0;
                margin: 4px 8px;
            }
        """)

        act_dwg = menu_exportar.addAction(get_lucide_icon("ruler", "#89A4C7", 16), "Autodesk DWG / DXF...")
        act_dwg.triggered.connect(self._export_autodesk_dwg)

        act_excel = menu_exportar.addAction(get_lucide_icon("file-spreadsheet", "#89A4C7", 16), "Presupuesto Paramétrico a Excel (.xlsx)...")
        act_excel.triggered.connect(self._export_budget_excel)

        act_pdf = menu_exportar.addAction(get_lucide_icon("file-text", "#89A4C7", 16), "Plano Oficial Preliminar (PDF 90x60)...")
        act_pdf.triggered.connect(self._export_sheet_pdf)

        act_revit_json = menu_exportar.addAction(get_lucide_icon("zap", "#89A4C7", 16), "Configuración Dynamo JSON para Revit...")
        act_revit_json.triggered.connect(self._export_for_revit)

        menu_archivo.addSeparator()

        # Opciones y Configuración del Sistema (Atajos de Teclado)
        act_opciones = menu_archivo.addAction(get_lucide_icon("settings", "#89A4C7", 16), "Opciones...")
        act_opciones.setShortcut("Ctrl+,")
        act_opciones.triggered.connect(self._open_options_dialog)
        self.act_opciones = act_opciones

        menu_archivo.addSeparator()

        act_cerrar = menu_archivo.addAction(get_lucide_icon("rotate-cw", "#89A4C7", 16), "Cerrar Proyecto")
        act_cerrar.setShortcut("Ctrl+Shift+W")
        act_cerrar.triggered.connect(self._close_project)

        menu_archivo.addSeparator()

        act_salir = menu_archivo.addAction(get_lucide_icon("log-out", "#89A4C7", 16), "Salir")
        act_salir.setShortcut("Alt+F4")
        act_salir.triggered.connect(self.close)

        btn_archivo.setMenu(menu_archivo)

        # Menú Vista (Herramientas de Templates / Prototipos y Gestión de Pestañas)
        menu_vista = QMenu(btn_vista)
        menu_vista.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                color: #1E293B;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px;
            }
            QMenu::item {
                padding: 8px 24px 8px 12px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 500;
                color: #1E293B;
            }
            QMenu::item:selected {
                background-color: #E65A28;
                color: #FFFFFF;
            }
            QMenu::separator {
                height: 1px;
                background-color: #E2E8F0;
                margin: 4px 8px;
            }
        """)

        # Herramienta de Pestañas
        self.menu_pestanas = menu_vista.addMenu(get_lucide_icon("layers", "#89A4C7", 16), "Pestañas")
        self.menu_pestanas.setStyleSheet(menu_vista.styleSheet())

        menu_vista.addSeparator()

        act_crear_template = menu_vista.addAction(get_lucide_icon("file-plus", "#89A4C7", 16), "Crear Template en base a este proyecto...")
        act_crear_template.setShortcut("Ctrl+T")
        act_crear_template.triggered.connect(self._create_template_from_project)

        act_abrir_templates = menu_vista.addAction(get_lucide_icon("folder-open", "#89A4C7", 16), "Abrir Templates Guardados...")
        act_abrir_templates.setShortcut("Ctrl+Shift+T")
        act_abrir_templates.triggered.connect(self._open_template_manager)

        btn_vista.setMenu(menu_vista)

        # Menú Editar
        menu_editar = QMenu(btn_editar)
        menu_editar.setStyleSheet(menu_vista.styleSheet())

        self.act_deshacer = menu_editar.addAction(
            get_lucide_icon("undo-2", "#89A4C7", 16),
            "Deshacer"
        )
        self.act_deshacer.setShortcut("Ctrl+Z")
        self.act_deshacer.setToolTip("Deshacer la última acción o vértice de trazo (Ctrl+Z)")
        self.act_deshacer.triggered.connect(self.undo)
        self.addAction(self.act_deshacer)

        self.act_rehacer = menu_editar.addAction(
            get_lucide_icon("redo-2", "#89A4C7", 16),
            "Rehacer"
        )
        self.act_rehacer.setShortcut("Ctrl+Y")
        self.act_rehacer.setToolTip("Rehacer la última acción deshecha (Ctrl+Y)")
        self.act_rehacer.triggered.connect(self.redo)
        self.addAction(self.act_rehacer)

        menu_editar.addSeparator()

        self.act_mover = menu_editar.addAction(
            get_lucide_icon("move", "#89A4C7", 16),
            "Mover"
        )
        self.act_mover.setShortcut("M")
        self.act_mover.setToolTip("Mover el plano PDF importado en la vista en planta")
        self.act_mover.triggered.connect(self._activate_move_tool)

        self.act_copiar = menu_editar.addAction(
            get_lucide_icon("copy", "#89A4C7", 16),
            "Copiar"
        )
        self.act_copiar.setShortcut("Ctrl+C")
        self.act_copiar.setToolTip("Duplicar el plano PDF importado en la vista en planta")
        self.act_copiar.triggered.connect(self._activate_copy_tool)

        self.act_escalar = menu_editar.addAction(
            get_lucide_icon("maximize-2", "#89A4C7", 16),
            "Escalar"
        )
        self.act_escalar.setShortcut("Ctrl+R")
        self.act_escalar.setToolTip("Escalar el plano PDF importado en la vista en planta")
        self.act_escalar.triggered.connect(self._activate_scale_tool)

        # Actualizar dinámicamente el estado de habilitación del menú Editar
        menu_editar.aboutToShow.connect(self._update_editar_menu_state)
        self.menu_editar = menu_editar

        btn_editar.setMenu(menu_editar)

        # Botones Maestros por Departamento (Diseño, Presupuestos, Planos)
        dept_container = QFrame()
        dept_container.setObjectName("deptContainer")
        dept_container.setStyleSheet("""
            QFrame#deptContainer {
                background-color: rgba(18, 30, 44, 0.90);
                border: 1px solid #2B425B;
                border-radius: 8px;
            }
        """)
        dept_layout = QHBoxLayout(dept_container)
        dept_layout.setContentsMargins(4, 3, 4, 3)
        dept_layout.setSpacing(6)

        btn_dept_style = """
            QPushButton {
                background-color: transparent;
                color: #CBD5E1;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 6px 18px;
                font-family: 'Segoe UI';
                font-size: 11px;
                font-weight: 700;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #24384D;
                color: #FFFFFF;
                border: 1px solid #3F6183;
            }
            QPushButton:checked {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
            }
        """

        self.btn_dept_diseno = QPushButton(" Diseño", dept_container)
        self.btn_dept_diseno.setIcon(get_lucide_icon("compass", "#FFFFFF", 16))
        self.btn_dept_diseno.setIconSize(QSize(16, 16))
        self.btn_dept_diseno.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dept_diseno.setCheckable(True)
        self.btn_dept_diseno.setChecked(True)
        self.btn_dept_diseno.setStyleSheet(btn_dept_style)
        dept_layout.addWidget(self.btn_dept_diseno)

        self.btn_dept_planos = QPushButton(" Planos", dept_container)
        self.btn_dept_planos.setIcon(get_lucide_icon("file-spreadsheet", "#CBD5E1", 16))
        self.btn_dept_planos.setIconSize(QSize(16, 16))
        self.btn_dept_planos.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dept_planos.setCheckable(True)
        self.btn_dept_planos.setStyleSheet(btn_dept_style)
        dept_layout.addWidget(self.btn_dept_planos)

        self.btn_dept_presupuestos = QPushButton(" Presupuestos", dept_container)
        self.btn_dept_presupuestos.setIcon(get_lucide_icon("bar-chart-3", "#CBD5E1", 16))
        self.btn_dept_presupuestos.setIconSize(QSize(16, 16))
        self.btn_dept_presupuestos.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dept_presupuestos.setCheckable(True)
        self.btn_dept_presupuestos.setStyleSheet(btn_dept_style)
        dept_layout.addWidget(self.btn_dept_presupuestos)

        self.dept_btn_group = QButtonGroup(self)
        self.dept_btn_group.setExclusive(True)
        self.dept_btn_group.addButton(self.btn_dept_diseno, 0)
        self.dept_btn_group.addButton(self.btn_dept_planos, 2)
        self.dept_btn_group.addButton(self.btn_dept_presupuestos, 1)
        self.dept_btn_group.idClicked.connect(self._on_department_changed)

        layout.addStretch(1)
        layout.addWidget(dept_container)
        layout.addStretch(1)

        # Acciones de vista globales (mantenidas para atajos de teclado 'R' y 'F')
        act_rotate = QAction("Girar 90°", self)
        act_rotate.triggered.connect(self._rotate_view)
        self.addAction(act_rotate)

        act_fit = QAction("Ajustar Vista", self)
        act_fit.triggered.connect(self._fit_view)
        self.addAction(act_fit)

        # Toolbar Actions (Lado Derecho)
        btn_catalog = QPushButton(" Sincronizar Catálogo")
        btn_catalog.setIcon(get_lucide_icon("refresh-cw", "#38BDF8", 15))
        btn_catalog.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #1A314A;
                color: #FFFFFF;
            }
        """)
        btn_catalog.clicked.connect(self._sync_catalog)
        layout.addWidget(btn_catalog)

        # Primary Action Button (Generador Revit)
        btn_export = QPushButton(" Generar para Revit")
        btn_export.setIcon(get_lucide_icon("zap", "#FFFFFF", 15))
        btn_export.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #1A314A;
                color: #FFFFFF;
            }
        """)
        btn_export.clicked.connect(self._export_for_revit)
        layout.addWidget(btn_export)


        # Build action map for customizable shortcuts
        from PyQt6.QtGui import QShortcut, QKeySequence
        self.shortcut_panel = QShortcut(QKeySequence("Ctrl+B"), self)
        self.shortcut_panel.activated.connect(self.toggle_params_panel)

        self.shortcut_cycle_views = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_cycle_views.activated.connect(self._cycle_viewport_tab)

        self.action_map = {
            "deshacer": self.act_deshacer,
            "rehacer": self.act_rehacer,
            "nuevo_proyecto": act_nuevo,
            "abrir_proyecto": act_abrir,
            "guardar": act_guardar,
            "guardar_como": act_guardar_como,
            "exportar_dwg": act_dwg,
            "exportar_excel": act_excel,
            "exportar_pdf": act_pdf,
            "generar_revit": btn_export,
            "girar_vista": act_rotate,
            "ajustar_vista": act_fit,
            "alternar_panel": self.shortcut_panel,
            "alternar_vistas": self.shortcut_cycle_views,
            "crear_template": act_crear_template,
            "abrir_templates": act_abrir_templates,
            "opciones": self.act_opciones,
            "cerrar_proyecto": act_cerrar,
            "salir": act_salir,
        }
        self._apply_shortcuts(self.user_prefs.get("shortcuts", {}))
        return header

    def _create_metrics_bar(self):
        bar = QFrame()
        bar.setStyleSheet("background-color: #18283A; border-radius: 8px; border: 1px solid #254467; padding: 4px;")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(8)

        def make_stat_card(label, default_val="0"):
            card = QFrame()
            card.setObjectName("statCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(8, 4, 8, 4)
            cl.setSpacing(2)
            lbl_title = QLabel(label)
            lbl_title.setStyleSheet("font-size: 10px; color: #BFD1E5; font-weight: bold;")
            lbl_val = QLabel(default_val)
            lbl_val.setStyleSheet("font-size: 14px; color: #FFFFFF; font-weight: bold;")
            cl.addWidget(lbl_title)
            cl.addWidget(lbl_val)
            return card, lbl_val

        self.card_area, self.val_area = make_stat_card("ÁREA TOTAL (M²)")
        self.card_vol, self.val_vol = make_stat_card("VOLUMEN (M³)")
        self.card_bays, self.val_bays = make_stat_card("BAHÍAS (X × Y)")
        self.card_cols, self.val_cols = make_stat_card("COLUMNAS")
        self.card_panels, self.val_panels = make_stat_card("PANELES TILT-UP")
        self.card_docks, self.val_docks = make_stat_card("ANDENES (DOCKS)")

        layout.addWidget(self.card_area)
        layout.addWidget(self.card_vol)
        layout.addWidget(self.card_bays)
        layout.addWidget(self.card_cols)
        layout.addWidget(self.card_panels)
        layout.addWidget(self.card_docks)

        return bar

    def _update_all(self):
        # Update Viewports
        self.viewport_2d.set_warehouse(self.warehouse)
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.set_warehouse(self.warehouse)
        if hasattr(self, 'cimentacion_detail_panel'):
            self.cimentacion_detail_panel.warehouse = self.warehouse
            if self.cimentacion_detail_panel.isVisible() and getattr(self.cimentacion_detail_panel, 'current_col_id', None):
                self.cimentacion_detail_panel.set_column_data(self.cimentacion_detail_panel.current_col_id, self.warehouse)
        if hasattr(self, 'viewport_roof'):
            self.viewport_roof.set_warehouse(self.warehouse)
        self.elevation_view.set_warehouse(self.warehouse)
        if hasattr(self, 'facades_quad_view'):
            self.facades_quad_view.set_warehouse(self.warehouse)
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.set_warehouse(self.warehouse)
        if hasattr(self, 'viewport_3d_presupuestos'):
            self.viewport_3d_presupuestos.set_warehouse(self.warehouse)
        if hasattr(self, 'quantities_view'):
            self.quantities_view.set_warehouse(self.warehouse)
            self.quantities_view.update_quantities()
        if hasattr(self, 'sheet_view_c100') and hasattr(self, 'viewport_2d'):
            self.sheet_view_c100.canvas.source_viewport = self.viewport_2d
        if hasattr(self, 'sheet_view_a100') and hasattr(self, 'viewport_2d'):
            self.sheet_view_a100.canvas.source_viewport = self.viewport_2d
        if hasattr(self, 'sheet_views'):
            for sv in self.sheet_views:
                sv.set_warehouse(self.warehouse)
                sv.canvas.set_warehouse(self.warehouse)
                sv.canvas.update()
        elif getattr(self, 'sheet_view', None):
            self.sheet_view.set_warehouse(self.warehouse)
            self.sheet_view.refresh()

        # Update Metrics (if card labels exist)
        if hasattr(self, 'val_area') and self.val_area:
            metrics = self.warehouse.calculate_metrics()
            self.val_area.setText(f"{metrics['area_m2']:,.1f} m²")
            self.val_vol.setText(f"{metrics['volume_m3']:,.0f} m³")
            self.val_bays.setText(f"{metrics['bays_x']} × {metrics['bays_y']}")
            self.val_cols.setText(str(metrics['cols_count']))
            self.val_panels.setText(str(metrics['panels_count']))
            self.val_docks.setText(str(metrics['docks_count']))

        # Update JSON Preview
        revit_data = self.warehouse.to_revit_dict()
        formatted_json = json.dumps(revit_data, indent=2, ensure_ascii=False)
        self.json_preview.setPlainText(formatted_json)

        # Actualizar estado de selección en el panel de Puertas
        if hasattr(self, 'viewport_3d') and hasattr(self, 'params_panel') and self.viewport_3d:
            sel_walls = [e for e in self.viewport_3d.selected_elements if e.get("type") == "wall"]
            w_ids = [w.get("wall_id") or "Muro" for w in sel_walls]
            self.params_panel.update_puertas_selection_ui(len(sel_walls), w_ids)

    def _rotate_view(self):
        curr = self.viewport_tabs.currentWidget() if hasattr(self, 'viewport_tabs') else None
        if curr in (getattr(self, 'viewport_cimentacion', None), getattr(self, 'cimentacion_container', None)):
            if hasattr(self, 'viewport_cimentacion'):
                self.viewport_cimentacion.rotate_90()
        elif curr == getattr(self, 'viewport_roof', None):
            self.viewport_roof.rotate_90()
        elif hasattr(self, 'viewport_2d'):
            self.viewport_2d.rotate_90()
        if hasattr(self, 'sheet_view_c100'):
            self.sheet_view_c100.canvas.update()
        if hasattr(self, 'sheet_view_a100'):
            self.sheet_view_a100.canvas.update()
        if hasattr(self, 'sheet_view_a110'):
            self.sheet_view_a110.canvas.update()

    def _fit_view(self):
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.fit_to_view()
            self.viewport_cimentacion.update()
        self.viewport_2d.fit_to_view()
        self.viewport_2d.update()
        if hasattr(self, 'viewport_roof'):
            self.viewport_roof.fit_to_view()
            self.viewport_roof.update()
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.fit_to_view()
        if hasattr(self, 'elevation_view'):
            self.elevation_view.fit_to_view()
        if hasattr(self, 'facades_quad_view'):
            self.facades_quad_view.fit_all()
        if getattr(self, 'sheet_view', None):
            self.sheet_view.refresh()

    def _open_project_info_dialog(self):
        """Abre la ventana modal de Información General del Proyecto y sincroniza con todos los planos."""
        curr_sheet = self.sheet_view if hasattr(self, 'sheet_view') and self.sheet_view else (self.sheet_views[0] if hasattr(self, 'sheet_views') and self.sheet_views else None)
        md = curr_sheet.canvas.metadata if curr_sheet and hasattr(curr_sheet, 'canvas') else None
        dlg = ProjectInfoDialog(warehouse=self.warehouse, metadata=md, parent=self)
        if dlg.exec():
            # Sincronizar metadatos del proyecto en todas las láminas activas
            if hasattr(self, 'sheet_views'):
                for sv in self.sheet_views:
                    if hasattr(sv, 'canvas') and hasattr(sv.canvas, 'metadata'):
                        s_md = sv.canvas.metadata
                        s_md.project_name = self.warehouse.project_name
                        s_md.client_name = getattr(self.warehouse, 'project_client', s_md.client_name)
                        s_md.location = getattr(self.warehouse, 'project_address', s_md.location)
                        s_md.project_no = getattr(self.warehouse, 'project_no', s_md.project_no)
                        s_md.drawn_by = getattr(self.warehouse, 'drawn_by', s_md.drawn_by)
                        s_md.checked_by = getattr(self.warehouse, 'checked_by', s_md.checked_by)
                        s_md.date_str = getattr(self.warehouse, 'project_date', s_md.date_str)
                        s_md.revision = getattr(self.warehouse, 'project_revision', s_md.revision)
                        sv.canvas.update()
            if hasattr(self, 'params_panel') and self.params_panel:
                self.params_panel.set_warehouse(self.warehouse)
            if hasattr(self, 'undo_manager'):
                self.undo_manager.clear()
                self.undo_manager.set_initial_state(self.warehouse, "Cargar Proyecto")
                self._update_undo_redo_actions()
            self._update_all()
            if hasattr(self, 'main_stack'):
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d._has_initial_fit = False
            self._fit_view()
            QTimer.singleShot(50, self._fit_view)
            QTimer.singleShot(150, self._fit_view)
            self._update_window_title()
            QMessageBox.information(self, "Información Guardada", f"Se actualizó la información general del proyecto '{self.warehouse.project_name}' y se coordinó en todos los planos.")

    def _on_planos_tab_changed(self, index: int):
        if hasattr(self, 'sheet_views') and 0 <= index < len(self.sheet_views):
            sv = self.sheet_views[index]
            self.sheet_view = sv
            sv.set_warehouse(self.warehouse)
            sv.canvas.set_warehouse(self.warehouse)
            sv.canvas.update()
            QTimer.singleShot(30, sv.fit_to_view)
            QTimer.singleShot(80, sv.canvas.update)

    def _sync_planos_with_model(self, show_msg: bool = False):
        """Sincroniza forzosamente todas las láminas con la geometría, vanos y parámetros del modelo actual."""
        if not hasattr(self, 'warehouse') or self.warehouse is None:
            return

        # 1. Asegurar recálculo de ejes y métricas
        self.warehouse.calculate_grids()
        if hasattr(self.warehouse, '_sync_counts_from_openings'):
            self.warehouse._sync_counts_from_openings()

        # 2. Actualizar todas las vistas de planos
        if hasattr(self, 'sheet_view_c100') and hasattr(self, 'viewport_2d'):
            self.sheet_view_c100.canvas.source_viewport = self.viewport_2d
        if hasattr(self, 'sheet_view_a100') and hasattr(self, 'viewport_2d'):
            self.sheet_view_a100.canvas.source_viewport = self.viewport_2d
        if hasattr(self, 'sheet_views'):
            for sv in self.sheet_views:
                sv.set_warehouse(self.warehouse)
                sv.canvas.set_warehouse(self.warehouse)
                sv.canvas.update()

            QTimer.singleShot(50, self._refit_active_sheet)
            QTimer.singleShot(150, self._refit_active_sheet)
        elif hasattr(self, 'sheet_view') and self.sheet_view:
            self.sheet_view.set_warehouse(self.warehouse)
            self.sheet_view.refresh()

        if show_msg and hasattr(self, 'status_bar'):
            self.status_bar.showMessage("✓ Planos sincronizados exitosamente con el modelo actual", 4000)

    def _refit_active_sheet(self):
        curr_idx = self.tabs_planos.currentIndex() if hasattr(self, 'tabs_planos') else 0
        if hasattr(self, 'sheet_views') and 0 <= curr_idx < len(self.sheet_views):
            self.sheet_views[curr_idx].fit_to_view()
            self.sheet_views[curr_idx].canvas.update()


    def _on_exterior_mode_toggled(self, enabled: bool):
        """Gestiona la activación del modo cuartos exteriores y barra de herramientas lateral"""
        if enabled:
            if hasattr(self, 'dept_display_stack'):
                self.dept_display_stack.setCurrentIndex(0)
            if hasattr(self, 'btn_dept_diseno') and not self.btn_dept_diseno.isChecked():
                self.btn_dept_diseno.setChecked(True)
                self._on_department_changed(0)
            target_widget = getattr(self, 'planta_2d_container', self.viewport_2d)
            if hasattr(self, 'viewport_tabs'):
                self.viewport_tabs.setCurrentWidget(target_widget)
            if hasattr(self, 'interior_library'):
                self.interior_library.hide()
            if hasattr(self, 'exterior_library'):
                self.exterior_library.show()
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d.set_exterior_mode(True)
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("🔒 Modo Exteriores: Nave bloqueada para edición | Biblioteca lateral activa.", 5000)
        else:
            if hasattr(self, 'exterior_library'):
                self.exterior_library.hide()
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d.set_exterior_mode(False)
            if hasattr(self, 'status_bar') and not getattr(self.viewport_2d, 'interior_mode', False):
                self.status_bar.showMessage("Modo de diseño general.", 3000)

    def _on_interior_mode_toggled(self, enabled: bool):
        """Gestiona la activación del modo cuartos interiores y barra de herramientas lateral"""
        if enabled:
            if hasattr(self, 'dept_display_stack'):
                self.dept_display_stack.setCurrentIndex(0)
            if hasattr(self, 'btn_dept_diseno') and not self.btn_dept_diseno.isChecked():
                self.btn_dept_diseno.setChecked(True)
                self._on_department_changed(0)
            target_widget = getattr(self, 'planta_2d_container', self.viewport_2d)
            if hasattr(self, 'viewport_tabs'):
                self.viewport_tabs.setCurrentWidget(target_widget)
            if hasattr(self, 'exterior_library'):
                self.exterior_library.hide()
            if hasattr(self, 'interior_library'):
                self.interior_library.show()
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d.set_interior_mode(True)
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("🔒 Modo Interiores: Solo dentro de la nave | Biblioteca lateral activa.", 5000)
        else:
            if hasattr(self, 'interior_library'):
                self.interior_library.hide()
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d.set_interior_mode(False)
            if hasattr(self, 'status_bar') and not getattr(self.viewport_2d, 'exterior_mode', False):
                self.status_bar.showMessage("Modo de diseño general.", 3000)

    def _on_interior_colors_updated(self, colors: dict):
        """Actualiza los colores de los cuartos interiores en el plano 2D y biblioteca"""
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.set_interior_colors(colors)
        if hasattr(self, 'interior_library'):
            self.interior_library.update_colors(colors)
        if hasattr(self, 'sheet_view'):
            self.sheet_view.update()
        self._update_all()

    def _open_full_config(self):
        """Abre la pantalla completa de configuraciones ocultando el plano y el panel lateral"""
        if hasattr(self, 'full_config_widget'):
            self.full_config_widget.load_values()
        if hasattr(self, 'editor_content_stack'):
            self.editor_content_stack.setCurrentIndex(1)
        if hasattr(self, 'btn_collapse_tab'):
            self.btn_collapse_tab.hide()
        if hasattr(self, 'exterior_library'):
            self.exterior_library.hide()
        if hasattr(self, 'interior_library'):
            self.interior_library.hide()
        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage("Configuraciones del Proyecto y Disciplinas en Pantalla Completa", 3000)

    def _close_full_config(self):
        """Cierra la pantalla completa de configuraciones y regresa al modelo y plano"""
        if hasattr(self, 'editor_content_stack'):
            self.editor_content_stack.setCurrentIndex(0)
        self._reposition_collapse_tab()
        if hasattr(self, 'params_panel'):
            self.params_panel.reload_catalog_combos()
        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage("Modo de diseño general.", 3000)

    def _on_exterior_colors_updated(self, colors: dict):
        """Actualiza los colores de los cuartos exteriores en el plano 2D y en la biblioteca lateral"""
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.set_exterior_colors(colors)
        if hasattr(self, 'exterior_library'):
            self.exterior_library.update_colors(colors)
        if hasattr(self, 'sheet_view'):
            self.sheet_view.update()
        self._update_all()

    def _on_disciplines_config_saved(self, config_data: dict):
        """Manejador al guardar las configuraciones generales del proyecto"""
        ext_colors = config_data.get("exteriores", {})
        if ext_colors:
            self._on_exterior_colors_updated(ext_colors)
        int_colors = config_data.get("interiores", {})
        if int_colors:
            self._on_interior_colors_updated(int_colors)

        # Sincronizar parámetros normativos de cubierta en el modelo
        cub_cfg = config_data.get("cubierta", {})
        if cub_cfg and hasattr(self, 'warehouse'):
            if "restriccion_paso_gato_m" in cub_cfg:
                self.warehouse.catwalk_separation = float(cub_cfg["restriccion_paso_gato_m"])
            if "area_max_paso_gato_central_m2" in cub_cfg:
                self.warehouse.catwalk_central_area_threshold = float(cub_cfg["area_max_paso_gato_central_m2"])

        # Sincronizar parámetros normativos de estructura metálica en el modelo
        est_cfg = config_data.get("estructura", {})
        if (est_cfg or cub_cfg) and hasattr(self, 'warehouse'):
            if "longitud_max_col_secundaria_m" in est_cfg:
                self.warehouse.max_secondary_col_span = float(est_cfg["longitud_max_col_secundaria_m"])
            if "separacion_joist_polin_m" in est_cfg:
                self.warehouse.joist_spacing = float(est_cfg["separacion_joist_polin_m"])
            if "peralte_joist_polin_m" in est_cfg:
                self.warehouse.secondary_beam_depth = float(est_cfg["peralte_joist_polin_m"])
            if "tacon_apoyo_joist_m" in est_cfg:
                self.warehouse.joist_angle_height = float(est_cfg["tacon_apoyo_joist_m"])
            if "viga_polin_perimetral" in est_cfg:
                self.warehouse.selected_perimetral_framing = str(est_cfg["viga_polin_perimetral"])
            if "vigueta_joist" in est_cfg:
                self.warehouse.selected_secondary_framing = str(est_cfg["vigueta_joist"])
            if hasattr(self, 'params_panel') and hasattr(self.params_panel, '_on_update'):
                self.params_panel._on_update()
            self._update_all()

        # Sincronizar parámetros normativos de accesos arquitectónicos en el panel
        acc_cfg = config_data.get("accesos", {})
        if acc_cfg and hasattr(self, 'params_panel'):
            pp = self.params_panel
            if hasattr(pp, 'cb_entrance_fam') and "familia_nombre" in acc_cfg:
                idx = pp.cb_entrance_fam.findText(str(acc_cfg["familia_nombre"]), Qt.MatchFlag.MatchContains)
                if idx >= 0: pp.cb_entrance_fam.setCurrentIndex(idx)
            if hasattr(pp, 'cb_entrance_loc') and "esquina_emplazamiento" in acc_cfg:
                idx = pp.cb_entrance_loc.findText(str(acc_cfg["esquina_emplazamiento"]))
                if idx >= 0: pp.cb_entrance_loc.setCurrentIndex(idx)
            if hasattr(pp, 'sp_entrance_w') and "ancho_fachada_x_m" in acc_cfg:
                pp.sp_entrance_w.setValue(float(acc_cfg["ancho_fachada_x_m"]))
            if hasattr(pp, 'sp_entrance_d') and "retorno_fachada_y_m" in acc_cfg:
                pp.sp_entrance_d.setValue(float(acc_cfg["retorno_fachada_y_m"]))
            if hasattr(pp, 'sp_entrance_h') and "altura_total_portico_m" in acc_cfg:
                pp.sp_entrance_h.setValue(float(acc_cfg["altura_total_portico_m"]))
            if hasattr(pp, 'sp_entrance_canopy_proj') and "vuelo_marquesina_m" in acc_cfg:
                pp.sp_entrance_canopy_proj.setValue(float(acc_cfg["vuelo_marquesina_m"]))
            if hasattr(pp, 'sp_entrance_canopy_h') and "altura_libre_marquesina_m" in acc_cfg:
                pp.sp_entrance_canopy_h.setValue(float(acc_cfg["altura_libre_marquesina_m"]))
            if hasattr(pp, 'txt_entrance_sign') and "texto_rotulo_3d" in acc_cfg:
                pp.txt_entrance_sign.setText(str(acc_cfg["texto_rotulo_3d"]))

        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage("Configuraciones del proyecto guardadas exitosamente.", 4000)

    def _on_tab_changed(self, index: int):
        widget = self.viewport_tabs.widget(index)
        if widget == self.elevation_view:
            if not getattr(self.elevation_view, '_has_initial_fit', False):
                self.elevation_view.fit_to_view()
            self.elevation_view.update()
        elif hasattr(self, 'facades_quad_view') and widget == self.facades_quad_view:
            if not getattr(self.facades_quad_view, '_has_initial_fit', False):
                self.facades_quad_view._has_initial_fit = True
                self.facades_quad_view.fit_all()
            self.facades_quad_view.update()
        elif hasattr(self, 'viewport_cimentacion') and widget in (self.viewport_cimentacion, getattr(self, 'cimentacion_container', None)):
            if not getattr(self.viewport_cimentacion, '_has_initial_fit', False):
                self.viewport_cimentacion.fit_to_view()
            self.viewport_cimentacion.update()
        elif widget in (self.viewport_2d, getattr(self, "planta_2d_container", None)):
            if not getattr(self.viewport_2d, '_has_initial_fit', False):
                self.viewport_2d.fit_to_view()
            self.viewport_2d.update()
        elif hasattr(self, 'viewport_roof') and widget == self.viewport_roof:
            if not getattr(self.viewport_roof, '_has_initial_fit', False):
                self.viewport_roof.fit_to_view()
            self.viewport_roof.update()
        elif hasattr(self, 'viewport_3d') and widget == self.viewport_3d:
            if not getattr(self.viewport_3d, '_has_initial_fit', False):
                self.viewport_3d.fit_to_view()
            self.viewport_3d.update()
        elif hasattr(self, 'quantities_view') and widget == self.quantities_view:
            self.quantities_view.update_quantities()
        elif getattr(self, 'sheet_view', None) and widget == self.sheet_view:
            self.sheet_view.refresh()

    def _is_tab_default_open(self, tab_title: str) -> bool:
        """Determina si una pestaña debe estar abierta por defecto (Cimentación, Planta, Roof, Elevaciones, Cortes y Perspectiva).
        Aplica idénticamente para Presupuestos y Promociones."""
        title_lower = tab_title.lower()
        return any(k in title_lower for k in ["cimentacion", "cimentación", "planta", "roof", "cubierta", "elevacion", "corte", "perspectiva"])

    def _populate_tabs_menu(self):
        """Genera dinámicamente las opciones para activar o desactivar pestañas en las vistas previas"""
        if not hasattr(self, 'menu_pestanas') or not hasattr(self, 'viewport_tabs'):
            return

        self.menu_pestanas.clear()
        self._tab_actions = []

        saved_tabs_state = self.user_prefs.get("visible_tabs", {})

        for i in range(self.viewport_tabs.count()):
            tab_title = self.viewport_tabs.tabText(i)
            widget = self.viewport_tabs.widget(i)
            act = QAction(tab_title, self)
            act.setCheckable(True)
            act.setData(widget)

            # Por default: solo abiertas Planta, Perspectiva, Corte y Elevaciones; las demás cerradas
            default_open = self._is_tab_default_open(tab_title)
            if tab_title == "Cortes" and "Cortes" not in saved_tabs_state:
                is_visible = saved_tabs_state.get("Corte Transversal", default_open)
            else:
                is_visible = saved_tabs_state.get(tab_title, default_open)
            act.setChecked(is_visible)
            self.viewport_tabs.setTabVisible(i, is_visible)

            act.toggled.connect(lambda chk, w=widget: self._toggle_tab_widget_visibility(w, chk))
            self.menu_pestanas.addAction(act)
            self._tab_actions.append(act)

        self.menu_pestanas.addSeparator()

        act_defaults = self.menu_pestanas.addAction(get_lucide_icon("ruler", "#89A4C7", 16), "Restablecer Pestañas por Defecto")
        act_defaults.triggered.connect(self._reset_default_viewport_tabs)

        act_show_all = self.menu_pestanas.addAction(get_lucide_icon("eye", "#89A4C7", 16), "Mostrar Todas las Pestañas")
        act_show_all.triggered.connect(self._show_all_viewport_tabs)

        act_dialog = self.menu_pestanas.addAction(get_lucide_icon("settings", "#89A4C7", 16), "Administrar Pestañas...")
        act_dialog.triggered.connect(self._open_tabs_manager_dialog)

    def _reset_default_viewport_tabs(self):
        """Restablece la configuración por defecto: solo abiertas Planta, Perspectiva, Corte y Elevaciones"""
        for i in range(self.viewport_tabs.count()):
            tab_title = self.viewport_tabs.tabText(i)
            is_default = self._is_tab_default_open(tab_title)
            self.viewport_tabs.setTabVisible(i, is_default)

        if hasattr(self, '_tab_actions'):
            for act in self._tab_actions:
                w = act.data()
                idx = self.viewport_tabs.indexOf(w)
                if idx != -1:
                    act.blockSignals(True)
                    act.setChecked(self.viewport_tabs.isTabVisible(idx))
                    act.blockSignals(False)

        # Si la pestaña actualmente activa quedó oculta, cambiar a la primera visible
        if not self.viewport_tabs.isTabVisible(self.viewport_tabs.currentIndex()):
            for i in range(self.viewport_tabs.count()):
                if self.viewport_tabs.isTabVisible(i):
                    self.viewport_tabs.setCurrentIndex(i)
                    break

        self._save_visible_tabs_preferences()
        self.status_bar.showMessage("Pestañas restablecidas: Planta, Perspectiva, Corte y Elevaciones abiertas.", 3500)

    def _toggle_tab_widget_visibility(self, widget: QWidget, visible: bool):
        """Activa o desactiva la visibilidad de una pestaña buscando dinámicamente el widget"""
        idx = self.viewport_tabs.indexOf(widget)
        if idx != -1:
            self._toggle_tab_visibility(idx, visible)

    def _on_tab_close_requested(self, index: int):
        """Maneja el cierre rápido de pestaña haciendo clic en la 'x' de la misma"""
        visible_count = sum(1 for i in range(self.viewport_tabs.count()) if self.viewport_tabs.isTabVisible(i))
        if visible_count <= 1:
            QMessageBox.warning(
                self,
                "Pestañas de Vista",
                "Debe permanecer al menos una pestaña visible en la vista previa."
            )
            return

        tab_title = self.viewport_tabs.tabText(index)
        widget = self.viewport_tabs.widget(index)
        self.viewport_tabs.setTabVisible(index, False)

        # Si la pestaña cerrada era la activa, seleccionar la siguiente visible
        if self.viewport_tabs.currentIndex() == index:
            for i in range(self.viewport_tabs.count()):
                if self.viewport_tabs.isTabVisible(i):
                    self.viewport_tabs.setCurrentIndex(i)
                    break

        # Sincronizar el estado del menú
        if hasattr(self, '_tab_actions'):
            for act in self._tab_actions:
                if act.data() == widget or act.text() == tab_title:
                    act.blockSignals(True)
                    act.setChecked(False)
                    act.blockSignals(False)
                    break

        self._save_visible_tabs_preferences()
        self.status_bar.showMessage(f"Pestaña '{tab_title}' cerrada. Puedes reactivarla desde 'Vista ▾ -> Pestañas'.", 4000)

    def _toggle_tab_visibility(self, index: int, visible: bool):
        """Activa o desactiva la visibilidad de una pestaña de vista previa"""
        if not visible:
            visible_count = sum(1 for i in range(self.viewport_tabs.count()) if self.viewport_tabs.isTabVisible(i))
            if visible_count <= 1:
                QMessageBox.warning(
                    self,
                    "Pestañas de Vista",
                    "Debe haber al menos una pestaña visible en la vista previa."
                )
                widget = self.viewport_tabs.widget(index)
                if hasattr(self, '_tab_actions'):
                    for act in self._tab_actions:
                        if act.data() == widget:
                            act.blockSignals(True)
                            act.setChecked(True)
                            act.blockSignals(False)
                            break
                return

        self.viewport_tabs.setTabVisible(index, visible)

        if not visible and self.viewport_tabs.currentIndex() == index:
            for i in range(self.viewport_tabs.count()):
                if self.viewport_tabs.isTabVisible(i):
                    self.viewport_tabs.setCurrentIndex(i)
                    break

        # Sincronizar acción en el menú
        widget = self.viewport_tabs.widget(index)
        if hasattr(self, '_tab_actions'):
            for act in self._tab_actions:
                if act.data() == widget:
                    act.blockSignals(True)
                    act.setChecked(visible)
                    act.blockSignals(False)
                    break

        self._save_visible_tabs_preferences()

    def _show_all_viewport_tabs(self):
        """Muestra todas las pestañas de vista previa"""
        for i in range(self.viewport_tabs.count()):
            self.viewport_tabs.setTabVisible(i, True)

        if hasattr(self, '_tab_actions'):
            for act in self._tab_actions:
                act.blockSignals(True)
                act.setChecked(True)
                act.blockSignals(False)

        self._save_visible_tabs_preferences()
        self.status_bar.showMessage("Todas las pestañas de vista previa han sido habilitadas.", 3000)

    def _save_visible_tabs_preferences(self):
        """Guarda la configuración de visibilidad de pestañas en las preferencias del usuario"""
        if not hasattr(self, 'viewport_tabs'):
            return
        state = {}
        for i in range(self.viewport_tabs.count()):
            state[self.viewport_tabs.tabText(i)] = self.viewport_tabs.isTabVisible(i)
        self.user_prefs["visible_tabs"] = state
        save_user_preferences(self.user_prefs)

    def _open_tabs_manager_dialog(self):
        """Abre un diálogo interactivo para gestionar qué pestañas ver en las vistas previas"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QCheckBox, QDialogButtonBox, QLabel, QFrame

        dlg = QDialog(self)
        dlg.setWindowTitle("Gestor de Pestañas de Vista Previa")
        dlg.setMinimumWidth(380)

        is_light = (self.current_theme == "light")
        text_col = "#1E293B" if is_light else "#BFD1E5"
        card_bg = "#F8FAFC" if is_light else "#121E2C"
        border_col = "#CBD5E1" if is_light else "#254467"

        layout = QVBoxLayout(dlg)
        layout.setSpacing(12)

        lbl_desc = QLabel("Activa o desactiva las pestañas que deseas ver en las vistas previas:")
        lbl_desc.setStyleSheet(f"font-weight: bold; color: {text_col}; font-size: 12px;")
        layout.addWidget(lbl_desc)

        container = QFrame()
        container.setStyleSheet(f"background-color: {card_bg}; border: 1px solid {border_col}; border-radius: 6px; padding: 10px;")
        cont_layout = QVBoxLayout(container)
        cont_layout.setSpacing(8)

        checkboxes = []
        for i in range(self.viewport_tabs.count()):
            title = self.viewport_tabs.tabText(i)
            widget = self.viewport_tabs.widget(i)
            cb = QCheckBox(title)
            cb.setChecked(self.viewport_tabs.isTabVisible(i))
            cb.setStyleSheet(f"font-size: 12px; color: {text_col}; padding: 3px;")
            cont_layout.addWidget(cb)
            checkboxes.append((widget, cb, title))

        layout.addWidget(container)

        btns_layout = QHBoxLayout()
        btn_defaults = QPushButton(" Por Defecto")
        btn_defaults.setIcon(get_lucide_icon("rotate-ccw", "#89A4C7", 13))
        btn_defaults.setIconSize(QSize(13, 13))
        btn_defaults.setToolTip("Deja abiertas solo Planta, Perspectiva, Corte y Elevaciones")
        btn_defaults.clicked.connect(lambda: [cb.setChecked(self._is_tab_default_open(t)) for _, cb, t in checkboxes])
        btns_layout.addWidget(btn_defaults)

        btn_all = QPushButton(" Seleccionar Todas")
        btn_all.setIcon(get_lucide_icon("check-square", "#89A4C7", 13))
        btn_all.setIconSize(QSize(13, 13))
        btn_all.clicked.connect(lambda: [cb.setChecked(True) for _, cb, _ in checkboxes])
        btns_layout.addWidget(btn_all)
        btns_layout.addStretch()

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(dlg.accept)
        btn_box.rejected.connect(dlg.reject)
        btns_layout.addWidget(btn_box)
        layout.addLayout(btns_layout)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            if not any(cb.isChecked() for _, cb, _ in checkboxes):
                QMessageBox.warning(self, "Gestión de Pestañas", "Debes dejar al menos una pestaña seleccionada.")
                return

            for w, cb, _ in checkboxes:
                idx = self.viewport_tabs.indexOf(w)
                if idx != -1:
                    is_chk = cb.isChecked()
                    self.viewport_tabs.setTabVisible(idx, is_chk)

            if hasattr(self, '_tab_actions'):
                for act in self._tab_actions:
                    w = act.data()
                    idx = self.viewport_tabs.indexOf(w)
                    if idx != -1:
                        act.blockSignals(True)
                        act.setChecked(self.viewport_tabs.isTabVisible(idx))
                        act.blockSignals(False)

            if not self.viewport_tabs.isTabVisible(self.viewport_tabs.currentIndex()):
                for i in range(self.viewport_tabs.count()):
                    if self.viewport_tabs.isTabVisible(i):
                        self.viewport_tabs.setCurrentIndex(i)
                        break

            self._save_visible_tabs_preferences()
            self.status_bar.showMessage("Configuración de pestañas actualizada.", 3000)

    def _export_for_revit(self):
        from src.generator.dyn_builder import generate_dynamo_file
        
        default_dyn_name = f"{self.warehouse.project_name}_Warehouse.dyn"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Guardar Script Dynamo para Revit", default_dyn_name, "Archivos de Dynamo (*.dyn)"
        )
        if filepath:
            base_path, _ = os.path.splitext(filepath)
            json_filepath = f"{base_path}.json"

            # 1. Guardar archivo JSON con los datos paramétricos
            self.warehouse.save_to_file(json_filepath)

            # 2. Generar archivo .dyn de Dynamo
            generate_dynamo_file(json_filepath, filepath)

            # También mantener copia canónica en la raíz del proyecto
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            canonical_json = os.path.join(root_dir, "warehouse_design.json")
            canonical_dyn = os.path.join(root_dir, "HMO_Warehouse_Generator_3.0.dyn")
            self.warehouse.save_to_file(canonical_json)
            generate_dynamo_file(canonical_json, canonical_dyn)

            self.status_bar.showMessage(f"Script Dynamo generado: {filepath}", 6000)
            QMessageBox.information(
                self, "Script Dynamo Generado con Éxito",
                f"Se ha creado tu script de Dynamo (.dyn):\n\n"
                f"{filepath}\n\n"
                f"Y su archivo de configuración:\n"
                f"{json_filepath}\n\n"
                "¡Listo! Ahora puedes ir a Revit 2026, abrir Dynamo y abrir directamente este archivo .dyn."
            )


    def _on_main_stack_changed(self, idx: int):
        self._update_status_bar_style()
        if idx == 1:
            self._ensure_editor_layout_and_collapse_tab()
        else:
            if hasattr(self, 'btn_collapse_tab'):
                self.btn_collapse_tab.setVisible(False)

    def _ensure_editor_layout_and_collapse_tab(self):
        """Asegura que el panel de parámetros y la pestaña de colapso tengan su tamaño y posición correctos."""
        if not hasattr(self, 'params_panel') or not hasattr(self, 'splitter'):
            return
        is_diseno = (not hasattr(self, 'dept_display_stack')) or (self.dept_display_stack.currentIndex() == 0)
        is_editor = hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 1
        is_model_view = (not hasattr(self, 'editor_content_stack')) or (self.editor_content_stack.currentIndex() == 0)
        if not is_diseno or not is_editor or not is_model_view:
            if hasattr(self, 'btn_collapse_tab'):
                self.btn_collapse_tab.setVisible(False)
            return

        if not self.params_panel.isHidden():
            self.params_panel.setVisible(True)
            saved_w = min(520, max(440, getattr(self, '_saved_panel_width', 460)))
            total_w = self.splitter.width()
            if total_w < 600:
                total_w = max(800, self.width() - 24)
            right_w = max(250, total_w - saved_w)
            self.splitter.setSizes([saved_w, right_w])

        self._reposition_collapse_tab()
        QTimer.singleShot(0, self._reposition_collapse_tab)
        QTimer.singleShot(50, self._reposition_collapse_tab)
        QTimer.singleShot(150, self._reposition_collapse_tab)

    def toggle_params_panel(self):
        """Alterna entre contraer y desplegar la barra lateral de parámetros (solo en Diseño)"""
        if not hasattr(self, 'params_panel') or not hasattr(self, 'splitter'):
            return

        # El panel de configuración solo aplica en el departamento de Diseño
        if hasattr(self, 'dept_display_stack') and self.dept_display_stack.currentIndex() != 0:
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("El menú de configuración de nave solo está disponible en el departamento de Diseño.", 3000)
            return

        is_visible = not self.params_panel.isHidden()
        if is_visible:
            # Guardar tamaño actual antes de contraer
            self._saved_panel_width = max(480, self.params_panel.width())
            self.params_panel.setVisible(False)
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("Barra de parámetros contraída. Presiona '▶' en la pestaña divisoria o Ctrl+B para restaurar.", 4000)
        else:
            self.params_panel.setVisible(True)
            saved_w = min(520, max(440, getattr(self, '_saved_panel_width', 460)))
            total_w = self.splitter.width()
            if total_w < 600:
                total_w = max(800, self.width() - 24)
            right_w = max(250, total_w - saved_w)
            self.splitter.setSizes([saved_w, right_w])
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("Barra de parámetros desplegada", 3000)

        QApplication.processEvents()
        self._reposition_collapse_tab()
        QTimer.singleShot(10, self._reposition_collapse_tab)
        QTimer.singleShot(50, self._reposition_collapse_tab)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_collapse_tab()

    def eventFilter(self, obj, event):
        if hasattr(self, 'editor_widget') and obj in (self.editor_widget, getattr(self, 'splitter', None), getattr(self, 'right_container', None)):
            if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.LayoutRequest):
                self._reposition_collapse_tab()
        return super().eventFilter(obj, event)

    def _reposition_collapse_tab(self):
        if not hasattr(self, 'btn_collapse_tab') or not hasattr(self, 'right_container') or not hasattr(self, 'editor_widget'):
            return
        if not hasattr(self, 'params_panel') or not hasattr(self, 'splitter'):
            return

        # Solo debe ser visible en el departamento de Diseño (index 0), cuando el editor está activo,
        # y cuando NO estamos dentro de Configuraciones (index 1) ni Modo Auto (index 2)
        is_diseno = (not hasattr(self, 'dept_display_stack')) or (self.dept_display_stack.currentIndex() == 0)
        is_editor_active = hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 1
        is_model_view = (not hasattr(self, 'editor_content_stack')) or (self.editor_content_stack.currentIndex() == 0)
        if not is_diseno or not is_editor_active or not is_model_view:
            self.btn_collapse_tab.setVisible(False)
            return

        is_panel_open = not self.params_panel.isHidden()
        self.btn_collapse_tab.setVisible(True)
        self.btn_collapse_tab.setText("◀" if is_panel_open else "▶")
        self.btn_collapse_tab.setToolTip(
            "Contraer panel de parámetros (Ctrl+B)" if is_panel_open else "Desplegar panel de parámetros (Ctrl+B)"
        )

        pt_right = self.right_container.mapTo(self.editor_widget, QPoint(0, 0))
        tab_h = self.btn_collapse_tab.height()

        if is_panel_open:
            pt_panel = self.params_panel.mapTo(self.editor_widget, QPoint(self.params_panel.width(), 0))
            # La pestaña divisoria se ubica en la línea de división exacta entre el panel y el área de dibujo
            x = max(pt_panel.x(), pt_right.x()) - 1
        else:
            pt_split = self.splitter.mapTo(self.editor_widget, QPoint(0, 0))
            x = pt_split.x() - 1

        container_h = self.right_container.height()
        if container_h < 100:
            container_h = self.editor_widget.height() - 80
        y = pt_right.y() + (container_h - tab_h) // 2

        self.btn_collapse_tab.move(x, y)
        self.btn_collapse_tab.raise_()

    def _update_collapse_tab_style(self):
        if not hasattr(self, 'btn_collapse_tab'):
            return
        is_light = (getattr(self, 'current_theme', 'light') == "light")
        bg_col = "#FFFFFF" if is_light else "#18283A"
        border_col = "#CBD5E1" if is_light else "#254467"
        text_col = "#254467" if is_light else "#BFD1E5"

        self.btn_collapse_tab.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg_col};
                color: {text_col};
                border: 1.5px solid {border_col};
                border-left: none;
                border-top-right-radius: 8px;
                border-bottom-right-radius: 8px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding-left: 1px;
            }}
            QPushButton:hover {{
                background-color: #E65A28;
                border-color: #FF6E38;
                color: #FFFFFF;
            }}
        """)

    def _open_options_dialog(self):
        """Abre el cuadro de diálogo modal para configurar tema (Claro/Oscuro) y atajos de teclado"""
        try:
            dlg = OptionsDialog(parent=self)
            dlg.shortcuts_changed.connect(self._apply_shortcuts)
            dlg.theme_changed.connect(self._apply_theme)
            dlg.exec()
        except Exception as e:
            import logging
            logging.error(f"Error al abrir opciones: {e}", exc_info=True)
            QMessageBox.critical(self, "Error al abrir opciones", f"No fue posible abrir la ventana de opciones:\n{e}")

    def _cycle_viewport_tab(self):
        """Alterna a la siguiente pestaña visible en las vistas preliminares (Ctrl+W)"""
        if not hasattr(self, 'viewport_tabs'):
            return
        total = self.viewport_tabs.count()
        if total <= 1:
            return
        curr = self.viewport_tabs.currentIndex()
        for step in range(1, total + 1):
            next_idx = (curr + step) % total
            if self.viewport_tabs.isTabVisible(next_idx):
                # Omitir pestañas no preliminares de texto/código (JSON)
                w = self.viewport_tabs.widget(next_idx)
                if hasattr(self, 'json_preview') and w == self.json_preview:
                    continue
                self.viewport_tabs.setCurrentIndex(next_idx)
                break

    def _apply_theme(self, theme_name: str):
        """Aplica dinámicamente el tema visual (Claro / Oscuro) a toda la aplicación"""
        self.current_theme = theme_name
        is_light = (theme_name == "light")
        orange_base_qss = """
            QMainWindow {
                background-color: #BFD1E5;
            }
            QWidget#editorWidget {
                background-color: #BFD1E5;
            }
            QTabBar::tab:selected {
                background-color: #FFFFFF;
                color: #18283A;
                font-weight: bold;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                padding: 6px 14px;
            }
            QTabBar::tab:!selected {
                background-color: rgba(255, 255, 255, 0.78);
                color: #1E293B;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                padding: 6px 14px;
            }
            QTabBar::tab:!selected:hover {
                background-color: #FFFFFF;
                color: #18283A;
            }
        """
        full_qss = orange_base_qss + (MODERN_LIGHT_QSS if is_light else MODERN_DARK_QSS)
        self.setStyleSheet(full_qss)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(full_qss)

        # Propagar a vistas hijas
        if hasattr(self, 'welcome_screen') and self.welcome_screen:
            self.welcome_screen.set_theme(theme_name)
        if hasattr(self, 'params_panel') and self.params_panel:
            self.params_panel.set_theme(theme_name)
        if hasattr(self, 'viewport_2d') and self.viewport_2d:
            self.viewport_2d.set_theme(theme_name)
        if hasattr(self, 'viewport_cimentacion') and self.viewport_cimentacion:
            self.viewport_cimentacion.set_theme(theme_name)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_theme(theme_name)
        if hasattr(self, 'viewport_3d') and self.viewport_3d:
            self.viewport_3d.set_theme(theme_name)
        if hasattr(self, 'elevation_view') and self.elevation_view:
            self.elevation_view.set_theme(theme_name)
        if hasattr(self, 'facades_quad_view') and self.facades_quad_view:
            self.facades_quad_view.set_theme(theme_name)
        if hasattr(self, 'quantities_view') and self.quantities_view:
            self.quantities_view.set_theme(theme_name)

        self._update_collapse_tab_style()
        self._update_team_badge_style()
        self._update_status_bar_style()
        self.status_bar.showMessage(f"Tema activo: {'Claro (Light) ' if is_light else 'Oscuro (Dark)'}", 3000)




    def _update_status_bar_style(self):
        """Asegura que la barra de estado coincida con el fondo corporativo (nunca negro)"""
        if not hasattr(self, 'status_bar') or not hasattr(self, 'main_stack'):
            return
        is_welcome = (self.main_stack.currentIndex() == 0)
        self.status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #BFD1E5;
                color: #18283A;
                border-top: 1px solid #9FB6CD;
                font-weight: 600;
                padding-left: 8px;
            }
        """)
        if hasattr(self, 'lbl_gpu'):
            self.lbl_gpu.setStyleSheet("""
                QLabel {
                    background-color: #FFFFFF;
                    color: #059669;
                    border: 1px solid #FFFFFF;
                    border-radius: 4px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-weight: bold;
                    margin-right: 6px;
                }
            """)

    def _apply_shortcuts(self, shortcuts_dict):
        """Aplica dinámicamente los atajos de teclado personalizados a cada acción"""
        if not hasattr(self, 'action_map') or not shortcuts_dict:
            return
        from PyQt6.QtGui import QShortcut, QKeySequence
        for key, seq in shortcuts_dict.items():
            if key in self.action_map and seq:
                try:
                    target = self.action_map[key]
                    if isinstance(target, QShortcut):
                        target.setKeySequence(QKeySequence(seq))
                    elif hasattr(target, 'setShortcut'):
                        target.setShortcut(seq)
                except Exception:
                    pass

    # ==============================================================
    # GESTIÓN DE DESHACER (CTRL+Z) Y REHACER (CTRL+Y / CTRL+SHIFT+Z)
    # ==============================================================
    def record_undo_state(self, description: str = "Acción"):
        """Registra un nuevo estado completo del almacén en el historial de deshacer."""
        if hasattr(self, 'undo_manager') and hasattr(self, 'warehouse') and self.warehouse:
            self.undo_manager.record_state(self.warehouse, description)
            self._update_undo_redo_actions()

    def _schedule_params_undo_record(self):
        """Programa un registro de historial tras una pausa en la modificación de parámetros."""
        if hasattr(self, '_params_undo_timer'):
            self._params_undo_timer.start()

    def _on_params_undo_timeout(self):
        """Registra el estado del almacén una vez estabilizados los cambios en el panel de parámetros."""
        self.record_undo_state("Modificar Parámetros")

    def eventFilter(self, obj, event):
        """Filtro de eventos de aplicación para reposicionar pestaña divisoria y capturar atajos Ctrl+Z / Ctrl+Y."""
        if hasattr(self, 'editor_widget') and obj in (self.editor_widget, getattr(self, 'splitter', None), getattr(self, 'right_container', None)):
            if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.LayoutRequest):
                self._reposition_collapse_tab()
        if event.type() == QEvent.Type.KeyPress:
            # Comprobar Ctrl+Z
            if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Z:
                from PyQt6.QtWidgets import QLineEdit, QTextEdit, QPlainTextEdit
                if isinstance(obj, (QLineEdit, QTextEdit, QPlainTextEdit)):
                    return False
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.redo()
                else:
                    self.undo()
                return True

            # Comprobar Ctrl+Y
            if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Y:
                from PyQt6.QtWidgets import QLineEdit, QTextEdit, QPlainTextEdit
                if isinstance(obj, (QLineEdit, QTextEdit, QPlainTextEdit)):
                    return False
                self.redo()
                return True
        return super().eventFilter(obj, event)

    def undo(self):
        """Deshace la acción anterior o el último vértice colocado en trazado interactivo (Ctrl+Z)."""
        now = time.time()
        if now - getattr(self, '_last_undo_time', 0.0) < 0.10:
            return
        self._last_undo_time = now

        # 1. Prioridad Máxima: Vértices de boceto de firme activo
        if hasattr(self, 'viewport_2d') and self.viewport_2d:
            v2d = self.viewport_2d
            f_pts = getattr(v2d, 'firme_traced_points', None)
            if f_pts and len(f_pts) > 0 and not getattr(v2d, 'firme_is_trace_closed', False):
                v2d.undo_last_firme_point()
                remaining = len(v2d.firme_traced_points)
                self.status_bar.showMessage(f"↩ Vértice de firme deshecho (Ctrl+Z) — {remaining} puntos restantes", 2500)
                self._update_undo_redo_actions()
                return

            # 2. Vértice de trazado de contorno de nave
            n_pts = getattr(v2d, 'traced_points', None)
            if n_pts and len(n_pts) > 0 and not getattr(v2d, 'is_trace_closed', False):
                v2d.undo_last_point()
                remaining = len(v2d.traced_points)
                self.status_bar.showMessage(f"↩ Vértice de nave deshecho (Ctrl+Z) — {remaining} puntos restantes", 2500)
                self._update_undo_redo_actions()
                return

            # 3. Herramienta de medición
            if getattr(v2d, 'is_measuring_mode', False) or (hasattr(v2d, 'measurement_tool') and v2d.measurement_tool.is_active()):
                v2d.measurement_tool.clear()
                v2d.update()
                self.status_bar.showMessage("↩ Medición cancelada (Ctrl+Z)", 2500)
                return

            # 4. Trazo de dibujo en curso
            if getattr(v2d, 'draw_start_pt', None) is not None:
                v2d.draw_start_pt = None
                v2d.draw_current_pt = None
                v2d.update()
                self.status_bar.showMessage("↩ Trazo cancelado (Ctrl+Z)", 2500)
                return

        # 2. Deshacer a nivel modelo completo del almacén
        if hasattr(self, 'undo_manager') and self.undo_manager.can_undo():
            prev_wh, undone_desc = self.undo_manager.undo()
            if prev_wh is not None:
                self.warehouse = prev_wh
                if hasattr(self, 'params_panel'):
                    self.params_panel.set_warehouse(self.warehouse)
                self._update_all()
                msg = f"↩ Deshecho: {undone_desc} (Ctrl+Z)" if undone_desc else "↩ Acción deshecha (Ctrl+Z)"
                self.status_bar.showMessage(msg, 3500)
                self._update_undo_redo_actions()
        else:
            self.status_bar.showMessage("No hay más acciones para deshacer", 2000)

    def redo(self):
        """Rehace la acción deshecha previamente (Ctrl+Y / Ctrl+Shift+Z)."""
        now = time.time()
        if now - getattr(self, '_last_redo_time', 0.0) < 0.12:
            return
        self._last_redo_time = now

        if hasattr(self, 'undo_manager') and self.undo_manager.can_redo():
            next_wh, redone_desc = self.undo_manager.redo()
            if next_wh is not None:
                self.warehouse = next_wh
                if hasattr(self, 'params_panel'):
                    self.params_panel.set_warehouse(self.warehouse)
                self._update_all()
                msg = f"↪ Rehecho: {redone_desc} (Ctrl+Y)" if redone_desc else "↪ Acción rehecha (Ctrl+Y)"
                self.status_bar.showMessage(msg, 3500)
                self._update_undo_redo_actions()
        else:
            self.status_bar.showMessage("No hay más acciones para rehacer", 2000)

    def _update_undo_redo_actions(self):
        """Actualiza el estado habilitado y textos de Deshacer y Rehacer."""
        can_u = False
        can_r = False
        if hasattr(self, 'viewport_2d') and self.viewport_2d:
            v2d = self.viewport_2d
            if (getattr(v2d, 'is_tracing_active', False) and getattr(v2d, 'traced_points', None)) or \
               (getattr(v2d, 'is_firme_sketch_active', False) and getattr(v2d, 'firme_traced_points', None)):
                can_u = True

        if hasattr(self, 'undo_manager'):
            can_u = can_u or self.undo_manager.can_undo()
            can_r = self.undo_manager.can_redo()

        if hasattr(self, 'act_deshacer') and self.act_deshacer:
            self.act_deshacer.setEnabled(can_u)
            desc_u = self.undo_manager.get_undo_description() if hasattr(self, 'undo_manager') else ""
            self.act_deshacer.setText(f"Deshacer {desc_u}".strip() if desc_u else "Deshacer")

        if hasattr(self, 'act_rehacer') and self.act_rehacer:
            self.act_rehacer.setEnabled(can_r)
            desc_r = self.undo_manager.get_redo_description() if hasattr(self, 'undo_manager') else ""
            self.act_rehacer.setText(f"Rehacer {desc_r}".strip() if desc_r else "Rehacer")

    def _update_team_badge_style(self):
        """Actualiza el texto y estilo del botón de equipo en la cabecera"""
        if not hasattr(self, 'btn_team_badge'):
            return
        is_presupuestos = (self.active_team == "Presupuestos")
        color = "#FA6A36" if is_presupuestos else "#38BDF8"
        bg = "rgba(230, 90, 40, 0.16)" if is_presupuestos else "rgba(56, 189, 248, 0.16)"
        border = "#E65A28" if is_presupuestos else "#38BDF8"
        hover_bg = "#E65A28" if is_presupuestos else "#0284C7"

        lucide_icon_name = "briefcase" if is_presupuestos else "building-2"
        self.btn_team_badge.setIcon(get_lucide_icon(lucide_icon_name, color, 14))
        self.btn_team_badge.setText(f" Equipo: {self.active_team} ▾")
        self.btn_team_badge.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {color};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 3px 10px;
                font-weight: bold;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                border-color: {hover_bg};
            }}
        """)

    def _set_active_team(self, team_name: str):
        """Asigna el equipo de trabajo activo y refresca la interfaz"""
        self.active_team = team_name
        self._update_team_badge_style()
        self._update_window_title()

    def _change_active_team(self):
        """Abre el diálogo para conmutar entre Presupuestos y Promociones"""
        dlg = TeamSelectionDialog(parent=self, current_team=self.active_team, theme=self.current_theme)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._set_active_team(dlg.selected_team)
            if hasattr(self, 'warehouse') and self.warehouse:
                if dlg.project_name:
                    self.warehouse.project_name = dlg.project_name
                if dlg.wall_system:
                    self.warehouse.wall_system = dlg.wall_system
                if hasattr(self, 'params_panel') and self.params_panel:
                    self.params_panel.set_warehouse(self.warehouse)
                self._update_all()
            self._update_window_title()
            self.status_bar.showMessage(f"Perfil de trabajo activo: {self.active_team}", 4000)

    def _update_window_title(self):
        """Actualiza el título de la ventana principal reflejando el archivo"""
        if self.current_project_path:
            name = os.path.basename(self.current_project_path)
            self.setWindowTitle(f"Core Inn. - Diseño paramétrico - {name}")
        else:
            self.setWindowTitle(f"Core Inn. - Diseño paramétrico - [Nuevo Proyecto]")

    def _on_draw_tool_selected(self, tool_name: str):
        self.viewport_2d.set_active_draw_tool(tool_name if tool_name else None)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_active_draw_tool(tool_name if tool_name else None)

    def _on_draw_color_changed(self, hex_color: str):
        self.viewport_2d.set_draw_color(hex_color)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_color(hex_color)

    def _on_draw_text_changed(self, text: str):
        self.viewport_2d.set_draw_text(text)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_text(text)

    def _on_draw_line_style_changed(self, line_style: str):
        self.viewport_2d.set_draw_line_style(line_style)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_line_style(line_style)

    def _on_draw_region_type_changed(self, region_type: str):
        self.viewport_2d.set_draw_region_type(region_type)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_region_type(region_type)

    def _on_draw_text_type_changed(self, text_type: str):
        self.viewport_2d.set_draw_text_type(text_type)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_text_type(text_type)

    def _on_draw_shape_changed(self, shape_name: str):
        self.viewport_2d.set_draw_shape(shape_name)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_shape(shape_name)

    def _on_draw_arrow_toggled(self, has_arrow: bool):
        self.viewport_2d.set_draw_arrow(has_arrow)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.set_draw_arrow(has_arrow)

    def _on_annotation_selected_in_panel(self, annot_id: str):
        self.viewport_2d.select_annotation(annot_id if annot_id else None)
        if hasattr(self, 'viewport_roof') and self.viewport_roof:
            self.viewport_roof.select_annotation(annot_id if annot_id else None)

    def _on_annotation_shared_toggled(self, annot_id: str):
        self._update_all()
        if hasattr(self, 'sheet_view_a100') and hasattr(self.sheet_view_a100, 'canvas'):
            self.sheet_view_a100.canvas.update()
        if hasattr(self, 'sheet_view_a110') and hasattr(self.sheet_view_a110, 'canvas'):
            self.sheet_view_a110.canvas.update()

    def _on_annotation_deleted(self, annot_id: str):
        self._update_all()

    def _on_annotations_cleared(self):
        self._update_all()

    def _on_dibujo_tab_selected(self):
        """Al presionar el botón de Dibujo, asegura que estemos en la vista de diseño preliminar (Planta 2D o Roof)"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            curr = self.viewport_tabs.currentWidget()
            if curr not in (self.planta_2d_container, getattr(self, 'viewport_roof', None)):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)

    def _on_roof_tab_selected(self):
        """Al presionar el botón de Cubierta, cambia automáticamente a la pestaña de vista previa Roof"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'viewport_roof'):
            self.viewport_tabs.setCurrentWidget(self.viewport_roof)
            self.viewport_roof.fit_to_view()

    def _on_nave_tab_toggled(self, is_active: bool):
        """Al presionar el botón de Nave, cambia automáticamente a la Planta 2D interactiva y activa el trazado"""
        if is_active:
            if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
            self.viewport_2d.set_nave_editor_active(True)
            self.viewport_2d.start_polyline_tracing()
            self.viewport_2d.fit_to_view()
        else:
            self.viewport_2d.set_nave_editor_active(False)

    def _on_start_polyline_tracing(self):
        """Asegura vista de Planta 2D y activa trazado por polilínea"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        self.viewport_2d.start_polyline_tracing()

    def _on_start_rect_tracing(self):
        """Asegura vista de Planta 2D y activa trazado por rectángulo"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        self.viewport_2d.start_rect_tracing()

    def _on_firme_tab_toggled(self, is_active: bool):
        """Al seleccionar la pestaña Firmes, enfoca la Planta 2D interactiva"""
        if is_active:
            if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)

    def _on_cimentacion_tab_toggled(self, is_active: bool):
        """Al seleccionar la pestaña Cimentación, activa el modo en los viewports y cambia automáticamente a la pestaña de Cimentación"""
        if is_active:
            if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs'):
                target = getattr(self, 'cimentacion_container', getattr(self, 'viewport_cimentacion', None))
                if target:
                    idx = self.viewport_tabs.indexOf(target)
                    if idx != -1 and not self.viewport_tabs.isTabVisible(idx):
                        self.viewport_tabs.setTabVisible(idx, True)
                    self.viewport_tabs.setCurrentWidget(target)
                    if hasattr(self, 'viewport_cimentacion'):
                        self.viewport_cimentacion.fit_to_view()
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.set_cimentacion_mode_active(is_active)
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.set_cimentacion_mode_active(is_active)
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.set_cimentacion_mode_active(is_active)
        self._update_all()

    def _on_puertas_tab_toggled(self, is_active: bool):
        """Al seleccionar la pestaña Puertas, cambia automáticamente a la perspectiva 3D y activa el modo de selección de muros."""
        if is_active:
            if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'viewport_3d'):
                self.viewport_tabs.setCurrentWidget(self.viewport_3d)
                self.viewport_3d.fit_to_view()
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.set_puertas_mode(is_active)

    def _on_open_wall_opening_editor(self):
        """Abre el editor interno en elevación para modificar la ubicación horizontal de los vanos en el muro seleccionado."""
        if not hasattr(self, 'viewport_3d') or not self.viewport_3d:
            return
        selected_walls = [e for e in self.viewport_3d.selected_elements if e.get("type") == "wall"]
        if not selected_walls:
            QMessageBox.information(self, "Editor de Vanos", "Selecciona un muro con vanos en el modelo 3D.")
            return

        wall_data = selected_walls[0]
        wall_id = str(wall_data.get("wall_id", ""))
        ops = [op for op in getattr(self.warehouse, 'placed_wall_openings', []) if op.get("wall_id") == wall_id]
        if not ops:
            QMessageBox.information(self, "Editor de Vanos", f"El muro seleccionado ({wall_id}) no tiene ningún vano insertado.")
            return

        from src.ui.wall_opening_editor import WallOpeningEditorDialog
        dlg = WallOpeningEditorDialog(
            parent=self,
            warehouse=self.warehouse,
            wall_data=wall_data,
            openings=ops
        )
        if dlg.exec():
            # Actualizar todos los modelos y vistas
            self.viewport_3d._mesh_dirty = True
            self.viewport_3d.model_modified.emit()
            self._update_all()
            # Refrescar UI de selección de puertas
            self.params_panel.update_puertas_selection_ui(len(selected_walls), [w.get("wall_id") for w in selected_walls])

    def _on_accesos_tab_toggled(self, is_active: bool):
        """Al seleccionar la pestaña Accesos, activa automáticamente la perspectiva 3D."""
        if is_active:
            if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'viewport_3d'):
                self.viewport_tabs.setCurrentWidget(self.viewport_3d)
                self.viewport_3d.fit_to_view()

    def _on_foundation_selection_changed_from_panel(self, col_ids: list):
        """Sincroniza la selección de columnas desde el panel a los viewports Cimentación, 2D y 3D"""
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.set_selected_foundation_columns(col_ids)
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.set_selected_foundation_columns(col_ids)
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.set_selected_foundation_columns(col_ids)
        if hasattr(self, 'cimentacion_detail_panel'):
            if col_ids:
                self.cimentacion_detail_panel.set_column_data(col_ids[-1], self.warehouse)
                self.cimentacion_detail_panel.show()
            else:
                self.cimentacion_detail_panel.hide()

    def _on_column_foundation_clicked(self, col_id: str, is_multi: bool):
        """Gestiona el clic en una columna en Cimentación, 2D o 3D y actualiza el panel y vistas"""
        cur = list(getattr(self.params_panel, 'selected_foundation_columns', []))
        if is_multi:
            if col_id in cur:
                cur.remove(col_id)
            else:
                cur.append(col_id)
        else:
            if cur == [col_id]:
                cur = []
            else:
                cur = [col_id]
        self.params_panel.set_selected_foundation_columns(cur)
        if hasattr(self, 'viewport_cimentacion'):
            self.viewport_cimentacion.set_selected_foundation_columns(cur)
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.set_selected_foundation_columns(cur)
        if hasattr(self, 'viewport_3d'):
            self.viewport_3d.set_selected_foundation_columns(cur)
        if hasattr(self, 'cimentacion_detail_panel'):
            if cur:
                self.cimentacion_detail_panel.set_column_data(cur[-1], self.warehouse)
                self.cimentacion_detail_panel.show()
            else:
                self.cimentacion_detail_panel.hide()

    def _on_single_column_modeled(self, cid: str):
        """Callback cuando el usuario modela la columna desde el panel de corte desplegable"""
        self._update_all()
        if hasattr(self, 'params_panel'):
            self.params_panel.update_foundation_ui()
        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage(f"✅ Cimentación de Columna {cid} actualizada y modelada.", 4000)

    def _on_close_cimentacion_detail(self):
        """Cierra el panel lateral desplegable de corte de cimentación"""
        if hasattr(self, 'cimentacion_detail_panel'):
            self.cimentacion_detail_panel.hide()

    def _on_start_firme_polyline_tracing(self):
        """Enfoca la Planta 2D e inicia el boceto del firme por polilínea"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        self.viewport_2d.start_firme_polyline_tracing()


    def _on_start_firme_draw_mode(self, mode: str):
        """Enfoca la Planta 2D y activa la herramienta de boceto seleccionada (línea, rectángulo, círculo, etc.)"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        self.viewport_2d.start_firme_draw_mode(mode)

    def _on_start_firme_rect_tracing(self):
        """Enfoca la Planta 2D e inicia el boceto del firme por rectángulo"""
        if hasattr(self, 'main_stack') and self.main_stack.currentIndex() == 0:
            self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        self.viewport_2d.start_firme_rect_tracing()

    def _on_start_grid_editing(self):
        """Inicia o alterna el modo de edición de ejes en la Planta 2D"""
        if hasattr(self, 'viewport_tabs'):
            target_widget = getattr(self, 'planta_2d_container', self.viewport_2d)
            self.viewport_tabs.setCurrentWidget(target_widget)
        if getattr(self.viewport_2d, 'is_grid_editor_active', False):
            self.viewport_2d.stop_grid_editor()
        else:
            self.viewport_2d.start_grid_editor()

    def _on_warehouse_modeled(self):
        """Responde a la señal emitida tras modelar la nave desde el trazado"""
        self.params_panel.update_nave_modeled_status(True)
        self.params_panel.set_warehouse(self.warehouse)
        self._update_all()
        self._fit_view()
        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage("✅ Modelo constructivo y BIM generado exitosamente.", 5000)

    def _start_new_project_from_welcome(self):
        """Inicia un proyecto solicitando primero el equipo de trabajo (Presupuestos vs Promociones)"""
        dlg = TeamSelectionDialog(parent=self, current_team=self.active_team, theme=self.current_theme)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return  # Cancelado por el usuario, permanecer en bienvenida

        self._set_active_team(dlg.selected_team)
        self.warehouse = WarehouseModel()
        self.warehouse.project_name = dlg.project_name
        self.warehouse.wall_system = dlg.wall_system
        if "lam" in dlg.wall_system.lower() or "panel" in dlg.wall_system.lower():
            self.warehouse.front_grid_offset = 0.3048
        self.warehouse.is_modeled = False
        self.warehouse.traced_perimeter_points = []
        self.current_project_path = None
        self.viewport_2d.clear_tracing()
        self.params_panel.set_warehouse(self.warehouse)
        self.params_panel.update_nave_modeled_status(False)
        self.params_panel._switch_tab(0)
        if hasattr(self, 'undo_manager'):
            self.undo_manager.clear()
            self.undo_manager.set_initial_state(self.warehouse, "Nuevo Proyecto")
            self._update_undo_redo_actions()
        self._update_all()
        self.main_stack.setCurrentIndex(1)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
            self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d._has_initial_fit = False
        self._fit_view()
        QTimer.singleShot(50, self._fit_view)
        QTimer.singleShot(150, self._fit_view)
        self._update_window_title()
        self._ensure_editor_layout_and_collapse_tab()
        self.status_bar.showMessage("Nuevo proyecto iniciado - Configure las dimensiones del proyecto en la pestaña 'Dimensiones'", 5000)

    def _open_project_path(self, filepath):
        """Carga un proyecto específico desde una ruta (usado por bienvenida y recientes)"""
        if not filepath or not os.path.exists(filepath):
            QMessageBox.warning(self, "Archivo no encontrado", f"No se encontró el archivo:\n{filepath}")
            return
        try:
            self.warehouse = WarehouseModel.load_from_file(filepath)
            self.current_project_path = filepath
            add_recent_file(filepath)
            self.params_panel.set_warehouse(self.warehouse)
            if hasattr(self, 'undo_manager'):
                self.undo_manager.clear()
                self.undo_manager.set_initial_state(self.warehouse, "Cargar Proyecto")
                self._update_undo_redo_actions()
            self._update_all()
            self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d._has_initial_fit = False
            self._fit_view()
            QTimer.singleShot(50, self._fit_view)
            QTimer.singleShot(150, self._fit_view)
            self._update_window_title()
            self._ensure_editor_layout_and_collapse_tab()
            self.status_bar.showMessage(f"Proyecto cargado exitosamente: {filepath}", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Error al Abrir", f"No se pudo cargar el archivo:\n{e}")

    def _go_to_welcome_screen(self):
        """Regresa a la pantalla de bienvenida / inicio"""
        if hasattr(self, 'welcome_screen'):
            self.welcome_screen.refresh_recent_files()
        self.main_stack.setCurrentIndex(0)
        self.setWindowTitle("Core Inn. - Diseño paramétrico")
        self.status_bar.showMessage("Pantalla de Inicio", 3000)

    def _new_project(self):
        """Inicia un nuevo proyecto en blanco reiniciando el modelo a valores limpios"""
        reply = QMessageBox.question(
            self, "Nuevo Proyecto",
            "¿Deseas iniciar un nuevo proyecto? Cualquier cambio no guardado se perderá.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            dlg = TeamSelectionDialog(parent=self, current_team=self.active_team, theme=self.current_theme)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return  # Cancelado por el usuario

            self._set_active_team(dlg.selected_team)
            self.warehouse = WarehouseModel()
            self.warehouse.project_name = dlg.project_name
            self.warehouse.wall_system = dlg.wall_system
            if "lam" in dlg.wall_system.lower() or "panel" in dlg.wall_system.lower():
                self.warehouse.front_grid_offset = 0.3048
            self.warehouse.is_modeled = False
            self.warehouse.traced_perimeter_points = []
            self.current_project_path = None
            self.viewport_2d.clear_tracing()
            self.params_panel.set_warehouse(self.warehouse)
            self.params_panel.update_nave_modeled_status(False)
            self.params_panel._switch_tab(0)
            if hasattr(self, 'undo_manager'):
                self.undo_manager.clear()
                self.undo_manager.set_initial_state(self.warehouse, "Nuevo Proyecto")
                self._update_undo_redo_actions()
            self._update_all()
            if hasattr(self, 'main_stack'):
                self.main_stack.setCurrentIndex(1)
            if hasattr(self, 'viewport_tabs') and hasattr(self, 'planta_2d_container'):
                self.viewport_tabs.setCurrentWidget(self.planta_2d_container)
            if hasattr(self, 'viewport_2d'):
                self.viewport_2d._has_initial_fit = False
            self._fit_view()
            QTimer.singleShot(50, self._fit_view)
            QTimer.singleShot(150, self._fit_view)
            self._update_window_title()
            self._ensure_editor_layout_and_collapse_tab()
            self.status_bar.showMessage("Nuevo proyecto iniciado - Configure las dimensiones del proyecto en la pestaña 'Dimensiones'", 5000)

    def _load_project(self):
        """Abre un proyecto existente desde un archivo JSON"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Abrir Proyecto HMO", "", "Archivos JSON (*.json)"
        )
        if filepath:
            try:
                self.warehouse = WarehouseModel.load_from_file(filepath)
                self.current_project_path = filepath
                self.params_panel.set_warehouse(self.warehouse)
                if hasattr(self, 'undo_manager'):
                    self.undo_manager.clear()
                    self.undo_manager.set_initial_state(self.warehouse, "Cargar Proyecto")
                    self._update_undo_redo_actions()
                self._update_all()
                self._fit_view()
                self._update_window_title()
                self.status_bar.showMessage(f"Proyecto cargado exitosamente: {filepath}", 5000)
            except Exception as e:
                QMessageBox.critical(self, "Error al Abrir", f"No se pudo cargar el archivo de proyecto: {e}")

    def _save_project(self):
        """Guarda en el archivo actual si ya fue guardado o abierto, o solicita una ruta nueva"""
        if self.current_project_path:
            try:
                self.warehouse.save_to_file(self.current_project_path)
                add_recent_file(self.current_project_path)
                self.status_bar.showMessage(f"Proyecto guardado: {self.current_project_path}", 4000)
            except Exception as e:
                QMessageBox.critical(self, "Error al Guardar", f"No se pudo guardar el archivo: {e}")
        else:
            self._save_project_as()

    def _save_project_as(self):
        """Guarda el proyecto en una ruta y nombre específico seleccionado por el usuario"""
        default_name = f"{self.warehouse.project_name}.json"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Guardar Proyecto Como", default_name, "Archivos JSON (*.json)"
        )
        if filepath:
            if not filepath.lower().endswith(".json"):
                filepath += ".json"
            try:
                self.warehouse.save_to_file(filepath)
                self.current_project_path = filepath
                add_recent_file(filepath)
                self._update_window_title()
                self.status_bar.showMessage(f"Proyecto guardado como: {filepath}", 5000)
            except Exception as e:
                QMessageBox.critical(self, "Error al Guardar Como", f"No se pudo guardar el archivo: {e}")

    def _close_project(self):
        """Cierra el proyecto actual y reinicia el modelo a estado base limpio"""
        reply = QMessageBox.question(
            self, "Cerrar Proyecto",
            "¿Deseas cerrar el proyecto actual? Se reiniciará el modelo a valores iniciales.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.warehouse = WarehouseModel()
            self.current_project_path = None
            self.params_panel.set_warehouse(self.warehouse)
            self._go_to_welcome_screen()

    def _create_template_from_project(self):
        """Abre el diálogo interactivo para generar un nuevo template a partir del proyecto actual"""
        dlg = CreateTemplateDialog(self.warehouse, parent=self)
        dlg.exec()

    def _open_template_manager(self):
        """Abre la galería de templates para revisar especificaciones y copiar configuraciones"""
        dlg = TemplateManagerDialog(self.warehouse, parent=self)
        dlg.template_applied.connect(self._on_template_applied)
        dlg.exec()

    def _on_template_applied(self, template_dict):
        """Aplica la configuración del template al proyecto actual y sincroniza toda la interfaz"""
        name = template_dict.get("name", "Template")
        self.params_panel.set_warehouse(self.warehouse)
        self._update_all()
        self._fit_view()
        self.status_bar.showMessage(f"Configuración del template '{name}' aplicada exitosamente.", 6000)

    def _recalibrate_views(self):
        """Recalibra y ajusta automáticamente las vistas activas al tamaño real del contenedor."""
        if not hasattr(self, 'dept_display_stack'):
            return
        dept_id = self.dept_display_stack.currentIndex()
        if dept_id == 0:
            self._fit_view()
            if hasattr(self, 'btn_collapse_tab'):
                self._reposition_collapse_tab()
        elif dept_id == 1:
            if hasattr(self, 'viewport_3d_presupuestos'):
                self.viewport_3d_presupuestos.fit_to_view()
        elif dept_id == 2:
            if hasattr(self, 'tabs_planos') and self.tabs_planos.currentWidget():
                w = self.tabs_planos.currentWidget()
                if hasattr(w, 'canvas'):
                    w.canvas.fit_to_view()

    def _on_department_changed(self, dept_id: int):
        # Solo cerrar config de pantalla completa si está visible actualmente
        if hasattr(self, 'editor_content_stack') and self.editor_content_stack.currentIndex() != 0:
            self._close_full_config()
        """Cambia el tipo de display para el departamento que lo va a utilizar:
        0 = Diseño (Display y vistas actuales de diseño)
        1 = Presupuestos (Display con pestaña de Cuantificaciones BIM)
        2 = Planos (Display con pestaña de Planos Preliminares)
        """
        if hasattr(self, 'dept_display_stack'):
            self.dept_display_stack.setCurrentIndex(dept_id)

        # Actualizar iconos de botones maestros
        if hasattr(self, 'btn_dept_diseno'):
            self.btn_dept_diseno.setIcon(get_lucide_icon("compass", "#FFFFFF" if dept_id == 0 else "#CBD5E1", 16))
            self.btn_dept_presupuestos.setIcon(get_lucide_icon("bar-chart-3", "#FFFFFF" if dept_id == 1 else "#CBD5E1", 16))
            self.btn_dept_planos.setIcon(get_lucide_icon("file-spreadsheet", "#FFFFFF" if dept_id == 2 else "#CBD5E1", 16))

        if dept_id == 0:  # Diseño
            if hasattr(self, 'lbl_title'):
                self.lbl_title.setText("Core Inn. - Diseño paramétrico")
            # Mostrar panel de configuración de nave en Diseño
            if hasattr(self, 'params_panel'):
                self.params_panel.setVisible(True)
                saved_w = min(520, max(440, getattr(self, '_saved_panel_width', 460)))
                if hasattr(self, 'splitter'):
                    total_w = self.splitter.width()
                    if total_w < 600:
                        total_w = max(800, self.width() - 24)
                    right_w = max(250, total_w - saved_w)
                    self.splitter.setSizes([saved_w, right_w])
            if hasattr(self, 'btn_collapse_tab'):
                self.btn_collapse_tab.setVisible(True)
                self._reposition_collapse_tab()
            self.status_bar.showMessage("Departamento Activo: Diseño Paramétrico", 4000)
        elif dept_id == 1:  # Presupuestos
            if hasattr(self, 'lbl_title'):
                self.lbl_title.setText("Core Inn. - Presupuestos")
            # Ocultar panel de configuración de nave en Presupuestos
            if hasattr(self, 'params_panel'):
                if self.params_panel.isVisible():
                    self._saved_panel_width = max(480, self.params_panel.width())
                self.params_panel.setVisible(False)
            if hasattr(self, 'btn_collapse_tab'):
                self.btn_collapse_tab.setVisible(False)

            if hasattr(self, 'quantities_view'):
                self.quantities_view.set_warehouse(self.warehouse)
                self.quantities_view.update_quantities()
            if hasattr(self, 'viewport_3d_presupuestos'):
                self.viewport_3d_presupuestos.set_warehouse(self.warehouse)
                self.viewport_3d_presupuestos.fit_to_view()
                if hasattr(self, 'quantities_view'):
                    self.quantities_view._on_table_selection_changed()
            self.status_bar.showMessage("Departamento Activo: Presupuestos (Cuantificaciones BIM y Vista 3D)", 4000)
        elif dept_id == 2:  # Planos
            if hasattr(self, 'lbl_title'):
                self.lbl_title.setText("Core Inn. - Planos")
            # Ocultar panel de configuración de nave en Planos
            if hasattr(self, 'params_panel'):
                if self.params_panel.isVisible():
                    self._saved_panel_width = max(480, self.params_panel.width())
                self.params_panel.setVisible(False)
            if hasattr(self, 'btn_collapse_tab'):
                self.btn_collapse_tab.setVisible(False)

            # Sincronizar todas las láminas de planos con el modelo actual
            self._sync_planos_with_model(show_msg=False)
            self.status_bar.showMessage("Departamento Activo: Planos Preliminares (90x60)", 4000)

        # Recalibrar vista activa de forma inmediata y limpia
        QTimer.singleShot(10, self._recalibrate_views)

        # Actualizar estado de las herramientas de edición
        self._update_editar_menu_state()

    def _update_editar_menu_state(self):
        """Habilita las herramientas de Editar (Mover, Copiar, Escalar)
        EXCLUSIVAMENTE cuando se tiene importado un archivo PDF Y la vista activa es Planta 2D en Diseño.
        También actualiza la disponibilidad de Deshacer (Ctrl+Z) y Rehacer (Ctrl+Y).
        """
        self._update_undo_redo_actions()

        is_diseno = (not hasattr(self, 'dept_display_stack')) or (self.dept_display_stack.currentIndex() == 0)
        is_planta = False
        if is_diseno and hasattr(self, 'viewport_tabs') and hasattr(self, 'viewport_2d'):
            is_planta = (self.viewport_tabs.currentWidget() in (self.viewport_2d, getattr(self, "planta_2d_container", None)))

        has_pdf = False
        if hasattr(self, 'viewport_2d'):
            has_pdf = bool(getattr(self.viewport_2d, 'underlay_image', None))

        can_edit = bool(is_diseno and is_planta and has_pdf)

        for act in (getattr(self, 'act_mover', None),
                    getattr(self, 'act_copiar', None),
                    getattr(self, 'act_escalar', None)):
            if act:
                act.setEnabled(can_edit)
                if not has_pdf:
                    act.setToolTip("Requiere haber importado un plano PDF primero")
                elif not (is_diseno and is_planta):
                    act.setToolTip("Solo aplica para la vista en Planta 2D (Diseño)")
                else:
                    act.setToolTip("")

    def _switch_to_planta_2d(self):
        """Cambia al departamento de Diseño y activa la pestaña Planta 2D"""
        if hasattr(self, 'btn_dept_diseno') and not self.btn_dept_diseno.isChecked():
            self.btn_dept_diseno.setChecked(True)
            self._on_department_changed(0)
        if hasattr(self, 'viewport_tabs') and hasattr(self, 'viewport_2d'):
            idx = self.viewport_tabs.indexOf(getattr(self, "planta_2d_container", self.viewport_2d))
            if idx != -1:
                self.viewport_tabs.setCurrentIndex(idx)

    def _activate_move_tool(self):
        """Herramienta Mover: activa el visualizador de edición para mover el plano PDF"""
        self._switch_to_planta_2d()
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.start_editing_underlay('move')

    def _activate_move_underlay(self):
        self._activate_move_tool()

    def _activate_copy_tool(self):
        """Herramienta Copiar: activa el visualizador de edición para duplicar y posicionar el plano PDF"""
        self._switch_to_planta_2d()
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.start_editing_underlay('copy')

    def _activate_scale_tool(self):
        """Herramienta Escalar: activa el visualizador de edición para escalar el plano PDF"""
        self._switch_to_planta_2d()
        if hasattr(self, 'viewport_2d'):
            self.viewport_2d.start_editing_underlay('scale')

    def _sync_catalog(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Catálogo de Familias JSON", "hmo_template_catalog.json", "Archivos JSON (*.json)"
        )
        if filepath:
            self.catalog.catalog_path = filepath
            self.catalog.load_catalog()
            self.params_panel.reload_catalog_combos()
            self.status_bar.showMessage(f"Catálogo sincronizado desde: {filepath}", 5000)
            QMessageBox.information(self, "Catálogo Actualizado", "Las familias y tipos han sido actualizadas con éxito.")

    def _export_sheet_pdf(self):
        """Exporta el plano oficial preliminar en PDF 90x60."""
        if hasattr(self, 'sheet_view') and hasattr(self.sheet_view, '_export_pdf'):
            self.sheet_view._export_pdf()
        else:
            QMessageBox.information(self, "Plano Preliminar PDF", "Generación de PDF completada o disponible en la pestaña de Plano.")

    def _export_autodesk_dwg(self):
        """Exporta el diseño paramétrico en formato Autodesk DWG / DXF sincronizado con el plano activo."""
        from src.exporters.cad_exporter import export_warehouse_to_cad

        # 1. Detectar qué plano/vista está actualmente activo en la interfaz
        active_sheet_view = None
        if hasattr(self, 'tabs_planos') and self.tabs_planos and self.tabs_planos.currentWidget():
            active_sheet_view = self.tabs_planos.currentWidget()
        elif hasattr(self, 'sheet_view') and self.sheet_view:
            active_sheet_view = self.sheet_view

        sheet_num = "A100"
        sheet_type = "A100"
        sheet_title = "ARCHITECTURAL PLAN"
        scale_str = "1:400"
        sheet_info = None

        if active_sheet_view and hasattr(active_sheet_view, 'canvas'):
            sc = active_sheet_view.canvas
            sheet_num = getattr(sc.metadata, "sheet_number", "A100")
            sheet_type = getattr(sc, "sheet_type", sheet_num)
            sheet_title = getattr(sc.metadata, "sheet_title", None) or getattr(sc.metadata, "sheet_name", "ARCHITECTURAL PLAN")
            scale_str = sc.get_view_scale(sheet_type, "main", "1:400") if hasattr(sc, "get_view_scale") else f"1:{getattr(sc, 'plan_scale_denom', 400)}"
            sheet_info = {
                "sheet_number": sheet_num,
                "sheet_type": sheet_type,
                "sheet_name": sheet_title,
                "sheet_title": sheet_title,
                "sheet_subtitle": getattr(sc.metadata, "sheet_subtitle", ""),
                "project_name": getattr(sc.metadata, "project_name", None) or getattr(self.warehouse, "project_name", "HMO_NAVE_INDUSTRIAL_01"),
                "client_name": getattr(sc.metadata, "client_name", "CLIENTE"),
                "project_no": getattr(sc.metadata, "project_no", "##"),
                "drawn_by": getattr(sc.metadata, "drawn_by", "AC"),
                "checked_by": getattr(sc.metadata, "checked_by", "CC"),
                "revision": getattr(sc.metadata, "revision", "0"),
                "scale_str": scale_str,
                "scale_denom": getattr(sc, "plan_scale_denom", 400),
                "notes_text": sc.get_notes_text(sheet_type) if hasattr(sc, 'get_notes_text') else "",
            }

        default_name = f"{self.warehouse.project_name}_{sheet_num}.dwg"
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            f"Exportar Plano {sheet_num} en Autodesk DWG / DXF",
            default_name,
            "Archivos de AutoCAD (*.dwg *.dxf);;Autodesk DWG (*.dwg);;Autodesk DXF (*.dxf)"
        )
        if filepath:
            if not filepath.lower().endswith(('.dwg', '.dxf')):
                filepath += ".dwg"
            
            try:
                actual_path = export_warehouse_to_cad(self.warehouse, filepath, sheet_info=sheet_info)
                self.status_bar.showMessage(f"Plano CAD {sheet_num} exportado con éxito: {actual_path}", 6000)
                QMessageBox.information(
                    self,
                    "Exportación a Autodesk CAD Exitosa",
                    f"Se ha exportado correctamente el plano {sheet_num} ({sheet_title}) en formato Autodesk CAD:\n\n"
                    f"{actual_path}\n\n"
                    f"Contenido generado en AutoCAD:\n"
                    f"• Layout / Espacio Papel: Lámina oficial Arch D ({sheet_num}) a 90x60 cm con membrete oficial Hermosillo, logotipo y Viewport activo escalado a {scale_str}.\n"
                    f"• Espacio Modelo (1:1): Elementos del plano {sheet_num} sincronizados con la aplicación, cotas dobles métrico/imperial (A-DIMS) y simbología oficial.\n\n"
                    f"Compatible directamente con Autodesk AutoCAD, Civil 3D y Revit."
                )
            except Exception as e:
                QMessageBox.critical(self, "Error al Exportar DWG", f"Ocurrió un error al generar el archivo CAD:\n{e}")

    def _export_budget_excel(self):
        """Exporta el presupuesto paramétrico detallado de la nave a Excel (.xlsx)."""
        from src.exporters.budget_exporter import export_budget_to_excel

        default_name = f"{self.warehouse.project_name}_Presupuesto_Parametrico.xlsx"
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Presupuesto Paramétrico a Excel",
            default_name,
            "Libro de Excel (*.xlsx)"
        )
        if filepath:
            if not filepath.lower().endswith('.xlsx'):
                filepath += ".xlsx"
            
            try:
                export_budget_to_excel(self.warehouse, filepath)
                self.status_bar.showMessage(f"Presupuesto Excel exportado con éxito: {filepath}", 6000)
                QMessageBox.information(
                    self,
                    "Presupuesto Paramétrico Generado",
                    f"Se ha generado exitosamente el presupuesto en Excel:\n\n"
                    f"{filepath}\n\n"
                    f"Partidas calculadas:\n"
                    f"1.0 Preliminares y Terracerías\n"
                    f"2.0 Cimentación y Piso Industrial ({self.warehouse.width_x * self.warehouse.length_y:,.2f} m²)\n"
                    f"3.0 Muros Perimetrales ({self.warehouse.wall_system.upper()})\n"
                    f"4.0 Estructura Metálica y Cubierta\n"
                    f"5.0 Sistema de Techumbre KR-18 e Iluminación\n"
                    f"6.0 Drenaje Pluvial y Bajadas BAP\n"
                    f"7.0 Puertas, Andenes y Accesorios\n\n"
                    f"Incluye fórmulas dinámicas, I.V.A. e indicador clave de Costo Paramétrico por m²."
                )
            except Exception as e:
                QMessageBox.critical(self, "Error al Exportar Presupuesto", f"Ocurrió un error al generar el archivo Excel:\n{e}")

    def _open_auto_display(self):
        """Abre la pantalla y display totalmente independiente para el Modo Auto."""
        if hasattr(self, 'auto_plan_view') and self.auto_plan_view:
            self.auto_plan_view.set_warehouse(self.warehouse)
            self.editor_content_stack.setCurrentWidget(self.auto_plan_view)
            if hasattr(self.auto_plan_view, 'canvas') and self.auto_plan_view.canvas:
                self.auto_plan_view.canvas.fit_to_view()

    def _close_auto_display(self):
        """Cierra el display Auto y regresa a la vista de diseño del modelo."""
        self.editor_content_stack.setCurrentIndex(0)
        self.params_panel._switch_tab(2)

    def _on_model_generated_from_auto(self, wh):
        """Callback cuando el modelo se genera automáticamente a partir de planos PDF."""
        self.warehouse = wh
        if hasattr(self, 'undo_manager'):
            self.undo_manager.clear()
            self.undo_manager.set_initial_state(self.warehouse, "Generado de Planos")
            self._update_undo_redo_actions()
        self._update_all()
        if hasattr(self, '_sync_planos_with_model'):
            self._sync_planos_with_model(show_msg=False)
        self.params_panel._refresh_grid_editor_table()
        if hasattr(self.params_panel, '_update_summary'):
            self.params_panel._update_summary()
