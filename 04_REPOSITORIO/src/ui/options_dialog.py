# -*- coding: utf-8 -*-
"""
Options & Preferences Dialog for Core Inn. - Diseño Paramétrico
Permite configurar los atajos de teclado (Shortcuts) personalizables.
"""

import os
import json
from src.ui.lucide_icons import get_lucide_icon
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QWidget, QFrame,
    QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QKeySequenceEdit, QMessageBox
)
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence

DEFAULT_SHORTCUTS = {
    "deshacer": {"nombre": "Deshacer acción anterior", "shortcut": "Ctrl+Z"},
    "rehacer": {"nombre": "Rehacer acción", "shortcut": "Ctrl+Y"},
    "nuevo_proyecto": {"nombre": "Nuevo Proyecto", "shortcut": "Ctrl+N"},
    "abrir_proyecto": {"nombre": "Abrir Proyecto...", "shortcut": "Ctrl+O"},
    "guardar": {"nombre": "Guardar", "shortcut": "Ctrl+S"},
    "guardar_como": {"nombre": "Guardar Como...", "shortcut": "Ctrl+Shift+S"},
    "exportar_dwg": {"nombre": "Exportar DWG / DXF", "shortcut": ""},
    "exportar_excel": {"nombre": "Exportar Presupuesto Excel", "shortcut": ""},
    "exportar_pdf": {"nombre": "Exportar Plano PDF", "shortcut": ""},
    "generar_revit": {"nombre": "Generar para Revit", "shortcut": "F5"},
    "girar_vista": {"nombre": "Girar Vista 90°", "shortcut": "R"},
    "ajustar_vista": {"nombre": "Ajustar / Centrar Vista", "shortcut": "F"},
    "alternar_panel": {"nombre": "Contraer / Desplegar Parámetros", "shortcut": "Ctrl+B"},
    "alternar_vistas": {"nombre": "Cambiar entre vistas preliminares", "shortcut": "Ctrl+W"},
    "crear_template": {"nombre": "Crear Template en base a proyecto", "shortcut": "Ctrl+T"},
    "abrir_templates": {"nombre": "Abrir Templates Guardados", "shortcut": "Ctrl+Shift+T"},
    "opciones": {"nombre": "Abrir Opciones", "shortcut": "Ctrl+,"},
    "cerrar_proyecto": {"nombre": "Cerrar Proyecto", "shortcut": "Ctrl+Shift+W"},
    "salir": {"nombre": "Salir de la Aplicación", "shortcut": "Alt+F4"}
}

DEFAULT_VISIBLE_TABS = {
    "Planta 2D Interactiva": True,
    "Planta 2D": True,
    "Roof": True,
    "Elevaciones": True,
    "Corte Transversal": True,
    "Perspectiva 3D": True,
    "Cuantificaciones BIM": False,
    "Planos Preliminares": False,
    "Configuración JSON para Revit": False,
    "Configuración JSON": False,
}

def get_preferences_path():
    user_dir = os.path.join(os.path.expanduser("~"), ".hmo_warehouse")
    os.makedirs(user_dir, exist_ok=True)
    return os.path.join(user_dir, "preferences.json")

def load_user_preferences():
    path = get_preferences_path()
    prefs = {
        "theme": "light",  # Por defecto siempre en modo claro (Light)
        "shortcuts": {k: v["shortcut"] for k, v in DEFAULT_SHORTCUTS.items()},
        "visible_tabs": dict(DEFAULT_VISIBLE_TABS)
    }
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if "theme" in saved:
                    prefs["theme"] = saved["theme"]
                if "shortcuts" in saved:
                    prefs["shortcuts"].update(saved["shortcuts"])
                if "visible_tabs" in saved:
                    prefs["visible_tabs"].update(saved["visible_tabs"])
        except Exception:
            pass
    if "shortcuts" in prefs:
        if prefs["shortcuts"].get("cerrar_proyecto") == "Ctrl+W":
            prefs["shortcuts"]["cerrar_proyecto"] = "Ctrl+Shift+W"
        if not prefs["shortcuts"].get("alternar_vistas"):
            prefs["shortcuts"]["alternar_vistas"] = "Ctrl+W"
    return prefs

def save_user_preferences(prefs):
    path = get_preferences_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(prefs, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error guardando preferencias: {e}")

class OptionsDialog(QDialog):
    shortcuts_changed = pyqtSignal(dict)
    theme_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Opciones del Sistema y Preferencias")
        self.resize(640, 620)
        self.setModal(True)

        self.prefs = load_user_preferences()
        self.selected_theme = self.prefs.get("theme", "light")
        self.active_shortcuts = self.prefs.get("shortcuts", {})
        self.editors = {}

        self._setup_ui()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 18, 18, 18)
        main_layout.setSpacing(14)

        # ==============================================================
        # SECCIÓN 1: APARIENCIA Y TEMA (CLARO / OSCURO)
        # ==============================================================
        theme_card = QFrame()
        theme_card.setObjectName("themeCard")
        theme_card.setStyleSheet("""
            QFrame#themeCard {
                border: 1px solid #CBD5E1;
                border-radius: 8px;
                padding: 10px 14px;
            }
        """)
        theme_vbox = QVBoxLayout(theme_card)
        theme_vbox.setContentsMargins(10, 8, 10, 8)
        theme_vbox.setSpacing(8)

        lbl_theme = QLabel("Apariencia y Modo de Color:")
        lbl_theme.setStyleSheet("font-size: 13px; font-weight: bold; color: #E65A28;")
        theme_vbox.addWidget(lbl_theme)

        lbl_theme_hint = QLabel("Aplica para la interfaz completa en Presupuestos y Promociones:")
        lbl_theme_hint.setStyleSheet("font-size: 11px; color: #64748B;")
        theme_vbox.addWidget(lbl_theme_hint)

        theme_btns_layout = QHBoxLayout()
        theme_btns_layout.setSpacing(12)

        self.btn_theme_light = QPushButton("  Tema Claro (Light)  [Por Defecto]")
        self.btn_theme_light.setIcon(get_lucide_icon("sun", "#F59E0B", 16))
        self.btn_theme_light.setIconSize(QSize(16, 16))
        self.btn_theme_light.setCheckable(True)
        self.btn_theme_light.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme_light.clicked.connect(lambda: self._select_theme("light"))

        self.btn_theme_dark = QPushButton("  Tema Oscuro (Dark)")
        self.btn_theme_dark.setIcon(get_lucide_icon("moon", "#60A5FA", 16))
        self.btn_theme_dark.setIconSize(QSize(16, 16))
        self.btn_theme_dark.setCheckable(True)
        self.btn_theme_dark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme_dark.clicked.connect(lambda: self._select_theme("dark"))

        theme_btns_layout.addWidget(self.btn_theme_light)
        theme_btns_layout.addWidget(self.btn_theme_dark)
        theme_vbox.addLayout(theme_btns_layout)

        main_layout.addWidget(theme_card)
        self._select_theme(self.selected_theme)

        # ==============================================================
        # SECCIÓN 2: ATAJOS DE TECLADO
        # ==============================================================
        lbl_header = QLabel("Personalización de Atajos de Teclado:")
        lbl_header.setStyleSheet("font-size: 13px; font-weight: bold; color: #E65A28;")
        main_layout.addWidget(lbl_header)

        lbl_desc = QLabel("Presiona cualquier combinación en la casilla para asignar un nuevo atajo:")
        lbl_desc.setStyleSheet("font-size: 11px; color: #64748B;")
        main_layout.addWidget(lbl_desc)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["Acción / Herramienta", "Atajo de Teclado"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

        self.table.setRowCount(len(DEFAULT_SHORTCUTS))

        for row, (action_key, meta) in enumerate(DEFAULT_SHORTCUTS.items()):
            item_name = QTableWidgetItem(f"  {meta['nombre']}")
            item_name.setFlags(item_name.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, item_name)

            seq_edit = QKeySequenceEdit()
            current_seq = self.active_shortcuts.get(action_key, meta["shortcut"])
            if current_seq:
                seq_edit.setKeySequence(QKeySequence(current_seq))
            seq_edit.setStyleSheet("padding: 4px 8px; border-radius: 4px;")
            self.table.setCellWidget(row, 1, seq_edit)
            self.editors[action_key] = seq_edit

        main_layout.addWidget(self.table)

        # Dialog Buttons Bottom
        btn_layout = QHBoxLayout()
        btn_reset = QPushButton("↺ Restablecer Valores por Defecto")
        btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_reset.clicked.connect(self._reset_defaults)
        btn_layout.addWidget(btn_reset)

        btn_layout.addStretch()

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("  Guardar y Aplicar")
        btn_save.setIcon(get_lucide_icon("save", "#FFFFFF", 16))
        btn_save.setIconSize(QSize(16, 16))
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setObjectName("primaryButton")
        btn_save.clicked.connect(self._save_and_apply)
        btn_layout.addWidget(btn_save)

        main_layout.addLayout(btn_layout)

    def _select_theme(self, theme_name: str):
        self.selected_theme = theme_name
        is_light = (theme_name == "light")
        self.btn_theme_light.setChecked(is_light)
        self.btn_theme_dark.setChecked(not is_light)
        self._update_theme_buttons_style()

    def _update_theme_buttons_style(self):
        is_light = (self.selected_theme == "light")
        style_active = """
            QPushButton {
                background-color: #E65A28;
                color: #FFFFFF;
                border: 2px solid #E65A28;
                border-radius: 6px;
                padding: 8px 14px;
                font-weight: bold;
                font-size: 11px;
            }
        """
        style_inactive = """
            QPushButton {
                background-color: rgba(148, 163, 184, 0.12);
                color: #64748B;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 8px 14px;
                font-weight: 500;
                font-size: 11px;
            }
            QPushButton:hover {
                border-color: #E65A28;
                color: #1E293B;
            }
        """
        self.btn_theme_light.setStyleSheet(style_active if is_light else style_inactive)
        self.btn_theme_dark.setStyleSheet(style_active if not is_light else style_inactive)

    def _reset_defaults(self):
        reply = QMessageBox.question(
            self, "Restablecer Valores",
            "¿Deseas restablecer el tema a Claro y los atajos a sus valores por defecto?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._select_theme("light")
            for action_key, meta in DEFAULT_SHORTCUTS.items():
                if action_key in self.editors:
                    self.editors[action_key].setKeySequence(QKeySequence(meta["shortcut"]))

    def _save_and_apply(self):
        new_shortcuts = {}
        for action_key, editor in self.editors.items():
            new_shortcuts[action_key] = editor.keySequence().toString()

        self.prefs["theme"] = self.selected_theme
        self.prefs["shortcuts"] = new_shortcuts
        save_user_preferences(self.prefs)

        self.shortcuts_changed.emit(new_shortcuts)
        self.theme_changed.emit(self.selected_theme)
        self.accept()
