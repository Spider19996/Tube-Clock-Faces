"""The smaller dialogs: preview, splitting an image, fonts, checking a file and the settings."""
import io
import os

import tubesmith as ts
from tubesmith import say


class Dialogs:
    """Part of Studio, see base.py."""

    preview = None      # what the preview dialog has made already
    split = None        # path of the image that is split, and the pieces found in it
    fonts = None        # the installed fonts, looking for them takes a moment
    report = None       # the last checked file

    def view(self):
        # The page has to know this before a click: browsers only open a file dialog right after one
        return dict(super().view(), hasArchive=bool(self.opened_archive()))

    def is_upload(self, path):
        """True for a copy of a file that the page sent. The user does not know its folder."""
        return bool(self.upload_root) and os.path.abspath(path).startswith(os.path.join(self.upload_root, ""))

    # ---- A picture or an animation of the finished face ----

    def do_dialogs_preview_start(self):
        """What can be in the picture. Also forgets everything made before."""
        weather, shown = self.state["weather"], self.state["shown"]
        self.preview = {"sets": {}, "wanted": None, "frames": []}
        keys = [key for key in (ts.WEATHER_NAMES if weather else ts.DIGITS + ts.EXTRAS) if key in shown
                and (weather or key != "space")]
        if weather is ts.SLIDES:
            keys = [key for key in keys if key in self.state["paths"][weather]]
        self.preview["keys"] = keys
        groups = [(say("All"), keys), (say("None"), [])]
        if weather is False:
            groups.insert(1, (say("Only digits"), [key for key in keys if key in ts.DIGITS]))
        elif weather:
            groups[1:1] = [(say("Day"), [key for key in keys if key.endswith("d")]),
                           (say("Night"), [key for key in keys if key.endswith("n") and len(key) == 3])]
        return {"groups": groups, "keys": [{
            "key": key, "title": self.title_of(key) if weather else None,
            "label": str(int(key) + 1) if weather is ts.SLIDES else key if key != "unknown" else "?"}
            for key in keys]}

    def preview_set(self, tint):
        """The finished images in one color."""
        state = self.state
        if state["weather"] is not False or tint == state["tint"]:
            return state["shown"]
        sets = self.preview["sets"]
        if tint not in sets:
            sets[tint] = ts.finish(ts.tint_images(state["images"], tint), state["used"], self.enlarge,
                                   *self.extra_values())
        return sets[tint]

    def preview_file(self, tubes, moving, all_colors, height, time, keys):
        """Make the file in memory. Returns its pictures and its content."""
        weather, tint = self.state["weather"], self.state["tint"]
        wanted = tubes, moving, all_colors, height, sorted(keys)
        if self.preview["wanted"] != wanted:        # another speed needs no new pictures
            chosen = [key for key in self.preview["keys"] if key in keys]
            tints = [tint]
            if all_colors and weather is False:
                tints = [*ts.TINTS, tint if tint and tint.startswith("random:") else "colored"]
            sets = [self.preview_set(color) for color in tints]
            frames = [picture for images in sets for picture in ts.tube_pictures(images, chosen, weather)] \
                if tubes else ts.single_pictures(sets, chosen)
            if frames and not moving:
                frames = [ts.in_a_row([frames[0]] if tubes and len(sets) == 1 else
                                      frames[::len(frames) // len(sets)] if tubes else frames)]
            if frames and height != 100:
                size = tuple(max(1, round(side * height / 100)) for side in frames[0].size)
                frames = [frame.resize(size, ts.Image.Resampling.LANCZOS) for frame in frames]
            self.preview.update(wanted=wanted, frames=frames)
        frames, data = self.preview["frames"], b""
        if frames and moving:
            data = ts.gif_file(frames, time * 100)
        elif frames:
            buffer = io.BytesIO()
            frames[0].save(buffer, "PNG", optimize=True)
            data = buffer.getvalue()
        return frames, data

    def do_dialogs_preview(self, **choice):
        """The file the way it would be saved, to show it."""
        frames, data = self.preview_file(**choice)
        if not frames:
            return {"image": None, "level": "accent", "about": say("Choose at least one image.")}
        amount = len(data) / 1024
        fine = amount < ts.GITHUB_LIMIT * 1024
        width, height = frames[0].size
        return {
            "image": self.url(data, "gif" if choice["moving"] else "png"), "width": width, "height": height,
            "level": "good" if fine else "bad", "about": "{} x {}, {}{}\n{}".format(
                width, height, say("{} images", len(frames)) + ", " if len(frames) > 1 else "",
                f"{amount:.0f} KB" if amount < 1024 else f"{amount / 1024:.1f} MB",
                say("Works on GitHub, for example in a README.") if fine else
                say("Too large for GitHub, it shows up to {} MB.", ts.GITHUB_LIMIT))}

    def do_dialogs_preview_save(self, **choice):
        """Returns False if the user canceled, the dialog stays open then."""
        frames, data = self.preview_file(**choice)
        if not frames:
            return False
        title = ts.tinted_name(self.wanted_name(), None) + "_preview" + (".gif" if choice["moving"] else ".png")
        saved = []
        problem, worked = self.guarded(lambda: saved.append(self.save_file(title, data, ask=True)))
        if not worked:
            self.tell(problem, "bad")
        elif not saved[0]:
            return False
        else:
            self.state["target"] = saved[0]
            self.tell(say("Saved {}, {:.0f} KB.", os.path.basename(saved[0]), len(data) / 1024), "good")
        return True

    # ---- One large image with all digits ----

    def do_dialogs_split_start(self, path):
        weather = self.state["weather"]
        image = self.get_source(path)
        found = ts.find_pieces(image)
        self.split = path, found
        if weather:
            names = [code + "d" for code, _ in ts.WEATHER] + [code + "n" for code, _ in ts.WEATHER] + ["unknown"]
        else:
            names = ts.DIGITS + ts.EXTRAS
        shown = image.copy()
        shown.thumbnail((1600, 800))        # twice the size on the page, for sharp screens
        return {"image": self.url(ts.on_black(shown)), "width": image.width, "height": image.height,
                "found": found, "names": names, "automatic": 2 <= len(found) <= 40,
                "columns": 9 if weather else 5, "rows": 2,
                # A row that starts with 1 is as common as one that starts with 0, so the order can be changed
                "order": " ".join(names[:min(max(len(found), 10), len(names))])}

    def do_dialogs_split(self, labels, automatic, columns, rows, boxes=None):
        """Cut the image. There is a name in labels for every part, or null to skip it.

        boxes are parts that were marked by hand, they replace the automatic ones and the grid.
        """
        weather = self.state["weather"]
        path, found = self.split
        image = self.get_source(path)
        if boxes is None:
            boxes = found if automatic else ts.grid_pieces(image.size, columns, rows)
        chosen = [(name, box) for name, box in zip(labels, boxes) if name in self.names_of(weather)]
        if not chosen:
            return
        folder, matched = ts.temporary_folder(), {}
        for (name, _), piece in zip(chosen, ts.cut_pieces(image, [box for _, box in chosen])):
            matched[name] = os.path.join(folder, name + ".png")
            piece.save(matched[name])
        title = os.path.splitext(os.path.basename(path))[0]
        if ts.missing_images(matched, weather):
            self.put_images(matched, os.path.dirname(path), title)
        else:
            self.use(os.path.dirname(path), ts.face_name(title), matched, weather, keep=True)

    # ---- A face from a font ----

    def do_dialogs_fonts(self):
        """The installed fonts as pairs of name and path. A browser does not tell Python about them."""
        if self.desktop and not self.fonts:
            self.fonts = ts.installed_fonts()
        return list((self.fonts or {}).items())

    def do_dialogs_font_sample(self, path):
        """The ten digits in a font, in twice the size of the page for sharp screens."""
        size = (800, 600)
        screen, problem = ts.Image.new("RGB", size, ts.BLACK), ""
        try:
            images = ts.draw_font(path)
            images = ts.crop_borders({digit: images[digit] for digit in ts.DIGITS})
            cell = (size[0] // 5, size[1] // 2)
            for number, image in enumerate(images.values()):
                factor = min((cell[0] - 28) / image.width, (cell[1] - 40) / image.height)
                small = image.resize((max(1, int(image.width * factor)), max(1, int(image.height * factor))),
                                     ts.Image.Resampling.LANCZOS)
                screen.paste(small, (number % 5 * cell[0] + (cell[0] - small.width) // 2,
                                     number // 5 * cell[1] + (cell[1] - small.height) // 2))
        except ts.FaceError as error:
            problem = str(error)
        return {"path": path, "image": self.url(screen), "problem": problem}

    def do_dialogs_font(self, path):
        state, before = self.state, self.state["folder"]
        if self.desktop and not before:
            state["folder"] = self.target_folder()      # nothing can be saved in the folder of installed fonts
        self.use_font(path)
        if self.level == "bad":
            state["folder"] = before

    # ---- Checking a finished file ----

    def opened_archive(self):
        path = self.state["archive"][self.state["weather"]]
        return path if path and os.path.isfile(path) else None

    def do_dialogs_check(self, path=None, saved=False):
        """Check a file, without a path the opened one. Tells if the clock can use it, and what could be better."""
        path = os.path.abspath(path or self.opened_archive())
        self.marked_check = False
        self.report = result = ts.check_archive(path, self.state["weather"] is ts.SLIDES, self.least_bits())
        levels, colors = [level for level, _ in result["notes"]], {ts.BAD: "bad", ts.POOR: "accent", ts.TIP: "muted"}
        title, better = os.path.basename(path), ""
        if result["better"] and not self.desktop:
            better = say("The improved copy looks the same and is downloaded. This file stays as it is.")
        elif result["better"] and self.is_upload(path):
            better = say("The improved copy looks the same and is saved in the folder {}. This file stays as it is.",
                         self.target_folder())
        elif result["better"]:
            better = say("The improved copy looks the same and is saved next to this file. This file stays as it is.")
        return {
            "title": say("Saved as {}", title) if saved else title, "verdict": ts.verdict(result),
            "level": "bad" if ts.BAD in levels else "accent" if ts.POOR in levels else "good",
            "sizes": say("{}, {} KB on the clock and {} KB more while in use", say(ts.upper_first(result["kind"])),
                         *result["sizes"]) if result["sizes"] else "",
            "notes": [{"level": colors[level], "label": say(ts.upper_first(level)), "text": message}
                      for level, message in result["notes"]],
            "better": better}

    def do_dialogs_improve(self):
        """Save the improved copy of the checked file and check that one."""
        path = ts.save_better(self.report)
        if not self.desktop or self.is_upload(path):
            with open(path, "rb") as file:
                saved = self.save_file(os.path.basename(path), file.read())
            path = saved if self.desktop else path
        return self.do_dialogs_check(path, True)

    # ---- Settings ----

    def do_dialogs_languages(self):
        return list(ts.list_languages().items())

    def do_dialogs_settings(self, values):
        """Change some settings. They work at once, the page of the browser keeps them itself."""
        self.wishes = ts.clean_settings(dict(self.wishes, **values))
        problem, worked = self.guarded(lambda: ts.save_settings(self.wishes)) if self.desktop else ("", True)
        if "quality" in values:
            for kind in self.state["colors"]:
                self.state["colors"][kind] = getattr(self.options, "colors", None) or self.wishes["quality"]
        if "language" in values:
            ts.use_language(self.wishes["language"])
        if "quality" in values or "language" in values:
            self.refresh()
        return {"text": say("Kept for the next start.") if worked else problem, "level": "muted" if worked else "bad"}

    def do_dialogs_defaults(self):
        return self.do_dialogs_settings(ts.SETTINGS)
