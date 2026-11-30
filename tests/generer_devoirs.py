#!/usr/bin/env python3

# Copyright (c) 2024-2026
# SPDX-License-Identifier: MIT

"""
Génère un fichier de devoirs au format get_homeworks, pour la semaine en cours et les 2 semaines suivantes, à partir d'un fichier source.

Utilité : produire des données de test réalistes mais anonymisées pour le
développement de l'intégration (devoirs à faire sur 3 semaines), sans exposer
de vrais noms de professeurs, le vrai contenu des devoirs ni les dates réelles
de l'élève.

Comportement :

- Les dates sont recalées sur la semaine de référence (aujourd'hui par défaut).
- Les semaines de la source servent de modèle, cycliquement (semaine 1 -> S+0,
  semaine 2 -> S+1, semaine 3 -> S+2), en conservant jour de la semaine.
- Les noms des professeurs sont remplacés par "Professeur 01", "Professeur 02"...
  (le même professeur garde le même pseudonyme dans tout le fichier).
- Le contenu des devoirs (et des séances) est remplacé par un texte générique.
- Les identifiants de devoirs (idDevoir) sont recréés séquentiellement
  (1, 2, 3...) de façon cohérente entre le fichier agrégé et les fichiers par
  date, de sorte que l'association devoir <-> matière reste valable.

Entrée attendue : le JSON de la réponse API `get_homeworks`, avec une clé `data`
contenant un dictionnaire {date: [devoirs]}. L'enveloppe
`{"stdout": "<json get_homeworks>"}` (sortie de capture de l'API) est aussi
acceptée.

Le script repère aussi, dans le dossier de sortie, les fichiers
`<id>_get_homeworks_by_date_<date>.json` correspondant aux dates de la source
et les régénère de façon cohérente (dates décalées, professeurs pseudonymisés,
contenus anonymisés) ; à défaut, il en synthétise des versions minimales à
partir du fichier agrégé.

Sortie :

- JSON valide au format de la réponse API (`code`, `token`, `host`, `data`),
  écrit par défaut à côté du fichier source sous le nom
  `<source>_anonymise_<lundi>.json`.
- Avec `--par-date <dossier>` : les fichiers par date, au format de la réponse
  API `get_homeworks_by_date` (`data.date`, `data.matieres`), écrits sous les
  noms attendus par le mode fake de l'intégration
  (`<id>_get_homeworks_by_date_<date>.json`) dans le dossier indiqué. Les
  fichiers existants ne sont jamais écrasés.

Usage :
    python generer_devoirs.py 2232_get_homeworks.json
    python generer_devoirs.py 2232_get_homeworks.json -o devoirs.json --date 2026-11-24
    python generer_devoirs.py 2232_get_homeworks.json --par-date tests/jsonfiles
"""

import argparse
import base64
import json
import uuid
from datetime import date, timedelta
from pathlib import Path

DATE_FMT = "%Y-%m-%d"  # Format des champs de date dans l'API get_homeworks
NB_SEMAINES = 3  # semaine en cours + 2 semaines suivantes

# Contenu de devoir générique, encodé en base64 comme dans l'API réelle.
CONTENU_ANONYME = base64.b64encode(
    "<p>Contenu de devoir anonymisé</p>".encode()
).decode("ascii")


def charger_source(chemin):
    """Charge et normalise le fichier source.

    Accepte soit le JSON brut de la réponse `get_homeworks` (clé `data`),
    soit une enveloppe `{"stdout": "<json>"}` (sortie capturée de l'API).

    :param chemin: chemin du fichier JSON source.
    :return: l'objet source complet, avec sa clé `data`.
    :raises ValueError: si aucune clé `data` ne peut être obtenue.
    """
    with Path.open(chemin, encoding="utf-8") as f:
        obj = json.load(f)
    # Accepte aussi l'enveloppe {"stdout": "<json>", ...} si elle est présente
    if "data" not in obj and isinstance(obj.get("stdout"), str):
        obj = json.loads(obj["stdout"])
    if "data" not in obj:
        raise ValueError("Clé 'data' introuvable dans le fichier source.")
    return obj


def lundi_de(d: date) -> date:
    """Renvoie le lundi de la semaine contenant la date donnée."""
    return d - timedelta(days=d.weekday())


def parse_date(s: str) -> date:
    """Convertit une date API (`AAAA-MM-JJ`) en date."""
    return date.fromisoformat(s)


def semaines_source(dates_devoirs: list[date]) -> list[date]:
    """Lundis des semaines présentes dans la source, triés."""
    return sorted({lundi_de(d) for d in dates_devoirs})


def pseudonymes(noms_profs: set[str]) -> dict[str, str]:
    """Associe chaque nom de professeur réel à un pseudonyme stable.

    Les professeurs sont triés alphabétiquement puis numérotés à partir de 1
    ("Professeur 01", "Professeur 02", ...), ce qui garantit qu'un même nom
    reçoit toujours le même pseudonyme, indépendamment de l'ordre des devoirs.

    :param noms_profs: ensemble des noms réels trouvés dans la source.
    :return: dict {nom réel -> pseudonyme}.
    """
    noms = sorted(n for n in noms_profs if n.strip())
    return {nom: f"Professeur {i:02d}" for i, nom in enumerate(noms, start=1)}


def anonymiser_contenu(contenu: str) -> str:
    """Remplace un contenu (base64) par un contenu générique ; préserve le vide."""
    return CONTENU_ANONYME if contenu else ""


def planifier(
    dates_source: list[date], date_ref: date
) -> dict[date, tuple[date, timedelta]]:
    """Construit le plan de re-calage des dates sur `NB_SEMAINES` semaines.

    Les semaines présentes dans la source servent de modèle cycliquement pour
    les semaines cibles (S+0 à S+NB_SEMAINES-1). Chaque date source de la
    semaine modèle est décalée d'autant de jours que sépare le lundi modèle du
    lundi cible : le jour de la semaine est donc conservé.

    :param dates_source: dates présentes dans la source.
    :param date_ref: date de référence ; sa semaine fournit le lundi de S+0.
    :return: dict {date source -> (date cible, décalage en jours)}.
    :raises ValueError: si la source ne contient aucune date.
    """
    lundis = semaines_source(dates_source)
    if not lundis:
        raise ValueError("Aucune date de devoir trouvée dans la source.")

    lundi_cible = lundi_de(date_ref)
    plan: dict[date, tuple[date, timedelta]] = {}
    for i in range(NB_SEMAINES):
        lundi_modele = lundis[i % len(lundis)]
        decalage = timedelta(
            days=(lundi_cible + timedelta(weeks=i) - lundi_modele).days
        )
        for d in dates_source:
            if lundi_de(d) == lundi_modele:
                plan[d] = (d + decalage, decalage)
    return plan


def renumeroter_devoirs(
    source, plan: dict[date, tuple[date, timedelta]]
) -> dict[int, int]:
    """Recrée les identifiants de devoirs de façon cohérente.

    Les devoirs sont triés par date source puis ancien identifiant, et reçoivent
    des identifiants séquentiels (1, 2, 3...). Le mapping {ancien -> nouveau}
    garantit que le fichier agrégé (clé `idDevoir`) et les fichiers par date
    (clés `id` des matières et `idDevoir` du `aFaire`) restent associables.

    :param source: objet source tel que renvoyé par :func:`charger_source`.
    :param plan: plan de re-calage renvoyé par :func:`planifier`.
    :return: dict {ancien id -> nouveau id}.
    """
    mapping: dict[int, int] = {}
    prochain_id = 1
    for date_src in sorted(plan):
        for devoir in sorted(
            source["data"][date_src.isoformat()], key=lambda d: d["idDevoir"]
        ):
            mapping[devoir["idDevoir"]] = prochain_id
            prochain_id += 1
    return mapping


def date_donne_le(devoir: dict, decalage: timedelta) -> str:
    """Renvoie la date `donneLe` du devoir, décalée (ou chaîne vide)."""
    donne_le = devoir.get("donneLe") or ""
    if not donne_le:
        return ""
    return (parse_date(donne_le) + decalage).strftime(DATE_FMT)


def generer_agrege(
    source, plan: dict[date, tuple[date, timedelta]], mapping: dict[int, int]
) -> dict:
    """Construit le fichier agrégé anonymisé sur `NB_SEMAINES` semaines.

    Les devoirs de chaque semaine modèle sont copiés avec leurs dates décalées
    (date de remise comme date `donneLe`) et leurs identifiants renumérotés.

    :param source: objet source tel que renvoyé par :func:`charger_source`.
    :param plan: plan de re-calage renvoyé par :func:`planifier`.
    :param mapping: mapping des identifiants renvoyé par :func:`renumeroter_devoirs`.
    :return: dict au format de la réponse API (`code`, `token`, `host`, `data`),
        dates triées et devoirs triés par identifiant.
    """
    nouvelle_data: dict[str, list] = {}
    for date_src, (date_cible, decalage) in sorted(plan.items()):
        devoirs = []
        for devoir in source["data"][date_src.isoformat()]:
            nouveau = dict(devoir)
            nouveau["idDevoir"] = mapping[devoir["idDevoir"]]
            nouveau["donneLe"] = date_donne_le(devoir, decalage)
            devoirs.append(nouveau)
        nouvelle_data[date_cible.isoformat()] = sorted(
            devoirs, key=lambda d: d["idDevoir"]
        )
    return {
        "code": 200,
        "token": str(uuid.uuid4()),
        "host": source.get("host", "HTTP"),
        "data": nouvelle_data,
    }


def synthetiser_par_date(
    source, date_src: date, date_cible: date, mapping: dict[int, int]
) -> dict:
    """Construit une réponse `get_homeworks_by_date` minimale, sans fichier source.

    Utilisée quand aucun fichier par date n'existe pour une date source : les
    matières sont reconstruites à partir des devoirs du fichier agrégé.

    :param source: objet source tel que renvoyé par :func:`charger_source`.
    :param date_src: date source.
    :param date_cible: date cible (celle du fichier généré).
    :param mapping: mapping des identifiants renvoyé par :func:`renumeroter_devoirs`.
    :return: dict au format de la réponse API `get_homeworks_by_date`.
    """
    matieres = []
    for devoir in source["data"][date_src.isoformat()]:
        matieres.append(
            {
                "matiere": devoir["matiere"],
                "codeMatiere": devoir["codeMatiere"],
                "id": mapping[devoir["idDevoir"]],
                "interrogation": devoir["interrogation"],
                "aFaire": {
                    "idDevoir": mapping[devoir["idDevoir"]],
                    "contenu": CONTENU_ANONYME,
                    "rendreEnLigne": devoir["rendreEnLigne"],
                    "donneLe": devoir.get("donneLe", ""),
                    "effectue": devoir["effectue"],
                    "documents": [],
                    "tags": devoir["tags"],
                },
            }
        )
    return {
        "code": 200,
        "token": str(uuid.uuid4()),
        "host": source.get("host", "HTTP"),
        "data": {"date": date_cible.isoformat(), "matieres": matieres},
    }


def transformer_par_date(
    source_par_date: dict,
    date_cible: date,
    decalage: timedelta,
    mapping: dict[int, int],
    pseudos: dict[str, str],
) -> dict:
    """Régénère un fichier `get_homeworks_by_date` existant, de façon anonymisée.

    La date est recalée, les professeurs pseudonymisés, les contenus
    (devoir et contenuDeSeance) remplacés par un texte générique, les
    identifiants renumérotés et les dates `donneLe` décalées.

    :param source_par_date: fichier `get_homeworks_by_date` chargé.
    :param date_cible: date cible (celle du fichier généré).
    :param decalage: décalage en jours à appliquer aux dates `donneLe`.
    :param mapping: mapping des identifiants renvoyé par :func:`renumeroter_devoirs`.
    :param pseudos: mapping des pseudonymes renvoyé par :func:`pseudonymes`.
    :return: dict au format de la réponse API `get_homeworks_by_date`.
    :raises ValueError: si le fichier source n'a pas de clé `data`.
    """
    if "data" not in source_par_date:
        raise ValueError("Clé 'data' introuvable dans un fichier par date.")

    objet = dict(source_par_date)
    objet["token"] = str(uuid.uuid4())
    donnees = dict(source_par_date["data"])
    donnees["date"] = date_cible.isoformat()

    matieres = []
    for matiere in donnees["matieres"]:
        matiere = dict(matiere)
        nom = matiere.get("nomProf", "").strip()
        if nom:
            matiere["nomProf"] = pseudos.get(nom, "")
        nouveau_id = mapping.get(matiere["id"])
        if nouveau_id is not None:
            matiere["id"] = nouveau_id

        a_faire = matiere.get("aFaire")
        if isinstance(a_faire, dict):
            a_faire = dict(a_faire)
            id_devoir = a_faire.get("idDevoir")
            if isinstance(id_devoir, int):
                nouveau_id = mapping.get(id_devoir)
                if nouveau_id is not None:
                    a_faire["idDevoir"] = nouveau_id
            if a_faire.get("donneLe"):
                a_faire["donneLe"] = (
                    parse_date(a_faire["donneLe"]) + decalage
                ).strftime(DATE_FMT)
            a_faire["contenu"] = anonymiser_contenu(a_faire.get("contenu", ""))
            contenu_de_seance = a_faire.get("contenuDeSeance")
            if isinstance(contenu_de_seance, dict) and contenu_de_seance.get("contenu"):
                contenu_de_seance = dict(contenu_de_seance)
                contenu_de_seance["contenu"] = anonymiser_contenu(
                    contenu_de_seance["contenu"]
                )
                a_faire["contenuDeSeance"] = contenu_de_seance
            matiere["aFaire"] = a_faire

        matieres.append(matiere)
    donnees["matieres"] = matieres
    objet["data"] = donnees
    return objet


def main() -> None:
    """Point d'entrée CLI : analyse les arguments, génère les devoirs et
    écrit le ou les fichiers de sortie.

    Options :
        source          fichier JSON source (format get_homeworks).
        -o, --sortie    fichier de sortie agrégé
                        (défaut : <source>_anonymise_<lundi>.json).
        --date          date de référence AAAA-MM-JJ (défaut : aujourd'hui).
        --par-date DIR  écrit aussi, dans le dossier DIR, un fichier par date
                        (format get_homeworks_by_date) portant le nom attendu
                        par le mode fake de l'intégration
                        (`<id>_get_homeworks_by_date_<date>.json`). Les
                        fichiers par date de la source sont cherchés dans DIR
                        ; les fichiers existants ne sont jamais écrasés.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source", help="Fichier JSON source (format get_homeworks)")
    parser.add_argument(
        "-o",
        "--sortie",
        help="Fichier de sortie agrégé (défaut : <source>_anonymise_<lundi>.json)",
    )
    parser.add_argument(
        "--date", help="Date de référence AAAA-MM-JJ (défaut : aujourd'hui)"
    )
    parser.add_argument(
        "--par-date",
        metavar="DIR",
        help="Dossier où écrire aussi les fichiers par date (get_homeworks_by_date)",
    )
    args = parser.parse_args()

    date_ref = date.fromisoformat(args.date) if args.date else date.today()
    chemin_source = Path(args.source)
    source = charger_source(chemin_source)

    dates_source = [parse_date(d) for d in source["data"].keys()]
    plan = planifier(dates_source, date_ref)
    mapping = renumeroter_devoirs(source, plan)

    prefixe = chemin_source.stem.split("_get_homeworks")[0] or chemin_source.stem

    # Pseudonymes des professeurs (collectés dans les fichiers par date).
    noms_profs: set[str] = set()
    if args.par_date:
        for date_src in plan:
            fichier = (
                Path(args.par_date)
                / f"{prefixe}_get_homeworks_by_date_{date_src.isoformat()}.json"
            )
            if fichier.is_file():
                source_par_date = charger_source(fichier)
                noms_profs.update(
                    m["nomProf"].strip()
                    for m in source_par_date["data"]["matieres"]
                    if m.get("nomProf", "").strip()
                )
    pseudos = pseudonymes(noms_profs)

    devoirs = generer_agrege(source, plan, mapping)

    sortie = (
        Path(args.sortie)
        if args.sortie
        else chemin_source.with_name(
            f"{chemin_source.stem}_anonymise_{lundi_de(date_ref).isoformat()}.json"
        )
    )
    with Path.open(sortie, "w", encoding="utf-8") as f:
        json.dump(devoirs, f, ensure_ascii=False, indent=4)

    nb_devoirs = sum(len(v) for v in devoirs["data"].values())
    print(f"Fichier écrit : {sortie}")
    print(f"Nombre de devoirs : {nb_devoirs} sur {len(devoirs['data'])} dates")
    print(f"Semaines : du {lundi_de(date_ref)} sur {NB_SEMAINES} semaines")

    if args.par_date:
        dossier = Path(args.par_date)
        dossier.mkdir(parents=True, exist_ok=True)
        for date_src, (date_cible, decalage) in sorted(plan.items()):
            chemin = (
                dossier
                / f"{prefixe}_get_homeworks_by_date_{date_cible.isoformat()}.json"
            )
            if chemin.is_file():
                print(f"Ignoré (existe déjà) : {chemin}")
                continue
            fichier_source = (
                dossier / f"{prefixe}_get_homeworks_by_date_{date_src.isoformat()}.json"
            )
            if fichier_source.is_file():
                objet = transformer_par_date(
                    charger_source(fichier_source),
                    date_cible,
                    decalage,
                    mapping,
                    pseudos,
                )
            else:
                objet = synthetiser_par_date(source, date_src, date_cible, mapping)
            with Path.open(chemin, "w", encoding="utf-8") as f:
                json.dump(objet, f, ensure_ascii=False, indent=4)
            print(f"Fichier écrit : {chemin}")


if __name__ == "__main__":
    main()
