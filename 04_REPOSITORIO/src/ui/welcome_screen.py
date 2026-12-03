# -*- coding: utf-8 -*-
"""
Welcome / Start Screen for Core Inn. - Diseño Paramétrico
Muestra los últimos proyectos trabajados y botones de Nuevo Proyecto y Abrir Proyecto.
"""

import os
import json
import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QFileDialog, QMessageBox, QLineEdit
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QCursor, QColor
from src.ui.assets import get_logo_pixmap
from src.ui.lucide_icons import get_lucide_icon, get_lucide_pixmap

def get_recent_files_path():
    user_dir = os.path.join(os.path.expanduser("~"), ".hmo_warehouse")
    os.makedirs(user_dir, exist_ok=True)
    return os.path.join(user_dir, "recent_files.json")

def load_recent_files():
    path = get_recent_files_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                files = json.load(f)
                # Keep only existing files
                return [f for f in files if os.path.exists(f)]
        except Exception:
            return []
    return []

def add_recent_file(filepath):
    if not filepath or not os.path.exists(filepath):
        return
    files = load_recent_files()
    norm = os.path.abspath(filepath)
    if norm in files:
        files.remove(norm)
    files.insert(0, norm)
    # keep max 12
    files = files[:12]
    try:
        with open(get_recent_files_path(), "w", encoding="utf-8") as f:
            json.dump(files, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving recent files: {e}")

class WelcomeScreen(QWidget):
    new_project_requested = pyqtSignal()
    open_project_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("""
            WelcomeScreen {
                background-color: #BFD1E5;
            }
        """)
        self._setup_ui()

    def _setup_ui(self):
        # Layout raíz con QScrollArea para que en cualquier pantalla de laptop o monitor pequeño
        # el contenido se desplace suavemente sin deformarse ni recortar elementos.
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.main_scroll = QScrollArea()
        self.main_scroll.setWidgetResizable(True)
        self.main_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.main_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.main_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.main_scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background-color: transparent;")
        content_vbox = QVBoxLayout(scroll_content)
        content_vbox.setContentsMargins(24, 20, 24, 20)
        content_vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Contenedor principal con ancho máximo armónico
        center_frame = QWidget()
        center_frame.setMaximumWidth(1180)
        center_layout = QHBoxLayout(center_frame)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(24)

        # ==============================================================
        # COLUMNA IZQUIERDA: Marca, Acciones Principales y Accesos
        # ==============================================================
        self.current_theme = "light"
        left_col = QFrame()
        left_col.setObjectName("welcomeLeftCol")
        self.left_col = left_col
        left_col.setMinimumWidth(280)
        left_col.setMaximumWidth(340)
        left_col.setStyleSheet("""
            QFrame#welcomeLeftCol {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 12px;
            }
            QFrame#welcomeLeftCol QLabel {
                background: transparent;
                border: none;
                padding: 0px;
            }
        """)
        left_vbox = QVBoxLayout(left_col)
        left_vbox.setContentsMargins(20, 20, 20, 20)
        left_vbox.setSpacing(14)

        # Brand / Title Block
        title_box = QVBoxLayout()
        title_box.setSpacing(4)

        self.lbl_logo = QLabel()
        pix_logo = get_logo_pixmap(height=44)
        if pix_logo and not pix_logo.isNull():
            self.lbl_logo.setPixmap(pix_logo)
            self.lbl_logo.setStyleSheet("background: transparent; border: none; padding: 0px 0px 4px 0px;")
            title_box.addWidget(self.lbl_logo)

        self.lbl_brand = QLabel("Core Inn.")
        lbl_brand = self.lbl_brand
        lbl_brand.setStyleSheet("font-size: 24px; font-weight: bold; color: #1E293B; letter-spacing: 0.5px; background: transparent; border: none;")
        self.lbl_subtitle = QLabel("Diseño Paramétrico & Generador Revit")
        lbl_subtitle = self.lbl_subtitle
        lbl_subtitle.setStyleSheet("font-size: 12px; font-weight: 500; color: #E65A28; background: transparent; border: none;")
        self.lbl_version = QLabel("HMO Warehouse • Versión 3.0")
        lbl_version = self.lbl_version
        lbl_version.setStyleSheet("font-size: 11px; color: #6990AB; background: transparent; border: none;")

        title_box.addWidget(lbl_brand)
        title_box.addWidget(lbl_subtitle)
        title_box.addWidget(lbl_version)
        left_vbox.addLayout(title_box)

        # Divider
        self.div1 = QFrame()
        div1 = self.div1
        div1.setFrameShape(QFrame.Shape.HLine)
        div1.setStyleSheet("color: #E2E8F0; background-color: #E2E8F0; max-height: 1px; border: none;")
        left_vbox.addWidget(div1)

        # Primary Actions
        self.lbl_actions = QLabel("Iniciar Trabajo")
        lbl_actions = self.lbl_actions
        lbl_actions.setStyleSheet("font-size: 10px; font-weight: bold; color: #64748B; text-transform: uppercase; letter-spacing: 1px; background: transparent; border: none;")
        left_vbox.addWidget(lbl_actions)

        # Botón Nuevo Proyecto
        btn_new = QPushButton("  Nuevo Proyecto")
        btn_new.setIcon(get_lucide_icon("file-plus", "#FFFFFF", 18))
        btn_new.setIconSize(QSize(18, 18))
        btn_new.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_new.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 8px;
                padding: 12px 16px;
                font-size: 13px;
                font-weight: bold;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #FF6E38;
                border-color: #FF6E38;
            }
            QPushButton:pressed {
                background-color: #CC4A1B;
            }
        """)
        btn_new.clicked.connect(self.new_project_requested.emit)
        left_vbox.addWidget(btn_new)

        # Botón Abrir Proyecto
        btn_open = QPushButton("  Abrir Proyecto...")
        btn_open.setIcon(get_lucide_icon("folder-open", "#CBD5E1", 18))
        btn_open.setIconSize(QSize(18, 18))
        btn_open.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_open.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 8px;
                padding: 12px 16px;
                font-size: 13px;
                font-weight: bold;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #3F6183;
                border-color: #E65A28;
            }
            QPushButton:pressed {
                background-color: #18283A;
            }
        """)
        btn_open.clicked.connect(self._on_browse_file)
        left_vbox.addWidget(btn_open)

        left_vbox.addStretch()

        # Footer info
        lbl_footer = QLabel("Exportación BIM a Autodesk Revit, DWG y Excel.")
        lbl_footer.setWordWrap(True)
        lbl_footer.setStyleSheet("font-size: 10px; color: #6990AB; background: transparent; border: none;")
        left_vbox.addWidget(lbl_footer)

        center_layout.addWidget(left_col)

        # ==============================================================
        # COLUMNA DERECHA: Lista de Proyectos Recientes
        # ==============================================================
        right_col = QFrame()
        right_col.setObjectName("welcomeRightCol")
        self.right_col = right_col
        right_col.setMinimumWidth(400)
        right_col.setStyleSheet("""
            QFrame#welcomeRightCol {
                background-color: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 12px;
            }
            QFrame#welcomeRightCol QLabel {
                background: transparent;
                border: none;
                padding: 0px;
            }
        """)
        right_vbox = QVBoxLayout(right_col)
        right_vbox.setContentsMargins(18, 18, 18, 18)
        right_vbox.setSpacing(12)

        # Header Recientes
        rec_header = QHBoxLayout()
        self.lbl_rec_title = QLabel("Proyectos Recientes")
        lbl_rec_title = self.lbl_rec_title
        lbl_rec_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #1E293B; background: transparent; border: none;")
        rec_header.addWidget(lbl_rec_title)
        rec_header.addStretch()
        right_vbox.addLayout(rec_header)

        # Scroll Area for Recent Projects Cards
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background-color: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area.setWidget(self.cards_container)
        right_vbox.addWidget(self.scroll_area, stretch=1)

        center_layout.addWidget(right_col, stretch=1)

        content_vbox.addWidget(center_frame)
        self.main_scroll.setWidget(scroll_content)
        root_layout.addWidget(self.main_scroll)

        self.refresh_recent_files()

    def set_theme(self, theme_name: str):
        self.current_theme = theme_name
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("""
            WelcomeScreen {
                background-color: #BFD1E5;
            }
        """)
        is_light = (theme_name == "light")
        bg_col = "#FFFFFF" if is_light else "#121E2C"
        border_col = "#CBD5E1" if is_light else "#254467"
        text_title = "#1E293B" if is_light else "#FFFFFF"
        text_sub = "#64748B" if is_light else "#BFD1E5"

        if hasattr(self, 'left_col'):
            self.left_col.setStyleSheet(f"""
                QFrame#welcomeLeftCol {{
                    background-color: {bg_col};
                    border: 1px solid {border_col};
                    border-radius: 12px;
                }}
                QFrame#welcomeLeftCol QLabel {{
                    background: transparent;
                    border: none;
                    padding: 0px;
                }}
            """)
        if hasattr(self, 'right_col'):
            self.right_col.setStyleSheet(f"""
                QFrame#welcomeRightCol {{
                    background-color: {bg_col};
                    border: 1px solid {border_col};
                    border-radius: 12px;
                }}
                QFrame#welcomeRightCol QLabel {{
                    background: transparent;
                    border: none;
                    padding: 0px;
                }}
            """)
        if hasattr(self, 'lbl_brand'):
            self.lbl_brand.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {text_title}; letter-spacing: 0.5px; background: transparent; border: none;")
        if hasattr(self, 'lbl_rec_title'):
            self.lbl_rec_title.setStyleSheet(f"font-size: 15px; font-weight: bold; color: {text_title}; background: transparent; border: none;")
        if hasattr(self, 'lbl_actions'):
            self.lbl_actions.setStyleSheet(f"font-size: 10px; font-weight: bold; color: {text_sub}; text-transform: uppercase; letter-spacing: 1px; background: transparent; border: none;")
        if hasattr(self, 'div1'):
            self.div1.setStyleSheet(f"color: {border_col}; background-color: {border_col}; max-height: 1px; border: none;")

        self.refresh_recent_files()

    def refresh_recent_files(self):
        """Limpia y reconstruye la lista de tarjetas de archivos recientes"""
        # Limpiar widgets existentes
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        recent = load_recent_files()

        if not recent:
            empty_box = QFrame()
            empty_box.setStyleSheet("background-color: transparent; border: none; padding: 40px;")
            ev = QVBoxLayout(empty_box)
            ev.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty_icon = QLabel()
            lbl_empty_icon.setPixmap(get_lucide_pixmap("package-open", "#64748B", 48))
            lbl_empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty_txt = QLabel("No hay proyectos recientes.\nCrea un 'Nuevo Proyecto' o 'Abre' uno existente para comenzar.")
            lbl_empty_txt.setStyleSheet("font-size: 12px; color: #64748B; line-height: 1.4;")
            lbl_empty_txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ev.addWidget(lbl_empty_icon)
            ev.addWidget(lbl_empty_txt)
            self.cards_layout.addWidget(empty_box)
            return

        for filepath in recent:
            card = self._create_recent_card(filepath)
            self.cards_layout.addWidget(card)

    def _create_recent_card(self, filepath):
        card = QFrame()
        card.setObjectName("recentCard")
        card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        is_light = (getattr(self, 'current_theme', 'light') == 'light')
        bg = "#F8FAFC" if is_light else "#18283A"
        border = "#CBD5E1" if is_light else "#254467"
        bg_hover = "#F1F5F9" if is_light else "#1C3046"
        txt_name = "#1E293B" if is_light else "#FFFFFF"
        txt_sub = "#64748B" if is_light else "#6990AB"

        card.setStyleSheet(f"""
            QFrame#recentCard {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QFrame#recentCard:hover {{
                border-color: #E65A28;
                background-color: {bg_hover};
            }}
            QFrame#recentCard QLabel {{
                background: transparent;
                border: none;
                padding: 0px;
            }}
        """)

        h_layout = QHBoxLayout(card)
        h_layout.setContentsMargins(12, 10, 12, 10)
        h_layout.setSpacing(14)

        # File Icon
        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_pixmap("building-2", "#E65A28", 22))
        h_layout.addWidget(lbl_icon)

        # Details
        v_details = QVBoxLayout()
        v_details.setSpacing(2)

        file_name = os.path.basename(filepath)
        name_only = os.path.splitext(file_name)[0]
        lbl_name = QLabel(name_only)
        lbl_name.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {txt_name};")

        # Cortar visualmente rutas muy largas para que no ensanchen la tarjeta
        disp_path = filepath
        if len(disp_path) > 75:
            disp_path = disp_path[:35] + "..." + disp_path[-37:]
        lbl_path = QLabel(disp_path)
        lbl_path.setToolTip(filepath)
        lbl_path.setStyleSheet(f"font-size: 11px; color: {txt_sub};")
        lbl_path.setWordWrap(False)

        v_details.addWidget(lbl_name)
        v_details.addWidget(lbl_path)
        h_layout.addLayout(v_details, stretch=1)

        # Time / Size
        try:
            mtime = os.path.getmtime(filepath)
            dt_str = datetime.datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M")
        except Exception:
            dt_str = ""

        lbl_date = QLabel(dt_str)
        lbl_date.setStyleSheet(f"font-size: 11px; color: {txt_sub}; font-weight: 500;")
        h_layout.addWidget(lbl_date)

        # Open Arrow
        lbl_arrow = QLabel()
        lbl_arrow.setPixmap(get_lucide_pixmap("arrow-right", "#E65A28", 16))
        h_layout.addWidget(lbl_arrow)

        # Connect click event
        card.mousePressEvent = lambda e, p=filepath: self.open_project_requested.emit(p)

        return card

    def _on_browse_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Abrir Proyecto HMO", "", "Archivos JSON (*.json)"
        )
        if filepath:
            self.open_project_requested.emit(filepath)
