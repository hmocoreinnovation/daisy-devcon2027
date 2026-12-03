import sys
import os
import traceback

def global_exception_handler(exctype, value, tb):
    err = "".join(traceback.format_exception(exctype, value, tb))
    print("\n" + "="*60)
    print("ERROR CRÍTICO NO CONTROLADO:")
    print("="*60)
    print(err)
    print("="*60)
    try:
        with open("app_crash.log", "w", encoding="utf-8") as f:
            f.write(err)
    except Exception:
        pass
    # No bloquear el hilo de interfaz con input() si la aplicación Qt está viva
    from PyQt6.QtWidgets import QApplication
    if not QApplication.instance():
        try:
            input("\nPresione ENTER para salir...")
        except Exception:
            pass
    sys.__excepthook__(exctype, value, tb)

sys.excepthook = global_exception_handler

# Ensure local path is in sys.path and set working directory
APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)
try:
    os.chdir(APP_DIR)
except Exception:
    pass

from PyQt6.QtWidgets import (
    QApplication, QComboBox, QAbstractSpinBox, QSlider, QScrollBar,
    QDateTimeEdit, QScrollArea, QWidget
)
from PyQt6.QtCore import Qt, QObject, QEvent
from PyQt6.QtGui import QFont, QSurfaceFormat

from src.ui.main_window import MainWindow
from src.ui.assets import get_app_icon
from src.ui.unit_spinbox import enable_universal_dimension_converter

class NoWheelInputFilter(QObject):
    """
    Filtro de eventos global para TODOS los controles de entrada y parámetros de la app:
    (QDoubleSpinBox, QSpinBox, QAbstractSpinBox, QComboBox, QSlider, etc.)
    
    Evita que pasar el ratón (hover) y mover la rueda del scroll altere accidentalmente
    la configuración o valor de cualquier casilla o parámetro numérico.
    
    Reglas de interacción:
    - En controles numéricos (SpinBoxes): El valor SOLO se modifica con texto manual o
      pulsando los botones de incremento/decremento (flechas arriba/abajo).
    - En casillas desplegables (ComboBoxes): Las opciones SOLO se mueven o seleccionan si
      el usuario hace clic para desplegar la lista de opciones (popup).
    - En ambos casos, el evento de scroll con el ratón se transfiere fluidamente al panel
      o área de desplazamiento padre (QScrollArea), permitiendo navegar por la interfaz
      sin alterar ningún dato.
    """
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Wheel:
            # 1. Comprobar si el widget es o forma parte de un SpinBox o Slider
            target = obj
            if not isinstance(target, (QAbstractSpinBox, QSlider, QComboBox)):
                p = target.parent() if target else None
                if isinstance(p, (QAbstractSpinBox, QSlider, QComboBox)):
                    target = p

            # 2. Desplegables (QComboBox): bloquear rueda salvo que el popup esté abierto
            if isinstance(target, QComboBox):
                view = target.view()
                if not view or not view.isVisible():
                    self._propagate_scroll_to_parent(target, event)
                    return True

            # 3. SpinBoxes (QDoubleSpinBox, QSpinBox) y Sliders: bloquear rueda siempre
            elif isinstance(target, (QAbstractSpinBox, QSlider)):
                self._propagate_scroll_to_parent(target, event)
                return True

        return super().eventFilter(obj, event)

    def _propagate_scroll_to_parent(self, widget, event):
        """Redirige el evento de scroll al QScrollArea padre para navegación fluida"""
        parent = widget.parent()
        while parent:
            if isinstance(parent, QScrollArea):
                QApplication.instance().sendEvent(parent.viewport(), event)
                return
            parent = parent.parent()
        event.ignore()

def configure_gpu_preference():
    """Configura Windows y los drivers gráficos (NVIDIA / AMD) para forzar el uso de la GPU Dedicada."""
    try:
        import winreg
        key_path = r"Software\Microsoft\DirectX\UserGpuPreferences"
        exe_path = sys.executable
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            winreg.SetValueEx(k, exe_path, 0, winreg.REG_SZ, "GpuPreference=2;")
            pythonw = os.path.join(os.path.dirname(exe_path), "pythonw.exe")
            if os.path.exists(pythonw):
                winreg.SetValueEx(k, pythonw, 0, winreg.REG_SZ, "GpuPreference=2;")
    except Exception:
        pass

    # Variables de entorno para drivers NVIDIA Optimus y Qt RHI / OpenGL
    os.environ["SHIM_MCCOMPAT"] = "0x000000001"
    os.environ["__GL_ENABLE_DIRECT3D_INTEROP"] = "1"
    os.environ["QT_QUICK_BACKEND"] = "rhi"
    os.environ["QSG_RHI_BACKEND"] = "opengl"

def main():
    # Forzar uso de GPU dedicada (NVIDIA T600)
    configure_gpu_preference()

    # Configurar formato de superficie OpenGL acelerado por GPU dedicada
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
    fmt.setSamples(4)
    fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
    QSurfaceFormat.setDefaultFormat(fmt)

    # Setup High DPI attributes
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Configurar identificador de proceso para la barra de tareas en Windows
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Hermosillo.CoreInn.WarehouseApp.3.0")
    except Exception:
        pass

    # Habilitar soporte universal de conversión de unidades (pies ' y pulgadas " a metros)
    enable_universal_dimension_converter()

    app = QApplication(sys.argv)
    app.setApplicationName("HMO Warehouse 3.0")
    app.setOrganizationName("Hermosillo")
    app_icon = get_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    # Instalar filtro de eventos global para proteger todos los parámetros (SpinBoxes, ComboBoxes, etc.)
    input_wheel_filter = NoWheelInputFilter(app)
    app.installEventFilter(input_wheel_filter)

    # Set default modern font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        err_msg = traceback.format_exc()
        try:
            with open("app_crash.log", "w", encoding="utf-8") as f:
                f.write(err_msg)
        except Exception:
            pass
        print("\n" + "="*60)
        print("ERROR CRÍTICO AL INICIAR LA APLICACIÓN:")
        print("="*60)
        print(err_msg)
        print("="*60)
        input("\nPresione ENTER para salir...")
        sys.exit(1)
