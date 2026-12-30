"""The editor for a single image: place, cut out and correct it.

The page draws the image itself, so moving and painting do not have to wait for Python. It gets the colors of the
image, how transparent every pixel is and where it is placed, see Session.show().
"""
import io
import math

import tubesmith as ts

Image = ts.Image
CUTS = ("remove", "tolerance", "edge", "inside", "paint")       # what decides which parts are visible
ROUGH = 600                 # while a slider moves, larger images are cut out in a smaller size


def same(one, two, keys):
    """Compare parts of two edits, the painted parts by identity."""
    return all(one[key] is two[key] if key == "paint" else one[key] == two[key] for key in keys)


class Session:
    """The open editor. Nothing changes in the window before a click on Done."""

    # What the page can do, everything else is only used in here
    ACTIONS = ("settle", "change", "move", "wand", "paint", "crop", "undo", "reset", "step", "automatic", "fit",
               "center", "turn", "mirror", "background", "fill", "restore_all")

    def __init__(self, studio, first):
        self.studio, self.weather, self.key = studio, studio.state["weather"], first
        self.paths = studio.state["paths"][self.weather]
        self.keys = [key for key in studio.names_of(self.weather) + [ts.BACKGROUND] if key in self.paths]
        self.size = (ts.WEATHER_BOX, ts.WEATHER_BOX) if self.weather else (ts.WIDTH, ts.HEIGHT)
        self.edits = dict(studio.state["edits"][self.weather])
        self.before = dict(self.edits)
        self.undone, self.redone = [], []
        self.last = None            # the automatic size and position: edit, key, values
        self.middle = None          # the position in the middle for zoom 1: key, edit, x, y
        self.finished = None        # the image after cutting: key, edit, source, image
        self.rough = False          # True: the page has only an approximation until settle()
        self.reduced = None
        self.effect_pictures = {}
        self.sent_sources, self.sent_cut, self.sent_behind = {}, None, None

    # ---- The current image ----

    def edit(self):
        return self.edits.get(self.key, ts.NO_EDIT)

    def source(self):
        return self.studio.get_source(self.paths[self.key])

    def cut(self):
        """The image without its background and the erased parts."""
        source, edit, old = self.source(), self.edit(), self.finished
        if not old or old[0] != self.key or old[2] is not source or not same(old[1], edit, CUTS):
            cache = self.studio.cuts.setdefault((self.weather, self.key), {})
            self.finished = self.key, edit, source, ts.cut_out(source, edit, cache)
        return self.finished[3]

    def rough_cut(self):
        """The same in a smaller size, that is a lot faster."""
        source = self.source()
        if not self.reduced or self.reduced[0] is not source:
            self.reduced = source, source.reduce(math.ceil(max(source.size) / ROUGH)), {}
        return ts.cut_out(self.reduced[1], self.edit(), self.reduced[2])

    def prepared(self, key, **values):
        edit = dict(self.edits.get(key, ts.NO_EDIT), **values) if values else self.edits.get(key, ts.NO_EDIT)
        return self.studio.prepare(key, self.paths[key], edit, self.weather)

    def free_placement(self):
        """The size and position the image gets if nobody changes it."""
        key, values = self.key, self.edit()
        if key == ts.BACKGROUND or self.weather is ts.SLIDES:
            return ts.cover(self.source() if key == ts.BACKGROUND else self.cut(), values, self.weather)
        free = {other: self.prepared(other) for other in self.keys if other == key or other != ts.BACKGROUND
                and not self.edits.get(other, ts.NO_EDIT)["placed"]}
        if values["placed"]:
            free[key] = self.prepared(key, placed=False)
        images = {other: found[0] for other, found in free.items()}
        boxes = {other: found[1] for other, found in free.items()}
        image, box = images[key], boxes[key]
        if self.weather:
            box = box or (0, 0) + image.size
            factor = ts.icon_factor({other: images[other].crop(boxes[other] or (0, 0, 1, 1)) for other in images},
                                    self.studio.enlarge)[0]
        else:
            if not box:
                return self.fitted(False)
            cropped = ts.crop_borders(images, boxes)
            alike = [boxes[other] for other in images if boxes[other] and images[other].size == image.size]
            box = (min(b[0] for b in alike), min(b[1] for b in alike), max(b[2] for b in alike),
                   max(b[3] for b in alike))
            factor = min(ts.common_factor(cropped, self.studio.enlarge), ts.fit(cropped[key]))
        factor *= self.studio.state["size"][self.weather] / 100
        return {"placed": True, "zoom": factor, "x": (image.width - box[0] - box[2]) / 2 * factor,
                "y": (image.height - box[1] - box[3]) / 2 * factor}

    def fitted(self, fill):
        """Size and position that show everything, or fill the display."""
        if self.key == ts.BACKGROUND and fill:
            return ts.cover(self.source(), self.edit(), self.weather)
        return ts.place(self.cut(), self.edit(), self.weather, fill, self.studio.covered(self.key))

    def placement(self):
        """The edit with the size and position that are visible right now."""
        values = self.edit()
        if values["placed"]:
            return values
        if self.last is None or self.last[0] is not values or self.last[1] != self.key:
            self.last = values, self.key, dict(values, **self.free_placement())
        return self.last[2]

    def middle_known(self):
        keys = ("angle", "mirror") + CUTS
        return bool(self.middle) and self.middle[0] == self.key and same(self.middle[1], self.edit(), keys)

    def centered(self):
        """The position that puts the visible part of the image in the middle."""
        if not self.middle_known():
            found = self.fitted(False)
            self.middle = self.key, self.edit(), found["x"] / found["zoom"], found["y"] / found["zoom"]
        zoom = self.placement()["zoom"]
        return {"x": self.middle[2] * zoom, "y": self.middle[3] * zoom}

    # ---- Changing it ----

    def snapshot(self):
        self.undone = self.undone[-99:] + [(self.key, dict(self.edits))]
        self.redone = []

    def set(self, begin=True, **values):
        """Change the edit. With begin it is a new step for Undo."""
        if begin:
            self.snapshot()
        self.edits[self.key] = dict(self.edit(), **values)

    def set_place(self, begin=True, **values):
        now = self.placement()
        self.set(begin, **dict({key: now[key] for key in ("zoom", "x", "y")}, placed=True, **values))

    def paint_copy(self):
        paint, size = self.edit()["paint"], self.source().size
        if not paint:
            return Image.new("L", size, 128)
        return paint.copy() if paint.size == size else paint.resize(size)

    def settle(self):
        """Everything exactly, after a slider stopped."""
        self.centered()

    def change(self, values, begin=True, quick=False):
        """Move a slider or switch something."""
        known = set(ts.SLIDER_RANGES) | {"inside", "invert"}
        values = {key: value for key, value in values.items() if key in known}
        for key in values.keys() & ts.SLIDER_RANGES.keys():
            low, high = ts.SLIDER_RANGES[key]
            values[key] = min(max(values[key], low), high)
        quick = quick and max(self.source().size) > ROUGH and bool(values.keys() & {"angle", "tolerance", "edge"})
        keep = self.placement() if quick else None
        self.set(begin, **values)
        if quick:       # finding the automatic position again takes too long for every step of the slider
            self.last = self.edit(), self.key, dict(keep, **values)
            self.rough = True
        return quick

    def move(self, zoom, x, y, begin=True):
        self.set(begin, placed=True, zoom=min(max(zoom, ts.ZOOMS[0]), ts.ZOOMS[1]), x=float(x), y=float(y))

    def wand(self, x, y):
        """Remove the color at a point of the image."""
        point, image = (math.floor(x), math.floor(y)), self.source()
        if all(0 <= value < side for value, side in zip(point, image.size)):
            current = self.cut()
            if current.getpixel(point)[3] >= 16:
                paint = self.paint_copy()
                paint.paste(0, mask=ts.wand_mask(current, point, self.edit()["tolerance"]))
                self.set(paint=paint)

    def paint(self, points, radius, erase):
        """One stroke of the brush in pixels of the image: [x, y, x, y, ...]. The page shows it already."""
        shown = self.is_sent()
        paint, value = self.paint_copy(), 0 if erase else 255
        pen = ts.ImageDraw.Draw(paint)
        points = list(zip(points[::2], points[1::2]))
        for one, two in zip(points, points[1:]):
            pen.line([*one, *two], value, max(1, round(radius * 2)))
        for x, y in points:
            pen.ellipse((x - radius, y - radius, x + radius, y + radius), value)
        self.set(paint=paint)
        if shown:
            self.sent_cut = self.key, self.edit(), self.source()

    def crop(self, box, at, shape):
        """Keep what is in a box, given in pixels of the display from its middle. With shape it fills the tube."""
        values, side = dict(self.placement(), **{key: at[key] for key in ("zoom", "x", "y")}), self.source().size
        x1, y1, x2, y2 = box
        keep = Image.new("L", side)
        ts.ImageDraw.Draw(keep).polygon([ts.source_point(values, side, *point) for point in (
            (x1, y1), (x2, y1), (x2, y2), (x1, y2))], 255)
        paint = Image.new("L", side)
        paint.paste(self.paint_copy(), mask=keep)
        if shape:
            factor = self.size[0] / abs(x2 - x1)
            self.set(paint=paint, placed=True, zoom=min(values["zoom"] * factor, ts.ZOOMS[1]),
                     x=(values["x"] - (x1 + x2) / 2) * factor, y=(values["y"] - (y1 + y2) / 2) * factor)
        else:
            self.set(paint=paint)

    def undo(self, back=True):
        here, there = (self.undone, self.redone) if back else (self.redone, self.undone)
        if here:
            there.append((self.key, dict(self.edits)))
            self.key, self.edits = here.pop()

    def reset(self):
        if self.key in self.edits:
            self.snapshot()
            del self.edits[self.key]

    def step(self, by):
        self.key = self.keys[(self.keys.index(self.key) + by) % len(self.keys)]

    def automatic(self):
        self.set(placed=False)

    def fit(self, fill=False):
        self.set(**self.fitted(fill))

    def center(self):
        self.set_place(**self.centered())

    def turn(self, degrees):
        self.set(angle=(self.edit()["angle"] + degrees + 180) % 360 - 180)

    def mirror(self):
        self.set(mirror=not self.edit()["mirror"], angle=-self.edit()["angle"] or 0.0)      # 0.0 and not -0.0

    def background(self):
        """Digits have holes, icons more often have white parts that should stay."""
        remove = not self.edit()["remove"]
        self.set(remove=remove, inside=not self.weather if remove else self.edit()["inside"])

    def fill(self, color=None):
        """A color behind the image, or none."""
        if color:
            self.set_place(fill=color)
        else:
            self.set(fill=None)

    def restore_all(self, cropping=False):
        """Bring back what was cut away or erased. After cutting the whole image fits in again."""
        self.set(paint=None, placed=self.edit()["placed"] and not cropping)

    def changed(self):
        return set(self.before) != set(self.edits) or any(
            not ts.same_edit(self.before[key], self.edits[key]) for key in self.before)

    # ---- What the page shows ----

    def is_sent(self):
        """True if the page knows which parts of the image are visible."""
        old = self.sent_cut
        return bool(old) and old[0] == self.key and old[2] is self.source() and same(old[1], self.edit(), CUTS)

    def behind(self):
        """What is visible behind a transparent image, or None."""
        studio, key = self.studio, self.key
        if not studio.covered(key) or self.edit()["fill"]:
            return None
        own, effects = studio.state["own"][self.weather].get(key), studio.state["effects"][self.weather]
        effects = ts.effects_for(own, effects) if own else effects
        if "background" not in effects:
            return self.prepared(ts.BACKGROUND)[0]
        if key not in self.effect_pictures:
            self.effect_pictures[key] = ts.behind_image(effects["background"], self.size)
        return self.effect_pictures[key]

    def mask(self, alpha):
        """How visible every pixel is, as a white image. None if everything is."""
        if alpha.getextrema()[0] == 255:
            return None
        return self.studio.url(Image.merge("LA", (Image.new("L", alpha.size, 255), alpha)))

    def colors(self, image):
        """The colors of the image. A large photo is sent as JPEG, everything else takes too long."""
        rgb = image.convert("RGB")
        if image.width * image.height <= 500000 or image.getchannel("A").getextrema()[0] < 255:
            return self.studio.url(rgb)
        data = io.BytesIO()
        rgb.save(data, "JPEG", quality=92, subsampling=0)
        return self.studio.url(data.getvalue(), "jpeg")

    @staticmethod
    def levels(values):
        """What adjust() does to a color: 256 values for each channel, and then the saturation as a factor."""
        ramp = Image.frombytes("L", (256, 1), bytes(range(256))).convert("RGBA")
        table = list(ts.adjust(ramp, dict(values, saturation=0)).getchannel("R").tobytes())
        saturation = values["saturation"] / 100
        if table == list(range(256)) and not saturation:
            return None
        return {"table": table, "saturation": 1 + saturation * (2 if saturation > 0 else 1)}

    def show(self, quick=False):
        """Everything about the current image. Pictures are only in it if they are new for the page.

        source: the colors, the original transparency and the size. mask: the transparency after cutting.
        behind: the picture behind it.
        """
        if self.rough and not quick:
            self.last, self.rough = None, False
        values, source, behind = self.placement(), self.source(), self.behind()
        result = {
            "key": self.key, "title": self.studio.title_of(self.key), "background": self.key == ts.BACKGROUND,
            "placed": self.edit()["placed"], "painted": values["paint"] is not None, "levels": self.levels(values),
            "values": {name: values[name] for name in ts.NO_EDIT if name not in ("placed", "paint")},
            "undo": bool(self.undone), "redo": bool(self.redone), "changed": self.changed(), "rough": self.rough,
            "middle": self.middle[2:] if self.middle_known() else None}
        if self.sent_sources.get(self.key) is not source:
            result["source"] = {"colors": self.colors(source), "mask": self.mask(source.getchannel("A")),
                                "size": source.size}
        if quick and not self.is_sent():
            result["mask"] = self.mask(self.rough_cut().getchannel("A"))
        elif not self.is_sent():
            result["mask"] = self.mask(self.cut().getchannel("A"))
            result["pixels"] = ts.is_pixel_art(self.cut())
        if behind is not self.sent_behind:
            result["behind"] = self.studio.url(behind) if behind else None
        # Only now, so that nothing is missing after an error
        self.sent_sources[self.key], self.sent_behind = source, behind
        if "mask" in result:
            self.sent_cut = None if quick else (self.key, self.edit(), source)
        return result


class Editor:
    """The part of the window that belongs to the editor."""

    editor = None
    before_editor = None        # its message, if the main window did not change and is not sent again

    def do_editor_open(self, key):
        """Returns what the page has to know about the images, and the first one."""
        weather = self.state["weather"]
        if key not in self.state["paths"][weather]:
            return None
        self.editor = Session(self, key)
        result = {"weather": bool(weather), "size": self.editor.size, "ranges": ts.SLIDER_RANGES, "zooms": ts.ZOOMS,
                  "start": {name: ts.NO_EDIT[name] for name in ts.SLIDER_RANGES}, "image": self.editor.show()}
        self.leave_window()
        return result

    def leave_window(self):
        """The answer is only for the editor, also if something goes wrong."""
        self.before_editor = self.message, self.level
        self.tell("")

    def do_editor(self, action, key, **values):
        """Do something with the image the page shows, and return how it looks then."""
        if not self.editor or action not in Session.ACTIONS:
            return None
        self.leave_window()
        quick = False
        if key == self.editor.key:      # or the page did not know yet that there is another image now
            quick = getattr(self.editor, action)(**values)
        return self.editor.show(bool(quick))

    def do_editor_close(self, keep=False):
        editor, self.editor = self.editor, None
        if editor and keep and editor.changed():
            self.remember()
            self.state["edits"][editor.weather] = {key: value for key, value in editor.edits.items()
                                                   if not ts.same_edit(value, ts.NO_EDIT)}
            self.refresh(ts.say("Changes applied."))

    def view(self):
        if self.before_editor:
            result = {"desktop": self.desktop, "settings": self.wishes, "theme": ts.THEMES[self.wishes["theme"]],
                      "message": self.message, "level": self.level}
            self.message, self.level = self.before_editor
            self.before_editor = None
            return result
        return super().view()
