# -*- coding: utf-8 -*-
"""
FullConfigWidget: Vista de Pantalla Completa para Configuraciones Generales y Disciplinas.
Ocupa toda la pantalla principal del editor para desplegar con amplitud y claridad:
1. Parámetros de Disciplinas (Dimensiones, Niveles, Muros, Estructura, Pluviales, Terracerías)
2. Paleta de Colores para Cuartos y Firmes Exteriores en Planta
3. Acciones de Importar, Exportar, Restablecer y Guardar
"""

import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QFrame,
    QScrollArea, QDoubleSpinBox, QSpinBox, QComboBox, QLineEdit, QColorDialog, QFileDialog, QMessageBox,
    QSizePolicy, QDialog
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QColor

from src.ui.lucide_icons import get_lucide_icon
from src.ui.theme import CHEVRON_UP_DARK_PATH, CHEVRON_DOWN_DARK_PATH
from src.models.config_manager import (
    DEFAULT_EXTERIOR_COLORS, DEFAULT_INTERIOR_COLORS, DEFAULT_DISCIPLINES_CONFIG,
    ROOM_TYPES_CONFIG_META, ROOM_TYPES_INTERIOR_CONFIG_META,
    load_disciplines_config, save_disciplines_config, export_disciplines_config,
    import_disciplines_config, get_configured_wall_types
)

class CollapsibleSection(QFrame):
    """Tarjeta desplegable (pestaña / acordeón) para apartados dentro de configuración.
    Por defecto se mantiene compacta y puede desplegarse/plegarse con un clic."""
    def __init__(self, title: str, icon_name: str, icon_color: str = "#E65A28", subtitle: str = "", parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.icon_color = icon_color
        self.is_expanded = False

        self.setStyleSheet("""
            CollapsibleSection {
                background-color: #0E1724;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Pestaña interactiva (Header botón)
        self.header_btn = QPushButton()
        self.header_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_btn.setFixedHeight(46)

        h_box = QHBoxLayout(self.header_btn)
        h_box.setContentsMargins(14, 8, 14, 8)
        h_box.setSpacing(10)

        # Icono representativo
        self.lbl_icon = QLabel()
        self.lbl_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lbl_icon.setStyleSheet("border: none; background: transparent;")
        self.lbl_icon.setPixmap(get_lucide_icon(icon_name, icon_color, 18).pixmap(18, 18))
        h_box.addWidget(self.lbl_icon)

        # Textos: Título y Subtítulo
        v_title = QVBoxLayout()
        v_title.setSpacing(1)
        v_title.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(title)
        self.lbl_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lbl_title.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: bold; background: transparent; border: none;")
        v_title.addWidget(self.lbl_title)

        if subtitle:
            self.lbl_sub = QLabel(subtitle)
            self.lbl_sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.lbl_sub.setStyleSheet("color: #89A4C7; font-size: 10px; background: transparent; border: none;")
            v_title.addWidget(self.lbl_sub)

        h_box.addLayout(v_title, stretch=1)

        # Botón para expandir o contraer (extremo derecho)
        self.btn_toggle = QPushButton()
        self.btn_toggle.setFixedSize(28, 28)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setToolTip("Desplegar / Contraer apartado")
        self.btn_toggle.clicked.connect(self.toggle)
        h_box.addWidget(self.btn_toggle)

        layout.addWidget(self.header_btn)

        # Contenedor del contenido del apartado (desplegable)
        self.body_container = QWidget()
        self.body_container.setStyleSheet("background-color: transparent;")
        self.body_layout = QVBoxLayout(self.body_container)
        self.body_layout.setContentsMargins(12, 10, 12, 12)
        self.body_layout.setSpacing(8)

        # POR DEFAULT NINGÚN APARTADO ESTARÁ DESPLEGADO, TODOS ESTARÁN COMPACTOS
        self.body_container.setVisible(False)
        layout.addWidget(self.body_container)

        self._update_header_style()
        self.header_btn.clicked.connect(self.toggle)

    def _update_header_style(self):
        arrow_icon = "chevron-up" if self.is_expanded else "chevron-down"
        arrow_color = "#FFFFFF" if self.is_expanded else "#94A3B8"
        self.btn_toggle.setIcon(get_lucide_icon(arrow_icon, arrow_color, 16))
        self.btn_toggle.setIconSize(QSize(16, 16))

        if self.is_expanded:
            self.btn_toggle.setStyleSheet("""
                QPushButton {
                    background-color: #E65A28;
                    border: 1px solid #E65A28;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #FF6E38;
                }
            """)
            self.header_btn.setStyleSheet("""
                QPushButton {
                    background-color: #142335;
                    border: 1px solid #E65A28;
                    border-top-left-radius: 8px;
                    border-top-right-radius: 8px;
                    border-bottom-left-radius: 0px;
                    border-bottom-right-radius: 0px;
                    outline: none;
                }
                QPushButton:hover {
                    background-color: #1A2E44;
                }
            """)
        else:
            self.btn_toggle.setStyleSheet("""
                QPushButton {
                    background-color: #18283A;
                    border: 1px solid #2B4C72;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #1E334D;
                    border-color: #38BDF8;
                }
            """)
            self.header_btn.setStyleSheet("""
                QPushButton {
                    background-color: #101B27;
                    border: 1px solid #1E2E42;
                    border-radius: 8px;
                    outline: none;
                }
                QPushButton:hover {
                    background-color: #162638;
                    border-color: #38BDF8;
                }
            """)

    def toggle(self):
        self.set_expanded(not self.is_expanded)

    def set_expanded(self, expanded: bool):
        self.is_expanded = expanded
        self.body_container.setVisible(expanded)
        self._update_header_style()

    def add_widget(self, widget: QWidget):
        self.body_layout.addWidget(widget)

    def add_layout(self, layout):
        self.body_layout.addLayout(layout)


class FullConfigWidget(QWidget):
    back_to_model_requested = pyqtSignal()
    exterior_colors_updated = pyqtSignal(dict)
    interior_colors_updated = pyqtSignal(dict)
    disciplines_config_saved = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("fullConfigWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("""
            QWidget#fullConfigWidget {
                background-color: #0B131D;
            }
        """)

        self.disciplines_config = load_disciplines_config()
        self.exterior_colors = dict(self.disciplines_config.get("exteriores", DEFAULT_EXTERIOR_COLORS))
        self.interior_colors = dict(self.disciplines_config.get("interiores", DEFAULT_INTERIOR_COLORS))
        self.color_widgets = {}
        self.interior_color_widgets = {}
        self.collapsible_sections = []

        self._build_ui()
        self.load_values()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(14)

        # -------------------------------------------------------------
        # 1. ENCABEZADO SUPERIOR (TÍTULO + ACCIONES DE IMPORTAR/EXPORTAR/VOLVER)
        # -------------------------------------------------------------
        header_card = QFrame()
        header_card.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #1E334D;
                border-radius: 10px;
                padding: 10px 16px;
            }
        """)
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(12, 8, 12, 8)
        h_layout.setSpacing(14)

        # Icono + Títulos
        icon_title = QLabel()
        icon_title.setPixmap(get_lucide_icon("sliders-horizontal", "#E65A28", 26).pixmap(26, 26))
        h_layout.addWidget(icon_title)

        v_titles = QVBoxLayout()
        v_titles.setSpacing(2)
        lbl_title = QLabel("CONFIGURACIÓN GENERAL DEL PROYECTO Y DISCIPLINAS")
        lbl_title.setStyleSheet("color: #FFFFFF; font-size: 16px; font-weight: bold; letter-spacing: 0.5px;")
        v_titles.addWidget(lbl_title)

        lbl_sub = QLabel("Espesores normativos, holguras de modulación, cotas base y asignación de colores para cuartos exteriores")
        lbl_sub.setStyleSheet("color: #89A4C7; font-size: 11px;")
        v_titles.addWidget(lbl_sub)
        h_layout.addLayout(v_titles, stretch=1)

        # Botones de cabecera: Importar, Exportar, Volver
        btn_import = QPushButton(" Importar...")
        btn_import.setIcon(get_lucide_icon("download", "#CBD5E1", 15))
        btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_import.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 6px;
                padding: 7px 14px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_import.clicked.connect(self._import_config)
        h_layout.addWidget(btn_import)

        btn_export = QPushButton(" Exportar...")
        btn_export.setIcon(get_lucide_icon("upload", "#CBD5E1", 15))
        btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 6px;
                padding: 7px 14px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_export.clicked.connect(self._export_config)
        h_layout.addWidget(btn_export)

        btn_back = QPushButton(" Volver al Modelo")
        btn_back.setIcon(get_lucide_icon("arrow-left", "#FFFFFF", 15))
        btn_back.setIconSize(QSize(15, 15))
        btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_back.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 7px 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
        """)
        btn_back.clicked.connect(self.back_to_model_requested.emit)
        h_layout.addWidget(btn_back)

        main_layout.addWidget(header_card)

        # -------------------------------------------------------------
        # 2. CONTENIDO PRINCIPAL EN DOS COLUMNAS AMPLIAS (SCROLLABLE)
        # -------------------------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                background: #0B131D;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #254467;
                border-radius: 4px;
                min-height: 24px;
            }
            QScrollBar::handle:vertical:hover {
                background: #E65A28;
            }
        """)

        content_widget = QWidget()
        content_layout = QHBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(16)

        # -------------------------------------------------------------
        # COLUMNA 1: DISCIPLINAS Y PARÁMETROS GENERALES
        # -------------------------------------------------------------
        col_disc = QFrame()
        col_disc.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #1E334D;
                border-radius: 10px;
            }
            QLabel {
                background: transparent;
            }
        """)
        col_disc_layout = QVBoxLayout(col_disc)
        col_disc_layout.setContentsMargins(18, 16, 18, 16)
        col_disc_layout.setSpacing(14)

        # Encabezado Columna 1
        h_disc = QHBoxLayout()
        h_disc.setSpacing(8)
        lbl_disc_icon = QLabel()
        lbl_disc_icon.setPixmap(get_lucide_icon("layers", "#E65A28", 20).pixmap(20, 20))
        h_disc.addWidget(lbl_disc_icon)
        lbl_disc_title = QLabel("PARÁMETROS Y NORMAS POR DISCIPLINA")
        lbl_disc_title.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        h_disc.addWidget(lbl_disc_title, stretch=1)

        btn_disc_expand = QPushButton(" Expandir Todo")
        btn_disc_expand.setIcon(get_lucide_icon("chevrons-down", "#CBD5E1", 12))
        btn_disc_expand.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_disc_expand.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_disc_expand.clicked.connect(self._expand_discipline_sections)
        h_disc.addWidget(btn_disc_expand)

        btn_disc_compact = QPushButton(" Compactar Todo")
        btn_disc_compact.setIcon(get_lucide_icon("chevrons-up", "#CBD5E1", 12))
        btn_disc_compact.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_disc_compact.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #E65A28;
            }
        """)
        btn_disc_compact.clicked.connect(self._collapse_discipline_sections)
        h_disc.addWidget(btn_disc_compact)

        col_disc_layout.addLayout(h_disc)

        lbl_disc_desc = QLabel("Haga clic sobre cualquier apartado para desplegar sus parámetros normativos. Por default todos inician compactos:")
        lbl_disc_desc.setStyleSheet("color: #89A4C7; font-size: 11px; font-style: italic; margin-bottom: 4px;")
        lbl_disc_desc.setWordWrap(True)
        col_disc_layout.addWidget(lbl_disc_desc)

        # 1. Ejes
        self.sp_dim_offset = self._create_spin(0.0, 5.0, 0.05, 0.50, " m")
        sec_dim = CollapsibleSection("Ejes", "ruler", "#E65A28", "Holgura estándar de ejes respecto a muros")
        sec_dim.add_widget(self._create_field_card(
            "Ejes",
            "Holgura Estándar de Ejes:",
            "Distancia libre de extensión de los ejes estructurales respecto a los muros exteriores.",
            self.sp_dim_offset
        ))
        col_disc_layout.addWidget(sec_dim)
        self.collapsible_sections.append(sec_dim)

        # 2. Niveles
        self.sp_niv_cero = self._create_spin(-5.0, 5.0, 0.10, 0.00, " m")
        sec_niv = CollapsibleSection("Niveles", "layers", "#E65A28", "Cotas base y Nivel Cero de Proyecto N.P.T.")
        sec_niv.add_widget(self._create_field_card(
            "Niveles",
            "Nivel Cero de Proyecto (N.P.T.):",
            "Cota de nivel de piso terminado de la nave de referencia para desplantes y terracerías.",
            self.sp_niv_cero
        ))
        col_disc_layout.addWidget(sec_niv)
        self.collapsible_sections.append(sec_niv)

        # 3. Nave
        sec_nave = CollapsibleSection("Nave", "warehouse", "#E65A28", "Dimensiones base, claros y altura libre de diseño")
        self.sp_nave_len = self._create_spin(10.0, 500.0, 1.0, 120.00, " m")
        sec_nave.add_widget(self._create_field_card(
            "Dimensiones Base",
            "Largo Predeterminado de Nave:",
            "Longitud exterior longitudinal estándar al trazar o inicializar naves.",
            self.sp_nave_len
        ))
        self.sp_nave_wid = self._create_spin(10.0, 300.0, 1.0, 60.00, " m")
        sec_nave.add_widget(self._create_field_card(
            "Dimensiones Base",
            "Ancho Predeterminado de Nave:",
            "Ancho transversal exterior estándar para marcos principales de nave.",
            self.sp_nave_wid
        ))
        self.sp_nave_height = self._create_spin(4.0, 25.0, 0.25, 10.00, " m")
        sec_nave.add_widget(self._create_field_card(
            "Altura Libre",
            "Altura Libre Mínima (Clear Height):",
            "Altura libre interior mínima bajo cuerdas inferiores de armadura.",
            self.sp_nave_height
        ))
        self.sp_nave_dock_h = self._create_spin(0.50, 2.00, 0.05, 1.20, " m")
        sec_nave.add_widget(self._create_field_card(
            "Plataforma de Carga",
            "Altura de Muelle (Docks):",
            "Diferencial estándar entre piso de nave y patio de maniobras de trailers.",
            self.sp_nave_dock_h
        ))
        col_disc_layout.addWidget(sec_nave)
        self.collapsible_sections.append(sec_nave)

        # 4. Muros
        self.sp_mur_thick = self._create_spin(0.10, 0.60, 0.01, 0.18, ' m (7.0")')
        self.sp_mur_vano_lateral_restriccion = self._create_spin(0.10, 2.00, 0.05, 0.60, ' m')
        self.sp_mur_vano_inter_restriccion = self._create_spin(0.10, 2.00, 0.05, 0.60, ' m')
        sec_mur = CollapsibleSection("Muros", "brick-wall", "#E65A28", "Espesores normativos y restricciones para paneles tilt-up / precast")
        sec_mur.add_widget(self._create_field_card(
            "Muros",
            "Espesor Nominal de Panel:",
            "Espesor estándar para paneles de concreto Tilt-up o piezas prefabricadas Precast.",
            self.sp_mur_thick
        ))
        sec_mur.add_widget(self._create_field_card(
            "Muros",
            "Restricción Lateral de Vanos (Tilt-up / Precast):",
            "Dimensión horizontal mínima permisible separada del paño lateral del muro para colocar vanos (default: 0.60 m).",
            self.sp_mur_vano_lateral_restriccion
        ))
        sec_mur.add_widget(self._create_field_card(
            "Muros",
            "Separación Mínima Entre Vanos (Tilt-up / Precast):",
            "Distancia horizontal mínima permisible entre paños contiguos de dos vanos en un mismo muro (default: 0.60 m).",
            self.sp_mur_vano_inter_restriccion
        ))
        sec_mur.add_widget(self._create_wall_types_manager_card())
        col_disc_layout.addWidget(sec_mur)
        self.collapsible_sections.append(sec_mur)

        # 5. Firmes
        sec_firmes = CollapsibleSection("Firmes", "layout-grid", "#E65A28", "Espesores de piso industrial, resistencia y juntas de control")
        floor_types_list = [
            'Floor: HMO_CONCRETE PAVEMENT_6"',
            'Floor: HMO_CONCRETE PAVEMENT_7"',
            'Floor: HMO_CONCRETE PAVEMENT_8"',
            'Floor: HMO_CONCRETE_HEAVY TRAFFIC_8"',
            'Floor: HMO_FIN_EPOXY COLOR/MODEL',
            'Floor: HMO_STEEL DECK_6"',
            'Foundation Slab: HMO_FOUNDATION SLAB_6"',
        ]
        self.cb_firme_nave_type = self._create_combo(floor_types_list, 'Floor: HMO_CONCRETE PAVEMENT_6"')
        sec_firmes.add_widget(self._create_field_card(
            "Firme Principal Nave",
            "Tipo de Firme Predeterminado de la Nave:",
            "Familia y tipo de Revit Floor que siempre tendrá asignada la losa principal de la nave.",
            self.cb_firme_nave_type
        ))
        self.sp_firme_thick = self._create_spin(0.10, 0.50, 0.01, 0.15, ' m (6")')
        sec_firmes.add_widget(self._create_field_card(
            "Firme Interior",
            "Espesor Estándar de Firme Interior:",
            "Espesor de losa de piso industrial para área operativa de nave y bodegas.",
            self.sp_firme_thick
        ))
        self.cb_firme_fc = self._create_combo(
            ["f'c = 250 kg/cm²", "f'c = 280 kg/cm²", "f'c = 300 kg/cm²", "f'c = 350 kg/cm²"],
            "f'c = 250 kg/cm²"
        )
        sec_firmes.add_widget(self._create_field_card(
            "Concreto",
            "Resistencia del Concreto (f'c):",
            "Resistencia nominal a compresión especificada para firmes industriales interiores.",
            self.cb_firme_fc
        ))
        self.sp_firme_joint = self._create_spin(2.00, 10.00, 0.25, 4.00, " m")
        sec_firmes.add_widget(self._create_field_card(
            "Juntas de Control",
            "Espaciamiento de Juntas de Control:",
            "Distancia estándar de corte o modulación entre juntas para control de agrietamiento.",
            self.sp_firme_joint
        ))
        self.sp_firme_ext_thick = self._create_spin(0.10, 0.50, 0.01, 0.18, ' m (7")')
        sec_firmes.add_widget(self._create_field_card(
            "Patios y Exteriores",
            "Espesor Firme Exterior / Patios:",
            "Espesor estándar de concreto para patios de maniobras y vialidades pesadas.",
            self.sp_firme_ext_thick
        ))
        col_disc_layout.addWidget(sec_firmes)
        self.collapsible_sections.append(sec_firmes)

        # 6. Cubierta — Anchos Efectivos de Lámina
        card_roof = QFrame()
        card_roof.setStyleSheet("""
            QFrame {
                background-color: #0E1724;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        lay_roof = QVBoxLayout(card_roof)
        lay_roof.setContentsMargins(12, 10, 12, 10)
        lay_roof.setSpacing(8)

        lbl_sec_roof = QLabel("CUBIERTA")
        lbl_sec_roof.setStyleSheet("color: #E65A28; font-size: 10px; font-weight: bold; letter-spacing: 0.5px;")
        lay_roof.addWidget(lbl_sec_roof)

        lbl_main_roof = QLabel("Anchos Efectivos de Lámina por Perfil:")
        lbl_main_roof.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: 600;")
        lay_roof.addWidget(lbl_main_roof)

        lbl_desc_roof = QLabel("Separación de nervaduras y traslape útil para cada perfil de cubierta del catálogo:")
        lbl_desc_roof.setStyleSheet("color: #89A4C7; font-size: 10px; margin-bottom: 2px;")
        lbl_desc_roof.setWordWrap(True)
        lay_roof.addWidget(lbl_desc_roof)

        grid_roof = QGridLayout()
        grid_roof.setHorizontalSpacing(10)
        grid_roof.setVerticalSpacing(8)
        grid_roof.setContentsMargins(2, 4, 2, 2)

        # 1. HMO_KR-18 -> 18"
        lbl_kr18 = QLabel("Basic Roof: HMO_KR-18")
        lbl_kr18.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        self.sp_roof_kr18 = self._create_spin(6.0, 60.0, 0.5, 18.0, ' "')
        grid_roof.addWidget(lbl_kr18, 0, 0)
        grid_roof.addWidget(self.sp_roof_kr18, 0, 1)

        # 2. HMO_GALVALOK II -> 24"
        lbl_galvalok = QLabel("Basic Roof: HMO_GALVALOK II")
        lbl_galvalok.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        self.sp_roof_galvalok = self._create_spin(6.0, 60.0, 0.5, 24.0, ' "')
        grid_roof.addWidget(lbl_galvalok, 1, 0)
        grid_roof.addWidget(self.sp_roof_galvalok, 1, 1)

        # 3. HMO_TR-101 -> 100.8cm
        lbl_tr101 = QLabel("Basic Roof: HMO_TR-101")
        lbl_tr101.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        self.sp_roof_tr101 = self._create_spin(20.0, 300.0, 0.1, 100.8, ' cm')
        grid_roof.addWidget(lbl_tr101, 2, 0)
        grid_roof.addWidget(self.sp_roof_tr101, 2, 1)

        # 4. HMO_RD 91.5 + POLIISO + TPO R15 -> 91.5cm
        lbl_rd915 = QLabel("Basic Roof: HMO_RD 91.5 + POLIISO + TPO R15")
        lbl_rd915.setStyleSheet("color: #E2E8F0; font-size: 11px; font-weight: 600;")
        self.sp_roof_rd915 = self._create_spin(20.0, 300.0, 0.1, 91.5, ' cm')
        grid_roof.addWidget(lbl_rd915, 3, 0)
        grid_roof.addWidget(self.sp_roof_rd915, 3, 1)

        lay_roof.addLayout(grid_roof)
        sec_roof = CollapsibleSection("Cubierta", "home", "#E65A28", "Anchos efectivos de lámina y restricción de paso de gato")
        sec_roof.add_widget(card_roof)
        self.sp_roof_catwalk_sep = self._create_spin(0.10, 10.00, 0.05, 1.20, " m")
        sec_roof.add_widget(self._create_field_card(
            "Paso de Gato",
            "Restricción / Separación de Paso de Gato:",
            "Separación normativa desde el paño exterior de cubierta / canalón hacia el paso de gato (1.20 m por defecto).",
            self.sp_roof_catwalk_sep
        ))
        self.sp_roof_catwalk_max_area = self._create_spin(1000.0, 200000.0, 500.0, 25000.0, " m²")
        sec_roof.add_widget(self._create_field_card(
            "Paso de Gato Central",
            "Área Límite para Paso de Gato Central:",
            "Si la nave supera esta superficie (25,000 m² por defecto), se agrega una línea de paso de gato vertical cerca del centro sin chocar con skylights.",
            self.sp_roof_catwalk_max_area
        ))
        col_disc_layout.addWidget(sec_roof)
        self.collapsible_sections.append(sec_roof)

        # 7. Cimentación
        sec_cim = CollapsibleSection("Cimentación", "foundation", "#E65A28", "Desplante, capacidad de carga y dimensiones de zapata")
        self.sp_cim_df = self._create_spin(-5.00, -0.50, 0.10, -1.50, " m")
        sec_cim.add_widget(self._create_field_card(
            "Desplante",
            "Profundidad de Desplante (D.f.):",
            "Cota de nivel de desplante de cimentación respecto al N.P.T. de referencia.",
            self.sp_cim_df
        ))
        self.sp_cim_qadm = self._create_spin(5.00, 60.00, 1.00, 20.00, " t/m²")
        sec_cim.add_widget(self._create_field_card(
            "Capacidad de Suelo",
            "Capacidad Admisible del Suelo (q_adm):",
            "Presión admisible neta del terreno para predimensionamiento de cimentaciones.",
            self.sp_cim_qadm
        ))
        self.sp_cim_peralte = self._create_spin(0.20, 1.50, 0.05, 0.40, " m")
        sec_cim.add_widget(self._create_field_card(
            "Zapatas Aisladas",
            "Peralte Típico de Zapata:",
            "Espesor o peralte estructural estándar de zapatas aisladas bajo columnas.",
            self.sp_cim_peralte
        ))
        self.sp_cim_ancho_corrida = self._create_spin(0.40, 2.50, 0.05, 0.80, " m")
        sec_cim.add_widget(self._create_field_card(
            "Cimentación de Muros",
            "Ancho Zapata Corrida de Muros:",
            "Ancho de la zapata corrida de concreto bajo paneles perimetrales de la nave.",
            self.sp_cim_ancho_corrida
        ))
        col_disc_layout.addWidget(sec_cim)
        self.collapsible_sections.append(sec_cim)

        col_disc_layout.addStretch()
        content_layout.addWidget(col_disc, stretch=1)

        # -------------------------------------------------------------
        # COLUMNA 2: ESTRUCTURA, PALETAS, DIBUJO Y AUTO
        # -------------------------------------------------------------
        col_ext = QFrame()
        col_ext.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #1E334D;
                border-radius: 10px;
            }
            QLabel {
                background: transparent;
            }
        """)
        col_ext_layout = QVBoxLayout(col_ext)
        col_ext_layout.setContentsMargins(18, 16, 18, 16)
        col_ext_layout.setSpacing(14)

        # Encabezado Columna 2
        h_ext = QHBoxLayout()
        h_ext.setSpacing(8)
        lbl_ext_icon = QLabel()
        lbl_ext_icon.setPixmap(get_lucide_icon("sliders-horizontal", "#E65A28", 20).pixmap(20, 20))
        h_ext.addWidget(lbl_ext_icon)
        lbl_ext_title = QLabel("ESTRUCTURA, PALETAS Y ENTORNO")
        lbl_ext_title.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: bold; letter-spacing: 0.5px;")
        h_ext.addWidget(lbl_ext_title, stretch=1)

        btn_col_expand = QPushButton(" Expandir Todo")
        btn_col_expand.setIcon(get_lucide_icon("chevrons-down", "#CBD5E1", 12))
        btn_col_expand.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_col_expand.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #38BDF8;
            }
        """)
        btn_col_expand.clicked.connect(self._expand_color_sections)
        h_ext.addWidget(btn_col_expand)

        btn_col_compact = QPushButton(" Compactar Todo")
        btn_col_compact.setIcon(get_lucide_icon("chevrons-up", "#CBD5E1", 12))
        btn_col_compact.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_col_compact.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #CBD5E1;
                border: 1px solid #2B4C72;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E334D;
                color: #FFFFFF;
                border-color: #E65A28;
            }
        """)
        btn_col_compact.clicked.connect(self._collapse_color_sections)
        h_ext.addWidget(btn_col_compact)

        col_ext_layout.addLayout(h_ext)

        lbl_ext_desc = QLabel("Parámetros de estructura, paletas cromáticas 2D, dibujo y automatización:")
        lbl_ext_desc.setStyleSheet("color: #89A4C7; font-size: 11px; font-style: italic; margin-bottom: 4px;")
        lbl_ext_desc.setWordWrap(True)
        col_ext_layout.addWidget(lbl_ext_desc)

        # 8. Estructura (Separación joist/polín, Peralte, Tacón, Vigueta y Polín perimetral)
        sec_est = CollapsibleSection(
            "Estructura", "construction", "#E65A28",
            "Columnas intermedias perimetrales (Lámina/Panel), separación, peralte, tacón, vigueta joist y viga perimetral"
        )

        self.sp_est_max_col_span = self._create_spin(1.50, 30.00, 0.50, 6.00, " m")
        sec_est.add_widget(self._create_field_card(
            "Longitud Máxima Permisible (Columna Intermedia Perimetral)",
            "Longitud Máx. Permisible entre Ejes:",
            "En sistema Lámina / Panel: distancia máxima permisible del claro entre ejes antes de dividir el claro e insertar una o más columnas secundarias intermedias perimetrales.",
            self.sp_est_max_col_span
        ))

        self.sp_est_joist_spacing = self._create_spin(0.50, 4.00, 0.05, 1.20, " m")
        sec_est.add_widget(self._create_field_card(
            "Separación Joist / Polín",
            "Separación Joist / Polín:",
            "Separación de modulación entre viguetas de alma abierta (joists) o polines C secundarios.",
            self.sp_est_joist_spacing
        ))

        self.sp_est_sec_depth = self._create_spin(0.10, 1.50, 0.05, 0.50, " m")
        sec_est.add_widget(self._create_field_card(
            "Peralte Joist / Polín",
            "Peralte Joist / Polín:",
            "Peralte o altura estructural total de las viguetas joist secundarias o perfiles polín C.",
            self.sp_est_sec_depth
        ))

        self.sp_est_joist_heel = self._create_spin(0.05, 0.30, 0.01, 0.10, " m")
        sec_est.add_widget(self._create_field_card(
            "Tacón / Apoyo Joist",
            "Tacón / Apoyo Joist:",
            "Altura de tacón o ángulo de asiento en cuerdas superiores para apoyo en armadura principal.",
            self.sp_est_joist_heel
        ))

        sec_items = ["HMO_JOIST: JOIST_H=0.50m", "HMO_JOIST: JOIST_H=0.60m", "HMO_JOIST: JOIST_H=0.80m", "HMO_JOIST: JOIST_H=0.40m"]
        try:
            from src.models.catalog_manager import CatalogManager
            cm = CatalogManager()
            j_items = cm.get_list("JoistTypes")
            if j_items:
                sec_items = j_items
        except Exception:
            pass
        self.cb_est_sec_beam = self._create_combo(sec_items, "HMO_JOIST: JOIST_H=0.50m")
        sec_est.add_widget(self._create_field_card(
            "Vigueta (Joist)",
            "Vigueta (Joist):",
            "Perfil estándar de vigueta joist de alma abierta para soporte de cubierta.",
            self.cb_est_sec_beam
        ))

        perim_items = ["HMO_POLIN C: POLIN C_H=0.15m", "HMO_POLIN C: POLIN C_H=0.20m", "HMO_POLIN C: POLIN C_H=0.25m"]
        try:
            from src.models.catalog_manager import CatalogManager
            cm = CatalogManager()
            c_items = cm.get_list("PerimetralFramingTypes")
            if c_items:
                perim_items = c_items
        except Exception:
            pass
        self.cb_est_perim_beam = self._create_combo(perim_items, "HMO_POLIN C: POLIN C_H=0.15m")
        sec_est.add_widget(self._create_field_card(
            "Viga / Polín Perimetral",
            "Viga / Polín Perimetral:",
            "Perfil perimetral de borde de cubierta montado en coronamiento de muros perimetrales.",
            self.cb_est_perim_beam
        ))
        col_ext_layout.addWidget(sec_est)
        self.collapsible_sections.append(sec_est)

        # 9. Puertas & Vanos
        sec_puertas = CollapsibleSection(
            "Puertas & Vanos", "door-closed", "#E65A28",
            "Dimensiones nominales, antepechos y estándares para puertas, andenes y vanos"
        )
        self.sp_puerta_emergencia_w = self._create_spin(0.60, 3.00, 0.05, 1.20, " m")
        self.sp_puerta_emergencia_h = self._create_spin(1.50, 4.00, 0.05, 2.20, " m")
        sec_puertas.add_widget(self._create_field_card(
            "Puerta de Emergencia",
            "Ancho Puerta de Emergencia:",
            "Ancho libre predeterminado al sembrar puertas de emergencia metálicas.",
            self.sp_puerta_emergencia_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Puerta de Emergencia",
            "Alto Puerta de Emergencia:",
            "Altura libre predeterminada al sembrar puertas de emergencia metálicas.",
            self.sp_puerta_emergencia_h
        ))

        self.sp_cortina_dock_w = self._create_spin(1.50, 5.00, 0.05, 2.80, ' m (9\')')
        self.sp_cortina_dock_h = self._create_spin(2.00, 6.00, 0.05, 3.20, ' m (10\')')
        sec_puertas.add_widget(self._create_field_card(
            "Cortina Seccional (Dock)",
            "Ancho Cortina Seccional:",
            "Ancho estándar de vano para andenes de carga / cortina seccional.",
            self.sp_cortina_dock_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Cortina Seccional (Dock)",
            "Alto Cortina Seccional:",
            "Altura estándar de vano para andenes de carga / cortina seccional.",
            self.sp_cortina_dock_h
        ))

        self.sp_cortina_rapida_w = self._create_spin(2.00, 8.00, 0.10, 4.80, " m")
        self.sp_cortina_rapida_h = self._create_spin(2.00, 8.00, 0.10, 4.80, " m")
        sec_puertas.add_widget(self._create_field_card(
            "Cortina Rápida / Rampa",
            "Ancho Cortina Rápida:",
            "Ancho estándar para cortinas rápidas enrollables de acceso vehicular.",
            self.sp_cortina_rapida_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Cortina Rápida / Rampa",
            "Alto Cortina Rápida:",
            "Altura estándar para cortinas rápidas enrollables de acceso vehicular.",
            self.sp_cortina_rapida_h
        ))

        self.sp_knockout_w = self._create_spin(1.50, 5.00, 0.05, 2.80, " m")
        self.sp_knockout_h = self._create_spin(2.00, 6.00, 0.05, 3.20, " m")
        sec_puertas.add_widget(self._create_field_card(
            "Panel Knock-Out (KO)",
            "Ancho Panel Knock-Out:",
            "Ancho previsto para vanos futuros desmontables (knock-outs) en muros.",
            self.sp_knockout_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Panel Knock-Out (KO)",
            "Alto Panel Knock-Out:",
            "Altura prevista para vanos futuros desmontables (knock-outs) en muros.",
            self.sp_knockout_h
        ))

        self.sp_dock_leveler_w = self._create_spin(1.00, 3.00, 0.05, 1.83, ' m (6\')')
        self.sp_dock_leveler_l = self._create_spin(1.50, 4.00, 0.05, 2.44, ' m (8\')')
        sec_puertas.add_widget(self._create_field_card(
            "Dock Leveler",
            "Ancho Rampa Niveladora:",
            "Ancho estándar en firme para fosas de niveladores de andén (dock levelers).",
            self.sp_dock_leveler_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Dock Leveler",
            "Largo Rampa Niveladora:",
            "Longitud estándar en firme para fosas de niveladores de andén (dock levelers).",
            self.sp_dock_leveler_l
        ))

        self.sp_ventana_w = self._create_spin(0.50, 5.00, 0.05, 1.50, " m")
        self.sp_ventana_h = self._create_spin(0.50, 3.00, 0.05, 1.20, " m")
        self.sp_ventana_antepecho = self._create_spin(0.00, 15.00, 0.10, 4.50, " m")
        sec_puertas.add_widget(self._create_field_card(
            "Ventanas",
            "Ancho Predeterminado de Ventana:",
            "Ancho de vano estándar al sembrar ventanas en muros de fachada.",
            self.sp_ventana_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Ventanas",
            "Alto Predeterminado de Ventana:",
            "Altura de vano estándar al sembrar ventanas en muros de fachada.",
            self.sp_ventana_h
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Ventanas",
            "Antepecho Predeterminado de Ventana:",
            "Cota de desplante o antepecho sobre N.P.T. al sembrar ventanas.",
            self.sp_ventana_antepecho
        ))

        self.sp_extractor_w = self._create_spin(0.50, 3.00, 0.05, 1.20, " m")
        self.sp_extractor_h = self._create_spin(0.50, 3.00, 0.05, 1.20, " m")
        self.sp_extractor_desplante = self._create_spin(1.00, 15.00, 0.10, 5.50, " m")
        sec_puertas.add_widget(self._create_field_card(
            "Extractores",
            "Ancho Extractor de Muro:",
            "Ancho de vano para extractores axiales de pared.",
            self.sp_extractor_w
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Extractores",
            "Alto Extractor de Muro:",
            "Altura de vano para extractores axiales de pared.",
            self.sp_extractor_h
        ))
        sec_puertas.add_widget(self._create_field_card(
            "Extractores",
            "Altura de Desplante de Extractor:",
            "Cota de nivel sobre N.P.T. para alojar extractores de muro.",
            self.sp_extractor_desplante
        ))
        col_ext_layout.addWidget(sec_puertas)
        self.collapsible_sections.append(sec_puertas)

        # 10. Pluviales
        self.sp_plu_calibre = QSpinBox()
        self.sp_plu_calibre.setRange(16, 28)
        self.sp_plu_calibre.setValue(22)
        self.sp_plu_calibre.setPrefix("Cal. ")
        self._style_spin(self.sp_plu_calibre)
        sec_plu = CollapsibleSection("Pluviales", "droplets", "#E65A28", "Calibre de lámina de canalón perimetral")
        sec_plu.add_widget(self._create_field_card(
            "Pluviales",
            "Calibre de Lámina Canalón:",
            "Calibre de chapa galvanizada / pintro para canalones de desagüe perimetral.",
            self.sp_plu_calibre
        ))
        col_ext_layout.addWidget(sec_plu)
        self.collapsible_sections.append(sec_plu)

        # 10. Terracerías
        self.sp_ter_min_thick = self._create_spin(0.01, 1.00, 0.01, 0.05, " m")
        sec_ter = CollapsibleSection("Terracerías", "shovel", "#E65A28", "Espesor mínimo de capa compactada")
        sec_ter.add_widget(self._create_field_card(
            "Terracerías",
            "Espesor Mínimo de Capa:",
            "Espesor de capa compactada para mejoramiento de suelo y soporte del firme.",
            self.sp_ter_min_thick
        ))
        col_ext_layout.addWidget(sec_ter)
        self.collapsible_sections.append(sec_ter)

        # 11. Interiores
        sec_int = CollapsibleSection(
            "Interiores", "door-open", "#E65A28",
            "Personalice el color asignado a oficinas, baños, mezzanine, etc."
        )
        for item in ROOM_TYPES_INTERIOR_CONFIG_META:
            tid = item["type_id"]
            name = item["name"]
            desc = item["desc"]
            icon_name = item["icon"]
            cur_col = self.interior_colors.get(tid, item["default_color"])

            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background-color: #0E1724;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                }
                QFrame:hover {
                    border: 1px solid #0284C7;
                    background-color: #132030;
                }
            """)
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(12)

            icon_lbl = QLabel()
            icon_lbl.setPixmap(get_lucide_icon(icon_name, cur_col, 22).pixmap(22, 22))
            card_layout.addWidget(icon_lbl)

            text_layout = QVBoxLayout()
            text_layout.setSpacing(2)
            name_lbl = QLabel(name)
            name_lbl.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: bold;")
            text_layout.addWidget(name_lbl)
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet("color: #89A4C7; font-size: 10px;")
            text_layout.addWidget(desc_lbl)
            card_layout.addLayout(text_layout, stretch=1)

            swatch_box = QFrame()
            swatch_box.setFixedSize(32, 26)
            swatch_box.setStyleSheet(f"background-color: {cur_col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            card_layout.addWidget(swatch_box)

            btn_col = QPushButton()
            btn_col.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_col.setFixedSize(96, 28)
            btn_col.setToolTip(f"Haga clic para cambiar el color de {name}")
            self._update_color_btn_style(btn_col, cur_col)
            btn_col.clicked.connect(lambda checked=False, t=tid, b=btn_col, s=swatch_box, l=icon_lbl, n=name, ic=icon_name: self._pick_interior_color(t, b, s, l, n, ic))
            card_layout.addWidget(btn_col)

            self.interior_color_widgets[tid] = {
                "btn": btn_col,
                "swatch": swatch_box,
                "icon_lbl": icon_lbl,
                "icon_name": icon_name,
                "name": name
            }
            sec_int.add_widget(card)

        col_ext_layout.addWidget(sec_int)
        self.collapsible_sections.append(sec_int)

        # 12. Exteriores
        sec_ext = CollapsibleSection(
            "Exteriores", "building-2", "#E65A28",
            "Personalice el color asignado a cada tipo de cuarto exterior"
        )
        for item in ROOM_TYPES_CONFIG_META:
            tid = item["type_id"]
            name = item["name"]
            desc = item["desc"]
            icon_name = item["icon"]
            cur_col = self.exterior_colors.get(tid, item["default_color"])

            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background-color: #0E1724;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                }
                QFrame:hover {
                    border: 1px solid #38BDF8;
                    background-color: #132030;
                }
            """)
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            card_layout.setSpacing(12)

            icon_lbl = QLabel()
            icon_lbl.setPixmap(get_lucide_icon(icon_name, cur_col, 22).pixmap(22, 22))
            card_layout.addWidget(icon_lbl)

            text_layout = QVBoxLayout()
            text_layout.setSpacing(2)
            name_lbl = QLabel(name)
            name_lbl.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: bold;")
            text_layout.addWidget(name_lbl)
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet("color: #89A4C7; font-size: 10px;")
            text_layout.addWidget(desc_lbl)
            card_layout.addLayout(text_layout, stretch=1)

            swatch_box = QFrame()
            swatch_box.setFixedSize(32, 26)
            swatch_box.setStyleSheet(f"background-color: {cur_col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            card_layout.addWidget(swatch_box)

            btn_col = QPushButton()
            btn_col.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_col.setFixedSize(96, 28)
            btn_col.setToolTip(f"Haga clic para cambiar el color de {name}")
            self._update_color_btn_style(btn_col, cur_col)
            btn_col.clicked.connect(lambda checked=False, t=tid, b=btn_col, s=swatch_box, l=icon_lbl, n=name, ic=icon_name: self._pick_color(t, b, s, l, n, ic))
            card_layout.addWidget(btn_col)

            self.color_widgets[tid] = {
                "btn": btn_col,
                "swatch": swatch_box,
                "icon_lbl": icon_lbl,
                "icon_name": icon_name,
                "name": name
            }
            sec_ext.add_widget(card)

        col_ext_layout.addWidget(sec_ext)
        self.collapsible_sections.append(sec_ext)

        # 13. Accesos
        sec_accesos = CollapsibleSection(
            "Accesos", "building", "#E65A28",
            "Modelos 3D de portales corporativos, marquesinas voladas, cancelería y rótulos"
        )
        self.cb_acc_fam = self._create_combo([
            "Acceso Corporativo Esquina - Tenant Portal Modern",
            "Acceso Corporativo Frontal - Tenant Portal Lineal",
            "Acceso Minimalista - Marquesina Volada de Cristal",
            "Acceso Doble Altura - Pórtico Monumental con Celosía",
            "Acceso Andén Peatonal - Marquesina Ligera Estructural"
        ], "Acceso Corporativo Esquina - Tenant Portal Modern")
        sec_accesos.add_widget(self._create_field_card(
            "Familia de Acceso",
            "Modelo Predeterminado:",
            "Familia o prototipo arquitectónico predeterminado para el acceso corporativo.",
            self.cb_acc_fam
        ))

        self.cb_acc_loc = self._create_combo([
            "Esquina Suroeste (SO) [Recomendado]",
            "Esquina Sureste (SE)",
            "Esquina Noroeste (NO)",
            "Esquina Noreste (NE)"
        ], "Esquina Suroeste (SO) [Recomendado]")
        sec_accesos.add_widget(self._create_field_card(
            "Emplazamiento",
            "Esquina Predeterminada:",
            "Ubicación preferida para implantar el portal arquitectónico corporativo.",
            self.cb_acc_loc
        ))

        self.sp_acc_w = self._create_spin(4.00, 30.00, 0.50, 12.00, " m")
        sec_accesos.add_widget(self._create_field_card(
            "Dimensiones del Pórtico",
            "Ancho Fachada Principal X:",
            "Dimensión frontal del portal sobre el paramento de fachada principal.",
            self.sp_acc_w
        ))

        self.sp_acc_d = self._create_spin(3.00, 25.00, 0.50, 8.00, " m")
        sec_accesos.add_widget(self._create_field_card(
            "Dimensiones del Pórtico",
            "Retorno Fachada Lateral Y:",
            "Desarrollo longitudinal del portal envolvente sobre la fachada lateral en esquina.",
            self.sp_acc_d
        ))

        self.sp_acc_h = self._create_spin(5.00, 25.00, 0.50, 11.50, " m")
        sec_accesos.add_widget(self._create_field_card(
            "Dimensiones del Pórtico",
            "Altura Total de Pórtico:",
            "Cota vertical máxima hasta el pretil o copete del portal arquitectónico.",
            self.sp_acc_h
        ))

        self.sp_acc_canopy_proj = self._create_spin(0.60, 4.00, 0.10, 1.80, " m")
        sec_accesos.add_widget(self._create_field_card(
            "Marquesina Volada",
            "Vuelo en Voladizo Marquesina:",
            "Proyección horizontal de volado de la marquesina hacia el exterior.",
            self.sp_acc_canopy_proj
        ))

        self.sp_acc_canopy_h = self._create_spin(2.40, 6.00, 0.10, 3.50, " m")
        sec_accesos.add_widget(self._create_field_card(
            "Marquesina Volada",
            "Altura Libre a Marquesina:",
            "Distancia vertical libre desde N.P.T. hasta el plafón de la marquesina.",
            self.sp_acc_canopy_h
        ))

        self.txt_acc_sign = self._create_line_edit("TENANT")
        sec_accesos.add_widget(self._create_field_card(
            "Rótulo Corporativo 3D",
            "Texto Rótulo Iluminado:",
            "Leyenda volumétrica 3D para la faja iluminada del portal del tenant.",
            self.txt_acc_sign
        ))

        self.cb_acc_col_portal = self._create_combo([
            "Azul Corporativo / Cobalto (#1E3A5F)",
            "Gris Grafito Oscuro (#262626)",
            "Blanco Puro (#F8FAFC)",
            "Acero Corten / Terracota (#9A3412)"
        ], "Azul Corporativo / Cobalto (#1E3A5F)")
        sec_accesos.add_widget(self._create_field_card(
            "Acabados Arquitectónicos",
            "Color Marco Pórtico:",
            "Acabado o color del marco arquitectónico y panel exterior del portal.",
            self.cb_acc_col_portal
        ))

        self.cb_acc_col_canopy = self._create_combo([
            "Antracita Compuesto (#1E293B)",
            "Negro Mate (#171717)",
            "Plata Metálico (#94A3B8)"
        ], "Antracita Compuesto (#1E293B)")
        sec_accesos.add_widget(self._create_field_card(
            "Acabados Arquitectónicos",
            "Color Faldón Marquesina:",
            "Color de la fascia perimetral de panel compuesto de la marquesina.",
            self.cb_acc_col_canopy
        ))

        self.cb_acc_lighting = self._create_combo([
            "Activada (LED indirecta en faja y plafón)",
            "Desactivada"
        ], "Activada (LED indirecta en faja y plafón)")
        sec_accesos.add_widget(self._create_field_card(
            "Iluminación LED",
            "Iluminación Indirecta:",
            "Habilita iluminación lineal oculta en plafón y faja perimetral del portal.",
            self.cb_acc_lighting
        ))

        self.cb_acc_logo = self._create_combo([
            "Visible en pilar de acceso",
            "Oculto"
        ], "Visible en pilar de acceso")
        sec_accesos.add_widget(self._create_field_card(
            "Identidad y Logotipo",
            "Logotipo Arquitectónico 'AV':",
            "Muestra el isotipo corporativo en bajorrelieve sobre el fuste del pilar.",
            self.cb_acc_logo
        ))

        col_ext_layout.addWidget(sec_accesos)
        self.collapsible_sections.append(sec_accesos)

        # 14. Dibujo
        sec_dib = CollapsibleSection("Dibujo", "pen-tool", "#E65A28", "Escalas, burbujas de ejes, estilos de acotación y plumas")
        self.cb_dib_scale = self._create_combo(["1:50", "1:100", "1:150", "1:200", "1:250", "1:500"], "1:150")
        sec_dib.add_widget(self._create_field_card(
            "Escala Gráfica",
            "Escala Predeterminada de Vistas:",
            "Escala nominal para visualización e impresión de plantas 2D, cortes y elevaciones.",
            self.cb_dib_scale
        ))
        self.sp_dib_bubble = self._create_spin(0.30, 2.50, 0.05, 0.80, " m")
        sec_dib.add_widget(self._create_field_card(
            "Burbujas de Ejes",
            "Diámetro de Burbuja de Ejes:",
            "Diámetro exterior estándar del símbolo de llamada de ejes estructurales en planta.",
            self.sp_dib_bubble
        ))
        self.cb_dib_dim_style = self._create_combo(
            ["Dual (Métrico + Imperial)", "Solo Métrico (m)", "Solo Imperial (ft-in)"],
            "Dual (Métrico + Imperial)"
        )
        sec_dib.add_widget(self._create_field_card(
            "Acotación",
            "Estilo de Acotación:",
            "Formato de cotas para cotas acumuladas y cotas entre ejes en los viewports 2D.",
            self.cb_dib_dim_style
        ))
        self.sp_dib_line_wt = self._create_spin(0.10, 1.20, 0.05, 0.35, " mm")
        sec_dib.add_widget(self._create_field_card(
            "Grosor de Línea",
            "Grosor de Línea Principal:",
            "Espesor de trazo para contornos de muros, firmes y elementos estructurales.",
            self.sp_dib_line_wt
        ))
        col_ext_layout.addWidget(sec_dib)
        self.collapsible_sections.append(sec_dib)

        # 14. Auto
        sec_auto = CollapsibleSection("Auto", "sparkles", "#E65A28", "Snapping, modulación asistida y regeneración automática")
        self.sp_auto_snap = self._create_spin(0.01, 1.00, 0.01, 0.10, " m")
        sec_auto.add_widget(self._create_field_card(
            "Snapping",
            "Tolerancia de Snapping en Dibujo:",
            "Radio de atracción magnética para puntos de eje, esquinas e intersecciones en planta.",
            self.sp_auto_snap
        ))
        self.cb_auto_ejes = self._create_combo(["Activo (Automático)", "Manual"], "Activo (Automático)")
        sec_auto.add_widget(self._create_field_card(
            "Ejes Asistidos",
            "Generación de Ejes al Trazar Nave:",
            "Creación y renombramiento automático de ejes A, B, C... y 1, 2, 3... al trazar nave.",
            self.cb_auto_ejes
        ))
        self.cb_auto_regen = self._create_combo(["Activa", "Bajo demanda"], "Activa")
        sec_auto.add_widget(self._create_field_card(
            "Regeneración",
            "Regeneración Automática de Modelo:",
            "Actualización instantánea de vistas 2D y 3D ante cambios de parámetros de catálogo.",
            self.cb_auto_regen
        ))
        col_ext_layout.addWidget(sec_auto)
        self.collapsible_sections.append(sec_auto)

        col_ext_layout.addStretch()
        content_layout.addWidget(col_ext, stretch=1)

        scroll.setWidget(content_widget)
        main_layout.addWidget(scroll, stretch=1)

        # -------------------------------------------------------------
        # 3. BARRA INFERIOR DE ACCIONES (DEFAULT, GUARDAR, GUARDAR Y VOLVER)
        # -------------------------------------------------------------
        footer_card = QFrame()
        footer_card.setStyleSheet("""
            QFrame {
                background-color: #121E2C;
                border: 1px solid #1E334D;
                border-radius: 10px;
                padding: 8px 16px;
            }
        """)
        f_layout = QHBoxLayout(footer_card)
        f_layout.setContentsMargins(14, 10, 14, 10)
        f_layout.setSpacing(12)

        # Estado informativo de guardado / importación
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
        f_layout.addWidget(self.lbl_status, stretch=1)

        btn_default = QPushButton(" Restablecer por Defecto")
        btn_default.setIcon(get_lucide_icon("rotate-ccw", "#94A3B8", 15))
        btn_default.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_default.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #94A3B8;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #F87171;
                border-color: #EF4444;
            }
        """)
        btn_default.clicked.connect(self._reset_defaults)
        f_layout.addWidget(btn_default)

        btn_save = QPushButton(" Guardar Configuraciones")
        btn_save.setIcon(get_lucide_icon("save", "#FFFFFF", 16))
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 6px;
                padding: 9px 20px;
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
        btn_save.clicked.connect(self._save_config)
        f_layout.addWidget(btn_save)

        btn_save_close = QPushButton(" Guardar y Volver al Modelo")
        btn_save_close.setIcon(get_lucide_icon("check-circle-2", "#FFFFFF", 16))
        btn_save_close.setIconSize(QSize(16, 16))
        btn_save_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save_close.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #FFFFFF;
                border: 1px solid #10B981;
                border-radius: 6px;
                padding: 9px 22px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #10B981;
                border-color: #34D399;
            }
        """)
        btn_save_close.clicked.connect(self._save_and_close)
        f_layout.addWidget(btn_save_close)

        main_layout.addWidget(footer_card)

    def _create_line_edit(self, default_text: str = "TENANT") -> QLineEdit:
        txt = QLineEdit(default_text)
        txt.setMinimumHeight(28)
        txt.setMinimumWidth(130)
        txt.setStyleSheet("""
            QLineEdit {
                background-color: #0E1724;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 5px;
                padding: 3px 8px;
                font-size: 12px;
                font-weight: 600;
            }
            QLineEdit:focus {
                border: 1.5px solid #E65A28;
            }
        """)
        return txt

    def _create_combo(self, items: list, default_text: str = ""):
        cb = QComboBox()
        cb.setMinimumHeight(28)
        cb.setStyleSheet("""
            QComboBox {
                background-color: #0E1724;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 5px;
                padding: 4px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QComboBox:focus {
                border: 1.5px solid #E65A28;
            }
            QComboBox QAbstractItemView {
                background-color: #121E2C;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                border: 1px solid #254467;
            }
        """)
        cb.addItems(items)
        if default_text:
            idx = cb.findText(default_text)
            if idx >= 0:
                cb.setCurrentIndex(idx)
            else:
                cb.setCurrentText(default_text)
        return cb

    def _create_spin(self, min_v, max_v, step_v, val_v, suffix):
        sp = QDoubleSpinBox()
        sp.setRange(min_v, max_v)
        sp.setSingleStep(step_v)
        sp.setValue(val_v)
        sp.setSuffix(suffix)
        sp.setDecimals(3 if step_v < 0.01 else 2)
        self._style_spin(sp)
        return sp

    def _style_spin(self, sp):
        sp.setMinimumHeight(28)
        sp.setMinimumWidth(130)
        sp.setStyleSheet(f"""
            QDoubleSpinBox, QSpinBox {{
                background-color: #0E1724;
                color: #FFFFFF;
                border: 1px solid #254467;
                border-radius: 5px;
                padding-top: 3px;
                padding-bottom: 3px;
                padding-left: 8px;
                padding-right: 56px;
                font-size: 12px;
                font-weight: 600;
            }}
            QDoubleSpinBox:focus, QSpinBox:focus {{
                border: 1.5px solid #E65A28;
            }}
            QSpinBox::up-button, QDoubleSpinBox::up-button {{
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 28px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
                margin: 2px 0px;
            }}
            QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {{
                background-color: #E65A28;
                border-color: #E65A28;
            }}
            QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
                image: url("{CHEVRON_UP_DARK_PATH}");
                width: 14px;
                height: 14px;
            }}
            QSpinBox::down-button, QDoubleSpinBox::down-button {{
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 2px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
                margin: 2px 0px;
            }}
            QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
                background-color: #E65A28;
                border-color: #E65A28;
            }}
            QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
                image: url("{CHEVRON_DOWN_DARK_PATH}");
                width: 14px;
                height: 14px;
            }}
        """)

    def _create_field_card(self, section_name: str, label_text: str, desc_text: str, control_widget):
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: #0E1724;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(12)

        v_lbls = QVBoxLayout()
        v_lbls.setSpacing(2)
        lbl_sec = QLabel(section_name.upper())
        lbl_sec.setStyleSheet("color: #E65A28; font-size: 10px; font-weight: bold; letter-spacing: 0.5px;")
        v_lbls.addWidget(lbl_sec)

        lbl_main = QLabel(label_text)
        lbl_main.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: 600;")
        v_lbls.addWidget(lbl_main)

        lbl_desc = QLabel(desc_text)
        lbl_desc.setStyleSheet("color: #89A4C7; font-size: 10px;")
        lbl_desc.setWordWrap(True)
        v_lbls.addWidget(lbl_desc)

        lay.addLayout(v_lbls, stretch=1)
        lay.addWidget(control_widget, stretch=0)
        return frame

    def _create_wall_types_manager_card(self):
        """Crea la tarjeta de configuración interactiva con la lista de tipos de muro y sus espesores correspondientes."""
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: #0E1724;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
        """)
        v_main = QVBoxLayout(frame)
        v_main.setContentsMargins(14, 12, 14, 14)
        v_main.setSpacing(10)

        # Header de la tarjeta
        hdr = QHBoxLayout()
        hdr.setSpacing(10)

        v_lbls = QVBoxLayout()
        v_lbls.setSpacing(2)
        lbl_sec = QLabel("CATÁLOGO DE MUROS".upper())
        lbl_sec.setStyleSheet("color: #E65A28; font-size: 10px; font-weight: bold; letter-spacing: 0.5px;")
        lbl_title = QLabel("Tipos de Muro Registrados y sus Espesores:")
        lbl_title.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: 600;")
        lbl_desc = QLabel("Define el espesor correspondiente a cada Familia / Tipo de Muro para el modelo BIM y presupuestos.")
        lbl_desc.setStyleSheet("color: #89A4C7; font-size: 10px;")
        lbl_desc.setWordWrap(True)
        v_lbls.addWidget(lbl_sec)
        v_lbls.addWidget(lbl_title)
        v_lbls.addWidget(lbl_desc)
        hdr.addLayout(v_lbls, stretch=1)

        btn_add_type = QPushButton("  + Agregar Muro...")
        btn_add_type.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_type.setIcon(get_lucide_icon("plus", "#FFFFFF", 12))
        btn_add_type.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #F97316;
            }
            QPushButton:pressed {
                background-color: #C04318;
            }
        """)
        btn_add_type.clicked.connect(self._on_add_wall_type_dialog)
        hdr.addWidget(btn_add_type, stretch=0)
        v_main.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #1E293B; background-color: #1E293B; max-height: 1px;")
        v_main.addWidget(sep)

        # Cabecera de columnas
        cols_hdr = QHBoxLayout()
        cols_hdr.setContentsMargins(8, 4, 8, 4)
        lbl_c1 = QLabel("TIPO / FAMILIA DE MURO")
        lbl_c1.setStyleSheet("color: #64748B; font-size: 10px; font-weight: bold; letter-spacing: 0.5px;")
        lbl_c2 = QLabel("ESPESOR (m)")
        lbl_c2.setStyleSheet("color: #64748B; font-size: 10px; font-weight: bold; letter-spacing: 0.5px; min-width: 130px; max-width: 130px;")
        lbl_c3 = QLabel("")
        lbl_c3.setFixedWidth(28)
        cols_hdr.addWidget(lbl_c1, stretch=1)
        cols_hdr.addWidget(lbl_c2, stretch=0)
        cols_hdr.addWidget(lbl_c3, stretch=0)
        v_main.addLayout(cols_hdr)

        # Contenedor de filas
        self.wall_types_rows = []
        self.wall_types_container = QWidget()
        self.wall_types_container.setStyleSheet("background-color: transparent;")
        self.wall_types_layout = QVBoxLayout(self.wall_types_container)
        self.wall_types_layout.setContentsMargins(0, 0, 0, 0)
        self.wall_types_layout.setSpacing(6)

        v_main.addWidget(self.wall_types_container)
        return frame

    def _add_wall_type_row(self, name: str, thickness_m: float):
        row_frame = QFrame()
        row_frame.setStyleSheet("""
            QFrame {
                background-color: #101A26;
                border: 1px solid #1E293B;
                border-radius: 6px;
            }
            QFrame:hover {
                border-color: #3F6183;
            }
        """)
        h_row = QHBoxLayout(row_frame)
        h_row.setContentsMargins(10, 6, 8, 6)
        h_row.setSpacing(10)

        lbl_name = QLabel(name)
        lbl_name.setStyleSheet("color: #FFFFFF; font-size: 12px; font-weight: 500;")
        lbl_name.setToolTip(name)
        h_row.addWidget(lbl_name, stretch=1)

        sp_thick = self._create_spin(0.02, 1.50, 0.01, float(thickness_m), " m")
        sp_thick.setFixedWidth(130)
        sp_thick.setToolTip(f"Espesor para {name}")
        h_row.addWidget(sp_thick, stretch=0)

        btn_del = QPushButton()
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setIcon(get_lucide_icon("trash-2", "#EF4444", 12))
        btn_del.setToolTip(f"Eliminar {name}")
        btn_del.setFixedSize(26, 26)
        btn_del.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #DC2626;
                border-color: #EF4444;
            }
        """)

        def _remove_this_row():
            row_frame.setParent(None)
            row_frame.deleteLater()
            for item in list(self.wall_types_rows):
                if item[0] is row_frame:
                    self.wall_types_rows.remove(item)
                    break

        btn_del.clicked.connect(_remove_this_row)
        h_row.addWidget(btn_del, stretch=0)

        self.wall_types_rows.append((row_frame, name, sp_thick))
        self.wall_types_layout.addWidget(row_frame)

    def _populate_wall_types_table(self, tipos: list):
        for row_frame, _, _ in list(getattr(self, 'wall_types_rows', [])):
            row_frame.setParent(None)
            row_frame.deleteLater()
        self.wall_types_rows = []

        if not tipos:
            tipos = get_configured_wall_types()

        for t in tipos:
            if isinstance(t, dict):
                nm = t.get("nombre", "")
                th = float(t.get("espesor_m", 0.18))
                if nm:
                    self._add_wall_type_row(nm, th)
            elif isinstance(t, str) and t.strip():
                from src.models.config_manager import get_wall_type_thickness_m
                th = get_wall_type_thickness_m(t)
                self._add_wall_type_row(t.strip(), th)

    def _get_wall_types_table_data(self) -> list:
        res = []
        for _, name, sp_thick in getattr(self, 'wall_types_rows', []):
            res.append({
                "nombre": name,
                "espesor_m": round(sp_thick.value(), 4)
            })
        return res

    def _on_add_wall_type_dialog(self):
        from src.ui.wall_type_dialog import AddWallTypeDialog
        dlg = AddWallTypeDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            name, thickness_m = dlg.get_data()
            if not name:
                return
            try:
                from src.models.catalog_manager import CatalogManager
                CatalogManager().add_item("WallTypes", name)
            except Exception:
                pass
            # Si ya existe en la tabla, actualiza su espesor
            for _, nm, sp in getattr(self, 'wall_types_rows', []):
                if nm.lower() == name.lower():
                    sp.setValue(thickness_m)
                    return
            self._add_wall_type_row(name, thickness_m)

    def _update_color_btn_style(self, btn: QPushButton, hex_color: str):
        btn.setText(f" {hex_color.upper()} ")
        c = QColor(hex_color)
        text_color = "#0F172A" if c.lightness() > 140 else "#FFFFFF"
        border_color = "#FFFFFF" if c.lightness() < 90 else "#334155"
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {hex_color};
                color: {text_color};
                font-family: monospace;
                font-size: 11px;
                font-weight: bold;
                border: 1.5px solid {border_color};
                border-radius: 5px;
                padding: 3px 8px;
            }}
            QPushButton:hover {{
                border: 2px solid #E65A28;
            }}
        """)

    def _pick_interior_color(self, type_id: str, btn: QPushButton, swatch: QFrame, icon_lbl: QLabel, name: str, icon_name: str):
        cur_hex = self.interior_colors.get(type_id, DEFAULT_INTERIOR_COLORS.get(type_id, "#3B82F6"))
        chosen = QColorDialog.getColor(QColor(cur_hex), self, f"Seleccionar color para {name}")
        if chosen.isValid():
            hex_val = chosen.name().upper()
            self.interior_colors[type_id] = hex_val
            self._update_color_btn_style(btn, hex_val)
            swatch.setStyleSheet(f"background-color: {hex_val}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            icon_lbl.setPixmap(get_lucide_icon(icon_name, hex_val, 22).pixmap(22, 22))
            self.interior_colors_updated.emit(self.interior_colors)
            self.lbl_status.setText(f"Color de {name} actualizado a {hex_val}")
            self.lbl_status.setStyleSheet("color: #38BDF8; font-size: 11px;")

    def _pick_color(self, type_id: str, btn: QPushButton, swatch: QFrame, icon_lbl: QLabel, name: str, icon_name: str):
        cur_hex = self.exterior_colors.get(type_id, "#38BDF8")
        dlg = QColorDialog(QColor(cur_hex), self)
        dlg.setWindowTitle(f"Color en Planta — {name}")
        if dlg.exec():
            col = dlg.selectedColor()
            if col.isValid():
                new_hex = col.name().upper()
                self.exterior_colors[type_id] = new_hex
                self._update_color_btn_style(btn, new_hex)
                swatch.setStyleSheet(f"background-color: {new_hex}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
                icon_lbl.setPixmap(get_lucide_icon(icon_name, new_hex, 22).pixmap(22, 22))
                self.exterior_colors_updated.emit(self.exterior_colors)
                self.interior_colors_updated.emit(self.interior_colors)
                self.lbl_status.setText(f"Color de {name} actualizado a {new_hex}")
                self.lbl_status.setStyleSheet("color: #38BDF8; font-size: 11px; font-weight: bold;")

    def _expand_discipline_sections(self):
        for sec in self.collapsible_sections[:7]:
            sec.set_expanded(True)

    def _collapse_discipline_sections(self):
        for sec in self.collapsible_sections[:7]:
            sec.set_expanded(False)

    def _expand_color_sections(self):
        for sec in self.collapsible_sections[7:]:
            sec.set_expanded(True)

    def _collapse_color_sections(self):
        for sec in self.collapsible_sections[7:]:
            sec.set_expanded(False)

    def load_values(self):
        """Carga y visualiza los valores vigentes de la configuración persistente"""
        cfg = load_disciplines_config()
        self.disciplines_config = cfg
        self.exterior_colors = dict(cfg.get("exteriores", DEFAULT_EXTERIOR_COLORS))

        self.sp_dim_offset.setValue(float(cfg.get("dimensiones", {}).get("holgura_offset_m", 0.50)))
        self.sp_niv_cero.setValue(float(cfg.get("niveles", {}).get("nivel_cero_m", 0.00)))

        # Nave
        nav_cfg = cfg.get("nave", {})
        self.sp_nave_len.setValue(float(nav_cfg.get("largo_default_m", 120.00)))
        self.sp_nave_wid.setValue(float(nav_cfg.get("ancho_default_m", 60.00)))
        self.sp_nave_height.setValue(float(nav_cfg.get("clear_height_m", 10.00)))
        self.sp_nave_dock_h.setValue(float(nav_cfg.get("altura_muelle_m", 1.20)))

        self.sp_mur_thick.setValue(float(cfg.get("muros", {}).get("espesor_nominal_m", 0.18)))
        if hasattr(self, "sp_mur_vano_lateral_restriccion"):
            self.sp_mur_vano_lateral_restriccion.setValue(float(cfg.get("muros", {}).get("restriccion_vano_lateral_m", 0.60)))
        if hasattr(self, "sp_mur_vano_inter_restriccion"):
            self.sp_mur_vano_inter_restriccion.setValue(float(cfg.get("muros", {}).get("restriccion_entre_vanos_m", 0.60)))
        if hasattr(self, "_populate_wall_types_table"):
            self._populate_wall_types_table(cfg.get("muros", {}).get("tipos_muro", []))

        # Firmes
        fir_cfg = cfg.get("firmes", {})
        if hasattr(self, "cb_firme_nave_type"):
            self.cb_firme_nave_type.setCurrentText(str(fir_cfg.get("tipo_firme_nave", 'Floor: HMO_CONCRETE PAVEMENT_6"')))
        self.sp_firme_thick.setValue(float(fir_cfg.get("espesor_interior_m", 0.15)))
        self.cb_firme_fc.setCurrentText(str(fir_cfg.get("concreto_fc", "f'c = 250 kg/cm²")))
        self.sp_firme_joint.setValue(float(fir_cfg.get("espaciamiento_juntas_m", 4.00)))
        self.sp_firme_ext_thick.setValue(float(fir_cfg.get("espesor_exterior_m", 0.18)))

        # Cubierta
        cub_cfg = cfg.get("cubierta", {})
        self.sp_roof_kr18.setValue(float(cub_cfg.get("ancho_kr18_in", 18.0)))
        self.sp_roof_galvalok.setValue(float(cub_cfg.get("ancho_galvalok_in", 24.0)))
        self.sp_roof_tr101.setValue(float(cub_cfg.get("ancho_tr101_cm", 100.8)))
        self.sp_roof_rd915.setValue(float(cub_cfg.get("ancho_rd915_cm", 91.5)))
        if hasattr(self, "sp_roof_catwalk_sep"):
            self.sp_roof_catwalk_sep.setValue(float(cub_cfg.get("restriccion_paso_gato_m", 1.20)))
        if hasattr(self, "sp_roof_catwalk_max_area"):
            self.sp_roof_catwalk_max_area.setValue(float(cub_cfg.get("area_max_paso_gato_central_m2", 25000.0)))

        # Cimentación
        cim_cfg = cfg.get("cimentacion", {})
        self.sp_cim_df.setValue(float(cim_cfg.get("profundidad_desplante_m", -1.50)))
        self.sp_cim_qadm.setValue(float(cim_cfg.get("capacidad_admisible_ton_m2", 20.00)))
        self.sp_cim_peralte.setValue(float(cim_cfg.get("peralte_zapata_m", 0.40)))
        self.sp_cim_ancho_corrida.setValue(float(cim_cfg.get("ancho_zapata_corrida_m", 0.80)))

        # Estructura
        est_cfg = cfg.get("estructura", {})
        self.sp_est_max_col_span.setValue(float(est_cfg.get("longitud_max_col_secundaria_m", 6.00)))
        self.sp_est_joist_spacing.setValue(float(est_cfg.get("separacion_joist_polin_m", 1.20)))
        self.sp_est_sec_depth.setValue(float(est_cfg.get("peralte_joist_polin_m", 0.50)))
        self.sp_est_joist_heel.setValue(float(est_cfg.get("tacon_apoyo_joist_m", 0.10)))
        sec_val = str(est_cfg.get("vigueta_joist", "HMO_JOIST: JOIST_H=0.50m"))
        idx_sec = self.cb_est_sec_beam.findText(sec_val)
        if idx_sec >= 0:
            self.cb_est_sec_beam.setCurrentIndex(idx_sec)
        else:
            self.cb_est_sec_beam.setCurrentText(sec_val)
        perim_val = str(est_cfg.get("viga_polin_perimetral", "HMO_POLIN C: POLIN C_H=0.15m"))
        idx = self.cb_est_perim_beam.findText(perim_val)
        if idx >= 0:
            self.cb_est_perim_beam.setCurrentIndex(idx)
        else:
            self.cb_est_perim_beam.setCurrentText(perim_val)

        # Puertas & Vanos
        p_cfg = cfg.get("puertas", {})
        if hasattr(self, "sp_puerta_emergencia_w"):
            self.sp_puerta_emergencia_w.setValue(float(p_cfg.get("puerta_emergencia_ancho_m", 1.20)))
            self.sp_puerta_emergencia_h.setValue(float(p_cfg.get("puerta_emergencia_alto_m", 2.20)))
            self.sp_cortina_dock_w.setValue(float(p_cfg.get("cortina_dock_ancho_m", 2.80)))
            self.sp_cortina_dock_h.setValue(float(p_cfg.get("cortina_dock_alto_m", 3.20)))
            self.sp_cortina_rapida_w.setValue(float(p_cfg.get("cortina_rapida_ancho_m", 4.80)))
            self.sp_cortina_rapida_h.setValue(float(p_cfg.get("cortina_rapida_alto_m", 4.80)))
            self.sp_knockout_w.setValue(float(p_cfg.get("knockout_ancho_m", 2.80)))
            self.sp_knockout_h.setValue(float(p_cfg.get("knockout_alto_m", 3.20)))
            self.sp_dock_leveler_w.setValue(float(p_cfg.get("dock_leveler_ancho_m", 1.83)))
            self.sp_dock_leveler_l.setValue(float(p_cfg.get("dock_leveler_largo_m", 2.44)))
            self.sp_ventana_w.setValue(float(p_cfg.get("ventana_ancho_m", 1.50)))
            self.sp_ventana_h.setValue(float(p_cfg.get("ventana_alto_m", 1.20)))
            self.sp_ventana_antepecho.setValue(float(p_cfg.get("ventana_antepecho_m", 4.50)))
            self.sp_extractor_w.setValue(float(p_cfg.get("extractor_ancho_m", 1.20)))
            self.sp_extractor_h.setValue(float(p_cfg.get("extractor_alto_m", 1.20)))
            self.sp_extractor_desplante.setValue(float(p_cfg.get("extractor_desplante_m", 5.50)))

        # Pluviales
        self.sp_plu_calibre.setValue(int(cfg.get("pluviales", {}).get("calibre_lamina", 22)))

        # Terracerías
        self.sp_ter_min_thick.setValue(float(cfg.get("terracerias", {}).get("espesor_minimo_m", 0.05)))

        for tid, data in self.color_widgets.items():
            col = self.exterior_colors.get(tid, DEFAULT_EXTERIOR_COLORS.get(tid, "#38BDF8"))
            self._update_color_btn_style(data["btn"], col)
            data["swatch"].setStyleSheet(f"background-color: {col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            data["icon_lbl"].setPixmap(get_lucide_icon(data["icon_name"], col, 22).pixmap(22, 22))
        for tid, data in self.interior_color_widgets.items():
            col = self.interior_colors.get(tid, DEFAULT_INTERIOR_COLORS.get(tid, "#3B82F6"))
            self._update_color_btn_style(data["btn"], col)
            data["swatch"].setStyleSheet(f"background-color: {col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            data["icon_lbl"].setPixmap(get_lucide_icon(data["icon_name"], col, 22).pixmap(22, 22))

        # Accesos
        acc_cfg = cfg.get("accesos", {})
        if hasattr(self, "cb_acc_fam"):
            self.cb_acc_fam.setCurrentText(str(acc_cfg.get("familia_nombre", "Acceso Corporativo Esquina - Tenant Portal Modern")))
            self.cb_acc_loc.setCurrentText(str(acc_cfg.get("esquina_emplazamiento", "Esquina Suroeste (SO) [Recomendado]")))
            self.sp_acc_w.setValue(float(acc_cfg.get("ancho_fachada_x_m", 12.00)))
            self.sp_acc_d.setValue(float(acc_cfg.get("retorno_fachada_y_m", 8.00)))
            self.sp_acc_h.setValue(float(acc_cfg.get("altura_total_portico_m", 11.50)))
            self.sp_acc_canopy_proj.setValue(float(acc_cfg.get("vuelo_marquesina_m", 1.80)))
            self.sp_acc_canopy_h.setValue(float(acc_cfg.get("altura_libre_marquesina_m", 3.50)))
            self.txt_acc_sign.setText(str(acc_cfg.get("texto_rotulo_3d", "TENANT")))
            self.cb_acc_col_portal.setCurrentText(str(acc_cfg.get("color_marco_portico", "Azul Corporativo / Cobalto (#1E3A5F)")))
            self.cb_acc_col_canopy.setCurrentText(str(acc_cfg.get("color_faldon_marquesina", "Antracita Compuesto (#1E293B)")))
            self.cb_acc_lighting.setCurrentText(str(acc_cfg.get("iluminacion_led", "Activada (LED indirecta en faja y plafón)")))
            self.cb_acc_logo.setCurrentText(str(acc_cfg.get("logotipo_av", "Visible en pilar de acceso")))

        # Dibujo
        dib_cfg = cfg.get("dibujo", {})
        self.cb_dib_scale.setCurrentText(str(dib_cfg.get("escala_vistas", "1:150")))
        self.sp_dib_bubble.setValue(float(dib_cfg.get("diametro_burbuja_m", 0.80)))
        self.cb_dib_dim_style.setCurrentText(str(dib_cfg.get("estilo_acotacion", "Dual (Métrico + Imperial)")))
        self.sp_dib_line_wt.setValue(float(dib_cfg.get("grosor_linea_mm", 0.35)))

        # Auto
        auto_cfg = cfg.get("auto", {})
        self.sp_auto_snap.setValue(float(auto_cfg.get("tolerancia_snap_m", 0.10)))
        self.cb_auto_ejes.setCurrentText(str(auto_cfg.get("auto_ejes", "Activo (Automático)")))
        self.cb_auto_regen.setCurrentText(str(auto_cfg.get("auto_regenerar", "Activa")))

    def get_config_dict(self) -> dict:
        return {
            "dimensiones": {
                "holgura_offset_m": round(self.sp_dim_offset.value(), 3)
            },
            "niveles": {
                "nivel_cero_m": round(self.sp_niv_cero.value(), 3)
            },
            "nave": {
                "largo_default_m": round(self.sp_nave_len.value(), 2),
                "ancho_default_m": round(self.sp_nave_wid.value(), 2),
                "clear_height_m": round(self.sp_nave_height.value(), 2),
                "altura_muelle_m": round(self.sp_nave_dock_h.value(), 2)
            },
            "muros": {
                "espesor_nominal_m": round(self.sp_mur_thick.value(), 3),
                "restriccion_vano_lateral_m": round(self.sp_mur_vano_lateral_restriccion.value(), 3) if hasattr(self, "sp_mur_vano_lateral_restriccion") else 0.60,
                "restriccion_entre_vanos_m": round(self.sp_mur_vano_inter_restriccion.value(), 3) if hasattr(self, "sp_mur_vano_inter_restriccion") else 0.60,
                "tipos_muro": self._get_wall_types_table_data() if hasattr(self, "_get_wall_types_table_data") else []
            },
            "firmes": {
                "tipo_firme_nave": self.cb_firme_nave_type.currentText() if hasattr(self, "cb_firme_nave_type") else 'Floor: HMO_CONCRETE PAVEMENT_6"',
                "espesor_interior_m": round(self.sp_firme_thick.value(), 3),
                "concreto_fc": self.cb_firme_fc.currentText(),
                "espaciamiento_juntas_m": round(self.sp_firme_joint.value(), 2),
                "espesor_exterior_m": round(self.sp_firme_ext_thick.value(), 3)
            },
            "cubierta": {
                "ancho_kr18_in": round(self.sp_roof_kr18.value(), 2),
                "ancho_galvalok_in": round(self.sp_roof_galvalok.value(), 2),
                "ancho_tr101_cm": round(self.sp_roof_tr101.value(), 2),
                "ancho_rd915_cm": round(self.sp_roof_rd915.value(), 2),
                "ancho_kr18_m": round(self.sp_roof_kr18.value() * 0.0254, 4),
                "ancho_galvalok_m": round(self.sp_roof_galvalok.value() * 0.0254, 4),
                "ancho_tr101_m": round(self.sp_roof_tr101.value() / 100.0, 4),
                "ancho_rd915_m": round(self.sp_roof_rd915.value() / 100.0, 4),
                "restriccion_paso_gato_m": round(self.sp_roof_catwalk_sep.value(), 2) if hasattr(self, "sp_roof_catwalk_sep") else 1.20,
                "area_max_paso_gato_central_m2": round(self.sp_roof_catwalk_max_area.value(), 2) if hasattr(self, "sp_roof_catwalk_max_area") else 25000.0,
            },
            "cimentacion": {
                "profundidad_desplante_m": round(self.sp_cim_df.value(), 2),
                "capacidad_admisible_ton_m2": round(self.sp_cim_qadm.value(), 2),
                "peralte_zapata_m": round(self.sp_cim_peralte.value(), 2),
                "ancho_zapata_corrida_m": round(self.sp_cim_ancho_corrida.value(), 2)
            },
            "estructura": {
                "longitud_max_col_secundaria_m": round(self.sp_est_max_col_span.value(), 2),
                "separacion_joist_polin_m": round(self.sp_est_joist_spacing.value(), 2),
                "peralte_joist_polin_m": round(self.sp_est_sec_depth.value(), 2),
                "tacon_apoyo_joist_m": round(self.sp_est_joist_heel.value(), 2),
                "vigueta_joist": self.cb_est_sec_beam.currentText(),
                "viga_polin_perimetral": self.cb_est_perim_beam.currentText()
            },
            "puertas": {
                "puerta_emergencia_ancho_m": round(self.sp_puerta_emergencia_w.value(), 2) if hasattr(self, "sp_puerta_emergencia_w") else 1.20,
                "puerta_emergencia_alto_m": round(self.sp_puerta_emergencia_h.value(), 2) if hasattr(self, "sp_puerta_emergencia_h") else 2.20,
                "cortina_dock_ancho_m": round(self.sp_cortina_dock_w.value(), 2) if hasattr(self, "sp_cortina_dock_w") else 2.80,
                "cortina_dock_alto_m": round(self.sp_cortina_dock_h.value(), 2) if hasattr(self, "sp_cortina_dock_h") else 3.20,
                "cortina_rapida_ancho_m": round(self.sp_cortina_rapida_w.value(), 2) if hasattr(self, "sp_cortina_rapida_w") else 4.80,
                "cortina_rapida_alto_m": round(self.sp_cortina_rapida_h.value(), 2) if hasattr(self, "sp_cortina_rapida_h") else 4.80,
                "knockout_ancho_m": round(self.sp_knockout_w.value(), 2) if hasattr(self, "sp_knockout_w") else 2.80,
                "knockout_alto_m": round(self.sp_knockout_h.value(), 2) if hasattr(self, "sp_knockout_h") else 3.20,
                "dock_leveler_ancho_m": round(self.sp_dock_leveler_w.value(), 2) if hasattr(self, "sp_dock_leveler_w") else 1.83,
                "dock_leveler_largo_m": round(self.sp_dock_leveler_l.value(), 2) if hasattr(self, "sp_dock_leveler_l") else 2.44,
                "ventana_ancho_m": round(self.sp_ventana_w.value(), 2) if hasattr(self, "sp_ventana_w") else 1.50,
                "ventana_alto_m": round(self.sp_ventana_h.value(), 2) if hasattr(self, "sp_ventana_h") else 1.20,
                "ventana_antepecho_m": round(self.sp_ventana_antepecho.value(), 2) if hasattr(self, "sp_ventana_antepecho") else 4.50,
                "extractor_ancho_m": round(self.sp_extractor_w.value(), 2) if hasattr(self, "sp_extractor_w") else 1.20,
                "extractor_alto_m": round(self.sp_extractor_h.value(), 2) if hasattr(self, "sp_extractor_h") else 1.20,
                "extractor_desplante_m": round(self.sp_extractor_desplante.value(), 2) if hasattr(self, "sp_extractor_desplante") else 5.50,
                "restriccion_vano_lateral_m": round(self.sp_mur_vano_lateral_restriccion.value(), 3) if hasattr(self, "sp_mur_vano_lateral_restriccion") else 0.60,
                "restriccion_entre_vanos_m": round(self.sp_mur_vano_inter_restriccion.value(), 3) if hasattr(self, "sp_mur_vano_inter_restriccion") else 0.60
            },
            "pluviales": {
                "calibre_lamina": int(self.sp_plu_calibre.value())
            },
            "terracerias": {
                "espesor_minimo_m": round(self.sp_ter_min_thick.value(), 3)
            },
            "interiores": dict(self.interior_colors),
            "exteriores": dict(self.exterior_colors),
            "accesos": {
                "familia_nombre": self.cb_acc_fam.currentText() if hasattr(self, "cb_acc_fam") else "Acceso Corporativo Esquina - Tenant Portal Modern",
                "esquina_emplazamiento": self.cb_acc_loc.currentText() if hasattr(self, "cb_acc_loc") else "Esquina Suroeste (SO) [Recomendado]",
                "ancho_fachada_x_m": round(self.sp_acc_w.value(), 2) if hasattr(self, "sp_acc_w") else 12.00,
                "retorno_fachada_y_m": round(self.sp_acc_d.value(), 2) if hasattr(self, "sp_acc_d") else 8.00,
                "altura_total_portico_m": round(self.sp_acc_h.value(), 2) if hasattr(self, "sp_acc_h") else 11.50,
                "vuelo_marquesina_m": round(self.sp_acc_canopy_proj.value(), 2) if hasattr(self, "sp_acc_canopy_proj") else 1.80,
                "altura_libre_marquesina_m": round(self.sp_acc_canopy_h.value(), 2) if hasattr(self, "sp_acc_canopy_h") else 3.50,
                "texto_rotulo_3d": self.txt_acc_sign.text().strip() if hasattr(self, "txt_acc_sign") else "TENANT",
                "color_marco_portico": self.cb_acc_col_portal.currentText() if hasattr(self, "cb_acc_col_portal") else "Azul Corporativo / Cobalto (#1E3A5F)",
                "color_faldon_marquesina": self.cb_acc_col_canopy.currentText() if hasattr(self, "cb_acc_col_canopy") else "Antracita Compuesto (#1E293B)",
                "iluminacion_led": self.cb_acc_lighting.currentText() if hasattr(self, "cb_acc_lighting") else "Activada (LED indirecta en faja y plafón)",
                "logotipo_av": self.cb_acc_logo.currentText() if hasattr(self, "cb_acc_logo") else "Visible en pilar de acceso"
            },
            "dibujo": {
                "escala_vistas": self.cb_dib_scale.currentText(),
                "diametro_burbuja_m": round(self.sp_dib_bubble.value(), 2),
                "estilo_acotacion": self.cb_dib_dim_style.currentText(),
                "grosor_linea_mm": round(self.sp_dib_line_wt.value(), 2)
            },
            "auto": {
                "tolerancia_snap_m": round(self.sp_auto_snap.value(), 2),
                "auto_ejes": self.cb_auto_ejes.currentText(),
                "auto_regenerar": self.cb_auto_regen.currentText()
            }
        }

    def _save_config(self) -> bool:
        cfg = self.get_config_dict()
        ok = save_disciplines_config(cfg)
        if ok:
            # Sincronizar tipos de muros con el catálogo persistente
            tipos = cfg.get("muros", {}).get("tipos_muro", [])
            if tipos:
                try:
                    from src.models.catalog_manager import CatalogManager
                    cm = CatalogManager()
                    changed = False
                    for t in tipos:
                        nm = t.get("nombre") if isinstance(t, dict) else str(t)
                        if nm and nm not in cm.catalog.get("WallTypes", []):
                            cm.catalog.setdefault("WallTypes", []).append(nm)
                            changed = True
                    if changed:
                        cm.save_catalog()
                except Exception:
                    pass
            self.lbl_status.setText("✓ Modificaciones guardadas correctamente")
            self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
            self.exterior_colors_updated.emit(self.exterior_colors)
            self.interior_colors_updated.emit(self.interior_colors)
            self.disciplines_config_saved.emit(cfg)
            return True
        else:
            self.lbl_status.setText("⚠ Error al guardar configuraciones")
            self.lbl_status.setStyleSheet("color: #EF4444; font-size: 11px; font-weight: bold;")
            return False

    def _save_and_close(self):
        if self._save_config():
            self.back_to_model_requested.emit()

    def _reset_defaults(self):
        self.sp_dim_offset.setValue(0.50)
        self.sp_niv_cero.setValue(0.00)
        self.sp_nave_len.setValue(120.00)
        self.sp_nave_wid.setValue(60.00)
        self.sp_nave_height.setValue(10.00)
        self.sp_nave_dock_h.setValue(1.20)
        self.sp_mur_thick.setValue(0.18)
        if hasattr(self, "sp_mur_vano_lateral_restriccion"): self.sp_mur_vano_lateral_restriccion.setValue(0.60)
        if hasattr(self, "sp_mur_vano_inter_restriccion"): self.sp_mur_vano_inter_restriccion.setValue(0.60)
        if hasattr(self, "_populate_wall_types_table"): self._populate_wall_types_table([])
        if hasattr(self, "cb_firme_nave_type"): self.cb_firme_nave_type.setCurrentText('Floor: HMO_CONCRETE PAVEMENT_6"')
        self.sp_firme_thick.setValue(0.15)
        self.cb_firme_fc.setCurrentText("f'c = 250 kg/cm²")
        self.sp_firme_joint.setValue(4.00)
        self.sp_firme_ext_thick.setValue(0.18)
        self.sp_roof_kr18.setValue(18.0)
        self.sp_roof_galvalok.setValue(24.0)
        self.sp_roof_tr101.setValue(100.8)
        self.sp_roof_rd915.setValue(91.5)
        if hasattr(self, "sp_roof_catwalk_sep"):
            self.sp_roof_catwalk_sep.setValue(1.20)
        self.sp_cim_df.setValue(-1.50)
        self.sp_cim_qadm.setValue(20.00)
        self.sp_cim_peralte.setValue(0.40)
        self.sp_cim_ancho_corrida.setValue(0.80)
        self.sp_est_max_col_span.setValue(6.00)
        self.sp_est_joist_spacing.setValue(1.20)
        self.sp_est_sec_depth.setValue(0.50)
        self.sp_est_joist_heel.setValue(0.10)
        self.cb_est_sec_beam.setCurrentText("HMO_JOIST: JOIST_H=0.50m")
        self.cb_est_perim_beam.setCurrentText("HMO_POLIN C: POLIN C_H=0.15m")
        if hasattr(self, "sp_puerta_emergencia_w"):
            self.sp_puerta_emergencia_w.setValue(1.20)
            self.sp_puerta_emergencia_h.setValue(2.20)
            self.sp_cortina_dock_w.setValue(2.80)
            self.sp_cortina_dock_h.setValue(3.20)
            self.sp_cortina_rapida_w.setValue(4.80)
            self.sp_cortina_rapida_h.setValue(4.80)
            self.sp_knockout_w.setValue(2.80)
            self.sp_knockout_h.setValue(3.20)
            self.sp_dock_leveler_w.setValue(1.83)
            self.sp_dock_leveler_l.setValue(2.44)
            self.sp_ventana_w.setValue(1.50)
            self.sp_ventana_h.setValue(1.20)
            self.sp_ventana_antepecho.setValue(4.50)
            self.sp_extractor_w.setValue(1.20)
            self.sp_extractor_h.setValue(1.20)
            self.sp_extractor_desplante.setValue(5.50)
        self.sp_plu_calibre.setValue(22)
        self.sp_ter_min_thick.setValue(0.05)
        self.exterior_colors = dict(DEFAULT_EXTERIOR_COLORS)
        self.interior_colors = dict(DEFAULT_INTERIOR_COLORS)

        if hasattr(self, "cb_acc_fam"):
            self.cb_acc_fam.setCurrentText("Acceso Corporativo Esquina - Tenant Portal Modern")
            self.cb_acc_loc.setCurrentText("Esquina Suroeste (SO) [Recomendado]")
            self.sp_acc_w.setValue(12.00)
            self.sp_acc_d.setValue(8.00)
            self.sp_acc_h.setValue(11.50)
            self.sp_acc_canopy_proj.setValue(1.80)
            self.sp_acc_canopy_h.setValue(3.50)
            self.txt_acc_sign.setText("TENANT")
            self.cb_acc_col_portal.setCurrentText("Azul Corporativo / Cobalto (#1E3A5F)")
            self.cb_acc_col_canopy.setCurrentText("Antracita Compuesto (#1E293B)")
            self.cb_acc_lighting.setCurrentText("Activada (LED indirecta en faja y plafón)")
            self.cb_acc_logo.setCurrentText("Visible en pilar de acceso")

        self.cb_dib_scale.setCurrentText("1:150")
        self.sp_dib_bubble.setValue(0.80)
        self.cb_dib_dim_style.setCurrentText("Dual (Métrico + Imperial)")
        self.sp_dib_line_wt.setValue(0.35)
        self.sp_auto_snap.setValue(0.10)
        self.cb_auto_ejes.setCurrentText("Activo (Automático)")
        self.cb_auto_regen.setCurrentText("Activa")

        for tid, data in self.color_widgets.items():
            col = self.exterior_colors.get(tid, "#38BDF8")
            self._update_color_btn_style(data["btn"], col)
            data["swatch"].setStyleSheet(f"background-color: {col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            data["icon_lbl"].setPixmap(get_lucide_icon(data["icon_name"], col, 22).pixmap(22, 22))
        for tid, data in self.interior_color_widgets.items():
            col = self.interior_colors.get(tid, "#3B82F6")
            self._update_color_btn_style(data["btn"], col)
            data["swatch"].setStyleSheet(f"background-color: {col}; border: 1.5px solid #FFFFFF; border-radius: 4px;")
            data["icon_lbl"].setPixmap(get_lucide_icon(data["icon_name"], col, 22).pixmap(22, 22))

        self.exterior_colors_updated.emit(self.exterior_colors)
        self.interior_colors_updated.emit(self.interior_colors)
        self.lbl_status.setText("↺ Valores por defecto restablecidos. Guarde para conservar.")
        self.lbl_status.setStyleSheet("color: #38BDF8; font-size: 11px; font-weight: bold;")

    def _export_config(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Configuraciones de Usuario",
            "configuracion_nave.json",
            "Archivos JSON (*.json)"
        )
        if path:
            cfg = self.get_config_dict()
            if export_disciplines_config(path, cfg):
                self.lbl_status.setText(f"✓ Configuración exportada a: {os.path.basename(path)}")
                self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
                QMessageBox.information(
                    self,
                    "Exportar Configuraciones",
                    f"Configuraciones exportadas exitosamente en:\n{path}"
                )

    def _import_config(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Configuraciones de Otro Usuario",
            "",
            "Archivos JSON (*.json)"
        )
        if path:
            try:
                imported = import_disciplines_config(path)
                save_disciplines_config(imported)
                self.load_values()
                self.exterior_colors_updated.emit(self.exterior_colors)
                self.interior_colors_updated.emit(self.interior_colors)
                self.disciplines_config_saved.emit(imported)
                self.lbl_status.setText(f"✓ Configuración importada desde: {os.path.basename(path)}")
                self.lbl_status.setStyleSheet("color: #10B981; font-size: 11px; font-weight: bold;")
                QMessageBox.information(
                    self,
                    "Importar Configuraciones",
                    f"Configuraciones importadas y aplicadas exitosamente desde:\n{path}"
                )
            except Exception as e:
                self.lbl_status.setText("⚠ Error al importar archivo")
                self.lbl_status.setStyleSheet("color: #EF4444; font-size: 11px; font-weight: bold;")
                QMessageBox.critical(self, "Error al Importar", f"No se pudo importar la configuración:\n{str(e)}")

