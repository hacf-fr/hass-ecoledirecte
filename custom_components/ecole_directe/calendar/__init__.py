# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Calendar platform for ecole_directe."""

from __future__ import annotations

from typing import TYPE_CHECKING

from custom_components.ecole_directe.const import FAKE_ON, LOGGER

from .homeworks import EDHomeworksCalendar
from .lessons import EDLessonsCalendar

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from custom_components.ecole_directe.data import EDConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: EDConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the calendar platform."""
    coordinator = config_entry.runtime_data.coordinator

    if (
        coordinator.data is None
        or "session" not in coordinator.data
        or coordinator.data["session"].eleves is None
    ):
        return

    entities = []
    forcer_modules = config_entry.options.get("forcer_modules", False)

    for eleve in coordinator.data["session"].eleves:
        if FAKE_ON or "EDT" in eleve.modules or forcer_modules:
            try:
                entities.append(EDLessonsCalendar(coordinator, eleve))
            except Exception:
                LOGGER.exception(
                    "Error while creating lessons calendar for %s",
                    eleve.get_fullname(),
                )

        if FAKE_ON or "CAHIER_DE_TEXTES" in eleve.modules:
            try:
                entities.append(EDHomeworksCalendar(coordinator, eleve))
            except Exception:
                LOGGER.exception(
                    "Error while creating homeworks calendar for %s",
                    eleve.get_fullname(),
                )

    if entities:
        async_add_entities(entities)
