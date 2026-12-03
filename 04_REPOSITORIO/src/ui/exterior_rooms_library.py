"""
Módulo: exterior_rooms_library.py
Barra de herramientas lateral derecha con la Biblioteca de Cuartos y Firme Exteriores:
1. Cuarto de bombas (SCI)
2. Cuarto de bombas (HID)
3. Cuarto de residuos
4. Caseta
5. Plataforma tanque SCI (Firme circular con diámetro configurable)

Cada elemento permite editar sus dimensiones antes de arrastrar o insertar en la Planta 2D.
"""

import math
import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QLineEdit,
    QScrollArea, QFrame, QPushButton, QSizePolicy, QApplication, QFormLayout
)
from PyQt6.QtCore import Qt, QSize, QPoint, pyqtSignal, QMimeData
from PyQt6.QtGui import QDrag, QPixmap, QPainter, QColor, QFont, QPen, QBrush
from src.ui.lucide_icons import get_lucide_icon
from src.models.config_manager import load_disciplines_config

# Catálogo exclusivo de 5 elementos exteriores requeridos

# Sincronizar colores por defecto con configuraciones guardadas
try:
    _saved_cfg = load_disciplines_config()
    _saved_colors = _saved_cfg.get("exteriores", {})
    for _elem in DEFAULT_EXTERIOR_ELEMENTS:
        _tid = _elem.get("type_id")
        if _tid in _saved_colors:
            _elem["color"] = _saved_colors[_tid]
except Exception:
    pass

DEFAULT_EXTERIOR_ELEMENTS = [
    {
        "type_id": "cuarto_general",
        "name": "Cuarto general",
        "shape": "rectangle",
        "allow_custom_name": True,
        "width_m": 6.00,
        "length_m": 4.00,
        "height_m": 3.50,
        "color": "#10B981",
        "icon": "box",
        "wall_thickness": 0.15,
        "badge_text": "Cuarto Exterior (Personalizable)",
        "description": "Cuarto exterior con nombre y dimensiones configurables."
    },
    {
        "type_id": "cuarto_bombas_sci",
        "name": "Cuarto de bombas (SCI)",
        "shape": "rectangle",
        "width_m": 10.00,
        "length_m": 6.00,
        "height_m": 4.50,
        "color": "#EF4444",
        "icon": "flame",
        "wall_thickness": 0.20,
        "badge_text": "Cuarto Exterior (Muros)",
        "description": "Bombas contra incendio, manifold y tablero normativo."
    },
    {
        "type_id": "cuarto_bombas_hid",
        "name": "Cuarto de bombas (HID)",
        "shape": "rectangle",
        "width_m": 6.00,
        "length_m": 4.00,
        "height_m": 3.50,
        "color": "#0284C7",
        "icon": "droplets",
        "wall_thickness": 0.15,
        "badge_text": "Cuarto Exterior (Muros)",
        "description": "Sistema hidroneumático, suavizadores y red de agua potable."
    },
    {
        "type_id": "cuarto_residuos",
        "name": "Cuarto de residuos",
        "shape": "rectangle",
        "width_m": 8.00,
        "length_m": 5.00,
        "height_m": 3.20,
        "color": "#F97316",
        "icon": "trash-2",
        "wall_thickness": 0.20,
        "badge_text": "Cuarto Exterior (Muros)",
        "description": "Almacén temporal de residuos peligrosos y especiales."
    },
    {
        "type_id": "caseta",
        "name": "Caseta",
        "shape": "rectangle",
        "width_m": 3.00,
        "length_m": 2.50,
        "height_m": 2.80,
        "color": "#38BDF8",
        "icon": "shield",
        "wall_thickness": 0.15,
        "badge_text": "Cuarto Exterior (Muros)",
        "description": "Caseta de vigilancia y control de acceso vehicular/peatonal."
    },
    {
        "type_id": "plataforma_tanque_sci",
        "name": "Plataforma tanque SCI",
        "shape": "circle",
        "is_slab": True,
        "diameter_m": 12.00,
        "slab_thickness": 0.35,
        "color": "#DC2626",
        "icon": "circle-dot",
        "badge_text": "Firme / Plataforma Circular",
        "description": "Firme circular de concreto armado para soporte de tanque SCI."
    }
]


class RoomCardWidget(QFrame):
    """
    Tarjeta individual que permite editar las dimensiones del cuarto o firme
    antes de insertarlo o arrastrarlo hacia la planta.
    """
    placement_clicked = pyqtSignal(dict)

    def __init__(self, template_data: dict, parent=None):
        super().__init__(parent)
        self.template_data = dict(template_data)
        self.shape = self.template_data.get("shape", "rectangle")
        self._drag_start_pos = None

        self.setObjectName("RoomCard")
        self.setStyleSheet("""
            QFrame#RoomCard {
                background-color: #18283A;
                border: 1px solid #254467;
                border-radius: 8px;
                padding: 4px;
            }
            QFrame#RoomCard:hover {
                background-color: #1E334D;
                border: 1.5px solid #E65A28;
            }
            QLabel {
                background: transparent;
            }
            QDoubleSpinBox {
                background-color: #101A26;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 11px;
                font-weight: 600;
                min-height: 22px;
            }
            QDoubleSpinBox:focus {
                border: 1.5px solid #E65A28;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # 1. Cabecera (Icono + Título + Badge de tipo)
        header_layout = QHBoxLayout()
        header_layout.setSpacing(6)

        self.icon_lbl = QLabel()
        col = self.template_data.get("color", "#38BDF8")
        icon_name = self.template_data.get("icon", "box")
        self.icon_lbl.setPixmap(get_lucide_icon(icon_name, col, 18).pixmap(18, 18))
        header_layout.addWidget(self.icon_lbl)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(1)

        self.title_lbl = QLabel(self.template_data.get("name", "Exterior"))
        self.title_lbl.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 11px;")
        self.title_lbl.setWordWrap(True)
        title_vbox.addWidget(self.title_lbl)

        badge_lbl = QLabel(self.template_data.get("badge_text", ""))
        badge_color = "#DC2626" if self.shape == "circle" else "#89A4C7"
        badge_lbl.setStyleSheet(f"color: {badge_color}; font-size: 9px; font-weight: 600;")
        title_vbox.addWidget(badge_lbl)

        header_layout.addLayout(title_vbox, stretch=1)
        layout.addLayout(header_layout)

        # 2. Descripción breve
        desc_lbl = QLabel(self.template_data.get("description", ""))
        desc_lbl.setStyleSheet("color: #89A4C7; font-size: 9px; line-height: 12px;")
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)

        # 3. Controles editables de dimensiones antes de insertar
        dim_box = QFrame()
        dim_box.setStyleSheet("background-color: #121E2C; border-radius: 6px; padding: 4px; border: 1px solid #1E293B;")
        dim_box_layout = QVBoxLayout(dim_box)
        dim_box_layout.setContentsMargins(6, 6, 6, 6)
        dim_box_layout.setSpacing(4)

        if self.template_data.get("allow_custom_name", False):
            row_n = QHBoxLayout()
            row_n.setSpacing(8)
            lbl_n = QLabel("Nombre:")
            lbl_n.setFixedWidth(68)
            lbl_n.setStyleSheet("color: #CBD5E1; font-size: 10px; font-weight: 600;")
            row_n.addWidget(lbl_n)

            self.txt_custom_name = QLineEdit()
            self.txt_custom_name.setPlaceholderText("Nombre del cuarto...")
            self.txt_custom_name.setText(self.template_data.get("name", "Cuarto general"))
            self.txt_custom_name.setStyleSheet("""
                QLineEdit {
                    background-color: #101A26;
                    color: #FFFFFF;
                    border: 1px solid #3F6183;
                    border-radius: 4px;
                    padding: 2px 6px;
                    font-size: 11px;
                    font-weight: 600;
                    min-height: 22px;
                }
                QLineEdit:focus {
                    border: 1.5px solid #E65A28;
                }
            """)
            self.txt_custom_name.textChanged.connect(self._on_name_changed)
            row_n.addWidget(self.txt_custom_name, stretch=1)
            dim_box_layout.addLayout(row_n)

        if self.shape == "circle":
            # Para Plataforma Tanque SCI: Diámetro editable
            row_d = QHBoxLayout()
            row_d.setSpacing(8)
            lbl_d = QLabel("Diámetro (Ø):")
            lbl_d.setStyleSheet("color: #CBD5E1; font-size: 10px; font-weight: 600;")
            row_d.addWidget(lbl_d)

            self.sp_diameter = QDoubleSpinBox()
            self.sp_diameter.setRange(2.0, 50.0)
            self.sp_diameter.setSingleStep(0.5)
            self.sp_diameter.setDecimals(2)
            self.sp_diameter.setSuffix(" m")
            self.sp_diameter.setValue(float(self.template_data.get("diameter_m", 12.0)))
            self.sp_diameter.valueChanged.connect(self._on_dim_changed)
            row_d.addWidget(self.sp_diameter, stretch=1)
            dim_box_layout.addLayout(row_d)

        else:
            # Para cuartos rectangulares: Ancho y Largo en dos filas limpias y espaciosas
            row_w = QHBoxLayout()
            row_w.setSpacing(8)
            lbl_w = QLabel("Ancho (m):")
            lbl_w.setFixedWidth(68)
            lbl_w.setStyleSheet("color: #CBD5E1; font-size: 10px; font-weight: 600;")
            row_w.addWidget(lbl_w)

            self.sp_width = QDoubleSpinBox()
            self.sp_width.setRange(1.0, 60.0)
            self.sp_width.setSingleStep(0.5)
            self.sp_width.setDecimals(2)
            self.sp_width.setSuffix(" m")
            self.sp_width.setValue(float(self.template_data.get("width_m", 6.0)))
            self.sp_width.valueChanged.connect(self._on_dim_changed)
            row_w.addWidget(self.sp_width, stretch=1)
            dim_box_layout.addLayout(row_w)

            row_l = QHBoxLayout()
            row_l.setSpacing(8)
            lbl_l = QLabel("Largo (m):")
            lbl_l.setFixedWidth(68)
            lbl_l.setStyleSheet("color: #CBD5E1; font-size: 10px; font-weight: 600;")
            row_l.addWidget(lbl_l)

            self.sp_length = QDoubleSpinBox()
            self.sp_length.setRange(1.0, 60.0)
            self.sp_length.setSingleStep(0.5)
            self.sp_length.setDecimals(2)
            self.sp_length.setSuffix(" m")
            self.sp_length.setValue(float(self.template_data.get("length_m", 4.0)))
            self.sp_length.valueChanged.connect(self._on_dim_changed)
            row_l.addWidget(self.sp_length, stretch=1)
            dim_box_layout.addLayout(row_l)

        # Indicador de Área resultante
        self.lbl_area_calc = QLabel()
        self.lbl_area_calc.setStyleSheet("color: #10B981; font-size: 10px; font-weight: bold; padding-top: 2px;")
        self._update_area_display()
        dim_box_layout.addWidget(self.lbl_area_calc)

        layout.addWidget(dim_box)

        # 4. Barra de acción (Arrastrar o Clic para Insertar)
        action_layout = QHBoxLayout()
        action_layout.setSpacing(6)

        drag_area = QFrame()
        drag_area.setCursor(Qt.CursorShape.OpenHandCursor)
        drag_area.setStyleSheet("background: transparent;")
        da_layout = QHBoxLayout(drag_area)
        da_layout.setContentsMargins(0, 0, 0, 0)
        da_layout.setSpacing(4)
        grip_icon = QLabel()
        grip_icon.setPixmap(get_lucide_icon("grip-vertical", "#64748B", 14).pixmap(14, 14))
        da_layout.addWidget(grip_icon)
        drag_hint = QLabel("Arrastrar al plano")
        drag_hint.setStyleSheet("color: #89A4C7; font-size: 9px; font-style: italic;")
        da_layout.addWidget(drag_hint)
        action_layout.addWidget(drag_area, stretch=1)

        btn_insert = QPushButton(" Insertar")
        btn_insert.setIcon(get_lucide_icon("plus", "#FFFFFF", 12))
        btn_insert.setIconSize(QSize(12, 12))
        btn_insert.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_insert.setStyleSheet("""
            QPushButton {
                background-color: #254467;
                color: #FFFFFF;
                border: 1px solid #3F6183;
                border-radius: 4px;
                padding: 3px 10px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E65A28;
                border-color: #FF6E38;
            }
        """)
        btn_insert.clicked.connect(self._on_insert_clicked)
        action_layout.addWidget(btn_insert)

        layout.addLayout(action_layout)

    def update_color(self, hex_color: str):
        """Actualiza el color asignado a la tarjeta y su icono"""
        self.template_data["color"] = hex_color
        icon_name = self.template_data.get("icon", "box")
        if hasattr(self, 'icon_lbl') and self.icon_lbl:
            self.icon_lbl.setPixmap(get_lucide_icon(icon_name, hex_color, 18).pixmap(18, 18))

    def _on_name_changed(self, text: str):
        val = text.strip() if text.strip() else "Cuarto general"
        if hasattr(self, 'title_lbl'):
            self.title_lbl.setText(val)

    def _on_dim_changed(self):
        self._update_area_display()

    def _update_area_display(self):
        data = self.get_current_element_data()
        if self.shape == "circle":
            diam = data["diameter_m"]
            area = math.pi * (diam / 2.0) ** 2
            self.lbl_area_calc.setText(f"⬛ Firme: Ø {diam:.2f} m  |  {area:.1f} m²")
        else:
            w = data["width_m"]
            l = data["length_m"]
            area = w * l
            self.lbl_area_calc.setText(f"⬛ Dimensiones: {w:.2f} × {l:.2f} m  |  {area:.1f} m²")

    def get_current_element_data(self) -> dict:
        """Devuelve los datos del elemento con las dimensiones actuales editadas por el usuario"""
        data = dict(self.template_data)
        if hasattr(self, 'txt_custom_name') and self.txt_custom_name:
            val = self.txt_custom_name.text().strip()
            data["name"] = val if val else "Cuarto general"
        if self.shape == "circle":
            diam = round(self.sp_diameter.value(), 2)
            data["diameter_m"] = diam
            data["width_m"] = diam
            data["length_m"] = diam
            data["area_m2"] = round(math.pi * (diam / 2.0) ** 2, 2)
        else:
            w = round(self.sp_width.value(), 2)
            l = round(self.sp_length.value(), 2)
            data["width_m"] = w
            data["length_m"] = l
            data["area_m2"] = round(w * l, 2)
        return data

    def _on_insert_clicked(self):
        data = self.get_current_element_data()
        self.placement_clicked.emit(data)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.MouseButton.LeftButton) or not self._drag_start_pos:
            return super().mouseMoveEvent(event)

        dist = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
        if dist < QApplication.startDragDistance():
            return super().mouseMoveEvent(event)

        # Iniciar operación Drag & Drop con las dimensiones actualmente configuradas
        room_data = self.get_current_element_data()
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-exterior-room", json.dumps(room_data).encode("utf-8"))
        drag.setMimeData(mime)

        # Crear Pixmap flotante
        pixmap = QPixmap(190, 52)
        pixmap.fill(QColor(0, 0, 0, 0))
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QBrush(QColor(24, 40, 58, 225)))
        p.setPen(QPen(QColor("#E65A28"), 1.5))
        p.drawRoundedRect(1, 1, 188, 50, 6, 6)

        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        name = room_data.get("name", "Exterior")
        if len(name) > 22:
            name = name[:20] + "..."
        p.drawText(8, 20, name)

        p.setPen(QColor("#38BDF8") if self.shape != "circle" else QColor("#DC2626"))
        p.setFont(QFont("Segoe UI", 8))
        if self.shape == "circle":
            diam = room_data.get("diameter_m", 12.0)
            area = room_data.get("area_m2", 0.0)
            p.drawText(8, 38, f"Firme Ø {diam:.2f} m ({area:.1f} m²)")
        else:
            w = room_data.get("width_m", 0.0)
            l = room_data.get("length_m", 0.0)
            area = room_data.get("area_m2", 0.0)
            p.drawText(8, 38, f"{w:.1f} × {l:.1f} m ({area:.1f} m²)")
        p.end()

        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(95, 26))
        drag.exec(Qt.DropAction.CopyAction)
        self._drag_start_pos = None


class ExteriorRoomsLibraryWidget(QFrame):
    """
    Panel / Barra de herramientas lateral derecha que aloja la biblioteca
    exclusiva de los 5 elementos exteriores requeridos.
    """
    room_placement_requested = pyqtSignal(dict)
    close_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ExteriorRoomsLibrary")
        self.setFixedWidth(310)
        self.setStyleSheet("""
            QFrame#ExteriorRoomsLibrary {
                background-color: #121E2C;
                border-left: 2px solid #254467;
            }
            QLabel {
                background: transparent;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 1. Encabezado de la barra con botón de cierre
        header_bar = QHBoxLayout()
        header_bar.setSpacing(6)

        title_icon = QLabel()
        title_icon.setPixmap(get_lucide_icon("building-2", "#E65A28", 18).pixmap(18, 18))
        header_bar.addWidget(title_icon)

        title_lbl = QLabel("CUARTOS EXTERIORES")
        title_lbl.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 12px; letter-spacing: 0.5px;")
        header_bar.addWidget(title_lbl, stretch=1)

        btn_close = QPushButton()
        btn_close.setIcon(get_lucide_icon("x", "#89A4C7", 14))
        btn_close.setIconSize(QSize(14, 14))
        btn_close.setFixedSize(22, 22)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setToolTip("Ocultar biblioteca")
        btn_close.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #89A4C7;
                border: none;
                font-weight: bold;
                font-size: 13px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #E65A28;
                color: #FFFFFF;
            }
        """)
        btn_close.clicked.connect(self.close_requested.emit)
        header_bar.addWidget(btn_close)

        layout.addLayout(header_bar)

        # Subtítulo explicativo
        sub_lbl = QLabel("Configure las medidas del cuarto o diámetro del firme y arrástrelo hacia la planta o use '+ Insertar'.")
        sub_lbl.setStyleSheet("color: #89A4C7; font-size: 10px; line-height: 13px;")
        sub_lbl.setWordWrap(True)
        layout.addWidget(sub_lbl)

        # 2. Área con scroll de las 5 tarjetas
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.cards_layout = QVBoxLayout(self.scroll_content)
        self.cards_layout.setContentsMargins(0, 0, 4, 0)
        self.cards_layout.setSpacing(8)

        self.card_widgets = []
        for elem in DEFAULT_EXTERIOR_ELEMENTS:
            card = RoomCardWidget(elem)
            card.placement_clicked.connect(self.room_placement_requested.emit)
            self.cards_layout.addWidget(card)
            self.card_widgets.append(card)

        self.cards_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_content)
        layout.addWidget(self.scroll_area, stretch=1)

        # 3. Pie con conteo
        footer = QFrame()
        footer.setStyleSheet("background-color: #101A26; border-radius: 6px; padding: 6px;")
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(6, 4, 6, 4)
        self.lbl_count = QLabel(f"{len(DEFAULT_EXTERIOR_ELEMENTS)} modelos (5 cuartos, 1 plataforma)")
        self.lbl_count.setStyleSheet("color: #64748B; font-size: 10px; font-weight: 600;")
        f_layout.addWidget(self.lbl_count)
        layout.addWidget(footer)


    def update_colors(self, colors: dict):
        """Actualiza los colores de todas las tarjetas y el catálogo global"""
        for card in self.card_widgets:
            tid = card.template_data.get("type_id")
            if tid in colors:
                card.update_color(colors[tid])
        for elem in DEFAULT_EXTERIOR_ELEMENTS:
            tid = elem.get("type_id")
            if tid in colors:
                elem["color"] = colors[tid]
