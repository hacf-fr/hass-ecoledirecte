import BaseEDCardEditor from "./base-editor";

const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
);

const html = LitElement.prototype.html;

class EDDevoirCardEditor extends BaseEDCardEditor {
  render() {
    if (!this.hass || !this._config) {
      return html``;
    }

    return html`
      ${this.buildEntityPickerField(
        "Devoir entity",
        "entity",
        this._config.entity,
        "devoirs($|_(semaine_en_cours|semaine_suivante|semaine_apres_suivante|aujourd_hui|demain|jour_suivant))"
      )}
      ${this.buildSwitchField(
        "Display header",
        "display_header",
        this._config.display_header
      )}
      ${this.buildSwitchField(
        "Reduce done devoir",
        "reduce_done_devoir",
        this._config.reduce_done_devoir
      )}
      ${this.buildSwitchField(
        "Display done devoir",
        "display_done_devoir",
        this._config.display_done_devoir
      )}
      ${this.buildSelectField(
        "Format du contenu",
        "allow_html",
        [
          { value: "text", label: "Texte uniquement" },
          { value: "sanitize", label: "HTML assaini" },
          {
            value: "full_html",
            label: "HTML complet (non assaini, risque de sécurité)",
          },
        ],
        this._config.allow_html === true
          ? "sanitize"
          : this._config.allow_html || "text"
      )}
      ${this.buildSwitchField(
        "Enable slider",
        "enable_slider",
        this._config.enable_slider,
        false
      )}
    `;
  }
}

customElements.define("ecole_directe-devoirs-card-editor", EDDevoirCardEditor);
