# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Lessons calendar entity for ecole_directe."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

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

ENTITY_DESCRIPTION = CalendarEntityDescription(
    key="timetable",
    translation_key="timetable",
    icon="mdi:calendar-clock",
    has_entity_name=True,
)


class EDLessonsCalendar(CalendarEntity, EDEntity):
    """Calendar entity for school timetable (lessons)."""

    entity_description: CalendarEntityDescription

    def __init__(
        self,
        coordinator: EDDataUpdateCoordinator,
        eleve: EDEleve,
    ) -> None:
        """Initialize the lessons calendar entity."""
        super().__init__(coordinator, ENTITY_DESCRIPTION)
        self._eleve = eleve
        self._attr_name = "Emploi du temps"
        self._attr_unique_id = f"ed_{eleve.get_fullname_lower()}_calendar_edt"

        device = f"ED - {eleve.get_fullname()}"
        self._attr_device_info = DeviceInfo(
            name=device,
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, device)},
            manufacturer="Ecole Directe",
            model=device,
        )

    def _get_raw_lessons(self) -> list[dict[str, Any]]:
        """Retrieve lessons list from coordinator data."""
        if not self.coordinator.data:
            return []

        key = f"{self._eleve.get_fullname_lower()}_timetable"
        if key in self.coordinator.data and isinstance(
            self.coordinator.data[key], list
        ):
            return self.coordinator.data[key]

        lessons: list[dict[str, Any]] = []
        for suffix in ("_1", "_2", "_3"):
            week_key = f"{self._eleve.get_fullname_lower()}_timetable{suffix}"
            if week_key in self.coordinator.data and isinstance(
                self.coordinator.data[week_key], list
            ):
                lessons.extend(self.coordinator.data[week_key])
        return lessons

    def _build_event(self, lesson: dict[str, Any]) -> CalendarEvent | None:
        """Convert a lesson dictionary to a CalendarEvent."""
        try:
            start_raw = lesson.get("start")
            end_raw = lesson.get("end")

            if isinstance(start_raw, str):
                start_raw = datetime.fromisoformat(start_raw)
            if isinstance(end_raw, str):
                end_raw = datetime.fromisoformat(end_raw)

            if not isinstance(start_raw, datetime) or not isinstance(end_raw, datetime):
                return None

            start = dt_util.as_local(start_raw)
            end = dt_util.as_local(end_raw)

            summary = lesson.get("lesson") or "Cours"
            if lesson.get("is_annule"):
                summary = f"[ANNULÉ] {summary}"

            desc_lines: list[str] = []
            if prof := lesson.get("prof"):
                desc_lines.append(f"Professeur : {prof}")
            if salle := lesson.get("salle"):
                desc_lines.append(f"Salle : {salle}")
            if lesson.get("is_modifie"):
                desc_lines.append("Cours modifié : Oui")
            if lesson.get("is_annule"):
                desc_lines.append("Cours annulé : Oui")
            if remplace := lesson.get("remplace"):
                desc_lines.append(f"Remplace : {remplace}")

            description = "\n".join(desc_lines) if desc_lines else None
            location = lesson.get("salle") or None
            status = None if lesson.get("is_annule") else CalendarEventStatus.CONFIRMED
            uid = f"lesson_{lesson.get('id', '')}_{start.strftime('%Y%m%d%H%M')}"

            return CalendarEvent(
                start=start,
                end=end,
                summary=summary,
                description=description,
                location=location,
                status=status,
                uid=uid,
            )
        except Exception:
            LOGGER.exception("Error building calendar event for lesson: %s", lesson)
            return None

    def _get_calendar_events(self) -> list[CalendarEvent]:
        """Return all calendar events sorted by start date."""
        events: list[CalendarEvent] = []
        lessons = self._get_raw_lessons()
        for lesson in lessons:
            if event := self._build_event(lesson):
                events.append(event)

        lessons_by_day: dict[datetime, list[dict[str, Any]]] = {}
        for lesson in lessons:
            if lesson.get("is_annule"):
                continue
            start_raw = lesson.get("start")
            if isinstance(start_raw, str):
                start_raw = datetime.fromisoformat(start_raw)
            if not isinstance(start_raw, datetime):
                continue
            day = dt_util.as_local(start_raw).replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )
            lessons_by_day.setdefault(day, []).append(lesson)

        for day, day_lessons in lessons_by_day.items():
            morning_end: datetime | None = None
            afternoon_start: datetime | None = None
            for lesson in day_lessons:
                if not lesson.get("is_morning") and not lesson.get("is_afternoon"):
                    continue

                start_raw = lesson.get("start")
                end_raw = lesson.get("end")
                if isinstance(start_raw, str):
                    start_raw = datetime.fromisoformat(start_raw)
                if isinstance(end_raw, str):
                    end_raw = datetime.fromisoformat(end_raw)
                if not isinstance(start_raw, datetime) or not isinstance(
                    end_raw, datetime
                ):
                    continue

                start = dt_util.as_local(start_raw)
                end = dt_util.as_local(end_raw)
                if lesson.get("is_morning") and (
                    morning_end is None or end > morning_end
                ):
                    morning_end = end
                if lesson.get("is_afternoon") and (
                    afternoon_start is None or start < afternoon_start
                ):
                    afternoon_start = start

            if (
                morning_end is not None
                and afternoon_start is not None
                and morning_end < afternoon_start
            ):
                events.append(
                    CalendarEvent(
                        start=morning_end,
                        end=afternoon_start,
                        summary="Pause déjeuner",
                        status=CalendarEventStatus.CONFIRMED,
                        uid=f"lunch_{day.strftime('%Y%m%d')}",
                    )
                )

        events.sort(key=lambda ev: ev.start_datetime_local)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        events = self._get_calendar_events()
        if not events:
            return None

        now = dt_util.now()
        # Active event (ongoing non-cancelled class)
        for ev in events:
            if (
                not ev.summary.startswith("[ANNULÉ]")
                and ev.summary != "Pause déjeuner"
                and ev.start_datetime_local <= now < ev.end_datetime_local
            ):
                return ev

        # Next upcoming confirmed event
        for ev in events:
            if (
                not ev.summary.startswith("[ANNULÉ]")
                and ev.summary != "Pause déjeuner"
                and ev.start_datetime_local >= now
            ):
                return ev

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
