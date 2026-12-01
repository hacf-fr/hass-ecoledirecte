# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Grades sensor for ecole_directe."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorEntityDescription,
)

from custom_components.ecole_directe.const import LOGGER
from custom_components.ecole_directe.sensor.generic import (
    EDGenericSensor,
    is_too_big,
)

if TYPE_CHECKING:
    from custom_components.ecole_directe.api.client import EDEleve
    from custom_components.ecole_directe.coordinator import EDDataUpdateCoordinator

ENTITY_DESCRIPTIONS = (
    SensorEntityDescription(
        key="grades",
        translation_key="grades",
        icon="mdi:ab-testing",
        has_entity_name=True,
    ),
)


class EDGradesSensor(EDGenericSensor):
    """Representation of a ED sensor."""

    def __init__(
        self,
        coordinator: EDDataUpdateCoordinator,
        entity_description: SensorEntityDescription,
        eleve: EDEleve,
    ) -> None:
        """Initialize the ED sensor."""
        super().__init__(
            coordinator,
            entity_description,
            f"{eleve.get_fullname_lower()}_notes",
            "Notes",
            eleve,
            "len",
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes."""
        attributes = []
        if self._child_info is None:
            return {}
        if self._key in self.coordinator.data:
            grades = self.coordinator.data[self._key]
            for grade in grades:
                attributes.append(grade)
        if is_too_big(attributes):
            LOGGER.warning(
                "[%s] Les attributs sont trop volumineux, sauvegarde dans le Store",
                self._attr_name,
            )
            self.coordinator.async_save_attributes(self._key, attributes)
            attributes = [{"stored_in_store": True, "store_key": self._key}]
        result = super().extra_state_attributes
        result.update({"notes": attributes})
        return result
