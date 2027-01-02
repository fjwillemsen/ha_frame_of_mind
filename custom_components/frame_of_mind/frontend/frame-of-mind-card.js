/*
 * Frame of Mind cards, registered by the integration itself:
 * - `custom:frame-of-mind-card`: the work on screen with a museum-style label.
 * - `custom:frame-of-mind-recent-card`: the works shown lately.
 * - `custom:frame-of-mind-up-next-card`: the works most likely to come next, with their chances.
 * - `custom:frame-of-mind-settings-card`: all settings, grouped as general, occasions, seasons and weather.
 * - `custom:frame-of-mind-collection-card`: how many works the settings leave, per season, weather and occasion.
 * It also holds `frame-of-mind-panel`, the Frame of Mind page in the sidebar, which shows all five.
 */
const TAG = "frame-of-mind-card";
const DOMAIN = "frame_of_mind";

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; }
  .frame { display: flex; flex-direction: column; }
  .side .frame { flex-direction: row; }
  .side .picture { flex: 0 0 58%; }
  .picture { position: relative; background: #111; cursor: pointer; }
  .picture img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; }
  .side .picture img { height: 100%; aspect-ratio: auto; }
  .palette { display: flex; height: 6px; }
  .side .palette { position: absolute; left: 0; right: 0; bottom: 0; }
  .palette span { flex: 1; }
  .label { padding: 16px 18px 18px; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .title { margin: 0; font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
           font-style: italic; font-weight: 500; font-size: 1.45em; line-height: 1.2; color: var(--primary-text-color); }
  .artist { font-weight: 600; color: var(--primary-text-color); }
  .life { font-weight: 400; color: var(--secondary-text-color); }
  .meta { color: var(--secondary-text-color); font-size: 0.92em; }
  .description { margin: 6px 0 0; line-height: 1.5; color: var(--primary-text-color); }
  .credit { margin-top: 4px; font-size: 0.8em; color: var(--secondary-text-color); }
  .credit a { color: inherit; }
  .empty { padding: 24px 18px; color: var(--secondary-text-color); }
  .top { display: flex; align-items: center; gap: 8px; min-height: 14px; }
  .top .swatches, .top .spacer { flex: 1; }
  .star { all: unset; cursor: pointer; display: grid; place-items: center; width: 36px; height: 36px; margin: -10px -10px -10px 0;
          border-radius: 50%; color: var(--secondary-text-color); }
  .star:hover { background: rgba(127, 127, 127, 0.12); }
  .star:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); }
  .star[aria-pressed="true"] { color: var(--frame-of-mind-star-color, #e0a526); }
  .star svg { width: 22px; height: 22px; fill: currentColor; }

  /* Framed: the picture hangs on the card like a painting on a wall. */
  .framed .picture { background: none; margin: 18px 18px 4px; }
  .side.framed .picture { margin: 18px 4px 18px 18px; align-self: center; }
  .framed .picture img { height: auto; aspect-ratio: 16 / 9; }
  .swatches { display: flex; gap: 5px; margin-bottom: 2px; }
  .swatches span { width: 14px; height: 14px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.18); }

  /* Modern: a slim black frame with a wide white mat. */
  .framed .picture.modern { padding: 9px; background: #1b1b1b;
            box-shadow: 0 1px 0 rgba(255, 255, 255, 0.08) inset, 0 0 0 1px rgba(255, 255, 255, 0.1), 0 10px 22px rgba(0, 0, 0, 0.35), 0 2px 5px rgba(0, 0, 0, 0.25); }
  .modern .mat { padding: 7%; background: #f6f4ef; box-shadow: inset 0 2px 6px rgba(0, 0, 0, 0.18); }
  .modern img { box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.12), 0 1px 3px rgba(0, 0, 0, 0.25); }

  /* Classical: a gilded moulding with a dark inner sight edge. */
  .framed .picture.classical { padding: 16px; border-radius: 2px;
               background:
                 repeating-linear-gradient(45deg, rgba(255, 255, 255, 0.05) 0 2px, rgba(0, 0, 0, 0.05) 2px 4px),
                 linear-gradient(135deg, #6f4f12 0%, #e4c672 18%, #a27a26 36%, #f2dc91 52%, #9a7222 70%, #e0c06a 85%, #6a4b10 100%);
               box-shadow: inset 0 0 0 1px #4a340a, inset 0 0 0 4px #caa64c, inset 0 0 0 5px #5c420e,
                           inset 0 0 10px 6px rgba(80, 52, 8, 0.45), 0 12px 24px rgba(0, 0, 0, 0.45), 0 3px 6px rgba(0, 0, 0, 0.3); }
  .classical .mat { padding: 5px; background: linear-gradient(135deg, #3a2a10, #7a5a1e 50%, #2e200b);
                    box-shadow: 0 0 0 1px #2b1d06, inset 0 0 0 1px rgba(255, 230, 160, 0.35); }
  .classical img { box-shadow: inset 0 0 8px rgba(0, 0, 0, 0.5); }

  /* The matte the TV draws, in its colour; framed, it takes the place of the card's own mat. Like the TV,
     the matte keeps the screen's shape and the painting is cropped to the opening. */
  .tvmatte { box-sizing: border-box; width: 100%; aspect-ratio: 16 / 9; }
  .side .tvmatte { height: 100%; aspect-ratio: auto; }
  .tvmatte img, .side .tvmatte img, .framed .tvmatte img { width: 100%; height: 100%; aspect-ratio: auto; object-fit: cover; }
  /* A thin white bevel around the opening, as on the TV; the shadowbox has a shadow instead. */
  .tvmatte img { box-shadow: 0 0 0 2px #efeee9, 0 0 0 3px rgba(0, 0, 0, 0.12); }
  .tvmatte.shadowbox { box-shadow: inset 0 3px 8px rgba(0, 0, 0, 0.3); }
  .tvmatte.shadowbox img { box-shadow: 0 2px 8px rgba(0, 0, 0, 0.45); }
  /* The whole painting: the TV fits it inside a thin border and fills the sides with the matte. */
  .tvmatte.whole { display: flex; align-items: center; justify-content: center; min-height: 0; overflow: hidden; }
  /* The screen keeps its 16:9 also beside the label, whatever the painting's shape. */
  .side .tvmatte.whole { height: auto; aspect-ratio: 16 / 9; }
  .tvmatte.whole img, .side .tvmatte.whole img, .framed .tvmatte.whole img {
    width: auto; height: auto; max-width: 100%; max-height: 100%; object-fit: contain; }
`;

// Samsung's matte styles, as the width of the border in percent of the screen's width (the same on
// every side), measured on a 2022 Frame, and its colours, as near as a screen shows them.
const MATTE_WIDTH = { modernthin: 4.3, modern: 7.8, modernwide: 11.2, flexible: 2.5, shadowbox: 2.5 };
// Around a whole painting narrower than the screen, every style has the same thin border above and below.
const WHOLE_MATTE_WIDTH = 2.8;
const MATTE_COLOR = {
  polar: "#f3f2ed", neutral: "#b0b1b9", antique: "#dfd5d5", warm: "#f0eadf", sand: "#d1ae9b", black: "#302d35",
  seafoam: "#748497", sage: "#9da794", burgandy: "#6a2430", navy: "#1f2c4b", apricot: "#efb464",
  byzantine: "#7c3e69", lavender: "#dcbcdb", redorange: "#d1532f", skyblue: "#8db7da", turquoise: "#3ea2a5",
};

/** The matte in `matte` (such as "modernthin_polar") as a style and padding, or null for none. */
function matteLook(matte) {
  const [style, color] = String(matte ?? "none").split("_");
  if (!MATTE_WIDTH[style] || !MATTE_COLOR[color]) return null;
  return { style, padding: `${MATTE_WIDTH[style]}%`, background: MATTE_COLOR[color] };
}

class FrameOfMindCard extends HTMLElement {
  static getStubConfig(hass) {
    return { entity: findArtworkSensor(hass) ?? "" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "entity", required: true, selector: { entity: { domain: "sensor", integration: DOMAIN } } },
        {
          name: "layout",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "stacked", label: "Picture above the label" },
                { value: "side", label: "Picture beside the label" },
              ],
            },
          },
        },
        {
          name: "frame",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "none", label: "No frame" },
                { value: "modern", label: "Modern: black frame with a white mat" },
                { value: "classical", label: "Classical: gilded frame" },
              ],
            },
          },
        },
        {
          type: "grid",
          name: "",
          schema: [
            { name: "show_description", selector: { boolean: {} } },
            { name: "show_palette", selector: { boolean: {} } },
            { name: "show_credit", selector: { boolean: {} } },
            { name: "show_favorite", selector: { boolean: {} } },
            { name: "show_matte", selector: { boolean: {} } },
          ],
        },
      ],
      computeLabel: (s) =>
        ({
          entity: "Artwork sensor",
          layout: "Layout",
          frame: "Frame",
          show_description: "Description",
          show_palette: "Colour strip",
          show_credit: "Collection and credit",
          show_favorite: "Favourite button",
          show_matte: "The TV's matte",
        })[s.name],
    };
  }

  setConfig(config) {
    this._config = {
      layout: "stacked",
      frame: "none",
      show_description: true,
      show_palette: true,
      show_credit: false,
      show_favorite: true,
      ...config,
    };
    this._key = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const id = this._config?.entity || findArtworkSensor(hass);
    const state = id ? hass.states[id] : undefined;
    const key = state
      ? `${state.last_changed}|${state.attributes.artwork_id}|${state.attributes.entity_picture}|${state.attributes.favorite}|${state.attributes.matte}|${state.attributes.whole}`
      : "none";
    if (key !== this._key) {
      this._key = key;
      this._entity = id;
      this._render();
    }
  }

  getCardSize() {
    return this._config?.show_description === false ? 6 : 9;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const root = this.shadowRoot;
    root.innerHTML = "";
    const style = document.createElement("style");
    style.textContent = STYLE;
    root.append(style);

    const card = document.createElement("ha-card");
    const frameStyle = ["modern", "classical"].includes(this._config.frame) ? this._config.frame : null;
    if (this._config.layout === "side") card.classList.add("side");
    if (frameStyle) card.classList.add("framed");
    root.append(card);

    const state = this._entity && this._hass ? this._hass.states[this._entity] : undefined;
    const a = state?.attributes ?? {};
    if (!state || !a.artwork_id) {
      card.append(el("div", "empty", state ? "No artwork is on screen yet." : "Choose the Frame of Mind artwork sensor."));
      return;
    }

    const frame = el("div", "frame");
    card.append(frame);

    const picture = el("div", "picture");
    picture.title = "Show details";
    picture.addEventListener("click", () => this._moreInfo());
    if (frameStyle) picture.classList.add(frameStyle);
    if (a.entity_picture) {
      const img = document.createElement("img");
      const src = this._hass.hassUrl ? this._hass.hassUrl(a.entity_picture) : a.entity_picture;
      img.src = src;
      img.alt = a.artist ? `${a.title}, by ${a.artist}` : a.title ?? "";
      img.loading = "lazy";
      // The image can still be on its way to Home Assistant: try again a few times.
      let tries = 0;
      img.addEventListener("error", () => {
        if (tries >= 5) return;
        tries += 1;
        setTimeout(() => {
          img.src = `${src}${src.includes("?") ? "&" : "?"}retry=${tries}`;
        }, 2000 * tries);
      });
      // With the TV's matte shown, the card follows the TV, also when it has no matte.
      const followTv = this._config.show_matte !== false && typeof a.matte === "string";
      const matte = followTv ? matteLook(a.matte) : null;
      let holder = img;
      if (matte) {
        holder = el("div", `tvmatte ${matte.style}${a.whole ? " whole" : ""}`);
        holder.style.padding = a.whole ? `${WHOLE_MATTE_WIDTH}%` : matte.padding;
        holder.style.background = matte.background;
        holder.append(img);
      }
      if (frameStyle) {
        const mat = el("div", "mat");
        if (followTv) {
          // The TV's matte, or its absence, takes the place of the card's own mat.
          mat.style.padding = "0";
          mat.style.background = "none";
        }
        mat.append(holder);
        picture.append(mat);
      } else {
        picture.append(holder);
      }
    }
    const colors = this._config.show_palette && Array.isArray(a.colors) ? a.colors.filter((c) => /^#[0-9a-f]{6}$/i.test(c)) : [];
    // Unframed, the colours run as a strip along the picture; framed, as small swatches on the label.
    const palette = el("div", frameStyle ? "swatches" : "palette");
    for (const color of colors) {
      const swatch = document.createElement("span");
      swatch.style.background = color;
      palette.append(swatch);
    }
    if (colors.length && !frameStyle) picture.append(palette);
    frame.append(picture);

    const label = el("div", "label");
    const top = el("div", "top");
    top.append(colors.length && frameStyle ? palette : el("span", "spacer"));
    if (this._config.show_favorite) top.append(this._star(a));
    if (top.childElementCount > 1 || (colors.length && frameStyle)) label.append(top);
    label.append(el("h2", "title", a.title ?? state.state));
    if (a.artist) {
      const artist = el("div", "artist", a.artist);
      if (a.artist_life) artist.append(" ", el("span", "life", `(${a.artist_life})`));
      label.append(artist);
    }
    const meta = [a.date, a.medium].filter(Boolean).join(" · ");
    if (meta) label.append(el("div", "meta", meta));
    if (this._config.show_description && a.description) label.append(el("p", "description", a.description));
    if (this._config.show_credit && (a.collection || a.credit)) {
      // The credit line often already names the collection; then it is shown alone.
      const text = a.credit && (!a.collection || a.credit.includes(a.collection)) ? a.credit : [a.collection, a.credit].filter(Boolean).join(". ");
      const credit = el("div", "credit");
      if (a.collection_url && /^https?:\/\//.test(a.collection_url)) {
        const link = el("a", "", text);
        link.href = a.collection_url;
        link.target = "_blank";
        link.rel = "noreferrer";
        credit.append(link);
      } else {
        credit.append(text);
      }
      label.append(credit);
    }
    frame.append(label);
  }

  _star(a) {
    const on = Boolean(a.favorite);
    const button = starButton("star", on);
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      this._toggleFavorite(a, on);
    });
    return button;
  }

  _toggleFavorite(a, on) {
    // Use the Favourite switch of the same Frame of Mind entry, so the right TV is changed.
    const sensor = this._hass.entities?.[this._entity];
    const sw = Object.values(this._hass.entities ?? {}).find(
      (e) => e.platform === DOMAIN && e.translation_key === "favorite" && sensor && e.device_id === sensor.device_id,
    );
    if (sw) {
      this._hass.callService("switch", on ? "turn_off" : "turn_on", { entity_id: sw.entity_id });
    } else {
      this._hass.callService(DOMAIN, on ? "unfavorite" : "favorite", { artwork_id: a.artwork_id });
    }
  }

  _moreInfo() {
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: this._entity }, bubbles: true, composed: true }));
  }
}

function starButton(className, on) {
  const button = el("button", className);
  button.type = "button";
  button.setAttribute("aria-pressed", String(on));
  button.title = on ? "Remove from favourites" : "Add to favourites: chosen twice as often";
  button.setAttribute("aria-label", button.title);
  const path = on
    ? "M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z"
    : "M12,15.39L8.24,17.66L9.23,13.38L5.91,10.5L10.29,10.13L12,6.09L13.71,10.13L18.09,10.5L14.77,13.38L15.76,17.66M22,9.24L14.81,8.63L12,2L9.19,8.63L2,9.24L7.45,13.97L5.82,21L12,17.27L18.18,21L16.54,13.97L22,9.24Z";
  button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"></path></svg>`;
  return button;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function findArtworkSensor(hass) {
  if (!hass) return undefined;
  const fromRegistry = Object.values(hass.entities ?? {}).find(
    (e) => e.platform === DOMAIN && e.entity_id.startsWith("sensor.") && e.translation_key === "artwork",
  );
  if (fromRegistry) return fromRegistry.entity_id;
  return Object.keys(hass.states).find((id) => id.startsWith("sensor.") && "artwork_id" in hass.states[id].attributes);
}


/* ----- shared by the list cards ------------------------------------------------------------ */

const LIST_STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; }
  .header { display: flex; align-items: baseline; gap: 8px; padding: 14px 16px 6px; }
  .header h2 { margin: 0; font-size: 1.1em; font-weight: 500; color: var(--primary-text-color); flex: 1; }
  .header .note { color: var(--secondary-text-color); font-size: 0.85em; }
  .empty { padding: 8px 16px 18px; color: var(--secondary-text-color); }
  .thumb { position: relative; background: #222; overflow: hidden; }
  .thumb img { position: absolute; inset: 0; display: block; width: 100%; height: 100%; object-fit: cover; }
  .thumb .colors { position: absolute; inset: 0; display: flex; }
  .thumb .colors span { flex: 1; }
  .title { font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif; font-style: italic;
           color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .artist, .when { color: var(--secondary-text-color); font-size: 0.85em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* Recent: a grid of small pictures. */
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; padding: 6px 16px 16px; }
  .grid .thumb { aspect-ratio: 16 / 9; border-radius: 4px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3); }
  .grid .item { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .grid .item .thumb { margin-bottom: 4px; }
  .now { position: absolute; left: 6px; top: 6px; padding: 1px 6px; border-radius: 8px; font-size: 0.72em;
         background: rgba(0, 0, 0, 0.6); color: #fff; z-index: 1; }
  .fav { all: unset; position: absolute; right: 4px; top: 4px; z-index: 1; cursor: pointer; display: grid; place-items: center;
         width: 30px; height: 30px; border-radius: 50%; background: rgba(0, 0, 0, 0.45); color: #fff; }
  .fav:hover { background: rgba(0, 0, 0, 0.65); }
  .fav:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); }
  .fav[aria-pressed="true"] { color: var(--frame-of-mind-star-color, #e0a526); }
  .fav svg { width: 18px; height: 18px; fill: currentColor; }

  /* Up next: rows with a chance bar. */
  .rows { padding: 2px 16px 14px; display: flex; flex-direction: column; gap: 10px; }
  .row { display: grid; grid-template-columns: 64px 1fr auto; gap: 12px; align-items: center; min-width: 0; }
  .row .thumb { width: 64px; aspect-ratio: 16 / 9; border-radius: 3px; }
  .row .text { min-width: 0; }
  .row .chance { font-variant-numeric: tabular-nums; color: var(--secondary-text-color); font-size: 0.9em; }
  .bar { grid-column: 2 / 4; height: 4px; border-radius: 2px; background: rgba(127, 127, 127, 0.18); margin-top: -6px; }
  .bar span { display: block; height: 100%; border-radius: 2px; background: var(--primary-color, #03a9f4); }
  .rules { padding: 0 16px 14px; color: var(--secondary-text-color); font-size: 0.8em; }
  .pick { cursor: pointer; border-radius: 6px; outline: none; }
  .pick:focus-visible { box-shadow: 0 0 0 2px var(--primary-color, #03a9f4); }
  .row.pick { margin: -4px -6px; padding: 4px 6px; }
  .row.pick:hover { background: rgba(127, 127, 127, 0.08); }
  .grid .pick:hover .thumb img { filter: brightness(1.06); }
  .next { display: grid; grid-template-columns: 64px 1fr auto; gap: 12px; align-items: center;
          padding: 4px 6px; margin: 0 10px 8px; border-radius: 6px; background: rgba(127, 127, 127, 0.1); }
  .next .thumb { width: 64px; aspect-ratio: 16 / 9; border-radius: 3px; }
  .next .text { min-width: 0; }
  .badge { font-size: 0.75em; font-weight: 500; text-transform: uppercase; letter-spacing: 0.04em; color: var(--primary-color, #03a9f4); }
  .toggle { all: unset; cursor: pointer; display: block; margin: 0 16px 14px; padding: 6px 0; font-size: 0.9em;
            color: var(--primary-color, #03a9f4); }
  .toggle:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); border-radius: 4px; }

  /* Collection: counts with bars, in sections. */
  .summary { padding: 0 16px 6px; color: var(--primary-text-color); line-height: 1.45; }
  .warn { margin: 4px 16px 8px; padding: 8px 10px; border-radius: 6px; font-size: 0.9em; line-height: 1.4;
          background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.14); color: var(--primary-text-color); }
  .section { padding: 8px 16px 4px; }
  .section h3 { margin: 0 0 6px; font-size: 0.8em; font-weight: 500; text-transform: uppercase; letter-spacing: 0.05em;
                color: var(--secondary-text-color); }
  .section .aside { margin: -2px 0 6px; font-size: 0.85em; color: var(--secondary-text-color); }
  .counts { display: grid; grid-template-columns: 140px 1fr 62px; gap: 5px 10px; align-items: center; }
  .counts .name { overflow: hidden; text-overflow: ellipsis; }
  .counts .name { font-size: 0.92em; color: var(--primary-text-color); white-space: nowrap; }
  .counts .name.current { font-weight: 600; }
  .counts .value { font-size: 0.9em; font-variant-numeric: tabular-nums; color: var(--secondary-text-color); text-align: right; }
  .counts .value.low { color: var(--warning-color, #ffa600); font-weight: 500; }
  .meter { position: relative; height: 6px; border-radius: 3px; background: rgba(127, 127, 127, 0.18); overflow: hidden; }
  .meter span { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 3px; background: var(--primary-color, #03a9f4); }
  .meter span.left { opacity: 0.35; }
  .legend { display: flex; gap: 12px; margin-top: 6px; font-size: 0.8em; color: var(--secondary-text-color); }
  .legend i { display: inline-block; width: 10px; height: 6px; border-radius: 3px; margin-right: 4px; background: var(--primary-color, #03a9f4); }
  .legend i.left { opacity: 0.35; }
  .collection-end { height: 10px; }
`;

const ENTITY_SCHEMA = { name: "entity", required: true, selector: { entity: { domain: "sensor", integration: DOMAIN } } };

/** The Frame of Mind entities of one entry: its main device and the devices linked to it. */
function entryEntities(hass, artworkSensor) {
  const sensor = hass?.entities?.[artworkSensor];
  if (!sensor?.device_id) return [];
  const devices = new Set([sensor.device_id]);
  for (const device of Object.values(hass.devices ?? {})) {
    if (device.via_device_id === sensor.device_id) devices.add(device.id);
  }
  return Object.values(hass.entities).filter((e) => e.platform === DOMAIN && devices.has(e.device_id));
}

function thumb(hass, work) {
  const box = el("div", "thumb");
  const colors = el("div", "colors");
  for (const color of (work.colors ?? []).filter((c) => /^#[0-9a-f]{6}$/i.test(c))) {
    const swatch = document.createElement("span");
    swatch.style.background = color;
    colors.append(swatch);
  }
  box.append(colors);
  if (work.picture) {
    const img = document.createElement("img");
    img.src = hass.hassUrl ? hass.hassUrl(work.picture) : work.picture;
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("error", () => img.remove()); // the colours stay
    box.append(img);
  }
  return box;
}

function header(title, note) {
  const node = el("div", "header");
  node.append(el("h2", "", title));
  if (note) node.append(el("span", "note", note));
  return node;
}

/* ----- choosing a work from a list ------------------------------------------------------------ */

const DIALOG_STYLE = `
  :host { position: fixed; inset: 0; z-index: 1000; display: grid; place-items: center; }
  .backdrop { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.5); }
  .dialog { position: relative; width: min(360px, calc(100vw - 32px)); border-radius: 16px; overflow: hidden;
            background: var(--ha-card-background, var(--card-background-color, #fff)); color: var(--primary-text-color);
            box-shadow: 0 12px 40px rgba(0, 0, 0, 0.4); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
  img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #222; }
  .colors { display: flex; height: 56px; }
  .colors span { flex: 1; }
  .body { padding: 14px 18px 4px; }
  .title { margin: 0; font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif; font-style: italic;
           font-weight: 500; font-size: 1.25em; }
  .artist { margin-top: 2px; color: var(--secondary-text-color); }
  .note { margin-top: 8px; font-size: 0.9em; color: var(--secondary-text-color); }
  /* Two rows: the two ways to show the work side by side, then Never show (left) and Cancel (right). */
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 12px 16px 14px; }
  .actions .show { text-align: center; padding: 10px 12px; }
  .actions .next { box-shadow: inset 0 0 0 1px var(--primary-color, #03a9f4); }
  .actions .never { justify-self: start; }
  .actions .cancel { justify-self: end; }
  button { all: unset; cursor: pointer; padding: 8px 12px; border-radius: 18px; font-weight: 500; font-size: 0.95em;
           color: var(--primary-color, #03a9f4); }
  button:hover { background: rgba(127, 127, 127, 0.12); }
  button:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); }
  button.primary { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
  button.primary:hover { filter: brightness(1.08); }
  button.never { color: var(--error-color, #db4437); }
  button.never.allow { color: var(--primary-color, #03a9f4); }
  button.never.confirm { background: var(--error-color, #db4437); color: #fff; }
  .note.warn { color: var(--primary-text-color); }
  button[disabled] { opacity: 0.45; cursor: default; }
`;

class FrameOfMindDialog extends HTMLElement {
  open({ hass, work, entryId, onScreen, queued }) {
    const root = this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = DIALOG_STYLE;
    const backdrop = el("div", "backdrop");
    backdrop.addEventListener("click", () => this.close());
    const dialog = el("div", "dialog");
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", work.title);
    if (work.picture) {
      const img = document.createElement("img");
      img.src = hass.hassUrl ? hass.hassUrl(work.picture) : work.picture;
      img.alt = "";
      dialog.append(img);
    } else if (work.colors?.length) {
      const colors = el("div", "colors");
      for (const color of work.colors.filter((c) => /^#[0-9a-f]{6}$/i.test(c))) {
        const swatch = document.createElement("span");
        swatch.style.background = color;
        colors.append(swatch);
      }
      dialog.append(colors);
    }
    const body = el("div", "body");
    body.append(el("h2", "title", work.title), el("div", "artist", work.artist));
    if (onScreen) body.append(el("div", "note", "This work is on screen now."));
    else if (queued) body.append(el("div", "note", "This work will be shown at the next change."));
    if (work.hidden) body.append(el("div", "note", "This work is never chosen: you left it out."));
    dialog.append(body);

    const actions = el("div", "actions");
    const call = (service, data = {}) => {
      if (entryId) data.config_entry_id = entryId;
      hass.callService(DOMAIN, service, data);
      this.close();
    };
    const cancel = el("button", "cancel", "Cancel");
    cancel.addEventListener("click", () => this.close());
    const next = el("button", "show next", queued ? "Don't show next" : "Show next");
    next.title = queued
      ? "Choose the next work by the rules again"
      : "Show this work at the next change instead of choosing one";
    next.addEventListener("click", () => (queued ? call("clear_next") : call("show_next", { artwork_id: work.id })));
    if (onScreen) next.disabled = true;
    const now = el("button", "show primary", "Show now");
    now.addEventListener("click", () => call("show", { artwork_id: work.id }));
    if (onScreen) now.disabled = true;
    // Leave the work out from now on, in red, or let it be chosen again; at the start of the second row.
    const never = el("button", work.hidden ? "never allow" : "never", work.hidden ? "Allow again" : "Never show");
    never.title = work.hidden
      ? "Let this work be chosen again"
      : "Leave this work out from now on" + (onScreen ? ", and move on to another" : "");
    // Never show asks first, in the dialog itself: the note explains, and a second press confirms.
    let confirming = false;
    never.addEventListener("click", () => {
      if (work.hidden) return call("unhide", { artwork_id: work.id });
      if (confirming) return call("hide", { artwork_id: work.id });
      confirming = true;
      body.append(el("div", "note warn", CONFIRM_HIDE));
      never.textContent = "Yes, never show";
      never.classList.add("confirm");
      for (const button of [next, now]) button.disabled = true;
      never.focus();
    });
    for (const button of [never, cancel, next, now]) button.type = "button";
    actions.append(next, now, never, cancel);
    dialog.append(actions);
    root.append(style, backdrop, dialog);

    this._previous = document.activeElement;
    this._keydown = (event) => {
      if (event.key === "Escape") this.close();
    };
    document.addEventListener("keydown", this._keydown);
    document.body.append(this);
    (onScreen ? cancel : now).focus();
  }

  close() {
    document.removeEventListener("keydown", this._keydown);
    this.remove();
    this._previous?.focus?.();
  }
}

/** Make a list entry open the dialog to show the work now or next. */
function pickable(node, card, work) {
  node.classList.add("pick");
  node.tabIndex = 0;
  node.setAttribute("role", "button");
  const open = () => {
    const sensor = card._hass.states[card._artworkSensor()];
    const a = sensor?.attributes ?? {};
    new FrameOfMindDialog().open({
      hass: card._hass,
      work,
      entryId: a.config_entry_id,
      onScreen: a.artwork_id === work.id,
      queued: a.next?.id === work.id,
    });
  };
  node.addEventListener("click", open);
  node.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      open();
    }
  });
}

class ListCard extends HTMLElement {
  static getStubConfig(hass) {
    return { entity: findArtworkSensor(hass) ?? "" };
  }

  setConfig(config) {
    this._config = { count: this.constructor.defaultCount, ...config };
    this._key = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._draw();
  }

  set hass(hass) {
    this._hass = hass;
    const key = this._stateKey(hass);
    if (key !== this._key) {
      this._key = key;
      this._draw();
    }
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _artworkSensor() {
    return this._config?.entity || findArtworkSensor(this._hass);
  }

  _draw() {
    if (!this.shadowRoot || !this._config || !this._hass) return;
    const root = this.shadowRoot;
    root.innerHTML = "";
    const style = document.createElement("style");
    style.textContent = LIST_STYLE;
    const card = document.createElement("ha-card");
    root.append(style, card);
    this._render(card);
  }
}

/* ----- recently shown ---------------------------------------------------------------------- */

class FrameOfMindRecentCard extends ListCard {
  static defaultCount = 6;

  static getConfigForm() {
    return {
      schema: [
        ENTITY_SCHEMA,
        { name: "title", selector: { text: {} } },
        { name: "count", selector: { number: { min: 1, max: 12, mode: "box" } } },
        { name: "show_favorite", selector: { boolean: {} } },
      ],
      computeLabel: (s) =>
        ({ entity: "Artwork sensor", title: "Title", count: "Number of works", show_favorite: "Favourite buttons" })[s.name],
    };
  }

  _stateKey(hass) {
    const state = hass.states[this._artworkSensor()];
    return state ? JSON.stringify([state.attributes.artwork_id, state.attributes.recent, state.attributes.next]) : "none";
  }

  getCardSize() {
    return 2 + Math.ceil((this._config?.count ?? 6) / 3) * 3;
  }

  _render(card) {
    const state = this._hass.states[this._artworkSensor()];
    card.append(header(this._config.title ?? "Recently shown"));
    const recent = (state?.attributes.recent ?? []).slice(0, this._config.count);
    if (!recent.length) {
      card.append(el("div", "empty", state ? "Nothing has been shown yet." : "Choose the Frame of Mind artwork sensor."));
      return;
    }
    const grid = el("div", "grid");
    for (const work of recent) {
      const item = el("div", "item");
      const picture = thumb(this._hass, work);
      if (work.id === state.attributes.artwork_id) picture.append(el("span", "now", "On screen"));
      if (this._config.show_favorite !== false && "favorite" in work) {
        const star = starButton("fav", work.favorite);
        star.addEventListener("click", (event) => {
          event.stopPropagation();
          const data = { artwork_id: work.id };
          if (state.attributes.config_entry_id) data.config_entry_id = state.attributes.config_entry_id;
          this._hass.callService(DOMAIN, work.favorite ? "unfavorite" : "favorite", data);
        });
        picture.append(star);
      }
      item.append(picture, el("div", "title", work.title), el("div", "artist", work.artist));
      item.append(el("div", "when", this._when(work.shown_on)));
      item.title = `${work.title}, ${work.artist}`;
      pickable(item, this, work);
      grid.append(item);
    }
    card.append(grid);
  }

  _when(isoDate) {
    if (!isoDate) return "";
    const [y, m, d] = isoDate.split("-").map(Number);
    const day = new Date(y, m - 1, d);
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const days = Math.round((today - day) / 86400000);
    if (days === 0) return "Today";
    if (days === 1) return "Yesterday";
    const language = this._hass.locale?.language ?? this._hass.language;
    return day.toLocaleDateString(language, { day: "numeric", month: "short", year: days > 300 ? "numeric" : undefined });
  }
}

/* ----- up next ---------------------------------------------------------------------------- */

class FrameOfMindUpNextCard extends ListCard {
  static defaultCount = 5;

  static getConfigForm() {
    return {
      schema: [
        ENTITY_SCHEMA,
        { name: "title", selector: { text: {} } },
        { name: "count", selector: { number: { min: 1, max: 20, mode: "box" } } },
        { name: "show_rules", selector: { boolean: {} } },
      ],
      computeLabel: (s) =>
        ({ entity: "Artwork sensor", title: "Title", count: "Number of works", show_rules: "Rules that shape the choice" })[s.name],
    };
  }

  _candidates() {
    const entities = entryEntities(this._hass, this._artworkSensor());
    return entities.find((e) => e.translation_key === "candidates")?.entity_id;
  }

  _stateKey(hass) {
    const state = hass.states[this._candidates()];
    const next = hass.states[this._artworkSensor()]?.attributes.next;
    return state ? `${state.last_updated}|${next?.id}|${next?.picture}|${this._expanded}` : "none";
  }

  getCardSize() {
    return 2 + (this._config?.count ?? 5);
  }

  _render(card) {
    const state = this._hass.states[this._candidates()];
    const works = state?.attributes.works ?? [];
    const total = Number(state?.state);
    const from = Number.isFinite(total) && total ? `from ${total} ${total === 1 ? "work" : "works"}` : undefined;
    const when = dayLabel(state?.attributes.day);
    const note = from && when ? `${when}, ${from}` : from;
    card.append(header(this._config.title ?? "Up next", note));
    if (!works.length) {
      card.append(el("div", "empty", state ? "No works fit the settings for the next change." : "Choose the Frame of Mind artwork sensor."));
      return;
    }
    const next = this._hass.states[this._artworkSensor()]?.attributes.next;
    if (next) {
      // Chosen by hand: shown at the next change, whatever the chances below.
      const row = el("div", "next");
      const text = el("div", "text");
      text.append(el("div", "badge", "Next"), el("div", "title", next.title), el("div", "artist", next.artist));
      row.append(thumb(this._hass, next), text);
      row.title = `${next.title}, ${next.artist}: shown at the next change`;
      pickable(row, this, next);
      card.append(row);
    }
    const rows = el("div", "rows");
    const top = works[0].chance || 1;
    const count = this._expanded ? works.length : this._config.count;
    for (const work of works.slice(0, count)) {
      const row = el("div", "row");
      const text = el("div", "text");
      text.append(el("div", "title", work.title), el("div", "artist", work.artist));
      row.append(thumb(this._hass, work), text, el("div", "chance", `${work.chance}%`));
      const bar = el("div", "bar");
      const fill = document.createElement("span");
      fill.style.width = `${Math.max(2, (work.chance / top) * 100)}%`;
      bar.append(fill);
      row.append(bar);
      row.title = `${work.title}, ${work.artist}: ${work.chance}% chance`;
      pickable(row, this, work);
      rows.append(row);
    }
    card.append(rows);
    if (works.length > this._config.count) {
      const toggle = el("button", "toggle", this._expanded ? "Show fewer" : `Show all ${works.length} works`);
      toggle.type = "button";
      toggle.setAttribute("aria-expanded", String(Boolean(this._expanded)));
      toggle.addEventListener("click", () => {
        this._expanded = !this._expanded;
        this._key = null;
        this.hass = this._hass;
      });
      card.append(toggle);
    }
    if (this._config.show_rules && state.attributes.rules && state.attributes.rules !== "any") {
      const rules = state.attributes.rules.split("; ").map((rule) => RULE_LABEL[rule] ?? rule);
      card.append(el("div", "rules", `Shaped by: ${rules.join(", ")}`));
    }
  }
}

/* The rules that shaped up next, as the settings name them. */
const RULE_LABEL = {
  christmas: "Christmas",
  new_years_eve: "New Year's Eve",
  easter: "Easter",
  kings_day: "King's Day",
  independence_day: "Fourth of July",
  bastille_day: "Bastille Day",
  armistice_day: "Armistice Day",
  ww2_remembrance: "WWII remembrance",
};

/* "Tomorrow" when up next is for tomorrow's change; nothing for today's. */
function dayLabel(iso) {
  if (!iso) return undefined;
  const local = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  return iso === local(tomorrow) ? "Tomorrow" : undefined;
}

/* ----- collection ------------------------------------------------------------------------- */

const COLLECTION_LABEL = {
  tiers: { s: "S: top picks", a: "A: core", b: "B", c: "C" },
  regions: { europe: "Europe", americas: "The Americas", east_asia: "East Asia", other: "Elsewhere" },
  subjects: { nature: "Nature", cityscape: "Cityscapes", still_life: "Still lifes", people: "People", animals: "Animals" },
  media: { painting: "Paintings", print: "Prints", drawing: "Drawings" },
  styles: {
    renaissance: "Renaissance", baroque: "Baroque", rococo: "Rococo", neoclassicism: "Neoclassicism",
    romanticism: "Romanticism", realism: "Realism", impressionism: "Impressionism",
    post_impressionism: "Post-Impressionism", modern: "Modern", abstract: "Abstract", none: "No style",
  },
  seasons: { spring: "Spring", summer: "Summer", autumn: "Autumn", winter: "Winter" },
  weather: {
    sunny: "Sunny", calm: "Calm", wind: "Wind", storm: "Storm", rain: "Rain", fog: "Fog",
    snow: "Snow", freezing: "Freezing", hot: "Hot", clear_night: "Clear night",
  },
};
const TIER_ORDER = ["s", "a", "b", "c"];

class FrameOfMindCollectionCard extends ListCard {
  static getConfigForm() {
    return {
      schema: [ENTITY_SCHEMA, { name: "title", selector: { text: {} } }, { name: "show_breakdown", selector: { boolean: {} } }],
      computeLabel: (s) => ({ entity: "Artwork sensor", title: "Title", show_breakdown: "What the works are (tier, region, subject, kind)" })[s.name],
    };
  }

  setConfig(config) {
    super.setConfig({ show_breakdown: true, ...config });
  }

  _collection() {
    const entities = entryEntities(this._hass, this._artworkSensor());
    return entities.find((e) => e.translation_key === "collection")?.entity_id;
  }

  _stateKey(hass) {
    const state = hass.states[this._collection()];
    return state ? state.last_updated : "none";
  }

  getCardSize() {
    return 10;
  }

  _render(card) {
    const state = this._hass.states[this._collection()];
    const a = state?.attributes;
    const total = Number(state?.state);
    if (!a || !Number.isFinite(total)) {
      card.append(header(this._config.title ?? "Collection"));
      card.append(el("div", "empty", state ? "The collection is not loaded yet." : "Choose the Frame of Mind artwork sensor."));
      return;
    }
    const minimum = a.minimum ?? 20;
    card.append(header(this._config.title ?? "Collection", a.catalogue_size ? `of ${a.catalogue_size} in the catalogue` : undefined));
    card.append(
      el("div", "summary", `${total} ${total === 1 ? "work fits" : "works fit"} the settings on an ordinary day. ` +
        `A work can come back after ${a.repeat_days} days.`),
    );
    if (total < minimum) {
      card.append(el("div", "warn", `That is fewer than ${minimum}, so works come back sooner than ${a.repeat_days} days. ` +
        "Allow more tiers, subjects or regions, or shorten the repeat window."));
    }

    if (this._config.show_breakdown) {
      const order = { tiers: TIER_ORDER, styles: [...STYLES, "none"] };
      const styles = { ...(a.styles ?? {}) };
      if (a.no_style) styles.none = a.no_style;
      const sections = [["tiers", "Tiers"], ["regions", "Regions"], ["subjects", "Subjects"], ["media", "Kinds"], ["styles", "Styles"]];
      for (const [key, heading] of sections) {
        const counts = key === "styles" ? styles : (a[key] ?? {});
        const keys = order[key] ? order[key].filter((k) => k in counts) : Object.keys(counts);
        if (!keys.length) continue;
        const rows = keys.map((k) => ({ name: COLLECTION_LABEL[key][k] ?? k, value: counts[k] }));
        const aside = {
          subjects: "A work can have several subjects.",
          styles: "A work can have two styles. Works with no style, such as East Asian works, are always allowed.",
        }[key];
        card.append(section(heading, aside, rows, total));
      }
    }

    // Seasons: how many works a day in each season draws from.
    const seasons = a.seasons ?? {};
    const seasonRows = Object.entries(COLLECTION_LABEL.seasons).map(([k, name]) => ({
      name, value: seasons[k] ?? 0, current: k === a.season, low: (seasons[k] ?? 0) < minimum,
    }));
    const seasonNote = a.season_mode
      ? "Works for the season and those without one, on an ordinary day in each season."
      : "Season mode is off: every season draws from the same works.";
    card.append(section("Per season", seasonNote, seasonRows, total, { current: "now" }));

    // Weather: in the current season, how many works a forecast leaves, and how many of those match it.
    if (a.weather_mode && a.weather) {
      const rows = Object.entries(COLLECTION_LABEL.weather).map(([k, name]) => ({
        name, value: a.weather[k]?.left ?? 0, matching: a.weather[k]?.matching ?? 0, low: (a.weather[k]?.left ?? 0) < minimum,
      }));
      const season = COLLECTION_LABEL.seasons[a.season]?.toLowerCase() ?? a.season;
      const node = section("Per weather", `On a ${season} day with each forecast, of ${a.no_weather} without one. ` +
        "Some works join only with their weather. Matching works are five times as likely to be chosen.",
        rows, Math.max(a.no_weather, ...rows.map((r) => r.value)), { matching: true });
      const legend = el("div", "legend");
      const left = el("span", "", "Left");
      left.prepend(el("i", "left"));
      const match = el("span", "", "Matching the forecast");
      match.prepend(el("i"));
      legend.append(match, left);
      node.append(legend);
      card.append(node);
    } else {
      card.append(section("Per weather", "Weather mode is off: the forecast does not change the choice.", [], 0));
    }

    const occasions = Object.entries(a.occasions ?? {});
    if (occasions.length) {
      const rows = occasions.map(([k, value]) => ({ name: RULE_LABEL[k] ?? k, value }));
      card.append(section("Occasions", "Works for each occasion that is on; they take over on its day.", rows, Math.max(...rows.map((r) => r.value), 1)));
    }
    card.append(el("div", "collection-end"));
  }
}

/* A titled list of counts with a bar each, scaled to ``scale``. */
function section(heading, aside, rows, scale, options = {}) {
  const node = el("div", "section");
  node.append(el("h3", "", heading));
  if (aside) node.append(el("div", "aside", aside));
  if (!rows.length) return node;
  const grid = el("div", "counts");
  for (const row of rows) {
    const name = el("div", row.current ? "name current" : "name", row.current && options.current ? `${row.name} (${options.current})` : row.name);
    const meter = el("div", "meter");
    const width = (n) => `${scale ? Math.min(100, (n / scale) * 100) : 0}%`;
    if (options.matching) {
      const left = document.createElement("span");
      left.className = "left";
      left.style.width = width(row.value);
      meter.append(left);
    }
    const fill = document.createElement("span");
    fill.style.width = width(options.matching ? row.matching : row.value);
    meter.append(fill);
    const text = options.matching ? `${row.matching} / ${row.value}` : String(row.value);
    const value = el("div", row.low ? "value low" : "value", text);
    if (options.matching) value.title = `${row.matching} matching, ${row.value} left`;
    grid.append(name, meter, value);
  }
  node.append(grid);
  return node;
}

/* ----- settings --------------------------------------------------------------------------- */

const GROUPS = {
  general: { label: "General", match: (k) => GENERAL.includes(k) || CONTENT.includes(k) || k.startsWith("subject_") || k.startsWith("region_") || KINDS.includes(k) },
  styles: { label: "Styles", match: (k) => k.startsWith("style_") },
  occasions: { label: "Occasions", match: (k) => k.startsWith("occasion_") },
  seasons: { label: "Seasons", match: (k) => k === "season_mode" || k.startsWith("season_") },
  weather: { label: "Weather", match: (k) => k === "weather_mode" || k.startsWith("weather_") },
};
// General settings in the order they are shown; subjects, regions and kinds follow, then content.
// What the confirmations say, so the two buttons point at each other.
const CONFIRM_HIDE =
  "Never show this artwork again? It is left out from now on. Allow hidden works again, in the settings, lets every work you left out be chosen again.";
// Settings that need a word of explanation: an info button beside the row shows it.
const SETTING_HELP = {
  whole_painting:
    "With the Flexible or Shadowbox matte, the TV shows the whole painting inside the matte instead of a 16:9 " +
    "crop, and the matte fills the space beside it. With the other mattes, or none, the TV fills a fixed opening " +
    "or the screen, so the painting stays cropped and this setting is dimmed. It applies to paintings no wider " +
    "than the screen, so most landscapes: a much wider painting with a matte can make the TV stop with an error.",
  change_time: "When the daily change happens. Only used while Daily change is on.",
};
// Settings that only matter while another setting has one of some values, and are shown dimmed otherwise.
const SETTING_DEPENDS = {
  change_time: { key: "rotation", when: ["on"] },
  whole_painting: { key: "matte_style", when: ["flexible", "shadowbox"] },
};

const CONFIRM_UNHIDE_ALL =
  "Allow hidden works again? This resets every Never show this artwork, so all the works you left out can be chosen again.";

const GENERAL = ["rotation", "change_time", "selection", "palette", "matte_style", "matte_color", "whole_painting", "repeat_days", "forget_recent", "unhide_all"];
const CONTENT = ["allow_nudity", "allow_violence", "allow_religious", "allow_mythology"];
const KINDS = ["allow_prints"];
const STYLES = ["renaissance", "baroque", "rococo", "neoclassicism", "romanticism", "realism", "impressionism", "post_impressionism", "modern", "abstract"];
const REGIONS = ["region_europe", "region_americas", "region_east_asia", "region_other"];
const OCCASION_CONTENT = ["occasion_nudity", "occasion_violence", "occasion_religious"];

function settingOrder(key) {
  if (GENERAL.includes(key)) return GENERAL.indexOf(key);
  if (key.startsWith("subject_")) return 10;
  if (REGIONS.includes(key)) return 11 + REGIONS.indexOf(key) / 10;
  if (KINDS.includes(key)) return 12 + KINDS.indexOf(key) / 10;
  if (key.startsWith("style_")) return 13 + STYLES.indexOf(key.slice(6)) / 20;
  if (CONTENT.includes(key)) return 20 + CONTENT.indexOf(key);
  if (OCCASION_CONTENT.includes(key)) return 40 + OCCASION_CONTENT.indexOf(key);
  if (key.endsWith("_mode")) return 0;
  return 30;
}

class FrameOfMindSettingsCard extends HTMLElement {
  static getStubConfig(hass) {
    return { entity: findArtworkSensor(hass) ?? "" };
  }

  static getConfigForm() {
    return {
      schema: [
        ENTITY_SCHEMA,
        { name: "title", selector: { text: {} } },
        {
          name: "groups",
          selector: {
            select: {
              multiple: true,
              options: Object.entries(GROUPS).map(([value, g]) => ({ value, label: g.label })),
            },
          },
        },
      ],
      computeLabel: (s) => ({ entity: "Artwork sensor", title: "Title", groups: "Groups" })[s.name],
    };
  }

  setConfig(config) {
    this._config = { groups: Object.keys(GROUPS), ...config };
    this._built = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._build();
  }

  set hass(hass) {
    this._hass = hass;
    const sensor = this._config?.entity || findArtworkSensor(hass);
    const key = entryEntities(hass, sensor)
      .map((e) => `${e.entity_id}:${hass.states[e.entity_id]?.attributes.friendly_name}`)
      .join("|");
    if (key !== this._built) {
      this._built = key;
      this._build();
    } else if (this._card) {
      this._card.hass = hass;
    }
  }

  getCardSize() {
    return this._card?.getCardSize?.() ?? 12;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  async _build() {
    if (!this.shadowRoot || !this._config || !this._hass) return;
    const hass = this._hass;
    const sensor = this._config.entity || findArtworkSensor(hass);
    const settings = entryEntities(hass, sensor).filter(
      (e) => e.translation_key && !e.hidden && Object.values(GROUPS).some((g) => g.match(e.translation_key)),
    );
    const rows = [];
    for (const name of this._config.groups) {
      const group = GROUPS[name];
      if (!group) continue;
      const members = settings
        .filter((e) => group.match(e.translation_key))
        .sort((a, b) => settingOrder(a.translation_key) - settingOrder(b.translation_key));
      if (!members.length) continue;
      rows.push({ type: "section", label: group.label });
      rows.push(...members.map((e) => this._row(e)));
    }
    const config = { type: "entities", state_color: true, entities: rows };
    if (this._config.title !== "") config.title = this._config.title ?? "Frame of Mind settings";
    if (!rows.length) {
      config.entities = [{ type: "text", name: "Choose the Frame of Mind artwork sensor.", text: "" }];
    }
    const helpers = await cardHelpers();
    const card = helpers.createCardElement(config);
    card.hass = this._hass;
    this.shadowRoot.innerHTML = "";
    this.shadowRoot.append(card);
    this._card = card;
  }

  /** A row of the entities card; Allow hidden works again asks first, as it cannot be undone. */
  _row(entity) {
    const row = { entity: entity.entity_id, name: this._name(entity) };
    const key = entity.translation_key;
    if (SETTING_HELP[key] || SETTING_DEPENDS[key]) {
      const depends = SETTING_DEPENDS[key];
      const other = depends
        ? entryEntities(this._hass, this._config.entity || findArtworkSensor(this._hass)).find(
            (e) => e.translation_key === depends.key,
          )
        : undefined;
      return {
        type: "custom:frame-of-mind-setting-row",
        row,
        help: SETTING_HELP[key],
        depends: other?.entity_id,
        when: depends?.when,
      };
    }
    if (key !== "unhide_all") return row;
    return {
      ...row,
      type: "button",
      action_name: "Allow",
      tap_action: {
        action: "perform-action",
        perform_action: "button.press",
        target: { entity_id: entity.entity_id },
        confirmation: { text: CONFIRM_UNHIDE_ALL },
      },
    };
  }

  /** The setting's own name, without the device name in front of it. */
  _name(entity) {
    const hass = this._hass;
    const full = hass.states[entity.entity_id]?.attributes.friendly_name ?? entity.entity_id;
    const device = hass.devices?.[entity.device_id];
    const prefix = device?.name_by_user || device?.name;
    let name = prefix && full.startsWith(`${prefix} `) ? full.slice(prefix.length + 1) : full;
    name = name.replace(/^(Season|Weather): /, ""); // older releases put the group in the name
    return name.charAt(0).toUpperCase() + name.slice(1);
  }
}

/**
 * A row of the settings card with an info button that shows what the setting does, and dimmed while
 * the setting it depends on is off. It wraps Home Assistant's own row for the entity.
 */
class FrameOfMindSettingRow extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._open = false;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._row) {
      this._build();
      return;
    }
    this._row.hass = hass;
    this._update();
  }

  async _build() {
    if (this._building) return;
    this._building = true;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = `
      :host { display: block; }
      .line { display: flex; align-items: center; gap: 4px; }
      .row { flex: 1; min-width: 0; transition: opacity 0.2s; }
      .row.dim { opacity: 0.45; }
      button { border: none; background: none; padding: 6px; margin-right: -6px; cursor: pointer; border-radius: 50%;
        color: var(--secondary-text-color); display: flex; }
      button:hover { background: var(--secondary-background-color); }
      button[aria-expanded="true"] { color: var(--primary-color); }
      .help { font-size: 0.875em; line-height: 1.45; color: var(--secondary-text-color); margin: 2px 40px 8px 56px; }
      .help[hidden] { display: none; }
    `;
    const line = document.createElement("div");
    line.className = "line";
    const holder = document.createElement("div");
    holder.className = "row";
    const helpers = await cardHelpers();
    this._row = helpers.createRowElement(this._config.row);
    this._row.hass = this._hass;
    holder.append(this._row);
    line.append(holder);
    this._holder = holder;
    this._help = document.createElement("div");
    this._help.className = "help";
    this._help.hidden = true;
    if (this._config.help) {
      const info = document.createElement("button");
      info.type = "button";
      info.title = "What does this do?";
      info.setAttribute("aria-label", "What does this do?");
      info.setAttribute("aria-expanded", "false");
      const icon = document.createElement("ha-icon");
      icon.icon = "mdi:information-outline";
      info.append(icon);
      info.addEventListener("click", () => {
        this._open = !this._open;
        info.setAttribute("aria-expanded", String(this._open));
        this._update();
      });
      line.append(info);
    }
    this.shadowRoot.replaceChildren(style, line, this._help);
    this._update();
  }

  _update() {
    if (!this._holder) return;
    const depends = this._config.depends && this._hass?.states[this._config.depends];
    const off = Boolean(depends) && !(this._config.when ?? ["on"]).includes(depends.state);
    this._holder.classList.toggle("dim", off);
    const text = this._config.help ?? "";
    this._help.textContent = text;
    this._help.hidden = !(this._open && text);
  }
}

/* ----- the sidebar page ------------------------------------------------------------------- */

/** Home Assistant's card helpers, which are only loaded once a dashboard has been opened. */
async function cardHelpers() {
  if (!window.loadCardHelpers) {
    // Load the dashboard code the way a dashboard would, so a page opened directly can build cards too.
    await customElements.whenDefined("partial-panel-resolver");
    const resolver = document.createElement("partial-panel-resolver");
    const routes = resolver._getRoutes?.([{ component_name: "lovelace", url_path: "a" }]);
    await routes?.routes?.a?.load?.();
  }
  return window.loadCardHelpers();
}

const PANEL_STYLE = `
  :host { display: block; min-height: 100vh; background: var(--primary-background-color); }
  .toolbar { display: flex; align-items: center; height: var(--header-height, 56px); padding: 0 12px;
             box-sizing: border-box; gap: 4px; font-size: 20px; color: var(--app-header-text-color, var(--primary-text-color));
             background: var(--app-header-background-color, var(--primary-background-color));
             border-bottom: var(--app-header-border-bottom, none); }
  .toolbar .name { margin-left: 12px; }
  .content { max-width: 1280px; margin: 0 auto; padding: 16px; box-sizing: border-box;
             display: grid; gap: 16px; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); align-items: start; }
  .main, .side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .entry { grid-column: 1 / -1; margin: 8px 0 -4px; font-size: 1.1em; color: var(--secondary-text-color); }
  .empty { grid-column: 1 / -1; color: var(--secondary-text-color); padding: 24px 0; }
  @media (max-width: 870px) { .content { grid-template-columns: minmax(0, 1fr); padding: 8px; gap: 8px; } }
`;

class FrameOfMindPanel extends HTMLElement {
  constructor() {
    super();
    this._cards = [];
    this._key = null;
  }

  set hass(hass) {
    this._hass = hass;
    const sensors = artworkSensors(hass);
    const key = sensors.join("|");
    if (key !== this._key) {
      this._key = key;
      this._render(sensors);
    }
    for (const card of this._cards) card.hass = hass;
    if (this._menu) this._menu.hass = hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  _render(sensors) {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const root = this.shadowRoot;
    root.innerHTML = "";
    const style = document.createElement("style");
    style.textContent = PANEL_STYLE;
    const toolbar = el("div", "toolbar");
    this._menu = document.createElement("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    toolbar.append(this._menu, el("div", "name", "Frame of Mind"));
    const content = el("div", "content");
    root.append(style, toolbar, content);

    this._cards = [];
    if (!sensors.length) {
      content.append(el("div", "empty", "Frame of Mind is not set up yet, or is still starting."));
      return;
    }
    for (const sensor of sensors) {
      if (sensors.length > 1) content.append(el("div", "entry", this._hass.states[sensor]?.attributes.friendly_name ?? sensor));
      const main = el("div", "main");
      const side = el("div", "side");
      // On a wide screen the settings take the right-hand column; on a phone everything follows in this order.
      main.append(
        this._card(FrameOfMindCard, { entity: sensor, layout: "stacked", frame: "modern", show_credit: true }),
        this._controls(sensor, ["buttons"]),
        this._card(FrameOfMindUpNextCard, { entity: sensor, count: 6, show_rules: true }),
        this._card(FrameOfMindRecentCard, { entity: sensor, count: 8 }),
        this._controls(sensor, ["pick"]),
      );
      side.append(
        this._card(FrameOfMindSettingsCard, { entity: sensor, title: "Settings" }),
        this._card(FrameOfMindCollectionCard, { entity: sensor }),
      );
      content.append(main, side);
    }
  }

  /** Next artwork and Never show this ("buttons"), and Pick an artwork ("pick"), as Home Assistant's tile cards. */
  _controls(sensor, parts) {
    const holder = document.createElement("div");
    const find = (key) => entryEntities(this._hass, sensor).find((e) => e.translation_key === key)?.entity_id;
    const next = find("next");
    const hide = find("hide");
    const pick = find("artwork_select");
    const tiles = [];
    if (next) tiles.push({ type: "tile", entity: next, name: "Next artwork", icon: "mdi:skip-next" });
    if (hide) {
      tiles.push({
        type: "tile",
        entity: hide,
        name: "Never show this",
        icon: "mdi:eye-off",
        tap_action: {
          action: "perform-action",
          perform_action: "button.press",
          target: { entity_id: hide },
          confirmation: { text: CONFIRM_HIDE },
        },
      });
    }
    const cards = [];
    if (parts.includes("buttons") && tiles.length) {
      cards.push({ type: "grid", columns: tiles.length, square: false, cards: tiles });
    }
    if (parts.includes("pick") && pick) {
      cards.push({ type: "tile", entity: pick, name: "Pick an artwork", features: [{ type: "select-options" }] });
    }
    if (!cards.length) return holder;
    const list = this._cards; // replaced when the page is drawn again
    cardHelpers().then((helpers) => {
      const card = helpers.createCardElement({ type: "vertical-stack", cards });
      card.hass = this._hass;
      list.push(card);
      holder.append(card);
    });
    return holder;
  }

  _card(element, config) {
    const card = new element();
    card.setConfig(config);
    card.hass = this._hass;
    this._cards.push(card);
    return card;
  }
}

function artworkSensors(hass) {
  const sensors = Object.values(hass?.entities ?? {})
    .filter((e) => e.platform === DOMAIN && e.entity_id.startsWith("sensor.") && e.translation_key === "artwork")
    .map((e) => e.entity_id)
    .filter((id) => hass.states[id]);
  return sensors.sort();
}

/* ----- registration ------------------------------------------------------------------------ */

const CARDS = [
  [TAG, FrameOfMindCard, "Frame of Mind", "The painting on your Frame, with its title, artist, date and description."],
  ["frame-of-mind-recent-card", FrameOfMindRecentCard, "Frame of Mind: recently shown", "The works shown lately, newest first."],
  ["frame-of-mind-up-next-card", FrameOfMindUpNextCard, "Frame of Mind: up next", "The works most likely to be chosen next, with their chances."],
  ["frame-of-mind-settings-card", FrameOfMindSettingsCard, "Frame of Mind: settings", "All settings, grouped as general, occasions, seasons and weather."],
  ["frame-of-mind-collection-card", FrameOfMindCollectionCard, "Frame of Mind: collection", "How many works the settings leave, per season, weather type and occasion."],
];

if (!customElements.get("frame-of-mind-panel")) customElements.define("frame-of-mind-panel", FrameOfMindPanel);
if (!customElements.get("frame-of-mind-dialog")) customElements.define("frame-of-mind-dialog", FrameOfMindDialog);
if (!customElements.get("frame-of-mind-setting-row")) {
  customElements.define("frame-of-mind-setting-row", FrameOfMindSettingRow);
}

window.customCards = window.customCards || [];
for (const [tag, element, name, description] of CARDS) {
  if (customElements.get(tag)) continue;
  customElements.define(tag, element);
  window.customCards.push({
    type: tag,
    name,
    description,
    preview: true,
    documentationURL: "https://github.com/fjwillemsen/ha_frame_of_mind#dashboard-cards",
  });
}
