# -*- coding: utf-8 -*-
"""
Undo & Redo History Manager for Core Inn. - Diseño Paramétrico
Mantiene el historial de estados completos del modelo del almacén (WarehouseModel),
permitiendo deshacer (Ctrl+Z) y rehacer (Ctrl+Y / Ctrl+Shift+Z) acciones de modelado,
trazado, firmes, cuartos, aperturas, cimentación y parámetros generales.
"""

import copy
from typing import List, Tuple, Optional, Any


class UndoManager:
    def __init__(self, max_history: int = 50):
        self.max_history: int = max_history
        self._history: List[Tuple[str, Any]] = []  # Lista de (descripción, snapshot)
        self._current_index: int = -1
        self._is_restoring: bool = False

    def clear(self):
        """Limpia todo el historial de deshacer/rehacer."""
        self._history.clear()
        self._current_index = -1

    def set_initial_state(self, warehouse: Any, description: str = "Estado Inicial"):
        """Establece el estado base al iniciar o abrir un proyecto."""
        if warehouse is None:
            return
        snapshot = copy.deepcopy(warehouse)
        self._history = [(description, snapshot)]
        self._current_index = 0

    def record_state(self, warehouse: Any, description: str = "Acción"):
        """Registra un nuevo estado tras realizar una acción."""
        if self._is_restoring or warehouse is None:
            return

        # Si estábamos en medio del historial debido a un deshacer previo, descartar el futuro
        if 0 <= self._current_index < len(self._history) - 1:
            self._history = self._history[:self._current_index + 1]

        snapshot = copy.deepcopy(warehouse)
        self._history.append((description, snapshot))

        if len(self._history) > self.max_history:
            self._history.pop(0)
        else:
            self._current_index += 1

    def can_undo(self) -> bool:
        """Indica si hay acciones previas para deshacer."""
        return self._current_index > 0

    def can_redo(self) -> bool:
        """Indica si hay acciones futuras para rehacer."""
        return self._current_index < len(self._history) - 1

    def undo(self) -> Tuple[Optional[Any], str]:
        """
        Regresa al estado inmediatamente anterior.
        Retorna (snapshot_restaurado, descripcion_de_la_accion_deshecha).
        """
        if not self.can_undo():
            return None, ""

        undone_desc = self._history[self._current_index][0]
        self._current_index -= 1
        snapshot = copy.deepcopy(self._history[self._current_index][1])
        return snapshot, undone_desc

    def redo(self) -> Tuple[Optional[Any], str]:
        """
        Avanza al estado inmediatamente posterior.
        Retorna (snapshot_restaurado, descripcion_de_la_accion_rehecha).
        """
        if not self.can_redo():
            return None, ""

        self._current_index += 1
        redone_desc, snapshot = self._history[self._current_index]
        return copy.deepcopy(snapshot), redone_desc

    def get_undo_description(self) -> str:
        """Retorna la descripción de la acción que se desharía."""
        if self.can_undo():
            return self._history[self._current_index][0]
        return ""

    def get_redo_description(self) -> str:
        """Retorna la descripción de la acción que se reharía."""
        if self.can_redo():
            return self._history[self._current_index + 1][0]
        return ""

