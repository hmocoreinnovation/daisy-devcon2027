# -*- coding: utf-8 -*-
"""
HMO Warehouse 3.0 - Diálogo de Configuración Inicial de Proyecto
Permite configurar al crear un nuevo proyecto:
1. Nombre del Proyecto
2. Sistema Constructivo de Muros (Tilt-up, Precast, Lámina/Panel)
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QLineEdit
)
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFont
from src.ui.lucide_icons import get_lucide_icon, get_lucide_pixmap
from src.ui.options_dialog import load_user_preferences


class SystemCard(QFrame):
    """Tarjeta interactiva para seleccionar el sistema constructivo (Tilt-up, Precast, Lámina/Panel)"""
    clicked = pyqtSignal()

    def __init__(self, sys_id: str, title: str, subtitle: str, icon_str: str, theme: str = "light", parent=None):
        super().__init__(parent)
        self.sys_id = sys_id
        self.theme = theme
        self.is_selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(72)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_pixmap(icon_str, "#E65A28", 18))
        top_row.addWidget(lbl_icon)

        self.lbl_title = QLabel(title)
        top_row.addWidget(self.lbl_title)
        top_row.addStretch()

        self.lbl_check = QLabel("✓")
        self.lbl_check.setStyleSheet("color: #E65A28; font-weight: bold; font-size: 13px;")
        self.lbl_check.setVisible(False)
        top_row.addWidget(self.lbl_check)
        layout.addLayout(top_row)

        self.lbl_desc = QLabel(subtitle)
        self.lbl_desc.setWordWrap(True)
        layout.addWidget(self.lbl_desc)

        self.update_style()

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.lbl_check.setVisible(selected)
        self.update_style()

    def set_theme(self, theme: str):
        self.theme = theme
        self.update_style()

    def update_style(self):
        is_light = (self.theme == "light")
        title_color = "#1E293B" if is_light else "#FFFFFF"
        desc_color = "#64748B" if is_light else "#94A3B8"

        self.lbl_title.setStyleSheet(f"color: {title_color}; font-size: 12.5px; font-weight: bold;")
        self.lbl_desc.setStyleSheet(f"color: {desc_color}; font-size: 10px; line-height: 12px;")

        if self.is_selected:
            bg_sel = "#FFF7ED" if is_light else "#1A314A"
            self.setStyleSheet(f"""
                SystemCard {{
                    background-color: {bg_sel};
                    border: 2px solid #E65A28;
                    border-radius: 8px;
                }}
            """)
        else:
            bg_unsel = "#FFFFFF" if is_light else "#121E2C"
            border_unsel = "#CBD5E1" if is_light else "#254467"
            bg_hover = "#F8FAFC" if is_light else "#16283C"
            border_hover = "#94A3B8" if is_light else "#3F6183"
            self.setStyleSheet(f"""
                SystemCard {{
                    background-color: {bg_unsel};
                    border: 1px solid {border_unsel};
                    border-radius: 8px;
                }}
                SystemCard:hover {{
                    background-color: {bg_hover};
                    border: 1px solid {border_hover};
                }}
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            super().mousePressEvent(event)


class TeamCard(QFrame):
    """Tarjeta interactiva para seleccionar un equipo de trabajo (Presupuestos vs Promociones)"""
    clicked = pyqtSignal()

    def __init__(self, team_id: str, title: str, subtitle: str, badge: str, icon_str: str, theme: str = "light", parent=None):
        super().__init__(parent)
        self.team_id = team_id
        self.theme = theme
        self.is_selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        # Header con Icono y Badge
        top_row = QHBoxLayout()
        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_pixmap(icon_str, "#E65A28", 22))
        top_row.addWidget(lbl_icon)

        top_row.addStretch()

        self.lbl_badge = QLabel(badge)
        self.lbl_badge.setStyleSheet("""
            QLabel {
                background-color: rgba(230, 90, 40, 0.15);
                color: #E65A28;
                border: 1px solid #E65A28;
                border-radius: 4px;
                padding: 2px 7px;
                font-size: 9.5px;
                font-weight: bold;
            }
        """)
        top_row.addWidget(self.lbl_badge)
        layout.addLayout(top_row)

        # Título
        self.lbl_title = QLabel(title)
        layout.addWidget(self.lbl_title)

        # Subtítulo / Descripción
        self.lbl_desc = QLabel(subtitle)
        self.lbl_desc.setWordWrap(True)
        layout.addWidget(self.lbl_desc)

        layout.addStretch()
        self.update_style()

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.update_style()

    def set_theme(self, theme: str):
        self.theme = theme
        self.update_style()

    def update_style(self):
        is_light = (self.theme == "light")
        title_color = "#1E293B" if is_light else "#FFFFFF"
        desc_color = "#64748B" if is_light else "#94A3B8"

        self.lbl_title.setStyleSheet(f"color: {title_color}; font-size: 14px; font-weight: bold;")
        self.lbl_desc.setStyleSheet(f"color: {desc_color}; font-size: 10.5px; line-height: 13px;")

        if self.is_selected:
            bg_sel = "#FFF7ED" if is_light else "#1A314A"
            self.setStyleSheet(f"""
                TeamCard {{
                    background-color: {bg_sel};
                    border: 2px solid #E65A28;
                    border-radius: 8px;
                }}
            """)
        else:
            bg_unsel = "#FFFFFF" if is_light else "#121E2C"
            border_unsel = "#CBD5E1" if is_light else "#254467"
            bg_hover = "#F8FAFC" if is_light else "#16283C"
            border_hover = "#94A3B8" if is_light else "#3F6183"
            self.setStyleSheet(f"""
                TeamCard {{
                    background-color: {bg_unsel};
                    border: 1px solid {border_unsel};
                    border-radius: 8px;
                }}
                TeamCard:hover {{
                    background-color: {bg_hover};
                    border: 1px solid {border_hover};
                }}
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            super().mousePressEvent(event)


class TeamSelectionDialog(QDialog):
    """
    Ventana modal que aparece al crear un archivo nuevo para configurar:
    - Nombre del Proyecto
    - Sistema Constructivo (Tilt-up, Precast, Lámina/Panel)
    """
    def __init__(self, parent=None, current_team="Presupuestos", current_project_name="HMO_Nave_Industrial_01", current_wall_system="Tilt up", theme: str = None):
        super().__init__(parent)
        self.setWindowTitle("Configuración de Proyecto - Nuevo Archivo")
        self.setFixedSize(760, 320)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        if theme is None:
            theme = load_user_preferences().get("theme", "light")
        self.theme = theme
        is_light = (theme == "light")

        bg_dlg = "#F8FAFC" if is_light else "#0E1724"
        head_col = "#1E293B" if is_light else "#FFFFFF"
        sub_col = "#64748B" if is_light else "#94A3B8"
        sec_head_col = "#0284C7" if is_light else "#38BDF8"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg_dlg};
            }}
        """)

        self.selected_team = current_team if current_team in ("Presupuestos", "Promociones") else "Presupuestos"
        self.selected_wall_system = current_wall_system or "Tilt up"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(14)

        # -------------------------------------------------------------
        # 1. Encabezado Principal
        # -------------------------------------------------------------
        lbl_head = QLabel("Configuración Inicial del Proyecto")
        lbl_head.setStyleSheet(f"color: {head_col}; font-size: 17px; font-weight: bold;")
        layout.addWidget(lbl_head)

        lbl_sub = QLabel("Define el nombre y el sistema constructivo de muros envolventes para tu proyecto:")
        lbl_sub.setStyleSheet(f"color: {sub_col}; font-size: 11px;")
        layout.addWidget(lbl_sub)

        # -------------------------------------------------------------
        # 2. Nombre del Proyecto
        # -------------------------------------------------------------
        proj_layout = QHBoxLayout()
        proj_layout.setSpacing(10)
        lbl_proj = QLabel("Nombre del Proyecto:")
        lbl_proj.setStyleSheet(f"color: {head_col}; font-size: 12px; font-weight: bold;")
        proj_layout.addWidget(lbl_proj)

        self.txt_project_name = QLineEdit(current_project_name or "HMO_Nave_Industrial_01")
        input_bg = "#FFFFFF" if is_light else "#142233"
        input_fg = "#0F172A" if is_light else "#FFFFFF"
        input_bdr = "#CBD5E1" if is_light else "#254467"
        self.txt_project_name.setStyleSheet(f"""
            QLineEdit {{
                background-color: {input_bg};
                color: {input_fg};
                border: 1px solid {input_bdr};
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 500;
            }}
            QLineEdit:focus {{
                border: 1.5px solid #E65A28;
            }}
        """)
        proj_layout.addWidget(self.txt_project_name, stretch=1)
        layout.addLayout(proj_layout)

        # -------------------------------------------------------------
        # 3. Sistema Constructivo de Muros (Tilt-up, Precast, Lámina/Panel)
        # -------------------------------------------------------------
        lbl_sec_sys = QLabel("SISTEMA CONSTRUCTIVO DE MUROS")
        lbl_sec_sys.setStyleSheet(f"color: #E65A28; font-size: 11px; font-weight: bold; letter-spacing: 0.5px;")
        layout.addWidget(lbl_sec_sys)

        sys_cards_layout = QHBoxLayout()
        sys_cards_layout.setSpacing(10)

        self.card_tilt_up = SystemCard(
            sys_id="Tilt up",
            title="Tilt-up",
            subtitle="Muros de concreto colados en sitio",
            icon_str="building-2",
            theme=theme,
            parent=self
        )
        self.card_tilt_up.clicked.connect(lambda: self._select_wall_system("Tilt up"))
        sys_cards_layout.addWidget(self.card_tilt_up)

        self.card_precast = SystemCard(
            sys_id="Precast",
            title="Precast",
            subtitle="Muros prefabricados modulados",
            icon_str="layers",
            theme=theme,
            parent=self
        )
        self.card_precast.clicked.connect(lambda: self._select_wall_system("Precast"))
        sys_cards_layout.addWidget(self.card_precast)

        self.card_lamina = SystemCard(
            sys_id="Lámina/Panel",
            title="Lámina / Panel",
            subtitle="Lámina engargolada o panel aislado",
            icon_str="panels-top",
            theme=theme,
            parent=self
        )
        self.card_lamina.clicked.connect(lambda: self._select_wall_system("Lámina/Panel"))
        sys_cards_layout.addWidget(self.card_lamina)

        layout.addLayout(sys_cards_layout)

        # -------------------------------------------------------------
        # 4. Botones Inferiores de Acción
        # -------------------------------------------------------------
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        lbl_info = QLabel("Podrás cambiar estos parámetros en 'Información de Proyecto'.")
        lbl_info.setStyleSheet("color: #64748B; font-size: 10.5px;")
        btn_layout.addWidget(lbl_info)

        btn_layout.addStretch()

        cancel_bg = "transparent"
        cancel_txt = "#64748B" if is_light else "#94A3B8"
        cancel_border = "#CBD5E1" if is_light else "#334155"
        cancel_hover_bg = "#F1F5F9" if is_light else "#1E293B"
        cancel_hover_txt = "#1E293B" if is_light else "#FFFFFF"

        btn_cancel = QPushButton(" Cancelar")
        btn_cancel.setIcon(get_lucide_icon("x", cancel_txt, 14))
        btn_cancel.setIconSize(QSize(14, 14))
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: {cancel_bg};
                color: {cancel_txt};
                border: 1px solid {cancel_border};
                border-radius: 6px;
                padding: 7px 18px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: {cancel_hover_bg};
                color: {cancel_hover_txt};
            }}
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        self.btn_confirm = QPushButton("  Iniciar Proyecto")
        self.btn_confirm.setIcon(get_lucide_icon("arrow-right", "#FFFFFF", 16))
        self.btn_confirm.setIconSize(QSize(16, 16))
        self.btn_confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_confirm.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 7px 22px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #FF6E38;
            }
        """)
        self.btn_confirm.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_confirm)

        layout.addLayout(btn_layout)

        # Selecciones iniciales
        self._select_wall_system(self.selected_wall_system)

    def _select_wall_system(self, sys_id: str):
        self.selected_wall_system = sys_id
        is_tu = "tilt" in sys_id.lower()
        is_pc = "precast" in sys_id.lower()
        is_lam = not is_tu and not is_pc
        self.card_tilt_up.set_selected(is_tu)
        self.card_precast.set_selected(is_pc)
        self.card_lamina.set_selected(is_lam)

    def _select_team(self, team: str):
        self.selected_team = team

    @property
    def project_name(self) -> str:
        t = self.txt_project_name.text().strip()
        return t if t else "HMO_Nave_Industrial_01"

    @property
    def wall_system(self) -> str:
        return self.selected_wall_system
