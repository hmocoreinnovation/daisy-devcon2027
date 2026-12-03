# -*- coding: utf-8 -*-
"""
Módulo de Cuantificaciones BIM (Material Takeoff & Quantities)
Calcula y visualiza en tiempo real las cantidades de obra, materiales,
piezas, superficies y volúmenes de la nave industrial modelada,
organizados y separados detalladamente por CATEGORÍA BIM:
Cimentación, Terracerías, Firmes de Concreto, Muros, Estructura, Cubierta, etc.
"""

import math
import csv
from typing import Dict, Any, List, Optional, Tuple
from src.ui.lucide_icons import get_lucide_icon
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QMessageBox, QFrame, QLineEdit, QComboBox, QScrollArea,
    QMenu, QCheckBox, QWidgetAction
)
from PyQt6.QtCore import QSize, Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QBrush, QCursor

from src.models.warehouse_data import WarehouseModel
from src.exporters.budget_exporter import export_budget_to_excel

CATEGORY_ORDER = [
    "Cimentación y Subestructura",
    "Terracerías y Mejoramiento de Suelo",
    "Firmes y Pavimentos de Concreto",
    "Muros Perimetrales (Paneles)",
    "Estructura Metálica Vertical",
    "Estructura de Cubierta (Marcos & Joists)",
    "Cubierta y Aislamiento",
    "Iluminación Cenital (Skylights & Domos)",
    "Drenaje Pluvial (Canalones & BAP)",
    "Vanos, Puertas & Andenes"
]


def parse_family_and_type(raw: str) -> Tuple[str, str]:
    """Separa una cadena 'Familia: Tipo' en su Familia y Tipo de Familia correspondientes."""
    if not raw:
        return ("Estándar", "Estándar")
    raw = str(raw).strip()
    if ":" in raw:
        parts = raw.split(":", 1)
        fam = parts[0].strip()
        typ = parts[1].strip()
        return (fam, typ)
    return (raw, raw)


class QuantitiesView(QWidget):
    """
    Vista detallada de Cuantificaciones BIM con KPIs ejecutivos,
    desglose estructurado y separado por CATEGORÍAS BIM (Cimentación, Estructura, Muros, etc.),
    resaltado sincronizado con la vista 3D previa y exportación a CSV y Excel (.xlsx).
    """
    concept_selected = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.warehouse: Optional[WarehouseModel] = None
        self._raw_data: List[Dict[str, Any]] = []
        self.is_light: bool = True
        self._is_populating_filters: bool = False
        self._expanded_categories: set[str] = set()  # Por default, categorías contraídas
        # Definición y estado de visibilidad de columnas (0 a 7).
        # Por default están apagadas: Tipo de Familia (1), Familia BIM (2) y Categoría BIM (3).
        self._column_defs: List[Tuple[int, str, bool]] = [
            (0, "Elemento / Componente", True),
            (1, "Tipo de Familia (Type)", False),
            (2, "Familia BIM (Family)", False),
            (3, "Categoría BIM", False),
            (4, "Especificación / Dimensiones", True),
            (5, "Cant.", True),
            (6, "Unidad", True),
            (7, "Total Métrica", True),
        ]
        self._visible_columns: Dict[int, bool] = {
            col_idx: default_vis for col_idx, _, default_vis in self._column_defs
        }
        self._init_ui()

    def set_warehouse(self, warehouse: WarehouseModel):
        self.warehouse = warehouse
        self.update_quantities()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # -------------------------------------------------------------
        # 1. ENCABEZADO Y ACCIONES
        # -------------------------------------------------------------
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.lbl_title = QLabel("Cuantificación BIM y Estimación de Materiales")
        self.lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #0F172A;")
        self.lbl_subtitle = QLabel("Cómputo métrico separado por Categorías BIM, volumetría y despiece cuantitativo integral en tiempo real.")
        self.lbl_subtitle.setStyleSheet("font-size: 12px; color: #64748B;")
        title_box.addWidget(self.lbl_title)
        title_box.addWidget(self.lbl_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Botón Recalcular
        self.btn_refresh = QPushButton("  Recalcular")
        self.btn_refresh.setIcon(get_lucide_icon("refresh-cw", "#475569", 16))
        self.btn_refresh.setIconSize(QSize(16, 16))
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #F1F5F9;
                color: #334155;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #E2E8F0;
                color: #0F172A;
            }
        """)
        self.btn_refresh.clicked.connect(self.update_quantities)
        header_layout.addWidget(self.btn_refresh)

        # Botón Exportar CSV
        self.btn_export = QPushButton("  Exportar CSV")
        self.btn_export.setIcon(get_lucide_icon("download", "#FFFFFF", 16))
        self.btn_export.setIconSize(QSize(16, 16))
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.setStyleSheet("""
            QPushButton {
                background-color: #0284C7;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0369A1;
            }
        """)
        self.btn_export.clicked.connect(self._export_to_csv)
        header_layout.addWidget(self.btn_export)

        # Botón Exportar Excel (.xlsx)
        self.btn_export_excel = QPushButton("  Exportar Presupuesto (.xlsx)")
        self.btn_export_excel.setIcon(get_lucide_icon("download", "#FFFFFF", 16))
        self.btn_export_excel.setIconSize(QSize(16, 16))
        self.btn_export_excel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_excel.setStyleSheet("""
            QPushButton {
                background-color: #10B981;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #059669;
            }
        """)
        self.btn_export_excel.clicked.connect(self._export_to_excel)
        header_layout.addWidget(self.btn_export_excel)

        main_layout.addLayout(header_layout)

        # -------------------------------------------------------------
        # 2. TARJETAS KPI (Resumen Ejecutivo de 8 Indicadores Clave)
        # -------------------------------------------------------------
        self.kpi_scroll = QScrollArea()
        self.kpi_scroll.setWidgetResizable(True)
        self.kpi_scroll.setFixedHeight(76)
        self.kpi_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.kpi_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.kpi_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        kpi_container = QWidget()
        self.kpi_layout = QHBoxLayout(kpi_container)
        self.kpi_layout.setContentsMargins(0, 0, 0, 0)
        self.kpi_layout.setSpacing(8)

        self.card_area = self._create_kpi_card("Superficie Huella", "0.00 m²", "0.00 ft²", "#0284c7")
        self.card_firmes = self._create_kpi_card("Firmes Modelados", "0 pz", "0.00 m² losa", "#06b6d4")
        self.card_ciment = self._create_kpi_card("Cimentación", "0 pz", "0.00 m³ zapatas", "#6366f1")
        self.card_walls = self._create_kpi_card("Paneles Muro", "0 pz", "0.00 m² concreto", "#64748b")
        self.card_columns = self._create_kpi_card("Columnas & Placas", "0 pz", "Estructura vertical", "#10b981")
        self.card_roof_struct = self._create_kpi_card("Marcos & Joists", "0 ml", "Estructura cubierta", "#8b5cf6")
        self.card_roof = self._create_kpi_card("Cubierta & Domos", "0.00 m²", "KR-18 + Skylights", "#ec4899")
        self.card_openings = self._create_kpi_card("Vanos & Andenes", "0 pz", "Puertas / Docks", "#f59e0b")

        self.kpi_layout.addWidget(self.card_area)
        self.kpi_layout.addWidget(self.card_firmes)
        self.kpi_layout.addWidget(self.card_ciment)
        self.kpi_layout.addWidget(self.card_walls)
        self.kpi_layout.addWidget(self.card_columns)
        self.kpi_layout.addWidget(self.card_roof_struct)
        self.kpi_layout.addWidget(self.card_roof)
        self.kpi_layout.addWidget(self.card_openings)

        self.kpi_scroll.setWidget(kpi_container)
        main_layout.addWidget(self.kpi_scroll)

        # -------------------------------------------------------------
        # 3. BARRA DE FILTROS (Por Categoría y Búsqueda)
        # -------------------------------------------------------------
        self.filter_frame = QFrame()
        filter_bar = QHBoxLayout(self.filter_frame)
        filter_bar.setContentsMargins(0, 2, 0, 2)
        filter_bar.setSpacing(10)

        self.lbl_filter_cat = QLabel("Filtrar Categoría:")
        self.lbl_filter_cat.setStyleSheet("color: #475569; font-weight: 600; font-size: 12px;")
        filter_bar.addWidget(self.lbl_filter_cat)

        self.cb_filter_cat = QComboBox()
        self.cb_filter_cat.addItems(["Todas las Categorías (Ver Todo)"] + CATEGORY_ORDER)
        self.cb_filter_cat.setMinimumWidth(260)
        self.cb_filter_cat.currentIndexChanged.connect(self._on_filter_changed)
        filter_bar.addWidget(self.cb_filter_cat)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Buscar por elemento, especificación, tipo o familia...")
        self.txt_search.textChanged.connect(self._on_filter_changed)
        filter_bar.addWidget(self.txt_search)

        self.btn_collapse_all = QPushButton("  Contraer Todo")
        self.btn_collapse_all.setIcon(get_lucide_icon("folder-closed", "#64748B", 14))
        self.btn_collapse_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_all.clicked.connect(self._collapse_all)
        filter_bar.addWidget(self.btn_collapse_all)

        self.btn_expand_all = QPushButton("  Desplegar Todo")
        self.btn_expand_all.setIcon(get_lucide_icon("folder-open", "#64748B", 14))
        self.btn_expand_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_expand_all.clicked.connect(self._expand_all)
        filter_bar.addWidget(self.btn_expand_all)

        self.btn_config_cols = QPushButton("  Columnas")
        self.btn_config_cols.setIcon(get_lucide_icon("settings", "#E65A28", 14))
        self.btn_config_cols.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_config_cols.setToolTip("Prender o apagar columnas de las cuantificaciones")
        self.btn_config_cols.clicked.connect(lambda: self._show_columns_config_menu())
        filter_bar.addWidget(self.btn_config_cols)

        main_layout.addWidget(self.filter_frame)

        # -------------------------------------------------------------
        # 4. TABLA DE CUANTIFICACIONES BIM SEPARADA POR CATEGORÍAS
        # -------------------------------------------------------------
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Elemento / Componente",
            "Tipo de Familia (Type)",
            "Familia BIM (Family)",
            "Categoría BIM",
            "Especificación / Dimensiones",
            "Cant.",
            "Unidad",
            "Total Métrica",
            ""
        ])
        cfg_header_item = QTableWidgetItem("")
        cfg_header_item.setIcon(get_lucide_icon("settings", "#E65A28", 16))
        cfg_header_item.setToolTip("Configuración de columnas: click para prender o apagar columnas")
        cfg_header_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setHorizontalHeaderItem(8, cfg_header_item)

        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().sectionClicked.connect(self._on_header_section_clicked)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        # Generous column widths so text and numbers breathe comfortably
        self.table.setColumnWidth(0, 260)  # Elemento / Componente
        self.table.setColumnWidth(1, 220)  # Tipo de Familia
        self.table.setColumnWidth(2, 210)  # Familia BIM
        self.table.setColumnWidth(3, 165)  # Categoría
        self.table.setColumnWidth(4, 310)  # Especificación / Dimensiones
        self.table.setColumnWidth(5, 75)   # Cant.
        self.table.setColumnWidth(6, 70)   # Unidad
        self.table.setColumnWidth(7, 220)  # Total Métrica
        self.table.setColumnWidth(8, 44)   # Columna de Configuración (⚙)
        self._apply_column_visibility()
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.table.cellClicked.connect(self._on_table_cell_clicked)

        main_layout.addWidget(self.table, stretch=1)

        self._apply_theme()

    def _create_kpi_card(self, title: str, main_val: str, sub_val: str, accent_color: str) -> QFrame:
        card = QFrame()
        card.accent_color = accent_color
        card.setMinimumWidth(150)
        l = QVBoxLayout(card)
        l.setContentsMargins(10, 6, 10, 6)
        l.setSpacing(2)

        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 10px; color: #64748B; font-weight: 600; text-transform: uppercase;")
        lbl_m = QLabel(main_val)
        lbl_m.setStyleSheet("font-size: 15px; font-weight: bold; color: #0F172A;")
        lbl_s = QLabel(sub_val)
        lbl_s.setStyleSheet("font-size: 10px; color: #94A3B8;")

        l.addWidget(lbl_t)
        l.addWidget(lbl_m)
        l.addWidget(lbl_s)

        card.lbl_title = lbl_t
        card.lbl_main = lbl_m
        card.lbl_sub = lbl_s
        return card

    def _apply_theme(self):
        """Aplica la paleta de colores coherente según el tema activo (Light o Dark)."""
        all_cards = [
            self.card_area, self.card_firmes, self.card_ciment, self.card_walls,
            self.card_columns, self.card_roof_struct, self.card_roof, self.card_openings
        ]
        if self.is_light:
            self.lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #0F172A;")
            self.lbl_subtitle.setStyleSheet("font-size: 12px; color: #64748B;")
            self.lbl_filter_cat.setStyleSheet("color: #475569; font-weight: 600; font-size: 12px;")
            self.btn_refresh.setStyleSheet("""
                QPushButton {
                    background-color: #F1F5F9;
                    color: #334155;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #E2E8F0;
                    color: #0F172A;
                }
            """)
            combo_style = """
                QComboBox {
                    background-color: #FFFFFF;
                    color: #0F172A;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 4px 10px;
                }
                QComboBox QAbstractItemView {
                    background-color: #FFFFFF;
                    color: #0F172A;
                    selection-background-color: #0284C7;
                    selection-color: #FFFFFF;
                }
            """
            self.cb_filter_cat.setStyleSheet(combo_style)
            self.txt_search.setStyleSheet("""
                QLineEdit {
                    background-color: #FFFFFF;
                    color: #0F172A;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 4px 10px;
                }
            """)
            btn_filter_style = """
                QPushButton {
                    background-color: #FFFFFF;
                    color: #475569;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #F1F5F9;
                    color: #0F172A;
                }
            """
            self.btn_collapse_all.setStyleSheet(btn_filter_style)
            self.btn_expand_all.setStyleSheet(btn_filter_style)
            if hasattr(self, "btn_config_cols"):
                self.btn_config_cols.setStyleSheet(btn_filter_style)
            self.table.setStyleSheet("""
                QTableWidget {
                    background-color: #FFFFFF;
                    alternate-background-color: #F8FAFC;
                    color: #0F172A;
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                    gridline-color: #E2E8F0;
                    selection-background-color: #E0F2FE;
                    selection-color: #0369A1;
                }
                QTableWidget::item {
                    padding: 5px 8px;
                }
                QHeaderView::section {
                    background-color: #F1F5F9;
                    color: #334155;
                    font-weight: bold;
                    border: none;
                    border-bottom: 2px solid #CBD5E1;
                    padding: 8px;
                }
                QScrollBar:vertical {
                    border: none;
                    background: #F1F5F9;
                    width: 12px;
                    margin: 0px;
                    border-radius: 6px;
                }
                QScrollBar::handle:vertical {
                    background: #94A3B8;
                    min-height: 24px;
                    border-radius: 6px;
                }
                QScrollBar::handle:vertical:hover {
                    background: #64748B;
                }
                QScrollBar:horizontal {
                    border: none;
                    background: #F1F5F9;
                    height: 12px;
                    margin: 0px;
                    border-radius: 6px;
                }
                QScrollBar::handle:horizontal {
                    background: #94A3B8;
                    min-width: 24px;
                    border-radius: 6px;
                }
                QScrollBar::handle:horizontal:hover {
                    background: #64748B;
                }
            """)
            for card in all_cards:
                card.setStyleSheet(f"""
                    QFrame {{
                        background-color: #FFFFFF;
                        border-left: 4px solid {card.accent_color};
                        border-radius: 6px;
                        border-top: 1px solid #E2E8F0;
                        border-right: 1px solid #E2E8F0;
                        border-bottom: 1px solid #E2E8F0;
                    }}
                """)
                card.lbl_title.setStyleSheet("font-size: 10px; color: #64748B; font-weight: 600; text-transform: uppercase;")
                card.lbl_main.setStyleSheet("font-size: 15px; font-weight: bold; color: #0F172A;")
                card.lbl_sub.setStyleSheet("font-size: 10px; color: #94A3B8;")
        else:
            self.lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #F1F5F9;")
            self.lbl_subtitle.setStyleSheet("font-size: 12px; color: #94A3B8;")
            self.lbl_filter_cat.setStyleSheet("color: #94A3B8; font-weight: 600; font-size: 12px;")
            self.btn_refresh.setStyleSheet("""
                QPushButton {
                    background-color: #1E293B;
                    color: #CBD5E1;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #334155;
                    color: #FFFFFF;
                }
            """)
            combo_style = """
                QComboBox {
                    background-color: #1E293B;
                    color: #F1F5F9;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 4px 10px;
                }
                QComboBox QAbstractItemView {
                    background-color: #1E293B;
                    color: #F1F5F9;
                    selection-background-color: #0284C7;
                    selection-color: #FFFFFF;
                }
            """
            self.cb_filter_cat.setStyleSheet(combo_style)
            self.txt_search.setStyleSheet("""
                QLineEdit {
                    background-color: #1E293B;
                    color: #F1F5F9;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 4px 10px;
                }
            """)
            btn_filter_style_dark = """
                QPushButton {
                    background-color: #1E293B;
                    color: #94A3B8;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #334155;
                    color: #FFFFFF;
                }
            """
            self.btn_collapse_all.setStyleSheet(btn_filter_style_dark)
            self.btn_expand_all.setStyleSheet(btn_filter_style_dark)
            if hasattr(self, "btn_config_cols"):
                self.btn_config_cols.setStyleSheet(btn_filter_style_dark)
            self.table.setStyleSheet("""
                QTableWidget {
                    background-color: #0F172A;
                    alternate-background-color: #1E293B;
                    color: #F8FAFC;
                    border: 1px solid #334155;
                    border-radius: 8px;
                    gridline-color: #334155;
                    selection-background-color: #0284c7;
                    selection-color: #FFFFFF;
                }
                QTableWidget::item {
                    padding: 5px 8px;
                }
                QHeaderView::section {
                    background-color: #1E293B;
                    color: #94A3B8;
                    font-weight: bold;
                    border: none;
                    border-bottom: 2px solid #334155;
                    padding: 8px;
                }
                QScrollBar:vertical {
                    border: none;
                    background: #1E293B;
                    width: 12px;
                    margin: 0px;
                    border-radius: 6px;
                }
                QScrollBar::handle:vertical {
                    background: #475569;
                    min-height: 24px;
                    border-radius: 6px;
                }
                QScrollBar::handle:vertical:hover {
                    background: #64748B;
                }
                QScrollBar:horizontal {
                    border: none;
                    background: #1E293B;
                    height: 12px;
                    margin: 0px;
                    border-radius: 6px;
                }
                QScrollBar::handle:horizontal {
                    background: #475569;
                    min-width: 24px;
                    border-radius: 6px;
                }
                QScrollBar::handle:horizontal:hover {
                    background: #64748B;
                }
            """)
            for card in all_cards:
                card.setStyleSheet(f"""
                    QFrame {{
                        background-color: #1E293B;
                        border-left: 4px solid {card.accent_color};
                        border-radius: 6px;
                    }}
                """)
                card.lbl_title.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: 600; text-transform: uppercase;")
                card.lbl_main.setStyleSheet("font-size: 15px; font-weight: bold; color: #F8FAFC;")
                card.lbl_sub.setStyleSheet("font-size: 10px; color: #64748B;")

    def _on_filter_changed(self):
        """Disparado cuando cambia cualquier filtro de la interfaz."""
        if not self._is_populating_filters:
            self._render_table()

    def _emit_highlight_for_row(self, row: int):
        """Construye y emite el concepto de resaltado 3D para la fila indicada."""
        if row < 0:
            self.concept_selected.emit("", "")
            return

        item = self.table.item(row, 0)
        data = item.data(Qt.ItemDataRole.UserRole) if item else None

        if data and isinstance(data, dict):
            cat = data.get("category", "")
            if data.get("is_category_header"):
                self.concept_selected.emit(cat, cat)
            else:
                type_name = data.get("type", "")
                fam_name = data.get("family", "")
                elem_name = data.get("element", "")
                firme_id = data.get("firme_id", "")
                if firme_id:
                    target_concept = f"{elem_name} | {firme_id} | {type_name}"
                elif elem_name and type_name:
                    target_concept = f"{elem_name} | {type_name}"
                else:
                    target_concept = elem_name or type_name or fam_name
                self.concept_selected.emit(cat, target_concept)
        else:
            elem_item = self.table.item(row, 0)
            cat_item = self.table.item(row, 3)
            cat_text = cat_item.text().strip() if cat_item else ""
            elem_text = elem_item.text().strip() if elem_item else ""
            self.concept_selected.emit(cat_text, elem_text)

    def _on_table_selection_changed(self):
        """Emite la Categoría y Elemento/Tipo seleccionado para iluminarlo/resaltarlo en la vista 3D."""
        sel_items = self.table.selectedItems()
        row = sel_items[0].row() if sel_items else self.table.currentRow()
        self._emit_highlight_for_row(row)

    def _group_by_category(self, rows_list: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Agrupa los conceptos respetando el orden oficial de CATEGORY_ORDER."""
        raw_grouped: Dict[str, List[Dict[str, Any]]] = {}
        for r in rows_list:
            c = r["category"]
            if c not in raw_grouped:
                raw_grouped[c] = []
            raw_grouped[c].append(r)

        ordered: Dict[str, List[Dict[str, Any]]] = {}
        for cat in CATEGORY_ORDER:
            if cat in raw_grouped:
                ordered[cat] = raw_grouped[cat]
        for cat, items in raw_grouped.items():
            if cat not in ordered:
                ordered[cat] = items
        return ordered

    def update_quantities(self):
        """Recalcula y regenera toda la cuantificación con base en el modelo actual."""
        if not self.warehouse:
            return

        wh = self.warehouse
        w = float(wh.width_x)
        l = float(wh.length_y)
        h_eaves = float(wh.clear_height)
        parapet = float(wh.parapet_height)

        transverse_span = min(w, l)
        half_span = transverse_span / 2.0
        slope_pct = float(wh.slope_percent)
        slope_rise = half_span * (slope_pct / 100.0)
        h_ridge = h_eaves + slope_rise
        slope_hypot = math.hypot(l / 2.0, slope_rise)

        is_tu = "tilt" in wh.wall_system.lower()
        wall_th = float(wh.get_wall_thickness())

        grids = wh.calculate_grids()
        grids_x = grids["Grids_X"]
        grids_y = grids["Grids_Y"]
        nx = len(grids_x)
        ny = len(grids_y)
        num_bays_x = max(1, nx - 1)
        num_bays_y = max(1, ny - 1)
        total_cols = nx * ny

        # -------------------------------------------------------------
        # CÁLCULOS INTEGRALES POR DISCIPLINA
        # -------------------------------------------------------------
        footprint_area = w * l
        footprint_sqft = footprint_area * 10.7639
        clear_volume = footprint_area * h_eaves
        perimeter_lin_m = 2.0 * (w + l)

        # Terracerías
        base_th = float(getattr(wh, 'base_thickness', 0.20))
        subbase_th = float(getattr(wh, 'subbase_thickness', 0.20))
        subrasante_th = float(getattr(wh, 'subrasante_thickness', 0.30))

        despalme_area = footprint_area * 1.15
        despalme_vol = despalme_area * 0.20
        subrasante_vol = footprint_area * subrasante_th
        subbase_vol = footprint_area * subbase_th
        base_vol = footprint_area * base_th

        # Cimentación y Subestructura
        fw = float(getattr(wh, 'foundation_isolated_width', 2.50))
        fl = float(getattr(wh, 'foundation_isolated_length', 2.50))
        fd = float(getattr(wh, 'foundation_isolated_depth', 0.60))
        vol_zapata_single = fw * fl * fd
        tot_vol_zapatas = total_cols * vol_zapata_single

        has_pedestal = getattr(wh, 'foundation_has_pedestal', True)
        pw = float(getattr(wh, 'foundation_pedestal_width', 0.60))
        pl = float(getattr(wh, 'foundation_pedestal_length', 0.60))
        ph = float(getattr(wh, 'foundation_pedestal_height', 0.90))
        vol_pedestal_single = pw * pl * ph if has_pedestal else 0.0
        tot_vol_pedestales = total_cols * vol_pedestal_single

        wall_fw = float(getattr(wh, 'wall_foundation_width', 1.20))
        wall_fd = float(getattr(wh, 'wall_foundation_depth', 0.40))
        tot_vol_wall_found = perimeter_lin_m * wall_fw * wall_fd
        tot_ciment_vol = tot_vol_zapatas + tot_vol_pedestales + tot_vol_wall_found

        # Multi-Firmes de Concreto
        firmes_list = wh.get_firmes() if hasattr(wh, 'get_firmes') else []
        tot_firmes_area = 0.0
        tot_firmes_vol = 0.0
        tot_firmes_perim = 0.0

        if firmes_list:
            for f in firmes_list:
                pts = f.get("points", [])
                fa, fp, _ = wh.calc_firme_metrics(pts) if len(pts) >= 3 else (footprint_area, perimeter_lin_m, 0.0)
                fth = float(f.get("thickness", getattr(wh, 'firme_thickness', 0.15)))
                tot_firmes_area += fa
                tot_firmes_perim += fp
                tot_firmes_vol += fa * fth
        else:
            fth = float(getattr(wh, 'firme_thickness', 0.15))
            tot_firmes_area = footprint_area
            tot_firmes_perim = perimeter_lin_m
            tot_firmes_vol = footprint_area * fth

        # Muros Perimetrales
        pieces_per_bay = max(1, getattr(wh, 'walls_per_bay', 2))
        total_panels_x = num_bays_x * 2 * pieces_per_bay
        total_panels_y = num_bays_y * 2 * pieces_per_bay
        total_panels = total_panels_x + total_panels_y

        avg_side_h = h_eaves + (slope_rise / 2.0) + parapet
        gross_wall_area = 2.0 * (w * h_eaves) + 2.0 * (l * avg_side_h)

        openings = getattr(wh, 'placed_wall_openings', [])
        openings_area = sum(
            float(op.get("width_m", 1.2)) * float(op.get("height_m", 2.2))
            for op in openings
            if op.get("opening_type") not in ("DOCK_LEVELER", "DOCK_LEVELER_KO")
        )
        net_wall_area = max(0.0, gross_wall_area - openings_area)
        wall_concrete_vol = net_wall_area * wall_th

        vertical_joints_len = total_panels * avg_side_h
        horizontal_joints_len = perimeter_lin_m * (wh.interior_levels_count if not is_tu else 0)

        # Columnas y Estructura Metálica Vertical
        calc_cols = wh.calculate_columns() if hasattr(wh, 'calculate_columns') else []
        if calc_cols:
            prim_cols_count = sum(1 for c in calc_cols if c.get("is_primary", True))
            sec_cols_count = sum(1 for c in calc_cols if not c.get("is_primary", True))
        elif is_tu:
            prim_cols_count = max(0, (num_bays_x - 1) * (num_bays_y - 1))
            sec_cols_count = 0
        else:
            prim_cols_count = 4 + max(0, (num_bays_x - 1) * (num_bays_y - 1))
            sec_cols_count = max(0, (num_bays_x - 1) * 2 + (num_bays_y - 1) * 2)

        tot_structural_cols = prim_cols_count + sec_cols_count
        avg_col_h = (h_eaves + h_ridge) / 2.0
        prim_cols_lin_m = prim_cols_count * avg_col_h
        sec_cols_lin_m = sec_cols_count * h_eaves

        # Estructura de Cubierta
        sys_name = getattr(wh, 'roof_structural_system', "Armaduras + Joist")
        is_truss = "Armadura" in sys_name
        is_joist = "Joist" in sys_name
        main_d = getattr(wh, 'main_beam_depth', 1.20)
        sec_d = getattr(wh, 'secondary_beam_depth', 0.50)
        joist_sp = max(0.80, getattr(wh, 'joist_spacing', 1.50))

        main_frames_count = (num_bays_x - 1) if is_tu else (num_bays_x + 1)
        main_frames_count = max(0, main_frames_count)
        main_frame_len = 2.0 * slope_hypot
        main_frames_tot_m = main_frames_count * main_frame_len

        n_j = max(2, int(round((l / 2.0) / joist_sp)))
        joist_lines_tot = n_j * 2
        joist_tot_m = joist_lines_tot * w
        joist_pieces = joist_lines_tot * num_bays_x

        eave_struts_m = 2.0 * w + 2.0 * (2.0 * slope_hypot)

        # Cubierta e Iluminación Cenital
        real_roof_area = 2.0 * (w * slope_hypot)
        skylights = wh.calculate_skylights() if hasattr(wh, 'calculate_skylights') else []
        n_sky = len(skylights)
        sky_w = float(getattr(wh, 'skylight_width', 1.5))
        sky_l = float(getattr(wh, 'skylight_length', 24.0))
        sky_tot_area = sum(float(s.get("area", sky_w * sky_l)) for s in skylights) if skylights else (footprint_area * float(getattr(wh, 'skylight_percent', 5.0)) / 100.0)
        sky_pct = (sky_tot_area / footprint_area) * 100.0 if footprint_area > 0 else 0.0

        # Vanos y Drenaje Pluvial
        dock_count = len([o for o in openings if o.get("opening_type") == "DOCKS"])
        dock_leveler_count = len([o for o in openings if o.get("opening_type") == "DOCK_LEVELER"])
        dock_leveler_ko_count = len([o for o in openings if o.get("opening_type") == "DOCK_LEVELER_KO"])
        emerg_count = len([o for o in openings if o.get("opening_type") == "EMERGENCY_DOOR"])
        rapid_count = len([o for o in openings if o.get("opening_type") == "RAPID_DOOR"])
        ko_count = len([o for o in openings if o.get("opening_type") == "KNOCK_OUT"])
        win_count = len([o for o in openings if o.get("opening_type") == "WINDOW"])
        louver_count = len([o for o in openings if o.get("opening_type") == "LOUVER"])
        exhaust_count = len([o for o in openings if o.get("opening_type") == "EXHAUST"])

        win_area = sum(float(o.get("width_m", 1.5)) * float(o.get("height_m", 1.2)) for o in openings if o.get("opening_type") == "WINDOW")
        louver_area = sum(float(o.get("width_m", 1.8)) * float(o.get("height_m", 1.2)) for o in openings if o.get("opening_type") == "LOUVER")

        bap_count = nx * 2
        bap_tot_m = bap_count * h_eaves
        gutters_tot_m = 2.0 * w

        # -------------------------------------------------------------
        # ESTADOS DE MODELADO (Solo elementos efectivamente modelados)
        # -------------------------------------------------------------
        is_nave_modeled = bool(getattr(wh, 'is_modeled', False))
        col_foundations_dict = getattr(wh, 'column_foundations', {}) or {}
        col_foundations_modeled = len(col_foundations_dict) > 0
        wall_f_modeled = bool(getattr(wh, 'wall_foundation_modeled', False) and not ("precast" in wh.wall_system.lower()))
        skylights_modeled = bool(getattr(wh, 'skylights_modeled', False))

        # -------------------------------------------------------------
        # ACTUALIZAR TARJETAS KPI (8 Indicadores)
        # -------------------------------------------------------------
        if is_nave_modeled:
            self.card_area.lbl_main.setText(f"{footprint_area:,.2f} m²")
            self.card_area.lbl_sub.setText(f"{footprint_sqft:,.0f} ft² | {w:.1f}x{l:.1f} m")

            self.card_firmes.lbl_main.setText(f"{len(firmes_list) if firmes_list else 1} Firmes")
            self.card_firmes.lbl_sub.setText(f"{tot_firmes_area:,.1f} m² | {tot_firmes_vol:,.1f} m³ conc.")

            self.card_walls.lbl_main.setText(f"{total_panels} Paneles")
            self.card_walls.lbl_sub.setText(f"{net_wall_area:,.1f} m² | {wall_concrete_vol:,.1f} m³")

            self.card_columns.lbl_main.setText(f"{tot_structural_cols} Columnas")
            col_sub = f"{prim_cols_count} Princ. | {tot_structural_cols} Placas" if is_tu else f"{prim_cols_count} Princ. + {sec_cols_count} Sec."
            self.card_columns.lbl_sub.setText(col_sub)

            self.card_roof_struct.lbl_main.setText(f"{main_frames_tot_m + joist_tot_m:,.0f} ml Acero")
            self.card_roof_struct.lbl_sub.setText(f"{main_frames_count} Marcos | {joist_lines_tot} Lín. Joist")

            self.card_roof.lbl_main.setText(f"{real_roof_area:,.1f} m²")
            sky_lbl = f"{n_sky} Domos | {sky_pct:.1f}% Luz" if skylights_modeled else "Sin domos modelados"
            self.card_roof.lbl_sub.setText(f"{sky_lbl} | KR-18")
        else:
            self.card_area.lbl_main.setText("0.00 m²")
            self.card_area.lbl_sub.setText("Sin modelar (Prediseño)")

            self.card_firmes.lbl_main.setText("0 Firmes")
            self.card_firmes.lbl_sub.setText("Sin modelar (Prediseño)")

            self.card_walls.lbl_main.setText("0 Paneles")
            self.card_walls.lbl_sub.setText("Sin modelar (Prediseño)")

            self.card_columns.lbl_main.setText("0 Columnas")
            self.card_columns.lbl_sub.setText("Sin modelar (Prediseño)")

            self.card_roof_struct.lbl_main.setText("0 ml Acero")
            self.card_roof_struct.lbl_sub.setText("Sin modelar (Prediseño)")

            self.card_roof.lbl_main.setText("0.00 m²")
            self.card_roof.lbl_sub.setText("Sin modelar (Prediseño)")

        # Tarjeta KPI Cimentación
        n_zapatas_modeled = len(col_foundations_dict) if col_foundations_modeled else 0
        if col_foundations_modeled or wall_f_modeled:
            vol_cols_fdn = n_zapatas_modeled * (vol_zapata_single + vol_pedestal_single)
            vol_w_fdn = tot_vol_wall_found if wall_f_modeled else 0.0
            tot_cim_vol = vol_cols_fdn + vol_w_fdn
            title_cim = f"{n_zapatas_modeled} Zapatas" if col_foundations_modeled else "Zapata Corrida"
            sub_cim = f"{tot_cim_vol:,.1f} m³ conc. subest." + (" + Corrida" if wall_f_modeled and col_foundations_modeled else "")
            self.card_ciment.lbl_main.setText(title_cim)
            self.card_ciment.lbl_sub.setText(sub_cim)
        else:
            self.card_ciment.lbl_main.setText("0 Zapatas")
            self.card_ciment.lbl_sub.setText("Sin modelar (Prediseño)")

        # Tarjeta KPI Vanos
        self.card_openings.lbl_main.setText(f"{len(openings)} Vanos")
        self.card_openings.lbl_sub.setText(f"{dock_count} Docks | {emerg_count} Emerg. | {win_count} Vent." if len(openings) > 0 else "0 Docks | 0 Emerg. | 0 Vent.")

        # -------------------------------------------------------------
        # GENERACIÓN DETALLADA ESTRUCTURADA DE CONCEPTOS BIM
        # -------------------------------------------------------------
        rows: List[Dict[str, Any]] = []

        # 1. CIMENTACIÓN Y SUBESTRUCTURA (Solo conceptos modelados con botón de acción)
        if col_foundations_modeled:
            n_cols_fdn = len(col_foundations_dict)
            tot_v_z = n_cols_fdn * vol_zapata_single
            zap_type = f"Zapata Aislada {fw:.2f}x{fl:.2f}x{fd:.2f}m"
            zap_fam = "HMO_STRUCTURAL FOUNDATION: Zapata Aislada"
            rows.append({
                "type": zap_type,
                "family": zap_fam,
                "category": "Cimentación y Subestructura",
                "element": "Zapata Aislada de Concreto Armado",
                "spec": f"Dim. {fw:.2f} x {fl:.2f} x {fd:.2f} m | {getattr(wh, 'foundation_concrete_grade', 'f\'c=250 kg/cm²')}",
                "qty": n_cols_fdn,
                "unit": "pz",
                "total_metric": f"{tot_v_z:,.2f} m³ concreto ({vol_zapata_single:.2f} m³/pz)",
                "notes": "Desplante bajo columna estructural modelada"
            })

            if has_pedestal:
                tot_v_p = n_cols_fdn * vol_pedestal_single
                ped_type = f"Dado/Pedestal {pw:.2f}x{pl:.2f}x{ph:.2f}m"
                ped_fam = "HMO_STRUCTURAL FOUNDATION: Pedestal Concreto"
                rows.append({
                    "type": ped_type,
                    "family": ped_fam,
                    "category": "Cimentación y Subestructura",
                    "element": "Pedestal / Dado de Concreto para Columna",
                    "spec": f"Dim. {pw:.2f} x {pl:.2f} x {ph:.2f} m con pernos de anclaje",
                    "qty": n_cols_fdn,
                    "unit": "pz",
                    "total_metric": f"{tot_v_p:,.2f} m³ concreto ({vol_pedestal_single:.2f} m³/pz)",
                    "notes": "Elevación sobre zapata aislada para anclaje de columna"
                })

        if wall_f_modeled:
            wall_found_type = f"Zapata Corrida Perimetral B={wall_fw:.2f}m"
            wall_found_fam = "HMO_STRUCTURAL FOUNDATION: Cimentación Corrida"
            rows.append({
                "type": wall_found_type,
                "family": wall_found_fam,
                "category": "Cimentación y Subestructura",
                "element": "Zapata Corrida Perimetral de Muro",
                "spec": f"Ancho {wall_fw:.2f} m | Peralte {wall_fd:.2f} m | {getattr(wh, 'wall_foundation_concrete_grade', 'f\'c=250 kg/cm²')}",
                "qty": round(perimeter_lin_m, 2),
                "unit": "ml",
                "total_metric": f"{tot_vol_wall_found:,.2f} m³ concreto ({perimeter_lin_m:,.1f} ml)",
                "notes": "Cimentación perimetral corrida modelada para muros"
            })

        # CATEGORÍAS DE LA NAVE (Solo si la Nave ha sido modelada)
        if is_nave_modeled:
            # 2. TERRACERÍAS Y MEJORAMIENTO DE SUELO
            rows.append({
                "type": "Despalme de Terreno Natural e=20cm",
                "family": "HMO_TERRACERIAS: Despalme y Trazo",
                "category": "Terracerías y Mejoramiento de Suelo",
                "element": "Despalme, Limpieza y Trazo Topográfico",
                "spec": "Retiro de capa vegetal e=0.20 m + plataforma berma 15%",
                "qty": round(despalme_area, 2),
                "unit": "m²",
                "total_metric": f"{despalme_area:,.2f} m² ({despalme_vol:,.2f} m³ corte)",
                "notes": "Área de huella más plataforma perimetral de maniobra"
            })
    
            rows.append({
                "type": f"Capa Subrasante e={int(subrasante_th*100)}cm",
                "family": "HMO_TERRACERIAS: Subrasante",
                "category": "Terracerías y Mejoramiento de Suelo",
                "element": "Mejoramiento y Compactación de Subrasante",
                "spec": f"Espesor {subrasante_th:.2f} m | Compactada al 95% Proctor",
                "qty": round(subrasante_vol, 2),
                "unit": "m³",
                "total_metric": f"{subrasante_vol:,.2f} m³ ({footprint_area:,.2f} m²)",
                "notes": "Escarificado y estabilización de terreno de desplante"
            })
    
            rows.append({
                "type": f"Sub-base Granular e={int(subbase_th*100)}cm",
                "family": "HMO_TERRACERIAS: Sub-base",
                "category": "Terracerías y Mejoramiento de Suelo",
                "element": "Sub-base Granular Clasificada",
                "spec": f"Espesor {subbase_th:.2f} m | Material de banco compactado al 95%",
                "qty": round(subbase_vol, 2),
                "unit": "m³",
                "total_metric": f"{subbase_vol:,.2f} m³ ({footprint_area:,.2f} m²)",
                "notes": "Capa granular de transición bajo base hidráulica"
            })
    
            rows.append({
                "type": f"Base Hidráulica e={int(base_th*100)}cm",
                "family": "HMO_TERRACERIAS: Base Hidráulica",
                "category": "Terracerías y Mejoramiento de Suelo",
                "element": "Base Hidráulica de Grava Triturada",
                "spec": f"Espesor {base_th:.2f} m | Compactación 100% Proctor",
                "qty": round(base_vol, 2),
                "unit": "m³",
                "total_metric": f"{base_vol:,.2f} m³ ({footprint_area:,.2f} m²)",
                "notes": "Capa base de soporte para firmes interiores de concreto"
            })
    
            # 3. FIRMES Y PAVIMENTOS DE CONCRETO (MULTI-FIRMES)
            if firmes_list:
                for idx, f in enumerate(firmes_list):
                    f_name = f.get("name", f"Firme {idx+1}")
                    f_raw = f.get("floor_type") or getattr(wh, 'selected_floor_type', 'Floor: HMO_CONCRETE PAVEMENT_6"')
                    fl_fam, fl_type = parse_family_and_type(f_raw)
                    th = float(f.get("thickness", getattr(wh, 'firme_thickness', 0.15)))
                    elev = float(f.get("elevation", 0.0))
                    pts = f.get("points", [])
                    fa, fp, _ = wh.calc_firme_metrics(pts) if len(pts) >= 3 else (footprint_area, perimeter_lin_m, 0.0)
                    fv = fa * th
                    rows.append({
                        "type": fl_type,
                        "family": fl_fam,
                        "category": "Firmes y Pavimentos de Concreto",
                        "element": f"Firme Industrial: {f_name}",
                        "spec": f"Espesor {th:.2f} m ({int(th*100)} cm) | Elev. {elev:+.2f} m | f'c=250 kg/cm²",
                        "qty": round(fa, 2),
                        "unit": "m²",
                        "total_metric": f"{fa:,.2f} m² ({fv:,.2f} m³ concreto | Perim: {fp:.1f} ml)",
                        "notes": f"Polígono de {len(pts)} vértices con fibra sintética y sellador",
                        "firme_id": f.get("id", f"firme_{idx+1}"),
                        "firme_name": f_name
                    })
            else:
                fl_raw = getattr(wh, 'selected_floor_type', 'Floor: HMO_CONCRETE PAVEMENT_6"')
                fl_fam, fl_type = parse_family_and_type(fl_raw)
                th = float(getattr(wh, 'firme_thickness', 0.15))
                rows.append({
                    "type": fl_type,
                    "family": fl_fam,
                    "category": "Firmes y Pavimentos de Concreto",
                    "element": "Firme Industrial (Nave Principal)",
                    "spec": f"Espesor {th:.2f} m ({int(th*100)} cm) | Concreto pulido f'c=250 kg/cm²",
                    "qty": round(footprint_area, 2),
                    "unit": "m²",
                    "total_metric": f"{footprint_area:,.2f} m² ({tot_firmes_vol:,.2f} m³ concreto)",
                    "notes": "Losa de piso interior completa sobre base hidráulica",
                    "firme_id": "firme_1",
                    "firme_name": "Firme 1 (Nave Principal)"
                })
    
            rows.append({
                "type": "Juntas de Dilatación y Aserrado",
                "family": "HMO_ACCESORIO: Juntas de Firme",
                "category": "Firmes y Pavimentos de Concreto",
                "element": "Corte y Sellado de Juntas en Firmes",
                "spec": "Corte con disco diamantado y sellador elastomérico semi-rígido",
                "qty": round(tot_firmes_perim * 2.5, 1),
                "unit": "ml",
                "total_metric": f"{tot_firmes_perim * 2.5:,.1f} ml de juntas",
                "notes": "Tableros de modulación de 3.5 a 4.5 m"
            })
    
            # 4. MUROS PERIMETRALES (PANELES / BLOCK + LÁMINA)
            ws_low_q = wh.wall_system.lower()
            is_pc_q = "precast" in ws_low_q
            is_lam_q = (not is_tu) and (not is_pc_q)
            if is_lam_q:
                lam_sub_q = str(getattr(wh, 'lamina_wall_subtype', 'Lámina'))
                is_panel_q = "panel" in lam_sub_q.lower()
                if is_panel_q:
                    dala_h_q = float(getattr(wh, 'dala_height', 0.30))
                    dala_w_q = float(getattr(wh, 'dala_width', 0.20))
                    dala_vol = perimeter_lin_m * dala_h_q * dala_w_q
                    lam_net_area = max(0.0, net_wall_area)
                    rows.append({
                        "type": f"Dala de Desplante {dala_w_q:.2f}x{dala_h_q:.2f}m",
                        "family": "Structural Framing: HMO_DALA_DESPLANTE",
                        "category": "Muros Perimetrales (Paneles)",
                        "element": "Dala de Desplante Perimetral (Sistema Panel)",
                        "spec": f"Sección {dala_w_q:.2f} x {dala_h_q:.2f} m | Concreto armado f'c=250 kg/cm² ({dala_vol:,.2f} m³)",
                        "qty": round(perimeter_lin_m, 2),
                        "unit": "ml",
                        "total_metric": f"{perimeter_lin_m:,.1f} ml ({dala_vol:,.2f} m³ concreto)",
                        "notes": "Base de desplante perimetral en sistema Panel"
                    })
                    rows.append({
                        "type": f"Cerramiento Superior de {lam_sub_q}",
                        "family": f"Basic Wall: HMO_{lam_sub_q.upper()}_FACHADA",
                        "category": "Muros Perimetrales (Paneles)",
                        "element": f"Forro Perimetral ({lam_sub_q})",
                        "spec": f"Desplante sobre dala ({dala_h_q:.2f} m) hasta coronamiento / pretil",
                        "qty": round(lam_net_area, 2),
                        "unit": "m²",
                        "total_metric": f"{lam_net_area:,.2f} m² netos",
                        "notes": "Cerramiento de Panel Aislado Multipanel rematando igual que Tilt-up / Precast"
                    })
                else:
                    blk_h_q = max(0.20, min(4.00, float(getattr(wh, 'block_wall_height', 2.40))))
                    full_sheet_lin_m = 0.0
                    if hasattr(wh, 'is_wall_full_sheet') and getattr(wh, 'full_sheet_wall_ids', None):
                        for wall_item in (wh.calculate_perimeter_walls() if hasattr(wh, 'calculate_perimeter_walls') else []):
                            w_fac_q = str(wall_item.get("facade", "")).upper()
                            seg_idx_q = wall_item.get("segment_index", 0)
                            for p_item in wall_item.get("panels", []):
                                p_idx_q = p_item.get("panel_index", 0)
                                wid_q = f"{w_fac_q}_Seg{seg_idx_q+1}_Panel{p_idx_q+1}"
                                if wh.is_wall_full_sheet(wid_q):
                                    full_sheet_lin_m += float(p_item.get("width", 6.0))
                    eff_blk_lin_m = max(0.0, perimeter_lin_m - full_sheet_lin_m)
                    blk_gross_area = eff_blk_lin_m * blk_h_q
                    blk_net_area = min(net_wall_area, max(0.0, blk_gross_area - openings_area * 0.5))
                    lam_net_area = max(0.0, net_wall_area - blk_net_area)
                    rows.append({
                        "type": f"Muro de Block Perimetral H={blk_h_q:.2f}m",
                        "family": "Basic Wall: HMO_MURO_BLOCK_20cm",
                        "category": "Muros Perimetrales (Paneles)",
                        "element": "Muro de Block Perimetral (Rodapié Inferior)",
                        "spec": f"Altura {blk_h_q:.2f} m | Block hueco 15x20x40 cm con castillos y dala de cerramiento",
                        "qty": round(blk_net_area, 2),
                        "unit": "m²",
                        "total_metric": f"{blk_net_area:,.2f} m² ({eff_blk_lin_m:,.1f} ml x {blk_h_q:.2f} m)",
                        "notes": "Parte inferior del muro perimetral en sistema Lámina"
                    })
                    rows.append({
                        "type": f"Cerramiento Superior de {lam_sub_q}",
                        "family": f"Basic Wall: HMO_{lam_sub_q.upper()}_FACHADA",
                        "category": "Muros Perimetrales (Paneles)",
                        "element": f"Forro Superior Perimetral ({lam_sub_q})",
                        "spec": f"Desplante desde +{blk_h_q:.2f} m hasta coronamiento / pretil",
                        "qty": round(lam_net_area, 2),
                        "unit": "m²",
                        "total_metric": f"{lam_net_area:,.2f} m² netos",
                        "notes": "Parte superior sobre muro de block, rematando igual que Tilt-up / Precast"
                    })
            else:
                wall_raw = wh.selected_wall_type or f"Basic Wall: HMO_{wh.wall_system.upper().replace(' ', '_')}_{int(wall_th*100)}cm"
                wall_fam, wall_type = parse_family_and_type(wall_raw)
                rows.append({
                    "type": wall_type,
                    "family": wall_fam,
                    "category": "Muros Perimetrales (Paneles)",
                    "element": f"Paneles Concreto ({wh.wall_system})",
                    "spec": f"Espesor {wall_th:.2f} m ({wall_th*100:.0f} cm) | Concreto f'c=280 kg/cm²",
                    "qty": total_panels,
                    "unit": "pz",
                    "total_metric": f"{net_wall_area:,.2f} m² neto ({wall_concrete_vol:,.2f} m³ concreto)",
                    "notes": f"Sur/Norte: {total_panels_x} pz | Laterales: {total_panels_y} pz"
                })
    
            joint_raw = "HMO_ACCESORIO: Sello Elastómero Poliuretano"
            joint_fam, joint_type = parse_family_and_type(joint_raw)
            rows.append({
                "type": joint_type,
                "family": joint_fam,
                "category": "Muros Perimetrales (Paneles)",
                "element": "Sellador Elastómero Juntas Verticales",
                "spec": f"Ancho junta {wh.vertical_joint*100:.1f} cm (3/4\")",
                "qty": total_panels,
                "unit": "ml",
                "total_metric": f"{vertical_joints_len:,.1f} ml",
                "notes": "En unión modular entre cada panel"
            })
    
            if not is_tu and horizontal_joints_len > 0:
                rows.append({
                    "type": "Sello Horizontal Poliuretano",
                    "family": joint_fam,
                    "category": "Muros Perimetrales (Paneles)",
                    "element": "Sellador Juntas Horizontales (Precast)",
                    "spec": f"Ancho junta {wh.horizontal_joint*100:.1f} cm",
                    "qty": wh.interior_levels_count,
                    "unit": "ml",
                    "total_metric": f"{horizontal_joints_len:,.1f} ml",
                    "notes": "Niveles interiores de corte horizontal"
                })
    
            rows.append({
                "type": "Tapajuntas y Coronamiento Pretil",
                "family": "HMO_HOJALATERIA: Remate Pretil",
                "category": "Muros Perimetrales (Paneles)",
                "element": "Remate Perimetral de Pretil",
                "spec": "Lámina galvanizada Cal. 24 con goterón y fijación hermética",
                "qty": round(perimeter_lin_m, 2),
                "unit": "ml",
                "total_metric": f"{perimeter_lin_m:,.2f} ml",
                "notes": "Protección hidrófuga superior en todo el perímetro"
            })
    
            # 5. ESTRUCTURA METÁLICA VERTICAL
            prim_fam, prim_type = parse_family_and_type(wh.selected_primary_col)
            rows.append({
                "type": prim_type,
                "family": prim_fam,
                "category": "Estructura Metálica Vertical",
                "element": "Columna Estructural Principal",
                "spec": f"Perfil HSS/IPR (Alt. media {avg_col_h:.2f} m) A572 Gr. 50",
                "qty": prim_cols_count,
                "unit": "pz",
                "total_metric": f"{prim_cols_lin_m:,.1f} ml ({(prim_cols_lin_m * 75.0)/1000.0:,.2f} ton)",
                "notes": "Interiores entre crujías" if is_tu else "Esquinas e interiores"
            })
    
            if sec_cols_count > 0:
                sec_fam, sec_type = parse_family_and_type(wh.selected_secundary_col)
                rows.append({
                    "type": sec_type,
                    "family": sec_fam,
                    "category": "Estructura Metálica Vertical",
                    "element": "Columna Estructural Secundaria",
                    "spec": f"Perfil HSS/IPR (Alt. {h_eaves:.2f} m) A572 Gr. 50",
                    "qty": sec_cols_count,
                    "unit": "pz",
                    "total_metric": f"{sec_cols_lin_m:,.1f} ml ({(sec_cols_lin_m * 50.0)/1000.0:,.2f} ton)",
                    "notes": "Perimetral entre paneles (Precast)"
                })
    
            rows.append({
                "type": "Placa Base A36 con 4 Pernos A325",
                "family": "HMO_CONEXION: Placa Base",
                "category": "Estructura Metálica Vertical",
                "element": "Placas Base y Anclajes de Columnas",
                "spec": "Placa de acero A36 e=1\" a 1-1/2\" con 4 pernos de anclaje Ø 1\"",
                "qty": tot_structural_cols,
                "unit": "jgo",
                "total_metric": f"{tot_structural_cols} juegos completos ({tot_structural_cols * 4} pernos)",
                "notes": "Fijación rígida a pedestales/dados de concreto"
            })
    
            # 6. ESTRUCTURA DE CUBIERTA (MARCOS & JOISTS)
            main_raw = wh.selected_truss_framing if is_truss else wh.selected_main_beam
            fr_fam, fr_type = parse_family_and_type(main_raw)
            rows.append({
                "type": fr_type,
                "family": fr_fam,
                "category": "Estructura de Cubierta (Marcos & Joists)",
                "element": f"Marco Principal ({'Armadura' if is_truss else 'Viga IPR'})",
                "spec": f"Peralte {main_d:.2f} m | Claro 2x{slope_hypot:.2f} m",
                "qty": main_frames_count,
                "unit": "pz",
                "total_metric": f"{main_frames_tot_m:,.2f} ml ({(main_frames_tot_m * 55.0)/1000.0:,.2f} ton)",
                "notes": "Ejes interiores 2 a N-1 (Tilt up)" if is_tu else "Todos los ejes 1 a N (Precast)"
            })
    
            sec_raw = wh.selected_secondary_framing if is_joist else wh.selected_perimetral_framing
            sec_fam, sec_type = parse_family_and_type(sec_raw)
            rows.append({
                "type": sec_type,
                "family": sec_fam,
                "category": "Estructura de Cubierta (Marcos & Joists)",
                "element": f"Vigueta Secundaria ({'Joist Alma Abierta' if is_joist else 'Polín C'})",
                "spec": f"Peralte {sec_d:.2f} m | Sep. {joist_sp:.2f} m",
                "qty": joist_pieces,
                "unit": "pz",
                "total_metric": f"{joist_tot_m:,.2f} ml ({joist_lines_tot} líneas | {(joist_tot_m * 18.0)/1000.0:,.2f} ton)",
                "notes": f"{n_j} líneas en Faldón Sur + {n_j} en Norte"
            })
    
            perim_fam, perim_type = parse_family_and_type(wh.selected_perimetral_framing)
            rows.append({
                "type": perim_type,
                "family": perim_fam,
                "category": "Estructura de Cubierta (Marcos & Joists)",
                "element": "Viga / Polín Perimetral de Borde",
                "spec": "Polín C / Puntal de Alero y Hastial",
                "qty": 4,
                "unit": "ml",
                "total_metric": f"{eave_struts_m:,.2f} ml",
                "notes": "Aleros Sur, Norte y cumbrera"
            })
    
            n_bracing_bays = max(2, num_bays_x // 3)
            rows.append({
                "type": "Contraventeo Horizontal de Cubierta",
                "family": "HMO_ESTRUCTURAL: X-Bracing",
                "category": "Estructura de Cubierta (Marcos & Joists)",
                "element": "Sistema de Contraventeo en Cruz (X-Bracing)",
                "spec": "Cables o redondos lisos de alta resistencia con tensores de ajuste",
                "qty": n_bracing_bays * 2,
                "unit": "jgo",
                "total_metric": f"{n_bracing_bays * 2} crujías ({n_bracing_bays * 4 * slope_hypot:,.1f} ml)",
                "notes": "Rigidez de diafragma horizontal en faldón Sur y Norte"
            })
    
            # 7. CUBIERTA Y AISLAMIENTO
            rf_fam, rf_type = parse_family_and_type(wh.selected_roof_type)
            rows.append({
                "type": rf_type,
                "family": rf_fam,
                "category": "Cubierta y Aislamiento",
                "element": "Cubierta Metálica / Lámina SSR KR-18",
                "spec": f"Dos aguas pend. {slope_pct:.1f}% | Cal. 24 Galvalume continuo",
                "qty": 2,
                "unit": "m²",
                "total_metric": f"{real_roof_area:,.2f} m² ({real_roof_area*10.7639:,.0f} ft²)",
                "notes": f"Faldón Sur: {real_roof_area/2:,.1f} m² | Norte: {real_roof_area/2:,.1f} m²"
            })
    
            rows.append({
                "type": "Aislamiento Termoacústico MBI 3\"",
                "family": "HMO_AISLAMIENTO: Fibra de Vidrio",
                "category": "Cubierta y Aislamiento",
                "element": "Aislamiento Termoacústico de Cubierta",
                "spec": "Fibra de vidrio espesor 3\" con barrera de vapor de vinil reforzado (R-10)",
                "qty": round(real_roof_area, 2),
                "unit": "m²",
                "total_metric": f"{real_roof_area:,.2f} m² instalados",
                "notes": "Instalado sobre joists bajo lámina engargolada"
            })
    
            # Paso de Gato en Cubierta (cuantificado en metros lineales y especificando su ancho en dimensiones)
            if getattr(wh, "catwalk_modeled", False) and hasattr(wh, "calculate_catwalks"):
                cws_q = wh.calculate_catwalks()
                cw_w_q = float(getattr(wh, "catwalk_width", 0.60))
                cw_ml_q = round(sum(float(c.get("length", 0.0)) for c in cws_q), 2)
                has_central_q = any(c.get("facade") == "CENTRAL" or c.get("is_central") for c in cws_q)
                if cw_ml_q > 0:
                    rows.append({
                        "type": f"Paso de Gato Metálico A={cw_w_q:.2f} m",
                        "family": "HMO_CUBIERTA: Paso de Gato",
                        "category": "Cubierta y Aislamiento",
                        "element": "Paso de Gato en Cubierta (Catwalk)",
                        "spec": f"Ancho: {cw_w_q:.2f} m | {len(cws_q)} tramos ({'Perimetral + Línea Central' if has_central_q else 'Perimetral continuo'})",
                        "qty": cw_ml_q,
                        "unit": "ml",
                        "total_metric": f"{cw_ml_q:,.2f} ml (Ancho {cw_w_q:.2f} m)",
                        "notes": "Pasillo técnico antiderrapante sobre cubierta"
                    })
    
        # 8. ILUMINACIÓN CENITAL (SKYLIGHTS & DOMOS) - Solo si están modelados
        if skylights_modeled and n_sky > 0:
            sky_type_key = getattr(wh, 'skylight_type', 'domo')
            sky_type_title = f"Domo Termoformado {sky_w:.1f}x{sky_l:.1f}m" if sky_type_key == "domo" else f"Lámina Traslúcida {sky_w:.1f}x{sky_l:.1f}m"
            sky_fam_title = "HMO_SKYLIGHT: Domo Cenital" if sky_type_key == "domo" else "HMO_SKYLIGHT: Lámina Traslúcida"
            rows.append({
                "type": sky_type_title,
                "family": sky_fam_title,
                "category": "Iluminación Cenital (Skylights & Domos)",
                "element": "Domo Cenital Termoformado Abovedado" if sky_type_key == "domo" else "Franja de Lámina Traslúcida Acrílica",
                "spec": f"Dim. {sky_w:.2f} x {sky_l:.2f} m | Patrón {getattr(wh, 'skylight_pattern', 'all_single')} ({getattr(wh, 'skylight_norm', 'FM')})",
                "qty": n_sky,
                "unit": "pz",
                "total_metric": f"{sky_tot_area:,.2f} m² ({sky_pct:.1f}% área de cubierta)",
                "notes": f"Cumplimiento FM / NFPA ({n_sky} piezas de iluminación cenital modeladas)"
            })

        # 9. DRENAJE PLUVIAL (Solo si la Nave ha sido modelada)
        if is_nave_modeled:
            gut_fam, gut_type = parse_family_and_type(wh.gutter_type)
            rows.append({
                "type": gut_type,
                "family": gut_fam,
                "category": "Drenaje Pluvial (Canalones & BAP)",
                "element": "Canalón de Lámina Galvanizada",
                "spec": "Desarrollo Cal. 22 / Profundidad 0.35 m",
                "qty": 2,
                "unit": "ml",
                "total_metric": f"{gutters_tot_m:,.2f} ml",
                "notes": "1 línea Sur + 1 línea Norte a lo largo de X"
            })

            bap_fam, bap_type = parse_family_and_type(wh.bap_type)
            rows.append({
                "type": bap_type,
                "family": bap_fam,
                "category": "Drenaje Pluvial (Canalones & BAP)",
                "element": "Bajada Pluvial Exterior (BAP)",
                "spec": f"Tubo PVC/Acero 6\"-8\" (Caída {h_eaves:.2f} m)",
                "qty": bap_count,
                "unit": "pz",
                "total_metric": f"{bap_tot_m:,.1f} ml de tubería",
                "notes": f"En cada eje de columna ({nx} Sur + {nx} Norte)"
            })

        # 10. VANOS, PUERTAS & ANDENES
        if dock_count > 0:
            dock_fam, dock_type = parse_family_and_type(wh.dock_curtain_type)
            rows.append({
                "type": dock_type,
                "family": dock_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Andén de Carga (Dock)",
                "spec": "Cortina seccional 2.74 x 3.05 m (9' x 10')",
                "qty": dock_count,
                "unit": "pz",
                "total_metric": f"{dock_count * 2.74 * 3.05:.2f} m² de vano",
                "notes": "Fachada con rampa / fosa de andén"
            })

        tot_dl_qty = dock_leveler_count
        if tot_dl_qty > 0:
            rows.append({
                "type": "6.5' x 8'_Mechanical",
                "family": "HMO_DOCK LEVELER",
                "category": "Vanos, Puertas & Andenes",
                "element": "Dock Leveler (Rampa Niveladora)",
                "spec": "2.00 x 2.50 m (6.5' x 8') | Host: Firme | Capacidad 30,000 lbs con bumpers y ceja abatible",
                "qty": tot_dl_qty,
                "unit": "pz",
                "total_metric": f"{tot_dl_qty} rampas niveladoras en firme",
                "notes": "Host: Firme, alineado al centro del muro seleccionado"
            })

        if dock_leveler_ko_count > 0:
            rows.append({
                "type": "6.5' x 8'_KnockOut",
                "family": "HMO_DOCK LEVELER KO",
                "category": "Vanos, Puertas & Andenes",
                "element": "KO de Dock Leveler (Preparación en Firme)",
                "spec": "2.00 x 2.50 m (6.5' x 8') | Host: Firme | Fosa futura con ángulo perimetral en T",
                "qty": dock_leveler_ko_count,
                "unit": "pz",
                "total_metric": f"{dock_leveler_ko_count} preparaciones KO en firme",
                "notes": "Host: Firme, alineado al centro del muro seleccionado"
            })

        if emerg_count > 0:
            em_fam, em_type = parse_family_and_type(wh.emergency_door_type)
            rows.append({
                "type": em_type,
                "family": em_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Puerta de Emergencia Peatonal",
                "spec": "Metal Door Single 0.90 x 2.13 m (3' x 7') con barra antipánico",
                "qty": emerg_count,
                "unit": "pz",
                "total_metric": f"{emerg_count * 0.90 * 2.13:.2f} m² de vano",
                "notes": "Rutas de evacuación lateral / posterior"
            })

        if rapid_count > 0:
            rap_fam, rap_type = parse_family_and_type(wh.rapid_curtain_type)
            rows.append({
                "type": rap_type,
                "family": rap_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Cortina Rápida Enrollable (Rampa)",
                "spec": "Rolling Rapid Door 4.88 x 4.88 m (16' x 16')",
                "qty": rapid_count,
                "unit": "pz",
                "total_metric": f"{rapid_count * 4.88 * 4.88:.2f} m² de vano",
                "notes": "Acceso vehicular a nivel de piso"
            })

        if ko_count > 0:
            ko_fam, ko_type = parse_family_and_type(wh.ko_type)
            rows.append({
                "type": ko_type,
                "family": ko_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Panel Knock-Out (Futuro Andén)",
                "spec": "Vano provisional de sacrificio 2.74 x 3.05 m",
                "qty": ko_count,
                "unit": "pz",
                "total_metric": f"{ko_count * 2.74 * 3.05:.2f} m²",
                "notes": "Crecimiento futuro de andenes"
            })

        if win_count > 0:
            win_fam, win_type = parse_family_and_type(wh.window_type)
            rows.append({
                "type": win_type,
                "family": win_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Ventana Fija de Iluminación",
                "spec": "Aluminio perimetral con vidrio",
                "qty": win_count,
                "unit": "pz",
                "total_metric": f"{win_area:,.2f} m² área acristalada",
                "notes": "Iluminación natural perimetral"
            })

        if louver_count > 0:
            louv_fam, louv_type = parse_family_and_type(wh.louver_type)
            rows.append({
                "type": louv_type,
                "family": louv_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Louver de Ventilación",
                "spec": "Aletas fijas de ventilación pasiva",
                "qty": louver_count,
                "unit": "pz",
                "total_metric": f"{louver_area:,.2f} m² área libre",
                "notes": "Inyección / renovación de aire"
            })

        if exhaust_count > 0:
            exh_fam, exh_type = parse_family_and_type(wh.exhaust_type)
            rows.append({
                "type": exh_type,
                "family": exh_fam,
                "category": "Vanos, Puertas & Andenes",
                "element": "Extractor de Aire",
                "spec": "Extractor atmosférico / gravedad tipo venturi",
                "qty": exhaust_count,
                "unit": "pz",
                "total_metric": f"{exhaust_count} unidades",
                "notes": "Extracción cenital / fachada"
            })

        self._raw_data = rows

        # Renderizar la tabla agrupada y separada exclusivamente por CATEGORÍAS
        self._render_table()

    def _expand_all(self):
        """Despliega todas las categorías."""
        all_cats = {r["category"] for r in self._raw_data if "category" in r}
        self._expanded_categories = all_cats
        self._render_table()

    def _collapse_all(self):
        """Contrae todas las categorías (estado por default)."""
        self._expanded_categories.clear()
        self._render_table()

    def _apply_column_visibility(self):
        """Aplica el estado de encendido/apagado de las columnas de cuantificaciones."""
        for col_idx, _, _ in self._column_defs:
            is_vis = self._visible_columns.get(col_idx, True)
            self.table.setColumnHidden(col_idx, not is_vis)
        self.table.setColumnHidden(8, False)

    def _on_header_section_clicked(self, logical_index: int):
        """Abre el menú de configuración de columnas al hacer clic en el encabezado de la última columna (⚙)."""
        if logical_index == 8:
            self._show_columns_config_menu()

    def _show_columns_config_menu(self):
        """Muestra el menú desplegable para prender o apagar columnas de la tabla de cuantificaciones."""
        is_light = getattr(self, "is_light", True)
        menu = QMenu(self)
        if is_light:
            menu.setStyleSheet("""
                QMenu {
                    background-color: #FFFFFF;
                    color: #0F172A;
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                    padding: 6px;
                }
                QMenu::separator {
                    height: 1px;
                    background: #E2E8F0;
                    margin: 5px 4px;
                }
                QMenu::item {
                    padding: 6px 14px;
                    border-radius: 4px;
                    font-size: 11px;
                    font-weight: 600;
                }
                QMenu::item:selected {
                    background-color: #F1F5F9;
                    color: #E65A28;
                }
            """)
        else:
            menu.setStyleSheet("""
                QMenu {
                    background-color: #1E293B;
                    color: #F8FAFC;
                    border: 1px solid #334155;
                    border-radius: 8px;
                    padding: 6px;
                }
                QMenu::separator {
                    height: 1px;
                    background: #334155;
                    margin: 5px 4px;
                }
                QMenu::item {
                    padding: 6px 14px;
                    border-radius: 4px;
                    font-size: 11px;
                    font-weight: 600;
                }
                QMenu::item:selected {
                    background-color: #334155;
                    color: #E65A28;
                }
            """)

        # Título del menú
        lbl_hdr = QLabel("  COLUMNAS DE CUANTIFICACIONES")
        lbl_hdr.setStyleSheet(
            f"font-size: 10px; font-weight: bold; color: {'#64748B' if is_light else '#94A3B8'}; padding: 4px 8px;"
        )
        hdr_act = QWidgetAction(menu)
        hdr_act.setDefaultWidget(lbl_hdr)
        menu.addAction(hdr_act)
        menu.addSeparator()

        checkboxes: Dict[int, QCheckBox] = {}

        def _make_toggle_handler(c_idx: int, cb_widget: QCheckBox):
            def _on_toggled(checked: bool):
                # Evitar apagar todas las columnas simultáneamente
                if not checked and sum(1 for k, v in self._visible_columns.items() if k != c_idx and v) == 0:
                    cb_widget.blockSignals(True)
                    cb_widget.setChecked(True)
                    cb_widget.blockSignals(False)
                    return
                self._visible_columns[c_idx] = checked
                self._apply_column_visibility()
            return _on_toggled

        for col_idx, col_label, _ in self._column_defs:
            cb = QCheckBox(col_label)
            cb.setChecked(self._visible_columns.get(col_idx, True))
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setStyleSheet(f"""
                QCheckBox {{
                    color: {'#0F172A' if is_light else '#F8FAFC'};
                    font-size: 12px;
                    font-weight: 500;
                    padding: 5px 10px;
                    spacing: 8px;
                }}
                QCheckBox:hover {{
                    background-color: {'#F8FAFC' if is_light else '#0F172A'};
                    border-radius: 4px;
                }}
                QCheckBox::indicator {{
                    width: 15px;
                    height: 15px;
                    border-radius: 3px;
                    border: 1px solid {'#94A3B8' if is_light else '#64748B'};
                    background-color: {'#FFFFFF' if is_light else '#0F172A'};
                }}
                QCheckBox::indicator:checked {{
                    background-color: #E65A28;
                    border-color: #E65A28;
                }}
            """)
            cb.toggled.connect(_make_toggle_handler(col_idx, cb))
            checkboxes[col_idx] = cb
            wa = QWidgetAction(menu)
            wa.setDefaultWidget(cb)
            menu.addAction(wa)

        menu.addSeparator()
        act_all = menu.addAction("Mostrar todas las columnas")
        act_default = menu.addAction("Restablecer por defecto")

        def _show_all():
            for c_idx, _, _ in self._column_defs:
                self._visible_columns[c_idx] = True
                if c_idx in checkboxes:
                    checkboxes[c_idx].blockSignals(True)
                    checkboxes[c_idx].setChecked(True)
                    checkboxes[c_idx].blockSignals(False)
            self._apply_column_visibility()

        def _reset_defaults():
            for c_idx, _, def_vis in self._column_defs:
                self._visible_columns[c_idx] = def_vis
                if c_idx in checkboxes:
                    checkboxes[c_idx].blockSignals(True)
                    checkboxes[c_idx].setChecked(def_vis)
                    checkboxes[c_idx].blockSignals(False)
            self._apply_column_visibility()

        act_all.triggered.connect(_show_all)
        act_default.triggered.connect(_reset_defaults)

        menu.exec(QCursor.pos())

    def _on_table_cell_clicked(self, row: int, col: int):
        """Alterna el despliegue/contracción de la categoría al hacer clic en su fila de encabezado, o abre config en col 8."""
        if col == 8:
            self._show_columns_config_menu()
            return
        item = self.table.item(row, 0)
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if data and isinstance(data, dict) and data.get("is_category_header"):
            cat = data.get("category", "")
            if cat:
                if cat in self._expanded_categories:
                    self._expanded_categories.remove(cat)
                else:
                    self._expanded_categories.add(cat)
                self._render_table()
                self.concept_selected.emit(cat, cat)
        else:
            self._emit_highlight_for_row(row)

    def _render_table(self):
        """
        Llena la tabla agrupando y separando los elementos EXCLUSIVAMENTE por CATEGORÍAS BIM.
        Permite desplegar y contraer cada categoría (contraídas por default).
        """
        cat_filter = self.cb_filter_cat.currentText()
        search_txt = self.txt_search.text().strip().lower()

        filtered_rows: List[Dict[str, Any]] = []
        for r in self._raw_data:
            if cat_filter != "Todas las Categorías (Ver Todo)" and r["category"] != cat_filter:
                continue
            if search_txt:
                match = any(search_txt in str(v).lower() for v in r.values())
                if not match:
                    continue
            filtered_rows.append(r)

        # Agrupar por CATEGORÍA respetando el orden oficial
        grouped = self._group_by_category(filtered_rows)

        total_table_rows = sum(1 + len(items) for items in grouped.values())
        # CRITICAL: Always reset row count to 0 first to clear stale isRowHidden state in QTableWidget
        self.table.setRowCount(0)
        self.table.clearSpans()
        self.table.clearSelection()

        is_light = getattr(self, 'is_light', True)

        if total_table_rows == 0:
            self.table.setRowCount(1)
            self.table.setSpan(0, 0, 1, 8)
            self.table.setRowHeight(0, 70)
            msg = "⚠️ No hay elementos modelados actualmente.\nLos elementos en prediseño no se cuantifican hasta pulsar 'Modelar Nave' (y 'Modelar' en Cimentación o Cubierta)."
            item_empty = QTableWidgetItem(msg)
            item_empty.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            item_empty.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_empty.setForeground(QColor("#64748B") if is_light else QColor("#94A3B8"))
            item_empty.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(0, 0, item_empty)
            return

        self.table.setRowCount(total_table_rows)

        curr_row = 0
        auto_expand = bool(search_txt or cat_filter != "Todas las Categorías (Ver Todo)")

        for cat_name, items in grouped.items():
            n_items = len(items)
            is_expanded = auto_expand or (cat_name in self._expanded_categories)

            # ---------------------------------------------------------
            # 1. FILA DE ENCABEZADO DE CATEGORÍA (SECCIÓN PRINCIPAL)
            # ---------------------------------------------------------
            self.table.setRowHidden(curr_row, False)  # Categoría siempre visible
            self.table.setSpan(curr_row, 0, 1, 8)
            self.table.setRowHeight(curr_row, 38)

            arrow = "▼" if is_expanded else "▶"
            folder = "📂" if is_expanded else "📁"
            status_hint = "contraer" if is_expanded else "desplegar"
            banner_text = f"  {arrow}  {folder}  CATEGORÍA: {cat_name.upper()}   •   ({n_items} concepto{'s' if n_items > 1 else ''})   — [Click para {status_hint}]"
            item_banner = QTableWidgetItem(banner_text)
            item_banner.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            # Quitar ItemIsSelectable para que nunca se opaque ni se lave a blanco al hacer clic
            item_banner.setFlags(Qt.ItemFlag.ItemIsEnabled)

            # Estilo elegante de barra de Categoría (Azul marino corporativo oscuro)
            if is_light:
                item_banner.setBackground(QColor("#1E293B"))
                item_banner.setForeground(QColor("#FFFFFF"))
            else:
                item_banner.setBackground(QColor("#0F172A"))
                item_banner.setForeground(QColor("#38BDF8"))

            item_banner.setData(Qt.ItemDataRole.UserRole, {
                "is_category_header": True,
                "type": "",
                "family": "",
                "category": cat_name,
                "element": cat_name,
                "is_expanded": is_expanded
            })
            self.table.setItem(curr_row, 0, item_banner)

            for col in range(1, 8):
                empty_item = QTableWidgetItem()
                empty_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                if is_light:
                    empty_item.setBackground(QColor("#1E293B"))
                else:
                    empty_item.setBackground(QColor("#0F172A"))
                self.table.setItem(curr_row, col, empty_item)

            cfg_cat_item = QTableWidgetItem("")
            cfg_cat_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            cfg_cat_item.setIcon(get_lucide_icon("settings", "#E65A28", 14))
            cfg_cat_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            cfg_cat_item.setToolTip("Configurar columnas visibles (prender / apagar columnas)")
            if is_light:
                cfg_cat_item.setBackground(QColor("#1E293B"))
            else:
                cfg_cat_item.setBackground(QColor("#0F172A"))
            self.table.setItem(curr_row, 8, cfg_cat_item)

            curr_row += 1

            # ---------------------------------------------------------
            # 2. FILAS DE CONCEPTOS CUANTIFICADOS EN LA CATEGORÍA
            # ---------------------------------------------------------
            for r in items:
                self.table.setRowHidden(curr_row, not is_expanded)

                # Altura holgada y proporcional al contenido para que nunca se corten las líneas
                spec_len = len(str(r.get("spec", "")))
                elem_len = len(str(r.get("element", "")))
                metric_len = len(str(r.get("total_metric", "")))
                if spec_len > 40 or elem_len > 35 or metric_len > 35:
                    self.table.setRowHeight(curr_row, 50)
                elif spec_len > 25 or elem_len > 20:
                    self.table.setRowHeight(curr_row, 44)
                else:
                    self.table.setRowHeight(curr_row, 40)

                # Col 0: Elemento / Componente (Focal principal)
                item_elem = QTableWidgetItem(r["element"])
                item_elem.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                item_elem.setForeground(QColor("#0F172A") if is_light else QColor("#F8FAFC"))
                item_elem.setToolTip(f"<b>Elemento:</b> {r['element']}<br><b>Notas:</b> {r.get('notes', '')}")
                item_elem.setData(Qt.ItemDataRole.UserRole, {
                    "is_category_header": False,
                    "type": r["type"],
                    "family": r["family"],
                    "category": r["category"],
                    "element": r["element"],
                    "firme_id": r.get("firme_id", ""),
                    "firme_name": r.get("firme_name", "")
                })
                self.table.setItem(curr_row, 0, item_elem)

                # Col 1: Tipo de Familia (Type)
                item_type = QTableWidgetItem(r["type"])
                item_type.setForeground(QColor("#0284C7") if is_light else QColor("#38BDF8"))
                item_type.setFont(QFont("Segoe UI", 9))
                item_type.setToolTip(f"<b>Tipo de Familia:</b> {r['type']}")
                self.table.setItem(curr_row, 1, item_type)

                # Col 2: Familia BIM (Family)
                item_fam = QTableWidgetItem(r["family"])
                item_fam.setForeground(QColor("#64748B") if is_light else QColor("#CBD5E1"))
                item_fam.setToolTip(f"<b>Familia BIM:</b> {r['family']}")
                self.table.setItem(curr_row, 2, item_fam)

                # Col 3: Categoría
                item_cat = QTableWidgetItem(r["category"])
                item_cat.setForeground(QColor("#475569") if is_light else QColor("#94A3B8"))
                item_cat.setToolTip(f"<b>Categoría:</b> {r['category']}")
                self.table.setItem(curr_row, 3, item_cat)

                # Col 4: Especificación / Dimensiones
                item_spec = QTableWidgetItem(r["spec"])
                item_spec.setForeground(QColor("#334155") if is_light else QColor("#CBD5E1"))
                item_spec.setToolTip(f"<b>Especificación Completa:</b> {r['spec']}")
                self.table.setItem(curr_row, 4, item_spec)

                # Col 5: Cantidad
                item_qty = QTableWidgetItem(str(r["qty"]))
                item_qty.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_qty.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                item_qty.setForeground(QColor("#059669") if is_light else QColor("#10B981"))
                item_qty.setToolTip(f"<b>Cantidad:</b> {r['qty']} {r['unit']}")
                self.table.setItem(curr_row, 5, item_qty)

                # Col 6: Unidad
                item_unit = QTableWidgetItem(r["unit"])
                item_unit.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_unit.setForeground(QColor("#64748B") if is_light else QColor("#94A3B8"))
                item_unit.setToolTip(f"<b>Unidad:</b> {r['unit']}")
                self.table.setItem(curr_row, 6, item_unit)

                # Col 7: Total Métrica
                item_metric = QTableWidgetItem(str(r["total_metric"]))
                item_metric.setForeground(QColor("#0F172A") if is_light else QColor("#F1F5F9"))
                item_metric.setFont(QFont("Segoe UI", 9))
                item_metric.setToolTip(f"<b>Total Métrica:</b> {r['total_metric']}")
                self.table.setItem(curr_row, 7, item_metric)

                # Col 8: Configuración de Columnas (⚙)
                item_cfg = QTableWidgetItem("")
                item_cfg.setFlags(Qt.ItemFlag.ItemIsEnabled)
                item_cfg.setIcon(get_lucide_icon("settings", "#94A3B8" if is_light else "#64748B", 13))
                item_cfg.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_cfg.setToolTip("Click para prender o apagar columnas de cuantificaciones")
                self.table.setItem(curr_row, 8, item_cfg)

                curr_row += 1

        self._apply_column_visibility()

    def _export_to_csv(self):
        """Exporta los datos de cuantificación agrupados por Categoría BIM a un archivo CSV."""
        if not self._raw_data:
            QMessageBox.warning(self, "Exportar", "No hay datos de cuantificación disponibles.")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Cuantificación BIM",
            f"Cuantificacion_{getattr(self.warehouse, 'project_name', 'Nave')}.csv",
            "Archivos CSV (*.csv)"
        )
        if not file_path:
            return

        try:
            with open(file_path, mode="w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["PROYECTO", getattr(self.warehouse, 'project_name', 'HMO Nave Industrial')])
                writer.writerow(["DIMENSIONES", f"{self.warehouse.width_x}m x {self.warehouse.length_y}m"])
                writer.writerow(["SISTEMA DE MUROS", self.warehouse.wall_system])
                writer.writerow(["SISTEMA DE CUBIERTA", getattr(self.warehouse, 'roof_structural_system', 'Armaduras + Joist')])
                writer.writerow([])

                grouped = self._group_by_category(self._raw_data)

                writer.writerow(["Elemento / Componente", "Tipo de Familia (Type)", "Familia BIM (Family)", "Categoría BIM", "Especificación", "Cantidad", "Unidad", "Total Métrica"])

                for cat_name, items in grouped.items():
                    writer.writerow([f"=== CATEGORÍA: {cat_name.upper()} ===", "", "", "", "", "", "", ""])
                    for r in items:
                        writer.writerow([
                            r["element"],
                            r["type"],
                            r["family"],
                            r["category"],
                            r["spec"],
                            r["qty"],
                            r["unit"],
                            r["total_metric"]
                        ])
                    writer.writerow([])

            QMessageBox.information(self, "Exportación Exitosa", f"Cuantificación exportada exitosamente a:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error al Exportar", f"No se pudo guardar el archivo CSV:\n{e}")

    def _export_to_excel(self):
        """Exporta el presupuesto paramétrico completo con fórmulas y desglose a Excel (.xlsx)."""
        if not self.warehouse:
            QMessageBox.warning(self, "Exportar Presupuesto", "No hay un modelo de nave activo para exportar.")
            return

        proj_name = getattr(self.warehouse, 'project_name', 'Nave_Industrial')
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Presupuesto Paramétrico Excel",
            f"Presupuesto_{proj_name}.xlsx",
            "Archivos Excel (*.xlsx)"
        )
        if not file_path:
            return

        try:
            export_budget_to_excel(self.warehouse, file_path)
            QMessageBox.information(self, "Presupuesto Exportado", f"Presupuesto paramétrico generado exitosamente en:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error al Exportar Presupuesto", f"No se pudo generar el archivo Excel:\n{e}")

    def set_theme(self, theme_name: str):
        """Ajusta colores y tema visual en Cuantificaciones (light o dark)"""
        self.is_light = (theme_name == "light")
        self._apply_theme()
        self._render_table()
