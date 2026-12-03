from src.ui.assets import create_hatch_pixmap
from src.models.config_manager import load_disciplines_config
from collections import defaultdict
import json
import math
import os
import tempfile
from PyQt6.QtWidgets import QWidget, QPushButton, QMenu, QFileDialog, QInputDialog, QFrame, QLabel, QHBoxLayout
from PyQt6.QtCore import QTimer, QSize, Qt, QRectF, QPointF, QPoint, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QFontMetrics, QFontMetricsF, QWheelEvent, QMouseEvent, QPolygonF, QImage, QPixmap, QPainterPath, QCursor
from src.ui.measurement_tool import MeasurementTool2D
from src.ui.lucide_icons import get_lucide_icon
from src.ui.revit_symbology import get_active_sheet_symbols, draw_vector_symbol


class Viewport2D(QWidget):
    underlay_changed = pyqtSignal()
    exterior_room_modified = pyqtSignal()
    exterior_room_selected = pyqtSignal(str)
    interior_room_modified = pyqtSignal()
    interior_room_selected = pyqtSignal(str)
    status_message_requested = pyqtSignal(str, int)
    # Señales de trazado y modelado de la nave
    trace_updated = pyqtSignal(list, float, float)  # (points, width, length)
    firme_trace_updated = pyqtSignal(list, float, float)  # (points, area_m2, perim_m)
    warehouse_modeled = pyqtSignal()
    # Señales de edición interactiva de ejes
    grid_editor_toggled = pyqtSignal(bool)
    grid_modified = pyqtSignal()
    # Señales de Herramientas de Dibujo y Anotaciones
    annotation_selected = pyqtSignal(str)
    annotation_added = pyqtSignal(dict)
    annotation_modified = pyqtSignal()
    # Señales de Cimentación
    column_foundation_clicked = pyqtSignal(str, bool)
    # Señales de Deshacer / Rehacer (Ctrl+Z / Ctrl+Y)
    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()

    def __init__(self, parent=None, is_roof_mode: bool = False, is_foundation_mode: bool = False):
        super().__init__(parent)
        self.is_roof_mode = is_roof_mode
        self.is_foundation_mode = is_foundation_mode
        self.warehouse = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Herramientas de Dibujo y Anotaciones
        self.active_draw_tool: str = None  # None, "region", "line", "text"
        self.draw_color: str = "#E65A28"
        self.draw_fill_color: str = "rgba(230, 90, 40, 0.25)"
        self.draw_line_width: float = 2.0
        self.draw_text_value: str = "Nota de diseño"
        self.draw_has_arrow: bool = False
        self.draw_line_style: str = "HMO_Continua_1_Black"
        self.draw_region_type: str = "HMO_DIAGONAL CROSSHATCH (COARSE)"
        self.draw_text_type: str = "HMO_2.50mm_Arial Narrow_W0.85_Opaco"
        self.draw_shape: str = "line" 
        self.draw_start_pt: QPointF = None
        self.draw_current_pt: QPointF = None
        self.selected_annotation_id: str = None

        # Modo Cuartos Interiores y Exteriores y Drag & Drop
        self.setAcceptDrops(True)
        self.exterior_mode = False
        self.interior_mode = False

        # Estado del Editor Interactivo de Ejes con Cotas Temporales
        self.is_grid_editor_active: bool = False
        self.selected_grid_axis: tuple = None  # (orientation "X"|"Y", idx, name, coord)
        self.hovered_grid_axis: tuple = None   # (orientation "X"|"Y", idx, name, coord)
        self.temp_dim_hit_boxes: list[dict] = []
        self.grid_editor_finish_btn_rect: QRectF = QRectF()

        # Estado del Trazado del Perímetro de la Nave
        self.tracing_target: str = 'nave'  # 'nave' | 'firme'
        self.tracing_mode: str = None  # None, 'polyline', 'rectangle'
        self.traced_points: list[tuple[float, float]] = []
        self.is_trace_closed: bool = False
        self.rect_start_pt: QPointF = None
        self.tracing_cursor_world: QPointF = None
        self.is_nave_editor_active: bool = False

        # Estado del Trazado de Firme (By Sketch)
        self.firme_traced_points: list[tuple[float, float]] = []
        self.firme_is_trace_closed: bool = False
        self.is_firme_sketch_active: bool = False
        self.active_firme_id = None

        # Estado del Módulo de Cimentación
        self.selected_foundation_columns: set[str] = set()
        self.is_cimentacion_mode_active: bool = is_foundation_mode
        self.interior_mode = False
        try:
            _cfg = load_disciplines_config()
            self.exterior_room_colors = dict(_cfg.get("exteriores", {}))
            self.interior_room_colors = dict(_cfg.get("interiores", {}))
        except Exception:
            self.exterior_room_colors = {}
            self.interior_room_colors = {}
        self.selected_exterior_room_id = None
        self.selected_interior_room_id = None
        self._drag_ghost_room = None
        self._drag_ghost_pos = None
        self._placement_room = None
        self._placement_ghost_pos = None
        self._dragging_room_id = None
        self._dragging_room_type = None
        self._dragging_room_offset = QPointF(0, 0)

        # Herramienta de medición de distancias con clic derecho
        self.measurement_tool = MeasurementTool2D(coord_type="XY")

        # View transform states (pan, zoom, rotation)
        self.scale_factor = 4.0  # pixels per meter
        self.pan_offset = QPointF(0, 0)
        self.rotation_deg = 0
        self.last_mouse_pos = QPointF()
        self.is_panning = False

        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

        # Floating tool buttons
        btn_style = """
            QPushButton {
                background-color: rgba(23, 24, 33, 0.90);
                color: #38bdf8;
                border: 1px solid #0284c7;
                border-radius: 6px;
                padding: 5px 12px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #0284c7;
                color: #ffffff;
            }
        """
        self.btn_rotate = QPushButton(" Girar 90°", self)
        self.btn_rotate.setIcon(get_lucide_icon("rotate-cw", "#CBD5E1", 16))
        self.btn_rotate.setIconSize(QSize(16, 16))
        self.btn_rotate.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_rotate.setStyleSheet(btn_style)
        self.btn_rotate.clicked.connect(self.rotate_90)

        self.btn_fit = QPushButton(" Centrar Vista", self)
        self.btn_fit.setIcon(get_lucide_icon("focus", "#CBD5E1", 16))
        self.btn_fit.setIconSize(QSize(16, 16))
        self.btn_fit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fit.setStyleSheet(btn_style)
        self.btn_fit.clicked.connect(self.fit_to_view)

        # Botón Medir distancias con snaps inteligentes
        self.is_measuring_mode = False
        self.btn_measure = QPushButton(" Medir", self)
        self.btn_measure.setIcon(get_lucide_icon("ruler", "#CBD5E1", 16))
        self.btn_measure.setIconSize(QSize(16, 16))
        self.btn_measure.setCheckable(True)
        self.btn_measure.setChecked(False)
        self.btn_measure.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_measure.setStyleSheet(btn_style)
        self.btn_measure.setToolTip("Medir distancias reales con snaps magnéticos a ejes, columnas y cimentaciones")
        self.btn_measure.clicked.connect(self._toggle_measure_mode)

        # Simbología interactiva (por default siempre oculta)
        self.show_legend = False
        self.close_btn_rect = QRectF()
        self.badge_btn_rect = QRectF()

        # Proyección de Radio de 40m para Puertas de Emergencia (Normativa)
        self.show_emergency_radius = True
        self.is_light = True
        self.btn_toggle_radius = QPushButton(" Radio 40m: ON", self)
        self.btn_toggle_radius.setIcon(get_lucide_icon("shield-alert", "#CBD5E1", 16))
        self.btn_toggle_radius.setIconSize(QSize(16, 16))
        self.btn_toggle_radius.setCheckable(True)
        self.btn_toggle_radius.setChecked(True)
        self.btn_toggle_radius.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_radius.setStyleSheet(btn_style)
        self.btn_toggle_radius.clicked.connect(self._toggle_emergency_radius)

        # Plano importado de referencia (Underlay PDF / DWG)
        self.underlay_type = None  # 'pdf' | 'dwg'
        self.underlay_file_path = None
        self.underlay_image = None
        self.underlay_vectors = []
        self.underlay_visible = True
        self.underlay_opacity = 0.70
        self.underlay_aspect = 1.0
        self.underlay_scale_factor = 1.0
        self.underlay_copies = []  # Copias duplicadas del plano

        # Base de datos y caché de Snaps para DWG importado
        self._dwg_snap_points = []
        self._dwg_snap_segments = []
        self._dwg_snap_cache_dirty = True

        # Estados de Edición Unificada (Mover, Copiar, Escalar)
        self.underlay_offset = QPointF(0.0, 0.0)
        self.is_editing_underlay = False
        self.is_moving_underlay = False  # compatibilidad
        self.underlay_is_dragging = False
        self.edit_mode = None  # 'move', 'copy', 'scale'
        self.active_copy_index = -1
        self.underlay_drag_last_pos = QPointF()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Botón Importar DWG ubicado a un lado del de Radio 40m
        self.btn_import_dwg = QPushButton(" Importar DWG", self)
        self.btn_import_dwg.setIcon(get_lucide_icon("layers", "#38BDF8", 16))
        self.btn_import_dwg.setIconSize(QSize(16, 16))
        self.btn_import_dwg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import_dwg.setStyleSheet(btn_style)
        self.btn_import_dwg.setToolTip("Importar plano CAD (DWG / DXF) con inserción automática Centro a Centro")
        self.btn_import_dwg.clicked.connect(self._show_import_dwg_menu)

        # Botón Importar PDF ubicado a un lado del de Importar DWG
        self.btn_import = QPushButton(" Importar PDF", self)
        self.btn_import.setIcon(get_lucide_icon("file-text", "#CBD5E1", 16))
        self.btn_import.setIconSize(QSize(16, 16))
        self.btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import.setStyleSheet(btn_style)
        self.btn_import.setToolTip("Importar plano PDF como referencia visual de fondo")
        self.btn_import.clicked.connect(self._show_import_menu)

        if self.is_roof_mode:
            self.btn_toggle_radius.hide()
            self.btn_import_dwg.hide()
            self.btn_import.hide()
        if self.is_foundation_mode:
            self.btn_toggle_radius.hide()
        self._relayout_toolbar()

        # Barra visualizadora flotante de edición interactiva (Mover, Copiar, Escalar)
        self.edit_visualizer_bar = QFrame(self)
        self.edit_visualizer_bar.setStyleSheet("""
            QFrame#EditVisualizerBar {
                background-color: rgba(15, 23, 42, 0.94);
                border: 2px solid #10B981;
                border-radius: 8px;
            }
        """)
        self.edit_visualizer_bar.setObjectName("EditVisualizerBar")
        bar_layout = QHBoxLayout(self.edit_visualizer_bar)
        bar_layout.setContentsMargins(12, 5, 12, 5)
        bar_layout.setSpacing(10)

        self.lbl_edit_mode_title = QLabel(" Mover Plano PDF", self.edit_visualizer_bar)
        self.lbl_edit_mode_title.setStyleSheet("color: #10B981; font-weight: bold; font-size: 11px; background: transparent; border: none;")
        bar_layout.addWidget(self.lbl_edit_mode_title)

        # Controles de escala (activos en modo Escalar)
        self.scale_controls_widget = QWidget(self.edit_visualizer_bar)
        self.scale_controls_widget.setStyleSheet("background: transparent; border: none;")
        sc_layout = QHBoxLayout(self.scale_controls_widget)
        sc_layout.setContentsMargins(0, 0, 0, 0)
        sc_layout.setSpacing(4)

        btn_scale_down = QPushButton(self.scale_controls_widget)
        btn_scale_down.setIcon(get_lucide_icon("minus", "#FFFFFF", 12))
        btn_scale_down.setIconSize(QSize(12, 12))
        btn_scale_down.setFixedSize(24, 24)
        btn_scale_down.setStyleSheet("QPushButton { background-color: #1E293B; color: #FFFFFF; font-weight: bold; border-radius: 4px; border: 1px solid #334155; } QPushButton:hover { background-color: #E65A28; }")
        btn_scale_down.clicked.connect(self._scale_down_step)
        sc_layout.addWidget(btn_scale_down)

        self.btn_scale_pct = QPushButton("100%", self.scale_controls_widget)
        self.btn_scale_pct.setStyleSheet("QPushButton { background-color: #1E293B; color: #38BDF8; font-weight: bold; padding: 2px 8px; border-radius: 4px; border: 1px solid #334155; font-size: 11px; } QPushButton:hover { background-color: #254467; color: #FFFFFF; }")
        self.btn_scale_pct.clicked.connect(self.prompt_scale_underlay)
        sc_layout.addWidget(self.btn_scale_pct)

        btn_scale_up = QPushButton(self.scale_controls_widget)
        btn_scale_up.setIcon(get_lucide_icon("plus", "#FFFFFF", 12))
        btn_scale_up.setIconSize(QSize(12, 12))
        btn_scale_up.setFixedSize(24, 24)
        btn_scale_up.setStyleSheet("QPushButton { background-color: #1E293B; color: #FFFFFF; font-weight: bold; border-radius: 4px; border: 1px solid #334155; } QPushButton:hover { background-color: #E65A28; }")
        btn_scale_up.clicked.connect(self._scale_up_step)
        sc_layout.addWidget(btn_scale_up)

        bar_layout.addWidget(self.scale_controls_widget)
        self.scale_controls_widget.hide()

        # Botón confirmar / bloquear
        self.btn_confirm_edit = QPushButton(" Terminar de Editar Plano (Bloquear)", self.edit_visualizer_bar)
        self.btn_confirm_edit.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
        self.btn_confirm_edit.setStyleSheet("""
            QPushButton {
                background-color: #10B981;
                color: #FFFFFF;
                border: 2px solid #059669;
                border-radius: 6px;
                padding: 5px 16px;
                font-family: 'Segoe UI';
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #059669;
                border-color: #047857;
            }
        """)
        self.btn_confirm_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_confirm_edit.clicked.connect(self.stop_editing_underlay)
        bar_layout.addWidget(self.btn_confirm_edit)

        self.btn_confirm_move = self.btn_confirm_edit  # Alias para compatibilidad
        self.edit_visualizer_bar.hide()

        # Visibilidad de Anotaciones (Grids, Cotas, Elevaciones, Secciones)
        self.show_grids = True
        self.show_dimensions = True
        self.show_elevations = True
        self.show_sections = True

        self._update_toolbar_style()

    def set_annotation_visibility(self, annotation_type: str, visible: bool):
        """Controla la visibilidad de anotaciones del modelo (grids, cotas, elevaciones, secciones)"""
        atype = str(annotation_type).lower().strip()
        if "grid" in atype or "eje" in atype:
            self.show_grids = visible
        elif "cota" in atype or "dim" in atype:
            self.show_dimensions = visible
        elif "eleva" in atype:
            self.show_elevations = visible
        elif "secc" in atype or "corte" in atype:
            self.show_sections = visible
        self.update()

    def _relayout_toolbar(self):
        """Posiciona los botones de la barra superior alineados horizontalmente"""
        x_cur = 14
        spacing = 8
        for btn in (getattr(self, 'btn_rotate', None),
                    getattr(self, 'btn_fit', None),
                    getattr(self, 'btn_measure', None),
                    getattr(self, 'btn_toggle_radius', None),
                    getattr(self, 'btn_import_dwg', None),
                    getattr(self, 'btn_import', None)):
            if btn and not btn.isHidden():
                btn.adjustSize()
                btn.move(x_cur, 14)
                x_cur += btn.width() + spacing
        self._reposition_confirm_button()

    def _reposition_confirm_button(self):
        """Ubica la barra visualizadora de edición centrada en la parte superior del visor"""
        if hasattr(self, 'edit_visualizer_bar') and self.edit_visualizer_bar.isVisible():
            self.edit_visualizer_bar.adjustSize()
            bx = (self.width() - self.edit_visualizer_bar.width()) // 2
            by = 14
            self.edit_visualizer_bar.move(bx, by)

    def _scale_down_step(self):
        new_s = max(0.1, round(getattr(self, 'underlay_scale_factor', 1.0) - 0.05, 2))
        self.underlay_scale_factor = new_s
        self._update_scale_buttons_text()
        self._dwg_snap_cache_dirty = True
        self._rebuild_dwg_snap_cache()
        self.update()

    def _scale_up_step(self):
        new_s = min(10.0, round(getattr(self, 'underlay_scale_factor', 1.0) + 0.05, 2))
        self.underlay_scale_factor = new_s
        self._update_scale_buttons_text()
        self._dwg_snap_cache_dirty = True
        self._rebuild_dwg_snap_cache()
        self.update()

    def _update_scale_buttons_text(self):
        if hasattr(self, 'btn_scale_pct'):
            pct = int(round(getattr(self, 'underlay_scale_factor', 1.0) * 100))
            self.btn_scale_pct.setText(f"{pct}%")

    def start_editing_underlay(self, mode: str = 'move'):
        """Abre el visualizador interactivo de edición del plano PDF / DWG (Mover, Copiar o Escalar)"""
        if not getattr(self, 'underlay_image', None) and not getattr(self, 'underlay_vectors', None):
            return

        self.is_editing_underlay = True
        self.is_moving_underlay = True
        self.underlay_visible = True
        self.edit_mode = mode

        if mode == 'copy':
            copy_offset = QPointF(self.underlay_offset.x() + 15.0, self.underlay_offset.y())
            self.underlay_copies.append({
                "offset": copy_offset,
                "scale": getattr(self, 'underlay_scale_factor', 1.0)
            })
            self.active_copy_index = len(self.underlay_copies) - 1
            self.lbl_edit_mode_title.setText(" Copiar Plano PDF (arrastre la copia a su posición)")
            self.scale_controls_widget.hide()
            self.btn_confirm_edit.setText(" Terminar de Copiar (Bloquear)")
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        elif mode == 'scale':
            self.active_copy_index = -1
            self.lbl_edit_mode_title.setText(" Escalar Plano PDF")
            self._update_scale_buttons_text()
            self.scale_controls_widget.show()
            self.btn_confirm_edit.setText(" Terminar de Escalar (Bloquear)")
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:  # 'move'
            self.active_copy_index = -1
            self.lbl_edit_mode_title.setText(" Mover Plano PDF (arrastre con el mouse)")
            self.scale_controls_widget.hide()
            self.btn_confirm_edit.setText(" Terminar de Mover (Bloquear)")
            self.setCursor(Qt.CursorShape.SizeAllCursor)

        self.edit_visualizer_bar.show()
        self._reposition_confirm_button()
        self.update()

    def stop_editing_underlay(self):
        """Confirma la edición (Mover, Copiar, Escalar) y bloquea el plano de nuevo"""
        self.is_editing_underlay = False
        self.is_moving_underlay = False
        self.underlay_is_dragging = False
        self.active_copy_index = -1
        self.edit_mode = None
        self.edit_visualizer_bar.hide()
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self._dwg_snap_cache_dirty = True
        self._rebuild_dwg_snap_cache()
        self.update()

    def start_moving_underlay(self):
        self.start_editing_underlay('move')

    def stop_moving_underlay(self):
        self.stop_editing_underlay()

    def start_copy_underlay(self):
        self.start_editing_underlay('copy')

    def start_scale_underlay(self):
        self.start_editing_underlay('scale')

    def set_warehouse(self, warehouse, reset_view: bool = False):
        is_first = (self.warehouse is None)
        self.warehouse = warehouse
        if reset_view or is_first:
            self.fit_to_view()
        self.update()

    # -------------------------------------------------------------
    # MÓDULO DE DIBUJO Y ANOTACIONES INTERACTIVAS
    # -------------------------------------------------------------
    def set_active_draw_tool(self, tool_name: str = None):
        """Activa una herramienta de dibujo ('region', 'line', 'text') o modo selección (None / 'select')."""
        t = str(tool_name).lower().strip() if tool_name else None
        if t in ("select", "seleccion", "none", "", "none"):
            self.active_draw_tool = None
            self.unsetCursor()
            self.draw_start_pt = None
            self.draw_current_pt = None
        else:
            self.active_draw_tool = t
            self.setCursor(Qt.CursorShape.CrossCursor)
            self.draw_start_pt = None
            self.draw_current_pt = None
        self.update()

    def set_draw_color(self, hex_color: str):
        """Configura el color para las anotaciones de dibujo."""
        self.draw_color = hex_color
        c = QColor(hex_color)
        self.draw_fill_color = f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.25)"
        self.update()

    def set_draw_text(self, text: str):
        """Configura el texto de la anotación a colocar."""
        self.draw_text_value = text

    def set_draw_line_style(self, style_name: str):
        """Establece el estilo de línea oficial de Revit (excluyendo nativas)."""
        self.draw_line_style = style_name or "HMO_Continua_1_Black"
        self.update()

    def set_draw_region_type(self, region_type: str):
        """Establece el tipo de región de relleno oficial de Revit."""
        self.draw_region_type = region_type or "HMO_DIAGONAL CROSSHATCH (COARSE)"
        self.update()

    def set_draw_text_type(self, text_type: str):
        """Establece el tipo de texto oficial de Revit (estándar 2.50 mm)."""
        self.draw_text_type = text_type or "HMO_2.50mm_Arial Narrow_W0.85_Opaco"
        self.update()

    def set_draw_shape(self, shape_name: str):
        """Establece la forma activa de la galería de trazo (line, rect, polygon, circle)."""
        self.draw_shape = str(shape_name).lower().strip() if shape_name else "line"
        self.draw_start_pt = None
        self.draw_current_pt = None
        self.update()

    def _get_pen_for_line_style(self, line_style: str = None, custom_color: str = None, is_sheet: bool = False) -> QPen:
        """Genera un QPen con el grosor, patrón y color correspondientes al estilo de línea HMO de Revit."""
        style_name = line_style or getattr(self, 'draw_line_style', 'HMO_Continua_1_Black')
        s_upper = style_name.upper()

        # Color
        if "RED" in s_upper or "DEMOLISH" in s_upper:
            col = QColor("#DC2626") if is_sheet else QColor("#EF4444")
        elif "GRAY" in s_upper:
            col = QColor("#64748B") if is_sheet else QColor("#94A3B8")
        elif custom_color:
            col = QColor(custom_color)
        else:
            col = QColor("#000000") if is_sheet else QColor("#FFFFFF")

        # Grosor (Escala HMO: _1_ fino ~1.2px, _3_ medio ~2.2px, _5_ grueso ~3.5px)
        if "_5_" in style_name:
            w = 3.5
        elif "_3_" in style_name:
            w = 2.2
        else:
            w = 1.2

        # Patrón
        if "HIDDEN" in s_upper or "DEMOLISH" in s_upper:
            p_style = Qt.PenStyle.DashLine
        elif "BREAK" in s_upper:
            p_style = Qt.PenStyle.DashDotLine
        elif "LIFELINE" in s_upper:
            p_style = Qt.PenStyle.DashDotDotLine
        else:
            p_style = Qt.PenStyle.SolidLine

        pen = QPen(col, w, p_style)
        pen.setCosmetic(True)
        return pen

    def _get_brush_for_region_type(self, region_type: str = None, custom_color: str = None, is_sheet: bool = False) -> QBrush:
        """Genera un QBrush con el mosaico de sombreado (hatch pattern) oficial de Revit HMO."""
        rtype = (region_type or getattr(self, 'draw_region_type', 'HMO_DIAGONAL CROSSHATCH (COARSE)')).upper()

        if is_sheet:
            # Modo Lámina (Fondo blanco de plano)
            if "SOLID_BLACK" in rtype:
                return QBrush(QColor("#000000"), Qt.BrushStyle.SolidPattern)
            elif "SOLID_GRAY" in rtype:
                return QBrush(QColor("#64748B"), Qt.BrushStyle.SolidPattern)
            else:
                hatch_color = QColor("#000000") if not custom_color else QColor(custom_color)
                bg_col = QColor(255, 255, 255, 200) # Opaque masking background
                tile = create_hatch_pixmap(rtype, color=hatch_color, bg_color=bg_col, size=32)
                return QBrush(tile)
        else:
            # Modo Preview / Diseño preliminar (Fondo oscuro)
            if "SOLID_BLACK" in rtype:
                return QBrush(QColor(18, 30, 44, 230), Qt.BrushStyle.SolidPattern)
            elif "SOLID_GRAY" in rtype:
                return QBrush(QColor(100, 116, 139, 180), Qt.BrushStyle.SolidPattern)
            else:
                accent = QColor(custom_color) if custom_color else QColor(getattr(self, 'draw_color', '#E65A28'))
                bg_col = QColor(accent.red(), accent.green(), accent.blue(), 30) # Subtle tint
                tile = create_hatch_pixmap(rtype, color=accent, bg_color=bg_col, size=32)
                return QBrush(tile)

    def set_draw_arrow(self, has_arrow: bool):
        """Configura si las líneas llevan flecha."""
        self.draw_has_arrow = has_arrow
        self.update()

    def set_draw_line_width(self, width: float):
        """Configura el grosor de línea."""
        self.draw_line_width = max(1.0, float(width))
        self.update()

    def select_annotation(self, annot_id: str = None):
        """Selecciona una anotación por su ID."""
        self.selected_annotation_id = annot_id if annot_id else None
        self.update()

    def _hit_test_annotation(self, world_pt: QPointF):
        """Comprueba si un punto en coordenadas de mundo intersecta alguna anotación dibujada."""
        wh = self.warehouse
        if not wh or not hasattr(wh, 'drawing_annotations'):
            return None

        wx = world_pt.x()
        wy = world_pt.y()

        for annot in reversed(wh.drawing_annotations):
            atype = annot.get("type", "region")
            pts = annot.get("points", [])
            if not pts:
                continue

            if atype == "region":
                if len(pts) >= 3:
                    poly = QPolygonF([QPointF(p[0], p[1]) for p in pts])
                    if poly.containsPoint(world_pt, Qt.FillRule.OddEvenFill):
                        return annot
                    br = poly.boundingRect().adjusted(-0.5, -0.5, 0.5, 0.5)
                    if br.contains(world_pt):
                        return annot

            elif atype == "line":
                if len(pts) >= 2:
                    p1 = pts[0]
                    p2 = pts[1]
                    dx = p2[0] - p1[0]
                    dy = p2[1] - p1[1]
                    l2 = dx * dx + dy * dy
                    if l2 == 0:
                        dist = math.hypot(wx - p1[0], wy - p1[1])
                    else:
                        t = max(0.0, min(1.0, ((wx - p1[0]) * dx + (wy - p1[1]) * dy) / l2))
                        proj_x = p1[0] + t * dx
                        proj_y = p1[1] + t * dy
                        dist = math.hypot(wx - proj_x, wy - proj_y)
                    if dist <= 1.2:
                        return annot

            elif atype == "text":
                if len(pts) >= 1:
                    p = pts[0]
                    txt = annot.get("text", "")
                    tw_m = max(3.0, len(txt) * 0.45)
                    th_m = 2.0
                    rect = QRectF(p[0] - 0.5, p[1] - th_m, tw_m + 1.0, th_m + 1.0)
                    if rect.contains(world_pt):
                        return annot

        return None

    def rotate_90(self):
        """Rotates the 2D preview by 90 degrees clockwise."""
        self.rotation_deg = (self.rotation_deg + 90) % 360
        self.fit_to_view()
        self.update()

    def toggle_legend(self):
        """Simbología eliminada de vistas preliminares"""
        self.show_legend = False

    def _toggle_emergency_radius(self):
        """Alterna la proyección del radio normativo de 40m para puertas de emergencia"""
        self.show_emergency_radius = not self.show_emergency_radius
        self.btn_toggle_radius.setChecked(self.show_emergency_radius)
        self.btn_toggle_radius.setText(f" Radio 40m: {'ON' if self.show_emergency_radius else 'OFF'}")
        self._update_toolbar_style()
        self.update()

    def _toggle_measure_mode(self):
        """Alterna el modo de medición interactiva con cotas y snaps magnéticos"""
        self.is_measuring_mode = getattr(self.btn_measure, 'isChecked', lambda: False)()
        if self.is_measuring_mode:
            self.setCursor(Qt.CursorShape.CrossCursor)
            self._update_snap_points()
            if hasattr(self, 'status_message_requested'):
                self.status_message_requested.emit(
                    "📏 Modo Medición activo: Snaps automáticos activados. Haz clic en el 1er y 2do punto para medir distancias reales. Esc para reiniciar.",
                    5000
                )
        else:
            self._update_toolbar_style()
            self.unsetCursor()
            self.measurement_tool.clear()
            self.update()

    def set_theme(self, theme_name: str):
        """Ajusta colores y tema visual en Planta 2D (light o dark)"""
        self.is_light = (theme_name == "light")
        self._update_toolbar_style()
        self.update()

    def _update_toolbar_style(self):
        is_light = getattr(self, 'is_light', True)
        if is_light:
            btn_style = """
                QPushButton {
                    background-color: rgba(255, 255, 255, 0.95);
                    color: #1E293B;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 5px 12px;
                    font-weight: bold;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #F1F5F9;
                    border-color: #E65A28;
                    color: #E65A28;
                }
                QPushButton:checked {
                    background-color: #E65A28;
                    color: #FFFFFF;
                    border: 1px solid #E65A28;
                }
            """
        else:
            btn_style = """
                QPushButton {
                    background-color: rgba(23, 24, 33, 0.88);
                    color: #BFD1E5;
                    border: 1px solid #3F6183;
                    border-radius: 6px;
                    padding: 5px 12px;
                    font-weight: bold;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #254467;
                    border-color: #E65A28;
                    color: #FFFFFF;
                }
                QPushButton:checked {
                    background-color: #E65A28;
                    color: #FFFFFF;
                    border: 1px solid #E65A28;
                }
            """

        for btn in (getattr(self, 'btn_rotate', None),
                    getattr(self, 'btn_fit', None),
                    getattr(self, 'btn_measure', None),
                    getattr(self, 'btn_toggle_radius', None),
                    getattr(self, 'btn_import_dwg', None),
                    getattr(self, 'btn_import', None)):
            if btn:
                btn.setStyleSheet(btn_style)

    def fit_to_view(self):
        self._has_initial_fit = True
        if not self.warehouse:
            return
        w_meters = self.warehouse.width_x
        l_meters = self.warehouse.length_y

        is_rotated = (self.rotation_deg % 180 != 0)
        disp_w = l_meters if is_rotated else w_meters
        disp_h = w_meters if is_rotated else l_meters

        is_sheet = getattr(self, 'is_sheet_mode', False)
        ext_top = 62.0 if is_sheet else 190.0
        ext_left = 62.0 if is_sheet else 190.0
        ext_bottom = 15.0 if is_sheet else 35.0
        ext_right = 15.0 if is_sheet else 35.0

        pad_x = 60.0
        pad_y = 50.0

        extra_w = ext_left + ext_right + pad_x * 2.0
        extra_h = ext_top + ext_bottom + pad_y * 2.0

        avail_w = max(100.0, float(self.width()) - extra_w)
        avail_h = max(100.0, float(self.height()) - extra_h)

        scale_x = avail_w / max(1.0, disp_w)
        scale_y = avail_h / max(1.0, disp_h)
        self.scale_factor = min(scale_x, scale_y)

        # Centrado visual perfecto compensando burbujas y cotas exteriores
        corr_x = (ext_left - ext_right) / 2.0
        corr_y = (ext_top - ext_bottom) / 2.0
        if self.rotation_deg % 360 == 90:
            self.pan_offset = QPointF(corr_y, -corr_x)
        elif self.rotation_deg % 360 == 180:
            self.pan_offset = QPointF(-corr_x, -corr_y)
        elif self.rotation_deg % 360 == 270:
            self.pan_offset = QPointF(-corr_y, corr_x)
        else:
            self.pan_offset = QPointF(corr_x, corr_y)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self._relayout_toolbar()
        if not getattr(self, '_has_initial_fit', False):
            QTimer.singleShot(0, self.fit_to_view)
            QTimer.singleShot(50, self.fit_to_view)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_toolbar()
        if not getattr(self, '_has_initial_fit', False):
            self.fit_to_view()
            self._has_initial_fit = True

    def wheelEvent(self, event: QWheelEvent):
        if getattr(self, 'is_editing_underlay', False) and getattr(self, 'edit_mode', '') == 'scale':
            step = 0.05 if event.angleDelta().y() > 0 else -0.05
            new_s = max(0.1, min(10.0, round(getattr(self, 'underlay_scale_factor', 1.0) + step, 2)))
            self.underlay_scale_factor = new_s
            self._update_scale_buttons_text()
            self.update()
            return

        zoom_in_factor = 1.15
        zoom_out_factor = 1.0 / zoom_in_factor

        old_scale = self.scale_factor
        if event.angleDelta().y() > 0:
            self.scale_factor *= zoom_in_factor
        else:
            self.scale_factor *= zoom_out_factor

        self.scale_factor = max(0.5, min(100.0, self.scale_factor))

        # Zoom towards mouse cursor
        mouse_pos = event.position()
        center_screen = QPointF(self.width() / 2.0, self.height() / 2.0) + self.pan_offset
        new_center = mouse_pos - (mouse_pos - center_screen) * (self.scale_factor / old_scale)
        self.pan_offset = new_center - QPointF(self.width() / 2.0, self.height() / 2.0)
        self.update()


    # ==============================================================
    # MODO CUARTOS EXTERIORES (DRAG & DROP, SELECCIÓN Y COLOCACIÓN)
    # ==============================================================
    def is_inside_warehouse(self, x: float, y: float, w: float, l: float) -> bool:
        """
        Comprueba si un cuarto interior está 100% dentro del paño interior de los muros perimetrales
        en cualquiera de los 3 sistemas constructivos (Precast, Tilt-up o Lámina/Panel).
        El límite físico de inserción es el paño interior de los muros perimetrales, no los ejes.
        """
        if not self.warehouse:
            return False
        int_fn = getattr(self.warehouse, 'get_interior_wall_contour', None)
        if callable(int_fn):
            pts = int_fn()
            if len(pts) >= 3:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                xmin_int, xmax_int = min(xs), max(xs)
                ymin_int, ymax_int = min(ys), max(ys)
                tol = 0.03
                # Caso ortogonal / rectangular regular
                if len(pts) == 4:
                    return (x >= xmin_int - tol and (x + w) <= xmax_int + tol and
                            y >= ymin_int - tol and (y + l) <= ymax_int + tol)
                # Polígonos con resaques o trazado libre
                int_poly = QPolygonF([QPointF(p[0], p[1]) for p in pts])
                corners = [
                    QPointF(x + tol, y + tol),
                    QPointF(x + w - tol, y + tol),
                    QPointF(x + w - tol, y + l - tol),
                    QPointF(x + tol, y + l - tol),
                    QPointF(x + w / 2.0, y + l / 2.0)
                ]
                return all(int_poly.containsPoint(pt, Qt.FillRule.OddEvenFill) for pt in corners)
        wn = float(self.warehouse.width_x)
        ln = float(self.warehouse.length_y)
        return (x >= -0.05 and (x + w) <= wn + 0.05 and y >= -0.05 and (y + l) <= ln + 0.05)

    def intersects_warehouse(self, x: float, y: float, w: float, l: float) -> bool:
        """
        Comprueba si un cuarto exterior penetra o rebasa el paño exterior de los muros perimetrales
        en cualquiera de los 3 sistemas constructivos (Precast, Tilt-up o Lámina/Panel).
        El límite físico absoluto para sembrar cuartos exteriores es el paño exterior de los muros.
        Retorna True si el cuarto invade los muros perimetrales o el interior de la nave.
        """
        if not self.warehouse:
            return False
        ext_fn = getattr(self.warehouse, 'get_exterior_wall_contour', None)
        if callable(ext_fn):
            pts = ext_fn()
        else:
            wn = float(self.warehouse.width_x)
            ln = float(self.warehouse.length_y)
            th = float(self.warehouse.get_wall_thickness())
            off = float(getattr(self.warehouse, 'front_grid_offset', 0.0) or 0.0) if "precast" in getattr(self.warehouse, 'wall_system', '').lower() else 0.0
            tot = off + th
            pts = [(-tot, -tot), (wn + tot, -tot), (wn + tot, ln + tot), (-tot, ln + tot)]

        if not pts or len(pts) < 3:
            return False

        wh_poly = QPolygonF([QPointF(p[0], p[1]) for p in pts])
        wh_path = QPainterPath()
        wh_path.addPolygon(wh_poly)

        # Margen de tolerancia de 3mm (0.003m) para permitir apoyar el cuarto
        # perfectamente tangente al paño exterior del muro sin rechazo por contacto
        tol = 0.003
        rw_eff = max(0.01, w - 2.0 * tol)
        rl_eff = max(0.01, l - 2.0 * tol)
        rx_eff = x + tol
        ry_eff = y + tol

        room_path = QPainterPath()
        room_path.addRect(QRectF(rx_eff, ry_eff, rw_eff, rl_eff))

        return wh_path.intersects(room_path)

    def set_exterior_colors(self, colors: dict):
        """Actualiza los colores configurados para los cuartos exteriores y repinta"""
        self.exterior_room_colors = dict(colors)
        if self.warehouse and hasattr(self.warehouse, 'update_exterior_room_colors'):
            self.warehouse.update_exterior_room_colors(colors)
        self.update()

    def set_interior_colors(self, colors: dict):
        """Actualiza los colores configurados para los cuartos interiores y repinta"""
        self.interior_room_colors = dict(colors)
        if self.warehouse and hasattr(self.warehouse, 'update_interior_room_colors'):
            self.warehouse.update_interior_room_colors(colors)
        self.update()

    # ==============================================================
    # MODO TRAZADO Y PERÍMETRO DE LA NAVE
    # ==============================================================
    def start_polyline_tracing(self):
        """Activa el modo de trazado con líneas vértice por vértice"""
        self.tracing_target = 'nave'
        self.is_firme_sketch_active = False
        self.is_nave_editor_active = True
        self.tracing_mode = 'polyline'
        self.traced_points = []
        self.is_trace_closed = False
        self.rect_start_pt = None
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.trace_updated.emit([], 0.0, 0.0)
        self.status_message_requested.emit("✏️ Trazado de líneas activo: Haga clic en la planta para colocar vértices.", 4000)
        self.update()

    def start_rect_tracing(self):
        """Activa el modo de trazado rectangular por dos esquinas opuestas"""
        self.tracing_target = 'nave'
        self.is_firme_sketch_active = False
        self.is_nave_editor_active = True
        self.tracing_mode = 'rectangle'
        self.traced_points = []
        self.rect_start_pt = None
        self.is_trace_closed = False
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.trace_updated.emit([], 0.0, 0.0)
        self.status_message_requested.emit("📐 Trazado rectangular activo: Haga clic en la primera esquina y luego en la opuesta.", 4000)
        self.update()

    def clear_tracing(self):
        """Limpia el trazo del perímetro actual"""
        self.traced_points = []
        self.is_trace_closed = False
        self.rect_start_pt = None
        self.tracing_cursor_world = None
        if self.warehouse:
            self.warehouse.traced_perimeter_points = []
        self.trace_updated.emit([], 0.0, 0.0)
        self.update()

    def undo_last_point(self):
        """Elimina el último vértice colocado"""
        if self.traced_points:
            self.traced_points.pop()
            self.is_trace_closed = False
            w, l = self._calc_traced_dims()
            self.trace_updated.emit(self.traced_points, w, l)
            self.update()

    def apply_trace_rect(self, w: float, l: float):
        """Genera un perímetro rectangular con las dimensiones especificadas"""
        w = max(10.0, float(w))
        l = max(10.0, float(l))
        self.traced_points = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        self.is_trace_closed = True
        self.rect_start_pt = None
        if self.warehouse:
            self.warehouse.traced_perimeter_points = list(self.traced_points)
            if hasattr(self.warehouse, 'sync_nave_firme_with_walls'):
                self.warehouse.sync_nave_firme_with_walls()
        self.trace_updated.emit(self.traced_points, w, l)
        self.update()

    def _finish_rect_trace(self, wx: float, wy: float):
        """Finaliza el trazado del rectángulo con el segundo punto (opuesto al inicio)."""
        if getattr(self, 'rect_start_pt', None) is None:
            return
        p1 = self.rect_start_pt
        x1, x2 = min(p1.x(), wx), max(p1.x(), wx)
        y1, y2 = min(p1.y(), wy), max(p1.y(), wy)
        if abs(x2 - x1) < 1.0 and abs(y2 - y1) < 1.0:
            return

        pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
        is_firme = (getattr(self, 'tracing_target', 'nave') == 'firme')
        if is_firme:
            self.firme_traced_points = pts
            self.firme_is_trace_closed = True
            self.tracing_mode = None
            self.rect_start_pt = None
            self.unsetCursor()
            area, perim = self._calc_firme_metrics(self.firme_traced_points)
            self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
            self.update()
        else:
            self.traced_points = pts
            self.is_trace_closed = True
            self.tracing_mode = None
            self.rect_start_pt = None
            self.unsetCursor()
            if self.warehouse:
                self.warehouse.traced_perimeter_points = list(self.traced_points)
            w, l = self._calc_traced_dims()
            self.trace_updated.emit(self.traced_points, w, l)
            self.update()

    def _calc_traced_dims(self) -> tuple[float, float]:
        """Calcula el ancho X y largo Y abarcados por los puntos trazados"""
        if not self.traced_points:
            return 0.0, 0.0
        xs = [p[0] for p in self.traced_points]
        ys = [p[1] for p in self.traced_points]
        w = max(0.0, max(xs) - min(xs))
        l = max(0.0, max(ys) - min(ys))
        return round(w, 2), round(l, 2)

    def model_from_trace(self):
        """Genera todos los elementos constructivos y BIM a partir del perímetro trazado"""
        if not self.warehouse:
            return

        w, l = self._calc_traced_dims()
        if w < 5.0 or l < 5.0:
            # Usar dimensiones actuales si el trazo es muy pequeño o no hay puntos
            w = float(self.warehouse.width_x)
            l = float(self.warehouse.length_y)
            self.apply_trace_rect(w, l)

        # Actualizar geometría de la nave
        self.warehouse.width_x = w
        self.warehouse.length_y = l
        
        # Modular crujías razonablemente
        bx = max(6.0, float(getattr(self.warehouse, 'bay_spacing_x', 15.0)))
        by = max(6.0, float(getattr(self.warehouse, 'bay_spacing_y', 15.0)))
        self.warehouse.num_bays_x = max(1, int(round(w / bx)))
        self.warehouse.num_bays_y = max(1, int(round(l / by)))
        self.warehouse.bay_spacing_x = round(w / self.warehouse.num_bays_x, 3)
        self.warehouse.bay_spacing_y = round(l / self.warehouse.num_bays_y, 3)

        self.warehouse.is_modeled = True
        self.warehouse.traced_perimeter_points = list(self.traced_points)
        self.warehouse.calculate_grids()
        self.warehouse.calculate_levels()

        # Sincronizar el firme de la nave para que siga exactamente el contorno interior de los muros
        if hasattr(self.warehouse, 'sync_nave_firme_with_walls'):
            self.warehouse.sync_nave_firme_with_walls()
            nave_f = self.warehouse.get_nave_firme()
            if nave_f and nave_f.get("points"):
                self.firme_traced_points = [tuple(p) for p in nave_f["points"]]
                self.firme_is_trace_closed = True

        self.tracing_mode = None
        self.unsetCursor()
        self.is_nave_editor_active = False  # Al modelar, se sale del editor de trazo
        self.fit_to_view()
        self.warehouse_modeled.emit()
        self.status_message_requested.emit(f"✅ Nave modelada exitosamente: {w:.2f} m × {l:.2f} m ({w*l:,.1f} m²)", 5000)
        self.update()

    def set_nave_editor_active(self, is_active: bool):
        """Activa o desactiva la visibilidad del trazado y herramientas del editor de nave"""
        self.is_nave_editor_active = is_active
        if not is_active:
            self.tracing_mode = None
            self.unsetCursor()
        self.update()

    # ==============================================================
    # MODO BOCETO Y TRAZADO MANUAL DE FIRMES (BY SKETCH)
    # ==============================================================
    def set_active_firme(self, firme_id: str):
        """Define el firme activo que se resaltará y editará en la Planta 2D."""
        self.active_firme_id = firme_id
        if self.warehouse:
            f = self.warehouse.get_firme_by_id(firme_id)
            if f and f.get("points") and len(f["points"]) >= 3:
                self.firme_traced_points = [tuple(p) for p in f["points"]]
                self.firme_is_trace_closed = True
                area, perim = self._calc_firme_metrics(self.firme_traced_points)
                self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
            else:
                self.firme_traced_points = []
                self.firme_is_trace_closed = False
        self.update()


    def start_firme_draw_mode(self, mode: str):
        """Activa la herramienta de dibujo By Sketch seleccionada (Línea libre, Rectángulo, Círculo, Polígono, Arco, Pick Walls)."""
        self.setFocus()
        if mode == 'pick_walls':
            self.firme_pick_walls()
            return
        self.tracing_target = 'firme'
        self.is_firme_sketch_active = True
        self.tracing_mode = mode
        self.rect_start_pt = None
        self.arc_pts = []
        self.firme_traced_points = []
        self.firme_is_trace_closed = False
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.firme_trace_updated.emit([], 0.0, 0.0)
        self.status_message_requested.emit(f"✏️ Trazado de Firme activo ({mode}): Haga clic en la planta o sobre las líneas del DWG.", 4000)
        self.update()

    def start_firme_circle_tracing(self):
        """Herramienta de Boceto: Círculo (Centro y Radio)"""
        self.start_firme_draw_mode('circle')

    def start_firme_polygon_tracing(self):
        """Herramienta de Boceto: Polígono Regular (Centro y Radio)"""
        self.start_firme_draw_mode('polygon')

    def start_firme_arc_tracing(self):
        """Herramienta de Boceto: Arco por 3 Puntos"""
        self.start_firme_draw_mode('arc')

    def firme_pick_walls(self):
        """Herramienta de Boceto: Seleccionar Muros (Pick Walls) - Asigna contorno interior de la nave."""
        if not self.warehouse:
            return
        wall_pts = self.warehouse.get_interior_wall_contour()
        if not wall_pts:
            wall_pts = [[0.0, 0.0], [self.warehouse.width_x, 0.0], [self.warehouse.width_x, self.warehouse.length_y], [0.0, self.warehouse.length_y]]
        self.firme_traced_points = [tuple(p) for p in wall_pts]
        self.firme_is_trace_closed = True
        self.is_firme_sketch_active = True
        self.tracing_target = 'firme'
        self.tracing_mode = None
        self.unsetCursor()
        area, perim = self._calc_firme_metrics(self.firme_traced_points)
        self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
        self.update()

    def start_firme_polyline_tracing(self):
        """Activa el modo de trazado del firme por polilínea vértice a vértice"""
        self.setFocus()
        self.tracing_target = 'firme'
        self.is_firme_sketch_active = True
        self.tracing_mode = 'polyline'
        self.firme_traced_points = []
        self.firme_is_trace_closed = False
        self.rect_start_pt = None
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.firme_trace_updated.emit([], 0.0, 0.0)
        self.status_message_requested.emit("✏️ Boceto de Firme activo: Haga clic en la planta o sobre las líneas del DWG para colocar vértices.", 4000)
        self.update()

    def start_firme_rect_tracing(self):
        """Activa el modo de trazado del firme por rectángulo (2 clics)"""
        self.tracing_target = 'firme'
        self.is_firme_sketch_active = True
        self.tracing_mode = 'rectangle'
        self.firme_traced_points = []
        self.rect_start_pt = None
        self.firme_is_trace_closed = False
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.firme_trace_updated.emit([], 0.0, 0.0)
        self.status_message_requested.emit("📐 Boceto Rectangular de Firme activo: Haga clic en la primera esquina y luego en la opuesta.", 4000)
        self.update()

    def clear_firme_tracing(self):
        """Limpia el boceto del firme actual"""
        self.firme_traced_points = []
        self.firme_is_trace_closed = False
        self.rect_start_pt = None
        if self.warehouse:
            self.warehouse.custom_floor_points = []
        self.firme_trace_updated.emit([], 0.0, 0.0)
        self.update()

    def undo_last_firme_point(self):
        """Elimina el último vértice colocado en el boceto del firme"""
        if self.firme_traced_points:
            self.firme_traced_points.pop()
            self.firme_is_trace_closed = False
            area, perim = self._calc_firme_metrics(self.firme_traced_points)
            self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
            self.update()

    def apply_firme_sketch(self):
        """Aplica el boceto actual como el contorno definitivo del firme activo en 2D y 3D"""
        if len(self.firme_traced_points) >= 3:
            active_id = getattr(self, "active_firme_id", None)
            if self.warehouse:
                if not active_id and self.warehouse.get_firmes():
                    active_id = self.warehouse.get_firmes()[0]["id"]
                if active_id:
                    self.warehouse.update_firme(active_id, points=[list(p) for p in self.firme_traced_points], is_custom_sketch=True)
                    if active_id == "firme_1":
                        self.warehouse.floor_mode = "sketch"
                        self.warehouse.custom_floor_points = list(self.firme_traced_points)
            self.is_firme_sketch_active = False
            self.firme_is_trace_closed = True
            self.tracing_target = 'nave'
            self.tracing_mode = None
            self.rect_start_pt = None
            self.unsetCursor()
            area, perim = self._calc_firme_metrics(self.firme_traced_points)
            self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
            cur_f = self.warehouse.get_firme_by_id(active_id) if self.warehouse and active_id else None
            f_name = cur_f.get("name", "Firme") if cur_f else "Firme"
            th = float(cur_f.get("thickness", 0.15)) if cur_f else 0.15
            self.status_message_requested.emit(f"✅ {f_name} modelado exitosamente en 2D y 3D (Espesor: {th:.2f} m | Área: {area:,.1f} m²).", 5000)
            self.warehouse_modeled.emit()
            self.update()

    def restore_firme_to_nave(self):
        """Restaura el firme al contorno interior de los muros de la nave"""
        if self.warehouse:
            wall_pts = self.warehouse.get_interior_wall_contour()
            if not wall_pts:
                wall_pts = [[0.0, 0.0], [self.warehouse.width_x, 0.0], [self.warehouse.width_x, self.warehouse.length_y], [0.0, self.warehouse.length_y]]
            active_id = getattr(self, "active_firme_id", None)
            if not active_id and self.warehouse.get_firmes():
                active_id = self.warehouse.get_firmes()[0]["id"]
            if active_id:
                self.warehouse.update_firme(active_id, points=[list(p) for p in wall_pts], is_custom_sketch=False)
            self.firme_traced_points = [tuple(p) for p in wall_pts]
            self.warehouse.custom_floor_points = []
            self.warehouse.floor_mode = "auto"
        self.is_firme_sketch_active = False
        self.tracing_target = 'nave'
        self.tracing_mode = None
        self.rect_start_pt = None
        self.unsetCursor()
        area, perim = self._calc_firme_metrics(self.firme_traced_points)
        self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
        self.status_message_requested.emit("🔄 Firme restaurado al contorno interior de los muros.", 4000)
        self.warehouse_modeled.emit()
        self.update()

    def set_selected_foundation_columns(self, col_ids: list):
        """Actualiza el conjunto de columnas seleccionadas para operaciones de cimentación."""
        self.selected_foundation_columns = set(col_ids) if col_ids else set()
        self.update()

    def set_cimentacion_mode_active(self, active: bool):
        """Activa o desactiva el modo de configuración y selección de cimentación."""
        self.is_cimentacion_mode_active = bool(active)
        if not self.is_cimentacion_mode_active:
            self.unsetCursor()
        self.update()

    def _calc_firme_metrics(self, pts) -> tuple[float, float]:
        """Calcula el área (m²) y perímetro (m) de los puntos de firme"""
        n = len(pts)
        if n < 3:
            return 0.0, 0.0
        area = 0.5 * abs(sum(pts[i][0] * pts[(i+1)%n][1] - pts[(i+1)%n][0] * pts[i][1] for i in range(n)))
        perim = sum(math.hypot(pts[(i+1)%n][0] - pts[i][0], pts[(i+1)%n][1] - pts[i][1]) for i in range(n))
        return round(area, 2), round(perim, 2)

    # ==============================================================
    # EDITOR MANUAL E INTERACTIVO DE EJES EN PLANTA 2D (COTAS TEMPORALES REVIT)
    # ==============================================================
    def start_grid_editor(self):
        """Activa el modo de edición interactiva de ejes en la planta 2D"""
        self.is_grid_editor_active = True
        self.selected_grid_axis = None
        self.hovered_grid_axis = None
        self.temp_dim_hit_boxes = []
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.grid_editor_toggled.emit(True)
        self.status_message_requested.emit(
            "✏️ Editor de Ejes Activo: Haga clic en cualquier eje para seleccionarlo y ajustar sus cotas particulares.",
            5000
        )
        self.update()

    def stop_grid_editor(self):
        """Finaliza el modo de edición interactiva de ejes"""
        self.is_grid_editor_active = False
        self.selected_grid_axis = None
        self.hovered_grid_axis = None
        self.temp_dim_hit_boxes = []
        self.unsetCursor()
        self.grid_editor_toggled.emit(False)
        self.status_message_requested.emit("Editor de ejes cerrado.", 3000)
        self.update()

    def _hit_test_grid(self, screen_pos: QPointF) -> object:
        """Comprueba si un clic del ratón golpea un eje estructural o su burbuja.
        Devuelve (orientation, idx, name, coord) o None."""
        if not self.warehouse:
            return None

        world_pt = self._screen_to_world(screen_pos)
        wx = float(world_pt.x())
        wy = float(world_pt.y())
        scale = max(0.001, self.scale_factor)
        tol_m = 18.0 / scale  # ~18 px de tolerancia
        l_m = float(self.warehouse.length_y)
        w_m = float(self.warehouse.width_x)

        grids = self.warehouse.calculate_grids()
        grids_x = grids.get("Grids_X", [])
        grids_y = grids.get("Grids_Y", [])

        best_hit = None
        best_dist = 999999.0

        # Probar Ejes X (Líneas verticales a coordenada x = g.coordinate)
        for idx, g in enumerate(grids_x):
            gx = float(g.coordinate)
            if -200.0 / scale <= wy <= l_m + 50.0 / scale:
                d = abs(wx - gx)
                if d < tol_m and d < best_dist:
                    best_dist = d
                    best_hit = ("X", idx, str(g.name), gx)

        # Probar Ejes Y (Líneas horizontales a coordenada y = l_m - g.coordinate)
        for idx, g in enumerate(grids_y):
            gy_world = l_m - float(g.coordinate)
            if -200.0 / scale <= wx <= w_m + 50.0 / scale:
                d = abs(wy - gy_world)
                if d < tol_m and d < best_dist:
                    best_dist = d
                    best_hit = ("Y", idx, str(g.name), float(g.coordinate))

        return best_hit

    def _on_temp_dim_badge_clicked(self, badge: dict):
        """Maneja el clic sobre una pastilla de cota temporal para ajustar la distancia particular"""
        if not self.warehouse:
            return

        selected_name = badge.get("selected_name", "")
        neighbor_name = badge.get("neighbor_name", "")
        current_dist = float(badge.get("current_dist", 12.0))
        orientation = badge.get("orientation", "X")
        selected_idx = int(badge.get("selected_idx", 0))
        neighbor_idx = int(badge.get("neighbor_idx", 0))
        relation = badge.get("relation", "prev")

        val, ok = QInputDialog.getDouble(
            self,
            f"Ajustar Cota - Eje {selected_name}",
            f"Distancia entre Eje {neighbor_name} y Eje {selected_name} (m):\n(Los demás ejes mantendrán su posición actual fija)",
            current_dist,
            0.50,
            500.0,
            2
        )
        if not ok or val <= 0:
            return

        new_dist = round(float(val), 2)
        grids = self.warehouse.calculate_grids()
        key = "Grids_X" if orientation == "X" else "Grids_Y"
        grid_list = grids[key]

        if not (0 <= neighbor_idx < len(grid_list)):
            return
        neighbor_coord = grid_list[neighbor_idx].coordinate

        if relation == "prev":
            new_coord = round(neighbor_coord + new_dist, 3)
        else:
            new_coord = round(neighbor_coord - new_dist, 3)

        # Mantener los demás ejes en su mismo lugar (shift_subsequent = False)
        self.warehouse.set_grid_coordinate(orientation, selected_idx, new_coord, shift_subsequent=False)

        # Actualizar eje seleccionado con su nueva coordenada
        updated_list = self.warehouse.calculate_grids()[key]
        if 0 <= selected_idx < len(updated_list):
            g_up = updated_list[selected_idx]
            self.selected_grid_axis = (orientation, selected_idx, g_up.name, g_up.coordinate)

        self.grid_modified.emit()
        self.status_message_requested.emit(
            f"✅ Distancia ajustada a {new_dist:.2f} m para el Eje {selected_name}. Los demás ejes permanecieron fijos.",
            5000
        )
        self.update()

    def _draw_grid_editor_layer(self, painter: QPainter):
        """Dibuja el overlay interactivo de edición de ejes con cotas temporales estilo Revit"""
        if not getattr(self, 'is_grid_editor_active', False) or not self.warehouse:
            self.temp_dim_hit_boxes = []
            return

        grids = self.warehouse.calculate_grids()
        grids_x = grids.get("Grids_X", [])
        grids_y = grids.get("Grids_Y", [])
        l_m = float(self.warehouse.length_y)
        w_m = float(self.warehouse.width_x)
        sf = self.scale_factor
        is_light = getattr(self, 'is_light', True)

        self.temp_dim_hit_boxes = []

        # 1. Dibujar resaltado de eje bajo el cursor (Hover)
        hov = getattr(self, 'hovered_grid_axis', None)
        sel = getattr(self, 'selected_grid_axis', None)

        if hov and (not sel or (hov[0] != sel[0] or hov[1] != sel[1])):
            h_ori, h_idx, h_name, h_coord = hov
            painter.save()
            hov_pen = QPen(QColor("#0284C7"), 2.0, Qt.PenStyle.DashLine)
            hov_pen.setCosmetic(True)
            painter.setPen(hov_pen)
            if h_ori == "X":
                hx = h_coord * sf
                painter.drawLine(QPointF(hx, -180), QPointF(hx, l_m * sf + 30))
            else:
                hy = (l_m - h_coord) * sf
                painter.drawLine(QPointF(-180, hy), QPointF(w_m * sf + 30, hy))
            painter.restore()

        # 2. Dibujar eje seleccionado y cotas temporales estilo Revit
        if sel:
            s_ori, s_idx, s_name, s_coord = sel
            painter.save()

            # Resaltado del eje seleccionado (azul cian brillante estilo Revit)
            sel_col = QColor("#0284C7")
            sel_pen = QPen(sel_col, 2.5, Qt.PenStyle.SolidLine)
            sel_pen.setCosmetic(True)
            painter.setPen(sel_pen)

            if s_ori == "X":
                sx = s_coord * sf
                painter.drawLine(QPointF(sx, -185), QPointF(sx, l_m * sf + 35))
                # Halo en la burbuja del eje
                painter.setPen(QPen(QColor("#0284C7"), 2.5))
                painter.setBrush(QBrush(QColor(2, 132, 199, 45)))
                painter.drawEllipse(QPointF(sx, -175), 18.0, 18.0)
            else:
                sy = (l_m - s_coord) * sf
                painter.drawLine(QPointF(-185, sy), QPointF(w_m * sf + 35, sy))
                painter.setPen(QPen(QColor("#0284C7"), 2.5))
                painter.setBrush(QBrush(QColor(2, 132, 199, 45)))
                painter.drawEllipse(QPointF(-175, sy), 18.0, 18.0)

            # COTAS TEMPORALES ESTILO REVIT A LOS EJES LATERALES MÁS CERCANOS
            cota_col = QColor("#0284C7")
            cota_line_pen = QPen(cota_col, 1.5, Qt.PenStyle.SolidLine)
            cota_line_pen.setCosmetic(True)
            witness_pen = QPen(cota_col, 1.0, Qt.PenStyle.DashLine)
            witness_pen.setCosmetic(True)
            tick_pen = QPen(cota_col, 2.0, Qt.PenStyle.SolidLine)
            tick_pen.setCosmetic(True)

            font_dim = QFont("Segoe UI", 9, QFont.Weight.Bold)
            painter.setFont(font_dim)
            fm = painter.fontMetrics()

            ct = painter.combinedTransform()

            if s_ori == "X":
                dim_y = -95.0

                # Cota al eje anterior (a la izquierda)
                if s_idx > 0:
                    prev_g = grids_x[s_idx - 1]
                    dist_prev = round(s_coord - prev_g.coordinate, 2)
                    x_prev = prev_g.coordinate * sf
                    x_curr = s_coord * sf

                    painter.setPen(cota_line_pen)
                    painter.drawLine(QPointF(x_prev, dim_y), QPointF(x_curr, dim_y))

                    painter.setPen(witness_pen)
                    painter.drawLine(QPointF(x_prev, dim_y - 12), QPointF(x_prev, 0))
                    painter.drawLine(QPointF(x_curr, dim_y - 12), QPointF(x_curr, 0))

                    painter.setPen(tick_pen)
                    ts = 5.0
                    painter.drawLine(QPointF(x_prev - ts, dim_y + ts), QPointF(x_prev + ts, dim_y - ts))
                    painter.drawLine(QPointF(x_curr - ts, dim_y + ts), QPointF(x_curr + ts, dim_y - ts))

                    label_str = f"{dist_prev:.2f} m"
                    tw = fm.horizontalAdvance(label_str) + 16
                    th = fm.height() + 8
                    badge_local_x = (x_prev + x_curr) / 2.0
                    badge_local_y = dim_y
                    badge_rect = QRectF(badge_local_x - tw/2.0, badge_local_y - th/2.0, tw, th)

                    bg_badge = QColor("#FFFFFF") if is_light else QColor("#18283A")
                    painter.setBrush(QBrush(bg_badge))
                    painter.setPen(QPen(cota_col, 1.8))
                    painter.drawRoundedRect(badge_rect, 5, 5)

                    painter.setPen(cota_col)
                    painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label_str)

                    sp_tl = ct.map(badge_rect.topLeft())
                    sp_br = ct.map(badge_rect.bottomRight())
                    s_rect = QRectF(min(sp_tl.x(), sp_br.x()), min(sp_tl.y(), sp_br.y()),
                                    abs(sp_br.x() - sp_tl.x()), abs(sp_br.y() - sp_tl.y()))
                    self.temp_dim_hit_boxes.append({
                        "orientation": "X",
                        "selected_idx": s_idx,
                        "neighbor_idx": s_idx - 1,
                        "selected_name": s_name,
                        "neighbor_name": prev_g.name,
                        "current_dist": dist_prev,
                        "relation": "prev",
                        "rect": s_rect
                    })

                # Cota al eje siguiente (a la derecha)
                if s_idx < len(grids_x) - 1:
                    next_g = grids_x[s_idx + 1]
                    dist_next = round(next_g.coordinate - s_coord, 2)
                    x_curr = s_coord * sf
                    x_next = next_g.coordinate * sf

                    painter.setPen(cota_line_pen)
                    painter.drawLine(QPointF(x_curr, dim_y), QPointF(x_next, dim_y))

                    painter.setPen(witness_pen)
                    painter.drawLine(QPointF(x_curr, dim_y - 12), QPointF(x_curr, 0))
                    painter.drawLine(QPointF(x_next, dim_y - 12), QPointF(x_next, 0))

                    painter.setPen(tick_pen)
                    ts = 5.0
                    painter.drawLine(QPointF(x_curr - ts, dim_y + ts), QPointF(x_curr + ts, dim_y - ts))
                    painter.drawLine(QPointF(x_next - ts, dim_y + ts), QPointF(x_next + ts, dim_y - ts))

                    label_str = f"{dist_next:.2f} m"
                    tw = fm.horizontalAdvance(label_str) + 16
                    th = fm.height() + 8
                    badge_local_x = (x_curr + x_next) / 2.0
                    badge_local_y = dim_y
                    badge_rect = QRectF(badge_local_x - tw/2.0, badge_local_y - th/2.0, tw, th)

                    bg_badge = QColor("#FFFFFF") if is_light else QColor("#18283A")
                    painter.setBrush(QBrush(bg_badge))
                    painter.setPen(QPen(cota_col, 1.8))
                    painter.drawRoundedRect(badge_rect, 5, 5)

                    painter.setPen(cota_col)
                    painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label_str)

                    sp_tl = ct.map(badge_rect.topLeft())
                    sp_br = ct.map(badge_rect.bottomRight())
                    s_rect = QRectF(min(sp_tl.x(), sp_br.x()), min(sp_tl.y(), sp_br.y()),
                                    abs(sp_br.x() - sp_tl.x()), abs(sp_br.y() - sp_tl.y()))
                    self.temp_dim_hit_boxes.append({
                        "orientation": "X",
                        "selected_idx": s_idx,
                        "neighbor_idx": s_idx + 1,
                        "selected_name": s_name,
                        "neighbor_name": next_g.name,
                        "current_dist": dist_next,
                        "relation": "next",
                        "rect": s_rect
                    })

            else:
                dim_x = -95.0

                # Cota al eje anterior (hacia el sur, menor coordenada Y)
                if s_idx > 0:
                    prev_g = grids_y[s_idx - 1]
                    dist_prev = round(s_coord - prev_g.coordinate, 2)
                    y_prev = (l_m - prev_g.coordinate) * sf
                    y_curr = (l_m - s_coord) * sf

                    painter.setPen(cota_line_pen)
                    painter.drawLine(QPointF(dim_x, y_prev), QPointF(dim_x, y_curr))

                    painter.setPen(witness_pen)
                    painter.drawLine(QPointF(dim_x - 12, y_prev), QPointF(0, y_prev))
                    painter.drawLine(QPointF(dim_x - 12, y_curr), QPointF(0, y_curr))

                    painter.setPen(tick_pen)
                    ts = 5.0
                    painter.drawLine(QPointF(dim_x - ts, y_prev + ts), QPointF(dim_x + ts, y_prev - ts))
                    painter.drawLine(QPointF(dim_x - ts, y_curr + ts), QPointF(dim_x + ts, y_curr - ts))

                    label_str = f"{dist_prev:.2f} m"
                    tw = fm.horizontalAdvance(label_str) + 16
                    th = fm.height() + 8
                    badge_local_x = dim_x
                    badge_local_y = (y_prev + y_curr) / 2.0
                    badge_rect = QRectF(badge_local_x - tw/2.0, badge_local_y - th/2.0, tw, th)

                    bg_badge = QColor("#FFFFFF") if is_light else QColor("#18283A")
                    painter.setBrush(QBrush(bg_badge))
                    painter.setPen(QPen(cota_col, 1.8))
                    painter.drawRoundedRect(badge_rect, 5, 5)

                    painter.setPen(cota_col)
                    painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label_str)

                    sp_tl = ct.map(badge_rect.topLeft())
                    sp_br = ct.map(badge_rect.bottomRight())
                    s_rect = QRectF(min(sp_tl.x(), sp_br.x()), min(sp_tl.y(), sp_br.y()),
                                    abs(sp_br.x() - sp_tl.x()), abs(sp_br.y() - sp_tl.y()))
                    self.temp_dim_hit_boxes.append({
                        "orientation": "Y",
                        "selected_idx": s_idx,
                        "neighbor_idx": s_idx - 1,
                        "selected_name": s_name,
                        "neighbor_name": prev_g.name,
                        "current_dist": dist_prev,
                        "relation": "prev",
                        "rect": s_rect
                    })

                # Cota al eje siguiente (hacia el norte, mayor coordenada Y)
                if s_idx < len(grids_y) - 1:
                    next_g = grids_y[s_idx + 1]
                    dist_next = round(next_g.coordinate - s_coord, 2)
                    y_curr = (l_m - s_coord) * sf
                    y_next = (l_m - next_g.coordinate) * sf

                    painter.setPen(cota_line_pen)
                    painter.drawLine(QPointF(dim_x, y_curr), QPointF(dim_x, y_next))

                    painter.setPen(witness_pen)
                    painter.drawLine(QPointF(dim_x - 12, y_curr), QPointF(0, y_curr))
                    painter.drawLine(QPointF(dim_x - 12, y_next), QPointF(0, y_next))

                    painter.setPen(tick_pen)
                    ts = 5.0
                    painter.drawLine(QPointF(dim_x - ts, y_curr + ts), QPointF(dim_x + ts, y_curr - ts))
                    painter.drawLine(QPointF(dim_x - ts, y_next + ts), QPointF(dim_x + ts, y_next - ts))

                    label_str = f"{dist_next:.2f} m"
                    tw = fm.horizontalAdvance(label_str) + 16
                    th = fm.height() + 8
                    badge_local_x = dim_x
                    badge_local_y = (y_curr + y_next) / 2.0
                    badge_rect = QRectF(badge_local_x - tw/2.0, badge_local_y - th/2.0, tw, th)

                    bg_badge = QColor("#FFFFFF") if is_light else QColor("#18283A")
                    painter.setBrush(QBrush(bg_badge))
                    painter.setPen(QPen(cota_col, 1.8))
                    painter.drawRoundedRect(badge_rect, 5, 5)

                    painter.setPen(cota_col)
                    painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label_str)

                    sp_tl = ct.map(badge_rect.topLeft())
                    sp_br = ct.map(badge_rect.bottomRight())
                    s_rect = QRectF(min(sp_tl.x(), sp_br.x()), min(sp_tl.y(), sp_br.y()),
                                    abs(sp_br.x() - sp_tl.x()), abs(sp_br.y() - sp_tl.y()))
                    self.temp_dim_hit_boxes.append({
                        "orientation": "Y",
                        "selected_idx": s_idx,
                        "neighbor_idx": s_idx + 1,
                        "selected_name": s_name,
                        "neighbor_name": next_g.name,
                        "current_dist": dist_next,
                        "relation": "next",
                        "rect": s_rect
                    })

            painter.restore()


    # ==============================================================

    # ==============================================================
    # BASE DE DATOS Y BÚSQUEDA DE SNAPS MAGNÉTICOS PARA PLANO DWG
    # ==============================================================
    def _rebuild_dwg_snap_cache(self):
        """Construye base de datos espacial indexada (Spatial Hash Grid) de snaps de alta precisión
        sobre el plano DWG/DXF importado. Garantiza respuesta instantánea (<0.02ms) a 60 FPS en planos masivos con >15,000 líneas."""
        if not getattr(self, 'underlay_vectors', None) or getattr(self, 'underlay_type', '') != 'dwg':
            self._dwg_spatial_points = defaultdict(list)
            self._dwg_spatial_segments = defaultdict(list)
            self._dwg_snap_points = []
            self._dwg_snap_cache_dirty = False
            return

        offset = getattr(self, 'underlay_offset', QPointF(0.0, 0.0))
        scale_fac = getattr(self, 'underlay_scale_factor', 1.0)
        wh_cx = self.warehouse.width_x / 2.0 if self.warehouse else 0.0
        wh_cy = self.warehouse.length_y / 2.0 if self.warehouse else 0.0
        cell_size = 5.0
        self._dwg_cell_size = cell_size

        grid_points = defaultdict(list)
        grid_segments = defaultdict(list)
        all_key_points = []
        seen_pts = set()

        def tr(px: float, py: float) -> tuple[float, float]:
            if abs(scale_fac - 1.0) > 1e-4:
                return (wh_cx + (px - wh_cx) * scale_fac + offset.x(),
                        wh_cy + (py - wh_cy) * scale_fac + offset.y())
            return (px + offset.x(), py + offset.y())

        def add_pt(x: float, y: float, priority: int, label: str):
            k = (round(x, 4), round(y, 4))
            if k not in seen_pts:
                seen_pts.add(k)
                all_key_points.append((x, y, priority, label))
                cx = int(math.floor(x / cell_size))
                cy = int(math.floor(y / cell_size))
                grid_points[(cx, cy)].append((x, y, priority, label))

        def add_seg(p1: tuple[float, float], p2: tuple[float, float]):
            min_cx = int(math.floor(min(p1[0], p2[0]) / cell_size))
            max_cx = int(math.floor(max(p1[0], p2[0]) / cell_size))
            min_cy = int(math.floor(min(p1[1], p2[1]) / cell_size))
            max_cy = int(math.floor(max(p1[1], p2[1]) / cell_size))
            cell_count = (max_cx - min_cx + 1) * (max_cy - min_cy + 1)
            if cell_count <= 25:
                for cx in range(min_cx, max_cx + 1):
                    for cy in range(min_cy, max_cy + 1):
                        grid_segments[(cx, cy)].append((p1, p2))
            else:
                dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                steps = max(1, int(dist / (cell_size * 0.75)))
                visited = set()
                for s in range(steps + 1):
                    frac = s / float(steps)
                    sx = p1[0] + frac * (p2[0] - p1[0])
                    sy = p1[1] + frac * (p2[1] - p1[1])
                    c = (int(math.floor(sx / cell_size)), int(math.floor(sy / cell_size)))
                    if c not in visited:
                        visited.add(c)
                        grid_segments[c].append((p1, p2))

        for v in self.underlay_vectors:
            vtype = v[0]
            if vtype == 'line':
                p1 = tr(v[1][0], v[1][1])
                p2 = tr(v[2][0], v[2][1])
                add_pt(p1[0], p1[1], 1, "⌖ DWG: Extremo")
                add_pt(p2[0], p2[1], 1, "⌖ DWG: Extremo")
                mx = (p1[0] + p2[0]) / 2.0
                my = (p1[1] + p2[1]) / 2.0
                add_pt(mx, my, 3, "⌖ DWG: Punto Medio")
                add_seg(p1, p2)

            elif vtype == 'poly':
                pts, closed = v[1], v[2]
                if not pts:
                    continue
                tr_pts = [tr(p[0], p[1]) for p in pts]
                for p in tr_pts:
                    add_pt(p[0], p[1], 1, "⌖ DWG: Vértice")
                n = len(tr_pts)
                num_segs = n if closed else n - 1
                for i in range(num_segs):
                    pa = tr_pts[i]
                    pb = tr_pts[(i + 1) % n]
                    mx = (pa[0] + pb[0]) / 2.0
                    my = (pa[1] + pb[1]) / 2.0
                    add_pt(mx, my, 3, "⌖ DWG: Punto Medio")
                    add_seg(pa, pb)

            elif vtype == 'circle':
                (cx, cy), r = v[1], v[2]
                c_tr = tr(cx, cy)
                r_tr = r * scale_fac
                add_pt(c_tr[0], c_tr[1], 1, "⌖ DWG: Centro")
                add_pt(c_tr[0] + r_tr, c_tr[1], 3, "⌖ DWG: Cuadrante")
                add_pt(c_tr[0] - r_tr, c_tr[1], 3, "⌖ DWG: Cuadrante")
                add_pt(c_tr[0], c_tr[1] + r_tr, 3, "⌖ DWG: Cuadrante")
                add_pt(c_tr[0], c_tr[1] - r_tr, 3, "⌖ DWG: Cuadrante")
                num_c_segs = 16
                for i in range(num_c_segs):
                    a1 = 2 * math.pi * i / num_c_segs
                    a2 = 2 * math.pi * (i + 1) / num_c_segs
                    ca1 = (c_tr[0] + r_tr * math.cos(a1), c_tr[1] + r_tr * math.sin(a1))
                    ca2 = (c_tr[0] + r_tr * math.cos(a2), c_tr[1] + r_tr * math.sin(a2))
                    add_seg(ca1, ca2)

            elif vtype == 'arc':
                (cx, cy), r, sa, ea = v[1], v[2], v[3], v[4]
                c_tr = tr(cx, cy)
                r_tr = r * scale_fac
                add_pt(c_tr[0], c_tr[1], 1, "⌖ DWG: Centro")
                rad_s = math.radians(sa)
                rad_e = math.radians(ea)
                sx = c_tr[0] + r_tr * math.cos(rad_s)
                sy = c_tr[1] - r_tr * math.sin(rad_s)
                ex = c_tr[0] + r_tr * math.cos(rad_e)
                ey = c_tr[1] - r_tr * math.sin(rad_e)
                add_pt(sx, sy, 1, "⌖ DWG: Extremo")
                add_pt(ex, ey, 1, "⌖ DWG: Extremo")
                span = (ea - sa) % 360.0
                if span == 0.0:
                    span = 360.0
                rad_m = math.radians(sa + span / 2.0)
                mx = c_tr[0] + r_tr * math.cos(rad_m)
                my = c_tr[1] - r_tr * math.sin(rad_m)
                add_pt(mx, my, 3, "⌖ DWG: Punto Medio")
                num_a_segs = max(4, int(span / 15.0))
                for i in range(num_a_segs):
                    a1 = math.radians(sa + span * i / num_a_segs)
                    a2 = math.radians(sa + span * (i + 1) / num_a_segs)
                    pa1 = (c_tr[0] + r_tr * math.cos(a1), c_tr[1] - r_tr * math.sin(a1))
                    pa2 = (c_tr[0] + r_tr * math.cos(a2), c_tr[1] - r_tr * math.sin(a2))
                    add_seg(pa1, pa2)

            elif vtype == 'text':
                (tx, ty) = v[1]
                t_tr = tr(tx, ty)
                add_pt(t_tr[0], t_tr[1], 3, "⌖ DWG: Texto")

        self._dwg_spatial_points = grid_points
        self._dwg_spatial_segments = grid_segments
        self._dwg_snap_points = all_key_points
        self._dwg_snap_cache_dirty = False

    def _find_dwg_snap(self, rx: float, ry: float, snap_dist: float) -> tuple[float, float, str] | None:
        """Busca el punto magnético más cercano en el DWG importado con consulta ultra-rápida (Spatial Grid):
        1. Si el cursor está muy próximo a un Extremo, Vértice o Centro, salta magnéticamente a él.
        2. Si el cursor se desplaza sobre o cerca de una LÍNEA, se adhiere directamente sobre la línea (⌖ DWG: Línea).
        3. Si está cerca de un Punto Medio, salta al centro de la línea.
        """
        if not getattr(self, 'underlay_visible', True) or not getattr(self, 'underlay_vectors', None) or getattr(self, 'underlay_type', '') != 'dwg':
            return None

        if getattr(self, '_dwg_snap_cache_dirty', True) or not hasattr(self, '_dwg_spatial_points'):
            self._rebuild_dwg_snap_cache()

        grid_pts = getattr(self, '_dwg_spatial_points', None)
        grid_segs = getattr(self, '_dwg_spatial_segments', None)
        if not grid_pts and not grid_segs:
            return None

        cell_size = getattr(self, '_dwg_cell_size', 5.0)
        c_center_x = int(math.floor(rx / cell_size))
        c_center_y = int(math.floor(ry / cell_size))

        best_pt = None
        best_pt_dist = snap_dist
        best_pt_lbl = ""

        # Radio de celdas a consultar
        cell_radius = 1 if snap_dist <= cell_size else int(math.ceil(snap_dist / cell_size))
        range_cells = range(-cell_radius, cell_radius + 1)

        # 1. Puntos discretos en celdas vecinas
        for dcx in range_cells:
            for dcy in range_cells:
                cell = (c_center_x + dcx, c_center_y + dcy)
                for x, y, priority, lbl in grid_pts.get(cell, []):
                    d = math.hypot(rx - x, ry - y)
                    if d < best_pt_dist:
                        best_pt_dist = d
                        best_pt = (x, y)
                        best_pt_lbl = lbl

        # 2. Segmentos de línea en celdas vecinas (Nearest Line Snap)
        best_seg = None
        best_seg_dist = snap_dist
        seen_segs = set()

        for dcx in range_cells:
            for dcy in range_cells:
                cell = (c_center_x + dcx, c_center_y + dcy)
                for p1, p2 in grid_segs.get(cell, []):
                    seg_key = (round(p1[0], 2), round(p1[1], 2), round(p2[0], 2), round(p2[1], 2))
                    if seg_key in seen_segs:
                        continue
                    seen_segs.add(seg_key)

                    dx = p2[0] - p1[0]
                    dy = p2[1] - p1[1]
                    l2 = dx * dx + dy * dy
                    if l2 < 1e-8:
                        continue
                    t = max(0.0, min(1.0, ((rx - p1[0]) * dx + (ry - p1[1]) * dy) / l2))
                    proj_x = p1[0] + t * dx
                    proj_y = p1[1] + t * dy
                    d = math.hypot(rx - proj_x, ry - proj_y)
                    if d < best_seg_dist:
                        best_seg_dist = d
                        best_seg = (proj_x, proj_y)

        # PRIORIDAD DE SNAP DINÁMICA ESTILO AUTOCAD / REVIT (OSNAP):
        # 1. Si hay un Vértice, Extremo, Centro o Punto Medio cerca, dar máxima prioridad magnética
        if best_pt is not None:
            if best_seg is None or best_pt_dist <= best_seg_dist * 1.8 or best_pt_dist <= snap_dist * 0.75:
                return best_pt[0], best_pt[1], best_pt_lbl

        # 2. Si el cursor está sobre o a lo largo del cuerpo de una línea (Nearest):
        if best_seg is not None:
            return best_seg[0], best_seg[1], "⌖ DWG: Línea"

        # 3. Cualquier punto residual dentro del radio de captura:
        if best_pt is not None:
            return best_pt[0], best_pt[1], best_pt_lbl

        return None

    def _find_firme_snap(self, rx: float, ry: float, snap_dist: float) -> tuple[float, float, str] | None:
        """Busca el punto magnético más cercano en los firmes existentes o bocetos del proyecto."""
        if not self.warehouse:
            return None

        firmes_list = self.warehouse.get_firmes() if hasattr(self.warehouse, 'get_firmes') else []
        if not firmes_list:
            pts_default = getattr(self.warehouse, 'custom_floor_points', [])
            if not pts_default:
                pts_default = self.warehouse.get_interior_wall_contour()
                if not pts_default:
                    w_m = float(self.warehouse.width_x)
                    l_m = float(self.warehouse.length_y)
                    pts_default = [[0.0, 0.0], [w_m, 0.0], [w_m, l_m], [0.0, l_m]]
            firmes_list = [{"id": "firme_1", "name": "Firme 1", "points": pts_default}]

        active_id = getattr(self, "active_firme_id", None)
        best_pt = None
        best_dist = snap_dist
        best_lbl = ""

        best_seg = None
        best_seg_dist = snap_dist
        best_seg_lbl = ""

        for f in firmes_list:
            # Si estamos editando el mismo firme, omitir sus propios puntos previos
            if getattr(self, 'is_firme_sketch_active', False) and f.get("id") == active_id:
                continue

            f_name = f.get("name", "Firme")
            f_pts = f.get("points", [])
            n = len(f_pts)
            if n < 2:
                continue

            for i in range(n):
                p1 = f_pts[i]
                p2 = f_pts[(i + 1) % n]
                x1, y1 = float(p1[0]), float(p1[1])
                x2, y2 = float(p2[0]), float(p2[1])

                # 1. Vértice
                d1 = math.hypot(rx - x1, ry - y1)
                if d1 < best_dist:
                    best_dist = d1
                    best_pt = (x1, y1)
                    best_lbl = f"⌖ Vértice {f_name}"

                # 2. Punto Medio
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                dm = math.hypot(rx - mx, ry - my)
                if dm < best_dist:
                    best_dist = dm
                    best_pt = (mx, my)
                    best_lbl = f"⌖ Punto Medio {f_name}"

                # 3. Arista / Borde continuo
                dx = x2 - x1
                dy = y2 - y1
                l2 = dx * dx + dy * dy
                if l2 > 1e-6:
                    t = max(0.0, min(1.0, ((rx - x1) * dx + (ry - y1) * dy) / l2))
                    proj_x = x1 + t * dx
                    proj_y = y1 + t * dy
                    ds = math.hypot(rx - proj_x, ry - proj_y)
                    if ds < best_seg_dist:
                        best_seg_dist = ds
                        best_seg = (proj_x, proj_y)
                        best_seg_lbl = f"⌖ Borde {f_name}"

        # Snaps a vértices de boceto activo si hay trazos previos
        if getattr(self, 'firme_traced_points', None):
            cur_trace = self.firme_traced_points
            for idx, pt in enumerate(cur_trace):
                d_tr = math.hypot(rx - pt[0], ry - pt[1])
                if d_tr < best_dist:
                    best_dist = d_tr
                    best_pt = (pt[0], pt[1])
                    best_lbl = f"⌖ Vértice Boceto {idx + 1}"

        if best_pt is not None and (best_seg is None or best_dist <= best_seg_dist * 1.5):
            return best_pt[0], best_pt[1], best_lbl
        elif best_seg is not None:
            return best_seg[0], best_seg[1], best_seg_lbl

        return None

    # ==============================================================
    # SNAPS ESTILO AUTODESK AUTOCAD (OSNAP) Y RESTRICCIÓN ORTOGONAL (ORTHO)
    # ==============================================================
    def _calc_constrained_trace_point(self, raw_world_pt: QPointF) -> tuple[float, float, str]:
        """Calcula coordenadas de trazado con snaps estilo Autodesk AutoCAD (OSNAP):
        - Intersección (✕): Cruces exactos de ejes estructurales (Grid X con Grid Y) y cruces de líneas.
        - Punto Final / Extremo (□): Vértices del perímetro, esquinas y punto inicial de cierre.
        - Punto Medio (△): Centros de crujías entre ejes estructurales y centros de tramos.
        - Perpendicular (⟂): Proyección ortogonal a 90° hacia ejes o líneas.
        - Cercano (⧗): Puntos continuos sobre líneas de ejes o aristas.

        REGLA ESTRICTA DE MODELADO DE LA NAVE:
        - Para la nave (target == 'nave'), el trazado es ESTRICTAMENTE ORTOGONAL (ORTHO a 90°).
          Bajo ninguna circunstancia se permiten líneas diagonales ni saltos oblicuos a otros objetos.
        - Para firmes (target == 'firme'), se permite boceto libre angular sobre DWG con snaps completos.
        """
        rx = float(raw_world_pt.x())
        ry = float(raw_world_pt.y())
        target = getattr(self, 'tracing_target', 'nave')
        screen_aperture = 28.0  # 28 píxeles de radio magnético cómodo en pantalla
        snap_dist = max(0.25, screen_aperture / max(0.001, self.scale_factor))

        gx_map = []
        gy_map = []
        if self.warehouse:
            grids = self.warehouse.calculate_grids()
            l_m = float(self.warehouse.length_y)
            for gx in grids.get("Grids_X", []):
                gx_map.append((float(gx.coordinate), str(gx.name)))
            for gy in grids.get("Grids_Y", []):
                # En coordenadas de pantalla/viewport, Y crece hacia abajo: world_y = l_m - gy.coordinate
                gy_map.append((l_m - float(gy.coordinate), str(gy.name)))

        # Puntos Medios (△ Midpoint) entre ejes adyacentes
        gx_mids = []
        for i in range(len(gx_map) - 1):
            mx = (gx_map[i][0] + gx_map[i+1][0]) / 2.0
            lbl = f"Punto Medio Eje {gx_map[i][1]}-{gx_map[i+1][1]}"
            gx_mids.append((mx, lbl))

        gy_mids = []
        for i in range(len(gy_map) - 1):
            my = (gy_map[i][0] + gy_map[i+1][0]) / 2.0
            lbl = f"Punto Medio Eje {gy_map[i][1]}-{gy_map[i+1][1]}"
            gy_mids.append((my, lbl))

        cur_pts = self.firme_traced_points if target == 'firme' else self.traced_points

        # Snaps magnéticos de dibujo DWG o firmes existentes
        dwg_snap = self._find_dwg_snap(rx, ry, snap_dist)
        firme_snap = self._find_firme_snap(rx, ry, snap_dist)

        # ==============================================================
        # SECCIÓN A: MODELADO DE LA NAVE (ESTRICTAMENTE ORTOGONAL - ORTHO)
        # ==============================================================
        if target == 'nave':
            # CASO 1: Primer vértice de la nave (o primer clic de rectángulo)
            if not cur_pts or (self.tracing_mode == 'rectangle' and self.rect_start_pt is None):
                # 1. Prioridad Máxima: Cruce de Eje Estructural (AutoCAD Intersection ✕)
                best_inter = None
                best_inter_d = snap_dist
                for gx_val, gx_name in gx_map:
                    for gy_val, gy_name in gy_map:
                        d = math.hypot(rx - gx_val, ry - gy_val)
                        if d < best_inter_d:
                            best_inter_d = d
                            best_inter = (gx_val, gy_val, f"✕ Cruce de Eje {gx_name} y Eje {gy_name}")

                if best_inter is not None:
                    return best_inter[0], best_inter[1], best_inter[2]

                # 2. Puntos Medios entre Ejes (AutoCAD Midpoint △)
                for mx_val, mx_lbl in gx_mids:
                    for gy_val, gy_name in gy_map:
                        d = math.hypot(rx - mx_val, ry - gy_val)
                        if d < snap_dist:
                            return mx_val, gy_val, f"△ {mx_lbl} con Eje {gy_name}"

                for gx_val, gx_name in gx_map:
                    for my_val, my_lbl in gy_mids:
                        d = math.hypot(rx - gx_val, ry - my_val)
                        if d < snap_dist:
                            return gx_val, my_val, f"△ {my_lbl} con Eje {gx_name}"

                # 3. Sobre un Eje Estructural (AutoCAD Nearest ⧗)
                best_gx = None
                for gx_val, gx_name in gx_map:
                    if abs(rx - gx_val) < snap_dist:
                        best_gx = (gx_val, gx_name)
                        break

                best_gy = None
                for gy_val, gy_name in gy_map:
                    if abs(ry - gy_val) < snap_dist:
                        best_gy = (gy_val, gy_name)
                        break

                if best_gx and best_gy:
                    return best_gx[0], best_gy[0], f"✕ Cruce de Eje {best_gx[1]} y Eje {best_gy[1]}"
                elif best_gx:
                    return best_gx[0], round(ry * 2.0) / 2.0, f"⧗ Sobre Eje {best_gx[1]}"
                elif best_gy:
                    return round(rx * 2.0) / 2.0, best_gy[0], f"⧗ Sobre Eje {best_gy[1]}"

                # 4. Snap a entidades DWG (solo si no hubo eje cercano)
                if dwg_snap:
                    return dwg_snap[0], dwg_snap[1], dwg_snap[2]

                return round(rx * 2.0) / 2.0, round(ry * 2.0) / 2.0, ""

            # CASO 2: Modo Rectángulo de la Nave - Esquina Opuesta
            if self.tracing_mode == 'rectangle' and self.rect_start_pt is not None:
                # La esquina opuesta debe encajar preferentemente en cruces de eje
                best_inter = None
                best_inter_d = snap_dist
                for gx_val, gx_name in gx_map:
                    for gy_val, gy_name in gy_map:
                        d = math.hypot(rx - gx_val, ry - gy_val)
                        if d < best_inter_d:
                            best_inter_d = d
                            best_inter = (gx_val, gy_val, f"✕ Cruce de Eje {gx_name} y Eje {gy_name}")

                if best_inter is not None:
                    return best_inter[0], best_inter[1], best_inter[2]

                best_x = round(rx * 2.0) / 2.0
                best_y = round(ry * 2.0) / 2.0
                lbl_x = None
                lbl_y = None
                for gx_val, gx_name in gx_map:
                    if abs(rx - gx_val) < snap_dist:
                        best_x = gx_val
                        lbl_x = f"Eje {gx_name}"
                        break
                for gy_val, gy_name in gy_map:
                    if abs(ry - gy_val) < snap_dist:
                        best_y = gy_val
                        lbl_y = f"Eje {gy_name}"
                        break

                if lbl_x and lbl_y:
                    return best_x, best_y, f"✕ Cruce de {lbl_x} y {lbl_y}"
                elif lbl_x or lbl_y:
                    return best_x, best_y, f"⧗ Sobre {lbl_x or lbl_y}"
                return best_x, best_y, ""

            # CASO 3: Modo Polilínea de la Nave (BLOQUEO ORTOGONAL ESTRICTO - ORTHO A 90°)
            p0 = cur_pts[-1]
            x0, y0 = float(p0[0]), float(p0[1])
            dx = rx - x0
            dy = ry - y0

            p_start = cur_pts[0] if len(cur_pts) >= 3 else None

            # 3.1 Snap de Cierre al Punto Inicial (AutoCAD Endpoint □)
            if p_start:
                d_to_start = math.hypot(rx - p_start[0], ry - p_start[1])
                if d_to_start < max(2.5, snap_dist * 1.5):
                    # Si el tramo de cierre es ortogonal a 90° con el inicio
                    if abs(p_start[0] - x0) < snap_dist or abs(p_start[1] - y0) < snap_dist:
                        return p_start[0], p_start[1], "□ Punto Final: Cerrar Nave"

            # 3.2 Determinar eje ortogonal según la dirección dominante del mouse
            if abs(dx) >= abs(dy):
                # ---------------------------------------------------------
                # TRAMO HORIZONTAL PURO: Y queda rígidamente fijado en y0
                # ---------------------------------------------------------
                target_y = y0
                target_x = round(rx * 2.0) / 2.0
                label = "↔ Horizontal (ORTHO)"

                # Identificar sobre qué Eje Y estamos apoyados
                cur_gy_name = None
                for gy_val, gy_name in gy_map:
                    if abs(y0 - gy_val) < 0.15:
                        cur_gy_name = gy_name
                        break

                candidates = []

                # A. Snap de cierre / perpendicular con el punto inicial (alineación en X)
                if p_start:
                    d_x = abs(rx - p_start[0])
                    if d_x < snap_dist:
                        candidates.append((d_x, p_start[0], "⟂ Perpendicular: Alineado con Punto Inicial", 1))

                # B. Cruce de Eje: Intersección con Ejes X a lo largo de target_y (AutoCAD Intersection ✕)
                for gx_val, gx_name in gx_map:
                    d_x = abs(rx - gx_val)
                    if d_x < snap_dist:
                        lbl = f"✕ Cruce de Eje {gx_name} y Eje {cur_gy_name}" if cur_gy_name else f"✕ Intersección con Eje {gx_name}"
                        candidates.append((d_x, gx_val, lbl, 0))

                # C. Puntos Medios entre Ejes X (AutoCAD Midpoint △)
                for mx_val, mx_lbl in gx_mids:
                    d_x = abs(rx - mx_val)
                    if d_x < snap_dist:
                        candidates.append((d_x, mx_val, f"△ {mx_lbl}", 2))

                # D. Snap a línea DWG proyectada ortogonalmente
                if dwg_snap:
                    d_x = abs(rx - dwg_snap[0])
                    if d_x < snap_dist:
                        candidates.append((d_x, dwg_snap[0], f"⟂ DWG: {dwg_snap[2]}", 3))

                if candidates:
                    candidates.sort(key=lambda c: (c[0], c[3]))
                    target_x = candidates[0][1]
                    label = candidates[0][2]

                return target_x, target_y, label

            else:
                # ---------------------------------------------------------
                # TRAMO VERTICAL PURO: X queda rígidamente fijado en x0
                # ---------------------------------------------------------
                target_x = x0
                target_y = round(ry * 2.0) / 2.0
                label = "↕ Vertical (ORTHO)"

                # Identificar sobre qué Eje X estamos apoyados
                cur_gx_name = None
                for gx_val, gx_name in gx_map:
                    if abs(x0 - gx_val) < 0.15:
                        cur_gx_name = gx_name
                        break

                candidates = []

                # A. Snap de cierre / perpendicular con el punto inicial (alineación en Y)
                if p_start:
                    d_y = abs(ry - p_start[1])
                    if d_y < snap_dist:
                        candidates.append((d_y, p_start[1], "⟂ Perpendicular: Alineado con Punto Inicial", 1))

                # B. Cruce de Eje: Intersección con Ejes Y a lo largo de target_x (AutoCAD Intersection ✕)
                for gy_val, gy_name in gy_map:
                    d_y = abs(ry - gy_val)
                    if d_y < snap_dist:
                        lbl = f"✕ Cruce de Eje {cur_gx_name} y Eje {gy_name}" if cur_gx_name else f"✕ Intersección con Eje {gy_name}"
                        candidates.append((d_y, gy_val, lbl, 0))

                # C. Puntos Medios entre Ejes Y (AutoCAD Midpoint △)
                for my_val, my_lbl in gy_mids:
                    d_y = abs(ry - my_val)
                    if d_y < snap_dist:
                        candidates.append((d_y, my_val, f"△ {my_lbl}", 2))

                # D. Snap a línea DWG proyectada ortogonalmente
                if dwg_snap:
                    d_y = abs(ry - dwg_snap[1])
                    if d_y < snap_dist:
                        candidates.append((d_y, dwg_snap[1], f"⟂ DWG: {dwg_snap[2]}", 3))

                if candidates:
                    candidates.sort(key=lambda c: (c[0], c[3]))
                    target_y = candidates[0][1]
                    label = candidates[0][2]

                return target_x, target_y, label

        # ==============================================================
        # SECCIÓN B: BOCETO DE FIRMES (TRAZO LIBRE Y CALCADO CON SNAPS)
        # ==============================================================
        # Prioridad absoluta a Snaps del plano DWG importado o firmes para calcar
        geom_snap = None
        if dwg_snap and firme_snap:
            d_dwg = math.hypot(rx - dwg_snap[0], ry - dwg_snap[1])
            d_fir = math.hypot(rx - firme_snap[0], ry - firme_snap[1])
            geom_snap = dwg_snap if d_dwg <= d_fir else firme_snap
        else:
            geom_snap = dwg_snap or firme_snap

        # Si el cursor está muy cerca del punto inicial para cerrar (<= 2.5m)
        p_start_firme = cur_pts[0] if (cur_pts and len(cur_pts) >= 3) else None
        if p_start_firme and math.hypot(rx - p_start_firme[0], ry - p_start_firme[1]) < max(2.5, snap_dist * 1.5):
            return p_start_firme[0], p_start_firme[1], "□ Punto Final: Cerrar Firme"

        if geom_snap:
            return geom_snap[0], geom_snap[1], geom_snap[2]

        # Comprobar si coincide con Cruce de Eje Estructural
        for gx_val, gx_name in gx_map:
            for gy_val, gy_name in gy_map:
                if math.hypot(rx - gx_val, ry - gy_val) < snap_dist:
                    return gx_val, gy_val, f"✕ Cruce de Eje {gx_name} y Eje {gy_name}"

        # Coordenada libre redondeada al centímetro (0.05m)
        best_x = round(rx * 20.0) / 20.0
        best_y = round(ry * 20.0) / 20.0
        lbl_x = None
        lbl_y = None
        for gx_val, gx_name in gx_map:
            if abs(rx - gx_val) < snap_dist:
                best_x = gx_val
                lbl_x = f"Eje {gx_name}"
                break
        for gy_val, gy_name in gy_map:
            if abs(ry - gy_val) < snap_dist:
                best_y = gy_val
                lbl_y = f"Eje {gy_name}"
                break

        if lbl_x and lbl_y:
            return best_x, best_y, f"✕ Cruce de {lbl_x} y {lbl_y}"
        elif lbl_x or lbl_y:
            return best_x, best_y, f"⧗ Sobre {lbl_x or lbl_y}"
        return best_x, best_y, "✏️ Trazo Libre"

    def _draw_snap_marker(self, painter: QPainter, px: float, py: float, label: str, is_light: bool):
        """Dibuja marcador visual magnético de Snap estilo Autodesk AutoCAD (OSNAP) con glifos geométricos precisos"""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        lbl_low = label.lower()
        # Colores temáticos fieles a AutoCAD OSNAP
        if "cruce" in lbl_low or "intersección" in lbl_low or "interseccion" in lbl_low:
            snap_col = QColor("#059669") if is_light else QColor("#00FF66")  # Verde Intersección AutoCAD
        elif "punto medio" in lbl_low or "midpoint" in lbl_low:
            snap_col = QColor("#0284C7") if is_light else QColor("#38BDF8")  # Celeste Punto Medio
        elif "perpendicular" in lbl_low:
            snap_col = QColor("#7C3AED") if is_light else QColor("#A78BFA")  # Violeta Perpendicular
        elif "cerrar" in lbl_low or "punto final" in lbl_low or "extremo" in lbl_low:
            snap_col = QColor("#10B981") if is_light else QColor("#34D399")  # Verde Esmeralda Punto Final
        elif "dwg" in lbl_low:
            snap_col = QColor("#0284C7") if is_light else QColor("#38BDF8")
        else:
            snap_col = QColor("#D97706") if is_light else QColor("#FBBF24")  # Ámbar Cercano / Sobre Eje

        pen = QPen(snap_col, 2.2)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        s = 7.0  # Tamaño del glifo estilo AutoCAD
        # 1. Glifos estándar estilo Autodesk AutoCAD OSNAP
        if "punto medio" in lbl_low or "midpoint" in lbl_low:
            # Triángulo de Punto Medio (AutoCAD Midpoint △)
            tri = QPolygonF([
                QPointF(px, py - s * 1.15),
                QPointF(px - s, py + s * 0.7),
                QPointF(px + s, py + s * 0.7)
            ])
            painter.drawPolygon(tri)
        elif "cruce" in lbl_low or "intersección" in lbl_low or "interseccion" in lbl_low:
            # Cruz diagonal de Intersección (AutoCAD Intersection ✕)
            painter.drawLine(QPointF(px - s, py - s), QPointF(px + s, py + s))
            painter.drawLine(QPointF(px - s, py + s), QPointF(px + s, py - s))
        elif "perpendicular" in lbl_low:
            # Símbolo Perpendicular de AutoCAD (⟂)
            painter.drawLine(QPointF(px - s, py + s), QPointF(px + s, py + s))
            painter.drawLine(QPointF(px - s/2, py + s), QPointF(px - s/2, py - s))
            # Ángulo recto
            painter.drawLine(QPointF(px - s/2, py + s/2), QPointF(px, py + s/2))
            painter.drawLine(QPointF(px, py + s/2), QPointF(px, py + s))
        elif "centro" in lbl_low:
            # Círculo con cruz de Centro (AutoCAD Center ⨁)
            painter.drawEllipse(QPointF(px, py), s + 1, s + 1)
            painter.drawLine(QPointF(px - s - 2, py), QPointF(px + s + 2, py))
            painter.drawLine(QPointF(px, py - s - 2), QPointF(px, py + s + 2))
        elif "cuadrante" in lbl_low:
            # Diamante de Cuadrante (AutoCAD Quadrant ◇)
            diamond = QPolygonF([
                QPointF(px, py - s - 1),
                QPointF(px + s + 1, py),
                QPointF(px, py + s + 1),
                QPointF(px - s - 1, py)
            ])
            painter.drawPolygon(diamond)
        elif "cercano" in lbl_low or "borde" in lbl_low or "línea" in lbl_low or "linea" in lbl_low or "sobre eje" in lbl_low:
            # Reloj de arena de Cercano (AutoCAD Nearest ⧗)
            hg = QPolygonF([
                QPointF(px - s, py - s),
                QPointF(px + s, py - s),
                QPointF(px - s, py + s),
                QPointF(px + s, py + s)
            ])
            painter.drawPolygon(hg)
        else:
            # Cuadrado de Punto Final / Extremo (AutoCAD Endpoint □)
            painter.drawRect(QRectF(px - s, py - s, s * 2, s * 2))

        painter.restore()

        # RENDERIZADO DE TRAZADO INTERACTIVO DE NAVE
    # ==============================================================
    def _draw_tracing_layer(self, painter: QPainter):
        """Dibuja el trazado interactivo del perímetro de la nave"""
        if getattr(self, 'tracing_target', 'nave') == 'firme' and getattr(self, 'is_firme_sketch_active', False):
            return
        # Si la nave ya fue modelada y el usuario NO está dentro del editor de nave, se ocultan el hatch y cotas del sketch
        is_modeled = bool(self.warehouse and getattr(self.warehouse, 'is_modeled', False))
        is_editor = getattr(self, 'is_nave_editor_active', False)
        if is_modeled and not is_editor:
            return

        pts = list(getattr(self, 'traced_points', []))
        mode = getattr(self, 'tracing_mode', None)
        cursor_w = getattr(self, 'tracing_cursor_world', None)
        is_closed = getattr(self, 'is_trace_closed', False)
        scale = self.scale_factor

        if not pts and not mode:
            return

        is_light = getattr(self, 'is_light', True)
        orange_col = QColor("#E65A28")
        orange_pen = QPen(orange_col, 2.5)
        orange_dash = QPen(orange_col, 2.0, Qt.PenStyle.DashLine)

        # 1. Dibujar preview de rectángulo si está en modo rectángulo
        if mode == 'rectangle' and getattr(self, 'rect_start_pt', None) is not None and cursor_w is not None:
            p1 = self.rect_start_pt
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            p2 = QPointF(cx_m, cy_m)
            x1, x2 = min(p1.x(), p2.x()) * scale, max(p1.x(), p2.x()) * scale
            y1, y2 = min(p1.y(), p2.y()) * scale, max(p1.y(), p2.y()) * scale
            rw = max(1.0, x2 - x1)
            rh = max(1.0, y2 - y1)

            painter.setPen(orange_dash)
            painter.setBrush(QBrush(QColor(230, 90, 40, 45)))
            painter.drawRect(QRectF(x1, y1, rw, rh))

            dim_w = abs(p2.x() - p1.x())
            dim_h = abs(p2.y() - p1.y())
            self._draw_trace_label(painter, (x1 + x2)/2, y1 - 12, f"{dim_w:.2f} m", is_light)
            self._draw_trace_label(painter, x2 + 25, (y1 + y2)/2, f"{dim_h:.2f} m", is_light)

            # Insignia central en tiempo real con el área
            area_m2 = dim_w * dim_h
            if dim_w >= 2.0 and dim_h >= 2.0:
                self._draw_trace_badge(painter, (x1 + x2)/2, (y1 + y2)/2, f"Área: {area_m2:,.1f} m²\n{dim_w:.2f} m × {dim_h:.2f} m", is_light)

            # Vértices de esquinas del rectángulo
            painter.setPen(QPen(orange_col, 2.0))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(p1.x() * scale, p1.y() * scale), 5.0, 5.0)
            painter.drawEllipse(QPointF(p2.x() * scale, p2.y() * scale), 5.0, 5.0)

            if snap_lbl:
                self._draw_snap_marker(painter, p2.x() * scale, p2.y() * scale, snap_lbl, is_light)

        # 1.b Preview de Círculo o Polígono en modo By Sketch
        if mode in ('circle', 'polygon') and getattr(self, 'rect_start_pt', None) is not None and cursor_w is not None:
            p_c = self.rect_start_pt
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            radius_m = max(0.5, math.hypot(cx_m - p_c.x(), cy_m - p_c.y()))
            num_sides = 32 if mode == 'circle' else 6
            base_angle = math.atan2(cy_m - p_c.y(), cx_m - p_c.x())
            preview_poly = []
            for i in range(num_sides):
                ang = base_angle + (2 * math.pi * i / num_sides)
                px = (p_c.x() + radius_m * math.cos(ang)) * scale
                py = (p_c.y() + radius_m * math.sin(ang)) * scale
                preview_poly.append(QPointF(px, py))
            painter.setPen(magenta_dash)
            painter.setBrush(QBrush(QColor(217, 70, 239, 45)))
            painter.drawPolygon(QPolygonF(preview_poly))
            painter.setPen(QPen(magenta_col, 2.0))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(p_c.x() * scale, p_c.y() * scale), 5.0, 5.0)
            self._draw_trace_label(painter, p_c.x() * scale, (p_c.y() - radius_m) * scale - 12, f"R = {radius_m:.2f} m", is_light, color="#D946EF")
            if snap_lbl:
                self._draw_snap_marker(painter, cx_m * scale, cy_m * scale, snap_lbl, is_light)

        # 1.1 Primer clic de rectángulo (hover antes de fijar primera esquina)
        elif mode == 'rectangle' and getattr(self, 'rect_start_pt', None) is None and cursor_w is not None:
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            curr_px = QPointF(cx_m * scale, cy_m * scale)
            if snap_lbl:
                self._draw_snap_marker(painter, curr_px.x(), curr_px.y(), snap_lbl, is_light)

        # 2. Dibujar polígono / líneas existentes
        if len(pts) >= 1:
            poly_pts = [QPointF(p[0] * scale, p[1] * scale) for p in pts]

            if is_closed and len(poly_pts) >= 3:
                painter.setPen(orange_pen)
                fill_alpha = 40 if not getattr(self.warehouse, 'is_modeled', False) else 18
                painter.setBrush(QBrush(QColor(230, 90, 40, fill_alpha)))
                qpoly = QPolygonF(poly_pts)
                painter.drawPolygon(qpoly)

                # Centroide para mostrar área
                xs = [p.x() for p in poly_pts]
                ys = [p.y() for p in poly_pts]
                cx = sum(xs) / len(xs)
                cy = sum(ys) / len(ys)
                w_m, l_m = self._calc_traced_dims()
                n = len(pts)
                poly_area = 0.5 * abs(sum(pts[i][0] * pts[(i+1)%n][1] - pts[(i+1)%n][0] * pts[i][1] for i in range(n)))
                if getattr(self, 'is_nave_editor_active', False) or not getattr(self.warehouse, 'is_modeled', False):
                    self._draw_trace_badge(painter, cx, cy, f"Perímetro Trazado\n{w_m:.2f} m × {l_m:.2f} m ({poly_area:,.1f} m²)", is_light)
            else:
                painter.setPen(orange_pen)
                for i in range(len(poly_pts) - 1):
                    painter.drawLine(poly_pts[i], poly_pts[i+1])

            # Dimensiones de cada segmento
            segment_limit = len(poly_pts) if is_closed else len(poly_pts) - 1
            for i in range(segment_limit):
                p_a = pts[i]
                p_b = pts[(i+1) % len(pts)]
                dist = math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1])
                mid_x = (p_a[0] + p_b[0]) / 2.0 * scale
                mid_y = (p_a[1] + p_b[1]) / 2.0 * scale
                self._draw_trace_label(painter, mid_x, mid_y, f"{dist:.2f} m", is_light)

            # Vértices con círculos
            for i, pt in enumerate(poly_pts):
                painter.setPen(QPen(orange_col, 2.0))
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(pt, 5.0, 5.0)

            # 3. Rubber-band line estrictamente ORTHO hacia el cursor
            if mode == 'polyline' and cursor_w and not is_closed:
                last_pt = poly_pts[-1]
                cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
                curr_px = QPointF(cx_m * scale, cy_m * scale)
                painter.setPen(orange_dash)
                painter.drawLine(last_pt, curr_px)

                last_world = pts[-1]
                live_dist = math.hypot(cx_m - last_world[0], cy_m - last_world[1])
                mid_live = (last_pt + curr_px) / 2.0
                self._draw_trace_label(painter, mid_live.x(), mid_live.y(), f"{live_dist:.2f} m", is_light)

                # Marcador magnético de snap en el cursor restringido
                if snap_lbl:
                    self._draw_snap_marker(painter, curr_px.x(), curr_px.y(), snap_lbl, is_light)

                if len(pts) >= 3:
                    first_world = pts[0]
                    first_px = poly_pts[0]
                    dist_to_first = math.hypot(cx_m - first_world[0], cy_m - first_world[1])
                    if dist_to_first < 3.0:
                        painter.setPen(QPen(QColor("#22C55E"), 2.5))
                        painter.setBrush(QBrush(QColor(34, 197, 94, 60)))
                        painter.drawEllipse(first_px, 12.0, 12.0)
                        self._draw_trace_label(painter, first_px.x(), first_px.y() - 20, "Clic para cerrar polígono", is_light, color="#22C55E")
        elif mode == 'polyline' and not pts and cursor_w:
            # Snaps para el primer punto antes de hacer clic
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            curr_px = QPointF(cx_m * scale, cy_m * scale)
            if snap_lbl:
                self._draw_snap_marker(painter, curr_px.x(), curr_px.y(), snap_lbl, is_light)

    def _draw_firme_tracing_layer(self, painter: QPainter):
        """Dibuja el boceto manual de Firme (By Sketch) en color magenta estilo Revit"""
        if not getattr(self, 'is_firme_sketch_active', False) and not (
            self.warehouse and getattr(self.warehouse, 'floor_mode', 'auto') == 'sketch' and getattr(self, 'is_nave_editor_active', False)
        ):
            return

        pts = list(getattr(self, 'firme_traced_points', []))
        mode = getattr(self, 'tracing_mode', None) if getattr(self, 'tracing_target', 'nave') == 'firme' else None
        cursor_w = getattr(self, 'tracing_cursor_world', None)
        is_closed = getattr(self, 'firme_is_trace_closed', False)
        scale = self.scale_factor

        if not pts and not mode:
            return

        is_light = getattr(self, 'is_light', True)
        magenta_col = QColor("#D946EF")
        magenta_pen = QPen(magenta_col, 2.5)
        magenta_dash = QPen(magenta_col, 2.0, Qt.PenStyle.DashLine)

        # 0. Snaps antes del primer clic (en polyline, rectangle, circle, polygon)
        if cursor_w and not is_closed and (not pts or (mode in ('rectangle', 'circle', 'polygon') and getattr(self, 'rect_start_pt', None) is None)):
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            curr_px = QPointF(cx_m * scale, cy_m * scale)
            painter.setPen(QPen(magenta_col, 2.0))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(curr_px, 5.0, 5.0)
            if snap_lbl:
                self._draw_snap_marker(painter, curr_px.x(), curr_px.y(), snap_lbl, is_light)

        # 1. Preview de rectángulo si está en modo rectángulo
        if mode == 'rectangle' and getattr(self, 'rect_start_pt', None) is not None and cursor_w is not None:
            p1 = self.rect_start_pt
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            p2 = QPointF(cx_m, cy_m)
            x1, x2 = min(p1.x(), p2.x()) * scale, max(p1.x(), p2.x()) * scale
            y1, y2 = min(p1.y(), p2.y()) * scale, max(p1.y(), p2.y()) * scale
            rw = max(1.0, x2 - x1)
            rh = max(1.0, y2 - y1)

            painter.setPen(magenta_dash)
            painter.setBrush(QBrush(QColor(217, 70, 239, 45)))
            painter.drawRect(QRectF(x1, y1, rw, rh))

            dim_w = abs(p2.x() - p1.x())
            dim_h = abs(p2.y() - p1.y())
            self._draw_trace_label(painter, (x1 + x2)/2, y1 - 12, f"{dim_w:.2f} m", is_light, color="#D946EF")
            self._draw_trace_label(painter, x2 + 25, (y1 + y2)/2, f"{dim_h:.2f} m", is_light, color="#D946EF")

            # Insignia central en tiempo real con el área
            area_m2 = dim_w * dim_h
            if dim_w >= 2.0 and dim_h >= 2.0:
                self._draw_trace_badge(painter, (x1 + x2)/2, (y1 + y2)/2, f"Área: {area_m2:,.1f} m²\n{dim_w:.2f} m × {dim_h:.2f} m", is_light)

            # Vértices de esquinas
            painter.setPen(QPen(magenta_col, 2.0))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(p1.x() * scale, p1.y() * scale), 5.0, 5.0)
            painter.drawEllipse(QPointF(p2.x() * scale, p2.y() * scale), 5.0, 5.0)

            if snap_lbl:
                self._draw_snap_marker(painter, p2.x() * scale, p2.y() * scale, snap_lbl, is_light)

        # 2. Polígono o segmentos existentes
        if len(pts) >= 1:
            poly_pts = [QPointF(p[0] * scale, p[1] * scale) for p in pts]

            if is_closed and len(poly_pts) >= 3:
                painter.setPen(magenta_pen)
                painter.setBrush(QBrush(QColor(217, 70, 239, 35)))
                qpoly = QPolygonF(poly_pts)
                painter.drawPolygon(qpoly)

                # Centroide para mostrar badge
                xs = [p.x() for p in poly_pts]
                ys = [p.y() for p in poly_pts]
                cx = sum(xs) / len(xs)
                cy = sum(ys) / len(ys)
                area, perim = self._calc_firme_metrics(pts)
                self._draw_trace_badge(painter, cx, cy, f"Boceto Firme (By Sketch)\nÁrea: {area:,.1f} m² | Perímetro: {perim:,.1f} m", is_light)
            else:
                painter.setPen(magenta_pen)
                for i in range(len(poly_pts) - 1):
                    painter.drawLine(poly_pts[i], poly_pts[i+1])

            # Dimensiones de cada segmento
            segment_limit = len(poly_pts) if is_closed else len(poly_pts) - 1
            for i in range(segment_limit):
                p_a = pts[i]
                p_b = pts[(i+1) % len(pts)]
                dist = math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1])
                mid_x = (p_a[0] + p_b[0]) / 2.0 * scale
                mid_y = (p_a[1] + p_b[1]) / 2.0 * scale
                self._draw_trace_label(painter, mid_x, mid_y, f"{dist:.2f} m", is_light, color="#D946EF")

            # Vértices con círculos
            for i, pt in enumerate(poly_pts):
                painter.setPen(QPen(magenta_col, 2.0))
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(pt, 5.0, 5.0)

        # 3. Línea elástica (rubberband) en polyline
        if mode == 'polyline' and len(pts) >= 1 and cursor_w:
            last_p = pts[-1]
            last_px = QPointF(last_p[0] * scale, last_p[1] * scale)
            cx_m, cy_m, snap_lbl = self._calc_constrained_trace_point(cursor_w)
            curr_px = QPointF(cx_m * scale, cy_m * scale)

            painter.setPen(magenta_dash)
            painter.drawLine(last_px, curr_px)

            dist_curr = math.hypot(cx_m - last_p[0], cy_m - last_p[1])
            mid_curr_x = (last_px.x() + curr_px.x()) / 2.0
            mid_curr_y = (last_px.y() + curr_px.y()) / 2.0
            self._draw_trace_label(painter, mid_curr_x, mid_curr_y, f"{dist_curr:.2f} m", is_light, color="#D946EF")

            painter.setPen(QPen(magenta_col, 2.0))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(curr_px, 5.0, 5.0)

            if snap_lbl:
                self._draw_snap_marker(painter, curr_px.x(), curr_px.y(), snap_lbl, is_light)

            if len(pts) >= 3:
                first_world = pts[0]
                first_px = QPointF(first_world[0] * scale, first_world[1] * scale)
                dist_to_first = math.hypot(cx_m - first_world[0], cy_m - first_world[1])
                if dist_to_first < 3.0:
                    painter.setPen(QPen(QColor("#22C55E"), 2.5))
                    painter.setBrush(QBrush(QColor(34, 197, 94, 60)))
                    painter.drawEllipse(first_px, 12.0, 12.0)
                    self._draw_trace_label(painter, first_px.x(), first_px.y() - 20, "Clic para cerrar firme", is_light, color="#22C55E")

    def _draw_trace_label(self, painter: QPainter, x: float, y: float, text: str, is_light: bool, color: str = None):
        """Etiqueta flotante con pastilla para dimensiones de trazo"""
        painter.save()
        font = QFont("Segoe UI", 8, QFont.Weight.Bold)
        painter.setFont(font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text)
        th = fm.height()
        pad_x = 5
        pad_y = 2
        rect = QRectF(x - tw/2 - pad_x, y - th/2 - pad_y, tw + pad_x*2, th + pad_y*2)

        bg = QColor("#FFFFFF") if is_light else QColor("#1E293B")
        fg = QColor(color) if color else (QColor("#0F172A") if is_light else QColor("#F8FAFC"))
        border = QColor("#E65A28") if not color else QColor(color)

        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 3, 3)

        painter.setPen(fg)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def _draw_trace_badge(self, painter: QPainter, cx: float, cy: float, text: str, is_light: bool):
        """Cartel informativo en el centro del polígono trazado"""
        painter.save()
        font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(font)
        fm = painter.fontMetrics()
        lines = text.split("\n")
        max_w = max(fm.horizontalAdvance(l) for l in lines)
        total_h = len(lines) * (fm.height() + 2)
        pad = 10
        rect = QRectF(cx - max_w/2 - pad, cy - total_h/2 - pad, max_w + pad*2, total_h + pad*2)

        bg = QColor(255, 255, 255, 230) if is_light else QColor(24, 40, 58, 230)
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor("#E65A28"), 1.5))
        painter.drawRoundedRect(rect, 6, 6)

        painter.setPen(QColor("#E65A28"))
        y_cursor = rect.top() + pad + fm.ascent()
        for l in lines:
            lw = fm.horizontalAdvance(l)
            painter.drawText(QPointF(cx - lw/2, y_cursor), l)
            y_cursor += fm.height() + 2
        painter.restore()

    def set_interior_mode(self, enabled: bool):
        """Activa o desactiva el modo de cuartos interiores"""
        self.interior_mode = enabled
        if enabled:
            self.show_elevations = False
            self.show_sections = False
        else:
            if not getattr(self, 'exterior_mode', False):
                self.show_elevations = True
                self.show_sections = True
            self.selected_interior_room_id = None
            self._drag_ghost_room = None
            self._drag_ghost_pos = None
            self._placement_room = None
            self._placement_ghost_pos = None
            self._dragging_room_id = None
            self._dragging_room_type = None
            self.unsetCursor()
        self.update()

    def set_exterior_mode(self, enabled: bool):
        """Activa o desactiva el modo de cuartos exteriores y bloquea la nave"""
        self.exterior_mode = enabled
        if enabled:
            # Por default en modo exteriores: secciones y elevaciones apagadas
            self.show_elevations = False
            self.show_sections = False
        else:
            # Al salir de modo exteriores, restaurar visibilidad estándar
            if not getattr(self, 'interior_mode', False):
                self.show_elevations = True
                self.show_sections = True
            self.selected_exterior_room_id = None
            self._drag_ghost_room = None
            self._drag_ghost_pos = None
            self._placement_room = None
            self._placement_ghost_pos = None
            self._dragging_room_id = None
            self.unsetCursor()
        self.update()

    def start_click_placement(self, room_data: dict):
        """Inicia el modo de colocar cuarto con clic del ratón"""
        self._placement_room = dict(room_data)
        self._placement_ghost_pos = None
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.update()

    def cancel_click_placement(self):
        """Cancela la colocación interactiva por clic"""
        self._placement_room = None
        self._placement_ghost_pos = None
        self.unsetCursor()
        self.update()

    def dragEnterEvent(self, event):
        is_ext = event.mimeData().hasFormat("application/x-exterior-room")
        is_int = event.mimeData().hasFormat("application/x-interior-room")
        if is_ext or is_int:
            event.acceptProposedAction()
            try:
                fmt = "application/x-interior-room" if is_int else "application/x-exterior-room"
                raw = bytes(event.mimeData().data(fmt)).decode("utf-8")
                self._drag_ghost_room = json.loads(raw)
                self._drag_ghost_pos = self._screen_to_world(event.position())
                self.update()
            except Exception:
                pass
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        is_ext = event.mimeData().hasFormat("application/x-exterior-room")
        is_int = event.mimeData().hasFormat("application/x-interior-room")
        if is_ext or is_int:
            event.acceptProposedAction()
            world_pt = self._screen_to_world(event.position())
            sx = round(world_pt.x() * 2.0) / 2.0
            sy = round(world_pt.y() * 2.0) / 2.0

            # Snapping magnético al paño exterior para cuartos exteriores
            if is_ext and getattr(self, '_drag_ghost_room', None) and self.warehouse:
                gw = float(self._drag_ghost_room.get("width_m", 3.0))
                gl = float(self._drag_ghost_room.get("length_m", 2.5))
                ext_fn = getattr(self.warehouse, 'get_exterior_wall_contour', None)
                if callable(ext_fn):
                    pts = ext_fn()
                    if len(pts) == 4:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        xmin_ext, xmax_ext = min(xs), max(xs)
                        ymin_ext, ymax_ext = min(ys), max(ys)
                        snap_d = 0.35
                        # Centro del ghost a x_m
                        gx = sx - gw / 2.0
                        gy = sy - gl / 2.0
                        if abs((gx + gw) - xmin_ext) < snap_d:
                            sx = xmin_ext - gw / 2.0
                        elif abs(gx - xmax_ext) < snap_d:
                            sx = xmax_ext + gw / 2.0
                        if abs((gy + gl) - ymin_ext) < snap_d:
                            sy = ymin_ext - gl / 2.0
                        elif abs(gy - ymax_ext) < snap_d:
                            sy = ymax_ext + gl / 2.0

            # Snapping magnético al paño interior para cuartos interiores
            elif is_int and getattr(self, '_drag_ghost_room', None) and self.warehouse:
                gw = float(self._drag_ghost_room.get("width_m", 6.0))
                gl = float(self._drag_ghost_room.get("length_m", 4.0))
                int_fn = getattr(self.warehouse, 'get_interior_wall_contour', None)
                if callable(int_fn):
                    pts = int_fn()
                    if len(pts) == 4:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        xmin_int, xmax_int = min(xs), max(xs)
                        ymin_int, ymax_int = min(ys), max(ys)
                        snap_d = 0.35
                        gx = sx - gw / 2.0
                        gy = sy - gl / 2.0
                        if abs(gx - xmin_int) < snap_d:
                            sx = xmin_int + gw / 2.0
                        elif abs((gx + gw) - xmax_int) < snap_d:
                            sx = xmax_int - gw / 2.0
                        if abs(gy - ymin_int) < snap_d:
                            sy = ymin_int + gl / 2.0
                        elif abs((gy + gl) - ymax_int) < snap_d:
                            sy = ymax_int - gl / 2.0

            self._drag_ghost_pos = QPointF(sx, sy)
            self.update()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        self._drag_ghost_room = None
        self._drag_ghost_pos = None
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        is_ext = event.mimeData().hasFormat("application/x-exterior-room")
        is_int = event.mimeData().hasFormat("application/x-interior-room")
        if (is_ext or is_int) and self.warehouse:
            event.acceptProposedAction()
            try:
                fmt = "application/x-interior-room" if is_int else "application/x-exterior-room"
                raw = bytes(event.mimeData().data(fmt)).decode("utf-8")
                data = json.loads(raw)
                world_pt = self._screen_to_world(event.position())
                sx = round(world_pt.x() * 2.0) / 2.0
                sy = round(world_pt.y() * 2.0) / 2.0
                new_room = dict(data)
                shape = data.get("shape", "rectangle")
                if shape == "circle":
                    diam = float(data.get("diameter_m", data.get("width_m", 12.0)))
                    r_m = diam / 2.0
                    rx = round(sx - r_m, 2)
                    ry = round(sy - r_m, 2)
                    rw = diam
                    rl = diam
                    new_room["x_m"] = rx
                    new_room["y_m"] = ry
                    new_room["width_m"] = diam
                    new_room["length_m"] = diam
                    new_room["diameter_m"] = diam
                    new_room["shape"] = "circle"
                else:
                    w_m = float(data.get("width_m", 6.0))
                    l_m = float(data.get("length_m", 4.0))
                    rx = round(sx - w_m / 2.0, 2)
                    ry = round(sy - l_m / 2.0, 2)
                    rw = w_m
                    rl = l_m
                    new_room["x_m"] = rx
                    new_room["y_m"] = ry
                    new_room["width_m"] = w_m
                    new_room["length_m"] = l_m
                    new_room["shape"] = "rectangle"

                # Validación de Restricciones
                if is_int or data.get("is_interior", False):
                    if not self.is_inside_warehouse(rx, ry, rw, rl):
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos interiores no pueden pasar del paño interior de los muros perimetrales.", 4500)
                        self._drag_ghost_room = None
                        self._drag_ghost_pos = None
                        self.update()
                        return
                    placed = self.warehouse.add_interior_room(new_room)
                    self.selected_interior_room_id = placed["id"]
                    self.selected_exterior_room_id = None
                    self._drag_ghost_room = None
                    self._drag_ghost_pos = None
                    self.interior_room_modified.emit()
                    self.update()
                else:
                    if self.intersects_warehouse(rx, ry, rw, rl):
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos exteriores no pueden pasar del paño exterior de los muros perimetrales.", 4500)
                        self._drag_ghost_room = None
                        self._drag_ghost_pos = None
                        self.update()
                        return
                    placed = self.warehouse.add_exterior_room(new_room)
                    self.selected_exterior_room_id = placed["id"]
                    self.selected_interior_room_id = None
                    self._drag_ghost_room = None
                    self._drag_ghost_pos = None
                    self.exterior_room_modified.emit()
                    self.update()
            except Exception as e:
                print("Error dropping room:", e)
        else:
            super().dropEvent(event)

    def _draw_interior_rooms(self, painter: QPainter):
        """Dibuja todos los cuartos interiores colocados en el modelo dentro de la nave"""
        if not self.warehouse or not hasattr(self.warehouse, 'interior_rooms'):
            return

        is_sheet = getattr(self, 'is_sheet_mode', False)
        s = self.scale_factor

        for room in self.warehouse.interior_rooms:
            room_id = room.get("id", "")
            name = room.get("name", "Cuarto Interior")
            x_m = float(room.get("x_m", 0.0))
            y_m = float(room.get("y_m", 0.0))
            w_m = float(room.get("width_m", 6.0))
            l_m = float(room.get("length_m", 4.0))
            type_id = room.get("type_id", "")
            configured_col = getattr(self, 'interior_room_colors', {}).get(type_id)
            color_hex = configured_col if configured_col else room.get("color", "#3B82F6")
            wall_th_m = float(room.get("wall_thickness", 0.15))

            rx = x_m * s
            ry = y_m * s
            rw = w_m * s
            rl = l_m * s

            is_selected = (not is_sheet) and (getattr(self, 'interior_mode', False)) and (getattr(self, 'selected_interior_room_id', None) == room_id)

            painter.save()

            # Relleno del cuarto interior
            base_col = QColor(color_hex)
            fill_col = QColor(base_col.red(), base_col.green(), base_col.blue(), 55 if self.is_light else 75)
            painter.setBrush(QBrush(fill_col))

            # Contorno perimetral fino arquitectónico (sin empalmarse con muros ni engrosarse con el zoom)
            pen_col = QColor("#1E293B") if self.is_light else QColor("#CBD5E1")
            room_pen = QPen(pen_col, 1.0, Qt.PenStyle.SolidLine)
            room_pen.setCosmetic(True)
            painter.setPen(room_pen)
            painter.drawRect(QRectF(rx, ry, rw, rl))

            # Texto arquitectónico limpio: Sólo Nombre y m2 (sin cotas/dimensiones numéricas)
            text_col = QColor("#0F172A") if self.is_light else QColor("#FFFFFF")
            painter.setPen(text_col)
            font_size = 9 if not is_sheet else 8
            if rw < 45 or rl < 28:
                font_size = 7
            elif rw < 65 or rl < 38:
                font_size = 8
            painter.setFont(QFont("Segoe UI", font_size, QFont.Weight.Bold))
            pad_in = 3.0
            text_rect = QRectF(rx + pad_in, ry + pad_in, max(1.0, rw - 2*pad_in), max(1.0, rl - 2*pad_in))

            area_m2 = round(w_m * l_m, 2)
            if rl > 18 and rw > 24:
                room_text = f"{name}\n{area_m2:.1f} m²"
            else:
                room_text = f"{name}"
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, room_text)

            painter.restore()

    def _draw_interior_room_selection(self, painter: QPainter):
        """Dibuja el cuadro delimitador de selección y los grips interactivos del cuarto interior activo"""
        if not (getattr(self, 'interior_mode', False) and getattr(self, 'selected_interior_room_id', None) and self.warehouse):
            return
        if getattr(self, 'is_sheet_mode', False):
            return

        room = self.warehouse.get_interior_room(self.selected_interior_room_id)
        if not room:
            return

        s = self.scale_factor
        rx = float(room.get("x_m", 0.0)) * s
        ry = float(room.get("y_m", 0.0)) * s
        rw = float(room.get("width_m", 6.0)) * s
        rl = float(room.get("length_m", 4.0)) * s

        painter.save()
        sel_pen = QPen(QColor("#0284C7"), 2.0, Qt.PenStyle.DashLine)
        sel_pen.setCosmetic(True)
        painter.setPen(sel_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        pad = 4.0
        painter.drawRect(QRectF(rx - pad, ry - pad, rw + 2*pad, rl + 2*pad))

        painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
        painter.setBrush(QBrush(QColor("#0284C7")))
        grip_size = 6.0
        for gx, gy in [(rx - pad, ry - pad), (rx + rw + pad, ry - pad),
                       (rx - pad, ry + rl + pad), (rx + rw + pad, ry + rl + pad)]:
            painter.drawRect(QRectF(gx - grip_size/2, gy - grip_size/2, grip_size, grip_size))
        painter.restore()

    def _draw_exterior_rooms(self, painter: QPainter):
        """Dibuja todos los cuartos y firmes exteriores colocados en el modelo"""
        if not self.warehouse or not hasattr(self.warehouse, 'exterior_rooms'):
            return

        is_sheet = getattr(self, 'is_sheet_mode', False)
        s = self.scale_factor

        for room in self.warehouse.exterior_rooms:
            room_id = room.get("id", "")
            name = room.get("name", "Cuarto Exterior")
            shape = room.get("shape", "rectangle")
            x_m = float(room.get("x_m", 0.0))
            y_m = float(room.get("y_m", 0.0))
            w_m = float(room.get("width_m", 3.0))
            l_m = float(room.get("length_m", 2.5))
            type_id = room.get("type_id", "")
            configured_col = getattr(self, 'exterior_room_colors', {}).get(type_id)
            color_hex = configured_col if configured_col else room.get("color", "#38BDF8")
            wall_th_m = float(room.get("wall_thickness", 0.15))

            rx = x_m * s
            ry = y_m * s
            rw = w_m * s
            rl = l_m * s

            is_selected = (not is_sheet) and (getattr(self, 'exterior_mode', False)) and (getattr(self, 'selected_exterior_room_id', None) == room_id)

            painter.save()

            if shape == "circle":
                # ==============================================================
                # PLATAFORMA TANQUE SCI (FIRME CIRCULAR DE CONCRETO)
                # ==============================================================
                diam = float(room.get("diameter_m", w_m))
                r_m = diam / 2.0
                cx = (x_m + r_m) * s
                cy = (y_m + r_m) * s
                rad_px = r_m * s

                # 1. Relleno suave con tono de firme/tanque
                base_col = QColor(color_hex)
                fill_col = QColor(base_col.red(), base_col.green(), base_col.blue(), 45 if self.is_light else 65)
                painter.setBrush(QBrush(fill_col))

                # 2. Borde perimetral del firme de concreto
                pen_col = QColor("#991B1B") if self.is_light else QColor("#F87171")
                border_pen = QPen(pen_col, 1.2, Qt.PenStyle.SolidLine)
                border_pen.setCosmetic(True)
                painter.setPen(border_pen)
                painter.drawEllipse(QPointF(cx, cy), rad_px, rad_px)

                # Anillo interior concéntrico decorativo del firme
                if rad_px > 16:
                    inner_ring_pen = QPen(QColor(pen_col.red(), pen_col.green(), pen_col.blue(), 140), 1.0, Qt.PenStyle.DashLine)
                    painter.setPen(inner_ring_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(QPointF(cx, cy), max(2.0, rad_px - 4.0), max(2.0, rad_px - 4.0))

                # 3. Cruz central de referencia del tanque / firme
                center_pen = QPen(pen_col, 1.2)
                painter.setPen(center_pen)
                cross_len = min(12.0, rad_px * 0.35)
                painter.drawLine(QPointF(cx - cross_len, cy), QPointF(cx + cross_len, cy))
                painter.drawLine(QPointF(cx, cy - cross_len), QPointF(cx, cy + cross_len))

                # 4. Textos arquitectónicos
                text_col = QColor("#0F172A") if self.is_light else QColor("#FFFFFF")
                painter.setPen(text_col)
                font_size = 8 if not is_sheet else 7
                if rad_px < 32:
                    font_size = 7
                if rad_px < 20:
                    font_size = 6
                painter.setFont(QFont("Segoe UI", font_size, QFont.Weight.Bold))
                text_rect = QRectF(cx - rad_px * 0.88, cy - rad_px * 0.88, rad_px * 1.76, rad_px * 1.76)

                area_m2 = 3.14159265 * (r_m ** 2)
                disp_tank = name.replace("Plataforma tanque SCI", "Tanque SCI")
                if rad_px > 18:
                    plate_text = f"{disp_tank}\n{area_m2:.1f} m²"
                else:
                    plate_text = f"{disp_tank}"
                painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, plate_text)

                # 5. Indicador de Selección en Modo Exteriores
                if is_selected:
                    sel_pen = QPen(QColor("#E65A28"), 2.0, Qt.PenStyle.DashLine)
                    painter.setPen(sel_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    pad = 4.0
                    painter.drawRect(QRectF(rx - pad, ry - pad, rw + 2*pad, rl + 2*pad))
                    painter.drawEllipse(QPointF(cx, cy), rad_px + pad, rad_px + pad)

                    painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
                    painter.setBrush(QBrush(QColor("#E65A28")))
                    grip_size = 6.0
                    for gx, gy in [(rx - pad, ry - pad), (rx + rw + pad, ry - pad),
                                   (rx - pad, ry + rl + pad), (rx + rw + pad, ry + rl + pad)]:
                        painter.drawRect(QRectF(gx - grip_size/2, gy - grip_size/2, grip_size, grip_size))

            else:
                # ==============================================================
                # CUARTO EXTERIOR RECTANGULAR (MUROS + RELLENO)
                # ==============================================================
                base_col = QColor(color_hex)
                fill_col = QColor(base_col.red(), base_col.green(), base_col.blue(), 50 if self.is_light else 65)
                painter.setBrush(QBrush(fill_col))

                pen_col = QColor("#1E293B") if self.is_light else QColor("#CBD5E1")
                room_pen = QPen(pen_col, 1.0, Qt.PenStyle.SolidLine)
                room_pen.setCosmetic(True)
                painter.setPen(room_pen)
                painter.drawRect(QRectF(rx, ry, rw, rl))

                text_col = QColor("#0F172A") if self.is_light else QColor("#FFFFFF")
                painter.setPen(text_col)
                font_size = 9 if not is_sheet else 8
                if rw < 45 or rl < 28:
                    font_size = 7
                elif rw < 65 or rl < 38:
                    font_size = 8
                painter.setFont(QFont("Segoe UI", font_size, QFont.Weight.Bold))
                pad_in = 3.0
                text_rect = QRectF(rx + pad_in, ry + pad_in, max(1.0, rw - 2*pad_in), max(1.0, rl - 2*pad_in))

                disp_name = name.replace("Cuarto de bombas", "C. Bombas").replace("Cuarto de residuos", "C. Residuos")
                area_m2 = round(w_m * l_m, 2)
                if rl > 18 and rw > 24:
                    room_text = f"{disp_name}\n{area_m2:.1f} m²"
                else:
                    room_text = f"{disp_name}"
                painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, room_text)

                if is_selected:
                    sel_pen = QPen(QColor("#E65A28"), 2.0, Qt.PenStyle.DashLine)
                    painter.setPen(sel_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    pad = 4.0
                    painter.drawRect(QRectF(rx - pad, ry - pad, rw + 2*pad, rl + 2*pad))

                    painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
                    painter.setBrush(QBrush(QColor("#E65A28")))
                    grip_size = 6.0
                    for gx, gy in [(rx - pad, ry - pad), (rx + rw + pad, ry - pad),
                                   (rx - pad, ry + rl + pad), (rx + rw + pad, ry + rl + pad)]:
                        painter.drawRect(QRectF(gx - grip_size/2, gy - grip_size/2, grip_size, grip_size))

            painter.restore()

        # Dibujar Ghost de arrastre o colocación interactiva con feedback de restricción
        ghost = getattr(self, '_drag_ghost_room', None) or getattr(self, '_placement_room', None)
        ghost_pos = getattr(self, '_drag_ghost_pos', None) or getattr(self, '_placement_ghost_pos', None)
        if ghost and ghost_pos and not is_sheet:
            painter.save()
            g_shape = ghost.get("shape", "rectangle")
            is_int = ghost.get("is_interior", False) or getattr(self, 'interior_mode', False)
            if g_shape == "circle":
                g_diam = float(ghost.get("diameter_m", ghost.get("width_m", 12.0)))
                g_rad = (g_diam / 2.0) * s
                gcx = ghost_pos.x() * s
                gcy = ghost_pos.y() * s
                gx_m = ghost_pos.x() - g_diam / 2.0
                gy_m = ghost_pos.y() - g_diam / 2.0
                is_valid = not self.intersects_warehouse(gx_m, gy_m, g_diam, g_diam)

                ghost_col = QColor("#EF4444") if not is_valid else QColor("#DC2626")
                fill_col = QColor(239, 68, 68, 85) if not is_valid else QColor(220, 38, 38, 70)
                ghost_pen = QPen(ghost_col, 2.0, Qt.PenStyle.DashLine)
                painter.setPen(ghost_pen)
                painter.setBrush(QBrush(fill_col))
                painter.drawEllipse(QPointF(gcx, gcy), g_rad, g_rad)

                painter.setPen(QColor("#FFFFFF"))
                painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                g_rect = QRectF(gcx - g_rad, gcy - g_rad, g_rad * 2, g_rad * 2)
                g_area = 3.14159265 * (g_diam / 2.0)**2
                msg = f"{ghost.get('name', '')}\n{g_area:.1f} m²" if is_valid else f"🚫 Prohibido en Nave\n{ghost.get('name', '')}"
                painter.drawText(g_rect, Qt.AlignmentFlag.AlignCenter, msg)

                painter.setPen(QPen(ghost_col, 1.5))
                painter.drawLine(QPointF(gcx - 12, gcy), QPointF(gcx + 12, gcy))
                painter.drawLine(QPointF(gcx, gcy - 12), QPointF(gcx, gcy + 12))
            else:
                gw_m = float(ghost.get("width_m", 6.0 if is_int else 3.0))
                gl_m = float(ghost.get("length_m", 4.0 if is_int else 2.5))
                gx_m = ghost_pos.x() - gw_m / 2.0
                gy_m = ghost_pos.y() - gl_m / 2.0
                gx = gx_m * s
                gy = gy_m * s
                gw = gw_m * s
                gl = gl_m * s

                if is_int:
                    is_valid = self.is_inside_warehouse(gx_m, gy_m, gw_m, gl_m)
                    ghost_col = QColor("#EF4444") if not is_valid else QColor("#0284C7")
                    fill_col = QColor(239, 68, 68, 85) if not is_valid else QColor(2, 132, 199, 70)
                    msg = f"{ghost.get('name', '')}\n{gw_m*gl_m:.1f} m²" if is_valid else f"🚫 Fuera de la nave\n{ghost.get('name', '')}"
                else:
                    is_valid = not self.intersects_warehouse(gx_m, gy_m, gw_m, gl_m)
                    ghost_col = QColor("#EF4444") if not is_valid else QColor("#E65A28")
                    fill_col = QColor(239, 68, 68, 85) if not is_valid else QColor(230, 90, 40, 70)
                    msg = f"{ghost.get('name', '')}\n{gw_m*gl_m:.1f} m²" if is_valid else f"🚫 Prohibido en nave\n{ghost.get('name', '')}"

                ghost_pen = QPen(ghost_col, 2.0, Qt.PenStyle.DashLine)
                painter.setPen(ghost_pen)
                painter.setBrush(QBrush(fill_col))
                painter.drawRect(QRectF(gx, gy, gw, gl))

                painter.setPen(QColor("#FFFFFF"))
                painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                g_rect = QRectF(gx, gy, gw, gl)
                painter.drawText(g_rect, Qt.AlignmentFlag.AlignCenter, msg)

                painter.setPen(QPen(ghost_col, 1.5))
                cx = gx + gw / 2.0
                cy = gy + gl / 2.0
                painter.drawLine(QPointF(cx - 10, cy), QPointF(cx + 10, cy))
                painter.drawLine(QPointF(cx, cy - 10), QPointF(cx, cy + 10))

            painter.restore()

    def _draw_drawing_annotations(self, painter: QPainter, only_shared: bool = False):
        """Dibuja las anotaciones y regiones de dibujo en el viewport preliminar o en lámina.
        Si only_shared es True, solo renderiza los elementos con shared_to_sheet == True.
        Utiliza estilos de línea y regiones de relleno oficiales de Revit HMO y texto estándar 2.50mm."""
        wh = self.warehouse
        if not wh or not hasattr(wh, 'drawing_annotations'):
            return

        s = self.scale_factor
        is_sheet = getattr(self, 'is_sheet_mode', False)

        for annot in wh.drawing_annotations:
            if only_shared and not annot.get("shared_to_sheet", False):
                continue

            annot_id = annot.get("id", "")
            atype = annot.get("type", "region")
            col_hex = annot.get("color", "#E65A28")
            line_style = annot.get("line_style", "HMO_Continua_1_Black")
            region_type = annot.get("region_type", "HMO_DIAGONAL CROSSHATCH (COARSE)")
            text_type = annot.get("text_type", "HMO_2.50mm_Arial Narrow_W0.85_Opaco")
            is_selected = (annot_id == getattr(self, 'selected_annotation_id', None)) and (not is_sheet)

            painter.save()

            if atype == "region":
                pts = annot.get("points", [])
                if len(pts) >= 3:
                    qpoly = QPolygonF([QPointF(p[0] * s, p[1] * s) for p in pts])
                    brush = self._get_brush_for_region_type(region_type, col_hex, is_sheet)
                    pen = self._get_pen_for_line_style(line_style, col_hex, is_sheet)
                    painter.setBrush(brush)
                    painter.setPen(pen)
                    painter.drawPolygon(qpoly)

                    lbl = annot.get("text", "")
                    if lbl and lbl not in ("Región", "region", "Región de Relleno"):
                        br = qpoly.boundingRect()
                        painter.setFont(QFont("Arial Narrow", 9, QFont.Weight.Bold))
                        painter.setPen(pen.color())
                        painter.drawText(br, Qt.AlignmentFlag.AlignCenter, lbl)

                    if is_selected:
                        sel_pen = QPen(QColor("#00E5FF"), 2.0, Qt.PenStyle.DashLine)
                        sel_pen.setCosmetic(True)
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        painter.setPen(sel_pen)
                        painter.drawPolygon(qpoly)
                        grip_brush = QBrush(QColor("#00E5FF"))
                        painter.setPen(QPen(QColor("#0A192F"), 1))
                        for pt in [QPointF(p[0] * s, p[1] * s) for p in pts]:
                            painter.fillRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8), grip_brush)

            elif atype == "line":
                pts = annot.get("points", [])
                if len(pts) >= 2:
                    pen = self._get_pen_for_line_style(line_style, col_hex, is_sheet)
                    painter.setPen(pen)
                    
                    if len(pts) == 2:
                        p1 = QPointF(pts[0][0] * s, pts[0][1] * s)
                        p2 = QPointF(pts[1][0] * s, pts[1][1] * s)
                        painter.drawLine(p1, p2)

                        if annot.get("has_arrow", False):
                            angle = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
                            arrow_size = 12.0
                            a1 = QPointF(p2.x() - arrow_size * math.cos(angle - math.pi / 6),
                                         p2.y() - arrow_size * math.sin(angle - math.pi / 6))
                            a2 = QPointF(p2.x() - arrow_size * math.cos(angle + math.pi / 6),
                                         p2.y() - arrow_size * math.sin(angle + math.pi / 6))
                            arrow_poly = QPolygonF([p2, a1, a2])
                            painter.setBrush(QBrush(pen.color()))
                            painter.drawPolygon(arrow_poly)

                        lbl = annot.get("text", "")
                        if lbl and lbl not in ("Línea", "line", "Línea de detalle"):
                            mid = QPointF((p1.x() + p2.x()) / 2.0, (p1.y() + p2.y()) / 2.0 - 8)
                            painter.setFont(QFont("Arial Narrow", 9, QFont.Weight.Bold))
                            painter.setPen(pen.color())
                            painter.drawText(mid, lbl)
                    else:
                        # Multi-segment line loop (rect, polyline)
                        poly_pts = [QPointF(p[0] * s, p[1] * s) for p in pts]
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        painter.drawPolyline(QPolygonF(poly_pts))

                    if is_selected:
                        sel_pen = QPen(QColor("#00E5FF"), 2.0, Qt.PenStyle.DashLine)
                        sel_pen.setCosmetic(True)
                        painter.setPen(sel_pen)
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        painter.drawPolyline(QPolygonF([QPointF(p[0] * s, p[1] * s) for p in pts]))
                        grip_brush = QBrush(QColor("#00E5FF"))
                        painter.setPen(QPen(QColor("#0A192F"), 1))
                        for p in pts:
                            pt = QPointF(p[0] * s, p[1] * s)
                            painter.fillRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8), grip_brush)

            elif atype == "text":
                pts = annot.get("points", [])
                if len(pts) >= 1:
                    p = QPointF(pts[0][0] * s, pts[0][1] * s)
                    txt = annot.get("text", "Nota")
                    # Tamaño estándar 2.50 mm (Arial Narrow 9pt / HMO standard)
                    font = QFont("Arial Narrow", 9, QFont.Weight.Normal)
                    fm = QFontMetrics(font)
                    tw = fm.horizontalAdvance(txt) + 14
                    th = fm.height() + 6
                    badge_rect = QRectF(p.x(), p.y() - th / 2.0, tw, th)

                    is_opaco = ("Opaco" in text_type) or ("Opaque" in text_type) or (text_type == "")

                    if is_sheet:
                        if is_opaco:
                            painter.setPen(QPen(QColor("#CBD5E1"), 0.8))
                            painter.setBrush(QBrush(QColor("#FFFFFF")))
                            painter.drawRoundedRect(badge_rect, 2, 2)
                        painter.setFont(font)
                        painter.setPen(QColor("#000000"))
                        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, txt)
                    else:
                        if is_opaco:
                            painter.setPen(QPen(QColor(col_hex), 1.0))
                            painter.setBrush(QBrush(QColor(18, 30, 44, 230)))
                            painter.drawRoundedRect(badge_rect, 3, 3)
                        painter.setFont(font)
                        painter.setPen(QColor("#FFFFFF"))
                        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, txt)

                    if is_selected:
                        sel_pen = QPen(QColor("#00E5FF"), 2.0, Qt.PenStyle.DashLine)
                        sel_pen.setCosmetic(True)
                        painter.setBrush(Qt.BrushStyle.NoBrush)
                        painter.setPen(sel_pen)
                        painter.drawRoundedRect(badge_rect.adjusted(-3, -3, 3, 3), 4, 4)

            painter.restore()

        # Rubberband preliminar mientras se traza
        if not is_sheet and getattr(self, 'draw_start_pt', None) and getattr(self, 'draw_current_pt', None):
            p1 = self.draw_start_pt
            p2 = self.draw_current_pt
            p1_px = QPointF(p1.x() * s, p1.y() * s)
            p2_px = QPointF(p2.x() * s, p2.y() * s)
            cur_tool = getattr(self, 'active_draw_tool', None)
            cur_shape = getattr(self, 'draw_shape', 'line')
            active_color = QColor(getattr(self, 'draw_color', '#E65A28'))

            painter.save()
            rubber_pen = QPen(active_color, 1.5, Qt.PenStyle.DashLine)
            rubber_pen.setCosmetic(True)
            painter.setPen(rubber_pen)

            if cur_tool == "region":
                fill = QColor(active_color)
                fill.setAlpha(35)
                painter.setBrush(QBrush(fill))
                if cur_shape == "circle":
                    radius = math.hypot(p2_px.x() - p1_px.x(), p2_px.y() - p1_px.y())
                    painter.drawEllipse(p1_px, radius, radius)
                elif cur_shape == "polygon":
                    radius = math.hypot(p2_px.x() - p1_px.x(), p2_px.y() - p1_px.y())
                    base_ang = math.atan2(p2_px.y() - p1_px.y(), p2_px.x() - p1_px.x())
                    poly_pts = [
                        QPointF(p1_px.x() + radius * math.cos(base_ang + i * 2 * math.pi / 6),
                                p1_px.y() + radius * math.sin(base_ang + i * 2 * math.pi / 6))
                        for i in range(6)
                    ]
                    painter.drawPolygon(QPolygonF(poly_pts))
                else: # rect or line
                    rx = min(p1_px.x(), p2_px.x())
                    ry = min(p1_px.y(), p2_px.y())
                    rw = abs(p2_px.x() - p1_px.x())
                    rh = abs(p2_px.y() - p1_px.y())
                    painter.drawRect(QRectF(rx, ry, rw, rh))

            elif cur_tool == "line":
                if cur_shape == "rect":
                    rx = min(p1_px.x(), p2_px.x())
                    ry = min(p1_px.y(), p2_px.y())
                    rw = abs(p2_px.x() - p1_px.x())
                    rh = abs(p2_px.y() - p1_px.y())
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(QRectF(rx, ry, rw, rh))
                elif cur_shape == "circle":
                    radius = math.hypot(p2_px.x() - p1_px.x(), p2_px.y() - p1_px.y())
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(p1_px, radius, radius)
                elif cur_shape == "polygon":
                    radius = math.hypot(p2_px.x() - p1_px.x(), p2_px.y() - p1_px.y())
                    base_ang = math.atan2(p2_px.y() - p1_px.y(), p2_px.x() - p1_px.x())
                    poly_pts = [
                        QPointF(p1_px.x() + radius * math.cos(base_ang + i * 2 * math.pi / 6),
                                p1_px.y() + radius * math.sin(base_ang + i * 2 * math.pi / 6))
                        for i in range(6)
                    ]
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPolygon(QPolygonF(poly_pts))
                else:
                    painter.drawLine(p1_px, p2_px)

            if getattr(self, 'draw_snap_lbl', None):
                self._draw_snap_marker(painter, p2_px.x(), p2_px.y(), self.draw_snap_lbl, getattr(self, 'is_light', True))

            painter.restore()

    def _draw_temporary_dimensions(self, painter: QPainter):
        """Dibuja cotas temporales estilo Revit referenciadas a los paños de la nave en X y Y
        cuando un cuarto (exterior o interior) está seleccionado o siendo manipulado.
        Para cuartos exteriores, las cotas referencian estrictamente el PAÑO EXTERIOR del muro de las fachadas."""
        if not (getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)) or not self.warehouse:
            return

        room = None
        if getattr(self, 'interior_mode', False):
            active_id = getattr(self, '_dragging_room_id', None) or getattr(self, 'selected_interior_room_id', None)
            if active_id:
                room = self.warehouse.get_interior_room(active_id)
        else:
            active_id = getattr(self, '_dragging_room_id', None) or getattr(self, 'selected_exterior_room_id', None)
            if active_id:
                room = self.warehouse.get_exterior_room(active_id)

        if not room and getattr(self, '_placement_room', None) and getattr(self, '_placement_ghost_pos', None):
            p_room = dict(self._placement_room)
            gpos = self._placement_ghost_pos
            shape = p_room.get("shape", "rectangle")
            if shape == "circle":
                diam = float(p_room.get("diameter_m", 12.0))
                p_room["x_m"] = gpos.x() - diam / 2.0
                p_room["y_m"] = gpos.y() - diam / 2.0
                p_room["width_m"] = diam
                p_room["length_m"] = diam
                p_room["diameter_m"] = diam
            else:
                wm = float(p_room.get("width_m", 6.0 if p_room.get("is_interior") else 3.0))
                lm = float(p_room.get("length_m", 4.0 if p_room.get("is_interior") else 2.5))
                p_room["x_m"] = gpos.x() - wm / 2.0
                p_room["y_m"] = gpos.y() - lm / 2.0
                p_room["width_m"] = wm
                p_room["length_m"] = lm
            room = p_room

        if not room:
            return

        s = self.scale_factor
        w_nave_m = float(self.warehouse.width_x)
        l_nave_m = float(self.warehouse.length_y)

        # Dimensiones del cuarto/firme en metros
        shape = room.get("shape", "rectangle")
        rx_m = float(room.get("x_m", 0.0))
        ry_m = float(room.get("y_m", 0.0))
        if shape == "circle":
            diam_m = float(room.get("diameter_m", room.get("width_m", 12.0)))
            rw_m = diam_m
            rl_m = diam_m
        else:
            rw_m = float(room.get("width_m", 3.0))
            rl_m = float(room.get("length_m", 2.5))

        rcx_m = rx_m + rw_m / 2.0
        rcy_m = ry_m + rl_m / 2.0

        # Determinar si es cuarto exterior o interior
        is_interior_mode = getattr(self, 'interior_mode', False)
        is_interior_room = False
        if hasattr(self.warehouse, 'interior_rooms'):
            for ir in self.warehouse.interior_rooms:
                if ir.get("id") == room.get("id"):
                    is_interior_room = True
                    break
        if room.get("is_interior") or is_interior_mode:
            is_interior_room = True

        # Geometría exacta de los muros perimetrales de la nave
        wall_thick_m = 0.25
        is_tu = "tilt" in str(self.warehouse.wall_system).lower()
        if is_tu:
            lat_off_m = 0.0
            front_off_m = 0.0
        else:
            front_off_m = float(getattr(self.warehouse, 'front_grid_offset', 0.4572))
            lat_off_m = front_off_m

        if not is_interior_room:
            # Cuarto EXTERIOR: referenciado estrictamente al PAÑO EXTERIOR del muro de las fachadas
            x_wall_ext_west = -lat_off_m - wall_thick_m
            x_wall_ext_east = w_nave_m + lat_off_m + wall_thick_m
            y_wall_ext_north = -front_off_m - wall_thick_m
            y_wall_ext_south = l_nave_m + front_off_m + wall_thick_m
        else:
            # Cuarto INTERIOR: referenciado al paño interior de la nave
            x_wall_ext_west = 0.0
            x_wall_ext_east = w_nave_m
            y_wall_ext_north = 0.0
            y_wall_ext_south = l_nave_m

        painter.save()

        # Estilo de Cota Temporal Revit (Azul cian #0284C7)
        cota_color = QColor("#0284C7")
        cota_pen = QPen(cota_color, 1.5, Qt.PenStyle.SolidLine)
        cota_pen.setCosmetic(True)

        witness_pen = QPen(cota_color, 1.2, Qt.PenStyle.DashLine)
        witness_pen.setCosmetic(True)

        tick_pen = QPen(cota_color, 1.8, Qt.PenStyle.SolidLine)
        tick_pen.setCosmetic(True)

        font = QFont("Segoe UI", 8, QFont.Weight.Bold)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        painter.setFont(font)

        def draw_revit_dim_badge(cx_px, cy_px, text_val):
            """Dibuja la etiqueta tipo píldora Revit con fondo blanco y borde cian"""
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(text_val)
            th = fm.height()
            pad_x = 7.0
            pad_y = 3.0
            b_w = tw + pad_x * 2.0
            b_h = th + pad_y * 2.0
            b_rect = QRectF(cx_px - b_w / 2.0, cy_px - b_h / 2.0, b_w, b_h)

            painter.setPen(QPen(cota_color, 1.2))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawRoundedRect(b_rect, 4.0, 4.0)

            painter.setPen(cota_color)
            painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, text_val)

        def draw_slash_tick(px, py):
            """Dibuja la marca diagonal a 45 grados clásica de cota arquitectónica"""
            t_sz = 4.5
            painter.drawLine(QPointF(px - t_sz, py + t_sz), QPointF(px + t_sz, py - t_sz))

        def draw_grip_dot(px, py):
            """Dibuja el punto/grip de referencia en el paño"""
            painter.setPen(QPen(QColor("#FFFFFF"), 0.8))
            painter.setBrush(QBrush(cota_color))
            painter.drawEllipse(QPointF(px, py), 3.0, 3.0)

        # -------------------------------------------------------------
        # 1. COTA TEMPORAL EN X (Referenciada al Paño Exterior Este u Oeste de la nave)
        # -------------------------------------------------------------
        if rcx_m >= w_nave_m / 2.0:
            # Paño de referencia: Fachada Oriente (Paño Exterior Muro Este)
            x_ref_m = x_wall_ext_east
            x_target_m = rx_m if rx_m >= x_wall_ext_east else (rx_m + rw_m)
            dist_x_m = abs(x_target_m - x_ref_m)
            x_min_m = min(x_ref_m, x_target_m)
            x_max_m = max(x_ref_m, x_target_m)
        else:
            # Paño de referencia: Fachada Poniente (Paño Exterior Muro Oeste)
            x_ref_m = x_wall_ext_west
            x_target_m = (rx_m + rw_m) if (rx_m + rw_m <= x_wall_ext_west) else rx_m
            dist_x_m = abs(x_ref_m - x_target_m)
            x_min_m = min(x_ref_m, x_target_m)
            x_max_m = max(x_ref_m, x_target_m)

        # Altura en Y para la línea de cota horizontal
        y_dim_px = rcy_m * s
        x1_px = x_min_m * s
        x2_px = x_max_m * s

        if abs(x2_px - x1_px) >= 1.0:
            # Línea de cota horizontal
            painter.setPen(cota_pen)
            painter.drawLine(QPointF(x1_px, y_dim_px), QPointF(x2_px, y_dim_px))

            # Ticks en extremos
            painter.setPen(tick_pen)
            draw_slash_tick(x1_px, y_dim_px)
            draw_slash_tick(x2_px, y_dim_px)

            # Líneas testigo (Witness lines) y grip dots
            painter.setPen(witness_pen)
            if ry_m >= y_wall_ext_south:
                # Cuarto al Sur: testigo vertical desde paño exterior sur de nave hasta la cota
                painter.drawLine(QPointF(x_ref_m * s, y_wall_ext_south * s), QPointF(x_ref_m * s, y_dim_px + 6.0))
                draw_grip_dot(x_ref_m * s, y_wall_ext_south * s)
                painter.drawLine(QPointF(x_target_m * s, ry_m * s), QPointF(x_target_m * s, y_dim_px + 6.0))
                draw_grip_dot(x_target_m * s, ry_m * s)
            elif ry_m + rl_m <= y_wall_ext_north:
                # Cuarto al Norte: testigo vertical desde paño exterior norte de nave hasta la cota
                painter.drawLine(QPointF(x_ref_m * s, y_wall_ext_north * s), QPointF(x_ref_m * s, y_dim_px - 6.0))
                draw_grip_dot(x_ref_m * s, y_wall_ext_north * s)
                painter.drawLine(QPointF(x_target_m * s, (ry_m + rl_m) * s), QPointF(x_target_m * s, y_dim_px - 6.0))
                draw_grip_dot(x_target_m * s, (ry_m + rl_m) * s)
            else:
                # Cuarto al Este u Oeste: directamente alineado con la fachada
                draw_grip_dot(x_ref_m * s, y_dim_px)
                painter.drawLine(QPointF(x_ref_m * s, y_dim_px - 14.0), QPointF(x_ref_m * s, y_dim_px + 14.0))
                draw_grip_dot(x_target_m * s, y_dim_px)
                painter.drawLine(QPointF(x_target_m * s, y_dim_px - 14.0), QPointF(x_target_m * s, y_dim_px + 14.0))

            # Badge con valor numérico de cota X
            badge_x = (x1_px + x2_px) / 2.0
            draw_revit_dim_badge(badge_x, y_dim_px, f"{dist_x_m:.2f} m")

        # -------------------------------------------------------------
        # 2. COTA TEMPORAL EN Y (Referenciada al Paño Exterior Norte o Sur de la nave)
        # -------------------------------------------------------------
        if rcy_m >= l_nave_m / 2.0:
            # Paño de referencia: Fachada Sur (Paño Exterior Muro Sur)
            y_ref_m = y_wall_ext_south
            if ry_m >= y_wall_ext_south:
                y_target_m = ry_m
            elif ry_m + rl_m <= y_wall_ext_south:
                y_target_m = ry_m + rl_m
            else:
                y_target_m = ry_m
            dist_y_m = abs(y_target_m - y_ref_m)
            y_min_m = min(y_ref_m, y_target_m)
            y_max_m = max(y_ref_m, y_target_m)
        else:
            # Paño de referencia: Fachada Norte (Paño Exterior Muro Norte)
            y_ref_m = y_wall_ext_north
            if ry_m + rl_m <= y_wall_ext_north:
                y_target_m = ry_m + rl_m
            else:
                y_target_m = ry_m
            dist_y_m = abs(y_ref_m - y_target_m)
            y_min_m = min(y_ref_m, y_target_m)
            y_max_m = max(y_ref_m, y_target_m)

        # Ubicación horizontal de la línea de cota vertical en Y
        if rx_m >= x_wall_ext_east:
            x_dim_px = (rx_m + rw_m + 3.0) * s
        elif rx_m + rw_m <= x_wall_ext_west:
            x_dim_px = (rx_m - 3.0) * s
        else:
            x_dim_px = rcx_m * s

        y1_px = y_min_m * s
        y2_px = y_max_m * s

        if abs(y2_px - y1_px) >= 1.0:
            # Línea de cota vertical
            painter.setPen(cota_pen)
            painter.drawLine(QPointF(x_dim_px, y1_px), QPointF(x_dim_px, y2_px))

            # Ticks en extremos
            painter.setPen(tick_pen)
            draw_slash_tick(x_dim_px, y1_px)
            draw_slash_tick(x_dim_px, y2_px)

            # Líneas testigo y grip dots en Y
            painter.setPen(witness_pen)
            if rx_m >= x_wall_ext_east:
                # Cuarto al Este: testigo horizontal desde el paño exterior este hasta la cota
                painter.drawLine(QPointF(x_wall_ext_east * s, y_ref_m * s), QPointF(x_dim_px + 8.0, y_ref_m * s))
                draw_grip_dot(x_wall_ext_east * s, y_ref_m * s)
                painter.drawLine(QPointF((rx_m + rw_m) * s, y_target_m * s), QPointF(x_dim_px + 8.0, y_target_m * s))
                draw_grip_dot((rx_m + rw_m) * s, y_target_m * s)
            elif rx_m + rw_m <= x_wall_ext_west:
                # Cuarto al Oeste: testigo horizontal desde el paño exterior oeste hasta la cota
                painter.drawLine(QPointF(x_wall_ext_west * s, y_ref_m * s), QPointF(x_dim_px - 8.0, y_ref_m * s))
                draw_grip_dot(x_wall_ext_west * s, y_ref_m * s)
                painter.drawLine(QPointF(rx_m * s, y_target_m * s), QPointF(x_dim_px - 8.0, y_target_m * s))
                draw_grip_dot(rx_m * s, y_target_m * s)
            else:
                # Cuarto al Norte o Sur: testigo horizontal en paño exterior y cuarto
                painter.drawLine(QPointF(x_dim_px - 14.0, y_ref_m * s), QPointF(x_dim_px + 14.0, y_ref_m * s))
                draw_grip_dot(x_dim_px, y_ref_m * s)
                painter.drawLine(QPointF(x_dim_px - 14.0, y_target_m * s), QPointF(x_dim_px + 14.0, y_target_m * s))
                draw_grip_dot(x_dim_px, y_target_m * s)

            # Badge con valor numérico de cota Y
            badge_y = (y1_px + y2_px) / 2.0
            draw_revit_dim_badge(x_dim_px, badge_y, f"{dist_y_m:.2f} m")

        painter.restore()

    def _screen_to_world(self, screen_pos: QPointF) -> QPointF:
        """Convierte coordenadas de pantalla a metros del modelo"""
        center_x = self.width() / 2.0 + self.pan_offset.x()
        center_y = self.height() / 2.0 + self.pan_offset.y()
        dx = screen_pos.x() - center_x
        dy = screen_pos.y() - center_y
        if self.rotation_deg != 0:
            rad = -math.radians(self.rotation_deg)
            cos_r = math.cos(rad)
            sin_r = math.sin(rad)
            rx = dx * cos_r - dy * sin_r
            ry = dx * sin_r + dy * cos_r
        else:
            rx = dx
            ry = dy
        scale = max(0.001, self.scale_factor)
        w_m = self.warehouse.width_x if self.warehouse else 0.0
        l_m = self.warehouse.length_y if self.warehouse else 0.0
        x_m = rx / scale + (w_m / 2.0)
        y_m = ry / scale + (l_m / 2.0)
        return QPointF(x_m, y_m)

    def _world_to_screen(self, world_pos: QPointF) -> QPointF:
        """Convierte coordenadas del modelo en metros a coordenadas de pantalla"""
        w_m = self.warehouse.width_x if self.warehouse else 0.0
        l_m = self.warehouse.length_y if self.warehouse else 0.0
        scale = self.scale_factor
        rx = (world_pos.x() - w_m / 2.0) * scale
        ry = (world_pos.y() - l_m / 2.0) * scale
        if self.rotation_deg != 0:
            rad = math.radians(self.rotation_deg)
            cos_r = math.cos(rad)
            sin_r = math.sin(rad)
            dx = rx * cos_r - ry * sin_r
            dy = rx * sin_r + ry * cos_r
        else:
            dx = rx
            dy = ry
        center_x = self.width() / 2.0 + self.pan_offset.x()
        center_y = self.height() / 2.0 + self.pan_offset.y()
        return QPointF(center_x + dx, center_y + dy)

    def _update_snap_points(self):
        """Genera puntos magnéticos de referencia (Snaps) para Planta 2D:
        Esquinas del modelo, choques con ejes, columnas, cimentaciones, firmes modelados y planos DWG.
        """
        if not self.warehouse:
            self.measurement_tool.set_snap_points([], [])
            return

        pts = []
        segs = []
        seen = set()

        def add_pt(wx: float, wy: float, label: str):
            key = (round(wx, 3), round(wy, 3))
            if key not in seen:
                seen.add(key)
                pts.append((wx, wy, label))

        def add_seg(p1: tuple[float, float], p2: tuple[float, float], label: str):
            segs.append((p1, p2, label))

        w_m = float(self.warehouse.width_x)
        l_m = float(self.warehouse.length_y)
        grids = self.warehouse.calculate_grids()
        grids_x = grids.get("Grids_X", [])
        grids_y = grids.get("Grids_Y", [])

        is_tu = "tilt" in self.warehouse.wall_system.lower()
        if is_tu:
            lat_off = 0.0
            front_off = 0.0
        else:
            front_off = float(getattr(self.warehouse, 'front_grid_offset', 0.4572))
            lat_off = front_off

        wall_thick = float(getattr(self.warehouse, 'wall_thickness', 0.20))

        # Coordenadas perimetrales clave de muros (en espacio de modelo de la vista)
        # Nota: En pantalla 2D, Fachada Sur está en y = l_m, Fachada Norte en y = 0
        y_int_sur = l_m + front_off
        y_ext_sur = l_m + front_off + wall_thick
        y_int_norte = -front_off
        y_ext_norte = -front_off - wall_thick

        x_int_poniente = -lat_off
        x_ext_poniente = -lat_off - wall_thick
        x_int_oriente = w_m + lat_off
        x_ext_oriente = w_m + lat_off + wall_thick

        # Segmentos perimetrales exteriores de muros
        add_seg((x_ext_poniente, y_ext_norte), (x_ext_oriente, y_ext_norte), "Muro Norte Exterior")
        add_seg((x_ext_oriente, y_ext_norte), (x_ext_oriente, y_ext_sur), "Muro Oriente Exterior")
        add_seg((x_ext_oriente, y_ext_sur), (x_ext_poniente, y_ext_sur), "Muro Sur Exterior")
        add_seg((x_ext_poniente, y_ext_sur), (x_ext_poniente, y_ext_norte), "Muro Poniente Exterior")

        # ==============================================================
        # 1. CHOQUES CON LOS EJES
        # ==============================================================
        # A. Cruces de Ejes (Intersección Eje X con Eje Y)
        for gx in grids_x:
            wx = float(gx.coordinate)
            for gy in grids_y:
                # Eje A (coord 0) en Sur (y = l_m), avanzando hacia Norte
                wy = l_m - float(gy.coordinate)
                add_pt(wx, wy, f"Choque Eje {gx.name}-{gy.name}")

        # B. Choque de cada Eje X con Muro Sur y Muro Norte
        for gx in grids_x:
            wx = float(gx.coordinate)
            add_pt(wx, y_int_sur, f"Choque Eje {gx.name} con Muro Sur")
            add_pt(wx, y_ext_sur, f"Choque Eje {gx.name} Exterior Sur")
            add_pt(wx, y_int_norte, f"Choque Eje {gx.name} con Muro Norte")
            add_pt(wx, y_ext_norte, f"Choque Eje {gx.name} Exterior Norte")

        # C. Choque de cada Eje Y con Muro Poniente y Muro Oriente
        for gy in grids_y:
            wy = l_m - float(gy.coordinate)
            add_pt(x_int_poniente, wy, f"Choque Eje {gy.name} con Muro Poniente")
            add_pt(x_ext_poniente, wy, f"Choque Eje {gy.name} Exterior Poniente")
            add_pt(x_int_oriente, wy, f"Choque Eje {gy.name} con Muro Oriente")
            add_pt(x_ext_oriente, wy, f"Choque Eje {gy.name} Exterior Oriente")

        # ==============================================================
        # 2. ESQUINAS DEL MODELO
        # ==============================================================
        # A. Esquinas Exteriores del Edificio
        add_pt(x_ext_poniente, y_ext_sur, "Esquina Exterior SO")
        add_pt(x_ext_oriente, y_ext_sur, "Esquina Exterior SE")
        add_pt(x_ext_oriente, y_ext_norte, "Esquina Exterior NE")
        add_pt(x_ext_poniente, y_ext_norte, "Esquina Exterior NO")

        # B. Esquinas Interiores del Edificio
        add_pt(x_int_poniente, y_int_sur, "Esquina Interior SO")
        add_pt(x_int_oriente, y_int_sur, "Esquina Interior SE")
        add_pt(x_int_oriente, y_int_norte, "Esquina Interior NE")
        add_pt(x_int_poniente, y_int_norte, "Esquina Interior NO")

        # C. Esquinas de Columnas (Interiores y Perimetrales)
        col_w = float(getattr(self.warehouse, 'column_width', 0.50))
        col_d = float(getattr(self.warehouse, 'column_depth', 0.50))
        sec_w = float(getattr(self.warehouse, 'secondary_column_depth', 0.35))
        nx = len(grids_x)
        ny = len(grids_y)

        for i, gx in enumerate(grids_x):
            cx = float(gx.coordinate)
            is_edge_x = (i == 0 or i == nx - 1)
            for j, gy in enumerate(grids_y):
                cy = l_m - float(gy.coordinate)
                is_edge_y = (j == 0 or j == ny - 1)
                is_perimeter = is_edge_x or is_edge_y

                # Columnas en ejes son primarias (tanto interiores como perimetrales en ejes)
                cw = col_w
                cd = col_d
                hx = cw / 2.0
                hy = cd / 2.0
                lbl = f"Esquina Columna {gx.name}-{gy.name}"
                add_pt(cx - hx, cy - hy, lbl)
                add_pt(cx + hx, cy - hy, lbl)
                add_pt(cx + hx, cy + hy, lbl)
                add_pt(cx - hx, cy + hy, lbl)

        # D. Esquinas de Vanos y Aberturas (Puertas, Andenes, Cortinas, Ventanas)
        for op in getattr(self.warehouse, 'placed_wall_openings', []):
            facade = str(op.get("facade", "Sur")).strip().upper()
            dist = float(op.get("dist", 0.0))
            wm = float(op.get("width_m", 1.20))
            op_name = op.get("name") or op.get("opening_type", "Vano")

            if any(k in facade for k in ("SUR", "SOUTH")) or facade in ("A", "S"):
                x1 = dist - wm / 2.0
                x2 = dist + wm / 2.0
                add_pt(x1, y_ext_sur, f"Esquina Exterior {op_name}")
                add_pt(x2, y_ext_sur, f"Esquina Exterior {op_name}")
                add_pt(x1, y_int_sur, f"Esquina Interior {op_name}")
                add_pt(x2, y_int_sur, f"Esquina Interior {op_name}")
            elif any(k in facade for k in ("NORTE", "NORTH")):
                x1 = dist - wm / 2.0
                x2 = dist + wm / 2.0
                add_pt(x1, y_ext_norte, f"Esquina Exterior {op_name}")
                add_pt(x2, y_ext_norte, f"Esquina Exterior {op_name}")
                add_pt(x1, y_int_norte, f"Esquina Interior {op_name}")
                add_pt(x2, y_int_norte, f"Esquina Interior {op_name}")
            elif any(k in facade for k in ("PONIENTE", "OESTE", "WEST")) or facade in ("1", "W"):
                y1 = l_m - (dist - wm / 2.0)
                y2 = l_m - (dist + wm / 2.0)
                add_pt(x_ext_poniente, y1, f"Esquina Exterior {op_name}")
                add_pt(x_ext_poniente, y2, f"Esquina Exterior {op_name}")
                add_pt(x_int_poniente, y1, f"Esquina Interior {op_name}")
                add_pt(x_int_poniente, y2, f"Esquina Interior {op_name}")
            elif any(k in facade for k in ("ORIENTE", "ESTE", "EAST")):
                y1 = l_m - (dist - wm / 2.0)
                y2 = l_m - (dist + wm / 2.0)
                add_pt(x_ext_oriente, y1, f"Esquina Exterior {op_name}")
                add_pt(x_ext_oriente, y2, f"Esquina Exterior {op_name}")
                add_pt(x_int_oriente, y1, f"Esquina Interior {op_name}")
                add_pt(x_int_oriente, y2, f"Esquina Interior {op_name}")

        # ==============================================================
        # 3. CIMENTACIONES (Solo elementos modelados)
        # ==============================================================
        foundations_map = getattr(self.warehouse, 'column_foundations', {}) if self.warehouse else {}
        if foundations_map:
            cols = self.warehouse.calculate_columns() if self.warehouse else []
            for col in cols:
                cid = self.warehouse.get_column_id(col)
                cfg = foundations_map.get(cid)
                if not cfg:
                    continue
                cx = float(col.get("x", 0.0))
                cy = l_m - float(col.get("y", 0.0))
                ftype = cfg.get("type", "isolated")

                add_pt(cx, cy, f"Centro Cimentación {cid}")

                if ftype == "isolated":
                    bw = float(cfg.get("width_b", cfg.get("width", 2.50)))
                    bl = float(cfg.get("length_l", cfg.get("length", 2.50)))
                    hw = bw / 2.0
                    hl = bl / 2.0
                    add_pt(cx - hw, cy - hl, f"Esquina SO Zapata {cid}")
                    add_pt(cx + hw, cy - hl, f"Esquina SE Zapata {cid}")
                    add_pt(cx + hw, cy + hl, f"Esquina NE Zapata {cid}")
                    add_pt(cx - hw, cy + hl, f"Esquina NO Zapata {cid}")

                    if cfg.get("has_pedestal", True):
                        pw = float(cfg.get("pedestal_width", 0.60))
                        pl = float(cfg.get("pedestal_length", 0.60))
                        hpw = pw / 2.0
                        hpl = pl / 2.0
                        add_pt(cx - hpw, cy - hpl, f"Esquina Dado {cid}")
                        add_pt(cx + hpw, cy - hpl, f"Esquina Dado {cid}")
                        add_pt(cx + hpw, cy + hpl, f"Esquina Dado {cid}")
                        add_pt(cx - hpw, cy + hpl, f"Esquina Dado {cid}")

                elif ftype == "piles":
                    cw = float(cfg.get("cap_width", 2.20))
                    cl = float(cfg.get("cap_length", 2.20))
                    hcw = cw / 2.0
                    hcl = cl / 2.0
                    add_pt(cx - hcw, cy - hcl, f"Esquina Cabezal {cid}")
                    add_pt(cx + hcw, cy - hcl, f"Esquina Cabezal {cid}")
                    add_pt(cx + hcw, cy + hcl, f"Esquina Cabezal {cid}")
                    add_pt(cx - hcw, cy + hcl, f"Esquina Cabezal {cid}")

                    diam = float(cfg.get("pile_diameter", 0.60))
                    r_pile = diam / 2.0
                    p_cnt = int(cfg.get("pile_count", 4))
                    off_x = max(r_pile + 0.1, (cw / 2.0) - r_pile - 0.1)
                    off_y = max(r_pile + 0.1, (cl / 2.0) - r_pile - 0.1)
                    if p_cnt == 1:
                        add_pt(cx, cy, f"Centro Pilote {cid}")
                    elif p_cnt == 2:
                        add_pt(cx, cy - off_y * 0.6, f"Centro Pilote 1 {cid}")
                        add_pt(cx, cy + off_y * 0.6, f"Centro Pilote 2 {cid}")
                    elif p_cnt == 3:
                        add_pt(cx, cy - off_y * 0.7, f"Centro Pilote 1 {cid}")
                        add_pt(cx - off_x * 0.7, cy + off_y * 0.5, f"Centro Pilote 2 {cid}")
                        add_pt(cx + off_x * 0.7, cy + off_y * 0.5, f"Centro Pilote 3 {cid}")
                    else:
                        add_pt(cx - off_x, cy - off_y, f"Centro Pilote SO {cid}")
                        add_pt(cx + off_x, cy - off_y, f"Centro Pilote SE {cid}")
                        add_pt(cx - off_x, cy + off_y, f"Centro Pilote NO {cid}")
                        add_pt(cx + off_x, cy + off_y, f"Centro Pilote NE {cid}")

                elif ftype == "strip":
                    sw = float(cfg.get("strip_width", cfg.get("width", 1.50)))
                    hsw = sw / 2.0
                    add_pt(cx - hsw, cy - hsw, f"Esquina Zapata Corrida {cid}")
                    add_pt(cx + hsw, cy - hsw, f"Esquina Zapata Corrida {cid}")
                    add_pt(cx + hsw, cy + hsw, f"Esquina Zapata Corrida {cid}")
                    add_pt(cx - hsw, cy + hsw, f"Esquina Zapata Corrida {cid}")

        # Snaps de Cimentación de Muros (cuando está modelada)
        if getattr(self.warehouse, 'wall_foundation_modeled', False):
            fw = float(getattr(self.warehouse, 'wall_foundation_width', 1.20))
            half_fw = fw / 2.0
            add_pt(x_ext_poniente - half_fw, y_ext_sur + half_fw, "Esquina Exterior SO Zapata Muro")
            add_pt(x_ext_oriente + half_fw, y_ext_sur + half_fw, "Esquina Exterior SE Zapata Muro")
            add_pt(x_ext_oriente + half_fw, y_ext_norte - half_fw, "Esquina Exterior NE Zapata Muro")
            add_pt(x_ext_poniente - half_fw, y_ext_norte - half_fw, "Esquina Exterior NO Zapata Muro")

        # ==============================================================
        # 5. SNAPS DE FIRMES DE CONCRETO (MODELADOS Y BOCETOS)
        # ==============================================================
        firmes_list = self.warehouse.get_firmes() if hasattr(self.warehouse, 'get_firmes') else []
        if not firmes_list:
            pts_default = getattr(self.warehouse, 'custom_floor_points', [])
            if not pts_default:
                pts_default = self.warehouse.get_interior_wall_contour()
                if not pts_default:
                    pts_default = [[0.0, 0.0], [w_m, 0.0], [w_m, l_m], [0.0, l_m]]
            firmes_list = [{"id": "firme_1", "name": "Firme 1 (Nave Principal)", "points": pts_default}]

        for idx, f in enumerate(firmes_list):
            f_name = f.get("name", f"Firme {idx + 1}")
            f_pts = f.get("points", [])
            if not f_pts and f.get("id") == "firme_1":
                f_pts = getattr(self.warehouse, 'custom_floor_points', [])
                if not f_pts:
                    f_pts = self.warehouse.get_interior_wall_contour()
                    if not f_pts:
                        f_pts = [[0.0, 0.0], [w_m, 0.0], [w_m, l_m], [0.0, l_m]]

            n_fp = len(f_pts)
            if n_fp >= 2:
                for i in range(n_fp):
                    p_curr = f_pts[i]
                    p_next = f_pts[(i + 1) % n_fp]
                    px, py = float(p_curr[0]), float(p_curr[1])
                    nx, ny = float(p_next[0]), float(p_next[1])

                    # Vértices del contorno del firme
                    add_pt(px, py, f"Vértice {f_name}")

                    # Punto Medio de arista
                    mid_x = (px + nx) / 2.0
                    mid_y = (py + ny) / 2.0
                    add_pt(mid_x, mid_y, f"Punto Medio {f_name}")

                    # Puntos intermedios si el tramo es mayor a 4m
                    seg_len = math.hypot(nx - px, ny - py)
                    if seg_len > 4.0:
                        add_pt(px + (nx - px) / 3.0, py + (ny - py) / 3.0, f"1/3 Borde {f_name}")
                        add_pt(px + 2.0 * (nx - px) / 3.0, py + 2.0 * (ny - py) / 3.0, f"2/3 Borde {f_name}")

                    # Segmento de arista del firme para snap continuo sobre el borde
                    add_seg((px, py), (nx, ny), f"Borde {f_name}")

                # Centroide del firme
                try:
                    c_x = sum(float(p[0]) for p in f_pts) / float(n_fp)
                    c_y = sum(float(p[1]) for p in f_pts) / float(n_fp)
                    add_pt(c_x, c_y, f"Centro {f_name}")
                except Exception:
                    pass

        # Si hay un boceto de firme activo o trazado en pantalla
        if getattr(self, 'firme_traced_points', None):
            b_pts = self.firme_traced_points
            n_bp = len(b_pts)
            for i in range(n_bp):
                bp = b_pts[i]
                add_pt(float(bp[0]), float(bp[1]), f"Vértice Boceto {i + 1}")
                if n_bp >= 2:
                    bp_next = b_pts[(i + 1) % n_bp] if getattr(self, 'firme_is_trace_closed', False) else (b_pts[i + 1] if i + 1 < n_bp else None)
                    if bp_next:
                        mx = (float(bp[0]) + float(bp_next[0])) / 2.0
                        my = (float(bp[1]) + float(bp_next[1])) / 2.0
                        add_pt(mx, my, f"Punto Medio Boceto")
                        add_seg((float(bp[0]), float(bp[1])), (float(bp_next[0]), float(bp_next[1])), "Borde Boceto Firme")

        # ==============================================================
        # 6. SNAPS DE PLANO DWG IMPORTADO
        # ==============================================================
        if getattr(self, 'underlay_visible', True) and getattr(self, 'underlay_vectors', None) and getattr(self, 'underlay_type', '') == 'dwg':
            if getattr(self, '_dwg_snap_cache_dirty', True) or not hasattr(self, '_dwg_snap_points'):
                self._rebuild_dwg_snap_cache()
            for sx, sy, _, slbl in getattr(self, '_dwg_snap_points', []):
                add_pt(sx, sy, slbl)
            for s1, s2 in getattr(self, '_dwg_snap_segments', []):
                add_seg(s1, s2, "DWG: Línea")

        self.measurement_tool.set_snap_points(pts, segs)

    def mousePressEvent(self, event: QMouseEvent):
        self.setFocus()
        pos = event.position()
        
        # -1. Modo Editor de Ejes (Ajuste Particular de Ejes y Cotas Temporales)
        if getattr(self, 'is_grid_editor_active', False):
            if event.button() == Qt.MouseButton.LeftButton:
                # Comprobar clic en botón 'Finalizar' del banner
                if hasattr(self, 'grid_editor_finish_btn_rect') and self.grid_editor_finish_btn_rect.contains(pos):
                    self.stop_grid_editor()
                    return

                # Comprobar clic en pastilla de cota temporal
                for badge in getattr(self, 'temp_dim_hit_boxes', []):
                    if badge["rect"].contains(pos):
                        self._on_temp_dim_badge_clicked(badge)
                        return

                # Comprobar selección de eje
                hit = self._hit_test_grid(pos)
                if hit:
                    self.selected_grid_axis = hit
                    self.status_message_requested.emit(
                        f"Eje {hit[2]} seleccionado. Haga clic en la cota temporal azul para ajustar su medida.",
                        5000
                    )
                    self.update()
                    return
                else:
                    if self.selected_grid_axis is not None:
                        self.selected_grid_axis = None
                        self.update()
                        return
            elif event.button() == Qt.MouseButton.RightButton:
                if self.selected_grid_axis is not None:
                    self.selected_grid_axis = None
                    self.update()
                    return
                else:
                    self.stop_grid_editor()
                    return

        # -0.5 Modo Medición interactiva (con botón 'Medir' o atajo)
        if getattr(self, 'is_measuring_mode', False) and event.button() == Qt.MouseButton.LeftButton:
            world_pt = self._screen_to_world(pos)
            self._update_snap_points()
            self.measurement_tool.handle_right_click(world_pt, pos, self._world_to_screen, ctrl_pressed=True)
            self.update()
            return

        # 0. Selección interactiva de columnas en Modo Cimentación
        if getattr(self, 'is_cimentacion_mode_active', False) and event.button() == Qt.MouseButton.LeftButton:
            world_pt = self._screen_to_world(pos)
            cols = self.warehouse.calculate_columns() if self.warehouse else []
            best_col = None
            best_dist = 2.5
            l_y = float(getattr(self.warehouse, 'length_y', 60.0))
            for c in cols:
                # En coordenadas de pantalla/world_pt, Y crece hacia abajo: col_world_y = l_y - c['y']
                col_world_y = l_y - float(c.get('y', 0.0))
                d = math.hypot(world_pt.x() - float(c.get('x', 0.0)), world_pt.y() - col_world_y)
                if d < best_dist:
                    best_dist = d
                    best_col = c
            if best_col is not None:
                cid = self.warehouse.get_column_id(best_col)
                ctrl_pressed = bool(event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier))
                self.column_foundation_clicked.emit(cid, ctrl_pressed)
                self.update()
                return

        # 0.1 Trazado de perímetro de Nave o Firme (Restricción ORTHO y Snaps Magnéticos en Ejes)
        if getattr(self, 'tracing_mode', None):
            world_pt = self._screen_to_world(pos)
            wx, wy, _ = self._calc_constrained_trace_point(world_pt)
            is_firme = (getattr(self, 'tracing_target', 'nave') == 'firme')

            if event.button() == Qt.MouseButton.LeftButton:
                if self.tracing_mode == 'polyline':
                    if is_firme:
                        if len(self.firme_traced_points) >= 3:
                            d0 = math.hypot(wx - self.firme_traced_points[0][0], wy - self.firme_traced_points[0][1])
                            if d0 < 3.0 or (wx == self.firme_traced_points[0][0] and wy == self.firme_traced_points[0][1]):
                                self.firme_is_trace_closed = True
                                self.tracing_mode = None
                                self.unsetCursor()
                                area, perim = self._calc_firme_metrics(self.firme_traced_points)
                                self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
                                self.update()
                                return
                        self.firme_traced_points.append((wx, wy))
                        area, perim = self._calc_firme_metrics(self.firme_traced_points)
                        self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
                        self.update()
                        return
                    else:
                        if len(self.traced_points) >= 3:
                            d0 = math.hypot(wx - self.traced_points[0][0], wy - self.traced_points[0][1])
                            if d0 < 3.0 or (wx == self.traced_points[0][0] and wy == self.traced_points[0][1]):
                                self.is_trace_closed = True
                                self.tracing_mode = None
                                self.unsetCursor()
                                w, l = self._calc_traced_dims()
                                self.trace_updated.emit(self.traced_points, w, l)
                                self.update()
                                return
                        self.traced_points.append((wx, wy))
                        w, l = self._calc_traced_dims()
                        self.trace_updated.emit(self.traced_points, w, l)
                        self.update()
                        return

                elif self.tracing_mode == 'rectangle':
                    if self.rect_start_pt is None:
                        self.rect_start_pt = QPointF(wx, wy)
                        if is_firme:
                            self.firme_traced_points = [(wx, wy)]
                        else:
                            self.traced_points = [(wx, wy)]
                        self.update()
                        return
                    else:
                        self._finish_rect_trace(wx, wy)
                        return

                elif is_firme and self.tracing_mode in ('circle', 'polygon'):
                    if self.rect_start_pt is None:
                        self.rect_start_pt = QPointF(wx, wy)
                        self.update()
                        return
                    else:
                        cx, cy = self.rect_start_pt.x(), self.rect_start_pt.y()
                        radius = max(0.5, math.hypot(wx - cx, wy - cy))
                        num_sides = 32 if self.tracing_mode == 'circle' else 6
                        base_angle = math.atan2(wy - cy, wx - cx)
                        pts = []
                        for i in range(num_sides):
                            ang = base_angle + (2 * math.pi * i / num_sides)
                            pts.append((round(cx + radius * math.cos(ang), 3), round(cy + radius * math.sin(ang), 3)))
                        self.firme_traced_points = pts
                        self.firme_is_trace_closed = True
                        self.tracing_mode = None
                        self.rect_start_pt = None
                        self.unsetCursor()
                        area, perim = self._calc_firme_metrics(self.firme_traced_points)
                        self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
                        self.update()
                        return

                elif self.tracing_mode == 'arc':
                    if not hasattr(self, 'arc_pts') or self.arc_pts is None:
                        self.arc_pts = []
                    self.arc_pts.append((wx, wy))
                    if len(self.arc_pts) < 3:
                        if is_firme:
                            self.firme_traced_points = list(self.arc_pts)
                        else:
                            self.traced_points = list(self.arc_pts)
                        self.update()
                        return
                    else:
                        p1, p2, p3 = self.arc_pts[0], self.arc_pts[1], self.arc_pts[2]
                        # Generar arco suave aproximado
                        pts = [p1]
                        mid_x, mid_y = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
                        pts.extend([
                            (round((p1[0] + p3[0]) / 2.0, 3), round((p1[1] + p3[1]) / 2.0, 3)),
                            p3,
                            (round((p2[0] + p3[0]) / 2.0, 3), round((p2[1] + p3[1]) / 2.0, 3)),
                            p2
                        ])
                        if is_firme:
                            self.firme_traced_points = pts
                            self.firme_is_trace_closed = True
                            self.tracing_mode = None
                            self.arc_pts = []
                            self.unsetCursor()
                            area, perim = self._calc_firme_metrics(self.firme_traced_points)
                            self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
                            self.update()
                            return
                        else:
                            self.traced_points = pts
                            self.is_trace_closed = True
                            self.tracing_mode = None
                            self.rect_start_pt = None
                            self.unsetCursor()
                            w, l = self._calc_traced_dims()
                            self.trace_updated.emit(self.traced_points, w, l)
                            self.update()
                            return

            elif event.button() == Qt.MouseButton.RightButton:
                if is_firme:
                    if len(self.firme_traced_points) >= 3:
                        self.firme_is_trace_closed = True
                    self.tracing_mode = None
                    self.rect_start_pt = None
                    self.unsetCursor()
                    area, perim = self._calc_firme_metrics(self.firme_traced_points)
                    self.firme_trace_updated.emit(self.firme_traced_points, area, perim)
                    self.update()
                    return
                else:
                    if len(self.traced_points) >= 3:
                        self.is_trace_closed = True
                    self.tracing_mode = None
                    self.rect_start_pt = None
                    self.unsetCursor()
                    w, l = self._calc_traced_dims()
                    self.trace_updated.emit(self.traced_points, w, l)
                    self.update()
                    return

        # 1. Colocación interactiva activa por clic (para interiores o exteriores)
        if getattr(self, '_placement_room', None):
            if event.button() == Qt.MouseButton.LeftButton and self.warehouse:
                world_pt = self._screen_to_world(pos)
                sx = round(world_pt.x() * 2.0) / 2.0
                sy = round(world_pt.y() * 2.0) / 2.0
                new_room = dict(self._placement_room)
                shape = new_room.get("shape", "rectangle")
                is_int = new_room.get("is_interior", False) or getattr(self, 'interior_mode', False)
                if shape == "circle":
                    diam = float(new_room.get("diameter_m", new_room.get("width_m", 12.0)))
                    r_m = diam / 2.0
                    rx = round(sx - r_m, 2)
                    ry = round(sy - r_m, 2)
                    rw = diam
                    rl = diam
                    new_room["x_m"] = rx
                    new_room["y_m"] = ry
                    new_room["width_m"] = diam
                    new_room["length_m"] = diam
                    new_room["diameter_m"] = diam
                    new_room["shape"] = "circle"
                else:
                    w_m = float(new_room.get("width_m", 6.0))
                    l_m = float(new_room.get("length_m", 4.0))
                    rx = round(sx - w_m / 2.0, 2)
                    ry = round(sy - l_m / 2.0, 2)
                    rw = w_m
                    rl = l_m
                    new_room["x_m"] = rx
                    new_room["y_m"] = ry
                    new_room["width_m"] = w_m
                    new_room["length_m"] = l_m
                    new_room["shape"] = "rectangle"

                # Validación de Restricciones
                if is_int:
                    if not self.is_inside_warehouse(rx, ry, rw, rl):
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos interiores no pueden pasar del paño interior de los muros perimetrales.", 4500)
                        return
                    placed = self.warehouse.add_interior_room(new_room)
                    self.selected_interior_room_id = placed["id"]
                    self.cancel_click_placement()
                    self.interior_room_modified.emit()
                    self.update()
                    return
                else:
                    if self.intersects_warehouse(rx, ry, rw, rl):
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos exteriores no pueden pasar del paño exterior de los muros perimetrales.", 4500)
                        return
                    placed = self.warehouse.add_exterior_room(new_room)
                    self.selected_exterior_room_id = placed["id"]
                    self.cancel_click_placement()
                    self.exterior_room_modified.emit()
                    self.update()
                    return
            elif event.button() == Qt.MouseButton.RightButton:
                self.cancel_click_placement()
                return

        # 2. Selección / arrastre en Modo Interiores
        if getattr(self, 'interior_mode', False):
            if event.button() == Qt.MouseButton.LeftButton and self.warehouse:
                world_pt = self._screen_to_world(pos)
                clicked_room = None
                for room in reversed(getattr(self.warehouse, 'interior_rooms', [])):
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    rw = float(room.get("width_m", 0.0))
                    rl = float(room.get("length_m", 0.0))
                    if rx <= world_pt.x() <= rx + rw and ry <= world_pt.y() <= ry + rl:
                        clicked_room = room
                        break
                if clicked_room:
                    self.selected_interior_room_id = clicked_room.get("id")
                    self._dragging_room_id = clicked_room.get("id")
                    self._dragging_room_type = "interior"
                    self._dragging_room_offset = QPointF(world_pt.x() - rx, world_pt.y() - ry)
                    self.interior_room_selected.emit(self.selected_interior_room_id)
                    self.update()
                    return
                else:
                    self.selected_interior_room_id = None
                    self._dragging_room_id = None
                    self._dragging_room_type = None
                    self.interior_room_selected.emit("")
                    self.update()

        # 3. Selección / arrastre en Modo Interiores
        if getattr(self, 'interior_mode', False):
            if event.button() == Qt.MouseButton.LeftButton and self.warehouse:
                world_pt = self._screen_to_world(pos)
                clicked_room = None
                for room in reversed(getattr(self.warehouse, 'interior_rooms', [])):
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    rw = float(room.get("width_m", 0.0))
                    rl = float(room.get("length_m", 0.0))
                    if rx <= world_pt.x() <= rx + rw and ry <= world_pt.y() <= ry + rl:
                        clicked_room = room
                        break
                if clicked_room:
                    self.selected_interior_room_id = clicked_room.get("id")
                    self._dragging_room_id = clicked_room.get("id")
                    self._dragging_room_type = "interior"
                    self._dragging_room_offset = QPointF(world_pt.x() - rx, world_pt.y() - ry)
                    self.interior_room_selected.emit(self.selected_interior_room_id)
                    self.update()
                    return
                else:
                    self.selected_interior_room_id = None
                    self._dragging_room_id = None
                    self._dragging_room_type = None
                    self.interior_room_selected.emit("")
                    self.update()

        # 3. Selección / arrastre en Modo Exteriores
        if getattr(self, 'exterior_mode', False):
            if event.button() == Qt.MouseButton.LeftButton and self.warehouse:
                world_pt = self._screen_to_world(pos)
                clicked_room = None
                for room in reversed(getattr(self.warehouse, 'exterior_rooms', [])):
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    rw = float(room.get("width_m", 0.0))
                    rl = float(room.get("length_m", 0.0))
                    if room.get("shape") == "circle":
                        diam = float(room.get("diameter_m", rw))
                        rcx = rx + diam / 2.0
                        rcy = ry + diam / 2.0
                        if math.hypot(world_pt.x() - rcx, world_pt.y() - rcy) <= (diam / 2.0):
                            clicked_room = room
                            break
                    else:
                        if rx <= world_pt.x() <= rx + rw and ry <= world_pt.y() <= ry + rl:
                            clicked_room = room
                            break
                if clicked_room:
                    self.selected_exterior_room_id = clicked_room.get("id")
                    self._dragging_room_id = clicked_room.get("id")
                    self._dragging_room_type = "exterior"
                    self._dragging_room_offset = QPointF(world_pt.x() - rx, world_pt.y() - ry)
                    self.exterior_room_selected.emit(self.selected_exterior_room_id)
                    self.update()
                    return
                else:
                    self.selected_exterior_room_id = None
                    self._dragging_room_id = None
                    self._dragging_room_type = None
                    self.exterior_room_selected.emit("")
                    self.update()

        # 3.5 Herramientas de Dibujo Interactivas (Región, Línea, Texto)
        if getattr(self, 'active_draw_tool', None) and self.warehouse:
            world_pt = self._screen_to_world(pos)
            snap = self._find_dwg_snap(world_pt.x(), world_pt.y(), max(0.40, 18.0 / max(0.001, self.scale_factor)))
            if snap:
                wx = round(snap[0], 3)
                wy = round(snap[1], 3)
            else:
                wx = round(world_pt.x(), 2)
                wy = round(world_pt.y(), 2)

            if event.button() == Qt.MouseButton.LeftButton:
                cur_tool = self.active_draw_tool
                if cur_tool == "text":
                    annot = {
                        "type": "text",
                        "points": [[wx, wy]],
                        "text": getattr(self, 'draw_text_value', '') or "Nota técnica",
                        "text_type": getattr(self, 'draw_text_type', 'HMO_2.50mm_Arial Narrow_W0.85_Opaco'),
                        "text_size": 2.50,
                        "color": getattr(self, 'draw_color', '#E65A28'),
                        "shared_to_sheet": False
                    }
                    created = self.warehouse.add_drawing_annotation(annot)
                    self.selected_annotation_id = created["id"]
                    self.annotation_added.emit(created)
                    self.annotation_selected.emit(created["id"])
                    self.update()
                    return

                elif cur_tool == "line":
                    if self.draw_start_pt is None:
                        self.draw_start_pt = QPointF(wx, wy)
                        self.draw_current_pt = QPointF(wx, wy)
                        self.update()
                        return
                    else:
                        p1 = self.draw_start_pt
                        cur_shape = getattr(self, 'draw_shape', 'line')
                        if cur_shape == "rect":
                            x1, y1 = p1.x(), p1.y()
                            x2, y2 = wx, wy
                            pts = [
                                [round(x1, 2), round(y1, 2)],
                                [round(x2, 2), round(y1, 2)],
                                [round(x2, 2), round(y2, 2)],
                                [round(x1, 2), round(y2, 2)],
                                [round(x1, 2), round(y1, 2)]
                            ]
                        elif cur_shape == "circle":
                            radius = math.hypot(wx - p1.x(), wy - p1.y())
                            pts = [
                                [round(p1.x() + radius * math.cos(i * 2 * math.pi / 36), 2),
                                 round(p1.y() + radius * math.sin(i * 2 * math.pi / 36), 2)]
                                for i in range(37)
                            ]
                        elif cur_shape == "polygon":
                            radius = math.hypot(wx - p1.x(), wy - p1.y())
                            base_ang = math.atan2(wy - p1.y(), wx - p1.x())
                            pts = [
                                [round(p1.x() + radius * math.cos(base_ang + i * 2 * math.pi / 6), 2),
                                 round(p1.y() + radius * math.sin(base_ang + i * 2 * math.pi / 6), 2)]
                                for i in range(7)
                            ]
                        else:
                            pts = [[round(p1.x(), 2), round(p1.y(), 2)], [wx, wy]]

                        annot = {
                            "type": "line",
                            "points": pts,
                            "shape": cur_shape,
                            "text": getattr(self, 'draw_text_value', '') or "Línea de detalle",
                            "color": getattr(self, 'draw_color', '#E65A28'),
                            "line_style": getattr(self, 'draw_line_style', 'HMO_Continua_1_Black'),
                            "has_arrow": getattr(self, 'draw_has_arrow', False) if cur_shape == "line" else False,
                            "shared_to_sheet": False
                        }
                        created = self.warehouse.add_drawing_annotation(annot)
                        self.draw_start_pt = None
                        self.draw_current_pt = None
                        self.selected_annotation_id = created["id"]
                        self.annotation_added.emit(created)
                        self.annotation_selected.emit(created["id"])
                        self.update()
                        return

                elif cur_tool == "region":
                    if self.draw_start_pt is None:
                        self.draw_start_pt = QPointF(wx, wy)
                        self.draw_current_pt = QPointF(wx, wy)
                        self.update()
                        return
                    else:
                        p1 = self.draw_start_pt
                        cur_shape = getattr(self, 'draw_shape', 'rect')
                        if cur_shape == "circle":
                            radius = math.hypot(wx - p1.x(), wy - p1.y())
                            pts = [
                                [round(p1.x() + radius * math.cos(i * 2 * math.pi / 36), 2),
                                 round(p1.y() + radius * math.sin(i * 2 * math.pi / 36), 2)]
                                for i in range(36)
                            ]
                        elif cur_shape == "polygon":
                            radius = math.hypot(wx - p1.x(), wy - p1.y())
                            base_ang = math.atan2(wy - p1.y(), wx - p1.x())
                            pts = [
                                [round(p1.x() + radius * math.cos(base_ang + i * 2 * math.pi / 6), 2),
                                 round(p1.y() + radius * math.sin(base_ang + i * 2 * math.pi / 6), 2)]
                                for i in range(6)
                            ]
                        else: # rect or line boundary
                            x_min = min(p1.x(), wx)
                            x_max = max(p1.x(), wx)
                            y_min = min(p1.y(), wy)
                            y_max = max(p1.y(), wy)
                            pts = [
                                [round(x_min, 2), round(y_min, 2)],
                                [round(x_max, 2), round(y_min, 2)],
                                [round(x_max, 2), round(y_max, 2)],
                                [round(x_min, 2), round(y_max, 2)]
                            ]

                        annot = {
                            "type": "region",
                            "points": pts,
                            "shape": cur_shape,
                            "text": getattr(self, 'draw_text_value', '') or "Región de Relleno",
                            "color": getattr(self, 'draw_color', '#E65A28'),
                            "region_type": getattr(self, 'draw_region_type', 'HMO_DIAGONAL CROSSHATCH (COARSE)'),
                            "line_style": getattr(self, 'draw_line_style', 'HMO_Continua_1_Black'),
                            "shared_to_sheet": False
                        }
                        created = self.warehouse.add_drawing_annotation(annot)
                        self.draw_start_pt = None
                        self.draw_current_pt = None
                        self.selected_annotation_id = created["id"]
                        self.annotation_added.emit(created)
                        self.annotation_selected.emit(created["id"])
                        self.update()
                        return

            elif event.button() == Qt.MouseButton.RightButton:
                if self.draw_start_pt is not None:
                    self.draw_start_pt = None
                    self.draw_current_pt = None
                    self.update()
                    return

        # Selección de anotaciones si se hace clic izquierdo (sin herramienta activa)
        if event.button() == Qt.MouseButton.LeftButton and self.warehouse and hasattr(self.warehouse, 'drawing_annotations'):
            world_pt = self._screen_to_world(pos)
            hit_annot = self._hit_test_annotation(world_pt)
            if hit_annot:
                self.selected_annotation_id = hit_annot["id"]
                self.annotation_selected.emit(hit_annot["id"])
                self.update()
                return
            elif getattr(self, 'selected_annotation_id', None) is not None:
                self.selected_annotation_id = None
                self.annotation_selected.emit("")
                self.update()

        ctrl_pressed = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if event.button() == Qt.MouseButton.RightButton:
            world_pt = self._screen_to_world(pos)
            self._update_snap_points()
            is_measuring = getattr(self, 'is_measuring_mode', False) or self.measurement_tool.is_active()
            snap_active = True if is_measuring else ctrl_pressed
            self.measurement_tool.handle_right_click(world_pt, pos, self._world_to_screen, ctrl_pressed=snap_active)
            self.update()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            if getattr(self, 'is_moving_underlay', False):
                self.underlay_is_dragging = True
                self.underlay_drag_last_pos = pos
                return

        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.is_panning = True
            self.last_mouse_pos = event.position()

    def mouseMoveEvent(self, event: QMouseEvent):
        # Actualización de rubberband en trazado de anotación/dibujo
        if getattr(self, 'draw_start_pt', None) is not None:
            self.draw_current_pt = self._screen_to_world(event.position())
            self.update()
            if not self.is_panning:
                return

        # Hover interactivo en Modo Editor de Ejes
        if getattr(self, 'is_grid_editor_active', False) and not self.is_panning:
            cur_pos = event.position()
            if hasattr(self, 'grid_editor_finish_btn_rect') and self.grid_editor_finish_btn_rect.contains(cur_pos):
                self.setCursor(Qt.CursorShape.PointingHandCursor)
                return
            is_over_badge = any(b["rect"].contains(cur_pos) for b in getattr(self, 'temp_dim_hit_boxes', []))
            if is_over_badge:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
                return
            hit_axis = self._hit_test_grid(cur_pos)
            if hit_axis != self.hovered_grid_axis:
                self.hovered_grid_axis = hit_axis
                self.update()
            if hit_axis:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.CrossCursor)
            return

        # Hover interactivo en Modo Cimentación
        if getattr(self, 'is_cimentacion_mode_active', False) and not self.is_panning:
            cur_pos = event.position()
            world_pt = self._screen_to_world(cur_pos)
            cols = self.warehouse.calculate_columns() if self.warehouse else []
            l_y = float(getattr(self.warehouse, 'length_y', 60.0))
            is_over_col = any(math.hypot(world_pt.x() - float(c.get('x', 0.0)), world_pt.y() - (l_y - float(c.get('y', 0.0)))) < 2.5 for c in cols)
            if is_over_col:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

        # Actualización de cursor en trazado de nave
        if getattr(self, 'tracing_mode', None):
            self.tracing_cursor_world = self._screen_to_world(event.position())
            self.update()
            if not self.is_panning:
                return

        # Actualización de cursor en herramientas de dibujo interactivas
        if getattr(self, 'active_draw_tool', None):
            world_pt = self._screen_to_world(event.position())
            snap = self._find_dwg_snap(world_pt.x(), world_pt.y(), max(0.20, 26.0 / max(0.001, self.scale_factor)))
            if snap:
                self.draw_current_pt = QPointF(snap[0], snap[1])
                self.draw_snap_lbl = snap[2]
            else:
                self.draw_current_pt = world_pt
                self.draw_snap_lbl = None
            self.update()
            if not self.is_panning:
                return

        # Hover y visualización magnética de Snaps DWG en planta cuando no hay herramienta activa
        if not self.is_panning and getattr(self, 'underlay_vectors', None) and getattr(self, 'underlay_visible', True):
            if not getattr(self, 'tracing_mode', None) and not getattr(self, 'active_draw_tool', None) and not getattr(self, 'is_measuring_mode', False) and not getattr(self, '_dragging_room_id', None):
                world_pt = self._screen_to_world(event.position())
                snap = self._find_dwg_snap(world_pt.x(), world_pt.y(), max(0.20, 26.0 / max(0.001, self.scale_factor)))
                prev_snap = getattr(self, 'hover_dwg_snap', None)
                if snap != prev_snap:
                    self.hover_dwg_snap = snap
                    self.update()
            elif getattr(self, 'hover_dwg_snap', None) is not None:
                self.hover_dwg_snap = None
                self.update()
        # Actualización de ghost de colocación
        if getattr(self, '_placement_room', None):
            world_pt = self._screen_to_world(event.position())
            sx = round(world_pt.x() * 2.0) / 2.0
            sy = round(world_pt.y() * 2.0) / 2.0
            self._placement_ghost_pos = QPointF(sx, sy)
            self.update()
            return

        # Arrastre de cuarto colocado
        if getattr(self, '_dragging_room_id', None) and (event.buttons() & Qt.MouseButton.LeftButton) and self.warehouse:
            world_pt = self._screen_to_world(event.position())
            raw_x = world_pt.x() - self._dragging_room_offset.x()
            raw_y = world_pt.y() - self._dragging_room_offset.y()
            new_x = round(raw_x * 4.0) / 4.0
            new_y = round(raw_y * 4.0) / 4.0

            if getattr(self, '_dragging_room_type', 'exterior') == 'interior':
                cur_room = self.warehouse.get_interior_room(self._dragging_room_id)
                if cur_room:
                    rw = float(cur_room.get("width_m", 6.0))
                    rl = float(cur_room.get("length_m", 4.0))
                    # Obtener los límites del paño interior de los muros perimetrales
                    int_fn = getattr(self.warehouse, 'get_interior_wall_contour', None)
                    pts = int_fn() if callable(int_fn) else []
                    if pts:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        xmin_int, xmax_int = min(xs), max(xs)
                        ymin_int, ymax_int = min(ys), max(ys)
                    else:
                        xmin_int, xmax_int = 0.0, float(self.warehouse.width_x)
                        ymin_int, ymax_int = 0.0, float(self.warehouse.length_y)

                    # Snapping magnético inteligente al paño interior de los muros
                    snap_d = 0.35
                    # Snap Poniente (paño interior izquierdo)
                    if abs(new_x - xmin_int) < snap_d:
                        new_x = xmin_int
                    # Snap Oriente (paño interior derecho)
                    elif abs((new_x + rw) - xmax_int) < snap_d:
                        new_x = xmax_int - rw
                    # Snap Norte (paño interior superior)
                    if abs(new_y - ymin_int) < snap_d:
                        new_y = ymin_int
                    # Snap Sur (paño interior inferior)
                    elif abs((new_y + rl) - ymax_int) < snap_d:
                        new_y = ymax_int - rl

                    # Clamping estricto al paño interior de los muros
                    clamped_x = max(xmin_int, min(new_x, xmax_int - rw))
                    clamped_y = max(ymin_int, min(new_y, ymax_int - rl))

                    if not self.is_inside_warehouse(clamped_x, clamped_y, rw, rl):
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos interiores no pueden pasar del paño interior de los muros.", 1500)
                        return

                    self.warehouse.update_interior_room(self._dragging_room_id, {"x_m": clamped_x, "y_m": clamped_y})
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    self.update()
                    return
            else:
                cur_room = self.warehouse.get_exterior_room(self._dragging_room_id)
                if cur_room:
                    rw = float(cur_room.get("width_m", 3.0))
                    rl = float(cur_room.get("length_m", 2.5))

                    # Snapping magnético inteligente al paño exterior de los muros perimetrales
                    ext_fn = getattr(self.warehouse, 'get_exterior_wall_contour', None)
                    if callable(ext_fn):
                        pts = ext_fn()
                        if len(pts) == 4:
                            xs = [p[0] for p in pts]
                            ys = [p[1] for p in pts]
                            xmin_ext, xmax_ext = min(xs), max(xs)
                            ymin_ext, ymax_ext = min(ys), max(ys)
                            snap_d = 0.35
                            # Snap Poniente (lado exterior izquierdo)
                            if abs((new_x + rw) - xmin_ext) < snap_d:
                                new_x = xmin_ext - rw
                            # Snap Oriente (lado exterior derecho)
                            elif abs(new_x - xmax_ext) < snap_d:
                                new_x = xmax_ext
                            # Snap Norte (lado exterior superior)
                            if abs((new_y + rl) - ymin_ext) < snap_d:
                                new_y = ymin_ext - rl
                            # Snap Sur (lado exterior inferior)
                            elif abs(new_y - ymax_ext) < snap_d:
                                new_y = ymax_ext

                    # Restricción: No puede penetrar el paño exterior de los muros
                    if not self.intersects_warehouse(new_x, new_y, rw, rl):
                        self.warehouse.update_exterior_room(self._dragging_room_id, {"x_m": new_x, "y_m": new_y})
                        self.setCursor(Qt.CursorShape.ClosedHandCursor)
                        self.update()
                        return
                    else:
                        self.status_message_requested.emit("🚫 Restricción: Los cuartos exteriores no pueden pasar del paño exterior de los muros perimetrales.", 2000)
                        return

        # Hover interactivo en modo Interiores o Exteriores
        if not (event.buttons() & Qt.MouseButton.LeftButton) and not getattr(self, '_placement_room', None):
            world_pt = self._screen_to_world(event.position())
            hover_element = False
            if getattr(self, 'interior_mode', False) and self.warehouse:
                for room in getattr(self.warehouse, 'interior_rooms', []):
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    rw = float(room.get("width_m", 0.0))
                    rl = float(room.get("length_m", 0.0))
                    if rx <= world_pt.x() <= rx + rw and ry <= world_pt.y() <= ry + rl:
                        hover_element = True
                        break
            elif getattr(self, 'exterior_mode', False) and self.warehouse:
                for room in getattr(self.warehouse, 'exterior_rooms', []):
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    rw = float(room.get("width_m", 0.0))
                    rl = float(room.get("length_m", 0.0))
                    if room.get("shape") == "circle":
                        diam = float(room.get("diameter_m", rw))
                        rcx = rx + diam / 2.0
                        rcy = ry + diam / 2.0
                        if math.hypot(world_pt.x() - rcx, world_pt.y() - rcy) <= (diam / 2.0):
                            hover_element = True
                            break
                    else:
                        if rx <= world_pt.x() <= rx + rw and ry <= world_pt.y() <= ry + rl:
                            hover_element = True
                            break
            if hover_element:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            elif not getattr(self, 'is_editing_underlay', False):
                self.unsetCursor()

        # Arrastre de plano importado
        if (getattr(self, 'is_editing_underlay', False) or getattr(self, 'is_moving_underlay', False)) and getattr(self, 'underlay_is_dragging', False):
            cur_pos = event.position()
            world_cur = self._screen_to_world(cur_pos)
            world_prev = self._screen_to_world(self.underlay_drag_last_pos)
            delta = world_cur - world_prev

            if getattr(self, 'edit_mode', 'move') in ('move', 'copy', None):
                active_idx = getattr(self, 'active_copy_index', -1)
                copies = getattr(self, 'underlay_copies', [])
                if 0 <= active_idx < len(copies):
                    cur_o = copies[active_idx]["offset"]
                    copies[active_idx]["offset"] = QPointF(cur_o.x() + delta.x(), cur_o.y() + delta.y())
                else:
                    self.underlay_offset = QPointF(self.underlay_offset.x() + delta.x(), self.underlay_offset.y() + delta.y())
            elif getattr(self, 'edit_mode', '') == 'scale':
                scale_delta = (delta.x() - delta.y()) * 0.015
                new_s = max(0.1, min(10.0, getattr(self, 'underlay_scale_factor', 1.0) + scale_delta))
                self.underlay_scale_factor = round(new_s, 2)
                self._update_scale_buttons_text()

            self.underlay_drag_last_pos = cur_pos
            self.update()
            return

        if self.is_panning:
            delta = event.position() - self.last_mouse_pos
            self.pan_offset += delta
            self.last_mouse_pos = event.position()
            self.update()
        else:
            self._update_snap_points()
            world_pt = self._screen_to_world(event.position())
            ctrl_pressed = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            is_measuring = getattr(self, 'is_measuring_mode', False) or self.measurement_tool.is_active()
            self.measurement_tool.handle_mouse_move(world_pt, event.position(), self._world_to_screen, ctrl_pressed=ctrl_pressed, force_snap=is_measuring)
            self.update()

    def leaveEvent(self, event):
        if getattr(self, 'hover_dwg_snap', None) is not None:
            self.hover_dwg_snap = None
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        # Arrastre y soltado para trazado de rectángulo (si se arrastra y suelta el ratón)
        if event.button() == Qt.MouseButton.LeftButton and getattr(self, 'tracing_mode', None) == 'rectangle' and getattr(self, 'rect_start_pt', None) is not None:
            world_pt = self._screen_to_world(event.position())
            wx, wy, _ = self._calc_constrained_trace_point(world_pt)
            p1 = self.rect_start_pt
            if math.hypot(wx - p1.x(), wy - p1.y()) > 1.5:
                self._finish_rect_trace(wx, wy)
                return

        if getattr(self, '_dragging_room_id', None):
            is_interior_drag = (getattr(self, '_dragging_room_type', None) == 'interior')
            self._dragging_room_id = None
            self._dragging_room_type = None
            if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            if is_interior_drag:
                self.interior_room_modified.emit()
            else:
                self.exterior_room_modified.emit()
            self.update()

        if event.button() == Qt.MouseButton.LeftButton and getattr(self, 'underlay_is_dragging', False):
            self.underlay_is_dragging = False
            return
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.is_panning = False

    def keyPressEvent(self, event):
        # Atajo Ctrl+Z: Deshacer (Vértice trazado o Acción anterior)
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Z:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.redo_requested.emit()
            else:
                f_pts = getattr(self, 'firme_traced_points', None)
                if f_pts and len(f_pts) > 0 and not getattr(self, 'firme_is_trace_closed', False):
                    self.undo_last_firme_point()
                elif getattr(self, 'traced_points', None) and len(self.traced_points) > 0 and not getattr(self, 'is_trace_closed', False):
                    self.undo_last_point()
                else:
                    self.undo_requested.emit()
            event.accept()
            return

        # Atajo Ctrl+Y: Rehacer
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Y:
            self.redo_requested.emit()
            event.accept()
            return

        if event.key() == Qt.Key.Key_R:
            # Tecla R: Girar 90 grados cuarto seleccionado
            if getattr(self, 'exterior_mode', False) and self.selected_exterior_room_id and self.warehouse:
                room = self.warehouse.get_exterior_room(self.selected_exterior_room_id)
                if room and room.get("shape") != "circle":
                    ow = float(room.get("width_m", 3.0))
                    ol = float(room.get("length_m", 2.5))
                    nw = ol
                    nl = ow
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    if not self.intersects_warehouse(rx, ry, nw, nl):
                        self.warehouse.update_exterior_room(self.selected_exterior_room_id, {"width_m": nw, "length_m": nl})
                        self.exterior_room_modified.emit()
                        self.update()
                    else:
                        self.status_message_requested.emit("🚫 Al girar, el cuarto exterior invadiría la nave.", 3500)
                return

            if getattr(self, 'interior_mode', False) and self.selected_interior_room_id and self.warehouse:
                room = self.warehouse.get_interior_room(self.selected_interior_room_id)
                if room:
                    ow = float(room.get("width_m", 6.0))
                    ol = float(room.get("length_m", 4.0))
                    nw = ol
                    nl = ow
                    rx = float(room.get("x_m", 0.0))
                    ry = float(room.get("y_m", 0.0))
                    wn = float(self.warehouse.width_x)
                    ln = float(self.warehouse.length_y)
                    adj_x = max(0.0, min(rx, wn - nw))
                    adj_y = max(0.0, min(ry, ln - nl))
                    self.warehouse.update_interior_room(self.selected_interior_room_id, {"width_m": nw, "length_m": nl, "x_m": adj_x, "y_m": adj_y})
                    self.interior_room_modified.emit()
                    self.update()
                return

        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            # Supr/Delete: Eliminar anotación seleccionada
            if getattr(self, 'selected_annotation_id', None) and self.warehouse and hasattr(self.warehouse, 'drawing_annotations'):
                aid = self.selected_annotation_id
                self.warehouse.remove_drawing_annotation(aid)
                self.selected_annotation_id = None
                self.annotation_selected.emit("")
                self.annotation_modified.emit()
                self.update()
                return
            # Supr/Delete: Eliminar cuarto seleccionado
            if getattr(self, 'exterior_mode', False) and self.selected_exterior_room_id and self.warehouse:
                self.warehouse.remove_exterior_room(self.selected_exterior_room_id)
                self.selected_exterior_room_id = None
                self.exterior_room_modified.emit()
                self.update()
                return
            if getattr(self, 'interior_mode', False) and self.selected_interior_room_id and self.warehouse:
                self.warehouse.remove_interior_room(self.selected_interior_room_id)
                self.selected_interior_room_id = None
                self.interior_room_modified.emit()
                self.update()
                return

        if event.key() == Qt.Key.Key_Escape:
            if getattr(self, 'draw_start_pt', None) is not None:
                self.draw_start_pt = None
                self.draw_current_pt = None
                self.update()
                return
            if getattr(self, 'is_grid_editor_active', False):
                if getattr(self, 'selected_grid_axis', None) is not None:
                    self.selected_grid_axis = None
                    self.update()
                    return
                else:
                    self.stop_grid_editor()
                    return
            if getattr(self, '_placement_room', None):
                self.cancel_click_placement()
                return
            if getattr(self, 'is_editing_underlay', False) or getattr(self, 'is_moving_underlay', False):
                self.stop_editing_underlay()
                return
            if getattr(self, 'is_measuring_mode', False) or self.measurement_tool.is_active():
                self.measurement_tool.clear()
                if getattr(self, 'is_measuring_mode', False):
                    self.is_measuring_mode = False
                    if hasattr(self, 'btn_measure'):
                        self.btn_measure.setChecked(False)
                    self._update_toolbar_style()
                    self.unsetCursor()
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

            # Background adaptativo según tema (Light / Dark)
            is_light = getattr(self, 'is_light', True)
            bg_col = QColor("#FFFFFF") if is_light else QColor("#13141a")
            painter.fillRect(self.rect(), bg_col)

            # Draw subtle background grid
            if getattr(self, 'show_background_grid', True):
                self._draw_background_grid(painter)

            if not self.warehouse:
                painter.setPen(QColor("#64748b"))
                painter.setFont(QFont("Segoe UI", 14))
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No hay modelo de nave cargado")
                return

            # World transform (Center-anchored with rotation)
            painter.save()
            center_x = self.width() / 2.0 + self.pan_offset.x()
            center_y = self.height() / 2.0 + self.pan_offset.y()
            painter.translate(center_x, center_y)
            painter.rotate(self.rotation_deg)

            w_px = self.warehouse.width_x * self.scale_factor
            l_px = self.warehouse.length_y * self.scale_factor
            painter.translate(-w_px / 2.0, -l_px / 2.0)

            if getattr(self, 'is_roof_mode', False):
                self._draw_roof_elements(painter)
                # Anotaciones de dibujo en vista de cubierta preliminar
                self._draw_drawing_annotations(painter, only_shared=False)
                painter.restore()
                self._draw_overlay(painter)
                self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
                return

            # Vista preliminar dedicada de Cimentación
            if getattr(self, 'is_foundation_mode', False):
                self._draw_slab(painter)
                if getattr(self, 'show_grids', True):
                    self._draw_grids(painter)
                self._draw_walls(painter)
                self._draw_foundations(painter)
                self._draw_columns(painter)
                if getattr(self, 'show_dimensions', True):
                    self._draw_dimensions(painter)
                painter.restore()
                self._draw_overlay(painter)
                self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
                return

            # 1. Floor slab fill
            self._draw_slab(painter)

            # 1.2 Plano importado de fondo (DWG o PDF)
            if getattr(self, 'underlay_visible', True) and (getattr(self, 'underlay_image', None) or getattr(self, 'underlay_vectors', None)):
                self._draw_underlay(painter)

            # 1.5 Emergency Door 40m Coverage Radii (Normativa: estrictamente recortado al interior de la nave)
            if getattr(self, 'show_emergency_radius', True):
                self._draw_emergency_door_radii(painter)

            # 2. Structural Grids (Ejes)
            if getattr(self, 'show_grids', True):
                self._draw_grids(painter)

            # 2.5 Cuartos interiores (cuerpo, relleno y contorno debajo de muros estructurales y columnas)
            self._draw_interior_rooms(painter)

            # 3. Perimeter walls & tilt-up joints
            self._draw_walls(painter)

            # 4. Columns (Primary and Secondary)
            self._draw_columns(painter)

            # 5. Docks & Openings
            self._draw_openings(painter)

            # 5.5 Cuartos exteriores
            self._draw_exterior_rooms(painter)

            # 5.6 Indicador de selección de cuarto interior
            self._draw_interior_room_selection(painter)

            # 6. Dimensions (Cotas)
            if getattr(self, 'show_dimensions', True):
                self._draw_dimensions(painter)

            # 7. Facade Orientation Labels (Eliminados segun requerimiento de plano)
            # self._draw_facade_labels(painter)

            # 7.1 Cortes de Seccion Oficiales Revit (1/A300 y 2/A300)
            if getattr(self, 'show_sections', True):
                self._draw_revit_section_marks(painter)

            # 7.2 Simbolos de Elevacion Oficiales Revit (1/A200, 2/A200, 3/A200, 4/A200)
            if getattr(self, 'show_elevations', True):
                self._draw_revit_elevation_marks(painter)

            # 8. Cotas temporales Revit para cuartos exteriores (SIEMPRE POR ENCIMA DE TODO)
            self._draw_temporary_dimensions(painter)

            # 9. Capa de trazado interactivo de perímetro de Nave
            self._draw_tracing_layer(painter)

            # 9.5 Capa de trazado manual de Firme (By Sketch)
            self._draw_firme_tracing_layer(painter)

            # 9.6 Snap hover interactivo sobre DWG en tiempo real cuando no hay trazado activo
            if getattr(self, 'hover_dwg_snap', None) and not getattr(self, 'tracing_mode', None) and not getattr(self, 'active_draw_tool', None):
                hx, hy, hlbl = self.hover_dwg_snap
                self._draw_snap_marker(painter, hx * self.scale_factor, hy * self.scale_factor, hlbl, getattr(self, 'is_light', True))

            # 10. Capa de edición interactiva de ejes y cotas temporales estilo Revit
            self._draw_grid_editor_layer(painter)

            # 11. Anotaciones de Dibujo Preliminares (Regiones, Líneas, Textos)
            self._draw_drawing_annotations(painter, only_shared=False)

            painter.restore()

            # Overlay Info
            self._draw_overlay(painter)

            # 8. Medición interactiva de distancias (2 clics derechos)
            self.measurement_tool.draw(painter, self._world_to_screen, self.rect(), is_light)
        except Exception as e:
            import logging
            logging.error(f"Error en Viewport2D.paintEvent: {e}", exc_info=True)
        finally:
            if painter.isActive():
                painter.end()

    # ==============================================================
    # IMPORTACIÓN Y RENDERIZADO DE PLANOS (DWG / PDF)
    # ==============================================================
    def _show_import_dwg_menu(self):
        """Gestiona la importación y opciones del plano DWG / CAD de referencia (siempre Centro a Centro)"""
        if not getattr(self, 'underlay_vectors', None) or getattr(self, 'underlay_type', '') != 'dwg':
            self._import_dwg_dialog()
            return

        menu = QMenu(self)
        is_light = getattr(self, 'is_light', True)
        bg = "#FFFFFF" if is_light else "#18283A"
        fg = "#0F172A" if is_light else "#F1F5F9"
        bdr = "#CBD5E1" if is_light else "#3F6183"
        sep = "#E2E8F0" if is_light else "#254467"

        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {bdr};
                border-radius: 8px;
                padding: 6px;
                font-family: 'Segoe UI';
                font-size: 12px;
                font-weight: 600;
            }}
            QMenu::item {{
                padding: 8px 22px 8px 10px;
                border-radius: 5px;
                margin: 2px 4px;
            }}
            QMenu::item:selected {{
                background-color: #E65A28;
                color: #FFFFFF;
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {sep};
                margin: 4px 6px;
            }}
        """)

        action_new = menu.addAction(get_lucide_icon("layers", "#38BDF8", 16), "Cargar otro archivo DWG / DXF...")
        action_recenter = menu.addAction(get_lucide_icon("target", "#10B981", 16), "Restablecer a Centro a Centro")
        action_move = menu.addAction(get_lucide_icon("move", "#38BDF8", 16), "Mover Plano CAD")
        action_scale = menu.addAction(get_lucide_icon("maximize-2", "#10B981", 16), "Escalar Plano CAD...")
        menu.addSeparator()

        vis_icon = "eye-off" if self.underlay_visible else "eye"
        vis_text = "Ocultar Plano CAD" if self.underlay_visible else "Mostrar Plano CAD"
        action_toggle = menu.addAction(get_lucide_icon(vis_icon, "#F59E0B", 16), vis_text)
        action_clear = menu.addAction(get_lucide_icon("trash-2", "#EF4444", 16), "Quitar Plano CAD")

        btn_pos = self.btn_import_dwg.mapToGlobal(QPoint(0, self.btn_import_dwg.height() + 4))
        chosen = menu.exec(btn_pos)

        if chosen == action_new:
            self._import_dwg_dialog()
        elif chosen == action_recenter:
            self.recenter_underlay()
        elif chosen == action_move:
            self.start_moving_underlay()
        elif chosen == action_scale:
            self.prompt_scale_underlay()
        elif chosen == action_toggle:
            self.underlay_visible = not self.underlay_visible
            self.update()
        elif chosen == action_clear:
            self.clear_underlay()

    def _import_dwg_dialog(self):
        """Diálogo de selección de archivo DWG o DXF con inserción automática Centro a Centro"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Plano AutoCAD DWG / DXF (Centro a Centro)",
            "",
            "Archivos de AutoCAD (*.dwg *.dxf);;Documentos DWG (*.dwg);;Documentos DXF (*.dxf);;Todos los archivos (*.*)"
        )
        if file_path:
            self.load_cad_underlay(file_path)

    def recenter_underlay(self):
        """Restablece el plano importado exactamente al Centro a Centro de la nave"""
        self.underlay_offset = QPointF(0.0, 0.0)
        self.underlay_scale_factor = 1.0
        self._dwg_snap_cache_dirty = True
        self._rebuild_dwg_snap_cache()
        self._update_snap_points()
        self.update()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit("🎯 Plano CAD centrado exactamente centro a centro con la nave", 4000)

    def _show_import_menu(self):
        """Gestiona la importación y opciones del plano PDF de referencia"""
        if not self.underlay_image:
            self._import_pdf_dialog()
            return

        menu = QMenu(self)
        is_light = getattr(self, 'is_light', True)
        bg = "#FFFFFF" if is_light else "#18283A"
        fg = "#0F172A" if is_light else "#F1F5F9"
        bdr = "#CBD5E1" if is_light else "#3F6183"
        sep = "#E2E8F0" if is_light else "#254467"

        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {bdr};
                border-radius: 8px;
                padding: 6px;
                font-family: 'Segoe UI';
                font-size: 12px;
                font-weight: 600;
            }}
            QMenu::item {{
                padding: 8px 22px 8px 10px;
                border-radius: 5px;
                margin: 2px 4px;
            }}
            QMenu::item:selected {{
                background-color: #E65A28;
                color: #FFFFFF;
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {sep};
                margin: 4px 6px;
            }}
        """)

        action_new = menu.addAction(get_lucide_icon("file-text", "#EF4444", 16), "Cargar otro Plano PDF...")
        action_move = menu.addAction(get_lucide_icon("move", "#38BDF8", 16), "Mover Plano")
        action_scale = menu.addAction(get_lucide_icon("maximize-2", "#10B981", 16), "Escalar Plano...")
        menu.addSeparator()

        vis_icon = "eye-off" if self.underlay_visible else "eye"
        vis_text = "Ocultar Plano PDF" if self.underlay_visible else "Mostrar Plano PDF"
        action_toggle = menu.addAction(get_lucide_icon(vis_icon, "#F59E0B", 16), vis_text)
        action_clear = menu.addAction(get_lucide_icon("trash-2", "#EF4444", 16), "Quitar Plano PDF")

        btn_pos = self.btn_import.mapToGlobal(QPoint(0, self.btn_import.height() + 4))
        chosen = menu.exec(btn_pos)

        if chosen == action_new:
            self._import_pdf_dialog()
        elif chosen == action_move:
            self.start_moving_underlay()
        elif chosen == action_scale:
            self.prompt_scale_underlay()
        elif chosen == action_toggle:
            self.underlay_visible = not self.underlay_visible
            self.update()
        elif chosen == action_clear:
            self.clear_underlay()

    def prompt_scale_underlay(self):
        """Permite escalar interactivamente el plano de referencia (PDF o DWG)"""
        if not getattr(self, 'underlay_image', None) and not getattr(self, 'underlay_vectors', None):
            self._import_dwg_dialog()
            return

        cur_pct = int(round(getattr(self, 'underlay_scale_factor', 1.0) * 100))
        tipo = "CAD" if getattr(self, 'underlay_type', '') == 'dwg' else "PDF"
        val, ok = QInputDialog.getInt(
            self,
            f"Escalar Plano {tipo}",
            f"Porcentaje de escala del plano {tipo} (%):",
            cur_pct,
            10,
            1000,
            5
        )
        if ok and val > 0:
            self.underlay_scale_factor = float(val) / 100.0
            self.update()

    def _import_pdf_dialog(self):
        """Diálogo de selección de archivo PDF"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar Plano PDF",
            "",
            "Documentos PDF (*.pdf);;Todos los archivos (*.*)"
        )
        if file_path:
            self.load_pdf_underlay(file_path)

    def load_cad_underlay(self, file_path: str):
        """Carga y procesa un plano DWG o DXF para dibujarlo como fondo vectorial en Planta 2D (siempre Centro a Centro, Z=0, todos los layers a una sola capa)"""
        import os, sys, tempfile, math, subprocess
        temp_dxf = None
        doc = None

        # 1. Si es archivo binario DWG, convertir a DXF con motor nativo de AutoCAD o fallback ezdwg
        if file_path.lower().endswith(".dwg"):
            temp_dxf = os.path.join(tempfile.gettempdir(), f"hmo_cad_{os.getpid()}_{abs(hash(file_path))}.dxf")
            # Método A: AutoCAD Core Console oficial (AutoCAD 2026 nativo instalado)
            acc = None
            for cand in [
                r"D:\AutoDesk\AutoCAD 2026\accoreconsole.exe",
                r"C:\Program Files\Autodesk\AutoCAD 2026\accoreconsole.exe",
                r"C:\Program Files\Autodesk\AutoCAD 2025\accoreconsole.exe",
                r"C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe",
            ]:
                if os.path.exists(cand):
                    acc = cand
                    break

            converted = False
            if acc:
                scr = os.path.join(tempfile.gettempdir(), f"conv_{os.getpid()}.scr")
                try:
                    with open(scr, "w", encoding="utf-8") as sf:
                        sf.write(f'DXFOUT\n"{temp_dxf}"\n16\n_QUIT\n')
                    cmd = [acc, "/i", os.path.abspath(file_path), "/s", scr]
                    subprocess.run(cmd, capture_output=True, text=True, timeout=25)
                    if os.path.exists(temp_dxf) and os.path.getsize(temp_dxf) > 500:
                        converted = True
                except Exception as ex_acc:
                    print(f"[load_cad_underlay] accoreconsole: {ex_acc}")
                finally:
                    if os.path.exists(scr):
                        try:
                            os.remove(scr)
                        except Exception:
                            pass

            # Método B: Fallback vía ezdwg si accoreconsole no estuvo disponible
            if not converted:
                try:
                    import ezdwg
                    ezdwg.to_dxf(file_path, temp_dxf, dxf_version='R2010', flatten_inserts=True, explode_dimensions=True)
                    if os.path.exists(temp_dxf) and os.path.getsize(temp_dxf) > 500:
                        converted = True
                except Exception as ex_ezdwg:
                    print(f"[load_cad_underlay] ezdwg fallback: {ex_ezdwg}")

            if converted and os.path.exists(temp_dxf):
                try:
                    import ezdxf
                    doc = ezdxf.readfile(temp_dxf)
                except Exception as e_read:
                    print(f"[load_cad_underlay] ezdxf read error: {e_read}")
            else:
                print(f"[load_cad_underlay] No se pudo convertir DWG {file_path}")
        else:
            # Archivo DXF directo
            try:
                import ezdxf
                doc = ezdxf.readfile(file_path)
            except Exception as e:
                print(f"Error cargando DXF {file_path}: {e}")

        # Limpieza de archivo temporal al finalizar
        if temp_dxf and os.path.exists(temp_dxf):
            try:
                os.remove(temp_dxf)
            except Exception:
                pass

        if not doc:
            if hasattr(self, 'status_message_requested'):
                self.status_message_requested.emit(f"⚠️ No se pudo procesar el archivo CAD: {os.path.basename(file_path)}", 5000)
            return

        import ezdxf
        from ezdxf import disassemble

        # 2. Descomponer bloques (INSERT), cotas y entidades complejas para extraer todo en Z=0
        spaces_to_check = [doc.modelspace()]
        if len(list(doc.modelspace())) == 0:
            for layout in doc.layouts:
                if layout.name.lower() != 'model':
                    spaces_to_check.append(layout)

        raw_entities_to_process = []
        for sp in spaces_to_check:
            try:
                for ent in disassemble.recursive_decompose(sp):
                    raw_entities_to_process.append(ent)
            except Exception as ex_dec:
                print(f"[load_cad_underlay] recursive_decompose fallback: {ex_dec}")
                for ent in sp:
                    raw_entities_to_process.append(ent)

        raw_vectors = []
        min_x = 999999999.0
        max_x = -999999999.0
        min_y = 999999999.0
        max_y = -999999999.0

        for e in raw_entities_to_process:
            t = e.dxftype()
            try:
                if t == 'LINE':
                    s, end = e.dxf.start, e.dxf.end
                    x1, y1 = float(s.x), float(s.y)  # Z=0 estrictamente
                    x2, y2 = float(end.x), float(end.y)
                    if math.hypot(x2 - x1, y2 - y1) > 1e-5:
                        raw_vectors.append(('line', (x1, y1), (x2, y2)))
                        min_x = min(min_x, x1, x2)
                        max_x = max(max_x, x1, x2)
                        min_y = min(min_y, y1, y2)
                        max_y = max(max_y, y1, y2)

                elif t == 'LWPOLYLINE':
                    pts = [(float(p[0]), float(p[1])) for p in e.get_points('xy')]
                    if len(pts) >= 2:
                        raw_vectors.append(('poly', pts, bool(e.is_closed)))
                        for px, py in pts:
                            min_x = min(min_x, px)
                            max_x = max(max_x, px)
                            min_y = min(min_y, py)
                            max_y = max(max_y, py)

                elif t == 'POLYLINE':
                    if hasattr(e, 'vertices'):
                        pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in e.vertices]
                    else:
                        pts = [(float(p[0]), float(p[1])) for p in e.get_points('xy')]
                    if len(pts) >= 2:
                        is_cl = bool(getattr(e, 'is_closed', False))
                        raw_vectors.append(('poly', pts, is_cl))
                        for px, py in pts:
                            min_x = min(min_x, px)
                            max_x = max(max_x, px)
                            min_y = min(min_y, py)
                            max_y = max(max_y, py)

                elif t == 'CIRCLE':
                    c = e.dxf.center
                    r = float(e.dxf.radius)
                    cx, cy = float(c.x), float(c.y)  # Z=0
                    if r > 1e-4:
                        raw_vectors.append(('circle', (cx, cy), r))
                        min_x = min(min_x, cx - r)
                        max_x = max(max_x, cx + r)
                        min_y = min(min_y, cy - r)
                        max_y = max(max_y, cy + r)

                elif t == 'ARC':
                    c = e.dxf.center
                    r = float(e.dxf.radius)
                    cx, cy = float(c.x), float(c.y)  # Z=0
                    sa = float(e.dxf.start_angle)
                    ea = float(e.dxf.end_angle)
                    if r > 1e-4:
                        raw_vectors.append(('arc', (cx, cy), r, sa, ea))
                        min_x = min(min_x, cx - r)
                        max_x = max(max_x, cx + r)
                        min_y = min(min_y, cy - r)
                        max_y = max(max_y, cy + r)

                elif t == 'ELLIPSE':
                    c = e.dxf.center
                    maj = e.dxf.major_axis
                    r_maj = math.hypot(float(maj.x), float(maj.y))
                    cx, cy = float(c.x), float(c.y)
                    ratio = float(getattr(e.dxf, 'ratio', 0.5))
                    if r_maj > 1e-4:
                        raw_vectors.append(('circle', (cx, cy), r_maj))
                        min_x = min(min_x, cx - r_maj)
                        max_x = max(max_x, cx + r_maj)
                        min_y = min(min_y, cy - r_maj)
                        max_y = max(max_y, cy + r_maj)

                elif t in ('3DFACE', 'SOLID', 'TRACE'):
                    v0 = (float(e.dxf.vtx0.x), float(e.dxf.vtx0.y))
                    v1 = (float(e.dxf.vtx1.x), float(e.dxf.vtx1.y))
                    v2 = (float(e.dxf.vtx2.x), float(e.dxf.vtx2.y))
                    v3 = (float(getattr(e.dxf, 'vtx3', e.dxf.vtx2).x), float(getattr(e.dxf, 'vtx3', e.dxf.vtx2).y))
                    pts = [v0, v1, v2, v3]
                    raw_vectors.append(('poly', pts, True))
                    for px, py in pts:
                        min_x = min(min_x, px)
                        max_x = max(max_x, px)
                        min_y = min(min_y, py)
                        max_y = max(max_y, py)

                elif t == 'SPLINE':
                    if hasattr(e, 'flattening'):
                        pts = [(float(p.x if hasattr(p, 'x') else p[0]), float(p.y if hasattr(p, 'y') else p[1])) for p in e.flattening(distance=0.1)]
                    elif hasattr(e, 'control_points'):
                        pts = [(float(p[0]), float(p[1])) for p in e.control_points]
                    else:
                        pts = []
                    if len(pts) >= 2:
                        raw_vectors.append(('poly', pts, False))
                        for px, py in pts:
                            min_x = min(min_x, px)
                            max_x = max(max_x, px)
                            min_y = min(min_y, py)
                            max_y = max(max_y, py)

                elif t in ('TEXT', 'MTEXT'):
                    ins = e.dxf.insert
                    tx, ty = float(ins.x), float(ins.y)  # Z=0
                    th = float(getattr(e.dxf, 'height', getattr(e.dxf, 'char_height', 0.35)))
                    t_str = str(getattr(e.dxf, 'text', getattr(e, 'text', ''))).strip()
                    import re
                    t_clean = re.sub(r'\\[A-Za-z0-9]+;', '', t_str).replace(r'\P', ' ').strip()
                    if t_clean:
                        raw_vectors.append(('text', (tx, ty), t_clean, th))
                        min_x = min(min_x, tx)
                        max_x = max(max_x, tx + len(t_clean) * th * 0.6)
                        min_y = min(min_y, ty)
                        max_y = max(max_y, ty + th)

                elif t == 'HATCH':
                    for p in getattr(e, 'paths', []):
                        if hasattr(p, 'vertices'):
                            hpts = [(float(v[0]), float(v[1])) for v in p.vertices]
                            if len(hpts) >= 2:
                                raw_vectors.append(('poly', hpts, True))
                                for px, py in hpts:
                                    min_x = min(min_x, px)
                                    max_x = max(max_x, px)
                                    min_y = min(min_y, py)
                                    max_y = max(max_y, py)
                        elif hasattr(p, 'edges'):
                            for ed in p.edges:
                                if getattr(ed, 'EDGE_TYPE', '') == 'LineEdge':
                                    s = ed.start
                                    end = ed.end
                                    raw_vectors.append(('line', (float(s[0]), float(s[1])), (float(end[0]), float(end[1]))))
            except Exception:
                continue

        if not raw_vectors or min_x >= max_x or min_y >= max_y:
            print(f"[load_cad_underlay] No se pudieron extraer vectores de {file_path}")
            if hasattr(self, 'status_message_requested'):
                self.status_message_requested.emit(f"⚠️ No se encontraron entidades vectoriales en {os.path.basename(file_path)}", 5000)
            return

        # Detección inteligente de escala (AutoCAD $INSUNITS)
        scale_unit = 1.0
        try:
            insunits = doc.header.get('$INSUNITS', 0)
            if insunits == 4:    # Milímetros
                scale_unit = 0.001
            elif insunits == 5:  # Centímetros
                scale_unit = 0.01
            elif insunits == 6:  # Metros
                scale_unit = 1.0
            elif insunits == 1:  # Pulgadas
                scale_unit = 0.0254
            elif insunits == 2:  # Pies
                scale_unit = 0.3048
            else:
                cad_raw_w = max_x - min_x
                cad_raw_h = max_y - min_y
                if cad_raw_w > 500.0 or cad_raw_h > 500.0:
                    scale_unit = 0.001
        except Exception:
            if (max_x - min_x) > 500.0 or (max_y - min_y) > 500.0:
                scale_unit = 0.001

        # Centro geométrico del dibujo CAD
        cad_cx = ((min_x + max_x) / 2.0) * scale_unit
        cad_cy = ((min_y + max_y) / 2.0) * scale_unit
        cad_w = (max_x - min_x) * scale_unit
        cad_h = (max_y - min_y) * scale_unit

        # Centro de la nave para importación obligatoria Centro a Centro
        wh_w = float(self.warehouse.width_x) if self.warehouse else 120.0
        wh_l = float(self.warehouse.length_y) if self.warehouse else 60.0
        wh_cx = wh_w / 2.0
        wh_cy = wh_l / 2.0

        # Normalización matemática: centro de CAD -> centro de Nave (wh_cx, wh_cy) en Z=0
        # En AutoCAD +Y apunta al Norte. En pantalla de Planta 2D Y=0 es Norte y Y=wh_l es Sur.
        # Por tanto: canvas_x = wh_cx + dx, canvas_y = wh_cy - dy
        norm_vectors = []
        for v in raw_vectors:
            vtype = v[0]
            if vtype == 'line':
                (x1, y1), (x2, y2) = v[1], v[2]
                dx1, dy1 = (x1 * scale_unit - cad_cx), (y1 * scale_unit - cad_cy)
                dx2, dy2 = (x2 * scale_unit - cad_cx), (y2 * scale_unit - cad_cy)
                norm_vectors.append(('line', (wh_cx + dx1, wh_cy - dy1), (wh_cx + dx2, wh_cy - dy2)))
            elif vtype == 'poly':
                pts, closed = v[1], v[2]
                norm_pts = [(wh_cx + (px * scale_unit - cad_cx), wh_cy - (py * scale_unit - cad_cy)) for px, py in pts]
                norm_vectors.append(('poly', norm_pts, closed))
            elif vtype == 'circle':
                (cx, cy), r = v[1], v[2]
                dcx, dcy = (cx * scale_unit - cad_cx), (cy * scale_unit - cad_cy)
                norm_vectors.append(('circle', (wh_cx + dcx, wh_cy - dcy), r * scale_unit))
            elif vtype == 'arc':
                (cx, cy), r, sa, ea = v[1], v[2], v[3], v[4]
                dcx, dcy = (cx * scale_unit - cad_cx), (cy * scale_unit - cad_cy)
                norm_vectors.append(('arc', (wh_cx + dcx, wh_cy - dcy), r * scale_unit, sa, ea))
            elif vtype == 'text':
                (tx, ty), text_str, th = v[1], v[2], v[3]
                dtx, dty = (tx * scale_unit - cad_cx), (ty * scale_unit - cad_cy)
                norm_vectors.append(('text', (wh_cx + dtx, wh_cy - dty), text_str, th * scale_unit))

        self.underlay_vectors = norm_vectors
        self.underlay_image = None
        self.underlay_type = 'dwg'
        self.underlay_file_path = file_path
        self.underlay_visible = True
        self.underlay_offset = QPointF(0.0, 0.0)  # Inserción Centro a Centro exacta
        self.underlay_scale_factor = 1.0
        self.underlay_cad_bbox = (wh_cx - cad_w / 2.0, wh_cy - cad_h / 2.0, cad_w, cad_h)
        self.btn_import_dwg.setText(" DWG Importado ▾")
        self._relayout_toolbar()
        self._dwg_snap_cache_dirty = True
        self._rebuild_dwg_snap_cache()
        self._update_snap_points()
        self.underlay_changed.emit()
        if hasattr(self, 'status_message_requested'):
            fname = os.path.basename(file_path)
            self.status_message_requested.emit(f"✅ Plano DWG importado con éxito (Centro a Centro, Z=0): {fname} ({cad_w:.1f} m × {cad_h:.1f} m)", 5000)
        self.update()

    def load_pdf_underlay(self, file_path: str):
        """Carga y renderiza un archivo PDF como fondo de alta definición en Planta 2D"""
        try:
            from PyQt6.QtPdf import QPdfDocument
            doc = QPdfDocument(self)
            doc.load(file_path)
            if doc.pageCount() <= 0:
                print(f"El archivo PDF {file_path} no contiene páginas.")
                return
            pt_size = doc.pagePointSize(0)
            target_w = max(2400, int(pt_size.width() * 2.0))
            target_h = max(1600, int(pt_size.height() * 2.0))
            img = doc.render(0, QSize(target_w, target_h))
            if img.isNull():
                print(f"No se pudo renderizar la página del PDF {file_path}")
                return

            self.underlay_image = img
            self.underlay_vectors = []
            self.underlay_type = 'pdf'
            self.underlay_file_path = file_path
            self.underlay_visible = True
            self.underlay_aspect = pt_size.width() / max(1.0, pt_size.height())
            self.underlay_scale_factor = 1.0
            self.underlay_offset = QPointF(0.0, 0.0)
            self.btn_import.setText(" PDF Importado ▾")
            self._relayout_toolbar()
            self.update()
            self.underlay_changed.emit()
            if hasattr(self, 'status_message_requested'):
                self.status_message_requested.emit(f"✅ Plano PDF importado: {os.path.basename(file_path)}", 4000)
        except Exception as e:
            print(f"Error cargando PDF {file_path}: {e}")

    def clear_underlay(self):
        """Quita el plano importado activo (DWG o PDF)"""
        self.underlay_image = None
        self.underlay_vectors = []
        self._dwg_snap_points = []
        self._dwg_snap_segments = []
        self._dwg_snap_cache_dirty = True
        self.underlay_type = None
        self.underlay_file_path = None
        self.underlay_visible = False
        self.underlay_scale_factor = 1.0
        self.underlay_offset = QPointF(0.0, 0.0)
        self.underlay_cad_bbox = None
        self.btn_import.setText(" Importar PDF")
        if hasattr(self, 'btn_import_dwg'):
            self.btn_import_dwg.setText(" Importar DWG")
        self._relayout_toolbar()
        self._update_snap_points()
        self.update()
        self.underlay_copies = []
        self.underlay_changed.emit()
        if hasattr(self, 'status_message_requested'):
            self.status_message_requested.emit("🗑️ Plano importado removido de la vista", 3000)

    def _draw_underlay(self, painter: QPainter):
        """Renderiza el plano importado (DWG/DXF o PDF) en coordenadas de modelo"""
        if not getattr(self, 'underlay_visible', True):
            return

        has_img = bool(getattr(self, 'underlay_image', None))
        has_vectors = bool(getattr(self, 'underlay_vectors', None))
        if not has_img and not has_vectors:
            return

        scale = self.scale_factor
        wh_w = float(self.warehouse.width_x) if self.warehouse else 50.0
        wh_l = float(self.warehouse.length_y) if self.warehouse else 70.0
        wh_cx = wh_w / 2.0
        wh_cy = wh_l / 2.0

        is_editing = getattr(self, 'is_editing_underlay', False) or getattr(self, 'is_moving_underlay', False)
        active_idx = getattr(self, 'active_copy_index', -1)

        # 1. RENDERIZADO VECTORIAL CAD (DWG / DXF)
        if has_vectors:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setOpacity(getattr(self, 'underlay_opacity', 0.85))

            offset = getattr(self, 'underlay_offset', QPointF(0.0, 0.0))
            scale_fac = getattr(self, 'underlay_scale_factor', 1.0)

            # Traslación por desplazamiento interactivo
            painter.translate(offset.x() * scale, offset.y() * scale)

            # Escala centrada en el centro de la nave
            if abs(scale_fac - 1.0) > 1e-4:
                painter.translate(wh_cx * scale, wh_cy * scale)
                painter.scale(scale_fac, scale_fac)
                painter.translate(-wh_cx * scale, -wh_cy * scale)

            is_light = getattr(self, 'is_light', True)
            is_sheet = getattr(self, 'is_sheet_mode', False)

            # Trazos nítidos y de alto contraste (hairline CAD con todos los layers a capa única)
            pen_cad = QPen(QColor("#1E293B") if is_light else QColor("#38BDF8"), 0.7 if is_sheet else 1.2)
            pen_cad.setCosmetic(True)
            painter.setPen(pen_cad)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            for v in self.underlay_vectors:
                vtype = v[0]
                if vtype == 'line':
                    p1, p2 = v[1], v[2]
                    painter.drawLine(QPointF(p1[0] * scale, p1[1] * scale),
                                     QPointF(p2[0] * scale, p2[1] * scale))
                elif vtype == 'poly':
                    pts, closed = v[1], v[2]
                    qpts = [QPointF(p[0] * scale, p[1] * scale) for p in pts]
                    if closed:
                        painter.drawPolygon(QPolygonF(qpts))
                    else:
                        painter.drawPolyline(QPolygonF(qpts))
                elif vtype == 'circle':
                    (cx, cy), r = v[1], v[2]
                    painter.drawEllipse(QPointF(cx * scale, cy * scale), r * scale, r * scale)
                elif vtype == 'arc':
                    (cx, cy), r, sa, ea = v[1], v[2], v[3], v[4]
                    rect = QRectF((cx - r) * scale, (cy - r) * scale, 2.0 * r * scale, 2.0 * r * scale)
                    span = (ea - sa) % 360.0
                    if span == 0.0:
                        span = 360.0
                    painter.drawArc(rect, int(round(-sa * 16)), int(round(-span * 16)))
                elif vtype == 'text':
                    (tx, ty), text_str, th = v[1], v[2], v[3]
                    f = QFont("Segoe UI", max(6, int(round(th * scale * 0.7))))
                    painter.setFont(f)
                    painter.drawText(QPointF(tx * scale, ty * scale), text_str)

            # Si está en modo de edición interactiva, dibujar marco verde delimitador
            if is_editing:
                bb = getattr(self, 'underlay_cad_bbox', None)
                if bb:
                    bx0, by0, bw, bh = bb
                    move_pen = QPen(QColor("#10B981"), 2.0, Qt.PenStyle.DashLine)
                    move_pen.setCosmetic(True)
                    painter.setPen(move_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(QRectF(bx0 * scale, by0 * scale, bw * scale, bh * scale))

            painter.restore()

        # 2. RENDERIZADO RASTERIZADO PDF
        if has_img:
            img = self.underlay_image
            aspect = getattr(self, 'underlay_aspect', img.width() / max(1.0, img.height()))

            def draw_instance(offset: QPointF, scale_fac: float, is_active: bool):
                painter.save()
                painter.setOpacity(getattr(self, 'underlay_opacity', 0.70))
                painter.translate(offset.x() * scale, offset.y() * scale)

                margin_m = max(6.0, wh_w * 0.12)
                pdf_w_m = (wh_w + 2 * margin_m) * scale_fac
                pdf_h_m = pdf_w_m / max(0.01, aspect)

                x0 = ((wh_w - pdf_w_m) / 2.0) * scale
                y0 = ((wh_l - pdf_h_m) / 2.0) * scale
                w_target = pdf_w_m * scale
                h_target = pdf_h_m * scale

                if is_editing and is_active:
                    move_pen = QPen(QColor("#10B981"), 2.0, Qt.PenStyle.DashLine)
                    move_pen.setCosmetic(True)
                    painter.setPen(move_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(QRectF(x0 - 2, y0 - 2, w_target + 4, h_target + 4))

                painter.drawImage(QRectF(x0, y0, w_target, h_target), img)
                painter.restore()

            # Dibujar copias adicionales
            for idx, copy in enumerate(getattr(self, 'underlay_copies', [])):
                is_act = (active_idx == idx)
                draw_instance(copy["offset"], copy.get("scale", 1.0), is_act)

            # Dibujar plano principal
            is_main_active = (active_idx == -1)
            draw_instance(self.underlay_offset, getattr(self, 'underlay_scale_factor', 1.0), is_main_active)

    def _draw_background_grid(self, painter: QPainter):
        is_light = getattr(self, 'is_light', True)
        pen_col = QColor("#E2E8F0") if is_light else QColor("#152230")
        pen = QPen(pen_col, 1, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        grid_size = 40
        w = self.width()
        h = self.height()
        for x in range(0, w, grid_size):
            painter.drawLine(x, 0, x, h)
        for y in range(0, h, grid_size):
            painter.drawLine(0, y, w, y)

    def _draw_slab(self, painter: QPainter):
        if not getattr(self.warehouse, 'is_modeled', True):
            return

        is_light = getattr(self, 'is_light', True)
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor

        firmes = self.warehouse.get_firmes() if hasattr(self.warehouse, 'get_firmes') else []
        active_id = getattr(self, 'active_firme_id', None)

        if firmes and any(len(f.get("points", [])) >= 3 for f in firmes):
            for idx, f in enumerate(firmes):
                pts = f.get("points", [])
                if len(pts) >= 3:
                    f_id = f.get("id")
                    f_name = f.get("name", f"Firme {idx+1}")
                    is_active = (f_id == active_id)
                    col_hex = f.get("color", "#38BDF8")
                    base_qcol = QColor(col_hex)

                    # Estilo de relleno y borde
                    is_sheet = getattr(self, 'is_sheet_mode', False)
                    is_sketch = getattr(self, 'is_firme_sketch_active', False)

                    if is_sheet or not is_sketch:
                        # En planos ejecutivos o vista normal: firme arquitectonico limpio sin lineas celestes discontinuas
                        fill_col = QColor("#F8FAFC") if is_light else QColor(18, 30, 44)
                        pen = QPen(QColor("#CBD5E1") if is_light else QColor("#254467"), 0.5 if is_sheet else 1.0, Qt.PenStyle.SolidLine)
                        if is_sheet:
                            pen.setCosmetic(True)
                    elif is_active:
                        fill_col = QColor(base_qcol.red(), base_qcol.green(), base_qcol.blue(), 50 if not is_light else 40)
                        pen = QPen(base_qcol, 2.0, Qt.PenStyle.SolidLine)
                    else:
                        fill_col = QColor(base_qcol.red(), base_qcol.green(), base_qcol.blue(), 25 if not is_light else 20)
                        pen = QPen(base_qcol, 1.2, Qt.PenStyle.DashLine)

                    painter.setBrush(QBrush(fill_col))
                    painter.setPen(pen)
                    poly = QPolygonF([QPointF(pt[0] * self.scale_factor, pt[1] * self.scale_factor) for pt in pts])
                    painter.drawPolygon(poly)
        else:
            int_pts = self.warehouse.get_interior_wall_contour() if hasattr(self.warehouse, 'get_interior_wall_contour') else []
            if len(int_pts) >= 3:
                poly = QPolygonF([QPointF(pt[0] * self.scale_factor, pt[1] * self.scale_factor) for pt in int_pts])
                painter.setBrush(QBrush(QColor("#F8FAFC") if is_light else QColor(18, 30, 44)))
                painter.setPen(QPen(QColor("#CBD5E1") if is_light else QColor("#254467"), 1))
                painter.drawPolygon(poly)
            else:
                painter.drawRect(QRectF(0, 0, w_px, l_px))

    def _build_panel_geom_2d_map(self) -> dict:
        """Construye un mapa wall_id -> geometría real 2D del panel de muro perimetral (respetando todos los resaques)."""
        panel_geom_2d = {}
        if self.warehouse and hasattr(self.warehouse, 'calculate_perimeter_walls'):
            l_wh = float(getattr(self.warehouse, 'length_y', 60.0))
            for _w in self.warehouse.calculate_perimeter_walls():
                _fac = str(_w.get("facade", "")).upper()
                _nx, _ny = _w.get("normal", (0.0, 1.0))
                for _p in _w.get("panels", []):
                    _pi0, _pi1, _po1, _po0 = _p["poly"]
                    _wid = f"{_w['facade']}_Seg{_w['segment_index']+1}_Panel{_p['panel_index']+1}"
                    _dx = _po1[0] - _po0[0]
                    _dy = _po1[1] - _po0[1]
                    _plen = math.hypot(_dx, _dy) or 1.0
                    _pi_x = (_pi0[0] + _pi1[0]) * 0.5
                    _pi_y = (_pi0[1] + _pi1[1]) * 0.5
                    _pf_x = (_po0[0] + _po1[0]) * 0.5
                    _pf_y = (_po0[1] + _po1[1]) * 0.5
                    _cx_m = (_pi_x + _pf_x) * 0.5
                    _cy_m = (_pi_y + _pf_y) * 0.5
                    _u_dist = _cx_m if _fac in ("NORTE", "SUR") else (l_wh - _cy_m)
                    panel_geom_2d[_wid] = {
                        "facade": _fac,
                        "pi_x": _pi_x,
                        "pi_y": _pi_y,
                        "pf_x": _pf_x,
                        "pf_y": _pf_y,
                        "cx_m": _cx_m,
                        "cy_m": _cy_m,
                        "u_dist": _u_dist,
                        "nx": _nx,
                        "ny": _ny,
                        "in_x": -_nx,
                        "in_y": -_ny,
                        "tx": _dx / _plen,
                        "ty": _dy / _plen,
                    }
        return panel_geom_2d

    def _resolve_opening_wall_pos_2d(self, op: dict, panel_geom_2d: dict) -> dict | None:
        """Resuelve la posición 2D exacta de un vano sobre su muro anfitrión (incluyendo resaques)."""
        if not self.warehouse:
            return None
        w_id = str(op.get("wall_id", ""))
        if w_id and w_id in panel_geom_2d:
            return panel_geom_2d[w_id]

        f_clean = str(op.get("facade", "Sur")).strip().upper()
        dist_m = float(op.get("dist", 0.0))
        fac_key = "SUR"
        if any(k in f_clean for k in ("PONIENTE", "OESTE", "WEST")) or f_clean in ("1", "W") or f_clean.startswith("EJE 1"):
            fac_key = "PONIENTE"
        elif any(k in f_clean for k in ("ORIENTE", "ESTE", "EAST")):
            fac_key = "ORIENTE"
        elif any(k in f_clean for k in ("NORTE", "NORTH")) or f_clean in ("N",):
            fac_key = "NORTE"

        if panel_geom_2d:
            cands = [v for v in panel_geom_2d.values() if v["facade"] == fac_key]
            if cands:
                return min(cands, key=lambda v: abs(v["u_dist"] - dist_m))

        is_tu = "tilt" in str(getattr(self.warehouse, 'wall_system', 'tilt')).lower()
        front_off_m = 0.0 if is_tu else float(getattr(self.warehouse, 'front_grid_offset', 0.4572) or 0.0)
        lat_off_m = front_off_m
        w_th_m = 0.20
        w_wh = float(self.warehouse.width_x)
        l_wh = float(self.warehouse.length_y)

        if fac_key == "PONIENTE":
            pi_x, pi_y = -lat_off_m, l_wh - dist_m
            pf_x, pf_y = -lat_off_m - w_th_m, l_wh - dist_m
            nx, ny, tx, ty = -1.0, 0.0, 0.0, 1.0
        elif fac_key == "ORIENTE":
            pi_x, pi_y = w_wh + lat_off_m, l_wh - dist_m
            pf_x, pf_y = w_wh + lat_off_m + w_th_m, l_wh - dist_m
            nx, ny, tx, ty = 1.0, 0.0, 0.0, -1.0
        elif fac_key == "NORTE":
            pi_x, pi_y = dist_m, -front_off_m
            pf_x, pf_y = dist_m, -front_off_m - w_th_m
            nx, ny, tx, ty = 0.0, -1.0, 1.0, 0.0
        else:
            pi_x, pi_y = dist_m, l_wh + front_off_m
            pf_x, pf_y = dist_m, l_wh + front_off_m + w_th_m
            nx, ny, tx, ty = 0.0, 1.0, 1.0, 0.0

        return {
            "facade": fac_key,
            "pi_x": pi_x,
            "pi_y": pi_y,
            "pf_x": pf_x,
            "pf_y": pf_y,
            "cx_m": (pi_x + pf_x) * 0.5,
            "cy_m": (pi_y + pf_y) * 0.5,
            "u_dist": dist_m,
            "nx": nx,
            "ny": ny,
            "in_x": -nx,
            "in_y": -ny,
            "tx": tx,
            "ty": ty,
        }

    def _draw_emergency_door_radii(self, painter: QPainter):
        if not getattr(self.warehouse, 'is_modeled', True):
            return

        """Dibuja la proyección del radio normativo de 40m para cada puerta de emergencia.
        REQUISITO REGLAMENTARIO: Las puertas deben ubicarse a un radio máximo de 40m una de otra.
        Este radio debe proyectarse ESTRICTAMENTE DENTRO DE LA NAVE (sin rebasar muros perimetrales)."""
        if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
            return
        placed_ops = getattr(self.warehouse, 'placed_wall_openings', [])
        emergency_doors = [op for op in placed_ops if op.get("opening_type") == "EMERGENCY_DOOR"]
        if not emergency_doors:
            return

        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        r_px = 40.0 * self.scale_factor  # 40 metros exactos a escala de pantalla
        is_light = getattr(self, 'is_light', True)

        painter.save()
        # CLIP OBLIGATORIO: Recortar estrictamente al perímetro interior de la nave (muros perimetrales)
        contour_pts = []
        if hasattr(self.warehouse, 'get_interior_wall_contour'):
            try:
                contour_pts = self.warehouse.get_interior_wall_contour()
            except Exception:
                contour_pts = []
        if not contour_pts and hasattr(self.warehouse, 'get_floor_contour'):
            try:
                contour_pts = self.warehouse.get_floor_contour()
            except Exception:
                contour_pts = []

        if contour_pts and len(contour_pts) >= 3:
            clip_path = QPainterPath()
            clip_path.moveTo(QPointF(contour_pts[0][0] * self.scale_factor, contour_pts[0][1] * self.scale_factor))
            for pt in contour_pts[1:]:
                clip_path.lineTo(QPointF(pt[0] * self.scale_factor, pt[1] * self.scale_factor))
            clip_path.closeSubpath()
            painter.setClipPath(clip_path)
        else:
            painter.setClipRect(QRectF(0, 0, w_px, l_px))

        panel_geom_2d = self._build_panel_geom_2d_map()

        for op in emergency_doors:
            p_info = self._resolve_opening_wall_pos_2d(op, panel_geom_2d)
            if not p_info:
                continue
            cx = p_info["pi_x"] * self.scale_factor
            cy = p_info["pi_y"] * self.scale_factor

            # Proyección del radio normativo de 40m: SOLO línea punteada roja (sin hatch interior ni texto)
            border_pen = QPen(QColor("#EF4444"), 1.8, Qt.PenStyle.DashLine)
            border_pen.setCosmetic(True)

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(border_pen)
            painter.drawEllipse(QPointF(cx, cy), r_px, r_px)

        painter.restore()

    def _draw_grids(self, painter: QPainter):

        grids = self.warehouse.calculate_grids()
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        is_ext = getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)
        is_light = getattr(self, 'is_light', True)

        if is_ext:
            grid_pen = QPen(QColor("#D1D5DB") if is_light else QColor("#334155"), 1, Qt.PenStyle.DashDotLine)
        else:
            grid_pen = QPen(QColor("#DC2626"), 1, Qt.PenStyle.DashDotLine)
        grid_pen.setCosmetic(True)
        painter.setPen(grid_pen)

        is_sheet = getattr(self, 'is_sheet_mode', False)
        # En planos (mm): 56mm en Norte/Oeste y 30mm en Sur/Este para máxima holgura en símbolos de elevación y corte
        ext_top = 62.0 if is_sheet else 175.0
        ext_left = 62.0 if is_sheet else 175.0
        ext_bottom = 4.5 if is_sheet else 24.0
        ext_right = 4.5 if is_sheet else 24.0

        # Grids X (Lneas verticales 1, 2, 3... con burbujas en la parte SUPERIOR como en Project2)
        for g in grids.get("Grids_X", []):
            x = g.coordinate * self.scale_factor
            painter.drawLine(QPointF(x, -ext_top), QPointF(x, l_px + ext_bottom))
            self._draw_grid_bubble(painter, x, -ext_top, g.name)

        # Grids Y (Lneas horizontales A, B, C... con burbujas a la IZQUIERDA como en Project2)
        # Eje A est abajo (l_px) o arriba segn orientacin; invertimos para que Eje A quede abajo
        for g in grids.get("Grids_Y", []):
            y = (self.warehouse.length_y - g.coordinate) * self.scale_factor
            painter.drawLine(QPointF(-ext_left, y), QPointF(w_px + ext_right, y))
            self._draw_grid_bubble(painter, -ext_left, y, g.name)

    def _draw_grid_bubble(self, painter: QPainter, cx, cy, label):
        """Dibuja la burbuja de eje oficial de Revit HMO: doble circulo concentrico y 4 ticks en cruz."""
        is_sheet = getattr(self, 'is_sheet_mode', False)
        radius = 4.5 if is_sheet else 13.0
        tick_len = 1.4 if is_sheet else 4.5
        is_light = getattr(self, 'is_light', True)
        is_ext = getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)
        painter.save()

        if is_ext:
            line_col = QColor("#CBD5E1") if is_light else QColor("#475569")
            bg_col = QColor("#F8FAFC") if is_light else QColor("#18283A")
            text_col = QColor("#94A3B8") if is_light else QColor("#64748B")
        else:
            line_col = QColor("#0F172A") if is_light else QColor("#94A3B8")
            bg_col = QColor("#FFFFFF") if is_light else QColor("#18283A")
            text_col = QColor("#0F172A") if is_light else QColor("#FFFFFF")

        # 1. 4 marcas en cruz (crosshairs ticks) en cuadrantes N, S, W, E
        tick_pen = QPen(line_col, 0.4 if is_sheet else 1.2)
        painter.setPen(tick_pen)
        painter.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy - radius - tick_len))
        painter.drawLine(QPointF(cx, cy + radius), QPointF(cx, cy + radius + tick_len))
        painter.drawLine(QPointF(cx - radius, cy), QPointF(cx - radius - tick_len, cy))
        painter.drawLine(QPointF(cx + radius, cy), QPointF(cx + radius + tick_len, cy))

        # 2. Circulo exterior con relleno blanco solido
        painter.setPen(QPen(line_col, 0.5 if is_sheet else 1.2))
        painter.setBrush(QBrush(bg_col))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # 3. Circulo interior concentrico (doble anillo oficial Revit)
        r_inner = radius - (0.75 if is_sheet else 1.8)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r_inner, r_inner)

        # 4. Texto del eje (A, B, C... 1, 2, 3...)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self.rotation_deg)
        painter.setPen(text_col)
        font = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            font.setPointSizeF(3.0)
        else:
            font.setPointSize(9)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        painter.setFont(font)
        rect = QRectF(-r_inner, -r_inner, r_inner * 2, r_inner * 2)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(label))
        painter.restore()

        painter.restore()

    def _draw_walls(self, painter: QPainter):
        if not getattr(self.warehouse, 'is_modeled', True):
            return

        perimeter_walls = self.warehouse.calculate_perimeter_walls()
        if not perimeter_walls:
            return

        ws_low = getattr(self.warehouse, 'wall_system', 'tilt').lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        is_lam = not is_tu and not is_pc
        sf = self.scale_factor

        painter.save()
        is_ext = getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)
        is_light = getattr(self, 'is_light', True)
        is_sheet = getattr(self, 'is_sheet_mode', False)
        if is_ext:
            wall_brush = QBrush(QColor("#E2E8F0") if is_light else QColor("#1E293B"))
            wall_pen = QPen(QColor("#CBD5E1") if is_light else QColor("#334155"), 0.5 if is_sheet else 1.0)
        elif is_lam:
            wall_brush = QBrush(QColor("#B8C2CC"))  # Muro de Block inferior en planta
            wall_pen = QPen(QColor("#475569"), 0.6 if is_sheet else 1.1)
        else:
            wall_brush = QBrush(QColor("#D4D8DD"))  # Concreto gris claro
            wall_pen = QPen(QColor("#475569") if is_sheet else QColor("#8090A0"), 0.6 if is_sheet else 1.0)
        if is_sheet:
            wall_pen.setCosmetic(True)
        painter.setBrush(wall_brush)
        painter.setPen(wall_pen)

        # 1. Dibujar cada muro perimetral generado a partir de las lineas trazadas
        # En Tilt-up y Precast, asegurar que la separación de junta vertical en todas las esquinas sea claramente visible
        joint_m = getattr(self.warehouse, 'tilt_up_joint', 0.019) if is_tu else getattr(self.warehouse, 'vertical_joint', 0.019)
        if joint_m <= 0:
            joint_m = 0.019
        extra_corner_gap_m = 0.0
        if not is_lam and not is_sheet:
            min_corner_px = 3.2
            extra_corner_gap_m = min(0.06, max(0.0, (min_corner_px / max(1.0, sf)) - joint_m))

        for wall in perimeter_walls:
            w_poly = list(wall["wall_polygon"])
            if extra_corner_gap_m > 0.0 and wall.get("facade") in ("NORTE", "SUR") and len(w_poly) == 4:
                ux_w, uy_w = wall.get("dir", (0.0, 1.0))
                p1_i, p2_i, p2_e, p1_e = w_poly
                w_poly = [
                    (p1_i[0] + extra_corner_gap_m * ux_w, p1_i[1] + extra_corner_gap_m * uy_w),
                    (p2_i[0] - extra_corner_gap_m * ux_w, p2_i[1] - extra_corner_gap_m * uy_w),
                    (p2_e[0] - extra_corner_gap_m * ux_w, p2_e[1] - extra_corner_gap_m * uy_w),
                    (p1_e[0] + extra_corner_gap_m * ux_w, p1_e[1] + extra_corner_gap_m * uy_w),
                ]
            poly_pts = [QPointF(pt[0] * sf, pt[1] * sf) for pt in w_poly]
            painter.drawPolygon(QPolygonF(poly_pts))

        if is_lam and not is_ext:
            # Si existen paneles convertidos a Todo Lámina (sin muro de block), representarlos en planta sin el relleno de block
            if hasattr(self.warehouse, 'is_wall_full_sheet') and getattr(self.warehouse, 'full_sheet_wall_ids', None):
                fs_brush = QBrush(QColor("#E2E8F0") if is_light else QColor("#334155"))
                fs_pen = QPen(QColor("#475569") if is_sheet else QColor("#0284C7"), 0.55 if is_sheet else 1.3)
                if is_sheet:
                    fs_pen.setCosmetic(True)
                painter.setBrush(fs_brush)
                painter.setPen(fs_pen)
                for wall in perimeter_walls:
                    w_fac = str(wall.get("facade", "")).upper()
                    seg_idx = wall.get("segment_index", 0)
                    for panel in wall.get("panels", []):
                        p_idx = panel.get("panel_index", 0)
                        wid = f"{w_fac}_Seg{seg_idx+1}_Panel{p_idx+1}"
                        if self.warehouse.is_wall_full_sheet(wid):
                            p_pts = [QPointF(pt[0] * sf, pt[1] * sf) for pt in panel["poly"]]
                            painter.drawPolygon(QPolygonF(p_pts))

            painter.restore()
            return

        # 2. Despiece de paneles modulares y juntas verticales de 19mm (3/4")
        joint_w_px = 0.4 if is_sheet else max(1.5, joint_m * sf)
        joint_brush = QBrush(QColor("#CBD5E1") if is_light else QColor("#334155")) if is_ext else QBrush(QColor("#1E293B") if is_light else QColor("#0F172A"))
        joint_pen = QPen(joint_brush.color(), joint_w_px)
        if is_sheet:
            joint_pen.setCosmetic(True)
        painter.setPen(joint_pen)

        for wall in perimeter_walls:
            for j_start, j_end in wall.get("joints", []):
                p_s = QPointF(j_start[0] * sf, j_start[1] * sf)
                p_e = QPointF(j_end[0] * sf, j_end[1] * sf)
                painter.drawLine(p_s, p_e)

        painter.restore()

    def _draw_foundations(self, painter: QPainter):
        is_cim_mode = getattr(self, 'is_foundation_mode', False)
        is_sheet = getattr(self, 'is_sheet_mode', False)
        show_found = getattr(self, 'show_foundations', True)
        is_preview = False

        if not getattr(self.warehouse, 'is_modeled', True):
            return

        foundations_map = getattr(self.warehouse, 'column_foundations', {})
        wall_f_modeled = getattr(self.warehouse, 'wall_foundation_modeled', False)
        
        # En modo diseño normal o sheet, se dibuja si están modeladas y show_foundations activo
        if not is_cim_mode and not is_sheet and not show_found:
            return

        if not foundations_map and not wall_f_modeled:
            return

        columns = self.warehouse.calculate_columns()
        if not columns and not wall_f_modeled:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        
        sf = self.scale_factor
        ly = self.warehouse.length_y
        selected_cols = getattr(self, 'selected_foundation_columns', set())

        # 0. Cimentación Corrida Perimetral para Muros (sigue fielmente el perímetro exacto de muros)
        if wall_f_modeled:
            pen_wf = QPen(QColor("#8B5CF6"), 1.8, Qt.PenStyle.DashLine)
            brush_wf = QBrush(QColor(139, 92, 246, 40))
            painter.setPen(pen_wf)
            painter.setBrush(brush_wf)

            found_segments = self.warehouse.calculate_wall_foundations() if hasattr(self.warehouse, 'calculate_wall_foundations') else []
            for seg in found_segments:
                poly_pts = [QPointF(pt[0] * sf, pt[1] * sf) for pt in seg["polygon"]]
                painter.drawPolygon(QPolygonF(poly_pts))

        # 1. Cimentaciones de Columnas (Únicamente las modeladas explícitamente)
        for col in columns:
            cid = self.warehouse.get_column_id(col)
            cfg = foundations_map.get(cid)
            if not cfg:
                continue

            cx = col["x"] * sf
            cy = (ly - col["y"]) * sf
            is_selected = cid in selected_cols
            ftype = cfg.get("type", "isolated")

            if ftype == "isolated":
                bw = float(cfg.get("width_b", cfg.get("width", 2.50))) * sf
                bl = float(cfg.get("length_l", cfg.get("length", 2.50))) * sf
                rx = cx - bw / 2.0
                ry = cy - bl / 2.0
                rect_zapata = QRectF(rx, ry, bw, bl)

                if is_selected:
                    pen_zapata = QPen(QColor("#E65A28"), 2.0, Qt.PenStyle.SolidLine)
                    brush_zapata = QBrush(QColor(230, 90, 40, 50))
                else:
                    pen_zapata = QPen(QColor("#0284C7"), 1.2, Qt.PenStyle.DashLine)
                    brush_zapata = QBrush(QColor(2, 132, 199, 30))

                painter.setPen(pen_zapata)
                painter.setBrush(brush_zapata)
                painter.drawRect(rect_zapata)

                # Diagonales de zapata
                painter.drawLine(QPointF(rx, ry), QPointF(rx + bw, ry + bl))
                painter.drawLine(QPointF(rx + bw, ry), QPointF(rx, ry + bl))

                if cfg.get("has_pedestal", True):
                    pw = float(cfg.get("pedestal_width", 0.60)) * sf
                    pl = float(cfg.get("pedestal_length", 0.60)) * sf
                    rect_ped = QRectF(cx - pw / 2.0, cy - pl / 2.0, pw, pl)
                    pen_ped = QPen(QColor("#E65A28") if is_selected else QColor("#0369A1"), 1.2)
                    brush_ped = QBrush(QColor(255, 255, 255, 60))
                    painter.setPen(pen_ped)
                    painter.setBrush(brush_ped)
                    painter.drawRect(rect_ped)

            elif ftype == "piles":
                cw = cfg.get("cap_width", 2.20) * sf
                cl = cfg.get("cap_length", 2.20) * sf
                rect_cap = QRectF(cx - cw / 2.0, cy - cl / 2.0, cw, cl)
                
                if is_selected:
                    pen_cap = QPen(QColor("#E65A28"), 2.0)
                    brush_cap = QBrush(QColor(230, 90, 40, 50))
                elif is_preview:
                    pen_cap = QPen(QColor("#64748B"), 1.0, Qt.PenStyle.DashLine)
                    brush_cap = QBrush(QColor(100, 116, 139, 20))
                else:
                    pen_cap = QPen(QColor("#0D9488"), 1.2, Qt.PenStyle.DashLine)
                    brush_cap = QBrush(QColor(13, 148, 136, 30))

                painter.setPen(pen_cap)
                painter.setBrush(brush_cap)
                painter.drawRect(rect_cap)

                # Pilotes
                diam = max(4.0, cfg.get("pile_diameter", 0.60) * sf)
                r_pile = diam / 2.0
                p_cnt = cfg.get("pile_count", 4)
                pile_pen = QPen(QColor("#E65A28") if is_selected else QColor("#0F766E"), 1.2)
                pile_brush = QBrush(QColor(255, 255, 255, 140))
                painter.setPen(pile_pen)
                painter.setBrush(pile_brush)

                off_x = max(r_pile + 1.0, (cw / 2.0) - r_pile - 2.0)
                off_y = max(r_pile + 1.0, (cl / 2.0) - r_pile - 2.0)
                if p_cnt == 1:
                    painter.drawEllipse(QPointF(cx, cy), r_pile, r_pile)
                elif p_cnt == 2:
                    painter.drawEllipse(QPointF(cx, cy - off_y * 0.6), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx, cy + off_y * 0.6), r_pile, r_pile)
                elif p_cnt == 3:
                    painter.drawEllipse(QPointF(cx, cy - off_y * 0.7), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx - off_x * 0.7, cy + off_y * 0.5), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx + off_x * 0.7, cy + off_y * 0.5), r_pile, r_pile)
                else:
                    painter.drawEllipse(QPointF(cx - off_x, cy - off_y), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx + off_x, cy - off_y), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx - off_x, cy + off_y), r_pile, r_pile)
                    painter.drawEllipse(QPointF(cx + off_x, cy + off_y), r_pile, r_pile)

            elif ftype == "strip":
                sw = cfg.get("width", 1.50) * sf
                rect_strip = QRectF(cx - sw / 2.0, cy - sw / 2.0, sw, sw)
                pen_strip = QPen(QColor("#E65A28") if is_selected else QColor("#7C3AED"), 1.5, Qt.PenStyle.DashLine)
                brush_strip = QBrush(QColor(124, 58, 237, 30))
                painter.setPen(pen_strip)
                painter.setBrush(brush_strip)
                painter.drawRect(rect_strip)

            if is_selected or is_cim_mode:
                tag_font = QFont("Segoe UI", 7, QFont.Weight.Bold)
                painter.setFont(tag_font)
                fm = QFontMetrics(tag_font)
                txt = cid
                tw = fm.horizontalAdvance(txt) + 6
                th = fm.height() + 2
                if ftype == "isolated":
                    bw_half = bw / 2.0
                elif ftype == "piles":
                    bw_half = cw / 2.0
                elif ftype == "strip":
                    bw_half = sw / 2.0
                else:
                    bw_half = 15.0
                tag_rect = QRectF(cx - tw / 2.0, cy - bw_half - th - 2.0, tw, th)
                
                bg_col = QColor("#E65A28") if is_selected else QColor("#1E293B")
                txt_col = QColor("#FFFFFF")
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(bg_col))
                painter.drawRoundedRect(tag_rect, 2.0, 2.0)
                painter.setPen(QPen(txt_col))
                painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, txt)

        painter.restore()

    def _draw_columns(self, painter: QPainter):
        if not getattr(self.warehouse, 'is_modeled', True):
            return

        columns = self.warehouse.calculate_columns()
        if not columns:
            return

        painter.save()
        is_ext = getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)
        is_light = getattr(self, 'is_light', True)

        is_sheet = getattr(self, 'is_sheet_mode', False)
        if is_ext:
            prim_brush = QBrush(QColor("#CBD5E1") if is_light else QColor("#334155"))
            prim_pen = QPen(QColor("#94A3B8") if is_light else QColor("#475569"), 0.5 if is_sheet else 1.0)
            sec_brush = QBrush(QColor("#E2E8F0") if is_light else QColor("#2D3748"))
            sec_pen = QPen(QColor("#CBD5E1") if is_light else QColor("#374151"), 0.5 if is_sheet else 1.0)
        else:
            w_col_pen = 0.25 if is_sheet else 1.2
            prim_brush = QBrush(QColor("#10b981"))  # Vibrant Green for primary columns
            prim_pen = QPen(QColor("#059669"), w_col_pen)
            sec_brush = QBrush(QColor("#6990AB"))   # State Blue for secondary columns
            sec_pen = QPen(QColor("#3F6183"), w_col_pen)
        if is_sheet:
            prim_pen.setCosmetic(True)
            sec_pen.setCosmetic(True)

        prim_spec = str(getattr(self.warehouse, 'selected_primary_col', ''))
        sec_spec = str(getattr(self.warehouse, 'selected_secundary_col', ''))
        
        import re
        def _get_dim(s, d):
            m_m = re.search(r'(\d+(?:\.\d+)?)\s*m\b', s, re.IGNORECASE)
            if m_m:
                return float(m_m.group(1))
            m_cm = re.search(r'(\d+(?:\.\d+)?)\s*cm\b', s, re.IGNORECASE)
            if m_cm:
                return float(m_cm.group(1)) / 100.0
            m_in = re.search(r'(\d+(?:\.\d+)?)\s*"', s)
            if m_in:
                return float(m_in.group(1)) * 0.0254
            return d

        # Dimensionamiento real exacto de las columnas (NO anotativo)
        prim_dim = _get_dim(prim_spec, 0.50)
        sec_dim = _get_dim(sec_spec, 0.40)
        prim_sz_px = prim_dim * self.scale_factor
        sec_sz_px = sec_dim * self.scale_factor
        selected_cols = getattr(self, 'selected_foundation_columns', set())
        
        is_prim_ipr = "ipr" in prim_spec.lower()
        is_sec_ipr = "ipr" in sec_spec.lower()

        for col in columns:
            cx = col["x"] * self.scale_factor
            cy = (self.warehouse.length_y - col["y"]) * self.scale_factor
            is_prim = col.get("is_primary", True)
            cid = self.warehouse.get_column_id(col)
            sz = prim_sz_px if is_prim else sec_sz_px
            is_ipr = is_prim_ipr if is_prim else is_sec_ipr
            
            if cid in selected_cols:
                painter.setBrush(QBrush(QColor("#F97316")))
                sel_pen = QPen(QColor("#EA580C"), 0.4 if is_sheet else 2.0)
                if is_sheet:
                    sel_pen.setCosmetic(True)
                painter.setPen(sel_pen)
            else:
                painter.setBrush(prim_brush if is_prim else sec_brush)
                painter.setPen(prim_pen if is_prim else sec_pen)

            if is_ipr and sz > 0.1:
                d = sz
                bf = sz * 0.85
                tf = sz * 0.18
                tw = sz * 0.14
                
                hd = d / 2.0
                hb = bf / 2.0
                hw = tw / 2.0
                y_it = cy - hd + tf
                y_ib = cy + hd - tf

                poly = QPolygonF([
                    QPointF(cx - hb, cy - hd),
                    QPointF(cx + hb, cy - hd),
                    QPointF(cx + hb, y_it),
                    QPointF(cx + hw, y_it),
                    QPointF(cx + hw, y_ib),
                    QPointF(cx + hb, y_ib),
                    QPointF(cx + hb, cy + hd),
                    QPointF(cx - hb, cy + hd),
                    QPointF(cx - hb, y_ib),
                    QPointF(cx - hw, y_ib),
                    QPointF(cx - hw, y_it),
                    QPointF(cx - hb, y_it),
                ])
                painter.drawPolygon(poly)
            else:
                painter.drawRect(QRectF(cx - sz / 2.0, cy - sz / 2.0, sz, sz))

        painter.restore()

    def _draw_openings(self, painter: QPainter):
        if not getattr(self.warehouse, 'is_modeled', True):
            return

        """Draws loading docks, emergency doors, rapid curtains, KO panels, windows, louvers on their assigned host walls."""
        painter.save()
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        wall_thick = max(3.0, 0.25 * self.scale_factor)

        is_tu = "tilt" in self.warehouse.wall_system.lower()
        if is_tu:
            # En Tilt up: NO aplica desfase perimetral exterior a esquinas ni fachadas Este/Oeste.
            # Los muros se alinean a eje y el desfase constructivo aplica en la unión de paneles en ejes internos (junta centrada).
            lat_off_m = 0.0
            front_off_m = 0.0
        else:
            # En precast, el desface frontal aplica uniformemente para las 4 fachadas
            front_off_m = getattr(self.warehouse, 'front_grid_offset', 0.4572)
            lat_off_m = front_off_m

        lat_off_px = lat_off_m * self.scale_factor
        front_off_px = front_off_m * self.scale_factor

        # Mapa de geometría real de paneles de muro para ubicar todos los vanos y Dock Levelers sobre los muros reales (incluyendo resaques)
        panel_geom_2d = self._build_panel_geom_2d_map()

        def draw_opening_on_panel(p_info: dict, width_px: float, depth_px: float, brush: QBrush, pen: QPen, offset_x: float = 0.0):
            if not p_info:
                return
            painter.save()
            if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
                brush = QBrush(QColor("#CBD5E1") if getattr(self, 'is_light', True) else QColor("#334155"))
                pen = QPen(QColor("#94A3B8") if getattr(self, 'is_light', True) else QColor("#4B5563"), 1.0)
            painter.setBrush(brush)
            painter.setPen(pen)

            tx, ty = p_info["tx"], p_info["ty"]
            nx, ny = p_info["nx"], p_info["ny"]
            cx_px = (p_info["cx_m"] + offset_x * tx) * self.scale_factor
            cy_px = (p_info["cy_m"] + offset_x * ty) * self.scale_factor
            hw = width_px * 0.5
            hd = depth_px * 0.5
            poly_op = QPolygonF([
                QPointF(cx_px - hw * tx - hd * nx, cy_px - hw * ty - hd * ny),
                QPointF(cx_px + hw * tx - hd * nx, cy_px + hw * ty - hd * ny),
                QPointF(cx_px + hw * tx + hd * nx, cy_px + hw * ty + hd * ny),
                QPointF(cx_px - hw * tx + hd * nx, cy_px - hw * ty + hd * ny),
            ])
            painter.drawPolygon(poly_op)
            painter.restore()

        # Vanos y Puertas Reales Coordinados (Single Source of Truth: warehouse.placed_wall_openings)
        placed_ops = getattr(self.warehouse, 'placed_wall_openings', [])
        for op in placed_ops:
            f_facade = op.get("facade", "Sur")
            f_clean = str(f_facade).strip().upper()
            wm = max(4.0, op.get("width_m", 1.20) * self.scale_factor)
            op_type = op.get("opening_type", "")
            c_hex = op.get("color_hex", "#38bdf8")
            is_sheet = getattr(self, 'is_sheet_mode', False)

            # En vistas de planta NO se visualizan extractores ni ventanas (solo en elevaciones y cortes)
            # Elimina por completo los bloques celestes (#38BDF8) en el perímetro de muros
            op_t_clean = str(op_type).strip().upper()
            if op_t_clean in ("WINDOW", "LOUVER", "EXHAUST", "EXTRACTOR") or "WINDOW" in op_t_clean or "EXHAUST" in op_t_clean or "LOUVER" in op_t_clean:
                continue

            p_info = self._resolve_opening_wall_pos_2d(op, panel_geom_2d)

            # -----------------------------------------------------------------
            # DOCK LEVELER Y KO DE DOCK LEVELER (Host: Firme, alineado al muro)
            # -----------------------------------------------------------------
            if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                sf = self.scale_factor
                if not p_info:
                    continue
                off_x = float(op.get("offset_x", 0.0) or 0.0)
                pf_x = p_info["pf_x"] + off_x * p_info["tx"]
                pf_y = p_info["pf_y"] + off_x * p_info["ty"]
                in_x = p_info["in_x"]
                in_y = p_info["in_y"]
                tx = p_info["tx"]
                ty = p_info["ty"]

                def pt_dl(u_m: float, v_m: float) -> QPointF:
                    return QPointF(
                        (pf_x + u_m * tx + v_m * in_x) * sf,
                        (pf_y + u_m * ty + v_m * in_y) * sf,
                    )

                w_dl = float(op.get("width_m", 2.00))
                l_dl = float(op.get("height_m", 2.15))
                hw_in = w_dl * 0.50
                L_in = min(l_dl, w_dl * 1.08)
                ft = w_dl * 0.048
                hw_out = hw_in + ft
                L_out = L_in + ft
                hw_wing = hw_out + w_dl * 0.165
                wing_d = ft * 0.85

                painter.save()
                t_frame_qpoly = QPolygonF([
                    pt_dl(-hw_wing, 0.0),
                    pt_dl(-hw_wing, wing_d),
                    pt_dl(-hw_out, wing_d),
                    pt_dl(-hw_out, L_out),
                    pt_dl(hw_out, L_out),
                    pt_dl(hw_out, wing_d),
                    pt_dl(hw_wing, wing_d),
                    pt_dl(hw_wing, 0.0),
                    pt_dl(hw_in, 0.0),
                    pt_dl(hw_in, L_in),
                    pt_dl(-hw_in, L_in),
                    pt_dl(-hw_in, 0.0),
                ])

                if op_type == "DOCK_LEVELER":
                    pen_dl = QPen(QColor("#0F172A"), 0.75 if is_sheet else 1.35)
                    if is_sheet:
                        pen_dl.setCosmetic(True)
                    white_brush = QBrush(QColor("#FFFFFF"))

                    # 1. Relleno blanco de la fosa sobre el firme (oculta el achurado de concreto bajo la rampa)
                    pit_poly = QPolygonF([
                        pt_dl(-hw_in, 0.0),
                        pt_dl(hw_in, 0.0),
                        pt_dl(hw_in, L_in),
                        pt_dl(-hw_in, L_in),
                    ])
                    painter.setBrush(white_brush)
                    painter.setPen(pen_dl)
                    painter.drawPolygon(pit_poly)

                    # 2. Marco perimetral en U con alas en T
                    painter.drawPolygon(t_frame_qpoly)

                    # 3. Placa niveladora interior con holgura lateral/trasera y ceja frontal (lip)
                    gap = w_dl * 0.022
                    hw_deck = hw_in - gap
                    v_deck_back = L_in - gap
                    lip_d = w_dl * 0.032
                    deck_poly = QPolygonF([
                        pt_dl(-hw_deck, lip_d),
                        pt_dl(hw_deck, lip_d),
                        pt_dl(hw_deck, v_deck_back),
                        pt_dl(-hw_deck, v_deck_back),
                    ])
                    painter.drawPolygon(deck_poly)

                    lip_poly = QPolygonF([
                        pt_dl(-hw_deck, 0.0),
                        pt_dl(hw_deck, 0.0),
                        pt_dl(hw_deck, lip_d),
                        pt_dl(-hw_deck, lip_d),
                    ])
                    painter.drawPolygon(lip_poly)
                    # Escalonamiento lateral de la ceja en las esquinas inferiores
                    painter.drawLine(pt_dl(-hw_in, lip_d), pt_dl(-hw_deck, lip_d))
                    painter.drawLine(pt_dl(hw_deck, lip_d), pt_dl(hw_in, lip_d))

                    # 4. Dos topes exteriores (Dock Bumpers) con placa base bajo las alas T
                    v_bp = -w_dl * 0.016
                    v_bm = -w_dl * 0.068
                    for sign in (-1.0, 1.0):
                        u_inner = sign * (hw_in + w_dl * 0.005)
                        u_outer = sign * (hw_out + w_dl * 0.115)
                        u_bp_out = sign * (hw_out + w_dl * 0.128)
                        bp_poly = QPolygonF([
                            pt_dl(u_inner, 0.0),
                            pt_dl(u_bp_out, 0.0),
                            pt_dl(u_bp_out, v_bp),
                            pt_dl(u_inner, v_bp),
                        ])
                        bm_poly = QPolygonF([
                            pt_dl(u_inner, v_bp),
                            pt_dl(u_outer, v_bp),
                            pt_dl(u_outer, v_bm),
                            pt_dl(u_inner, v_bm),
                        ])
                        painter.drawPolygon(bp_poly)
                        painter.drawPolygon(bm_poly)

                else:
                    # DOCK_LEVELER_KO: Marco en U con alas en T en color rojo, fondo transparente y 4 diagonales parciales
                    pen_ko_dl = QPen(QColor("#FF0000" if is_sheet else "#EF4444"), 0.80 if is_sheet else 1.45)
                    if is_sheet:
                        pen_ko_dl.setCosmetic(True)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(pen_ko_dl)

                    # 1. Marco en U con alas en T en rojo (sin relleno opaco para ver el firme debajo)
                    painter.drawPolygon(t_frame_qpoly)

                    # 2. Cuatro segmentos diagonales rojos desde las 4 esquinas interiores apuntando al centro (39%)
                    vc_mid = L_in * 0.50
                    diag_frac = 0.39
                    for u_c, v_c in ((-hw_in, 0.0), (hw_in, 0.0), (-hw_in, L_in), (hw_in, L_in)):
                        u_end = u_c + (0.0 - u_c) * diag_frac
                        v_end = v_c + (vc_mid - v_c) * diag_frac
                        painter.drawLine(pt_dl(u_c, v_c), pt_dl(u_end, v_end))

                    # 3. Barras frontales de Knock-Out en la boca (izquierda y derecha con abertura central)
                    u_ko_in = hw_in * 0.32
                    v_ko_out = -ft * 0.18
                    v_ko_in = ft * 0.28
                    for sign in (-1.0, 1.0):
                        u_a = sign * hw_in
                        u_b = sign * u_ko_in
                        ko_bar = QPolygonF([
                            pt_dl(u_a, v_ko_out),
                            pt_dl(u_b, v_ko_out),
                            pt_dl(u_b, v_ko_in),
                            pt_dl(u_a, v_ko_in),
                        ])
                        painter.drawPolygon(ko_bar)
                    pen_blk = QPen(QColor("#0F172A"), 0.70 if is_sheet else 1.25)
                    if is_sheet:
                        pen_blk.setCosmetic(True)
                    painter.setPen(pen_blk)
                    for sign in (-1.0, 1.0):
                        painter.drawLine(pt_dl(sign * hw_in, 0.0), pt_dl(sign * (hw_in * 0.16), 0.0))

                painter.restore()
                continue

            # Representación arquitectónica precisa según familia en Planta 2D
            if op_type == "EMERGENCY_DOOR":
                # Puerta de emergencia: marco y hoja roja visible en planta
                depth_px = wall_thick * 1.3
                op_brush = QBrush(QColor("#EF4444"))
                op_pen = QPen(QColor("#FFFFFF"), 1.0 if is_sheet else 1.2)
            elif op_type in ("DOCKS", "RAPID_DOOR"):
                # Andenes de carga y cortinas: foso y cortina azul/amarilla
                depth_px = 1.00 * self.scale_factor
                op_brush = QBrush(QColor("#1E3A8A") if op_type == "DOCKS" else QColor("#A855F7"))
                op_pen = QPen(QColor("#1E3A8A") if op_type == "DOCKS" else QColor("#FFFFFF"), 1.0 if is_sheet else 1.5)
            elif op_type == "KNOCK_OUT":
                depth_px = wall_thick * 1.1
                op_brush = QBrush(QColor(245, 158, 11, 100))
                op_pen = QPen(QColor("#F97316"), 1.0 if is_sheet else 1.4, Qt.PenStyle.DashLine)
            elif op_type in ("WINDOW", "LOUVER"):
                depth_px = wall_thick * 0.9
                op_brush = QBrush(QColor("#38BDF8") if op_type == "WINDOW" else QColor("#6990AB"))
                op_pen = QPen(QColor("#0284C7"), 1.0)
            elif op_type == "EXHAUST":
                depth_px = wall_thick * 1.4
                op_brush = QBrush(QColor("#10B981"))
                op_pen = QPen(QColor("#059669"), 1.0 if is_sheet else 1.2)
            else:
                depth_px = wall_thick * 1.1
                op_brush = QBrush(QColor(c_hex))
                op_pen = QPen(QColor("#FFFFFF"), 1.0)

            # Dibujar vano directamente sobre el panel de muro anfitrión (respetando resaques)
            draw_opening_on_panel(p_info, wm, depth_px, op_brush, op_pen, offset_x=float(op.get("offset_x", 0.0) or 0.0))

        # 8. Canalones y Bajadas Pluviales (BAP) en Planta:
        # En la lámina A100 (Planta Arquitectónica) NO se proyectan canalones de cubierta para evitar empalmes con los muros de desplante.
        # Los canalones y bajantes pertenecen a la lámina A110 (Planta de Cubierta).
        is_sheet = getattr(self, 'is_sheet_mode', False)
        if not is_sheet:
            gut_pen = QPen(QColor("#3F6183"), 1.0, Qt.PenStyle.DashLine)
            gut_pen.setCosmetic(True)
            gut_brush = QBrush(QColor(63, 97, 131, 35))
            painter.setPen(gut_pen)
            painter.setBrush(gut_brush)

            pluv_sys = self.warehouse.calculate_pluvial_system()
            for gut in pluv_sys.get("gutters", []):
                poly_pts = gut.get("outer_poly", [])
                if len(poly_pts) >= 4:
                    qpoly = QPolygonF([QPointF(pt[0] * self.scale_factor, pt[1] * self.scale_factor) for pt in poly_pts])
                    painter.drawPolygon(qpoly)

            # Bajantes Pluviales (BAPs) como simbolos a lo largo de canalones y resaques
            bap_size = max(6.0, 0.25 * self.scale_factor)
            bap_brush = QBrush(QColor("#6990AB"))
            bap_pen = QPen(QColor("#BFD1E5"), 1.0)
            bap_pen.setCosmetic(True)
            painter.setBrush(bap_brush)
            painter.setPen(bap_pen)

            for bap in pluv_sys.get("downspouts", []):
                bx = bap["x"] * self.scale_factor
                by = bap["y"] * self.scale_factor
                nx, ny = bap["normal"]
                bap_center_x = bx + (nx * 0.10) * self.scale_factor
                bap_center_y = by + (ny * 0.10) * self.scale_factor
                painter.drawRect(QRectF(bap_center_x - bap_size / 2.0, bap_center_y - bap_size / 2.0, bap_size, bap_size))
        painter.restore()

    def _draw_dimensions(self, painter: QPainter):

        """Dibuja cotas dobles oficiales estilo Revit/HMO exactamente como en Project2.pdf."""
        if not self.warehouse:
            return
        painter.save()
        is_light = getattr(self, 'is_light', True)
        dim_pen = QPen(QColor("#0F172A") if is_light else QColor("#CBD5E1"), 1.0)
        dim_pen.setCosmetic(True)
        painter.setPen(dim_pen)

        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor

        grids_data = self.warehouse.calculate_grids()
        grids_x = grids_data.get("Grids_X", [])
        grids_y = grids_data.get("Grids_Y", [])

        is_sheet = getattr(self, 'is_sheet_mode', False)
        # En planos (mm): Hilera 1 (ejes) a 28mm, Hilera 2 (total) a 40mm; en pantalla (px): 68px y 120px
        offset_inter = 32.0 if is_sheet else 68.0
        offset_total = 45.0 if is_sheet else 120.0
        tick_sz = 1.2 if is_sheet else 3.5

        # Desfases de textos métrico e imperial exactamente ajustados a la línea de cota
        t_off_met = -2.5 if is_sheet else -18.0
        t_off_imp = 2.5 if is_sheet else 5.0
        t_box_w = 38.0 if is_sheet else 90.0
        t_box_h = 3.2 if is_sheet else 12.0

        def meters_to_feet_inches(meters: float) -> str:
            total_inches = meters / 0.0254
            feet = int(total_inches // 12)
            inches = int(round(total_inches % 12))
            if inches == 12:
                feet += 1
                inches = 0
            return f"{feet}' - {inches}\""

        f_imp = QFont("Arial", -1)
        f_met = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            f_imp.setPointSizeF(2.0)
            f_met.setPointSizeF(2.2)
        else:
            f_imp.setPointSize(8)
            f_met.setPointSize(8)
        is_ext = getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False)
        if is_ext:
            dim_pen = QPen(QColor("#D1D5DB") if is_light else QColor("#334155"), 1.0)
            dim_pen.setCosmetic(True)
            painter.setPen(dim_pen)
            text_col = QColor("#9CA3AF") if is_light else QColor("#4B5563")
        else:
            text_col = QColor("#0F172A") if is_light else QColor("#CBD5E1")
        bg_col = QColor("#FFFFFF") if is_light else QColor("#13141a")

        def draw_dim_text(rect: QRectF, font: QFont, text: str):
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(text)
            th = fm.height()
            pad = 0.8 if is_sheet else 2.0
            mask_rect = QRectF(rect.center().x() - tw / 2.0 - pad, rect.center().y() - th / 2.0, tw + 2 * pad, th)
            painter.fillRect(mask_rect, bg_col)
            painter.setPen(text_col)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

        # -----------------------------------------------------------------
        # A) COTAS HORIZONTALES (ARRIBA - TOP)
        # -----------------------------------------------------------------
        y_int = -offset_inter
        y_tot = -offset_total

        # 1. Cotas intermedias entre ejes X (Hilera 1)
        if len(grids_x) > 1:
            x_first = grids_x[0].coordinate * self.scale_factor
            x_last = grids_x[-1].coordinate * self.scale_factor
            painter.drawLine(QPointF(x_first, y_int), QPointF(x_last, y_int))

            for i in range(len(grids_x) - 1):
                xa = grids_x[i].coordinate * self.scale_factor
                xb = grids_x[i+1].coordinate * self.scale_factor
                painter.drawLine(QPointF(xa - tick_sz, y_int - tick_sz), QPointF(xa + tick_sz, y_int + tick_sz))
                painter.drawLine(QPointF(xb - tick_sz, y_int - tick_sz), QPointF(xb + tick_sz, y_int + tick_sz))

                witness_pen = QPen(QColor("#94A3B8"), 0.4 if is_sheet else 0.6)
                witness_pen.setCosmetic(True)
                painter.setPen(witness_pen)
                painter.drawLine(QPointF(xa, y_int - (2.0 if is_sheet else 4)), QPointF(xa, 0))
                painter.drawLine(QPointF(xb, y_int - (2.0 if is_sheet else 4)), QPointF(xb, 0))
                painter.setPen(dim_pen)

                dist_m = grids_x[i+1].coordinate - grids_x[i].coordinate
                str_imp = meters_to_feet_inches(dist_m)
                str_met = f"{dist_m:.2f} m"
                mid_x = (xa + xb) / 2.0

                # Arriba en metros (con negrita)
                painter.setFont(f_met)
                draw_dim_text(QRectF(mid_x - t_box_w/2.0, y_int + t_off_met - t_box_h/2.0, t_box_w, t_box_h), f_met, str_met)
                # Abajo en feet and fractional inches
                painter.setFont(f_imp)
                draw_dim_text(QRectF(mid_x - t_box_w/2.0, y_int + t_off_imp - t_box_h/2.0, t_box_w, t_box_h), f_imp, str_imp)

        # 2. Cota Total X (Hilera 2)
        if len(grids_x) > 1:
            x_tot_start = min(grids_x[0].coordinate, grids_x[-1].coordinate) * self.scale_factor
            x_tot_end = max(grids_x[0].coordinate, grids_x[-1].coordinate) * self.scale_factor
            tot_dist_x = abs(grids_x[-1].coordinate - grids_x[0].coordinate)
        else:
            x_tot_start = 0.0
            x_tot_end = w_px
            tot_dist_x = self.warehouse.width_x

        painter.drawLine(QPointF(x_tot_start, y_tot), QPointF(x_tot_end, y_tot))
        painter.drawLine(QPointF(x_tot_start - tick_sz, y_tot - tick_sz), QPointF(x_tot_start + tick_sz, y_tot + tick_sz))
        painter.drawLine(QPointF(x_tot_end - tick_sz, y_tot - tick_sz), QPointF(x_tot_end + tick_sz, y_tot + tick_sz))

        witness_pen = QPen(QColor("#94A3B8"), 0.4 if is_sheet else 0.6)
        witness_pen.setCosmetic(True)
        painter.setPen(witness_pen)
        painter.drawLine(QPointF(x_tot_start, y_tot - (2.0 if is_sheet else 4)), QPointF(x_tot_start, 0))
        painter.drawLine(QPointF(x_tot_end, y_tot - (2.0 if is_sheet else 4)), QPointF(x_tot_end, 0))
        painter.setPen(dim_pen)

        str_tot_imp_x = meters_to_feet_inches(tot_dist_x)
        str_tot_met_x = f"{tot_dist_x:.2f} m"
        mid_wx = (x_tot_start + x_tot_end) / 2.0
        # Arriba en metros
        painter.setFont(f_met)
        draw_dim_text(QRectF(mid_wx - t_box_w, y_tot + t_off_met - t_box_h/2.0, t_box_w * 2.0, t_box_h), f_met, str_tot_met_x)
        # Abajo en feet and fractional inches
        painter.setFont(f_imp)
        draw_dim_text(QRectF(mid_wx - t_box_w, y_tot + t_off_imp - t_box_h/2.0, t_box_w * 2.0, t_box_h), f_imp, str_tot_imp_x)

        # -----------------------------------------------------------------
        # B) COTAS VERTICALES (IZQUIERDA - LEFT)
        # -----------------------------------------------------------------
        x_int = -offset_inter
        x_tot = -offset_total

        # 1. Cotas intermedias entre ejes Y (Hilera 1)
        if len(grids_y) > 1:
            y_first = (self.warehouse.length_y - grids_y[0].coordinate) * self.scale_factor
            y_last = (self.warehouse.length_y - grids_y[-1].coordinate) * self.scale_factor
            painter.drawLine(QPointF(x_int, y_first), QPointF(x_int, y_last))

            for j in range(len(grids_y) - 1):
                ya = (self.warehouse.length_y - grids_y[j].coordinate) * self.scale_factor
                yb = (self.warehouse.length_y - grids_y[j+1].coordinate) * self.scale_factor
                painter.drawLine(QPointF(x_int - tick_sz, ya - tick_sz), QPointF(x_int + tick_sz, ya + tick_sz))
                painter.drawLine(QPointF(x_int - tick_sz, yb - tick_sz), QPointF(x_int + tick_sz, yb + tick_sz))

                witness_pen = QPen(QColor("#94A3B8"), 0.4 if is_sheet else 0.6)
                witness_pen.setCosmetic(True)
                painter.setPen(witness_pen)
                painter.drawLine(QPointF(x_int - (2.0 if is_sheet else 4), ya), QPointF(0, ya))
                painter.drawLine(QPointF(x_int - (2.0 if is_sheet else 4), yb), QPointF(0, yb))
                painter.setPen(dim_pen)

                dist_my = abs(grids_y[j+1].coordinate - grids_y[j].coordinate)
                str_impy = meters_to_feet_inches(dist_my)
                str_mety = f"{dist_my:.2f} m"
                mid_y = (ya + yb) / 2.0

                painter.save()
                painter.translate(x_int, mid_y)
                painter.rotate(-90)
                # Al estar rotado -90 deg:
                # Arriba de la cota (lado exterior / izquierda de la linea): metros
                # Abajo de la cota (lado interior / derecha de la linea): feet and inches
                painter.setFont(f_met)
                draw_dim_text(QRectF(-t_box_w/2.0, t_off_met - t_box_h/2.0, t_box_w, t_box_h), f_met, str_mety)
                painter.setFont(f_imp)
                draw_dim_text(QRectF(-t_box_w/2.0, t_off_imp - t_box_h/2.0, t_box_w, t_box_h), f_imp, str_impy)
                painter.restore()

        # 2. Cota Total Y (Hilera 2)
        if len(grids_y) > 1:
            y_first = (self.warehouse.length_y - grids_y[0].coordinate) * self.scale_factor
            y_last = (self.warehouse.length_y - grids_y[-1].coordinate) * self.scale_factor
            y_top_tot = min(y_first, y_last)
            y_bot_tot = max(y_first, y_last)
            tot_dist_y = abs(grids_y[-1].coordinate - grids_y[0].coordinate)
        else:
            y_top_tot = 0.0
            y_bot_tot = l_px
            tot_dist_y = self.warehouse.length_y

        painter.drawLine(QPointF(x_tot, y_top_tot), QPointF(x_tot, y_bot_tot))
        painter.drawLine(QPointF(x_tot - tick_sz, y_top_tot - tick_sz), QPointF(x_tot + tick_sz, y_top_tot + tick_sz))
        painter.drawLine(QPointF(x_tot - tick_sz, y_bot_tot - tick_sz), QPointF(x_tot + tick_sz, y_bot_tot + tick_sz))

        witness_pen = QPen(QColor("#94A3B8"), 0.4 if is_sheet else 0.6)
        witness_pen.setCosmetic(True)
        painter.setPen(witness_pen)
        painter.drawLine(QPointF(x_tot - (2.0 if is_sheet else 4), y_top_tot), QPointF(0, y_top_tot))
        painter.drawLine(QPointF(x_tot - (2.0 if is_sheet else 4), y_bot_tot), QPointF(0, y_bot_tot))
        painter.setPen(dim_pen)

        str_tot_imp_y = meters_to_feet_inches(tot_dist_y)
        str_tot_met_y = f"{tot_dist_y:.2f} m"
        mid_ly = (y_top_tot + y_bot_tot) / 2.0

        painter.save()
        painter.translate(x_tot, mid_ly)
        painter.rotate(-90)
        # Arriba de la cota: metros
        painter.setFont(f_met)
        draw_dim_text(QRectF(-t_box_w, t_off_met - t_box_h/2.0, t_box_w * 2.0, t_box_h), f_met, str_tot_met_y)
        # Abajo de la cota: feet and inches
        painter.setFont(f_imp)
        draw_dim_text(QRectF(-t_box_w, t_off_imp - t_box_h/2.0, t_box_w * 2.0, t_box_h), f_imp, str_tot_imp_y)
        painter.restore()

        painter.restore()

    @staticmethod
    def _meters_to_feet_inches(meters: float) -> str:
        total_inches = meters / 0.0254
        feet = int(total_inches // 12)
        inches = int(round(total_inches % 12))
        if inches == 12:
            feet += 1
            inches = 0
        return f"{feet}' - {inches}\""

    def _draw_roof_skylight_dimensions(self, painter: QPainter):
        """Acota los skylights de la crujía del lado derecho de la cubierta:
        - Largo total de los skylights acotado continuamente hacia los dos ejes perimetrales ortogonales (Eje F y Eje A).
        - Posición transversal acotada hacia el eje perimetral de ese lado (Eje 12) y el eje contiguo (Eje 11)."""
        wh = self.warehouse
        if not wh or not getattr(wh, 'is_modeled', True):
            return

        skys = wh.calculate_skylights()
        if not skys:
            return

        grids_data = wh.calculate_grids()
        grids_x = grids_data.get("Grids_X", [])
        grids_y = grids_data.get("Grids_Y", [])
        if len(grids_x) < 2 or len(grids_y) < 2:
            return

        # Filtrar skylights de la crujía del lado derecho (máximo X)
        max_x = max(float(s.get("x", 0.0)) for s in skys)
        right_skys = [s for s in skys if abs(float(s.get("x", 0.0)) - max_x) < 2.0]
        if not right_skys:
            return
        right_skys.sort(key=lambda s: float(s.get("y", 0.0)))

        sf = self.scale_factor
        is_sheet = getattr(self, 'is_sheet_mode', False)
        is_light = getattr(self, 'is_light', True)

        cx_sky_m = float(right_skys[0].get("x", max_x))
        sw_sky_m = float(right_skys[0].get("width", 1.5))
        l_m = float(wh.length_y)

        gx_last = grids_x[-1].coordinate
        gx_prev = grids_x[-2].coordinate

        # Secuencia ordenada de puntos Y desde el eje perimetral superior (0.0) hasta el inferior (l_m)
        y_pts_m = [0.0]
        for sk in right_skys:
            cy_m = float(sk.get("y", 0.0))
            len_m = float(sk.get("length", 12.0))
            y_top_m = cy_m - len_m / 2.0
            y_bot_m = cy_m + len_m / 2.0
            if y_top_m > y_pts_m[-1] + 0.2:
                y_pts_m.append(y_top_m)
            if y_bot_m > y_pts_m[-1] + 0.2:
                y_pts_m.append(y_bot_m)
        if l_m > y_pts_m[-1] + 0.2:
            y_pts_m.append(l_m)

        if len(y_pts_m) < 3:
            return

        # Estilos gráficos oficiales consistentes con Revit/HMO
        dim_pen = QPen(QColor("#0F172A") if is_light else QColor("#CBD5E1"), 0.30 if is_sheet else 0.9)
        dim_pen.setCosmetic(True)
        witness_pen = QPen(QColor("#94A3B8"), 0.22 if is_sheet else 0.6)
        witness_pen.setCosmetic(True)
        text_col = QColor("#0F172A") if is_light else QColor("#CBD5E1")
        bg_col = QColor(255, 255, 255, 235) if is_light else QColor(19, 20, 26, 235)

        tick_sz = 1.0 if is_sheet else 3.0
        t_box_w = 26.0 if is_sheet else 75.0
        t_box_h = 2.6 if is_sheet else 10.0
        t_off_met = -1.6 if is_sheet else -10.0
        t_off_imp = 1.6 if is_sheet else 3.0

        f_imp = QFont("Arial", -1)
        f_met = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            f_imp.setPointSizeF(1.8)
            f_met.setPointSizeF(2.0)
        else:
            f_imp.setPointSize(7)
            f_met.setPointSize(7)

        painter.save()

        def draw_dim_text_local(rect: QRectF, font: QFont, text: str):
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(text)
            th = fm.height()
            pad = 0.6 if is_sheet else 1.8
            mask_rect = QRectF(rect.center().x() - tw / 2.0 - pad, rect.center().y() - th / 2.0, tw + 2 * pad, th)
            painter.fillRect(mask_rect, bg_col)
            painter.setPen(text_col)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

        # -------------------------------------------------------------
        # COTA VERTICAL CONTINUA EN Y (Largo del Sky y distancias a ejes perimetrales F y A)
        # Ubicada POR FUERA DE LA NAVE, AL LADO DERECHO (ESTE)
        # -------------------------------------------------------------
        w_px = gx_last * sf
        dim_x_px = w_px + (14.0 if is_sheet else 45.0)
        sky_edge_x_px = (cx_sky_m + sw_sky_m / 2.0) * sf

        # Línea principal vertical
        painter.setPen(dim_pen)
        painter.drawLine(QPointF(dim_x_px, y_pts_m[0] * sf), QPointF(dim_x_px, y_pts_m[-1] * sf))

        # Ticks y líneas de testigo
        for idx_pt, y_m_val in enumerate(y_pts_m):
            y_px_val = y_m_val * sf
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(dim_x_px - tick_sz, y_px_val - tick_sz), QPointF(dim_x_px + tick_sz, y_px_val + tick_sz))

            is_axis = (idx_pt == 0 or idx_pt == len(y_pts_m) - 1)
            x_start_w = (w_px - (2.0 if is_sheet else 8.0)) if is_axis else sky_edge_x_px
            painter.setPen(witness_pen)
            painter.drawLine(QPointF(x_start_w, y_px_val), QPointF(dim_x_px + (0.8 if is_sheet else 2.5), y_px_val))

        # Textos de cotas en cada intervalo vertical
        for i in range(len(y_pts_m) - 1):
            y_a = y_pts_m[i] * sf
            y_b = y_pts_m[i + 1] * sf
            seg_dist = y_pts_m[i + 1] - y_pts_m[i]
            if seg_dist < 0.2:
                continue
            str_met = f"{seg_dist:.2f} m"
            str_imp = self._meters_to_feet_inches(seg_dist)
            mid_y = (y_a + y_b) / 2.0

            painter.save()
            painter.translate(dim_x_px, mid_y)
            painter.rotate(-90)
            painter.setFont(f_met)
            draw_dim_text_local(QRectF(-t_box_w / 2.0, t_off_met - t_box_h / 2.0, t_box_w, t_box_h), f_met, str_met)
            painter.setFont(f_imp)
            draw_dim_text_local(QRectF(-t_box_w / 2.0, t_off_imp - t_box_h / 2.0, t_box_w, t_box_h), f_imp, str_imp)
            painter.restore()

        # -------------------------------------------------------------
        # COTA HORIZONTAL CONTINUA EN X (Centros de Sky y distancias a ejes perimetrales Oeste y Este)
        # Ubicada en la parte de abajo (Fachada Sur), por DENTRO de la nave, sin chocar con sky o tags
        # -------------------------------------------------------------
        x_centers = sorted(list(set(round(float(s.get("x", 0.0)), 3) for s in skys)))
        gx_first = grids_x[0].coordinate
        gx_last = grids_x[-1].coordinate

        x_pts_m = [gx_first] + [xc for xc in x_centers if gx_first < xc < gx_last] + [gx_last]

        if len(x_pts_m) >= 3:
            # Ubicación Y: en la parte sur por dentro de la nave
            # Margen seguro de 4.5m dentro del paño sur (Y = l_m)
            # Queda a más de 15m de los domos inferiores y sin tocar canalón ni tags
            y_dim_horiz_m = l_m - 4.5
            dim_y_px = y_dim_horiz_m * sf

            # Línea principal horizontal
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(x_pts_m[0] * sf, dim_y_px), QPointF(x_pts_m[-1] * sf, dim_y_px))

            # Ticks y líneas de testigo
            for idx_pt, x_m_val in enumerate(x_pts_m):
                x_px_val = x_m_val * sf
                # Tick oblicuo oficial de cota a 45°
                painter.setPen(dim_pen)
                painter.drawLine(
                    QPointF(x_px_val - tick_sz, dim_y_px + tick_sz),
                    QPointF(x_px_val + tick_sz, dim_y_px - tick_sz)
                )

                # Línea de testigo
                is_grid_bound = (idx_pt == 0 or idx_pt == len(x_pts_m) - 1)
                painter.setPen(witness_pen)
                if is_grid_bound:
                    # En los ejes perimetrales (Eje 1 y Eje 12), el testigo acompaña el eje hacia la cota
                    y_w_start = (l_m - 0.5) * sf
                    painter.drawLine(QPointF(x_px_val, y_w_start), QPointF(x_px_val, dim_y_px - (1.0 if is_sheet else 3.0)))
                else:
                    # En el centro del sky, el testigo baja desde el paño inferior del domo hasta la cota
                    skys_col = [s for s in skys if abs(float(s.get("x", 0.0)) - x_m_val) < 0.5]
                    if skys_col:
                        lowest_sky = max(skys_col, key=lambda s: float(s.get("y", 0.0)))
                        sky_bot_y = (float(lowest_sky.get("y", 0.0)) + float(lowest_sky.get("length", 3.0)) / 2.0) * sf
                        painter.drawLine(QPointF(x_px_val, sky_bot_y + (1.5 if is_sheet else 5.0)), QPointF(x_px_val, dim_y_px + (0.8 if is_sheet else 2.5)))

            # Textos de cotas en cada intervalo horizontal
            for i in range(len(x_pts_m) - 1):
                x_a = x_pts_m[i] * sf
                x_b = x_pts_m[i + 1] * sf
                seg_dist = x_pts_m[i + 1] - x_pts_m[i]
                if seg_dist < 0.2:
                    continue
                str_met = f"{seg_dist:.2f} m"
                str_imp = self._meters_to_feet_inches(seg_dist)
                mid_x = (x_a + x_b) / 2.0

                painter.save()
                painter.setFont(f_met)
                draw_dim_text_local(QRectF(mid_x - t_box_w / 2.0, dim_y_px + t_off_met - t_box_h / 2.0, t_box_w, t_box_h), f_met, str_met)
                painter.setFont(f_imp)
                draw_dim_text_local(QRectF(mid_x - t_box_w / 2.0, dim_y_px + t_off_imp - t_box_h / 2.0, t_box_w, t_box_h), f_imp, str_imp)
                painter.restore()

        painter.restore()

    def _draw_facade_labels(self, painter: QPainter):
        return  # Eliminado segun requerimiento oficial de plano
        """Dibuja indicadores arquitectónicos de fachadas (Norte, Sur, Poniente, Oriente)"""
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        painter.save()
        font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(font)
        is_light = getattr(self, 'is_light', True)
        painter.setPen(QColor("#475569") if is_light else QColor("#64748b"))

        # Fachada Sur (Abajo, en Eje A con andenes)
        painter.save()
        painter.translate(w_px / 2.0, l_px + 82)
        if self.rotation_deg in (90, 270):
            painter.rotate(-self.rotation_deg)
        painter.drawText(QRectF(-140, -10, 280, 20), Qt.AlignmentFlag.AlignCenter, "▼ FACHADA SUR (EJE A) ▼")
        painter.restore()

        # Fachada Norte (Arriba)
        painter.save()
        painter.translate(w_px / 2.0, -88)
        if self.rotation_deg in (90, 270):
            painter.rotate(-self.rotation_deg)
        painter.drawText(QRectF(-140, -10, 280, 20), Qt.AlignmentFlag.AlignCenter, "▲ FACHADA NORTE ▲")
        painter.restore()

        # Fachada Poniente (Izquierda, Eje 1)
        painter.save()
        painter.translate(-88, l_px / 2.0)
        if self.rotation_deg in (0, 180):
            painter.rotate(-90)
        else:
            painter.rotate(-self.rotation_deg)
        painter.drawText(QRectF(-140, -10, 280, 20), Qt.AlignmentFlag.AlignCenter, "◀ FACHADA PONIENTE (EJE 1) ◀")
        painter.restore()

        # Fachada Oriente (Derecha)
        painter.save()
        painter.translate(w_px + 88, l_px / 2.0)
        if self.rotation_deg in (0, 180):
            painter.rotate(90)
        else:
            painter.rotate(-self.rotation_deg)
        painter.drawText(QRectF(-140, -10, 280, 20), Qt.AlignmentFlag.AlignCenter, "▶ FACHADA ORIENTE ▶")
        painter.restore()

        painter.restore()

    def _draw_revit_section_marks(self, painter: QPainter):

        """Dibuja los simbolos de corte oficiales de Revit ubicados exactamente como en Project2.pdf sin chocar con cotas ni muros."""
        if not self.warehouse or not getattr(self.warehouse, 'is_modeled', True):
            return
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        is_light = getattr(self, 'is_light', True)

        is_sheet = getattr(self, 'is_sheet_mode', False)
        # 1. Corte Longitudinal 1 / A300 (Horizontal)
        y_cut1 = l_px * 0.50
        h_off_west = 16.0 if is_sheet else 30.0
        p_head1 = QPointF(-h_off_west, y_cut1)
        p_tail1 = QPointF(w_px + (22.0 if is_sheet else 12.0), y_cut1)

        painter.save()
        if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
            painter.setOpacity(0.18)
        pen_sec = QPen(QColor("#0284C7"), 0.5 if is_sheet else 1.8, Qt.PenStyle.DashDotLine)
        pen_sec.setCosmetic(True)
        painter.setPen(pen_sec)
        painter.drawLine(p_head1, p_tail1)

        # Section Head
        r = 3.8 if is_sheet else 11.5
        painter.setPen(QPen(QColor("#0284C7"), 0.6 if is_sheet else 1.8))
        painter.setBrush(QColor("#FFFFFF") if is_light else QColor("#18283A"))
        painter.drawEllipse(p_head1, r, r)
        painter.drawLine(QPointF(p_head1.x() - r, p_head1.y()), QPointF(p_head1.x() + r, p_head1.y()))

        # Flecha de corte hacia el Norte
        painter.setBrush(QColor("#0284C7"))
        arr_len = 2.6 if is_sheet else 8.0
        arr_w = 1.8 if is_sheet else 5.5
        arrow1 = [
            QPointF(p_head1.x(), p_head1.y() - r - arr_len),
            QPointF(p_head1.x() - arr_w, p_head1.y() - r),
            QPointF(p_head1.x() + arr_w, p_head1.y() - r)
        ]
        painter.drawPolygon(QPolygonF(arrow1))

        painter.setPen(QColor("#0F172A") if is_light else QColor("#FFFFFF"))
        f1 = QFont("Arial", -1, QFont.Weight.Bold)
        f2 = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            f1.setPointSizeF(2.4)
            f2.setPointSizeF(1.9)
        else:
            f1.setPointSize(7)
            f2.setPointSize(6)
        painter.setFont(f1)
        painter.drawText(QRectF(p_head1.x() - r, p_head1.y() - r, r * 2, r), Qt.AlignmentFlag.AlignCenter, "1")
        painter.setFont(f2)
        painter.drawText(QRectF(p_head1.x() - r, p_head1.y(), r * 2, r), Qt.AlignmentFlag.AlignCenter, "A300")

        # Section Tail en el muro derecho
        painter.setPen(QPen(QColor("#0284C7"), 0.8 if is_sheet else 2.8))
        tail_len = 3.5 if is_sheet else 12.0
        painter.drawLine(QPointF(p_tail1.x(), p_tail1.y() - tail_len), QPointF(p_tail1.x(), p_tail1.y() + tail_len))

        # 2. Corte Transversal 2 / A300 (Vertical)
        x_cut2 = w_px * 0.50 + (3.0 if is_sheet else 16.0)
        h_off_north = 16.0 if is_sheet else 30.0
        p_head2 = QPointF(x_cut2, -h_off_north)
        p_tail2 = QPointF(x_cut2, l_px + (24.0 if is_sheet else 12.0))

        painter.setPen(pen_sec)
        painter.drawLine(p_head2, p_tail2)

        # Section Head en y = -h_off
        painter.setPen(QPen(QColor("#0284C7"), 0.6 if is_sheet else 1.8))
        painter.setBrush(QColor("#FFFFFF") if is_light else QColor("#18283A"))
        painter.drawEllipse(p_head2, r, r)
        painter.drawLine(QPointF(p_head2.x() - r, p_head2.y()), QPointF(p_head2.x() + r, p_head2.y()))

        # Flecha de corte hacia el Oriente
        painter.setBrush(QColor("#0284C7"))
        arrow2 = [
            QPointF(p_head2.x() + r + arr_len, p_head2.y()),
            QPointF(p_head2.x() + r, p_head2.y() - arr_w),
            QPointF(p_head2.x() + r, p_head2.y() + arr_w)
        ]
        painter.drawPolygon(QPolygonF(arrow2))

        painter.setPen(QColor("#0F172A") if is_light else QColor("#FFFFFF"))
        painter.setFont(f1)
        painter.drawText(QRectF(p_head2.x() - r, p_head2.y() - r, r * 2, r), Qt.AlignmentFlag.AlignCenter, "2")
        painter.setFont(f2)
        painter.drawText(QRectF(p_head2.x() - r, p_head2.y(), r * 2, r), Qt.AlignmentFlag.AlignCenter, "A300")

        # Section Tail en el muro sur
        painter.setPen(QPen(QColor("#0284C7"), 0.8 if is_sheet else 2.8))
        painter.drawLine(QPointF(p_tail2.x() - tail_len, p_tail2.y()), QPointF(p_tail2.x() + tail_len, p_tail2.y()))
        painter.restore()

    def _draw_revit_elevation_marks(self, painter: QPainter):

        """Dibuja los 4 simbolos de elevacion oficiales de Revit ubicados exactamente como en Project2.pdf."""
        if not self.warehouse or not getattr(self.warehouse, 'is_modeled', True):
            return
        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        is_light = getattr(self, 'is_light', True)

        is_sheet = getattr(self, 'is_sheet_mode', False)
        if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
            painter.save()
            painter.setOpacity(0.18)
        # En planos (mm): Norte y Poniente a 15mm; Sur y Oriente a 18mm para máxima claridad visual
        m_north = 16.0 if is_sheet else 30.0
        m_west = 16.0 if is_sheet else 30.0
        m_east = 22.0 if is_sheet else 30.0
        m_south = 24.0 if is_sheet else 30.0
        marks = [
            (QPointF(w_px * 0.44, -m_north), "1", "A200", "S"),      # Fachada Norte
            (QPointF(-m_west, l_px * 0.38), "2", "A200", "E"),       # Fachada Poniente
            (QPointF(w_px + m_east, l_px * 0.50), "3", "A200", "W"), # Fachada Oriente
            (QPointF(w_px * 0.50, l_px + m_south), "4", "A200", "N") # Fachada Sur
        ]

        r = 3.8 if is_sheet else 10.5
        arr_len = 2.4 if is_sheet else 7.0
        arr_w = 1.8 if is_sheet else 5.0
        f1 = QFont("Arial", -1, QFont.Weight.Bold)
        f2 = QFont("Arial", -1, QFont.Weight.Bold)
        if is_sheet:
            f1.setPointSizeF(2.2)
            f2.setPointSizeF(1.8)
        else:
            f1.setPointSize(6)
            f2.setPointSize(5)

        for pos, detail_num, sheet_num, dir_arrow in marks:
            painter.save()
            painter.setPen(QPen(QColor("#0F172A") if is_light else QColor("#38BDF8"), 0.5 if is_sheet else 1.6))
            painter.setBrush(QColor("#FFFFFF") if is_light else QColor("#18283A"))
            painter.drawEllipse(pos, r, r)

            # Puntero triangular que apunta hacia el interior de la nave
            painter.setBrush(QColor("#0F172A") if is_light else QColor("#38BDF8"))
            if dir_arrow == "S":
                pts = [QPointF(pos.x(), pos.y() + r + arr_len), QPointF(pos.x() - arr_w, pos.y() + r), QPointF(pos.x() + arr_w, pos.y() + r)]
            elif dir_arrow == "N":
                pts = [QPointF(pos.x(), pos.y() - r - arr_len), QPointF(pos.x() - arr_w, pos.y() - r), QPointF(pos.x() + arr_w, pos.y() - r)]
            elif dir_arrow == "W":
                pts = [QPointF(pos.x() - r - arr_len, pos.y()), QPointF(pos.x() - r, pos.y() - arr_w), QPointF(pos.x() - r, pos.y() + arr_w)]
            else: # E
                pts = [QPointF(pos.x() + r + arr_len, pos.y()), QPointF(pos.x() + r, pos.y() - arr_w), QPointF(pos.x() + r, pos.y() + arr_w)]
            painter.drawPolygon(QPolygonF(pts))

            # Línea horizontal divisoria dentro del círculo y textos
            painter.drawLine(QPointF(pos.x() - r, pos.y()), QPointF(pos.x() + r, pos.y()))
            painter.setPen(QColor("#0F172A") if is_light else QColor("#FFFFFF"))
            painter.setFont(f1)
            painter.drawText(QRectF(pos.x() - r, pos.y() - r, r * 2, r), Qt.AlignmentFlag.AlignCenter, detail_num)
            painter.setFont(f2)
            painter.drawText(QRectF(pos.x() - r, pos.y(), r * 2, r), Qt.AlignmentFlag.AlignCenter, sheet_num)
            painter.restore()

        if getattr(self, 'exterior_mode', False) or getattr(self, 'interior_mode', False):
            painter.restore()


    def render_plan_to_sheet(self, painter: QPainter, center_x: float, center_y: float, scale_factor: float, rotation_deg: float = None, is_light: bool = True, show_underlay: bool = True):
        """Renderiza la vista en planta completa del diseño sobre un QPainter de lámina (SheetCanvas) con dimensiones físicas reales en mm y comportamiento annotativo."""
        if not self.warehouse:
            return

        old_scale = self.scale_factor
        old_rot = self.rotation_deg
        old_sheet = getattr(self, 'is_sheet_mode', False)
        old_light = getattr(self, 'is_light', True)

        self.scale_factor = scale_factor
        if rotation_deg is not None:
            self.rotation_deg = rotation_deg
        self.is_sheet_mode = True
        self.is_light = is_light

        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(self.rotation_deg)

        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        painter.translate(-w_px / 2.0, -l_px / 2.0)

        # 1. Floor slab fill
        self._draw_slab(painter)

        # 1.1 Cimentaciones bajo firme y muros (únicamente en lámina de Cimentación)
        if getattr(self, 'is_foundation_mode', False):
            self._draw_foundations(painter)

        # 1.2 Underlay (si existe en diseño)
        if show_underlay and getattr(self, 'underlay_visible', True) and (getattr(self, 'underlay_image', None) or getattr(self, 'underlay_vectors', None)):
            self._draw_underlay(painter)

        # 1.5 Emergency Door 40m Coverage Radii
        if getattr(self, 'show_emergency_radius', True):
            self._draw_emergency_door_radii(painter)

        # 2. Structural Grids (Ejes con burbujas annotativas)
        self._draw_grids(painter)

        # 2.5 Cuartos interiores (cuerpo, relleno y contorno debajo de muros estructurales y columnas)
        self._draw_interior_rooms(painter)

        # 3. Perimeter walls & tilt-up joints
        self._draw_walls(painter)

        # 4. Columns (Primary and Secondary)
        self._draw_columns(painter)

        # 5. Docks & Openings
        self._draw_openings(painter)

        # 5.5 Cuartos exteriores
        self._draw_exterior_rooms(painter)

        # 6. Dimensions (Cotas dobles annotativas)
        self._draw_dimensions(painter)

        # 7.1 Cortes de Seccion Oficiales Revit (1/A300 y 2/A300)
        self._draw_revit_section_marks(painter)

        # 7.2 Simbolos de Elevacion Oficiales Revit (1/A200, 2/A200, 3/A200, 4/A200)
        self._draw_revit_elevation_marks(painter)

        # 7.3 Anotaciones de Dibujo Oficiales Compartidas a Plano (solo si shared_to_sheet == True)
        self._draw_drawing_annotations(painter, only_shared=True)

        # 7.4 Tags de Documentación (claves por categoría: W, D, V, LO, EX, DL, F)
        if getattr(self, 'show_doc_tags', True):
            try:
                self._draw_doc_tags_plan(painter)
            except Exception as e_tag:
                print("[Viewport2D] Error dibujando tags de documentación (planta):", e_tag)

        painter.restore()

        # Restore original state
        self.scale_factor = old_scale
        self.rotation_deg = old_rot
        self.is_sheet_mode = old_sheet
        self.is_light = old_light

    # ------------------------------------------------------------------
    # TAGS DE DOCUMENTACIÓN EN LÁMINAS (Planta A100 / Cimentación A120 / Cubierta A110)
    # ------------------------------------------------------------------
    def _doc_inward(self, x: float, y: float):
        """Vector unitario desde (x, y) [m] hacia el centro de la nave."""
        wh = self.warehouse
        dx = wh.width_x / 2.0 - x
        dy = wh.length_y / 2.0 - y
        n = math.hypot(dx, dy) or 1.0
        return dx / n, dy / n

    def _doc_outward(self, x: float, y: float):
        """Vector unitario desde el centro de la nave hacia (x, y) [m] (hacia afuera)."""
        wh = self.warehouse
        dx = x - wh.width_x / 2.0
        dy = y - wh.length_y / 2.0
        n = math.hypot(dx, dy) or 1.0
        return dx / n, dy / n

    def _doc_wall_targets(self):
        """Por fachada: segmento de muro más largo -> (punto exterior [m], normal hacia afuera)."""
        out = {}
        try:
            walls = self.warehouse.calculate_perimeter_walls()
        except Exception:
            walls = []
        for w in walls:
            fac = str(w.get("facade", "")).upper()
            if fac not in out or w.get("length", 0.0) > out[fac][2]:
                p1 = w.get("p1_ext", w.get("p1"))
                p2 = w.get("p2_ext", w.get("p2"))
                if p1 is None or p2 is None:
                    continue
                t = 0.30
                px = p1[0] + (p2[0] - p1[0]) * t
                py = p1[1] + (p2[1] - p1[1]) * t
                nx, ny = w.get("normal", (0.0, 0.0))
                ox, oy = self._doc_outward(px, py)
                if nx * ox + ny * oy < 0:
                    nx, ny = -nx, -ny
                if abs(nx) + abs(ny) < 1e-6:
                    nx, ny = ox, oy
                if abs(nx) >= abs(ny):
                    nx, ny = (1.0 if nx > 0 else -1.0), 0.0
                else:
                    nx, ny = 0.0, (1.0 if ny > 0 else -1.0)
                out[fac] = ((px, py), (nx, ny), w.get("length", 0.0))
        return out

    def _reserve_symbology_obstacles(self, placer, include_elevations: bool = True):
        """Reserva en TagPlacer las áreas de símbolos de sección, elevación, cotas, muros y título de vista."""
        wh = self.warehouse
        sf = self.scale_factor
        is_sheet = getattr(self, 'is_sheet_mode', False)
        w_px = wh.width_x * sf
        l_px = wh.length_y * sf

        # 1. Símbolos de Sección 1/A300 y 2/A300 + línea de corte inmediata al cabezal
        h_west = 16.0 if is_sheet else 30.0
        h_north = 16.0 if is_sheet else 30.0
        t_east = 22.0 if is_sheet else 12.0
        t_south = 24.0 if is_sheet else 12.0
        r_sec = 5.5 if is_sheet else 16.0
        y_cut1 = l_px * 0.50
        x_cut2 = w_px * 0.50 + (3.0 if is_sheet else 16.0)

        # Cabezal y cola de sección 1/A300 (Horizontal)
        placer.reserve(QRectF(-h_west - r_sec, y_cut1 - r_sec * 1.4, h_west + r_sec, r_sec * 2.4))
        placer.reserve(QRectF(w_px, y_cut1 - r_sec * 0.9, t_east + r_sec, r_sec * 1.8))
        # Cabezal y cola de sección 2/A300 (Vertical)
        placer.reserve(QRectF(x_cut2 - r_sec, -h_north - r_sec, r_sec * 2.5, h_north + r_sec))
        placer.reserve(QRectF(x_cut2 - r_sec, l_px, r_sec * 2.0, t_south + r_sec))

        # 2. Símbolos de Elevación 1..4/A200 (en planta arquitectónica)
        if include_elevations:
            r_el = 5.5 if is_sheet else 15.0
            m_n = 16.0 if is_sheet else 30.0
            m_w = 16.0 if is_sheet else 30.0
            m_e = 22.0 if is_sheet else 30.0
            m_s = 24.0 if is_sheet else 30.0
            placer.reserve(QRectF(w_px * 0.44 - r_el, -m_n - r_el, r_el * 2.0, m_n + r_el))
            placer.reserve(QRectF(-m_w - r_el, l_px * 0.38 - r_el, m_w + r_el, r_el * 2.0))
            placer.reserve(QRectF(w_px, l_px * 0.50 - r_el, m_e + r_el, r_el * 2.0))
            placer.reserve(QRectF(w_px * 0.50 - r_el, l_px, r_el * 2.0, m_s + r_el))

        # 3. Franjas de cotas (Norte y Poniente) y título de vista (Sur) en modo lámina
        if is_sheet:
            placer.reserve_no_box_zone(QRectF(-80.0, -80.0, w_px + 160.0, 56.5))   # Cotas horizontales superiores (y < -23.5)
            placer.reserve_no_box_zone(QRectF(-80.0, -80.0, 56.5, l_px + 160.0))   # Cotas verticales izquierdas (x < -23.5)
            placer.reserve_no_box_zone(QRectF(-40.0, l_px + 21.0, w_px + 80.0, 45.0))  # Título de vista inferior

        # 4. Polígono real interior de la nave para que ningún tag exterior se desplace hacia adentro (respetando resaques)
        raw_pts = list(wh.traced_perimeter_points) if getattr(wh, 'traced_perimeter_points', None) else []
        if len(raw_pts) >= 3:
            poly_pts_obs = [QPointF(float(p[0]) * sf, float(p[1]) * sf) for p in raw_pts]
            placer.reserve_no_box_poly(QPolygonF(poly_pts_obs))
        else:
            placer.reserve_no_box_zone(QRectF(0.0, 0.0, w_px, l_px))

    def _draw_doc_tags_plan(self, painter: QPainter):
        from src.ui.doc_tags import DocTagRegistry, TagPlacer, draw_doc_tag
        wh = self.warehouse
        if not wh or not getattr(wh, 'is_modeled', True):
            return
        reg = DocTagRegistry(wh)
        sf = self.scale_factor
        is_sheet = getattr(self, 'is_sheet_mode', False)
        rot = float(getattr(self, 'rotation_deg', 0.0) or 0.0)
        placer = TagPlacer()
        L = 7.2 if is_sheet else 32.0          # longitud de líder (mm de lámina)
        is_found = getattr(self, 'is_foundation_mode', False)

        # 1. Firme (el único tag que se queda DENTRO del dibujo, se coloca primero antes de reservar muros)
        for fm in (wh.get_firmes() if hasattr(wh, 'get_firmes') else getattr(wh, 'firmes', [])):
            pts = fm.get("points") or []
            if len(pts) < 3 or not fm.get("is_visible", True):
                continue
            key = reg.firme_key(fm)
            if not key:
                continue
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            grids = wh.calculate_grids()
            gxs = [g.coordinate for g in grids.get("Grids_X", [])]
            gys = [g.coordinate for g in grids.get("Grids_Y", [])]
            if len(gxs) > 1:
                cx = min(gxs, key=lambda g: abs(g - cx)) + (gxs[1] - gxs[0]) * 0.5
            if len(gys) > 1:
                cy = min(gys, key=lambda g: abs(g - cy)) + (gys[1] - gys[0]) * 0.5
            draw_doc_tag(painter, None, QPointF(cx * sf, cy * sf), key, is_sheet, counter_rotation=rot, placer=placer)

        # Reservar obstáculos de simbología (secciones, elevaciones, cotas, muros)
        self._reserve_symbology_obstacles(placer, include_elevations=True)

        # 2. Muros (un tag por fachada, hacia AFUERA del dibujo)
        kind_keys = reg.wall_keys
        if "main" in kind_keys:
            w_key = kind_keys["main"]
        elif "lower" in kind_keys and float(getattr(wh, 'block_wall_height', 2.40)) >= 1.0:
            w_key = kind_keys["lower"]
        else:
            w_key = kind_keys.get("upper") or kind_keys.get("lower")
        if w_key:
            for fac, ((px, py), (ox, oy), _ln) in self._doc_wall_targets().items():
                tgt = QPointF(px * sf, py * sf)
                anc = QPointF(tgt.x() + ox * L * 1.45, tgt.y() + oy * L * 1.45)
                draw_doc_tag(painter, tgt, anc, w_key, is_sheet, counter_rotation=rot, placer=placer, push_dir=(ox, oy))

        if is_found:
            return

        # 3. Vanos: puertas, cortinas, ventanas, louvers, extractores (hacia AFUERA del dibujo, sobre el muro real con resaques)
        first_dock_per_type = {}
        panel_geom_tags = self._build_panel_geom_2d_map()

        wall_tag_items = []
        for op in getattr(wh, 'placed_wall_openings', []) or []:
            op_type = op.get("opening_type", "")

            # Los elementos como EX- y V- no llevan tag en planta por estar a cota superior al plano de corte
            if op_type in ("WINDOW", "LOUVER", "EXHAUST", "EXTRACTOR"):
                continue

            # Los DL (Dock Levelers) no llevan tag
            if op_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO"):
                continue

            p_info = self._resolve_opening_wall_pos_2d(op, panel_geom_tags)
            if not p_info:
                continue
            off_x = float(op.get("offset_x", 0.0) or 0.0)
            pf_x = p_info["pf_x"] + off_x * p_info["tx"]
            pf_y = p_info["pf_y"] + off_x * p_info["ty"]
            tgt = QPointF(pf_x * sf, pf_y * sf)
            outward = (p_info["nx"], p_info["ny"])

            key = reg.opening_key(op)
            if key:
                if key.startswith("EX-") or key.startswith("V-") or key.startswith("LO-") or key.startswith("DL-"):
                    continue
                t_coord = tgt.x() if abs(outward[1]) > 0.5 else tgt.y()
                wall_tag_items.append({
                    "tgt": tgt, "key": key, "outward": outward,
                    "tangent_coord": t_coord, "tang_off": (0.0, 0.0)
                })

        # Agrupar tags por fachada / orientación normal y aplicar escalonamiento de 2 líneas si se juntan
        facade_groups = {}
        for item in wall_tag_items:
            f_key = (round(item["outward"][0], 2), round(item["outward"][1], 2))
            facade_groups.setdefault(f_key, []).append(item)

        min_tag_spacing = 9.0 if is_sheet else 40.0
        step_tier = 5.2 if is_sheet else 22.0

        for f_key, group in facade_groups.items():
            group.sort(key=lambda it: it["tangent_coord"])
            tier_last_pos = {}

            for it in group:
                c_pos = it["tangent_coord"]
                # Intentar tier 0 (nivel estándar L * 1.45)
                chosen_tier = 0
                for t in (0, 1, 2):
                    if abs(c_pos - tier_last_pos.get(t, -999999.0)) >= min_tag_spacing:
                        chosen_tier = t
                        break
                else:
                    # Si ambos están ocupados cerca, alternar a tier 1
                    chosen_tier = 1 if abs(c_pos - tier_last_pos.get(1, 0)) >= abs(c_pos - tier_last_pos.get(0, 0)) else 0

                tier_last_pos[chosen_tier] = c_pos
                dist_outward = L * 1.45 + chosen_tier * step_tier
                out_v = it["outward"]
                t_off = it["tang_off"]
                anc = QPointF(it["tgt"].x() + out_v[0] * dist_outward + t_off[0],
                              it["tgt"].y() + out_v[1] * dist_outward + t_off[1])
                draw_doc_tag(painter, it["tgt"], anc, it["key"], is_sheet, counter_rotation=rot, placer=placer, push_dir=out_v)

    def _draw_doc_tags_roof(self, painter: QPainter):
        from src.ui.doc_tags import DocTagRegistry, TagPlacer, draw_doc_tag, tag_box_size
        wh = self.warehouse
        if not wh or not getattr(wh, 'is_modeled', True):
            return
        reg = DocTagRegistry(wh)
        sf = self.scale_factor
        is_sheet = getattr(self, 'is_sheet_mode', False)
        rot = float(getattr(self, 'rotation_deg', 0.0) or 0.0)
        placer = TagPlacer()
        roof_placer = TagPlacer()
        L = 7.2 if is_sheet else 32.0

        grids = wh.calculate_grids()
        gxs = [g.coordinate for g in grids.get("Grids_X", [])]
        gys = [g.coordinate for g in grids.get("Grids_Y", [])]

        try:
            skys = wh.calculate_skylights()
        except Exception:
            skys = []

        # 1. Domos (SKY-01): un tag ENCIMA de CADA elemento (sin líder), escalonando en Y cuando están juntos en X para NUNCA empalmarse
        skys_sorted = sorted(skys, key=lambda s: (round(float(s.get("y", 0.0)), 1), float(s.get("x", 0.0))))
        for idx_sk, sk in enumerate(skys_sorted):
            key = reg.skylight_key(sk)
            if not key:
                continue
            sx, sy = float(sk.get("x", 0.0)), float(sk.get("y", 0.0))
            sw, sl = float(sk.get("width", 1.2)), float(sk.get("length", 3.0))
            tw_sk, th_sk = tag_box_size(painter, key, "hexagon", is_sheet)
            pad_sk = 0.55 if is_sheet else 2.5

            # Detectar si tiene un domo vecino cercano en X en la misma fila
            has_close_neighbor = False
            for other_sk in skys_sorted:
                if other_sk is sk:
                    continue
                if abs(float(other_sk.get("y", 0.0)) - sy) < max(3.0, sl * 0.65):
                    if abs(float(other_sk.get("x", 0.0)) - sx) * sf < (tw_sk + (1.8 if is_sheet else 6.0)):
                        has_close_neighbor = True
                        break

            # Paso vertical garantizado mayor a la altura del tag para que dos tags vecinos en X jamás se toquen
            step_y_sk = max(th_sk + pad_sk * 2.2, min((sl * sf) * 0.22, th_sk * 2.0))
            if has_close_neighbor:
                if idx_sk % 2 == 0:
                    dy_offsets = (-0.58 * step_y_sk, -1.15 * step_y_sk, 0.0, 0.58 * step_y_sk, 1.15 * step_y_sk)
                else:
                    dy_offsets = (0.58 * step_y_sk, 1.15 * step_y_sk, 0.0, -0.58 * step_y_sk, -1.15 * step_y_sk)
            else:
                dy_offsets = (0.0, -0.65 * step_y_sk, 0.65 * step_y_sk, -1.25 * step_y_sk, 1.25 * step_y_sk)

            chosen_sy_px = sy * sf
            for dy_off in dy_offsets:
                cy_try = sy * sf + dy_off
                r_try = QRectF(sx * sf - tw_sk * 0.5 - pad_sk, cy_try - th_sk * 0.5 - pad_sk, tw_sk + pad_sk * 2.0, th_sk + pad_sk * 2.0)
                if placer.free(r_try):
                    chosen_sy_px = cy_try
                    break

            tag_rect_sk = draw_doc_tag(painter, None, QPointF(sx * sf, chosen_sy_px), key, is_sheet, counter_rotation=rot, placer=None)
            placer.reserve(tag_rect_sk.adjusted(-pad_sk, -pad_sk, pad_sk, pad_sk))
            # Reservar el área completa del domo y su tag en roof_placer para que R-01 ni CW-01 caigan encima
            roof_placer.reserve(tag_rect_sk.adjusted(-1.0, -1.0, 1.0, 1.0))
            roof_placer.reserve(QRectF((sx - sw / 2.0) * sf - 1.5, (sy - sl / 2.0) * sf - 1.5, sw * sf + 3.0, sl * sf + 3.0))

        # Reservar pasos de gato, ejes, cumbrera y líneas de corte en roof_placer
        catwalks_list = []
        if getattr(wh, 'catwalk_modeled', False) and hasattr(wh, 'calculate_catwalks'):
            try:
                catwalks_list = wh.calculate_catwalks()
            except Exception:
                catwalks_list = []
            for cw in catwalks_list:
                cw_r = QRectF(
                    float(cw["min_x"]) * sf - 1.5,
                    float(cw["y_min"]) * sf - 1.5,
                    (float(cw["max_x"]) - float(cw["min_x"])) * sf + 3.0,
                    (float(cw["y_max"]) - float(cw["y_min"])) * sf + 3.0,
                )
                roof_placer.reserve(cw_r)

        for gx_c in gxs:
            roof_placer.reserve(QRectF(gx_c * sf - 1.2, 0.0, 2.4, wh.length_y * sf))
        for gy_c in gys:
            y_px = (wh.length_y - gy_c) * sf
            roof_placer.reserve(QRectF(0.0, y_px - 1.2, wh.width_x * sf, 2.4))

        ridge_y_m = wh.length_y * 0.5
        ridge_px = ridge_y_m * sf
        # Reservar banda inmediata sobre la línea de cumbrera / corte longitudinal 1/A300
        ridge_pad_px = 2.6 if is_sheet else 10.0
        roof_placer.reserve(QRectF(0.0, ridge_px - ridge_pad_px, wh.width_x * sf, ridge_pad_px * 2.0))
        x_cut2_px = wh.width_x * sf * 0.50 + (3.0 if is_sheet else 16.0)
        roof_placer.reserve(QRectF(x_cut2_px - 3.5, 0.0, 7.0, wh.length_y * sf))

        # 2. Cubierta (R-01, sin líder): AL CENTRO DE LA CUBIERTA, UNO DE CADA LADO DE LA CUMBRERA
        rw_box, rh_box = tag_box_size(painter, reg.roof_key, "rect", is_sheet)
        pad_r = 0.8 if is_sheet else 3.0
        x_center_px = (wh.width_x * 0.5) * sf

        # Candidatos X ordenados del centro de la cubierta hacia los lados (dentro de las bahías centrales)
        x_cands_px = []
        if len(gxs) >= 2:
            for bi in range(len(gxs) - 1):
                bx0, bx1 = gxs[bi] * sf, gxs[bi + 1] * sf
                for frac in (0.50, 0.32, 0.68, 0.22, 0.78):
                    x_cands_px.append(bx0 + (bx1 - bx0) * frac)
        else:
            for dx_m in (0.0, -6.0, 6.0, -12.0, 12.0, -18.0, 18.0):
                x_cands_px.append((wh.width_x * 0.5 + dx_m) * sf)
        x_cands_px.sort(key=lambda xv: abs(xv - x_center_px))

        # Distancias Y hacia cada lado de la cumbrera (primero en la franja cercana a la cumbrera, luego a media vertiente)
        dy_cands_px = []
        d_restr_m = wh.get_skylight_restriction_distance() if hasattr(wh, 'get_skylight_restriction_distance') else 3.0
        # Punto ideal en la franja libre junto a la cumbrera y puntos alternos a lo largo de la vertiente
        for dy_m in (
            max(1.6, d_restr_m * 0.58),
            max(2.0, d_restr_m * 0.72),
            d_restr_m + 1.5,
            wh.length_y * 0.12,
            wh.length_y * 0.18,
            wh.length_y * 0.25,
            wh.length_y * 0.32,
        ):
            dy_px = dy_m * sf
            if dy_px > ridge_pad_px + rh_box * 0.55 and dy_px < ridge_px - rh_box * 1.5:
                dy_cands_px.append(dy_px)
        if not dy_cands_px:
            dy_cands_px = [max(ridge_pad_px + rh_box, wh.length_y * 0.15 * sf)]

        pt_r_north = None
        pt_r_south = None
        # Intentar primero par simétrico (mismo X al centro de la cubierta, uno arriba y otro abajo de la cumbrera)
        for dy_px in dy_cands_px:
            for cx_px in x_cands_px:
                yn_px = ridge_px - dy_px
                ys_px = ridge_px + dy_px
                rn = QRectF(cx_px - rw_box * 0.5 - pad_r, yn_px - rh_box * 0.5 - pad_r, rw_box + pad_r * 2.0, rh_box + pad_r * 2.0)
                rs = QRectF(cx_px - rw_box * 0.5 - pad_r, ys_px - rh_box * 0.5 - pad_r, rw_box + pad_r * 2.0, rh_box + pad_r * 2.0)
                if roof_placer.free(rn) and roof_placer.free(rs):
                    pt_r_north = QPointF(cx_px, yn_px)
                    pt_r_south = QPointF(cx_px, ys_px)
                    break
            if pt_r_north is not None and pt_r_south is not None:
                break

        # Fallback independiente por vertiente si algún lado requiere ajuste
        if pt_r_north is None:
            for dy_px in dy_cands_px:
                for cx_px in x_cands_px:
                    yn_px = ridge_px - dy_px
                    rn = QRectF(cx_px - rw_box * 0.5 - pad_r, yn_px - rh_box * 0.5 - pad_r, rw_box + pad_r * 2.0, rh_box + pad_r * 2.0)
                    if roof_placer.free(rn):
                        pt_r_north = QPointF(cx_px, yn_px)
                        break
                if pt_r_north is not None:
                    break
        if pt_r_south is None:
            for dy_px in dy_cands_px:
                for cx_px in x_cands_px:
                    ys_px = ridge_px + dy_px
                    rs = QRectF(cx_px - rw_box * 0.5 - pad_r, ys_px - rh_box * 0.5 - pad_r, rw_box + pad_r * 2.0, rh_box + pad_r * 2.0)
                    if roof_placer.free(rs):
                        pt_r_south = QPointF(cx_px, ys_px)
                        break
                if pt_r_south is not None:
                    break

        if pt_r_north is None:
            pt_r_north = QPointF(x_center_px - 10.0, ridge_px - max(5.0, 2.0 * sf))
        if pt_r_south is None:
            pt_r_south = QPointF(x_center_px - 10.0, ridge_px + max(5.0, 2.0 * sf))

        r_rect_n = draw_doc_tag(painter, None, pt_r_north, reg.roof_key, is_sheet, counter_rotation=rot, placer=None)
        placer.reserve(r_rect_n.adjusted(-pad_r, -pad_r, pad_r, pad_r))
        roof_placer.reserve(r_rect_n.adjusted(-pad_r, -pad_r, pad_r, pad_r))

        r_rect_s = draw_doc_tag(painter, None, pt_r_south, reg.roof_key, is_sheet, counter_rotation=rot, placer=None)
        placer.reserve(r_rect_s.adjusted(-pad_r, -pad_r, pad_r, pad_r))
        roof_placer.reserve(r_rect_s.adjusted(-pad_r, -pad_r, pad_r, pad_r))

        # 2.5 Si existe Paso de Gato Central vertical (naves > 25,000 m²), colocar su tag CW-01 sobre el tramo central sin empalmarse
        if catwalks_list and getattr(reg, 'cw_key', None):
            cw_w_box, cw_h_box = tag_box_size(painter, reg.cw_key, "rect", is_sheet)
            for cw in catwalks_list:
                if cw.get("is_central") or str(cw.get("facade", "")).upper() == "CENTRAL":
                    cx_cw_px = float(cw["x"]) * sf
                    y_min_cw = float(cw["y_min"]) * sf
                    y_max_cw = float(cw["y_max"]) * sf
                    # Probar posiciones a lo largo del paso de gato central libres de R-01, domos y ejes
                    chosen_cy_cw = None
                    for frac_y in (0.36, 0.64, 0.25, 0.75, 0.42, 0.58, 0.18, 0.82):
                        cy_try = y_min_cw + (y_max_cw - y_min_cw) * frac_y
                        r_cw_try = QRectF(cx_cw_px - cw_w_box * 0.5 - pad_r, cy_try - cw_h_box * 0.5 - pad_r, cw_w_box + pad_r * 2.0, cw_h_box + pad_r * 2.0)
                        if placer.free(r_cw_try) and abs(cy_try - ridge_px) > (ridge_pad_px + cw_h_box):
                            chosen_cy_cw = cy_try
                            break
                    if chosen_cy_cw is None:
                        chosen_cy_cw = y_min_cw + (y_max_cw - y_min_cw) * 0.35
                    rect_cw_c = draw_doc_tag(painter, None, QPointF(cx_cw_px, chosen_cy_cw), reg.cw_key, is_sheet, counter_rotation=rot, placer=None)
                    placer.reserve(rect_cw_c.adjusted(-pad_r, -pad_r, pad_r, pad_r))

        # Reservar obstáculos de simbología (secciones, cotas, polígono interior de la nave, título de vista) para tags exteriores
        self._reserve_symbology_obstacles(placer, include_elevations=False)

        try:
            pluv = wh.calculate_pluvial_system()
        except Exception:
            pluv = {"gutters": [], "downspouts": []}

        downspouts_list = pluv.get("downspouts", [])

        # Función auxiliar para elegir el punto medio exacto entre dos bajantes BP-01 (para que el líder de CP-01 y CW-01 pase limpio entre dos BP-01)
        def _pick_gap_between_baps_x(x_min_seg: float, x_max_seg: float, dir_k: str, target_frac: float) -> float:
            target_x = x_min_seg + (x_max_seg - x_min_seg) * target_frac
            margin_seg = min(8.0, (x_max_seg - x_min_seg) * 0.12)
            # Filtrar bajantes de la misma fachada (Norte o Sur) dentro del tramo
            fac_baps_x = sorted([
                float(b["x"]) for b in downspouts_list
                if ((float(b["y"]) < wh.length_y * 0.5) if dir_k == "N" else (float(b["y"]) >= wh.length_y * 0.5))
                and (x_min_seg - 1.0 <= float(b["x"]) <= x_max_seg + 1.0)
            ])
            gap_mids = []
            for i_b in range(len(fac_baps_x) - 1):
                gm = 0.5 * (fac_baps_x[i_b] + fac_baps_x[i_b + 1])
                if (x_min_seg + margin_seg) <= gm <= (x_max_seg - margin_seg):
                    if abs(gm * sf - x_cut2_px) > 6.5:
                        gap_mids.append(gm)
            if gap_mids:
                return min(gap_mids, key=lambda m: abs(m - target_x))
            if len(gxs) >= 2:
                mid_cands = []
                for bi in range(len(gxs) - 1):
                    bm = 0.5 * (gxs[bi] + gxs[bi + 1])
                    if (x_min_seg + margin_seg) <= bm <= (x_max_seg - margin_seg):
                        if abs(bm * sf - x_cut2_px) > 6.5:
                            mid_cands.append(bm)
                if mid_cands:
                    return min(mid_cands, key=lambda m: abs(m - target_x))
            return target_x

        # 3. Bajadas pluviales (BP-01): primera franja exterior (L * 1.45), un tag por CADA bajante
        for bap in downspouts_list:
            nx, ny = bap.get("normal", (0.0, 0.0))
            bx = float(bap["x"]) + nx * 0.17
            by = float(bap["y"]) + ny * 0.17
            ox, oy = nx, ny
            if abs(ox) + abs(oy) < 1e-4:
                ox, oy = self._doc_outward(bx, by)
            if abs(ox) >= abs(oy):
                ox, oy = (1.0 if ox > 0 else -1.0), 0.0
            else:
                ox, oy = 0.0, (1.0 if oy > 0 else -1.0)
            tgt = QPointF(bx * sf, by * sf)
            anc = QPointF(tgt.x() + ox * L * 1.45, tgt.y() + oy * L * 1.45)
            draw_doc_tag(painter, tgt, anc, reg.bp_key, is_sheet, counter_rotation=rot, placer=placer, push_dir=(ox, oy))

        # 4. Canalones (CP-01): segunda franja exterior (L * 2.25) alineado al hueco entre dos bajantes BP-01
        best_gutters = {}
        for gut in pluv.get("gutters", []):
            poly = gut.get("outer_poly", [])
            if len(poly) < 4:
                continue
            c1, c2, c3, c4 = poly[:4]
            seg_len = math.hypot(c2[0] - c1[0], c2[1] - c1[1])
            xs_g = [p[0] for p in poly[:4]]
            ys_g = [p[1] for p in poly[:4]]
            avg_x = sum(xs_g) / 4.0
            avg_y = sum(ys_g) / 4.0
            if abs(c2[0] - c1[0]) >= abs(c2[1] - c1[1]):
                if avg_y < wh.length_y * 0.5:
                    ox, oy = 0.0, -1.0
                    dir_key = "N"
                    ty_m = min(ys_g)
                else:
                    ox, oy = 0.0, 1.0
                    dir_key = "S"
                    ty_m = max(ys_g)
                tx_m = _pick_gap_between_baps_x(min(xs_g), max(xs_g), dir_key, 0.28)
            else:
                if avg_x < wh.width_x * 0.5:
                    ox, oy = -1.0, 0.0
                    dir_key = "W"
                    tx_m = min(xs_g)
                else:
                    ox, oy = 1.0, 0.0
                    dir_key = "E"
                    tx_m = max(xs_g)
                ty_m = min(ys_g) + (max(ys_g) - min(ys_g)) * 0.32
            if dir_key not in best_gutters or seg_len > best_gutters[dir_key][0]:
                best_gutters[dir_key] = (seg_len, (tx_m, ty_m), (ox, oy))

        for _dk, (_slen, (mx, my), (ox, oy)) in best_gutters.items():
            tgt = QPointF(mx * sf, my * sf)
            anc = QPointF(tgt.x() + ox * L * 2.25, tgt.y() + oy * L * 2.25)
            draw_doc_tag(painter, tgt, anc, reg.cp_key, is_sheet, counter_rotation=rot, placer=placer, push_dir=(ox, oy))

        # 5. Paso de Gato Perimetral (CW-01): segunda franja exterior (L * 2.25) en el hueco entre dos bajantes BP-01 (lado opuesto a CP-01)
        if catwalks_list and getattr(reg, 'cw_key', None):
            best_cws = {}
            sep_m = wh.get_catwalk_separation() if hasattr(wh, 'get_catwalk_separation') else 1.20
            cw_w_m = float(getattr(wh, 'catwalk_width', 0.60))
            for cw in catwalks_list:
                if cw.get("is_central") or str(cw.get("facade", "")).upper() == "CENTRAL":
                    continue
                span_x = float(cw["max_x"]) - float(cw["min_x"])
                span_y = float(cw["y_max"]) - float(cw["y_min"])
                if span_x > span_y * 2.0:
                    cy_m = float(cw["y"])
                    dir_k = "N" if cy_m < wh.length_y * 0.5 else "S"
                    if dir_k not in best_cws or span_x > best_cws[dir_k][0]:
                        best_cws[dir_k] = (span_x, cw)

            for dir_k, (_sp_x, cw) in best_cws.items():
                oy = -1.0 if dir_k == "N" else 1.0
                cx_m = _pick_gap_between_baps_x(float(cw["min_x"]), float(cw["max_x"]), dir_k, 0.72)
                cy_m = float(cw["y"])
                y_wall_ext_m = cy_m + oy * (sep_m + cw_w_m * 0.5 + 0.35)
                tgt = QPointF(cx_m * sf, cy_m * sf)
                anc = QPointF(tgt.x(), y_wall_ext_m * sf + oy * L * 2.25)
                draw_doc_tag(painter, tgt, anc, reg.cw_key, is_sheet, counter_rotation=rot, placer=placer, push_dir=(0.0, oy))

    def _draw_roof_elements(self, painter: QPainter):
        """Dibuja los elementos arquitectónicos y estructurales de la planta de cubierta (Roof Plan):
        superficie KR-18 engargolada, domos, cumbrera, pendientes, muros perimetrales, pretiles,
        canalones, bajadas pluviales BAP, ejes estructurales, cotas y símbolos de corte Revit.
        ESTRICTAMENTE SINCRONIZADA con el estado de modelado (is_modeled) del proyecto."""
        wh = self.warehouse
        if not wh:
            return

        # Si aún no se ha modelado la nave en el proyecto, solo mostrar la retícula de ejes y cotas coordinadas
        if not getattr(wh, 'is_modeled', True):
            if getattr(self, 'show_grids', True):
                self._draw_grids(painter)
            if getattr(self, 'show_dimensions', True):
                self._draw_dimensions(painter)
            return

        w_m = getattr(wh, 'width_x', 120.0)
        l_m = getattr(wh, 'length_y', 60.0)
        sf = self.scale_factor
        w_px = w_m * sf
        l_px = l_m * sf

        # Polígono de trazo real de la nave
        raw_pts = list(wh.traced_perimeter_points) if getattr(wh, 'traced_perimeter_points', None) else []
        if len(raw_pts) < 3:
            poly_m = [(0.0, 0.0), (w_m, 0.0), (w_m, l_m), (0.0, l_m)]
        else:
            poly_m = [tuple(p) for p in raw_pts]
            if len(poly_m) >= 4 and math.isclose(poly_m[0][0], poly_m[-1][0], abs_tol=1e-3) and math.isclose(poly_m[0][1], poly_m[-1][1], abs_tol=1e-3):
                poly_m.pop()

        roof_qpoly = QPolygonF([QPointF(p[0] * sf, p[1] * sf) for p in poly_m])

        # 1. Base de huella de la nave
        painter.setPen(QPen(QColor("#CBD5E1"), 1.0))
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawPolygon(roof_qpoly)

        # 2. Superficie de Cubierta Metálica Engargolada / Acanalada (Hatch Arquitectónico de Lámina)
        roof_path = QPainterPath()
        roof_path.addPolygon(roof_qpoly)

        painter.save()
        painter.setClipPath(roof_path)

        is_sheet_hatch = getattr(self, 'is_sheet_mode', False)

        # Relleno base perlado metálico de lámina arquitectónica
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawPolygon(roof_qpoly)

        min_x = min(p[0] for p in poly_m)
        max_x = max(p[0] for p in poly_m)
        min_y = min(p[1] for p in poly_m)
        max_y = max(p[1] for p in poly_m)
        ridge_y_m = (min_y + max_y) / 2.0
        grids = wh.calculate_grids()
        grids_x = grids.get("Grids_X", [])

        # Módulo de acanalado de lámina (ajustado para máxima nitidez tanto en lámina A110 como en pantalla)
        seam_spacing_m = wh.get_effective_roof_sheet_width() if hasattr(wh, 'get_effective_roof_sheet_width') else 0.4572
        raw_pitch_px = seam_spacing_m * sf
        min_pitch_px = 2.1 if is_sheet_hatch else 7.5
        if raw_pitch_px < min_pitch_px:
            mult_k = max(1, int(math.ceil(min_pitch_px / max(1e-4, raw_pitch_px))))
            pitch_px = raw_pitch_px * mult_k
        else:
            pitch_px = raw_pitch_px

        # Plumas para cresta doble (engargolado/cresta trapezoidal ||) y nervadura intermedia de valle (|)
        if is_sheet_hatch:
            pen_rib_main = QPen(QColor(100, 116, 139, 150), 0.22)
            pen_rib_flank = QPen(QColor(148, 163, 184, 125), 0.14)
            pen_valley = QPen(QColor(203, 213, 225, 110), 0.12)
            flute_shade_brush = QBrush(QColor(226, 232, 240, 75))
        else:
            # En la vista preliminar de cubierta: líneas grises más tenues y sutiles
            pen_rib_main = QPen(QColor(148, 163, 184, 85), 0.45)
            pen_rib_flank = QPen(QColor(180, 192, 208, 65), 0.35)
            pen_valley = QPen(QColor(203, 213, 225, 55), 0.30)
            flute_shade_brush = QBrush(QColor(226, 232, 240, 38))
        pen_rib_main.setCosmetic(True)
        pen_rib_flank.setCosmetic(True)
        pen_valley.setCosmetic(True)

        x_start_px = min_x * sf
        x_end_px = max_x * sf
        flank_dx = pitch_px * 0.21
        valley_dx = pitch_px * 0.60

        cur_x_px = x_start_px
        while cur_x_px <= x_end_px:
            # Franja sombreada sutil de la cresta acanalada de la lámina
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(flute_shade_brush)
            painter.drawRect(QRectF(cur_x_px, 0.0, flank_dx, l_px))

            # Cresta principal de lámina (línea izquierda del engargolado)
            painter.setPen(pen_rib_main)
            painter.drawLine(QPointF(cur_x_px, 0.0), QPointF(cur_x_px, l_px))

            # Flanco paralelo de cresta (doble línea característica de lámina acanalada)
            if cur_x_px + flank_dx < x_end_px:
                painter.setPen(pen_rib_flank)
                painter.drawLine(QPointF(cur_x_px + flank_dx, 0.0), QPointF(cur_x_px + flank_dx, l_px))

            # Nervadura menor intermedia en el valle del panel de lámina
            if cur_x_px + valley_dx < x_end_px:
                painter.setPen(pen_valley)
                painter.drawLine(QPointF(cur_x_px + valley_dx, 0.0), QPointF(cur_x_px + valley_dx, l_px))

            cur_x_px += pitch_px

        # 2.5 Franja de Restricción Normativa (Hatch Rojo en Planta Roof Preliminar)
        # Aplica hacia el perímetro de la nave y hacia la cumbrera
        if getattr(self, 'is_roof_mode', False) and not getattr(self, 'is_sheet_mode', False):
            d_restr = wh.get_skylight_restriction_distance() if hasattr(wh, 'get_skylight_restriction_distance') else 3.0
            norm_name = getattr(wh, 'skylight_norm', 'FM')

            painter.save()
            # Hatch diagonal rojo semi-transparente
            restr_pen = QPen(QColor(239, 68, 68, 220), 0.75, Qt.PenStyle.DashLine)
            restr_pen.setCosmetic(True)
            painter.setPen(restr_pen)

            # Usamos QBrush con patrón de líneas cruzadas rojas y fondo suave
            hatch_brush = QBrush(QColor(239, 68, 68, 45), Qt.BrushStyle.DiagCrossPattern)
            painter.setBrush(hatch_brush)

            # Polígono de restricción perimetral: exterior menos interior desfasado d_restr
            d_px = d_restr * sf
            # 1. Banda perimetral: Franja exterior de ancho d_restr
            # Camino exterior
            path_outer = QPainterPath()
            path_outer.addPolygon(roof_qpoly)

            # Camino interior contraído exactamente d_restr en todas las aristas del perímetro
            path_inner = QPainterPath()
            if len(poly_m) == 4 and min_x == 0.0 and min_y == 0.0:
                inner_rect = QRectF(d_px, d_px, max(0.0, w_px - 2.0 * d_px), max(0.0, l_px - 2.0 * d_px))
                path_inner.addRect(inner_rect)
            else:
                # Offset poligonal perpendicular exacto para cada arista
                n_poly = len(poly_m)
                signed_area = 0.5 * sum(poly_m[k][0] * poly_m[(k+1)%n_poly][1] - poly_m[(k+1)%n_poly][0] * poly_m[k][1] for k in range(n_poly))
                ccw = (signed_area > 0)
                shifted_edges = []
                for k in range(n_poly):
                    p1 = poly_m[k]
                    p2 = poly_m[(k+1)%n_poly]
                    edx = p2[0] - p1[0]
                    edy = p2[1] - p1[1]
                    eL = math.hypot(edx, edy)
                    if eL > 1e-6:
                        enx = (-edy / eL) if ccw else (edy / eL)
                        eny = (edx / eL) if ccw else (-edx / eL)
                        s1 = (p1[0] + enx * d_restr, p1[1] + eny * d_restr)
                        s2 = (p2[0] + enx * d_restr, p2[1] + eny * d_restr)
                        shifted_edges.append((s1, s2))

                inner_pts = []
                m_edges = len(shifted_edges)
                for k in range(m_edges):
                    (p1a, p1b) = shifted_edges[(k - 1) % m_edges]
                    (p2a, p2b) = shifted_edges[k]
                    x1, y1 = p1a
                    x2, y2 = p1b
                    x3, y3 = p2a
                    x4, y4 = p2b
                    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
                    if abs(denom) > 1e-6:
                        ix = ((x1*y2 - y1*x2)*(x3 - x4) - (x1 - x2)*(x3*y4 - y3*x4)) / denom
                        iy = ((x1*y2 - y1*x2)*(y3 - y4) - (y1 - y2)*(x3*y4 - y3*x4)) / denom
                        inner_pts.append(QPointF(ix * sf, iy * sf))
                    else:
                        inner_pts.append(QPointF(x3 * sf, y3 * sf))

                if inner_pts:
                    path_inner.addPolygon(QPolygonF(inner_pts))

            path_perim_strip = path_outer.subtracted(path_inner)
            painter.drawPath(path_perim_strip)

            # 2. Banda de cumbrera: Franja de ancho 2 * d_restr centrada en la cumbrera
            ridge_strip_rect = QRectF(min_x * sf, (ridge_y_m - d_restr) * sf, (max_x - min_x) * sf, 2.0 * d_restr * sf)
            path_ridge_strip = QPainterPath()
            path_ridge_strip.addRect(ridge_strip_rect)
            # Solo la parte que interseca la cubierta
            path_ridge_clipped = path_ridge_strip.intersected(path_outer)
            painter.drawPath(path_ridge_clipped)

            # 3. Etiquetas explicativas sobre las zonas restringidas
            painter.setPen(QColor("#DC2626"))
            f_restr = QFont("Segoe UI", 3, QFont.Weight.Bold)
            f_restr.setPixelSize(max(8, int(1.8 * sf)))
            painter.setFont(f_restr)
            label_text = f"ZONA RESTRINGIDA {norm_name}: {d_restr:.2f} m"
            
            # Etiqueta en cumbrera
            lbl_ridge_rect = QRectF((min_x + 6.0) * sf, (ridge_y_m - 1.2) * sf, 220.0, 16.0)
            painter.drawText(lbl_ridge_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"CUMBRERA - {label_text}")

            # Etiqueta en perímetro
            lbl_perim_rect = QRectF((min_x + 6.0) * sf, (min_y + d_restr / 2.0 - 0.6) * sf, 220.0, 16.0)
            painter.drawText(lbl_perim_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"PERÍMETRO - {label_text}")

            painter.restore()

        # 3. Domos Translúcidos / Láminas Traslúcidas (Skylights) sobre la cubierta
        # Si están modelados se dibujan sólidos/definitivos; si aún no se modelan se muestran como PREVIEW preliminar punteado y translúcido
        skylights = wh.calculate_skylights()
        is_modeled_sky = getattr(wh, 'skylights_modeled', False)
        sky_type = getattr(wh, 'skylight_type', 'domo')

        if is_modeled_sky:
            pen_kerb = QPen(QColor("#334155"), 0.6)
            pen_kerb.setCosmetic(True)
            brush_kerb = QBrush(QColor("#CBD5E1"))

            pen_dome_frame = QPen(QColor("#0284C7"), 0.5)
            pen_dome_frame.setCosmetic(True)
            brush_dome_trans = QBrush(QColor(224, 242, 254, 210))

            pen_lamina = QPen(QColor("#0284C7"), 0.4)
            pen_lamina.setCosmetic(True)
            brush_lamina = QBrush(QColor(186, 230, 253, 180))
            pen_ridge_domo = QPen(QColor("#0369A1"), 0.5, Qt.PenStyle.DashLine)
            pen_ridge_domo.setCosmetic(True)
        else:
            # ESTILO PREVIEW PRELIMINAR (Interactivo durante la edición de parámetros antes de pulsar 'Modelar')
            pen_kerb = QPen(QColor("#F59E0B"), 0.6, Qt.PenStyle.DashLine)
            pen_kerb.setCosmetic(True)
            brush_kerb = QBrush(QColor(245, 158, 11, 40))

            pen_dome_frame = QPen(QColor("#EA580C"), 0.5, Qt.PenStyle.DashLine)
            pen_dome_frame.setCosmetic(True)
            brush_dome_trans = QBrush(QColor(254, 215, 170, 110))

            pen_lamina = QPen(QColor("#F59E0B"), 0.5, Qt.PenStyle.DashLine)
            pen_lamina.setCosmetic(True)
            brush_lamina = QBrush(QColor(254, 243, 199, 120))
            pen_ridge_domo = QPen(QColor("#D97706"), 0.5, Qt.PenStyle.DotLine)
            pen_ridge_domo.setCosmetic(True)

        for sky in skylights:
            cx_domo = sky["x"]
            cy_domo = sky["y"]
            d_w = sky["width"]
            d_l = sky["length"]

            rect_outer = QRectF((cx_domo - d_w/2.0) * sf, (cy_domo - d_l/2.0) * sf, d_w * sf, d_l * sf)

            if sky_type == "domo":
                # Representación tipo Domo Arquitectónico con bordillo perimetral y cúpula central con arista
                # 1. Bordillo perimetral de soporte
                painter.setPen(pen_kerb)
                painter.setBrush(brush_kerb)
                painter.drawRect(rect_outer)

                # 2. Cúpula termoformada interior translúcida
                kw = min(0.12 * sf, rect_outer.width() * 0.12)
                kh = min(0.12 * sf, rect_outer.height() * 0.08)
                rect_inner = rect_outer.adjusted(kw, kh, -kw, -kh)
                painter.setPen(pen_dome_frame)
                painter.setBrush(brush_dome_trans)
                painter.drawRoundedRect(rect_inner, max(2.0, 0.1 * sf), max(2.0, 0.1 * sf))

                # 3. Línea de cumbrera abovedada (arista central longitudinal del domo tipo cúpula)
                painter.setPen(pen_ridge_domo)
                painter.drawLine(
                    QPointF(rect_inner.center().x(), rect_inner.top()),
                    QPointF(rect_inner.center().x(), rect_inner.bottom())
                )
            else:
                # Representación tipo Lámina Traslúcida engargolada en el mismo paño de la cubierta
                painter.setBrush(brush_lamina)
                painter.setPen(pen_lamina)
                painter.drawRect(rect_outer)

        # 3.5 Paso de Gato (Catwalk) sobre la cubierta (perimetral continuo a 1.20m del borde exterior)
        if getattr(wh, 'catwalk_modeled', False) and hasattr(wh, 'calculate_catwalks'):
            is_sheet_cw = getattr(self, 'is_sheet_mode', False)
            catwalks = wh.calculate_catwalks()
            pen_cw_border = QPen(QColor("#1E293B"), 0.35 if is_sheet_cw else 1.1)
            pen_cw_border.setCosmetic(True)
            pen_cw_grate = QPen(QColor("#475569"), 0.20 if is_sheet_cw else 0.7)
            pen_cw_grate.setCosmetic(True)
            brush_cw = QBrush(QColor(148, 163, 184, 195))

            for cw in catwalks:
                poly_pts = cw.get("polygon", [])
                if len(poly_pts) >= 4:
                    qpoly_cw = QPolygonF([QPointF(float(px) * sf, float(py) * sf) for px, py in poly_pts])
                    painter.setPen(pen_cw_border)
                    painter.setBrush(brush_cw)
                    painter.drawPolygon(qpoly_cw)

                    outer_edge = cw.get("outer_edge", [poly_pts[0], poly_pts[1]])
                    inner_edge = cw.get("inner_edge", [poly_pts[3], poly_pts[2]])
                    o1, o2 = outer_edge[0], outer_edge[1]
                    i1, i2 = inner_edge[0], inner_edge[1]

                    painter.save()
                    clip_path_cw = QPainterPath()
                    clip_path_cw.addPolygon(qpoly_cw)
                    painter.setClipPath(clip_path_cw, Qt.ClipOperation.IntersectClip)
                    painter.setPen(pen_cw_grate)

                    # Largueros longitudinales interiores (al 25% y 75% del ancho del tramo)
                    for t_rail in (0.25, 0.75):
                        rx1 = (o1[0] + t_rail * (i1[0] - o1[0])) * sf
                        ry1 = (o1[1] + t_rail * (i1[1] - o1[1])) * sf
                        rx2 = (o2[0] + t_rail * (i2[0] - o2[0])) * sf
                        ry2 = (o2[1] + t_rail * (i2[1] - o2[1])) * sf
                        painter.drawLine(QPointF(rx1, ry1), QPointF(rx2, ry2))

                    # Travesaños perpendiculares de rejilla metálica (cada 1.0 m)
                    seg_len = max(
                        math.hypot(o2[0] - o1[0], o2[1] - o1[1]),
                        math.hypot(i2[0] - i1[0], i2[1] - i1[1])
                    )
                    if seg_len > 0.2:
                        n_steps = max(1, int(round(seg_len / 1.0)))
                        for k_step in range(1, n_steps):
                            u_t = k_step / float(n_steps)
                            gx1 = (o1[0] + u_t * (o2[0] - o1[0])) * sf
                            gy1 = (o1[1] + u_t * (o2[1] - o1[1])) * sf
                            gx2 = (i1[0] + u_t * (i2[0] - i1[0])) * sf
                            gy2 = (i1[1] + u_t * (i2[1] - i1[1])) * sf
                            painter.drawLine(QPointF(gx1, gy1), QPointF(gx2, gy2))

                    painter.restore()
                else:
                    rx = float(cw["min_x"]) * sf
                    ry = float(cw["y_min"]) * sf
                    rw = (float(cw["max_x"]) - float(cw["min_x"])) * sf
                    rh = (float(cw["y_max"]) - float(cw["y_min"])) * sf
                    rect_cw = QRectF(rx, ry, rw, rh)
                    painter.setPen(pen_cw_border)
                    painter.setBrush(brush_cw)
                    painter.drawRect(rect_cw)

        # 4. Caballete y Línea de Cumbrera (Ridge Cap Flashing & Ridge Line)
        ridge_y_px = ridge_y_m * sf
        cab_half_px = max(0.45 if is_sheet_hatch else 1.8, 0.22 * sf)
        painter.setPen(QPen(QColor("#64748B"), 0.20 if is_sheet_hatch else 0.7))
        painter.setBrush(QBrush(QColor("#F1F5F9")))
        painter.drawRect(QRectF(min_x * sf, ridge_y_px - cab_half_px, (max_x - min_x) * sf, cab_half_px * 2.0))
        pen_ridge = QPen(QColor("#1E293B"), 0.5, Qt.PenStyle.DashDotLine)
        pen_ridge.setCosmetic(True)
        painter.setPen(pen_ridge)
        painter.drawLine(QPointF(min_x * sf, ridge_y_px), QPointF(max_x * sf, ridge_y_px))

        painter.restore()  # End clip

        # 5. Símbolo Oficial de Pendiente de Cubierta (acorde a la tabla de simbología)
        slope_pct = getattr(wh, 'slope_percent', 2.0)
        slope_top_txt = f"PENDIENTE {slope_pct:.1f}%"
        is_sheet_sl = getattr(self, 'is_sheet_mode', False)
        painter.save()
        f_sl_top = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_sl_bot = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        if is_sheet_sl:
            f_sl_top.setPointSizeF(2.5)
            f_sl_bot.setPointSizeF(2.0)
        else:
            f_sl_top.setPixelSize(max(8, int(2.0 * sf)))
            f_sl_bot.setPixelSize(max(7, int(1.6 * sf)))
        f_sl_top.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_sl_bot.setHintingPreference(QFont.HintingPreference.PreferNoHinting)

        arrow_x_coords = []
        if len(grids_x) >= 3:
            # Elegir centros de bahía libres de domos y alejados de la línea de corte central y muros
            free_bays = []
            for bi in range(len(grids_x) - 1):
                bx = 0.5 * (grids_x[bi].coordinate + grids_x[bi + 1].coordinate)
                if abs(bx - w_m * 0.50) < 3.5:
                    continue
                has_sky = any(abs(float(sk.get("x", 0.0)) - bx) < (float(sk.get("width", 1.2)) * 0.5 + 2.0) for sk in skylights)
                if not has_sky:
                    free_bays.append(bx)
            valid_west = [b for b in free_bays if b >= 6.0 and b <= w_m * 0.45]
            valid_east = [b for b in free_bays if b >= w_m * 0.55 and b <= (w_m - 6.0)]
            w_cand = valid_west[0] if valid_west else (free_bays[0] if free_bays else w_m * 0.25)
            e_cand = valid_east[-1] if valid_east else (free_bays[-1] if len(free_bays) >= 2 else w_m * 0.75)
            if abs(w_cand - e_cand) > 10.0:
                arrow_x_coords = [w_cand, e_cand]
            else:
                arrow_x_coords = [w_cand]
        elif len(grids_x) >= 2:
            arrow_x_coords = [0.5 * (grids_x[-2].coordinate + grids_x[-1].coordinate)]
        else:
            arrow_x_coords = [w_m * 0.35]

        def _draw_slope_mark(cx_px: float, cy_px: float, dir_sign: float):
            """Dibuja el símbolo oficial de pendiente (línea con media punta de flecha + PENDIENTE X% / SLOPE)."""
            arr_len = 8.5 if is_sheet_sl else max(22.0, 4.0 * sf)
            barb_l = 2.6 if is_sheet_sl else max(7.0, 1.2 * sf)
            barb_w = 1.15 if is_sheet_sl else max(3.5, 0.55 * sf)
            pen_w_sl = 0.22 if is_sheet_sl else 1.1

            y_from = cy_px - dir_sign * (arr_len / 2.0)
            y_to = cy_px + dir_sign * (arr_len / 2.0)
            painter.setPen(QPen(QColor("#000000"), pen_w_sl))
            painter.drawLine(QPointF(cx_px, y_from), QPointF(cx_px, y_to))

            # Textos PENDIENTE X.X% y SLOPE con halo blanco limpio
            painter.setFont(f_sl_top)
            fm_t = QFontMetricsF(f_sl_top, painter.device()) if painter.device() else QFontMetricsF(f_sl_top)
            tw = fm_t.horizontalAdvance(slope_top_txt) + (1.2 if is_sheet_sl else 4.0)
            th_t = fm_t.height()
            th_b = th_t * 0.85

            # Si la flecha está en la mitad Este o rebasaría hacia el muro perimetral, colocar el texto a la IZQUIERDA
            space_right = (w_m * sf) - cx_px
            put_left = (cx_px > w_m * sf * 0.52) or (space_right < (tw + (6.0 if is_sheet_sl else 20.0)))

            if put_left:
                tx = cx_px - tw - (1.0 if is_sheet_sl else 4.0)
                barb_dir = 1.0   # media cuña hacia la derecha
            else:
                tx = cx_px + (1.0 if is_sheet_sl else 4.0)
                barb_dir = -1.0  # media cuña hacia la izquierda

            # Media punta de flecha sólida (cuña negra en el extremo hacia donde baja la pendiente)
            wedge = QPolygonF([
                QPointF(cx_px, y_to),
                QPointF(cx_px + barb_dir * barb_w, y_to - dir_sign * barb_l),
                QPointF(cx_px, y_to - dir_sign * barb_l),
            ])
            painter.setBrush(QBrush(QColor("#000000")))
            painter.drawPolygon(wedge)

            ty = cy_px - (th_t + th_b) * 0.5
            bg_r = QRectF(tx - 0.3, ty - 0.2, tw + 0.6, th_t + th_b + 0.4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 225)))
            painter.drawRect(bg_r)

            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(tx, ty, tw, th_t), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, slope_top_txt)
            painter.setFont(f_sl_bot)
            painter.setPen(QColor("#71717A"))
            painter.drawText(QRectF(tx, ty + th_t * 0.92, tw, th_b), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "SLOPE")

        for ax_m in arrow_x_coords:
            ax_px = ax_m * sf
            yn_target = 0.0
            for p1, p2 in zip(poly_m, poly_m[1:] + [poly_m[0]]):
                if min(p1[0], p2[0]) - 0.1 <= ax_m <= max(p1[0], p2[0]) + 0.1 and abs(p2[0] - p1[0]) > 1e-4:
                    t = (ax_m - p1[0]) / (p2[0] - p1[0])
                    y_int = p1[1] + t * (p2[1] - p1[1])
                    if y_int < ridge_y_m:
                        yn_target = max(yn_target, y_int)

            # Colocar en la franja representativa de cada vertiente con separación limpia respecto a la cumbrera
            if ridge_y_m - yn_target > 4.0:
                cy_n = (ridge_y_m - max(4.5, (ridge_y_m - yn_target) * 0.38)) * sf
                _draw_slope_mark(ax_px, cy_n, -1.0)

            ys_target = l_m
            for p1, p2 in zip(poly_m, poly_m[1:] + [poly_m[0]]):
                if min(p1[0], p2[0]) - 0.1 <= ax_m <= max(p1[0], p2[0]) + 0.1 and abs(p2[0] - p1[0]) > 1e-4:
                    t = (ax_m - p1[0]) / (p2[0] - p1[0])
                    y_int = p1[1] + t * (p2[1] - p1[1])
                    if y_int > ridge_y_m:
                        ys_target = min(ys_target, y_int)

            if ys_target - ridge_y_m > 4.0:
                cy_s = (ridge_y_m + max(4.5, (ys_target - ridge_y_m) * 0.38)) * sf
                _draw_slope_mark(ax_px, cy_s, 1.0)

        painter.restore()

        # 6. Muros perimetrales y Pretiles vistos desde arriba
        walls = wh.calculate_perimeter_walls()
        wall_brush_pretil = QBrush(QColor("#D4D8DD"))
        wall_pen_pretil = QPen(QColor("#475569"), 0.5)
        wall_pen_pretil.setCosmetic(True)
        wall_pen_eave = QPen(QColor("#64748B"), 0.5)
        wall_pen_eave.setCosmetic(True)

        for w in walls:
            facade = w["facade"]
            poly_pts = [QPointF(pt[0] * sf, pt[1] * sf) for pt in w["wall_polygon"]]
            is_gable = facade in ("ORIENTE", "PONIENTE")
            painter.setBrush(wall_brush_pretil if is_gable else QBrush(QColor("#CBD5E1")))
            painter.setPen(wall_pen_pretil if is_gable else wall_pen_eave)
            painter.drawPolygon(QPolygonF(poly_pts))

            if is_gable:
                painter.save()
                gable_pen = QPen(QColor("#334155"), 0.4, Qt.PenStyle.DashLine)
                gable_pen.setCosmetic(True)
                painter.setPen(gable_pen)
                p1_ext = w["p1_ext"]
                p2_ext = w["p2_ext"]
                p1_in = w["p1"]
                p2_in = w["p2"]
                mid1 = QPointF((p1_ext[0] + p1_in[0]) / 2.0 * sf, (p1_ext[1] + p1_in[1]) / 2.0 * sf)
                mid2 = QPointF((p2_ext[0] + p2_in[0]) / 2.0 * sf, (p2_ext[1] + p2_in[1]) / 2.0 * sf)
                painter.drawLine(mid1, mid2)
                painter.restore()

        # 7. Canalones (Gutters) en Fachadas Norte y Sur (y todos los resaques)
        #    Representación discreta: contorno fino y relleno azul muy tenue (sin línea punteada gruesa)
        is_sheet_roof = getattr(self, 'is_sheet_mode', False)
        pluv_sys = wh.calculate_pluvial_system()
        gut_pen = QPen(QColor("#2563EB"), 0.25 if is_sheet_roof else 0.6)
        gut_pen.setCosmetic(True)
        gut_brush = QBrush(QColor(147, 197, 253, 70))
        painter.setPen(gut_pen)
        painter.setBrush(gut_brush)

        for gut in pluv_sys.get("gutters", []):
            poly_pts = gut.get("outer_poly", [])
            if len(poly_pts) >= 4:
                qpoly = QPolygonF([QPointF(pt[0] * sf, pt[1] * sf) for pt in poly_pts])
                painter.drawPolygon(qpoly)

        # 8. Bajadas de Agua Pluvial (BAP) - Símbolo fino estilo Revit:
        #    círculo de tubería con cruz interior, sin caja sólida, etiqueta pequeña.
        if is_sheet_roof:
            # Unidades en mm de lámina
            bap_r = max(1.3, 0.12 * sf)
            tag_off = bap_r + 2.0
            tag_w, tag_h = 9.0, 2.6
        else:
            # Unidades en píxeles de pantalla
            bap_r = max(3.0, 0.10 * sf)
            tag_off = bap_r + 7.0
            tag_w, tag_h = 34.0, 10.0

        bap_pen = QPen(QColor("#1E3A8A"), 0.35 if is_sheet_roof else 0.9)
        bap_pen.setCosmetic(True)
        bap_cross_pen = QPen(QColor("#1D4ED8"), 0.2 if is_sheet_roof else 0.6)
        bap_cross_pen.setCosmetic(True)

        font_bap = QFont("Arial Narrow" if is_sheet_roof else "Segoe UI", -1, QFont.Weight.Bold)
        if is_sheet_roof:
            font_bap.setPointSizeF(2.0)
        else:
            font_bap.setPixelSize(9)
        font_bap.setHintingPreference(QFont.HintingPreference.PreferNoHinting)

        show_all_tags = (not is_sheet_roof) and sf > 6.0
        bap_idx = 1
        for bap in pluv_sys.get("downspouts", []):
            bx = bap["x"] * sf
            by = bap["y"] * sf
            nx, ny = bap["normal"]
            cx_b = bx + (nx * 0.17) * sf
            cy_b = by + (ny * 0.17) * sf
            c_pt = QPointF(cx_b, cy_b)

            # Círculo de bajante (relleno blanco para leerse sobre el canalón)
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(bap_pen)
            painter.drawEllipse(c_pt, bap_r, bap_r)

            # Cruz interior (diagonales) = bajante vertical
            d = bap_r * 0.62
            painter.setPen(bap_cross_pen)
            painter.drawLine(QPointF(cx_b - d, cy_b - d), QPointF(cx_b + d, cy_b + d))
            painter.drawLine(QPointF(cx_b - d, cy_b + d), QPointF(cx_b + d, cy_b - d))

            # Etiqueta compacta hacia el exterior de la nave (solo en pantalla; en lámina la clave la pone el tag de documentación)
            if not is_sheet_roof and (show_all_tags or bap_idx % 2 == 1):
                painter.setFont(font_bap)
                painter.setPen(QColor("#1E3A8A"))
                tag_x = cx_b + nx * (tag_off + tag_h * 0.5)
                tag_y = cy_b + ny * (tag_off + tag_h * 0.5)
                painter.drawText(QRectF(tag_x - tag_w / 2.0, tag_y - tag_h / 2.0, tag_w, tag_h),
                                 Qt.AlignmentFlag.AlignCenter, f"BP-{bap_idx:02d}")
            bap_idx += 1

        # 9. Ejes Estructurales Annotativos con burbujas oficiales HMO
        self._draw_grids(painter)

        # 10. Cotas Dobles Oficiales Revit/HMO
        self._draw_dimensions(painter)

        # 10.1 Cotas de Skylights en la bahía del lado derecho (largo total y ejes perimetrales ortogonales)
        self._draw_roof_skylight_dimensions(painter)

        # 11. Símbolos de Cortes de Sección Oficiales Revit (1/A300 y 2/A300)
        self._draw_revit_section_marks(painter)

    def render_roof_to_sheet(self, painter: QPainter, center_x: float, center_y: float, scale_factor: float, rotation_deg: float = None, is_light: bool = True):
        """Renderiza la planta de cubierta oficial A110 (vista aérea BIM / Roof Plan) sobre un QPainter de lámina.
        Totalmente sincronizada con el modelo geométrico, resaques, muros, pretiles, cumbrera, canalones y bajadas pluviales."""
        if not self.warehouse:
            return

        old_scale = self.scale_factor
        old_rot = self.rotation_deg
        old_sheet = getattr(self, 'is_sheet_mode', False)
        old_light = getattr(self, 'is_light', True)

        self.scale_factor = scale_factor
        if rotation_deg is not None:
            self.rotation_deg = rotation_deg
        self.is_sheet_mode = True
        self.is_light = is_light

        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(self.rotation_deg)

        w_px = self.warehouse.width_x * self.scale_factor
        l_px = self.warehouse.length_y * self.scale_factor
        painter.translate(-w_px / 2.0, -l_px / 2.0)

        self._draw_roof_elements(painter)

        # Anotaciones de Dibujo Oficiales Compartidas a Plano Roof A110
        self._draw_drawing_annotations(painter, only_shared=True)

        # Tags de Documentación (R, SKY, CP, BP)
        if getattr(self, 'show_doc_tags', True):
            try:
                self._draw_doc_tags_roof(painter)
            except Exception as e_tag:
                print("[Viewport2D] Error dibujando tags de documentación (cubierta):", e_tag)

        painter.restore()
        self.scale_factor = old_scale
        self.rotation_deg = old_rot
        self.is_sheet_mode = old_sheet
        self.is_light = old_light



    def _draw_overlay(self, painter: QPainter):
        # Banner inferior centrado cuando el modo interiores o exteriores está activo
        if getattr(self, 'interior_mode', False):
            bw = 480
            bh = 32
            bx = (self.width() - bw) / 2.0
            by = self.height() - bh - 16
            b_rect = QRectF(bx, by, bw, bh)
            painter.save()
            painter.setBrush(QBrush(QColor(18, 30, 44, 240)))
            painter.setPen(QPen(QColor("#0284C7"), 1.5))
            painter.drawRoundedRect(b_rect, 6, 6)
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, "🔒 MODO INTERIORES: Solo Dentro de la Nave | Biblioteca Activa")
            painter.restore()
        elif getattr(self, 'exterior_mode', False):
            bw = 480
            bh = 32
            bx = (self.width() - bw) / 2.0
            by = self.height() - bh - 16
            b_rect = QRectF(bx, by, bw, bh)
            painter.save()
            painter.setBrush(QBrush(QColor(18, 30, 44, 240)))
            painter.setPen(QPen(QColor("#E65A28"), 1.5))
            painter.drawRoundedRect(b_rect, 6, 6)
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, "🔒 MODO EXTERIORES: Nave Bloqueada | Biblioteca Activa")
            painter.restore()
        elif getattr(self, 'active_draw_tool', None):
            tool_names = {"region": "Región (2 clics)", "line": "Línea (2 clics)", "text": "Texto (1 clic)"}
            tname = tool_names.get(self.active_draw_tool, self.active_draw_tool.capitalize())
            bw = 480
            bh = 32
            bx = (self.width() - bw) / 2.0
            by = self.height() - bh - 16
            b_rect = QRectF(bx, by, bw, bh)
            painter.save()
            painter.setBrush(QBrush(QColor(18, 30, 44, 240)))
            painter.setPen(QPen(QColor("#E65A28"), 1.5))
            painter.drawRoundedRect(b_rect, 6, 6)
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, f"✏️ MODO DIBUJO: {tname} | Clic para trazar | Clic der. cancela")
            painter.restore()

        # Banner superior centrado cuando el Editor de Ejes está activo
        if getattr(self, 'is_grid_editor_active', False):
            bw = 540
            bh = 36
            bx = (self.width() - bw) / 2.0
            by = 14
            b_rect = QRectF(bx, by, bw, bh)
            painter.save()
            painter.setBrush(QBrush(QColor(18, 30, 44, 245)))
            painter.setPen(QPen(QColor("#0284C7"), 1.8))
            painter.drawRoundedRect(b_rect, 7, 7)

            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            text_rect = QRectF(bx + 14, by, bw - 120, bh)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             "MODO EDICIÓN DE EJES: Seleccione un eje para ajustar cotas")

            btn_w = 90
            btn_h = 24
            btn_x = bx + bw - btn_w - 8
            btn_y = by + (bh - btn_h) / 2.0
            self.grid_editor_finish_btn_rect = QRectF(btn_x, btn_y, btn_w, btn_h)

            painter.setBrush(QBrush(QColor("#0284C7")))
            painter.setPen(QPen(QColor("#38BDF8"), 1.0))
            painter.drawRoundedRect(self.grid_editor_finish_btn_rect, 4, 4)

            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(self.grid_editor_finish_btn_rect, Qt.AlignmentFlag.AlignCenter, "Finalizar")
            painter.restore()
        else:
            self.grid_editor_finish_btn_rect = QRectF()

        self.badge_btn_rect = QRectF()
        self.close_btn_rect = QRectF()

        painter.save()
        is_light = getattr(self, "is_light", True)

        # Indicador de plano importado activo en la esquina inferior izquierda
        if getattr(self, 'underlay_file_path', None) and getattr(self, 'underlay_visible', True):
            base_fname = os.path.basename(self.underlay_file_path)
            mode_tag = (self.underlay_type or "CAD").upper()
            tag_text = f" Plano: {base_fname} [{mode_tag}]"

            font_tag = QFont("Segoe UI", 8, QFont.Weight.Bold)
            painter.setFont(font_tag)
            tag_w = 260
            tag_h = 24
            tag_rect = QRectF(14, self.height() - tag_h - 14, tag_w, tag_h)

            painter.setBrush(QBrush(QColor(255, 255, 255, 235) if is_light else QColor(24, 25, 34, 230)))
            painter.setPen(QPen(QColor("#0284c7") if is_light else QColor("#38bdf8"), 1))
            painter.drawRoundedRect(tag_rect, 4, 4)

            painter.setPen(QColor("#0284c7") if is_light else QColor("#38bdf8"))
            painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_text)

        painter.restore()
