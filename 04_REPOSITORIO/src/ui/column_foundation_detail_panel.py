"""
Módulo de visualización en corte y ficha técnica de columna con su cimentación.
Se abre como panel desplegable lateral derecho cuando el usuario selecciona
una columna o cimentación en la vista de Cimentación.
"""

from typing import Dict, Any, Optional
from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QSize, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPolygonF, QFontMetrics
)
from src.ui.lucide_icons import get_lucide_icon


class FoundationSectionCanvas(QWidget):
    """
    Lienzo gráfico de dibujo vectorial en corte arquitectónico/estructural
    de la columna seleccionada con su pedestal (dado) y zapata / pilotes.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.col_data: Optional[Dict[str, Any]] = None
        self.fdn_cfg: Optional[Dict[str, Any]] = None
        self.warehouse = None

    def set_data(self, col_data: Optional[Dict[str, Any]], fdn_cfg: Optional[Dict[str, Any]], warehouse=None):
        self.col_data = col_data
        self.fdn_cfg = fdn_cfg
        self.warehouse = warehouse
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        rect = self.rect()
        w = rect.width()
        h = rect.height()

        # Fondo del lienzo tipo plano técnico oscuro
        painter.fillRect(rect, QColor("#0A111A"))

        # Rejilla sutil técnica de fondo
        grid_pen = QPen(QColor("#162334"), 0.8, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        grid_step = 25
        for x in range(0, w, grid_step):
            painter.drawLine(x, 0, x, h)
        for y in range(0, h, grid_step):
            painter.drawLine(0, y, w, y)

        if not self.col_data or not self.fdn_cfg:
            painter.setPen(QColor("#64748B"))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Medium))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Selecciona una columna en planta\npara ver el corte de detalle")
            return

        cfg = self.fdn_cfg
        ftype = cfg.get("type", "isolated")
        b_width = float(cfg.get("width_b", cfg.get("width", 2.50)))
        b_depth = float(cfg.get("depth_h", cfg.get("depth", 0.60)))
        elevation_z = float(cfg.get("elevation", -1.50))
        has_pedestal = cfg.get("has_pedestal", True)
        ped_w = float(cfg.get("pedestal_width", 0.60)) if has_pedestal else 0.40
        ped_h = float(cfg.get("pedestal_height", 0.90)) if has_pedestal else 0.0

        # Escala visual para que el corte quepa cómodamente en el lienzo
        # Espacio vertical: Columna (arriba), NPT (cerca del tercio superior),
        # Pedestal (abajo de NPT), Zapata (al fondo).
        cx = w / 2.0
        npt_y = h * 0.36  # Línea de nivel de piso terminado (NPT 0.00)

        # Escala: 1 metro = N píxeles
        scale_m = min(w / max(4.0, b_width * 1.5), (h * 0.55) / max(1.5, abs(elevation_z) + 0.5))
        scale_m = max(28.0, min(55.0, scale_m))

        # 1. EJE ESTRUCTURAL VERTICAL (Centerline)
        axis_pen = QPen(QColor("#EF4444"), 1.0, Qt.PenStyle.DashDotLine)
        painter.setPen(axis_pen)
        painter.drawLine(QPointF(cx, 15), QPointF(cx, h - 15))

        # Burbuja de Eje superior
        col_id = self.col_data.get("id", "COL")
        bubble_y = 20
        bubble_r = 13
        painter.setPen(QPen(QColor("#EF4444"), 1.5))
        painter.setBrush(QBrush(QColor("#1E293B")))
        painter.drawEllipse(QPointF(cx, bubble_y), bubble_r, bubble_r)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(cx - bubble_r, bubble_y - bubble_r, bubble_r * 2, bubble_r * 2),
                         Qt.AlignmentFlag.AlignCenter, col_id)

        # 2. TERRENO NATURAL Y N.P.T. ±0.00 m
        ground_pen = QPen(QColor("#10B981"), 1.5, Qt.PenStyle.DashLine)
        painter.setPen(ground_pen)
        painter.drawLine(QPointF(15, npt_y), QPointF(w - 15, npt_y))

        # Etiqueta N.P.T.
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        painter.setPen(QColor("#10B981"))
        painter.drawText(QPointF(20, npt_y - 6), "N.P.T. ±0.00 m")

        # Firme de concreto (Losa 15cm)
        slab_thick_px = max(6.0, 0.15 * scale_m)
        slab_rect_left = QRectF(15, npt_y, (cx - ped_w * scale_m / 2.0) - 15, slab_thick_px)
        slab_rect_right = QRectF(cx + ped_w * scale_m / 2.0, npt_y, (w - 15) - (cx + ped_w * scale_m / 2.0), slab_thick_px)
        painter.setPen(QPen(QColor("#475569"), 1.0))
        painter.setBrush(QBrush(QColor(148, 163, 184, 45)))
        painter.drawRect(slab_rect_left)
        painter.drawRect(slab_rect_right)

        # 3. ZAPATA AISLADA O CABEZAL DE PILOTES
        # Desplante de la zapata (base)
        bot_z_m = abs(elevation_z)
        bot_y = npt_y + bot_z_m * scale_m
        zapata_h_px = b_depth * scale_m
        top_zapata_y = bot_y - zapata_h_px
        zapata_w_px = b_width * scale_m

        if ftype == "piles":
            # Cabezal de pilotes
            cap_w_px = float(cfg.get("cap_width", 2.20)) * scale_m
            cap_h_px = float(cfg.get("cap_depth", 0.80)) * scale_m
            top_cap_y = bot_y - cap_h_px
            rect_cap = QRectF(cx - cap_w_px / 2.0, top_cap_y, cap_w_px, cap_h_px)

            painter.setPen(QPen(QColor("#38BDF8"), 1.8))
            painter.setBrush(QBrush(QColor(14, 165, 233, 40)))
            painter.drawRect(rect_cap)

            # Pilotes bajando
            pile_d_px = max(8.0, float(cfg.get("pile_diameter", 0.60)) * scale_m)
            pile_off = cap_w_px * 0.28
            for px_pos in [cx - pile_off, cx + pile_off]:
                pile_rect = QRectF(px_pos - pile_d_px / 2.0, bot_y, pile_d_px, h - bot_y - 8)
                painter.setPen(QPen(QColor("#0284C7"), 1.5, Qt.PenStyle.DashLine))
                painter.setBrush(QBrush(QColor(3, 105, 161, 35)))
                painter.drawRect(pile_rect)
        else:
            # Zapata Aislada Sólida
            rect_zap = QRectF(cx - zapata_w_px / 2.0, top_zapata_y, zapata_w_px, zapata_h_px)

            # Plantilla de concreto pobre (5cm)
            plantilla_h = max(3.0, 0.05 * scale_m)
            rect_plantilla = QRectF(cx - (zapata_w_px + 8) / 2.0, bot_y, zapata_w_px + 8, plantilla_h)
            painter.setPen(QPen(QColor("#64748B"), 0.8, Qt.PenStyle.DotLine))
            painter.setBrush(QBrush(QColor(71, 85, 105, 50)))
            painter.drawRect(rect_plantilla)

            # Cuerpo de la zapata
            painter.setPen(QPen(QColor("#E65A28"), 2.0))
            painter.setBrush(QBrush(QColor(230, 90, 40, 45)))
            painter.drawRect(rect_zap)

            # Hachurado simbólico de concreto armado
            hatch_pen = QPen(QColor("#F97316"), 0.8, Qt.PenStyle.SolidLine)
            painter.setPen(hatch_pen)
            step_hatch = 18
            for d in range(int(cx - zapata_w_px / 2.0) + 10, int(cx + zapata_w_px / 2.0), step_hatch):
                painter.drawLine(d, int(bot_y), min(int(cx + zapata_w_px / 2.0), d + 12), int(top_zapata_y))

        # 4. PEDESTAL / DADO DE CONCRETO
        ped_w_px = ped_w * scale_m
        top_ped_y = max(npt_y - (0.10 * scale_m), top_zapata_y - (ped_h * scale_m) if has_pedestal else top_zapata_y)
        ped_h_real_px = top_zapata_y - top_ped_y
        rect_ped = QRectF(cx - ped_w_px / 2.0, top_ped_y, ped_w_px, ped_h_real_px)

        painter.setPen(QPen(QColor("#0284C7"), 1.8))
        painter.setBrush(QBrush(QColor(2, 132, 199, 45)))
        painter.drawRect(rect_ped)

        # 5. COLUMNA ESTRUCTURAL (METÁLICA / PREFABRICADA)
        # Nivel superior de dado hacia arriba
        col_w_px = max(10.0, 0.40 * scale_m)
        col_h_px = top_ped_y - (bubble_y + bubble_r + 10)
        if col_h_px > 10:
            rect_col = QRectF(cx - col_w_px / 2.0, top_ped_y - col_h_px, col_w_px, col_h_px)

            # Placa Base
            plate_w_px = ped_w_px * 0.85
            plate_h_px = max(4.0, 0.04 * scale_m)
            rect_plate = QRectF(cx - plate_w_px / 2.0, top_ped_y - plate_h_px, plate_w_px, plate_h_px)
            painter.setPen(QPen(QColor("#CBD5E1"), 1.2))
            painter.setBrush(QBrush(QColor("#334155")))
            painter.drawRect(rect_plate)

            # Fuste de columna
            painter.setPen(QPen(QColor("#38BDF8"), 1.8))
            painter.setBrush(QBrush(QColor(56, 189, 248, 60)))
            painter.drawRect(rect_col)

            # Patines de columna (detalle tipo IPR)
            flange_w = max(2.5, col_w_px * 0.18)
            painter.fillRect(QRectF(cx - col_w_px / 2.0, top_ped_y - col_h_px, flange_w, col_h_px), QColor("#0284C7"))
            painter.fillRect(QRectF(cx + col_w_px / 2.0 - flange_w, top_ped_y - col_h_px, flange_w, col_h_px), QColor("#0284C7"))

        # 6. COTAS DE DETALLE (DIMENSIONES)
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Medium))
        dim_pen = QPen(QColor("#94A3B8"), 1.0)
        painter.setPen(dim_pen)

        # Cota inferior de ancho de zapata B
        dim_y = bot_y + 16
        if dim_y < h - 5:
            painter.drawLine(QPointF(cx - zapata_w_px / 2.0, dim_y), QPointF(cx + zapata_w_px / 2.0, dim_y))
            painter.drawLine(QPointF(cx - zapata_w_px / 2.0, dim_y - 3), QPointF(cx - zapata_w_px / 2.0, dim_y + 3))
            painter.drawLine(QPointF(cx + zapata_w_px / 2.0, dim_y - 3), QPointF(cx + zapata_w_px / 2.0, dim_y + 3))
            painter.setPen(QColor("#F1F5F9"))
            painter.drawText(QRectF(cx - 50, dim_y + 1, 100, 14), Qt.AlignmentFlag.AlignCenter, f"B = {b_width:.2f} m")

        # Cota lateral de nivel de desplante N.D.
        dim_x = cx + zapata_w_px / 2.0 + 14
        if dim_x < w - 40:
            painter.setPen(QPen(QColor("#E65A28"), 1.0, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(cx + zapata_w_px / 2.0, bot_y), QPointF(dim_x + 15, bot_y))
            painter.setPen(QColor("#F97316"))
            painter.drawText(QPointF(dim_x - 5, bot_y - 4), f"N.D. {elevation_z:.2f} m")

        # Cota de peralte H
        if dim_x < w - 20:
            painter.setPen(dim_pen)
            painter.drawLine(QPointF(dim_x, top_zapata_y), QPointF(dim_x, bot_y))
            painter.drawLine(QPointF(dim_x - 3, top_zapata_y), QPointF(dim_x + 3, top_zapata_y))
            painter.drawLine(QPointF(dim_x - 3, bot_y), QPointF(dim_x + 3, bot_y))
            painter.setPen(QColor("#CBD5E1"))
            painter.drawText(QPointF(dim_x + 4, (top_zapata_y + bot_y) / 2.0 + 3), f"H={b_depth:.2f}m")


class ColumnFoundationDetailPanel(QFrame):
    """
    Panel lateral derecho desplegable (Drawer) para inspeccionar la composición
    estructural en corte y ficha técnica de la columna seleccionada.
    """
    close_requested = pyqtSignal()
    model_column_requested = pyqtSignal(str)

    def __init__(self, warehouse=None, parent=None):
        super().__init__(parent)
        self.warehouse = warehouse
        self.current_col_id: Optional[str] = None
        self.setObjectName("ColumnFoundationDetailPanel")
        self.setFixedWidth(340)
        self.setStyleSheet("""
            QFrame#ColumnFoundationDetailPanel {
                background-color: #0F172A;
                border-left: 2px solid #254467;
            }
            QLabel {
                background: transparent;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 1. ENCABEZADO CON BOTÓN DE CIERRE
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        lbl_icon = QLabel()
        lbl_icon.setPixmap(get_lucide_icon("layers", "#E65A28", 18).pixmap(18, 18))
        header_layout.addWidget(lbl_icon)

        title_lbl = QLabel("CORTE DE CIMENTACIÓN")
        title_lbl.setStyleSheet("color: #FFFFFF; font-weight: bold; font-size: 12px; letter-spacing: 0.5px;")
        header_layout.addWidget(title_lbl, stretch=1)

        self.btn_close = QPushButton()
        self.btn_close.setIcon(get_lucide_icon("x", "#94A3B8", 14))
        self.btn_close.setIconSize(QSize(14, 14))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setToolTip("Cerrar corte de cimentación")
        self.btn_close.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #94A3B8;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #FFFFFF;
            }
        """)
        self.btn_close.clicked.connect(self._on_close_clicked)
        header_layout.addWidget(self.btn_close)
        layout.addLayout(header_layout)

        # 2. BADGE DE COLUMNA SELECCIONADA
        self.badge_card = QFrame()
        self.badge_card.setStyleSheet("background-color: #18283A; border: 1px solid #254467; border-radius: 8px; padding: 6px;")
        vb_badge = QVBoxLayout(self.badge_card)
        vb_badge.setContentsMargins(6, 4, 6, 4)
        vb_badge.setSpacing(2)

        hb_top_badge = QHBoxLayout()
        self.lbl_col_tag = QLabel("COLUMNA: --")
        self.lbl_col_tag.setStyleSheet("color: #F97316; font-weight: bold; font-size: 13px;")
        hb_top_badge.addWidget(self.lbl_col_tag)

        self.lbl_status_pill = QLabel("🟢 Modelada")
        self.lbl_status_pill.setStyleSheet("color: #10B981; font-weight: bold; font-size: 10px; background-color: #064E3B; border-radius: 4px; padding: 2px 6px;")
        hb_top_badge.addWidget(self.lbl_status_pill, alignment=Qt.AlignmentFlag.AlignRight)
        vb_badge.addLayout(hb_top_badge)

        self.lbl_col_type = QLabel("Tipo: Columna Principal")
        self.lbl_col_type.setStyleSheet("color: #94A3B8; font-size: 11px;")
        vb_badge.addWidget(self.lbl_col_type)

        self.lbl_col_pos = QLabel("Posición: X=0.00 m, Y=0.00 m")
        self.lbl_col_pos.setStyleSheet("color: #64748B; font-size: 10px;")
        vb_badge.addWidget(self.lbl_col_pos)

        layout.addWidget(self.badge_card)

        # 3. CORTE VECTORIAL DINÁMICO
        self.canvas_corte = FoundationSectionCanvas()
        layout.addWidget(self.canvas_corte)

        # 4. FICHA TÉCNICA RESUMEN
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        vb_info = QVBoxLayout(content_widget)
        vb_info.setContentsMargins(0, 0, 0, 0)
        vb_info.setSpacing(6)

        # Tarjetas de datos
        self.lbl_info_tipo = self._create_info_row(vb_info, "Tipo de Cimentación:", "Zapata Aislada")
        self.lbl_info_concreto = self._create_info_row(vb_info, "Resistencia Concreto:", "f'c = 250 kg/cm²")
        self.lbl_info_dims = self._create_info_row(vb_info, "Zapata (B × L × H):", "2.50 × 2.50 × 0.60 m")
        self.lbl_info_dado = self._create_info_row(vb_info, "Dado / Pedestal:", "0.60 × 0.60 × 0.90 m")
        self.lbl_info_desplante = self._create_info_row(vb_info, "Nivel de Desplante:", "N.D. -1.50 m")
        self.lbl_info_perfil = self._create_info_row(vb_info, "Perfil Estructural:", "Columna Principal")
        self.lbl_info_volumen = self._create_info_row(vb_info, "Volumen Concreto Est.:", "4.07 m³")

        scroll.setWidget(content_widget)
        layout.addWidget(scroll, stretch=1)

        # 5. BOTÓN DE ACCIÓN
        self.btn_model_single = QPushButton("⚡ Actualizar/Modelar esta Zapata")
        self.btn_model_single.setIcon(get_lucide_icon("check-circle", "#FFFFFF", 15))
        self.btn_model_single.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_model_single.setStyleSheet("""
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
                border-radius: 6px;
                padding: 8px 12px;
            }
            QPushButton:hover {
                background-color: #FF6E38;
            }
        """)
        self.btn_model_single.clicked.connect(self._on_model_single_clicked)
        layout.addWidget(self.btn_model_single)

    def _create_info_row(self, layout: QVBoxLayout, label: str, value: str) -> QLabel:
        frame = QFrame()
        frame.setStyleSheet("background-color: #142234; border: 1px solid #1E293B; border-radius: 6px; padding: 4px;")
        hb = QHBoxLayout(frame)
        hb.setContentsMargins(6, 4, 6, 4)
        hb.setSpacing(4)
        
        lbl_k = QLabel(label)
        lbl_k.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: 500;")
        hb.addWidget(lbl_k)

        lbl_v = QLabel(value)
        lbl_v.setStyleSheet("color: #F1F5F9; font-size: 11px; font-weight: bold;")
        lbl_v.setAlignment(Qt.AlignmentFlag.AlignRight)
        hb.addWidget(lbl_v, stretch=1)

        layout.addWidget(frame)
        return lbl_v

    def set_column_data(self, col_id: str, warehouse=None):
        """Carga y visualiza el detalle técnico y corte de la columna solicitada."""
        self.current_col_id = col_id
        if warehouse:
            self.warehouse = warehouse
        if not self.warehouse:
            return

        columns = self.warehouse.calculate_columns()
        col_found = None
        for c in columns:
            if self.warehouse.get_column_id(c) == col_id:
                col_found = dict(c)
                col_found["id"] = col_id
                break

        if not col_found:
            return

        # Configuración de cimentación asignada o por defecto
        is_modeled = col_id in self.warehouse.column_foundations
        if is_modeled:
            fdn_cfg = dict(self.warehouse.column_foundations[col_id])
        else:
            fdn_cfg = self.warehouse.get_current_foundation_config()

        self.canvas_corte.set_data(col_found, fdn_cfg, self.warehouse)

        # Actualización de Badges
        self.lbl_col_tag.setText(f"COLUMNA: {col_id}")
        col_type_str = "Columna Principal (Interior)" if col_found.get("type") == "primary" else "Columna Secundaria (Fachada)"
        self.lbl_col_type.setText(col_type_str)
        self.lbl_col_pos.setText(f"Posición: X = {col_found.get('x', 0):.2f} m, Y = {col_found.get('y', 0):.2f} m")

        if is_modeled:
            self.lbl_status_pill.setText("🟢 Modelada")
            self.lbl_status_pill.setStyleSheet("color: #10B981; font-weight: bold; font-size: 10px; background-color: #064E3B; border-radius: 4px; padding: 2px 6px;")
        else:
            self.lbl_status_pill.setText("⚪ Por Modelar")
            self.lbl_status_pill.setStyleSheet("color: #94A3B8; font-weight: bold; font-size: 10px; background-color: #1E293B; border-radius: 4px; padding: 2px 6px;")

        # Actualización de Ficha Técnica
        ftype = fdn_cfg.get("type", "isolated")
        if ftype == "piles":
            self.lbl_info_tipo.setText("Cabezal sobre Pilotes")
            cw = float(fdn_cfg.get("cap_width", 2.20))
            cl = float(fdn_cfg.get("cap_length", 2.20))
            cd = float(fdn_cfg.get("cap_depth", 0.80))
            self.lbl_info_dims.setText(f"{cw:.2f} × {cl:.2f} × {cd:.2f} m")
            self.lbl_info_dado.setText(f"Pilotes: {fdn_cfg.get('pile_count', 4)} de Ø {fdn_cfg.get('pile_diameter', 0.60):.2f} m")
            vol = cw * cl * cd + float(fdn_cfg.get('pile_count', 4)) * (3.1416 * (float(fdn_cfg.get('pile_diameter', 0.60))/2)**2 * float(fdn_cfg.get('pile_depth', 12.0)))
        else:
            self.lbl_info_tipo.setText("Zapata Aislada C.A.")
            bw = float(fdn_cfg.get("width_b", fdn_cfg.get("width", 2.50)))
            bl = float(fdn_cfg.get("length_l", fdn_cfg.get("length", 2.50)))
            bh = float(fdn_cfg.get("depth_h", fdn_cfg.get("depth", 0.60)))
            self.lbl_info_dims.setText(f"{bw:.2f} × {bl:.2f} × {bh:.2f} m")
            pw = float(fdn_cfg.get("pedestal_width", 0.60))
            pl = float(fdn_cfg.get("pedestal_length", 0.60))
            ph = float(fdn_cfg.get("pedestal_height", 0.90))
            self.lbl_info_dado.setText(f"{pw:.2f} × {pl:.2f} × {ph:.2f} m")
            vol = (bw * bl * bh) + (pw * pl * ph if fdn_cfg.get("has_pedestal", True) else 0.0)

        self.lbl_info_concreto.setText(fdn_cfg.get("concrete_grade", "f'c = 250 kg/cm²"))
        self.lbl_info_desplante.setText(f"N.D. {float(fdn_cfg.get('elevation', -1.50)):.2f} m")
        self.lbl_info_volumen.setText(f"{vol:.2f} m³")

        # Perfil
        sec_name = getattr(self.warehouse, 'selected_secondary_col', 'Precast 0.30x0.30') if col_found.get("type") == "secondary" else getattr(self.warehouse, 'selected_main_beam', 'Columna Principal')
        self.lbl_info_perfil.setText(str(sec_name)[:18])

    def _on_close_clicked(self):
        self.hide()
        self.close_requested.emit()

    def _on_model_single_clicked(self):
        if self.current_col_id and self.warehouse:
            cfg = self.warehouse.get_current_foundation_config()
            self.warehouse.column_foundations[self.current_col_id] = cfg
            self.model_column_requested.emit(self.current_col_id)
            self.set_column_data(self.current_col_id, self.warehouse)

