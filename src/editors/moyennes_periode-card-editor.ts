import BaseEDCardEditor from "./base-editor";

const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
);

const html = LitElement.prototype.html;

class EDMoyennesPeriodeCardEditor extends BaseEDCardEditor {
  render() {
    if (!this.hass || !this._config) {
      return html``;
    }

    return html`
      ${this.buildEntityPickerField(
        "Capteur moyennes par période",
        "entity",
        this._config.entity,
        "(moyennes_par_periode|periodes_moyennes)"
      )}
      ${this.buildSwitchField(
        "Display header",
        "display_header",
        this._config.display_header,
        true
      )}
      ${this.buildSwitchField(
        "Display class average",
        "display_class_average",
        this._config.display_class_average,
        true
      )}
      ${this.buildSwitchField(
        "Display class min",
        "display_class_min",
        this._config.display_class_min,
        true
      )}
      ${this.buildSwitchField(
        "Display class max",
        "display_class_max",
        this._config.display_class_max,
        true
      )}
      ${this.buildSwitchField(
        "Afficher les examens blancs",
        "display_examens_blancs",
        this._config.display_examens_blancs,
        true
      )}
      ${this.buildSwitchField(
        "Afficher la période annuelle",
        "display_annuel",
        this._config.display_annuel,
        true
      )}
    `;
  }
}

customElements.define(
  "ecole_directe-moyennes_periode-card-editor",
  EDMoyennesPeriodeCardEditor
);
