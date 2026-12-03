# -*- coding: utf-8 -*-
"""
Lucide Icons Provider for PyQt6
Renders modern, crisp, vector-based Lucide Icons with custom size, stroke color, and high-DPI caching.
Replaces emoji characters across the application for a professional architectural CAD aesthetic.
"""

import os
import re
from PyQt6.QtCore import QByteArray, Qt, QSize
from PyQt6.QtGui import QIcon, QPixmap, QPainter
from PyQt6.QtSvg import QSvgRenderer

_REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_ICONS_DIR = os.path.join(_REPO_DIR, "assets", "icons")

_PIXMAP_CACHE: dict = {}
_ICON_CACHE: dict = {}


def _get_svg_raw(name: str) -> str:
    """Carga el contenido SVG original de un icono de Lucide."""
    filename = f"{name}.svg" if not name.endswith(".svg") else name
    path = os.path.join(_ICONS_DIR, filename)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception:
            pass
    return ""


def get_lucide_pixmap(name: str, color: str = "#FFFFFF", size: int = 18, stroke_width: float = None) -> QPixmap:
    """
    Renderiza un icono Lucide como QPixmap transparente de alta resolución.
    """
    cache_key = (name, color, size, stroke_width)
    if cache_key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[cache_key]

    svg_text = _get_svg_raw(name)
    if not svg_text:
        fallback = QPixmap(size, size)
        fallback.fill(Qt.GlobalColor.transparent)
        return fallback

    # Reemplazar color de trazo currentColor por el color especificado
    if color:
        svg_text = svg_text.replace('stroke="currentColor"', f'stroke="{color}"')
        svg_text = svg_text.replace('currentColor', color)

    # Opcional: modificar ancho de trazo
    if stroke_width is not None:
        svg_text = re.sub(r'stroke-width="[^"]+"', f'stroke-width="{stroke_width}"', svg_text)

    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()

    _PIXMAP_CACHE[cache_key] = pix
    return pix


def get_lucide_icon(name: str, color: str = "#FFFFFF", size: int = 18, stroke_width: float = None) -> QIcon:
    """
    Retorna un QIcon de PyQt6 con el icono Lucide renderizado al tamaño y color indicados.
    """
    cache_key = (name, color, size, stroke_width)
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]

    pix = get_lucide_pixmap(name, color=color, size=size, stroke_width=stroke_width)
    icon = QIcon(pix)
    _ICON_CACHE[cache_key] = icon
    return icon
