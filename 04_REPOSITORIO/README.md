# HMO Warehouse 3.0 - Flujo de Diseño Paramétrico Preliminar & Modelado en Revit

Sistema integral desarrollado para **Hermosillo** que permite diseñar preliminarmente una nave industrial mediante una **interfaz gráfica moderna** y trasladar automáticamente todo el diseño a **Autodesk Revit 2026**.

---

## 🏗️ Arquitectura del Flujo

```
┌────────────────────────────────────────┐
│   1. INTERFAZ DE ESCRITORIO MODERNA    │
│            (HMO Warehouse 3.0)         │
│  • Dimensiones generales (Ancho, Largo)│
│  • Modulación de bahías, claros y ejes │
│  • Niveles (NPT, Alero, Cumbrera)      │
│  • Selección de familias del template  │
│  • Andenes (Docks), puertas, vanos     │
│  • Viewport interactivo 2D y Elevación │
└──────────────────┬─────────────────────┘
                   │
                   │ Genera archivo de intercambio
                   ▼
       [ warehouse_design.json ]
                   │
                   │ Leído directamente en Revit
                   ▼
┌────────────────────────────────────────┐
│     2. GENERADOR REVIT AUTOMATIZADO    │
│  (tools/generate_warehouse_in_revit.py)│
│  • Crea Niveles calculados             │
│  • Crea Ejes (Grids) numéricos y alfa  │
│  • Modela Muros perimetrales           │
│  • Coloca Columnas en cada intersección│
│  • Inserta Andenes (Docks) y Puertas   │
│  • Losa de piso y cubierta             │
└────────────────────────────────────────┘
```

---

## 🚀 Cómo Iniciar la Interfaz de Diseño

### Opción 1: Acceso Directo (Recomendada)
Haz doble clic sobre el archivo ejecutable:
```bash
Iniciar_HMO_Warehouse.bat
```

### Opción 2: Terminal / PowerShell
```powershell
py -3.12 app.py
```

---

## 🎨 Características de la Aplicación de Escritorio

1. **Planta 2D Interactiva en Tiempo Real**:
   - Zoom con rueda del ratón y paneo con clic sostenido.
   - Ejes rotulados (1, 2, 3... y A, B, C...).
   - Modulación de columnas con simbología visual verde.
   - Despiece y juntas de paneles de muros Tilt-up (naranja).
   - Andenes de carga ubicados con precisión milimétrica (amarillo).
   - Cotas generales dinámicas en metros.
2. **Elevación & Corte Transversal**:
   - Muestra los niveles de Revit (Cimentación, NPT, Alero, Cumbrera y Pretil).
   - Perfil de la estructura con pendiente de cubierta (%) y armadura/joist.
3. **Métricas en Tiempo Real**:
   - Área total construida ($m^2$).
   - Volumen de nave ($m^3$).
   - Cantidad de bahías en X y Y.
   - Conteo de columnas estructurales.
   - Conteo de paneles Tilt-up.
   - Conteo de andenes de carga.
4. **Exportación con 1 Clic**:
   - Al pulsar **"⚡ Generar para Revit"**, se guarda el archivo `warehouse_design.json` con todos los parámetros exactos y nombres de familias de la plantilla de Hermosillo.

---

## 🔄 Sincronización de Familias con el Template de Revit

El catálogo base viene precargado en [hmo_template_catalog.json](file:///y:/00_Admin/03.%20Core%20Innovation%20-%20BIM/00.%20Core%20Innovation/Z_Alejandro%20Sanchez/44_RVT_Warehouse%203.0/00_Antigravity/hmo_template_catalog.json).

Para actualizar o refrescar la lista de familias desde `HMO_Template_MTY_2026_V2.0.2.rte`:
1. Abre el template o un proyecto basado en él en **Revit 2026**.
2. Ejecuta el script [tools/export_catalog_from_revit.py](file:///y:/00_Admin/03.%20Core%20Innovation%20-%20BIM/00.%20Core%20Innovation/Z_Alejandro%20Sanchez/44_RVT_Warehouse%203.0/00_Antigravity/tools/export_catalog_from_revit.py) en Dynamo o pyRevit.
3. En la interfaz de escritorio, pulsa **"🔄 Sincronizar Catálogo"** y selecciona el nuevo JSON.

---

## 🤖 Ejecución en Revit

Para crear el modelo a partir de lo diseñado en la interfaz:
1. En Revit 2026, abre un proyecto nuevo con el template `HMO_Template_MTY_2026_V2.0.2.rte`.
2. En Dynamo o pyRevit, ejecuta el script:
   [tools/generate_warehouse_in_revit.py](file:///y:/00_Admin/03.%20Core%20Innovation%20-%20BIM/00.%20Core%20Innovation/Z_Alejandro%20Sanchez/44_RVT_Warehouse%203.0/00_Antigravity/tools/generate_warehouse_in_revit.py)
3. En una sola transacción, Revit modelará los niveles, ejes, muros, columnas y vanos sin pedir ventanas emergentes manuales.
