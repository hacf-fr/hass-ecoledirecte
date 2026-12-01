import BaseEDCard from "./base-card";

const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
);

const html = LitElement.prototype.html;
const css = LitElement.prototype.css;

class EDGradesCard extends BaseEDCard {
  currentPage = 0;
  _storedData = {};
  _fetchingKeys = {};
  _storeErrors = {};

  initCard() {
    this.items_attribute_key = "notes";
    this.header_title = "Notes de ";
    this.no_data_message = "Aucune note disponible";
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

  getGradeRow(gradeData) {
    let grade = parseFloat(gradeData.note.replace(",", "."));

    let grade_classes = [];

    if (this.config.compare_with_ratio !== null) {
      let comparison_ratio = parseFloat(this.config.compare_with_ratio);
      let grade_ratio = grade / parseFloat(gradeData.sur.replace(",", "."));
      grade_classes.push(
        grade_ratio >= comparison_ratio ? "above-ratio" : "below-ratio"
      );
    } else if (
      this.config.compare_with_class_average &&
      gradeData.moyenne_classe
    ) {
      let class_average = parseFloat(
        gradeData.moyenne_classe.replace(",", ".")
      );
      grade_classes.push(
        grade >= class_average ? "above-average" : "below-average"
      );
    }

    let formatted_grade = gradeData.note_sur;
    if (this.config.grade_format === "short") {
      formatted_grade = gradeData.note;
    }

    if (this.config.display_new_grade_notice && gradeData.date_saisie) {
      let grade_date = new Date(gradeData.date_saisie);
      let today = new Date();
      if (
        grade_date.getFullYear() === today.getFullYear() &&
        grade_date.getMonth() === today.getMonth() &&
        grade_date.getDate() === today.getDate()
      ) {
        grade_classes.push("new-grade");
      }
    }

    return html`
      <tr class="${grade_classes.join(" ")}">
        <td class="grade-color"><span></span></td>
        <td class="grade-description">
          <span class="grade-subject">${gradeData.matiere}</span>
          ${this.config.display_comment
            ? html`<span class="grade-comment">${gradeData.commentaire}</span>`
            : ""}
          ${this.config.display_date
            ? html`<span class="grade-date"
                >${this.getFormattedDate(gradeData.date)}</span
              >`
            : ""}
          ${this.config.display_coefficient && gradeData.coefficient
            ? html`<span class="grade-coefficient"
                >Coef. ${gradeData.coefficient}</span
              >`
            : ""}
        </td>
        <td class="grade-detail">
          ${gradeData.non_significatif
          ? html`<span class="grade-value non-significatif">${formatted_grade}</span>`
          : html`<span class="grade-value">${formatted_grade}</span>`}
          ${this.config.display_class_average && gradeData.moyenne_classe
            ? html`<span class="grade-class-average"
                >Moy. ${gradeData.moyenne_classe}</span
              >`
            : ""}
          ${this.config.display_class_min && gradeData.min
            ? html`<span class="grade-class-min">Min. ${gradeData.min}</span>`
            : ""}
          ${this.config.display_class_max && gradeData.max
            ? html`<span class="grade-class-max">Max. ${gradeData.max}</span>`
            : ""}
        </td>
      </tr>
    `;
  }

  getCardContent() {
    const stateObj = this.hass.states[this.config.entity];
    if (stateObj) {
      let grades = this.getItems();
      if (grades[0]?.stored_in_store) {
        const storeKey = grades[0].store_key;
        if (this._storedData[storeKey]) {
          grades = this._storedData[storeKey];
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
                  throw new Error(`No stored grades found for ${storeKey}`);
                }
                this._storedData[storeKey] = response.data;
                this.requestUpdate();
              })
              .catch((error) => {
                console.error("Error fetching stored grades", storeKey, error);
                this._storeErrors[storeKey] = true;
                this.requestUpdate();
              })
              .finally(() => {
                delete this._fetchingKeys[storeKey];
              });
          }
          return html`<div class="ed-card-no-data">
            ${this._storeErrors[storeKey]
              ? "Impossible de charger les notes"
              : "Chargement des notes..."}
          </div>`;
        }
      }
      const configuredPageSize = Number(this.config.max_grades);
      const pageSize =
        this.config.max_grades == null || !Number.isFinite(configuredPageSize)
          ? 5
          : Math.max(1, Math.floor(configuredPageSize));
      const totalPages = Math.ceil(grades.length / pageSize);
      this.currentPage = Math.min(this.currentPage, Math.max(totalPages - 1, 0));
      const pageStart = this.currentPage * pageSize;
      const gradesRows = grades
        .slice(pageStart, pageStart + pageSize)
        .map((grade) => this.getGradeRow(grade));
      const itemTemplates = [];

      if (gradesRows.length > 0) {
        itemTemplates.push(
          html`<table>
            ${gradesRows}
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
  }

  changePage(direction) {
    this.currentPage += direction;
    this.requestUpdate();
  }

  getDefaultConfig() {
    return {
      grade_format: "full",
      display_header: true,
      display_date: true,
      display_comment: true,
      display_class_average: true,
      compare_with_class_average: true,
      compare_with_ratio: null,
      display_coefficient: true,
      display_class_min: true,
      display_class_max: true,
      display_new_grade_notice: true,
      max_grades: 5,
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
        padding-top: 8px;
        text-align: left;
      }
      td.grade-color {
        width: 4px;
        padding-top: 11px;
      }
      td.grade-color > span {
        display: inline-block;
        width: 4px;
        height: 1rem;
        border-radius: 4px;
        background-color: grey;
      }
      .above-average .grade-color > span,
      .above-ratio .grade-color > span {
        background-color: green;
      }
      .below-average .grade-color > span,
      .below-ratio .grade-color > span {
        background-color: orange;
      }
      .grade-description {
        padding-left: 0;
      }
      .grade-subject {
        display: inline-block;
        font-weight: bold;
        position: relative;
      }
      .new-grade .grade-subject:after {
        content: " ";
        display: block;
        width: 6px;
        height: 6px;
        border-radius: 6px;
        background-color: orange;
        position: absolute;
        top: 6px;
        right: -14px;
      }
      .grade-comment {
        display: block;
      }
      .grade-date,
      .grade-coefficient {
        font-size: 0.9em;
        color: gray;
      }
      .grade-date + .grade-coefficient:before {
        content: " - ";
      }
      .grade-detail {
        text-align: right;
        width: 40%;
      }
      .grade-value {
        font-weight: bold;
      }
      .grade-value,
      .grade-class-average {
        display: block;
      }
      .non-significatif {
        font-style: italic;
      }
      .grade-class-average,
      .grade-class-min,
      .grade-class-max {
        font-size: 0.9em;
        color: gray;
      }
      .grade-class-min + .grade-class-max:before {
        content: " - ";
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
      grade_format: "full",
      display_header: true,
      display_date: true,
      display_comment: true,
      display_class_average: true,
      compare_with_class_average: true,
      compare_with_ratio: null,
      display_coefficient: true,
      display_class_min: true,
      display_class_max: true,
      display_new_grade_notice: true,
      max_grades: 5,
    };
  }

  static getConfigElement() {
    return document.createElement("ecole_directe-notes-card-editor");
  }
}

customElements.define("ecole_directe-notes-card", EDGradesCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "ecole_directe-notes-card",
  name: "Carte des notes pour Ecole Directe",
  description: "Affiche les notes pour Ecole Directe",
  documentationURL:
    "https://github.com/hacf-fr/EcoleDirecteHACards?tab=readme-ov-file#notes",
});
