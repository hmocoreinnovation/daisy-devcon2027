"""
Módulo de Soporte Universal de Unidades para QDoubleSpinBox
Permite a los usuarios ingresar dimensiones en pies (') o pulgadas (")
y las convierte automáticamente a metros en cualquier control numérico de la app.
"""

import re
from PyQt6.QtWidgets import QDoubleSpinBox
from PyQt6.QtGui import QValidator


def parse_dimension_to_meters(text: str) -> float | None:
    """
    Convierte una expresión de texto que represente una dimensión (en sistema métrico o imperial)
    a metros (float).
    
    Soporta:
    - Pies: 2', 2 ft, 2.5', 2.5 ft, 2 feet, 2 pies
    - Pulgadas: 24", 24 in, 6", 6.5 in, 24 pulg, 24 pulgadas
    - Combinados pies y pulgadas: 2' 6", 2'-6", 2'6", 2' 6 1/2", 2'-6 1/2"
    - Fracciones de pulgada: 1/2", 3/4 in, 2 1/2", 2-1/2"
    - Métrico estándar: 0.60, 0.60 m, 120.00, 12.5 m (admite coma o punto decimal)
    """
    if not text:
        return None
    s = text.strip().replace(',', '.')
    
    # 1. Quitar sufijo de metros si existe (ej. "0.60 m", "12.5m")
    m_metric = re.match(r'^([+-]?\d+(?:\.\d+)?)\s*(?:m|mts|metro|metros)?$', s, re.IGNORECASE)
    if m_metric:
        return float(m_metric.group(1))

    # 2. Formatos combinados pies y pulgadas:
    # 2' 6", 2'-6", 2'6", 2' 6 1/2", 2'-6 1/2", 2'
    ft_in_pattern = r'''^(?P<ft>[+-]?\d+(?:\.\d+)?)\s*(?:'|ft|feet|pies|pie)\s*(?:[- ]\s*)?(?:(?P<inch>\d+(?:\.\d+)?)(?:\s+(?P<num>\d+)/(?P<den>\d+))?|(?P<frac_only>\d+/\d+))?\s*(?:\"|''|in|inch|inches|pulg|pulgadas)?$'''
    m_ft_in = re.match(ft_in_pattern, s, re.IGNORECASE)
    if m_ft_in:
        ft = float(m_ft_in.group('ft'))
        inch = 0.0
        if m_ft_in.group('inch'):
            inch += float(m_ft_in.group('inch'))
        if m_ft_in.group('num') and m_ft_in.group('den'):
            inch += float(m_ft_in.group('num')) / float(m_ft_in.group('den'))
        elif m_ft_in.group('frac_only'):
            n, d = m_ft_in.group('frac_only').split('/')
            inch += float(n) / float(d)
        
        sign = -1.0 if ft < 0 else 1.0
        return sign * (abs(ft) * 0.3048 + inch * 0.0254)

    # 3. Solo pulgadas con fracción: 2 1/2", 1/2", 2-1/2 in
    inch_frac_pattern = r'''^(?P<sign>[+-])?(?:(?P<whole>\d+)[- ]\s*)?(?P<num>\d+)/(?P<den>\d+)\s*(?:\"|''|in|inch|inches|pulg|pulgadas)?$'''
    m_frac = re.match(inch_frac_pattern, s, re.IGNORECASE)
    if m_frac:
        whole = float(m_frac.group('whole') or 0.0)
        frac = float(m_frac.group('num')) / float(m_frac.group('den'))
        total_in = whole + frac
        if m_frac.group('sign') == '-':
            total_in = -total_in
        return total_in * 0.0254

    # 4. Solo pulgadas decimal o entero: 24", 24 in, 6", 6.5 in, 24 pulg
    inch_pattern = r'''^(?P<val>[+-]?\d+(?:\.\d+)?)\s*(?:\"|''|in|inch|inches|pulg|pulgadas)$'''
    m_inch = re.match(inch_pattern, s, re.IGNORECASE)
    if m_inch:
        return float(m_inch.group('val')) * 0.0254

    # 5. Solo pies decimal o entero: 2', 2 ft, 2.5', 2.5 ft
    feet_pattern = r'''^(?P<val>[+-]?\d+(?:\.\d+)?)\s*(?:'|ft|feet|pies|pie)$'''
    m_feet = re.match(feet_pattern, s, re.IGNORECASE)
    if m_feet:
        return float(m_feet.group('val')) * 0.3048

    return None


class DimensionSpinBox(QDoubleSpinBox):
    """
    QDoubleSpinBox especializado en dimensiones arquitectónicas/estructurales.
    Admite entrada en pies (') y pulgadas (") convirtiéndolos automáticamente a metros.
    """
    def validate(self, input_text: str, pos: int):
        clean = input_text.strip()
        if not clean:
            return (QValidator.State.Intermediate, input_text, pos)
        if self.suffix() and clean.endswith(self.suffix().strip()):
            clean = clean[:-len(self.suffix().strip())].strip()
        if self.prefix() and clean.startswith(self.prefix().strip()):
            clean = clean[len(self.prefix().strip()):].strip()
        val = parse_dimension_to_meters(clean)
        if val is not None:
            return (QValidator.State.Acceptable, input_text, pos)
        allowed = set("0123456789.,-+ '/\"ftFeEtinIchNpulgadsmM")
        if all(c in allowed for c in input_text):
            return (QValidator.State.Intermediate, input_text, pos)
        return super().validate(input_text, pos)

    def valueFromText(self, text: str) -> float:
        clean = text.strip()
        if self.suffix() and clean.endswith(self.suffix().strip()):
            clean = clean[:-len(self.suffix().strip())].strip()
        if self.prefix() and clean.startswith(self.prefix().strip()):
            clean = clean[len(self.prefix().strip()):].strip()
        val = parse_dimension_to_meters(clean)
        if val is not None:
            return float(val)
        try:
            return super().valueFromText(text)
        except Exception:
            try:
                return float(clean.replace(',', '.'))
            except Exception:
                return self.value()


_PATCH_APPLIED = False

def enable_universal_dimension_converter():
    """
    Habilita soporte universal de conversión de unidades (pies y pulgadas -> metros)
    en TODOS los QDoubleSpinBox de la aplicación.
    """
    global _PATCH_APPLIED
    if _PATCH_APPLIED:
        return
    _PATCH_APPLIED = True

    orig_validate = QDoubleSpinBox.validate
    orig_valueFromText = QDoubleSpinBox.valueFromText

    def patched_validate(self, input_text: str, pos: int):
        clean = input_text.strip()
        if not clean:
            return (QValidator.State.Intermediate, input_text, pos)
        if self.suffix() and clean.endswith(self.suffix().strip()):
            clean = clean[:-len(self.suffix().strip())].strip()
        if self.prefix() and clean.startswith(self.prefix().strip()):
            clean = clean[len(self.prefix().strip()):].strip()
        val = parse_dimension_to_meters(clean)
        if val is not None:
            return (QValidator.State.Acceptable, input_text, pos)
        allowed = set("0123456789.,-+ '/\"ftFeEtinIchNpulgadsmM")
        if all(c in allowed for c in input_text):
            return (QValidator.State.Intermediate, input_text, pos)
        return orig_validate(self, input_text, pos)

    def patched_valueFromText(self, text: str) -> float:
        clean = text.strip()
        if self.suffix() and clean.endswith(self.suffix().strip()):
            clean = clean[:-len(self.suffix().strip())].strip()
        if self.prefix() and clean.startswith(self.prefix().strip()):
            clean = clean[len(self.prefix().strip()):].strip()
        val = parse_dimension_to_meters(clean)
        if val is not None:
            return float(val)
        try:
            return orig_valueFromText(self, text)
        except Exception:
            try:
                return float(clean.replace(',', '.'))
            except Exception:
                return self.value()

    QDoubleSpinBox.validate = patched_validate
    QDoubleSpinBox.valueFromText = patched_valueFromText
