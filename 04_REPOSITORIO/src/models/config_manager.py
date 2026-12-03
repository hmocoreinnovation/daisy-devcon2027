# -*- coding: utf-8 -*-
"""
Módulo de Gestión de Configuraciones del Sistema y Disciplinas.
Permite almacenar, cargar, importar y exportar los parámetros de:
- Dimensiones (Holgura estándar ejes)
- Niveles (Nivel cero proyecto NPT)
- Muros (Espesor nominal panel)
- Estructura (Espesor placa base)
- Pluviales (Calibre lámina canalón)
- Terracerías (Espesor mínimo capa)
- Exteriores (Colores por tipo de cuarto en planta)
"""

import os
import json
import copy

DEFAULT_EXTERIOR_COLORS = {
    "cuarto_general": "#10B981",
    "cuarto_bombas_sci": "#EF4444",
    "cuarto_bombas_hid": "#0284C7",
    "cuarto_residuos": "#F97316",
    "caseta": "#38BDF8",
    "plataforma_tanque_sci": "#DC2626",
}

DEFAULT_INTERIOR_COLORS = {
    "oficinas": "#3B82F6",
    "banos": "#06B6D4",
    "mezzanine": "#8B5CF6",
    "cuarto_electrico": "#F59E0B",
    "bodega": "#64748B",
    "cuarto_general": "#10B981",
}

DEFAULT_DISCIPLINES_CONFIG = {
    "dimensiones": {
        "holgura_offset_m": 0.50
    },
    "niveles": {
        "nivel_cero_m": 0.00
    },
    "nave": {
        "largo_default_m": 120.00,
        "ancho_default_m": 60.00,
        "clear_height_m": 10.00,
        "altura_muelle_m": 1.20
    },
    "muros": {
        "espesor_nominal_m": 0.18,
        "restriccion_vano_lateral_m": 0.60,
        "restriccion_entre_vanos_m": 0.60,
        "tipos_muro": [
            {"nombre": "HMO_MURO_PRECOLADO_20cm", "espesor_m": 0.20},
            {"nombre": "HMO_MURO_TILT_UP_20cm", "espesor_m": 0.20},
            {"nombre": "HMO_MURO_TILT_UP_15cm", "espesor_m": 0.15},
            {"nombre": "HMO_MURO_BLOCK_20cm", "espesor_m": 0.20},
            {"nombre": "HMO_MURO_LAMINA_SANDWICH", "espesor_m": 0.05},
            {"nombre": "Generic - 200mm", "espesor_m": 0.20},
            {"nombre": "Generic - 150mm", "espesor_m": 0.15},
            {"nombre": "Basic Wall: HMO_TILT UP_7\"", "espesor_m": 0.178},
            {"nombre": "Basic Wall: HMO_TILT UP_8\"", "espesor_m": 0.203},
            {"nombre": "Basic Wall: HMO_TILT UP_9.25\"", "espesor_m": 0.235},
            {"nombre": "Basic Wall: HMO_BLOCK_6\"", "espesor_m": 0.152},
            {"nombre": "Basic Wall: HMO_BLOCK_8\"", "espesor_m": 0.203}
        ]
    },
    "firmes": {
        "tipo_firme_nave": 'Floor: HMO_CONCRETE PAVEMENT_6"',
        "espesor_interior_m": 0.15,
        "concreto_fc": "f'c = 250 kg/cm²",
        "espaciamiento_juntas_m": 4.00,
        "espesor_exterior_m": 0.18
    },
    "cubierta": {
        "ancho_kr18_in": 18.0,
        "ancho_galvalok_in": 24.0,
        "ancho_tr101_cm": 100.8,
        "ancho_rd915_cm": 91.5,
        "ancho_kr18_m": 0.4572,
        "ancho_galvalok_m": 0.6096,
        "ancho_tr101_m": 1.008,
        "ancho_rd915_m": 0.915,
        "restriccion_paso_gato_m": 1.20,
        "area_max_paso_gato_central_m2": 25000.0
    },
    "cimentacion": {
        "profundidad_desplante_m": -1.50,
        "capacidad_admisible_ton_m2": 20.0,
        "peralte_zapata_m": 0.40,
        "ancho_zapata_corrida_m": 0.80
    },
    "estructura": {
        "separacion_joist_polin_m": 1.20,
        "peralte_joist_polin_m": 0.50,
        "tacon_apoyo_joist_m": 0.10,
        "vigueta_joist": "HMO_JOIST: JOIST_H=0.50m",
        "viga_polin_perimetral": "HMO_POLIN C: POLIN C_H=0.15m",
        "longitud_max_col_secundaria_m": 6.00
    },
    "puertas": {
        "puerta_emergencia_ancho_m": 1.20,
        "puerta_emergencia_alto_m": 2.20,
        "cortina_dock_ancho_m": 2.80,
        "cortina_dock_alto_m": 3.20,
        "cortina_rapida_ancho_m": 4.80,
        "cortina_rapida_alto_m": 4.80,
        "knockout_ancho_m": 2.80,
        "knockout_alto_m": 3.20,
        "dock_leveler_ancho_m": 1.83,
        "dock_leveler_largo_m": 2.44,
        "ventana_ancho_m": 1.50,
        "ventana_alto_m": 1.20,
        "ventana_antepecho_m": 4.50,
        "extractor_ancho_m": 1.20,
        "extractor_alto_m": 1.20,
        "extractor_desplante_m": 5.50,
        "restriccion_vano_lateral_m": 0.60,
        "restriccion_entre_vanos_m": 0.60
    },
    "pluviales": {
        "calibre_lamina": 22
    },
    "terracerias": {
        "espesor_minimo_m": 0.05
    },
    "interiores": dict(DEFAULT_INTERIOR_COLORS),
    "exteriores": dict(DEFAULT_EXTERIOR_COLORS),
    "accesos": {
        "familia_id": "tenant_portal_corner",
        "familia_nombre": "Acceso Corporativo Esquina - Tenant Portal Modern",
        "esquina_emplazamiento": "Esquina Suroeste (SO) [Recomendado]",
        "ancho_fachada_x_m": 12.00,
        "retorno_fachada_y_m": 8.00,
        "altura_total_portico_m": 11.50,
        "vuelo_marquesina_m": 1.80,
        "altura_libre_marquesina_m": 3.50,
        "texto_rotulo_3d": "TENANT",
        "color_marco_portico": "Azul Corporativo / Cobalto (#1E3A5F)",
        "color_faldon_marquesina": "Antracita Compuesto (#1E293B)",
        "iluminacion_led": "Activada (LED indirecta en faja y plafón)",
        "logotipo_av": "Visible en pilar de acceso"
    },
    "dibujo": {
        "escala_vistas": "1:150",
        "diametro_burbuja_m": 0.80,
        "estilo_acotacion": "Dual (Métrico + Imperial)",
        "grosor_linea_mm": 0.35
    },
    "auto": {
        "tolerancia_snap_m": 0.10,
        "auto_ejes": "Activo (Automático)",
        "auto_regenerar": "Activa"
    }
}

ROOM_TYPES_INTERIOR_CONFIG_META = [
    {
        "type_id": "oficinas",
        "name": "Oficinas",
        "default_color": "#3B82F6",
        "icon": "building",
        "desc": "Espacio de oficinas administrativas y operativas"
    },
    {
        "type_id": "banos",
        "name": "Baños",
        "default_color": "#06B6D4",
        "icon": "users",
        "desc": "Servicios sanitarios y vestidores"
    },
    {
        "type_id": "mezzanine",
        "name": "Mezzanine",
        "default_color": "#8B5CF6",
        "icon": "layers",
        "desc": "Nivel intermedio o tapanco interior"
    },
    {
        "type_id": "cuarto_electrico",
        "name": "Cuarto eléctrico",
        "default_color": "#F59E0B",
        "icon": "zap",
        "desc": "Tableros eléctricos y transformadores interiores"
    },
    {
        "type_id": "bodega",
        "name": "Bodega",
        "default_color": "#64748B",
        "icon": "package",
        "desc": "Almacén interno de materiales y herramientas"
    },
    {
        "type_id": "cuarto_general",
        "name": "Cuarto general",
        "default_color": "#10B981",
        "icon": "box",
        "desc": "Cuarto interior personalizable"
    }
]

ROOM_TYPES_CONFIG_META = [
    {
        "type_id": "cuarto_general",
        "name": "Cuarto general",
        "default_color": "#10B981",
        "icon": "box",
        "desc": "Cuarto exterior personalizable"
    },
    {
        "type_id": "cuarto_bombas_sci",
        "name": "Cuarto de bombas (SCI)",
        "default_color": "#EF4444",
        "icon": "flame",
        "desc": "Bombas contra incendio"
    },
    {
        "type_id": "cuarto_bombas_hid",
        "name": "Cuarto de bombas (HID)",
        "default_color": "#0284C7",
        "icon": "droplets",
        "desc": "Sistema hidroneumático y agua potable"
    },
    {
        "type_id": "cuarto_residuos",
        "name": "Cuarto de residuos",
        "default_color": "#F97316",
        "icon": "trash-2",
        "desc": "Almacén de residuos"
    },
    {
        "type_id": "caseta",
        "name": "Caseta",
        "default_color": "#38BDF8",
        "icon": "shield",
        "desc": "Caseta de vigilancia / control"
    },
    {
        "type_id": "plataforma_tanque_sci",
        "name": "Plataforma tanque SCI",
        "default_color": "#DC2626",
        "icon": "circle-dot",
        "desc": "Firme circular para tanque SCI"
    }
]

def get_local_config_path() -> str:
    """Ruta local en el espacio de trabajo del proyecto"""
    folder = os.path.join(os.path.abspath(os.path.dirname(__file__)), "..", "..", "config")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "disciplines_config.json")

def get_user_config_path() -> str:
    """Ruta en el directorio de usuario ~/.hmo_warehouse"""
    user_dir = os.path.join(os.path.expanduser("~"), ".hmo_warehouse")
    try:
        os.makedirs(user_dir, exist_ok=True)
    except Exception:
        pass
    return os.path.join(user_dir, "disciplines_config.json")

def load_disciplines_config() -> dict:
    config = copy.deepcopy(DEFAULT_DISCIPLINES_CONFIG)
    
    # Intentar cargar primero de workspace local, luego de usuario
    paths = [get_local_config_path(), get_user_config_path()]
    for path in paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    if isinstance(saved, dict):
                        for k, v in saved.items():
                            if k in config and isinstance(v, dict):
                                config[k].update(v)
                            else:
                                config[k] = v
                        return config
            except Exception as e:
                pass
    return config

def save_disciplines_config(config_data: dict) -> bool:
    saved_any = False
    
    # 1. Guardar siempre en local config del proyecto
    try:
        local_path = get_local_config_path()
        with open(local_path, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        saved_any = True
    except Exception as e:
        print(f"Aviso guardando en local config: {e}")

    # 2. Intentar guardar en usuario ~/.hmo_warehouse si los permisos lo permiten
    try:
        user_path = get_user_config_path()
        with open(user_path, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        saved_any = True
    except Exception:
        pass

    return saved_any

def export_disciplines_config(filepath: str, config_data: dict) -> bool:
    try:
        folder = os.path.dirname(os.path.abspath(filepath))
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Error exportando configuraciones: {e}")
        return False

def import_disciplines_config(filepath: str) -> dict:
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"No existe el archivo {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    merged = copy.deepcopy(DEFAULT_DISCIPLINES_CONFIG)
    if isinstance(data, dict):
        for k, v in data.items():
            if k in merged and isinstance(v, dict):
                merged[k].update(v)
            else:
                merged[k] = v
    return merged

def get_effective_sheet_width_m(roof_type: str, config: dict = None) -> float:
    """Calcula y retorna el ancho efectivo de la lámina de cubierta en metros."""
    if config is None:
        config = load_disciplines_config()
    cubierta_cfg = config.get("cubierta", {})
    
    kr18_in = float(cubierta_cfg.get("ancho_kr18_in", 18.0))
    galvalok_in = float(cubierta_cfg.get("ancho_galvalok_in", 24.0))
    tr101_cm = float(cubierta_cfg.get("ancho_tr101_cm", 100.8))
    rd915_cm = float(cubierta_cfg.get("ancho_rd915_cm", 91.5))
    
    rt = (roof_type or "").upper()
    if "KR-18" in rt or "KR18" in rt:
        return float(cubierta_cfg.get("ancho_kr18_m", round(kr18_in * 0.0254, 4)))
    elif "GALVALOK" in rt:
        return float(cubierta_cfg.get("ancho_galvalok_m", round(galvalok_in * 0.0254, 4)))
    elif "TR-101" in rt or "TR101" in rt:
        return float(cubierta_cfg.get("ancho_tr101_m", round(tr101_cm / 100.0, 4)))
    elif "RD 91.5" in rt or "RD915" in rt or "RD-91.5" in rt:
        return float(cubierta_cfg.get("ancho_rd915_m", round(rd915_cm / 100.0, 4)))
    else:
        return float(cubierta_cfg.get("ancho_kr18_m", round(kr18_in * 0.0254, 4)))

def get_catwalk_restriction_m(config: dict = None) -> float:
    """Retorna la restricción / separación normativa del paso de gato desde el paño de cubierta / canalón (por defecto 1.20m)."""
    if config is None:
        config = load_disciplines_config()
    cubierta_cfg = config.get("cubierta", {})
    return float(cubierta_cfg.get("restriccion_paso_gato_m", 1.20))

def get_catwalk_central_area_threshold_m2(config: dict = None) -> float:
    """Retorna el área máxima (m²) antes de requerir una línea central vertical de paso de gato (por defecto 25,000 m²)."""
    if config is None:
        config = load_disciplines_config()
    cubierta_cfg = config.get("cubierta", {})
    return float(cubierta_cfg.get("area_max_paso_gato_central_m2", 25000.0))

def get_structure_defaults(config: dict = None) -> dict:
    """Retorna los valores normativos por defecto para estructura metálica."""
    if config is None:
        config = load_disciplines_config()
    est = config.get("estructura", {})
    return {
        "separacion_joist_polin_m": float(est.get("separacion_joist_polin_m", 1.20)),
        "peralte_joist_polin_m": float(est.get("peralte_joist_polin_m", 0.50)),
        "tacon_apoyo_joist_m": float(est.get("tacon_apoyo_joist_m", 0.10)),
        "vigueta_joist": str(est.get("vigueta_joist", "HMO_JOIST: JOIST_H=0.50m")),
        "viga_polin_perimetral": str(est.get("viga_polin_perimetral", "HMO_POLIN C: POLIN C_H=0.15m"))
    }

def get_configured_wall_types(config: dict = None) -> list:
    """Retorna la lista de tipos de muros con sus espesores [{'nombre': ..., 'espesor_m': ...}]"""
    if config is None:
        config = load_disciplines_config()
    muros_cfg = config.get("muros", {})
    tipos = muros_cfg.get("tipos_muro", [])
    if not tipos:
        tipos = list(DEFAULT_DISCIPLINES_CONFIG["muros"]["tipos_muro"])
    return tipos

def get_wall_type_thickness_m(wall_type_name: str, config: dict = None) -> float:
    """Busca el espesor en metros para un tipo de muro específico, o deduce del nombre/default."""
    if not wall_type_name:
        return 0.18
    tipos = get_configured_wall_types(config)
    for t in tipos:
        if t.get("nombre") == wall_type_name:
            try:
                return float(t.get("espesor_m", 0.18))
            except (ValueError, TypeError):
                pass
    nm = wall_type_name.lower()
    if '25cm' in nm or '250mm' in nm or '10"' in nm:
        return 0.254
    elif '20cm' in nm or '200mm' in nm or '8"' in nm:
        return 0.2032
    elif '18cm' in nm or '7"' in nm:
        return 0.1778
    elif '15cm' in nm or '150mm' in nm or '6"' in nm:
        return 0.1524
    elif '9.25"' in nm or '9.25' in nm:
        return 0.235
    elif 'sandwich' in nm or 'lamina' in nm:
        return 0.05
    return 0.18

def add_or_update_wall_type_config(nombre: str, espesor_m: float) -> bool:
    """Registra o actualiza un tipo de muro con su espesor en la configuración persistente."""
    if not nombre or not str(nombre).strip():
        return False
    nombre = str(nombre).strip()
    config = load_disciplines_config()
    if "muros" not in config:
        config["muros"] = {}
    tipos = config["muros"].get("tipos_muro", [])
    if not tipos:
        tipos = list(DEFAULT_DISCIPLINES_CONFIG["muros"]["tipos_muro"])
    updated = False
    for t in tipos:
        if t.get("nombre") == nombre:
            t["espesor_m"] = round(float(espesor_m), 4)
            updated = True
            break
    if not updated:
        tipos.append({"nombre": nombre, "espesor_m": round(float(espesor_m), 4)})
    config["muros"]["tipos_muro"] = tipos
    return save_disciplines_config(config)


