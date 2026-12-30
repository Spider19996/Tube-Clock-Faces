/* What every part of the window uses: talking to Python, texts, widgets, dialogs and files.
 *
 * All state lives in Python (studio/). app.call("name", {…}) runs Studio.do_name(…) there, stores the new
 * app.view and draws the main window again. It returns what do_name returned.
 *
 * Every text for the user is written as say("...") at the place where it is used, so that
 * languages/check.py finds it.
 */
"use strict";

const app = (() => {
  const app = { view: null, texts: {}, screens: {}, render: () => {} };
  const DESKTOP = new URLSearchParams(location.hash.slice(1)).get("desktop");     // the token of the program
  const STORE = "tubesmith-settings";

  // ---- Texts ----

  app.say = (message, ...values) => {
    const found = app.texts[message] || message.split("|")[0];
    let number = 0;
    return found.replace(/\{(\d*)(?::\.(\d)f)?\}/g, (_, index, digits) => {
      const value = values[index ? Number(index) : number++];
      return digits === undefined ? value : Number(value).toFixed(Number(digits));
    });
  };

  // ---- Python ----

  let host;

  function webHost() {
    const worker = new Worker("worker.js");
    const waiting = new Map();
    let last = 0;
    worker.onmessage = ({ data }) => {
      if (data.progress) { document.querySelector("#loadingText").textContent = data.progress; return; }
      const entry = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.failed) entry.reject(new Error(data.failed));
      else entry.resolve(data.result);
    };
    return (action, args) => new Promise((resolve, reject) => {
      waiting.set(++last, { resolve, reject });
      worker.postMessage({ id: last, action, args });
    });
  }

  function desktopHost(token) {
    return async (action, args) => {
      const response = await fetch("/call", {
        method: "POST", headers: { "Content-Type": "application/json", "X-Token": token },
        body: JSON.stringify({ action, args }),
      });
      if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
      return response.json();
    };
  }

  let queue = Promise.resolve();
  let working = 0, timer = null;

  function busy(change) {
    working += change;
    clearTimeout(timer);
    if (working) timer = setTimeout(() => document.body.classList.add("busy"), 250);
    else document.body.classList.remove("busy");
  }

  function take(result) {
    const { view, files, requests } = result;
    if (view.texts) app.texts = view.texts;
    app.view = view;
    if (!view.desktop) {
      try { localStorage.setItem(STORE, JSON.stringify(view.settings)); } catch { /* private window */ }
    }
    for (const [name, value] of Object.entries(view.theme)) document.documentElement.style.setProperty("--" + name, value);
    app.render();
    for (const file of files) download(file.name, file.data);
    for (const { screen, ...args } of requests) setTimeout(() => app.screens[screen](args));
  }

  /** Run an action in Python. Calls run one after the other. */
  app.call = (action, args = {}) => {
    busy(1);
    const done = queue.then(() => host(action, args)).then((result) => {
      take(result);
      return result.reply;
    }).catch((error) => {
      console.error(action, error);
      app.ask(String(error.message || error), [[app.say("Close"), null]]);
    }).finally(() => busy(-1));
    queue = done;
    return done;
  };

  const streams = new Map();

  /** For sliders and painting: while a call runs, only the newest one waits. "begin" is never lost. */
  app.stream = (action, args = {}) => {
    const running = streams.get(action);
    if (running) {
      running.next = { ...args, begin: args.begin || running.next?.begin };
      return running.done;
    }
    const entry = { next: null };
    streams.set(action, entry);
    entry.done = (async () => {
      let now = args;
      while (now) {
        entry.next = null;
        await app.call(action, now);
        now = entry.next;
      }
      streams.delete(action);
    })();
    return entry.done;
  };

  // ---- Elements ----

  /** el("div", {class: "row", onclick: f}, child, "text", [more]) */
  app.el = (tag, props = {}, ...children) => {
    const element = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
      else if (key === "class") element.className = value;
      else if (key === "style") element.style.cssText = value;
      else if (key in element && typeof value !== "string") element[key] = value;
      else element.setAttribute(key, value);
    }
    element.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
    return element;
  };

  /** An explanation below the mouse, hidden if the user turned them off in the settings. */
  app.hint = (message) => (app.view?.settings.hints ? message : undefined);

  app.button = (label, onclick, { primary, chosen, marked, quiet, large, disabled, title, id } = {}) =>
    app.el("button", {
      type: "button", id, title, onclick, disabled,
      class: ["button", primary && "primary", chosen && "chosen", marked && "marked", quiet && "quiet",
        large && "large"].filter(Boolean).join(" "),
    }, label);

  /**
   * A label, a line with a knob and the value. A double click goes back to the start value.
   * onInput(value, begin) runs while the knob moves, begin is true for the first value of a move.
   * Returns the element with element.set(value, enabled).
   */
  app.slider = ({ label, low, high, start, value = start, unit = "", words, disabled, onInput, onRelease }) => {
    const text = words || ((number) => Math.round(number) + unit);
    const input = app.el("input", { type: "range", min: String(low), max: String(high), step: "1" });
    const output = app.el("output");
    const element = app.el("label", { class: "slider" }, app.el("span", {}, label), input, output);
    let held = false, current = value;
    element.set = (next, enabled = true) => {
      current = next;
      input.disabled = !enabled;
      element.classList.toggle("off", !enabled);
      if (!held) input.value = next;
      output.textContent = text(next);
    };
    const move = (next) => {
      const begin = !held;
      held = true;
      current = next;
      output.textContent = text(next);
      onInput(next, begin);
    };
    const release = () => {
      if (!held) return;
      held = false;
      onRelease?.();
    };
    input.addEventListener("input", () => move(Number(input.value)));
    for (const type of ["change", "pointerup", "pointercancel", "blur"]) input.addEventListener(type, release);
    element.held = () => held;
    input.addEventListener("dblclick", () => {
      input.value = start;
      held = false;
      move(start);
      held = false;
    });
    element.set(value, !disabled);
    return element;
  };

  // ---- Dialogs and menus ----

  const layers = [];

  /**
   * A dialog in front of the window. Returns {element, box, body, foot, close(), title(text)}.
   * onCancel runs for Escape, without it the dialog just closes. onKey(event) gets the other keys.
   * onClose runs whenever it is closed.
   */
  app.dialog = ({ title, onCancel, onClose, onKey, width } = {}) => {
    app.closeMenu();
    const heading = app.el("h2", {}, title || "");
    const body = app.el("div", { class: "body" });
    const foot = app.el("footer");
    // Every dialog can be left with this, even without a keyboard or if its own buttons are missing
    const cross = app.el("button", { type: "button", class: "dialog-close", title: app.say("Close"),
      "aria-label": app.say("Close"), onclick: () => (dialog.onCancel || dialog.close)() }, "\u00d7");
    const box = app.el("div", { class: "dialog", role: "dialog", tabindex: "-1", style: width ? `width:${width}px` : "" },
      app.el("header", {}, heading, cross), body, foot);
    const element = app.el("div", { class: "layer" }, box);
    const before = document.activeElement;
    const dialog = {
      element, box, body, foot, onCancel, onKey, closed: false,
      title: (text) => { heading.textContent = text; },
      close: () => {
        if (dialog.closed) return;
        dialog.closed = true;
        layers.splice(layers.indexOf(dialog), 1);
        element.remove();
        app.closeMenu();
        onClose?.();
        before?.focus?.();
      },
    };
    layers.push(dialog);
    document.querySelector("#layers").append(element);
    box.focus();
    return dialog;
  };

  app.dialogOpen = () => layers.length > 0;

  /** Ask something. Every answer is [text, result], the first is the large button. null if it was closed. */
  app.ask = (message, answers) => new Promise((resolve) => {
    let result = null;
    const dialog = app.dialog({ title: "Tubesmith", width: 460, onClose: () => resolve(result) });
    dialog.body.append(app.el("p", { style: "font-size:14px; white-space:pre-line; margin:0" }, message));
    dialog.foot.append(app.el("span", { class: "spacer" }), ...answers.map(([label, value], number) =>
      app.button(label, () => { result = value; dialog.close(); }, { large: true, primary: !number })).reverse());
    dialog.foot.querySelector(".primary")?.focus();
  });

  let menu = null;

  app.closeMenu = () => { menu?.remove(); menu = null; };

  /** A small menu at a point of the window. Items are [text, action], null is a line. */
  app.menu = (x, y, items) => {
    app.closeMenu();
    menu = app.el("div", { class: "menu", role: "menu" }, items.map((item) => item ?
      app.el("button", { type: "button", role: "menuitem", onclick: () => { app.closeMenu(); item[1](); } }, item[0]) :
      app.el("hr")));
    document.body.append(menu);
    menu.style.left = Math.max(4, Math.min(x, innerWidth - menu.offsetWidth - 4)) + "px";
    menu.style.top = Math.max(4, y + menu.offsetHeight > innerHeight - 4 ? y - menu.offsetHeight : y) + "px";
    menu.firstChild?.focus();
  };

  addEventListener("pointerdown", (event) => { if (menu && !menu.contains(event.target)) app.closeMenu(); }, true);

  addEventListener("keydown", (event) => {
    if (menu) {
      if (event.key === "Escape") { app.closeMenu(); event.preventDefault(); }
      return;
    }
    const top = layers.at(-1);
    if (!top) return;
    if (event.key === "Escape") {
      event.preventDefault();
      (top.onCancel || top.close)();
    } else {
      top.onKey?.(event);
    }
  });

  // ---- Colors and files ----

  /** Ask for a color, gives #rrggbb or null. */
  app.pickColor = (start = "#1a2a6c") => new Promise((resolve) => {
    let result = null;
    const say = app.say;
    const dialog = app.dialog({ title: say("Choose a color"), width: 340, onClose: () => resolve(result) });
    const picker = app.el("input", { type: "color", value: start, style: "width:100%; height:90px; border:0; padding:0; background:none" });
    const code = app.el("input", { class: "text-field", value: start, maxlength: "7", style: "width:100%" });
    picker.addEventListener("input", () => { code.value = picker.value; });
    code.addEventListener("input", () => { if (/^#[0-9a-f]{6}$/i.test(code.value)) picker.value = code.value; });
    const done = () => { result = picker.value.toLowerCase(); dialog.close(); };
    code.addEventListener("keydown", (event) => { if (event.key === "Enter") done(); });
    dialog.body.append(app.el("div", { class: "column", style: "align-items:stretch" }, picker, code));
    dialog.foot.append(app.el("span", { class: "spacer" }), app.button(say("Cancel"), dialog.close, { large: true }),
      app.button(say("Done"), done, { primary: true, large: true }));
  });

  function download(name, data) {
    const bytes = Uint8Array.from(atob(data), (letter) => letter.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
    app.el("a", { href: url, download: name }).click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  const base64 = (file) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.slice(reader.result.indexOf(",") + 1));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });

  /** Send files to Python. Takes [{file, name}] and returns their paths there. */
  app.upload = async (entries) => {
    let files;
    try {
      files = await Promise.all(entries.map(async ({ file, name }) => ({ name, data: await base64(file) })));
    } catch {
      await app.ask(app.say("These files cannot be read."), [[app.say("Close"), null]]);
      return [];
    }
    return files.length ? (await app.call("upload", { files })) || [] : [];
  };

  const ACCEPT = {
    image: ".png,.bmp,.jpg,.jpeg,.gif,.webp,.tif,.tiff", face: ".gz,.tgz,.tubesmith", font: ".ttf,.otf",
    archive: ".gz,.tgz",
  };

  /** A file dialog. Kind is image, folder, face, font or archive. Gives the paths for Python, [] if canceled. */
  app.choose = (kind) => {
    // Without a file dialog of the computer the page asks itself
    if (app.view.desktop) return app.call("pick", { kind }).then((paths) => paths || chooseHere(kind));
    return chooseHere(kind);
  };

  function chooseHere(kind) {
    return new Promise((resolve) => {
      const input = app.el("input", { type: "file", accept: ACCEPT[kind], multiple: kind === "image" });
      if (kind === "folder") input.webkitdirectory = true;
      input.addEventListener("change", async () => resolve(await app.upload(
        [...input.files].map((file) => ({ file, name: file.webkitRelativePath || file.name })))));
      input.addEventListener("cancel", () => resolve([]));
      input.click();
    });
  }

  // ---- Start ----

  app.start = async () => {
    try {
      host = DESKTOP ? desktopHost(DESKTOP) : webHost();
      let settings = {};
      try { settings = JSON.parse(localStorage.getItem(STORE)) || {}; } catch { /* broken or blocked */ }
      if (!DESKTOP) await host("start", { settings, language: navigator.language });
      take(await host("boot", {}));
      document.querySelector("#loading").hidden = true;
      document.querySelector("#app").hidden = false;
      app.started?.();
    } catch (error) {
      console.error(error);
      document.querySelector("#loadingText").textContent = "Tubesmith could not start: " + (error.message || error);
    }
  };

  return app;
})();
