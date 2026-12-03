"""
Assets and Branding Utilities for Core Inn. - Diseño Paramétrico
Provides functions to load and scale the Hermosillo corporate logo and application icons.
"""

import os
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtCore import Qt

# Direct path references
_WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_ASSETS_DIR = os.path.join(_WORKSPACE_ROOT, "assets")

_ORIGINAL_LOGO_FILE = "Hermosillo-All-Logos-RGB-15.png"
_ORIGINAL_LOGO_FILE = "Hermosillo-All-Logos-RGB-15.png"
_TRIMMED_LOGO_FILE = "Hermosillo-All-Logos-RGB-15_trimmed.png"
_CROPPED_LOGO_FILE = "hermosillo_logo.png"


def get_logo_path() -> str:
    """Retorna la ruta al archivo del logo corporativo oficial Hermosillo (Hermosillo-All-Logos-RGB-15)."""
    # 1. Preferir versión recortada del logo original Hermosillo para evitar márgenes vacíos
    trimmed_path = os.path.join(_ASSETS_DIR, _TRIMMED_LOGO_FILE)
    if os.path.exists(trimmed_path):
        return trimmed_path

    # 2. Archivo cropped en assets
    cropped_path = os.path.join(_ASSETS_DIR, _CROPPED_LOGO_FILE)
    if os.path.exists(cropped_path):
        return cropped_path

    # 3. Archivo original en raíz del workspace
    original_root = os.path.join(_WORKSPACE_ROOT, _ORIGINAL_LOGO_FILE)
    if os.path.exists(original_root):
        return original_root

    # 4. Chequeo relativo al directorio actual
    if os.path.exists(_ORIGINAL_LOGO_FILE):
        return os.path.abspath(_ORIGINAL_LOGO_FILE)

    return ""


def get_icon_path() -> str:
    """
    Retorna la ruta al archivo de ícono .ico optimizado para Windows (barra de tareas y barra de título).
    Garantiza que exista un archivo .ico físico con todas las resoluciones (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
    generado directamente a partir de Hermosillo-All-Logos-RGB-15.png para la barra de tareas de Windows.
    """
    import tempfile
    temp_ico = os.path.join(tempfile.gettempdir(), "hermosillo_app_h.ico")
    if os.path.exists(temp_ico) and os.path.getsize(temp_ico) > 1000:
        return temp_ico

    logo_png = get_logo_path()
    if logo_png and os.path.exists(logo_png):
        try:
            from PIL import Image
            im = Image.open(logo_png)
            bbox = im.getbbox()
            cropped = im.crop(bbox) if bbox else im
            w, h = cropped.size
            max_dim = max(w, h)
            canvas_size = int(max_dim * 1.10)
            square_im = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
            offset_x = (canvas_size - w) // 2
            offset_y = (canvas_size - h) // 2
            square_im.paste(cropped, (offset_x, offset_y))

            ico_sizes = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (96, 96), (128, 128), (256, 256)]
            square_im.save(temp_ico, format="ICO", sizes=ico_sizes)
            if os.path.exists(temp_ico):
                return temp_ico
        except Exception:
            pass

    return logo_png


def get_app_icon() -> QIcon:
    """
    Crea y retorna un QIcon oficial con la 'H' corporativa de Hermosillo (Hermosillo-All-Logos-RGB-15)
    para la barra de título de la ventana y la barra de tareas de Windows.
    """
    ico_path = get_icon_path()
    if ico_path and ico_path.lower().endswith(".ico") and os.path.exists(ico_path):
        icon = QIcon(ico_path)
        if not icon.isNull():
            return icon

    from PyQt6.QtGui import QPainter, QColor
    from PyQt6.QtCore import QRectF

    path = get_logo_path()
    if not path or not os.path.exists(path):
        return QIcon()

    src_pix = QPixmap(path)
    if src_pix.isNull():
        return QIcon()

    icon = QIcon()
    for sz in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256):
        sq_pix = QPixmap(sz, sz)
        sq_pix.fill(QColor(0, 0, 0, 0))  # Fondo transparente

        painter = QPainter(sq_pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        pad = max(1.0, sz * 0.05) if sz >= 32 else (0.5 if sz > 16 else 0.0)
        avail_w = max(1.0, sz - 2.0 * pad)
        avail_h = max(1.0, sz - 2.0 * pad)

        scale = min(avail_w / max(1, src_pix.width()), avail_h / max(1, src_pix.height()))
        draw_w = src_pix.width() * scale
        draw_h = src_pix.height() * scale
        draw_x = (sz - draw_w) / 2.0
        draw_y = (sz - draw_h) / 2.0

        painter.drawPixmap(QRectF(draw_x, draw_y, draw_w, draw_h), src_pix, QRectF(src_pix.rect()))
        painter.end()

        icon.addPixmap(sq_pix)

    return icon


def get_logo_pixmap(width: int = None, height: int = None) -> QPixmap:
    """
    Retorna un QPixmap del logo escalado con suavizado de alta calidad (SmoothTransformation).
    Si solo se especifica width o height, mantiene la relación de aspecto original.
    """
    path = get_logo_path()
    if not path or not os.path.exists(path):
        return QPixmap()

    pix = QPixmap(path)
    if pix.isNull():
        return QPixmap()

    if width is not None and height is not None:
        return pix.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    elif height is not None:
        return pix.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)
    elif width is not None:
        return pix.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)

    return pix


def create_hatch_pixmap(pattern_name: str, color=None, bg_color=None, size: int = 32):
    """
    Genera un mosaico QPixmap con el patrón de sombreado (hatch) arquitectónico
    oficial de Revit HMO (Crosshatch, Diagonal, Concreto, Tierra, Arena, Aislante, etc.)
    diseñado para repetirse de forma continua y limpia en viewport y lámina.
    """
    from PyQt6.QtGui import QPixmap, QPainter, QPen, QBrush, QPainterPath, QColor
    from PyQt6.QtCore import Qt, QRectF

    if color is None:
        color = QColor("#000000")
    elif isinstance(color, str):
        color = QColor(color)

    if bg_color and isinstance(bg_color, str):
        bg_color = QColor(bg_color)

    pm = QPixmap(size, size)
    if bg_color and bg_color.alpha() > 0:
        pm.fill(bg_color)
    else:
        pm.fill(QColor(0, 0, 0, 0))

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color, 1.2)
    p.setPen(pen)

    pname = pattern_name.upper() if pattern_name else ""

    if "DIAGONAL CROSSHATCH" in pname:
        p.drawLine(0, 0, size, size)
        p.drawLine(size, 0, 0, size)
        p.drawLine(0, size // 2, size // 2, size)
        p.drawLine(size // 2, 0, size, size // 2)
        p.drawLine(size // 2, 0, 0, size // 2)
        p.drawLine(size, size // 2, size // 2, size)

    elif "DIAGONAL DOWN" in pname:
        step = max(6, size // 4)
        for offset in range(-size, size * 2, step):
            p.drawLine(offset, 0, offset + size, size)

    elif "CONCRETO" in pname:
        p.setPen(QPen(color, 1.0))
        p.drawLine(5, 5, 11, 5); p.drawLine(11, 5, 8, 10); p.drawLine(8, 10, 5, 5)
        p.drawLine(18, 18, 24, 18); p.drawLine(24, 18, 21, 23); p.drawLine(21, 23, 18, 18)
        p.drawLine(20, 4, 25, 4); p.drawLine(25, 4, 22, 8); p.drawLine(22, 8, 20, 4)
        p.drawPoint(3, 17); p.drawPoint(15, 9); p.drawPoint(27, 7)
        p.drawPoint(11, 25); p.drawPoint(23, 3); p.drawPoint(29, 27); p.drawPoint(10, 30)

    elif "TIERRA" in pname:
        p.setPen(QPen(color, 1.1))
        p.drawLine(2, 6, 14, 6); p.drawLine(2, 10, 14, 10); p.drawLine(2, 14, 14, 14)
        p.drawLine(18, 20, 30, 20); p.drawLine(18, 24, 30, 24); p.drawLine(18, 28, 30, 28)

    elif "ARENA" in pname:
        p.setPen(QPen(color, 1.2))
        dots = [
            (4, 5), (12, 8), (20, 4), (28, 12), (8, 18), (18, 16),
            (26, 22), (6, 28), (14, 26), (22, 30), (30, 28), (16, 2)
        ]
        for x, y in dots:
            p.drawPoint(x, y)

    elif "CROSSWALK" in pname:
        p.fillRect(0, 4, size, 8, QBrush(color))
        p.fillRect(0, 20, size, 8, QBrush(color))

    elif "AISLANTE" in pname:
        path = QPainterPath()
        path.moveTo(0, size // 2)
        path.cubicTo(size // 4, -4, size // 4, size + 4, size // 2, size // 2)
        path.cubicTo(3 * size // 4, -4, 3 * size // 4, size + 4, size, size // 2)
        p.drawPath(path)

    elif "SOLID_BLACK" in pname:
        p.fillRect(0, 0, size, size, QBrush(color))

    elif "SOLID_GRAY" in pname:
        p.fillRect(0, 0, size, size, QBrush(QColor("#64748B")))

    else:
        p.fillRect(0, 0, size, size, QBrush(color))

    p.end()
    return pm
