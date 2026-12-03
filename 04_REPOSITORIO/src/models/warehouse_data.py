import math
import json
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple

@dataclass
class GridDefinition:
    name: str
    coordinate: float  # In meters
    orientation: str   # 'X' (vertical line, constant X) or 'Y' (horizontal line, constant Y)

@dataclass
class LevelDefinition:
    name: str
    elevation: float   # In meters
    splits_wall: bool = False

@dataclass
class WarehouseModel:
    # 0. Estado de Modelado de la Nave
    is_modeled: bool = True
    traced_perimeter_points: List[Tuple[float, float]] = field(default_factory=list)
    floor_mode: str = "auto"  # "auto" | "sketch"
    custom_floor_points: List[Tuple[float, float]] = field(default_factory=list)

    # 1. Geometría General y Ejes
    project_name: str = "HMO_Nave_Industrial_01"
    num_bays_x: int = 11        # Cantidad de bahías/crujías en X (12 ejes: 1 a 12)
    num_bays_y: int = 5         # Cantidad de bahías/crujías en Y (6 ejes: A a F)
    bay_spacing_x: float = 15.0 # Distancia entre ejes en X (m)
    bay_spacing_y: float = 15.0 # Distancia entre ejes en Y (m)
    width_x: float = 165.0      # Largo total X = num_bays_x * bay_spacing_x (11 * 15.0)
    length_y: float = 75.0      # Ancho total Y = num_bays_y * bay_spacing_y (5 * 15.0)
    grid_offset_lateral: float = 0.45  # Lateral Grid offset (m)
    grid_offset_front: float = 0.45    # Front Grid offset (m)

    # 2. Alturas y Niveles
    clear_height: float = 10.0      # Altura libre (m)
    skylight_type: str = "domo"  # "domo" o "lamina"
    skylight_pattern: str = "all_single"  # "all_single", "all_double", "alternate_single", "alternate_double"
    skylight_norm: str = "FM"           # "FM" (Altura / 6) o "NOM" (3.0 m fija)
    skylight_mode: str = "percent"      # "percent" o "count"
    skylight_percent: float = 5.0       # Porcentaje de iluminación natural (Sky) (%)
    skylight_count: int = 10            # Cantidad total de skylights
    skylight_width: float = 1.50        # Ancho del skylight (m)
    skylight_length: float = 12.00      # Largo del skylight (m)
    skylight_lock_width: bool = False   # Casilla de bloqueo de Ancho
    skylight_lock_length: bool = False  # Casilla de bloqueo de Largo
    skylight_placement: str = "ridge"   # "ridge" (Alineación cumbrera) o "centered" (Centrado)
    skylights_modeled: bool = True     # Controla si los skylights están plasmados / modelados en la cubierta
    catwalk_width: float = 0.60         # Ancho del paso de gato en cubierta (m)
    catwalk_separation: float = 1.20    # Restricción / separación desde el paño de cubierta / canalón (m)
    catwalk_central_area_threshold: float = 25000.0  # Área límite (m²) para agregar paso de gato vertical central
    catwalk_modeled: bool = False       # Controla si el paso de gato está modelado en la cubierta
    slope_percent: float = 5.0      # Pendiente de cubierta (%)
    parapet_height: float = 0.60    # Altura de pretil sobre cumbrera/alero (m)
    roof_type_shape: str = "Dos Aguas" # "Dos Aguas" o "Una Agua"
    floor_elevation: float = 0.0    # NPT (m)
    base_level_offset: float = -1.20 # Nivel desplante zapatas/muros
    custom_levels: Optional[List[LevelDefinition]] = None
    custom_grids_x: Optional[List[GridDefinition]] = None
    custom_grids_y: Optional[List[GridDefinition]] = None

    # 2.5 Cimentaciones de Columnas (Foundations)
    foundation_active_type: str = "isolated"  # "isolated" | "piles" | "strip"
    foundation_isolated_width: float = 2.50
    foundation_isolated_length: float = 2.50
    foundation_isolated_depth: float = 0.60
    foundation_isolated_elevation: float = -1.50
    foundation_has_pedestal: bool = True
    foundation_pedestal_width: float = 0.60
    foundation_pedestal_length: float = 0.60
    foundation_pedestal_height: float = 0.90
    foundation_concrete_grade: str = "f'c = 250 kg/cm²"

    foundation_pile_diameter: float = 0.60
    foundation_pile_depth: float = 12.00
    foundation_pile_count: int = 4
    foundation_pile_cap_width: float = 2.20
    foundation_pile_cap_length: float = 2.20
    foundation_pile_cap_depth: float = 0.80

    foundation_strip_width: float = 1.50
    foundation_strip_depth: float = 0.40
    foundation_strip_elevation: float = -1.20
    foundation_strip_alignment: str = "perimetral"  # "perimetral" | "transversal" | "longitudinal"
    column_foundations: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # 2.6 Cimentación de Muros (Zapata corrida perimetral bajo muros, e.g. Tilt-Up)
    wall_foundation_modeled: bool = False
    wall_foundation_width: float = 1.20
    wall_foundation_depth: float = 0.40
    wall_foundation_elevation: float = -1.20
    wall_foundation_concrete_grade: str = "f'c = 250 kg/cm²"
    precast_walls_adjusted_to_footing: bool = False

    # 3. Sistema de Muros y Paneles (Tilt-up / Precast)
    wall_system: str = "Tilt up"    # "Tilt up" o "Precast" (Primera selección mandatoria)
    selected_wall_type: str = 'Basic Wall: HMO_TILT UP_7"'
    project_wall_types: List[Dict[str, Any]] = field(default_factory=list) # Tipos de muro creados exclusivos de este proyecto [{'nombre': ..., 'espesor_m': ...}]
    wall_base_level: str = "NIVEL ANDEN" # Nivel de desplante / Base level wall
    wall_top_level: str = "NSM - NIVEL SUPERIOR MURO" # Nivel superior / Top level wall
    walls_per_bay: int = 2          # No. Walls for bahia (1 a 5)
    tilt_up_joint: float = 0.019    # Junta Tilt-up en metros (3/4" = 0.019m)
    grout_thickness: float = 0.05   # Grout thickness (m)
    vertical_joint: float = 0.019   # Vertical joint (m, 3/4")
    horizontal_joint: float = 0.0127 # Horizontal joint (m, 1/2")
    front_grid_offset: float = 0.4572 # Desfase del eje (m, e.g. 1' = 0.305m, 1-1/2' = 0.457m, 2' = 0.610m). En Tilt up aplica en ejes centrales (no esquinas)
    lateral_grid_offset: float = 0.0 # Desfase en ejes (m). En Tilt up los muros perimetrales van a paño de eje; el desfase constructivo aplica en la unión de paneles en ejes interiores (junta centrada)
    interior_levels_count: int = 3  # Niveles interiores para juntas horizontales (Precast)
    block_wall_height: float = 2.40 # Altura del muro de block inferior en sistema Lámina/Panel (0.20 m a 4.00 m)
    block_wall_thickness: float = 0.20 # Espesor del muro de block inferior (m)
    dala_height: float = 0.30          # Peralte de dala de desplante en sistema Lámina (m)
    dala_width: float = 0.20           # Ancho de dala de desplante en sistema Lámina (m)
    lamina_wall_subtype: str = "Lámina" # "Lámina" o "Panel" para la parte superior en sistema Lámina/Panel

    # 4. Estructura
    selected_primary_col: str = "HMO_HSS_COLUMN: HSS_0.50m"
    selected_secundary_col: str = "HMO_IPR_COLUMN: IPR_0.40m"
    max_secondary_col_span: float = 6.00 # Longitud máxima permisible (m) entre ejes para columna intermedia perimetral (Lámina/Panel)
    roof_structural_system: str = "Armaduras + Joist"  # "Armaduras + Joist", "Armaduras + Polín C"
    selected_truss_framing: str = "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m"
    selected_main_beam: str = "HMO_IPR_BEAM: IPR_24x76"
    main_beam_depth: float = 1.20       # Peralte de armadura o viga I principal (m)
    selected_secondary_framing: str = "HMO_JOIST: JOIST_H=0.50m"
    selected_perimetral_framing: str = "HMO_POLIN C: POLIN C_H=0.15m"
    joist_spacing: float = 1.20         # Separación entre joists / polines C (m)
    secondary_beam_depth: float = 0.50  # Peralte de joist o polín C (m)
    selected_roof_type: str = "Basic Roof: HMO_KR-18"
    selected_floor_type: str = 'Floor: HMO_CONCRETE PAVEMENT_6"'
    joist_angle_width: float = 0.10
    joist_angle_height: float = 0.10

    # 5. Terracerías (Capas de estrato debajo del firme)
    firme_type: str = "Concreto"        # "Concreto", "Pavimento", "Pavimento de Concreto"
    firme_thickness: float = 0.15       # Espesor del Firme (m, e.g. 0.15m = 15cm)
    base_thickness: float = 0.20        # Espesor de la Base (m, e.g. 0.20m = 20cm)
    subbase_thickness: float = 0.20     # Espesor de la Sub-base (m, e.g. 0.20m = 20cm)
    subrasante_thickness: float = 0.30  # Espesor de la Sub-rasante (m, e.g. 0.30m = 30cm)

    # 5. Vanos, Andenes y Puertas (Emplazados desde 3D por selección individual)
    dock_curtain_type: str = "HMO_SECTIONAL CURTAIN: Sectional curtain_9' x 10'"
    dock_count: int = 0             # Cantidad de andenes
    dock_spacing: float = 3.60      # Separación entre andenes (m)
    dock_facade: str = "Sur"        # Fachada para andenes: "Sur", "Norte", "Poniente", "Oriente"
    dock_offset_start: float = 12.0 # Distancia desde la esquina de fachada

    emergency_door_type: str = "HMO_METAL DOOR_SINGLE: 3' x 7'_Emergency"
    emergency_doors_count: int = 0  # Cantidad de puertas de emergencia
    emergency_door_facade: str = "Laterales (Poniente + Oriente)"

    rapid_curtain_type: str = "HMO_OHC DOOR: Rapid curtain_16' x 16'"
    rapid_curtains_count: int = 0
    rapid_curtain_facade: str = "Sur"

    ko_type: str = "HMO_KNOCK OUT: KO_9' x 10'"
    ko_count: int = 0
    ko_facade: str = "Sur"

    window_type: str = "HMO_WINDOW SIMPLE: 1.00 x 1.00m_Simple"
    window_count: int = 0
    window_sill_height: float = 4.50 # Sill height a NPT (m)
    window_facade: str = "Norte"

    louver_type: str = "HMO_WINDOW LOUVER: 36\"x 48\""
    louver_count: int = 0
    louver_sill_height: float = 6.00 # Sill height (m)
    louver_facade: str = "Sur"

    exhaust_type: str = "HMO_EXHAUST WALL: 3'-3-1/2\"_Wall"
    exhaust_count: int = 0
    exhaust_facade: str = "Norte"

    # 6. Pluviales (Canalones & Bajantes)
    gutter_type: str = "Gutter: HMO_GUTTER_25 x 25cm"
    gutter_depth: float = 0.35      # Profundidad de gutter (m)
    bap_type: str = "HMO_DOWNSPOUT: 6\"x 6\""
    placed_wall_openings: List[Dict[str, Any]] = field(default_factory=list)
    full_sheet_wall_ids: List[str] = field(default_factory=list)
    placed_architectural_entrances: List[Dict[str, Any]] = field(default_factory=list)
    exterior_rooms: List[Dict[str, Any]] = field(default_factory=list)
    interior_rooms: List[Dict[str, Any]] = field(default_factory=list)
    drawing_annotations: List[Dict[str, Any]] = field(default_factory=list)
    firmes: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        # Por requerimiento de diseño, por default NO habrá vanos puestos en el modelo inicial.
        # Todos los vanos (puertas, andenes, ventanas) se agregan por el usuario interactivamente.
        self._sync_counts_from_openings()
        self._ensure_default_firmes()

    def get_architectural_entrances(self) -> List[Dict[str, Any]]:
        """Retorna la lista de accesos arquitectónicos emplazados en la nave."""
        if not hasattr(self, 'placed_architectural_entrances') or self.placed_architectural_entrances is None:
            self.placed_architectural_entrances = []
        return self.placed_architectural_entrances

    def add_architectural_entrance(self, entrance_data: Dict[str, Any]):
        """Agrega o actualiza un acceso arquitectónico en el modelo."""
        entrances = self.get_architectural_entrances()
        eid = entrance_data.get("id")
        for i, ent in enumerate(entrances):
            if ent.get("id") == eid:
                entrances[i] = entrance_data
                return
        entrances.append(entrance_data)

    def remove_architectural_entrance(self, entrance_id: str):
        """Elimina un acceso arquitectónico por su identificador."""
        entrances = self.get_architectural_entrances()
        self.placed_architectural_entrances = [e for e in entrances if e.get("id") != entrance_id]

    def clear_architectural_entrances(self):
        """Limpia todos los accesos arquitectónicos emplazados."""
        self.placed_architectural_entrances = []

    def generate_default_openings(self, force: bool = False):
        """
        Genera los vanos iniciales coordinados (andenes, puertas de emergencia, ventanas)
        para que todas las vistas (3D, 2D, Elevaciones, Sección, Cuantificaciones)
        inicien perfectamente sincronizadas y compartan la misma lista de vanos reales.
        """
        if self.placed_wall_openings and not force:
            return

        self.placed_wall_openings = []

        # 1. Andenes de Carga en Fachada Sur
        num_docks = getattr(self, 'dock_count', 6) or 6
        dock_w = 2.74
        dock_h = 3.05
        d_start = getattr(self, 'dock_offset_start', 12.0)
        spacing = getattr(self, 'dock_spacing', 3.66)
        dock_type = getattr(self, 'dock_curtain_type', "HMO_SECTIONAL CURTAIN: Sectional curtain_9' x 10'")
        bay_w_x = self.width_x / max(1, self.num_bays_x)

        for k in range(num_docks):
            dk_x = d_start + k * spacing + dock_w / 2.0
            bay_idx = min(self.num_bays_x - 1, int(dk_x // max(1.0, bay_w_x)))
            self.placed_wall_openings.append({
                "id": f"Sur_Dock_{k+1}",
                "wall_id": f"Sur_Bay{bay_idx+1}_Piece1",
                "facade": "Sur",
                "bay": bay_idx,
                "piece": 0,
                "opening_type": "DOCKS",
                "family_type": dock_type,
                "dist": round(dk_x, 3),
                "width_m": dock_w,
                "height_m": dock_h,
                "sill_m": 0.0,
                "color_hex": "#eab308",
                "label": f"Andén {k+1} (9' x 10')",
                "wall_width": bay_w_x
            })

        # 2. Puertas de Emergencia Peatonales (en Fachadas Laterales Poniente y Oriente)
        em_type = getattr(self, 'emergency_door_type', "HMO_METAL DOOR_SINGLE: 3' x 7'_Emergency")
        em_w = 1.20
        em_h = 2.10

        # Fachada Poniente (Eje 1): 1 puerta al sur (Y=6.0m) y 1 puerta al norte (Y=length_y - 6.0m)
        self.placed_wall_openings.append({
            "id": "Poniente_Door_1",
            "wall_id": "Poniente_Bay1_Piece1",
            "facade": "Poniente",
            "bay": 0,
            "piece": 0,
            "opening_type": "EMERGENCY_DOOR",
            "family_type": em_type,
            "dist": 6.0,
            "width_m": em_w,
            "height_m": em_h,
            "sill_m": 0.0,
            "color_hex": "#ef4444",
            "label": "Puerta Emergencia Poniente Sur",
            "wall_width": 6.0
        })
        self.placed_wall_openings.append({
            "id": "Poniente_Door_2",
            "wall_id": f"Poniente_Bay{self.num_bays_y}_Piece1",
            "facade": "Poniente",
            "bay": max(0, self.num_bays_y - 1),
            "piece": 0,
            "opening_type": "EMERGENCY_DOOR",
            "family_type": em_type,
            "dist": round(self.length_y - 6.0, 3),
            "width_m": em_w,
            "height_m": em_h,
            "sill_m": 0.0,
            "color_hex": "#ef4444",
            "label": "Puerta Emergencia Poniente Norte",
            "wall_width": 6.0
        })

        # Fachada Oriente (Eje Final): 1 puerta al sur (Y=6.0m) y 1 puerta al norte (Y=length_y - 6.0m)
        self.placed_wall_openings.append({
            "id": "Oriente_Door_1",
            "wall_id": "Oriente_Bay1_Piece1",
            "facade": "Oriente",
            "bay": 0,
            "piece": 0,
            "opening_type": "EMERGENCY_DOOR",
            "family_type": em_type,
            "dist": 6.0,
            "width_m": em_w,
            "height_m": em_h,
            "sill_m": 0.0,
            "color_hex": "#ef4444",
            "label": "Puerta Emergencia Oriente Sur",
            "wall_width": 6.0
        })
        self.placed_wall_openings.append({
            "id": "Oriente_Door_2",
            "wall_id": f"Oriente_Bay{self.num_bays_y}_Piece1",
            "facade": "Oriente",
            "bay": max(0, self.num_bays_y - 1),
            "piece": 0,
            "opening_type": "EMERGENCY_DOOR",
            "family_type": em_type,
            "dist": round(self.length_y - 6.0, 3),
            "width_m": em_w,
            "height_m": em_h,
            "sill_m": 0.0,
            "color_hex": "#ef4444",
            "label": "Puerta Emergencia Oriente Norte",
            "wall_width": 6.0
        })

        # 3. Ventanas / Iluminación en Fachada Norte
        num_windows = 10
        win_w = 1.50
        win_h = 1.20
        sill = getattr(self, 'window_sill_height', 4.50)
        win_type = getattr(self, 'window_type', "HMO_WINDOW SIMPLE: 1.00 x 1.00m_Simple")
        total_span = (self.width_x - 16.0)
        spacing_win = total_span / max(1, num_windows)
        for i in range(num_windows):
            wx = 8.0 + (i + 0.5) * spacing_win
            bay_idx = min(self.num_bays_x - 1, int(wx // max(1.0, bay_w_x)))
            self.placed_wall_openings.append({
                "id": f"Norte_Win_{i+1}",
                "wall_id": f"Norte_Bay{bay_idx+1}_Piece1",
                "facade": "Norte",
                "bay": bay_idx,
                "piece": 0,
                "opening_type": "WINDOW",
                "family_type": win_type,
                "dist": round(wx, 3),
                "width_m": win_w,
                "height_m": win_h,
                "sill_m": sill,
                "color_hex": "#38bdf8",
                "label": f"Ventana {i+1} (a +{sill:.2f}m)",
                "wall_width": bay_w_x
            })

        self._sync_counts_from_openings()

    def _sync_counts_from_openings(self):
        """Actualiza los contadores del modelo con base en la lista unificada de vanos"""
        self.emergency_doors_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "EMERGENCY_DOOR"])
        self.dock_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "DOCKS"])
        self.dock_leveler_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "DOCK_LEVELER"])
        self.dock_leveler_ko_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "DOCK_LEVELER_KO"])
        self.rapid_curtains_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "RAPID_DOOR"])
        self.ko_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "KNOCK_OUT"])
        self.window_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "WINDOW"])
        self.louver_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "LOUVER"])
        self.exhaust_count = len([o for o in self.placed_wall_openings if o.get("opening_type") == "EXHAUST"])

    def place_wall_opening(self, wall_id: str, facade: str, bay: int, piece: int,
                           opening_type: str, family_type: str, dist: float,
                           width_m: float, height_m: float, sill_m: float,
                           color_hex: str, label: str, wall_width: float = 6.0):
        """
        Emplaza o actualiza un vano o elemento en un muro específico tocado en 3D.
        - Puertas (DOCKS, RAPID_DOOR, EMERGENCY_DOOR, KNOCK_OUT): host en el Muro.
        - Ventanas/Louvers/Extractores (WINDOW, LOUVER, EXHAUST): host en el Muro.
        - Dock Levelers (DOCK_LEVELER, DOCK_LEVELER_KO): host en el Firme (Floor), alineado al centro del muro seleccionado.
        """
        is_door_type = opening_type in ("DOCKS", "RAPID_DOOR", "EMERGENCY_DOOR", "KNOCK_OUT")
        is_window_type = opening_type in ("WINDOW", "LOUVER", "EXHAUST")
        is_dock_leveler_type = opening_type in ("DOCK_LEVELER", "DOCK_LEVELER_KO")

        # Todas las puertas y dock levelers se desplantan desde el nivel 0.00
        if is_door_type or is_dock_leveler_type:
            sill_m = 0.0

        # Permite coexistir 1 puerta + 1 ventana/louver + 1 dock leveler (en el firme) alineados al centro del mismo muro
        if is_door_type:
            self.placed_wall_openings = [
                op for op in self.placed_wall_openings
                if not (op.get("wall_id") == wall_id and op.get("opening_type") in ("DOCKS", "RAPID_DOOR", "EMERGENCY_DOOR", "KNOCK_OUT"))
            ]
        elif is_window_type:
            self.placed_wall_openings = [
                op for op in self.placed_wall_openings
                if not (op.get("wall_id") == wall_id and op.get("opening_type") in ("WINDOW", "LOUVER", "EXHAUST"))
            ]
        elif is_dock_leveler_type:
            self.placed_wall_openings = [
                op for op in self.placed_wall_openings
                if not (op.get("wall_id") == wall_id and op.get("opening_type") in ("DOCK_LEVELER", "DOCK_LEVELER_KO"))
            ]
        else:
            self.remove_wall_opening(wall_id)

        new_op = {
            "id": f"{wall_id}_{opening_type}",
            "wall_id": wall_id,
            "facade": facade,
            "bay": bay,
            "piece": piece,
            "opening_type": opening_type,
            "family_type": family_type,
            "host": "FIRME" if is_dock_leveler_type else "MURO",
            "dist": round(dist, 3),
            "width_m": width_m,
            "height_m": height_m,
            "sill_m": max(0.0, round(sill_m, 2)),
            "color_hex": color_hex,
            "label": label,
            "wall_width": wall_width
        }
        self.placed_wall_openings.append(new_op)

        # Asegurar que todos los elementos asociados al muro queden centrados al centro del muro
        self._rebalance_wall_openings(wall_id, dist, wall_width)
        self._sync_counts_from_openings()

    def _rebalance_wall_openings(self, wall_id: str, center_dist: float, wall_width: float):
        """
        Asegura que los vanos en el mismo muro queden siempre centrados horizontalmente.
        Si coexisten puerta y ventana en el mismo panel de Tilt-up, la ventana se posiciona
        por encima de la puerta para evitar colisiones verticales.
        """
        ops = [op for op in self.placed_wall_openings if op.get("wall_id") == wall_id]
        # Ambos elementos quedan centrados horizontalmente en el eje vertical del panel de muro
        for op in ops:
            op["dist"] = round(center_dist, 3)

        if len(ops) >= 2:
            door_op = next((op for op in ops if op.get("opening_type") in ("DOCKS", "RAPID_DOOR", "EMERGENCY_DOOR", "KNOCK_OUT")), None)
            win_op = next((op for op in ops if op.get("opening_type") in ("WINDOW", "LOUVER", "EXHAUST")), None)
            if door_op and win_op:
                door_top = door_op.get("sill_m", 0.0) + door_op.get("height_m", 2.20)
                # Si la ventana quedó a una altura que invade la puerta, elevarla por encima de la puerta
                if win_op.get("sill_m", 0.0) < door_top + 0.20:
                    win_op["sill_m"] = round(door_top + 0.30, 2)
                    win_op["label"] = f"Ventana (a +{win_op['sill_m']:.2f}m)"

    def remove_wall_opening(self, wall_id: str, opening_type: Optional[str] = None):
        """Elimina un vano específico o todos los vanos del muro"""
        if opening_type:
            self.placed_wall_openings = [
                op for op in self.placed_wall_openings
                if not (op.get("wall_id") == wall_id and op.get("opening_type") == opening_type)
            ]
            # Si quedó un vano en ese muro, volver a centrarlo
            ops = [op for op in self.placed_wall_openings if op.get("wall_id") == wall_id]
            if len(ops) == 1:
                # Restaurar distancia centrada aproximada
                pass
        else:
            self.placed_wall_openings = [op for op in self.placed_wall_openings if op.get("wall_id") != wall_id]
        self._sync_counts_from_openings()

    def get_openings_on_wall(self, wall_id: str) -> List[Dict[str, Any]]:
        """Devuelve todos los vanos asignados a un muro"""
        return [op for op in self.placed_wall_openings if op.get("wall_id") == wall_id]

    def get_opening_on_wall(self, wall_id: str) -> Optional[Dict[str, Any]]:
        """Devuelve el primer vano asignado a un muro, si existe"""
        ops = self.get_openings_on_wall(wall_id)
        return ops[0] if ops else None

    def is_wall_full_sheet(self, wall_id: str) -> bool:
        """Indica si el panel de muro en sistema Lámina/Panel fue convertido a todo lámina (sin muro de block)."""
        if not wall_id:
            return False
        ids = getattr(self, 'full_sheet_wall_ids', None) or []
        return str(wall_id) in ids

    def set_wall_full_sheet(self, wall_id: str, full_sheet: bool = True):
        """Establece o restaura un panel de muro como todo lámina (sin muro de block)."""
        if not wall_id:
            return
        if not hasattr(self, 'full_sheet_wall_ids') or self.full_sheet_wall_ids is None:
            self.full_sheet_wall_ids = []
        w_str = str(wall_id)
        if full_sheet:
            if w_str not in self.full_sheet_wall_ids:
                self.full_sheet_wall_ids.append(w_str)
        else:
            self.full_sheet_wall_ids = [wid for wid in self.full_sheet_wall_ids if wid != w_str]

    def toggle_wall_full_sheet(self, wall_id: str) -> bool:
        """Alterna el estado de todo lámina (sin block) para un panel de muro y devuelve el nuevo estado."""
        new_state = not self.is_wall_full_sheet(wall_id)
        self.set_wall_full_sheet(wall_id, new_state)
        return new_state

    def resolve_opening_position(self, op: Dict[str, Any], perimeter_walls: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        Resuelve la posición geométrica real y actualizada de un vano o dock leveler
        directamente desde los paneles actuales de calculate_perimeter_walls() para garantizar
        sincronización 100% entre Planta 2D, Perspectiva 3D, Elevaciones y Cortes.
        """
        w_m = max(10.0, float(getattr(self, 'width_x', 120.0)))
        l_m = max(10.0, float(getattr(self, 'length_y', 60.0)))
        f_raw = str(op.get("facade", "SUR")).strip().upper()
        if any(k in f_raw for k in ("PONIENTE", "OESTE", "WEST")) or f_raw in ("1", "W") or f_raw.startswith("EJE 1"):
            fac_norm = "PONIENTE"
        elif any(k in f_raw for k in ("ORIENTE", "ESTE", "EAST")) or f_raw in ("E",):
            fac_norm = "ORIENTE"
        elif any(k in f_raw for k in ("NORTE", "NORTH")) or f_raw in ("N",) or f_raw.startswith("EJE E"):
            fac_norm = "NORTE"
        else:
            fac_norm = "SUR"

        raw_dist = float(op.get("dist", 0.0) or 0.0)
        wall_id = str(op.get("wall_id", "") or "").strip()

        if perimeter_walls is None:
            try:
                perimeter_walls = self.calculate_perimeter_walls()
            except Exception:
                perimeter_walls = []

        matched_panel = None
        matched_facade = fac_norm
        cands = []

        for wall in (perimeter_walls or []):
            w_fac = str(wall.get("facade", "")).upper()
            seg_idx = wall.get("segment_index", 0)
            for panel in wall.get("panels", []):
                p_idx = panel.get("panel_index", 0)
                pid = f"{w_fac}_Seg{seg_idx+1}_Panel{p_idx+1}"
                if wall_id and pid == wall_id:
                    matched_panel = panel
                    matched_facade = w_fac
                    break
                if w_fac == fac_norm:
                    cands.append((w_fac, panel))
            if matched_panel is not None:
                break

        if matched_panel is None and cands:
            if fac_norm in ("NORTE", "SUR"):
                matched_facade, matched_panel = min(cands, key=lambda item: abs(float(item[1]["center"][0]) - raw_dist))
            else:
                target_y2d = l_m - raw_dist
                matched_facade, matched_panel = min(cands, key=lambda item: abs(float(item[1]["center"][1]) - target_y2d))

        if matched_panel is not None:
            cx_2d = float(matched_panel["center"][0])
            cy_2d = float(matched_panel["center"][1])
            base_dist = cx_2d if matched_facade in ("NORTE", "SUR") else (l_m - cy_2d)
            offset_x = float(op.get("offset_x", 0.0) or 0.0)
            dist_resolved = base_dist + offset_x
            op["dist"] = round(dist_resolved, 3)
            return {
                "dist": dist_resolved,
                "base_dist": base_dist,
                "offset_x": offset_x,
                "cx_2d": cx_2d,
                "cy_2d": cy_2d,
                "facade": matched_facade,
                "width": float(matched_panel.get("width", op.get("wall_width", 6.0))),
            }

        cx_fallback = raw_dist if fac_norm in ("NORTE", "SUR") else (0.0 if fac_norm == "PONIENTE" else w_m)
        cy_fallback = (l_m if fac_norm == "SUR" else 0.0) if fac_norm in ("NORTE", "SUR") else (l_m - raw_dist)
        offset_x = float(op.get("offset_x", 0.0) or 0.0)
        return {
            "dist": raw_dist,
            "base_dist": raw_dist - offset_x,
            "offset_x": offset_x,
            "cx_2d": cx_fallback,
            "cy_2d": cy_fallback,
            "facade": fac_norm,
            "width": float(op.get("wall_width", 6.0)),
        }

    def get_opening_lateral_clearance(self) -> float:
        """
        Retorna la dimensión horizontal permisible separada del paño lateral del muro
        para sistemas Tilt-up y Precast (por default 0.60 m, configurable).
        """
        try:
            from src.models.config_manager import load_disciplines_config
            cfg = load_disciplines_config()
            return float(cfg.get("muros", {}).get("restriccion_vano_lateral_m", 0.60))
        except Exception:
            return 0.60

    def get_opening_inter_clearance(self) -> float:
        """
        Retorna la separación horizontal mínima permisible entre paños de dos vanos contiguos en el mismo muro
        para sistemas Tilt-up y Precast (por default 0.60 m, configurable).
        """
        try:
            from src.models.config_manager import load_disciplines_config
            cfg = load_disciplines_config()
            return float(cfg.get("muros", {}).get("restriccion_entre_vanos_m", 0.60))
        except Exception:
            return 0.60

    def get_wall_thickness(self) -> float:
        """Devuelve el espesor real del muro en metros según el tipo seleccionado o sistema."""
        ws_low = getattr(self, 'wall_system', 'tilt').lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        if not is_tu and not is_pc:
            # Sistema Lámina / Panel: si es Panel, su desplante es la Dala de Desplante (dala_width)
            if "panel" in str(getattr(self, 'lamina_wall_subtype', 'Lámina')).lower():
                return round(max(0.10, float(getattr(self, 'dala_width', 0.20) or 0.20)), 4)
        wt = getattr(self, 'selected_wall_type', '') or ''
        import re
        m = re.search(r'(\d+(?:\.\d+)?)\s*["\']', wt)
        if m:
            return round(float(m.group(1)) * 0.0254, 4)
        m_cm = re.search(r'(\d+(?:\.\d+)?)\s*cm', wt, re.IGNORECASE)
        if m_cm:
            return round(float(m_cm.group(1)) / 100.0, 4)
        return 0.1778 if is_tu else 0.2032  # 7" (0.1778m) para Tilt-up, 8" (0.2032m) para Precast

    def is_point_inside(self, x: float, y: float, margin: float = 0.0) -> bool:
        """Determina si un punto (x, y) está dentro del polígono de la nave con inclusión perimetral y tolerancias."""
        import math
        poly = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
        if not poly or len(poly) < 3:
            return (0.0 + margin <= x <= self.width_x - margin) and (0.0 + margin <= y <= self.length_y - margin)
        
        n = len(poly)

        # Si el margen es nulo o cercano a 0, incluir puntos sobre los bordes y esquinas del perímetro
        if margin <= 0.05:
            for i in range(n):
                p1x, p1y = poly[i]
                p2x, p2y = poly[(i + 1) % n]
                dx = p2x - p1x
                dy = p2y - p1y
                l2 = dx * dx + dy * dy
                if l2 < 1e-12:
                    dist = math.hypot(x - p1x, y - p1y)
                else:
                    t = max(0.0, min(1.0, ((x - p1x) * dx + (y - p1y) * dy) / l2))
                    dist = math.hypot(x - (p1x + t * dx), y - (p1y + t * dy))
                if dist <= 0.25: # En el muro perimetral
                    return True

        # Ray-casting para interior
        inside = False
        for i in range(n):
            p1x, p1y = poly[i]
            p2x, p2y = poly[(i + 1) % n]
            if ((p1y > y) != (p2y > y)) and (x < (p2x - p1x) * (y - p1y) / (p2y - p1y + 1e-12) + p1x):
                inside = not inside

        if not inside:
            return False

        if margin > 0.05:
            for i in range(n):
                p1x, p1y = poly[i]
                p2x, p2y = poly[(i + 1) % n]
                dx = p2x - p1x
                dy = p2y - p1y
                l2 = dx * dx + dy * dy
                if l2 < 1e-12:
                    dist = math.hypot(x - p1x, y - p1y)
                else:
                    t = max(0.0, min(1.0, ((x - p1x) * dx + (y - p1y) * dy) / l2))
                    dist = math.hypot(x - (p1x + t * dx), y - (p1y + t * dy))
                if dist < margin:
                    return False
        return True

    def calculate_columns(self) -> List[Dict[str, Any]]:
        """
        Calcula y modula la retícula de columnas estructurales completas:
        - Regla General: Las columnas solo estarán dentro de la nave o en sus muros perimetrales;
          no pueden existir columnas fuera del interior de la nave.
        - Tilt-Up: Muros de carga sin columnas en fachada ni perímetro. Columnas principales (Verde #10b981, 0.40m)
          van ÚNICAMENTE en el INTERIOR en las intersecciones de ejes.
        - Precast (Fachadas y Ejes):
          1. En la fachada, las columnas en los ejes serán de las principales (verdes, 0.40m).
          2. Las secundarias (Azul Acero #6990AB, 0.30m), todas las que estén entre ejes, alineadas al centro con la junta vertical de las fachadas.
          3. En el interior, columnas principales (verdes, 0.40m) en las intersecciones de ejes.
        """
        import math
        raw_poly = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
        w = max(10.0, float(getattr(self, 'width_x', 120.0)))
        l = max(10.0, float(getattr(self, 'length_y', 60.0)))
        if len(raw_poly) < 3:
            poly = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        else:
            poly = [tuple(p) for p in raw_poly]
            if len(poly) >= 4 and math.isclose(poly[0][0], poly[-1][0], abs_tol=1e-3) and math.isclose(poly[0][1], poly[-1][1], abs_tol=1e-3):
                poly.pop()

        is_tu = "tilt" in getattr(self, 'wall_system', 'tilt').lower()

        def pt_seg_dist(px, py, x1, y1, x2, y2):
            dx = x2 - x1
            dy = y2 - y1
            l2 = dx * dx + dy * dy
            if l2 < 1e-12:
                return math.hypot(px - x1, py - y1)
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
            return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

        def check_point_location(tx, ty, tol=0.35):
            n = len(poly)
            # 1. Distancia a bordes perimetrales
            for i in range(n):
                p1x, p1y = poly[i]
                p2x, p2y = poly[(i + 1) % n]
                if pt_seg_dist(tx, ty, p1x, p1y, p2x, p2y) <= tol:
                    return 'perimeter'
            # 2. Ray-casting para interior
            inside = False
            for i in range(n):
                p1x, p1y = poly[i]
                p2x, p2y = poly[(i + 1) % n]
                if ((p1y > ty) != (p2y > ty)) and (tx < (p2x - p1x) * (ty - p1y) / (p2y - p1y + 1e-12) + p1x):
                    inside = not inside
            return 'interior' if inside else 'outside'

        grids = self.calculate_grids()
        grids_x = grids.get("Grids_X", [])
        grids_y = grids.get("Grids_Y", [])

        columns = []

        # 1. Columnas en Intersecciones de Ejes:
        # - Interior: Columna Principal (Verde #10b981, 0.40m) tanto en Tilt-up como en Precast
        # - Perímetro / Fachada:
        #   * Precast: "en precast, en la fachada, las columnas en los ejes, serán de las principales (verdes)"
        #   * Tilt-Up: Sin columnas perimetrales (los muros de concreto Tilt-Up son auto-portantes)
        for gx in grids_x:
            for gy in grids_y:
                # tx, ty en espacio de polígono trazado (pantalla: y=0 arriba/Norte, y=l abajo/Sur)
                tx = gx.coordinate
                ty = l - gy.coordinate

                loc = check_point_location(tx, ty, tol=0.35)

                if loc == 'outside':
                    continue
                elif loc == 'interior':
                    columns.append({
                        "x": gx.coordinate,
                        "y": gy.coordinate,
                        "grid_x": gx.name,
                        "grid_y": gy.name,
                        "is_primary": True,
                        "is_perimeter": False,
                        "is_corner": False,
                        "name": f"Columna Principal {gx.name}-{gy.name}",
                        "size": 0.40
                    })
                elif loc == 'perimeter':
                    # En sistema Tilt-Up, los muros de concreto perimetrales son autoportantes (muros de carga),
                    # por lo que NO llevan columnas en el perímetro ni en las esquinas.
                    # En Precast o estructuras aporticadas (no Tilt-Up), las columnas en los ejes son columnas primarias.
                    if not is_tu:
                        is_corner_pt = any(math.hypot(tx - px, ty - py) < 0.5 for px, py in poly)
                        columns.append({
                            "x": gx.coordinate,
                            "y": gy.coordinate,
                            "grid_x": gx.name,
                            "grid_y": gy.name,
                            "is_primary": True,
                            "is_perimeter": True,
                            "is_corner": is_corner_pt,
                            "name": f"Columna Principal {'Esquina' if is_corner_pt else 'Fachada'} {gx.name}-{gy.name}",
                            "size": 0.40
                        })

        # En sistemas No Tilt-Up (ej. Precast), asegurar columnas en todas las esquinas del polígono si no coincidieron exactamente con ejes
        if not is_tu:
            for px, py in poly:
                cx = round(px, 4)
                cy = round(l - py, 4)
                if not any(math.hypot(cx - col["x"], cy - col["y"]) < 0.35 for col in columns):
                    close_gx = next((gx.name for gx in grids_x if abs(gx.coordinate - cx) < 0.5), None)
                    close_gy = next((gy.name for gy in grids_y if abs(gy.coordinate - cy) < 0.5), None)
                    columns.append({
                        "x": cx,
                        "y": cy,
                        "grid_x": close_gx,
                        "grid_y": close_gy,
                        "is_primary": True,
                        "is_perimeter": True,
                        "is_corner": True,
                        "name": f"Columna Principal Esquina {close_gx or ''}-{close_gy or ''}".strip(),
                        "size": 0.40
                    })

        # 2. Columnas Secundarias / Intermedias Perimetrales:
        # - Precast: dependen del despiece de muros (walls_per_bay), alineadas con la junta vertical de las fachadas.
        # - Lámina / Panel: NO dependen del muro sino de la distancia entre ejes (claro).
        #   Si el claro entre ejes rebasa la longitud máxima permisible (max_secondary_col_span),
        #   se divide el claro en partes iguales (<= max_secondary_col_span) y se insertan 1, 2 o más columnas intermedias.
        if not is_tu:
            sys_low = getattr(self, 'wall_system', '').lower()
            is_pc = "precast" in sys_low
            walls = self.calculate_perimeter_walls()
            bay_x = max(6.0, getattr(self, 'bay_spacing_x', 15.0))
            bay_y = max(6.0, getattr(self, 'bay_spacing_y', 15.0))
            walls_per_bay = max(1, getattr(self, 'walls_per_bay', 2))
            max_col_span = max(1.0, float(getattr(self, 'max_secondary_col_span', 6.00) or 6.00))

            for wall in walls:
                p1 = wall["p1"]
                p2 = wall["p2"]
                dx = p2[0] - p1[0]
                dy = p2[1] - p1[1]
                edge_len = math.hypot(dx, dy)
                if edge_len < 1e-4:
                    continue
                ux = dx / edge_len
                uy = dy / edge_len
                is_horiz = abs(uy) < 0.5
                nominal_bay = bay_x if is_horiz else bay_y

                if is_pc:
                    nx_w, ny_w = wall.get("normal", (0.0, 0.0))
                    off_in_w = float(wall.get("exterior_offset", 0.0) or 0.0)
                    wall_joints = wall.get("joints", [])
                    for j_int, _j_ext in wall_joints:
                        pj_grid = (j_int[0] - off_in_w * nx_w, j_int[1] - off_in_w * ny_w)

                        # Coordenadas canónicas del modelo
                        cx = round(pj_grid[0], 4)
                        cy = round(l - pj_grid[1], 4)

                        # Verificar si coincide con una columna principal en un eje
                        is_on_axis = False
                        for c in columns:
                            if math.hypot(cx - c["x"], cy - c["y"]) < 0.35:
                                is_on_axis = True
                                break

                        if not is_on_axis:
                            columns.append({
                                "x": cx,
                                "y": cy,
                                "grid_x": None,
                                "grid_y": None,
                                "is_primary": False,
                                "is_perimeter": True,
                                "is_corner": False,
                                "name": f"Columna Secundaria {wall['facade']}",
                                "size": 0.30
                            })
                else:
                    # Sistema Lámina / Panel: modulación de columnas intermedias perimetrales por claro entre ejes
                    raw_dists = [0.0, edge_len]
                    for c in columns:
                        if not c.get("is_primary", True):
                            continue
                        px_c = float(c["x"])
                        py_c = float(l - c["y"])
                        if pt_seg_dist(px_c, py_c, p1[0], p1[1], p2[0], p2[1]) <= 0.40:
                            proj_d = (px_c - p1[0]) * ux + (py_c - p1[1]) * uy
                            if -0.15 <= proj_d <= edge_len + 0.15:
                                raw_dists.append(max(0.0, min(edge_len, proj_d)))

                    raw_dists.sort()
                    axis_dists = []
                    for d_val in raw_dists:
                        if not axis_dists or abs(d_val - axis_dists[-1]) > 0.25:
                            axis_dists.append(d_val)

                    for idx_d in range(len(axis_dists) - 1):
                        d_start = axis_dists[idx_d]
                        d_end = axis_dists[idx_d + 1]
                        clear_span = d_end - d_start
                        if clear_span > max_col_span + 1e-3:
                            num_sub = int(math.ceil((clear_span - 1e-3) / max_col_span))
                            sub_step = clear_span / float(num_sub)
                            for s in range(1, num_sub):
                                d_pos = d_start + s * sub_step
                                pj_sec = (p1[0] + d_pos * ux, p1[1] + d_pos * uy)
                                cx = round(pj_sec[0], 4)
                                cy = round(l - pj_sec[1], 4)
                                is_dup = any(math.hypot(cx - c["x"], cy - c["y"]) < 0.35 for c in columns)
                                if not is_dup:
                                    columns.append({
                                        "x": cx,
                                        "y": cy,
                                        "grid_x": None,
                                        "grid_y": None,
                                        "is_primary": False,
                                        "is_perimeter": True,
                                        "is_corner": False,
                                        "name": f"Columna Intermedia {wall['facade']} (Claro {clear_span:.2f}m / {num_sub})",
                                        "size": 0.30
                                    })

        return columns

    def calculate_perimeter_walls(self) -> List[Dict[str, Any]]:
        """
        Calcula la geometria exacta de todos los muros perimetrales a partir de las lineas
        de trazo de la nave (traced_perimeter_points) o del perimetro rectangular por default.
        Implementa las reglas de Dynamo (HMO_Warehouse_Generator_3.0.dyn):
        1. Location Line = Finish Face Interior (las lineas trazadas son el pano interior).
        2. Normales exteriores para espesor hacia afuera (DotProduct / outward normal).
        3. Deteccion y clasificacion automatica de orientacion: NORTE, SUR, ORIENTE, PONIENTE.
        4. Reglas de esquinas para Tilt-up (traslape y juntas) y Precolado (offset exterior uniforme y DisallowWallJoin).
        5. Modulacion de paneles por crujia segun walls_per_bay con juntas verticales de 19mm (3/4").
        """
        import math

        raw_pts = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
        w = max(10.0, float(getattr(self, 'width_x', 120.0)))
        l = max(10.0, float(getattr(self, 'length_y', 60.0)))

        if len(raw_pts) < 3:
            pts = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        else:
            pts = [tuple(p) for p in raw_pts]
            if len(pts) >= 4 and math.isclose(pts[0][0], pts[-1][0], abs_tol=1e-3) and math.isclose(pts[0][1], pts[-1][1], abs_tol=1e-3):
                pts.pop()

        n = len(pts)
        if n < 3:
            return []

        # Asegurar orden horario (Clockwise en pantalla donde Y crece al Sur)
        signed_area2 = 0.0
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            signed_area2 += (x1 * y2 - x2 * y1)

        if signed_area2 < 0:
            pts = list(reversed(pts))

        ws_low = getattr(self, 'wall_system', 'tilt').lower()
        is_tu = "tilt" in ws_low
        is_pc = "precast" in ws_low
        if is_tu:
            v_joint_m = float(getattr(self, 'tilt_up_joint', 0.019) or 0.019)
        elif is_pc:
            v_joint_m = float(getattr(self, 'vertical_joint', 0.019) or 0.019)
        else:
            v_joint_m = 0.0
        if (is_tu or is_pc) and v_joint_m <= 0.0:
            v_joint_m = 0.019
        wall_th = self.get_wall_thickness()
        front_off = getattr(self, 'front_grid_offset', 0.4572)
        off_in = 0.0 if is_tu else front_off
        off_out = off_in + wall_th

        # 1. Vectores directores y normales exteriores (dy, -dx)
        edge_info = []
        for i in range(n):
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            length = math.hypot(dx, dy)
            ux = dx / length if length > 1e-4 else 0.0
            uy = dy / length if length > 1e-4 else 0.0
            nx = uy
            ny = -ux
            edge_info.append({
                "p1": p1,
                "p2": p2,
                "len": length,
                "u": (ux, uy),
                "n": (nx, ny)
            })

        def line_intersection(p1, d1, p2, d2):
            det = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(det) < 1e-6:
                return p1
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            t = (dx * d2[1] - dy * d2[0]) / det
            return (p1[0] + t * d1[0], p1[1] + t * d1[1])

        # 2. Intersección de líneas interiores y exteriores de muros
        int_corners = []
        ext_corners = []
        for i in range(n):
            e_prev = edge_info[(i - 1) % n]
            e_curr = edge_info[i]
            p_prev_int = (e_prev["p1"][0] + off_in * e_prev["n"][0], e_prev["p1"][1] + off_in * e_prev["n"][1])
            p_curr_int = (e_curr["p1"][0] + off_in * e_curr["n"][0], e_curr["p1"][1] + off_in * e_curr["n"][1])
            int_corners.append(line_intersection(p_prev_int, e_prev["u"], p_curr_int, e_curr["u"]))

            p_prev_ext = (e_prev["p1"][0] + off_out * e_prev["n"][0], e_prev["p1"][1] + off_out * e_prev["n"][1])
            p_curr_ext = (e_curr["p1"][0] + off_out * e_curr["n"][0], e_curr["p1"][1] + off_out * e_curr["n"][1])
            ext_corners.append(line_intersection(p_prev_ext, e_prev["u"], p_curr_ext, e_curr["u"]))

        # 3. Generación de muros, despiece y juntas (respetando ejes reales y Desfase del Eje en Tilt-up según Dynamo)
        walls_per_bay = max(1, getattr(self, 'walls_per_bay', 2))
        bay_x = max(6.0, getattr(self, 'bay_spacing_x', 15.0))
        bay_y = max(6.0, getattr(self, 'bay_spacing_y', 15.0))
        grids_data = self.calculate_grids()
        grids_x = grids_data.get("Grids_X", [])
        grids_y = grids_data.get("Grids_Y", [])
        tu_off = float(getattr(self, 'front_grid_offset', 0.4572) or 0.0) if is_tu else 0.0

        wall_elements = []
        for i in range(n):
            info = edge_info[i]
            p1 = info["p1"]
            p2 = info["p2"]
            u = info["u"]
            n_vec = info["n"]
            length = info["len"]
            nx, ny = n_vec
            ux, uy = u

            is_horizontal = abs(ny) >= abs(nx)
            if is_horizontal:
                facade = "NORTE" if ny < 0 else "SUR"
                nominal_bay = bay_x
            else:
                facade = "ORIENTE" if nx > 0 else "PONIENTE"
                nominal_bay = bay_y

            c_int_1 = int_corners[i]
            c_int_2 = int_corners[(i + 1) % n]
            c_ext_1 = ext_corners[i]
            c_ext_2 = ext_corners[(i + 1) % n]

            # Regla de encuentro y separación de junta vertical en TODAS las esquinas (exteriores y resaques):
            # Prioridad de esquinas invertida:
            # - Muros verticales (Oriente/Poniente) tienen prioridad y sobrepasan, corriendo completos
            #   hasta el paño exterior del muro perpendicular.
            # - Muros horizontales (Norte/Sur) rematan en el grid contra el muro vertical,
            #   separados la medida de la junta vertical (v_joint_m) de modo que ningún muro toque al otro.
            if not is_horizontal:
                # Muros verticales: sobrepasan
                if uy >= 0:
                    y_start = min(c_int_1[1], c_ext_1[1])
                    y_end = max(c_int_2[1], c_ext_2[1])
                else:
                    y_start = max(c_int_1[1], c_ext_1[1])
                    y_end = min(c_int_2[1], c_ext_2[1])
                p1_w_int = (c_int_1[0], y_start)
                p2_w_int = (c_int_2[0], y_end)
                p1_w_ext = (c_ext_1[0], y_start)
                p2_w_ext = (c_ext_2[0], y_end)
            else:
                # Muros horizontales: rematan en el grid contra el muro vertical
                if ux >= 0:
                    x_start = max(c_int_1[0], c_ext_1[0]) + v_joint_m
                    x_end = min(c_int_2[0], c_ext_2[0]) - v_joint_m
                else:
                    x_start = min(c_int_1[0], c_ext_1[0]) - v_joint_m
                    x_end = max(c_int_2[0], c_ext_2[0]) + v_joint_m
                p1_w_int = (x_start, c_int_1[1])
                p2_w_int = (x_end, c_int_2[1])
                p1_w_ext = (x_start, c_ext_1[1])
                p2_w_ext = (x_end, c_ext_2[1])

            # Puntos de junta interiores y exteriores alineados a los ejes reales y desfase Dynamo (Ejes Centrales)
            joints = []
            if is_horizontal and abs(p2[0] - p1[0]) > 1e-4:
                x_min = min(p1[0], p2[0])
                x_max = max(p1[0], p2[0])
                gx_in = sorted([float(g.coordinate) for g in grids_x if x_min - 0.15 <= float(g.coordinate) <= x_max + 0.15])
                if not gx_in or abs(gx_in[0] - x_min) > 0.25:
                    gx_in = [x_min] + [x for x in gx_in if x > x_min + 0.25]
                else:
                    gx_in[0] = x_min
                if abs(gx_in[-1] - x_max) > 0.25:
                    gx_in = [x for x in gx_in if x < x_max - 0.25] + [x_max]
                else:
                    gx_in[-1] = x_max

                if len(gx_in) < 2:
                    nb_fb = max(1, int(round((x_max - x_min) / nominal_bay)))
                    gx_in = [x_min + k * (x_max - x_min) / nb_fb for k in range(nb_fb + 1)]

                shifted_bays = []
                for idx_g, gx_val in enumerate(gx_in):
                    if 0 < idx_g < len(gx_in) - 1:
                        shifted_bays.append(min(x_max - 0.05, max(x_min + 0.05, gx_val + tu_off)))
                    else:
                        shifted_bays.append(gx_val)

                joint_x_list = []
                for b_idx in range(len(shifted_bays) - 1):
                    xa = shifted_bays[b_idx]
                    xb = shifted_bays[b_idx + 1]
                    dx_b = (xb - xa) / float(walls_per_bay)
                    for s in range(1, walls_per_bay):
                        joint_x_list.append(xa + s * dx_b)
                    if b_idx < len(shifted_bays) - 2:
                        joint_x_list.append(xb)

                joint_x_list.sort(reverse=(p2[0] < p1[0]))
                for jx in joint_x_list:
                    t_seg = (jx - p1[0]) / (p2[0] - p1[0])
                    pj_grid = (jx, p1[1] + t_seg * (p2[1] - p1[1]))
                    pj_int = (pj_grid[0] + off_in * nx, pj_grid[1] + off_in * ny)
                    pj_ext = (pj_grid[0] + off_out * nx, pj_grid[1] + off_out * ny)
                    joints.append((pj_int, pj_ext))

            elif (not is_horizontal) and abs(p2[1] - p1[1]) > 1e-4:
                ym1 = l - p1[1]
                ym2 = l - p2[1]
                ym_min = min(ym1, ym2)
                ym_max = max(ym1, ym2)
                gy_in = sorted([float(g.coordinate) for g in grids_y if ym_min - 0.15 <= float(g.coordinate) <= ym_max + 0.15])
                if not gy_in or abs(gy_in[0] - ym_min) > 0.25:
                    gy_in = [ym_min] + [y for y in gy_in if y > ym_min + 0.25]
                else:
                    gy_in[0] = ym_min
                if abs(gy_in[-1] - ym_max) > 0.25:
                    gy_in = [y for y in gy_in if y < ym_max - 0.25] + [ym_max]
                else:
                    gy_in[-1] = ym_max

                if len(gy_in) < 2:
                    nb_fb = max(1, int(round((ym_max - ym_min) / nominal_bay)))
                    gy_in = [ym_min + k * (ym_max - ym_min) / nb_fb for k in range(nb_fb + 1)]

                shifted_bays = []
                for idx_g, gy_val in enumerate(gy_in):
                    if 0 < idx_g < len(gy_in) - 1:
                        shifted_bays.append(min(ym_max - 0.05, max(ym_min + 0.05, gy_val + tu_off)))
                    else:
                        shifted_bays.append(gy_val)

                joint_ym_list = []
                for b_idx in range(len(shifted_bays) - 1):
                    ya = shifted_bays[b_idx]
                    yb = shifted_bays[b_idx + 1]
                    dy_b = (yb - ya) / float(walls_per_bay)
                    for s in range(1, walls_per_bay):
                        joint_ym_list.append(ya + s * dy_b)
                    if b_idx < len(shifted_bays) - 2:
                        joint_ym_list.append(yb)

                joint_y_list = [l - ym for ym in joint_ym_list]
                joint_y_list.sort(reverse=(p2[1] < p1[1]))
                for jy in joint_y_list:
                    t_seg = (jy - p1[1]) / (p2[1] - p1[1])
                    pj_grid = (p1[0] + t_seg * (p2[0] - p1[0]), jy)
                    pj_int = (pj_grid[0] + off_in * nx, pj_grid[1] + off_in * ny)
                    pj_ext = (pj_grid[0] + off_out * nx, pj_grid[1] + off_out * ny)
                    joints.append((pj_int, pj_ext))

            else:
                num_bays_fb = max(1, int(round(length / nominal_bay)))
                bays_d = [k * (length / num_bays_fb) for k in range(num_bays_fb + 1)]
                for idx_g in range(1, len(bays_d) - 1):
                    bays_d[idx_g] = min(length - 0.05, max(0.05, bays_d[idx_g] + tu_off))
                for b_idx in range(len(bays_d) - 1):
                    da = bays_d[b_idx]
                    db = bays_d[b_idx + 1]
                    dd = (db - da) / float(walls_per_bay)
                    for s in range(1, walls_per_bay):
                        d_val = da + s * dd
                        pj_grid = (p1[0] + d_val * ux, p1[1] + d_val * uy)
                        joints.append(((pj_grid[0] + off_in * nx, pj_grid[1] + off_in * ny),
                                       (pj_grid[0] + off_out * nx, pj_grid[1] + off_out * ny)))
                    if b_idx < len(bays_d) - 2:
                        pj_grid = (p1[0] + db * ux, p1[1] + db * uy)
                        joints.append(((pj_grid[0] + off_in * nx, pj_grid[1] + off_in * ny),
                                       (pj_grid[0] + off_out * nx, pj_grid[1] + off_out * ny)))

            num_panels = len(joints) + 1

            # Paneles modulares con separación real de junta vertical (v_joint_m) entre paneles y en esquinas
            panels = []
            pts_int_seq = [p1_w_int] + [j[0] for j in joints] + [p2_w_int]
            pts_ext_seq = [p1_w_ext] + [j[1] for j in joints] + [p2_w_ext]
            half_j = v_joint_m * 0.5

            for s in range(num_panels):
                pi0_raw = pts_int_seq[s]
                pi1_raw = pts_int_seq[s + 1]
                po0_raw = pts_ext_seq[s]
                po1_raw = pts_ext_seq[s + 1]

                # Desplazar medio espesor de junta vertical en las uniones intermedias entre paneles
                s_off = half_j if (s > 0 and half_j > 0.0) else 0.0
                e_off = half_j if (s < num_panels - 1 and half_j > 0.0) else 0.0

                pi0 = (pi0_raw[0] + s_off * ux, pi0_raw[1] + s_off * uy)
                po0 = (po0_raw[0] + s_off * ux, po0_raw[1] + s_off * uy)
                pi1 = (pi1_raw[0] - e_off * ux, pi1_raw[1] - e_off * uy)
                po1 = (po1_raw[0] - e_off * ux, po1_raw[1] - e_off * uy)

                p_center = (
                    (pi0[0] + pi1[0] + po0[0] + po1[0]) / 4.0,
                    (pi0[1] + pi1[1] + po0[1] + po1[1]) / 4.0
                )
                panels.append({
                    "panel_index": s,
                    "poly": [pi0, pi1, po1, po0],
                    "center": p_center,
                    "width": math.hypot(pi1[0] - pi0[0], pi1[1] - pi0[1])
                })

            wall_elements.append({
                "segment_index": i,
                "facade": facade,
                "p1": p1,
                "p2": p2,
                "p1_int": p1_w_int,
                "p2_int": p2_w_int,
                "p1_ext": p1_w_ext,
                "p2_ext": p2_w_ext,
                "wall_polygon": [p1_w_int, p2_w_int, p2_w_ext, p1_w_ext],
                "length": math.hypot(p2_w_int[0] - p1_w_int[0], p2_w_int[1] - p1_w_int[1]),
                "dir": u,
                "normal": n_vec,
                "thickness": wall_th,
                "exterior_offset": off_in,
                "vertical_joint": v_joint_m,
                "num_panels": num_panels,
                "panels": panels,
                "joints": joints
            })

        return wall_elements

    def get_interior_wall_contour(self) -> List[Tuple[float, float]]:
        """
        Calcula el polígono cerrado del paño interior continuo de los muros perimetrales.
        Garantiza que el firme (slab) coincida exactamente con el paño interior de los muros
        tanto en Tilt-up (offset 0.0) como en Precast (offset exterior 0.4572m).
        """
        walls = self.calculate_perimeter_walls()
        if not walls:
            w = float(getattr(self, 'width_x', 120.0))
            l = float(getattr(self, 'length_y', 60.0))
            return [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        n = len(walls)
        int_pts = []
        for i in range(n):
            w1 = walls[i]
            w2 = walls[(i + 1) % n]
            p1a, p1b = w1["p1_int"], w1["p2_int"]
            p2a, p2b = w2["p1_int"], w2["p2_int"]
            dx1, dy1 = p1b[0] - p1a[0], p1b[1] - p1a[1]
            A1, B1 = -dy1, dx1
            C1 = A1 * p1a[0] + B1 * p1a[1]
            dx2, dy2 = p2b[0] - p2a[0], p2b[1] - p2a[1]
            A2, B2 = -dy2, dx2
            C2 = A2 * p2a[0] + B2 * p2a[1]
            det = A1 * B2 - A2 * B1
            if abs(det) > 1e-6:
                ix = (C1 * B2 - C2 * B1) / det
                iy = (A1 * C2 - A2 * C1) / det
                int_pts.append((round(ix, 4), round(iy, 4)))
            else:
                int_pts.append((round(p1b[0], 4), round(p1b[1], 4)))
        return int_pts

    def get_exterior_wall_contour(self) -> List[Tuple[float, float]]:
        """
        Calcula el polígono cerrado del paño exterior continuo de los muros perimetrales.
        Define el límite físico exterior absoluto de la nave para el sembrado de cuartos
        exteriores en cualquiera de los 3 sistemas constructivos (Tilt-up, Precast y Lámina/Panel).
        Los cuartos exteriores no pueden pasar de este paño exterior hacia la nave.
        """
        walls = self.calculate_perimeter_walls()
        if not walls:
            w = float(getattr(self, 'width_x', 120.0))
            l = float(getattr(self, 'length_y', 60.0))
            th = float(self.get_wall_thickness())
            off = float(getattr(self, 'front_grid_offset', 0.0) or 0.0) if "precast" in getattr(self, 'wall_system', '').lower() else 0.0
            total_off = off + th
            return [(-total_off, -total_off), (w + total_off, -total_off), (w + total_off, l + total_off), (-total_off, l + total_off)]
        n = len(walls)
        ext_pts = []
        for i in range(n):
            w1 = walls[i]
            w2 = walls[(i + 1) % n]
            p1a, p1b = w1["p1_ext"], w1["p2_ext"]
            p2a, p2b = w2["p1_ext"], w2["p2_ext"]
            dx1, dy1 = p1b[0] - p1a[0], p1b[1] - p1a[1]
            A1, B1 = -dy1, dx1
            C1 = A1 * p1a[0] + B1 * p1a[1]
            dx2, dy2 = p2b[0] - p2a[0], p2b[1] - p2a[1]
            A2, B2 = -dy2, dx2
            C2 = A2 * p2a[0] + B2 * p2a[1]
            det = A1 * B2 - A2 * B1
            if abs(det) > 1e-6:
                ix = (C1 * B2 - C2 * B1) / det
                iy = (A1 * C2 - A2 * C1) / det
                ext_pts.append((round(ix, 4), round(iy, 4)))
            else:
                ext_pts.append((round(p1b[0], 4), round(p1b[1], 4)))
        return ext_pts

    # -------------------------------------------------------------
    # MÉTODOS DE GESTIÓN Y MODELADO DE MÚLTIPLES FIRMES
    # -------------------------------------------------------------
    def get_nave_firme(self) -> Dict[str, Any]:
        """Retorna el firme de la nave principal."""
        firmes = self.get_firmes()
        for f in firmes:
            if f.get("is_nave") or f.get("id") == "firme_1":
                return f
        return firmes[0] if firmes else None

    def sync_nave_firme_with_walls(self):
        """Sincroniza el contorno del firme principal con el paño interior de los muros perimetrales."""
        self._ensure_default_firmes()
        try:
            contour = self.get_interior_wall_contour()
        except Exception:
            contour = []
        if not contour:
            raw_pts = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
            if len(raw_pts) >= 3:
                contour = [tuple(p) for p in raw_pts]
            else:
                w = float(getattr(self, 'width_x', 120.0))
                l = float(getattr(self, 'length_y', 60.0))
                contour = [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        
        nave_firme = self.get_nave_firme()
        if nave_firme:
            nave_firme["points"] = [list(p) for p in contour]
            nave_firme["is_custom_sketch"] = False

    def get_firmes(self) -> List[Dict[str, Any]]:
        """Retorna la lista de todos los firmes modelados en el proyecto."""
        if not getattr(self, "firmes", None):
            self._ensure_default_firmes()
        elif self.firmes:
            # Mantener el firme principal de la nave sincronizado con el paño interior del muro
            # (Muro de Block / Dala de Desplante en Lámina/Panel, o Muro en Precast/Tilt-Up)
            # salvo que el usuario haya trazado un boceto libre personalizado.
            nave_f = self.firmes[0]
            if not nave_f.get("is_custom_sketch", False):
                try:
                    wall_pts = self.get_interior_wall_contour()
                    if wall_pts and len(wall_pts) >= 3:
                        nave_f["points"] = [list(p) for p in wall_pts]
                except Exception:
                    pass
        return self.firmes

    def _ensure_default_firmes(self):
        """Asegura que exista al menos el firme base principal de la nave."""
        if not getattr(self, "firmes", None):
            custom_pts = getattr(self, "custom_floor_points", None)
            if custom_pts and len(custom_pts) >= 3:
                init_pts = [list(p) for p in custom_pts]
            else:
                try:
                    wall_pts = self.get_interior_wall_contour()
                except Exception:
                    wall_pts = []
                if wall_pts and len(wall_pts) >= 3:
                    init_pts = [list(p) for p in wall_pts]
                else:
                    init_pts = [[0.0, 0.0], [float(self.width_x), 0.0], [float(self.width_x), float(self.length_y)], [0.0, float(self.length_y)]]
            
            self.firmes = [{
                "id": "firme_1",
                "name": "Firme 1 (Nave Principal)",
                "floor_type": getattr(self, "selected_floor_type", 'Floor: HMO_CONCRETE PAVEMENT_6"'),
                "thickness": getattr(self, "firme_thickness", 0.15),
                "elevation": 0.0,
                "points": init_pts,
                "color": "#38BDF8",
                "is_visible": True,
            }]

    def add_firme(self, name: str = None, floor_type: str = None, thickness: float = 0.15, elevation: float = 0.0, points: list = None) -> Dict[str, Any]:
        """Agrega un nuevo firme al modelo."""
        self.get_firmes()
        idx = len(self.firmes) + 1
        f_id = f"firme_{idx}"
        f_name = name or f"Firme {idx}"
        f_type = floor_type or getattr(self, "selected_floor_type", 'Floor: HMO_CONCRETE PAVEMENT_6"')
        f_pts = [list(p) for p in points] if points and len(points) >= 3 else []
        
        palette = ["#38BDF8", "#F472B6", "#34D399", "#FBBF24", "#A78BFA", "#FB923C", "#4ADE80"]
        chosen_color = palette[(idx - 1) % len(palette)]
        
        firme_obj = {
            "id": f_id,
            "name": f_name,
            "floor_type": f_type,
            "thickness": round(float(thickness), 3),
            "elevation": round(float(elevation), 3),
            "points": f_pts,
            "color": chosen_color,
            "is_visible": True
        }
        self.firmes.append(firme_obj)
        return firme_obj

    def remove_firme(self, firme_id: str):
        """Elimina un firme por su ID. Mantiene al menos uno."""
        if not getattr(self, "firmes", None):
            return
        if len(self.firmes) <= 1:
            self.firmes[0]["points"] = []
            return
        self.firmes = [f for f in self.firmes if f.get("id") != firme_id]

    def update_firme(self, firme_id: str, **kwargs):
        """Actualiza atributos de un firme específico."""
        for f in self.get_firmes():
            if f.get("id") == firme_id:
                for k, v in kwargs.items():
                    f[k] = v
                break

    def get_firme_by_id(self, firme_id: str) -> Optional[Dict[str, Any]]:
        """Busca y retorna un firme por su ID."""
        for f in self.get_firmes():
            if f.get("id") == firme_id:
                return f
        return None

    def calc_firme_metrics(self, pts) -> Tuple[float, float, float]:
        """Calcula área (m²), perímetro (m) y volumen según puntos y espesor opcional."""
        if not pts or len(pts) < 3:
            return 0.0, 0.0, 0.0
        n = len(pts)
        area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)))
        perim = sum(math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n))
        return round(area, 2), round(perim, 2), 0.0

    def get_total_firmes_area_and_volume(self) -> Tuple[float, float]:
        """Calcula el área total (m²) y volumen total (m³) de todos los firmes modelados."""
        total_area = 0.0
        total_vol = 0.0
        for f in self.get_firmes():
            pts = f.get("points", [])
            if len(pts) >= 3:
                a, _, _ = self.calc_firme_metrics(pts)
                th = float(f.get("thickness", 0.15))
                total_area += a
                total_vol += (a * th)
        return round(total_area, 2), round(total_vol, 2)

    def get_floor_contour(self) -> List[Tuple[float, float]]:
        """
        Retorna el contorno del firme principal o contorno interior de los muros.
        Para trazado múltiple, los métodos deben usar get_firmes().
        """
        firmes = self.get_firmes()
        if firmes and firmes[0].get("points") and len(firmes[0]["points"]) >= 3:
            return [tuple(p) for p in firmes[0]["points"]]
        return self.get_interior_wall_contour()

    def get_floor_area_and_perimeter(self) -> Tuple[float, float]:
        """Calcula el área (m²) y perímetro (m) del firme principal o total."""
        firmes = self.get_firmes()
        if firmes and firmes[0].get("points") and len(firmes[0]["points"]) >= 3:
            a, p, _ = self.calc_firme_metrics(firmes[0]["points"])
            return a, p
        pts = self.get_floor_contour()
        n = len(pts)
        if n < 3:
            return 0.0, 0.0
        area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)))
        perim = sum(math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n))
        return round(area, 2), round(perim, 2)


    # -------------------------------------------------------------
    # MÉTODOS DE CIMENTACIÓN DE COLUMNAS (ZAPATAS, PILOTES, CORRIDAS)
    # -------------------------------------------------------------
    def get_column_id(self, col: Dict[str, Any]) -> str:
        """Obtiene un identificador único estandarizado para la columna (e.g. 'A-1' o '1-A')."""
        gx = col.get("grid_x")
        gy = col.get("grid_y")
        if gx and gy:
            return f"{gx}-{gy}"
        return f"C_{col.get('x', 0):.2f}_{col.get('y', 0):.2f}"

    def get_current_foundation_config(self, ftype: str = None) -> Dict[str, Any]:
        """Retorna el diccionario de configuración activo para el tipo de cimentación indicado o activo."""
        t = ftype or getattr(self, "foundation_active_type", "isolated")
        if t == "piles":
            return {
                "type": "piles",
                "pile_diameter": getattr(self, "foundation_pile_diameter", 0.60),
                "pile_depth": getattr(self, "foundation_pile_depth", 12.00),
                "pile_count": getattr(self, "foundation_pile_count", 4),
                "cap_width": getattr(self, "foundation_pile_cap_width", 2.20),
                "cap_length": getattr(self, "foundation_pile_cap_length", 2.20),
                "cap_depth": getattr(self, "foundation_pile_cap_depth", 0.80),
                "concrete_grade": getattr(self, "foundation_concrete_grade", "f'c = 250 kg/cm²")
            }
        elif t == "strip":
            return {
                "type": "strip",
                "strip_width": getattr(self, "foundation_strip_width", 1.50),
                "strip_depth": getattr(self, "foundation_strip_depth", 0.40),
                "elevation_z": getattr(self, "foundation_strip_elevation", -1.20),
                "alignment": getattr(self, "foundation_strip_alignment", "perimetral"),
                "concrete_grade": getattr(self, "foundation_concrete_grade", "f'c = 250 kg/cm²")
            }
        else:
            return {
                "type": "isolated",
                "width_b": getattr(self, "foundation_isolated_width", 2.50),
                "length_l": getattr(self, "foundation_isolated_length", 2.50),
                "depth_h": getattr(self, "foundation_isolated_depth", 0.60),
                "elevation_z": getattr(self, "foundation_isolated_elevation", -1.50),
                "has_pedestal": getattr(self, "foundation_has_pedestal", True),
                "pedestal_width": getattr(self, "foundation_pedestal_width", 0.60),
                "pedestal_length": getattr(self, "foundation_pedestal_length", 0.60),
                "pedestal_height": getattr(self, "foundation_pedestal_height", 0.90),
                "concrete_grade": getattr(self, "foundation_concrete_grade", "f'c = 250 kg/cm²")
            }

    def assign_foundation_to_columns(self, col_ids: List[str], config: Dict[str, Any] = None):
        """Asigna la cimentación configurada a una lista de IDs de columnas seleccionadas."""
        cfg = dict(config) if config else self.get_current_foundation_config()
        if not hasattr(self, 'column_foundations') or self.column_foundations is None:
            self.column_foundations = {}
        for cid in col_ids:
            self.column_foundations[str(cid)] = dict(cfg)

    def assign_foundation_to_all(self, interior_only: bool = False, perimeter_only: bool = False, primary_only: bool = False, secondary_only: bool = False, config: Dict[str, Any] = None):
        """Emplaza la cimentación activa en todas las columnas o filtradas por categoría (principales, secundarias, etc.)."""
        cols = self.calculate_columns()
        cfg = dict(config) if config else self.get_current_foundation_config()
        if not hasattr(self, 'column_foundations') or self.column_foundations is None:
            self.column_foundations = {}
        for col in cols:
            is_prim = col.get("is_primary", True)
            is_perim = col.get("is_perimeter", False)
            if primary_only and not is_prim:
                continue
            if secondary_only and is_prim:
                continue
            if interior_only and is_perim:
                continue
            if perimeter_only and not is_perim:
                continue
            cid = self.get_column_id(col)
            self.column_foundations[cid] = dict(cfg)

    def remove_foundation_from_columns(self, col_ids: List[str]):
        """Elimina la cimentación de las columnas indicadas."""
        if hasattr(self, 'column_foundations') and self.column_foundations:
            for cid in col_ids:
                self.column_foundations.pop(str(cid), None)

    def get_top_of_perimeter_footing_elevation(self) -> float:
        """
        Calcula el Nivel Superior de Zapata (N.S.Z. / top of footing slab) de las columnas perimetrales.
        Nivel Superior de Zapata = Nivel Desplante Base (elevation_z) + Peralte de Zapata (depth_h).
        Por ejemplo: -1.50 m + 0.60 m = -0.90 m.
        """
        if hasattr(self, 'column_foundations') and self.column_foundations:
            cols = self.calculate_columns()
            perim_tops = []
            for c in cols:
                if c.get("is_perimeter", False):
                    cid = self.get_column_id(c)
                    if cid in self.column_foundations:
                        cfg = self.column_foundations[cid]
                        z = float(cfg.get("elevation_z", getattr(self, 'foundation_isolated_elevation', -1.50)))
                        h = float(cfg.get("depth_h", getattr(self, 'foundation_isolated_depth', 0.60)))
                        perim_tops.append(z + h)
            if perim_tops:
                return round(max(perim_tops), 3)

        z = float(getattr(self, 'foundation_isolated_elevation', -1.50))
        h = float(getattr(self, 'foundation_isolated_depth', 0.60))
        return round(z + h, 3)

    def model_precast_wall_support(self, target_elevation: float = None):
        """
        Para el sistema constructivo Precast:
        Por norma y cálculo estructural, no existe cimentación corrida para muros;
        los muros perimetrales descansan rígidamente sobre las zapatas de las columnas perimetrales.
        Esta función:
        1. Garantiza que NO se modele zapata corrida (wall_foundation_modeled = False).
        2. Ajusta el desplante base de los muros (base_level_offset y nivel correspondiente)
           exactamente al Nivel Superior de Zapata (N.S.Z.).
        """
        if target_elevation is None:
            target_elevation = self.get_top_of_perimeter_footing_elevation()
        else:
            target_elevation = round(float(target_elevation), 3)

        self.wall_foundation_modeled = False
        self.precast_walls_adjusted_to_footing = True
        self.base_level_offset = target_elevation

        # Sincronizar niveles personalizados si existen
        if hasattr(self, 'custom_levels') and self.custom_levels:
            for lvl in self.custom_levels:
                if lvl.name.strip().upper() in ("NIVEL ANDEN", "NIVEL DESPLANTE", "NIVEL DESPLANTE MUROS"):
                    lvl.elevation = target_elevation

    def model_wall_foundation(self, config: Dict[str, Any] = None):
        """Modela / emplaza la cimentación corrida perimetral bajo muros."""
        is_precast = "precast" in getattr(self, 'wall_system', '').lower()
        if is_precast:
            top_z = config.get("target_elevation") if config else None
            self.model_precast_wall_support(top_z)
            return

        if config:
            self.wall_foundation_width = float(config.get("width", self.wall_foundation_width))
            self.wall_foundation_depth = float(config.get("depth", self.wall_foundation_depth))
            self.wall_foundation_elevation = float(config.get("elevation", self.wall_foundation_elevation))
            self.wall_foundation_concrete_grade = str(config.get("concrete_grade", self.wall_foundation_concrete_grade))
        self.wall_foundation_modeled = True

    def calculate_wall_foundations(self) -> List[Dict[str, Any]]:
        """
        Calcula la geometría exacta de la cimentación corrida perimetral (strip footings)
        para que siga fiel y rigurosamente el mismo perímetro que siguen los muros
        perimetrales (calculate_perimeter_walls), tanto en naves rectangulares
        como trazadas con cualquier contorno poligonal (L, U, etc.).
        En Precast: NO existe cimentación corrida (retorna lista vacía).
        """
        is_precast = "precast" in getattr(self, 'wall_system', '').lower()
        if is_precast:
            return []

        walls = self.calculate_perimeter_walls() if hasattr(self, 'calculate_perimeter_walls') else []
        if not walls:
            return []

        fw = float(getattr(self, 'wall_foundation_width', 1.20))
        fdepth = float(getattr(self, 'wall_foundation_depth', 0.40))
        felev = float(getattr(self, 'wall_foundation_elevation', -1.20))
        concrete_grade = getattr(self, 'wall_foundation_concrete_grade', "f'c = 250 kg/cm²")

        n = len(walls)
        if n < 3:
            return []

        def line_intersection(p1, d1, p2, d2, corner_ref=None):
            det = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(det) < 1e-4:
                return ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5)
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            t = (dx * d2[1] - dy * d2[0]) / det
            pt = (p1[0] + t * d1[0], p1[1] + t * d1[1])
            if corner_ref is not None:
                dist = math.hypot(pt[0] - corner_ref[0], pt[1] - corner_ref[1])
                max_offset = fw * 2.0
                if dist > max_offset and dist > 1e-6:
                    ratio = max_offset / dist
                    pt = (corner_ref[0] + (pt[0] - corner_ref[0]) * ratio,
                          corner_ref[1] + (pt[1] - corner_ref[1]) * ratio)
            return pt

        edges = []
        for i, w in enumerate(walls):
            p1_int = w.get("p1_int", w["wall_polygon"][0])
            p2_int = w.get("p2_int", w["wall_polygon"][1])
            p2_ext = w.get("p2_ext", w["wall_polygon"][2])
            p1_ext = w.get("p1_ext", w["wall_polygon"][3])
            nx, ny = w.get("normal", (0.0, -1.0))

            c1 = ((p1_int[0] + p1_ext[0]) / 2.0, (p1_int[1] + p1_ext[1]) / 2.0)
            c2 = ((p2_int[0] + p2_ext[0]) / 2.0, (p2_int[1] + p2_ext[1]) / 2.0)

            dx = c2[0] - c1[0]
            dy = c2[1] - c1[1]
            L = math.hypot(dx, dy)
            u = (dx / L, dy / L) if L > 1e-6 else (1.0, 0.0)

            edges.append({
                "c1": c1,
                "c2": c2,
                "u": u,
                "n": (nx, ny),
                "len": L,
                "facade": w.get("facade", f"Muro_{i+1}"),
                "segment_index": w.get("segment_index", i)
            })

        half_fw = fw / 2.0
        ext_corners = []
        int_corners = []

        for i in range(n):
            e_prev = edges[(i - 1) % n]
            e_curr = edges[i]

            # El vértice real de encuentro entre e_prev y e_curr es e_prev["c2"] / e_curr["c1"]
            corner_ref = ((e_prev["c2"][0] + e_curr["c1"][0]) * 0.5, (e_prev["c2"][1] + e_curr["c1"][1]) * 0.5)

            p_prev_ext = (e_prev["c2"][0] + half_fw * e_prev["n"][0], e_prev["c2"][1] + half_fw * e_prev["n"][1])
            p_curr_ext = (e_curr["c1"][0] + half_fw * e_curr["n"][0], e_curr["c1"][1] + half_fw * e_curr["n"][1])
            ext_pt = line_intersection(p_prev_ext, e_prev["u"], p_curr_ext, e_curr["u"], corner_ref)
            ext_corners.append(ext_pt)

            p_prev_int = (e_prev["c2"][0] - half_fw * e_prev["n"][0], e_prev["c2"][1] - half_fw * e_prev["n"][1])
            p_curr_int = (e_curr["c1"][0] - half_fw * e_curr["n"][0], e_curr["c1"][1] - half_fw * e_curr["n"][1])
            int_pt = line_intersection(p_prev_int, e_prev["u"], p_curr_int, e_curr["u"], corner_ref)
            int_corners.append(int_pt)

        # Clamping de seguridad al bounding box general para evitar cualquier vértice disparado
        all_x = [p[0] for e in edges for p in (e["c1"], e["c2"])]
        all_y = [p[1] for e in edges for p in (e["c1"], e["c2"])]
        margin = fw * 2.5
        min_bx, max_bx = min(all_x) - margin, max(all_x) + margin
        min_by, max_by = min(all_y) - margin, max(all_y) + margin

        def clamp_pt(pt):
            return (min(max_bx, max(min_bx, pt[0])), min(max_by, max(min_by, pt[1])))

        ext_corners = [clamp_pt(pt) for pt in ext_corners]
        int_corners = [clamp_pt(pt) for pt in int_corners]

        found_segments = []
        for i in range(n):
            p_ext_start = ext_corners[i]
            p_ext_end = ext_corners[(i + 1) % n]
            p_int_end = int_corners[(i + 1) % n]
            p_int_start = int_corners[i]

            poly = [p_ext_start, p_ext_end, p_int_end, p_int_start]
            seg_len = math.hypot(p_ext_end[0] - p_ext_start[0], p_ext_end[1] - p_ext_start[1])

            found_segments.append({
                "segment_index": edges[i]["segment_index"],
                "facade": edges[i]["facade"],
                "polygon": poly,
                "centerline": [edges[i]["c1"], edges[i]["c2"]],
                "outer_edge": [p_ext_start, p_ext_end],
                "inner_edge": [p_int_start, p_int_end],
                "width": fw,
                "depth": fdepth,
                "elevation": felev,
                "concrete_grade": concrete_grade,
                "length": seg_len,
                "normal": edges[i]["n"]
            })

        return found_segments

    def clear_wall_foundation(self):
        """Elimina la cimentación de muros modelada o resetea el apoyo."""
        self.wall_foundation_modeled = False
        self.precast_walls_adjusted_to_footing = False

    def clear_all_foundations(self):
        """Limpia todas las cimentaciones emplazadas (columnas y muros)."""
        if hasattr(self, 'column_foundations') and self.column_foundations:
            self.column_foundations.clear()
        self.wall_foundation_modeled = False
        self.precast_walls_adjusted_to_footing = False

    def get_foundation_metrics(self) -> Dict[str, Any]:
        """Calcula métricas clave de las cimentaciones emplazadas: conteo por tipo y volumen de concreto."""
        foundations = getattr(self, 'column_foundations', {}) or {}
        count = len(foundations)
        vol = 0.0
        isolated_cnt = 0
        piles_cnt = 0
        strip_cnt = 0
        import math
        for cfg in foundations.values():
            t = cfg.get("type", "isolated")
            if t == "isolated":
                isolated_cnt += 1
                w = float(cfg.get("width_b", 2.5))
                l = float(cfg.get("length_l", 2.5))
                h = float(cfg.get("depth_h", 0.6))
                vol += w * l * h
                if cfg.get("has_pedestal", True):
                    pw = float(cfg.get("pedestal_width", 0.6))
                    pl = float(cfg.get("pedestal_length", 0.6))
                    ph = float(cfg.get("pedestal_height", 0.9))
                    vol += pw * pl * ph
            elif t == "piles":
                piles_cnt += 1
                cw = float(cfg.get("cap_width", 2.2))
                cl = float(cfg.get("cap_length", 2.2))
                ch = float(cfg.get("cap_depth", 0.8))
                vol += cw * cl * ch
                pd = float(cfg.get("pile_diameter", 0.6))
                plen = float(cfg.get("pile_depth", 12.0))
                pcnt = int(cfg.get("pile_count", 4))
                vol += pcnt * (math.pi * (pd / 2.0)**2 * plen)
            elif t == "strip":
                strip_cnt += 1
                sw = float(cfg.get("strip_width", 1.5))
                sh = float(cfg.get("strip_depth", 0.4))
                # Distancia entre crujías como estimación de longitud por columna
                bx = float(getattr(self, 'bay_spacing_x', 15.0))
                vol += sw * sh * bx

        # Aporte de cimentación corrida perimetral para muros (solo en Tilt-up u otros sistemas con zapata corrida)
        wall_vol = 0.0
        wall_length = 0.0
        is_precast = "precast" in getattr(self, 'wall_system', '').lower()
        if not is_precast and getattr(self, 'wall_foundation_modeled', False):
            wall_length = 2.0 * (float(self.width_x) + float(self.length_y))
            wall_vol = wall_length * float(getattr(self, 'wall_foundation_width', 1.20)) * float(getattr(self, 'wall_foundation_depth', 0.40))
            vol += wall_vol

        return {
            "total_count": count,
            "isolated_count": isolated_cnt,
            "piles_count": piles_cnt,
            "strip_count": strip_cnt,
            "wall_foundation_modeled": getattr(self, 'wall_foundation_modeled', False) if not is_precast else False,
            "precast_walls_adjusted": getattr(self, 'precast_walls_adjusted_to_footing', False) if is_precast else False,
            "wall_foundation_length_m": round(wall_length, 2),
            "wall_foundation_volume_m3": round(wall_vol, 2),
            "total_concrete_volume_m3": round(vol, 2)
        }

    def get_exterior_wall_contour(self) -> List[Tuple[float, float]]:
        """
        Calcula el polígono cerrado del paño exterior continuo de los muros perimetrales.
        Se utiliza para la sombra de contacto proyectada en el terreno en 3D.
        """
        walls = self.calculate_perimeter_walls()
        if not walls:
            w = float(getattr(self, 'width_x', 120.0))
            l = float(getattr(self, 'length_y', 60.0))
            return [(0.0, 0.0), (w, 0.0), (w, l), (0.0, l)]
        n = len(walls)
        ext_pts = []
        for i in range(n):
            w1 = walls[i]
            w2 = walls[(i + 1) % n]
            p1a, p1b = w1["p1_ext"], w1["p2_ext"]
            p2a, p2b = w2["p1_ext"], w2["p2_ext"]
            dx1, dy1 = p1b[0] - p1a[0], p1b[1] - p1a[1]
            A1, B1 = -dy1, dx1
            C1 = A1 * p1a[0] + B1 * p1a[1]
            dx2, dy2 = p2b[0] - p2a[0], p2b[1] - p2a[1]
            A2, B2 = -dy2, dx2
            C2 = A2 * p2a[0] + B2 * p2a[1]
            det = A1 * B2 - A2 * B1
            if abs(det) > 1e-6:
                ix = (C1 * B2 - C2 * B1) / det
                iy = (A1 * C2 - A2 * C1) / det
                ext_pts.append((round(ix, 4), round(iy, 4)))
            else:
                ext_pts.append((round(p1b[0], 4), round(p1b[1], 4)))
        return ext_pts

    def calculate_pluvial_system(self) -> Dict[str, Any]:
        """
        Calcula la red de canalones (gutters) y bajadas pluviales (BAP)
        para todos los muros y resaques perimetrales de la nave con orientación
        de vertido de aguas pluviales (fachadas NORTE y SUR).
        """
        walls = self.calculate_perimeter_walls()
        grids = self.calculate_grids()
        grids_x = [g.coordinate for g in grids.get("Grids_X", [])]

        gutter_w = 0.35
        gutter_d = getattr(self, 'gutter_depth', 0.35)
        bap_size = 0.20

        gutters = []
        downspouts = []

        for w in walls:
            facade = w["facade"]
            if facade not in ("NORTE", "SUR"):
                continue

            p1 = w["p1"]
            p2 = w["p2"]
            p1_ext = w["p1_ext"]
            p2_ext = w["p2_ext"]
            length = w["length"]
            nx, ny = w["normal"]
            ux, uy = w["dir"]

            # Rectángulo 2D exterior del canalón
            c1 = p1_ext
            c2 = p2_ext
            c3 = (p2_ext[0] + nx * gutter_w, p2_ext[1] + ny * gutter_w)
            c4 = (p1_ext[0] + nx * gutter_w, p1_ext[1] + ny * gutter_w)

            gutters.append({
                "wall_index": w["segment_index"],
                "facade": facade,
                "p1": p1,
                "p2": p2,
                "p1_ext": p1_ext,
                "p2_ext": p2_ext,
                "outer_poly": [c1, c2, c3, c4],
                "length": length,
                "normal": (nx, ny),
                "dir": (ux, uy),
                "width": gutter_w,
                "depth": gutter_d
            })

            # Posicionamiento de bajadas pluviales (BAP) en este segmento / resaque
            # Alineadas estrictamente a los ejes estructurales, incluyendo las esquinas
            min_x = min(p1_ext[0], p2_ext[0])
            max_x = max(p1_ext[0], p2_ext[0])

            bap_x_coords = []
            for gx in sorted(grids_x):
                # Incluir todos los ejes dentro del tramo y en sus extremos/esquinas con tolerancia
                if min_x - 0.80 <= gx <= max_x + 0.80:
                    bap_x_coords.append(gx)

            if not bap_x_coords:
                if length >= 6.0:
                    bap_x_coords = [min_x + 1.0, max_x - 1.0]
                else:
                    bap_x_coords = [(min_x + max_x) / 2.0]

            for bx in bap_x_coords:
                if abs(p2_ext[0] - p1_ext[0]) > 1e-4:
                    t = (bx - p1_ext[0]) / (p2_ext[0] - p1_ext[0])
                    by = p1_ext[1] + t * (p2_ext[1] - p1_ext[1])
                else:
                    by = (p1_ext[1] + p2_ext[1]) / 2.0

                downspouts.append({
                    "wall_index": w["segment_index"],
                    "facade": facade,
                    "x": bx,
                    "y": by,
                    "normal": (nx, ny),
                    "size": bap_size
                })

        return {
            "gutters": gutters,
            "downspouts": downspouts
        }

    # -------------------------------------------------------------
    # GESTION DE CUARTOS EXTERIORES (BIBLIOTECA & MODELO)
    # -------------------------------------------------------------
    def add_exterior_room(self, room_data: Dict[str, Any]) -> Dict[str, Any]:
        """Agrega un cuarto exterior al modelo"""
        import uuid
        room_dict = dict(room_data)
        if not room_dict.get("id"):
            room_dict["id"] = f"ext_room_{uuid.uuid4().hex[:8]}"
        self.exterior_rooms.append(room_dict)
        return room_dict

    def remove_exterior_room(self, room_id: str):
        """Elimina un cuarto exterior por su identificador"""
        self.exterior_rooms = [r for r in self.exterior_rooms if r.get("id") != room_id]

    def update_exterior_room(self, room_id: str, updates: Dict[str, Any]):
        """Actualiza parametros o posicion de un cuarto exterior"""
        for r in self.exterior_rooms:
            if r.get("id") == room_id:
                r.update(updates)
                break

    def clear_exterior_rooms(self):
        """Elimina todos los cuartos exteriores del modelo"""
        self.exterior_rooms = []

    def get_exterior_room(self, room_id: str) -> Optional[Dict[str, Any]]:
        """Busca un cuarto exterior por su ID"""
        for r in self.exterior_rooms:
            if r.get("id") == room_id:
                return r
        return None

    def update_exterior_room_colors(self, colors_by_type: Dict[str, str]):
        """Actualiza el color asignado a los cuartos existentes según su tipo"""
        for r in self.exterior_rooms:
            tid = r.get("type_id")
            if tid and tid in colors_by_type:
                r["color"] = colors_by_type[tid]



    def add_interior_room(self, room_data: Dict[str, Any]) -> Dict[str, Any]:
        """Agrega un cuarto interior al modelo"""
        import uuid
        room_dict = dict(room_data)
        if not room_dict.get("id"):
            room_dict["id"] = f"int_room_{uuid.uuid4().hex[:8]}"
        self.interior_rooms.append(room_dict)
        return room_dict

    def remove_interior_room(self, room_id: str):
        """Elimina un cuarto interior por su identificador"""
        self.interior_rooms = [r for r in self.interior_rooms if r.get("id") != room_id]

    def update_interior_room(self, room_id: str, updates: Dict[str, Any]):
        """Actualiza parametros o posicion de un cuarto interior"""
        for r in self.interior_rooms:
            if r.get("id") == room_id:
                r.update(updates)
                break

    def clear_interior_rooms(self):
        """Elimina todos los cuartos interiores del modelo"""
        self.interior_rooms = []

    def get_interior_room(self, room_id: str) -> Optional[Dict[str, Any]]:
        """Busca un cuarto interior por su ID"""
        for r in self.interior_rooms:
            if r.get("id") == room_id:
                return r
        return None

    def update_interior_room_colors(self, colors_by_type: Dict[str, str]):
        """Actualiza el color asignado a los cuartos interiores segun su tipo"""
        for r in self.interior_rooms:
            tid = r.get("type_id")
            if tid and tid in colors_by_type:
                r["color"] = colors_by_type[tid]

    # --- Herramientas de Dibujo y Anotaciones ---
    def add_drawing_annotation(self, annot_data: Dict[str, Any]) -> Dict[str, Any]:
        """Agrega una anotación de dibujo (región, línea, texto) al modelo."""
        import uuid
        annot = dict(annot_data)
        if not annot.get("id"):
            annot["id"] = f"annot_{uuid.uuid4().hex[:8]}"
        if "shared_to_sheet" not in annot:
            annot["shared_to_sheet"] = False
        self.drawing_annotations.append(annot)
        return annot

    def remove_drawing_annotation(self, annot_id: str):
        """Elimina una anotación de dibujo por su ID."""
        self.drawing_annotations = [a for a in self.drawing_annotations if a.get("id") != annot_id]

    def update_drawing_annotation(self, annot_id: str, updates: Dict[str, Any]):
        """Actualiza una anotación de dibujo."""
        for a in self.drawing_annotations:
            if a.get("id") == annot_id:
                a.update(updates)
                break

    def toggle_annotation_shared(self, annot_id: str) -> bool:
        """Alterna el estado shared_to_sheet de una anotación."""
        for a in self.drawing_annotations:
            if a.get("id") == annot_id:
                current = a.get("shared_to_sheet", False)
                a["shared_to_sheet"] = not current
                return a["shared_to_sheet"]
        return False

    def get_drawing_annotation(self, annot_id: str) -> Optional[Dict[str, Any]]:
        """Retorna la anotación con el ID indicado."""
        for a in self.drawing_annotations:
            if a.get("id") == annot_id:
                return a
        return None

    def clear_drawing_annotations(self):
        """Elimina todas las anotaciones de dibujo."""
        self.drawing_annotations = []

    def calculate_grids(self) -> Dict[str, List[GridDefinition]]:
        """Calcula las posiciones exactas de los ejes X (numéricos 1, 2, 3...) y Y (alfabéticos A, B, C...) o devuelve los ejes personalizados"""
        if self.custom_grids_x is not None and len(self.custom_grids_x) >= 2:
            grids_x = list(self.custom_grids_x)
            self.width_x = round(grids_x[-1].coordinate - grids_x[0].coordinate, 3)
            self.num_bays_x = len(grids_x) - 1
        else:
            self.width_x = round(self.num_bays_x * self.bay_spacing_x, 3)
            grids_x = []
            for i in range(self.num_bays_x + 1):
                coord = i * self.bay_spacing_x
                grids_x.append(GridDefinition(name=str(i + 1), coordinate=round(coord, 3), orientation="X"))

        if self.custom_grids_y is not None and len(self.custom_grids_y) >= 2:
            grids_y = list(self.custom_grids_y)
            self.length_y = round(grids_y[-1].coordinate - grids_y[0].coordinate, 3)
            self.num_bays_y = len(grids_y) - 1
        else:
            self.length_y = round(self.num_bays_y * self.bay_spacing_y, 3)
            grids_y = []
            letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            for j in range(self.num_bays_y + 1):
                name = letters[j] if j < len(letters) else f"A{letters[j % len(letters)]}"
                coord = j * self.bay_spacing_y
                grids_y.append(GridDefinition(name=name, coordinate=round(coord, 3), orientation="Y"))

        return {"Grids_X": grids_x, "Grids_Y": grids_y}

    def set_grid_coordinate(self, orientation: str, index: int, new_coord: float, shift_subsequent: bool = True):
        """Modifica individualmente la coordenada de un eje específico (X o Y) y opcionalmente desplaza los ejes posteriores."""
        is_x = orientation.upper() == "X"
        grids = self.calculate_grids()
        key = "Grids_X" if is_x else "Grids_Y"
        current_grids = [GridDefinition(name=g.name, coordinate=g.coordinate, orientation=g.orientation) for g in grids[key]]

        if not (0 <= index < len(current_grids)):
            return

        old_coord = current_grids[index].coordinate
        delta = round(new_coord - old_coord, 3)
        current_grids[index].coordinate = round(new_coord, 3)

        if shift_subsequent and abs(delta) > 1e-4:
            for j in range(index + 1, len(current_grids)):
                current_grids[j].coordinate = round(current_grids[j].coordinate + delta, 3)

        # Normalizar siempre para que el eje base (Eje 1 o Eje A) esté anclado en 0.0
        origin_offset = current_grids[0].coordinate
        if abs(origin_offset) > 1e-4:
            for g in current_grids:
                g.coordinate = round(g.coordinate - origin_offset, 3)

        if is_x:
            self.custom_grids_x = current_grids
            self.width_x = round(current_grids[-1].coordinate - current_grids[0].coordinate, 3)
        else:
            self.custom_grids_y = current_grids
            self.length_y = round(current_grids[-1].coordinate - current_grids[0].coordinate, 3)

    def set_bay_spacing(self, orientation: str, bay_index: int, new_spacing: float, shift_subsequent: bool = True):
        """Modifica el claro de una bahía específica (entre eje bay_index y bay_index + 1)."""
        is_x = orientation.upper() == "X"
        grids = self.calculate_grids()
        key = "Grids_X" if is_x else "Grids_Y"
        current_grids = [GridDefinition(name=g.name, coordinate=g.coordinate, orientation=g.orientation) for g in grids[key]]

        if not (0 <= bay_index < len(current_grids) - 1):
            return

        prev_coord = current_grids[bay_index].coordinate
        new_target_coord = round(prev_coord + new_spacing, 3)
        self.set_grid_coordinate(orientation, bay_index + 1, new_target_coord, shift_subsequent=shift_subsequent)

    def reset_grids(self, orientation: Optional[str] = None):
        """Restablece los ejes a la modulación uniforme."""
        if orientation is None or orientation.upper() == "X":
            self.custom_grids_x = None
            self.width_x = round(self.num_bays_x * self.bay_spacing_x, 3)
        if orientation is None or orientation.upper() == "Y":
            self.custom_grids_y = None
            self.length_y = round(self.num_bays_y * self.bay_spacing_y, 3)

    def calculate_levels(self) -> List[LevelDefinition]:
        """Calcula los niveles clave para Revit o devuelve los personalizados si han sido editados"""
        if self.custom_levels is not None and len(self.custom_levels) > 0:
            return list(self.custom_levels)

        # Nivel de Altura Libre anclado rigurosamente al nivel inferior de la estructura de cubierta
        z_altura_libre = float(self.clear_height)

        # Peralte estructural de la cubierta
        sys_name = getattr(self, 'roof_structural_system', "Armaduras + Joist")
        if "Armadura" in sys_name:
            struct_depth = float(getattr(self, 'main_beam_depth', 1.20))
        else:
            struct_depth = float(getattr(self, 'secondary_beam_depth', 0.50))

        eaves_height = z_altura_libre + struct_depth  # Nivel superior de la estructura en alero
        transverse_span = min(self.width_x, self.length_y)
        half_span = transverse_span / 2.0  # Siempre a Dos Aguas
        slope_rise = half_span * (self.slope_percent / 100.0)
        ridge_height = eaves_height + slope_rise # Cumbrera / Nivel Superior Cubierta
        top_parapet = max(eaves_height, ridge_height) + self.parapet_height

        levels = [
            LevelDefinition(name="NIVEL ANDEN", elevation=self.base_level_offset),
            LevelDefinition(name="NPT+0.00 - FLOOR PLAN", elevation=self.floor_elevation),
            LevelDefinition(name="ALTURA LIBRE", elevation=round(z_altura_libre, 3)),
            LevelDefinition(name="NSC - ROOF PLAN", elevation=round(ridge_height, 3)),
            LevelDefinition(name="NSM - NIVEL SUPERIOR MURO", elevation=round(top_parapet, 3)),
        ]

        return levels

    def get_level_elevation(self, level_name: str, default: float = 0.0) -> float:
        """Devuelve la elevación en metros de un nivel dado su nombre (o aproximación)"""
        if not level_name:
            return default
        clean = level_name.strip().upper()
        levels = self.calculate_levels()
        for lvl in levels:
            if lvl.name.strip().upper() == clean:
                return lvl.elevation
        for lvl in levels:
            if clean in lvl.name.strip().upper() or lvl.name.strip().upper() in clean:
                return lvl.elevation
        return default

    def set_custom_level(self, index: int, name: str, elevation: float, splits_wall: Optional[bool] = None):
        """Actualiza un nivel específico y asegura que custom_levels esté inicializado"""
        if self.custom_levels is None:
            self.custom_levels = [LevelDefinition(l.name, l.elevation, getattr(l, 'splits_wall', False)) for l in self.calculate_levels()]
        if 0 <= index < len(self.custom_levels):
            self.custom_levels[index].name = name.strip()
            self.custom_levels[index].elevation = round(float(elevation), 3)
            if splits_wall is not None:
                self.custom_levels[index].splits_wall = bool(splits_wall)

    def add_custom_level(self, name: str = "NUEVO NIVEL", elevation: float = 0.0, splits_wall: bool = True) -> LevelDefinition:
        """Agrega un nuevo nivel personalizado (por defecto corta muro si es intermedio)"""
        if self.custom_levels is None:
            self.custom_levels = [LevelDefinition(l.name, l.elevation, getattr(l, 'splits_wall', False)) for l in self.calculate_levels()]
        new_lvl = LevelDefinition(name=name.strip(), elevation=round(float(elevation), 3), splits_wall=splits_wall)
        self.custom_levels.append(new_lvl)
        self.custom_levels.sort(key=lambda l: l.elevation)
        return new_lvl

    def remove_custom_level(self, index: int):
        """Elimina un nivel personalizado"""
        if self.custom_levels is None:
            self.custom_levels = [LevelDefinition(l.name, l.elevation, getattr(l, 'splits_wall', False)) for l in self.calculate_levels()]
        if 0 <= index < len(self.custom_levels):
            self.custom_levels.pop(index)

    def reset_levels_to_auto(self):
        """Restablece los niveles al cálculo paramétrico automático"""
        self.custom_levels = None

    def load_levels_from_catalog(self, catalog_levels: List[Dict[str, Any]]):
        """Carga los niveles extraídos de Revit/Template desde el catálogo"""
        if not catalog_levels:
            return
        lvls = []
        for item in catalog_levels:
            n = item.get("Name", "NIVEL")
            e = float(item.get("Elevation", 0.0))
            is_inter = "INTERMEDIO" in n.upper() or "INT" in n.upper()
            splits = bool(item.get("SplitsWall", is_inter))
            lvls.append(LevelDefinition(name=n, elevation=e, splits_wall=splits))
        lvls.sort(key=lambda l: l.elevation)
        self.custom_levels = lvls


    def get_fm_raw_distance(self) -> float:
        """Calcula el valor directo de Altura / 6 para criterio FM"""
        z_altura_libre = float(getattr(self, 'clear_height', 10.0))
        sys_name = getattr(self, 'roof_structural_system', "Armaduras + Joist")
        if "Armadura" in sys_name:
            struct_depth = float(getattr(self, 'main_beam_depth', 1.20))
        else:
            struct_depth = float(getattr(self, 'secondary_beam_depth', 0.50))
        h_eaves = z_altura_libre + struct_depth
        return round(h_eaves / 6.0, 2)

    def get_effective_roof_sheet_width(self) -> float:
        """
        Retorna el ancho efectivo de la lámina de cubierta en metros según el tipo seleccionado y la configuración.
        """
        try:
            from src.models.config_manager import get_effective_sheet_width_m
            return get_effective_sheet_width_m(getattr(self, 'selected_roof_type', 'Basic Roof: HMO_KR-18'))
        except Exception:
            return 0.4572

    def get_skylight_restriction_distance(self) -> float:
        """
        Calcula la distancia de restricción perimetral y hacia la cumbrera donde NO se pueden colocar skylights:
        - Opcion FM: Altura / 6. Si el cálculo es menor a 3.0 m, rige 3.00 m mínimo. Si es mayor, se aplica el valor calculado.
        - Opcion NOM: 3.0 m fija siempre
        """
        norm = getattr(self, 'skylight_norm', 'FM')
        if norm == 'NOM':
            return 3.00
        raw_fm = self.get_fm_raw_distance()
        return max(3.00, raw_fm)

    def get_max_skylight_length(self) -> float:
        """
        Calcula el largo maximo permitido para los skylights en cada vertiente/faldon:
        L_max = (span_faldon) - (2 * d_restr).
        Toma en cuenta la geometria del poligono trazado si existe (para respetar faldones menores).
        """
        d_restr = self.get_skylight_restriction_distance()
        half_span_y = float(getattr(self, 'length_y', 60.0)) / 2.0
        y_ridge = half_span_y

        raw_pts = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
        if len(raw_pts) >= 3:
            grids = self.calculate_grids()
            gx_list = grids.get("Grids_X", [])
            if len(gx_list) >= 2:
                gx_coords = [g.coordinate for g in gx_list]
                poly = [tuple(p) for p in raw_pts]
                n = len(poly)

                def get_extents(x_val):
                    y_inters = []
                    for k in range(n):
                        p1x, p1y = poly[k]
                        p2x, p2y = poly[(k + 1) % n]
                        if min(p1x, p2x) <= x_val <= max(p1x, p2x):
                            if not math.isclose(p1x, p2x, abs_tol=1e-5):
                                y_int = p1y + (x_val - p1x) * (p2y - p1y) / (p2x - p1x)
                                y_inters.append(y_int)
                    if len(y_inters) >= 2:
                        return min(y_inters), max(y_inters)
                    return 0.0, float(self.length_y)

                min_span = half_span_y
                for j in range(len(gx_coords) - 1):
                    cx = (gx_coords[j] + gx_coords[j + 1]) / 2.0
                    y_min_b, y_max_b = get_extents(cx)
                    if y_min_b < y_ridge < y_max_b:
                        span_s = y_ridge - y_min_b
                        span_n = y_max_b - y_ridge
                        min_span = min(min_span, span_s, span_n)
                    else:
                        span_total = y_max_b - y_min_b
                        min_span = min(min_span, span_total)

                max_l = min_span - (2.0 * d_restr)
                return max(1.0, round(max_l, 2))

        max_l = half_span_y - (2.0 * d_restr)
        return max(1.0, round(max_l, 2))

    def calculate_skylights(self) -> List[Dict]:
        """
        Calcula y posiciona los skylights (domos translúcidos) sobre la cubierta.
        - En el sentido vertical (Y), los domos están divididos ÚNICAMENTE por la cumbrera (faldón Sur y faldón Norte).
        - En la opción de 2 domos por bahía, van uno al lado del otro lateralmente en X (en paralelo).
        - Las opciones de modo de cálculo (% de cubierta o cantidad total) son totalmente independientes del patrón de acomodo.
        """
        if not getattr(self, 'is_modeled', True):
            return []

        w = float(self.width_x)
        l = float(self.length_y)
        area_total = w * l
        sky_type = getattr(self, 'skylight_type', 'domo')
        if sky_type == "lamina":
            sw = self.get_effective_roof_sheet_width()
        else:
            sw = max(0.10, float(getattr(self, 'skylight_width', 1.20)))
        max_allowed_sl = self.get_max_skylight_length()
        sl = min(max(0.5, float(getattr(self, 'skylight_length', 3.05))), max_allowed_sl)
        area_sky = sw * sl

        pattern = getattr(self, 'skylight_pattern', 'all_single')
        mode = getattr(self, 'skylight_mode', 'percent')
        roof_shape = getattr(self, 'roof_type_shape', 'Dos Aguas')

        # Compatibilidad de claves
        pat_aliases = {
            "all_1": "all_single",
            "all_2": "all_double",
            "all_ejes_single": "all_single",
            "all_ejes_double": "all_double",
            "single_centered": "all_single",
            "double_lateral": "all_double",
            "single_per_slope": "all_single",
            "double_per_slope": "all_double",
            "alternate_x": "alternate_single",
            "checkerboard": "alternate_single",
            "custom": "all_single",
        }
        pattern = pat_aliases.get(pattern, pattern)

        # 1. Determinar los ejes verticales (Grids_X)
        grids = self.calculate_grids()
        gx_list = grids.get("Grids_X", [])
        if len(gx_list) < 2:
            return []

        gx_coords = [g.coordinate for g in gx_list]
        nx_bays = len(gx_coords) - 1
        if nx_bays <= 0:
            return []

        raw_pts = list(self.traced_perimeter_points) if getattr(self, 'traced_perimeter_points', None) else []
        has_custom_poly = len(raw_pts) >= 3

        def get_bay_y_extents(x_val):
            if not has_custom_poly:
                return 0.0, l
            poly = [tuple(p) for p in raw_pts]
            n = len(poly)
            y_inters = []
            for k in range(n):
                p1x, p1y = poly[k]
                p2x, p2y = poly[(k + 1) % n]
                if min(p1x, p2x) <= x_val <= max(p1x, p2x):
                    if not math.isclose(p1x, p2x, abs_tol=1e-5):
                        y_int = p1y + (x_val - p1x) * (p2y - p1y) / (p2x - p1x)
                        y_inters.append(y_int)
            if len(y_inters) >= 2:
                return min(y_inters), max(y_inters)
            return 0.0, l

        d_restr = self.get_skylight_restriction_distance()

        def is_box_inside(cx_box, cy_box, box_sl=None):
            cur_sl = sl if box_sl is None else box_sl
            # Debe respetar estrictamente la restricción en todo el perímetro y cumbrera
            if not has_custom_poly:
                # Perímetro completo (X e Y) respetando la distancia de restricción (con tolerancia numérica)
                if not (d_restr + sw / 2.0 - 1e-4 <= cx_box <= w - d_restr - sw / 2.0 + 1e-4):
                    return False
                if not (d_restr + cur_sl / 2.0 - 1e-4 <= cy_box <= l - d_restr - cur_sl / 2.0 + 1e-4):
                    return False
                # Restricción hacia la cumbrera
                if abs(cy_box - y_ridge) < (d_restr + cur_sl / 2.0 - 1e-4):
                    return False
                return True

            # Para polígono personalizado, comprobar que los vértices del domo estén dentro del polígono interior contraído d_restr
            poly = [tuple(p) for p in raw_pts]
            # Restricción con cumbrera
            if abs(cy_box - y_ridge) < (d_restr + cur_sl / 2.0 - 1e-4):
                return False

            for dx in (-sw / 2.0, sw / 2.0):
                for dy in (-cur_sl / 2.0, cur_sl / 2.0):
                    px, py = cx_box + dx, cy_box + dy
                    # Comprobar distancia a cada arista perimetral >= d_restr
                    n = len(poly)
                    for k in range(n):
                        p1x, p1y = poly[k]
                        p2x, p2y = poly[(k + 1) % n]
                        # Distancia punto a segmento
                        seg_dx = p2x - p1x
                        seg_dy = p2y - p1y
                        seg_len2 = seg_dx * seg_dx + seg_dy * seg_dy
                        if seg_len2 > 1e-6:
                            t = max(0.0, min(1.0, ((px - p1x) * seg_dx + (py - p1y) * seg_dy) / seg_len2))
                            proj_x = p1x + t * seg_dx
                            proj_y = p1y + t * seg_dy
                            if math.hypot(px - proj_x, py - proj_y) < d_restr - 1e-4:
                                return False

                    # Comprobar si está dentro del polígono
                    inside = False
                    p1x, p1y = poly[0]
                    for k in range(n + 1):
                        p2x, p2y = poly[k % n]
                        if py > min(p1y, p2y):
                            if py <= max(p1y, p2y):
                                if px <= max(p1x, p2x):
                                    if p1y != p2y:
                                        xinters = (py - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                                    if p1x == p2x or px <= xinters:
                                        inside = not inside
                        p1x, p1y = p2x, p2y
                    if not inside:
                        return False
            return True

        # Posición de la cumbrera (eje longitudinal central)
        y_ridge = l / 2.0

        # 2. Información de cada crujía vertical y sus vertientes divididas por la cumbrera
        valid_bays = []
        for i in range(nx_bays):
            x0 = gx_coords[i]
            x1 = gx_coords[i + 1]
            w_bay = x1 - x0
            cx_bay = (x0 + x1) / 2.0
            y_min_b, y_max_b = get_bay_y_extents(cx_bay)
            h_bay = y_max_b - y_min_b

            if h_bay > (2.0 * d_restr + 0.5):
                # En vertical, posición según 'skylight_placement': "ridge" / "facade" (alineado hacia cumbrera) o "centered" (centrado al espacio)
                placement = getattr(self, 'skylight_placement', 'ridge')
                y_positions = []
                if roof_shape != "Una Agua":
                    if y_min_b < y_ridge < y_max_b:
                        avail_s = (y_ridge - y_min_b) - (2.0 * d_restr)
                        avail_n = (y_max_b - y_ridge) - (2.0 * d_restr)
                        eff_sl_s = min(sl, max(0.5, avail_s))
                        eff_sl_n = min(sl, max(0.5, avail_n))

                        if placement == "centered":
                            cy_south = (y_min_b + d_restr + y_ridge - d_restr) / 2.0
                            cy_north = (y_ridge + d_restr + y_max_b - d_restr) / 2.0
                        else:
                            # Faldón Sur: alineado hacia la cumbrera (y_ridge - d_restr)
                            cy_south = (y_ridge - d_restr) - (eff_sl_s / 2.0)
                            # Faldón Norte: alineado hacia la cumbrera (y_ridge + d_restr)
                            cy_north = (y_ridge + d_restr) + (eff_sl_n / 2.0)

                        if avail_s >= 0.5:
                            y_positions.append((cy_south, eff_sl_s))
                        if avail_n >= 0.5:
                            y_positions.append((cy_north, eff_sl_n))
                    else:
                        if y_min_b >= y_ridge:
                            # Vertiente Norte: cumbrera en y_min_b
                            avail_n = (y_max_b - y_min_b) - (2.0 * d_restr)
                            eff_sl = min(sl, max(0.5, avail_n))
                            if placement == "centered":
                                cy = (y_min_b + y_max_b) / 2.0
                            else:
                                # Hacia la cumbrera
                                cy = y_min_b + d_restr + (eff_sl / 2.0)
                            if avail_n >= 0.5:
                                y_positions.append((cy, eff_sl))
                        else:
                            # Vertiente Sur: cumbrera en y_max_b
                            avail_s = (y_max_b - y_min_b) - (2.0 * d_restr)
                            eff_sl = min(sl, max(0.5, avail_s))
                            if placement == "centered":
                                cy = (y_min_b + y_max_b) / 2.0
                            else:
                                # Hacia la cumbrera
                                cy = y_max_b - d_restr - (eff_sl / 2.0)
                            if avail_s >= 0.5:
                                y_positions.append((cy, eff_sl))
                else:
                    # Una Agua: hacia la cumbrera / corona superior
                    avail = h_bay - (2.0 * d_restr)
                    eff_sl = min(sl, max(0.5, avail))
                    if placement == "centered":
                        cy = (y_min_b + y_max_b) / 2.0
                    else:
                        cy = y_max_b - d_restr - (eff_sl / 2.0)
                    if avail >= 0.5:
                        y_positions.append((cy, eff_sl))

                valid_bays.append({
                    "i": i,
                    "x0": x0,
                    "x1": x1,
                    "w": w_bay,
                    "cx": cx_bay,
                    "y_positions": y_positions,
                    "y_min": y_min_b,
                    "y_max": y_max_b,
                    "h": h_bay
                })

        num_valid = len(valid_bays)
        if num_valid == 0:
            return []

        # 3. Determinar cantidad meta de domos según modo de cálculo
        if mode == "percent":
            pct = max(0.0, float(getattr(self, 'skylight_percent', 5.0)))
            target_area = area_total * (pct / 100.0)
            n_target = max(1, int(round(target_area / max(0.1, area_sky))))
        else:
            n_target = max(1, int(getattr(self, 'skylight_count', 10)))

        # 4. Generar candidatos según el modo y patrón de acomodo
        candidates = []

        if mode == "count":
            # MODO POR CANTIDAD: Ubica exactamente la cantidad deseada (n_target) de domos,
            # distribuidos uniformemente a lo largo de las crujías y vertientes de la nave.
            n_slopes = max(1, len(valid_bays[0]["y_positions"]))
            single_cap = len(valid_bays) * n_slopes
            is_double = (pattern in ("all_double", "alternate_double")) or (n_target > single_cap)

            if n_slopes >= 2:
                n_per_slope = [n_target // 2, n_target // 2]
                if n_target % 2 != 0:
                    n_per_slope[0] += 1
            else:
                n_per_slope = [n_target]

            for s_idx in range(n_slopes):
                slope_slots = []
                for b in valid_bays:
                    if s_idx < len(b["y_positions"]):
                        y_pos, eff_l = b["y_positions"][s_idx]
                        if is_double:
                            cx_a = b["x0"] + b["w"] / 3.0
                            cx_b = b["x0"] + (2.0 * b["w"]) / 3.0
                            if is_box_inside(cx_a, y_pos, eff_l):
                                slope_slots.append((cx_a, y_pos, eff_l, b["i"]))
                            if is_box_inside(cx_b, y_pos, eff_l):
                                slope_slots.append((cx_b, y_pos, eff_l, b["i"]))
                        else:
                            cx = b["cx"]
                            if is_box_inside(cx, y_pos, eff_l):
                                slope_slots.append((cx, y_pos, eff_l, b["i"]))

                k = min(n_per_slope[s_idx], len(slope_slots))
                if k <= 0:
                    continue
                if k >= len(slope_slots):
                    chosen = slope_slots
                elif k == 1:
                    chosen = [slope_slots[len(slope_slots) // 2]]
                else:
                    step = len(slope_slots) / float(k)
                    chosen_indices = []
                    for j in range(k):
                        idx = int(math.floor((j + 0.5) * step))
                        idx = max(0, min(len(slope_slots) - 1, idx))
                        if idx in chosen_indices:
                            for alt_idx in range(len(slope_slots)):
                                if alt_idx not in chosen_indices:
                                    idx = alt_idx
                                    break
                        chosen_indices.append(idx)
                    chosen_indices.sort()
                    chosen = [slope_slots[idx] for idx in chosen_indices]

                candidates.extend(chosen)
        else:
            # MODO POR PORCENTAJE: Sigue el patrón seleccionado por bahías
            def add_bay_skylights(b, lateral=False):
                if lateral:
                    cx_a = b["x0"] + b["w"] / 3.0
                    cx_b = b["x0"] + (2.0 * b["w"]) / 3.0
                    x_pts = [cx_a, cx_b]
                else:
                    x_pts = [b["cx"]]

                for y_pos, eff_l in b["y_positions"]:
                    for x_pos in x_pts:
                        candidates.append((x_pos, y_pos, eff_l, b["i"]))

            if pattern == "all_single":
                for b in valid_bays:
                    add_bay_skylights(b, lateral=False)
            elif pattern == "all_double":
                for b in valid_bays:
                    add_bay_skylights(b, lateral=True)
            elif pattern == "alternate_double":
                alt_bays = [b for b in valid_bays if (b["i"] % 2 == 0)]
                if not alt_bays:
                    alt_bays = valid_bays
                for b in alt_bays:
                    add_bay_skylights(b, lateral=True)
            else:  # "alternate_single" (default)
                alt_bays = [b for b in valid_bays if (b["i"] % 2 == 0)]
                if not alt_bays:
                    alt_bays = valid_bays
                for b in alt_bays:
                    add_bay_skylights(b, lateral=False)

        # 5. Filtrar que estén completamente dentro de la huella
        skylights = []
        for cx_c, cy_c, eff_l, bay_idx in candidates:
            if is_box_inside(cx_c, cy_c, eff_l):
                skylights.append({
                    "id": f"SKY-{len(skylights)+1:02d}",
                    "x": round(cx_c, 3),
                    "y": round(cy_c, 3),
                    "width": sw,
                    "length": round(eff_l, 3),
                    "bay_x": bay_idx,
                    "area": round(sw * eff_l, 3)
                })

        return skylights

    def get_catwalk_separation_distance(self) -> float:
        """Retorna la separación normativa del paso de gato respecto al paño exterior de cubierta / canalón (1.20m por defecto)."""
        try:
            from src.models.config_manager import get_catwalk_restriction_m
            cfg_sep = get_catwalk_restriction_m()
        except Exception:
            cfg_sep = 1.20
        val = getattr(self, "catwalk_separation", None)
        if val is None or val <= 0:
            return float(cfg_sep)
        return float(val)

    def get_catwalk_central_area_threshold(self) -> float:
        """Retorna el área máxima (m²) antes de requerir una línea central vertical de paso de gato (25,000 m² por defecto)."""
        try:
            from src.models.config_manager import get_catwalk_central_area_threshold_m2
            cfg_area = get_catwalk_central_area_threshold_m2()
        except Exception:
            cfg_area = 25000.0
        val = getattr(self, "catwalk_central_area_threshold", None)
        if val is None or val <= 0:
            return float(cfg_area)
        return float(val)

    def calculate_catwalks(self) -> List[Dict[str, Any]]:
        """
        Calcula la geometría en planta del paso de gato (catwalk) continuo sobre todo el
        perímetro de la cubierta (Norte, Sur, Este/Oriente, Oeste/Poniente y cualquier resaque
        o cambio de dirección), con una separación hacia el interior de `catwalk_separation`
        (1.20m por defecto, dentro del área restringida perimetral) y ancho `catwalk_width` (0.60m).
        """
        cw_w = max(0.20, float(getattr(self, "catwalk_width", 0.60) or 0.60))
        sep = max(0.10, self.get_catwalk_separation_distance())
        w_m = float(getattr(self, "width_x", 120.0))
        l_m = float(getattr(self, "length_y", 60.0))

        raw_pts = list(self.traced_perimeter_points) if getattr(self, "traced_perimeter_points", None) else []
        if len(raw_pts) >= 3:
            poly_m = [(float(p[0]), float(p[1])) for p in raw_pts]
            if (
                len(poly_m) >= 4
                and math.isclose(poly_m[0][0], poly_m[-1][0], abs_tol=1e-3)
                and math.isclose(poly_m[0][1], poly_m[-1][1], abs_tol=1e-3)
            ):
                poly_m.pop()
        else:
            poly_m = [(0.0, 0.0), (w_m, 0.0), (w_m, l_m), (0.0, l_m)]

        n_poly = len(poly_m)
        if n_poly < 3:
            return []

        signed_area = 0.5 * sum(
            poly_m[k][0] * poly_m[(k + 1) % n_poly][1] - poly_m[(k + 1) % n_poly][0] * poly_m[k][1]
            for k in range(n_poly)
        )
        ccw = signed_area > 0

        edges_meta = []
        for k in range(n_poly):
            p1 = poly_m[k]
            p2 = poly_m[(k + 1) % n_poly]
            edx = p2[0] - p1[0]
            edy = p2[1] - p1[1]
            eL = math.hypot(edx, edy)
            if eL <= 1e-6:
                continue
            ux, uy = edx / eL, edy / eL
            in_nx = (-edy / eL) if ccw else (edy / eL)
            in_ny = (edx / eL) if ccw else (-edx / eL)

            if abs(ux) >= abs(uy):
                facade = "NORTE" if ((p1[1] + p2[1]) * 0.5) < (l_m * 0.5) else "SUR"
            else:
                facade = "PONIENTE" if ((p1[0] + p2[0]) * 0.5) < (w_m * 0.5) else "ORIENTE"

            edges_meta.append({
                "p1": p1,
                "p2": p2,
                "u": (ux, uy),
                "in_n": (in_nx, in_ny),
                "len": eL,
                "facade": facade,
            })

        m_edges = len(edges_meta)
        if m_edges < 3:
            return []

        def _intersect_shifted(d_offset: float) -> List[Tuple[float, float]]:
            shifted = []
            for em in edges_meta:
                p1, p2 = em["p1"], em["p2"]
                inx, iny = em["in_n"]
                s1 = (p1[0] + inx * d_offset, p1[1] + iny * d_offset)
                s2 = (p2[0] + inx * d_offset, p2[1] + iny * d_offset)
                shifted.append((s1, s2))

            pts_out: List[Tuple[float, float]] = []
            for k in range(m_edges):
                (x1, y1), (x2, y2) = shifted[(k - 1) % m_edges]
                (x3, y3), (x4, y4) = shifted[k]
                denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
                if abs(denom) > 1e-6:
                    ix = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
                    iy = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
                    pts_out.append((round(ix, 4), round(iy, 4)))
                else:
                    pts_out.append((round(x3, 4), round(y3, 4)))
            return pts_out

        outer_pts = _intersect_shifted(sep)
        inner_pts = _intersect_shifted(sep + cw_w)

        catwalks: List[Dict[str, Any]] = []
        for k in range(m_edges):
            em = edges_meta[k]
            o1 = outer_pts[k]
            o2 = outer_pts[(k + 1) % m_edges]
            i2 = inner_pts[(k + 1) % m_edges]
            i1 = inner_pts[k]

            poly = [o1, o2, i2, i1]
            xs = [pt[0] for pt in poly]
            ys = [pt[1] for pt in poly]
            seg_len = 0.5 * (math.hypot(o2[0] - o1[0], o2[1] - o1[1]) + math.hypot(i2[0] - i1[0], i2[1] - i1[1]))

            catwalks.append({
                "id": f"CW-{k+1:02d}",
                "facade": em["facade"],
                "x": round(sum(xs) / 4.0, 4),
                "y": round(sum(ys) / 4.0, 4),
                "min_x": round(min(xs), 4),
                "max_x": round(max(xs), 4),
                "y_min": round(min(ys), 4),
                "y_max": round(max(ys), 4),
                "outer_edge": [o1, o2],
                "inner_edge": [i1, i2],
                "dir": em["u"],
                "in_normal": em["in_n"],
                "width": round(cw_w, 4),
                "length": round(seg_len, 4),
                "separation": round(sep, 4),
                "area": round(cw_w * seg_len, 3),
                "polygon": poly,
            })

        # Norma: Si el área de la nave supera el límite (25,000 m² por defecto),
        # se agrega una línea más de paso de gato vertical casi al centro de la nave (sin chocar con ningún skylight).
        poly_min_x = min(p[0] for p in poly_m)
        poly_max_x = max(p[0] for p in poly_m)
        poly_min_y = min(p[1] for p in poly_m)
        poly_max_y = max(p[1] for p in poly_m)
        bbox_w = poly_max_x - poly_min_x
        bbox_l = poly_max_y - poly_min_y
        nave_area = max(abs(signed_area), w_m * l_m, bbox_w * bbox_l)
        area_threshold = self.get_catwalk_central_area_threshold()
        if nave_area > area_threshold:
            skylights = self.calculate_skylights() if (getattr(self, "skylights_modeled", True) and hasattr(self, "calculate_skylights")) else []
            x_center_target = 0.5 * (poly_min_x + poly_max_x)
            min_allowed_x = poly_min_x + sep + cw_w + 1.0
            max_allowed_x = poly_max_x - sep - cw_w - 1.0

            # Construir lista de candidatos cerca del centro (centro exacto, ejes estructurales X, puntos medios entre skylights y desplazamientos finos)
            cand_xs = [x_center_target]
            try:
                grids_x = self.calculate_grids().get("Grids_X", [])
                for g in grids_x:
                    cand_xs.append(float(g.coordinate))
                for idx_g in range(len(grids_x) - 1):
                    cand_xs.append(0.5 * (float(grids_x[idx_g].coordinate) + float(grids_x[idx_g + 1].coordinate)))
            except Exception:
                pass

            sky_xs = sorted(set(round(float(s["x"]), 3) for s in skylights))
            for idx_s in range(len(sky_xs) - 1):
                cand_xs.append(0.5 * (sky_xs[idx_s] + sky_xs[idx_s + 1]))

            step_dx = 0.25
            for k_step in range(1, int(max(10, (w_m * 0.4) / step_dx)) + 1):
                cand_xs.append(x_center_target + k_step * step_dx)
                cand_xs.append(x_center_target - k_step * step_dx)

            # Ordenar candidatos casi al centro de la nave (preferir ligeramente a la izquierda de 0.5*W para no tocar la línea de corte 2/A300 que va a la derecha)
            unique_cands = []
            seen_cands = set()
            for cx in sorted(
                cand_xs,
                key=lambda val: (
                    0 if (val <= x_center_target - 1.25) else (1 if abs(val - x_center_target) >= 1.5 else 2),
                    abs(val - (x_center_target - 1.50))
                )
            ):
                if min_allowed_x <= cx <= max_allowed_x:
                    rk = round(cx, 3)
                    if rk not in seen_cands:
                        seen_cands.add(rk)
                        unique_cands.append(cx)

            clearance_sky = 0.20  # Holgura libre respecto al borde de cualquier skylight
            chosen_x = x_center_target
            for cx in unique_cands:
                cw_x0 = cx - cw_w * 0.5 - clearance_sky
                cw_x1 = cx + cw_w * 0.5 + clearance_sky
                collision = False
                for s in skylights:
                    sx = float(s["x"])
                    sw_half = float(s.get("width", self.skylight_width)) * 0.5
                    if not (cw_x1 < (sx - sw_half) or cw_x0 > (sx + sw_half)):
                        collision = True
                        break
                if not collision:
                    chosen_x = cx
                    break

            # Encontrar intersección Norte y Sur del polígono de cubierta en x = chosen_x
            y_hits: List[float] = []
            for k_e in range(n_poly):
                pa = poly_m[k_e]
                pb = poly_m[(k_e + 1) % n_poly]
                if (pa[0] <= chosen_x <= pb[0]) or (pb[0] <= chosen_x <= pa[0]):
                    dx_e = pb[0] - pa[0]
                    if abs(dx_e) > 1e-6:
                        t_e = (chosen_x - pa[0]) / dx_e
                        if -1e-4 <= t_e <= 1.0 + 1e-4:
                            y_hits.append(pa[1] + t_e * (pb[1] - pa[1]))

            y_top_roof = min(y_hits) if len(y_hits) >= 2 else 0.0
            y_bot_roof = max(y_hits) if len(y_hits) >= 2 else l_m

            # Conectar desde el borde interior del paso de gato Norte hasta el borde interior del paso de gato Sur
            y_cw_start = round(y_top_roof + sep + cw_w, 4)
            y_cw_end = round(y_bot_roof - sep - cw_w, 4)
            if y_cw_end > y_cw_start + 0.5:
                x_l = round(chosen_x - cw_w * 0.5, 4)
                x_r = round(chosen_x + cw_w * 0.5, 4)
                o1_c = (x_l, y_cw_start)
                o2_c = (x_l, y_cw_end)
                i1_c = (x_r, y_cw_start)
                i2_c = (x_r, y_cw_end)
                poly_c = [o1_c, o2_c, i2_c, i1_c]
                seg_len_c = round(y_cw_end - y_cw_start, 4)
                catwalks.append({
                    "id": f"CW-{len(catwalks)+1:02d}",
                    "facade": "CENTRAL",
                    "is_central": True,
                    "x": round(chosen_x, 4),
                    "y": round(0.5 * (y_cw_start + y_cw_end), 4),
                    "min_x": x_l,
                    "max_x": x_r,
                    "y_min": y_cw_start,
                    "y_max": y_cw_end,
                    "outer_edge": [o1_c, o2_c],
                    "inner_edge": [i1_c, i2_c],
                    "dir": (0.0, 1.0),
                    "in_normal": (1.0, 0.0),
                    "width": round(cw_w, 4),
                    "length": seg_len_c,
                    "separation": round(sep, 4),
                    "area": round(cw_w * seg_len_c, 3),
                    "polygon": poly_c,
                })

        return catwalks

    def calculate_metrics(self) -> Dict[str, Any]:
        """Calcula métricas clave para visualización y estimación de proyecto"""
        area = self.width_x * self.length_y
        perimeter = 2 * (self.width_x + self.length_y)
        grids = self.calculate_grids()
        cols_count = len(grids["Grids_X"]) * len(grids["Grids_Y"])
        num_bays_x = len(grids["Grids_X"]) - 1
        num_bays_y = len(grids["Grids_Y"]) - 1
        panels_count = (num_bays_x * 2 + num_bays_y * 2) * self.walls_per_bay
        volume = area * self.clear_height

        placed_docks = len([op for op in self.placed_wall_openings if op.get("opening_type") == "DOCKS"])
        return {
            "area_m2": round(area, 2),
            "perimeter_m": round(perimeter, 2),
            "volume_m3": round(volume, 2),
            "cols_count": cols_count,
            "bays_x": num_bays_x,
            "bays_y": num_bays_y,
            "panels_count": panels_count,
            "docks_count": placed_docks,
            "exterior_rooms_count": len(self.exterior_rooms),
            "exterior_rooms_total_area": round(sum((3.14159265 * (float(r.get("diameter_m", r.get("width_m", 0.0))) / 2.0)**2) if r.get("shape") == "circle" else (float(r.get("width_m", 0.0)) * float(r.get("length_m", 0.0))) for r in self.exterior_rooms), 2)
        }

    def to_revit_dict(self) -> Dict[str, Any]:
        """Estructura de datos lista para ser consumida por el script generador de Revit"""
        grids = self.calculate_grids()
        levels = self.calculate_levels()
        metrics = self.calculate_metrics()

        return {
            "ProjectMetadata": {
                "ProjectName": self.project_name,
                "TemplateUsed": "HMO_Template_MTY_2026_V2.0.2.rte",
                "UnitSystem": "Metric_Meters"
            },
            "Dimensions": {
                "Width_X": self.width_x,
                "Length_Y": self.length_y,
                "NumBays_X": self.num_bays_x,
                "NumBays_Y": self.num_bays_y,
                "NumGrids_X": self.num_bays_x + 1,
                "NumGrids_Y": self.num_bays_y + 1,
                "BaySpacing_X": self.bay_spacing_x,
                "BaySpacing_Y": self.bay_spacing_y,
                "ClearHeight": self.clear_height,
                "SlopePercent": self.slope_percent,
                "ParapetHeight": self.parapet_height,
                "GridOffsetLateral": self.grid_offset_lateral,
                "GridOffsetFront": self.grid_offset_front,
                "BaseLevelOffset": self.base_level_offset
            },
            "Grids": {
                "X": [{"Name": g.name, "Coord": g.coordinate} for g in grids["Grids_X"]],
                "Y": [{"Name": g.name, "Coord": g.coordinate} for g in grids["Grids_Y"]]
            },
            "Levels": [
                {
                    "Name": l.name,
                    "Elevation": l.elevation,
                    "SplitsWall": getattr(l, "splits_wall", False)
                } for l in levels
            ],
            "WallSystem": {
                "ConstructiveSystem": self.wall_system,
                "WallType": self.selected_wall_type,
                "BaseLevel": self.wall_base_level,
                "TopLevel": self.wall_top_level,
                "PiecesPerBay": self.walls_per_bay,
                "TiltUpJoint": self.tilt_up_joint,
                "GroutThickness": self.grout_thickness,
                "VerticalJoint": self.vertical_joint,
                "HorizontalJoint": self.horizontal_joint,
                "FrontGridOffset": self.front_grid_offset,
                "LateralGridOffset": self.lateral_grid_offset,
                "InteriorLevelsCount": self.interior_levels_count
            },
            "Structure": {
                "PrimaryColumnType": self.selected_primary_col,
                "SecundaryColumnType": self.selected_secundary_col,
                "RoofStructuralSystem": self.roof_structural_system,
                "TrussFramingType": self.selected_truss_framing,
                "MainBeamType": self.selected_main_beam,
                "MainBeamDepth": self.main_beam_depth,
                "SecondaryFramingType": self.selected_secondary_framing,
                "PerimetralFramingType": self.selected_perimetral_framing,
                "JoistSpacing": self.joist_spacing,
                "SecondaryBeamDepth": self.secondary_beam_depth,
                "RoofType": self.selected_roof_type,
                "RoofLevel": "NSC - ROOF PLAN",
                "ClearHeightLevel": "ALTURA LIBRE",
                "FloorType": self.selected_floor_type,
                "JoistAngleWidth": self.joist_angle_width,
                "JoistAngleHeight": self.joist_angle_height,
                "Catwalk": {
                    "Modeled": getattr(self, "catwalk_modeled", False),
                    "Width": getattr(self, "catwalk_width", 0.60),
                    "Separation": self.get_catwalk_separation_distance() if hasattr(self, "get_catwalk_separation_distance") else getattr(self, "catwalk_separation", 1.20),
                    "CentralAreaThreshold": self.get_catwalk_central_area_threshold() if hasattr(self, "get_catwalk_central_area_threshold") else getattr(self, "catwalk_central_area_threshold", 25000.0)
                }
            },
            "OpeningsAndDoors": {
                "Docks": {
                    "Type": self.dock_curtain_type,
                    "Count": self.dock_count,
                    "Spacing": self.dock_spacing,
                    "Facade": self.dock_facade,
                    "StartOffset": self.dock_offset_start
                },
                "EmergencyDoors": {
                    "Type": self.emergency_door_type,
                    "Count": self.emergency_doors_count,
                    "Facade": self.emergency_door_facade
                },
                "RapidCurtains": {
                    "Type": self.rapid_curtain_type,
                    "Count": self.rapid_curtains_count,
                    "Facade": self.rapid_curtain_facade
                },
                "KnockOut": {
                    "Type": self.ko_type,
                    "Count": self.ko_count,
                    "Facade": self.ko_facade
                },
                "Windows": {
                    "Type": self.window_type,
                    "Count": self.window_count,
                    "SillHeight": self.window_sill_height,
                    "Facade": self.window_facade
                },
                "Louvers": {
                    "Type": self.louver_type,
                    "Count": self.louver_count,
                    "SillHeight": self.louver_sill_height,
                    "Facade": self.louver_facade
                },
                "Exhaust": {
                    "Type": self.exhaust_type,
                    "Count": self.exhaust_count,
                    "Facade": self.exhaust_facade
                }
            },
            "Pluvials": {
                "GutterType": self.gutter_type,
                "GutterDepth": self.gutter_depth,
                "BAPType": self.bap_type
            },
            "PlacedWallOpenings": self.placed_wall_openings,
            "FullSheetWallIds": list(getattr(self, "full_sheet_wall_ids", []) or []),
            "ExteriorRooms": self.exterior_rooms,
            "InteriorRooms": self.interior_rooms,
            "DrawingAnnotations": self.drawing_annotations,
            "Earthwork": {
                "FirmeType": self.firme_type,
                "FirmeThickness": self.firme_thickness,
                "BaseThickness": self.base_thickness,
                "SubbaseThickness": self.subbase_thickness,
                "SubrasanteThickness": self.subrasante_thickness
            },
            "Foundation": {
                "ActiveType": getattr(self, "foundation_active_type", "isolated"),
                "Isolated": {
                    "Width_B": getattr(self, "foundation_isolated_width", 2.50),
                    "Length_L": getattr(self, "foundation_isolated_length", 2.50),
                    "Depth_H": getattr(self, "foundation_isolated_depth", 0.60),
                    "Elevation_Z": getattr(self, "foundation_isolated_elevation", -1.50),
                    "HasPedestal": getattr(self, "foundation_has_pedestal", True),
                    "PedestalWidth": getattr(self, "foundation_pedestal_width", 0.60),
                    "PedestalLength": getattr(self, "foundation_pedestal_length", 0.60),
                    "PedestalHeight": getattr(self, "foundation_pedestal_height", 0.90),
                    "ConcreteGrade": getattr(self, "foundation_concrete_grade", "f'c = 250 kg/cm²")
                },
                "Piles": {
                    "Diameter": getattr(self, "foundation_pile_diameter", 0.60),
                    "Depth": getattr(self, "foundation_pile_depth", 12.00),
                    "Count": getattr(self, "foundation_pile_count", 4),
                    "CapWidth": getattr(self, "foundation_pile_cap_width", 2.20),
                    "CapLength": getattr(self, "foundation_pile_cap_length", 2.20),
                    "CapDepth": getattr(self, "foundation_pile_cap_depth", 0.80)
                },
                "Strip": {
                    "Width": getattr(self, "foundation_strip_width", 1.50),
                    "Depth": getattr(self, "foundation_strip_depth", 0.40),
                    "Elevation_Z": getattr(self, "foundation_strip_elevation", -1.20),
                    "Alignment": getattr(self, "foundation_strip_alignment", "perimetral")
                },
                "ColumnFoundations": getattr(self, "column_foundations", {}),
                "WallFoundation": {
                    "Modeled": getattr(self, "wall_foundation_modeled", False),
                    "Width": getattr(self, "wall_foundation_width", 1.20),
                    "Depth": getattr(self, "wall_foundation_depth", 0.40),
                    "Elevation": getattr(self, "wall_foundation_elevation", -1.20),
                    "ConcreteGrade": getattr(self, "wall_foundation_concrete_grade", "f'c = 250 kg/cm²")
                }
            },
            "IsModeled": getattr(self, "is_modeled", True),
            "TracedPerimeterPoints": getattr(self, "traced_perimeter_points", []),
            "PlacedArchitecturalEntrances": getattr(self, "placed_architectural_entrances", []),
            "FloorMode": getattr(self, "floor_mode", "auto"),
            "CustomFloorPoints": getattr(self, "custom_floor_points", []),
            "Firmes": self.get_firmes(),
            "CalculatedMetrics": metrics
        }

    def save_to_file(self, filepath: str):
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_revit_dict(), f, indent=2, ensure_ascii=False)
        print(f"[WarehouseModel] Configuración guardada en: {filepath}")

    @classmethod
    def load_from_file(cls, filepath: str):
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        dims = data.get("Dimensions", {})
        walls = data.get("WallSystem", {})
        struct = data.get("Structure", {})
        openings = data.get("OpeningsAndDoors", {})
        pluvials = data.get("Pluvials", {})
        earthwork = data.get("Earthwork", {})
        docks = openings.get("Docks", {})
        emerg = openings.get("EmergencyDoors", {})
        rapid = openings.get("RapidCurtains", {})
        ko = openings.get("KnockOut", {})
        win = openings.get("Windows", {})
        louver = openings.get("Louvers", {})
        exhaust = openings.get("Exhaust", {})
        
        bay_x = dims.get("BaySpacing_X", 12.0)
        bay_y = dims.get("BaySpacing_Y", 15.0)
        num_bays_x = dims.get("NumBays_X", int(round(dims.get("Width_X", 120.0) / (bay_x if bay_x > 0 else 12.0))))
        num_bays_y = dims.get("NumBays_Y", int(round(dims.get("Length_Y", 60.0) / (bay_y if bay_y > 0 else 15.0))))
        width_x = dims.get("Width_X", round(num_bays_x * bay_x, 3))
        is_modeled = data.get("IsModeled", True)
        traced_pts = data.get("TracedPerimeterPoints", [])
        floor_mode = data.get("FloorMode", "auto")
        custom_floor_pts = data.get("CustomFloorPoints", [])
        found = data.get("Foundation", {})
        active_f_type = found.get("ActiveType", "isolated")
        f_iso = found.get("Isolated", {})
        f_piles = found.get("Piles", {})
        f_strip = found.get("Strip", {})
        f_wall = found.get("WallFoundation", {})
        col_found = found.get("ColumnFoundations", {})
        length_y = dims.get("Length_Y", round(num_bays_y * bay_y, 3))

        return cls(
            project_name=data.get("ProjectMetadata", {}).get("ProjectName", "HMO_Nave"),
            is_modeled=is_modeled,
            traced_perimeter_points=traced_pts,
            floor_mode=floor_mode,
            custom_floor_points=custom_floor_pts,
            foundation_active_type=active_f_type,
            foundation_isolated_width=f_iso.get("Width_B", 2.50),
            foundation_isolated_length=f_iso.get("Length_L", 2.50),
            foundation_isolated_depth=f_iso.get("Depth_H", 0.60),
            foundation_isolated_elevation=f_iso.get("Elevation_Z", -1.50),
            foundation_has_pedestal=f_iso.get("HasPedestal", True),
            foundation_pedestal_width=f_iso.get("PedestalWidth", 0.60),
            foundation_pedestal_length=f_iso.get("PedestalLength", 0.60),
            foundation_pedestal_height=f_iso.get("PedestalHeight", 0.90),
            foundation_concrete_grade=f_iso.get("ConcreteGrade", "f'c = 250 kg/cm²"),
            foundation_pile_diameter=f_piles.get("Diameter", 0.60),
            foundation_pile_depth=f_piles.get("Depth", 12.00),
            foundation_pile_count=f_piles.get("Count", 4),
            foundation_pile_cap_width=f_piles.get("CapWidth", 2.20),
            foundation_pile_cap_length=f_piles.get("CapLength", 2.20),
            foundation_pile_cap_depth=f_piles.get("CapDepth", 0.80),
            foundation_strip_width=f_strip.get("Width", 1.50),
            foundation_strip_depth=f_strip.get("Depth", 0.40),
            foundation_strip_elevation=f_strip.get("Elevation_Z", -1.20),
            foundation_strip_alignment=f_strip.get("Alignment", "perimetral"),
            column_foundations=col_found,
            wall_foundation_modeled=f_wall.get("Modeled", False),
            wall_foundation_width=f_wall.get("Width", 1.20),
            wall_foundation_depth=f_wall.get("Depth", 0.40),
            wall_foundation_elevation=f_wall.get("Elevation", -1.20),
            wall_foundation_concrete_grade=f_wall.get("ConcreteGrade", "f'c = 250 kg/cm²"),
            num_bays_x=num_bays_x,
            num_bays_y=num_bays_y,
            width_x=width_x,
            length_y=length_y,
            bay_spacing_x=bay_x,
            bay_spacing_y=bay_y,
            clear_height=dims.get("ClearHeight", 10.0),
            slope_percent=dims.get("SlopePercent", 5.0),
            parapet_height=dims.get("ParapetHeight", 0.60),
            wall_system=walls.get("ConstructiveSystem", "Tilt up"),
            selected_wall_type=walls.get("WallType", ""),
            wall_base_level=walls.get("BaseLevel", "NIVEL ANDEN"),
            wall_top_level=walls.get("TopLevel", "NSM - NIVEL SUPERIOR MURO"),
            walls_per_bay=walls.get("PiecesPerBay", 2),
            grout_thickness=walls.get("GroutThickness", 0.05),
            vertical_joint=walls.get("VerticalJoint", 0.02),
            horizontal_joint=walls.get("HorizontalJoint", 0.02),
            selected_primary_col=struct.get("PrimaryColumnType", "HMO_HSS_COLUMN: HSS_0.50m"),
            selected_secundary_col=struct.get("SecundaryColumnType", "HMO_IPR_COLUMN: IPR_0.40m"),
            roof_structural_system=struct.get("RoofStructuralSystem", "Armaduras + Joist"),
            selected_truss_framing=struct.get("TrussFramingType", "HMO_ARMADURA_ESTRUCTURAL: ARMADURA_H=1.20m"),
            selected_main_beam=struct.get("MainBeamType", "HMO_IPR_BEAM: IPR_24x76"),
            main_beam_depth=struct.get("MainBeamDepth", 1.20),
            selected_secondary_framing=struct.get("SecondaryFramingType", struct.get("TrussFramingType", "HMO_JOIST: JOIST_H=0.50m")),
            selected_perimetral_framing=struct.get("PerimetralFramingType", "HMO_POLIN C: POLIN C_H=0.15m"),
            joist_spacing=struct.get("JoistSpacing", 1.50),
            secondary_beam_depth=struct.get("SecondaryBeamDepth", 0.50),
            selected_roof_type=struct.get("RoofType", "Basic Roof: HMO_KR-18"),
            selected_floor_type=struct.get("FloorType", "Floor: HMO_CONCRETE_HEAVY TRAFFIC_8\""),
            catwalk_modeled=bool(struct.get("Catwalk", {}).get("Modeled", False)),
            catwalk_width=float(struct.get("Catwalk", {}).get("Width", 0.60)),
            catwalk_separation=float(struct.get("Catwalk", {}).get("Separation", 1.20)),
            catwalk_central_area_threshold=float(struct.get("Catwalk", {}).get("CentralAreaThreshold", 25000.0)),
            dock_curtain_type=docks.get("Type", ""),
            dock_count=docks.get("Count", 8),
            dock_spacing=docks.get("Spacing", 3.60),
            dock_facade=docks.get("Facade", "Sur"),
            dock_offset_start=docks.get("StartOffset", 12.0),
            emergency_door_type=emerg.get("Type", ""),
            emergency_doors_count=emerg.get("Count", 4),
            emergency_door_facade=emerg.get("Facade", "Laterales (Poniente + Oriente)"),
            rapid_curtain_type=rapid.get("Type", ""),
            rapid_curtains_count=rapid.get("Count", 2),
            rapid_curtain_facade=rapid.get("Facade", "Sur"),
            ko_type=ko.get("Type", ""),
            ko_count=ko.get("Count", 4),
            ko_facade=ko.get("Facade", "Sur"),
            window_type=win.get("Type", ""),
            window_count=win.get("Count", 6),
            window_sill_height=win.get("SillHeight", 4.50),
            window_facade=win.get("Facade", "Norte"),
            louver_type=louver.get("Type", ""),
            louver_count=louver.get("Count", 4),
            louver_sill_height=louver.get("SillHeight", 6.00),
            louver_facade=louver.get("Facade", "Sur"),
            exhaust_type=exhaust.get("Type", ""),
            exhaust_count=exhaust.get("Count", 6),
            exhaust_facade=exhaust.get("Facade", "Norte"),
            gutter_type=pluvials.get("GutterType", ""),
            bap_type=pluvials.get("BAPType", ""),
            custom_levels=[
                LevelDefinition(name=l.get("Name", "NIVEL"), elevation=float(l.get("Elevation", 0.0)))
                for l in data.get("Levels", [])
            ] if "Levels" in data and isinstance(data["Levels"], list) and len(data["Levels"]) > 0 else None,
            placed_wall_openings=data.get("PlacedWallOpenings", []),
            full_sheet_wall_ids=data.get("FullSheetWallIds", []),
            exterior_rooms=data.get("ExteriorRooms", []),
            interior_rooms=data.get("InteriorRooms", []),
            drawing_annotations=data.get("DrawingAnnotations", []),
            firmes=data.get("Firmes", []),
            front_grid_offset=walls.get("FrontGridOffset", 0.4572),
            lateral_grid_offset=walls.get("LateralGridOffset", 0.0),
            tilt_up_joint=walls.get("TiltUpJoint", 0.019),
            base_level_offset=dims.get("BaseLevelOffset", -1.20),
            firme_type=earthwork.get("FirmeType", "Concreto"),
            firme_thickness=float(earthwork.get("FirmeThickness", 0.15)),
            base_thickness=float(earthwork.get("BaseThickness", 0.20)),
            subbase_thickness=float(earthwork.get("SubbaseThickness", 0.20)),
            subrasante_thickness=float(earthwork.get("SubrasanteThickness", 0.30))
        )
