# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Homeworks calendar entity for ecole_directe."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEntityDescription,
    CalendarEvent,
)
from homeassistant.components.calendar.const import CalendarEventStatus
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.util import dt as dt_util

from custom_components.ecole_directe.const import DOMAIN, LOGGER
from custom_components.ecole_directe.entity.base import EDEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from custom_components.ecole_directe.api.client import EDEleve
    from custom_components.ecole_directe.coordinator import EDDataUpdateCoordinator

MAX_SUMMARY_LENGTH: Final[int] = 80

ENTITY_DESCRIPTION = CalendarEntityDescription(
    key="homeworks",
    translation_key="homeworks",
    icon="mdi:book-open",
    has_entity_name=True,
)


class EDHomeworksCalendar(CalendarEntity, EDEntity):
    """Calendar entity for school homeworks."""

    entity_description: CalendarEntityDescription

    def __init__(
        self,
        coordinator: EDDataUpdateCoordinator,
        eleve: EDEleve,
    ) -> None:
        """Initialize the homeworks calendar entity."""
        super().__init__(coordinator, ENTITY_DESCRIPTION)
        self._eleve = eleve
        self._attr_name = "Devoirs"
        self._attr_unique_id = f"ed_{eleve.get_fullname_lower()}_calendar_devoirs"

        device = f"ED - {eleve.get_fullname()}"
        self._attr_device_info = DeviceInfo(
            name=device,
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, device)},
            manufacturer="Ecole Directe",
            model=device,
        )

    def _get_raw_homeworks(self) -> list[dict[str, Any]]:
        """Retrieve homeworks list from coordinator data."""
        if not self.coordinator.data:
            return []

        key = f"{self._eleve.get_fullname_lower()}_homeworks"
        if key in self.coordinator.data and isinstance(
            self.coordinator.data[key], list
        ):
            return self.coordinator.data[key]
        return []

    def _build_event(self, homework: dict[str, Any]) -> CalendarEvent | None:
        """Convert a homework dictionary to an all-day CalendarEvent."""
        try:
            hw_date_raw = homework.get("date")
            if isinstance(hw_date_raw, datetime):
                start_date: date = hw_date_raw.date()
            elif isinstance(hw_date_raw, date):
                start_date = hw_date_raw
            elif isinstance(hw_date_raw, str):
                start_date = datetime.strptime(hw_date_raw[:10], "%Y-%m-%d").date()
            else:
                return None

            end_date: date = start_date + timedelta(days=1)

            matiere = homework.get("matiere") or "Devoir"
            effectue = bool(homework.get("effectue", False))
            interrogation = bool(homework.get("interrogation", False))

            prefix = ""
            if effectue:
                prefix = "[Fait] "
            elif interrogation:
                prefix = "[Évaluation] "

            short_desc = ""
            if raw_short := homework.get("short_description"):
                first_line = str(raw_short).split("\n")[0].strip()
                if first_line:
                    short_desc = f" : {first_line}"

            summary = f"{prefix}{matiere}{short_desc}"
            if len(summary) > MAX_SUMMARY_LENGTH:
                summary = f"{summary[: MAX_SUMMARY_LENGTH - 3]}..."

            desc_lines: list[str] = [
                f"Matière : {matiere}",
                f"Statut : {'Effectué' if effectue else 'À faire'}",
            ]
            if interrogation:
                desc_lines.append("Interrogation / Évaluation : Oui")
            if full_desc := homework.get("description"):
                desc_lines.append(f"\nDescription :\n{full_desc}")
            if docs := homework.get("documents"):
                doc_names = [
                    d.get("nom", "Document") for d in docs if isinstance(d, dict)
                ]
                if doc_names:
                    desc_lines.append(f"\nDocuments joints : {', '.join(doc_names)}")

            description = "\n".join(desc_lines)
            uid = f"homework_{homework.get('devoir_id', '')}_{start_date.strftime('%Y%m%d')}"

            return CalendarEvent(
                start=start_date,
                end=end_date,
                summary=summary,
                description=description,
                status=CalendarEventStatus.CONFIRMED,
                uid=uid,
            )
        except Exception:
            LOGGER.exception("Error building calendar event for homework: %s", homework)
            return None

    def _get_calendar_events(self) -> list[CalendarEvent]:
        """Return all homework calendar events sorted by date."""
        events: list[CalendarEvent] = []
        for hw in self._get_raw_homeworks():
            if event := self._build_event(hw):
                events.append(event)
        events.sort(key=lambda ev: ev.start_datetime_local)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        events = self._get_calendar_events()
        if not events:
            return None

        now = dt_util.now()
        # Active event (today's homework) - prioritize pending
        active_events = [
            ev
            for ev in events
            if ev.start_datetime_local <= now < ev.end_datetime_local
        ]
        if active_events:
            for ev in active_events:
                if not ev.summary.startswith("[Fait]"):
                    return ev
            return active_events[0]

        # Next upcoming homework (future) - prioritize pending
        upcoming_events = [ev for ev in events if ev.start_datetime_local >= now]
        if upcoming_events:
            for ev in upcoming_events:
                if not ev.summary.startswith("[Fait]"):
                    return ev
            return upcoming_events[0]

        return None

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.last_update_success
            and self.coordinator.data is not None
            and "session" in self.coordinator.data
        )

    async def async_get_events(
        self,
        hass: HomeAssistant,  # noqa: ARG002
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        return [
            ev
            for ev in self._get_calendar_events()
            if ev.end_datetime_local > start_date and ev.start_datetime_local < end_date
        ]
