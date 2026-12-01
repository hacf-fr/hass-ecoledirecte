# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Discipline sensor for ecole_directe."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorEntityDescription,
)

from custom_components.ecole_directe.helpers import get_unique_id
from custom_components.ecole_directe.sensor.generic import EDGenericSensor

if TYPE_CHECKING:
    from custom_components.ecole_directe.api.client import EDEleve
    from custom_components.ecole_directe.coordinator import EDDataUpdateCoordinator

ENTITY_DESCRIPTIONS = (
    SensorEntityDescription(
        key="discipline",
        translation_key="discipline",
        icon="mdi:book-open-variant",
        has_entity_name=True,
    ),
)


class EDDisciplineSensor(EDGenericSensor):
    """Representation of a ED sensor."""

    def __init__(
        self,
        coordinator: EDDataUpdateCoordinator,
        entity_description: SensorEntityDescription,
        eleve: EDEleve,
        nom: str,
        note: Any,
    ) -> None:
        """Initialize the ED sensor."""
        super().__init__(
            coordinator,
            entity_description,
            f"{eleve.get_fullname_lower()}_{get_unique_id(nom)}",
            nom,
            eleve,
            note,
        )
        self.unique_id = f"ed_{eleve.get_fullname_lower()}_{get_unique_id(nom)}"

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        discipline = self.coordinator.data.get(self._key)
        if isinstance(discipline, dict) and "moyenne" in discipline:
            return discipline["moyenne"]
        return "unavailable"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes."""
        discipline = self.coordinator.data.get(self._key)
        result = super().extra_state_attributes
        if not isinstance(discipline, dict):
            return result

        result.update(
            {
                "Code": discipline.get("code", ""),
                "Nom": discipline.get("nom", ""),
                "Moyenne classe": discipline.get("moyenneClasse", ""),
                "Moyenne minimum": discipline.get("moyenneMin", ""),
                "Moyenne maximum": discipline.get("moyenneMax", ""),
                "Appréciations": discipline.get("appreciations", ""),
                "Moyenne calculée": discipline.get("calculee", False),
            }
        )
        return result
