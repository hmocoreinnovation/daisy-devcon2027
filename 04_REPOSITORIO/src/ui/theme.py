"""
HMO Warehouse 3.0 Design System & Brand Palette

Paleta Corporativa Oficial:
- AZUL OSCURO:  #254467 (PMS 7696C, RGB 37, 68, 103)
- NARANJA:      #E65A28 (PMS 2026C, RGB 230, 90, 40)
- MEDIUM BLUE:  #3F6183 (PMS 2152,  RGB 63, 97, 131)
- STATE BLUE:   #6990AB (PMS 2170,  RGB 105, 144, 171)
- PALE BLUE:    #BFD1E5 (PMS 657,   RGB 191, 209, 229)
"""

COLOR_AZUL_OSCURO = "#254467"
COLOR_NARANJA = "#E65A28"
COLOR_MEDIUM_BLUE = "#3F6183"
COLOR_STATE_BLUE = "#6990AB"
COLOR_PALE_BLUE = "#BFD1E5"

# Tonos de superficie armonizados derivados de Azul Oscuro
COLOR_BG_DARK = "#0E1724"        # Fondo base general
COLOR_BG_SURFACE = "#121E2C"     # Paneles y scroll areas
COLOR_BG_CARD = "#18283A"        # Tarjetas, agrupadores y barras
COLOR_BORDER = "#254467"         # Bordes estructurales
COLOR_BORDER_FOCUS = "#E65A28"   # Bordes activos y focos

import os
_REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_ICONS_DIR = os.path.join(_REPO_DIR, "assets", "icons")
CHEVRON_DARK_PATH = os.path.join(_ICONS_DIR, "chevron-down.png").replace("\\", "/")
CHEVRON_DARK_HOVER_PATH = os.path.join(_ICONS_DIR, "chevron-down-hover.png").replace("\\", "/")
CHEVRON_DARK_ON_PATH = os.path.join(_ICONS_DIR, "chevron-down-orange.png").replace("\\", "/")

CHEVRON_LIGHT_PATH = os.path.join(_ICONS_DIR, "chevron-down-dark.png").replace("\\", "/")
CHEVRON_LIGHT_HOVER_PATH = os.path.join(_ICONS_DIR, "chevron-down-light-hover.png").replace("\\", "/")
CHEVRON_LIGHT_ON_PATH = os.path.join(_ICONS_DIR, "chevron-down-light-orange.png").replace("\\", "/")

CHEVRON_UP_DARK_PATH = os.path.join(_ICONS_DIR, "chevron-up.svg").replace("\\", "/")
CHEVRON_DOWN_DARK_PATH = os.path.join(_ICONS_DIR, "chevron-down.svg").replace("\\", "/")

MODERN_DARK_QSS = """
QMainWindow, QDialog {
    background-color: #0E1724;
    color: #FFFFFF;
    font-family: 'Segoe UI', 'SF Pro Text', -apple-system, sans-serif;
    font-size: 13px;
}

QMessageBox {
    background-color: #0E1724;
    color: #FFFFFF;
}

QMessageBox QLabel, QMessageBox QLabel#qt_msgbox_label, QMessageBox QLabel#qt_msgbox_informativelabel {
    color: #FFFFFF !important;
    font-size: 13px;
    font-family: 'Segoe UI', 'SF Pro Text', sans-serif;
    background-color: transparent;
}

QMessageBox QTextEdit, QMessageBox QPlainTextEdit {
    background-color: #121E2C;
    color: #FFFFFF;
    border: 1px solid #254467;
    border-radius: 4px;
}

QMessageBox QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding: 6px 20px;
    font-weight: bold;
    min-width: 75px;
    min-height: 24px;
}

QMessageBox QPushButton:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QMessageBox QPushButton:pressed {
    background-color: #C04318;
}

QWidget {
    color: #BFD1E5;
    font-family: 'Segoe UI', 'SF Pro Text', sans-serif;
    font-size: 13px;
    background-color: transparent;
}

QSplitter::handle {
    background-color: #254467;
    width: 3px;
}

/* ToolBar and MenuBar */
QMenuBar {
    background-color: #18283A;
    color: #BFD1E5;
    border-bottom: 1px solid #254467;
    padding: 4px;
}

QMenuBar::item:selected {
    background-color: #254467;
    color: #FFFFFF;
    border-radius: 4px;
}

QMenu {
    background-color: #18283A;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding: 6px;
}

QMenu::item:selected {
    background-color: #E65A28;
    color: #FFFFFF;
    border-radius: 4px;
}

/* ScrollArea */
QScrollArea {
    border: none;
    background-color: #121E2C;
}

QScrollArea > QWidget > QWidget {
    background-color: #121E2C;
}

QScrollBar:vertical {
    background: #0E1724;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #254467;
    min-height: 25px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #E65A28;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* GroupBox / Cards */
QGroupBox {
    background-color: #18283A;
    border: 1px solid #254467;
    border-radius: 8px;
    margin-top: 22px;
    font-weight: bold;
    font-size: 12px;
    color: #BFD1E5;
    padding: 12px 8px 8px 8px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 3px 10px;
    background-color: #E65A28;
    border-radius: 5px;
    border: 1px solid #E65A28;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 11px;
}

/* Inputs & Controls */
QLabel {
    color: #F1F5F9;
    font-size: 12px;
    background-color: transparent;
}

QLineEdit, QComboBox {
    background-color: #101A26;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #E65A28;
    background-color: #142233;
}

QDoubleSpinBox, QSpinBox {
    background-color: #101A26;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding-top: 4px;
    padding-bottom: 4px;
    padding-left: 8px;
    padding-right: 56px;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    min-height: 24px;
}

QDoubleSpinBox:focus, QSpinBox:focus {
    border: 1.5px solid #E65A28;
    background-color: #142233;
}

QDoubleSpinBox:disabled, QSpinBox:disabled {
    background-color: #0c1520;
    color: #557086;
    border: 1px dashed #22374d;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 28px;
    width: 24px;
    height: 24px;
    background-color: #162436;
    border: 1px solid #3F6183;
    border-radius: 4px;
    margin: 2px 0px;
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed {
    background-color: #C04318;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("__CHEVRON_UP_DARK__");
    width: 14px;
    height: 14px;
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 2px;
    width: 24px;
    height: 24px;
    background-color: #162436;
    border: 1px solid #3F6183;
    border-radius: 4px;
    margin: 2px 0px;
}

QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
    background-color: #C04318;
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("__CHEVRON_DOWN_DARK__");
    width: 14px;
    height: 14px;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid #3F6183;
    background-color: #142233;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}

QComboBox::drop-down:hover {
    background-color: #254467;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_DARK__");
    width: 14px;
    height: 14px;
}

QComboBox::down-arrow:hover {
    image: url("__CHEVRON_DARK_HOVER__");
}

QComboBox::down-arrow:on {
    image: url("__CHEVRON_DARK_ON__");
}

QComboBox QAbstractItemView {
    background-color: #18283A;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    padding: 4px;
    border-radius: 4px;
}

/* PushButtons */
QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #3F6183;
    border-color: #E65A28;
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #18283A;
    border-color: #E65A28;
}


/* App Header & Metrics in Light Mode */
QFrame#appHeader {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
}

QFrame#appHeader QLabel {
    color: #1E293B;
}

QFrame#appHeader QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #1E3A5F;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: bold;
    font-size: 11px;
}

QFrame#appHeader QPushButton:hover {
    background-color: #E65A28;
    color: #FFFFFF;
}

QFrame#statCard QLabel {
    color: #1E293B;
}

/* Primary Action Button (Brand Orange) */
QPushButton#primaryButton {
    background-color: #E65A28;
    color: #FFFFFF;
    border: 1px solid #E65A28;
    border-radius: 6px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: bold;
}

QPushButton#primaryButton:hover {
    background-color: #FF6E38;
    border-color: #FF6E38;
}

QPushButton#primaryButton:pressed {
    background-color: #CC4A1B;
    border-color: #D04D1E;
}

/* Navigation vertical item button */
QToolButton#navButton, QPushButton#navButton {
    background-color: #121E2C;
    color: #6990AB;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 2px 5px 2px;
    margin: 2px 3px;
    text-align: center;
    font-size: 10px;
    font-weight: 600;
}

QToolButton#navButton:hover, QPushButton#navButton:hover {
    background-color: #18283A;
    color: #FFFFFF;
}

QToolButton#navButton[active="true"], QPushButton#navButton[active="true"] {
    background-color: #E65A28;
    color: #FFFFFF;
    font-weight: bold;
}

/* Metric / Stat Card */
QFrame#statCard {
    background-color: #18283A;
    border: 1px solid #254467;
    border-radius: 8px;
    padding: 6px 12px;
}

/* TabWidget Styles */
QTabWidget::pane {
    border: 1px solid #254467;
    background-color: #0E1724;
    border-radius: 6px;
}

QTabBar::tab {
    background-color: #18283A;
    color: #6990AB;
    border: 1px solid #254467;
    border-bottom: none;
    padding: 8px 16px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}

QTabBar::tab:hover {
    background-color: #1F334A;
    color: #BFD1E5;
}

QTabBar::tab:selected {
    background-color: #254467;
    color: #FFFFFF;
    border-bottom: 2px solid #E65A28;
}

/* TableWidget Styles */
QTableWidget {
    background-color: #121E2C;
    color: #FFFFFF;
    gridline-color: #254467;
    border: 1px solid #254467;
    border-radius: 6px;
}

QHeaderView::section {
    background-color: #18283A;
    color: #BFD1E5;
    font-weight: bold;
    border: 1px solid #254467;
    padding: 6px;
}

QStatusBar {
    background-color: #121E2C;
    color: #94A3B8;
    border-top: 1px solid #254467;
}
"""


MODERN_LIGHT_QSS = """
QMainWindow, QDialog {
    background-color: #F1F5F9;
    color: #1E293B;
    font-family: 'Segoe UI', 'SF Pro Text', -apple-system, sans-serif;
    font-size: 13px;
}

QMessageBox {
    background-color: #0E1724;
    color: #FFFFFF;
}

QMessageBox QLabel, QMessageBox QLabel#qt_msgbox_label, QMessageBox QLabel#qt_msgbox_informativelabel {
    color: #FFFFFF !important;
    font-size: 13px;
    font-family: 'Segoe UI', 'SF Pro Text', sans-serif;
    background-color: transparent;
}

QMessageBox QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #3F6183;
    border-radius: 6px;
    padding: 6px 20px;
    font-weight: bold;
    min-width: 75px;
    min-height: 24px;
}

QMessageBox QPushButton:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QWidget {
    color: #1E293B;
    font-family: 'Segoe UI', 'SF Pro Text', sans-serif;
    font-size: 13px;
    background-color: transparent;
}

QSplitter::handle {
    background-color: #CBD5E1;
    width: 3px;
}

/* ToolBar and MenuBar */
QMenuBar {
    background-color: #FFFFFF;
    color: #1E293B;
    border-bottom: 1px solid #CBD5E1;
    padding: 4px;
}

QMenuBar::item:selected {
    background-color: #E2E8F0;
    color: #254467;
    border-radius: 4px;
}

QMenu {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px;
}

QMenu::item {
    padding: 8px 24px 8px 12px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 500;
}

QMenu::item:selected {
    background-color: #E65A28;
    color: #FFFFFF;
}

QMenu::separator {
    height: 1px;
    background-color: #E2E8F0;
    margin: 4px 8px;
}

/* ScrollArea */
QScrollArea {
    border: none;
    background-color: #F8FAFC;
}

QScrollArea > QWidget > QWidget {
    background-color: #F8FAFC;
}

QScrollBar:vertical {
    background: #F1F5F9;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #94A3B8;
    min-height: 25px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #E65A28;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* GroupBox / Cards */
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    margin-top: 22px;
    font-weight: bold;
    font-size: 12px;
    color: #1E293B;
    padding: 12px 8px 8px 8px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 3px 10px;
    background-color: #E65A28;
    border-radius: 5px;
    border: 1px solid #E65A28;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 11px;
}

/* Inputs & Controls */
QLabel {
    color: #0F172A;
    font-size: 12px;
    background-color: transparent;
}

QLineEdit, QComboBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #E65A28;
    background-color: #FFFFFF;
}

QDoubleSpinBox, QSpinBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding-top: 4px;
    padding-bottom: 4px;
    padding-left: 8px;
    padding-right: 56px;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    min-height: 24px;
}

QDoubleSpinBox:focus, QSpinBox:focus {
    border: 1.5px solid #E65A28;
    background-color: #FFFFFF;
}

QDoubleSpinBox:disabled, QSpinBox:disabled {
    background-color: #F8FAFC;
    color: #94A3B8;
    border: 1px dashed #CBD5E1;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 28px;
    width: 24px;
    height: 24px;
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
    margin: 2px 0px;
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed {
    background-color: #C04318;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("__CHEVRON_UP_LIGHT__");
    width: 14px;
    height: 14px;
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 2px;
    width: 24px;
    height: 24px;
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 4px;
    margin: 2px 0px;
}

QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #E65A28;
    border-color: #E65A28;
}

QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
    background-color: #C04318;
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("__CHEVRON_DOWN_LIGHT__");
    width: 14px;
    height: 14px;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid #CBD5E1;
    background-color: #F1F5F9;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}

QComboBox::drop-down:hover {
    background-color: #E2E8F0;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_LIGHT__");
    width: 14px;
    height: 14px;
}

QComboBox::down-arrow:hover {
    image: url("__CHEVRON_LIGHT_HOVER__");
}

QComboBox::down-arrow:on {
    image: url("__CHEVRON_LIGHT_ON__");
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    selection-background-color: #E65A28;
    selection-color: #FFFFFF;
    padding: 4px;
    border-radius: 4px;
}

/* PushButtons */
QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #1E3A5F;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #E65A28;
    border-color: #E65A28;
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #C2410C;
    border-color: #C2410C;
}


/* App Header & Metrics in Light Mode */
QFrame#appHeader {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
}

QFrame#appHeader QLabel {
    color: #1E293B;
}

QFrame#appHeader QPushButton {
    background-color: #254467;
    color: #FFFFFF;
    border: 1px solid #1E3A5F;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: bold;
    font-size: 11px;
}

QFrame#appHeader QPushButton:hover {
    background-color: #E65A28;
    color: #FFFFFF;
}

QFrame#statCard QLabel {
    color: #1E293B;
}

/* Primary Action Button (Brand Orange) */
QPushButton#primaryButton {
    background-color: #E65A28;
    color: #FFFFFF;
    border: 1px solid #E65A28;
    border-radius: 6px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: bold;
}

QPushButton#primaryButton:hover {
    background-color: #FF6E38;
    border-color: #FF6E38;
}

QPushButton#primaryButton:pressed {
    background-color: #CC4A1B;
    border-color: #D04D1E;
}

/* Navigation vertical item button */
QToolButton#navButton, QPushButton#navButton {
    background-color: #F8FAFC;
    color: #64748B;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 2px 5px 2px;
    margin: 2px 3px;
    text-align: center;
    font-size: 10px;
    font-weight: 600;
}

QToolButton#navButton:hover, QPushButton#navButton:hover {
    background-color: #E2E8F0;
    color: #0F172A;
}

QToolButton#navButton[active="true"], QPushButton#navButton[active="true"] {
    background-color: #E65A28;
    color: #FFFFFF;
    font-weight: bold;
}

/* Metric / Stat Card */
QFrame#statCard {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
}

/* TabWidget Styles */
QTabWidget::pane {
    border: 1px solid #CBD5E1;
    background-color: #F8FAFC;
    border-radius: 6px;
}

QTabBar::tab {
    background-color: #E2E8F0;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-bottom: none;
    padding: 8px 16px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}

QTabBar::tab:hover {
    background-color: #CBD5E1;
    color: #0F172A;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #254467;
    border-bottom: 2px solid #E65A28;
    font-weight: bold;
}

/* TableWidget Styles */
QTableWidget {
    background-color: #FFFFFF;
    color: #0F172A;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
}

QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    font-weight: bold;
    border: 1px solid #CBD5E1;
    padding: 6px;
}

QStatusBar {
    background-color: #FFFFFF;
    color: #475569;
    border-top: 1px solid #CBD5E1;
}
"""

MODERN_DARK_QSS = MODERN_DARK_QSS.replace("__CHEVRON_DARK__", CHEVRON_DARK_PATH) \
                                   .replace("__CHEVRON_DARK_HOVER__", CHEVRON_DARK_HOVER_PATH) \
                                   .replace("__CHEVRON_DARK_ON__", CHEVRON_DARK_ON_PATH) \
                                   .replace("__CHEVRON_UP_DARK__", CHEVRON_UP_DARK_PATH) \
                                   .replace("__CHEVRON_DOWN_DARK__", CHEVRON_DOWN_DARK_PATH)

MODERN_LIGHT_QSS = MODERN_LIGHT_QSS.replace("__CHEVRON_LIGHT__", CHEVRON_LIGHT_PATH) \
                                     .replace("__CHEVRON_LIGHT_HOVER__", CHEVRON_LIGHT_HOVER_PATH) \
                                     .replace("__CHEVRON_LIGHT_ON__", CHEVRON_LIGHT_ON_PATH) \
                                     .replace("__CHEVRON_UP_LIGHT__", CHEVRON_UP_DARK_PATH) \
                                     .replace("__CHEVRON_DOWN_LIGHT__", CHEVRON_DOWN_DARK_PATH)


def apply_high_contrast_msgbox_patch():
    """Parchea QMessageBox globalmente para garantizar fondo oscuro y texto blanco de alto contraste en Windows."""
    try:
        from PyQt6.QtWidgets import QMessageBox, QLabel, QPushButton
        from PyQt6.QtGui import QPalette, QColor
        from PyQt6.QtCore import Qt

        if getattr(QMessageBox, "_high_contrast_patched", False):
            return

        orig_exec = QMessageBox.exec
        orig_show = QMessageBox.show

        def _style_instance(box):
            box.setStyleSheet("""
                QMessageBox {
                    background-color: #0E1724 !important;
                    color: #FFFFFF !important;
                }
                QLabel, QLabel#qt_msgbox_label, QLabel#qt_msgbox_informativelabel {
                    color: #FFFFFF !important;
                    font-size: 13px !important;
                    font-family: 'Segoe UI', -apple-system, sans-serif !important;
                    background-color: transparent !important;
                }
                QPushButton {
                    background-color: #254467;
                    color: #FFFFFF !important;
                    border: 1px solid #3F6183;
                    border-radius: 6px;
                    padding: 6px 22px;
                    font-weight: bold;
                    min-width: 75px;
                    min-height: 24px;
                }
                QPushButton:hover {
                    background-color: #E65A28;
                    border-color: #E65A28;
                }
            """)
            pal = box.palette()
            pal.setColor(QPalette.ColorRole.WindowText, QColor("#FFFFFF"))
            pal.setColor(QPalette.ColorRole.Text, QColor("#FFFFFF"))
            pal.setColor(QPalette.ColorRole.Window, QColor("#0E1724"))
            pal.setColor(QPalette.ColorRole.Base, QColor("#0E1724"))
            box.setPalette(pal)

            # Si el texto es plano, convertirlo a HTML con color explícito para anular la paleta nativa de Windows
            txt = box.text()
            if txt and not txt.strip().startswith("<html") and not txt.strip().startswith("<div"):
                lines = txt.split("\n")
                formatted_lines = []
                for line in lines:
                    if line.strip().startswith("•"):
                        formatted_lines.append(f'<span style="color: #E2E8F0;">{line}</span>')
                    elif "C:/" in line or "Downloads" in line or ".dwg" in line or ".xlsx" in line or ".pdf" in line:
                        formatted_lines.append(f'<span style="color: #93C5FD; font-weight: bold;">{line}</span>')
                    else:
                        formatted_lines.append(f'<span style="color: #FFFFFF;">{line}</span>')
                html_body = f'<div style="color: #FFFFFF; font-size: 13px; font-family: Segoe UI, sans-serif; line-height: 1.45;">' + "<br>".join(formatted_lines) + "</div>"
                box.setText(html_body)
                box.setTextFormat(Qt.TextFormat.RichText)

            for lbl in box.findChildren(QLabel):
                lbl.setStyleSheet("color: #FFFFFF !important; background-color: transparent;")

        def patched_exec(self):
            _style_instance(self)
            return orig_exec(self)

        def patched_show(self):
            _style_instance(self)
            return orig_show(self)

        QMessageBox.exec = patched_exec
        QMessageBox.show = patched_show
        QMessageBox._high_contrast_patched = True
    except Exception as e:
        import logging
        logging.warning(f"No se pudo aplicar parche de QMessageBox: {e}")

# Aplicar parche automáticamente al importar el tema
apply_high_contrast_msgbox_patch()
