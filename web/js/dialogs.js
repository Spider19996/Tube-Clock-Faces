/* The smaller dialogs: preview, splitting an image, fonts, checking a file, the settings and the credits. */
"use strict";

(() => {
  const { el, button, say } = app;
  const REPOSITORY = "https://github.com/Spider19996/Tubesmith-Clock-Faces";
  const FIRMWARE = "https://github.com/judge2005/EleksTubeIPS";

  /** Like app.stream, but with the replies: show(reply, last) runs for each, last is false if a newer call waits. */
  function newest(action, show) {
    let running = false, next = null;
    return async (args) => {
      next = args;
      if (running) return;
      running = true;
      while (next) {
        const now = next;
        next = null;
        const reply = await app.call(action, now);
        show(reply, !next);
      }
      running = false;
    };
  }

  const spacer = () => el("span", { class: "spacer" });

  // ---- A picture or an animation of the finished face ----

  app.screens.preview = async () => {
    const start = await app.call("dialogs_preview_start");
    if (!start) return;
    const face = app.view.kind === "face";
    const all = start.keys.map(({ key }) => key);
    const work = { tubes: false, moving: true, all_colors: false, height: 100, time: 7, keys: all };
    let timer = null;

    const dialog = app.dialog({ title: say("Save a preview"), onClose: () => clearTimeout(timer) });
    const sample = el("img", { alt: "", hidden: true });
    const about = el("p", { class: "preview-about small muted" });
    const save = button("", store, { primary: true, large: true, disabled: true });

    const build = newest("dialogs_preview", (made, last) => {
      if (dialog.closed || !made) return;
      sample.hidden = !made.image;
      if (made.image) {
        const factor = Math.min(1.5, 400 / made.width, 400 / made.height);
        sample.style.width = Math.max(1, Math.round(made.width * factor)) + "px";
        sample.src = made.image;
      }
      about.textContent = made.about;
      about.className = "preview-about small " + made.level;
      if (last) save.disabled = !made.image;
    });

    /** Show the new choice at once and make the file a moment later. */
    function change(values) {
      Object.assign(work, values);
      if ("tubes" in values) work.time = values.tubes ? 10 : 7;
      show();
      clearTimeout(timer);
      timer = setTimeout(() => build({ ...work }), 120);
    }

    const updates = [];
    const show = () => updates.forEach((update) => update());

    function choice(label, chosen, onclick, { enabled = () => true, title } = {}) {
      const element = button(label, onclick, { title });
      updates.push(() => {
        element.classList.toggle("chosen", chosen());
        element.disabled = !enabled();
      });
      return element;
    }

    /** A row with a title and buttons, only one of them is chosen. */
    const line = (title, name, entries) => [el("h3", {}, title), el("div", { class: "row" },
      entries.map(([value, label]) => choice(label, () => work[name] === value, () => change({ [name]: value }))))];

    const usable = () => !(work.tubes && face);
    const speed = app.slider({ label: say("Per image"), low: 1, high: 30, start: 7, words: (value) => (value / 10).toFixed(1) + " s",
      onInput: (value) => change({ time: value }) });
    updates.push(() => {
      speed.set(work.time, work.moving);
      save.textContent = work.moving ? say("Save GIF") : say("Save PNG");
    });

    async function store() {
      save.disabled = true;
      clearTimeout(timer);
      const saved = await app.call("dialogs_preview_save", { ...work });
      if (saved !== false) return dialog.close();
      save.disabled = false;          // canceled, the choice may have changed meanwhile
      return build({ ...work });
    }

    dialog.body.append(el("div", { class: "preview" },
      el("div", { class: "preview-sample" }, sample),
      el("div", { class: "panel preview-panel" },
        line(say("Show"), "tubes", [[false, say("One image after the other")],
          [true, face ? say("The clock, running") : say("Six tubes")]]),
        line(say("File"), "moving", [[true, say("GIF, moving")], [false, say("PNG, all in one picture")]]),
        face && line(say("Color"), "all_colors", [[false, say("As shown")], [true, say("All 6 colors")]]),
        el("h3", {}, say("Images in it")),
        el("div", { class: "preview-keys" }, start.keys.map(({ key, label, title }) => choice(label,
          () => work.keys.includes(key) && usable(),
          () => change({ keys: work.keys.includes(key) ? work.keys.filter((other) => other !== key) : [...work.keys, key] }),
          { enabled: usable, title: title ? app.hint(title) : undefined }))),
        el("div", { class: "row" }, start.groups.map(([label, keys]) =>
          choice(label, () => false, () => change({ keys: [...keys] }), { enabled: usable }))),
        line(say("Size"), "height", [[50, say("Small")], [100, say("Normal")], [200, say("Large")]]),
        speed)));
    dialog.foot.append(about, spacer(), button(say("Cancel"), dialog.close, { large: true }), save);
    show();
    build({ ...work });
  };

  // ---- One large image with all digits ----

  app.screens.split = async ({ path }) => {
    const image = await app.call("dialogs_split_start", { path });
    if (!image) return;                 // the main window tells why
    const cells = { automatic: image.automatic, columns: image.columns, rows: image.rows };
    const count = image.found.length;
    const ratio = Math.min(800 / image.width, 400 / image.height);
    const dialog = app.dialog({ title: say("Split an image") });
    const marks = el("div", { class: "split-marks" });
    const free = { on: false, boxes: [], drawing: null };     // parts marked by hand, in pixels of the image
    const order = el("input", { class: "text-field", type: "text", value: image.order, spellcheck: "false",
      autocapitalize: "off", "aria-label": say("Order"), oninput: () => show() });
    const itself = button(say("Automatic"), () => { free.on = false; cells.automatic = true; show(); });
    const byHand = button(say("Free selection"), () => { free.on = true; show(); });
    const help = el("p", { class: "muted small split-draw" }, say("Drag over the image to mark each part."));
    const size = el("span");
    const accept = button(say("Use these images"), done, { primary: true, large: true });

    // The same parts as grid_pieces() in tubesmith.py, which cuts them in the end
    const part = (whole, number, of) => Math.floor(whole * number / of);
    const boxes = () => free.on ? [...free.boxes, ...(free.drawing ? [free.drawing] : [])] : cells.automatic ? image.found : [...Array(cells.rows).keys()].flatMap((y) =>
      [...Array(cells.columns).keys()].map((x) => [
        part(image.width, x, cells.columns), part(image.height, y, cells.rows),
        part(image.width, x + 1, cells.columns), part(image.height, y + 1, cells.rows)]));

    const labels = () => order.value.toLowerCase().replaceAll(",", " ").split(/\s+/).filter(Boolean)
      .map((word) => image.names.includes(word) ? word : null);

    function show() {
      const names = labels(), places = boxes();
      marks.replaceChildren(...places.map(([left, top, right, bottom], number) => el("div", {
        class: names[number] ? "named" : "",
        style: `left:${left / image.width * 100}%; top:${top / image.height * 100}%;` +
          `width:${(right - left) / image.width * 100}%; height:${(bottom - top) / image.height * 100}%`,
      }, names[number] && el("b", {}, names[number]), free.on && number < free.boxes.length &&
        el("button", { type: "button", title: say("Remove"), "aria-label": say("Remove"),
          onpointerdown: (event) => event.stopPropagation(),
          onclick: () => { free.boxes.splice(number, 1); show(); } }, "\u00d7"))));
      itself.classList.toggle("chosen", !free.on && cells.automatic);
      itself.disabled = !count;
      byHand.classList.toggle("chosen", free.on);
      marks.classList.toggle("free", free.on);
      help.hidden = !free.on;
      size.textContent = free.on ? say("{} marked", free.boxes.length) : cells.automatic ? say("{} found", count) :
        say("{} columns, {} rows", cells.columns, cells.rows);
      accept.disabled = !names.slice(0, places.length).some(Boolean);
    }

    // Where the mouse or finger is, in pixels of the image
    function spot(event) {
      const box = marks.getBoundingClientRect();
      const within = (value, whole) => Math.round(Math.min(Math.max(value, 0), 1) * whole);
      return [within((event.clientX - box.left) / box.width, image.width),
        within((event.clientY - box.top) / box.height, image.height)];
    }

    let anchor = null;
    marks.addEventListener("pointerdown", (event) => {
      if (!free.on || event.button) return;
      event.preventDefault();
      marks.setPointerCapture(event.pointerId);
      anchor = spot(event);
    });
    marks.addEventListener("pointermove", (event) => {
      if (!anchor) return;
      const [x, y] = spot(event);
      free.drawing = [Math.min(x, anchor[0]), Math.min(y, anchor[1]), Math.max(x, anchor[0]), Math.max(y, anchor[1])];
      show();
    });
    const finish = () => {
      const box = free.drawing;
      // A mere click is no part
      if (box && box[2] - box[0] > image.width / 200 && box[3] - box[1] > image.height / 200) free.boxes.push(box);
      anchor = free.drawing = null;
      show();
    };
    marks.addEventListener("pointerup", finish);
    marks.addEventListener("pointercancel", finish);

    function resize(name, by) {
      free.on = false;
      cells.automatic = false;
      cells[name] = Math.min(Math.max(cells[name] + by, 1), 20);
      show();
    }

    function done() {
      const args = { ...cells, labels: labels(), boxes: free.on ? free.boxes : null };
      dialog.close();
      app.call("dialogs_split", args);
    }

    const stepper = (title, name) => [el("span", { class: "muted" }, title),
      button("\u2212", () => resize(name, -1)), button("+", () => resize(name, 1)), el("span")];

    dialog.body.append(
      el("div", { class: "split-sheet", style: `width:${Math.max(1, Math.round(image.width * ratio))}px` },
        el("img", { src: image.image, alt: "" }), marks),
      help,
      el("div", { class: "row split-row" }, itself, byHand, el("span"), stepper(say("Columns"), "columns"),
        stepper(say("Rows"), "rows"), size),
      el("label", { class: "split-order" }, el("span", { class: "muted" }, say("Order")), order));
    dialog.foot.append(
      el("span", { class: "muted small split-help" },
        say("Change the order if the image starts with 1. Use - to skip a part.")),
      spacer(), button(say("Cancel"), dialog.close, { large: true }), accept);
    show();
  };

  // ---- A face from a font ----

  app.screens.font = async () => {
    const desktop = app.view.desktop;
    const dialog = app.dialog({ title: say("Choose a font") });
    let fonts = [], matching = [], position = -1, chosen = null;       // chosen is the path of the font
    const sample = el("img", { alt: "", hidden: true });
    const problem = el("p", { class: "bad" });
    const accept = button(say("Use this font"), () => use(chosen), { primary: true, large: true, disabled: true });
    const search = el("input", { type: "text", spellcheck: "false", "aria-label": say("Search"), oninput: () => list() });
    const names = el("div", { class: "font-list panel", role: "listbox" });

    const draw = newest("dialogs_font_sample", (made) => {
      if (dialog.closed || !made || made.path !== chosen) return;
      sample.src = made.image;
      sample.hidden = false;
      problem.textContent = made.problem;
      accept.disabled = !!made.problem;
    });

    function show(path) {
      chosen = path;
      accept.disabled = true;
      if (path) return draw({ path });
      sample.hidden = true;
      problem.textContent = "";
      return null;
    }

    function use(path) {
      dialog.close();
      app.call("dialogs_font", { path });
    }

    function select(number) {
      names.children[position]?.removeAttribute("aria-selected");
      position = number;
      const row = names.children[number];
      row?.setAttribute("aria-selected", "true");
      row?.scrollIntoView({ block: "nearest" });
      show(matching[number]?.[1] || null);
    }

    function list() {
      const wanted = search.value.toLowerCase().trim();
      matching = fonts.filter(([title]) => title.toLowerCase().includes(wanted));
      position = -1;
      names.replaceChildren(...matching.map(([title], number) => el("div", {
        role: "option", onclick: () => select(number), ondblclick: () => { if (!accept.disabled) use(chosen); },
      }, title)));
      select(matching.length ? 0 : -1);
    }

    async function fromFile() {
      const [path] = await app.choose("font");
      if (!path || dialog.closed) return;
      if (desktop) use(path);
      else show(path);
    }

    const file = button(say("Choose a font file"), fromFile, { large: true });
    dialog.body.append(el("div", { class: "fonts" },
      desktop && el("div", { class: "font-names" },
        el("label", { class: "text-field font-search" }, el("span", { class: "muted" }, say("Search")), search), names),
      el("div", { class: "font-sample" }, sample, problem)));
    dialog.foot.append(spacer(), button(say("Cancel"), dialog.close, { large: true }), file, accept);
    if (!desktop) {
      dialog.body.prepend(el("p", { class: "muted font-help" },
        say("Choose a font file (ttf or otf) to see its digits. The program for your computer also lists all installed fonts.")));
      file.focus();
      return;
    }
    dialog.onKey = (event) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      if (step && matching.length) {
        event.preventDefault();
        select(Math.min(Math.max(position + step, 0), matching.length - 1));
      } else if (event.key === "Enter" && event.target.tagName !== "BUTTON" && !accept.disabled) {
        event.preventDefault();
        use(chosen);
      }
    };
    search.focus();
    names.textContent = say("Looking for fonts ...");
    fonts = await app.call("dialogs_fonts") || [];
    if (!dialog.closed) list();
  };

  // ---- Checking a finished file ----

  app.screens.check = async () => {
    if (app.view.hasArchive) return report("dialogs_check");
    const [path] = await app.choose("archive");
    return path && report("dialogs_check", { path });
  };

  /** Show if the clock can use a file, and what could be better. */
  async function report(action, args) {
    const dialog = app.dialog({ title: say("Check file"), width: 548 });
    dialog.body.append(el("p", { class: "muted check-line" }, say("Checking the file ...")));
    const result = await app.call(action, args);
    if (dialog.closed) return;
    if (!result) { dialog.close(); return; }        // the main window tells why

    async function another() {
      const [path] = await app.choose("archive");
      if (!path || dialog.closed) return;
      dialog.close();
      report("dialogs_check", { path });
    }

    const improve = () => { dialog.close(); report("dialogs_improve"); };
    dialog.body.replaceChildren(
      el("p", { class: "muted check-line" }, result.title),
      el("p", { class: "title check-line " + result.level }, result.verdict),
      result.sizes && el("p", { class: "check-line" }, result.sizes),
      ...result.notes.map(({ level, label, text }) => el("div", { class: "check-note" },
        el("b", { class: "small " + level }, label), el("span", { class: level === "muted" ? "muted" : "" }, text))),
      result.better && el("p", { class: "muted small check-better" }, result.better));
    const close = button(say("Close"), dialog.close, { large: true, primary: !result.better });
    dialog.foot.append(button(say("Check another file"), another, { large: true }), spacer(),
      ...(result.better ? [button(say("Save improved copy"), improve, { large: true, primary: true })] : []), close);
  }

  // ---- Settings ----

  let page = 0;         // stays for the next time

  /** Everything here works at once and is kept for the next start. */
  app.screens.settings = async () => {
    const languages = await app.call("dialogs_languages") || [];
    const dialog = app.dialog({});
    const note = el("span", { class: "muted small" }, "Tubesmith " + app.view.version);

    async function change(values, action = "dialogs_settings") {
      const result = await app.call(action, action === "dialogs_settings" ? { values } : {});
      if (dialog.closed) return;
      if (result) {
        note.textContent = result.text;
        note.className = "small " + result.level;
      }
      draw();
    }

    async function restore() {
      if (await app.ask(say("Reset all settings to their defaults? Your images are not changed."),
        [[say("Restore defaults"), true], [say("Cancel"), false]])) change({}, "dialogs_defaults");
    }

    async function chooseFolder() {
      const [folder] = await app.choose("folder");
      if (folder) change({ folder });
    }

    function chooseLanguage(event) {
      const box = event.currentTarget.getBoundingClientRect();
      app.menu(box.left, box.bottom + 4, [["", say("Like the computer")], ...languages].map(([code, title]) =>
        [title, () => change({ language: code })]));
    }

    /** One setting: the title with an explanation, and a button for every choice. */
    function entry(key, title, about, choices) {
      const now = app.view.settings[key];
      return el("div", { class: "setting" },
        el("div", {}, title, el("span", { class: "muted" }, about)),
        el("div", { class: "row" }, choices.map(([value, label]) =>
          button(label, () => change({ [key]: value }), { chosen: now === value }))));
    }

    /** Write everything in the current language and with the current choices. */
    function draw() {
      const { settings, desktop, colorChoices } = app.view;
      const focused = [...dialog.box.querySelectorAll("button")].indexOf(document.activeElement);
      const onOff = [[true, say("On")], [false, say("Off")]];
      const language = languages.find(([code]) => code === settings.language)?.[1] || say("Like the computer");
      const place = settings.folder;
      const pages = [
        [say("Appearance"),
          entry("theme", say("Theme"), say("OLED has a real black background."),
            [["dark", say("Dark")], ["light", say("Light")], ["oled", say("OLED")]]),
          el("div", { class: "setting" },
            el("div", {}, say("Language"), el("span", { class: "muted" }, say("For everything in this window."))),
            button(language + "  \u25be", chooseLanguage)),
          entry("rainbow", say("Rainbow name"), say("The name Tubesmith glows in all colors."), onOff),
          entry("hours", say("Clock in the preview"), say("How the tubes show the time."),
            [[24, say("24 hours")], [12, say("12 hours")]])],
        [say("New images"),
          entry("quality", say("Quality"), say("Colors per image to start with."),
            [[null, say("Auto")], ...colorChoices.map((number) => [number, String(number)])]),
          entry("enlarge", say("Enlarge small images"), say("Scale them up until they fill the tube."), onOff)],
        [say("Saving"),
          // A browser has its own folder for downloads
          desktop && el("div", { class: "setting" },
            el("div", {}, say("Finished files"),
              el("span", { class: "muted" }, say("Projects and previews start there as well."))),
            el("div", { class: "row" },
              button(say("Next to the images"), () => change({ folder: "" }), { chosen: !place }),
              button(say("Always in ..."), chooseFolder, { chosen: !!place }))),
          desktop && place && el("p", { class: "muted setting-folder" },
            place.length < 58 ? place : "... " + place.slice(-54)),
          entry("small", say("Images with 2 bits"),
            say("The smallest files. Off for a firmware from before February 2024."), onOff)],
        [say("Behavior"),
          entry("slides", say("Slide shows"), say("Show the tab for the slide shows of the clock."), onOff),
          entry("hints", say("Explanations"), say("Show them when the mouse rests on a button."), onOff),
          entry("check", say("Check opened files"), say("Look at a .tar.gz right away, if the clock can use it."), onOff),
          entry("ask", say("Ask before closing"), say("If there are changes that are not saved in a project."), onOff)],
      ];
      dialog.title(say("Settings"));
      dialog.body.replaceChildren(
        el("div", { class: "row", role: "tablist" }, pages.map(([title], number) =>
          button(title, () => { page = number; draw(); }, { quiet: true, chosen: number === page }))),
        // All pages are in the same place, so the dialog keeps the size of the largest one
        el("div", { class: "setting-pages" }, pages.map(([, ...entries], number) =>
          el("div", { class: number === page ? "" : "away" }, entries))));
      dialog.foot.replaceChildren(button(say("Restore defaults"), restore, { large: true }), note, spacer(),
        button(say("Done"), dialog.close, { primary: true, large: true }));
      if (focused >= 0) dialog.box.querySelectorAll("button")[focused]?.focus();
    }

    draw();
  };

  // ---- What Tubesmith is and what it is made of ----

  /** A link, the desktop program opens it in the browser of the computer. */
  const link = (url, text) => el("a", { href: url, target: "_blank", rel: "noopener", onclick: (event) => {
    if (!app.view.desktop) return;
    event.preventDefault();
    app.call("open_link", { url });
  } }, text);

  app.screens.about = () => {
    const dialog = app.dialog({ title: say("About and credits"), width: 600 });
    const credits = [
      ["Python", "https://www.python.org/", "PSF-2.0", say("The language Tubesmith is written in.")],
      ["Pillow", "https://python-pillow.org/", "MIT-CMU", say("Reads, draws and changes all images.")],
      ["Pyodide", "https://pyodide.org/", "MPL-2.0", say("Runs Python in the browser version.")],
      ["pywebview", "https://pywebview.flowrl.com/", "BSD-3-Clause", say("The window of the program for the computer.")],
      ["Bottle", "https://bottlepy.org/", "MIT", say("Part of pywebview.")],
      ["proxy_tools", "https://github.com/jtushman/proxy_tools", "MIT", say("Part of pywebview.")],
      ["typing_extensions", "https://github.com/python/typing_extensions", "PSF-2.0", say("Part of pywebview.")],
      ["Python.NET", "https://pythonnet.github.io/", "MIT", say("Part of pywebview on Windows.")],
      ["clr-loader", "https://github.com/pythonnet/clr-loader", "MIT", say("Part of pywebview on Windows.")],
      ["cffi", "https://github.com/python-cffi/cffi", "MIT-0", say("Part of pywebview on Windows.")],
      ["pycparser", "https://github.com/eliben/pycparser", "BSD-3-Clause", say("Part of pywebview on Windows.")],
      ["QtPy", "https://github.com/spyder-ide/qtpy", "MIT", say("Part of pywebview on Linux.")],
      ["PyQt6", "https://riverbankcomputing.com/software/pyqt/", "GPL-3.0", say("Part of pywebview on Linux.")],
      ["Qt, Qt WebEngine", "https://www.qt.io/", "LGPL-3.0, Chromium: BSD-3-Clause",
        say("Show the window of the program on Linux.")],
      ["PyInstaller", "https://pyinstaller.org/", say("GPL-2.0 or later, with an exception for the programs it builds"),
        say("Packs the program for the computer into one file.")],
      ["7-Zip", "https://www.7-zip.org/", "LGPL-2.1-or-later",
        say("Not included. If it is installed, the program for the computer uses it for smaller files.")],
    ];
    dialog.body.append(el("div", { class: "about" },
      el("div", { class: "about-head" }, el("img", { src: "../docs/tubesmith.png", alt: "" }),
        el("div", {}, el("b", { class: "title" }, "Tubesmith " + app.view.version),
          el("p", {}, say("Turns your images, or just a font, into clock faces and weather icons for IPS tube clocks.")))),
      el("p", {}, "Copyright \u00a9 2026 Spider19996. ",
        say("Free software without any warranty. What you make with it is yours.")),
      el("p", {}, say("License") + ": ", link("https://www.gnu.org/licenses/gpl-3.0.html", "GPL-3.0"),
        " \u00b7 " + say("Source code") + ": ", link(REPOSITORY, "Tubesmith-Clock-Faces")),
      el("p", {}, say("The clock needs the firmware of judge2005:") + " ", link(FIRMWARE, "EleksTubeIPS"), " (MIT)"),
      el("h3", { class: "heading" }, say("Made with")),
      el("ul", {}, credits.map(([name, url, license, about]) => el("li", {},
        link(url, name), el("span", {}, about, el("span", { class: "muted small" }, license)))))));
    dialog.foot.append(spacer(), button(say("Close"), dialog.close, { primary: true, large: true }));
  };
})();
