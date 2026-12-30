/* The main window. */
"use strict";

(() => {
  const { el, button, say } = app;
  const root = document.querySelector("#app");
  const FIRMWARE = "https://github.com/judge2005/EleksTubeIPS";

  const ICONS = {
    undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    check: '<path d="M6 3h9l4 4v14H6z"/><path d="m9 14 2 2 4-5"/>',
    // A gear, the same shape as in the icons of the program
    settings: '<path fill="currentColor" stroke="none" fill-rule="evenodd" d="M19.53 9.98L22.44 10.16L22.44 13.84L19.53 14.02A7.8 7.8 0 0 1 18.75 15.90L20.68 18.08L18.08 20.68L15.90 18.75A7.8 7.8 0 0 1 14.02 19.53L13.84 22.44L10.16 22.44L9.98 19.53A7.8 7.8 0 0 1 8.10 18.75L5.92 20.68L3.32 18.08L5.25 15.90A7.8 7.8 0 0 1 4.47 14.02L1.56 13.84L1.56 10.16L4.47 9.98A7.8 7.8 0 0 1 5.25 8.10L3.32 5.92L5.92 3.32L8.10 5.25A7.8 7.8 0 0 1 9.98 4.47L10.16 1.56L13.84 1.56L14.02 4.47A7.8 7.8 0 0 1 15.90 5.25L18.08 3.32L20.68 5.92L18.75 8.10A7.8 7.8 0 0 1 19.53 9.98ZM15.6 12a3.6 3.6 0 1 0-7.2 0a3.6 3.6 0 1 0 7.2 0Z"/>',
  };
  const icon = (name) => {
    const holder = el("span");
    holder.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
    return holder.firstChild;
  };

  // ---- Six tubes, showing the time or the weather ----

  const stage = el("canvas");
  const tube = [84, 149];
  const images = new Map();
  let step = 0, slides = "543210".split("");

  function picture(url) {
    let image = images.get(url);
    if (!image) {
      image = new Image();
      image.onload = drawTubes;
      image.src = url;
      images.set(url, image);
      if (images.size > 80) images.delete(images.keys().next().value);
    }
    return image.complete && image.naturalWidth ? image : null;
  }

  function drawTubes() {
    const view = app.view;
    if (!view) return;
    const [width, height] = view.size_of_tube;
    const scale = Math.max(1, devicePixelRatio || 1) * (document.body.style.zoom || 1);
    stage.width = 860 * scale;
    stage.height = 178 * scale;
    const pen = stage.getContext("2d");
    pen.scale(scale, scale);
    const weather = view.kind === "weather";
    let keys;
    if (weather) {
      const names = view.weatherNames;
      keys = [...Array(6)].map((_, i) => names[(Math.floor(step / 2) + i) % names.length]);
    } else if (view.kind === "slides") {
      keys = slides;
    } else {
      const now = new Date();
      const hours = view.settings.hours === 24 ? now.getHours() : now.getHours() % 12 || 12;
      keys = [hours, now.getMinutes(), now.getSeconds()].map((part) => String(part).padStart(2, "0")).join("").split("");
    }
    const gap = 18, left = (860 - 6 * tube[0] - 5 * gap - 2 * 14) / 2;
    keys.forEach((key, number) => {
      const x = left + number * (tube[0] + gap) + (weather ? 14 : Math.floor(number / 2) * 14);
      const y = (178 - tube[1]) / 2;
      pen.fillStyle = "#000";
      pen.strokeStyle = view.theme.line;
      pen.lineWidth = 1.5;
      pen.beginPath();
      pen.roundRect(x - 5, y - 5, tube[0] + 10, tube[1] + 10, 9);
      pen.fill();
      pen.stroke();
      const url = view.tubes[key];
      const image = url && picture(url);
      if (!image) return;
      const factor = tube[0] / width;
      const top = weather ? (view.weatherBox - image.naturalHeight) / 2 : (height - image.naturalHeight) / 2;
      pen.drawImage(image, x + (width - image.naturalWidth) / 2 * factor, y + top * factor,
        image.naturalWidth * factor, image.naturalHeight * factor);
      if (weather) {
        pen.fillStyle = "#eef0f6";
        pen.font = "bold 26px sans-serif";
        pen.textAlign = "center";
        pen.textBaseline = "middle";
        pen.fillText("21°", x + tube[0] / 2, y + 112);
      }
    });
  }

  setInterval(() => {
    step += 1;
    if (app.view?.kind === "slides" && step % 4 === 0) {       // the clock changes one of them every ten seconds
      slides = [...slides];
      slides[Math.floor(Math.random() * 6)] = String(Math.floor(Math.random() * 10));
    }
    drawTubes();
  }, 1000);

  // ---- Fields of the images ----

  let dragged = null;

  function choosePicture(key) {
    app.choose("image").then((paths) => paths.length && app.call("open", { paths, slot: key }));
  }

  async function colorBackground() {
    const color = await app.pickColor("#1a2a6c");
    if (color) app.call("background_color", { color });
  }

  function clickSlot(event, slot) {
    if (slot.has) {
      app.screens.editor({ key: slot.key });
    } else {
      choosePicture(slot.key);
    }
  }

  function slotMenu(event, slot) {
    event.preventDefault();
    if (!slot.has) return;
    const background = slot.key === "background";
    app.menu(event.clientX, event.clientY, [
      [say("Edit"), () => app.screens.editor({ key: slot.key })],
      [say("Replace"), () => choosePicture(slot.key)],
      background ? [say("Use a color"), colorBackground] :
        app.view.hasImages && [say("Effects for this image"), () => app.screens.effects({ only: slot.key })],
      slot.changed && [say("Undo all changes"), () => app.call("forget", { key: slot.key, image: false })],
      [say("Remove"), () => app.call("forget", { key: slot.key })],
    ].filter((item) => item));
  }

  function field(slot) {
    if (!slot) return el("div", { class: "slot" });
    const movable = slot.has && slot.key !== "background";
    const tile = el("button", {
      type: "button", class: "tile" + (slot.image ? " filled" : ""), "data-key": slot.key, "aria-label": slot.name,
      draggable: movable ? "true" : "false",
      onclick: (event) => clickSlot(event, slot),
      oncontextmenu: (event) => slotMenu(event, slot),
      ondragstart: (event) => { dragged = slot.key; event.dataTransfer.setData("text/plain", slot.key); },
      ondragend: () => { dragged = null; },
    }, slot.image ? el("img", { src: slot.image, alt: "", class: slot.borrowed ? "borrowed" : "" }) : "+");
    return el("div", { class: "slot" }, tile,
      el("span", { class: "caption" + (slot.needed ? " needed" : "") }, slot.title));
  }

  // ---- Files dropped on the window ----

  async function entriesOf(transfer) {
    const roots = [...transfer.items].filter((item) => item.kind === "file")
      .map((item) => item.webkitGetAsEntry?.() || item.getAsFile());
    const found = [];
    async function walk(entry, path) {
      if (!entry) return;
      if (entry instanceof File) {
        found.push({ file: entry, name: entry.name });
      } else if (entry.isFile) {
        found.push({ file: await new Promise((ok, no) => entry.file(ok, no)), name: path + entry.name });
      } else if (!path) {                   // the files of a folder, but no folders in it
        const reader = entry.createReader();
        for (;;) {
          const part = await new Promise((ok, no) => reader.readEntries(ok, no));
          if (!part.length) break;
          for (const child of part) await walk(child, entry.name + "/");
        }
      }
    }
    for (const entry of roots) await walk(entry, "");
    return found;
  }

  const target = (event) => event.target.closest?.(".tile");
  const mark = (tile) => {
    document.querySelectorAll(".tile.target").forEach((other) => other !== tile && other.classList.remove("target"));
    tile?.classList.add("target");
  };

  addEventListener("dragover", (event) => {
    event.preventDefault();
    if (app.dialogOpen()) { event.dataTransfer.dropEffect = "none"; return; }
    const tile = target(event);
    if (dragged) mark(tile && tile.dataset.key !== dragged && tile.dataset.key !== "background" ? tile : null);
    else { mark(tile); document.body.classList.add("dropping"); }
  });

  addEventListener("dragleave", (event) => {
    if (!event.relatedTarget) { mark(null); document.body.classList.remove("dropping"); }
  });

  addEventListener("drop", async (event) => {
    event.preventDefault();
    document.body.classList.remove("dropping");
    mark(null);
    if (app.dialogOpen()) return;
    const tile = target(event);
    if (dragged) {
      const one = dragged, two = tile?.dataset.key;
      dragged = null;
      if (two && two !== one && two !== "background") app.call("swap", { one, two });
      return;
    }
    if (![...event.dataTransfer.types].includes("Files")) {
      app.ask(say("Only files can be dropped here. Save the image first."), [[say("Close"), null]]);
      return;
    }
    const slot = tile?.dataset.key ?? null;
    let entries;
    try {
      entries = await entriesOf(event.dataTransfer);
    } catch {
      app.ask(say("These files cannot be read."), [[say("Close"), null]]);
      return;
    }
    const paths = await app.upload(entries);
    if (paths.length) app.call("open", { paths, slot });
  });

  addEventListener("paste", async (event) => {
    if (app.dialogOpen() || event.target.matches?.("input")) return;
    const files = [...event.clipboardData.files];
    event.preventDefault();
    if (!files.length) return void app.call("no_paste");
    const image = files.length === 1 && files[0].type.startsWith("image/");
    const paths = await app.upload(files.map((file) => ({ file, name: image ? "clipboard.png" : file.name })));
    if (paths.length) app.call(image ? "paste" : "open", { paths });
  });

  /** Say that it takes a moment, before an action that does. */
  function working(action, args) {
    const status = document.querySelector("#app .status");
    if (status) status.textContent = say("Working ...");
    return app.call(action, args);
  }

  addEventListener("keydown", (event) => {
    if (app.dialogOpen() || event.target.matches?.("input[type=text], input:not([type])")) return;
    if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "z") {
      event.preventDefault();
      app.call("undo");
    }
  });

  addEventListener("beforeunload", (event) => {
    const view = app.view;
    // The own window of the program asks itself, see askClose
    if (view && !window.pywebview && view.settings.ask && view.canUndo) event.preventDefault();
  });

  let asking = false;

  /** The window of the program is to be closed with changes that are not saved. */
  app.askClose = async () => {
    if (asking || app.dialogOpen()) return;
    asking = true;
    const answer = await app.ask(say("Save your changes as a project before closing?"),
      [[say("Save project"), "save"], [say("Close without saving"), "close"], [say("Cancel"), null]]);
    asking = false;
    if (answer === "close" || (answer === "save" && await app.call("save_project"))) app.call("close");
  };

  // ---- The window ----

  function chooseAndOpen(kind) {
    app.choose(kind).then((paths) => paths.length && app.call("open", { paths }));
  }

  async function chooseAndSplit() {
    const paths = await app.choose("image");
    if (paths.length) app.screens.split({ path: paths[0] });
  }

  function createMenu(event) {
    const box = event.currentTarget.getBoundingClientRect();
    const view = app.view;
    app.menu(box.right - 260, box.top - 4, [
      view.kind === "face" && [say("Create 1 clock face, as shown"), () => working("create")],
      view.kind === "face" && [say("Create 6 clock faces, one in every color"),
        () => working("create", { all_colors: true })],
      [say("Save the images as PNG, with all colors"), () => app.call("save_images")],
      [say("Save a preview as GIF or PNG"), () => app.screens.preview()],
    ].filter((item) => item));
  }

  function zoom() {
    // A bit narrower than the window of the program: all gets smaller. A phone has its own layout, see style.css
    const width = document.documentElement.clientWidth;
    root.style.zoom = width < 908 && width >= 700 ? width / 908 : "";
  }
  addEventListener("resize", zoom);
  zoom();

  let sizeSlider = null;

  app.render = () => {
    const view = app.view;
    // Moving the slider in the page would take the knob out of the hand: build the window again on release
    if (sizeSlider?.held() && sizeSlider.isConnected) return drawTubes();
    const hint = app.hint;
    const face = view.kind === "face", slideShow = view.kind === "slides", weather = view.kind === "weather";
    const focus = document.activeElement;
    const typing = focus?.id === "name" ? [focus.selectionStart, focus.selectionEnd] : null;
    const sliding = sizeSlider?.contains(focus);

    const kinds = [["face", say("Clock face")], ["weather", say("Weather icons")], ["slides", say("Slide show")]]
      .filter(([kind]) => kind !== "slides" || view.showSlides);
    const header = el("header", { class: "header" },
      el("div", { class: "brand" }, el("img", { src: "../docs/tubesmith.png", alt: "" }),
        el("span", { class: view.settings.rainbow ? "rainbow" : "" }, "Tubesmith")),
      el("nav", { class: "kinds" }, kinds.map(([kind, title]) =>
        button(title, () => app.call("switch", { kind }), { chosen: kind === view.kind, quiet: true }))),
      el("div", { class: "tools" },
        button(say("Open .tar.gz"), () => chooseAndOpen("face"), {
          title: hint(say("Open a finished clock face or weather icons to change them, or a saved project.")) }),
        button(icon("undo"), () => app.call("undo"), { quiet: true, disabled: !view.canUndo, title: say("Undo (Ctrl + Z)") }),
        button(icon("check"), () => app.screens.check(), { quiet: true, marked: view.markCheck,
          title: say("Check a file: find out if the clock can use a .tar.gz and if it could be smaller. Takes the file you opened, or asks for one.") }),
        button(icon("settings"), () => app.screens.settings(), { quiet: true, title: say("Settings") })));

    const preview = button(say("Save GIF"), () => app.screens.preview(), { disabled: !view.hasImages,
      title: hint(say("Save a picture or an animation of this, for example for GitHub.")) });

    const overview = el("section", { class: "card overview" },
      el("div", { class: "overview-head" }, el("h2", {}, say("Images")),
        !slideShow && button(say("Remove backgrounds"), () => working("remove_backgrounds"), { disabled: !view.hasImages }),
        !slideShow && button(say("Split an image"), chooseAndSplit),
        face && button(say("Use a font"), () => app.screens.font()),
        button(say("Add folder"), () => chooseAndOpen("folder")),
        button(say("Add images"), () => chooseAndOpen("image"))),
      el("div", { class: "slots" }, view.slots.flatMap((row) =>
        [...row, ...Array(10 - row.length).fill(null)].map(field))),
      el("p", { class: "hint" }, view.hint));

    const name = el("input", { id: "name", class: "text-field name", value: view.name, maxlength: String(view.maxName),
      type: "text", spellcheck: "false", oninput: (event) => app.stream("name", { value: event.target.value }) });
    const enlargeHint = hint(say("On: images that are smaller than the tube are scaled up until they fill it. Off: they keep their size, with black around them. Without effect if your images are large enough."));
    const sameSize = !sliding || !sizeSlider;
    if (sameSize) {
      sizeSlider = app.slider({ label: say("Size of all"), low: view.sizes[0], high: view.sizes[1], start: 100,
        value: view.size, unit: "%", disabled: !view.canSize,
        onInput: (value, begin) => app.stream("size", { value, begin }),
        onRelease: () => setTimeout(app.render) });
    }

    const swatches = view.tintPaints.map(({ tint, colors }) => el("button", {
      type: "button", class: "swatch" + (view.tint === tint ? " chosen" : ""), "aria-label": tint,
      title: tint === "colored" ? hint(say("Every click gives each digit a new random color.")) : undefined,
      onclick: () => app.call("tint", { tint }),
    }, el("i", {}, colors.map((color) => el("b", { style: "background:" + color })))));
    const ownColor = async () => {
      const current = view.tintValue?.startsWith("#") ? view.tintValue :
        view.tintPaints.find((paint) => paint.tint === (view.tintValue || "white"))?.colors[0] || "#ffffff";
      const color = await app.pickColor(current);
      if (color) app.call("tint", { tint: color });
    };

    const settings = el("section", { class: "card settings" },
      el("span", { class: "label" }, say("Name")), name,
      el("div", { class: "right", title: enlargeHint }, el("span", { class: "muted" }, say("Enlarge small images")),
        button(view.enlarge ? say("On") : say("Off"), () => app.call("enlarge"),
          { chosen: view.enlarge, disabled: !view.canEnlarge, title: enlargeHint })),
      face && el("span", { class: "label" }, say("Color")),
      face && el("div", { class: "row" }, button(say("Original"), () => app.call("tint", { tint: null }), { chosen: !view.tint }),
        swatches, button(say("Other ..."), ownColor, { chosen: view.tint === "own" })),
      !face && !slideShow && el("span"), !face && !slideShow && el("span"),
      !slideShow ? el("div", { class: "right" }, sizeSlider) : (face ? el("span") : null),
      el("span", { class: "label" }, say("Effects")),
      el("div", { class: "row wide" },
        button(say("Choose effects"), () => app.screens.effects({}), { chosen: !!view.effects, disabled: !view.hasImages }),
        el("span", { class: "muted small" }, view.effects || say("neon, gold, glow, outline and many more"))),
      el("span", { class: "label" }, say("Quality")),
      el("div", { class: "row" }, [null, ...view.colorChoices].map((number) => button(
        number === null ? say("Auto") : String(number), () => app.call("colors", { number }), {
          chosen: view.colors === number, marked: view.colors === null && number !== null && number === view.used,
          title: number === null ? hint(say("Tubesmith picks as few colors as possible without a visible difference.")) : undefined }))),
      el("span", { class: "muted small" }, view.quality));
    if (slideShow) {
      // Slide shows have no colors and no common size
      settings.style.gridTemplateRows = "auto auto auto";
    }

    const bottom = el("footer", { class: "bottom" },
      el("div", { class: "status " + view.level, role: "status" }, view.message),
      view.canOpenFolder && button(say("Open folder"), () => app.call("open_folder")),
      button(say("Save project"), () => app.call("save_project"),
        { disabled: !view.canSave, title: hint(say("to continue, full quality")) }),
      el("div", { class: "create" },
        button(weather ? say("Create weather icons") : slideShow ? say("Create slide show") : say("Create clock face"),
          () => working("create"),
          { primary: true, disabled: !view.ready, title: hint(say("the finished .tar.gz for the clock")) }),
        button("▾", createMenu, { primary: true, disabled: !view.ready,
          title: hint(say("More to save: a face in every color, the images as PNG, a preview as GIF.")) })));

    const links = el("div", { class: "links" },
      el("span", {}, say("The clock needs the firmware of judge2005:") + " ",
        el("a", { href: FIRMWARE, target: "_blank", rel: "noopener",
          onclick: (event) => { if (app.view.desktop) { event.preventDefault(); app.call("open_link", { url: FIRMWARE }); } },
        }, "EleksTubeIPS")),
      el("button", { type: "button", onclick: () => app.screens.about() }, say("About and credits")));

    root.replaceChildren(header, el("div", { class: "stage" }, stage, preview), overview, settings, bottom, links);
    if (typing) { name.focus(); name.setSelectionRange(...typing); }
    else if (sliding && !app.dialogOpen()) sizeSlider.querySelector("input").focus();
    drawTubes();
  };

  app.redrawTubes = drawTubes;
})();
