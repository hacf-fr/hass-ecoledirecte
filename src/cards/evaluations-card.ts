import BaseEDCard from "./base-card";

const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
);
const html = LitElement.prototype.html;
const css = LitElement.prototype.css;

class EDEvaluationsCard extends BaseEDCard {
  currentPage = 0;
  _storedData = {};
  _fetchingKeys = {};
  _storeErrors = {};

  initCard() {
    this.items_attribute_key = "Evaluations";
    this.header_title = "Evaluations de ";
    this.no_data_message = "Pas d'évaluation à afficher";
  }

  getFormattedDate(date) {
    return new Date(date)
      .toLocaleDateString("fr-FR", {
        weekday: "short",
        day: "2-digit",
        month: "2-digit",
      })
      .replace(/^(.)/, (match) => match.toUpperCase());
  }

  getAcquisitionRow(acquisition, index) {
    return html`
      <tr class="acquisition-row acquisition-row-${index}">
        <td></td>
        <td colspan="2">
          <div class="acquisition-item">
            <span class="acquisition-description">
              <span class="acquisition-label">${acquisition.competence}</span>${acquisition.descriptif
                ? html`<span class="acquisition-detail">${acquisition.descriptif}</span>`
                : ""}
            </span>
            ${this.getAcquisitionIcon(acquisition)}
          </div>
        </td>
      </tr>
    `;
  }

  getAcquisitionIcon(acquisition) {
    const remappedEvaluations =
      this.config.mapping_evaluations[acquisition.valeur] || acquisition.valeur;
    let icon = "";
    if (remappedEvaluations === "Inconnu") {
      icon = "?";
    }
    if (remappedEvaluations === "-1") {
      icon = "A";
    }
    if (remappedEvaluations === "-2") {
      icon = "D";
    }
    if (remappedEvaluations === "-3") {
      icon = "N";
    }
    return html`
      <div class="acquisition-status">
        <span
          title="${acquisition.level || ''}"
          class="acquisition-icon acquisition-icon${remappedEvaluations}"
        >
          ${icon}
        </span>
      </div>
    `;
  }

  toggleEvaluation(evaluation) {
    const target = evaluation.currentTarget;
    const group = target.closest(".evaluation-group");
    if (group) {
      group.classList.toggle("open", target.checked);
    }
  }

  getEvaluationRow(evaluation, index) {
    let acquisitions = evaluation.elements_programme;
    let acquisitionIcons = [];
    let acquisitionsRows = [];
    let lesson_background_color = "grey";

    for (let i = 0; i < acquisitions.length; i++) {
      acquisitionIcons.push(this.getAcquisitionIcon(acquisitions[i]));
      acquisitionsRows.push(this.getAcquisitionRow(acquisitions[i], index));
    }

    return html`
      <tbody class="evaluation-group">
        <tr class="evaluation-row">
          <td class="evaluation-color">
            <span style="background-color:${lesson_background_color}"></span>
          </td>
          <td class="evaluation-description">
            <label for="evaluation-full-detail-${index}">
              <span class="evaluation-subject">${evaluation.matiere}</span>
            </label>
            <input type="checkbox" id="evaluation-full-detail-${index}" @change="${this.toggleEvaluation}" />
            ${this.config.display_comment
              ? html`<span class="evaluation-comment">${evaluation.devoir}</span>`
              : ""}
            ${this.config.display_date
              ? html`<span class="evaluation-date"
                  >${this.getFormattedDate(evaluation.date)}</span
                >`
              : ""}
          </td>
          <td class="evaluation-detail">${acquisitionIcons}</td>
        </tr>
        ${acquisitionsRows}
      </tbody>
    `;
  }

  getLegendHeader() {
    const stateObj = this.hass.states[this.config.entity];
    const levels = stateObj?.attributes?.level_mapping;
    if (!levels) {
      return html``;
    }

    return html`
      <div class="evaluation-legend">
        <span class="legend-item"><span class="acquisition-icon acquisition-icon4"></span> ${levels["4"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon3"></span> ${levels["3"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon2"></span> ${levels["2"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon1"></span> ${levels["1"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon-1">A</span> ${levels["-1"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon-2">D</span> ${levels["-2"]}</span>
        <span class="legend-item"><span class="acquisition-icon acquisition-icon-3">N</span> ${levels["-3"]}</span>
      </div>
    `;
  }

  getCardContent() {
    const stateObj = this.hass.states[this.config.entity];

    if (stateObj) {
      let evaluations = this.getItems();
      if (evaluations[0]?.stored_in_store) {
        const storeKey = evaluations[0].store_key;
        if (this._storedData[storeKey]) {
          evaluations = this._storedData[storeKey];
        } else {
          if (!this._fetchingKeys[storeKey] && !this._storeErrors[storeKey]) {
            this._fetchingKeys[storeKey] = true;
            this.hass
              .callWS({
                type: "ecole_directe/get_stored_data",
                key: storeKey,
              })
              .then((response) => {
                if (!Array.isArray(response.data)) {
                  throw new Error(
                    `No stored evaluations found for ${storeKey}`
                  );
                }
                this._storedData[storeKey] = response.data;
                this.requestUpdate();
              })
              .catch((error) => {
                console.error(
                  "Error fetching stored evaluations",
                  storeKey,
                  error
                );
                this._storeErrors[storeKey] = true;
                this.requestUpdate();
              })
              .finally(() => {
                delete this._fetchingKeys[storeKey];
              });
          }
          return html`<div class="ed-card-no-data">
            ${this._storeErrors[storeKey]
              ? "Impossible de charger les évaluations"
              : "Chargement des évaluations..."}
          </div>`;
        }
      }

      const configuredPageSize = Number(this.config.max_evaluations);
      const pageSize =
        this.config.max_evaluations == null ||
        !Number.isFinite(configuredPageSize)
          ? 5
          : Math.max(1, Math.floor(configuredPageSize));
      const totalPages = Math.ceil(evaluations.length / pageSize);
      this.currentPage = Math.min(this.currentPage, Math.max(totalPages - 1, 0));
      const pageStart = this.currentPage * pageSize;
      const pageEvaluations = evaluations.slice(
        pageStart,
        pageStart + pageSize
      );
      const evaluationsRows = [];
      const itemTemplates = [];

      itemTemplates.push(this.getLegendHeader());

      for (let index = 0; index < pageEvaluations.length; index++) {
        const evaluation = pageEvaluations[index];
        evaluationsRows.push(
          this.getEvaluationRow(evaluation, pageStart + index)
        );
      }

      if (evaluationsRows.length > 0) {
        itemTemplates.push(
          html`<table>
            ${evaluationsRows}
          </table>`
        );
      } else {
        itemTemplates.push(this.noDataMessage());
      }

      if (totalPages > 1) {
        itemTemplates.push(html`
          <div class="pagination">
            <button
              type="button"
              aria-label="Previous page"
              ?disabled=${this.currentPage === 0}
              @click=${() => this.changePage(-1)}
            >
              ←
            </button>
            <span>${this.currentPage + 1} / ${totalPages}</span>
            <button
              type="button"
              aria-label="Next page"
              ?disabled=${this.currentPage === totalPages - 1}
              @click=${() => this.changePage(1)}
            >
              →
            </button>
          </div>
        `);
      }

      return itemTemplates;
    }

    return [];
  }

  changePage(direction) {
    this.currentPage += direction;
    this.requestUpdate();
  }

  getDefaultConfig() {
    return {
      display_header: true,
      display_description: true,
      display_teacher: true,
      display_date: true,
      display_comment: true,
      max_evaluations: 5,
      mapping_evaluations: {},
    };
  }

  static get styles() {
    return css`
      ${super.styles}
      table {
        font-size: 0.9em;
        font-family: Roboto;
        width: 100%;
        outline: 0px solid #393c3d;
        border-collapse: collapse;
      }
      td {
        vertical-align: top;
        padding: 5px 10px 5px 10px;
        text-align: left;
      }
      td.evaluation-color {
        width: 4px;
        padding-top: 8px;
      }
      td.evaluation-color > span {
        display: inline-block;
        width: 4px;
        height: 4rem;
        border-radius: 4px;
        background-color: grey;
      }
      .above-average .evaluation-color > span,
      .above-ratio .evaluation-color > span {
        background-color: green;
      }
      .below-average .evaluation-color > span,
      .below-ratio .evaluation-color > span {
        background-color: orange;
      }
      .evaluation-subject {
        font-weight: bold;
        display: block;
      }
      .evaluation-description {
        display: block;
        padding-left: 0px;
      }
      .evaluation-teacher {
        display: block;
      }
      .evaluation-date,
      .evaluation-coefficient {
        font-size: 0.9em;
        color: gray;
      }
      .evaluation-comment {
        display: block;
      }
      .evaluation-date + .evaluation-coefficient:before {
        content: " - ";
      }
      .evaluation-detail {
        text-align: right;
      }
      .evaluation-value {
        font-weight: bold;
      }
      .evaluation-legend {
        display: flex;
        flex-wrap: wrap;
        gap: 4px 6px;
        align-items: center;
        padding: 8px 12px;
        margin-bottom: 8px;
        border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
        font-size: 0.85em;
        font-weight: normal;
        color: var(--secondary-text-color, gray);
      }
      .evaluation-legend div, .legend-item {
        padding: 0;
        font-weight: normal;
        font-size: inherit;
      }
      .legend-item {
        padding-right: 5px;
        display: inline-flex;
        align-items: center;
        gap: 6px; /* espace propre entre la bulle et le texte */
      }
      .acquisition-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 5px 0px 0px 0px;
        white-space: nowrap;
      }
      .acquisition-icon {
        display: inline-block;
        width: 14px;
        height: 14px;
        border-radius: 50%;
        border: solid 0.02em rgba(0, 0, 0, 0.5);
        margin-left: 4px;
        vertical-align: middle;
        color: white;
        content: "+";
        text-align: center;
        line-height: 14px;
      }
      .acquisition-icon4 {
        background-color: rgb(0, 112, 192);
      }
      .acquisition-icon3 {
        background-color: rgb(0, 176, 80);
      }
      .acquisition-icon2 {
        background-color: rgb(255, 192, 0);
      }
      .acquisition-icon1 {
        background-color: rgb(255, 0, 0);
      }
      .acquisition-icon-1,
      .acquisition-icon-2,
      .acquisition-icon-3,
      .acquisition-iconInconnu {
        background-color: rgb(255, 255, 255);
        color: rgb(0, 0, 0);
        font-weight: normal;
      }
      input[type="checkbox"] {
        display: none;
      }
      .evaluation-group.open .evaluation-row .evaluation-detail {
        display: none;
      }
      .evaluation-description label {
        cursor:pointer;
      }
      .acquisition-row {
        display:none;
      }
      .evaluation-group.open .acquisition-row {
        display:table-row;
      }
      input[type="checkbox"] {
        display:none;
      }
      .acquisition-row td {
        padding: 0px 10px 5px 0px;
      }
      .acquisition-item {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        padding: 3px 0;
      }
      .acquisition-description {
        min-width: 0;
        padding-right: 10px;
      }
      .acquisition-label {
        display: block;
        font-weight: 500;
      }
      .acquisition-detail {
        display: block;
        font-size: 0.85em;
        color: gray;
        margin-top: 2px;
      }
      .acquisition-item .acquisition-icon {
        flex-shrink: 0;
        margin-left: 8px;
      }
      .acquisition-row td:nth-child(2) {
        text-align: left;
      }
      .pagination {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        padding: 8px;
      }
      .pagination button {
        border: 0;
        background: none;
        color: var(--primary-text-color);
        cursor: pointer;
        font-size: 1.2em;
      }
      .pagination button:disabled {
        cursor: default;
        opacity: 0.4;
      }
    `;
  }

  static getStubConfig() {
    return {
      display_header: true,
      display_description: true,
      display_teacher: true,
      display_date: true,
      display_comment: true,
      max_evaluations: 5,
      mapping_evaluations: {},
    };
  }

  static getConfigElement() {
    return document.createElement("ecole_directe-evaluations-card-editor");
  }
}

customElements.define("ecole_directe-evaluations-card", EDEvaluationsCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "ecole_directe-evaluations-card",
  name: "Carte des évaluations pour Ecole Directe",
  description: "Affiche les évaluations pour Ecole Directe",
  documentationURL:
    "https://github.com/hacf-fr/EcoleDirecteHACards?tab=readme-ov-file#evaluations",
});
