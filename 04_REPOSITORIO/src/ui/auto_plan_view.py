# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Pantalla y Display Independiente "Auto" (Modelado Automático desde Planos PDF)
Permite importar múltiples planos PDF arquitectónicos o estructurales (mediante explorador o arrastrar y soltar),
muestra el área interactiva de carga / set de planos, ejecuta el análisis de lectura y conmuta
automáticamente al Viewport 3D para visualizar el modelo BIM generado.
"""

import os
import math
from typing import Optional, Dict, Any, List

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog,
    QFrame, QSplitter, QTableWidget, QTableWidgetItem, QHeaderView,
    QScrollArea, QMessageBox, QDoubleSpinBox, QLineEdit, QGroupBox,
    QProgressBar, QStackedWidget, QListWidget, QListWidgetItem
)
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF, QSize
from PyQt6.QtGui import QPainter, QPixmap, QImage, QColor, QPen, QBrush, QFont, QCursor
from PyQt6.QtPdf import QPdfDocument

from src.services.pdf_plan_analyzer import PdfPlanAnalyzer
from src.services.openai_plan_service import OpenAiPlanService
from src.services.ai_model_builder import apply_ai_extraction_to_warehouse
from src.ui.viewport_3d import Viewport3D
from src.ui.lucide_icons import get_lucide_icon


class PlanDropZone(QWidget):
    """
    Área visual de carga de planos con soporte para soltar y seleccionar múltiples PDFs.
    Muestra lista de archivos cargados, estado de lectura y botón para iniciar el modelado.
    """
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.is_drag_over = False
        self.loaded_files: List[str] = []

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Marco visual punteado / contenedor
        self.box_frame = QFrame()
        self.box_frame.setObjectName("box_frame")
        self.box_frame.setStyleSheet("""
            QFrame#box_frame {
                background-color: #0F172A;
                border: 2px dashed #0284C7;
                border-radius: 16px;
            }
            QFrame#box_frame QLabel {
                border: none;
                background: transparent;
            }
        """)
        box_layout = QVBoxLayout(self.box_frame)
        box_layout.setContentsMargins(30, 30, 30, 30)
        box_layout.setSpacing(14)
        box_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Icono / Encabezado
        icon = get_lucide_icon("folder-up", "#38BDF8", 52)
        self.lbl_icon = QLabel()
        self.lbl_icon.setPixmap(icon.pixmap(52, 52))
        self.lbl_icon.setStyleSheet("border: none; background: transparent;")
        self.lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_layout.addWidget(self.lbl_icon)

        self.lbl_title = QLabel("Cargar Set de Planos (Multi-PDF)")
        self.lbl_title.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: bold; border: none; background: transparent;")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_layout.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(
            "Arrastra y suelta aquí varios planos simultáneamente (Planta, Cortes, Fachadas, Cubierta)\n"
            "o pulsa el botón para seleccionar uno o varios archivos PDF."
        )
        self.lbl_desc.setStyleSheet("color: #94A3B8; font-size: 12px; border: none; background: transparent;")
        self.lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_layout.addWidget(self.lbl_desc)

        # Botón para seleccionar múltiples archivos
        self.btn_browse = QPushButton("📁 Explorar y Seleccionar Planos PDF...")
        self.btn_browse.setFixedHeight(38)
        self.btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_browse.setStyleSheet("""
            QPushButton {
                background-color: #0284C7;
                color: #FFFFFF;
                border: 1px solid #38BDF8;
                border-radius: 8px;
                padding: 0 24px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #0369A1;
                border-color: #7DD3FC;
            }
        """)
        self.btn_browse.clicked.connect(self._on_browse_clicked)
        box_layout.addWidget(self.btn_browse)

        # Lista visual de planos cargados
        self.list_files = QListWidget()
        self.list_files.setMaximumHeight(130)
        self.list_files.setStyleSheet("""
            QListWidget {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 8px;
                color: #CBD5E1;
                font-size: 11px;
                padding: 6px;
            }
            QListWidget::item {
                padding: 4px;
                border-bottom: 1px solid #283548;
            }
        """)
        self.list_files.setVisible(False)
        box_layout.addWidget(self.list_files)

        layout.addWidget(self.box_frame)

    def _on_browse_clicked(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleccionar uno o varios Planos PDF",
            "",
            "Archivos PDF (*.pdf)"
        )
        if files:
            self.add_files(files)

    def add_files(self, paths: List[str]):
        """Agrega archivos a la lista y emite la señal."""
        new_files = [p for p in paths if p.lower().endswith(".pdf") and p not in self.loaded_files]
        if new_files:
            self.loaded_files.extend(new_files)
            self.list_files.setVisible(True)
            self.list_files.clear()
            for f in self.loaded_files:
                item = QListWidgetItem(f"📄 {os.path.basename(f)}  ({f})")
                self.list_files.addItem(item)
            self.files_dropped.emit(self.loaded_files)

    def clear_files(self):
        self.loaded_files = []
        self.list_files.clear()
        self.list_files.setVisible(False)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(u.toLocalFile().lower().endswith(".pdf") for u in urls):
                event.acceptProposedAction()
                self.is_drag_over = True
                self.box_frame.setStyleSheet("""
                    QFrame#box_frame {
                        background-color: #1E293B;
                        border: 2px dashed #38BDF8;
                        border-radius: 16px;
                    }
                    QFrame#box_frame QLabel {
                        border: none;
                        background: transparent;
                    }
                """)
                return
        event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.is_drag_over = False
        self.box_frame.setStyleSheet("""
            QFrame#box_frame {
                background-color: #0F172A;
                border: 2px dashed #0284C7;
                border-radius: 16px;
            }
            QFrame#box_frame QLabel {
                border: none;
                background: transparent;
            }
        """)

    def dropEvent(self, event):
        self.is_drag_over = False
        self.box_frame.setStyleSheet("""
            QFrame#box_frame {
                background-color: #0F172A;
                border: 2px dashed #0284C7;
                border-radius: 16px;
            }
            QFrame#box_frame QLabel {
                border: none;
                background: transparent;
            }
        """)
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            pdf_files = [u.toLocalFile() for u in urls if u.toLocalFile().lower().endswith(".pdf")]
            if pdf_files:
                event.acceptProposedAction()
                self.add_files(pdf_files)


class AutoPlanView(QWidget):
    """
    Display independiente para el módulo 'Auto':
    1. Fase inicial: Área de carga (Drag & Drop múltiple o explorador de archivos).
    2. Al analizar y leer los planos: Conmuta dinámicamente a la vista 3D interactiva del modelo.
    """

    model_generated = pyqtSignal(object)
    back_to_model_requested = pyqtSignal()

    def __init__(self, warehouse=None, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.analyzer = PdfPlanAnalyzer()
        self.openai_service = OpenAiPlanService()
        self.analysis_result: Optional[Dict[str, Any]] = None
        self.plan_files: List[str] = []

        self._setup_ui()

    def set_warehouse(self, warehouse):
        self.warehouse = warehouse
        if hasattr(self, 'viewport_3d') and self.viewport_3d:
            self.viewport_3d.set_warehouse(warehouse)

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setStyleSheet("background-color: #0E1726; color: #FFFFFF;")

        # -------------------------------------------------------------
        # 1. Barra de Herramientas Superior Independiente (Auto Toolbar)
        # -------------------------------------------------------------
        toolbar = QFrame()
        toolbar.setFixedHeight(54)
        toolbar.setStyleSheet("""
            QFrame {
                background-color: #101A26;
                border-bottom: 1px solid #1E293B;
            }
        """)
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(12, 0, 12, 0)
        tb_layout.setSpacing(10)

        # Título del módulo
        lbl_auto_title = QLabel("🤖 <b>MODO AUTO</b> | Modelado Autónomo desde Planos")
        lbl_auto_title.setStyleSheet("color: #E65A28; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        tb_layout.addWidget(lbl_auto_title)

        tb_layout.addSpacing(15)

        # Botón de Cargar Más Planos
        self.btn_load_more = QPushButton("📂 Cargar Planos (Multi-PDF)")
        self.btn_load_more.setFixedHeight(34)
        self.btn_load_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_load_more.setStyleSheet("""
            QPushButton {
                background-color: #0284C7;
                color: #FFFFFF;
                border: 1px solid #38BDF8;
                border-radius: 6px;
                padding: 0 14px;
                font-weight: bold;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background-color: #0369A1;
                border-color: #7DD3FC;
            }
        """)
        self.btn_load_more.clicked.connect(self._on_browse_more_clicked)
        tb_layout.addWidget(self.btn_load_more)

        # Botón para alternar entre el Área de Carga y el Modelo 3D
        self.btn_toggle_view = QPushButton("🔄 Cambiar a Área de Carga")
        self.btn_toggle_view.setFixedHeight(32)
        self.btn_toggle_view.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_view.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #38BDF8;
                border: 1px solid #0284C7;
                border-radius: 6px;
                padding: 0 10px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #0284C7;
                color: #FFFFFF;
            }
        """)
        self.btn_toggle_view.clicked.connect(self._on_toggle_view_clicked)
        self.btn_toggle_view.setVisible(False)
        tb_layout.addWidget(self.btn_toggle_view)

        tb_layout.addStretch()

        # Botón para volver a diseño regular
        self.btn_back_model = QPushButton("👁 Volver a Diseño del Modelo")
        self.btn_back_model.setFixedHeight(32)
        self.btn_back_model.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back_model.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #CBD5E1;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #FFFFFF;
            }
        """)
        self.btn_back_model.clicked.connect(self.back_to_model_requested.emit)
        tb_layout.addWidget(self.btn_back_model)

        main_layout.addWidget(toolbar)

        # -------------------------------------------------------------
        # 2. Área Central Dividida (Splitter: Stack [Carga / 3D] + Panel de Análisis)
        # -------------------------------------------------------------
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: #1E293B;
                width: 3px;
            }
        """)

        # Stack central: Index 0 = Zona de Carga, Index 1 = Viewport 3D
        self.center_stack = QStackedWidget(self)

        # Vista 0: Área de Carga Drag & Drop
        self.drop_zone = PlanDropZone(self)
        self.drop_zone.files_dropped.connect(self._on_plans_dropped)
        self.center_stack.addWidget(self.drop_zone)

        # Vista 1: Viewport 3D Interactivo
        self.viewport_3d = Viewport3D(self)
        if self.warehouse:
            self.viewport_3d.set_warehouse(self.warehouse)
        self.center_stack.addWidget(self.viewport_3d)

        splitter.addWidget(self.center_stack)

        # Panel Lateral de Análisis y Calibración BIM
        self.analysis_panel = self._create_analysis_panel()
        splitter.addWidget(self.analysis_panel)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([900, 480])

        main_layout.addWidget(splitter, stretch=1)

    def _create_analysis_panel(self) -> QWidget:
        """Crea el panel lateral de revisión de datos analizados y generación de modelo."""
        panel = QWidget()
        panel.setFixedWidth(460)
        panel.setStyleSheet("background-color: #101A26; border-left: 1px solid #1E293B;")
        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(14, 12, 14, 12)
        vbox.setSpacing(10)

        # Tarjeta de Estado del Análisis
        card_status = QFrame()
        card_status.setStyleSheet("""
            QFrame {
                background: rgba(2, 132, 199, 0.08);
                border: 1px solid rgba(2, 132, 199, 0.35);
                border-radius: 8px;
                padding: 8px;
            }
        """)
        c_layout = QVBoxLayout(card_status)
        c_layout.setContentsMargins(6, 6, 6, 6)
        c_layout.setSpacing(4)
        
        self.lbl_status_head = QLabel("📋 <b>Estado del Análisis de Planos</b>")
        self.lbl_status_head.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold;")
        c_layout.addWidget(self.lbl_status_head)

        self.lbl_status_desc = QLabel("Suelte o seleccione uno o varios planos para iniciar la lectura.")
        self.lbl_status_desc.setWordWrap(True)
        self.lbl_status_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        c_layout.addWidget(self.lbl_status_desc)

        # Barra de progreso y lectura de análisis
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #0F172A;
                border: 1px solid #334155;
                border-radius: 6px;
                text-align: center;
                color: #CBD5E1;
                font-size: 9px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284C7, stop:0.5 #38BDF8, stop:1 #E65A28);
                border-radius: 5px;
            }
        """)
        c_layout.addWidget(self.progress_bar)

        self.btn_reanalyze = QPushButton("✨ Analizar Set de Planos")
        self.btn_reanalyze.setFixedHeight(30)
        self.btn_reanalyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reanalyze.setEnabled(False)
        self.btn_reanalyze.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #38BDF8;
                border: 1px solid #0284C7;
                border-radius: 5px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover:enabled {
                background-color: #0284C7;
                color: #FFFFFF;
            }
            QPushButton:disabled {
                border-color: #334155;
                color: #475569;
            }
        """)
        self.btn_reanalyze.clicked.connect(self._run_analysis)
        c_layout.addWidget(self.btn_reanalyze)

        vbox.addWidget(card_status)

        # Área con scroll para dimensiones, ejes y niveles
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        s_layout = QVBoxLayout(scroll_content)
        s_layout.setContentsMargins(0, 0, 0, 0)
        s_layout.setSpacing(12)

        # Grupo: Dimensiones Generales de la Nave
        grp_dims = QGroupBox("📏 Dimensiones Generales Calculadas")
        grp_dims.setStyleSheet("""
            QGroupBox {
                border: 1px solid #334155;
                border-radius: 6px;
                margin-top: 10px;
                font-weight: bold;
                color: #E2E8F0;
                padding-top: 14px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
        """)
        d_layout = QVBoxLayout(grp_dims)
        d_layout.setSpacing(8)

        row_w = QHBoxLayout()
        row_w.addWidget(QLabel("Ancho Total X (m):"))
        self.spn_width_x = QDoubleSpinBox()
        self.spn_width_x.setRange(1.0, 1000.0)
        self.spn_width_x.setValue(120.0)
        self.spn_width_x.setDecimals(2)
        row_w.addWidget(self.spn_width_x)
        d_layout.addLayout(row_w)

        row_l = QHBoxLayout()
        row_l.addWidget(QLabel("Largo Total Y (m):"))
        self.spn_length_y = QDoubleSpinBox()
        self.spn_length_y.setRange(1.0, 1000.0)
        self.spn_length_y.setValue(60.0)
        self.spn_length_y.setDecimals(2)
        row_l.addWidget(self.spn_length_y)
        d_layout.addLayout(row_l)

        row_h = QHBoxLayout()
        row_h.addWidget(QLabel("Altura Libre (m):"))
        self.spn_clear_h = QDoubleSpinBox()
        self.spn_clear_h.setRange(1.0, 100.0)
        self.spn_clear_h.setValue(10.0)
        self.spn_clear_h.setDecimals(2)
        row_h.addWidget(self.spn_clear_h)
        d_layout.addLayout(row_h)

        s_layout.addWidget(grp_dims)

        # Grupo: Ejes X
        grp_gx = QGroupBox("📌 Ejes Numéricos (X)")
        gx_layout = QVBoxLayout(grp_gx)
        self.table_gx = QTableWidget()
        self.table_gx.setColumnCount(3)
        self.table_gx.setHorizontalHeaderLabels(["Eje", "Distancia (m)", "Acumulado (m)"])
        self.table_gx.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_gx.setFixedHeight(120)
        self.table_gx.setStyleSheet("""
            QTableWidget {
                background-color: #0F172A;
                border: 1px solid #334155;
                color: #CBD5E1;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #1E293B;
                color: #38BDF8;
                font-weight: bold;
                border: 1px solid #334155;
            }
        """)
        gx_layout.addWidget(self.table_gx)
        s_layout.addWidget(grp_gx)

        # Grupo: Ejes Y
        grp_gy = QGroupBox("📌 Ejes Alfabéticos (Y)")
        gy_layout = QVBoxLayout(grp_gy)
        self.table_gy = QTableWidget()
        self.table_gy.setColumnCount(3)
        self.table_gy.setHorizontalHeaderLabels(["Eje", "Distancia (m)", "Acumulado (m)"])
        self.table_gy.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_gy.setFixedHeight(110)
        self.table_gy.setStyleSheet("""
            QTableWidget {
                background-color: #0F172A;
                border: 1px solid #334155;
                color: #CBD5E1;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #1E293B;
                color: #38BDF8;
                font-weight: bold;
                border: 1px solid #334155;
            }
        """)
        gy_layout.addWidget(self.table_gy)
        s_layout.addWidget(grp_gy)

        # Grupo: Niveles
        grp_lev = QGroupBox("⛰ Niveles del Proyecto")
        lev_layout = QVBoxLayout(grp_lev)
        self.table_levels = QTableWidget()
        self.table_levels.setColumnCount(2)
        self.table_levels.setHorizontalHeaderLabels(["Nivel", "Elevación"])
        self.table_levels.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_levels.setFixedHeight(120)
        self.table_levels.setStyleSheet("""
            QTableWidget {
                background-color: #0F172A;
                border: 1px solid #334155;
                color: #CBD5E1;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #1E293B;
                color: #38BDF8;
                font-weight: bold;
                border: 1px solid #334155;
            }
        """)
        lev_layout.addWidget(self.table_levels)
        s_layout.addWidget(grp_lev)

        scroll.setWidget(scroll_content)
        vbox.addWidget(scroll, stretch=1)

        # Botón Principal de Modelado
        self.btn_generate_model = QPushButton("⚡ CREAR MODELO BIM DESDE PLANOS")
        self.btn_generate_model.setFixedHeight(42)
        self.btn_generate_model.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_generate_model.setEnabled(False)
        self.btn_generate_model.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 8px;
                font-weight: bold;
                font-size: 12px;
                letter-spacing: 0.5px;
            }
            QPushButton:hover:enabled {
                background-color: #FF6633;
                border-color: #FFAA88;
            }
            QPushButton:disabled {
                background-color: #1E293B;
                border-color: #334155;
                color: #64748B;
            }
        """)
        self.btn_generate_model.clicked.connect(self._on_generate_model_clicked)
        vbox.addWidget(self.btn_generate_model)

        return panel

    def _on_browse_more_clicked(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleccionar uno o varios Planos PDF",
            "",
            "Archivos PDF (*.pdf)"
        )
        if files:
            self._on_plans_dropped(files)

    def _on_plans_dropped(self, files: List[str]):
        """Callback cuando se cargan o sueltan archivos PDF."""
        self.plan_files = list(files)
        self.btn_reanalyze.setEnabled(True)
        self.lbl_status_head.setText(f"📁 <b>{len(self.plan_files)} Plano(s) Cargado(s)</b>")
        names_preview = ", ".join([os.path.basename(f) for f in self.plan_files[:3]])
        if len(self.plan_files) > 3:
            names_preview += f" y {len(self.plan_files) - 3} más..."
        self.lbl_status_desc.setText(f"Planos listos para analizar: {names_preview}")

        # Ejecutar análisis automático
        self._run_analysis()

    def _on_toggle_view_clicked(self):
        """Permite alternar entre el área de carga y el modelo 3D."""
        if self.center_stack.currentIndex() == 0:
            self.center_stack.setCurrentIndex(1)
            self.btn_toggle_view.setText("🔄 Cambiar a Área de Carga")
        else:
            self.center_stack.setCurrentIndex(0)
            self.btn_toggle_view.setText("🔄 Ver Modelo 3D")

    def _run_analysis(self):
        """Ejecuta el motor de análisis y lectura coordinada sobre el set de planos."""
        if not self.plan_files:
            return

        from PyQt6.QtWidgets import QApplication

        self.lbl_status_head.setText("⏳ <b>Leyendo y Analizando Set de Planos...</b>")
        self.lbl_status_desc.setText(f"Extrayendo información coordinada de {len(self.plan_files)} lámina(s)...")
        self.progress_bar.setValue(15)
        QApplication.processEvents()

        # Recopilar textos de todas las láminas
        plans_text = {}
        for i, pf in enumerate(self.plan_files):
            try:
                import pypdf
                reader = pypdf.PdfReader(pf)
                text = ""
                for page in reader.pages:
                    text += (page.extract_text() or "") + "\n"
                plans_text[os.path.basename(pf)] = text
            except Exception as e:
                print(f"Error reading {pf}: {e}")

        self.progress_bar.setValue(45)
        QApplication.processEvents()

        # Si OpenAI está configurado, usar análisis coordinado con LLM
        res = None
        if self.openai_service.is_configured and len(plans_text) > 0:
            self.lbl_status_desc.setText("🤖 Analizando y conciliando set con OpenAI...")
            QApplication.processEvents()
            res = self.openai_service.analyze_plan_set(plans_text)

        # Si no hay OpenAI o falló, utilizar el analizador algorítmico local
        if not res or res.get("status") != "success":
            primary_plan = self.plan_files[0]
            # Priorizar plano arquitectónico si existe
            for pf in self.plan_files:
                if any(k in os.path.basename(pf).upper() for k in ("A100", "ARCH", "PLANTA", "PLAN")):
                    primary_plan = pf
                    break
            res = self.analyzer.analyze_file(primary_plan)

        self.progress_bar.setValue(80)
        QApplication.processEvents()

        if res.get("status") != "success":
            self.progress_bar.setValue(0)
            self.lbl_status_head.setText("❌ <b>Error de Lectura</b>")
            QMessageBox.warning(self, "Aviso de Análisis", f"Error durante la lectura:\n{res.get('message', '')}")
            return

        self.analysis_result = res

        # Actualizar tarjeta de estado
        self.lbl_status_head.setText("✅ <b>Set de Planos Analizado con Éxito</b>")
        provider = res.get("provider", "Motor Algorítmico Local")
        self.lbl_status_desc.setText(f"<b>Fuente:</b> {provider} | <b>Láminas conciliadas:</b> {len(self.plan_files)}")
        self.progress_bar.setValue(100)

        # Dimensiones generales
        dims = res.get("warehouse_dimensions", {})
        self.spn_width_x.setValue(dims.get("width_x", 120.0))
        self.spn_length_y.setValue(dims.get("length_y", 60.0))
        self.spn_clear_h.setValue(dims.get("clear_height", 10.0))

        # Poblar tabla de Ejes X
        gx = res.get("grids_x", [])
        self.table_gx.setRowCount(len(gx))
        for row, g in enumerate(gx):
            self.table_gx.setItem(row, 0, QTableWidgetItem(str(g["name"])))
            self.table_gx.setItem(row, 1, QTableWidgetItem(f"{g.get('distance', 0.0):.2f} m"))
            self.table_gx.setItem(row, 2, QTableWidgetItem(f"{g.get('cumulative', 0.0):.2f} m"))

        # Poblar tabla de Ejes Y
        gy = res.get("grids_y", [])
        self.table_gy.setRowCount(len(gy))
        for row, g in enumerate(gy):
            self.table_gy.setItem(row, 0, QTableWidgetItem(str(g["name"])))
            self.table_gy.setItem(row, 1, QTableWidgetItem(f"{g.get('distance', 0.0):.2f} m"))
            self.table_gy.setItem(row, 2, QTableWidgetItem(f"{g.get('cumulative', 0.0):.2f} m"))

        # Poblar tabla de Niveles
        levels = res.get("levels", [])
        self.table_levels.setRowCount(len(levels))
        for row, lev in enumerate(levels):
            self.table_levels.setItem(row, 0, QTableWidgetItem(str(lev["name"])))
            self.table_levels.setItem(row, 1, QTableWidgetItem(f"{lev.get('elevation', 0.0):+.2f} m"))

        # Aplicar al modelo y conmutar a la vista 3D automáticamente
        self._apply_model_and_show_3d()

    def _apply_model_and_show_3d(self):
        """Modela la nave en Python y conmuta automáticamente la ventana al Viewport 3D."""
        if not self.warehouse or not self.analysis_result:
            return

        w_x = self.spn_width_x.value()
        l_y = self.spn_length_y.value()
        clear_h = self.spn_clear_h.value()

        # Aplicar extracción estructurada
        apply_ai_extraction_to_warehouse(self.analysis_result, self.warehouse)
        self.warehouse.width_x = w_x
        self.warehouse.length_y = l_y
        self.warehouse.clear_height = clear_h

        # Conmutar dinámicamente la ventana al Viewport 3D
        self.center_stack.setCurrentIndex(1)
        self.btn_toggle_view.setVisible(True)
        self.btn_toggle_view.setText("🔄 Cambiar a Área de Carga")

        # Refrescar geometría 3D
        if hasattr(self, 'viewport_3d') and self.viewport_3d:
            self.viewport_3d.set_warehouse(self.warehouse)
            self.viewport_3d.update()

        self.btn_generate_model.setEnabled(True)

    def _on_generate_model_clicked(self):
        """Notifica la consolidación definitiva del modelo hacia toda la aplicación."""
        if not self.warehouse:
            return

        self._apply_model_and_show_3d()
        self.model_generated.emit(self.warehouse)

        gx = self.analysis_result.get("grids_x", []) if self.analysis_result else []
        gy = self.analysis_result.get("grids_y", []) if self.analysis_result else []
        levels = self.analysis_result.get("levels", []) if self.analysis_result else []

        ret = QMessageBox.information(
            self,
            "Modelo BIM Consolidado",
            f"¡Modelo generado exitosamente desde los planos!\n\n"
            f"• Ancho Total X: {self.warehouse.width_x:.2f} m ({len(gx)} Ejes)\n"
            f"• Largo Total Y: {self.warehouse.length_y:.2f} m ({len(gy)} Ejes)\n"
            f"• Altura Libre: {self.warehouse.clear_height:.2f} m\n"
            f"• Niveles ajustados: {len(levels)}\n\n"
            f"¿Desea volver a la vista principal de diseño del proyecto?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if ret == QMessageBox.StandardButton.Yes:
            self.back_to_model_requested.emit()
