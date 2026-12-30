/* The editor for a single image, see studio/editor.py.
 *
 * Python keeps the changes and works on the pixels. The page draws the image itself, so moving, zooming and painting
 * are visible at once and Python hears about them afterwards.
 */
"use strict";

(() => {
  const { el, button, say } = app;
  const AREA = [520, 640];            // the drawing area, everything in it is measured in these units
  const CHECKER = 10;

  app.screens.editor = ({ key }) => {
    let setup = null, now = null;     // what Python said about the images, and about the current one
    let tool = "move", brush = 14, tubeShape = false;
    let ratio = 1, frame = [0, 0, 0, 0];
    let drag = null, pointer = null, guides = [false, false], problem = "";
    let closed = false, asking = false;

    // ---- Talking to Python ----

    // The main window does not change while the editor is open, so it is not sent and not drawn
    const renderMain = app.render;
    let main = app.view;
    const keepMain = () => {
      problem = app.view.level === "bad" ? app.view.message : "";
      if (!app.view.slots) { app.view = main; return; }
      main = app.view;
      if (closed) showMain();
    };
    const showMain = () => {
      if (app.render === keepMain) app.render = renderMain;
      renderMain();
    };
    app.render = keepMain;

    const jobs = [];
    let running = null, last = 0, version = 0, skipped = false, timer = null;

    /**
     * Run an action after all others. Steps of the same move are merged while they wait.
     * The answer only changes the position and the sliders if the user did not move on in the meantime.
     */
    function send(action, args = {}, merge = null) {
      clearTimeout(timer);
      const waiting = jobs.at(-1);
      if (merge && waiting?.merge === merge && !args.begin) {
        Object.assign(waiting.args, args, { begin: waiting.args.begin });
        waiting.version = version;
        return;
      }
      jobs.push({ number: ++last, version, merge, args: { action, key: now.key, ...args } });
      running ||= work();
    }

    async function work() {
      while (jobs.length && !closed) {
        const job = jobs.shift();
        const answer = await app.call("editor", job.args);
        if (closed) break;
        try {
          if (answer) await take(answer, job);
          else show();
        } catch (error) {           // a picture that cannot be shown must not stop everything else
          console.error(error);
        }
      }
      running = null;
      // Sliders only give an approximation of large images, and the middle is needed for moving
      if (!closed && now && !drag && (skipped || now.rough || !now.middle)) settleSoon();
    }

    function settleSoon() {
      clearTimeout(timer);
      timer = setTimeout(() => { if (now && !drag && !running) send("settle"); }, 250);
    }

    /** A click on something that Python does. */
    function act(action, args) {
      if (!now || drag) return;
      version++;
      send(action, args);
    }

    async function take(answer, job) {
      const other = answer.key !== now?.key;
      if (answer.source) {
        const { colors, mask, size } = answer.source;
        const [picture, original] = await Promise.all([load(colors), load(mask)]);
        sources.set(answer.key, { picture, original, size });
      }
      const mask = answer.mask === undefined ? undefined : await load(answer.mask);
      if (answer.behind !== undefined) behind = await load(answer.behind);
      if (closed) return;
      if (other) {
        stopDrag();
        strokes = [];
      }
      if (mask !== undefined) {
        visible = mask;
        strokes = strokes.filter((stroke) => stroke.job === null || stroke.job > job.number);
        buildLayer(answer.key);
      }
      const old = now;
      now = { ...answer, pixels: answer.pixels ?? (other ? false : old.pixels) };
      skipped = !other && job.version !== version;
      if (skipped) Object.assign(now, { values: { ...now.values, ...local(old) }, placed: old.placed });
      show();
    }

    /** What the page changes by itself. */
    function local({ values }) {
      const names = ["zoom", "x", "y", ...Object.keys(setup.ranges)];
      return Object.fromEntries(names.map((name) => [name, values[name]]));
    }

    async function load(url) {
      if (!url) return null;
      const image = new Image();
      image.src = url;
      await image.decode();
      return image;
    }

    // ---- The image ----

    const sources = new Map();        // for every image: colors, original transparency, size
    const layer = el("canvas");       // the image as it is after cutting and painting
    const layerPen = layer.getContext("2d");
    let visible = null;               // the transparency from Python, null: everything is visible
    let strokes = [];                 // painted after that, in pixels of the image
    let behind = null, whole = null;  // whole: the image before cutting, for bringing parts back

    function buildLayer(name) {
      const { picture, size } = sources.get(name);
      whole = null;
      [layer.width, layer.height] = size;
      if (visible) {
        layerPen.drawImage(visible, 0, 0, ...size);
        layerPen.globalCompositeOperation = "source-in";
      }
      layerPen.drawImage(picture, 0, 0, ...size);
      layerPen.globalCompositeOperation = "source-over";
      for (const stroke of strokes) paint(stroke, 0, name);
    }

    function wholeImage(name) {
      if (!whole) {
        const { picture, original, size } = sources.get(name);
        const canvas = el("canvas");
        [canvas.width, canvas.height] = size;
        const pen = canvas.getContext("2d");
        if (original) {
          pen.drawImage(original, 0, 0, ...size);
          pen.globalCompositeOperation = "source-in";
        }
        pen.drawImage(picture, 0, 0, ...size);
        whole = layerPen.createPattern(canvas, "no-repeat");
      }
      return whole;
    }

    /** Draw a stroke of the brush into the image, beginning with one of its points. */
    function paint({ points, radius, erase }, from = 0, name = now.key) {
      const draw = (operation, color) => {
        layerPen.globalCompositeOperation = operation;
        layerPen.fillStyle = layerPen.strokeStyle = color;
        layerPen.beginPath();
        if (points.length - from <= 2) {
          layerPen.arc(points[from], points[from + 1], Math.max(0.5, radius), 0, 2 * Math.PI);
          layerPen.fill();
        } else {
          layerPen.moveTo(points[from], points[from + 1]);
          for (let i = from + 2; i < points.length; i += 2) layerPen.lineTo(points[i], points[i + 1]);
          layerPen.stroke();
        }
      };
      layerPen.lineWidth = Math.max(1, radius * 2);
      layerPen.lineCap = layerPen.lineJoin = "round";
      draw("destination-out", "#000");
      if (!erase) draw("lighter", wholeImage(name));      // both together replace what was there
      layerPen.globalCompositeOperation = "source-over";
    }

    /** From a point on the display, measured from its middle, to a pixel of the image. */
    function sourcePoint(x, y) {
      const { zoom, x: left, y: top, angle, mirror } = now.values, { size } = sources.get(now.key);
      const turn = angle * Math.PI / 180, cos = Math.cos(turn) / zoom, sin = Math.sin(turn) / zoom;
      const across = x - left, down = y - top;
      return [size[0] / 2 + (mirror ? -1 : 1) * (cos * across + sin * down), size[1] / 2 - sin * across + cos * down];
    }

    // ---- Drawing ----

    const board = el("canvas", { class: "editor-board", tabindex: "-1" });
    const pen = board.getContext("2d");
    const lens = el("canvas");
    const lensPen = lens.getContext("2d", { willReadFrequently: true });
    let planned = 0;

    const drawSoon = () => { planned ||= requestAnimationFrame(draw); };

    /** Draw the image where it is placed. The unit of the pen is a pixel of the board. */
    function drawImage(target, scale) {
      const { zoom, x, y, angle, mirror } = now.values;
      const size = zoom * ratio;
      target.save();
      target.scale(scale, scale);
      target.translate(AREA[0] / 2, AREA[1] / 2);
      target.scale(ratio, ratio);
      target.translate(x, y);
      target.rotate(angle * Math.PI / 180);
      target.scale(mirror ? -zoom : zoom, zoom);
      target.imageSmoothingEnabled = !(angle % 90 === 0 && (size === 1 || size > 1 && now.pixels));
      target.imageSmoothingQuality = "high";
      target.drawImage(layer, -layer.width / 2, -layer.height / 2);
      target.restore();
    }

    /** Correct the colors the way adjust() in tubesmith.py does. */
    function correct({ table, saturation }, width, height) {
      const image = lensPen.getImageData(0, 0, width, height), data = image.data;
      for (let i = 0; i < data.length; i += 4) {
        if (!data[i + 3]) continue;
        const red = table[data[i]], green = table[data[i + 1]], blue = table[data[i + 2]];
        if (saturation === 1) {
          data[i] = red; data[i + 1] = green; data[i + 2] = blue;
        } else {
          const gray = (red * 19595 + green * 38470 + blue * 7471 + 32768) >> 16;
          data[i] = gray + (red - gray) * saturation;     // the array keeps it between 0 and 255
          data[i + 1] = gray + (green - gray) * saturation;
          data[i + 2] = gray + (blue - gray) * saturation;
        }
      }
      lensPen.putImageData(image, 0, 0);
    }

    function draw() {
      planned = 0;
      const width = board.width, height = board.height, scale = width / AREA[0];
      if (closed || !now || !width) return;
      const theme = app.view.theme, fill = now.values.fill;
      const [left, top, right, bottom] = frame;
      pen.setTransform(scale, 0, 0, scale, 0, 0);
      pen.fillStyle = fill || (setup.weather ? "#20242e" : "#000");
      pen.fillRect(0, 0, ...AREA);
      if (setup.weather && !fill) {
        pen.fillStyle = "#2a2f3c";
        for (let y = 0; y < AREA[1] / CHECKER; y++) {
          for (let x = y % 2; x < AREA[0] / CHECKER; x += 2) pen.fillRect(x * CHECKER, y * CHECKER, CHECKER, CHECKER);
        }
      }
      if (behind && !fill) {
        pen.imageSmoothingQuality = "high";
        pen.drawImage(behind, left, top, right - left, bottom - top);
      }
      if (now.levels) {
        if (lens.width !== width || lens.height !== height) { lens.width = width; lens.height = height; }
        lensPen.clearRect(0, 0, width, height);
        drawImage(lensPen, scale);
        correct(now.levels, width, height);
        pen.setTransform(1, 0, 0, 1, 0, 0);
        pen.drawImage(lens, 0, 0);
        pen.setTransform(scale, 0, 0, scale, 0, 0);
      } else {
        pen.setTransform(1, 0, 0, 1, 0, 0);
        drawImage(pen, scale);
        pen.setTransform(scale, 0, 0, scale, 0, 0);
      }

      // Everything the tube does not show is darker
      pen.globalAlpha = 0.78;
      pen.fillStyle = theme.back;
      pen.beginPath();
      pen.rect(0, 0, ...AREA);
      pen.rect(left, top, right - left, bottom - top);
      pen.fill("evenodd");
      pen.globalAlpha = 1;
      pen.lineWidth = 1;
      pen.strokeStyle = theme.muted;
      pen.strokeRect(left - 0.5, top - 0.5, right - left + 1, bottom - top + 1);

      pen.strokeStyle = theme.accent;
      const lines = [[AREA[0] / 2, top, AREA[0] / 2, bottom], [left, AREA[1] / 2, right, AREA[1] / 2]];
      lines.forEach(([x1, y1, x2, y2], number) => {
        if (!guides[number]) return;
        pen.beginPath();
        pen.moveTo(x1, y1);
        pen.lineTo(x2, y2);
        pen.stroke();
      });
      if (drag?.box) {
        const [x1, y1, x2, y2] = drag.box;
        pen.lineWidth = 2;
        pen.setLineDash([5, 4]);
        pen.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
        pen.setLineDash([]);
      }
      if (pointer && isBrush(tool) && (!drag || drag.stroke)) {
        pen.lineWidth = 1.5;
        pen.beginPath();
        pen.arc(...pointer, brush / 2 * ratio, 0, 2 * Math.PI);
        pen.stroke();
      }
    }

    // ---- Mouse, touch and keyboard ----

    const fingers = new Map();
    const isBrush = (name) => name === "erase" || name === "restore";
    const limit = (zoom) => Math.min(Math.max(zoom, setup.zooms[0]), setup.zooms[1]);

    /** The position of the mouse on the board. */
    function at(event) {
      const box = board.getBoundingClientRect();
      return [(event.clientX - box.left) * AREA[0] / box.width, (event.clientY - box.top) * AREA[1] / box.height];
    }

    /** The same in pixels of the display, measured from its middle. */
    const onDisplay = ([x, y]) => [(x - AREA[0] / 2) / ratio, (y - AREA[1] / 2) / ratio];

    /** Change size and position at once, Python gets them with sendPlace(). */
    function place(values) {
      version++;
      Object.assign(now.values, values);
      now.placed = true;
      drawSoon();
    }

    function sendPlace(begin = true, merge = null) {
      const { zoom, x, y } = now.values;
      send("move", { zoom, x, y, begin }, merge);
      show();
    }

    function press(event) {
      event.preventDefault();
      board.focus({ preventScroll: true });
      if (!now) return;
      const point = at(event);
      if (event.pointerType === "touch") {
        fingers.set(event.pointerId, point);
        if (fingers.size === 2) return startPinch();
        if (fingers.size > 2) return;
      }
      if (drag) return;
      const chosen = event.button || tool === "colors" ? "move" : tool;
      if (event.button > 2) return;
      board.setPointerCapture(event.pointerId);
      const [x, y] = onDisplay(point);
      if (chosen === "background") {
        // With a finger it waits, there could be a second one
        if (event.pointerType === "touch") drag = { id: event.pointerId, wand: sourcePoint(x, y) };
        else pickColor(sourcePoint(x, y));
        return;
      }
      version++;          // answers from now on do not move the image away
      drag = { id: event.pointerId, tool: chosen, start: point, from: [now.values.x, now.values.y],
        placed: now.placed, moved: false };
      if (chosen === "move" && !now.middle && !running) send("settle");
      if (isBrush(chosen)) {
        const radius = brush / 2 / now.values.zoom;
        drag.stroke = { points: sourcePoint(x, y), radius, erase: chosen === "erase", job: null };
        drag.last = [x, y];
        strokes.push(drag.stroke);
        paint(drag.stroke);
        pointer = point;
        drawSoon();
      }
    }

    const pickColor = ([x, y]) => act("wand", { x, y });

    /** The corners of the drawn box. It can have the shape of the tube. */
    function cropBox([x, y]) {
      const [left, top] = drag.start, [wide, high] = setup.size;
      let across = x - left, down = y - top;
      if (tubeShape) {
        const width = Math.max(Math.abs(across), Math.abs(down) * wide / high);
        across = across < 0 ? -width : width;
        down = (down < 0 ? -width : width) * high / wide;
      }
      return [left, top, left + across, top + down];
    }

    function move(event) {
      const point = at(event);
      if (fingers.has(event.pointerId)) fingers.set(event.pointerId, point);
      pointer = point;
      if (!now) return;
      if (drag?.pinch) return pinch();
      if (!drag) { if (isBrush(tool)) drawSoon(); return; }
      if (drag.id !== event.pointerId) return;
      if (drag.tool === "move") {
        const across = point[0] - drag.start[0], down = point[1] - drag.start[1];
        if (!drag.moved && Math.max(Math.abs(across), Math.abs(down)) < 3) return;
        drag.moved = true;
        let x = drag.from[0] + across / ratio, y = drag.from[1] + down / ratio;
        if (now.middle) {
          const middle = now.middle.map((value) => value * now.values.zoom);
          guides = [Math.abs(x - middle[0]) < 3, Math.abs(y - middle[1]) < 3];
          if (guides[0]) x = middle[0];
          if (guides[1]) y = middle[1];
        }
        place({ x, y });
      } else if (drag.tool === "crop") {
        drag.box = cropBox(point);
        drawSoon();
      } else if (drag.stroke) {
        const events = event.getCoalescedEvents?.() || [];
        for (const entry of events.length ? events : [event]) paintTo(onDisplay(at(entry)));
        drawSoon();
      }
    }

    function paintTo([x, y], always = false) {
      const { stroke, last: [left, top] } = drag, way = Math.hypot(x - left, y - top);
      if (!way || !always && way < Math.max(0.5, brush / 20)) return;     // more points would not change anything
      stroke.points.push(...sourcePoint(x, y));
      drag.last = [x, y];
      paint(stroke, stroke.points.length - 4);
    }

    function release(event) {
      fingers.delete(event.pointerId);
      if (event.pointerType === "touch") pointer = null;
      if (!drag || drag.id !== event.pointerId && !drag.pinch) return drawSoon();
      const done = drag, point = at(event);
      if (event.type === "pointercancel" && !done.pinch) return stopDrag();
      if (done.stroke) paintTo(onDisplay(point), true);
      if (done.tool === "crop") done.box = cropBox(point);
      drag = null;
      guides = [false, false];
      if (done.wand) return pickColor(done.wand);
      if (done.stroke) {
        const { points, radius, erase } = done.stroke;
        send("paint", { points: points.map((value) => Math.round(value * 100) / 100), radius, erase });
        done.stroke.job = last;
      } else if (done.moved) {
        sendPlace();
      } else if (done.box && Math.min(Math.abs(done.box[2] - done.box[0]), Math.abs(done.box[3] - done.box[1])) >= 4) {
        const { zoom, x, y } = now.values;
        send("crop", { box: [...onDisplay(done.box.slice(0, 2)), ...onDisplay(done.box.slice(2))], at: { zoom, x, y },
          shape: tubeShape });
      } else {
        catchUp();
      }
      drawSoon();
    }

    /** Ask again if an answer was not used because of a drag that changed nothing. */
    function catchUp() {
      if (skipped || now.rough || !now.middle) send("settle");
    }

    /** Forget what the mouse is doing. */
    function stopDrag() {
      const old = drag;
      drag = null;
      guides = [false, false];
      if (!old || !now) return;
      if (old.stroke) {
        strokes = strokes.filter((stroke) => stroke !== old.stroke);
        buildLayer(now.key);
      }
      if (old.moved) place({ x: old.from[0], y: old.from[1] });
      if (old.moved && !old.placed) now.placed = false;
      catchUp();
      drawSoon();
    }

    /** Two fingers move the image and change its size, whatever the tool is. */
    function startPinch() {
      if (drag?.moved) { drag = null; guides = [false, false]; }      // go on from there
      else stopDrag();
      const [one, two] = [...fingers.values()];
      const { zoom, x, y } = now.values;
      version++;
      drag = { pinch: true, id: null, zoom, x, y, way: Math.max(1, Math.hypot(two[0] - one[0], two[1] - one[1])),
        middle: onDisplay([(one[0] + two[0]) / 2, (one[1] + two[1]) / 2]) };
    }

    function pinch() {
      const [one, two] = [...fingers.values()];
      if (!two) return;
      const zoom = limit(drag.zoom * Math.hypot(two[0] - one[0], two[1] - one[1]) / drag.way);
      const factor = zoom / drag.zoom, [x, y] = onDisplay([(one[0] + two[0]) / 2, (one[1] + two[1]) / 2]);
      drag.moved = true;
      place({ zoom, x: x - (drag.middle[0] - drag.x) * factor, y: y - (drag.middle[1] - drag.y) * factor });
    }

    function zoomBy(factor, x, y, begin, merge) {
      const old = now.values, zoom = limit(old.zoom * factor), real = zoom / old.zoom;
      place({ zoom, x: x - (x - old.x) * real, y: y - (y - old.y) * real });
      sendPlace(begin, merge);
    }

    let turned = 0;

    function wheel(event) {
      event.preventDefault();
      if (!now || drag || !event.deltaY) return;
      const delta = -event.deltaY * [1, 34, 400][event.deltaMode];
      // A mouse sends large steps, a touchpad many small ones. With Ctrl it is a pinch on a touchpad
      const steps = Math.abs(delta) >= 50 ? Math.sign(delta) : delta / (event.ctrlKey ? 8 : 100);
      const moment = performance.now();
      // Turning the wheel once is a single step for Undo
      zoomBy(1.08 ** steps, ...onDisplay(at(event)), moment - turned > 600, "wheel");
      turned = moment;
    }

    const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

    function onKey(event) {
      const letter = event.key.toLowerCase();
      if ((event.ctrlKey || event.metaKey) && !event.altKey && (letter === "z" || letter === "y")) {
        event.preventDefault();
        act("undo", { back: letter === "z" && !event.shiftKey });
        return;
      }
      // A slider that was reached with the Tab key uses these keys itself
      if (event.target.type === "range" || event.ctrlKey || event.altKey || event.metaKey) return;
      if (event.key === "PageUp" || event.key === "PageDown") {
        event.preventDefault();
        act("step", { by: event.key === "PageUp" ? -1 : 1 });
      } else if (ARROWS[event.key]) {
        event.preventDefault();
        if (!now || drag) return;
        const [x, y] = ARROWS[event.key], step = event.shiftKey ? 10 : 1;
        place({ x: now.values.x + x * step, y: now.values.y + y * step });
        sendPlace();
      }
    }

    // ---- The panel ----

    const dialog = app.dialog({ title: say("Edit image"), onCancel: askClose, onKey, onClose: cleanUp });
    dialog.box.classList.add("editor");

    const heading = (text) => el("h3", { class: "heading" }, text);
    const row = (...children) => el("div", { class: "row" }, children);
    const small = (label, onclick, width) => {
      const made = button(label, onclick);
      made.style.minWidth = width + "px";
      return made;
    };
    const mark = (made, chosen, enabled = true) => {
      made.classList.toggle("chosen", !!chosen);
      made.disabled = !enabled;
    };

    const name = el("h3", { class: "title" });
    const hint = el("p", { class: "editor-hint small muted" });
    const parts = {}, sliders = {}, pages = {}, tools = {};
    let zoomSlider, brushSlider;

    // The slider for the size works in steps that feel even
    const zoomToSlider = (zoom) => 100 * Math.log(zoom / setup.zooms[0]) / Math.log(setup.zooms[1] / setup.zooms[0]);
    const sliderToZoom = (value) => setup.zooms[0] * (setup.zooms[1] / setup.zooms[0]) ** (value / 100);

    function slider(label, key, unit = "") {
      const [low, high] = setup.ranges[key];
      sliders[key] = app.slider({ label, low, high, start: setup.start[key], unit, onInput: (value, begin) => {
        if (!now || drag) return;
        version++;
        now.values[key] = value;
        send("change", { values: { [key]: value }, begin, quick: true }, key);
        drawSoon();
      } });
      return sliders[key];
    }

    async function pickFill() {
      if (!now || drag) return;
      if (now.values.fill) return act("fill");
      const color = await app.pickColor("#000000");
      if (color && !closed) act("fill", { color });
    }

    function restoreAll() {
      act("restore_all", { cropping: tool === "crop" });
    }

    function setTool(chosen) {
      if (drag) return;
      tool = chosen;
      pointer = null;
      board.dataset.tool = chosen;
      show();
    }

    function setShape(chosen) {
      tubeShape = chosen;
      show();
    }

    function buildPanel() {
      const names = { move: say("Move"), crop: say("Crop"), background: say("Background"), erase: say("Eraser"),
        restore: say("Restore"), colors: say("Colors") };
      for (const [key, label] of Object.entries(names)) tools[key] = button(label, () => setTool(key));

      parts.automatic = small(say("Automatic"), () => act("automatic"), 78);
      zoomSlider = app.slider({ label: say("Zoom"), low: 0, high: 100, start: zoomToSlider(1),
        words: (value) => `${(sliderToZoom(value) * 100).toFixed(0)}%`,
        onInput: (value, begin) => {
          if (now && !drag) zoomBy(sliderToZoom(value) / now.values.zoom, 0, 0, begin, "zoom");
        } });
      parts.mirror = small(say("Mirror"), () => act("mirror"), 78);
      pages.move = [heading(say("Size and position")),
        row(parts.automatic, small(say("Fit"), () => act("fit", { fill: false }), 48),
          small(say("Fill"), () => act("fit", { fill: true }), 48), small(say("Center"), () => act("center"), 64)),
        zoomSlider, heading(say("Turn")), slider(say("Rotate"), "angle", "\u00b0"),
        row(small(say("Left 90\u00b0"), () => act("turn", { degrees: -90 }), 78),
          small(say("Right 90\u00b0"), () => act("turn", { degrees: 90 }), 78), parts.mirror)];

      parts.free = small(say("Free"), () => setShape(false), 78);
      parts.shape = small(setup.weather ? say("Square, fills the icon") : say("Like the tube, fills it"),
        () => setShape(true), 160);
      parts.showAll = small(say("Show everything again"), restoreAll, 160);
      pages.crop = [heading(say("Shape of the box")), row(parts.free, parts.shape), row(parts.showAll)];

      parts.remove = small(say("Remove background"), () => act("background"), 150);
      parts.inside = small(say("Also in holes"),
        () => act("change", { values: { inside: !now.values.inside } }), 110);
      parts.fill = small(say("Background color"), pickFill, 150);
      pages.background = [heading(say("Background")), row(parts.remove, parts.inside),
        slider(say("Tolerance"), "tolerance", "%"), slider(say("Trim edge"), "edge"),
        heading(say("New background")), row(parts.fill)];

      brushSlider = app.slider({ label: say("Brush size"), low: 1, high: 80, start: 14,
        onInput: (value) => { brush = value; } });
      parts.bringBack = small(say("Bring everything back"), restoreAll, 160);
      pages.erase = [heading(say("Brush")), brushSlider, row(parts.bringBack)];

      parts.invert = small(say("Invert"), () => act("change", { values: { invert: !now.values.invert } }), 78);
      pages.colors = [heading(say("Colors")), slider(say("Brightness"), "brightness"),
        slider(say("Contrast"), "contrast"), slider(say("Saturation"), "saturation"),
        slider(say("Darken black"), "black"), row(parts.invert)];

      for (const page of Object.keys(pages)) pages[page] = el("div", { class: "column" }, pages[page]);
      panel.append(
        el("div", { class: "editor-head" }, name, small("\u2039", () => act("step", { by: -1 }), 34),
          small("\u203a", () => act("step", { by: 1 }), 34)),
        heading(say("Tools")), el("div", { class: "editor-tools" }, Object.values(tools)), el("hr"),
        ...Object.values(pages));

      parts.undo = button(say("Undo"), () => act("undo"), { large: true });
      parts.redo = button(say("Redo"), () => act("undo", { back: false }), { large: true });
      dialog.foot.prepend(parts.undo, parts.redo, button(say("Reset"), () => act("reset"), { large: true }));
      done.disabled = false;
    }

    /** Show the values of the current image. */
    function show() {
      if (closed || !now || !parts.undo) return;
      const { values } = now;
      name.textContent = now.title;
      for (const [key, made] of Object.entries(sliders)) made.set(values[key], key !== "edge" || values.remove);
      zoomSlider.set(zoomToSlider(values.zoom));
      brushSlider.set(brush);
      mark(parts.free, !tubeShape);
      mark(parts.shape, tubeShape);
      mark(parts.showAll, false, now.painted);
      mark(parts.bringBack, false, now.painted);
      for (const [key, made] of Object.entries(tools)) mark(made, key === tool);
      for (const [key, page] of Object.entries(pages)) page.hidden = key !== (tool === "restore" ? "erase" : tool);
      mark(parts.automatic, !now.placed);
      mark(parts.mirror, values.mirror);
      mark(parts.remove, values.remove, !now.background);
      mark(parts.inside, values.inside, values.remove);
      mark(parts.invert, values.invert);
      mark(parts.fill, values.fill, !now.background);
      mark(parts.undo, false, now.undo);
      mark(parts.redo, false, now.redo);
      hint.textContent = problem || {
        move: say("Drag to move, turn the mouse wheel to zoom. The bright area is what the tube shows."),
        crop: say("Draw a box around the part you want to keep."),
        background: say("Remove background finds it by itself. Or click a color in the image to remove it."),
        erase: say("Paint over the parts you want to remove. Drag with the right mouse button to move."),
        restore: say("Paint to bring removed parts back. Drag with the right mouse button to move."),
        colors: say("A double click on a slider sets it back."),
      }[tool];
      hint.classList.toggle("bad", !!problem);
      drawSoon();
    }

    // ---- Opening and closing ----

    async function close(keep) {
      if (closed) return;
      if (keep) while (running) await running;        // the last strokes belong to it
      if (closed) return;
      dialog.close();
      await app.call("editor_close", { keep });
      if (app.render === keepMain) showMain();        // Python did not answer
    }

    async function askClose() {
      if (asking) return;
      asking = true;
      while (running) await running;
      const answer = now?.changed ? await app.ask(say("Keep your changes?"),
        [[say("Keep"), true], [say("Discard"), false], [say("Cancel"), null]]) : false;
      asking = false;
      if (answer !== null) close(answer);
    }

    function cleanUp() {
      closed = true;
      clearTimeout(timer);
      cancelAnimationFrame(planned);
      watcher.disconnect();
    }

    const panel = el("div", { class: "panel editor-panel" });
    dialog.body.append(board, panel);
    const done = button(say("Done"), () => close(true), { primary: true, large: true, disabled: true });
    dialog.foot.append(hint, button(say("Cancel"), () => close(false), { large: true }), done);

    // After a click the keys belong to the image again, not to the slider
    panel.addEventListener("pointerup", (event) => {
      if (event.target.type === "range") setTimeout(() => { if (!closed) board.focus({ preventScroll: true }); });
    });
    board.addEventListener("pointerdown", press);
    board.addEventListener("pointermove", move);
    board.addEventListener("pointerup", release);
    board.addEventListener("pointercancel", release);
    board.addEventListener("pointerleave", () => { if (!drag) { pointer = null; drawSoon(); } });
    board.addEventListener("wheel", wheel, { passive: false });
    board.addEventListener("mousedown", (event) => event.preventDefault());     // no scrolling with the middle button
    board.addEventListener("contextmenu", (event) => event.preventDefault());
    board.addEventListener("auxclick", (event) => event.preventDefault());
    board.dataset.tool = tool;

    const watcher = new ResizeObserver(() => {
      const scale = Math.min(2, devicePixelRatio || 1), box = board.getBoundingClientRect();
      const width = Math.round(box.width * scale), height = Math.round(box.width * AREA[1] / AREA[0] * scale);
      if (width && (board.width !== width || board.height !== height)) {
        board.width = width;
        board.height = height;
        drawSoon();
      }
    });
    watcher.observe(board);

    (async () => {
      const answer = await app.call("editor_open", { key });
      if (closed) return;
      if (!answer) {          // the message is in the main window
        dialog.close();
        showMain();
        return;
      }
      setup = answer;
      const [wide, high] = setup.size;
      ratio = Math.min(400 / wide, 570 / high);
      const left = Math.floor((AREA[0] - Math.round(wide * ratio)) / 2);
      const top = Math.floor((AREA[1] - Math.round(high * ratio)) / 2);
      frame = [left, top, AREA[0] - left, AREA[1] - top];
      await take(setup.image, { number: 0, version });
      if (closed) return;
      buildPanel();
      show();
      board.focus({ preventScroll: true });
      if (!now.middle) settleSoon();
    })();
  };
})();
