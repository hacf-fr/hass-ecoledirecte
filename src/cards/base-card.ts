const LitElement = Object.getPrototypeOf(
  customElements.get("ha-panel-lovelace")
) as typeof HTMLElement;
const html = (LitElement as any).prototype.html;
const css = (LitElement as any).prototype.css;

class BaseEDCard extends LitElement {
  [key: string]: any;

  static get properties() {
    return {
      config: {},
      hass: {},
      header_title: { type: String },
      no_data_message: { type: String },
    };
  }

  getCardHeader() {
    let child_attributes = this.hass.states[this.config.entity].attributes;
    if(child_attributes){
      let child_name =
        typeof child_attributes["prenom"] === "string" &&
        child_attributes["prenom"].length > 0
          ? child_attributes["prenom"]
          : child_attributes["nom_complet"];
      return html`<div class="ed-card-header">
        ${this.header_title} ${child_name}
      </div>`;
    }
    return html`<div class="ed-card-no-data">
      Veuillez choisir une autre entité
    </div>`;
  }

  noDataMessage() {
    return html`<div class="ed-card-no-data">${this.no_data_message}</div>`;
  }

  render() {
    if (!this.config || !this.hass) {
      return html`<div class="ed-card-no-data">
        Veuillez configurer la carte
      </div>`;
    }

    const stateObj = this.hass.states[this.config.entity];

    if (stateObj) {
      this.initCard();
      return html` <ha-card id="${this.config.entity}-card">
        ${this.config.display_header ? this.getCardHeader() : ""}
        ${this.getCardContent()}
      </ha-card>`;
    }
    return html`<div class="ed-card-no-data">
      Veuillez choisir une autre entité
    </div>`;
  }

  // Définit la configuration de la carte
  setConfig(config) {
    if (!config.entity) {
      throw new Error("Vous devez définir une entité");
    }

    this.config = {
      ...this.getDefaultConfig(),
      ...config,
    };
  }

  getItems() {
    let items = [];
    let entity_state = this.hass.states[this.config.entity];
    if (entity_state && entity_state.attributes[this.items_attribute_key]) {
      items.push(...entity_state.attributes[this.items_attribute_key]);
    }
    return items;
  }

  getHtmlMode() {
    if (
      this.config.allow_html === "full_html" ||
      this.config.allow_html === "sanitize"
    ) {
      return this.config.allow_html;
    }
    return "text";
  }

  formatContent(content, htmlMode = "text") {
    if (htmlMode === "full_html") {
      return content;
    }
    if (htmlMode === "sanitize") {
      return this.sanitizeHtml(content);
    }
    return this.htmlToText(content);
  }

  htmlToText(content) {
    const normalized = content
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/(?:p|div|li|h[1-6])\s*>/gi, "\n");
    const parsed = new DOMParser().parseFromString(normalized, "text/html");
    parsed
      .querySelectorAll("script, style, iframe, object, embed")
      .forEach((element) => element.remove());
    return (parsed.body.textContent || "").replace(/\n{3,}/g, "\n\n").trim();
  }

  sanitizeHtml(content) {
    const allowedTags = new Set([
      "A",
      "B",
      "BLOCKQUOTE",
      "BR",
      "DIV",
      "EM",
      "H1",
      "H2",
      "H3",
      "H4",
      "H5",
      "H6",
      "I",
      "LI",
      "OL",
      "P",
      "SPAN",
      "STRONG",
      "U",
      "UL",
    ]);
    const parsed = new DOMParser().parseFromString(content, "text/html");

    const sanitizeNode = (node: Node): void => {
      for (const child of Array.from(node.childNodes)) {
        if (!(child instanceof Element)) {
          continue;
        }

        const element: Element = child;
        if (
          ["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "SVG", "MATH"].includes(
            element.tagName
          )
        ) {
          element.remove();
          continue;
        }

        sanitizeNode(element);
        if (!allowedTags.has(element.tagName)) {
          element.replaceWith(...Array.from(element.childNodes));
          continue;
        }

        const href =
          element.tagName === "A" ? element.getAttribute("href") : null;
        for (const attribute of Array.from(element.attributes)) {
          element.removeAttribute(attribute.name);
        }

        if (href && element.tagName === "A") {
          try {
            const url = new URL(href, document.baseURI);
            if (["http:", "https:", "mailto:"].includes(url.protocol)) {
              element.setAttribute("href", url.href);
              element.setAttribute("rel", "noopener noreferrer");
              element.setAttribute("target", "_blank");
            }
          } catch {
            // Invalid URLs are left as non-clickable link text.
          }
        }
      }
    };

    sanitizeNode(parsed.body);
    return parsed.body.innerHTML;
  }

  static get styles() {
    return css`
      .ed-card-header {
        text-align: center;
      }
      div {
        padding: 12px;
        font-weight: bold;
        font-size: 1em;
      }
      .ed-card-no-data {
        display: block;
        padding: 8px;
        text-align: center;
        font-style: italic;
      }
    `;
  }
}

export default BaseEDCard;
