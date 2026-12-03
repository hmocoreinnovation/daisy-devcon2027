# -*- coding: utf-8 -*-
"""
Diálogo de Información General del Proyecto (Project Information)
Permite visualizar y editar los metadatos globales del proyecto:
Cliente, Dirección, Nombre del Proyecto, Número de Proyecto, Diseñó, Revisó, Fecha y Estado BIM.
Sincroniza en tiempo real con el modelo de Nave Industrial y todos los membretes de planos HMO.
"""

from datetime import datetime
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QGroupBox, QGridLayout, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QSize
from src.ui.lucide_icons import get_lucide_icon
from src.ui.team_dialog import SystemCard


class ProjectInfoDialog(QDialog):
    def __init__(self, warehouse=None, metadata=None, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.metadata = metadata
        self.selected_wall_system = getattr(warehouse, 'wall_system', "Tilt up") or "Tilt up"
        self.setWindowTitle("Información General del Proyecto — Hermosillo BIM")
        self.resize(580, 690)
        self._setup_style()
        self._setup_ui()
        self._load_data()

    def _setup_style(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #FFFFFF;
                border: 2px solid #254467;
                border-radius: 8px;
            }
            QLabel {
                color: #CBD5E1;
                font-size: 11px;
                font-weight: 600;
            }
            QLabel#dlgHeaderTitle {
                color: #FFFFFF;
                font-size: 14px;
                font-weight: bold;
            }
            QLabel#dlgHeaderSubtitle {
                color: #94A3B8;
                font-size: 11px;
            }
            QGroupBox {
                background-color: #142233;
                border: 1px solid #254467;
                border-radius: 6px;
                margin-top: 14px;
                padding-top: 14px;
                font-size: 11px;
                font-weight: bold;
                color: #38BDF8;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 2px 10px;
                background-color: #1E293B;
                color: #38BDF8;
                border: 1px solid #254467;
                border-radius: 4px;
            }
            QLineEdit, QComboBox {
                background-color: #1E293B;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 6px 10px;
                font-size: 11px;
                min-height: 20px;
            }
            QLineEdit:focus, QComboBox:focus {
                border-color: #E65A28;
                background-color: #18283A;
            }
            QComboBox::drop-down {
                border: none;
                width: 22px;
            }
            QComboBox QAbstractItemView {
                background-color: #1E293B;
                color: #FFFFFF;
                selection-background-color: #E65A28;
                border: 1px solid #3F6183;
            }
            QPushButton#btnSave {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
                border-radius: 5px;
                padding: 7px 20px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#btnSave:hover {
                background-color: #FF6E38;
                border-color: #FF8255;
            }
            QPushButton#btnCancel {
                background-color: #1E293B;
                color: #CBD5E1;
                border: 1px solid #3F6183;
                border-radius: 5px;
                padding: 7px 18px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#btnCancel:hover {
                background-color: #254467;
                color: #FFFFFF;
            }
        """)

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 16, 18, 16)
        main_layout.setSpacing(12)

        # Encabezado con Icono
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        icon_label = QLabel()
        icon_label.setPixmap(get_lucide_icon("building-2", "#E65A28", 28).pixmap(28, 28))
        header_layout.addWidget(icon_label)

        v_head = QVBoxLayout()
        v_head.setSpacing(2)
        lbl_title = QLabel("INFORMACIÓN DEL PROYECTO")
        lbl_title.setObjectName("dlgHeaderTitle")
        lbl_sub = QLabel("Metadatos generales del cliente, ubicación y membrete oficial HMO")
        lbl_sub.setObjectName("dlgHeaderSubtitle")
        v_head.addWidget(lbl_title)
        v_head.addWidget(lbl_sub)
        header_layout.addLayout(v_head)
        header_layout.addStretch()
        main_layout.addLayout(header_layout)

        # Separador decorativo
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #254467; background-color: #254467; max-height: 1px;")
        main_layout.addWidget(sep)

        # -------------------------------------------------------------
        # Grupo 1: Datos de Cliente y Ubicación
        # -------------------------------------------------------------
        grp_client = QGroupBox("Cliente y Ubicación de la Obra")
        g1 = QGridLayout(grp_client)
        g1.setContentsMargins(12, 14, 12, 12)
        g1.setSpacing(8)

        g1.addWidget(QLabel("Cliente / Empresa:"), 0, 0)
        self.txt_client = QLineEdit()
        self.txt_client.setPlaceholderText("Nombre del cliente o razón social")
        g1.addWidget(self.txt_client, 0, 1)

        g1.addWidget(QLabel("Dirección del Proyecto:"), 1, 0)
        self.txt_address = QLineEdit()
        self.txt_address.setPlaceholderText("Calle, número, parque industrial o colonia")
        g1.addWidget(self.txt_address, 1, 1)

        g1.addWidget(QLabel("Ciudad / Estado / CP:"), 2, 0)
        self.txt_location = QLineEdit()
        self.txt_location.setPlaceholderText("Ciudad, Estado, C.P.")
        g1.addWidget(self.txt_location, 2, 1)

        main_layout.addWidget(grp_client)

        # -------------------------------------------------------------
        # Grupo 2: Identificación del Proyecto
        # -------------------------------------------------------------
        grp_proj = QGroupBox("Identificación y Estado del Proyecto")
        g2 = QGridLayout(grp_proj)
        g2.setContentsMargins(12, 14, 12, 12)
        g2.setSpacing(8)

        g2.addWidget(QLabel("Nombre del Proyecto:"), 0, 0)
        self.txt_project_name = QLineEdit()
        self.txt_project_name.setPlaceholderText("Nombre oficial de la nave o proyecto")
        g2.addWidget(self.txt_project_name, 0, 1)

        g2.addWidget(QLabel("Clave / No. Proyecto:"), 1, 0)
        self.txt_project_no = QLineEdit()
        self.txt_project_no.setPlaceholderText("Ej. PRJ-2026-001 o ##")
        g2.addWidget(self.txt_project_no, 1, 1)

        g2.addWidget(QLabel("Estado de Emisión:"), 2, 0)
        self.cb_status = QComboBox()
        self.cb_status.addItems([
            "PRELIMINARY",
            "NOT RELEASED FOR CONSTRUCTION",
            "RELEASED FOR CONSTRUCTION"
        ])
        g2.addWidget(self.cb_status, 2, 1)

        main_layout.addWidget(grp_proj)

        # -------------------------------------------------------------
        # Grupo 3: Control BIM y Responsables
        # -------------------------------------------------------------
        grp_bim = QGroupBox("Control BIM y Responsables")
        g3 = QGridLayout(grp_bim)
        g3.setContentsMargins(12, 14, 12, 12)
        g3.setSpacing(8)

        g3.addWidget(QLabel("Dibujó / Diseñó:"), 0, 0)
        self.txt_drawn = QLineEdit()
        self.txt_drawn.setPlaceholderText("Autor / Iniciales")
        g3.addWidget(self.txt_drawn, 0, 1)

        g3.addWidget(QLabel("Revisó:"), 1, 0)
        self.txt_checked = QLineEdit()
        self.txt_checked.setPlaceholderText("Coordinador BIM / Verificador")
        g3.addWidget(self.txt_checked, 1, 1)

        g3.addWidget(QLabel("Fecha de Emisión:"), 2, 0)
        self.txt_date = QLineEdit()
        self.txt_date.setPlaceholderText("DD/MM/AAAA o Mes Año")
        g3.addWidget(self.txt_date, 2, 1)

        g3.addWidget(QLabel("Revisión Actual:"), 3, 0)
        self.txt_rev = QLineEdit()
        self.txt_rev.setPlaceholderText("0, A, B...")
        g3.addWidget(self.txt_rev, 3, 1)

        main_layout.addWidget(grp_bim)

        # -------------------------------------------------------------
        # Grupo 4: Sistema Constructivo de Muros (Hasta abajo)
        # -------------------------------------------------------------
        grp_sys = QGroupBox("Sistema Constructivo de Muros Envolventes")
        g4 = QVBoxLayout(grp_sys)
        g4.setContentsMargins(12, 14, 12, 12)
        g4.setSpacing(8)

        lbl_sys_hint = QLabel("Selecciona el sistema constructivo que definirá los muros y modulación:")
        lbl_sys_hint.setStyleSheet("color: #94A3B8; font-size: 10.5px; font-weight: normal;")
        g4.addWidget(lbl_sys_hint)

        sys_cards_layout = QHBoxLayout()
        sys_cards_layout.setSpacing(10)

        self.card_tilt_up = SystemCard(
            sys_id="Tilt up",
            title="Tilt-up",
            subtitle="Muros de concreto colados en sitio",
            icon_str="warehouse",
            theme="dark",
            parent=self
        )
        self.card_tilt_up.clicked.connect(lambda: self._select_wall_system("Tilt up"))
        sys_cards_layout.addWidget(self.card_tilt_up)

        self.card_precast = SystemCard(
            sys_id="Precast",
            title="Precast",
            subtitle="Muros prefabricados modulados",
            icon_str="layers",
            theme="dark",
            parent=self
        )
        self.card_precast.clicked.connect(lambda: self._select_wall_system("Precast"))
        sys_cards_layout.addWidget(self.card_precast)

        self.card_lamina = SystemCard(
            sys_id="Lámina/Panel",
            title="Lámina / Panel",
            subtitle="Lámina engargolada o panel aislado",
            icon_str="panels-top",
            theme="dark",
            parent=self
        )
        self.card_lamina.clicked.connect(lambda: self._select_wall_system("Lámina/Panel"))
        sys_cards_layout.addWidget(self.card_lamina)

        g4.addLayout(sys_cards_layout)
        main_layout.addWidget(grp_sys)

        # -------------------------------------------------------------
        # Botones de Acción
        # -------------------------------------------------------------
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setObjectName("btnCancel")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("  Guardar Cambios")
        btn_save.setObjectName("btnSave")
        btn_save.setIcon(get_lucide_icon("check", "#FFFFFF", 16))
        btn_save.setIconSize(QSize(16, 16))
        btn_save.clicked.connect(self._save_and_accept)
        btn_layout.addWidget(btn_save)

        main_layout.addLayout(btn_layout)

    def _load_data(self):
        """Carga datos desde el modelo warehouse o metadata de lámina."""
        wh = self.warehouse
        md = self.metadata

        # Cliente
        c_name = getattr(wh, 'project_client', None) or (md.client_name if md else "") or "HERMOSILLO & ASOCIADOS"
        self.txt_client.setText(c_name)

        # Dirección
        addr = getattr(wh, 'project_address', None) or (md.location if md else "") or "BLVD. ANTONIO L. RODRÍGUEZ 2100, COL. SANTA MARÍA"
        self.txt_address.setText(addr)

        # Ciudad / Estado / CP
        city = getattr(wh, 'project_city', None) or "MONTERREY, N.L., C.P. 64650"
        self.txt_location.setText(city)

        # Nombre del Proyecto
        p_name = getattr(wh, 'project_name', None) or (md.project_name if md else "") or "NAVE INDUSTRIAL HMO"
        self.txt_project_name.setText(p_name)

        # No. Proyecto
        p_no = getattr(wh, 'project_no', None) or (md.project_no if md else "") or "PRJ-2026-001"
        self.txt_project_no.setText(p_no)

        # Estado
        p_stat = getattr(wh, 'project_status', "NOT RELEASED FOR CONSTRUCTION")
        idx = self.cb_status.findText(p_stat)
        if idx >= 0:
            self.cb_status.setCurrentIndex(idx)

    def _select_wall_system(self, sys_id: str):
        """Actualiza la selección interactiva de los 3 sistemas constructivos."""
        self.selected_wall_system = sys_id
        if hasattr(self, 'card_tilt_up'):
            self.card_tilt_up.set_selected("tilt" in sys_id.lower())
        if hasattr(self, 'card_precast'):
            self.card_precast.set_selected("precast" in sys_id.lower())
        if hasattr(self, 'card_lamina'):
            self.card_lamina.set_selected("lamina" in sys_id.lower() or "panel" in sys_id.lower())

    def _load_data(self):
        """Carga datos desde el modelo warehouse o metadata de lámina."""
        wh = self.warehouse
        md = self.metadata

        # Cliente
        c_name = getattr(wh, 'project_client', None) or (md.client_name if md else "") or "HERMOSILLO & ASOCIADOS"
        self.txt_client.setText(c_name)

        # Dirección
        addr = getattr(wh, 'project_address', None) or (md.location if md else "") or "BLVD. ANTONIO L. RODRÍGUEZ 2100, COL. SANTA MARÍA"
        self.txt_address.setText(addr)

        # Ciudad / Estado / CP
        city = getattr(wh, 'project_city', None) or "MONTERREY, N.L., C.P. 64650"
        self.txt_location.setText(city)

        # Nombre del Proyecto
        p_name = getattr(wh, 'project_name', None) or (md.project_name if md else "") or "NAVE INDUSTRIAL HMO"
        self.txt_project_name.setText(p_name)

        # No. Proyecto
        p_no = getattr(wh, 'project_no', None) or (md.project_no if md else "") or "PRJ-2026-001"
        self.txt_project_no.setText(p_no)

        # Estado
        p_stat = getattr(wh, 'project_status', "NOT RELEASED FOR CONSTRUCTION")
        idx = self.cb_status.findText(p_stat)
        if idx >= 0:
            self.cb_status.setCurrentIndex(idx)

        # Sistema Constructivo (Hasta abajo)
        p_sys = getattr(wh, 'wall_system', "Tilt up") or "Tilt up"
        self._select_wall_system(p_sys)

        # BIM
        drawn = getattr(wh, 'drawn_by', None) or (md.drawn_by if md else "") or "HERMOSILLO BIM"
        self.txt_drawn.setText(drawn)

        checked = getattr(wh, 'checked_by', None) or (md.checked_by if md else "") or "INGENIERÍA HMO"
        self.txt_checked.setText(checked)

        date_val = getattr(wh, 'project_date', None) or (md.date_str if md else "") or datetime.now().strftime("%d/%m/%Y")
        self.txt_date.setText(date_val)

        rev_val = getattr(wh, 'project_revision', None) or (md.revision if md else "") or "0"
        self.txt_rev.setText(rev_val)

    def _save_and_accept(self):
        """Aplica los cambios al warehouse y metadatos."""
        wh = self.warehouse
        md = self.metadata

        client_val = self.txt_client.text().strip().upper()
        addr_val = self.txt_address.text().strip().upper()
        city_val = self.txt_location.text().strip().upper()
        proj_val = self.txt_project_name.text().strip().upper()
        no_val = self.txt_project_no.text().strip().upper()
        status_val = self.cb_status.currentText().strip()
        drawn_val = self.txt_drawn.text().strip().upper()
        checked_val = self.txt_checked.text().strip().upper()
        date_val = self.txt_date.text().strip()
        rev_val = self.txt_rev.text().strip()

        if wh:
            wh.project_name = proj_val
            wh.project_client = client_val
            wh.project_address = addr_val
            wh.project_city = city_val
            wh.project_no = no_val
            wh.project_status = status_val
            old_ws = getattr(wh, 'wall_system', "Tilt up") or "Tilt up"
            new_ws = getattr(self, 'selected_wall_system', "Tilt up")
            wh.wall_system = new_ws
            if ("lam" in new_ws.lower() or "panel" in new_ws.lower()) and not ("lam" in old_ws.lower() or "panel" in old_ws.lower()):
                wh.front_grid_offset = 0.3048
            wh.drawn_by = drawn_val
            wh.checked_by = checked_val
            wh.project_date = date_val
            wh.project_revision = rev_val

        if md:
            md.project_name = proj_val
            md.client_name = client_val
            md.location = f"{addr_val} - {city_val}" if addr_val and city_val else (addr_val or city_val)
            md.project_no = no_val
            md.drawn_by = drawn_val
            md.checked_by = checked_val
            md.date_str = date_val
            md.revision = rev_val

        self.accept()

