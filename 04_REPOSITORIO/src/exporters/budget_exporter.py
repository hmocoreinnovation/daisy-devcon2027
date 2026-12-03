# -*- coding: utf-8 -*-
"""
Módulo de Exportación de Presupuesto Paramétrico BIM (Excel .xlsx)
Genera el presupuesto detallado de obra civil y estructura para la nave industrial,
integrando todas las categorías cuantificables: Terracerías, Cimentación, Múltiples Firmes,
Muros, Estructura de Acero, Cubierta, Iluminación Cenital, Pluviales y Vanos.
"""

import os
import math
from typing import Optional, List, Dict, Any
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def export_budget_to_excel(warehouse, filepath: str) -> str:
    """
    Genera un presupuesto paramétrico detallado de la nave industrial en formato Excel (.xlsx)
    con cuantificación geométrica, costos unitarios de mercado y resumen ejecutivo por m².
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Presupuesto Paramétrico"
    ws.views.sheetView[0].showGridLines = True

    # Paleta de Colores Corporativos
    NAVY_HEADER = "18283A"
    NAVY_SECTION = "254467"
    ACCENT_ORANGE = "E65A28"
    LIGHT_BG = "F1F5F9"
    HIGHLIGHT_ROW = "EFF6FF"
    WHITE = "FFFFFF"

    # Fuentes y Estilos
    font_title = Font(name="Segoe UI", size=15, bold=True, color="18283A")
    font_subtitle = Font(name="Segoe UI", size=10, italic=True, color="475569")
    font_header = Font(name="Segoe UI", size=11, bold=True, color=WHITE)
    font_section = Font(name="Segoe UI", size=11, bold=True, color=WHITE)
    font_bold = Font(name="Segoe UI", size=10, bold=True)
    font_normal = Font(name="Segoe UI", size=10)
    font_total = Font(name="Segoe UI", size=12, bold=True, color="0F172A")

    fill_header = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
    fill_section = PatternFill(start_color=NAVY_SECTION, end_color=NAVY_SECTION, fill_type="solid")
    fill_zebra = PatternFill(start_color=HIGHLIGHT_ROW, end_color=HIGHLIGHT_ROW, fill_type="solid")
    fill_total = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    fill_kpi = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")

    thin_border_side = Side(border_style="thin", color="CBD5E1")
    double_bottom_side = Side(border_style="double", color="1E293B")
    border_cell = Border(left=thin_border_side, right=thin_border_side, top=thin_border_side, bottom=thin_border_side)
    border_total = Border(top=thin_border_side, bottom=double_bottom_side)

    # 1. Parámetros Geométricos del Modelo
    w = float(warehouse.width_x)
    l = float(warehouse.length_y)
    area_m2 = w * l
    clear_h = float(warehouse.clear_height)
    parapet = float(warehouse.parapet_height)
    perim_m = 2.0 * (w + l)
    is_tu = "tilt" in warehouse.wall_system.lower()
    system_name = "Tilt-up de Concreto" if is_tu else "Precolado de Concreto (Precast)"

    grids = warehouse.calculate_grids()
    n_cols_x = len(grids["Grids_X"])
    n_cols_y = len(grids["Grids_Y"])
    total_cols = n_cols_x * n_cols_y
    pieces_per_bay = max(1, getattr(warehouse, 'walls_per_bay', 2))
    bays_x = max(1, n_cols_x - 1)
    bays_y = max(1, n_cols_y - 1)
    total_wall_panels = 2 * (bays_x * pieces_per_bay) + 2 * (bays_y * pieces_per_bay)

    slope_pct = float(warehouse.slope_percent)
    half_span = min(w, l) / 2.0
    slope_rise = half_span * (slope_pct / 100.0)
    slope_hypot = math.hypot(l / 2.0, slope_rise)
    real_roof_area = 2.0 * (w * slope_hypot)

    # Terracerías
    base_th = float(getattr(warehouse, 'base_thickness', 0.20))
    subbase_th = float(getattr(warehouse, 'subbase_thickness', 0.20))
    subrasante_th = float(getattr(warehouse, 'subrasante_thickness', 0.30))

    # Cimentación
    fw = float(getattr(warehouse, 'foundation_isolated_width', 2.50))
    fl = float(getattr(warehouse, 'foundation_isolated_length', 2.50))
    fd = float(getattr(warehouse, 'foundation_isolated_depth', 0.60))
    vol_zapata_u = fw * fl * fd
    has_pedestal = getattr(warehouse, 'foundation_has_pedestal', True)
    pw = float(getattr(warehouse, 'foundation_pedestal_width', 0.60))
    pl = float(getattr(warehouse, 'foundation_pedestal_length', 0.60))
    ph = float(getattr(warehouse, 'foundation_pedestal_height', 0.90))
    vol_pedestal_u = pw * pl * ph if has_pedestal else 0.0

    wall_fw = float(getattr(warehouse, 'wall_foundation_width', 1.20))
    wall_fd = float(getattr(warehouse, 'wall_foundation_depth', 0.40))

    # Muros y Vanos
    openings = getattr(warehouse, 'placed_wall_openings', [])
    openings_area = sum(float(op.get("width_m", 1.2)) * float(op.get("height_m", 2.2)) for op in openings)
    avg_side_h = clear_h + (slope_rise / 2.0) + parapet
    gross_wall_area = 2.0 * (w * clear_h) + 2.0 * (l * avg_side_h)
    net_wall_area = max(0.0, gross_wall_area - openings_area)
    vertical_joints_len = total_wall_panels * avg_side_h

    n_docks = sum(1 for op in openings if op.get("opening_type") == "DOCKS")
    n_rapid = sum(1 for op in openings if op.get("opening_type") == "RAPID_DOOR")
    n_emerg = sum(1 for op in openings if op.get("opening_type") == "EMERGENCY_DOOR")
    n_ko = sum(1 for op in openings if op.get("opening_type") == "KNOCK_OUT")
    n_win = sum(1 for op in openings if op.get("opening_type") == "WINDOW")
    n_louver = sum(1 for op in openings if op.get("opening_type") == "LOUVER")
    n_exhaust = sum(1 for op in openings if op.get("opening_type") == "EXHAUST")

    # Skylights
    skylights = warehouse.calculate_skylights() if hasattr(warehouse, 'calculate_skylights') else []
    n_sky = len(skylights)
    sky_w = float(getattr(warehouse, 'skylight_width', 1.5))
    sky_l = float(getattr(warehouse, 'skylight_length', 24.0))
    sky_tot_area = sum(float(s.get("area", sky_w * sky_l)) for s in skylights) if skylights else (area_m2 * 0.05)
    sky_type_name = "Domo Termoformado" if getattr(warehouse, 'skylight_type', 'domo') == "domo" else "Lámina Traslúcida Acrílica"

    # Firmes
    firmes = warehouse.get_firmes() if hasattr(warehouse, 'get_firmes') else []
    total_firme_area = 0.0
    total_firme_vol = 0.0
    for f in firmes:
        f_pts = f.get("points", [])
        fa, fp, _ = warehouse.calc_firme_metrics(f_pts) if len(f_pts) >= 3 else (area_m2, perim_m, 0.0)
        f_th = float(f.get("thickness", getattr(warehouse, 'firme_thickness', 0.15)))
        total_firme_area += fa
        total_firme_vol += fa * f_th

    # 2. Encabezado del Proyecto
    ws.merge_cells("A1:G1")
    ws["A1"] = "HMO WAREHOUSE 3.0 — PRESUPUESTO PARAMÉTRICO DE CONSTRUCCIÓN"
    ws["A1"].font = font_title

    ws.merge_cells("A2:G2")
    ws["A2"] = f"Proyecto: {warehouse.project_name} | Sistema: {system_name} | Versión BIM 2026"
    ws["A2"].font = font_subtitle

    # Cuadro de Metadatos
    metadata = [
        ("Dimensiones (Ancho x Largo):", f"{w:.2f} m x {l:.2f} m", "Área Huella de Nave:", f"{area_m2:,.2f} m²"),
        ("Altura Libre (Clear Height):", f"{clear_h:.2f} m", "Perímetro Muros:", f"{perim_m:,.2f} m"),
        ("Pretil Perimetral:", f"{parapet:.2f} m", "Total Columnas:", f"{total_cols} columnas"),
        ("Despiece de Muros:", f"{total_wall_panels} paneles ({pieces_per_bay}/bahía)", "Vanos Emplazados:", f"{len(openings)} elementos"),
    ]

    cur_row = 4
    for label1, val1, label2, val2 in metadata:
        ws.cell(row=cur_row, column=1, value=label1).font = font_bold
        ws.cell(row=cur_row, column=2, value=val1).font = font_normal
        ws.cell(row=cur_row, column=4, value=label2).font = font_bold
        ws.cell(row=cur_row, column=5, value=val2).font = font_normal
        cur_row += 1

    cur_row += 1

    # 3. Tabla de Conceptos de Presupuesto
    headers = ["Clave", "Descripción del Concepto", "Unidad", "Cantidad", "P. Unitario ($)", "Importe ($)", "% Inc."]
    for col_idx, h_text in enumerate(headers, 1):
        cell = ws.cell(row=cur_row, column=col_idx, value=h_text)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border_cell
    cur_row += 1

    # Construcción Dinámica de Secciones (Solo conceptos efectivamente modelados)
    budget_sections = []

    is_nave_modeled = bool(getattr(warehouse, 'is_modeled', False))
    col_foundations_dict = getattr(warehouse, 'column_foundations', {}) or {}
    col_foundations_modeled = len(col_foundations_dict) > 0
    wall_f_modeled = bool(getattr(warehouse, 'wall_foundation_modeled', False) and not ("precast" in warehouse.wall_system.lower()))
    skylights_modeled = bool(getattr(warehouse, 'skylights_modeled', False))

    # 1.0 PRELIMINARES Y TERRACERÍAS (Solo si la nave está modelada)
    if is_nave_modeled:
        budget_sections.append((
            "1.0 PRELIMINARES Y TERRACERÍAS",
            [
                ("1.1", "Trazo, nivelación topográfica y despalme de terreno natural e=20cm", "m²", round(area_m2 * 1.15, 2), 65.0),
                ("1.2", f"Mejoramiento y compactación de capa subrasante e={int(subrasante_th*100)}cm al 95% proctor", "m³", round((area_m2 * 1.15) * subrasante_th, 2), 320.0),
                ("1.3", f"Sub-base granular seleccionada compactada e={int(subbase_th*100)}cm", "m³", round(area_m2 * subbase_th, 2), 380.0),
                ("1.4", f"Base hidráulica triturada y estabilizada e={int(base_th*100)}cm compactada al 100%", "m³", round(area_m2 * base_th, 2), 450.0),
            ]
        ))

    # 2.0 CIMENTACIÓN Y SUBESTRUCTURA (Solo conceptos modelados con botón de acción)
    ciment_items = []
    if col_foundations_modeled:
        n_col_fdn = len(col_foundations_dict)
        ciment_items.append(("2.1", f"Zapatas aisladas de concreto armado f'c=250 kg/cm² ({fw:.2f}x{fl:.2f}x{fd:.2f}m)", "pza", n_col_fdn, round(12000.0 + vol_zapata_u * 3200.0, 2)))
        if has_pedestal:
            ciment_items.append(("2.2", f"Pedestales/dados de concreto f'c=250 kg/cm² ({pw:.2f}x{pl:.2f}x{ph:.2f}m) con pernos", "pza", n_col_fdn, round(4500.0 + vol_pedestal_u * 3400.0, 2)))
    if wall_f_modeled:
        ciment_items.append(("2.3", f"Zapatas corridas perimetrales para desplante de muros (B={wall_fw:.2f}m, H={wall_fd:.2f}m)", "ml", round(perim_m, 2), 2950.0))
    if ciment_items:
        budget_sections.append(("2.0 CIMENTACIÓN Y SUBESTRUCTURA", ciment_items))

    # 3.0 FIRMES Y PAVIMENTOS DE CONCRETO (Solo si la nave está modelada)
    if is_nave_modeled:
        firme_items = []
        f_idx = 1
        if firmes:
            for f in firmes:
                f_name = f.get("name", f"Firme {f_idx}")
                f_type = f.get("floor_type") or getattr(warehouse, 'selected_floor_type', 'Floor: HMO_CONCRETE PAVEMENT_6"')
                f_th = float(f.get("thickness", getattr(warehouse, 'firme_thickness', 0.15)))
                f_pts = f.get("points", [])
                fa, fp, _ = warehouse.calc_firme_metrics(f_pts) if len(f_pts) >= 3 else (area_m2, perim_m, 0.0)
                pu_firme = round(780.0 * (f_th / 0.15), 2)
                desc = f"Firme de concreto pulido {f_name} e={int(f_th*100)}cm [{f_type}] f'c=250 kg/cm² con fibra sintética"
                firme_items.append((f"3.{f_idx}", desc, "m²", round(fa, 2), pu_firme))
                f_idx += 1
        else:
            floor_th = float(getattr(warehouse, 'firme_thickness', 0.15))
            f_type = getattr(warehouse, 'selected_floor_type', 'Floor: HMO_CONCRETE PAVEMENT_6"')
            firme_items.append(("3.1", f"Losa de piso industrial Nave Principal e={int(floor_th*100)}cm [{f_type}] con fibra", "m²", round(area_m2, 2), 780.0))
            f_idx += 1

        firme_items.append((f"3.{f_idx}", "Corte con disco y sellado elastomérico de juntas de contracción y dilatación en firmes", "ml", round(perim_m * 2.5, 2), 85.0))
        budget_sections.append(("3.0 FIRMES Y PAVIMENTOS DE CONCRETO", firme_items))

    # 4.0 MUROS PERIMETRALES (Solo si la nave está modelada)
    if is_nave_modeled:
        budget_sections.append((
            f"4.0 MUROS PERIMETRALES ({system_name.upper()})",
            [
                ("4.1", f"Suministro, colado e izaje de paneles de concreto ({system_name}) incluye herrajes", "m²", round(net_wall_area, 2), 1650.0 if is_tu else 1920.0),
                ("4.2", "Sellado elastomérico de poliuretano en juntas verticales modulares entre paneles", "ml", round(vertical_joints_len, 2), 125.0),
                ("4.3", "Remates, goterones y tapajuntas de lámina galvanizada en coronamiento de pretil", "ml", round(perim_m, 2), 340.0),
            ]
        ))

    # 5.0 ESTRUCTURA METÁLICA VERTICAL Y CUBIERTA (Solo si la nave está modelada)
    if is_nave_modeled:
        budget_sections.append((
            "5.0 ESTRUCTURA METÁLICA Y CUBIERTA",
            [
                ("5.1", "Columnas de acero estructural A572 Gr. 50 (fabricación, pintura de taller y montaje)", "ton", round((total_cols * clear_h * 75.0) / 1000.0, 2), 58000.0),
                ("5.2", "Placas base de acero A36 y 4 pernos de anclaje de alta resistencia por columna", "jgo", total_cols, 4500.0),
                ("5.3", "Marcos principales de cubierta (Armaduras / Vigas IPR) y largueros de soporte", "ton", round((area_m2 * 26.0) / 1000.0, 2), 56000.0),
                ("5.4", "Viguetas secundarias / Joists de alma abierta y polines C galvanizados", "ton", round((area_m2 * 14.0) / 1000.0, 2), 54000.0),
                ("5.5", "Contraventeos de cubierta (X-Bracing) y marcos rígidos de fachada", "lote", 1.0, 240000.0),
            ]
        ))

    # 6.0 SISTEMA DE TECHUMBRE, AISLAMIENTO E ILUMINACIÓN CENITAL
    roof_budget_items = []
    if is_nave_modeled:
        roof_budget_items.append(("6.1", "Cubierta de lámina engargolada SSR KR-18 cal. 24 Galvalume continuo dos aguas", "m²", round(real_roof_area, 2), 540.0))
        roof_budget_items.append(("6.2", "Aislamiento termo-acústico de fibra de vidrio con vinil reforzado e=3\" (R-10)", "m²", round(real_roof_area, 2), 230.0))
    if skylights_modeled and n_sky > 0:
        roof_budget_items.append(("6.3", f"{sky_type_name} ({sky_w:.1f}x{sky_l:.1f}m) para iluminación cenital natural", "pza", n_sky, 18500.0))
    if getattr(warehouse, "catwalk_modeled", False) and hasattr(warehouse, "calculate_catwalks"):
        cws_b = warehouse.calculate_catwalks()
        cw_ml_b = round(sum(float(c.get("length", 0.0)) for c in cws_b), 2)
        cw_w_b = float(getattr(warehouse, "catwalk_width", 0.60))
        if cw_ml_b > 0:
            roof_budget_items.append((
                "6.4",
                f"Paso de gato metálico antiderrapante en cubierta (Ancho: {cw_w_b:.2f} m)",
                "ml",
                cw_ml_b,
                1850.0,
            ))
    if roof_budget_items:
        budget_sections.append((
            "6.0 CUBIERTA, AISLAMIENTO E ILUMINACIÓN CENITAL",
            roof_budget_items
        ))

    # 7.0 DRENAJE PLUVIAL (Solo si la Nave ha sido modelada)
    if is_nave_modeled:
        budget_sections.append((
            "7.0 DRENAJE PLUVIAL",
            [
                ("7.1", "Canalones pluviales perimetrales de lámina galvanizada cal. 22 des. 90cm", "ml", round(2.0 * w, 2), 1150.0),
                ("7.2", "Bajadas de agua pluvial (BAP) tubería PVC industrial Ø 8\" fijada a muro", "pza", 2 * n_cols_x, 3800.0),
            ]
        ))

    # 8.0 PUERTAS, ANDENES, VANOS Y ACCESORIOS (Solo los efectivamente modelados)
    acc_items = []
    a_idx = 1
    if n_docks > 0:
        acc_items.append((f"8.{a_idx}", "Puertas de andén seccionales insuladas 9'x10' con sellos y bumpers", "pza", n_docks, 85000.0))
        a_idx += 1
        acc_items.append((f"8.{a_idx}", "Rampa niveladora mecánica de fosa 6'x8' capacidad 30,000 lbs", "pza", n_docks, 125000.0))
        a_idx += 1
    if n_rapid > 0:
        acc_items.append((f"8.{a_idx}", "Cortinas rápidas de lona enrollable motorizada para andén/montacargas", "pza", n_rapid, 95000.0))
        a_idx += 1
    if n_ko > 0:
        acc_items.append((f"8.{a_idx}", "Paneles Knock-Out provisionales para crecimiento futuro de andén", "pza", n_ko, 42000.0))
        a_idx += 1
    if n_emerg > 0:
        acc_items.append((f"8.{a_idx}", "Puertas peatonales de emergencia metálicas con barra antipánico", "pza", n_emerg, 24500.0))
        a_idx += 1
    if n_win > 0:
        acc_items.append((f"8.{a_idx}", "Ventanas fijas de aluminio y cristal para iluminación perimetral", "pza", n_win, 9200.0))
        a_idx += 1
    if n_louver > 0:
        acc_items.append((f"8.{a_idx}", "Louvers de ventilación pasiva de aluminio", "pza", n_louver, 12800.0))
        a_idx += 1
    if n_exhaust > 0:
        acc_items.append((f"8.{a_idx}", "Extractores atmosféricos / axiales de cubierta tipo venturi", "pza", n_exhaust, 38000.0))
        a_idx += 1

    if acc_items:
        budget_sections.append(("8.0 PUERTAS, ANDENES Y ACCESORIOS", acc_items))

    data_start_row = cur_row
    item_rows = []

    for sec_title, items in budget_sections:
        # Fila de Sección
        ws.merge_cells(start_row=cur_row, start_column=1, end_row=cur_row, end_column=7)
        sec_cell = ws.cell(row=cur_row, column=1, value=sec_title)
        sec_cell.font = font_section
        sec_cell.fill = fill_section
        ws.row_dimensions[cur_row].height = 22
        cur_row += 1

        for c_idx, (code, desc, unit, qty, unit_price) in enumerate(items):
            ws.cell(row=cur_row, column=1, value=code).alignment = Alignment(horizontal="center")
            ws.cell(row=cur_row, column=2, value=desc)
            ws.cell(row=cur_row, column=3, value=unit).alignment = Alignment(horizontal="center")
            
            c_qty = ws.cell(row=cur_row, column=4, value=qty)
            c_qty.number_format = "#,##0.00" if isinstance(qty, float) else "#,##0"
            c_qty.alignment = Alignment(horizontal="right")

            c_pu = ws.cell(row=cur_row, column=5, value=unit_price)
            c_pu.number_format = "$ #,##0.00"
            c_pu.alignment = Alignment(horizontal="right")

            # Fórmula de Importe = Cantidad * P. Unitario
            c_imp = ws.cell(row=cur_row, column=6, value=f"=D{cur_row}*E{cur_row}")
            c_imp.number_format = "$ #,##0.00"
            c_imp.alignment = Alignment(horizontal="right")

            item_rows.append(cur_row)

            # Estilo zebra alternado
            if c_idx % 2 == 1:
                for cc in range(1, 8):
                    ws.cell(row=cur_row, column=cc).fill = fill_zebra

            for cc in range(1, 8):
                ws.cell(row=cur_row, column=cc).font = font_normal
                ws.cell(row=cur_row, column=cc).border = border_cell

            cur_row += 1

    data_end_row = cur_row - 1

    # 4. Totales y Fórmulas de Resumen
    cur_row += 1
    subtotal_row = cur_row
    ws.merge_cells(start_row=subtotal_row, start_column=1, end_row=subtotal_row, end_column=5)
    c_sub_label = ws.cell(row=subtotal_row, column=1, value="SUBTOTAL DIRECTO DE CONSTRUCCIÓN:")
    c_sub_label.font = font_bold
    c_sub_label.alignment = Alignment(horizontal="right")
    
    # Suma de todas las filas de conceptos
    if item_rows:
        sum_terms = "+".join([f"F{r}" for r in item_rows])
        c_sub_val = f"={sum_terms}"
    else:
        c_sub_val = 0.0
    c_sub = ws.cell(row=subtotal_row, column=6, value=c_sub_val)
    c_sub.font = font_bold
    c_sub.number_format = "$ #,##0.00"
    c_sub.alignment = Alignment(horizontal="right")
    ws.cell(row=subtotal_row, column=7, value="100.0%").font = font_bold

    cur_row += 1

    # IVA (16%)
    iva_row = cur_row
    ws.merge_cells(start_row=iva_row, start_column=1, end_row=iva_row, end_column=5)
    c_iva_label = ws.cell(row=iva_row, column=1, value="I.V.A. (16%):")
    c_iva_label.font = font_normal
    c_iva_label.alignment = Alignment(horizontal="right")
    c_iva = ws.cell(row=iva_row, column=6, value=f"=F{subtotal_row}*0.16")
    c_iva.font = font_normal
    c_iva.number_format = "$ #,##0.00"
    c_iva.alignment = Alignment(horizontal="right")
    cur_row += 1

    # TOTAL PRESUPUESTO
    total_row = cur_row
    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=5)
    c_tot_label = ws.cell(row=total_row, column=1, value="TOTAL PRESUPUESTO PARAMÉTRICO:")
    c_tot_label.font = font_total
    c_tot_label.alignment = Alignment(horizontal="right")
    for cc in range(1, 8):
        ws.cell(row=total_row, column=cc).fill = fill_total
        ws.cell(row=total_row, column=cc).border = border_total

    c_tot = ws.cell(row=total_row, column=6, value=f"=F{subtotal_row}+F{iva_row}")
    c_tot.font = font_total
    c_tot.number_format = "$ #,##0.00"
    c_tot.alignment = Alignment(horizontal="right")
    cur_row += 2

    # KPI: Costo por Metro Cuadrado de Nave
    kpi_row = cur_row
    ws.merge_cells(start_row=kpi_row, start_column=1, end_row=kpi_row, end_column=5)
    c_kpi_label = ws.cell(row=kpi_row, column=1, value="INDICADOR CLAVE — COSTO PARAMÉTRICO POR M² DE CONSTRUCCIÓN:")
    c_kpi_label.font = Font(name="Segoe UI", size=11, bold=True, color="92400E")
    c_kpi_label.alignment = Alignment(horizontal="right")
    
    c_kpi = ws.cell(row=kpi_row, column=6, value=f"=F{subtotal_row}/{area_m2:.2f}")
    c_kpi.font = Font(name="Segoe UI", size=12, bold=True, color="92400E")
    c_kpi.number_format = "$ #,##0.00 / m²"
    c_kpi.alignment = Alignment(horizontal="right")
    for cc in range(1, 7):
        ws.cell(row=kpi_row, column=cc).fill = fill_kpi

    # Rellenar porcentajes de incidencia en columna G
    for r in item_rows:
        cell_pct = ws.cell(row=r, column=7, value=f"=F{r}/F${subtotal_row}")
        cell_pct.number_format = "0.0%"
        cell_pct.alignment = Alignment(horizontal="center")

    # 5. Ajuste automático de ancho de columnas
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row in (1, 2) or (cell.row > data_end_row and cell.column < 6):
                continue
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 58
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 16
    ws.column_dimensions["E"].width = 18
    ws.column_dimensions["F"].width = 22
    ws.column_dimensions["G"].width = 12

    wb.save(filepath)
    return filepath
