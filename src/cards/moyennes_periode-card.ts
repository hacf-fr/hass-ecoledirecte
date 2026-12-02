import BaseEDCard from "./base-card";

const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
);
const html = LitElement.prototype.html;
const css = LitElement.prototype.css;

class EDMoyennesPeriodeCard extends BaseEDCard {
  initCard() {
    this.items_attribute_key = "periodes";
    this.header_title = "Moyennes par période de ";
    this.no_data_message = "Aucune période disponible";
  }

  getFilteredPeriods() {
    return this.getItems().filter((periode) => {
      if (!periode) {
        return false;
      }
      if (!this.config.display_examens_blancs && periode.examenBlanc) {
        return false;
      }
      if (!this.config.display_annuel && periode.annuel) {
        return false;
      }
      return true;
    });
  }

  getPeriodRow(periode) {
    const mg = periode.moyenne_generale || {};
    const moyenneGenerale =
      mg.moyenneGenerale !== undefined && mg.moyenneGenerale !== null
        ? String(mg.moyenneGenerale).trim()
        : "";
    const hasAverage = moyenneGenerale.length > 0;
    const isCalculated = Boolean(hasAverage && mg.calculee);
    const icon = periode.examenBlanc
      ? "mdi:file-document-edit-outline"
      : "mdi:school";

    let subtitle = "Pas encore de notes";
    if (hasAverage) {
      const detailParts = [];
      if (this.config.display_class_min && mg.moyenneMin) {
        detailParts.push(`Min: ${mg.moyenneMin}`);
      }
      if (this.config.display_class_average && mg.moyenneClasse) {
        detailParts.push(`Classe: ${mg.moyenneClasse}`);
      }
      if (this.config.display_class_max && mg.moyenneMax) {
        detailParts.push(`Max: ${mg.moyenneMax}`);
      }
      subtitle =
        detailParts.length > 0
          ? detailParts.join(" | ")
          : isCalculated
            ? "Moyenne calculée"
            : "";
    }

    return html`
      <div class="period-row">
        <div class="period-icon">
          <ha-icon .icon=${icon}></ha-icon>
        </div>
        <div class="period-info">
          <div class="period-name">
            ${periode.nomPeriode || periode.codePeriode || ""}
          </div>
          ${subtitle
            ? html`<div class="period-details">${subtitle}</div>`
            : ""}
        </div>
        <div class="period-value">
          ${hasAverage
            ? html`<span class="${isCalculated ? "calculated-average" : ""}"
                >${moyenneGenerale}</span
              >`
            : html`<span>-</span>`}
        </div>
      </div>
    `;
  }

  getCardContent() {
    const stateObj = this.hass.states[this.config.entity];

    if (stateObj) {
      const periodes = this.getFilteredPeriods();
      const itemTemplates = [];

      if (periodes.length > 0) {
        const hasCalculated = periodes.some((periode) => {
          const mg = periode.moyenne_generale || {};
          return Boolean(
            mg.calculee &&
              mg.moyenneGenerale !== undefined &&
              mg.moyenneGenerale !== null &&
              String(mg.moyenneGenerale).trim().length > 0
          );
        });

        if (hasCalculated) {
          itemTemplates.push(
            html`<div class="averages-legend">
              <span class="calculated-average">En italique</span> : moyenne
              calculée à partir des notes via l'intégration, et non pas la
              moyenne officielle de l'établissement
            </div>`
          );
        }

        itemTemplates.push(
          html`<div class="periods-list">
            ${periodes.map((periode) => this.getPeriodRow(periode))}
          </div>`
        );
      } else {
        itemTemplates.push(this.noDataMessage());
      }

      return itemTemplates;
    }

    return [];
  }

  getDefaultConfig() {
    return {
      display_header: true,
      display_class_average: true,
      display_class_min: true,
      display_class_max: true,
      display_examens_blancs: true,
      display_annuel: true,
    };
  }

  static get styles() {
    return css`
      ${super.styles}
      .periods-list {
        display: flex;
        flex-direction: column;
        gap: 14px;
        padding: 12px 16px 16px 16px;
        font-weight: normal;
      }
      .period-row {
        display: flex;
        align-items: center;
        gap: 16px;
        padding: 0;
        font-weight: normal;
      }
      .period-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        padding: 0;
        color: var(--state-icon-color, #44739e);
        --mdc-icon-size: 24px;
      }
      .period-info {
        flex: 1;
        min-width: 0;
        padding: 0;
        font-weight: normal;
      }
      .period-name {
        padding: 0;
        font-size: 1em;
        font-weight: 400;
        color: var(--primary-text-color);
        line-height: 1.35;
      }
      .period-details {
        padding: 0;
        margin-top: 2px;
        font-size: 0.9em;
        font-weight: 400;
        color: var(--secondary-text-color, gray);
        line-height: 1.35;
      }
      .period-value {
        flex-shrink: 0;
        padding: 0;
        text-align: right;
        font-size: 1em;
        font-weight: 400;
        color: var(--primary-text-color);
      }
      .calculated-average {
        font-style: italic;
      }
      .averages-legend {
        font-size: 0.8em;
        font-weight: normal;
        color: var(--secondary-text-color, gray);
        padding: 6px 16px 4px 16px;
        text-align: right;
      }
    `;
  }

  static getStubConfig() {
    return {
      display_header: true,
      display_class_average: true,
      display_class_min: true,
      display_class_max: true,
      display_examens_blancs: true,
      display_annuel: true,
    };
  }

  static getConfigElement() {
    return document.createElement(
      "ecole_directe-moyennes_periode-card-editor"
    );
  }
}

customElements.define(
  "ecole_directe-moyennes_periode-card",
  EDMoyennesPeriodeCard
);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "ecole_directe-moyennes_periode-card",
  name: "Carte des moyennes par période pour Ecole Directe",
  description: "Affiche les moyennes par période pour Ecole Directe",
  documentationURL:
    "https://github.com/hacf-fr/hass-ecoledirecte/blob/main/docs/user/cartes.md#carte-moyennes-par-p%C3%A9riode-ecole_directe-moyennes_periode-card",
});
