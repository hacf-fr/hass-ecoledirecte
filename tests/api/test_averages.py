# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""Unit tests for discipline and general average fallback calculations."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.ecole_directe.api.client import (
    EDApiClient,
    EDEleve,
    calculate_annual_average,
    calculate_disciplines_averages,
    calculate_moyenne_generale,
    get_disciplines_periode,
    get_periodes_moyennes_from_data,
)
from custom_components.ecole_directe.sensor.discipline import (
    ENTITY_DESCRIPTIONS as DISCIPLINE_DESCRIPTIONS,
)
from custom_components.ecole_directe.sensor.discipline import EDDisciplineSensor
from custom_components.ecole_directe.sensor.moyenne_generale import (
    ENTITY_DESCRIPTIONS as MOYENNE_GENERALE_DESCRIPTIONS,
)
from custom_components.ecole_directe.sensor.moyenne_generale import (
    EDMoyenneGeneraleSensor,
)

FIXTURE_2232_PATH = (
    Path(__file__).resolve().parent.parent
    / "jsonfiles"
    / "2232_get_grades_evaluations.json"
)


def _make_grade(
    *,
    code_periode: str = "A001",
    code_matiere: str = "MATHS",
    libelle_matiere: str = "MATHEMATIQUES",
    code_sous_matiere: str = "",
    valeur: str = "15",
    note_sur: str = "20",
    coef: str = "1",
    moyenne_classe: str = "",
    en_lettre: bool = False,
    non_significatif: bool = False,
    date: str = "2025-10-10",
    date_saisie: str = "2025-10-11",
) -> dict[str, Any]:
    """Build a raw Ecole Directe grade payload."""
    return {
        "devoir": "Devoir",
        "codePeriode": code_periode,
        "codeMatiere": code_matiere,
        "libelleMatiere": libelle_matiere,
        "codeSousMatiere": code_sous_matiere,
        "enLettre": en_lettre,
        "date": date,
        "dateSaisie": date_saisie,
        "coef": coef,
        "noteSur": note_sur,
        "valeur": valeur,
        "nonSignificatif": non_significatif,
        "moyenneClasse": moyenne_classe,
        "elementsProgramme": [],
    }


def _make_periode(
    *,
    code_periode: str = "A001",
    date_debut: str = "2025-09-02",
    date_fin: str = "2025-11-30",
    annuel: bool = False,
    ensemble_matieres: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a raw Ecole Directe period payload."""
    periode: dict[str, Any] = {
        "idPeriode": code_periode,
        "codePeriode": code_periode,
        "periode": f"Période {code_periode}",
        "annuel": annuel,
        "dateDebut": date_debut,
        "dateFin": date_fin,
        "examenBlanc": False,
        "cloture": False,
    }
    if ensemble_matieres is not None:
        periode["ensembleMatieres"] = ensemble_matieres
    return periode


@pytest.mark.unit
def test_calculate_disciplines_preserves_existing_api_values() -> None:
    """API-provided discipline averages (including '0') must never be overwritten."""
    periode = _make_periode()
    api_disciplines = [
        {
            "code": "maths",
            "nom": "mathematiques",
            "moyenne": "14.5",
            "moyenneClasse": "12.0",
            "moyenneMin": "5",
            "moyenneMax": "19",
            "appreciations": "Bon travail",
        },
        {
            "code": "franc",
            "nom": "francais",
            "moyenne": "0",
            "moyenneClasse": "",
            "moyenneMin": "",
            "moyenneMax": "",
            "appreciations": "",
        },
    ]
    notes = [
        _make_grade(code_matiere="MATHS", valeur="18", moyenne_classe="16"),
        _make_grade(
            code_matiere="FRANC",
            libelle_matiere="FRANCAIS",
            valeur="15",
            moyenne_classe="11.5",
        ),
    ]

    result = calculate_disciplines_averages(api_disciplines, periode, notes)

    assert result[0]["moyenne"] == "14.5"
    assert result[0]["moyenneClasse"] == "12.0"
    assert result[0]["calculee"] is False
    assert result[1]["moyenne"] == "0"
    assert result[1]["moyenneClasse"] == "11.50"
    assert result[1]["calculee"] is False


@pytest.mark.unit
def test_calculate_disciplines_normalizes_scales_and_weights() -> None:
    """Grades on different scales and coefficients are normalized to moyenneSur."""
    periode = _make_periode()
    api_disciplines = [
        {
            "code": "maths",
            "nom": "mathematiques",
            "moyenne": "",
            "moyenneClasse": "",
            "moyenneMin": "",
            "moyenneMax": "",
            "appreciations": "",
        },
    ]
    notes = [
        # (8.5 / 10) * 20 = 17.0, coef 0.5 -> 8.5
        _make_grade(
            code_matiere="MATHS",
            valeur="8,5",
            note_sur="10",
            coef="0.5",
            moyenne_classe="6,5",
        ),
        # (13.5 / 15) * 20 = 18.0, coef 1 -> 18.0
        _make_grade(
            code_matiere="MATHS",
            valeur="13,5",
            note_sur="15",
            coef="1",
            moyenne_classe="12",
        ),
        # (10 / 20) * 20 = 10.0, coef 2 -> 20.0
        _make_grade(
            code_matiere="MATHS",
            valeur="10",
            note_sur="20",
            coef="2",
            moyenne_classe="11",
        ),
    ]

    # Student: (8.5 + 18.0 + 20.0) / 3.5 = 46.5 / 3.5 = 13.2857 -> "13.29"
    # Class: (13.0*0.5 + 16.0*1 + 11.0*2) / 3.5 = 44.5 / 3.5 = 12.7142 -> "12.71"
    result = calculate_disciplines_averages(api_disciplines, periode, notes)

    assert len(result) == 1
    assert result[0]["moyenne"] == "13.29"
    assert result[0]["moyenneClasse"] == "12.71"
    assert result[0]["calculee"] is True

    # Custom scale (moyenneSur=10)
    result_10 = calculate_disciplines_averages(
        api_disciplines, periode, notes, moyenne_sur=10.0
    )
    assert result_10[0]["moyenne"] == "6.64"
    assert result_10[0]["calculee"] is True


@pytest.mark.unit
def test_calculate_disciplines_filters_invalid_and_other_period_grades() -> None:
    """Non-significant, letter, competency-only, coef-0 and other-period notes are ignored."""
    periode = _make_periode(code_periode="A001")
    notes = [
        # Valid 0/20 grade -> must count
        _make_grade(code_periode="A001", code_matiere="MATHS", valeur="0", coef="1"),
        # Non-significant -> ignored
        _make_grade(
            code_periode="A001",
            code_matiere="MATHS",
            valeur="20",
            coef="1",
            non_significatif=True,
        ),
        # Letter / Absent -> ignored
        _make_grade(
            code_periode="A001",
            code_matiere="MATHS",
            valeur="Abs\u00a0",
            coef="1",
            en_lettre=True,
        ),
        # Non-numeric without enLettre -> ignored
        _make_grade(
            code_periode="A001",
            code_matiere="MATHS",
            valeur="Disp",
            coef="1",
        ),
        # Competency-only (noteSur=0) -> ignored
        _make_grade(
            code_periode="A001",
            code_matiere="A-PLA",
            libelle_matiere="ARTS PLASTIQUES",
            valeur="",
            note_sur="0",
            coef="0",
        ),
        # Zero coefficient -> ignored
        _make_grade(
            code_periode="A001",
            code_matiere="MATHS",
            valeur="19",
            note_sur="20",
            coef="0",
        ),
        # Different period -> ignored
        _make_grade(code_periode="A002", code_matiere="MATHS", valeur="20", coef="1"),
        # Missing codePeriode, matched via date inside A001 -> counts
        _make_grade(
            code_periode="",
            code_matiere="FRANC",
            libelle_matiere="FRANCAIS",
            valeur="14",
            coef="",
            date="2025-10-15",
        ),
        # Missing codePeriode, date outside A001 -> ignored
        _make_grade(
            code_periode="",
            code_matiere="FRANC",
            libelle_matiere="FRANCAIS",
            valeur="4",
            coef="1",
            date="2025-12-15",
        ),
    ]

    result = calculate_disciplines_averages([], periode, notes)
    by_code = {d["code"]: d for d in result}

    assert set(by_code.keys()) == {"maths", "franc"}
    assert by_code["maths"]["moyenne"] == "0.00"
    assert by_code["franc"]["moyenne"] == "14.00"


@pytest.mark.unit
def test_calculate_disciplines_aggregates_sub_disciplines_with_lsun() -> None:
    """Sub-discipline grades aggregate into parent discipline and resolve label via LSUN."""
    periode = _make_periode(code_periode="A001")
    lsun = {
        "A001": [
            {"codeMatiere": "HI-GE", "libelleMatiere": "HISTOIRE-GEOGRAPHIE"},
        ]
    }
    notes = [
        _make_grade(
            code_matiere="HI-GE",
            code_sous_matiere="HIST",
            libelle_matiere="Histoire",
            valeur="14",
        ),
        _make_grade(
            code_matiere="HI-GE",
            code_sous_matiere="GEO",
            libelle_matiere="Géographie",
            valeur="16",
        ),
    ]

    result = calculate_disciplines_averages([], periode, notes, lsun=lsun)

    assert len(result) == 1
    assert result[0]["code"] == "hi-ge"
    assert result[0]["nom"] == "histoire-geographie"
    assert result[0]["moyenne"] == "15.00"


@pytest.mark.unit
def test_calculate_disciplines_from_real_fixture() -> None:
    """Verify discipline and general average calculation against the 2232 test fixture."""
    raw = json.loads(FIXTURE_2232_PATH.read_text(encoding="utf-8"))
    data = raw["data"]
    periode_a001 = data["periodes"][0]
    api_disciplines = get_disciplines_periode(periode_a001)
    emptied_disciplines = [
        {**d, "moyenne": "", "moyenneClasse": ""} for d in api_disciplines
    ]

    computed_disciplines = calculate_disciplines_averages(
        emptied_disciplines,
        periode_a001,
        data["notes"],
        lsun=data.get("LSUN"),
    )
    by_code = {d["code"]: d for d in computed_disciplines}

    assert by_code["franc"]["moyenne"] == "11.50"
    assert by_code["franc"]["calculee"] is True
    assert by_code["hi-ge"]["moyenne"] == "17.00"
    assert by_code["maths"]["moyenne"] == "9.76"
    assert by_code["techn"]["moyenne"] == "18.00"
    assert by_code["techn"]["moyenneClasse"] == "14.87"
    assert by_code["agl1"]["moyenne"] == "14.00"
    assert by_code["ph-ch"]["moyenne"] == "15.00"
    assert by_code["svt"]["moyenne"] == ""
    assert by_code["svt"]["calculee"] is False
    assert by_code["a-pla"]["moyenne"] == ""
    assert by_code["a-pla"]["calculee"] is False
    assert by_code["edmus"]["moyenne"] == ""
    assert by_code["edmus"]["calculee"] is False

    computed_mg = calculate_moyenne_generale(
        {},
        computed_disciplines,
        periode_a001,
        parametrage=data.get("parametrage"),
    )
    assert computed_mg["moyenneGenerale"] == "14.21"
    assert computed_mg["dateCalcul"] != ""
    assert computed_mg["periode"] == "Période 1"
    assert computed_mg["calculee"] is True


@pytest.mark.unit
def test_calculate_moyenne_generale_preserves_api_value() -> None:
    """API-provided moyenneGenerale (including '0') must not be overwritten."""
    periode = _make_periode()
    disciplines = [{"code": "maths", "nom": "maths", "moyenne": "16.00"}]
    api_mg = {
        "moyenneGenerale": "0",
        "moyenneClasse": "12.5",
        "moyenneMin": "4",
        "moyenneMax": "18",
        "dateCalcul": "2025-10-20 10:00",
        "periode": "Période A001",
        "calculee": False,
    }

    result = calculate_moyenne_generale(api_mg, disciplines, periode)

    assert result == api_mg
    assert result["calculee"] is False
    assert result["periode"] == "Période A001"


@pytest.mark.unit
def test_calculate_moyenne_generale_simple_and_weighted() -> None:
    """Respects moyenneCoefMatiere setting and handles coef=0 and missing coef."""
    periode = _make_periode(
        ensemble_matieres={
            "disciplines": [
                {
                    "codeMatiere": "MATHS",
                    "discipline": "MATHEMATIQUES",
                    "coef": 4,
                    "groupeMatiere": False,
                    "codeSousMatiere": "",
                },
                {
                    "codeMatiere": "FRANC",
                    "discipline": "FRANCAIS",
                    "coef": 2,
                    "groupeMatiere": False,
                    "codeSousMatiere": "",
                },
                {
                    "codeMatiere": "OPT",
                    "discipline": "OPTION",
                    "coef": 0,
                    "groupeMatiere": False,
                    "codeSousMatiere": "",
                },
            ]
        }
    )
    disciplines = [
        {
            "code": "maths",
            "nom": "mathematiques",
            "moyenne": "16.00",
            "moyenneClasse": "12.00",
        },
        {
            "code": "franc",
            "nom": "francais",
            "moyenne": "10.00",
            "moyenneClasse": "15.00",
        },
        {
            "code": "opt",
            "nom": "option",
            "moyenne": "20.00",
            "moyenneClasse": "",
        },
        {
            "code": "svt",
            "nom": "svt",
            "moyenne": "",
            "moyenneClasse": "",
        },
    ]

    # Weighted: maths(16*4) + franc(10*2) / 6 = 14.00 (opt has coef 0)
    weighted = calculate_moyenne_generale(
        {},
        disciplines,
        periode,
        parametrage={"moyenneCoefMatiere": True},
    )
    assert weighted["moyenneGenerale"] == "14.00"
    # Class weighted: maths(12*4) + franc(15*2) / 6 = 13.00
    assert weighted["moyenneClasse"] == "13.00"
    assert weighted["moyenneMin"] == ""
    assert weighted["moyenneMax"] == ""
    assert weighted["dateCalcul"] != ""

    # Unweighted (moyenneCoefMatiere=False): (16 + 10 + 20) / 3 = 15.33
    unweighted = calculate_moyenne_generale(
        {},
        disciplines,
        periode,
        parametrage={"moyenneCoefMatiere": False},
    )
    assert unweighted["moyenneGenerale"] == "15.33"
    assert unweighted["moyenneClasse"] == "13.50"


@pytest.mark.unit
def test_calculate_moyenne_generale_returns_unchanged_without_grades() -> None:
    """When no discipline has a numeric average, moyenne_generale stays unchanged."""
    periode = _make_periode()
    empty_disciplines = [{"code": "maths", "nom": "maths", "moyenne": ""}]

    assert calculate_moyenne_generale({}, empty_disciplines, periode) == {}

    partial = {
        "moyenneGenerale": "",
        "moyenneClasse": "",
        "moyenneMin": "",
        "moyenneMax": "",
        "dateCalcul": "",
    }
    assert calculate_moyenne_generale(partial, empty_disciplines, periode) == partial


@pytest.mark.unit
def test_get_disciplines_periode_handles_none_values() -> None:
    """get_disciplines_periode must handle null/None fields without raising."""
    periode = _make_periode(
        ensemble_matieres={
            "disciplines": [
                {
                    "codeMatiere": "MATHS",
                    "codeSousMatiere": None,
                    "discipline": "MATHEMATIQUES",
                    "moyenne": None,
                    "moyenneClasse": None,
                    "moyenneMin": None,
                    "moyenneMax": None,
                    "groupeMatiere": False,
                },
                {
                    "codeMatiere": "",
                    "codeSousMatiere": "",
                    "discipline": "Groupe Sciences",
                    "moyenne": "12",
                    "groupeMatiere": True,
                },
                {
                    "codeMatiere": "MATHS",
                    "codeSousMatiere": "GEOM",
                    "discipline": "Géométrie",
                    "moyenne": "14",
                    "groupeMatiere": False,
                },
            ]
        }
    )

    disciplines = get_disciplines_periode(periode)

    assert len(disciplines) == 1
    assert disciplines[0]["code"] == "maths"
    assert disciplines[0]["nom"] == "mathematiques"
    assert disciplines[0]["moyenne"] == ""
    assert disciplines[0]["moyenneClasse"] == ""


@pytest.mark.unit
async def test_get_grades_evaluations_calculates_missing_active_period_averages(
    tmp_path: Path,
) -> None:
    """get_grades_evaluations calculates discipline and general averages and syncs periodes."""
    hass = MagicMock()
    hass.config.config_dir = str(tmp_path)

    client = EDApiClient("user", "pass", hass)
    client.ed_client = MagicMock()

    eleve = EDEleve(
        modules=["NOTES"],
        eleve_id="2232",
        first_name="Benjamin",
        last_name="No Name",
    )

    api_payload = {
        "code": 200,
        "data": {
            "periodes": [
                _make_periode(
                    code_periode="A001",
                    date_debut="2025-09-02",
                    date_fin="2025-11-30",
                    ensemble_matieres={
                        "dateCalcul": "",
                        "moyenneGenerale": "",
                        "moyenneClasse": "",
                        "moyenneMin": "",
                        "moyenneMax": "",
                        "disciplines": [
                            {
                                "codeMatiere": "MATHS",
                                "codeSousMatiere": "",
                                "discipline": "MATHEMATIQUES",
                                "moyenne": "",
                                "moyenneClasse": "",
                                "moyenneMin": "",
                                "moyenneMax": "",
                                "coef": 0,
                                "groupeMatiere": False,
                            },
                            {
                                "codeMatiere": "FRANC",
                                "codeSousMatiere": "",
                                "discipline": "FRANCAIS",
                                "moyenne": "",
                                "moyenneClasse": "",
                                "moyenneMin": "",
                                "moyenneMax": "",
                                "coef": 0,
                                "groupeMatiere": False,
                            },
                        ],
                    },
                ),
                _make_periode(
                    code_periode="A002",
                    date_debut="2025-12-01",
                    date_fin="2026-03-14",
                    ensemble_matieres={
                        "dateCalcul": "",
                        "moyenneGenerale": "",
                        "moyenneClasse": "",
                        "moyenneMin": "",
                        "moyenneMax": "",
                        "disciplines": [],
                    },
                ),
            ],
            "notes": [
                _make_grade(
                    code_periode="A001",
                    code_matiere="MATHS",
                    valeur="16",
                    note_sur="20",
                    coef="2",
                    moyenne_classe="12",
                ),
                _make_grade(
                    code_periode="A001",
                    code_matiere="MATHS",
                    valeur="10",
                    note_sur="20",
                    coef="1",
                    moyenne_classe="12",
                ),
                _make_grade(
                    code_periode="A001",
                    code_matiere="FRANC",
                    libelle_matiere="FRANCAIS",
                    valeur="12",
                    note_sur="20",
                    coef="1",
                    moyenne_classe="10",
                ),
                # Note in future period A002 must not affect A001
                _make_grade(
                    code_periode="A002",
                    code_matiere="FRANC",
                    libelle_matiere="FRANCAIS",
                    valeur="2",
                    note_sur="20",
                    coef="1",
                ),
            ],
            "parametrage": {
                "moyenneSur": 20,
                "moyenneCoefMatiere": False,
            },
        },
    }
    client.ed_client.get_grades_evaluations = AsyncMock(return_value=api_payload)

    with patch("custom_components.ecole_directe.api.client.datetime") as mock_dt:
        mock_dt.now.return_value = datetime.fromisoformat("2025-10-20 14:30:00")
        mock_dt.strptime.side_effect = datetime.strptime
        result = await client.get_grades_evaluations(eleve, "2025-2026")

    by_code = {d["code"]: d for d in result["disciplines"]}
    assert by_code["maths"]["moyenne"] == "14.00"
    assert by_code["maths"]["calculee"] is True
    assert by_code["franc"]["moyenne"] == "12.00"
    assert by_code["franc"]["calculee"] is True
    assert result["moyenne_generale"]["moyenneGenerale"] == "13.00"
    assert result["moyenne_generale"]["moyenneClasse"] == "11.00"
    assert result["moyenne_generale"]["dateCalcul"] == "2025-10-20 14:30"
    assert result["moyenne_generale"]["periode"] == "Période A001"
    assert result["moyenne_generale"]["calculee"] is True

    # Active period A001 synced in periodes, inactive A002 untouched
    periodes_by_code = {p["codePeriode"]: p for p in result["periodes"]}
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneGenerale"] == "13.00"
    assert periodes_by_code["A001"]["moyenne_generale"]["calculee"] is True
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneGenerale"] == ""
    assert periodes_by_code["A002"]["moyenne_generale"]["calculee"] is False


@pytest.mark.unit
async def test_get_grades_evaluations_no_active_period_leaves_averages_empty(
    tmp_path: Path,
) -> None:
    """Outside any active period, no fallback averages should be fabricated."""
    hass = MagicMock()
    hass.config.config_dir = str(tmp_path)

    client = EDApiClient("user", "pass", hass)
    client.ed_client = MagicMock()
    eleve = EDEleve(
        modules=["NOTES"],
        eleve_id="2232",
        first_name="Benjamin",
        last_name="No Name",
    )

    api_payload = {
        "code": 200,
        "data": {
            "periodes": [
                _make_periode(
                    code_periode="A001",
                    date_debut="2025-09-02",
                    date_fin="2025-11-30",
                ),
            ],
            "notes": [
                _make_grade(code_periode="A001", code_matiere="MATHS", valeur="16"),
            ],
        },
    }
    client.ed_client.get_grades_evaluations = AsyncMock(return_value=api_payload)

    with patch("custom_components.ecole_directe.api.client.datetime") as mock_dt:
        mock_dt.now.return_value = datetime.fromisoformat("2026-08-15 12:00:00")
        mock_dt.strptime.side_effect = datetime.strptime
        result = await client.get_grades_evaluations(eleve, "2025-2026")

    assert result["disciplines"] == []
    assert result["moyenne_generale"] == {}


@pytest.mark.unit
def test_moyenne_generale_and_discipline_sensors_update_dynamically(
    mock_eleve: EDEleve,
) -> None:
    """Sensors reflect live updates when coordinator data changes after initialization."""
    mock_coordinator = MagicMock()
    mock_coordinator.last_update_success = True
    mg_key = f"{mock_eleve.get_fullname_lower()}_moyenne_generale"
    disc_key = f"{mock_eleve.get_fullname_lower()}_mathematiques"
    discs_key = f"{mock_eleve.get_fullname_lower()}_disciplines"
    mock_coordinator.data = {
        "session": MagicMock(identifiant="test_user"),
        mg_key: {},
        discs_key: [],
        disc_key: {
            "code": "maths",
            "nom": "mathematiques",
            "moyenne": "",
            "moyenneClasse": "",
            "moyenneMin": "",
            "moyenneMax": "",
            "appreciations": "",
            "calculee": False,
        },
    }

    mg_sensor = EDMoyenneGeneraleSensor(
        coordinator=mock_coordinator,
        entity_description=MOYENNE_GENERALE_DESCRIPTIONS[0],
        eleve=mock_eleve,
    )
    disc_sensor = EDDisciplineSensor(
        coordinator=mock_coordinator,
        entity_description=DISCIPLINE_DESCRIPTIONS[0],
        eleve=mock_eleve,
        nom="mathematiques",
        note="",
    )

    assert mg_sensor.native_value == "unavailable"
    assert disc_sensor.native_value == ""
    assert disc_sensor.extra_state_attributes["Moyenne calculée"] is False

    # Simulate a coordinator refresh with newly calculated averages
    updated_discipline = {
        "code": "maths",
        "nom": "mathematiques",
        "moyenne": "15.50",
        "moyenneClasse": "12.25",
        "moyenneMin": "",
        "moyenneMax": "",
        "appreciations": "",
        "calculee": True,
    }
    mock_coordinator.data[disc_key] = updated_discipline
    mock_coordinator.data[discs_key] = [updated_discipline]
    mock_coordinator.data[mg_key] = {
        "moyenneGenerale": "15.50",
        "moyenneClasse": "12.25",
        "moyenneMin": "",
        "moyenneMax": "",
        "dateCalcul": "2025-10-20 14:30",
        "periode": "Période 1",
        "calculee": True,
    }

    assert mg_sensor.native_value == "15.50"
    assert mg_sensor.extra_state_attributes["Période"] == "Période 1"
    assert mg_sensor.extra_state_attributes["Moyenne classe"] == "12.25"
    assert mg_sensor.extra_state_attributes["Moyenne calculée"] is True
    assert mg_sensor.extra_state_attributes["Disciplines"] == [updated_discipline]
    assert disc_sensor.native_value == "15.50"
    assert disc_sensor.extra_state_attributes["Moyenne classe"] == "12.25"
    assert disc_sensor.extra_state_attributes["Moyenne calculée"] is True


@pytest.mark.unit
def test_calculate_annual_average_from_periods_excludes_mock_exams() -> None:
    """Annual average is computed from non-annual, non-examenBlanc periods."""
    periodes = [
        {
            "codePeriode": "A001",
            "nomPeriode": "1er Semestre",
            "annuel": False,
            "examenBlanc": False,
            "moyenne_generale": {
                "moyenneGenerale": "19.75",
                "moyenneClasse": "17.33",
                "moyenneMin": "12.85",
                "moyenneMax": "19.75",
                "calculee": False,
            },
        },
        {
            "codePeriode": "A002",
            "nomPeriode": "2ème Semestre",
            "annuel": False,
            "examenBlanc": False,
            "moyenne_generale": {
                "moyenneGenerale": "15.25",
                "moyenneClasse": "14.67",
                "moyenneMin": "10.00",
                "moyenneMax": "18.50",
                "calculee": False,
            },
        },
        {
            "codePeriode": "A003X001",
            "nomPeriode": "Examen Blanc",
            "annuel": False,
            "examenBlanc": True,
            "moyenne_generale": {
                "moyenneGenerale": "5.00",
                "moyenneClasse": "8.00",
                "calculee": False,
            },
        },
        {
            "codePeriode": "A999Z",
            "nomPeriode": "Année",
            "annuel": True,
            "examenBlanc": False,
            "moyenne_generale": {
                "moyenneGenerale": "",
                "moyenneClasse": "",
                "moyenneMin": "",
                "moyenneMax": "",
                "dateCalcul": "",
                "calculee": False,
            },
        },
    ]

    result = calculate_annual_average(periodes)
    annuel = result[-1]["moyenne_generale"]

    assert annuel["moyenneGenerale"] == "17.50"
    assert annuel["moyenneClasse"] == "16.00"
    assert annuel["periode"] == "Année"
    assert annuel["calculee"] is True
    assert annuel["dateCalcul"] != ""


@pytest.mark.unit
def test_calculate_annual_average_preserves_api_value_and_handles_empty() -> None:
    """Annual average is preserved if already provided by API and skipped if no periods have grades."""
    with_api_value = [
        {
            "codePeriode": "A001",
            "nomPeriode": "Période 1",
            "annuel": False,
            "examenBlanc": False,
            "moyenne_generale": {"moyenneGenerale": "18.00", "calculee": False},
        },
        {
            "codePeriode": "A999Z",
            "nomPeriode": "Année",
            "annuel": True,
            "examenBlanc": False,
            "moyenne_generale": {"moyenneGenerale": "14.00", "calculee": False},
        },
    ]
    res_preserved = calculate_annual_average(with_api_value)
    assert res_preserved[-1]["moyenne_generale"]["moyenneGenerale"] == "14.00"
    assert res_preserved[-1]["moyenne_generale"]["calculee"] is False

    no_grades = [
        {
            "codePeriode": "A001",
            "nomPeriode": "Période 1",
            "annuel": False,
            "examenBlanc": False,
            "moyenne_generale": {"moyenneGenerale": "", "calculee": False},
        },
        {
            "codePeriode": "A999Z",
            "nomPeriode": "Année",
            "annuel": True,
            "examenBlanc": False,
            "moyenne_generale": {"moyenneGenerale": "", "calculee": False},
        },
    ]
    res_empty = calculate_annual_average(no_grades)
    assert res_empty[-1]["moyenne_generale"]["moyenneGenerale"] == ""
    assert res_empty[-1]["moyenne_generale"]["calculee"] is False


@pytest.mark.unit
def test_get_periodes_places_annual_period_last() -> None:
    """Annual period is sorted after regular periods even with the same dateDebut."""
    raw = json.loads(FIXTURE_2232_PATH.read_text(encoding="utf-8"))
    periodes = get_periodes_moyennes_from_data(raw["data"])

    assert periodes[-1]["annuel"] is True
    assert periodes[-1]["codePeriode"] == "A999Z"


@pytest.mark.unit
async def test_get_grades_evaluations_calculates_past_active_and_annual_averages(
    tmp_path: Path,
) -> None:
    """When API omits general averages, past, active and annual periods are all computed."""
    hass = MagicMock()
    hass.config.config_dir = str(tmp_path)

    client = EDApiClient("user", "pass", hass)
    client.ed_client = MagicMock()
    eleve = EDEleve(
        modules=["NOTES"],
        eleve_id="2232",
        first_name="Benjamin",
        last_name="No Name",
    )

    api_payload = {
        "code": 200,
        "data": {
            "periodes": [
                _make_periode(
                    code_periode="A001",
                    date_debut="2025-09-02",
                    date_fin="2025-11-30",
                    ensemble_matieres={"moyenneGenerale": "", "disciplines": []},
                ),
                _make_periode(
                    code_periode="A002",
                    date_debut="2025-12-01",
                    date_fin="2026-03-14",
                    ensemble_matieres={"moyenneGenerale": "", "disciplines": []},
                ),
                _make_periode(
                    code_periode="A999Z",
                    date_debut="2025-09-02",
                    date_fin="2026-06-30",
                    annuel=True,
                    ensemble_matieres={"disciplines": []},
                ),
            ],
            "notes": [
                _make_grade(
                    code_periode="A001",
                    code_matiere="MATHS",
                    valeur="18",
                    moyenne_classe="14",
                ),
                _make_grade(
                    code_periode="A002",
                    code_matiere="MATHS",
                    valeur="12",
                    moyenne_classe="10",
                ),
            ],
            "parametrage": {"moyenneSur": 20, "moyenneCoefMatiere": False},
        },
    }
    client.ed_client.get_grades_evaluations = AsyncMock(return_value=api_payload)

    with patch("custom_components.ecole_directe.api.client.datetime") as mock_dt:
        mock_dt.now.return_value = datetime.fromisoformat("2026-01-15 10:00:00")
        mock_dt.strptime.side_effect = datetime.strptime
        result = await client.get_grades_evaluations(eleve, "2025-2026")

    periodes_by_code = {p["codePeriode"]: p for p in result["periodes"]}
    assert result["periodes"][-1]["codePeriode"] == "A999Z"
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneGenerale"] == "18.00"
    assert periodes_by_code["A001"]["moyenne_generale"]["calculee"] is True
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneGenerale"] == "12.00"
    assert periodes_by_code["A002"]["moyenne_generale"]["calculee"] is True
    assert periodes_by_code["A999Z"]["moyenne_generale"]["moyenneGenerale"] == "15.00"
    assert periodes_by_code["A999Z"]["moyenne_generale"]["moyenneClasse"] == "12.00"
    assert periodes_by_code["A999Z"]["moyenne_generale"]["calculee"] is True


@pytest.mark.unit
def test_calculate_moyenne_generale_recomputes_when_disabled_in_parametrage() -> None:
    """When parametrage.moyenneGenerale is False, obfuscated API values are ignored and recomputed."""
    periode = _make_periode()
    disciplines = [
        {
            "code": "franc",
            "nom": "francais",
            "moyenne": "19.00",
            "moyenneClasse": "15.76",
        },
        {
            "code": "hi-ge",
            "nom": "histoire-geographie",
            "moyenne": "20.00",
            "moyenneClasse": "16.24",
        },
    ]
    obfuscated_api_mg = {
        "moyenneGenerale": "7",
        "moyenneClasse": "10",
        "moyenneMin": "4",
        "moyenneMax": "11",
        "dateCalcul": "2026-12-04 21:05",
        "periode": "1er Semestre",
        "calculee": False,
    }
    parametrage = {"moyenneGenerale": False, "moyenneCoefMatiere": False}

    result = calculate_moyenne_generale(
        obfuscated_api_mg,
        disciplines,
        periode,
        parametrage=parametrage,
    )

    assert result["moyenneGenerale"] == "19.50"
    assert result["moyenneClasse"] == "16.00"
    assert result["moyenneMin"] == ""
    assert result["moyenneMax"] == ""
    assert result["dateCalcul"] == "2026-12-04 21:05"
    assert result["periode"] == "1er Semestre"
    assert result["calculee"] is True

    # If no discipline has grades yet, obfuscated API values must still be cleared
    empty_result = calculate_moyenne_generale(
        obfuscated_api_mg,
        [{"code": "franc", "nom": "francais", "moyenne": "", "moyenneClasse": ""}],
        periode,
        parametrage=parametrage,
    )
    assert empty_result["moyenneGenerale"] == ""
    assert empty_result["moyenneClasse"] == ""
    assert empty_result["moyenneMin"] == ""
    assert empty_result["moyenneMax"] == ""
    assert empty_result["calculee"] is False


@pytest.mark.unit
async def test_get_grades_evaluations_ignores_obfuscated_averages_when_disabled_by_school(
    tmp_path: Path,
) -> None:
    """When school disables moyenneGenerale, random API integers in active and future periods are replaced."""
    hass = MagicMock()
    hass.config.config_dir = str(tmp_path)

    client = EDApiClient("user", "pass", hass)
    client.ed_client = MagicMock()
    eleve = EDEleve(
        modules=["NOTES"],
        eleve_id="5810",
        first_name="Aurore",
        last_name="Vernade",
    )

    api_payload = {
        "code": 200,
        "data": {
            "periodes": [
                _make_periode(
                    code_periode="A001",
                    date_debut="2026-09-01",
                    date_fin="2027-01-13",
                    ensemble_matieres={
                        "dateCalcul": "2026-12-04 21:05",
                        "moyenneGenerale": "7",
                        "moyenneClasse": "10",
                        "moyenneMin": "4",
                        "moyenneMax": "11",
                        "disciplines": [
                            {
                                "codeMatiere": "FRANC",
                                "codeSousMatiere": "",
                                "discipline": "FRANCAIS",
                                "moyenne": "19",
                                "moyenneClasse": "15,76",
                                "moyenneMin": "9,29",
                                "moyenneMax": "19,43",
                                "coef": 1,
                                "groupeMatiere": False,
                            },
                            {
                                "codeMatiere": "HI-GE",
                                "codeSousMatiere": "",
                                "discipline": "HISTOIRE-GEOGRAPHIE",
                                "moyenne": "20",
                                "moyenneClasse": "16,24",
                                "moyenneMin": "9,74",
                                "moyenneMax": "20",
                                "coef": 1,
                                "groupeMatiere": False,
                            },
                        ],
                    },
                ),
                _make_periode(
                    code_periode="A002",
                    date_debut="2027-01-14",
                    date_fin="2027-06-02",
                    ensemble_matieres={
                        "dateCalcul": "",
                        "moyenneGenerale": "8",
                        "moyenneClasse": "12",
                        "moyenneMin": "5",
                        "moyenneMax": "14",
                        "disciplines": [],
                    },
                ),
                _make_periode(
                    code_periode="A999Z",
                    date_debut="2026-09-01",
                    date_fin="2027-06-02",
                    annuel=True,
                    ensemble_matieres={
                        "dateCalcul": "2026-12-04 21:05",
                        "moyenneGenerale": "",
                        "moyenneClasse": "",
                        "moyenneMin": "",
                        "moyenneMax": "",
                        "disciplines": [],
                    },
                ),
            ],
            "notes": [],
            "parametrage": {
                "moyenneSur": 20,
                "moyenneGenerale": False,
                "moyenneCoefMatiere": False,
            },
        },
    }
    client.ed_client.get_grades_evaluations = AsyncMock(return_value=api_payload)

    with patch("custom_components.ecole_directe.api.client.datetime") as mock_dt:
        mock_dt.now.return_value = datetime.fromisoformat("2026-12-04 22:00:00")
        mock_dt.strptime.side_effect = datetime.strptime
        result = await client.get_grades_evaluations(eleve, "2026-2027")

    assert result["moyenne_generale"]["moyenneGenerale"] == "19.50"
    assert result["moyenne_generale"]["moyenneClasse"] == "16.00"
    assert result["moyenne_generale"]["moyenneMin"] == ""
    assert result["moyenne_generale"]["moyenneMax"] == ""
    assert result["moyenne_generale"]["calculee"] is True

    periodes_by_code = {p["codePeriode"]: p for p in result["periodes"]}
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneGenerale"] == "19.50"
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneClasse"] == "16.00"
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneMin"] == ""
    assert periodes_by_code["A001"]["moyenne_generale"]["moyenneMax"] == ""
    assert periodes_by_code["A001"]["moyenne_generale"]["calculee"] is True

    # Future period A002 must not expose obfuscated random integers ("8", "12", "5", "14")
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneGenerale"] == ""
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneClasse"] == ""
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneMin"] == ""
    assert periodes_by_code["A002"]["moyenne_generale"]["moyenneMax"] == ""
    assert periodes_by_code["A002"]["moyenne_generale"]["calculee"] is False

    # Annual average A999Z must be computed only from real started periods (19.50), not polluted by A002's fake "8"
    assert periodes_by_code["A999Z"]["moyenne_generale"]["moyenneGenerale"] == "19.50"
    assert periodes_by_code["A999Z"]["moyenne_generale"]["moyenneClasse"] == "16.00"
    assert periodes_by_code["A999Z"]["moyenne_generale"]["calculee"] is True

