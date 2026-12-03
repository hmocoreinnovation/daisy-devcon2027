import json
import os

DEFAULT_CATALOG = {
    "WallTypes": [
        "HMO_MURO_PRECOLADO_20cm",
        "HMO_MURO_TILT_UP_20cm",
        "HMO_MURO_TILT_UP_15cm",
        "HMO_MURO_BLOCK_20cm",
        "HMO_MURO_LAMINA_SANDWICH",
        "Generic - 200mm",
        "Generic - 150mm"
    ],
    "PrimaryColumnTypes": [
        "HMO_COLUMNA_HSS_500x500x12.7",
        "HMO_COLUMNA_HSS_400x400x12.7",
        "HMO_COLUMNA_HSS_350x350x9.5",
        "HMO_COLUMNA_W_W14X90",
        "HMO_COLUMNA_W_W14X120",
        "HMO_COLUMNA_CONCRETO_50x50",
        "W-Wide Flange-Column: W14X90"
    ],
    "SecundaryColumnTypes": [
        "HMO_COLUMNA_HSS_300x300x9.5",
        "HMO_COLUMNA_HSS_250x250x6.4",
        "HMO_COLUMNA_W_W12X53",
        "HMO_COLUMNA_W_W10X49",
        "W-Wide Flange-Column: W12X53"
    ],
    "TrussFramingTypes": [
        "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m",
        "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.50m",
        "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.80m",
        "HMO_ARMADURA_JOIST_LH: H=1.00m"
    ],
    "MainBeamTypes": [
        "HMO_IPR_BEAM: IPR_24x76",
        "HMO_IPR_BEAM: IPR_21x62",
        "HMO_IPR_BEAM: IPR_18x50",
        "HMO_VIGA_W: W16X31"
    ],
    "JoistTypes": [
        "HMO_JOIST: JOIST_H=0.50m",
        "HMO_JOIST: JOIST_H=0.60m",
        "HMO_JOIST: JOIST_H=0.80m",
        "HMO_JOIST: JOIST_H=0.40m"
    ],
    "PerimetralFramingTypes": [
        "HMO_VIGA_W_W16X31",
        "HMO_VIGA_W_W18X35",
        "HMO_VIGA_POLIN_C_10x2.5",
        "HMO_VIGA_POLIN_C_12x3.5",
        "W-Wide Flange: W16X31"
    ],
    "RoofTypes": [
        "HMO_CUBIERTA_KR18_AISLADA",
        "HMO_CUBIERTA_KR24_SSR",
        "HMO_CUBIERTA_PANEL_INSULADO_2in",
        "HMO_CUBIERTA_LAMINA_CAL_24",
        "Generic Roof - 150mm"
    ],
    "FloorTypes": [
        'Floor: HMO_CONCRETE PAVEMENT_6"',
        'Floor: HMO_CONCRETE PAVEMENT_7"',
        'Floor: HMO_CONCRETE PAVEMENT_8"',
        'Floor: HMO_CONCRETE_HEAVY TRAFFIC_8"',
        'Floor: HMO_FIN_EPOXY COLOR/MODEL',
        'Floor: HMO_STEEL DECK_6"',
        'Foundation Slab: HMO_FOUNDATION SLAB_6"'
    ],
    "DockTypes": [
        "HMO_DOCK_CURTAIN_9x10_FT",
        "HMO_DOCK_CURTAIN_8x10_FT",
        "HMO_CORTINA_SECCIONAL_ANDEN_2.74x3.05",
        "Overhead Door - Sectional: 9' x 10'"
    ],
    "EmergencyDoorTypes": [
        "HMO_METAL DOOR_SINGLE: 0.90 x 2.13 m",
        "HMO_METAL DOOR_DOUBLE: 1.80 x 2.13 m",
        "HMO_PUERTA_EMERGENCIA_1H_1.00x2.10",
        "Single-Flush: 36\" x 84\""
    ],
    "RapidCurtainTypes": [
        "HMO_CORTINA_RAMPA_RAPIDA_4.00x4.50",
        "HMO_CORTINA_ENROLLABLE_RAMPA_3.50x4.00",
        "Rolling Door: 12' x 14'"
    ],
    "KOTypes": [
        "HMO_KNOCKOUT_PANEL_DOCK_9x10",
        "HMO_KO_PANEL_3.00x3.50",
        "Generic Knock-Out Panel"
    ],
    "WindowTypes": [
        "HMO_VENTANA_LOUVER_ALUMINIO_1.20x1.20",
        "HMO_VENTANA_FIJA_ALUMINIO_1.50x1.20",
        "HMO_LOUVER_FIJO_1.80x1.20",
        "Fixed: 36\" x 48\""
    ],
    "LouverTypes": [
        "HMO_LOUVER_VENTILACION_2.00x1.50",
        "HMO_LOUVER_VENTILACION_1.50x1.00",
        "Louver - Generic"
    ],
    "ExhaustTypes": [
        "HMO_EXTRACTOR_GRAVEDAD_LINEAL",
        "HMO_EXTRACTOR_ATMOSFERICO_LOUVER",
        "Mechanical Equipment - Exhaust Louver"
    ],
    "GutterTypes": [
        "HMO_CANALON_LAMINA_CAL_22_DES_60",
        "HMO_CANALON_LAMINA_CAL_20_DES_90",
        "Fascia / Gutter - 300x200"
    ],
    "BAPTypes": [
        "HMO_BAP_PVC_6_PULG",
        "HMO_BAP_PVC_8_PULG",
        "HMO_BAJADA_PLUVIAL_FIERRO_6in",
        "Specialty Equipment - BAP"
    ],
    "Levels": [
        {"Name": "NIVEL ANDEN", "Elevation": -1.20},
        {"Name": "NPT+0.00 - FLOOR PLAN", "Elevation": 0.00},
        {"Name": "ALTURA LIBRE", "Elevation": 10.00},
        {"Name": "NSC - ROOF PLAN", "Elevation": 10.90},
        {"Name": "NSM - NIVEL SUPERIOR MURO", "Elevation": 12.10}
    ],
    "LineStyles": [
        "HMO_Continua_1_Black",
        "HMO_Continua_3_Black",
        "HMO_Continua_5_Black",
        "HMO_Demolish_1_Red",
        "HMO_Demolish_5_Red",
        "HMO_Hidden_1_Black",
        "HMO_Hidden_1_Gray",
        "HMO_Hidden_3_Black",
        "HMO_Hidden_5_Black",
        "HMO_BREAK_LINE",
        "HMO_LIFELINE"
    ],
    "FilledRegionTypes": [
        "HMO_DIAGONAL CROSSHATCH (COARSE)",
        "HMO_Diagonal Down (Fine)",
        "HMO_CONCRETO",
        "HMO_SOLID_BLACK",
        "HMO_SOLID_GRAY",
        "HMO_TIERRA",
        "HMO_ARENA",
        "HMO_CROSSWALK",
        "HMO_AISLANTE"
    ],
    "TextTypes": [
        "HMO_2.50mm_Arial Narrow_W0.85_Opaco",
        "HMO_2.50mm_Arial Narrow_W0.85_Transparente",
        "HMO_TEXT NOTE ESP-ENG_2.5mm"
    ],
    "LineStyleConfigs": {
        "HMO_Continua_1_Black": {
                "weight": 1,
                "width_px": 1.2,
                "color_sheet": "#000000",
                "color_preview": "#FFFFFF",
                "pattern": "SolidLine",
                "label": "Continua Fina (Grosor 1)"
        },
        "HMO_Continua_3_Black": {
                "weight": 3,
                "width_px": 2.2,
                "color_sheet": "#000000",
                "color_preview": "#FFFFFF",
                "pattern": "SolidLine",
                "label": "Continua Media (Grosor 3)"
        },
        "HMO_Continua_5_Black": {
                "weight": 5,
                "width_px": 3.5,
                "color_sheet": "#000000",
                "color_preview": "#FFFFFF",
                "pattern": "SolidLine",
                "label": "Continua Gruesa (Grosor 5)"
        },
        "HMO_Demolish_1_Red": {
                "weight": 1,
                "width_px": 1.2,
                "color_sheet": "#DC2626",
                "color_preview": "#EF4444",
                "pattern": "DashLine",
                "label": "Demolici\u00f3n Fina Roja (Grosor 1)"
        },
        "HMO_Demolish_5_Red": {
                "weight": 5,
                "width_px": 3.5,
                "color_sheet": "#DC2626",
                "color_preview": "#EF4444",
                "pattern": "DashLine",
                "label": "Demolici\u00f3n Gruesa Roja (Grosor 5)"
        },
        "HMO_Hidden_1_Black": {
                "weight": 1,
                "width_px": 1.2,
                "color_sheet": "#000000",
                "color_preview": "#E2E8F0",
                "pattern": "DashLine",
                "label": "Oculta Fina Negra (Grosor 1)"
        },
        "HMO_Hidden_1_Gray": {
                "weight": 1,
                "width_px": 1.2,
                "color_sheet": "#64748B",
                "color_preview": "#94A3B8",
                "pattern": "DashLine",
                "label": "Oculta Fina Gris (Grosor 1)"
        },
        "HMO_Hidden_3_Black": {
                "weight": 3,
                "width_px": 2.2,
                "color_sheet": "#000000",
                "color_preview": "#E2E8F0",
                "pattern": "DashLine",
                "label": "Oculta Media Negra (Grosor 3)"
        },
        "HMO_Hidden_5_Black": {
                "weight": 5,
                "width_px": 3.5,
                "color_sheet": "#000000",
                "color_preview": "#E2E8F0",
                "pattern": "DashLine",
                "label": "Oculta Gruesa Negra (Grosor 5)"
        },
        "HMO_BREAK_LINE": {
                "weight": 2,
                "width_px": 1.8,
                "color_sheet": "#000000",
                "color_preview": "#FFFFFF",
                "pattern": "DashDotLine",
                "label": "L\u00ednea de Quiebre / Corte (Grosor 2)"
        },
        "HMO_LIFELINE": {
                "weight": 3,
                "width_px": 2.2,
                "color_sheet": "#DC2626",
                "color_preview": "#E65A28",
                "pattern": "DashDotDotLine",
                "label": "L\u00ednea de Vida (Grosor 3)"
        }
},
    "FilledRegionConfigs": {
        "HMO_DIAGONAL CROSSHATCH (COARSE)": {
                "foreground_pattern": "Diagonal crosshatch",
                "pattern_type": "crosshatch",
                "color_sheet": "#000000",
                "color_preview": "#E65A28",
                "masking": True,
                "label": "Diagonal Cruzado Grueso (3.0mm)"
        },
        "HMO_Diagonal Down (Fine)": {
                "foreground_pattern": "Diagonal down",
                "pattern_type": "diagonal_down",
                "color_sheet": "#000000",
                "color_preview": "#0284C7",
                "masking": True,
                "label": "Diagonal Fina 45\u00b0 (1.5mm)"
        },
        "HMO_CONCRETO": {
                "foreground_pattern": "Concrete",
                "pattern_type": "concrete",
                "color_sheet": "#475569",
                "color_preview": "#78716C",
                "masking": True,
                "label": "Concreto Arquitect\u00f3nico HMO"
        },
        "HMO_SOLID_BLACK": {
                "foreground_pattern": "<Solid fill>",
                "pattern_type": "solid",
                "color_sheet": "#000000",
                "color_preview": "#1E293B",
                "masking": True,
                "label": "Relleno S\u00f3lido Negro"
        },
        "HMO_SOLID_GRAY": {
                "foreground_pattern": "<Solid fill>",
                "pattern_type": "solid",
                "color_sheet": "#64748B",
                "color_preview": "#94A3B8",
                "masking": True,
                "label": "Relleno S\u00f3lido Gris Neutro"
        },
        "HMO_TIERRA": {
                "foreground_pattern": "Earth",
                "pattern_type": "earth",
                "color_sheet": "#78350F",
                "color_preview": "#92400E",
                "masking": True,
                "label": "Tierra / Terreno Natural"
        },
        "HMO_ARENA": {
                "foreground_pattern": "Sand",
                "pattern_type": "sand",
                "color_sheet": "#B45309",
                "color_preview": "#D97706",
                "masking": True,
                "label": "Arena / Punteado Fino"
        },
        "HMO_CROSSWALK": {
                "foreground_pattern": "Crosswalk",
                "pattern_type": "crosswalk",
                "color_sheet": "#F59E0B",
                "color_preview": "#F59E0B",
                "masking": True,
                "label": "Paso Peatonal (Cebra)"
        },
        "HMO_AISLANTE": {
                "foreground_pattern": "Insulation",
                "pattern_type": "insulation",
                "color_sheet": "#2563EB",
                "color_preview": "#38BDF8",
                "masking": True,
                "label": "Aislamiento T\u00e9rmico Batten"
        }
}
}

class CatalogManager:
    def __init__(self, catalog_path="hmo_template_catalog.json"):
        resolved_path = catalog_path
        if not os.path.isabs(resolved_path):
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            candidate = os.path.join(base_dir, catalog_path)
            if os.path.exists(candidate):
                resolved_path = candidate
            elif not os.path.exists(resolved_path):
                warehouse_candidate = os.path.join(r"Y:\00_Admin\03. Core Innovation - BIM\00. Core Innovation\Z_Alejandro Sanchez\44_RVT_Warehouse 3.0\00_Antigravity", catalog_path)
                if os.path.exists(warehouse_candidate):
                    resolved_path = warehouse_candidate
        self.catalog_path = resolved_path
        self.catalog = dict(DEFAULT_CATALOG)
        self.load_catalog()

    def load_catalog(self):
        if os.path.exists(self.catalog_path):
            try:
                with open(self.catalog_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for k, v in data.items():
                        if isinstance(v, list) and len(v) > 0:
                            self.catalog[k] = v
                print(f"[CatalogManager] Catálogo cargado exitosamente desde {self.catalog_path}")
            except Exception as e:
                print(f"[CatalogManager] Error al cargar catálogo: {e}, usando valores predeterminados.")
        else:
            self.save_catalog()

        # Sincronizar tipos de muros desde configuraciones si existen
        try:
            from src.models.config_manager import get_configured_wall_types
            wall_configs = get_configured_wall_types()
            if "WallTypes" not in self.catalog:
                self.catalog["WallTypes"] = []
            changed = False
            for w in wall_configs:
                nm = w.get("nombre") if isinstance(w, dict) else str(w)
                if nm and nm not in self.catalog["WallTypes"]:
                    self.catalog["WallTypes"].append(nm)
                    changed = True
            if changed:
                self.save_catalog()
        except Exception:
            pass

    def save_catalog(self):
        try:
            with open(self.catalog_path, 'w', encoding='utf-8') as f:
                json.dump(self.catalog, f, indent=2, ensure_ascii=False)
            print(f"[CatalogManager] Catálogo guardado en {self.catalog_path}")
        except Exception as e:
            print(f"[CatalogManager] Error al guardar catálogo: {e}")

    def get_list(self, category_key):
        return self.catalog.get(category_key, [])

    def add_item(self, category_key: str, item_name: str) -> bool:
        """Agrega un nuevo elemento a la categoría del catálogo y guarda los cambios."""
        if not item_name or not item_name.strip():
            return False
        item_name = item_name.strip()
        if category_key not in self.catalog:
            self.catalog[category_key] = []
        if item_name not in self.catalog[category_key]:
            self.catalog[category_key].append(item_name)
            self.save_catalog()
            return True
        return False

    def get_levels(self):
        return self.catalog.get("Levels", DEFAULT_CATALOG["Levels"])
    def get_line_style_config(self, style_name: str) -> dict:
        configs = self.catalog.get("LineStyleConfigs", {})
        return configs.get(style_name, {})

    def get_filled_region_config(self, region_name: str) -> dict:
        configs = self.catalog.get("FilledRegionConfigs", {})
        return configs.get(region_name, {})
