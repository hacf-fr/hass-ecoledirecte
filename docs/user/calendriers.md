# Calendriers Ecole Directe

L'intégration crée des entités de calendrier Home Assistant pour consulter les
devoirs et l'emploi du temps de chaque élève. Elles sont mises à jour avec les
données de l'intégration, selon l'intervalle de mise à jour configuré.

## Disponibilité

Les calendriers sont créés uniquement pour les élèves concernés et selon les
modules disponibles sur leur compte :

| Calendrier | Module requis |
| --- | --- |
| Devoirs | `CAHIER_DE_TEXTES` |
| Emploi du temps | `EDT` |

L'option **Forcer les modules** permet aussi de récupérer l'emploi du temps
lorsque l'établissement a désactivé le module, si Ecole Directe fournit les
données. Les calendriers apparaissent dans Home Assistant parmi les entités de
type calendrier et sont rattachés à l'appareil de l'élève.

## Calendrier des devoirs

Chaque devoir est un événement sur toute la journée, à la date prévue. Le titre
indique la matière et, lorsqu'elle est disponible, la première ligne du résumé.
Il est préfixé par `[Fait]` si le devoir est marqué comme effectué ; sinon, par
`[Évaluation]` s'il s'agit d'une interrogation ou d'une évaluation.

La description de l'événement peut inclure la matière, le statut, le détail du
travail à faire et les noms des documents joints. Le calendrier affiche les
devoirs renvoyés par Ecole Directe.

## Calendrier de l'emploi du temps

Chaque cours apparaît à ses heures de début et de fin. L'événement affiche la
matière ou le nom du cours, et peut également contenir le professeur, la salle
et des informations sur une modification. La salle est aussi indiquée comme
lieu de l'événement lorsqu'elle est disponible.

Les cours annulés restent visibles avec le préfixe `[ANNULÉ]` et sont signalés
comme annulés dans leur description. Lorsque les données permettent d'identifier
les cours du matin et de l'après-midi, une entrée **Pause déjeuner** est ajoutée
entre les deux. L'emploi du temps correspond à la période récupérée par
l'intégration auprès d'Ecole Directe, qui commence au début de la semaine en
cours et couvre environ trois semaines.

## Afficher les calendriers

Retrouvez les entités dans **Paramètres > Appareils et services > Entités** en
recherchant le nom de l'élève ou « Devoirs » / « Emploi du temps ». Vous pouvez
ensuite les ajouter à une carte **Calendrier** dans un tableau de bord. Remplacez
les exemples d'identifiants ci-dessous par ceux affichés dans votre instance :

```yaml
type: calendar
initial_view: dayGridMonth
entities:
  - calendar.ed_lucas_dupont_devoirs
  - calendar.ed_lucas_dupont_emploi_du_temps
```
