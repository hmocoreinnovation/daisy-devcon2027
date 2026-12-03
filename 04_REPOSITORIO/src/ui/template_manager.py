# -*- coding: utf-8 -*-
"""
Template Manager & Dialogs for Core Inn. - Diseño Paramétrico
Permite:
1. Crear un template a partir de la configuración del proyecto actual.
2. Abrir, explorar y aplicar templates guardados para copiar su configuración al proyecto actual.
"""

import os
import json
import datetime
from src.ui.lucide_icons import get_lucide_icon
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QListWidget, QListWidgetItem, QLineEdit, QTextEdit,
    QMessageBox, QFileDialog, QSplitter, QWidget
)
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFont, QCursor

from src.models.warehouse_data import LevelDefinition

DARK_DIALOG_STYLE = """
    QDialog {
        background-color: #0E1724;
        color: #FFFFFF;
    }
    QLabel {
        color: #FFFFFF;
    }
    QLineEdit {
        background-color: #121E2C;
        color: #FFFFFF;
        border: 1px solid #254467;
        border-radius: 4px;
        padding: 7px 10px;
        font-size: 12px;
    }
    QLineEdit:focus {
        border-color: #E65A28;
    }
    QTextEdit {
        background-color: #121E2C;
        color: #FFFFFF;
        border: 1px solid #254467;
        border-radius: 4px;
        padding: 8px;
        font-size: 11px;
    }
    QTextEdit:focus {
        border-color: #E65A28;
    }
    QPushButton {
        background-color: #254467;
        color: #FFFFFF;
        border: 1px solid #3F6183;
        border-radius: 4px;
        padding: 6px 16px;
        font-size: 11px;
        font-weight: bold;
    }
    QPushButton:hover {
        background-color: #3F6183;
    }
    QPushButton#primaryButton {
        background-color: #E65A28;
        border-color: #FF6E38;
        color: #FFFFFF;
    }
    QPushButton#primaryButton:hover {
        background-color: #FF6E38;
    }
"""

def get_templates_dir():
    repo_dir = r"Y:\00_Admin\03. Core Innovation - BIM\00. Core Innovation\Z_Alejandro Sanchez\44_RVT_Warehouse 3.0\00_Antigravity"
    proj_templates = os.path.join(repo_dir, "templates")
    try:
        os.makedirs(proj_templates, exist_ok=True)
        return proj_templates
    except Exception:
        fallback = os.path.join(os.path.expanduser("~"), ".hmo_warehouse", "templates")
        os.makedirs(fallback, exist_ok=True)
        return fallback

def seed_default_templates_if_empty():
    tdir = get_templates_dir()
    try:
        existing = [f for f in os.listdir(tdir) if f.endswith(".json")]
    except Exception:
        existing = []

    if existing:
        return

    # Seed 1: Nave Estandar Precast 12x15m
    t1 = {
        "name": "Nave Estándar Precast 12×15m",
        "description": "Prototipo estándar con sistema Precast, claros de 12×15m, 10 bahías en X, 4 en Y. Altura libre 10m con armaduras estructurales.",
        "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "wall_system": "Precast",
        "selected_wall_type": 'Basic Wall: HMO_PRECAST_8"',
        "walls_per_bay": 1,
        "num_bays_x": 10,
        "bay_spacing_x": 12.0,
        "front_grid_offset": 0.4572,
        "num_bays_y": 4,
        "bay_spacing_y": 15.0,
        "lateral_grid_offset": 0.0,
        "clear_height": 10.0,
        "slope_percent": 5.0,
        "parapet_height": 1.2,
        "roof_type_shape": "Dos Aguas",
        "roof_structural_system": "Armaduras + Joist",
        "selected_primary_col": "HMO_HSS_COLUMN: HSS_0.50m",
        "selected_secundary_col": "HMO_IPR_COLUMN: IPR_0.40m",
        "selected_truss_framing": "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m",
        "selected_secondary_framing": "HMO_JOIST: JOIST_H=0.50m",
        "selected_perimetral_framing": "HMO_POLIN C: POLIN C_H=0.15m",
        "joist_spacing": 1.50,
        "selected_roof_type": "Basic Roof: HMO_KR-18",
        "selected_floor_type": 'Floor: HMO_CONCRETE_HEAVY TRAFFIC_8"',
        "levels": [
            {"name": "NIVEL ANDEN", "elevation": -1.20, "splits_wall": False},
            {"name": "NPT+0.00 - FLOOR PLAN", "elevation": 0.0, "splits_wall": False},
            {"name": "ALTURA LIBRE", "elevation": 10.0, "splits_wall": False},
            {"name": "NSC - ROOF PLAN", "elevation": 11.5, "splits_wall": False},
            {"name": "NSM - NIVEL SUPERIOR MURO", "elevation": 12.7, "splits_wall": False}
        ]
    }
    try:
        with open(os.path.join(tdir, "Nave_Estandar_Precast_12x15m.template.json"), "w", encoding="utf-8") as f:
            json.dump(t1, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Error seeding t1:", e)

    # Seed 2: Nave Ligera Tilt-up 10x12m
    t2 = {
        "name": "Nave Ligera Tilt-Up 10×12m",
        "description": "Prototipo modular para naves de almacenamiento y logística ligera con paneles de concreto Tilt-Up de 2 paneles por bahía.",
        "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "wall_system": "Tilt up",
        "selected_wall_type": 'Basic Wall: HMO_TILT UP_7"',
        "walls_per_bay": 2,
        "num_bays_x": 8,
        "bay_spacing_x": 10.0,
        "front_grid_offset": 0.4572,
        "num_bays_y": 4,
        "bay_spacing_y": 12.0,
        "lateral_grid_offset": 0.0,
        "clear_height": 9.5,
        "slope_percent": 4.0,
        "parapet_height": 1.0,
        "roof_type_shape": "Dos Aguas",
        "roof_structural_system": "Armaduras + Polín C",
        "selected_primary_col": "HMO_HSS_COLUMN: HSS_0.50m",
        "selected_secundary_col": "HMO_IPR_COLUMN: IPR_0.40m",
        "selected_truss_framing": "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m",
        "selected_secondary_framing": "HMO_JOIST: JOIST_H=0.50m",
        "selected_perimetral_framing": "HMO_POLIN C: POLIN C_H=0.15m",
        "joist_spacing": 1.50,
        "selected_roof_type": "Basic Roof: HMO_KR-18",
        "selected_floor_type": 'Floor: HMO_CONCRETE_HEAVY TRAFFIC_8"',
        "levels": [
            {"name": "NIVEL ANDEN", "elevation": -1.20, "splits_wall": False},
            {"name": "NPT+0.00 - FLOOR PLAN", "elevation": 0.0, "splits_wall": False},
            {"name": "ALTURA LIBRE", "elevation": 9.5, "splits_wall": False},
            {"name": "NSC - ROOF PLAN", "elevation": 10.7, "splits_wall": False},
            {"name": "NSM - NIVEL SUPERIOR MURO", "elevation": 11.7, "splits_wall": False}
        ]
    }
    try:
        with open(os.path.join(tdir, "Nave_Ligera_TiltUp_10x12m.template.json"), "w", encoding="utf-8") as f:
            json.dump(t2, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Error seeding t2:", e)

def list_saved_templates():
    seed_default_templates_if_empty()
    tdir = get_templates_dir()
    templates = []
    if not os.path.exists(tdir):
        return templates

    for fname in sorted(os.listdir(tdir)):
        if fname.endswith(".json"):
            fpath = os.path.join(tdir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    data["_filepath"] = fpath
                    data["_filename"] = fname
                    templates.append(data)
            except Exception as e:
                print(f"Error loading template {fname}: {e}")
    return templates

def apply_template_to_warehouse(template_dict, warehouse):
    """Copia todas las configuraciones del template al modelo de warehouse especificado"""
    if "wall_system" in template_dict:
        warehouse.wall_system = template_dict["wall_system"]
    if "num_bays_x" in template_dict:
        warehouse.num_bays_x = int(template_dict["num_bays_x"])
    if "bay_spacing_x" in template_dict:
        warehouse.bay_spacing_x = float(template_dict["bay_spacing_x"])
    warehouse.width_x = round(warehouse.num_bays_x * warehouse.bay_spacing_x, 3)

    if "num_bays_y" in template_dict:
        warehouse.num_bays_y = int(template_dict["num_bays_y"])
    if "bay_spacing_y" in template_dict:
        warehouse.bay_spacing_y = float(template_dict["bay_spacing_y"])
    warehouse.length_y = round(warehouse.num_bays_y * warehouse.bay_spacing_y, 3)

    if "front_grid_offset" in template_dict:
        warehouse.front_grid_offset = float(template_dict["front_grid_offset"])
    if "lateral_grid_offset" in template_dict:
        warehouse.lateral_grid_offset = float(template_dict["lateral_grid_offset"])

    # Alturas y cubiertas (soporte tanto de nombres canónicos como antiguos)
    if "clear_height" in template_dict:
        warehouse.clear_height = float(template_dict["clear_height"])
    elif "roof_clear_height" in template_dict:
        warehouse.clear_height = float(template_dict["roof_clear_height"])

    if "slope_percent" in template_dict:
        warehouse.slope_percent = float(template_dict["slope_percent"])
    elif "roof_slope" in template_dict:
        warehouse.slope_percent = float(template_dict["roof_slope"])

    if "parapet_height" in template_dict:
        warehouse.parapet_height = float(template_dict["parapet_height"])
    elif "roof_parapet_height" in template_dict:
        warehouse.parapet_height = float(template_dict["roof_parapet_height"])

    if "roof_type_shape" in template_dict:
        warehouse.roof_type_shape = template_dict["roof_type_shape"]

    if "roof_structural_system" in template_dict:
        warehouse.roof_structural_system = template_dict["roof_structural_system"]
    if "selected_wall_type" in template_dict:
        warehouse.selected_wall_type = template_dict["selected_wall_type"]
    if "walls_per_bay" in template_dict:
        warehouse.walls_per_bay = int(template_dict["walls_per_bay"])

    # Estructuras y componentes
    for attr in [
        "selected_primary_col", "selected_secundary_col", "selected_truss_framing",
        "selected_main_beam", "selected_secondary_framing", "selected_perimetral_framing",
        "selected_roof_type", "selected_floor_type"
    ]:
        if attr in template_dict:
            setattr(warehouse, attr, template_dict[attr])
    if "joist_spacing" in template_dict:
        warehouse.joist_spacing = float(template_dict["joist_spacing"])

    # Niveles
    if "levels" in template_dict and template_dict["levels"]:
        warehouse.custom_levels = [
            LevelDefinition(
                name=item["name"],
                elevation=float(item["elevation"]),
                splits_wall=item.get("splits_wall", False)
            )
            for item in template_dict["levels"]
        ]

class CreateTemplateDialog(QDialog):
    """Diálogo para crear y guardar un template en base al proyecto actual"""
    def __init__(self, warehouse, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.setWindowTitle("Crear Template en base a este proyecto")
        self.resize(520, 380)
        self.setModal(True)
        self.setStyleSheet(DARK_DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        lbl_title = QLabel("Guardar Configuración Actual como Template Reutilizable")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #FFFFFF;")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            f"Se guardará el prototipo paramétrico con sistema constructivo ({self.warehouse.wall_system}), "
            f"dimensiones ({self.warehouse.num_bays_x}x{self.warehouse.num_bays_y} bahías, "
            f"{self.warehouse.width_x:.1f}x{self.warehouse.length_y:.1f} m), "
            f"alturas ({self.warehouse.clear_height:.1f}m libre), sistema estructural y niveles para ser "
            f"reutilizado en cualquier proyecto futuro."
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("font-size: 11px; color: #8BAAC4; line-height: 1.4;")
        layout.addWidget(lbl_desc)

        # Nombre del template
        lbl_name = QLabel("Nombre del Template:")
        lbl_name.setStyleSheet("font-weight: bold; font-size: 11px; color: #FFFFFF;")
        layout.addWidget(lbl_name)

        self.txt_name = QLineEdit()
        self.txt_name.setText(f"Template_{self.warehouse.project_name}")
        layout.addWidget(self.txt_name)

        # Descripción
        lbl_desc_input = QLabel("Descripción / Notas del Prototipo:")
        lbl_desc_input.setStyleSheet("font-weight: bold; font-size: 11px; color: #FFFFFF;")
        layout.addWidget(lbl_desc_input)

        self.txt_desc = QTextEdit()
        self.txt_desc.setPlaceholderText("Ej. Prototipo estándar para naves logísticas con claros de 12m...")
        self.txt_desc.setMaximumHeight(75)
        layout.addWidget(self.txt_desc)

        # Botones
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("  Guardar Template")
        btn_save.setIcon(get_lucide_icon("save", "#FFFFFF", 16))
        btn_save.setIconSize(QSize(16, 16))
        btn_save.setObjectName("primaryButton")
        btn_save.clicked.connect(self._save_template)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)

    def _save_template(self):
        name = self.txt_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Campo requerido", "Por favor ingresa un nombre para el template.")
            return

        desc = self.txt_desc.toPlainText().strip()
        tdir = get_templates_dir()
        safe_name = "".join([c if c.isalnum() or c in "._- " else "_" for c in name])
        filename = f"{safe_name}.template.json"
        filepath = os.path.join(tdir, filename)

        # Obtener niveles activos
        levels_data = []
        source_levels = self.warehouse.custom_levels if self.warehouse.custom_levels else self.warehouse.calculate_levels()
        for lvl in source_levels:
            levels_data.append({
                "name": lvl.name,
                "elevation": lvl.elevation,
                "splits_wall": getattr(lvl, "splits_wall", False)
            })

        data = {
            "name": name,
            "description": desc,
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "wall_system": self.warehouse.wall_system,
            "selected_wall_type": self.warehouse.selected_wall_type,
            "walls_per_bay": self.warehouse.walls_per_bay,
            "num_bays_x": self.warehouse.num_bays_x,
            "bay_spacing_x": self.warehouse.bay_spacing_x,
            "front_grid_offset": self.warehouse.front_grid_offset,
            "num_bays_y": self.warehouse.num_bays_y,
            "bay_spacing_y": self.warehouse.bay_spacing_y,
            "lateral_grid_offset": self.warehouse.lateral_grid_offset,
            "clear_height": self.warehouse.clear_height,
            "slope_percent": self.warehouse.slope_percent,
            "parapet_height": self.warehouse.parapet_height,
            "roof_type_shape": self.warehouse.roof_type_shape,
            "roof_structural_system": self.warehouse.roof_structural_system,
            "selected_primary_col": self.warehouse.selected_primary_col,
            "selected_secundary_col": self.warehouse.selected_secundary_col,
            "selected_truss_framing": self.warehouse.selected_truss_framing,
            "selected_main_beam": self.warehouse.selected_main_beam,
            "selected_secondary_framing": self.warehouse.selected_secondary_framing,
            "selected_perimetral_framing": self.warehouse.selected_perimetral_framing,
            "joist_spacing": self.warehouse.joist_spacing,
            "selected_roof_type": self.warehouse.selected_roof_type,
            "selected_floor_type": self.warehouse.selected_floor_type,
            "levels": levels_data
        }

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            QMessageBox.information(
                self, "Template Guardado",
                f"El template '{name}' ha sido guardado exitosamente en:\n{filepath}\n\n"
                "Ahora podrás seleccionarlo y aplicarlo a cualquier proyecto desde 'Abrir Templates Guardados'."
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error al Guardar", f"No se pudo guardar el archivo del template:\n{e}")

class TemplateManagerDialog(QDialog):
    """Diálogo para ver, gestionar y aplicar templates guardados al proyecto actual"""
    template_applied = pyqtSignal(dict)

    def __init__(self, warehouse, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.setWindowTitle("Templates y Plantillas Guardadas")
        self.resize(840, 560)
        self.setModal(True)
        self.setStyleSheet(DARK_DIALOG_STYLE)
        self.templates = []
        self.selected_template = None

        self._setup_ui()
        self._load_templates()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(14)

        # Header info
        lbl_header = QLabel("Galería de Templates de Naves Industriales")
        lbl_header.setStyleSheet("font-size: 16px; font-weight: bold; color: #FFFFFF;")
        main_layout.addWidget(lbl_header)

        lbl_sub = QLabel("Selecciona un template para revisar sus especificaciones y copiar su configuración al proyecto actual:")
        lbl_sub.setStyleSheet("font-size: 11px; color: #8BAAC4;")
        main_layout.addWidget(lbl_sub)

        # Body: Left List, Right Details
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left Column: List
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        lbl_list_title = QLabel("Plantillas Disponibles:")
        lbl_list_title.setStyleSheet("font-weight: bold; font-size: 11px; color: #BFD1E5;")
        left_layout.addWidget(lbl_list_title)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: #121E2C;
                border: 1px solid #254467;
                border-radius: 6px;
                color: #FFFFFF;
                padding: 4px;
            }
            QListWidget::item {
                padding: 10px 12px;
                border-radius: 4px;
                margin-bottom: 3px;
                font-size: 11px;
                color: #E2E8F0;
            }
            QListWidget::item:hover {
                background-color: #1F3650;
            }
            QListWidget::item:selected {
                background-color: #254467;
                color: #FA6A36;
                font-weight: bold;
                border-left: 3px solid #E65A28;
            }
        """)
        self.list_widget.currentRowChanged.connect(self._on_template_selected)
        left_layout.addWidget(self.list_widget, stretch=1)

        # Action Buttons on Left
        h_left_btns = QHBoxLayout()
        btn_import = QPushButton("  Importar...")
        btn_import.setIcon(get_lucide_icon("folder-open", "#CBD5E1", 16))
        btn_import.setIconSize(QSize(16, 16))
        btn_import.setToolTip("Importar un archivo .template.json externo")
        btn_import.clicked.connect(self._import_template_file)
        h_left_btns.addWidget(btn_import)

        btn_delete = QPushButton("  Eliminar")
        btn_delete.setIcon(get_lucide_icon("trash-2", "#EF4444", 16))
        btn_delete.setIconSize(QSize(16, 16))
        btn_delete.setStyleSheet("""
            QPushButton {
                background-color: #3A1B1F;
                color: #FF7B88;
                border: 1px solid #6E2D34;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #D32F2F;
                color: #FFFFFF;
            }
        """)
        btn_delete.clicked.connect(self._delete_selected_template)
        h_left_btns.addWidget(btn_delete)

        left_layout.addLayout(h_left_btns)
        splitter.addWidget(left_widget)

        # Right Column: Details Card
        self.right_card = QFrame()
        self.right_card.setStyleSheet("""
            QFrame {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        right_layout = QVBoxLayout(self.right_card)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(10)

        self.lbl_t_name = QLabel("Selecciona un template")
        self.lbl_t_name.setStyleSheet("font-size: 16px; font-weight: bold; color: #FFFFFF;")
        right_layout.addWidget(self.lbl_t_name)

        self.lbl_t_desc = QLabel("Descripción:")
        self.lbl_t_desc.setWordWrap(True)
        self.lbl_t_desc.setStyleSheet("font-size: 11px; color: #BFD1E5;")
        right_layout.addWidget(self.lbl_t_desc)

        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #254467;")
        right_layout.addWidget(div)

        # Specs Text Area
        self.txt_specs = QTextEdit()
        self.txt_specs.setReadOnly(True)
        self.txt_specs.setStyleSheet("""
            QTextEdit {
                background-color: #121E2C;
                border: 1px solid #254467;
                border-radius: 6px;
                padding: 10px;
                font-size: 11px;
                color: #E2EDF8;
                line-height: 1.5;
            }
        """)
        right_layout.addWidget(self.txt_specs, stretch=1)

        # Apply Button
        self.btn_apply = QPushButton("  Aplicar Configuración al Proyecto Actual")
        self.btn_apply.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
        self.btn_apply.setIconSize(QSize(16, 16))
        self.btn_apply.setObjectName("primaryButton")
        self.btn_apply.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 6px;
                padding: 10px 18px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #FF6E38;
            }
        """)
        self.btn_apply.clicked.connect(self._apply_current_template)
        right_layout.addWidget(self.btn_apply)

        splitter.addWidget(self.right_card)
        splitter.setSizes([300, 500])
        main_layout.addWidget(splitter, stretch=1)

        # Close button bottom
        btn_close_layout = QHBoxLayout()
        btn_close_layout.addStretch()
        btn_close = QPushButton(" Cerrar")
        btn_close.setIcon(get_lucide_icon("x", "#94A3B8", 14))
        btn_close.setIconSize(QSize(14, 14))
        btn_close.clicked.connect(self.reject)
        btn_close_layout.addWidget(btn_close)
        main_layout.addLayout(btn_close_layout)

    def _load_templates(self):
        self.templates = list_saved_templates()
        self.list_widget.clear()
        for t in self.templates:
            sys_tag = t.get("wall_system", "N/A")
            item = QListWidgetItem(f"• {t.get('name', 'Template')}  [{sys_tag}]")
            self.list_widget.addItem(item)

        if self.templates:
            self.list_widget.setCurrentRow(0)

    def _on_template_selected(self, row):
        if 0 <= row < len(self.templates):
            t = self.templates[row]
            self.selected_template = t
            self.lbl_t_name.setText(t.get("name", "Template"))
            self.lbl_t_desc.setText(t.get("description", "Sin descripción disponible."))

            # Compute specs summary
            bx = t.get("num_bays_x", 0)
            sx = t.get("bay_spacing_x", 0.0)
            by = t.get("num_bays_y", 0)
            sy = t.get("bay_spacing_y", 0.0)
            total_w = bx * sx
            total_l = by * sy
            area = total_w * total_l

            h_clear = t.get("clear_height", t.get("roof_clear_height", 0.0))
            slope = t.get("slope_percent", t.get("roof_slope", 0.0))
            parapet = t.get("parapet_height", t.get("roof_parapet_height", 0.0))

            lines = [
                f"• SISTEMA CONSTRUCTIVO: {t.get('wall_system', '').upper()}",
                f"• Tipo de Muro: {t.get('selected_wall_type', 'Estándar')} ({t.get('walls_per_bay', 1)} muro/bahía)",
                f"• Dimensiones Ejes X: {bx} bahías × {sx:.2f} m = {total_w:.2f} m",
                f"• Dimensiones Ejes Y: {by} bahías × {sy:.2f} m = {total_l:.2f} m",
                f"• Área Total Cubierta: {area:,.2f} m²",
                f"• Altura Libre Alero: {h_clear:.2f} m",
                f"• Pendiente Cubierta: {slope:.2f} %",
                f"• Altura de Pretil: {parapet:.2f} m",
                f"• Estructura Cubierta: {t.get('roof_structural_system', '')}",
                f"• Niveles Definidos: {len(t.get('levels', []))} niveles configurados",
                f"• Fecha de Creación: {t.get('created_at', 'N/A')}",
            ]
            self.txt_specs.setPlainText("\n".join(lines))
            self.btn_apply.setEnabled(True)
        else:
            self.selected_template = None
            self.lbl_t_name.setText("Selecciona un template")
            self.lbl_t_desc.setText("")
            self.txt_specs.clear()
            self.btn_apply.setEnabled(False)

    def _apply_current_template(self):
        if not self.selected_template:
            return

        reply = QMessageBox.question(
            self, "Aplicar Template",
            f"¿Deseas aplicar la configuración del template '{self.selected_template.get('name')}' al proyecto actual?\n\n"
            "Se copiarán el sistema constructivo, dimensiones de bahías, alturas, niveles y perfiles estructurales.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply == QMessageBox.StandardButton.Yes:
            apply_template_to_warehouse(self.selected_template, self.warehouse)
            self.template_applied.emit(self.selected_template)
            self.accept()

    def _import_template_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Importar Template JSON", "", "Archivos de Template (*.template.json *.json)"
        )
        if filepath:
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                tdir = get_templates_dir()
                dest = os.path.join(tdir, os.path.basename(filepath))
                with open(dest, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                self._load_templates()
                QMessageBox.information(self, "Importado", f"Template importado exitosamente desde:\n{filepath}")
            except Exception as e:
                QMessageBox.critical(self, "Error al importar", f"No se pudo importar el archivo:\n{e}")

    def _delete_selected_template(self):
        if not self.selected_template:
            return
        fpath = self.selected_template.get("_filepath")
        if not fpath or not os.path.exists(fpath):
            return
        reply = QMessageBox.question(
            self, "Eliminar Template",
            f"¿Deseas eliminar permanentemente el template '{self.selected_template.get('name')}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                os.remove(fpath)
                self._load_templates()
            except Exception as e:
                QMessageBox.critical(self, "Error al eliminar", f"No se pudo eliminar el archivo:\n{e}")
