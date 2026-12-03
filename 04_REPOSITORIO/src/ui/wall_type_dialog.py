# -*- coding: utf-8 -*-
"""
Diálogo modal corporativo HMO para agregar o editar un Tipo de Muro con Nombre y Espesor.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QDoubleSpinBox, QPushButton, QFrame, QFormLayout, QMessageBox
)
from PyQt6.QtCore import Qt
from src.ui.lucide_icons import get_lucide_icon


class AddWallTypeDialog(QDialog):
    """Diálogo modal para crear un nuevo Tipo de Muro con Nombre y Espesor"""
    def __init__(self, parent=None, default_name="", default_thickness_m=0.20):
        super().__init__(parent)
        self.setWindowTitle("Nuevo Tipo de Muro")
        self.setFixedWidth(430)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setStyleSheet("""
            QDialog {
                background-color: #0E1724;
                color: #BFD1E5;
                font-family: 'Segoe UI', -apple-system, sans-serif;
            }
            QLabel {
                color: #BFD1E5;
                font-size: 12px;
            }
            QLineEdit, QDoubleSpinBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
                min-height: 24px;
            }
            QLineEdit:focus, QDoubleSpinBox:focus {
                border: 1.5px solid #E65A28;
                background-color: #142233;
            }
            QDoubleSpinBox {
                padding-right: 56px;
            }
            QDoubleSpinBox::up-button {
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 28px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
            }
            QDoubleSpinBox::up-button:hover {
                background-color: #E65A28;
                border-color: #E65A28;
            }
            QDoubleSpinBox::down-button {
                subcontrol-origin: border;
                subcontrol-position: center right;
                right: 2px;
                width: 24px;
                height: 24px;
                background-color: #162436;
                border: 1px solid #3F6183;
                border-radius: 4px;
            }
            QDoubleSpinBox::down-button:hover {
                background-color: #E65A28;
                border-color: #E65A28;
            }
            QPushButton {
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 12px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        # Header con icono
        hdr_layout = QHBoxLayout()
        hdr_layout.setSpacing(12)
        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_icon("brick-wall", "#E65A28", 24).pixmap(24, 24))
        hdr_layout.addWidget(lbl_icon, stretch=0)

        v_titles = QVBoxLayout()
        v_titles.setSpacing(2)
        lbl_t1 = QLabel("AGREGAR NUEVO TIPO DE MURO")
        lbl_t1.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 13px; letter-spacing: 0.5px;")
        lbl_t2 = QLabel("Ingresa el nombre de la familia y el espesor nominal del muro.")
        lbl_t2.setStyleSheet("color: #89A4C7; font-size: 11px;")
        lbl_t2.setWordWrap(True)
        v_titles.addWidget(lbl_t1)
        v_titles.addWidget(lbl_t2)
        hdr_layout.addLayout(v_titles, stretch=1)
        layout.addLayout(hdr_layout)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #254467; background-color: #254467; max-height: 1px;")
        layout.addWidget(sep)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setVerticalSpacing(10)

        # Nombre del tipo
        self.txt_name = QLineEdit()
        self.txt_name.setText(default_name)
        self.txt_name.setPlaceholderText('Ej: HMO_MURO_TILT_UP_25cm o Basic Wall: HMO_TILT UP_10"')
        form.addRow("Nombre del Tipo de Muro:", self.txt_name)

        # Espesor
        self.sp_thickness = QDoubleSpinBox()
        self.sp_thickness.setRange(0.02, 1.50)
        self.sp_thickness.setDecimals(3)
        self.sp_thickness.setSingleStep(0.01)
        self.sp_thickness.setValue(default_thickness_m)
        self.sp_thickness.setSuffix(" m")

        # Conversión en tiempo real
        self.lbl_conv = QLabel()
        self.lbl_conv.setStyleSheet("color: #E65A28; font-size: 11px; font-weight: 600;")

        def _update_conv(val):
            cm = val * 100.0
            inch = val / 0.0254
            self.lbl_conv.setText(f"Equivalente: {cm:.1f} cm  |  {inch:.2f}\"")

        self.sp_thickness.valueChanged.connect(_update_conv)
        _update_conv(default_thickness_m)

        v_thick = QVBoxLayout()
        v_thick.setSpacing(4)
        v_thick.addWidget(self.sp_thickness)
        v_thick.addWidget(self.lbl_conv)
        form.addRow("Espesor del Muro:", v_thick)

        layout.addLayout(form)

        # Botones Cancelar / Guardar
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #18283A;
                color: #BFD1E5;
                border: 1px solid #3F6183;
            }
            QPushButton:hover {
                background-color: #254467;
                color: #FFFFFF;
            }
        """)
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton(" Guardar Tipo de Muro")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setIcon(get_lucide_icon("check", "#FFFFFF", 14))
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 1px solid #E65A28;
            }
            QPushButton:hover {
                background-color: #F97316;
            }
        """)
        btn_save.clicked.connect(self._validate_and_accept)

        btn_layout.addWidget(btn_cancel)
        btn_layout.addWidget(btn_save)
        layout.addLayout(btn_layout)

    def _validate_and_accept(self):
        name = self.txt_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Nombre Requerido", "Por favor ingresa un nombre para el nuevo tipo de muro.")
            self.txt_name.setFocus()
            return
        self.accept()

    def get_data(self):
        return self.txt_name.text().strip(), round(self.sp_thickness.value(), 4)
