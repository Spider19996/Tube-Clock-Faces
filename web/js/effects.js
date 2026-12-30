/* The dialog for the effects. Its state is in studio/effects.py, every action returns what has to be shown. */
"use strict";

/** Choose effects and see them at once. With only it is for this single image. */
app.screens.effects = async ({ only = null } = {}) => {
  const { el, button, say, hint } = app;
  const first = await app.call("effects_open", { only });
  if (!first) return;

  const dialog = app.dialog({ title: say("Effects"), onCancel: () => finish(false), onKey: key });
  dialog.box.classList.add("effects");
  let shown = first, drawing = 0, finished = false;

  // ---- Talking to Python ----

  let moves = null, moving = null;

  /** While a picture is made, the newest value of every slider waits. */
  function slide(name, id, value, begin) {
    if (moves?.name !== name) moves = { name, values: {}, begin: false };
    moves.values[id] = value;
    moves.begin ||= begin;
    moving ||= sendMoves();
  }

  async function sendMoves() {
    while (moves) {
      const now = moves;
      moves = null;
      const reply = await app.call("effects_set", now);
      if (dialog.closed) break;
      if (reply) show(reply, false);
      else tell(app.view.message);
    }
    moving = null;
  }

  /** Any other click. The sliders are finished first, so that no value gets lost. */
  async function act(action, args) {
    if (moving) await moving;
    if (dialog.closed) return;
    const reply = await app.call("effects_" + action, args);
    if (dialog.closed) return;
    if (reply) show(reply, true);
    else tell(app.view.message);
  }

  async function finish(keep) {
    if (finished) return;
    finished = true;
    if (keep && moving) await moving;
    dialog.close();
    app.call("effects_close", { keep });
  }

  function key(event) {
    if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "z") act("undo");
    else if (event.key === "PageUp") act("step", { by: -1 });
    else if (event.key === "PageDown") act("step", { by: 1 });
    else return;
    event.preventDefault();
  }

  /** The small pictures come bit by bit, clicks in between do not have to wait for all of them. */
  async function drawLooks() {
    const mine = ++drawing;
    for (let start = 0; start !== null;) {
      if (moving) await moving;
      if (finished || mine !== drawing) return;
      const reply = await app.call("effects_looks", { start });
      if (!reply || dialog.closed || mine !== drawing) return;
      for (const [name, url] of Object.entries(reply.pictures)) looks.get(name).querySelector("img").src = url;
      start = reply.next;
    }
  }

  // ---- The left side ----

  const all = button(say("All images"), () => act("scope", { single: false }));
  const single = button(say("Only this image"), () => act("scope", { single: true }));
  const withAll = button(say("Plus the effects of all images"), () => act("with_all"), {
    title: hint(say("On: this image also has the effects of all images. Off: it only has its own ones.")) });
  withAll.classList.add("with-all");

  const looks = new Map(first.looks.map(({ name, title }) => [name, el("button", {
    type: "button", class: "look", onclick: () => act("look", { name }),
  }, el("img", { alt: "" }), el("span", {}, title))]));
  const surprise = button(say("Surprise"), () => act("surprise"), {
    title: hint(say("A random mix of effects. Every click makes a new one.")) });

  const effects = new Map();
  const groups = first.groups.map((group) => el("div", { class: "group" },
    el("span", { class: "muted small" }, group.title),
    el("div", { class: "row" }, group.effects.map(({ name, title }) => {
      effects.set(name, button(title, () => act("click", { name })));
      return effects.get(name);
    }))));

  const left = el("div", { class: "choice" },
    el("div", { class: "row scope" }, all, single, withAll),
    el("h3", { class: "heading" }, say("Ready-made looks")),
    el("div", { class: "looks" + (first.weather ? " square" : "") }, ...looks.values(), surprise),
    el("h3", { class: "heading" }, say("Single effects")), groups);

  // ---- The right side ----

  const title = el("span", { class: "image-title" });
  const ownNote = el("span", { class: "muted" });
  const sample = el("img", { alt: "" });
  const values = el("div", { class: "values" });
  const right = el("div", { class: "panel" },
    el("div", { class: "row head" }, title, ownNote, el("span", { class: "spacer" }),
      button("\u2039", () => act("step", { by: -1 })), button("\u203a", () => act("step", { by: 1 }))),
    el("div", { class: "sample" }, sample), values);

  async function chooseBehind(picture) {
    if (picture) return act("behind", { path: "" });
    const paths = await app.choose("image");
    if (paths?.length) act("behind", { path: paths[0] });
  }

  function colorRow(name, picture, { key: id, label, own, like, start, paint }) {
    const set = (value) => act("set", { name, values: { [id]: value }, begin: true });
    const pick = async () => {
      const color = await app.pickColor(start);
      if (color) set(color);
    };
    return el("div", { class: "color" }, el("span", { class: "muted" }, label),
      el("button", { type: "button", class: "swatch" + (like ? "" : " chosen"), "aria-label": label, onclick: pick },
        el("i", {}, paint.map((color) => el("b", { style: "background:" + color })))),
      name === "background" && button(picture ? say("Remove picture") : say("Choose a picture"),
        () => chooseBehind(picture), { chosen: !!picture }),
      own && button(say("Like the image"), () => set("own"), { chosen: like }));
  }

  /** The sliders and colors of the chosen effect. */
  function showSettings(settings) {
    if (!settings) {
      values.replaceChildren(el("p", { class: "muted empty" },
        say("Choose a look or add an effect.\nYou can combine as many as you like.")));
      return;
    }
    const { name, picture } = settings;
    values.replaceChildren(
      el("div", { class: "row head" }, el("span", { class: "image-title" }, settings.title),
        el("span", { class: "spacer" }), button(say("Remove"), () => act("remove"))),
      ...settings.sliders.map(({ key: id, ...slider }) => app.slider({
        ...slider, onInput: (value, begin) => slide(name, id, value, begin) })),
      ...settings.colors.map((color) => colorRow(name, picture, color)));
  }

  // ---- The bottom ----

  const undo = button(say("Undo"), () => act("undo"), { large: true });
  const note = el("span", { class: "note small" });
  dialog.foot.append(undo, note, button(say("Cancel"), () => finish(false), { large: true }),
    button(say("Done"), () => finish(true), { primary: true, large: true }));

  function tell(problem) {
    note.textContent = problem || say("Click an effect to add it, click it again for its settings.");
    note.classList.toggle("bad", !!problem);
    note.classList.toggle("muted", !problem);
  }

  /** Show a reply. The settings stay as they are while one of their sliders moves. */
  function show(reply, settings) {
    const other = reply.key !== shown.key;
    shown = reply;
    if (reply.picture) sample.src = reply.picture;
    title.textContent = reply.title;
    ownNote.textContent = reply.hasOwn ? say("has own effects") : "";
    all.classList.toggle("chosen", !reply.single);
    single.classList.toggle("chosen", reply.single);
    withAll.classList.toggle("chosen", reply.withAll);
    withAll.hidden = !reply.single;
    for (const [name, look] of looks) look.classList.toggle("chosen", name === reply.look);
    for (const [name, effect] of effects) {
      effect.classList.toggle("chosen", name === reply.chosen);
      effect.classList.toggle("marked", reply.effects.includes(name));
    }
    undo.disabled = !reply.canUndo;
    if (settings) showSettings(reply.settings);
    tell(reply.problem);
    if (other) drawLooks();
  }

  dialog.body.append(left, right);
  show(first, true);
  drawLooks();
};
