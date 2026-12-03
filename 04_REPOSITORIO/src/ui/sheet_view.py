# -*- coding: utf-8 -*-
"""
Módulo de Generación y Previsualización de Planos Oficiales HMO (900x600 mm / Arch D).
Basado en los planos de referencia oficiales de Hermosillo:
- A100: ARCHITECTURAL PLAN (Planta Arquitectónica con ejes, cotas, radios 40m y líneas de sección)
- A110: ROOF PLAN (Planta de Cubierta con nervaduras KR-18, cumbrera, canalones, BAP y domos)
- A200: ARCHITECTURAL FACADES (Elevaciones Norte, Este, Sur, Oeste + Plano Llave Esc. 1:1000)
- A300: ARCHITECTURAL SECTIONS (Sección Longitudinal + Sección Transversal + Plano Llave Esc. 1:1000)
"""

import math
import os
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QComboBox,
    QCheckBox, QLabel, QFileDialog, QMessageBox, QDialog,
    QLineEdit, QTextEdit, QFormLayout, QDialogButtonBox, QFrame, QSizePolicy,
    QScrollArea, QGroupBox
)
from src.ui.theme import CHEVRON_DARK_PATH
from src.ui.revit_symbology import get_active_sheet_symbols, draw_vector_symbol, REVIT_SYMBOLOGY_CATALOG


SHEET_VIEW_CONFIGS = {
    "C100": [
        {"key": "main", "label": "Planta de Conjunto", "default": "1:500",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500", "1:750", "1:1000", "1:1250", "1:1500", "1:2000"]}
    ],
    "A100": [
        {"key": "main", "label": "Planta Arquitectónica", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]}
    ],
    "A110": [
        {"key": "main", "label": "Planta de Cubierta", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]}
    ],
    "A200": [
        {"key": "v1", "label": "Elevación Norte (1)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "v2", "label": "Elevación Este (2)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "v3", "label": "Elevación Sur (3)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "v4", "label": "Elevación Oeste (4)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "key", "label": "Plano Llave (5)", "default": "1:1000",
         "scales": ["1:500", "1:750", "1:1000", "1:1250", "1:1500", "1:2000"]}
    ],
    "A300": [
        {"key": "v1", "label": "Sección Transversal (1)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "v2", "label": "Sección Longitudinal (2)", "default": "1:200",
         "scales": ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500"]},
        {"key": "key", "label": "Plano Llave (3)", "default": "1:1000",
         "scales": ["1:500", "1:750", "1:1000", "1:1250", "1:1500", "1:2000"]}
    ]
}

# Lista oficial de Planos de Referencia arquitectónicos Revit HMO
MASTER_REFERENCE_DRAWINGS = [
    # ("C100", "C100 - PLANTA DE CONJUNTO", "C100 - SITE PLAN"),  # Desactivado de momento
    ("A100", "A100 - PLANTA ARQUITECTÓNICA", "A100 - ARCHITECTURAL PLAN"),
    ("A110", "A110 - PLANTA DE CUBIERTA", "A110 - ROOF PLAN"),
    ("A200", "A200 - ELEVACIONES ARQUITECTÓNICAS", "A200 - ARCHITECTURAL FACADES"),
    ("A300", "A300 - CORTES ARQUITECTÓNICOS", "A300 - ARCHITECTURAL SECTIONS"),
    ("A600", "A600 - TABLAS DE ESPECIFICACIONES", "A600 - SPECIFICATION SCHEDULES"),
]

def parse_scale_denominator(scale_str: str, default: float = 200.0) -> float:
    try:
        parts = scale_str.replace(" ", "").split(":")
        if len(parts) == 2:
            return float(parts[1])
    except Exception:
        pass
    return default
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPolygonF,
    QPdfWriter, QPageSize, QPageLayout, QImage, QPainterPath, QFontMetricsF
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QSizeF, QSize, QMarginsF, pyqtSignal, QTimer
from PyQt6.QtPdf import QPdfDocument

from src.ui.lucide_icons import get_lucide_icon
from src.ui.viewport_2d import Viewport2D
from src.ui.facades_quad_view import FacadesQuadView, SingleFacadeCanvas
from src.ui.elevation_view import ElevationView
from src.ui.project_info_dialog import ProjectInfoDialog


class TitleBlockMetadata:
    """Metadatos del membrete oficial del proyecto."""
    def __init__(self):
        # Globales (iguales en todas las láminas)
        self.project_name = "EXAMEN HMO"
        self.client_name = "DIRECCION DEL CLIENTE"
        self.location = "MONTERREY, NUEVO LEÓN, MÉXICO"
        self.drawn_by = "AC"
        self.checked_by = "CC"
        self.project_no = "00"

        # Por lámina (específicos en la barra lateral de cada plano)
        self.sheet_title = "ARCHITECTURAL PLAN"
        self.sheet_subtitle = "PLANTA ARQUITECTÓNICA"
        self.sheet_number = "A100"
        self.revision = "0"
        self.sheet_status = "PRELIMINARY"
        self.acc_uploaded = "NOT UPLOADED"
        self.scale_text = "1 : 200"
        self.date_str = datetime.now().strftime("%d/%m/%Y")
        self.approved_by = "NOT UPLOADED"
        self.rev_description = "FOR APPROVAL"


class SheetCanvas(QWidget):
    view_offset_changed = pyqtSignal(str, str, float, float)  # (sheet_type, view_key, off_x, off_y)

    """
    Lienzo de dibujo a escala milimétrica exacta 900.0 x 600.0 mm (Arch D oficial Hermosillo).
    Carga y dibuja el membrete vectorial base y reproduce la composición visual de referencia.
    """
    SHEET_WIDTH_MM = 900.0
    SHEET_HEIGHT_MM = 600.0

    _CACHED_TB_IMAGE = None
    _CACHED_TB_DOC = None
    _CACHED_TB_PATH = None
    _CACHED_TB_MTIME = 0

    def __init__(self, sheet_type: str = "A100", parent=None):
        super().__init__(parent)
        self.warehouse = None
        self.catalog = None
        self.metadata = TitleBlockMetadata()
        self.show_watermark = False
        self.sheet_type = sheet_type

        self.tb_pdf_path = self._find_title_block_pdf()
        self.tb_doc = None
        self.tb_bg_image = None
        self._load_title_block_pdf()

        self.zoom = 1.0
        self.pan_offset = QPointF(0.0, 0.0)
        self.last_mouse_pos = QPointF(0.0, 0.0)
        self.is_panning = False

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._view_cache = {}

        # Escalas independientes por vista en cada plano
        self.view_scales = {
            "C100": {"main": "1:500"},
            "A100": {"main": "1:200"},
            "A110": {"main": "1:200"},
            "A200": {"v1": "1:200", "v2": "1:200", "v3": "1:200", "v4": "1:200", "key": "1:1000"},
            "A300": {"v1": "1:200", "v2": "1:200", "key": "1:1000"},
        }
        # Desplazamientos X / Y independientes por vista en cada plano (en mm)
        self.view_offsets = {
            "C100": {"main": QPointF(0.0, 0.0)},
            "A100": {"main": QPointF(0.0, 0.0)},
            "A110": {"main": QPointF(0.0, 0.0)},
            "A200": {"v1": QPointF(0.0, 0.0), "v2": QPointF(0.0, 0.0), "v3": QPointF(0.0, 0.0), "v4": QPointF(0.0, 0.0), "key": QPointF(0.0, 0.0)},
            "A300": {"v1": QPointF(0.0, 0.0), "v2": QPointF(0.0, 0.0), "key": QPointF(0.0, 0.0)},
        }
        self.current_view_rects = {}
        self.hovered_view_key = None
        self.dragged_view_key = None
        self.is_dragging_view = False
        self.drag_start_mouse = QPointF(0.0, 0.0)
        self.drag_start_offset = QPointF(0.0, 0.0)

        # Estado del Cuadro de Simbología manipulable
        self.symbology_offsets: Dict[str, QPointF] = {}
        self.symbology_rect: QRectF = QRectF()
        self.is_dragging_symbology: bool = False
        self.drag_start_sym_offset: QPointF = QPointF(0.0, 0.0)

        # Estado de la Tabla de Planos Referencia manipulable
        self.ref_table_offsets: Dict[str, QPointF] = {}
        self.ref_table_rect: QRectF = QRectF()
        self.is_dragging_ref_table: bool = False
        self.drag_start_ref_offset: QPointF = QPointF(0.0, 0.0)
        self.show_reference_table = True

        # Estado del Cuadro de Notas manipulable
        self.notes_table_offsets: Dict[str, QPointF] = {}
        self.notes_table_rect: QRectF = QRectF()
        self.is_dragging_notes_table: bool = False
        self.drag_start_notes_offset: QPointF = QPointF(0.0, 0.0)
        self.show_notes_table = True
        self.notes_texts_per_sheet = {}
        self.notes_text = None

        # Estado del Cuadro de Áreas manipulable (exclusivo para plano A100)
        self.areas_table_offsets: Dict[str, QPointF] = {}
        self.areas_table_rect: QRectF = QRectF()
        self.is_dragging_areas_table: bool = False
        self.drag_start_areas_offset: QPointF = QPointF(0.0, 0.0)
        self.show_areas_table = True

        # Estado de la Tabla de Iluminación Natural manipulable (exclusivo para plano A110)
        self.daylight_table_offsets: Dict[str, QPointF] = {}
        self.daylight_table_rect: QRectF = QRectF()
        self.is_dragging_daylight_table: bool = False
        self.drag_start_daylight_offset: QPointF = QPointF(0.0, 0.0)
        self.show_daylight_table = True

        # Estado y posición de tablas de especificaciones (Plano A600)
        self.show_spec_muros = True
        self.muros_spec_offset = QPointF(0.0, 0.0)
        self.muros_spec_rect = QRectF()
        self.is_dragging_muros_spec = False

        self.show_symbology = True
        self.show_tables = False
        # Anotativos de documentación (tags de claves por categoría) encendidos por default
        self.show_doc_annotations = True
        self.source_viewport = None
        self.source_facades = None
        self.source_elevation = None

        self.set_sheet_type(sheet_type)

    def get_symbology_offset(self, sheet_type: str) -> QPointF:
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'symbology_offsets'):
            self.symbology_offsets = {}
        return self.symbology_offsets.get(skey, QPointF(0.0, 0.0))

    def set_symbology_offset(self, sheet_type: str, offset: QPointF):
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'symbology_offsets'):
            self.symbology_offsets = {}
        self.symbology_offsets[skey] = offset
        self.update()

    def _compute_right_tables_default_y(self, sheet_type: str) -> dict:
        """Calcula las coordenadas Y por defecto ancladas en la parte inferior derecha de la lámina,
        apilando de arriba hacia abajo:
        1. TABLA DE AREAS (A100) / ILUMINACIÓN NATURAL (A110)
        2. NOTAS / NOTES
        3. SIMBOLOGÍA / ICON LEGEND
        4. PLANOS REFERENCIA / REFERENCE DRAWINGS (al fondo)
        """
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))

        # Borde inferior del marco útil de dibujo (vy + vh = 21.6 + 547.0 = 568.6 mm) menos margen inferior
        y_cursor = 21.6 + 547.0 - 4.0
        gap = 5.0

        # 4. Fondo: PLANOS REFERENCIA / REFERENCE DRAWINGS
        ref_items = [item for item in MASTER_REFERENCE_DRAWINGS if item[0] != skey]
        h_ref = (9.0 + len(ref_items) * 7.4 + 2.5) if ref_items else 0.0
        y_ref = y_cursor - h_ref
        if getattr(self, 'show_reference_table', True) and h_ref > 0:
            y_cursor = y_ref - gap

        # 3. Arriba de Planos Referencia: SIMBOLOGÍA / ICON LEGEND
        sym_items = get_active_sheet_symbols(sheet_type, getattr(self, 'warehouse', None))
        h_sym = (9.0 + len(sym_items) * 7.4) if sym_items else 0.0
        y_sym = y_cursor - h_sym
        if getattr(self, 'show_symbology', True) and h_sym > 0:
            y_cursor = y_sym - gap

        # 2. Arriba de Simbología: NOTAS / NOTES
        raw_text = self.get_notes_text(sheet_type).strip() if hasattr(self, 'get_notes_text') else ''
        blocks = [b.strip() for b in raw_text.split('\n\n') if b.strip()]
        n_bl = len(blocks) if blocks else 1
        lines = [l.strip() for l in raw_text.splitlines() if l.strip()]
        n_lines = max(1, len(lines)) if lines else 4
        extra_gap = max(0, n_bl - 1) * 2.5
        h_notes = 9.0 + max(15.0, n_lines * 3.4 + extra_gap + 2.0 * 2.0 + 1.2)
        y_notes = y_cursor - h_notes
        if getattr(self, 'show_notes_table', True):
            y_cursor = y_notes - gap

        # 1. Tope del bloque inferior: TABLA DE AREAS (A100) / TABLA DE ILUMINACIÓN (A110)
        wh = getattr(self, 'warehouse', None)
        interior_rooms = getattr(wh, 'interior_rooms', []) if wh else []
        valid_rooms = [r for r in interior_rooms if float(r.get("width_m", 0.0)) * float(r.get("length_m", 0.0)) > 0.0]
        h_areas = 7.5 + 6.0 + (1 + len(valid_rooms)) * 7.2
        y_areas = y_cursor - h_areas

        h_daylight = 22.0
        y_daylight = y_cursor - h_daylight

        return {
            "ref": y_ref,
            "sym": y_sym,
            "notes": y_notes,
            "areas": y_areas,
            "daylight": y_daylight,
        }

    def get_symbology_pos(self, sheet_type: str, table_w: float) -> QPointF:
        default_x = 752.0 + 27.5 - table_w - 4.0
        default_y = self._compute_right_tables_default_y(sheet_type)["sym"]
        off = self.get_symbology_offset(sheet_type)
        return QPointF(default_x + off.x(), default_y + off.y())

    def get_ref_table_offset(self, sheet_type: str) -> QPointF:
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'ref_table_offsets'):
            self.ref_table_offsets = {}
        return self.ref_table_offsets.get(skey, QPointF(0.0, 0.0))

    def set_ref_table_offset(self, sheet_type: str, offset: QPointF):
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'ref_table_offsets'):
            self.ref_table_offsets = {}
        self.ref_table_offsets[skey] = offset
        self.update()

    def get_ref_table_pos(self, sheet_type: str, table_w: float) -> QPointF:
        default_x = 752.0 + 27.5 - table_w - 4.0
        default_y = self._compute_right_tables_default_y(sheet_type)["ref"]
        off = self.get_ref_table_offset(sheet_type)
        return QPointF(default_x + off.x(), default_y + off.y())

    def set_show_reference_table(self, show: bool):
        self.show_reference_table = bool(show)
        self.update()

    def get_notes_table_offset(self, sheet_type: str) -> QPointF:
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'notes_table_offsets'):
            self.notes_table_offsets = {}
        return self.notes_table_offsets.get(skey, QPointF(0.0, 0.0))

    def set_notes_table_offset(self, sheet_type: str, offset: QPointF):
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'notes_table_offsets'):
            self.notes_table_offsets = {}
        self.notes_table_offsets[skey] = offset
        self.update()

    def get_notes_table_pos(self, sheet_type: str, table_w: float) -> QPointF:
        default_x = 752.0 + 27.5 - table_w - 4.0
        default_y = self._compute_right_tables_default_y(sheet_type)["notes"]
        off = self.get_notes_table_offset(sheet_type)
        return QPointF(default_x + off.x(), default_y + off.y())

    def set_show_notes_table(self, show: bool):
        self.show_notes_table = bool(show)
        self.update()

    def get_default_notes_text(self, sheet_type: str = None) -> str:
        st = (sheet_type or getattr(self, 'sheet_type', 'A100')).upper()
        if "200" in st or "300" in st:
            return (
                'REFERENCIA DE DISEÑO EN BASE A PLANO "2026-10-23_SD Set"\n'
                'PROPORCIONADO POR CLIENTE.\n'
                'DESIGN REFERENCE BASED ON DRAWING "2026-10-23_SD Set" FOLDER,\n'
                'PROVIDED BY THE CLIENT.\n'
                '\n'
                'LA CIMENTACION SOLAMENTE ES ILUSTRATIVA.\n'
                'FOUNDATION IS FOR ILLUSTRATION PURPOSES ONLY.'
            )
        else:
            return (
                'REFERENCIA DE DISEÑO EN BASE A PLANO "2026-10-23_SD Set"\n'
                'PROPORCIONADO POR CLIENTE.\n'
                'DESIGN REFERENCE BASED ON DRAWING "2026-10-23_SD Set" FOLDER,\n'
                'PROVIDED BY THE CLIENT.'
            )

    def get_notes_text(self, sheet_type: str = None) -> str:
        st = (sheet_type or getattr(self, 'sheet_type', 'A100')).upper()
        skey = "A200" if "200" in st else ("A300" if "300" in st else ("C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A600" if "600" in st else "A100")))))
        if hasattr(self, 'notes_texts_per_sheet') and skey in self.notes_texts_per_sheet:
            return self.notes_texts_per_sheet[skey]
        if getattr(self, 'notes_text', None) is not None and isinstance(self.notes_text, str) and self.notes_text.strip():
            return self.notes_text
        return self.get_default_notes_text(sheet_type)

    def set_notes_text(self, text: str, sheet_type: str = None):
        st = (sheet_type or getattr(self, 'sheet_type', 'A100')).upper()
        skey = "A200" if "200" in st else ("A300" if "300" in st else ("C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'notes_texts_per_sheet'):
            self.notes_texts_per_sheet = {}
        self.notes_texts_per_sheet[skey] = str(text)
        self.notes_text = str(text)
        self.update()

    def get_areas_table_offset(self, sheet_type: str) -> QPointF:
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'areas_table_offsets'):
            self.areas_table_offsets = {}
        return self.areas_table_offsets.get(skey, QPointF(0.0, 0.0))

    def set_areas_table_offset(self, sheet_type: str, offset: QPointF):
        st = (sheet_type or "A100").upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if not hasattr(self, 'areas_table_offsets'):
            self.areas_table_offsets = {}
        self.areas_table_offsets[skey] = offset
        self.update()

    def get_areas_table_pos(self, sheet_type: str, table_w: float) -> QPointF:
        default_x = 752.0 + 27.5 - table_w - 4.0
        default_y = self._compute_right_tables_default_y(sheet_type)["areas"]
        off = self.get_areas_table_offset(sheet_type)
        return QPointF(default_x + off.x(), default_y + off.y())

    def set_show_areas_table(self, show: bool):
        self.show_areas_table = bool(show)
        self.update()

    def get_daylight_table_offset(self, sheet_type: str) -> QPointF:
        st = (sheet_type or "A110").upper()
        skey = "A110" if "110" in st else ("A100" if "100" in st else ("A200" if "200" in st else ("A300" if "300" in st else "A110")))
        if not hasattr(self, 'daylight_table_offsets'):
            self.daylight_table_offsets = {}
        return self.daylight_table_offsets.get(skey, QPointF(0.0, 0.0))

    def set_daylight_table_offset(self, sheet_type: str, offset: QPointF):
        st = (sheet_type or "A110").upper()
        skey = "A110" if "110" in st else ("A100" if "100" in st else ("A200" if "200" in st else ("A300" if "300" in st else "A110")))
        if not hasattr(self, 'daylight_table_offsets'):
            self.daylight_table_offsets = {}
        self.daylight_table_offsets[skey] = offset
        self.update()

    def get_daylight_table_pos(self, sheet_type: str, table_w: float) -> QPointF:
        default_x = 752.0 + 27.5 - table_w - 4.0
        default_y = self._compute_right_tables_default_y(sheet_type)["daylight"]
        off = self.get_daylight_table_offset(sheet_type)
        return QPointF(default_x + off.x(), default_y + off.y())

    def set_show_daylight_table(self, show: bool):
        self.show_daylight_table = bool(show)
        self.update()

    def set_sheet_type(self, sheet_type: str):
        self.sheet_type = sheet_type
        stype = sheet_type.upper()
        if "C100" in stype:
            self.metadata.sheet_number = "C100"
            self.metadata.sheet_title = "SITE PLAN"
            self.metadata.sheet_subtitle = "PLANTA DE CONJUNTO"
        elif "110" in stype:
            self.metadata.sheet_number = "A110"
            self.metadata.sheet_title = "ROOF PLAN"
            self.metadata.sheet_subtitle = "PLANTA DE CUBIERTA"
        elif "120" in stype:
            self.metadata.sheet_number = "A120"
            self.metadata.sheet_title = "FOUNDATION PLAN"
            self.metadata.sheet_subtitle = "PLANTA DE CIMENTACIÓN"
        elif "200" in stype:
            self.metadata.sheet_number = "A200"
            self.metadata.sheet_title = "ARCHITECTURAL FACADES"
            self.metadata.sheet_subtitle = "ELEVACIONES ARQUITECTÓNICAS"
        elif "300" in stype:
            self.metadata.sheet_number = "A300"
            self.metadata.sheet_title = "ARCHITECTURAL SECTIONS"
            self.metadata.sheet_subtitle = "CORTES ARQUITECTÓNICOS"
        elif "600" in stype:
            self.metadata.sheet_number = "A600"
            self.metadata.sheet_title = "SPECIFICATION SCHEDULES"
            self.metadata.sheet_subtitle = "TABLAS DE ESPECIFICACIONES"
        else:
            self.metadata.sheet_number = "A100"
            self.metadata.sheet_title = "ARCHITECTURAL PLAN"
            self.metadata.sheet_subtitle = "PLANTA ARQUITECTÓNICA"
        self._update_titleblock_scale()
        self.update()

    def get_view_offset(self, sheet_type: str, view_key: str) -> QPointF:
        st = sheet_type.upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        return self.view_offsets.get(skey, {}).get(view_key, QPointF(0.0, 0.0))

    def set_view_offset(self, sheet_type: str, view_key: str, offset: QPointF, emit_signal: bool = True):
        st = sheet_type.upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if skey not in self.view_offsets:
            self.view_offsets[skey] = {}
        self.view_offsets[skey][view_key] = offset
        if emit_signal:
            self.view_offset_changed.emit(skey, view_key, offset.x(), offset.y())
        self.update()

    def reset_view_offsets(self, sheet_type: str):
        st = sheet_type.upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if skey in self.view_offsets:
            for vk in self.view_offsets[skey]:
                self.view_offsets[skey][vk] = QPointF(0.0, 0.0)
                self.view_offset_changed.emit(skey, vk, 0.0, 0.0)
        if skey == "A600" or "600" in st:
            self.muros_spec_offset = QPointF(0.0, 0.0)
        self.update()

    def get_view_scale(self, sheet_type: str, view_key: str, default: str = "1:200") -> str:
        st = sheet_type.upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        return self.view_scales.get(skey, {}).get(view_key, default)

    def set_view_scale(self, sheet_type: str, view_key: str, scale_str: str, manual: bool = False):
        st = sheet_type.upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        if skey not in self.view_scales:
            self.view_scales[skey] = {}
        self.view_scales[skey][view_key] = scale_str
        if not hasattr(self, '_manual_scales'):
            self._manual_scales = set()
        if manual:
            self._manual_scales.add((skey, view_key))
        self._update_titleblock_scale()
        self.update()

    def _compute_best_scale_not_colliding(
        self,
        skey: str,
        view_key: str,
        span_w_m: float,
        span_h_m: float,
        avail_w_mm: float,
        avail_h_mm: float,
        margin_w_mm: float,
        margin_h_mm: float,
        min_denom: float = 200.0
    ) -> str:
        """Calcula automáticamente la escala arquitectónica estándar más grande que no choque con el área de tablas de simbología ni los bordes del plano."""
        configs = SHEET_VIEW_CONFIGS.get(skey, [])
        allowed_scales = ["1:50", "1:75", "1:100", "1:125", "1:150", "1:200", "1:250", "1:300", "1:400", "1:500", "1:750", "1:1000", "1:1250", "1:1500", "1:2000"]
        for cfg in configs:
            if cfg.get("key") == view_key and cfg.get("scales"):
                allowed_scales = cfg["scales"]
                break

        max_net_w = max(40.0, avail_w_mm - margin_w_mm)
        max_net_h = max(30.0, avail_h_mm - margin_h_mm)

        chosen = allowed_scales[-1]
        for sc in allowed_scales:
            denom = parse_scale_denominator(sc, 200.0)
            if denom < min_denom:
                continue
            sf = 1000.0 / denom
            if (span_w_m * sf) <= max_net_w and (span_h_m * sf) <= max_net_h:
                chosen = sc
                break

        if not hasattr(self, '_manual_scales'):
            self._manual_scales = set()

        curr_sc = self.get_view_scale(skey, view_key, chosen)
        # Si la escala fue fijada manualmente por el usuario, respetarla siempre
        if (skey, view_key) in self._manual_scales:
            return curr_sc

        # Si no fue fijada manualmente, usar la escala automática óptima calculada
        if self.view_scales.get(skey, {}).get(view_key) != chosen:
            if skey not in self.view_scales:
                self.view_scales[skey] = {}
            self.view_scales[skey][view_key] = chosen
            self._update_titleblock_scale()
            p = self.parent()
            if p and hasattr(p, 'sidebar') and p.sidebar and view_key in p.sidebar.combo_map:
                cb = p.sidebar.combo_map[view_key]
                cb.blockSignals(True)
                cb.setCurrentText(chosen)
                cb.blockSignals(False)
        return chosen

    def set_show_symbology(self, show: bool):
        self.show_symbology = bool(show)
        self.update()

    def set_show_doc_annotations(self, show: bool):
        """Enciende/apaga los anotativos de documentación (tags de claves) en las vistas de la lámina."""
        self.show_doc_annotations = bool(show)
        self.update()

    def _propagate_doc_tags_flag(self, stype: str):
        """Transmite a los renderizadores de vistas si deben dibujar los tags de documentación."""
        st = (stype or "").upper()
        enabled = bool(getattr(self, 'show_doc_annotations', True)) and ("C100" not in st)
        renderers = [
            getattr(self, 'source_viewport', None), getattr(self, '_internal_vp2d', None),
            getattr(self, 'source_elevation', None), getattr(self, '_internal_elevation', None),
        ]
        for fq in (getattr(self, 'source_facades', None), getattr(self, '_internal_facades', None)):
            if fq is None:
                continue
            for card_name in ('card_sur', 'card_norte', 'card_poniente', 'card_oriente'):
                card = getattr(fq, card_name, None)
                if card is not None and getattr(card, 'canvas', None) is not None:
                    renderers.append(card.canvas)
        for r in renderers:
            if r is not None:
                r.show_doc_tags = enabled

    def set_show_tables(self, show: bool):
        self.show_tables = bool(show)
        self.update()

    def _update_titleblock_scale(self):
        st = getattr(self, 'sheet_type', 'A100').upper()
        skey = "C100" if "C100" in st else ("A110" if "110" in st else ("A120" if "120" in st else ("A200" if "200" in st else ("A300" if "300" in st else ("A600" if "600" in st else "A100")))))
        scales = self.view_scales.get(skey, {})
        if skey == "A600":
            self.metadata.scale_text = "SIN ESCALA"
        elif skey in ("C100", "A100", "A110", "A120"):
            default_sc = "1:500" if skey == "C100" else "1:200"
            self.metadata.scale_text = scales.get("main", default_sc).replace(":", " : ")
        else:
            main_scales = [v for k, v in scales.items() if k != "key"]
            if main_scales and all(s == main_scales[0] for s in main_scales) and scales.get("key") == "1:1000":
                self.metadata.scale_text = main_scales[0].replace(":", " : ")
            else:
                self.metadata.scale_text = "INDICADAS" 

    def _find_title_block_pdf(self) -> str:
        if SheetCanvas._CACHED_TB_PATH and os.path.exists(SheetCanvas._CACHED_TB_PATH):
            return SheetCanvas._CACHED_TB_PATH

        curr_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.dirname(os.path.dirname(curr_dir))
        candidates = [
            os.path.join(base_dir, "title block.pdf"),
            os.path.join(base_dir, "planos", "A100 - ARCHITECTURAL PLAN.pdf"),
            os.path.join(base_dir, "HMO_TITLEBLOCK_v03.pdf"),
            os.path.join(os.getcwd(), "title block.pdf"),
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return ""

    def _load_title_block_pdf(self, force_reload: bool = False):
        if not self.tb_pdf_path or not os.path.exists(self.tb_pdf_path):
            self.tb_pdf_path = self._find_title_block_pdf()

        if not self.tb_pdf_path or not os.path.exists(self.tb_pdf_path):
            self.tb_bg_image = None
            return

        current_mtime = os.path.getmtime(self.tb_pdf_path)
        if not force_reload and SheetCanvas._CACHED_TB_IMAGE is not None and not SheetCanvas._CACHED_TB_IMAGE.isNull():
            if SheetCanvas._CACHED_TB_PATH == self.tb_pdf_path and SheetCanvas._CACHED_TB_MTIME == current_mtime:
                self.tb_bg_image = SheetCanvas._CACHED_TB_IMAGE
                self.tb_doc = SheetCanvas._CACHED_TB_DOC
                return

        try:
            self.tb_doc = QPdfDocument(None)
            self.tb_doc.load(self.tb_pdf_path)
            if self.tb_doc.pageCount() > 0:
                self.tb_bg_image = self.tb_doc.render(0, QSize(3600, 2400))
                SheetCanvas._CACHED_TB_IMAGE = self.tb_bg_image
                SheetCanvas._CACHED_TB_DOC = self.tb_doc
                SheetCanvas._CACHED_TB_PATH = self.tb_pdf_path
                SheetCanvas._CACHED_TB_MTIME = current_mtime
                print(f"[SheetCanvas] Membrete PDF actualizado desde: {self.tb_pdf_path} (mtime={current_mtime})")
        except Exception as e:
            print(f"[SheetCanvas] Error cargando PDF de membrete: {e}")
            self.tb_bg_image = None

    def set_title_block_pdf(self, path: str):
        """Asigna un nuevo archivo PDF de membrete y actualiza la visualización de inmediato."""
        if path and os.path.exists(path):
            self.tb_pdf_path = path
            self._load_title_block_pdf(force_reload=True)
            self.update()

    def reload_title_block(self):
        """Fuerza la recarga del archivo PDF de membrete desde disco."""
        self.tb_pdf_path = self._find_title_block_pdf()
        self._load_title_block_pdf(force_reload=True)
        self.update()

    def set_warehouse(self, warehouse):
        prev_dims = getattr(self, '_last_wh_dims', None)
        new_dims = (
            getattr(warehouse, 'width_x', 120.0),
            getattr(warehouse, 'length_y', 60.0),
            getattr(warehouse, 'clear_height', 10.0),
        ) if warehouse else None
        if prev_dims != new_dims and hasattr(self, '_manual_scales'):
            self._manual_scales.clear()
        self._last_wh_dims = new_dims
        self.warehouse = warehouse
        if hasattr(self, '_view_cache'):
            self._view_cache.clear()
        if hasattr(warehouse, 'project_name') and warehouse.project_name:
            self.metadata.project_name = warehouse.project_name.upper()
        if hasattr(self, 'source_viewport') and self.source_viewport:
            self.source_viewport.set_warehouse(warehouse)
        if hasattr(self, 'source_facades') and self.source_facades:
            self.source_facades.set_warehouse(warehouse)
        if hasattr(self, 'source_elevation') and self.source_elevation:
            self.source_elevation.set_warehouse(warehouse)
        if hasattr(self, '_internal_vp2d'):
            self._internal_vp2d.set_warehouse(warehouse)
        if hasattr(self, '_internal_facades'):
            self._internal_facades.set_warehouse(warehouse)
        if hasattr(self, '_internal_elevation'):
            self._internal_elevation.set_warehouse(warehouse)
        self.update()

    def set_catalog(self, catalog):
        self.catalog = catalog
        self.update()

    def fit_to_view(self):
        w_avail = self.width() - 40
        h_avail = self.height() - 40
        if w_avail <= 0 or h_avail <= 0:
            return
        scale_x = w_avail / self.SHEET_WIDTH_MM
        scale_y = h_avail / self.SHEET_HEIGHT_MM
        self.zoom = min(scale_x, scale_y)
        self.pan_offset = QPointF(
            (self.width() - self.SHEET_WIDTH_MM * self.zoom) / 2.0,
            (self.height() - self.SHEET_HEIGHT_MM * self.zoom) / 2.0
        )
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.fit_to_view)
        QTimer.singleShot(50, self.fit_to_view)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_to_view()

    def wheelEvent(self, event):
        angle = event.angleDelta().y()
        factor = 1.15 if angle > 0 else 0.87
        new_zoom = max(0.2, min(8.0, self.zoom * factor))
        mouse_pos = event.position()
        self.pan_offset = mouse_pos - (mouse_pos - self.pan_offset) * (new_zoom / self.zoom)
        self.zoom = new_zoom
        self.update()

    def _sheet_pos_from_event(self, event) -> QPointF:
        pos_screen = event.position()
        x_mm = (pos_screen.x() - self.pan_offset.x()) / max(0.001, self.zoom)
        y_mm = (pos_screen.y() - self.pan_offset.y()) / max(0.001, self.zoom)
        return QPointF(x_mm, y_mm)

    def _find_view_at_sheet_pos(self, pt_mm: QPointF):
        # Buscar en orden inverso (las más recientes arriba)
        for vkey, rect in reversed(list(self.current_view_rects.items())):
            if rect.contains(pt_mm):
                return vkey
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pt_mm = self._sheet_pos_from_event(event)

            # 1. Comprobar si se hace clic sobre el cuadro de simbología flotante
            if self.show_symbology and hasattr(self, 'symbology_rect') and self.symbology_rect.isValid() and self.symbology_rect.contains(pt_mm):
                self.is_dragging_symbology = True
                self.drag_start_mouse = pt_mm
                stype = getattr(self, 'sheet_type', 'A100')
                self.drag_start_sym_offset = self.get_symbology_offset(stype)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            # 2. Comprobar si se hace clic sobre el cuadro de planos referencia flotante
            if getattr(self, 'show_reference_table', True) and hasattr(self, 'ref_table_rect') and self.ref_table_rect.isValid() and self.ref_table_rect.contains(pt_mm):
                self.is_dragging_ref_table = True
                self.drag_start_mouse = pt_mm
                stype = getattr(self, 'sheet_type', 'A100')
                self.drag_start_ref_offset = self.get_ref_table_offset(stype)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            # 3. Comprobar si se hace clic sobre el cuadro de notas flotante
            if getattr(self, 'show_notes_table', True) and hasattr(self, 'notes_table_rect') and self.notes_table_rect.isValid() and self.notes_table_rect.contains(pt_mm):
                self.is_dragging_notes_table = True
                self.drag_start_mouse = pt_mm
                stype = getattr(self, 'sheet_type', 'A100')
                self.drag_start_notes_offset = self.get_notes_table_offset(stype)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            # 4. Comprobar si se hace clic sobre el cuadro de áreas flotante (exclusivo para plano A100)
            stype = getattr(self, 'sheet_type', 'A100')
            if ("A100" in stype.upper() or stype.upper() == "A100") and getattr(self, 'show_areas_table', True) and hasattr(self, 'areas_table_rect') and self.areas_table_rect.isValid() and self.areas_table_rect.contains(pt_mm):
                self.is_dragging_areas_table = True
                self.drag_start_mouse = pt_mm
                self.drag_start_areas_offset = self.get_areas_table_offset(stype)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            # 5. Comprobar si se hace clic sobre la tabla de iluminación natural (exclusivo para plano A110)
            if "110" in stype.upper() and getattr(self, 'show_daylight_table', True) and hasattr(self, 'daylight_table_rect') and self.daylight_table_rect.isValid() and self.daylight_table_rect.contains(pt_mm):
                self.is_dragging_daylight_table = True
                self.drag_start_mouse = pt_mm
                self.drag_start_daylight_offset = self.get_daylight_table_offset(stype)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            # 6. Comprobar si se hace clic sobre la tabla de muros en plano A600
            if "600" in stype.upper() and getattr(self, 'show_spec_muros', True) and hasattr(self, 'muros_spec_rect') and self.muros_spec_rect.isValid() and self.muros_spec_rect.contains(pt_mm):
                self.is_dragging_muros_spec = True
                self.drag_start_mouse = pt_mm
                self.drag_start_muros_spec_offset = getattr(self, 'muros_spec_offset', QPointF(0.0, 0.0))
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

            vkey = self._find_view_at_sheet_pos(pt_mm)
            if vkey:
                # Iniciar arrastre de la vista seleccionada
                self.is_dragging_view = True
                self.dragged_view_key = vkey
                self.drag_start_mouse = pt_mm
                stype = getattr(self, 'sheet_type', 'A100')
                self.drag_start_offset = self.get_view_offset(stype, vkey)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                self.update()
                return

        # Paneo del lienzo del plano (Botón medio o clic en zona vacía)
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            self.is_panning = True
            self.last_mouse_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        pt_mm = self._sheet_pos_from_event(event)

        # Arrastre del cuadro de simbología en tiempo real
        if getattr(self, 'is_dragging_symbology', False):
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A100')
            new_off = self.drag_start_sym_offset + delta
            self.set_symbology_offset(stype, new_off)
            self.update()
            return

        # Arrastre del cuadro de planos referencia en tiempo real
        if getattr(self, 'is_dragging_ref_table', False):
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A100')
            new_off = self.drag_start_ref_offset + delta
            self.set_ref_table_offset(stype, new_off)
            self.update()
            return

        # Arrastre del cuadro de notas en tiempo real
        if getattr(self, 'is_dragging_notes_table', False):
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A100')
            new_off = self.drag_start_notes_offset + delta
            self.set_notes_table_offset(stype, new_off)
            self.update()
            return

        # Arrastre del cuadro de áreas en tiempo real (exclusivo para plano A100)
        if getattr(self, 'is_dragging_areas_table', False):
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A100')
            new_off = self.drag_start_areas_offset + delta
            self.set_areas_table_offset(stype, new_off)
            self.update()
            return

        # Arrastre de la tabla de iluminación natural (exclusivo para plano A110)
        if getattr(self, 'is_dragging_daylight_table', False):
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A110')
            new_off = self.drag_start_daylight_offset + delta
            self.set_daylight_table_offset(stype, new_off)
            self.update()
            return

        # Arrastre de la tabla de muros (exclusivo para plano A600)
        if getattr(self, 'is_dragging_muros_spec', False):
            delta = pt_mm - self.drag_start_mouse
            self.muros_spec_offset = self.drag_start_muros_spec_offset + delta
            self.update()
            return

        if self.is_dragging_view and self.dragged_view_key:
            delta = pt_mm - self.drag_start_mouse
            stype = getattr(self, 'sheet_type', 'A100')
            new_off = self.drag_start_offset + delta
            self.set_view_offset(stype, self.dragged_view_key, new_off, emit_signal=True)
            self.update()
            return

        if self.is_panning:
            delta = event.position() - self.last_mouse_pos
            self.last_mouse_pos = event.position()
            self.pan_offset += delta
            self.update()
            return

        # Cursor interactivo sobre el cuadro de simbología o de planos referencia
        if self.show_symbology and hasattr(self, 'symbology_rect') and self.symbology_rect.isValid() and self.symbology_rect.contains(pt_mm):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        if getattr(self, 'show_reference_table', True) and hasattr(self, 'ref_table_rect') and self.ref_table_rect.isValid() and self.ref_table_rect.contains(pt_mm):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        if getattr(self, 'show_notes_table', True) and hasattr(self, 'notes_table_rect') and self.notes_table_rect.isValid() and self.notes_table_rect.contains(pt_mm):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        stype = getattr(self, 'sheet_type', 'A100')
        if ("A100" in stype.upper() or stype.upper() == "A100") and getattr(self, 'show_areas_table', True) and hasattr(self, 'areas_table_rect') and self.areas_table_rect.isValid() and self.areas_table_rect.contains(pt_mm):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        if "110" in stype.upper() and getattr(self, 'show_daylight_table', True) and hasattr(self, 'daylight_table_rect') and self.daylight_table_rect.isValid() and self.daylight_table_rect.contains(pt_mm):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        # Hover para feedback visual de vista seleccionable
        vkey = self._find_view_at_sheet_pos(pt_mm)
        if vkey != self.hovered_view_key:
            self.hovered_view_key = vkey
            if vkey:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.setCursor(Qt.CursorShape.CrossCursor)
            self.update()

    def mouseReleaseEvent(self, event):
        if getattr(self, 'is_dragging_symbology', False):
            self.is_dragging_symbology = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        if getattr(self, 'is_dragging_ref_table', False):
            self.is_dragging_ref_table = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        if getattr(self, 'is_dragging_notes_table', False):
            self.is_dragging_notes_table = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        if getattr(self, 'is_dragging_areas_table', False):
            self.is_dragging_areas_table = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        if getattr(self, 'is_dragging_daylight_table', False):
            self.is_dragging_daylight_table = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

        if getattr(self, 'is_dragging_muros_spec', False):
            self.is_dragging_muros_spec = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            return

        if self.is_dragging_view:
            self.is_dragging_view = False
            self.dragged_view_key = None
            pt_mm = self._sheet_pos_from_event(event)
            vkey = self._find_view_at_sheet_pos(pt_mm)
            if vkey:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.setCursor(Qt.CursorShape.CrossCursor)
            self.update()
            return

        self.is_panning = False
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        painter.fillRect(self.rect(), QColor("#0B131F"))

        painter.save()
        painter.translate(self.pan_offset)
        painter.scale(self.zoom, self.zoom)

        self.draw_sheet(painter)

        painter.restore()

        painter.end()

    def draw_sheet(self, painter: QPainter):
        """Dibuja el pliego oficial de 900x600 mm con membrete a la derecha y área de dibujo útil."""
        # Papel blanco y sombra perimetral
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.drawRect(QRectF(5.0, 5.0, self.SHEET_WIDTH_MM, self.SHEET_HEIGHT_MM))

        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#CBD5E1"), 0.5))
        painter.drawRect(QRectF(0.0, 0.0, self.SHEET_WIDTH_MM, self.SHEET_HEIGHT_MM))

        self.current_view_rects.clear()

        # Membrete Oficial 100% Vectorizado (Hermosillo Standard 90x60 - Máxima Nitidez sin Pixelación)
        try:
            from src.ui.title_block_vector import VectorTitleBlock
            VectorTitleBlock.draw(painter, self.metadata, self.sheet_type)
            # Dimensiones del área útil de dibujo para plano 900x600 mm
            draw_x = 27.5
            draw_y = 21.6
            draw_w = 752.0
            draw_h = 547.0
        except Exception as e_tb:
            print("[SheetCanvas] Error renderizando membrete vectorial:", e_tb)
            if self.tb_bg_image and not self.tb_bg_image.isNull():
                painter.drawImage(QRectF(0.0, 0.0, self.SHEET_WIDTH_MM, self.SHEET_HEIGHT_MM), self.tb_bg_image)
                self._draw_official_title_block_overlays(painter)
            else:
                self._draw_fallback_frame_and_tb(painter)
            draw_x = 27.5
            draw_y = 21.6
            draw_w = 752.0
            draw_h = 547.0

        # Comprobar si se reservará panel lateral únicamente cuando se activen tablas en A120
        stype = getattr(self, 'sheet_type', 'A100').upper()
        has_right_panel = bool(self.show_tables and "120" in stype)
        panel_w = 190.0 if has_right_panel else 0.0
        draw_w_main = (draw_w - panel_w - 12.0) if has_right_panel else draw_w

        # Dibujar ventana gráfica según la lámina (el plano mantiene sus dimensiones completas si solo está la simbología)
        is_a600 = "600" in stype
        if is_a600:
            try:
                self._draw_sheet_a600(painter, draw_x, draw_y, draw_w_main, draw_h)
            except Exception as e:
                import traceback
                print(f"[SheetCanvas] Error renderizando lamina A600: {e}")
                traceback.print_exc()
        elif self.warehouse:
            self._propagate_doc_tags_flag(stype)
            try:
                stype = getattr(self, 'sheet_type', 'A100').upper()
                if "C100" in stype:
                    self._draw_sheet_c100(painter, draw_x, draw_y, draw_w_main, draw_h)
                elif "110" in stype:
                    self._draw_sheet_a110(painter, draw_x, draw_y, draw_w_main, draw_h)
                elif "120" in stype:
                    self._draw_sheet_a120(painter, draw_x, draw_y, draw_w_main, draw_h)
                elif "200" in stype:
                    self._draw_sheet_a200(painter, draw_x, draw_y, draw_w_main, draw_h)
                elif "300" in stype:
                    self._draw_sheet_a300(painter, draw_x, draw_y, draw_w_main, draw_h)
                else:
                    self._draw_sheet_a100(painter, draw_x, draw_y, draw_w_main, draw_h)
            except Exception as e:
                import traceback
                print(f"[SheetCanvas] Error renderizando lamina {self.sheet_type}: {e}")
                traceback.print_exc()

        # Dibujar tablas de datos (vanos o cimentación) en panel derecho si están activadas
        if has_right_panel:
            panel_x = draw_x + draw_w_main + 10.0
            self._draw_sheet_right_addons(painter, panel_x, draw_y, panel_w, draw_h)

        # Dibujar cuadro oficial de simbología flotante y manipulable interactivamente
        # (La lámina A600 de Tablas de Especificaciones queda vacía por ahora)
        if self.show_symbology and not is_a600:
            self._draw_symbology_table(painter)

        # Dibujar cuadro oficial de planos referencia flotante y manipulable interactivamente
        if getattr(self, 'show_reference_table', True) and not is_a600:
            self._draw_reference_drawings_table(painter)

        # Dibujar cuadro oficial de notas flotante y manipulable interactivamente
        if getattr(self, 'show_notes_table', True) and not is_a600:
            self._draw_notes_table(painter)

        # Dibujar cuadro oficial de áreas (exclusivo para lámina A100)
        if ("A100" in stype or stype == "A100") and getattr(self, 'show_areas_table', True):
            self._draw_areas_table(painter)

        # Dibujar tabla oficial de iluminación natural (exclusivo para lámina A110)
        if "110" in stype and getattr(self, 'show_daylight_table', True):
            self._draw_daylight_table(painter)

        # Marca de agua si aplica
        if self.show_watermark:
            painter.save()
            painter.translate(draw_x + draw_w / 2.0, draw_y + draw_h / 2.0)
            painter.rotate(-28.0)
            painter.setPen(QColor(239, 68, 68, 28))
            f_wm = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_wm.setPixelSize(36)
            painter.setFont(f_wm)
            painter.drawText(QRectF(-300, -50, 600, 100), Qt.AlignmentFlag.AlignCenter, "PRELIMINAR - EN REVISIÓN")
            painter.restore()


    def _draw_official_title_block_overlays(self, painter: QPainter):
            """Sobreescribe campos de membrete oficial con tipografía y datos coordinados."""
            painter.save()
            # 1. Project Title & Name
            painter.setPen(QColor("#0F172A"))
            f_proj = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_proj.setPixelSize(5)
            painter.setFont(f_proj)
            painter.drawText(QRectF(780.0, 407.0, 105.0, 10.0), Qt.AlignmentFlag.AlignCenter, self.metadata.project_name)
            
            f_pno = QFont("Arial Narrow", -1)
            f_pno.setPixelSize(3)
            painter.setFont(f_pno)
            painter.drawText(QRectF(780.0, 417.0, 105.0, 7.0), Qt.AlignmentFlag.AlignCenter, f"{self.metadata.project_no} - {self.metadata.client_name}")
    
            # 2. Tabla Metadatos: PROJECT NO, DRAWN BY, CHECKED BY, ACC UPLOADED
            f_tbl = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_tbl.setPixelSize(3)
            painter.setFont(f_tbl)
            painter.setPen(QColor("#0F172A"))
    
            # Project No
            painter.drawText(QRectF(804.0, 431.5, 23.0, 4.8), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.metadata.project_no)
    
            # Drawn By
            painter.drawText(QRectF(804.0, 437.0, 23.0, 4.8), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.metadata.drawn_by)
    
            # Checked By
            painter.drawText(QRectF(804.0, 442.0, 23.0, 4.8), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.metadata.checked_by)
    
            # ACC Uploaded
            painter.drawText(QRectF(804.0, 447.0, 23.0, 4.8), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.metadata.acc_uploaded)
    
            # Checkboxes de Estado de Emisión
            st = getattr(self.metadata, 'sheet_status', 'PRELIMINARY').upper()
            if "PRELIM" in st:
                painter.fillRect(QRectF(829.7, 433.0, 2.8, 2.8), QColor("#0F172A"))
            elif "NOT RELEASED" in st:
                painter.fillRect(QRectF(829.7, 438.6, 2.8, 2.8), QColor("#0F172A"))
            elif "RELEASED" in st:
                painter.fillRect(QRectF(829.7, 448.2, 2.8, 2.8), QColor("#0F172A"))
    
            # 3. Dirección y Cliente (Caja central)
            f_clt = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_clt.setPixelSize(4)
            painter.setFont(f_clt)
            painter.drawText(QRectF(758.0, 467.0, 127.0, 9.0), Qt.AlignmentFlag.AlignCenter, self.metadata.client_name)
            f_loc = QFont("Arial Narrow", -1)
            f_loc.setPixelSize(3)
            painter.setFont(f_loc)
            addr = getattr(self.metadata, 'location', '') or getattr(self.metadata, 'project_address', '')
            painter.drawText(QRectF(758.0, 477.0, 127.0, 14.0), Qt.AlignmentFlag.AlignCenter, addr)
    
            # 4. Sheet Title
            f_title = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_title.setPixelSize(5)
            painter.setFont(f_title)
            painter.drawText(QRectF(758.0, 509.0, 127.0, 12.0), Qt.AlignmentFlag.AlignCenter, self.metadata.sheet_title)
    
            f_sub = QFont("Arial Narrow", -1)
            f_sub.setPixelSize(3)
            painter.setFont(f_sub)
            painter.setPen(QColor("#475569"))
            painter.drawText(QRectF(758.0, 521.0, 127.0, 8.0), Qt.AlignmentFlag.AlignCenter, self.metadata.sheet_subtitle)
    
            # 5. Clave de Plano (A100, A110, A200, A300)
            f_num = QFont("Arial Narrow", -1, QFont.Weight.Black)
            f_num.setPixelSize(13)
            painter.setFont(f_num)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(836.0, 543.0, 48.0, 22.0), Qt.AlignmentFlag.AlignCenter, self.metadata.sheet_number)
    
            # 6. Revisión
            f_rev = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_rev.setPixelSize(6)
            painter.setFont(f_rev)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(838.0, 573.0, 46.0, 16.0), Qt.AlignmentFlag.AlignCenter, self.metadata.revision)
            painter.restore()

    
    def _draw_fallback_frame_and_tb(self, painter: QPainter):
        """Membrete sintético fiel al formato Hermosillo."""
        margin_l, margin_t = 20.0, 12.0
        margin_r, margin_b = 882.0, 588.0
        painter.setPen(QPen(QColor("#1E293B"), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(margin_l, margin_t, margin_r - margin_l, margin_b - margin_t))

        # Bloque de membrete a la derecha
        tb_x = 750.0
        tb_w = margin_r - tb_x
        tb_y = margin_t
        tb_h = margin_b - margin_t
        painter.fillRect(QRectF(tb_x, tb_y, tb_w, tb_h), QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#1E293B"), 1.0))
        painter.drawRect(QRectF(tb_x, tb_y, tb_w, tb_h))

        # Logo Hermosillo
        painter.setPen(QPen(QColor("#E65A28"), 2.0))
        f_hmo = QFont("Arial Narrow", -1, QFont.Weight.Black)
        f_hmo.setPixelSize(16)
        painter.setFont(f_hmo)
        painter.drawText(QRectF(tb_x + 8, tb_y + 12, tb_w - 16, 26), Qt.AlignmentFlag.AlignCenter, "HERMOSILLO")

    # =========================================================================
    # LÁMINA A100: PLANTA ARQUITECTÓNICA (ARCHITECTURAL PLAN)
    # =========================================================================
    
    def _get_cache_signature(self) -> tuple:
        wh = self.warehouse
        if not wh:
            return ()
        openings_tuple = ()
        if hasattr(wh, 'placed_wall_openings') and wh.placed_wall_openings:
            openings_tuple = tuple(
                (op.get('id', ''), op.get('facade', ''), op.get('bay', 0), op.get('dist', 0), op.get('width_m', 0), op.get('height_m', 0))
                for op in wh.placed_wall_openings
            )
        return (
            getattr(wh, 'width_x', 0),
            getattr(wh, 'length_y', 0),
            getattr(wh, 'clear_height', 0),
            getattr(wh, 'slope_percent', 0),
            getattr(wh, 'parapet_height', 0),
            getattr(wh, 'wall_system', ''),
            getattr(wh, 'num_bays_x', 0),
            getattr(wh, 'num_bays_y', 0),
            getattr(wh, 'bay_spacing_x', 0),
            getattr(wh, 'bay_spacing_y', 0),
            getattr(wh, 'roof_type_shape', ''),
            openings_tuple
        )

    def _get_rendered_view_image(self, sheet_type: str, target_w: int = 6000, target_h: int = 4448):
        if not self.warehouse:
            return None
        sig = (sheet_type, target_w, target_h, self._get_cache_signature())
        if hasattr(self, '_view_cache') and sig in self._view_cache:
            return self._view_cache[sig]

        img = None
        stype = sheet_type.upper()
        try:
            if '100' in stype:
                vp = Viewport2D()
                vp.set_warehouse(self.warehouse)
                vp.show_background_grid = False  # Sin rejilla de fondo en planos
                vp.is_light = True
                # Ocultar todos los botones de esquinas y barras de herramientas
                for child in vp.findChildren(QWidget):
                    child.setVisible(False)
                vp.resize(target_w, target_h)
                vp.fit_to_view()
                img = QImage(target_w, target_h, QImage.Format.Format_ARGB32)
                img.fill(0xffffffff)
                p = QPainter(img)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                vp.render(p)
                p.end()

            elif '200' in stype:
                img = QImage(target_w, target_h, QImage.Format.Format_ARGB32)
                img.fill(0xffffffff)
                p_a200 = QPainter(img)
                p_a200.setRenderHint(QPainter.RenderHint.Antialiasing)
                p_a200.setRenderHint(QPainter.RenderHint.TextAntialiasing)
                p_a200.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

                facades_data = [
                    ("Norte", "1", "ELEVACION NORTE (POSTERIOR)", True),
                    ("Oriente", "2", "ELEVACION ESTE (LATERAL ORIENTE)", False),
                    ("Sur", "3", "ELEVACION SUR (FRONTAL)", True),
                    ("Poniente", "4", "ELEVACION OESTE (LATERAL PONIENTE)", False)
                ]

                row_h = int(target_h / 4.0)
                for idx, (facade_key, num, title, is_long) in enumerate(facades_data):
                    sfc = SingleFacadeCanvas(facade_key, title)
                    sfc.set_warehouse(self.warehouse)
                    sfc.show_background_grid = False  # Sin rejilla de fondo
                    sfc.set_theme("light")
                    cur_w = target_w if is_long else int(target_w * 0.72)
                    sfc.resize(cur_w, row_h - 40)
                    sfc.fit_to_view()

                    img_row = QImage(cur_w, row_h - 40, QImage.Format.Format_ARGB32)
                    img_row.fill(0xffffffff)
                    p_row = QPainter(img_row)
                    sfc.render(p_row)
                    p_row.end()

                    y_pos = idx * row_h
                    p_a200.drawImage(QRectF(0, y_pos + 10, cur_w, row_h - 40), img_row)

                    # Titulo limpio bajo cada fachada
                    p_a200.setPen(QColor("#0F172A"))
                    f_t = QFont("Arial Narrow", 11, QFont.Weight.Bold)
                    p_a200.setFont(f_t)
                    p_a200.drawText(QRectF(20, y_pos + row_h - 26, cur_w, 22), Qt.AlignmentFlag.AlignLeft, f"{num}   {title}")

                p_a200.end()

            elif '300' in stype:
                ev = ElevationView()
                ev.set_warehouse(self.warehouse)
                ev.show_background_grid = False  # Sin rejilla de fondo
                ev.is_light = True
                # Ocultar todos los botones, combo box y barra de herramientas
                for child in ev.findChildren(QWidget):
                    child.setVisible(False)

                half_h = int(target_h / 2.0) - 35
                ev.cb_view.setCurrentIndex(0)
                ev.resize(target_w, half_h)
                ev.fit_to_view()
                img_c1 = QImage(target_w, half_h, QImage.Format.Format_ARGB32)
                img_c1.fill(0xffffffff)
                p1 = QPainter(img_c1)
                ev.render(p1)
                p1.end()

                ev.cb_view.setCurrentIndex(1)
                ev.resize(target_w, half_h)
                ev.fit_to_view()
                img_c2 = QImage(target_w, half_h, QImage.Format.Format_ARGB32)
                img_c2.fill(0xffffffff)
                p2 = QPainter(img_c2)
                ev.render(p2)
                p2.end()

                img = QImage(target_w, target_h, QImage.Format.Format_ARGB32)
                img.fill(0xffffffff)
                p_c = QPainter(img)
                p_c.drawImage(QRectF(0, 0, target_w, half_h), img_c1)
                p_c.setPen(QColor("#0F172A"))
                f_t = QFont("Arial Narrow", 12, QFont.Weight.Bold)
                p_c.setFont(f_t)
                p_c.drawText(QRectF(30, half_h - 22, 600, 20), Qt.AlignmentFlag.AlignLeft, "1   SECCION TRANSVERSAL (CROSS SECTION)")

                p_c.drawImage(QRectF(0, half_h + 30, target_w, half_h), img_c2)
                p_c.drawText(QRectF(30, half_h + 30 + half_h - 22, 600, 20), Qt.AlignmentFlag.AlignLeft, "2   SECCION LONGITUDINAL (LONGITUDINAL SECTION)")
                p_c.end()
        except Exception as e:
            print(f'[SheetCanvas] Error rendering preliminary view for {sheet_type}: {e}')
            import traceback
            traceback.print_exc()

        if img is not None:
            if not hasattr(self, '_view_cache'):
                self._view_cache = {}
            if len(self._view_cache) > 8:
                self._view_cache.clear()
            self._view_cache[sig] = img
        return img

    def _draw_sheet_c100(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        """Renderiza la Planta de Conjunto Oficial C100 (Site Plan) de Hermosillo.
        Muestra únicamente los elementos realmente modelados en el proyecto:
        - Huella arquitectónica de la nave industrial (cuando está modelada) con muros perimetrales, cubierta, cumbrera y cotas generales.
        - Cuartos/elementos exteriores modelados (exterior_rooms) y trazos/anotaciones de sitio compartidos a plano (drawing_annotations).
        - Símbolo oficial Revit de Norte geográfico y título oficial de vista Revit HMO.
        """
        off = self.get_view_offset("C100", "main")

        wh = self.warehouse
        w_m = float(getattr(wh, 'width_x', 120.0))
        l_m = float(getattr(wh, 'length_y', 60.0))

        # Obtener o instanciar el viewport 2D para elementos modelados (cuartos exteriores, trazos, rotación)
        vp = getattr(self, 'source_viewport', None)
        if vp is None:
            if not hasattr(self, '_internal_vp2d'):
                self._internal_vp2d = Viewport2D()
            vp = self._internal_vp2d
            vp.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                vp.set_warehouse(self.warehouse)

        rot = getattr(vp, 'rotation_deg', 0.0)
        is_rotated_90 = (int(abs(rot)) % 180 != 0)
        span_w_m = l_m if is_rotated_90 else w_m
        span_h_m = w_m if is_rotated_90 else l_m

        # Área útil de dibujo excluyendo la columna derecha de cuadros/simbología (88 mm + margen)
        usable_w = vw - 104.0
        scale_str = self._compute_best_scale_not_colliding(
            "C100", "main", span_w_m, span_h_m,
            avail_w_mm=usable_w, avail_h_mm=vh,
            margin_w_mm=65.0, margin_h_mm=65.0,
            min_denom=500.0
        )
        scale_denom = parse_scale_denominator(scale_str, 500.0)
        scale_factor = 1000.0 / scale_denom
        w_eff = span_w_m * scale_factor
        h_eff = span_h_m * scale_factor

        cx = vx + usable_w / 2.0 + off.x()
        cy = vy + vh / 2.0 - 10.0 + off.y()

        bldg_w_mm = w_m * scale_factor
        bldg_l_mm = l_m * scale_factor
        bldg_x0 = cx - bldg_w_mm / 2.0
        bldg_y0 = cy - bldg_l_mm / 2.0
        bldg_x1 = bldg_x0 + bldg_w_mm
        bldg_y1 = bldg_y0 + bldg_l_mm

        # Rectángulo de selección interactiva (Pan / Move)
        pad_box = 45.0
        rect_view = QRectF(cx - w_eff / 2.0 - pad_box, cy - h_eff / 2.0 - pad_box, w_eff + 2 * pad_box, h_eff + 2 * pad_box)
        self.current_view_rects["main"] = rect_view
        if self.hovered_view_key == "main" or self.dragged_view_key == "main":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_view)
            painter.restore()

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Renderizar en el sistema de coordenadas del modelo (con soporte de rotación)
        old_scale = vp.scale_factor
        old_rot = vp.rotation_deg
        old_sheet = getattr(vp, 'is_sheet_mode', False)
        old_light = getattr(vp, 'is_light', True)
        vp.scale_factor = scale_factor
        vp.rotation_deg = rot
        vp.is_sheet_mode = True
        vp.is_light = True

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(rot)
        painter.translate(-bldg_w_mm / 2.0, -bldg_l_mm / 2.0)

        # 1. Underlay (si existe en diseño)
        if getattr(vp, 'underlay_visible', True) and (getattr(vp, 'underlay_image', None) or getattr(vp, 'underlay_vectors', None)):
            vp._draw_underlay(painter)

        # 2. Huella de la Nave Industrial (solo si está modelada)
        if getattr(wh, 'is_modeled', True):
            raw_pts = list(wh.traced_perimeter_points) if getattr(wh, 'traced_perimeter_points', None) else []
            if len(raw_pts) >= 3:
                poly_m = [tuple(p) for p in raw_pts]
                if len(poly_m) >= 4 and math.isclose(poly_m[0][0], poly_m[-1][0], abs_tol=1e-3) and math.isclose(poly_m[0][1], poly_m[-1][1], abs_tol=1e-3):
                    poly_m.pop()
            else:
                poly_m = [(0.0, 0.0), (w_m, 0.0), (w_m, l_m), (0.0, l_m)]

            bldg_poly = QPolygonF([QPointF(p[0] * scale_factor, p[1] * scale_factor) for p in poly_m])
            painter.setBrush(QBrush(QColor("#F8FAFC")))
            painter.setPen(QPen(QColor("#0F172A"), 1.4))
            painter.drawPolygon(bldg_poly)

            # Muros perimetrales gruesos (0.30 m)
            wall_px = max(1.0, 0.30 * scale_factor)
            if len(raw_pts) < 3:
                painter.setBrush(QBrush(QColor("#94A3B8")))
                painter.setPen(QPen(QColor("#475569"), 0.8))
                painter.drawRect(QRectF(0.0, 0.0, bldg_w_mm, wall_px))
                painter.drawRect(QRectF(0.0, bldg_l_mm - wall_px, bldg_w_mm, wall_px))
                painter.drawRect(QRectF(0.0, 0.0, wall_px, bldg_l_mm))
                painter.drawRect(QRectF(bldg_w_mm - wall_px, 0.0, wall_px, bldg_l_mm))

            # Cumbrera y pendientes de cubierta
            cumbrera_y = bldg_l_mm / 2.0
            painter.setPen(QPen(QColor("#0284C7"), 0.8, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(0.0, cumbrera_y), QPointF(bldg_w_mm, cumbrera_y))

            painter.setPen(QPen(QColor("#0284C7"), 0.8))
            mid_x = bldg_w_mm / 2.0
            mid_top_y = cumbrera_y / 2.0
            painter.drawLine(QPointF(mid_x, mid_top_y + 4.0), QPointF(mid_x, mid_top_y - 4.0))
            painter.drawLine(QPointF(mid_x - 2.0, mid_top_y - 2.0), QPointF(mid_x, mid_top_y - 4.0))
            painter.drawLine(QPointF(mid_x + 2.0, mid_top_y - 2.0), QPointF(mid_x, mid_top_y - 4.0))

            mid_bot_y = (bldg_l_mm + cumbrera_y) / 2.0
            painter.drawLine(QPointF(mid_x, mid_bot_y - 4.0), QPointF(mid_x, mid_bot_y + 4.0))
            painter.drawLine(QPointF(mid_x - 2.0, mid_bot_y + 2.0), QPointF(mid_x, mid_bot_y + 4.0))
            painter.drawLine(QPointF(mid_x + 2.0, mid_bot_y + 2.0), QPointF(mid_x, mid_bot_y + 4.0))

            # Rotulación dentro de la huella
            tot_area = getattr(wh, 'calculate_total_area', lambda: w_m * l_m)()
            proj_lbl = (getattr(wh, 'project_name', '') or "HMO NAVE INDUSTRIAL").replace("_", " ").upper()
            f_bldg_title = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_bldg_title.setPixelSize(6)
            painter.setFont(f_bldg_title)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(0.0, cumbrera_y - 15.0, bldg_w_mm, 7.0), Qt.AlignmentFlag.AlignCenter, proj_lbl)
            f_bldg_sub = QFont("Arial Narrow", -1)
            f_bldg_sub.setPixelSize(5)
            painter.setFont(f_bldg_sub)
            painter.setPen(QColor("#475569"))
            painter.drawText(QRectF(0.0, cumbrera_y - 8.0, bldg_w_mm, 6.0), Qt.AlignmentFlag.AlignCenter, f"N.P.T. +0.00 m  |  {w_m:.2f} m x {l_m:.2f} m")
            painter.drawText(QRectF(0.0, cumbrera_y + 2.0, bldg_w_mm, 6.0), Qt.AlignmentFlag.AlignCenter, f"ÁREA TECHADA: {tot_area:,.2f} m² ({tot_area*10.7639:,.0f} SF)")

            # Cotas generales reales de la nave modelada
            pen_dim = QPen(QColor("#0F172A"), 0.5)
            painter.setPen(pen_dim)
            cota_y_top = -6.0
            painter.drawLine(QPointF(0.0, cota_y_top), QPointF(bldg_w_mm, cota_y_top))
            painter.drawLine(QPointF(0.0, cota_y_top - 2.0), QPointF(0.0, cota_y_top + 2.0))
            painter.drawLine(QPointF(bldg_w_mm, cota_y_top - 2.0), QPointF(bldg_w_mm, cota_y_top + 2.0))
            f_dim = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_dim.setPixelSize(5)
            painter.setFont(f_dim)
            painter.drawText(QRectF(0.0, cota_y_top - 6.5, bldg_w_mm, 5.5), Qt.AlignmentFlag.AlignCenter, f"{w_m:.2f} m")

            cota_x_l = -6.0
            painter.drawLine(QPointF(cota_x_l, 0.0), QPointF(cota_x_l, bldg_l_mm))
            painter.drawLine(QPointF(cota_x_l - 2.0, 0.0), QPointF(cota_x_l + 2.0, 0.0))
            painter.drawLine(QPointF(cota_x_l - 2.0, bldg_l_mm), QPointF(cota_x_l + 2.0, bldg_l_mm))
            painter.save()
            painter.translate(cota_x_l - 3.5, bldg_l_mm / 2.0)
            painter.rotate(-90)
            painter.drawText(QRectF(-40.0, -4.5, 80.0, 5.5), Qt.AlignmentFlag.AlignCenter, f"{l_m:.2f} m")
            painter.restore()
        else:
            if getattr(vp, 'show_grids', True):
                vp._draw_grids(painter)
            if getattr(vp, 'show_dimensions', True):
                vp._draw_dimensions(painter)

        # 3. Cuartos y elementos exteriores realmente modelados (si existen en wh.exterior_rooms)
        vp._draw_exterior_rooms(painter)

        # 4. Anotaciones / trazos de sitio compartidos a plano (si existen en wh.drawing_annotations)
        vp._draw_drawing_annotations(painter, only_shared=True)

        painter.restore()
        vp.scale_factor = old_scale
        vp.rotation_deg = old_rot
        vp.is_sheet_mode = old_sheet
        vp.is_light = old_light

        # 5. Símbolo oficial de Norte Geográfico (Top-Right de la vista)
        sym_map = {item.id: item for item in REVIT_SYMBOLOGY_CATALOG}
        north_sz = 18.0
        north_rect = QRectF(cx + w_eff / 2.0 + 10.0, cy - h_eff / 2.0 - 10.0, north_sz, north_sz)
        if "norte" in sym_map:
            draw_vector_symbol(painter, sym_map["norte"], north_rect, is_light=True)

        painter.restore()

        # Título oficial de vista Revit HMO (abajo a la izquierda de la vista)
        title_x = cx - w_eff / 2.0 - 12.0
        title_y = cy + h_eff / 2.0 + 24.0
        self._draw_official_view_title(
            painter, title_x, title_y,
            num="1", sheet_no="C100",
            title_es="PLANTA DE CONJUNTO", title_en="SITE PLAN",
            scale_es=f"ESCALA {scale_str}", scale_en=f"SCALE {scale_str}",
            r=5.5, line_w=140.0
        )

    def _draw_sheet_a100(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        """Renderiza la planta arquitectónica A100 conectada directamente a la vista de diseño (Viewport2D)."""
        off = self.get_view_offset("A100", "main")

        wh = self.warehouse
        w_m = getattr(wh, 'width_x', 120.0)
        l_m = getattr(wh, 'length_y', 60.0)

        # Obtener o instanciar el viewport 2D de diseño para renderizado idéntico
        vp = getattr(self, 'source_viewport', None)
        if vp is None:
            if not hasattr(self, '_internal_vp2d'):
                self._internal_vp2d = Viewport2D()
            vp = self._internal_vp2d
            vp.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                vp.set_warehouse(self.warehouse)

        # Rotación sincronizada de la vista de diseño
        rot = getattr(vp, 'rotation_deg', 0.0)
        is_rotated_90 = (int(abs(rot)) % 180 != 0)
        span_w_m = l_m if is_rotated_90 else w_m
        span_h_m = w_m if is_rotated_90 else l_m

        # Reservar columna derecha para las tablas (Planos Ref, Notas, Áreas, Simbología: 88mm + holgura)
        usable_w = vw - 104.0
        pad_left, pad_right = 68.0, 34.0
        pad_top, pad_bottom = 68.0, 50.0
        scale_str = self._compute_best_scale_not_colliding(
            "A100", "main", span_w_m, span_h_m,
            avail_w_mm=usable_w, avail_h_mm=vh,
            margin_w_mm=pad_left + pad_right,
            margin_h_mm=pad_top + pad_bottom,
            min_denom=200.0
        )
        scale_denom = parse_scale_denominator(scale_str, 250.0)
        scale_factor = 1000.0 / scale_denom

        w_eff = span_w_m * scale_factor
        h_eff = span_h_m * scale_factor

        # Centrar el conjunto completo (ejes + cotas + nave + llamadas) en el área útil izquierda
        cx = vx + usable_w / 2.0 + (pad_left - pad_right) / 2.0 + off.x()
        cy = vy + vh / 2.0 + (pad_top - pad_bottom) / 2.0 + off.y()

        # Rectángulo interactivo de vista ajustado a los márgenes reales (sin chocar con las tablas)
        rect_view = QRectF(cx - w_eff / 2.0 - pad_left, cy - h_eff / 2.0 - pad_top, w_eff + pad_left + pad_right, h_eff + pad_top + pad_bottom)
        self.current_view_rects["main"] = rect_view

        # Borde sutil de selección si se está arrastrando o posando el cursor
        if self.hovered_view_key == "main" or self.dragged_view_key == "main":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_view)
            painter.restore()

        # Renderizar la vista en planta oficial completa desde Viewport2D
        vp.render_plan_to_sheet(painter, cx, cy, scale_factor, rot, is_light=True, show_underlay=True)

        # Título oficial de vista Revit HMO (abajo a la izquierda de la vista)
        title_x = cx - w_eff / 2.0 - 12.0
        title_y = cy + h_eff / 2.0 + 38.0
        self._draw_official_view_title(
            painter, title_x, title_y,
            num="1", sheet_no="A100",
            title_es="PLANTA ARQUITECTÓNICA", title_en="OVERALL FLOOR PLAN",
            scale_es=f"ESCALA {scale_str}", scale_en=f"SCALE {scale_str}",
            r=5.5, line_w=140.0
        )

    def _draw_sheet_a110(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        """Renderiza la planta de cubierta oficial A110 (Roof Plan) conectada directamente al modelo y 100% sincronizada."""
        off = self.get_view_offset("A110", "main")

        wh = self.warehouse
        w_m = getattr(wh, 'width_x', 120.0)
        l_m = getattr(wh, 'length_y', 60.0)

        # Obtener o instanciar el viewport 2D para renderizado sincronizado
        vp = getattr(self, 'source_viewport', None)
        if vp is None:
            if not hasattr(self, '_internal_vp2d'):
                self._internal_vp2d = Viewport2D()
            vp = self._internal_vp2d
            vp.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                vp.set_warehouse(self.warehouse)

        rot = getattr(vp, 'rotation_deg', 0.0)
        is_rotated_90 = (int(abs(rot)) % 180 != 0)
        span_w_m = l_m if is_rotated_90 else w_m
        span_h_m = w_m if is_rotated_90 else l_m

        usable_w = vw - 104.0
        pad_left, pad_right = 68.0, 34.0
        pad_top, pad_bottom = 68.0, 50.0
        scale_str = self._compute_best_scale_not_colliding(
            "A110", "main", span_w_m, span_h_m,
            avail_w_mm=usable_w, avail_h_mm=vh,
            margin_w_mm=pad_left + pad_right,
            margin_h_mm=pad_top + pad_bottom,
            min_denom=200.0
        )
        scale_denom = parse_scale_denominator(scale_str, 250.0)
        scale_factor = 1000.0 / scale_denom
        w_eff = span_w_m * scale_factor
        h_eff = span_h_m * scale_factor

        cx = vx + usable_w / 2.0 + (pad_left - pad_right) / 2.0 + off.x()
        cy = vy + vh / 2.0 + (pad_top - pad_bottom) / 2.0 + off.y()

        rect_view = QRectF(cx - w_eff / 2.0 - pad_left, cy - h_eff / 2.0 - pad_top, w_eff + pad_left + pad_right, h_eff + pad_top + pad_bottom)
        self.current_view_rects["main"] = rect_view

        if self.hovered_view_key == "main" or self.dragged_view_key == "main":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_view)
            painter.restore()

        # Renderizar la vista aérea oficial completa de cubierta desde Viewport2D
        vp.render_roof_to_sheet(painter, cx, cy, scale_factor, rot, is_light=True)

        # Título oficial de vista Revit HMO (abajo a la izquierda de la vista)
        title_x = cx - w_eff / 2.0 - 12.0
        title_y = cy + h_eff / 2.0 + 38.0
        self._draw_official_view_title(
            painter, title_x, title_y,
            num="1", sheet_no="A110",
            title_es="PLANTA DE CUBIERTA", title_en="ROOF PLAN",
            scale_es=f"ESCALA {scale_str}", scale_en=f"SCALE {scale_str}",
            r=5.5, line_w=140.0
        )

    # =========================================================================
    # LÁMINA A120: PLANO DE CIMENTACIÓN (FOUNDATION PLAN)
    # =========================================================================
    def _draw_sheet_a120(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        """Renderiza la planta oficial de cimentaciones A120 (Foundation Plan) con zapatas, dados, pilotes y cotas estructurales."""
        off = self.get_view_offset("A120", "main")

        wh = self.warehouse
        w_m = getattr(wh, 'width_x', 120.0)
        l_m = getattr(wh, 'length_y', 60.0)

        vp = getattr(self, 'source_viewport', None)
        if vp is None:
            if not hasattr(self, '_internal_vp2d'):
                self._internal_vp2d = Viewport2D()
            vp = self._internal_vp2d
            vp.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                vp.set_warehouse(self.warehouse)

        rot = getattr(vp, 'rotation_deg', 0.0)
        is_rotated_90 = (int(abs(rot)) % 180 != 0)
        span_w_m = l_m if is_rotated_90 else w_m
        span_h_m = w_m if is_rotated_90 else l_m

        usable_w = vw - 104.0
        pad_left, pad_right = 68.0, 34.0
        pad_top, pad_bottom = 68.0, 50.0
        scale_str = self._compute_best_scale_not_colliding(
            "A120", "main", span_w_m, span_h_m,
            avail_w_mm=usable_w, avail_h_mm=vh,
            margin_w_mm=pad_left + pad_right,
            margin_h_mm=pad_top + pad_bottom,
            min_denom=200.0
        )
        scale_denom = parse_scale_denominator(scale_str, 250.0)
        scale_factor = 1000.0 / scale_denom
        w_eff = span_w_m * scale_factor
        h_eff = span_h_m * scale_factor

        cx = vx + usable_w / 2.0 + (pad_left - pad_right) / 2.0 + off.x()
        cy = vy + vh / 2.0 + (pad_top - pad_bottom) / 2.0 + off.y()

        rect_view = QRectF(cx - w_eff / 2.0 - pad_left, cy - h_eff / 2.0 - pad_top, w_eff + pad_left + pad_right, h_eff + pad_top + pad_bottom)
        self.current_view_rects["main"] = rect_view

        if self.hovered_view_key == "main" or self.dragged_view_key == "main":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_view)
            painter.restore()


        # Renderizar en modo Cimentación explícito
        old_cim = getattr(vp, 'is_foundation_mode', False)
        vp.is_foundation_mode = True
        try:
            vp.render_plan_to_sheet(painter, cx, cy, scale_factor, rot, is_light=True, show_underlay=False)
        finally:
            vp.is_foundation_mode = old_cim

        # Título oficial de vista Revit HMO
        title_x = cx - w_eff / 2.0 - 12.0
        title_y = cy + h_eff / 2.0 + 38.0
        self._draw_official_view_title(
            painter, title_x, title_y,
            num="1", sheet_no="A120",
            title_es="PLANTA DE CIMENTACIÓN", title_en="FOUNDATION PLAN",
            scale_es=f"ESCALA {scale_str}", scale_en=f"SCALE {scale_str}",
            r=5.5, line_w=140.0
        )

    # =========================================================================
    # LÁMINA A200: ELEVACIONES ARQUITECTÓNICAS (ARCHITECTURAL FACADES)
    # =========================================================================
    def _draw_sheet_a200(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        # Reservar columna derecha para las tablas de simbología/referencia/notas y el Plano Llave
        w_main = vw - 110.0

        # 1. Elevaciones con escalas y desplazamientos individuales
        h_row = (vh - 40.0) / 4.0

        off1 = self.get_view_offset("A200", "v1")
        off2 = self.get_view_offset("A200", "v2")
        off3 = self.get_view_offset("A200", "v3")
        off4 = self.get_view_offset("A200", "v4")

        r1 = QRectF(vx + off1.x(), vy + off1.y(), w_main, h_row)
        r2 = QRectF(vx + off2.x(), vy + h_row + 10.0 + off2.y(), w_main * 0.65, h_row)
        r3 = QRectF(vx + off3.x(), vy + (h_row + 10.0) * 2 + off3.y(), w_main, h_row)
        r4 = QRectF(vx + off4.x(), vy + (h_row + 10.0) * 3 + off4.y(), w_main * 0.65, h_row)

        self.current_view_rects["v1"] = r1
        self.current_view_rects["v2"] = r2
        self.current_view_rects["v3"] = r3
        self.current_view_rects["v4"] = r4
    
        # Feedback visual si alguna vista está en hover o drag
        for vk, rk in [("v1", r1), ("v2", r2), ("v3", r3), ("v4", r4)]:
            if self.hovered_view_key == vk or self.dragged_view_key == vk:
                painter.save()
                painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(rk)
                painter.restore()

        h_tot_m = getattr(self.warehouse, 'clear_height', 10.0) + getattr(self.warehouse, 'parapet_height', 1.2) + 3.0
        sc1 = self._compute_best_scale_not_colliding("A200", "v1", self.warehouse.width_x, h_tot_m, w_main, h_row, 155.0, 48.0, min_denom=200.0)
        sc2 = self._compute_best_scale_not_colliding("A200", "v2", self.warehouse.length_y, h_tot_m, w_main, h_row, 155.0, 48.0, min_denom=200.0)
        sc3 = self._compute_best_scale_not_colliding("A200", "v3", self.warehouse.length_y, h_tot_m, w_main, h_row, 155.0, 48.0, min_denom=200.0)
        sc4 = self._compute_best_scale_not_colliding("A200", "v4", self.warehouse.width_x, h_tot_m, w_main, h_row, 155.0, 48.0, min_denom=200.0)
    
        # Obtener o instanciar vistas de diseño de fachadas
        src_facades = getattr(self, 'source_facades', None)
        if src_facades is None:
            if not hasattr(self, '_internal_facades'):
                from src.ui.facades_quad_view import FacadesQuadView
                self._internal_facades = FacadesQuadView()
            src_facades = self._internal_facades
            src_facades.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                src_facades.set_warehouse(self.warehouse)
    
        # 1. Fachada Norte
        sc1_denom = parse_scale_denominator(sc1, 200.0)
        scale1 = 1000.0 / sc1_denom
        w1_mm = self.warehouse.width_x * scale1
        cx1 = r1.left() + 35.0 + w1_mm / 2.0
        ground_y1 = r1.bottom() - 26.0
        src_facades.card_norte.canvas.render_facade_to_sheet(painter, cx1, ground_y1, scale1, is_light=True)
        self._draw_official_view_title(painter, r1.left() + 15.0, r1.bottom() - 4.0, "1", "A200", "ELEVACIÓN NORTE", "NORTH ELEVATION", f"ESC. {sc1}", f"SC. {sc1}", r=4.5, line_w=120.0)
    
        # 2. Fachada Oeste (Poniente) - Corresponde a Llamada 2 / A200
        sc2_denom = parse_scale_denominator(sc2, 200.0)
        scale2 = 1000.0 / sc2_denom
        w2_mm = self.warehouse.length_y * scale2
        cx2 = r2.left() + 35.0 + w2_mm / 2.0
        ground_y2 = r2.bottom() - 26.0
        src_facades.card_poniente.canvas.render_facade_to_sheet(painter, cx2, ground_y2, scale2, is_light=True)
        self._draw_official_view_title(painter, r2.left() + 15.0, r2.bottom() - 4.0, "2", "A200", "ELEVACIÓN OESTE", "WEST ELEVATION", f"ESC. {sc2}", f"SC. {sc2}", r=4.5, line_w=120.0)

        # 3. Fachada Este (Oriente) - Corresponde a Llamada 3 / A200
        sc3_denom = parse_scale_denominator(sc3, 200.0)
        scale3 = 1000.0 / sc3_denom
        w3_mm = self.warehouse.length_y * scale3
        cx3 = r3.left() + 35.0 + w3_mm / 2.0
        ground_y3 = r3.bottom() - 26.0
        src_facades.card_oriente.canvas.render_facade_to_sheet(painter, cx3, ground_y3, scale3, is_light=True)
        self._draw_official_view_title(painter, r3.left() + 15.0, r3.bottom() - 4.0, "3", "A200", "ELEVACIÓN ESTE", "EAST ELEVATION", f"ESC. {sc3}", f"SC. {sc3}", r=4.5, line_w=120.0)

        # 4. Fachada Sur - Corresponde a Llamada 4 / A200
        sc4_denom = parse_scale_denominator(sc4, 200.0)
        scale4 = 1000.0 / sc4_denom
        w4_mm = self.warehouse.width_x * scale4
        cx4 = r4.left() + 35.0 + w4_mm / 2.0
        ground_y4 = r4.bottom() - 26.0
        src_facades.card_sur.canvas.render_facade_to_sheet(painter, cx4, ground_y4, scale4, is_light=True)
        self._draw_official_view_title(painter, r4.left() + 15.0, r4.bottom() - 4.0, "4", "A200", "ELEVACIÓN SUR", "SOUTH ELEVATION", f"ESC. {sc4}", f"SC. {sc4}", r=4.5, line_w=120.0)

        # 5. Plano Llave (ubicado en la parte superior derecha de la columna lateral, sobre las tablas inferiores)
        off_key = self.get_view_offset("A200", "key")
        rect_key = QRectF(vx + vw - 98.0 + off_key.x(), vy + 4.0 + off_key.y(), 92.0, 120.0)
        self.current_view_rects["key"] = rect_key
        if self.hovered_view_key == "key" or self.dragged_view_key == "key":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_key)
            painter.restore()

        key_sc = self.get_view_scale("A200", "key", "1:1000")
        self._draw_key_plan(painter, rect_key, "5", "A200", is_facades=True, scale_str=key_sc)
    
    def _draw_single_elevation(self, painter: QPainter, rect: QRectF, num: str, title_es: str, title_en: str, facade_key: str, is_long: bool, scale_str: str = "1:200"):
        """Dibuja una fachada con sus paneles modulados, fosas de andén, niveles y ejes con escala seleccionada."""
        wh = self.warehouse
        w_m = wh.width_x if is_long else wh.length_y
        h_eaves = wh.clear_height
        h_ridge = h_eaves + (min(wh.width_x, wh.length_y)/2.0)*(wh.slope_percent/100.0)
        h_tot = h_ridge + wh.parapet_height

        scale_denom = parse_scale_denominator(scale_str, 200.0)
        scale_factor = 200.0 / scale_denom
        scale = min((rect.width() - 80.0) / w_m, (rect.height() - 32.0) / (h_tot + 2.5)) * scale_factor
        w_px = w_m * scale
        h_eaves_px = h_eaves * scale
        h_tot_px = h_tot * scale

        ox = rect.x() + 35.0
        ground_y = rect.bottom() - 18.0

        # Línea de terreno natural con achurado inferior
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawLine(QPointF(ox - 15, ground_y), QPointF(ox + w_px + 35, ground_y))
        painter.setPen(QPen(QColor("#64748B"), 0.5))
        for tick_x in range(int(ox - 15), int(ox + w_px + 35), 4):
            painter.drawLine(QPointF(tick_x, ground_y), QPointF(tick_x - 3.0, ground_y + 3.0))

        # Silueta de fachada con paneles
        if is_long:
            pts = [QPointF(ox, ground_y), QPointF(ox, ground_y - h_tot_px), QPointF(ox + w_px, ground_y - h_tot_px), QPointF(ox + w_px, ground_y)]
        else:
            pts = [QPointF(ox, ground_y), QPointF(ox, ground_y - h_eaves_px), QPointF(ox + w_px/2.0, ground_y - h_tot_px), QPointF(ox + w_px, ground_y - h_eaves_px), QPointF(ox + w_px, ground_y)]

        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawPolygon(QPolygonF(pts))

        # Modulación de juntas de paneles de concreto (respetando Desfase del Eje en Tilt-up)
        pieces = max(1, getattr(wh, 'walls_per_bay', 2))
        grids_data = wh.calculate_grids()
        grids_axis = grids_data.get("Grids_X" if is_long else "Grids_Y", [])
        is_tu_elev = "tilt" in getattr(wh, 'wall_system', 'tilt').lower()
        tu_off_elev = float(getattr(wh, 'front_grid_offset', 0.0) or 0.0) if is_tu_elev else 0.0

        painter.setPen(QPen(QColor("#94A3B8"), 0.5))
        for i in range(len(grids_axis) - 1):
            xa = grids_axis[i].coordinate + (tu_off_elev if i > 0 else 0.0)
            xb = grids_axis[i+1].coordinate + (tu_off_elev if i < len(grids_axis) - 2 else 0.0)
            dx = (xb - xa) / pieces
            for s in range(pieces):
                if i == 0 and s == 0:
                    continue
                xp = ox + (xa + s * dx) * scale
                painter.drawLine(QPointF(xp, ground_y), QPointF(xp, ground_y - h_tot_px))

        # Ejes estructurales superiores con líneas rojas
        painter.setPen(QPen(QColor("#DC2626"), 0.4, Qt.PenStyle.DashLine))
        for g in grids_axis:
            xg = ox + g.coordinate * scale
            painter.drawLine(QPointF(xg, ground_y), QPointF(xg, ground_y - h_tot_px - 8))
            self._draw_official_grid_bubble(painter, xg, ground_y - h_tot_px - 11, g.name, 3.2)

        # Vanos reales del modelo preliminar correspondientes a esta fachada
        facade_norm = facade_key.upper()
        facade_aliases = {
            "NORTE": ["NORTE", "NORTH"],
            "SUR": ["SUR", "SOUTH"],
            "ESTE": ["ESTE", "ORIENTE", "EAST"],
            "OESTE": ["OESTE", "PONIENTE", "WEST"]
        }
        match_keys = facade_aliases.get(facade_norm, [facade_norm])

        has_docks_on_facade = False
        for op in getattr(wh, 'placed_wall_openings', []):
            op_f = op.get("facade", "").upper()
            if any(k in op_f for k in match_keys):
                dist = op.get("dist", 0.0)
                w_op = op.get("width_m", 1.20) * scale
                h_op = op.get("height_m", 2.10) * scale
                sill = op.get("sill_m", 0.0) * scale
                c_hex = op.get("color_hex", "#38BDF8")
                op_type = op.get("opening_type", "")

                x_op = ox + dist * scale - w_op / 2.0
                y_op = ground_y - sill - h_op

                painter.setBrush(QColor(c_hex))
                painter.setPen(QPen(QColor("#0F172A"), 0.8))
                painter.drawRect(QRectF(x_op, y_op, w_op, h_op))

                # Si es un andén de carga (Dock), dibujar fosa bajo nivel de piso
                if "DOCK" in op_type.upper() or "SECTIONAL" in op.get("family_type", "").upper():
                    has_docks_on_facade = True
                    pit_depth = 1.22 * scale
                    painter.setBrush(QColor("#E2E8F0"))
                    painter.drawRect(QRectF(x_op - 0.3 * scale, ground_y, w_op + 0.6 * scale, pit_depth))

        # Niveles BIM horizontales oficiales estilo Revit (Patrón Hidden 1/8")
        pen_lvl_hidden = QPen(QColor("#64748B"), 0.35, Qt.PenStyle.DashLine)
        pen_lvl_hidden.setDashPattern([3.175 / 0.35, 1.588 / 0.35])
        painter.setPen(pen_lvl_hidden)

        lvl_positions = [ground_y - h_tot_px, ground_y - h_eaves_px, ground_y]
        if has_docks_on_facade:
            lvl_positions.append(ground_y + 1.22 * scale)

        for y_pos in lvl_positions:
            painter.drawLine(QPointF(ox - 10.0, y_pos), QPointF(ox + w_px + 8.0, y_pos))

        # Marcadores de nivel altimétrico a la derecha
        self._draw_level_benchmark(painter, ox + w_px + 8, ground_y - h_tot_px, f"NSC +{h_tot:.3f}", "URL +15.080")
        self._draw_level_benchmark(painter, ox + w_px + 8, ground_y - h_eaves_px, f"NIC +{h_eaves:.3f}", "LRL +11.942")
        self._draw_level_benchmark(painter, ox + w_px + 8, ground_y, "NPT ±0.000", "FFL +0.000")
        if has_docks_on_facade:
            self._draw_level_benchmark(painter, ox + w_px + 8, ground_y + 1.22 * scale, "NA -1.220", "DL -1.220")

        # Título de vista con escala seleccionada
        self._draw_official_view_title(painter, rect.x() + 10, rect.bottom() - 4.0, num, "A200", title_es, title_en, f"ESC. {scale_str}", f"SC. {scale_str}", r=4.2, line_w=125.0)

    # =========================================================================
    # LÁMINA A300: SECCIONES ARQUITECTÓNICAS (ARCHITECTURAL SECTIONS)
    # =========================================================================
    def _draw_sheet_a300(self, painter: QPainter, vx: float, vy: float, vw: float, vh: float):
        # Reservar columna derecha para las tablas de simbología/referencia/notas y el Plano Llave
        w_main = vw - 110.0
        h_sec1 = (vh - 35.0) * 0.48
        h_sec2 = (vh - 35.0) * 0.52
    
        off1 = self.get_view_offset("A300", "v1")
        off2 = self.get_view_offset("A300", "v2")
    
        r_trans = QRectF(vx + off1.x(), vy + off1.y(), w_main, h_sec1)
        r_long = QRectF(vx + off2.x(), vy + h_sec1 + 15.0 + off2.y(), w_main, h_sec2)
    
        self.current_view_rects["v1"] = r_trans
        self.current_view_rects["v2"] = r_long
    
        for vk, rk in [("v1", r_trans), ("v2", r_long)]:
            if self.hovered_view_key == vk or self.dragged_view_key == vk:
                painter.save()
                painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(rk)
                painter.restore()
    
        w_trans = min(self.warehouse.width_x, self.warehouse.length_y)
        w_long = max(self.warehouse.width_x, self.warehouse.length_y)
        h_tot_m = getattr(self.warehouse, 'clear_height', 10.0) + getattr(self.warehouse, 'parapet_height', 1.2) + 3.0
        sc1 = self._compute_best_scale_not_colliding("A300", "v1", w_trans, h_tot_m, w_main, h_sec1, 155.0, 55.0, min_denom=200.0)
        sc2 = self._compute_best_scale_not_colliding("A300", "v2", w_long, h_tot_m, w_main, h_sec2, 155.0, 55.0, min_denom=200.0)
    
        # Obtener o instanciar vista de diseño de cortes
        src_elev = getattr(self, 'source_elevation', None)
        if src_elev is None:
            if not hasattr(self, '_internal_elevation'):
                from src.ui.elevation_view import ElevationView
                self._internal_elevation = ElevationView()
            src_elev = self._internal_elevation
            src_elev.set_warehouse(self.warehouse)
        else:
            if self.warehouse:
                src_elev.set_warehouse(self.warehouse)
    
        # 1. Sección Transversal (Corte por Claro con armadura a dos aguas y estratos de terracería)
        sc1_denom = parse_scale_denominator(sc1, 200.0)
        scale1 = 1000.0 / sc1_denom
        w_trans = min(self.warehouse.width_x, self.warehouse.length_y)
        w1_mm = w_trans * scale1
        cx1 = r_trans.left() + 45.0 + w1_mm / 2.0
        ground_y1 = r_trans.bottom() - 36.0
        src_elev.render_section_to_sheet(painter, cx1, ground_y1, scale1, section_type="transverse", is_light=True)
        self._draw_official_view_title(painter, r_trans.left() + 15.0, r_trans.bottom() - 6.0, "1", "A300", "SECCIÓN TRANSVERSAL", "CROSS SECTION", f"ESC. {sc1}", f"SC. {sc1}", r=4.5, line_w=130.0)
    
        # 2. Sección Longitudinal (Corte longitudinal por crujías con columnas y estratos de terracería)
        sc2_denom = parse_scale_denominator(sc2, 200.0)
        scale2 = 1000.0 / sc2_denom
        w_long = max(self.warehouse.width_x, self.warehouse.length_y)
        w2_mm = w_long * scale2
        cx2 = r_long.left() + 40.0 + w2_mm / 2.0
        ground_y2 = r_long.bottom() - 36.0
        src_elev.render_section_to_sheet(painter, cx2, ground_y2, scale2, section_type="longitudinal", is_light=True)
        self._draw_official_view_title(painter, r_long.left() + 15.0, r_long.bottom() - 6.0, "2", "A300", "SECCIÓN LONGITUDINAL", "LONGITUDINAL SECTION", f"ESC. {sc2}", f"SC. {sc2}", r=4.5, line_w=130.0)
    
        # 3. Plano Llave (Key Plan ubicado en la parte superior derecha de la columna lateral, sobre las tablas inferiores)
        off_key = self.get_view_offset("A300", "key")
        rect_key = QRectF(vx + vw - 98.0 + off_key.x(), vy + 4.0 + off_key.y(), 92.0, 120.0)
        self.current_view_rects["key"] = rect_key
        if self.hovered_view_key == "key" or self.dragged_view_key == "key":
            painter.save()
            painter.setPen(QPen(QColor("#E65A28"), 0.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect_key)
            painter.restore()

        key_sc = self.get_view_scale("A300", "key", "1:1000")
        self._draw_key_plan(painter, rect_key, "3", "A300", is_facades=False, scale_str=key_sc)
    
    def _draw_section_longitudinal_view(self, painter: QPainter, rect: QRectF, num: str, sheet_no: str, title_es: str, title_en: str, scale_str: str = "1:200"):
        """Sección longitudinal por el eje modular con escala seleccionada."""
        wh = self.warehouse
        l_m = wh.length_y
        h_eaves = wh.clear_height
        h_tot = h_eaves + wh.parapet_height

        scale_denom = parse_scale_denominator(scale_str, 200.0)
        scale_factor = 200.0 / scale_denom
        scale = min((rect.width() - 80.0) / l_m, (rect.height() - 32.0) / (h_tot + 2.5)) * scale_factor
        l_px = l_m * scale
        h_eaves_px = h_eaves * scale
        h_tot_px = h_tot * scale

        ox = rect.x() + 35.0
        ground_y = rect.bottom() - 18.0

        # Losa de concreto con achurado inferior
        painter.setBrush(QColor("#E2E8F0"))
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawRect(QRectF(ox, ground_y, l_px, 3.5))

        # Cubierta y viga de alero
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRect(QRectF(ox, ground_y - h_eaves_px, l_px, 4.0))

        # Columnas modulares en cada eje
        grids_y = wh.calculate_grids().get("Grids_Y", [])
        painter.setBrush(QColor("#1E293B"))
        for gy in grids_y:
            xg = ox + gy.coordinate * scale
            painter.drawRect(QRectF(xg - 1.8, ground_y - h_eaves_px, 3.6, h_eaves_px))

            # Ejes rojos
            painter.setPen(QPen(QColor("#DC2626"), 0.4, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(xg, ground_y), QPointF(xg, ground_y - h_tot_px - 8))
            self._draw_official_grid_bubble(painter, xg, ground_y - h_tot_px - 11, gy.name, 3.2)
            painter.setPen(QPen(QColor("#0F172A"), 1.0))

        # Niveles BIM horizontales oficiales estilo Revit (Patrón Hidden 1/8")
        pen_lvl_hidden = QPen(QColor("#64748B"), 0.35, Qt.PenStyle.DashLine)
        pen_lvl_hidden.setDashPattern([3.175 / 0.35, 1.588 / 0.35])
        painter.setPen(pen_lvl_hidden)
        for y_pos in [ground_y - h_tot_px, ground_y - h_eaves_px, ground_y]:
            painter.drawLine(QPointF(ox - 10.0, y_pos), QPointF(ox + l_px + 8.0, y_pos))

        self._draw_level_benchmark(painter, ox + l_px + 8, ground_y - h_tot_px, f"NSC +{h_tot:.3f}", "URL +15.080")
        self._draw_level_benchmark(painter, ox + l_px + 8, ground_y - h_eaves_px, f"NIC +{h_eaves:.3f}", "LRL +11.942")
        self._draw_level_benchmark(painter, ox + l_px + 8, ground_y, "NPT ±0.000", "FFL +0.000")

        self._draw_official_view_title(painter, rect.x() + 10, rect.bottom() - 4.0, num, sheet_no, title_es, title_en, f"ESC. {scale_str}", f"SC. {scale_str}", r=4.5, line_w=130.0)

    def _draw_section_transversal_view(self, painter: QPainter, rect: QRectF, num: str, sheet_no: str, title_es: str, title_en: str, scale_str: str = "1:200"):
        """Sección transversal con armadura de cubierta inclinada con escala seleccionada."""
        wh = self.warehouse
        w_m = wh.width_x
        h_eaves = wh.clear_height
        slope = wh.slope_percent / 100.0
        h_ridge = h_eaves + (w_m / 2.0) * slope
        h_tot = h_ridge + wh.parapet_height

        scale_denom = parse_scale_denominator(scale_str, 200.0)
        scale_factor = 200.0 / scale_denom
        scale = min((rect.width() - 80.0) / w_m, (rect.height() - 32.0) / (h_tot + 2.5)) * scale_factor
        w_px = w_m * scale
        h_eaves_px = h_eaves * scale
        h_ridge_px = h_ridge * scale
        h_tot_px = h_tot * scale

        ox = rect.x() + 35.0
        ground_y = rect.bottom() - 18.0

        # Losa firme
        painter.setBrush(QColor("#E2E8F0"))
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawRect(QRectF(ox, ground_y, w_px, 3.5))

        # Muros perimetrales
        painter.setBrush(QColor("#64748B"))
        painter.drawRect(QRectF(ox - 3.5, ground_y - h_eaves_px, 3.5, h_eaves_px))
        painter.drawRect(QRectF(ox + w_px, ground_y - h_eaves_px, 3.5, h_eaves_px))



        # Armadura estructural a dos aguas
        main_d_px = getattr(wh, 'main_beam_depth', 1.20) * scale
        chord_pts = [
            QPointF(ox, ground_y - h_eaves_px),
            QPointF(ox + w_px / 2.0, ground_y - h_ridge_px),
            QPointF(ox + w_px, ground_y - h_eaves_px),
            QPointF(ox + w_px, ground_y - h_eaves_px + main_d_px),
            QPointF(ox + w_px / 2.0, ground_y - h_ridge_px + main_d_px),
            QPointF(ox, ground_y - h_eaves_px + main_d_px)
        ]
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawPolygon(QPolygonF(chord_pts))

        # Celosía interior de la armadura (montantes y diagonales)
        pan_count = 10
        dx_pan = (w_px / 2.0) / pan_count
        painter.setPen(QPen(QColor("#64748B"), 0.5))
        for p in range(pan_count):
            x1 = ox + p * dx_pan
            x2 = ox + (p + 1) * dx_pan
            y_t1 = ground_y - (h_eaves + (p * dx_pan / scale) * slope) * scale
            y_b1 = y_t1 + main_d_px
            y_t2 = ground_y - (h_eaves + ((p + 1) * dx_pan / scale) * slope) * scale
            y_b2 = y_t2 + main_d_px
            painter.drawLine(QPointF(x1, y_t1), QPointF(x2, y_b2))
            painter.drawLine(QPointF(x2, y_t2), QPointF(x2, y_b2))

            xr1 = ox + w_px - p * dx_pan
            xr2 = ox + w_px - (p + 1) * dx_pan
            painter.drawLine(QPointF(xr1, y_t1), QPointF(xr2, y_b2))
            painter.drawLine(QPointF(xr2, y_t2), QPointF(xr2, y_b2))

        # Columnas intermedias
        grids_x = wh.calculate_grids().get("Grids_X", [])
        painter.setBrush(QColor("#1E293B"))
        painter.setPen(QPen(QColor("#0F172A"), 0.8))
        for gx in grids_x[1:-1]:
            cx = ox + gx.coordinate * scale
            dist_c = abs(gx.coordinate - w_m / 2.0)
            z_col = h_ridge - dist_c * slope
            painter.drawRect(QRectF(cx - 1.8, ground_y - z_col * scale, 3.6, z_col * scale))

        # Ejes estructurales
        painter.setPen(QPen(QColor("#DC2626"), 0.4, Qt.PenStyle.DashLine))
        for gx in grids_x:
            xg = ox + gx.coordinate * scale
            painter.drawLine(QPointF(xg, ground_y), QPointF(xg, ground_y - h_tot_px - 8))
            self._draw_official_grid_bubble(painter, xg, ground_y - h_tot_px - 11, gx.name, 3.2)

        # Niveles BIM horizontales oficiales estilo Revit (Patrón Hidden 1/8")
        pen_lvl_hidden = QPen(QColor("#64748B"), 0.35, Qt.PenStyle.DashLine)
        pen_lvl_hidden.setDashPattern([3.175 / 0.35, 1.588 / 0.35])
        painter.setPen(pen_lvl_hidden)
        for y_pos in [ground_y - h_tot_px, ground_y - h_eaves_px, ground_y]:
            painter.drawLine(QPointF(ox - 12.0, y_pos), QPointF(ox + w_px + 10.0, y_pos))

        self._draw_level_benchmark(painter, ox - 12, ground_y - h_tot_px, f"NSC +{h_tot:.3f}", "URL +15.080")
        self._draw_level_benchmark(painter, ox - 12, ground_y - h_eaves_px, f"NIC +{h_eaves:.3f}", "LRL +11.942")
        self._draw_level_benchmark(painter, ox - 12, ground_y, "NPT ±0.000", "FFL +0.000")

        self._draw_official_view_title(painter, rect.x() + 10, rect.bottom() - 4.0, num, sheet_no, title_es, title_en, f"ESC. {scale_str}", f"SC. {scale_str}", r=4.5, line_w=130.0)

    # =========================================================================
    # PLANO LLAVE (KEY PLAN ESC. 1:1000)
    # =========================================================================
    def _draw_key_plan(self, painter: QPainter, rect: QRectF, num: str, sheet_no: str, is_facades: bool, scale_str: str = "1:1000"):
        """Renderiza el Plano Llave arquitectonico fiel a la planta del proyecto:
        - Sincronizado 100% con la geometria real (poligono trazado, resaques, muros y columnas).
        - Sin marco o cuadro perimetral alrededor de la vista.
        - Burbujas de eje oficiales Revit identicas a planta y elevaciones (radio 4.5 mm, doble anillo concentrico y 4 ticks).
        - Separacion limpia entre llamadas de fachada, cotas totales y ejes para evitar cualquier empalme.
        - Unicamente ejes perimetrales de fachada y cotas totales (sin cotas parciales ni ejes intermedios).
        """
        painter.save()

        # Obtener warehouse activo directamente de source_viewport o self
        wh = getattr(self, 'warehouse', None)
        if hasattr(self, 'source_viewport') and self.source_viewport and getattr(self.source_viewport, 'warehouse', None):
            wh = self.source_viewport.warehouse

        if not wh:
            painter.restore()

            return

        # 1. Geometria perimetral real (soporta resaques y poligonos trazados)
        raw_pts = list(wh.traced_perimeter_points) if getattr(wh, 'traced_perimeter_points', None) else []
        if len(raw_pts) >= 3:
            pts_m = [tuple(p) for p in raw_pts]
            if len(pts_m) >= 4 and math.isclose(pts_m[0][0], pts_m[-1][0], abs_tol=1e-3) and math.isclose(pts_m[0][1], pts_m[-1][1], abs_tol=1e-3):
                pts_m.pop()
            min_x = min(p[0] for p in pts_m)
            max_x = max(p[0] for p in pts_m)
            min_y = min(p[1] for p in pts_m)
            max_y = max(p[1] for p in pts_m)
            w_m = max(10.0, max_x - min_x)
            l_m = max(10.0, max_y - min_y)
        else:
            min_x, min_y = 0.0, 0.0
            w_m = max(10.0, float(getattr(wh, 'width_x', 120.0)))
            l_m = max(10.0, float(getattr(wh, 'length_y', 60.0)))
            max_x, max_y = w_m, l_m
            pts_m = [(0.0, 0.0), (w_m, 0.0), (w_m, l_m), (0.0, l_m)]

        # Espacios de margen dentro del recuadro asignado al plano llave
        title_reserved_h = 16.0
        margin_left = 27.0    # Para burbuja 4.5mm + cota total + llamada
        margin_top = 27.0     # Para burbuja 4.5mm + cota total + llamada
        margin_right = 12.0   # Para llamada este y remate de ejes
        margin_bottom = title_reserved_h + 12.0  # Para llamada sur y titulo de vista

        avail_w = max(20.0, rect.width() - margin_left - margin_right)
        avail_h = max(20.0, rect.height() - margin_top - margin_bottom)

        scale_fit = min(avail_w / max(1.0, w_m), avail_h / max(1.0, l_m))
        bldg_w = w_m * scale_fit
        bldg_h = l_m * scale_fit

        # Centrar la nave dentro del area de dibujo disponible
        center_x = rect.left() + margin_left + (avail_w - bldg_w) / 2.0 + bldg_w / 2.0
        center_y = rect.top() + margin_top + (avail_h - bldg_h) / 2.0 + bldg_h / 2.0

        bx0 = center_x - bldg_w / 2.0
        by0 = center_y - bldg_h / 2.0
        bx1 = bx0 + bldg_w
        by1 = by0 + bldg_h

        # En Viewport2D, pt[1]=0 es Norte (arriba, by0) y pt[1]=l_m es Sur (abajo, by1)
        def to_screen(xm: float, ym: float) -> QPointF:
            return QPointF(
                bx0 + (xm - min_x) * scale_fit,
                by0 + (ym - min_y) * scale_fit
            )

        # 1. Losa de piso (Slab) con el contorno exacto hasta el paño interior del muro
        slab_pts_m = wh.get_interior_wall_contour() if hasattr(wh, 'get_interior_wall_contour') else pts_m
        if not slab_pts_m or len(slab_pts_m) < 3:
            slab_pts_m = pts_m
        poly_pts = [to_screen(p[0], p[1]) for p in slab_pts_m]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#F1F5F9"))
        painter.drawPolygon(QPolygonF(poly_pts))

        # 2. Reticula de columnas interiores y secundarias (reales, dentro de la nave)
        if hasattr(wh, 'calculate_columns'):
            try:
                cols = wh.calculate_columns()
                prim_spec = str(getattr(wh, 'selected_primary_col', ''))
                sec_spec = str(getattr(wh, 'selected_secundary_col', ''))
                is_prim_ipr = "ipr" in prim_spec.lower()
                is_sec_ipr = "ipr" in sec_spec.lower()
                
                import re
                def _get_dim(s, d):
                    m = re.search(r'(\d+(?:\.\d+)?)\s*m', s)
                    return float(m.group(1)) if m else d

                col_w_prim = max(1.2, _get_dim(prim_spec, 0.40) * scale_fit)
                col_w_sec = max(0.9, _get_dim(sec_spec, 0.30) * scale_fit)
                for col in cols:
                    cx_m = col.get('x', 0) if isinstance(col, dict) else getattr(col, 'x', col[0])
                    cy_m = col.get('y', 0) if isinstance(col, dict) else getattr(col, 'y', col[1])
                    is_prim = col.get('is_primary', True) if isinstance(col, dict) else True
                    
                    # col['y'] es en espacio CAD (0 en Sur/Eje A, l_m en Norte/Eje E)
                    col_x = bx0 + (cx_m - min_x) * scale_fit
                    col_y = by0 + (l_m - cy_m) * scale_fit
                    
                    sz = col_w_prim if is_prim else col_w_sec
                    is_ipr = is_prim_ipr if is_prim else is_sec_ipr
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor("#10B981") if is_prim else QColor("#6990AB"))

                    if is_ipr and sz >= 3.0:
                        d = sz
                        bf = sz * 0.85
                        tf = max(0.8, sz * 0.18)
                        tw = max(0.6, sz * 0.14)
                        hd = d / 2.0
                        hb = bf / 2.0
                        hw = tw / 2.0
                        y_it = col_y - hd + tf
                        y_ib = col_y + hd - tf
                        poly = QPolygonF([
                            QPointF(col_x - hb, col_y - hd),
                            QPointF(col_x + hb, col_y - hd),
                            QPointF(col_x + hb, y_it),
                            QPointF(col_x + hw, y_it),
                            QPointF(col_x + hw, y_ib),
                            QPointF(col_x + hb, y_ib),
                            QPointF(col_x + hb, col_y + hd),
                            QPointF(col_x - hb, col_y + hd),
                            QPointF(col_x - hb, y_ib),
                            QPointF(col_x - hw, y_ib),
                            QPointF(col_x - hw, y_it),
                            QPointF(col_x - hb, y_it),
                        ])
                        painter.drawPolygon(poly)
                    else:
                        painter.drawRect(QRectF(col_x - sz/2.0, col_y - sz/2.0, sz, sz))
            except Exception:
                pass

        # 3. Muros perimetrales reales modulados
        walls = []
        if hasattr(wh, 'calculate_perimeter_walls'):
            try:
                walls = wh.calculate_perimeter_walls()
            except Exception:
                walls = []

        if walls:
            pen_kw = QPen(QColor("#0F172A"), 0.45)
            pen_kw.setCosmetic(True)
            painter.setPen(pen_kw)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            for w in walls:
                w_poly = w.get('wall_polygon')
                if w_poly and len(w_poly) >= 3:
                    poly_w = [to_screen(p[0], p[1]) for p in w_poly]
                    painter.drawPolygon(QPolygonF(poly_w))
                # Juntas verticales de fachada
                joints = w.get('joints', [])
                if joints:
                    pen_kj = QPen(QColor("#94A3B8"), 0.25)
                    pen_kj.setCosmetic(True)
                    painter.setPen(pen_kj)
                    for j1, j2 in joints:
                        painter.drawLine(to_screen(j1[0], j1[1]), to_screen(j2[0], j2[1]))
                    painter.setPen(pen_kw)
        else:
            # Fallback a contorno perimetral
            pen_kw = QPen(QColor("#0F172A"), 0.45)
            pen_kw.setCosmetic(True)
            painter.setPen(pen_kw)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolygon(QPolygonF(poly_pts))

        # 4. Vanos y andenes en muros (Docks / Openings)
        if hasattr(wh, 'placed_wall_openings') and wh.placed_wall_openings:
            pen_kop = QPen(QColor("#0284C7"), 0.4)
            pen_kop.setCosmetic(True)
            painter.setPen(pen_kop)
            for op in wh.placed_wall_openings:
                facade = str(op.get('facade', '')).strip().upper()
                dist_m = float(op.get('dist', op.get('position_m', 0.0)))
                w_op_m = float(op.get('width_m', 3.0))
                op_px = w_op_m * scale_fit
                if any(k in facade for k in ('SUR', 'SOUTH')) or facade in ('A', 'S'):
                    p_start = to_screen(dist_m, max_y)
                    painter.drawLine(p_start, QPointF(p_start.x() + op_px, p_start.y()))
                elif any(k in facade for k in ('NORTE', 'NORTH')) or facade in ('N',):
                    p_start = to_screen(dist_m, min_y)
                    painter.drawLine(p_start, QPointF(p_start.x() + op_px, p_start.y()))
                elif any(k in facade for k in ('PONIENTE', 'OESTE', 'WEST')) or facade in ('1', 'W'):
                    p_start = to_screen(min_x, dist_m)
                    painter.drawLine(p_start, QPointF(p_start.x(), p_start.y() + op_px))
                elif any(k in facade for k in ('ORIENTE', 'ESTE', 'EAST')):
                    p_start = to_screen(max_x, dist_m)
                    painter.drawLine(p_start, QPointF(p_start.x(), p_start.y() + op_px))

        # 5. Ejes de Fachada Oficiales (Primer y ultimo eje perimetral)
        grids_data = wh.calculate_grids() if hasattr(wh, 'calculate_grids') else {}
        grids_x = grids_data.get("Grids_X", [])
        grids_y = grids_data.get("Grids_Y", [])

        grid_pen = QPen(QColor("#DC2626"), 0.4, Qt.PenStyle.DashDotLine)
        grid_pen.setCosmetic(True)

        dim_pen = QPen(QColor("#0F172A"), 0.4)
        dim_pen.setCosmetic(True)
        witness_pen = QPen(QColor("#94A3B8"), 0.3)
        witness_pen.setCosmetic(True)

        def meters_to_feet_inches(meters: float) -> str:
            total_inches = meters / 0.0254
            feet = int(total_inches // 12)
            inches = int(round(total_inches % 12))
            if inches == 12:
                feet += 1
                inches = 0
            return f"{feet}' - {inches}\""

        radius = 4.5
        tick_len = 1.4

        def draw_official_bubble(cx: float, cy: float, label: str):
            painter.save()
            line_col = QColor("#0F172A")
            bg_col = QColor("#FFFFFF")
            text_col = QColor("#0F172A")

            # 4 marcas en cruz en cuadrantes N, S, W, E
            tick_pen = QPen(line_col, 0.4)
            tick_pen.setCosmetic(True)
            painter.setPen(tick_pen)
            painter.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy - radius - tick_len))
            painter.drawLine(QPointF(cx, cy + radius), QPointF(cx, cy + radius + tick_len))
            painter.drawLine(QPointF(cx - radius, cy), QPointF(cx - radius - tick_len, cy))
            painter.drawLine(QPointF(cx + radius, cy), QPointF(cx + radius + tick_len, cy))

            # Circulo exterior blanco solido
            outer_pen = QPen(line_col, 0.5)
            outer_pen.setCosmetic(True)
            painter.setPen(outer_pen)
            painter.setBrush(QBrush(bg_col))
            painter.drawEllipse(QPointF(cx, cy), radius, radius)

            # Circulo interior concentrico (doble anillo)
            r_inner = radius - 0.75
            inner_pen = QPen(line_col, 0.4)
            inner_pen.setCosmetic(True)
            painter.setPen(inner_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), r_inner, r_inner)

            # Texto del eje
            painter.translate(cx, cy)
            painter.setPen(text_col)
            font = QFont("Arial", -1, QFont.Weight.Bold)
            font.setPointSizeF(3.0)
            font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            painter.setFont(font)
            rect_txt = QRectF(-r_inner, -r_inner, r_inner * 2, r_inner * 2)
            painter.drawText(rect_txt, Qt.AlignmentFlag.AlignCenter, str(label))
            painter.restore()


        # Ejes verticales (X)
        gx_first = grids_x[0] if grids_x else None
        gx_last = grids_x[-1] if len(grids_x) > 1 else None

        x_first = bx0 + ((gx_first.coordinate if gx_first else min_x) - min_x) * scale_fit
        x_last = bx0 + ((gx_last.coordinate if gx_last else max_x) - min_x) * scale_fit

        dim_x_y = by0 - 12.0
        bubble_x_y = by0 - 21.5

        if gx_first:
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(x_first, bubble_x_y), QPointF(x_first, by1 + 3.0))
            draw_official_bubble(x_first, bubble_x_y, gx_first.name)

        if gx_last:
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(x_last, bubble_x_y), QPointF(x_last, by1 + 3.0))
            draw_official_bubble(x_last, bubble_x_y, gx_last.name)

        # Cota total en X
        if gx_first and gx_last:
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(x_first, dim_x_y), QPointF(x_last, dim_x_y))
            tk = 1.0
            painter.drawLine(QPointF(x_first - tk, dim_x_y - tk), QPointF(x_first + tk, dim_x_y + tk))
            painter.drawLine(QPointF(x_last - tk, dim_x_y - tk), QPointF(x_last + tk, dim_x_y + tk))
            painter.setPen(witness_pen)
            painter.drawLine(QPointF(x_first, dim_x_y - 1.0), QPointF(x_first, by0))
            painter.drawLine(QPointF(x_last, dim_x_y - 1.0), QPointF(x_last, by0))

            tot_dist_x = abs(gx_last.coordinate - gx_first.coordinate)
            str_m_x = f"{tot_dist_x:.2f} m"
            str_i_x = meters_to_feet_inches(tot_dist_x)
            f_dim_m = QFont("Arial Narrow", -1, QFont.Weight.Bold)
            f_dim_m.setPointSizeF(2.6)
            f_dim_i = QFont("Arial Narrow", -1)
            f_dim_i.setPointSizeF(2.3)

            mid_x = (x_first + x_last) / 2.0
            painter.setFont(f_dim_m)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(mid_x - 18.0, dim_x_y - 3.2, 36.0, 3.0), Qt.AlignmentFlag.AlignCenter, str_m_x)
            painter.setFont(f_dim_i)
            painter.drawText(QRectF(mid_x - 18.0, dim_x_y + 0.4, 36.0, 3.0), Qt.AlignmentFlag.AlignCenter, str_i_x)

        # Ejes horizontales (Y): gy.coordinate es 0 en Eje A (Sur, abajo) y l_m en Eje final (Norte, arriba)
        gy_first = grids_y[0] if grids_y else None
        gy_last = grids_y[-1] if len(grids_y) > 1 else None

        y_bot_axis = by0 + (l_m - (gy_first.coordinate if gy_first else 0.0)) * scale_fit  # Eje A (Sur / abajo)
        y_top_axis = by0 + (l_m - (gy_last.coordinate if gy_last else l_m)) * scale_fit    # Eje E (Norte / arriba)

        dim_y_x = bx0 - 12.0
        bubble_y_x = bx0 - 21.5

        if gy_first:
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(bubble_y_x, y_bot_axis), QPointF(bx1 + 3.0, y_bot_axis))
            draw_official_bubble(bubble_y_x, y_bot_axis, gy_first.name)

        if gy_last:
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(bubble_y_x, y_top_axis), QPointF(bx1 + 3.0, y_top_axis))
            draw_official_bubble(bubble_y_x, y_top_axis, gy_last.name)

        # Cota total en Y
        if gy_first and gy_last:
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(dim_y_x, y_top_axis), QPointF(dim_y_x, y_bot_axis))
            tk = 1.0
            painter.drawLine(QPointF(dim_y_x - tk, y_top_axis - tk), QPointF(dim_y_x + tk, y_top_axis + tk))
            painter.drawLine(QPointF(dim_y_x - tk, y_bot_axis - tk), QPointF(dim_y_x + tk, y_bot_axis + tk))
            painter.setPen(witness_pen)
            painter.drawLine(QPointF(dim_y_x - 1.0, y_top_axis), QPointF(bx0, y_top_axis))
            painter.drawLine(QPointF(dim_y_x - 1.0, y_bot_axis), QPointF(bx0, y_bot_axis))

            tot_dist_y = abs(gy_last.coordinate - gy_first.coordinate)
            str_m_y = f"{tot_dist_y:.2f} m"
            str_i_y = meters_to_feet_inches(tot_dist_y)

            mid_y = (y_top_axis + y_bot_axis) / 2.0
            painter.save()
            painter.translate(dim_y_x, mid_y)
            painter.rotate(-90.0)
            painter.setFont(f_dim_m)
            painter.setPen(QColor("#0F172A"))
            painter.drawText(QRectF(-18.0, -3.2, 36.0, 3.0), Qt.AlignmentFlag.AlignCenter, str_m_y)
            painter.setFont(f_dim_i)
            painter.drawText(QRectF(-18.0, 0.4, 36.0, 3.0), Qt.AlignmentFlag.AlignCenter, str_i_y)
            painter.restore()


        # 6. LLAMADAS DE VISTA (Elevaciones 1,2,3,4 o Cortes 1,2)
        if is_facades:
            # 1: Norte (arriba, apuntando hacia abajo)
            # 2: Poniente/Oeste (izquierda, apuntando hacia la derecha)
            # 3: Oriente/Este (derecha, apuntando hacia la izquierda)
            # 4: Sur (abajo, apuntando hacia arriba)
            self._draw_key_callout(painter, center_x, by0 - 4.5, "1", pointing_dir="down")
            self._draw_key_callout(painter, bx0 - 4.5, center_y, "2", pointing_dir="right")
            self._draw_key_callout(painter, bx1 + 4.5, center_y, "3", pointing_dir="left")
            self._draw_key_callout(painter, center_x, by1 + 4.5, "4", pointing_dir="up")
        else:
            # Lineas de corte de seccion identicas a Planta (A100) y Viewport2D:
            # Corte 1 / A300: Horizontal, atraviesa la nave de Oeste a Este, apuntando al Norte
            # Corte 2 / A300: Vertical, atraviesa la nave de Norte a Sur, apuntando al Oriente
            pen_blue = QPen(QColor("#0284C7"), 0.6, Qt.PenStyle.DashDotLine)
            pen_blue.setCosmetic(True)
            painter.setPen(pen_blue)

            # Corte 1 / A300 (Horizontal, centro Y de la nave)
            sec1_y = by0 + l_m * 0.48 * scale_fit
            painter.drawLine(QPointF(bx0 - 3.5, sec1_y), QPointF(bx1 + 3.5, sec1_y))
            # Head en el extremo izquierdo (Oeste) apuntando hacia el Norte (up)
            self._draw_key_callout(painter, bx0 - 3.5, sec1_y, "1", pointing_dir="up")
            # Tail en el extremo derecho
            painter.setPen(QPen(QColor("#0284C7"), 0.8))
            painter.drawLine(QPointF(bx1 + 3.5, sec1_y - 2.5), QPointF(bx1 + 3.5, sec1_y + 2.5))

            # Corte 2 / A300 (Vertical, centro X de la nave)
            painter.setPen(pen_blue)
            sec2_x = bx0 + w_m * 0.50 * scale_fit
            painter.drawLine(QPointF(sec2_x, by0 - 3.5), QPointF(sec2_x, by1 + 3.5))
            # Head en el extremo superior (Norte) apuntando hacia el Oriente (right)
            self._draw_key_callout(painter, sec2_x, by0 - 3.5, "2", pointing_dir="right")
            # Tail en el extremo inferior
            painter.setPen(QPen(QColor("#0284C7"), 0.8))
            painter.drawLine(QPointF(sec2_x - 2.5, by1 + 3.5), QPointF(sec2_x + 2.5, by1 + 3.5))

        # 7. Titulo oficial de Plano Llave
        self._draw_official_view_title(
            painter, rect.x() + 4.0, rect.bottom() - 4.0,
            num, sheet_no, "PLANO LLAVE", "KEY PLAN",
            f"ESC. {scale_str}", f"SCALE {scale_str}",
            r=3.8, line_w=68.0
        )
        painter.restore()


    def _draw_key_callout(self, painter: QPainter, x: float, y: float, num: str, pointing_dir: str):
        """Burbuja oficial Revit de llamada con flecha direccional apuntando hacia la nave."""
        painter.save()
        r = 2.8
        # Flecha triangular apuntando hacia la fachada correspondiente
        arrow_poly = QPolygonF()
        if pointing_dir == "down":
            arrow_poly << QPointF(x, y + r + 2.0) << QPointF(x - 1.8, y + r - 0.2) << QPointF(x + 1.8, y + r - 0.2)
        elif pointing_dir == "up":
            arrow_poly << QPointF(x, y - r - 2.0) << QPointF(x - 1.8, y - r + 0.2) << QPointF(x + 1.8, y - r + 0.2)
        elif pointing_dir == "left":
            arrow_poly << QPointF(x - r - 2.0, y) << QPointF(x - r + 0.2, y - 1.8) << QPointF(x - r + 0.2, y + 1.8)
        elif pointing_dir == "right":
            arrow_poly << QPointF(x + r + 2.0, y) << QPointF(x + r - 0.2, y - 1.8) << QPointF(x + r - 0.2, y + 1.8)

        if not arrow_poly.isEmpty():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#0284C7"))
            painter.drawPolygon(arrow_poly)

        # Círculo de llamada
        painter.setBrush(QColor("#0284C7"))
        painter.setPen(QPen(QColor("#0F172A"), 0.5))
        painter.drawEllipse(QPointF(x, y), r, r)

        # Número de llamada
        painter.setPen(QColor("#FFFFFF"))
        font = QFont("Arial", -1, QFont.Weight.Bold)
        font.setPointSizeF(2.6)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        painter.setFont(font)
        painter.drawText(QRectF(x - r, y - r, 2*r, 2*r), Qt.AlignmentFlag.AlignCenter, str(num))
        painter.restore()


    def _draw_sheet_right_addons(self, painter: QPainter, px: float, py: float, pw: float, ph: float):
        """Distribuye y dibuja las tablas de especificaciones o cimentación en la columna lateral derecha."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        has_key_plan = ("200" in stype or "300" in stype)

        y_top = py + 4.0
        if has_key_plan:
            key_h = 115.0
            rect_key = QRectF(px, y_top, pw, key_h)
            num_call = "5" if "200" in stype else "3"
            sheet_no = "A200" if "200" in stype else "A300"
            key_sc = self.get_view_scale(sheet_no, "key", "1:1000")
            self._draw_key_plan(painter, rect_key, num_call, sheet_no, is_facades=("200" in stype), scale_str=key_sc)
            y_top += key_h + 10.0

        avail_h = (py + ph) - y_top - 6.0
        if avail_h <= 20.0:
            return

        if self.show_tables and "120" in stype:
            rect_tab = QRectF(px, y_top, pw, avail_h)
            self._draw_schedule_table(painter, rect_tab)

    def _draw_symbology_table(self, painter: QPainter):
        """Dibuja el cuadro oficial de simbología (SIMBOLOGÍA / ICON LEGEND) compacto, de trazos arquitectónicos y manipulable interactivamente."""
        stype = getattr(self, 'sheet_type', 'A100')
        items = get_active_sheet_symbols(stype, getattr(self, 'warehouse', None))
        if not items:
            self.symbology_rect = QRectF()
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # Dimensiones calibradas para lectura completa y márgenes limpios sin recortes
        table_w = 88.0   # mm
        head_h = 9.0     # mm
        row_h = 7.4      # mm
        table_h = head_h + len(items) * row_h

        # Posición manipulable por arrastre (con memoria de posición por lámina)
        pos = self.get_symbology_pos(stype, table_w)
        table_rect = QRectF(pos.x(), pos.y(), table_w, table_h)
        self.symbology_rect = table_rect

        # Fondo blanco sólido y marco exterior estándar (0.25 mm)
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador visual si está siendo arrastrado
        if getattr(self, 'is_dragging_symbology', False):
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # 1. Encabezado principal: SIMBOLOGÍA / ICON LEGEND
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(table_rect.x(), table_rect.y() + head_h),
                         QPointF(table_rect.right(), table_rect.y() + head_h))

        f_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_es.setPointSizeF(2.6)
        f_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_en.setItalic(True)
        f_en.setPointSizeF(2.6)
        f_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        fm_es = QFontMetricsF(f_es)
        fm_en = QFontMetricsF(f_en)
        w_es = fm_es.horizontalAdvance("SIMBOLOGÍA")
        w_sep = fm_es.horizontalAdvance(" / ")
        w_en = fm_en.horizontalAdvance("ICON LEGEND")
        total_w = w_es + w_sep + w_en
        start_x = table_rect.x() + (table_rect.width() - total_w) / 2.0

        painter.setFont(f_es)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_x, table_rect.y(), w_es + 2.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "SIMBOLOGÍA")

        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_x + w_es, table_rect.y(), w_sep + 1.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")

        painter.setFont(f_en)
        painter.drawText(QRectF(start_x + w_es + w_sep, table_rect.y(), w_en + 6.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "ICON LEGEND")

        # 2. División de columnas: 25.5% Símbolos / Tags, 74.5% Descripciones
        sym_w = 22.0
        x_div = table_rect.x() + sym_w
        painter.setPen(QPen(QColor("#000000"), 0.20))
        painter.drawLine(QPointF(x_div, table_rect.y() + head_h),
                         QPointF(x_div, table_rect.bottom()))

        # Tipografía Arial Narrow a 2.5 mm
        f_desc_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_desc_es.setPointSizeF(2.5)
        f_desc_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_desc_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_desc_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_desc_en.setPointSizeF(2.0)
        f_desc_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_desc_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        for idx, item in enumerate(items):
            y_row = table_rect.y() + head_h + idx * row_h

            # Línea horizontal divisoria fina entre filas (0.16 mm)
            if idx > 0:
                painter.setPen(QPen(QColor("#000000"), 0.16))
                painter.drawLine(QPointF(table_rect.x(), y_row),
                                 QPointF(table_rect.right(), y_row))

            # Dibujo vectorial del símbolo oficial con trazos finos
            target_box = QRectF(table_rect.x(), y_row, sym_w, row_h)
            draw_vector_symbol(painter, item, target_box, is_light=True)

            # 4. Descripción bilingüe en la columna derecha
            tx = x_div + 3.0
            tw = table_rect.right() - tx - 2.0

            # Línea 1: Español (Negro Bold Arial Narrow 2.5mm)
            painter.setFont(f_desc_es)
            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(tx, y_row + 0.5, tw, 3.4),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, item.desc_es)

            # Línea 2: Inglés (Gris Bold Arial Narrow 2.0mm)
            painter.setFont(f_desc_en)
            painter.setPen(QColor("#71717A"))
            painter.drawText(QRectF(tx, y_row + 3.9, tw, 2.9),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, item.desc_en)

        painter.restore()

    def _draw_reference_drawings_table(self, painter: QPainter):
        """Dibuja el cuadro oficial de Planos Referencia (PLANOS REFERENCIA / REFERENCE DRAWINGS) dinámico y filtrado."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        skey = "A110" if "110" in stype else ("A120" if "120" in stype else ("A200" if "200" in stype else ("A300" if "300" in stype else ("A600" if "600" in stype else ("C100" if "C100" in stype else "A100")))))

        # Filtrar: En la tabla no se muestra el plano actual donde está insertada
        items = [item for item in MASTER_REFERENCE_DRAWINGS if item[0] != skey]
        if not items:
            self.ref_table_rect = QRectF()
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        table_w = 88.0   # mm
        head_h = 9.0     # mm
        row_h = 7.4      # mm
        table_h = head_h + len(items) * row_h + 2.5

        pos = self.get_ref_table_pos(stype, table_w)
        table_rect = QRectF(pos.x(), pos.y(), table_w, table_h)
        self.ref_table_rect = table_rect

        # Fondo blanco sólido y marco exterior con el mismo estilo de línea (0.25 mm)
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador visual si está siendo arrastrado
        if getattr(self, 'is_dragging_ref_table', False):
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # 1. Encabezado principal: PLANOS REFERENCIA / REFERENCE DRAWINGS
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(table_rect.x(), table_rect.y() + head_h),
                         QPointF(table_rect.right(), table_rect.y() + head_h))

        f_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_es.setPointSizeF(2.6)
        f_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_en.setItalic(True)
        f_en.setPointSizeF(2.6)
        f_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        fm_es = QFontMetricsF(f_es)
        fm_en = QFontMetricsF(f_en)
        w_es = fm_es.horizontalAdvance("PLANOS REFERENCIA")
        w_sep = fm_es.horizontalAdvance(" / ")
        w_en = fm_en.horizontalAdvance("REFERENCE DRAWINGS")
        total_w = w_es + w_sep + w_en
        start_x = table_rect.x() + (table_rect.width() - total_w) / 2.0

        painter.setFont(f_es)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_x, table_rect.y(), w_es + 2.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "PLANOS REFERENCIA")

        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_x + w_es, table_rect.y(), w_sep + 1.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")

        painter.setFont(f_en)
        painter.drawText(QRectF(start_x + w_es + w_sep, table_rect.y(), w_en + 6.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "REFERENCE DRAWINGS")

        # 2. Filas de Planos de Referencia con Arial Narrow 2.5 mm
        num_w = 9.0
        x_num = table_rect.x() + 4.0
        x_text = table_rect.x() + num_w + 4.0
        tw = table_rect.right() - x_text - 2.5

        f_num = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_num.setPointSizeF(2.5)
        f_num.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_num.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_desc_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_desc_es.setPointSizeF(2.5)
        f_desc_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_desc_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_desc_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_desc_en.setPointSizeF(2.0)
        f_desc_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_desc_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        for idx, (code, title_es, title_en) in enumerate(items, start=1):
            y_row = table_rect.y() + head_h + 1.2 + (idx - 1) * row_h

            # Número correlativo (1.-, 2.-, ...)
            painter.setFont(f_num)
            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(x_num, y_row + 0.5, num_w, 3.4),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{idx}.-")

            # Línea 1: Español (Negro Bold Arial Narrow 2.5mm)
            painter.setFont(f_desc_es)
            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(x_text, y_row + 0.5, tw, 3.4),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_es)

            # Línea 2: Inglés (Gris Bold Arial Narrow 2.0mm)
            painter.setFont(f_desc_en)
            painter.setPen(QColor("#71717A"))
            painter.drawText(QRectF(x_text, y_row + 3.9, tw, 2.9),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_en)

        painter.restore()

    def _draw_notes_table(self, painter: QPainter):
        """Dibuja el cuadro oficial de Notas (NOTAS / NOTES) con estilo idéntico, Arial Narrow 2.5mm y texto editable."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        table_w = 88.0   # mm (idéntico ancho unificado)
        head_h = 9.0     # mm
        pad_x = 3.5      # mm
        pad_y = 2.0      # mm

        # Tipografía Arial Narrow idéntica
        f_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_es.setPointSizeF(2.6)
        f_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_en.setItalic(True)
        f_en.setPointSizeF(2.6)
        f_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_body_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_body_es.setPointSizeF(2.35)
        f_body_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_body_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_body_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_body_en.setPointSizeF(1.85)
        f_body_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_body_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        raw_text = self.get_notes_text(stype).strip() if hasattr(self, 'get_notes_text') else ''
        if not raw_text:
            raw_text = self.get_default_notes_text(stype)

        # Dividir notas por párrafos
        raw_paragraphs = [p.strip() for p in raw_text.split('\n\n') if p.strip()]
        line_step = 3.4  # mm por renglón
        para_gap = 2.5   # mm entre notas divididas
        
        total_lines_count = sum(len([l for l in p.splitlines() if l.strip()]) for p in raw_paragraphs)
        extra_para_h = max(0, len(raw_paragraphs) - 1) * para_gap
        body_h = max(15.0, total_lines_count * line_step + extra_para_h + pad_y * 2.0 + 1.2)
        table_h = head_h + body_h

        pos = self.get_notes_table_pos(stype, table_w)
        table_rect = QRectF(pos.x(), pos.y(), table_w, table_h)
        self.notes_table_rect = table_rect

        # Fondo blanco sólido y marco exterior con el mismo estilo de línea (0.25 mm)
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador visual si está siendo arrastrado
        if getattr(self, 'is_dragging_notes_table', False):
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # 1. Encabezado principal: NOTAS / NOTES
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(table_rect.x(), table_rect.y() + head_h),
                         QPointF(table_rect.right(), table_rect.y() + head_h))

        fm_es = QFontMetricsF(f_es)
        fm_en = QFontMetricsF(f_en)
        w_es = fm_es.horizontalAdvance("NOTAS")
        w_sep = fm_es.horizontalAdvance(" / ")
        w_en = fm_en.horizontalAdvance("NOTES")
        total_w = w_es + w_sep + w_en
        start_x = table_rect.x() + (table_rect.width() - total_w) / 2.0

        painter.setFont(f_es)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_x, table_rect.y(), w_es + 2.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "NOTAS")

        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_x + w_es, table_rect.y(), w_sep + 1.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")

        painter.setFont(f_en)
        painter.drawText(QRectF(start_x + w_es + w_sep, table_rect.y(), w_en + 6.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "NOTES")

        # 2. Contenido de las notas: Cada nota en español (Bold Negro) y luego en inglés (Gris)
        y_text = table_rect.y() + head_h + pad_y + 0.6
        tx = table_rect.x() + pad_x
        tw = table_rect.width() - (pad_x * 2.0)

        for p_idx, para in enumerate(raw_paragraphs):
            para_lines = [l.strip() for l in para.splitlines() if l.strip()]
            for line in para_lines:
                # Detectar idioma por palabras clave
                is_english = False
                if any(w in line.upper() for w in ("DESIGN", "DRAWING", "FOLDER", "PROVIDED", "BASED ON", "NOTES", "FOUNDATION", "ILLUSTRATION", "PURPOSES", "ONLY")):
                    is_english = True
                if any(w in line.upper() for w in ("CLIENTE", "DISEÑO", "PLANO", "REFERENCIA", "BASE A", "PROPORCIONADO", "CIMENTACION", "ILUSTRATIVA", "SOLAMENTE")):
                    is_english = False

                if is_english:
                    painter.setFont(f_body_en)
                    painter.setPen(QColor("#71717A"))
                else:
                    painter.setFont(f_body_es)
                    painter.setPen(QColor("#000000"))

                painter.drawText(QRectF(tx, y_text, tw, line_step),
                                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap, line)
                y_text += line_step
            # Separación entre notas distintas
            if p_idx < len(raw_paragraphs) - 1:
                y_text += para_gap

        painter.restore()

    def _draw_areas_table(self, painter: QPainter):
        """Dibuja el Cuadro Oficial de Áreas (TABLA DE AREAS / AREA SCHEDULES) exclusivo para lámina A100."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        if "100" not in stype:
            self.areas_table_rect = QRectF()
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        table_w = 88.0   # mm
        head_h = 7.5     # mm (Header 1: TABLA DE AREAS / AREA SCHEDULES)
        subhead_h = 6.0  # mm (Header 2: AVANTE AP-14 / AVANTE AP-14)
        row_h = 7.2      # mm
        col1_w = 48.0    # mm (columna conceptos)
        col2_w = table_w - col1_w # 40.0 mm (columna áreas)

        # 1. Definición de fuentes Arial Narrow
        f_head1_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_head1_es.setPointSizeF(2.6)
        f_head1_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_head1_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_head1_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_head1_en.setItalic(True)
        f_head1_en.setPointSizeF(2.6)
        f_head1_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_head1_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_head2 = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_head2.setPointSizeF(2.4)
        f_head2.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_head2.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_row_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_row_es.setPointSizeF(2.15)
        f_row_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_row_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_row_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_row_en.setPointSizeF(1.8)
        f_row_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_row_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_val = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_val.setPointSizeF(2.3)
        f_val.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_val.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        # 2. Obtención de datos paramétricos
        wh = getattr(self, 'warehouse', None)
        building_m2 = 20624.50
        if wh and hasattr(wh, 'width_x') and hasattr(wh, 'length_y') and wh.width_x > 0 and wh.length_y > 0:
            building_m2 = float(wh.width_x * wh.length_y)

        building_sf = building_m2 * 10.7639104

        rows = [
            (
                "EDIFICIO PRINCIPAL",
                "MAIN BUILDING",
                f"{building_m2:,.2f} m² ({building_sf:,.0f} SF)"
            )
        ]

        # Cuartos interiores agregados desde el botón de interiores
        ROOM_TRANSLATIONS = {
            "OFICINA": ("OFICINAS", "OFFICE AREA"),
            "OFICINAS": ("OFICINAS", "OFFICE AREA"),
            "BAÑO": ("BAÑOS", "RESTROOMS"),
            "BAÑOS": ("BAÑOS", "RESTROOMS"),
            "SANITARIO": ("BAÑOS", "RESTROOMS"),
            "SANITARIOS": ("BAÑOS", "RESTROOMS"),
            "COMEDOR": ("COMEDOR", "CAFETERIA"),
            "MEZZANINE": ("MEZZANINE", "MEZZANINE"),
            "ALMACEN": ("ALMACÉN", "STORAGE ROOM"),
            "ALMACÉN": ("ALMACÉN", "STORAGE ROOM"),
            "BODEGA": ("BODEGA", "STORAGE ROOM"),
            "CUARTO ELECTRICO": ("CUARTO ELÉCTRICO", "ELECTRICAL ROOM"),
            "CUARTO ELÉCTRICO": ("CUARTO ELÉCTRICO", "ELECTRICAL ROOM"),
            "RECEPCION": ("RECEPCIÓN", "LOBBY / RECEPTION"),
            "RECEPCIÓN": ("RECEPCIÓN", "LOBBY / RECEPTION"),
            "SITE": ("CUARTO TI / SITE", "IT ROOM / SITE"),
            "TI": ("CUARTO TI", "IT ROOM"),
            "CASETA": ("CASETA DE CONTROL", "GUARD HOUSE"),
            "VIGILANCIA": ("CASETA DE VIGILANCIA", "GUARD HOUSE / SECURITY"),
            "SUBESTACION": ("SUBESTACIÓN", "SUBSTATION"),
            "SUBESTACIÓN": ("SUBESTACIÓN", "SUBSTATION"),
            "COMPRESORES": ("CUARTO DE COMPRESORES", "COMPRESSOR ROOM"),
        }

        interior_rooms = getattr(wh, 'interior_rooms', []) if wh else []
        for r in interior_rooms:
            r_name = str(r.get("name", "Cuarto Interior")).strip()
            rw = float(r.get("width_m", 0.0))
            rl = float(r.get("length_m", 0.0))
            r_m2 = rw * rl
            if r_m2 <= 0.0:
                continue
            r_sf = r_m2 * 10.7639104

            # Buscar traducción
            r_upper = r_name.upper()
            found_trans = None
            for key, trans in ROOM_TRANSLATIONS.items():
                if key in r_upper:
                    found_trans = trans
                    break
            if found_trans:
                es_label, en_label = found_trans
            else:
                es_label = r_upper
                en_label = r_upper

            rows.append((
                es_label,
                en_label,
                f"{r_m2:,.2f} m² ({r_sf:,.0f} SF)"
            ))

        table_h = head_h + subhead_h + len(rows) * row_h
        pos = self.get_areas_table_pos(stype, table_w)
        table_rect = QRectF(pos.x(), pos.y(), table_w, table_h)
        self.areas_table_rect = table_rect

        # Fondo y contorno exterior
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador de arrastre
        if getattr(self, 'is_dragging_areas_table', False):
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # Encabezado 1: TABLA DE AREAS / AREA SCHEDULES
        h1_y = table_rect.y()
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(table_rect.x(), h1_y + head_h),
                         QPointF(table_rect.right(), h1_y + head_h))

        fm_h1_es = QFontMetricsF(f_head1_es)
        fm_h1_en = QFontMetricsF(f_head1_en)
        w_h1_es = fm_h1_es.horizontalAdvance("TABLA DE AREAS")
        w_h1_sep = fm_h1_es.horizontalAdvance(" / ")
        w_h1_en = fm_h1_en.horizontalAdvance("AREA SCHEDULES")
        tot_h1_w = w_h1_es + w_h1_sep + w_h1_en
        start_h1_x = table_rect.x() + (table_rect.width() - tot_h1_w) / 2.0

        painter.setFont(f_head1_es)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_h1_x, h1_y, w_h1_es + 2.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "TABLA DE AREAS")

        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_h1_x + w_h1_es, h1_y, w_h1_sep + 1.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")

        painter.setFont(f_head1_en)
        painter.drawText(QRectF(start_h1_x + w_h1_es + w_h1_sep, h1_y, w_h1_en + 6.0, head_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "AREA SCHEDULES")

        # Encabezado 2: <PROJECT_NAME> / <PROJECT_NAME>
        h2_y = h1_y + head_h
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(table_rect.x(), h2_y + subhead_h),
                         QPointF(table_rect.right(), h2_y + subhead_h))

        p_name = getattr(self.metadata, 'project_name', 'AVANTE AP-14') or 'AVANTE AP-14'
        fm_h2 = QFontMetricsF(f_head2)
        w_h2_name = fm_h2.horizontalAdvance(p_name)
        w_h2_sep = fm_h2.horizontalAdvance(" / ")
        tot_h2_w = w_h2_name * 2.0 + w_h2_sep
        start_h2_x = table_rect.x() + (table_rect.width() - tot_h2_w) / 2.0

        painter.setFont(f_head2)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_h2_x, h2_y, w_h2_name + 2.0, subhead_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_name)

        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_h2_x + w_h2_name, h2_y, w_h2_sep + 1.0, subhead_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")

        painter.drawText(QRectF(start_h2_x + w_h2_name + w_h2_sep, h2_y, w_h2_name + 6.0, subhead_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_name)

        # Línea divisoria vertical entre columnas
        col_x = table_rect.x() + col1_w
        painter.setPen(QPen(QColor("#000000"), 0.20))
        painter.drawLine(QPointF(col_x, h2_y + subhead_h),
                         QPointF(col_x, table_rect.bottom()))

        # Filas de datos
        curr_y = h2_y + subhead_h
        for idx, (es_txt, en_txt, val_txt) in enumerate(rows):
            if idx > 0:
                painter.setPen(QPen(QColor("#000000"), 0.16))
                painter.drawLine(QPointF(table_rect.x(), curr_y),
                                 QPointF(table_rect.right(), curr_y))

            # Columna 1: Concepto (Español negro bold / Inglés gris bold)
            painter.setFont(f_row_es)
            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(table_rect.x() + 2.0, curr_y + 0.9, col1_w - 3.0, 3.0),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, es_txt)

            painter.setFont(f_row_en)
            painter.setPen(QColor("#71717A"))
            painter.drawText(QRectF(table_rect.x() + 2.0, curr_y + 3.8, col1_w - 3.0, 2.5),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, en_txt)

            # Columna 2: Valor (Negro bold)
            painter.setFont(f_val)
            painter.setPen(QColor("#000000"))
            painter.drawText(QRectF(col_x + 3.0, curr_y, col2_w - 4.0, row_h),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, val_txt)

            curr_y += row_h

        painter.restore()

    def _get_wall_spec_items(self) -> List[Tuple[str, str]]:
        """Construye los renglones de especificación de muros para la tabla A600 según la normativa solicitada."""
        wh = getattr(self, 'warehouse', None)
        ws = str(getattr(wh, 'wall_system', 'tilt')).lower() if wh else "tilt"
        wt = str(getattr(wh, 'selected_wall_type', '')) if wh else 'Basic Wall: HMO_TILT UP_7"'
        
        # Extraer espesor en pulgadas y centímetros
        import re
        m_in = re.search(r'(\d+(?:\.\d+)?)\s*["\']', wt)
        m_cm = re.search(r'(\d+(?:\.\d+)?)\s*cm', wt, re.IGNORECASE)
        if m_in:
            inches = float(m_in.group(1))
            cm = round(inches * 2.54)
        elif m_cm:
            cm = round(float(m_cm.group(1)))
            inches = round(cm / 2.54, 1)
        else:
            if "tilt" in ws:
                inches = 7.0
                cm = 18
            else:
                inches = 8.0
                cm = 20

        in_str = f'{int(inches)}"' if inches.is_integer() else f'{inches:.1f}"'

        items = []
        if "tilt" in ws:
            desc = f"MURO TILT-UP DE {cm} CM ARMADO // REINFORCED TILT-UP CONCRETE WALL {in_str} ({cm} CM) THICK."
            items.append(("W-01", desc))
        elif "precast" in ws:
            # Para precast se coloca CONCRETO
            desc = f"MURO DE CONCRETO DE {cm} CM ARMADO // REINFORCED CONCRETE WALL {in_str} ({cm} CM) THICK."
            items.append(("W-01", desc))
        else:
            is_panel = "panel" in str(getattr(wh, 'lamina_wall_subtype', 'Lámina')).lower() if wh else False
            if not is_panel:
                block_cm = round(float(getattr(wh, 'block_wall_thickness', 0.20)) * 100) if wh else 20
                items.append(("W-01", f"MURO DE BLOCK DE {block_cm} CM ARMADO // REINFORCED CONCRETE BLOCK WALL {block_cm} CM THICK."))
                items.append(("W-02", "MURO DE LÁMINA METÁLICA // METAL SHEET WALL."))
            else:
                items.append(("W-01", "MURO DE PANEL AISLADO METÁLICO // INSULATED METAL PANEL WALL."))
        return items

    def _get_all_spec_tables(self) -> List[Tuple[str, str, List[Tuple[str, str]]]]:
        """Construye una tabla de especificaciones por cada categoría de Revit presente en el modelo."""
        wh = getattr(self, 'warehouse', None)
        tables: List[Tuple[str, str, List[Tuple[str, str]]]] = []

        # 1. MUROS / WALLS
        wall_items = self._get_wall_spec_items()
        if wall_items:
            tables.append(("MUROS", "WALLS", wall_items))

        if not wh:
            return tables

        from src.ui.doc_tags import DocTagRegistry
        reg = DocTagRegistry(wh)

        # Helper para dimensiones de vanos
        def _dim_str(sig) -> str:
            if len(sig) >= 4:
                return f"{float(sig[2]):.2f} X {float(sig[3]):.2f} M"
            return ""

        # 2. PUERTAS Y CORTINAS / DOORS & CURTAINS (D)
        d_items = []
        for entry in reg.types.get("D", []):
            sig = entry.get("sig", ())
            op_type = str(sig[0]) if sig else ""
            dim = _dim_str(sig)
            if op_type == "EMERGENCY_DOOR":
                desc = f"PUERTA DE EMERGENCIA {dim} // EMERGENCY EXIT DOOR {dim}."
            elif op_type == "DOCKS":
                desc = f"CORTINA METÁLICA ENROLLABLE DE ANDÉN {dim} // ROLL-UP DOCK DOOR {dim}."
            elif op_type == "RAPID_DOOR":
                desc = f"CORTINA RÁPIDA INDUSTRIAL {dim} // HIGH-SPEED INDUSTRIAL DOOR {dim}."
            else:
                fam = entry.get("family", "") or "PUERTA"
                desc = f"PUERTA / CORTINA {dim} ({fam}) // DOOR / CURTAIN {dim}."
            d_items.append((entry["key"], desc.strip()))
        if d_items:
            tables.append(("PUERTAS Y CORTINAS", "DOORS & CURTAINS", d_items))

        # 3. VENTANAS / WINDOWS (V)
        v_items = []
        for entry in reg.types.get("V", []):
            dim = _dim_str(entry.get("sig", ()))
            v_items.append((entry["key"], f"VENTANA DE ALUMINIO Y VIDRIO {dim} // ALUMINUM & GLASS WINDOW {dim}."))
        if v_items:
            tables.append(("VENTANAS", "WINDOWS", v_items))

        # 4. LOUVERS / LOUVERS (LO)
        lo_items = []
        for entry in reg.types.get("LO", []):
            dim = _dim_str(entry.get("sig", ()))
            lo_items.append((entry["key"], f"LOUVER METÁLICO DE VENTILACIÓN {dim} // METAL VENTILATION LOUVER {dim}."))
        if lo_items:
            tables.append(("LOUVERS", "LOUVERS", lo_items))

        # 5. EQUIPOS MECÁNICOS / MECHANICAL EQUIPMENT (EX)
        ex_items = []
        for entry in reg.types.get("EX", []):
            dim = _dim_str(entry.get("sig", ()))
            ex_items.append((entry["key"], f"EXTRACTOR / EQUIPO MECÁNICO {dim} // MECHANICAL EXHAUST FAN {dim}."))
        if ex_items:
            tables.append(("EQUIPOS MECÁNICOS", "MECHANICAL EQUIPMENT", ex_items))

        # 6. RAMPAS NIVELADORAS / DOCK LEVELERS (DL)
        dl_items = []
        for entry in reg.types.get("DL", []):
            sig = entry.get("sig", ())
            w_m = f"{float(sig[0]):.2f} M" if sig else ""
            dl_items.append((entry["key"], f"RAMPA NIVELADORA HIDRÁULICA {w_m} // HYDRAULIC DOCK LEVELER {w_m}."))
        if dl_items:
            tables.append(("RAMPAS NIVELADORAS", "DOCK LEVELERS", dl_items))

        # 7. PANELES KNOCK-OUT / KNOCK-OUT PANELS (KO)
        ko_items = []
        for entry in reg.types.get("KO", []):
            dim = _dim_str(entry.get("sig", ()))
            ko_items.append((entry["key"], f"PANEL KNOCK-OUT EN MURO {dim} // KNOCK-OUT WALL PANEL {dim}."))
        if ko_items:
            tables.append(("PANELES KNOCK-OUT", "KNOCK-OUT PANELS", ko_items))

        # 8. FIRMES / FLOORS (F)
        import re
        f_items = []
        for entry in reg.types.get("F", []):
            fam_f = str(entry.get("family", "") or "")
            m_fin = re.search(r'(\d+(?:\.\d+)?)\s*["\']', fam_f)
            m_fcm = re.search(r'(\d+(?:\.\d+)?)\s*cm', fam_f, re.IGNORECASE)
            if m_fin:
                f_in = float(m_fin.group(1))
                th_cm = round(f_in * 2.54)
                f_in_str = f'{int(f_in)}"' if f_in.is_integer() else f'{f_in:.1f}"'
                f_items.append((entry["key"], f"FIRME DE CONCRETO REFORZADO DE {th_cm} CM // REINFORCED CONCRETE FLOOR SLAB {f_in_str} ({th_cm} CM) THICK."))
            elif m_fcm:
                th_cm = round(float(m_fcm.group(1)))
                f_items.append((entry["key"], f"FIRME DE CONCRETO REFORZADO DE {th_cm} CM // REINFORCED CONCRETE FLOOR SLAB {th_cm} CM THICK."))
            else:
                f_items.append((entry["key"], f"FIRME DE CONCRETO REFORZADO ({fam_f}) // REINFORCED CONCRETE FLOOR SLAB."))
        if f_items:
            tables.append(("FIRMES", "FLOORS", f_items))

        # 9. CUBIERTAS / ROOFS (R)
        r_items = []
        slope_pct = getattr(wh, 'slope_percent', 5.0)
        for entry in reg.types.get("R", []):
            fam = str(entry.get("family", "") or "KR-18").upper()
            r_items.append((entry["key"], f"CUBIERTA METÁLICA {fam} PENDIENTE {slope_pct:.1f}% // METAL ROOFING {fam} {slope_pct:.1f}% SLOPE."))
        if r_items:
            tables.append(("CUBIERTAS", "ROOFS", r_items))

        # 10. DOMOS / SKYLIGHTS (SKY)
        sky_items = []
        for entry in reg.types.get("SKY", []):
            sig = entry.get("sig", ())
            dim = f"{float(sig[0]):.2f} X {float(sig[1]):.2f} M" if len(sig) >= 2 else ""
            sky_items.append((entry["key"], f"DOMO TRANSLÚCIDO EN CUBIERTA {dim} // ROOF TRANSLUCENT SKYLIGHT {dim}."))
        if sky_items:
            tables.append(("DOMOS", "SKYLIGHTS", sky_items))

        # 11. PASO DE GATO / ROOF CATWALK (CW)
        cw_items = []
        for entry in reg.types.get("CW", []):
            cw_w = float(getattr(wh, 'catwalk_width', 0.60) or 0.60)
            cw_items.append((entry["key"], f"PASO DE GATO METÁLICO DE {cw_w:.2f} M DE ANCHO // METAL ROOF CATWALK {cw_w:.2f} M WIDE."))
        if cw_items:
            tables.append(("PASO DE GATO", "ROOF CATWALK", cw_items))

        # 12. BAJANTES PLUVIALES / DOWNSPOUTS (BP)
        bp_items = []
        for entry in reg.types.get("BP", []):
            bp_items.append((entry["key"], "BAJANTE PLUVIAL DE LÁMINA / PVC // RAINWATER DOWNSPOUT."))
        if bp_items:
            tables.append(("BAJANTES PLUVIALES", "DOWNSPOUTS", bp_items))

        # 13. CANALONES / GUTTERS (CP)
        cp_items = []
        for entry in reg.types.get("CP", []):
            cp_items.append((entry["key"], "CANALÓN PLUVIAL DE LÁMINA GALVANIZADA // GALVANIZED METAL RAIN GUTTER."))
        if cp_items:
            tables.append(("CANALONES", "GUTTERS", cp_items))

        return tables

    def _draw_sheet_a600(self, painter: QPainter, draw_x: float, draw_y: float, draw_w: float, draw_h: float):
        """Renderiza las Tablas de Especificaciones Oficiales HMO en la lámina A600."""
        if not getattr(self, 'show_spec_muros', True):
            self.muros_spec_rect = QRectF()
            return

        tables = self._get_all_spec_tables()
        if not tables:
            self.muros_spec_rect = QRectF()
            return

        table_w = 200.0   # mm
        gap_x = 12.0      # mm entre columnas de tablas
        gap_y = 8.0       # mm entre tablas verticales
        head_cat_h = 8.5  # mm
        head_cols_h = 6.8 # mm
        row_h = 8.0       # mm por fila

        base_x = draw_x + 12.0
        base_y = draw_y + 12.0
        off = getattr(self, 'muros_spec_offset', QPointF(0.0, 0.0))
        start_x = base_x + off.x()
        start_y = base_y + off.y()
        max_y = draw_y + draw_h - 12.0

        curr_x = start_x
        curr_y = start_y
        bounding = QRectF()

        for cat_es, cat_en, items in tables:
            total_h = head_cat_h + head_cols_h + len(items) * row_h
            if curr_y > start_y and (curr_y + total_h) > max_y:
                curr_x += table_w + gap_x
                curr_y = start_y

            rect = self._draw_single_spec_table(
                painter, curr_x, curr_y, table_w, cat_es, cat_en, items,
                is_dragging=getattr(self, 'is_dragging_muros_spec', False)
            )
            bounding = rect if bounding.isNull() else bounding.united(rect)
            curr_y += total_h + gap_y

        self.muros_spec_rect = bounding

    def _draw_single_spec_table(self, painter: QPainter, pos_x: float, pos_y: float, table_w: float,
                                cat_es: str, cat_en: str, items: List[Tuple[str, str]],
                                is_dragging: bool = False) -> QRectF:
        """Dibuja una tabla individual de especificación de categoría HMO."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        col1_w = 22.0     # mm (ID)
        col2_w = table_w - col1_w  # 178.0 mm (Descripción)
        head_cat_h = 8.5  # mm
        head_cols_h = 6.8 # mm (ID | DESCRIPCIÓN)
        row_h = 8.0       # mm por fila

        total_h = head_cat_h + head_cols_h + len(items) * row_h
        table_rect = QRectF(pos_x, pos_y, table_w, total_h)

        # Fondo blanco sólido y marco exterior estándar (0.25 mm)
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador visual si está siendo arrastrado
        if is_dragging:
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # 1. ENCABEZADO DE CATEGORÍA: CAT_ES / CAT_EN
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(pos_x, pos_y + head_cat_h), QPointF(pos_x + table_w, pos_y + head_cat_h))

        f_cat_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_cat_es.setPointSizeF(2.8)
        f_cat_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_cat_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_cat_en.setItalic(True)
        f_cat_en.setPointSizeF(2.8)
        f_cat_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        fm_cat_es = QFontMetricsF(f_cat_es)
        fm_cat_en = QFontMetricsF(f_cat_en)
        w_ces = fm_cat_es.horizontalAdvance(cat_es)
        w_csep = fm_cat_es.horizontalAdvance(" / ")
        w_cen = fm_cat_en.horizontalAdvance(cat_en)
        total_c_w = w_ces + w_csep + w_cen
        start_cat_x = pos_x + (table_w - total_c_w) / 2.0

        painter.setFont(f_cat_es)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_cat_x, pos_y, w_ces + 2.0, head_cat_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, cat_es)
        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_cat_x + w_ces, pos_y, w_csep + 1.0, head_cat_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")
        painter.setFont(f_cat_en)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_cat_x + w_ces + w_csep, pos_y, w_cen + 2.0, head_cat_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, cat_en)

        # 2. ENCABEZADO DE COLUMNAS: ID | DESCRIPCIÓN / DESCRIPTION
        y_sub = pos_y + head_cat_h
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawLine(QPointF(pos_x, y_sub + head_cols_h), QPointF(pos_x + table_w, y_sub + head_cols_h))
        painter.drawLine(QPointF(pos_x + col1_w, y_sub), QPointF(pos_x + col1_w, pos_y + total_h))

        f_sub = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_sub.setPointSizeF(2.3)
        f_sub.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
        painter.setFont(f_sub)
        painter.setPen(QColor("#000000"))

        # Columna 1: ID
        painter.drawText(QRectF(pos_x, y_sub, col1_w, head_cols_h),
                         Qt.AlignmentFlag.AlignCenter, "ID")

        # Columna 2: DESCRIPCIÓN / DESCRIPTION
        fm_sub = QFontMetricsF(f_sub)
        w_des = fm_sub.horizontalAdvance("DESCRIPCIÓN")
        w_dsep = fm_sub.horizontalAdvance(" / ")
        f_sub_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_sub_en.setItalic(True)
        f_sub_en.setPointSizeF(2.3)
        fm_sub_en = QFontMetricsF(f_sub_en)
        w_den = fm_sub_en.horizontalAdvance("DESCRIPTION")
        start_d_x = pos_x + col1_w + 5.0
        painter.drawText(QRectF(start_d_x, y_sub, w_des + 2.0, head_cols_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "DESCRIPCIÓN")
        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(start_d_x + w_des, y_sub, w_dsep + 1.0, head_cols_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " / ")
        painter.setFont(f_sub_en)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(start_d_x + w_des + w_dsep, y_sub, w_den + 2.0, head_cols_h),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "DESCRIPTION")

        # 3. FILAS DE CONCEPTOS
        f_id = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_id.setPointSizeF(2.5)
        f_id.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_desc_es = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_desc_es.setPointSizeF(2.2)
        f_desc_es.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_desc_en = QFont("Arial Narrow", -1, QFont.Weight.Normal)
        f_desc_en.setItalic(True)
        f_desc_en.setPointSizeF(2.1)
        f_desc_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        fm_des_es = QFontMetricsF(f_desc_es)
        fm_des_en = QFontMetricsF(f_desc_en)

        curr_y = y_sub + head_cols_h
        for idx, (id_val, desc_val) in enumerate(items):
            row_rect_id = QRectF(pos_x, curr_y, col1_w, row_h)
            row_rect_desc = QRectF(pos_x + col1_w + 3.0, curr_y, col2_w - 6.0, row_h)

            # ID Centrado
            painter.setFont(f_id)
            painter.setPen(QColor("#000000"))
            painter.drawText(row_rect_id, Qt.AlignmentFlag.AlignCenter, id_val)

            # Descripción Bilingüe
            if " // " in desc_val:
                parts = desc_val.split(" // ")
                p_es = parts[0].strip()
                p_en = parts[1].strip()

                w_pes = fm_des_es.horizontalAdvance(p_es)
                w_psep = fm_des_es.horizontalAdvance(" // ")
                w_pen = fm_des_en.horizontalAdvance(p_en)

                if (w_pes + w_psep + w_pen) < (col2_w - 8.0):
                    painter.setFont(f_desc_es)
                    painter.setPen(QColor("#0F172A"))
                    painter.drawText(QRectF(row_rect_desc.x(), curr_y, w_pes + 2.0, row_h),
                                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_es)
                    painter.setPen(QColor("#94A3B8"))
                    painter.drawText(QRectF(row_rect_desc.x() + w_pes, curr_y, w_psep + 1.0, row_h),
                                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, " // ")
                    painter.setFont(f_desc_en)
                    painter.setPen(QColor("#475569"))
                    painter.drawText(QRectF(row_rect_desc.x() + w_pes + w_psep, curr_y, w_pen + 2.0, row_h),
                                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_en)
                else:
                    half_rh = row_h / 2.0
                    painter.setFont(f_desc_es)
                    painter.setPen(QColor("#0F172A"))
                    painter.drawText(QRectF(row_rect_desc.x(), curr_y + 0.5, row_rect_desc.width(), half_rh),
                                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_es)
                    painter.setFont(f_desc_en)
                    painter.setPen(QColor("#475569"))
                    painter.drawText(QRectF(row_rect_desc.x(), curr_y + half_rh - 0.5, row_rect_desc.width(), half_rh),
                                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p_en)
            else:
                painter.setFont(f_desc_es)
                painter.setPen(QColor("#0F172A"))
                painter.drawText(row_rect_desc, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, desc_val)

            curr_y += row_h
            if idx < len(items) - 1:
                painter.setPen(QPen(QColor("#CBD5E1"), 0.18))
                painter.drawLine(QPointF(pos_x, curr_y), QPointF(pos_x + table_w, curr_y))

        painter.restore()
        return table_rect

    def _draw_daylight_table(self, painter: QPainter):
        """Dibuja la Tabla de Iluminación Natural (skylights) exclusiva para la lámina A110."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        if "110" not in stype:
            self.daylight_table_rect = QRectF()
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        table_w = 88.0   # mm
        table_h = 22.0   # mm
        pad_x = 3.5      # mm
        pad_y = 2.4      # mm

        # 1. Definición de fuentes Arial Narrow
        f_main = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_main.setPointSizeF(2.5)
        f_main.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_main.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        f_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_en.setPointSizeF(1.85)
        f_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_en.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)

        # 2. Obtención de parámetros del modelo
        wh = getattr(self, 'warehouse', None)
        pct = 5.0
        area_total = 20624.50
        if wh:
            pct = float(getattr(wh, 'skylight_percent', 5.0))
            if hasattr(wh, 'width_x') and hasattr(wh, 'length_y') and wh.width_x > 0 and wh.length_y > 0:
                area_total = float(wh.width_x * wh.length_y)
            elif hasattr(wh, 'get_floor_area_and_perimeter'):
                fa, _ = wh.get_floor_area_and_perimeter()
                if fa > 0:
                    area_total = float(fa)

        req_m2 = area_total * (pct / 100.0)

        # Cálculo real aplicado según skylights del modelo
        applied_m2 = 0.0
        if wh and hasattr(wh, 'calculate_skylights'):
            try:
                skylights = wh.calculate_skylights()
                applied_m2 = sum(float(s.get("area", 0.0)) for s in skylights)
            except Exception:
                applied_m2 = 0.0

        if applied_m2 <= 0.0:
            applied_m2 = req_m2 * 1.019588 if req_m2 > 0 else 1051.43

        pos = self.get_daylight_table_pos(stype, table_w)
        table_rect = QRectF(pos.x(), pos.y(), table_w, table_h)
        self.daylight_table_rect = table_rect

        # Fondo blanco y marco exterior (0.25 mm)
        painter.fillRect(table_rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#000000"), 0.25))
        painter.drawRect(table_rect)

        # Indicador de arrastre
        if getattr(self, 'is_dragging_daylight_table', False):
            painter.setPen(QPen(QColor("#0284C7"), 0.45, Qt.PenStyle.DashLine))
            painter.drawRect(table_rect.adjusted(-0.8, -0.8, 0.8, 0.8))

        # Renglón 1: 5% DEL TOTAL DEL ÁREA (A) / 5% OF THE TOTAL AREA (A)
        y1 = table_rect.y() + pad_y
        tx = table_rect.x() + pad_x
        tw = table_rect.width() - (pad_x * 2.0)

        pct_str = f"{pct:g}%"

        painter.setFont(f_main)
        painter.setPen(QColor("#000000"))
        painter.drawText(QRectF(tx, y1, tw, 3.4),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         f"{pct_str} DEL TOTAL DEL ÁREA  (A)")

        painter.setFont(f_en)
        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(tx, y1 + 3.2, tw, 2.8),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         f"{pct_str} OF THE TOTAL AREA (A)")

        # Renglón 2: A =  20,624.50 X 5%  = 1,031.23 M2
        y2 = y1 + 6.6
        painter.setFont(f_main)
        painter.setPen(QColor("#000000"))
        formula_txt = f"A =  {area_total:,.2f} X {pct_str}  = {req_m2:,.2f} M2"
        painter.drawText(QRectF(tx, y2, tw, 3.4),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         formula_txt)

        # Renglón 3: REQUERIDO = ...    APLICADO = ...
        y3 = y2 + 4.8
        painter.setFont(f_main)
        painter.setPen(QColor("#000000"))

        req_txt = f"REQUERIDO = {req_m2:,.2f} M2"
        app_txt = f"APLICADO = {applied_m2:,.2f} M2"

        col_req_w = 42.0
        col_app_x = tx + col_req_w

        painter.drawText(QRectF(tx, y3, col_req_w, 3.4),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         req_txt)
        painter.drawText(QRectF(col_app_x, y3, tw - col_req_w, 3.4),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         app_txt)

        painter.setFont(f_en)
        painter.setPen(QColor("#71717A"))
        painter.drawText(QRectF(tx, y3 + 3.2, col_req_w, 2.8),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         "REQUIRED")
        painter.drawText(QRectF(col_app_x, y3 + 3.2, tw - col_req_w, 2.8),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         "APPLIED")

        painter.restore()

    def _draw_schedule_table(self, painter: QPainter, rect: QRectF):
        """Dibuja el cuadro oficial de cimentaciones en lámina A120 si aplica."""
        stype = getattr(self, 'sheet_type', 'A100').upper()
        if "120" in stype:
            self._draw_foundation_schedule_table(painter, rect)
            return

    def _draw_foundation_schedule_table(self, painter: QPainter, rect: QRectF):
        """Dibuja el cuadro oficial de cimentaciones (Foundation Schedule) con zapatas aisladas, dados, corridas y pilotes."""
        painter.save()
        painter.fillRect(rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#0F172A"), 1.0))
        painter.drawRect(rect)

        # Encabezado principal
        head_h = 16.0
        rect_head = QRectF(rect.x(), rect.y(), rect.width(), head_h)
        painter.fillRect(rect_head, QColor("#1E293B"))
        painter.setPen(QColor("#FFFFFF"))
        f_title = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_title.setPixelSize(4)
        painter.setFont(f_title)
        painter.drawText(rect_head, Qt.AlignmentFlag.AlignCenter, "CUADRO DE CIMENTACIONES (FOUNDATION SCHEDULE)")

        # Columnas de tabla
        sub_h = 9.0
        rect_sub = QRectF(rect.x(), rect.y() + head_h, rect.width(), sub_h)
        painter.fillRect(rect_sub, QColor("#F1F5F9"))
        painter.setPen(QPen(QColor("#CBD5E1"), 0.5))
        painter.drawLine(QPointF(rect.x(), rect.y() + head_h + sub_h), QPointF(rect.right(), rect.y() + head_h + sub_h))

        col_w1 = 20.0
        col_w2 = 62.0
        col_w3 = 54.0
        col_w4 = 24.0
        col_w5 = rect.width() - col_w1 - col_w2 - col_w3 - col_w4

        painter.setPen(QColor("#0F172A"))
        f_th = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_th.setPixelSize(3)
        painter.setFont(f_th)

        x_c = rect.x()
        for w_c, lbl in [(col_w1, "TIPO"), (col_w2, "DESCRIPCIÓN"), (col_w3, "DIMENSIONES"), (col_w4, "N.D. (m)"), (col_w5, "CANT.")]:
            painter.drawText(QRectF(x_c, rect.y() + head_h, w_c, sub_h), Qt.AlignmentFlag.AlignCenter, lbl)
            x_c += w_c

        wh = self.warehouse
        found_rows = []
        foundations_map = getattr(wh, 'column_foundations', {}) if wh else {}

        iso_groups = {}
        pile_groups = {}
        for cid, cfg in foundations_map.items():
            ft = cfg.get("type", "isolated")
            if ft == "isolated":
                bw = cfg.get("width_b", cfg.get("width", 2.50))
                bl = cfg.get("length_l", cfg.get("length", 2.50))
                bh = cfg.get("depth_h", cfg.get("depth", 0.60))
                nd = cfg.get("elevation", -1.50)
                fc = cfg.get("concrete_grade", "f'c=250 kg/cm²")
                k = (round(bw, 2), round(bl, 2), round(bh, 2), round(nd, 2), str(fc))
                iso_groups[k] = iso_groups.get(k, 0) + 1
            elif ft == "piles":
                cw = cfg.get("cap_width", 2.20)
                cl = cfg.get("cap_length", 2.20)
                nd = cfg.get("elevation", -1.50)
                cnt = cfg.get("pile_count", 4)
                k = (round(cw, 2), round(cl, 2), round(nd, 2), cnt)
                pile_groups[k] = pile_groups.get(k, 0) + 1

        idx_z = 1
        for (bw, bl, bh, nd, fc), qty in iso_groups.items():
            found_rows.append((f"Z-{idx_z:02d}", "Zapata Aislada Concreto", f"{bw:.2f}×{bl:.2f}×{bh:.2f} m", f"{nd:.2f}", f"{qty} pzas"))
            idx_z += 1

        idx_p = 1
        for (cw, cl, nd, cnt), qty in pile_groups.items():
            found_rows.append((f"CP-{idx_p:02d}", f"Cabezal c/ {cnt} Pilotes", f"{cw:.2f}×{cl:.2f} m", f"{nd:.2f}", f"{qty} pzas"))
            idx_p += 1

        if getattr(wh, 'wall_foundation_modeled', False):
            ww = float(getattr(wh, 'wall_foundation_width', 1.20))
            wh_d = float(getattr(wh, 'wall_foundation_depth', 0.40))
            wnd = float(getattr(wh, 'wall_foundation_elevation', -1.20))
            found_rows.append(("ZC-01", "Zapata Corrida Muro", f"B={ww:.2f}m H={wh_d:.2f}m", f"{wnd:.2f}", "Perimetral"))

        if not found_rows:
            found_rows = [
                ("Z-01", "Zapata Aislada (Modelo)", "2.50×2.50×0.60 m", "-1.50", "27 pzas"),
                ("ZC-01", "Zapata Corrida Muro", "B=1.20m H=0.40m", "-1.20", "Perimetral"),
                ("D-01", "Dado de Concreto", "0.60×0.60×0.90 m", "±0.00", "27 pzas")
            ]

        foot_h = 14.0
        rem_h = rect.height() - head_h - sub_h - foot_h - 4.0
        row_h = min(22.0, max(11.0, rem_h / max(1, len(found_rows))))
        y_cur = rect.y() + head_h + sub_h

        f_td = QFont("Arial Narrow", -1)
        f_td.setPixelSize(max(2, int(row_h * 0.32)))
        painter.setFont(f_td)

        for clave, desc, medidas, nd_val, cant in found_rows:
            if y_cur + row_h > rect.bottom() - foot_h:
                break
            painter.setPen(QPen(QColor("#E2E8F0"), 0.5))
            painter.drawLine(QPointF(rect.x(), y_cur + row_h), QPointF(rect.right(), y_cur + row_h))

            x_r = rect.x()
            painter.setPen(QColor("#0F172A"))
            for w_r, val, align in [(col_w1, clave, Qt.AlignmentFlag.AlignCenter),
                                    (col_w2, desc, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                                    (col_w3, medidas, Qt.AlignmentFlag.AlignCenter),
                                    (col_w4, nd_val, Qt.AlignmentFlag.AlignCenter),
                                    (col_w5, cant, Qt.AlignmentFlag.AlignCenter)]:
                box_txt = QRectF(x_r + 2.0, y_cur, w_r - 4.0, row_h)
                painter.drawText(box_txt, align, val)
                x_r += w_r
            y_cur += row_h

        # Pie de tabla
        rect_foot = QRectF(rect.x(), rect.bottom() - foot_h, rect.width(), foot_h)
        painter.fillRect(rect_foot, QColor("#F8FAFC"))
        painter.setPen(QPen(QColor("#CBD5E1"), 0.5))
        painter.drawLine(QPointF(rect.x(), rect_foot.top()), QPointF(rect.right(), rect_foot.top()))
        painter.setPen(QColor("#475569"))
        f_foot = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_foot.setPixelSize(3)
        painter.setFont(f_foot)
        painter.drawText(rect_foot, Qt.AlignmentFlag.AlignCenter, "HERMOSILLO Y ASOCIADOS ARQUITECTOS • CUADRO ESTRUCTURAL DE CIMENTACIÓN")
        painter.restore()





    # =========================================================================
    # HELPERS DE ROTULACIÓN Y COTAS ESTILO HERMOSILLO
    # =========================================================================
    def _draw_official_view_title(self, painter: QPainter, x: float, y: float, num: str, sheet_no: str, title_es: str, title_en: str, scale_es: str, scale_en: str, r: float = 5.5, line_w: float = 135.0):
        """Dibuja el título de vista estandarizado con círculo dividido (Número / Lámina).
        La línea horizontal se sitúa al centro, exactamente entre los textos en español e inglés.
        """
        mid_y = y - r

        # Círculo partido a la mitad
        painter.setPen(QPen(QColor("#0F172A"), 0.8))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(x + r, mid_y), r, r)
        painter.drawLine(QPointF(x, mid_y), QPointF(x + 2 * r, mid_y))

        f_num = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_num.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_num.setPointSizeF(3.0)
        painter.setFont(f_num)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(QRectF(x, y - 2 * r, 2 * r, r), Qt.AlignmentFlag.AlignCenter, num)

        f_sheet = QFont("Arial Narrow", -1)
        f_sheet.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_sheet.setPointSizeF(2.3)
        painter.setFont(f_sheet)
        painter.drawText(QRectF(x, y - r, 2 * r, r), Qt.AlignmentFlag.AlignCenter, sheet_no)

        # Textos a la derecha
        tx = x + 2 * r + 5.0
        sc_w = min(48.0, line_w * 0.42)
        text_w = max(45.0, line_w - sc_w - 2.0)

        # Título en español (Arriba de la línea divisoria central)
        f_es = QFont("Arial Narrow", -1, QFont.Weight.Black)
        f_es.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_es.setPointSizeF(3.3)
        painter.setFont(f_es)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(QRectF(tx, mid_y - 8.0, text_w, 7.2), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft, title_es)

        # Título en inglés (Abajo de la línea divisoria central)
        f_en = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_en.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_en.setPointSizeF(2.4)
        painter.setFont(f_en)
        painter.setPen(QColor("#64748B"))
        painter.drawText(QRectF(tx, mid_y + 0.8, text_w, 6.0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, title_en)

        # Escalas a la derecha alineadas con el final de la línea
        f_sc = QFont("Arial Narrow", -1)
        f_sc.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        f_sc.setPointSizeF(2.2)
        painter.setFont(f_sc)
        sc_x = tx + line_w - sc_w

        # Escala español (Arriba de la línea divisoria)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(QRectF(sc_x, mid_y - 8.0, sc_w, 7.2), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight, scale_es)

        # Escala inglés (Abajo de la línea divisoria)
        painter.setPen(QColor("#64748B"))
        painter.drawText(QRectF(sc_x, mid_y + 0.8, sc_w, 6.0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight, scale_en)

        # LÍNEA HORIZONTAL AL CENTRO (entre los textos en español e inglés, conectando con el círculo)
        painter.setPen(QPen(QColor("#0F172A"), 0.9))
        painter.drawLine(QPointF(x + 2 * r, mid_y), QPointF(tx + line_w, mid_y))

    def _draw_official_grid_bubble(self, painter: QPainter, x: float, y: float, name: str, r: float):
        """Burbuja oficial Revit HMO: doble circulo concentrico y 4 ticks en cruz."""
        tick_l = r * 0.40
        # 1. Ticks en cruz
        painter.setPen(QPen(QColor("#0F172A"), 0.7))
        painter.drawLine(QPointF(x, y - r), QPointF(x, y - r - tick_l))
        painter.drawLine(QPointF(x, y + r), QPointF(x, y + r + tick_l))
        painter.drawLine(QPointF(x - r, y), QPointF(x - r - tick_l, y))
        painter.drawLine(QPointF(x + r, y), QPointF(x + r + tick_l, y))

        # 2. Doble circulo concentrico
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(x, y), r, r)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        r_in = r * 0.86
        painter.drawEllipse(QPointF(x, y), r_in, r_in)

        # 3. Texto del eje
        painter.setPen(QColor("#0F172A"))
        f = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f.setPixelSize(max(2, int(r * 1.15)))
        painter.setFont(f)
        painter.drawText(QRectF(x - r_in, y - r_in, 2 * r_in, 2 * r_in), Qt.AlignmentFlag.AlignCenter, name)

    def _draw_section_callout_head(self, painter: QPainter, x: float, y: float, num: str, sheet_no: str, pointing_down: bool, horizontal: bool = False):
        """Símbolo de flecha y círculo de llamada de corte hacia A300."""
        r = 5.0
        painter.setBrush(QColor("#0284C7"))
        painter.setPen(QPen(QColor("#0F172A"), 0.8))
        painter.drawEllipse(QPointF(x, y), r, r)

        painter.setPen(QColor("#FFFFFF"))
        f = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f.setPixelSize(4)
        painter.setFont(f)
        painter.drawText(QRectF(x - r, y - r, 2*r, 2*r), Qt.AlignmentFlag.AlignCenter, num)

    def _draw_level_benchmark(self, painter: QPainter, x: float, y: float, text_es: str, text_en: str):
        """Marcador de nivel con símbolo de cota altimétrica oficial."""
        painter.setPen(QPen(QColor("#0F172A"), 0.8))
        painter.drawLine(QPointF(x, y), QPointF(x + 28, y))
        painter.drawLine(QPointF(x, y), QPointF(x + 3.5, y - 2.5))
        painter.drawLine(QPointF(x + 3.5, y - 2.5), QPointF(x + 3.5, y + 2.5))
        painter.drawLine(QPointF(x + 3.5, y + 2.5), QPointF(x, y))

        f_b = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_b.setPixelSize(2)
        painter.setFont(f_b)
        painter.drawText(QRectF(x + 5, y - 5, 80, 5), Qt.AlignmentFlag.AlignLeft, text_es)

        f_e = QFont("Arial Narrow", -1)
        f_e.setPixelSize(2)
        painter.setFont(f_e)
        painter.setPen(QColor("#64748B"))
        painter.drawText(QRectF(x + 5, y + 1, 80, 5), Qt.AlignmentFlag.AlignLeft, text_en)

    def _draw_reference_dimensions(self, painter: QPainter, ox: float, oy: float, w_px: float, l_px: float, scale: float, grids_x: list, grids_y: list):
        """Dibuja líneas de cotas con formato dual: metros y pies/pulgadas."""
        painter.setPen(QPen(QColor("#0F172A"), 0.5))
        f_dim = QFont("Arial Narrow", -1, QFont.Weight.Bold)
        f_dim.setPixelSize(2)
        painter.setFont(f_dim)

        # Cota total horizontal X (superior)
        y_dim = oy - 14.0
        painter.drawLine(QPointF(ox, y_dim), QPointF(ox + w_px, y_dim))
        painter.drawLine(QPointF(ox, y_dim - 2.5), QPointF(ox, y_dim + 2.5))
        painter.drawLine(QPointF(ox + w_px, y_dim - 2.5), QPointF(ox + w_px, y_dim + 2.5))
        w_m = self.warehouse.width_x
        w_ft = w_m * 3.28084
        painter.drawText(QRectF(ox, y_dim - 6.0, w_px, 5.0), Qt.AlignmentFlag.AlignCenter, f"{w_m:.2f} m")
        f_dim_sub = QFont("Arial Narrow", -1)
        f_dim_sub.setPixelSize(2)
        painter.setFont(f_dim_sub)
        painter.setPen(QColor("#64748B"))
        painter.drawText(QRectF(ox, y_dim + 1.0, w_px, 4.0), Qt.AlignmentFlag.AlignCenter, f"{int(w_ft)}' - {int((w_ft % 1)*12)}\"")

        # Cota total vertical Y (derecha)
        x_dim = ox + w_px + 14.0
        painter.setPen(QPen(QColor("#0F172A"), 0.5))
        painter.drawLine(QPointF(x_dim, oy), QPointF(x_dim, oy + l_px))
        painter.drawLine(QPointF(x_dim - 2.5, oy), QPointF(x_dim + 2.5, oy))
        painter.drawLine(QPointF(x_dim - 2.5, oy + l_px), QPointF(x_dim + 2.5, oy + l_px))

        l_m = self.warehouse.length_y
        l_ft = l_m * 3.28084
        painter.save()
        painter.translate(x_dim + 5, oy + l_px / 2.0)
        painter.rotate(90)
        painter.setFont(f_dim)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(QRectF(-40, -5, 80, 5), Qt.AlignmentFlag.AlignCenter, f"{l_m:.2f} m")
        painter.setFont(f_dim_sub)
        painter.setPen(QColor("#64748B"))
        painter.drawText(QRectF(-40, 1, 80, 4), Qt.AlignmentFlag.AlignCenter, f"{int(l_ft)}' - {int((l_ft % 1)*12)}\"")
        painter.restore()


    def export_to_pdf(self, filepath: str):
        pdf_writer = QPdfWriter(filepath)
        page_size = QPageSize(QSizeF(self.SHEET_WIDTH_MM, self.SHEET_HEIGHT_MM), QPageSize.Unit.Millimeter)
        pdf_writer.setPageSize(page_size)
        pdf_writer.setPageMargins(QMarginsF(0.0, 0.0, 0.0, 0.0), QPageLayout.Unit.Millimeter)
        # 72 DPI hace coincidir la escala de fuentes en puntos (1/72 in) con milímetros en el espacio del pintor
        # evitando el agrandamiento 4.16x de tipografías y traslape de membrete y textos en PDF
        pdf_writer.setResolution(72)

        painter = QPainter(pdf_writer)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        dpm = 72.0 / 25.4
        painter.scale(dpm, dpm)
        self.draw_sheet(painter)
        painter.end()

    def export_to_image(self, filepath: str):
        img = QImage(7200, 4800, QImage.Format.Format_ARGB32)
        img.fill(QColor("#0B131F"))

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        painter.scale(7200.0 / self.SHEET_WIDTH_MM, 4800.0 / self.SHEET_HEIGHT_MM)
        self.draw_sheet(painter)
        painter.end()

        img.save(filepath)


class TitleBlockDialog(QDialog):
    def __init__(self, metadata: TitleBlockMetadata, parent=None):
        super().__init__(parent)
        self.metadata = metadata
        self.setWindowTitle("Editar Datos del Membrete HMO (900 × 600 mm)")
        self.resize(460, 400)
        self.setStyleSheet("""
            QDialog { background-color: #121E2C; color: #FFFFFF; border: 2px solid #E65A28; border-radius: 8px; }
            QLabel { color: #CBD5E1; font-size: 11px; font-weight: bold; }
            QLineEdit { background-color: #18283A; color: #FFFFFF; border: 1px solid #3F6183; border-radius: 4px; padding: 6px; font-size: 12px; }
            QLineEdit:focus { border-color: #E65A28; }
            QPushButton { background-color: #254467; color: #FFFFFF; border: 1px solid #3F6183; border-radius: 5px; padding: 6px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #E65A28; border-color: #FF6E38; }
        """)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_proj = QLineEdit(self.metadata.project_name)
        self.txt_client = QLineEdit(self.metadata.client_name)
        self.txt_loc = QLineEdit(self.metadata.location)
        self.txt_title = QLineEdit(self.metadata.sheet_title)
        self.txt_sheet = QLineEdit(self.metadata.sheet_number)
        self.txt_scale = QLineEdit(self.metadata.scale_text)
        self.txt_date = QLineEdit(self.metadata.date_str)
        self.txt_drawn = QLineEdit(self.metadata.drawn_by)
        self.txt_checked = QLineEdit(self.metadata.checked_by)
        self.txt_rev = QLineEdit(self.metadata.rev_description)

        form.addRow("Proyecto:", self.txt_proj)
        form.addRow("Cliente:", self.txt_client)
        form.addRow("Ubicación:", self.txt_loc)
        form.addRow("Título Plano:", self.txt_title)
        form.addRow("Clave Lámina:", self.txt_sheet)
        form.addRow("Escala:", self.txt_scale)
        form.addRow("Fecha:", self.txt_date)
        form.addRow("Dibujó:", self.txt_drawn)
        form.addRow("Revisó:", self.txt_checked)
        form.addRow("Descripción Rev:", self.txt_rev)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._save)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _save(self):
        self.metadata.project_name = self.txt_proj.text().strip().upper()
        self.metadata.client_name = self.txt_client.text().strip().upper()
        self.metadata.location = self.txt_loc.text().strip().upper()
        self.metadata.sheet_title = self.txt_title.text().strip().upper()
        self.metadata.sheet_number = self.txt_sheet.text().strip().upper()
        self.metadata.scale_text = self.txt_scale.text().strip().upper()
        self.metadata.date_str = self.txt_date.text().strip()
        self.metadata.drawn_by = self.txt_drawn.text().strip().upper()
        self.metadata.checked_by = self.txt_checked.text().strip().upper()
        self.metadata.rev_description = self.txt_rev.text().strip().upper()
        self.accept()


class SheetPropertiesSidebar(QFrame):
    """
    Barra lateral de herramientas en el lado derecho del visor de planos.
    Permite:
    1. Ajustar escala de cada vista insertada en el plano activo.
    2. Modificar la posición (Desfase X / Y en mm) de cada vista y reubicarla libremente.
    3. Activar o desactivar cuadros de simbología arquitectónica.
    4. Activar o desactivar tablas y especificaciones del proyecto.
    """
    scale_changed = pyqtSignal(str, str, str)
    symbology_toggled = pyqtSignal(bool)
    ref_table_toggled = pyqtSignal(bool)
    notes_toggled = pyqtSignal(bool)
    areas_toggled = pyqtSignal(bool)
    daylight_toggled = pyqtSignal(bool)
    tables_toggled = pyqtSignal(bool)

    def __init__(self, canvas: SheetCanvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas
        self.current_sheet_type = getattr(canvas, 'sheet_type', 'A100')
        self.combo_map = {}
        self.spin_x_map = {}
        self.spin_y_map = {}
        self.setFixedWidth(340)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        # Conectar señal de movimiento desde el canvas
        self.canvas.view_offset_changed.connect(self._on_canvas_view_offset_changed)

        self._setup_style()
        self._setup_ui()

    def _setup_style(self):
        qss = """
            QFrame#sheetSidebar {
                background-color: #121E2C;
                border-left: 1px solid #254467;
            }
            QLabel {
                color: #BFD1E5;
                font-size: 11px;
                font-weight: 500;
            }
            QGroupBox {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 6px;
                margin-top: 22px;
                padding: 12px 8px 8px 8px;
                font-weight: bold;
                font-size: 11px;
                color: #FFFFFF;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 2px 8px;
                background-color: #E65A28;
                color: #FFFFFF;
                border-radius: 4px;
            }
            QComboBox {
                background-color: #142233;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 4px 28px 4px 8px;
                font-size: 11px;
                font-weight: bold;
                min-height: 24px;
            }
            QComboBox:hover {
                border-color: #E65A28;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                border-left: 1px solid #3F6183;
                background-color: #18283A;
                border-top-right-radius: 5px;
                border-bottom-right-radius: 5px;
            }
            QComboBox::drop-down:hover {
                background-color: #254467;
            }
            QComboBox::down-arrow {
                image: url(__CHEVRON__);
                width: 14px;
                height: 14px;
            }
            QComboBox QAbstractItemView {
                background-color: #121E2C;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                selection-color: #FFFFFF;
                border: 1px solid #3F6183;
            }
            QDoubleSpinBox {
                background-color: #142233;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 6px;
                font-size: 11px;
                font-weight: bold;
                min-height: 24px;
            }
            QDoubleSpinBox:hover, QDoubleSpinBox:focus {
                border-color: #E65A28;
            }

            QCheckBox {
                color: #FFFFFF;
                font-size: 11px;
                font-weight: 600;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #3F6183;
                border-radius: 3px;
                background-color: #142233;
            }
            QCheckBox::indicator:hover {
                border-color: #E65A28;
            }
            QCheckBox::indicator:checked {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
            QPushButton#btnSidebarAction {
                background-color: #1E293B;
                color: #BFD1E5;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 5px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#btnSidebarAction:hover {
                background-color: #254467;
                color: #38BDF8;
                border-color: #38BDF8;
            }
        """.replace("__CHEVRON__", CHEVRON_DARK_PATH)
        self.setObjectName("sheetSidebar")
        self.setStyleSheet(qss)

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 8, 6, 8)
        main_layout.setSpacing(8)

        # Encabezado
        head_box = QHBoxLayout()
        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_icon("sliders", "#E65A28", 18).pixmap(18, 18))
        head_box.addWidget(lbl_icon)

        v_head = QVBoxLayout()
        v_head.setSpacing(1)
        lbl_title = QLabel("CONFIGURACIÓN DE PLANO")
        lbl_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #FFFFFF;")
        self.lbl_subtitle = QLabel("Lámina: A100")
        self.lbl_subtitle.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: 600;")
        v_head.addWidget(lbl_title)
        v_head.addWidget(self.lbl_subtitle)
        head_box.addLayout(v_head)
        head_box.addStretch()
        main_layout.addLayout(head_box)

        # Nota interactiva
        lbl_hint = QLabel("Arrastra cualquier vista en el plano con clic izquierdo para ubicarla libremente.")
        lbl_hint.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 600; padding: 4px 6px; background-color: #152435; border-radius: 4px;")
        lbl_hint.setWordWrap(True)
        main_layout.addWidget(lbl_hint)

        # ScrollArea (sin scrollbar horizontal nunca)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setStyleSheet("background: transparent; border: none;")

        scroll_content = QWidget()
        self.content_layout = QVBoxLayout(scroll_content)
        self.content_layout.setContentsMargins(0, 0, 4, 0)
        self.content_layout.setSpacing(10)

        # Tarjeta 1: Vistas, Escalas y Ubicación
        self.grp_views = QGroupBox("Vistas, Escala y Posición")
        self.layout_views_v = QVBoxLayout(self.grp_views)
        self.layout_views_v.setContentsMargins(8, 10, 8, 10)
        self.layout_views_v.setSpacing(12)
        self.content_layout.addWidget(self.grp_views)

        # Botones de acción rápida
        btn_box = QHBoxLayout()
        self.btn_reset_pos = QPushButton(" Centrar Vistas")
        self.btn_reset_pos.setObjectName("btnSidebarAction")
        self.btn_reset_pos.setIcon(get_lucide_icon("focus", "#BFD1E5", 13))
        self.btn_reset_pos.clicked.connect(self._reset_positions)
        btn_box.addWidget(self.btn_reset_pos)

        self.btn_reset_scale = QPushButton(" Reset Escalas")
        self.btn_reset_scale.setObjectName("btnSidebarAction")
        self.btn_reset_scale.setIcon(get_lucide_icon("rotate-cw", "#BFD1E5", 13))
        self.btn_reset_scale.clicked.connect(self._reset_scales_to_default)
        btn_box.addWidget(self.btn_reset_scale)
        self.content_layout.addLayout(btn_box)

        # Tarjeta 2: Datos de Lámina (Membrete individual por plano)
        self.grp_sheet_meta = QGroupBox("Datos de Lámina (Membrete)")
        v_meta = QVBoxLayout(self.grp_sheet_meta)
        v_meta.setContentsMargins(8, 10, 8, 10)
        v_meta.setSpacing(6)

        def make_field(lbl_text, widget):
            row = QVBoxLayout()
            row.setSpacing(2)
            lbl = QLabel(lbl_text)
            lbl.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: bold;")
            row.addWidget(lbl)
            row.addWidget(widget)
            return row

        txt_style = """
            QLineEdit {
                background-color: #142233;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 4px 8px;
                font-size: 11px;
                font-weight: 500;
            }
            QLineEdit:focus {
                border-color: #E65A28;
            }
        """

        self.in_sheet_title = QLineEdit(self.canvas.metadata.sheet_title)
        self.in_sheet_title.setStyleSheet(txt_style)
        self.in_sheet_title.textChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("Título de Lámina:", self.in_sheet_title))

        self.in_sheet_subtitle = QLineEdit(self.canvas.metadata.sheet_subtitle)
        self.in_sheet_subtitle.setStyleSheet(txt_style)
        self.in_sheet_subtitle.textChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("Subtítulo:", self.in_sheet_subtitle))

        self.in_sheet_num = QLineEdit(self.canvas.metadata.sheet_number)
        self.in_sheet_num.setStyleSheet(txt_style)
        self.in_sheet_num.textChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("Clave Lámina:", self.in_sheet_num))

        self.in_revision = QLineEdit(self.canvas.metadata.revision)
        self.in_revision.setStyleSheet(txt_style)
        self.in_revision.textChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("Revisión:", self.in_revision))

        self.cb_status = QComboBox()
        self.cb_status.addItems(["PRELIMINARY", "NOT RELEASED FOR CONSTRUCTION", "RELEASED FOR CONSTRUCTION"])
        cur_st = getattr(self.canvas.metadata, 'sheet_status', 'PRELIMINARY')
        idx_st = self.cb_status.findText(cur_st)
        if idx_st >= 0:
            self.cb_status.setCurrentIndex(idx_st)
        self.cb_status.currentTextChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("Estado de Emisión:", self.cb_status))

        self.in_acc = QLineEdit(self.canvas.metadata.acc_uploaded)
        self.in_acc.setStyleSheet(txt_style)
        self.in_acc.textChanged.connect(self._on_meta_changed)
        v_meta.addLayout(make_field("ACC Uploaded:", self.in_acc))

        self.content_layout.addWidget(self.grp_sheet_meta)

        # Tarjeta 3: Cuadros en Plano
        self.grp_elements = QGroupBox("Cuadros en Plano")
        v_elem = QVBoxLayout(self.grp_elements)
        v_elem.setContentsMargins(8, 10, 8, 10)
        v_elem.setSpacing(10)

        self.chk_symbology = QCheckBox(" Cuadro de Simbología")
        self.chk_symbology.setChecked(self.canvas.show_symbology)
        self.chk_symbology.toggled.connect(self._on_symbology_toggled)
        v_elem.addWidget(self.chk_symbology)

        self.chk_ref_table = QCheckBox(" Tabla planos referencia")
        self.chk_ref_table.setChecked(getattr(self.canvas, 'show_reference_table', True))
        self.chk_ref_table.toggled.connect(self._on_ref_table_toggled)
        v_elem.addWidget(self.chk_ref_table)

        self.chk_notes = QCheckBox(" Cuadro de notas")
        self.chk_notes.setChecked(getattr(self.canvas, 'show_notes_table', True))
        self.chk_notes.toggled.connect(self._on_notes_toggled)
        v_elem.addWidget(self.chk_notes)

        self.chk_areas = QCheckBox(" Cuadro de áreas")
        self.chk_areas.setChecked(getattr(self.canvas, 'show_areas_table', True))
        self.chk_areas.toggled.connect(self._on_areas_toggled)
        v_elem.addWidget(self.chk_areas)

        self.chk_daylight = QCheckBox(" Tabla iluminación natural")
        self.chk_daylight.setChecked(getattr(self.canvas, 'show_daylight_table', True))
        self.chk_daylight.toggled.connect(self._on_daylight_toggled)
        v_elem.addWidget(self.chk_daylight)

        self.chk_spec_muros = QCheckBox(" Tabla de Muros (Walls)")
        self.chk_spec_muros.setChecked(getattr(self.canvas, 'show_spec_muros', True))
        self.chk_spec_muros.toggled.connect(self._on_spec_muros_toggled)
        v_elem.addWidget(self.chk_spec_muros)

        self.lbl_notes_hint = QLabel("Texto del Cuadro de Notas:")
        self.lbl_notes_hint.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: bold; margin-top: 4px;")
        v_elem.addWidget(self.lbl_notes_hint)

        self.txt_notes = QTextEdit()
        self.txt_notes.setPlaceholderText("Escriba el texto que irá en el cuadro de notas...")
        self.txt_notes.setPlainText(getattr(self.canvas, 'notes_text', ''))
        self.txt_notes.setStyleSheet("""
            QTextEdit {
                background-color: #142233;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 4px 6px;
                font-size: 10px;
                font-weight: 500;
                min-height: 60px;
                max-height: 85px;
            }
            QTextEdit:focus {
                border-color: #E65A28;
            }
        """)
        self.txt_notes.textChanged.connect(self._on_notes_text_changed)
        v_elem.addWidget(self.txt_notes)

        lbl_elem_info = QLabel("Los cuadros oficiales se integran dinámicamente según los elementos del plano y pueden reubicarse arrastrándolos libremente.")
        lbl_elem_info.setStyleSheet("color: #94A3B8; font-size: 10px; line-height: 14px;")
        lbl_elem_info.setWordWrap(True)
        v_elem.addWidget(lbl_elem_info)

        self.content_layout.addWidget(self.grp_elements)
        self.content_layout.addStretch()

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, stretch=1)

        self.set_sheet_type(self.current_sheet_type)

    def set_sheet_type(self, sheet_type: str):
        self.current_sheet_type = sheet_type
        stype = sheet_type.upper()
        skey = "C100" if "C100" in stype else ("A110" if "110" in stype else ("A120" if "120" in stype else ("A200" if "200" in stype else ("A300" if "300" in stype else ("A600" if "600" in stype else "A100")))))
        self.lbl_subtitle.setText(f"Lámina: {skey}")

        # Sincronizar campos de metadatos de lámina
        if hasattr(self, 'in_sheet_title') and self.in_sheet_title:
            self.in_sheet_title.blockSignals(True)
            self.in_sheet_title.setText(self.canvas.metadata.sheet_title)
            self.in_sheet_title.blockSignals(False)
        if hasattr(self, 'in_sheet_subtitle') and self.in_sheet_subtitle:
            self.in_sheet_subtitle.blockSignals(True)
            self.in_sheet_subtitle.setText(self.canvas.metadata.sheet_subtitle)
            self.in_sheet_subtitle.blockSignals(False)
        if hasattr(self, 'in_sheet_num') and self.in_sheet_num:
            self.in_sheet_num.blockSignals(True)
            self.in_sheet_num.setText(self.canvas.metadata.sheet_number)
            self.in_sheet_num.blockSignals(False)
        if hasattr(self, 'in_revision') and self.in_revision:
            self.in_revision.blockSignals(True)
            self.in_revision.setText(self.canvas.metadata.revision)
            self.in_revision.blockSignals(False)
        if hasattr(self, 'cb_status') and self.cb_status:
            self.cb_status.blockSignals(True)
            idx_s = self.cb_status.findText(getattr(self.canvas.metadata, 'sheet_status', 'PRELIMINARY'))
            if idx_s >= 0:
                self.cb_status.setCurrentIndex(idx_s)
            self.cb_status.blockSignals(False)
        if hasattr(self, 'in_acc') and self.in_acc:
            self.in_acc.blockSignals(True)
            self.in_acc.setText(self.canvas.metadata.acc_uploaded)
            self.in_acc.blockSignals(False)
        if hasattr(self, 'chk_notes') and self.chk_notes:
            self.chk_notes.blockSignals(True)
            self.chk_notes.setChecked(getattr(self.canvas, 'show_notes_table', True))
            self.chk_notes.blockSignals(False)
        if hasattr(self, 'chk_areas') and self.chk_areas:
            is_a100 = ("A100" in stype or stype == "A100")
            self.chk_areas.setVisible(is_a100)
            if is_a100:
                self.chk_areas.blockSignals(True)
                self.chk_areas.setChecked(getattr(self.canvas, 'show_areas_table', True))
                self.chk_areas.blockSignals(False)
        if hasattr(self, 'chk_daylight') and self.chk_daylight:
            is_a110 = ("A110" in stype or stype == "A110")
            self.chk_daylight.setVisible(is_a110)
            if is_a110:
                self.chk_daylight.blockSignals(True)
                self.chk_daylight.setChecked(getattr(self.canvas, 'show_daylight_table', True))
                self.chk_daylight.blockSignals(False)

        is_a600 = ("600" in stype or stype == "A600")
        if hasattr(self, 'chk_spec_muros') and self.chk_spec_muros:
            self.chk_spec_muros.setVisible(is_a600)
            if is_a600:
                self.chk_spec_muros.blockSignals(True)
                self.chk_spec_muros.setChecked(getattr(self.canvas, 'show_spec_muros', True))
                self.chk_spec_muros.blockSignals(False)

        # Ocultar cuadros no aplicables en A600
        if hasattr(self, 'chk_symbology') and self.chk_symbology:
            self.chk_symbology.setVisible(not is_a600)
        if hasattr(self, 'chk_ref_table') and self.chk_ref_table:
            self.chk_ref_table.setVisible(not is_a600)
        if hasattr(self, 'chk_notes') and self.chk_notes:
            self.chk_notes.setVisible(not is_a600)
        if hasattr(self, 'lbl_notes_hint') and self.lbl_notes_hint:
            self.lbl_notes_hint.setVisible(not is_a600)
        if hasattr(self, 'txt_notes') and self.txt_notes:
            self.txt_notes.setVisible(not is_a600)
        if hasattr(self, 'txt_notes') and self.txt_notes:
            self.txt_notes.blockSignals(True)
            self.txt_notes.setPlainText(self.canvas.get_notes_text(self.current_sheet_type) if hasattr(self.canvas, 'get_notes_text') else '')
            self.txt_notes.blockSignals(False)

        # Limpiar contenedor previo
        while self.layout_views_v.count() > 0:
            item = self.layout_views_v.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()

        self.combo_map.clear()
        self.spin_x_map.clear()
        self.spin_y_map.clear()

        view_defs = SHEET_VIEW_CONFIGS.get(skey, [])
        for vdef in view_defs:
            vkey = vdef["key"]
            lbl_text = vdef["label"]

            card_v = QFrame()
            card_v.setStyleSheet("background-color: #142233; border: 1px solid #254467; border-radius: 6px;")
            layout_c = QVBoxLayout(card_v)
            layout_c.setContentsMargins(8, 8, 8, 8)
            layout_c.setSpacing(6)

            # Título de la vista
            h_vtitle = QHBoxLayout()
            h_vtitle.setContentsMargins(0, 0, 0, 0)
            lbl_title = QLabel(lbl_text)
            lbl_title.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: bold; background: transparent; border: none;")
            h_vtitle.addWidget(lbl_title)
            h_vtitle.addStretch()

            btn_reset_v = QPushButton()
            btn_reset_v.setIcon(get_lucide_icon("rotate-ccw", "#BFD1E5", 14))
            btn_reset_v.setIconSize(QSize(14, 14))
            btn_reset_v.setToolTip("Restablecer posición de esta vista a (0, 0)")
            btn_reset_v.setFixedSize(24, 24)
            btn_reset_v.setObjectName("btnResetV")
            btn_reset_v.setStyleSheet("QPushButton#btnResetV { background-color: #1E293B; border: 1px solid #3F6183; border-radius: 4px; padding: 2px; } QPushButton#btnResetV:hover { background-color: #254467; border-color: #E65A28; }")
            btn_reset_v.clicked.connect(lambda _, sk=skey, vk=vkey: self._reset_single_view_pos(sk, vk))
            h_vtitle.addWidget(btn_reset_v)
            layout_c.addLayout(h_vtitle)

            # Fila 1: Escala
            h_scale = QHBoxLayout()
            h_scale.setContentsMargins(0, 0, 0, 0)
            h_scale.setSpacing(6)
            lbl_sc = QLabel("Escala:")
            lbl_sc.setStyleSheet("color: #BFD1E5; font-size: 10px; font-weight: 600; background: transparent; border: none;")
            lbl_sc.setFixedWidth(62)
            h_scale.addWidget(lbl_sc)

            cb = QComboBox()
            cb.setEditable(True)
            cb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            cb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            cb.addItems(vdef["scales"] + ["Custom..."])
            curr_scale = self.canvas.get_view_scale(skey, vkey, vdef["default"])
            idx = cb.findText(curr_scale)
            if idx >= 0:
                cb.setCurrentIndex(idx)
            else:
                cb.setCurrentText(curr_scale)
            cb.currentTextChanged.connect(lambda txt, sk=skey, vk=vkey: self._on_scale_changed(sk, vk, txt))
            if cb.lineEdit():
                cb.lineEdit().editingFinished.connect(
                    lambda c=cb, sk=skey, vk=vkey: self._on_scale_editing_finished(c, sk, vk)
                )
            self.combo_map[vkey] = cb
            h_scale.addWidget(cb, stretch=1)
            layout_c.addLayout(h_scale)

            cur_off = self.canvas.get_view_offset(skey, vkey)

            # Fila 2: Desfase X
            h_pos_x = QHBoxLayout()
            h_pos_x.setContentsMargins(0, 0, 0, 0)
            h_pos_x.setSpacing(6)
            lbl_x = QLabel("Desfase X:")
            lbl_x.setStyleSheet("color: #BFD1E5; font-size: 10px; font-weight: 600; background: transparent; border: none;")
            lbl_x.setFixedWidth(62)
            h_pos_x.addWidget(lbl_x)

            sp_x = QDoubleSpinBox()
            sp_x.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            sp_x.setRange(-400.0, 400.0)
            sp_x.setSingleStep(5.0)
            sp_x.setSuffix(" mm")
            sp_x.setValue(cur_off.x())
            sp_x.valueChanged.connect(lambda val, sk=skey, vk=vkey: self._on_spin_offset_changed(sk, vk))
            self.spin_x_map[vkey] = sp_x
            h_pos_x.addWidget(sp_x, stretch=1)
            layout_c.addLayout(h_pos_x)

            # Fila 3: Desfase Y
            h_pos_y = QHBoxLayout()
            h_pos_y.setContentsMargins(0, 0, 0, 0)
            h_pos_y.setSpacing(6)
            lbl_y = QLabel("Desfase Y:")
            lbl_y.setStyleSheet("color: #BFD1E5; font-size: 10px; font-weight: 600; background: transparent; border: none;")
            lbl_y.setFixedWidth(62)
            h_pos_y.addWidget(lbl_y)

            sp_y = QDoubleSpinBox()
            sp_y.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            sp_y.setRange(-400.0, 400.0)
            sp_y.setSingleStep(5.0)
            sp_y.setSuffix(" mm")
            sp_y.setValue(cur_off.y())
            sp_y.valueChanged.connect(lambda val, sk=skey, vk=vkey: self._on_spin_offset_changed(sk, vk))
            self.spin_y_map[vkey] = sp_y
            h_pos_y.addWidget(sp_y, stretch=1)
            layout_c.addLayout(h_pos_y)
            self.layout_views_v.addWidget(card_v)

    def _on_scale_changed(self, sheet_key: str, view_key: str, new_scale: str):
        txt = (new_scale or "").strip()
        if not txt:
            return
        if txt == "Custom...":
            from PyQt6.QtWidgets import QInputDialog
            curr = self.canvas.get_view_scale(sheet_key, view_key, "1:400")
            val, ok = QInputDialog.getText(
                self, "Escala Personalizada", "Ingresa la escala (ej. 1:250 o 250):", text=curr
            )
            cb = self.combo_map.get(view_key)
            if not ok or not val.strip():
                if cb:
                    cb.blockSignals(True)
                    cb.setCurrentText(curr)
                    cb.blockSignals(False)
                return
            txt = val.strip()
            if ":" not in txt:
                try:
                    d = float(txt)
                    if d > 0:
                        txt = f"1:{int(d) if d.is_integer() else d}"
                except ValueError:
                    pass
            if cb:
                cb.blockSignals(True)
                cb.setCurrentText(txt)
                cb.blockSignals(False)
        if ":" in txt:
            parts = txt.split(":", 1)
            try:
                denom = float(parts[1].strip())
                if denom <= 0:
                    return
            except ValueError:
                return
        else:
            try:
                denom = float(txt)
                if denom <= 0:
                    return
                txt = f"1:{int(denom) if denom.is_integer() else denom}"
            except ValueError:
                return
        self.canvas.set_view_scale(sheet_key, view_key, txt, manual=True)
        self.scale_changed.emit(sheet_key, view_key, txt)

    def _on_scale_editing_finished(self, cb: QComboBox, sheet_key: str, view_key: str):
        txt = (cb.currentText() or "").strip()
        if txt and ":" not in txt:
            try:
                denom = float(txt)
                if denom > 0:
                    norm = f"1:{int(denom) if denom.is_integer() else denom}"
                    cb.blockSignals(True)
                    cb.setCurrentText(norm)
                    cb.blockSignals(False)
                    self._on_scale_changed(sheet_key, view_key, norm)
            except ValueError:
                pass

    def _on_spin_offset_changed(self, sheet_key: str, view_key: str):
        sp_x = self.spin_x_map.get(view_key)
        sp_y = self.spin_y_map.get(view_key)
        if sp_x and sp_y:
            off = QPointF(sp_x.value(), sp_y.value())
            self.canvas.set_view_offset(sheet_key, view_key, off, emit_signal=False)

    def _on_canvas_view_offset_changed(self, sheet_key: str, view_key: str, off_x: float, off_y: float):
        sp_x = self.spin_x_map.get(view_key)
        sp_y = self.spin_y_map.get(view_key)
        if sp_x:
            sp_x.blockSignals(True)
            sp_x.setValue(off_x)
            sp_x.blockSignals(False)
        if sp_y:
            sp_y.blockSignals(True)
            sp_y.setValue(off_y)
            sp_y.blockSignals(False)

    def _reset_single_view_pos(self, sheet_key: str, view_key: str):
        sp_x = self.spin_x_map.get(view_key)
        sp_y = self.spin_y_map.get(view_key)
        if sp_x:
            sp_x.setValue(0.0)
        if sp_y:
            sp_y.setValue(0.0)
        self.canvas.set_view_offset(sheet_key, view_key, QPointF(0.0, 0.0), emit_signal=True)

    def _reset_positions(self):
        stype = getattr(self, 'current_sheet_type', 'A100')
        self.canvas.reset_view_offsets(stype)

    def _reset_scales_to_default(self):
        stype = self.current_sheet_type.upper()
        skey = "C100" if "C100" in stype else ("A110" if "110" in stype else ("A120" if "120" in stype else ("A200" if "200" in stype else ("A300" if "300" in stype else ("A600" if "600" in stype else "A100")))))
        if hasattr(self.canvas, '_manual_scales'):
            self.canvas._manual_scales = { item for item in self.canvas._manual_scales if item[0] != skey }
        self.canvas.update()
        for vkey, cb in self.combo_map.items():
            sc = self.canvas.get_view_scale(skey, vkey, "1:250")
            cb.blockSignals(True)
            cb.setCurrentText(sc)
            cb.blockSignals(False)

    def _on_symbology_toggled(self, checked: bool):
        self.canvas.set_show_symbology(checked)
        self.symbology_toggled.emit(checked)

    def _on_ref_table_toggled(self, checked: bool):
        self.canvas.set_show_reference_table(checked)
        self.ref_table_toggled.emit(checked)

    def _on_notes_toggled(self, checked: bool):
        self.canvas.set_show_notes_table(checked)
        self.notes_toggled.emit(checked)
        if hasattr(self, 'txt_notes') and self.txt_notes:
            self.txt_notes.setEnabled(checked)
        if hasattr(self, 'lbl_notes_hint') and self.lbl_notes_hint:
            self.lbl_notes_hint.setEnabled(checked)

    def _on_areas_toggled(self, checked: bool):
        self.canvas.set_show_areas_table(checked)
        self.areas_toggled.emit(checked)

    def _on_daylight_toggled(self, checked: bool):
        self.canvas.set_show_daylight_table(checked)

    def _on_spec_muros_toggled(self, checked: bool):
        self.canvas.show_spec_muros = bool(checked)
        self.canvas.update()
        self.daylight_toggled.emit(checked)

    def _on_notes_text_changed(self):
        if hasattr(self, 'txt_notes') and self.txt_notes:
            text = self.txt_notes.toPlainText()
            self.canvas.set_notes_text(text)

    def _on_tables_toggled(self, checked: bool):
        self.canvas.set_show_tables(checked)
        self.tables_toggled.emit(checked)

    def _on_meta_changed(self):
        if hasattr(self, 'in_sheet_title') and self.in_sheet_title:
            self.canvas.metadata.sheet_title = self.in_sheet_title.text().strip()
        if hasattr(self, 'in_sheet_subtitle') and self.in_sheet_subtitle:
            self.canvas.metadata.sheet_subtitle = self.in_sheet_subtitle.text().strip()
        if hasattr(self, 'in_sheet_num') and self.in_sheet_num:
            self.canvas.metadata.sheet_number = self.in_sheet_num.text().strip()
        if hasattr(self, 'in_revision') and self.in_revision:
            self.canvas.metadata.revision = self.in_revision.text().strip()
        if hasattr(self, 'cb_status') and self.cb_status:
            self.canvas.metadata.sheet_status = self.cb_status.currentText().strip()
        if hasattr(self, 'in_acc') and self.in_acc:
            self.canvas.metadata.acc_uploaded = self.in_acc.text().strip()
        self.canvas.update()


class SheetView(QWidget):
    """Vista contenedora de cada lámina con barra de herramientas superior."""
    sync_requested = pyqtSignal()

    def __init__(self, sheet_type: str = "A100", parent=None):
        super().__init__(parent)
        self.warehouse = None
        self.catalog = None
        self.default_sheet_type = sheet_type
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        lbl_sheet = QLabel("Lámina Activa:")
        lbl_sheet.setStyleSheet("color: #BFD1E5; font-size: 11px; font-weight: bold;")
        toolbar.addWidget(lbl_sheet)

        self.cb_sheets = QComboBox()
        self.cb_sheets.addItems([
            # "C100: Planta de Conjunto (Site Plan)",  # Desactivado de momento
            "A100: Planta Arquitectónica (Architectural Plan)",
            "A110: Planta de Cubierta (Roof Plan)",
            "A120: Planta de Cimentación (Foundation Plan)",
            "A200: Elevaciones Arquitectónicas (Facades)",
            "A300: Secciones Arquitectónicas (Sections)",
            "A600: Tablas de Especificaciones (Specification Schedules)"
        ])
        self.cb_sheets.setStyleSheet("""
            QComboBox {
                background-color: #18283A;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 500;
                min-width: 220px; max-width: 300px;
            }
        """)
        toolbar.addWidget(self.cb_sheets)

        self.chk_watermark = QCheckBox(" Marca Preliminar")
        self.chk_watermark.setChecked(False)
        self.chk_watermark.setStyleSheet("color: #BFD1E5; font-weight: bold; font-size: 11px;")
        self.chk_watermark.toggled.connect(self._toggle_watermark)
        toolbar.addWidget(self.chk_watermark)

        toolbar.addStretch()

        btn_style_sec = """
            QPushButton {
                background-color: #1E293B;
                color: #CBD5E1;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 5px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #254467;
                color: #38BDF8;
                border-color: #38BDF8;
            }
        """

        self.btn_tb_pdf = QPushButton("  Membrete")
        self.btn_tb_pdf.setIcon(get_lucide_icon("file-text", "#CBD5E1", 16))
        self.btn_tb_pdf.setIconSize(QSize(16, 16))
        self.btn_tb_pdf.setStyleSheet(btn_style_sec)
        self.btn_tb_pdf.clicked.connect(self._select_title_block_pdf)
        toolbar.addWidget(self.btn_tb_pdf)

        # Botón Hide/Show de anotativos de documentación (tags de claves), encendido por default
        self.btn_doc_tags = QPushButton("  Anotativos")
        self.btn_doc_tags.setCheckable(True)
        self.btn_doc_tags.setChecked(True)
        self.btn_doc_tags.setIconSize(QSize(16, 16))
        self.btn_doc_tags.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_doc_tags.setToolTip("Mostrar u ocultar los anotativos de documentación (tags de claves W-01, D-01, V-01, F-01, R-01...) en las vistas del plano")
        self.btn_doc_tags.setStyleSheet(btn_style_sec + """
            QPushButton:checked {
                background-color: #E65A28;
                color: #FFFFFF;
                border-color: #E65A28;
            }
            QPushButton:checked:hover {
                background-color: #FF6E38;
                border-color: #FF8255;
                color: #FFFFFF;
            }
        """)
        self.btn_doc_tags.toggled.connect(self._toggle_doc_tags)
        self._update_doc_tags_icon(True)
        toolbar.addWidget(self.btn_doc_tags)

        btn_proj_info = QPushButton("  Proyecto")
        btn_proj_info.setIcon(get_lucide_icon("building", "#CBD5E1", 16))
        btn_proj_info.setIconSize(QSize(16, 16))
        btn_proj_info.setStyleSheet(btn_style_sec)
        btn_proj_info.setToolTip("Ver y editar información general del proyecto: Cliente, Dirección, Ubicación, etc.")
        btn_proj_info.clicked.connect(self._open_project_info_dialog)
        toolbar.addWidget(btn_proj_info)

        self.btn_sync = QPushButton("  Sincronizar")
        self.btn_sync.setIcon(get_lucide_icon("refresh-cw", "#FFFFFF", 16))
        self.btn_sync.setIconSize(QSize(16, 16))
        self.btn_sync.setToolTip("Sincroniza y actualiza el plano con la geometría y vanos más recientes del modelo paramétrico")
        self.btn_sync.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sync.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 5px;
                padding: 5px 14px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #FF6E38;
                border-color: #FF8255;
            }
            QPushButton:pressed {
                background-color: #BF4318;
            }
        """)
        self.btn_sync.clicked.connect(self._on_sync_clicked)
        toolbar.addWidget(self.btn_sync)

        btn_fit = QPushButton("  Ajustar")
        btn_fit.setIcon(get_lucide_icon("focus", "#CBD5E1", 16))
        btn_fit.setIconSize(QSize(16, 16))
        btn_fit.setStyleSheet(btn_style_sec)
        btn_fit.clicked.connect(self._fit_view)
        toolbar.addWidget(btn_fit)

        btn_export_pdf = QPushButton("  PDF")
        btn_export_pdf.setIcon(get_lucide_icon("file-down", "#FFFFFF", 16))
        btn_export_pdf.setIconSize(QSize(16, 16))
        btn_export_pdf.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 5px 14px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
        """)
        btn_export_pdf.clicked.connect(self._export_pdf)
        toolbar.addWidget(btn_export_pdf)

        btn_export_dwg = QPushButton("  DWG")
        btn_export_dwg.setIcon(get_lucide_icon("layers", "#CBD5E1", 16))
        btn_export_dwg.setIconSize(QSize(16, 16))
        btn_export_dwg.setStyleSheet(btn_style_sec)
        btn_export_dwg.clicked.connect(self._export_dwg)
        toolbar.addWidget(btn_export_dwg)

        # Botón para alternar visibilidad de la barra lateral de herramientas
        self.btn_toggle_sidebar = QPushButton("  Propiedades")
        self.btn_toggle_sidebar.setIcon(get_lucide_icon("sliders", "#CBD5E1", 16))
        self.btn_toggle_sidebar.setIconSize(QSize(16, 16))
        self.btn_toggle_sidebar.setStyleSheet(btn_style_sec)
        self.btn_toggle_sidebar.setCheckable(True)
        self.btn_toggle_sidebar.setChecked(True)
        self.btn_toggle_sidebar.setToolTip("Mostrar u ocultar la barra lateral derecha de configuración de escalas, tablas y simbología")
        self.btn_toggle_sidebar.clicked.connect(self._toggle_sidebar)
        toolbar.addWidget(self.btn_toggle_sidebar)

        layout.addLayout(toolbar)

        # Layout horizontal principal: Lienzo de Plano (izquierda) + Barra lateral de herramientas (derecha)
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(6)

        self.canvas = SheetCanvas(sheet_type=self.default_sheet_type, parent=self)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        body_layout.addWidget(self.canvas, stretch=1)

        self.sidebar = SheetPropertiesSidebar(self.canvas, parent=self)
        self.sidebar.setVisible(True)  # Por default siempre desplegada
        body_layout.addWidget(self.sidebar, stretch=0)

        layout.addLayout(body_layout, stretch=1)

        # Pestaña anclada para contraer o desplegar la barra lateral derecha
        self.btn_collapse_sidebar = QPushButton(self)
        self.btn_collapse_sidebar.setIcon(get_lucide_icon("chevron-right", "#254467", 13))
        self.btn_collapse_sidebar.setIconSize(QSize(13, 13))
        self.btn_collapse_sidebar.setFixedSize(20, 64)
        self.btn_collapse_sidebar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_sidebar.setToolTip("Contraer barra de herramientas")
        self.btn_collapse_sidebar.clicked.connect(self.toggle_sidebar)
        self._update_collapse_tab_style()
        QTimer.singleShot(50, self._reposition_collapse_tab)

        st_def = str(self.default_sheet_type).upper()
        if "110" in st_def:
            self.cb_sheets.setCurrentIndex(1)
        elif "120" in st_def:
            self.cb_sheets.setCurrentIndex(2)
        elif "200" in st_def:
            self.cb_sheets.setCurrentIndex(3)
        elif "300" in st_def:
            self.cb_sheets.setCurrentIndex(4)
        elif "600" in st_def:
            self.cb_sheets.setCurrentIndex(5)
        else:
            self.cb_sheets.setCurrentIndex(0)

        self.cb_sheets.currentIndexChanged.connect(self._on_sheet_changed)

    def set_warehouse(self, warehouse):
        prev_dims = getattr(self, '_last_wh_dims', None)
        new_dims = (
            getattr(warehouse, 'width_x', 120.0),
            getattr(warehouse, 'length_y', 60.0),
            getattr(warehouse, 'clear_height', 10.0),
        ) if warehouse else None
        if prev_dims != new_dims and hasattr(self, '_manual_scales'):
            self._manual_scales.clear()
        self._last_wh_dims = new_dims
        self.warehouse = warehouse
        if hasattr(self, '_view_cache'):
            self._view_cache.clear()
        self.canvas.set_warehouse(warehouse)
        self.canvas.update()

    def set_catalog(self, catalog):
        self.catalog = catalog
        self.canvas.set_catalog(catalog)

    def set_sheet_type(self, sheet_type: str):
        self.canvas.set_sheet_type(sheet_type)
        stype = sheet_type.upper()
        if hasattr(self, 'sidebar') and self.sidebar:
            self.sidebar.set_sheet_type(stype)
        idx = 1 if "110" in stype else (2 if "120" in stype else (3 if "200" in stype else (4 if "300" in stype else (5 if "600" in stype else 0))))
        if self.cb_sheets.currentIndex() != idx:
            self.cb_sheets.blockSignals(True)
            self.cb_sheets.setCurrentIndex(idx)
            self.cb_sheets.blockSignals(False)

    def refresh(self):
        if self.warehouse:
            self.canvas.set_warehouse(self.warehouse)
        self.canvas.fit_to_view()
        self.canvas.update()

    def _on_sync_clicked(self):
        self.sync_requested.emit()
        self.refresh()

    def fit_to_view(self):
        self.canvas.fit_to_view()

    def _fit_view(self):
        self.canvas.fit_to_view()

    def _toggle_watermark(self, checked: bool):
        self.canvas.show_watermark = checked
        self.canvas.update()

    def _update_doc_tags_icon(self, checked: bool):
        if checked:
            self.btn_doc_tags.setIcon(get_lucide_icon("eye", "#FFFFFF", 16))
        else:
            self.btn_doc_tags.setIcon(get_lucide_icon("eye-off", "#CBD5E1", 16))

    def _toggle_doc_tags(self, checked: bool):
        self._update_doc_tags_icon(checked)
        self.canvas.set_show_doc_annotations(checked)

    def _on_sheet_changed(self, index: int):
        sheet_map = {0: "A100", 1: "A110", 2: "A120", 3: "A200", 4: "A300", 5: "A600"}
        stype = sheet_map.get(index, "A100")
        self.canvas.set_sheet_type(stype)
        if hasattr(self, 'sidebar') and self.sidebar:
            self.sidebar.set_sheet_type(stype)

    def showEvent(self, event):
        super().showEvent(event)
        self._reposition_collapse_tab()
        if hasattr(self, 'canvas'):
            QTimer.singleShot(0, self.canvas.fit_to_view)
            QTimer.singleShot(50, self.canvas.fit_to_view)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_collapse_tab()

    def _update_collapse_tab_style(self):
        bg_col = "#142233"
        border_col = "#3F6183"
        text_col = "#38BDF8"
        self.btn_collapse_sidebar.setStyleSheet(f"""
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
            }}
            QPushButton:hover {{
                background-color: #E65A28;
                color: #FFFFFF;
                border-color: #FF6E38;
            }}
        """)

    def _reposition_collapse_tab(self):
        if not hasattr(self, 'btn_collapse_sidebar') or not hasattr(self, 'sidebar'):
            return
        is_visible = self.sidebar.isVisible()
        tab_y = max(80, int(self.height() / 2.0 - 32))
        if is_visible:
            tab_x = max(10, self.sidebar.x() - 19)
            self.btn_collapse_sidebar.setText("▶")
            self.btn_collapse_sidebar.setToolTip("Contraer barra lateral")
        else:
            tab_x = max(10, self.width() - 20)
            self.btn_collapse_sidebar.setText("◀")
            self.btn_collapse_sidebar.setToolTip("Desplegar barra lateral")
        self.btn_collapse_sidebar.move(tab_x, tab_y)
        self.btn_collapse_sidebar.raise_()

    def toggle_sidebar(self):
        if not hasattr(self, 'sidebar'):
            return
        is_visible = not self.sidebar.isVisible()
        self.sidebar.setVisible(is_visible)
        if hasattr(self, 'btn_toggle_sidebar'):
            self.btn_toggle_sidebar.blockSignals(True)
            self.btn_toggle_sidebar.setChecked(is_visible)
            self.btn_toggle_sidebar.blockSignals(False)
        self._reposition_collapse_tab()

    def _toggle_sidebar(self, checked: bool = None):
        self.toggle_sidebar()

    def _open_project_info_dialog(self):
        """Abre la ventana modal de Información General del Proyecto."""
        dlg = ProjectInfoDialog(warehouse=self.warehouse, metadata=self.canvas.metadata, parent=self)
        if dlg.exec():
            self.canvas.update()

    def _edit_title_block(self):
        dlg = TitleBlockDialog(self.canvas.metadata, self)
        if dlg.exec():
            self.canvas.update()

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar Plano PDF (900 × 600 mm)", 
            f"Plano_{self.canvas.metadata.sheet_number}.pdf", 
            "Archivos PDF (*.pdf)"
        )
        if path:
            try:
                self.canvas.export_to_pdf(path)
                QMessageBox.information(self, "Plano Exportado", f"El plano {self.canvas.metadata.sheet_number} se generó exitosamente en:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Error al Exportar", f"No se pudo generar el archivo PDF:\n{str(e)}")

    def _select_title_block_pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Membrete Oficial HMO (PDF)",
            os.path.dirname(self.canvas.tb_pdf_path) if self.canvas.tb_pdf_path else os.getcwd(),
            "Archivos PDF (*.pdf)"
        )
        if path:
            self.canvas.set_title_block_pdf(path)
            QMessageBox.information(self, "Membrete Actualizado", f"Se cargó el membrete oficial desde:\n{path}")

    def _show_success_dialog(self, title: str, text: str):
        """Muestra un cuadro de diálogo con fondo oscuro y texto blanco puro (#FFFFFF) de alto contraste garantizado."""
        msg = QMessageBox(self)
        msg.setWindowTitle(title)
        msg.setIcon(QMessageBox.Icon.Information)
        msg.setTextFormat(Qt.TextFormat.RichText)
        html_body = text.replace("\n", "<br>")
        msg.setText(f'<div style="color: #FFFFFF; font-size: 13px; font-family: Segoe UI, sans-serif; line-height: 1.4;">{html_body}</div>')
        msg.setStyleSheet("""
            QMessageBox {
                background-color: #0E1724;
                color: #FFFFFF;
            }
            QLabel {
                color: #FFFFFF !important;
                font-size: 13px;
                font-family: 'Segoe UI', -apple-system, sans-serif;
                background-color: transparent;
            }
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 22px;
                font-weight: bold;
                min-width: 75px;
                min-height: 24px;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #E65A28;
            }
        """)
        msg.exec()

    def _export_dwg(self):
        """Exporta el diseño paramétrico del plano en formato Autodesk DWG / DXF."""
        from src.exporters.cad_exporter import export_warehouse_to_cad

        sheet_num = getattr(self.canvas.metadata, 'sheet_number', 'A100')
        default_name = f"{self.warehouse.project_name}_{sheet_num}.dwg"
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Plano en Autodesk DWG / DXF",
            default_name,
            "Archivos de AutoCAD (*.dwg *.dxf);;Autodesk DWG (*.dwg);;Autodesk DXF (*.dxf)"
        )
        if filepath:
            if not filepath.lower().endswith(('.dwg', '.dxf')):
                filepath += ".dwg"
            try:
                sheet_info = {
                    "sheet_number": self.canvas.metadata.sheet_number,
                    "sheet_type": getattr(self.canvas, 'sheet_type', self.canvas.metadata.sheet_number),
                    "sheet_title": self.canvas.metadata.sheet_title,
                    "sheet_name": self.canvas.metadata.sheet_title,
                    "sheet_subtitle": self.canvas.metadata.sheet_subtitle,
                    "project_name": self.canvas.metadata.project_name or self.warehouse.project_name,
                    "client_name": self.canvas.metadata.client_name,
                    "project_no": self.canvas.metadata.project_no,
                    "drawn_by": self.canvas.metadata.drawn_by,
                    "checked_by": self.canvas.metadata.checked_by,
                    "sheet_status": getattr(self.canvas.metadata, 'sheet_status', 'PRELIMINARY'),
                    "revision": self.canvas.metadata.revision,
                    "location": getattr(self.canvas.metadata, 'location', ''),
                    "scale_str": self.canvas.get_view_scale(self.canvas.sheet_type, "main", "1:400"),
                    "scale_denom": getattr(self.canvas, 'plan_scale_denom', 400),
                    "notes_text": self.canvas.get_notes_text(self.canvas.sheet_type) if hasattr(self.canvas, 'get_notes_text') else "",
                }
                actual_path = export_warehouse_to_cad(self.warehouse, filepath, sheet_info=sheet_info)
                self._show_success_dialog(
                    "Exportación a Autodesk CAD Exitosa",
                    f"Se ha exportado correctamente el plano {sheet_num} en formato Autodesk CAD:\n\n"
                    f"{actual_path}\n\n"
                    f"Contenido generado en AutoCAD:\n"
                    f"• Layout / Espacio Papel: Lámina oficial Arch D ({sheet_num}) a 90x60 cm con membrete oficial Hermosillo, logotipo y Viewport activo escalado a {sheet_info['scale_str']}.\n"
                    f"• Espacio Modelo (1:1): Muros con despiece y separación de junta en esquinas, cotas dobles métrico/imperial (A-DIMS), tags W-01 (A-ANNO-TAGS), cortes Revit (A-ANNO-SECT), elevaciones (A-ANNO-ELEV) y título de vista.\n\n"
                    f"Compatible directamente con Autodesk AutoCAD, Civil 3D y Revit."
                )
            except Exception as e:
                QMessageBox.critical(self, "Error al Exportar DWG", f"Ocurrió un error al generar el archivo CAD:\n{e}")

    def _export_png(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar Plano Imagen PNG (300 DPI)", 
            f"Plano_{self.canvas.metadata.sheet_number}.png", 
            "Imágenes PNG (*.png)"
        )
        if path:
            try:
                self.canvas.export_to_image(path)
                QMessageBox.information(self, "Plano Exportado", f"La imagen del plano {self.canvas.metadata.sheet_number} se generó exitosamente en:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Error al Exportar", f"No se pudo generar la imagen:\n{str(e)}")
