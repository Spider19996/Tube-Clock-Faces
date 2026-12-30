"""The window of Tubesmith without any drawing: its state and what every click does.

The same code runs in the desktop program and, with Pyodide, in the browser. The page in web/ only shows what
view() returns and reports clicks to call().
"""
import base64
import contextlib
import io
import os
import re

import tubesmith as ts
from tubesmith import say


class Studio:
    """One open window. Every action is a method do_<name>, see call()."""

    def __init__(self, desktop=False, settings=None, options=None):
        self.desktop = desktop          # True: files are read from and written to the computer
        self.wishes = ts.load_settings() if desktop else ts.clean_settings(settings or {})
        ts.use_language(self.wishes["language"])
        self.options = options
        start_colors = getattr(options, "colors", None) or self.wishes["quality"]
        start_effects = getattr(options, "effect", None) or {}
        tint = getattr(options, "tint", None)
        given = getattr(options, "enlarge", None)

        def for_all(value):
            return {kind: value.copy() if isinstance(value, dict) else value for kind in (False, True, ts.SLIDES)}

        self.start_effects = start_effects
        self.state = {
            "weather": False, "folder": None, "shown": {}, "target": None, "paths": for_all({}), "names": for_all(""),
            "colors": for_all(start_colors), "images": {}, "finished": for_all(False), "size": for_all(100),
            "background": None, "edits": for_all({}), "effects": for_all(start_effects), "own": for_all({}),
            "fixed": set(), "archive": for_all(None), "small": False, "used": None, "unsaved": False,
            "tint": tint[0] if tint else None}
        self.name = ""
        self.enlarge = self.wishes["enlarge"] if given is None else given
        self.history = []                           # for Undo
        self.sources, self.prepared, self.cuts = {}, {}, {}
        self.message, self.level = "", "muted"
        self.ready, self.marked_check = False, False
        self.requests = []          # dialogs the page has to open
        self.files = []             # downloads for the page, only in the browser
        self.upload_root = None
        self.sent_language = None
        # Set by the desktop program: pick(kind, start) returns paths, save(start, name) returns a path or None
        self.pick_dialog = self.save_dialog = None
        self.refresh()

    # ---- Talking to the page ----

    def call(self, action, args=None):
        """Run one action. Returns everything the page has to show."""
        reply, error = None, None
        self.requests, self.files = [], []
        try:
            method = getattr(self, "do_" + action)
            reply = method(**(args or {}))
        except (ts.FaceError, OSError) as problem:
            error = str(problem)
        except Exception as problem:        # show it instead of a window that does not react
            error = f"{say('Problem')}: {type(problem).__name__}: {problem}"
        if error:
            self.tell(error, "bad")
        return {"view": self.view(), "reply": reply, "error": error, "requests": self.requests, "files": self.files}

    def open_screen(self, name, **args):
        """Ask the page to open a dialog."""
        self.requests.append(dict(args, screen=name))

    @staticmethod
    def url(image, kind="png"):
        """An image or the bytes of a file, so that the page can show it."""
        if not isinstance(image, (bytes, bytearray)):
            data = io.BytesIO()
            image.save(data, "PNG", compress_level=1)
            image = data.getvalue()
        return f"data:image/{kind};base64," + base64.b64encode(image).decode("ascii")

    def tell(self, message, level="muted"):
        self.message, self.level = message, level

    def guarded(self, action):
        """Run something that prints or fails. Returns the text and if it worked."""
        output, worked = io.StringIO(), True
        with contextlib.redirect_stdout(output):
            try:
                action()
            except (ts.FaceError, OSError) as error:
                print(error)
                worked = False
        return "\n".join(row.strip().replace("Note: ", "") for row in output.getvalue().splitlines()), worked

    # ---- Files from and to the user ----

    def uploads(self):
        if not self.upload_root:
            self.upload_root = ts.temporary_folder()
        return self.upload_root

    def do_upload(self, files):
        """Keep files the page sends: [{"name": "folder/file.png", "data": base64}]. Returns their paths.

        Files of a folder are returned as this one folder.
        """
        number = 0
        while os.path.exists(batch := os.path.join(self.uploads(), str(number))):
            number += 1
        os.makedirs(batch)
        result = []
        for entry in files:
            parts = [part for part in re.split(r"[/\\]", entry["name"]) if part not in ("", ".", "..")][-2:]
            if not parts:
                continue
            path = os.path.join(batch, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as file:
                file.write(base64.b64decode(entry["data"]))
            found = os.path.dirname(path) if len(parts) > 1 else path
            if found not in result:
                result.append(found)
        return result

    def do_pick(self, kind):
        """A file dialog of the computer. Kind is image, folder, face or one of ts.FILE_KINDS."""
        return self.pick_dialog(kind, self.state["folder"] or os.path.expanduser("~"))

    def save_file(self, name, data, ask=False):
        """Give the user a finished file. Returns where it is, or None if they canceled."""
        if not self.desktop:
            self.files.append({"name": name, "data": base64.b64encode(data).decode("ascii")})
            return name
        path = os.path.join(self.target_folder(), name)
        if ask and self.save_dialog:
            path = self.save_dialog(self.target_folder(), name)
            if not path:
                return None
            ending = os.path.splitext(name)[1]
            path += "" if path.lower().endswith(ending) else ending
        with open(path, "wb") as file:
            file.write(data)
        return path

    def target_folder(self):
        """Where finished files are saved."""
        if os.path.isdir(self.wishes["folder"]):
            return self.wishes["folder"]
        folder = self.state["folder"]
        if folder and not (self.upload_root and os.path.abspath(folder).startswith(self.upload_root)):
            return folder
        downloads = os.path.expanduser("~/Downloads")     # the place of files that were dropped is not known
        return downloads if os.path.isdir(downloads) else os.path.expanduser("~")

    # ---- Images ----

    def get_source(self, path):
        """Open an image for editing, or take it from memory if the file did not change."""
        moment = os.stat(path).st_mtime_ns
        if self.sources.get(path, (None,))[0] != moment:
            self.sources[path] = moment, ts.open_source(path)
        return self.sources[path][1]

    def has_background(self):
        return ts.BACKGROUND in self.state["paths"][self.state["weather"]]

    def covered(self, key, effects=None, own=None):
        """True if there is a background behind an image, from the field or from an effect."""
        weather = self.state["weather"]
        effects, own = (self.state[part][weather] if given is None else given
                        for part, given in (("effects", effects), ("own", own)))
        return key != ts.BACKGROUND and (self.has_background() or "background" in (
            ts.effects_for(own[key], effects) if key in own else effects))

    def extra_values(self):
        """What ts.compose() needs besides the images."""
        state = self.state
        weather, effects = state["weather"], state["effects"][state["weather"]]
        own, chosen = state["own"][weather], self.digits_only(state["paths"][weather])
        single = {key: ts.effects_for(values, effects) for key, values in own.items()}
        order = [key for key in self.names_of(weather) if key in chosen]
        for number, key in enumerate(self.names_of(weather)):
            if key not in chosen and weather is not False:      # borrowed from another image, with its effects
                other = order[number % len(order)] if weather is ts.SLIDES else (
                    key[:2] + {"d": "n", "n": "d"}.get(key[2:3], ""))
                if other in single:
                    single[key] = single[other]
        return (state["fixed"], state["background"], state["size"][weather] / 100, effects, weather is ts.SLIDES,
                single)

    def folder_name(self, folder):
        """The name of a folder to call a face after. Files sent by the page have none of their own."""
        if not folder or os.path.dirname(folder) == self.uploads():
            return "my_weather" if self.state["weather"] else "my_face"
        return os.path.basename(folder)

    def wanted_name(self):
        """The name in the field, or a fitting one."""
        found = []
        self.guarded(lambda: found.append(
            ts.face_name(self.name.strip() or self.folder_name(self.state["folder"]))))
        return found[0]

    @staticmethod
    def names_of(weather):
        """All images there can be, without the background."""
        return ts.WEATHER_NAMES if weather else ts.DIGITS if weather is ts.SLIDES else ts.DIGITS + ts.EXTRAS

    def title_of(self, key):
        """How an image is called in the windows."""
        weather = self.state["weather"]
        if key == ts.BACKGROUND:
            return say("Background")
        if weather is ts.SLIDES:
            return say("Picture {}", int(key) + 1)
        if weather:
            title = ts.upper_first(say(dict(ts.WEATHER).get(key[:2], "unknown weather")))
            return say("{}, night", title) if key[2:] == "n" else title
        return say("Image {}", key)

    @staticmethod
    def digits_only(entries):
        """Everything except the background."""
        return {key: value for key, value in entries.items() if key != ts.BACKGROUND}

    def clear_for_background(self, keys=None):
        """With a background, images that are not transparent have to lose their own one, or they would hide it."""
        weather = self.state["weather"]
        paths, edits = self.state["paths"][weather], self.state["edits"][weather]
        edits.update(self.cleared(edits, [key for key in self.digits_only(
            paths if keys is None else dict.fromkeys(keys)) if self.covered(key)]))

    def cleared(self, edits, keys):
        """The edits with the background removed for all images that are not transparent."""
        weather, edits = self.state["weather"], dict(edits)
        for key in keys:
            edit = edits.get(key, ts.NO_EDIT)
            with contextlib.suppress(ts.FaceError, OSError):        # refresh() tells about broken images
                image = self.get_source(self.state["paths"][weather][key])
                if not edit["remove"] and image.getchannel("A").getextrema()[0] == 255:
                    edits[key] = dict(edit, remove=True, inside=not weather)
        return edits

    def prepare(self, key, path, edit, weather, clear=None):
        """The image with its changes and the box with its content. Only works if something is new."""
        image = self.get_source(path)
        clear = self.covered(key) if clear is None else clear
        old = self.prepared.get((weather, key, edit["placed"], clear))
        if not old or old[0] is not image or not ts.same_edit(old[1], edit):
            done = ts.cut_out(image, edit, self.cuts.setdefault((weather, key), {}))
            if key == ts.BACKGROUND:
                done = ts.background_image(done, edit, weather)
            elif weather is ts.SLIDES and not edit["placed"]:       # a photo fills the whole tube
                done = ts.placed_image(done, dict(edit, **ts.cover(done, edit, weather)), weather, clear)
            else:
                done = (ts.placed_image if edit["placed"] else ts.free_image)(done, edit, weather, clear)
            old = self.prepared[weather, key, edit["placed"], clear] = image, edit, (done, ts.visible_box(done))
        return old[2]

    def prepare_all(self, edits=None, clear=None):
        """All images with their changes. Returns them and the names of those that have their final size.

        The effects dialog has other edits, and the images in clear are the ones with a background there.
        """
        state = self.state
        weather = state["weather"]
        chosen, edits = state["paths"][weather], state["edits"][weather] if edits is None else edits
        state["background"] = None
        if self.has_background():
            state["background"] = self.prepare(ts.BACKGROUND, chosen[ts.BACKGROUND],
                                               edits.get(ts.BACKGROUND, ts.NO_EDIT), weather)[0]
        chosen = self.digits_only(chosen)
        fixed = {key for key in chosen if edits.get(key, ts.NO_EDIT)["placed"] or weather is ts.SLIDES}
        found = {key: self.prepare(key, path, edits.get(key, ts.NO_EDIT), weather,
                                   None if clear is None else key in clear) for key, path in chosen.items()}
        free = {key: done for key, (done, _) in found.items() if key not in fixed}
        if weather:
            free = {key: image.crop(found[key][1] or (0, 0, 1, 1)) for key, image in free.items()}
        else:
            free = ts.crop_borders(free, {key: found[key][1] for key in free})
        images = {key: free.get(key, found[key][0]) for key in chosen}
        if weather:
            images = ts.fill_weather(images)        # a borrowed icon keeps its size as well
            fixed |= {key for key in images if key not in chosen and key[:2] + {"d": "n", "n": "d"}[key[2]] in fixed}
        elif weather is ts.SLIDES:
            images = ts.fill_slides(images)
            fixed |= set(images)
        elif self.has_background() and "space" not in images:       # the clock shows black without an image
            images["space"] = ts.Image.new("RGBA", (1, 1))
            fixed.add("space")
        return images, fixed

    # ---- Undo ----

    def remember(self):
        """Keep everything for Undo."""
        state = self.state
        state["names"][state["weather"]] = self.name
        self.history.append(dict(
            {key: state[key] for key in ("weather", "folder", "tint")}, enlarge=self.enlarge, **{
                key: {kind: dict(value) if isinstance(value, dict) else value for kind, value in state[key].items()}
                for key in ("paths", "edits", "names", "colors", "finished", "size", "archive", "effects", "own")}))
        del self.history[:-50]
        state["unsaved"] = True

    def do_undo(self):
        if self.history:
            old = self.history.pop()
            self.enlarge = old.pop("enlarge")
            self.state.update(old)
            self.name = self.state["names"][self.state["weather"]]
            self.refresh(say("Undone."))

    def least_bits(self):
        return 2 if self.wishes["small"] else 4

    def refresh(self, message="", level=None):
        """Load the images again and show them the way the clock will."""
        state = self.state
        weather = state["weather"]
        chosen, edits = state["paths"][weather], state["edits"][weather]
        state.update(images={}, shown={}, target=None, small=False)
        ready = False

        def action():
            for key, path in list(chosen.items()):
                try:
                    self.get_source(path)
                except (ts.FaceError, OSError):
                    del chosen[key]     # keep the other images
                    raise
            if not self.digits_only(chosen):
                return
            images, state["fixed"] = self.prepare_all()
            state["images"] = images
            loose = {key: image for key, image in images.items() if key not in state["fixed"]}
            needed = loose if weather is not False else {
                key: image for key, image in loose.items() if key in ts.DIGITS}
            state["small"] = bool(needed) and min(
                ts.WEATHER_BOX / max(image.size) if weather else ts.fit(image) for image in needed.values()) >= 1.05
            shown = images if weather is not False else ts.tint_images(images, state["tint"])
            extra, effects = self.extra_values(), state["effects"][weather] or state["own"][weather]
            if state["colors"][weather] is None:
                keep = state["finished"][weather] and not edits and not effects
                colors = ts.stored_colors(images) if keep else ts.suggest_colors(
                    ts.compose(shown, self.enlarge, *extra) if state["background"] or effects else shown)
            else:
                colors = state["colors"][weather]
            state["used"] = colors
            state["shown"] = ts.finish(shown, colors, self.enlarge, *extra)
            if weather is not ts.SLIDES:
                ts.check_content(images, weather)

        problem, worked = self.guarded(action)
        missing = ts.missing_images(chosen, weather)
        if not worked:
            message, level = problem, "bad"
        elif not chosen and weather is ts.SLIDES:
            message = message or say("Add up to 10 photos or pictures. The clock shows them as a slide show.")
        elif not chosen:
            message = message or say("Drag your images into this window, or click a field to pick one.")
        elif missing:
            wanted = ", ".join(say(dict(ts.WEATHER).get(key[:2], key)) for key in missing)
            message, level = (message + "\n" + say("Still missing: {}", wanted)).strip(), "accent"
        else:
            ready = True
            size = ts.clock_size(ts.gzip_builtin(ts.make_tar(ts.encode(state["shown"], self.least_bits())),
                                                 "face.tar"))
            message = (message + "\n" + say("Ready, needs about {} KB on the clock.", size)).strip()
            if weather is ts.SLIDES and len(chosen) < len(ts.DIGITS) and not message.count("\n"):
                message += "\n" + say("The clock takes 10 pictures, yours are repeated until there are 10.")
            level = level or "good"
        self.ready = ready
        self.tell(message, level or "muted")

    # ---- Opening and adding images ----

    def do_switch(self, kind):
        """Kind is "face", "weather" or "slides"."""
        self.switch({"face": False, "weather": True, "slides": ts.SLIDES}[kind])

    def switch(self, weather):
        self.state["names"][self.state["weather"]] = self.name
        self.state["weather"] = weather
        self.name = self.state["names"][weather]
        self.refresh()

    def do_open(self, paths, slot=None, quiet=False):
        """Open whatever was chosen or dropped: images, a folder, a finished face, a project or a font."""
        chosen = [os.path.abspath(path) for path in paths]
        if not chosen:
            return
        path, lower = chosen[0], chosen[0].lower()
        if lower.endswith(ts.PROJECT):
            return self.open_project(path)
        if lower.endswith(ts.FONT_EXTENSIONS):
            return self.use_font(path)
        if not os.path.isdir(path) and not ts.is_archive(path):
            return self.add_images(chosen, slot)
        state = self.state
        found = []
        problem, worked = self.guarded(lambda: found.extend(ts.collect([path])))
        if not worked:
            return self.tell(problem, "bad")
        folder, title, candidates = found[0]
        checked, level = "", "good"
        opened = ts.is_archive(path) and not os.path.isdir(path)
        if opened:
            if self.wishes["check"]:
                self.guarded(lambda: found.append(ts.check_archive(path, state["weather"] is ts.SLIDES,
                                                                   self.least_bits())))
            if len(found) > 1:
                checked = ts.verdict(found[1])
                levels = [entry for entry, _ in found[1]["notes"]]
                if ts.BAD in levels or ts.POOR in levels:
                    checked += " " + say("Click the page with the check mark for details.")
                    level = "bad" if ts.BAD in levels else "accent"
        self.marked_check = level != "good"
        weather = ts.has_weather_names(candidates) or (ts.SLIDES if state["weather"] is ts.SLIDES else False)
        names = self.names_of(weather)
        matched = {}
        notes, _ = self.guarded(lambda: matched.update(ts.match_images(candidates, names + [ts.BACKGROUND])))
        pictures = [entry for entry in candidates if entry.lower().endswith(tuple(ts.EXTENSIONS))
                    and entry != matched.get(ts.BACKGROUND)]
        if not quiet and ts.missing_images(matched, weather) and len(pictures) <= 40:
            matched, sorted_in = self.sort_in(pictures, names, matched)
            notes = sorted_in or notes
        if not matched:
            if not quiet:
                return self.tell(say("No images found there."), "bad")
            return self.refresh()
        self.use(folder, title, matched, weather, checked or notes, opened, not opened)
        if opened:
            state["archive"][weather] = path
            if level != "good":
                self.level = level

    def sort_in(self, files, names, taken, slot=None):
        """Find the right field for every image. Unknown ones fill the empty fields in the order of their names."""
        found, unknown = ts.guess_names([path for path in files if path not in taken.values()], names)
        result = dict(taken, **found)
        start = names.index(slot) if slot else 0
        empty = [name for name in names[start:] + names[:start] if name not in result]
        if slot in result and slot not in found and unknown:
            empty.insert(0, slot)
        result.update(zip(empty, unknown))
        if len(unknown) > len(empty):
            return result, say("There was no empty field for {} of the images.", len(unknown) - len(empty))
        return result, say("Please check the order, drag an image to another field to swap them.") if unknown else ""

    def add_images(self, files, slot=None):
        """Put single images into the fields and keep the others."""
        state = self.state
        images = [path for path in files if path.lower().endswith(tuple(ts.EXTENSIONS)) and os.path.isfile(path)]
        if not images:
            return self.tell(say("This is no image, folder or face that Tubesmith can open."), "bad")
        if slot == ts.BACKGROUND and len(images) == 1:
            return self.set_background(images[0])
        slot = None if slot == ts.BACKGROUND else slot
        behind = ts.match_images(images, [ts.BACKGROUND])
        if behind and len(images) > 1:
            images.remove(behind[ts.BACKGROUND])
        elif behind and not slot:
            return self.set_background(images[0])
        else:
            behind = {}
        stems = {os.path.splitext(os.path.basename(path).lower())[0] for path in images}
        if slot is None and ts.has_weather_names(images) != bool(state["weather"]) and (
                ts.has_weather_names(images) or stems.issuperset(ts.DIGITS)):
            self.switch(not state["weather"])
        weather, folder = state["weather"], os.path.dirname(images[0])
        names = self.names_of(weather)
        if len(images) == 1 and weather is not ts.SLIDES and not ts.guess_names(images, names)[0]:
            try:
                image = ts.open_source(images[0])
            except ts.FaceError as error:
                return self.tell(str(error), "bad")
            # Many parts in one wide image are all digits at once, even if it was dropped on a field
            if len(ts.find_pieces(image)) >= (9 if weather else 10) and (
                    not slot or image.width > image.height * 1.2):
                return self.open_screen("split", path=images[0])
        if len(images) == 1 and slot:
            return self.put_images({slot: images[0]}, folder)
        found, _ = ts.guess_names(images, names)
        if weather is not ts.SLIDES and not ts.missing_images(found, weather):     # a complete set replaces the old
            matched, notes = self.sort_in(images, names, {})
            return self.use(folder, self.folder_name(folder), dict(matched, **behind), weather, notes, keep=True)
        matched, notes = self.sort_in(images, names, state["paths"][weather], slot)
        self.put_images(dict({key: path for key, path in matched.items()
                              if state["paths"][weather].get(key) != path}, **behind), folder, message=notes)

    def put_images(self, images, folder, title=None, message=""):
        """Replace some of the images."""
        state = self.state
        weather = state["weather"]
        self.remember()
        state["folder"] = state["folder"] or folder or ts.own_folder()
        state["paths"][weather].update(images)
        for key in images:
            state["edits"][weather].pop(key, None)
        state["finished"][weather] = False
        if ts.BACKGROUND in images:
            # A picture needs more colors than plain digits
            state["colors"][weather] = getattr(self.options, "colors", None) or self.wishes["quality"]
            if state["size"][weather] == 100:
                state["size"][weather] = 90                 # a small margin looks better in front of a picture
        self.clear_for_background(None if ts.BACKGROUND in images else images)
        if not self.name:
            self.name = ts.face_name(title or self.folder_name(state["folder"]))
        self.refresh(message)

    def set_background(self, path):
        self.put_images({ts.BACKGROUND: path}, os.path.dirname(path),
                        message=say("The picture is behind all images now. Click its field to edit it."))

    def do_background_color(self, color):
        """One color behind all images."""
        path = os.path.join(ts.temporary_folder(), "color.png")
        ts.Image.new("RGB", (ts.WIDTH, ts.HEIGHT), color).save(path)
        self.put_images({ts.BACKGROUND: path}, self.state["folder"],
                        "my_weather" if self.state["weather"] else "my_face",
                        say("The color is behind all images now."))

    def use(self, folder, title, matched, weather=False, notes="", finished=False, keep=False):
        """Show a new set of images. With keep the background stays, if there is one."""
        state = self.state
        self.remember()
        old, old_edits, size = state["paths"][weather], state["edits"][weather], state["size"][weather]
        keep = keep and ts.BACKGROUND in old and ts.BACKGROUND not in matched
        state["names"][state["weather"]] = self.name
        state.update(folder=folder, weather=weather)
        state["paths"][weather] = matched
        state["edits"][weather], state["own"][weather] = {}, {}
        state["size"][weather] = 90 if ts.BACKGROUND in matched else 100
        if keep:
            matched[ts.BACKGROUND] = old[ts.BACKGROUND]
            state["size"][weather] = size
            if ts.BACKGROUND in old_edits:
                state["edits"][weather][ts.BACKGROUND] = old_edits[ts.BACKGROUND]
        state["effects"][weather] = self.start_effects
        self.clear_for_background()
        state["colors"][weather] = getattr(self.options, "colors", None) or self.wishes["quality"]
        state["finished"][weather] = finished
        state["archive"][weather] = None
        tint, enlarge = getattr(self.options, "tint", None), getattr(self.options, "enlarge", None)
        state["tint"] = tint[0] if tint else None
        # A finished face stays as it is
        self.enlarge = not finished and (self.wishes["enlarge"] if enlarge is None else enlarge)
        self.name = getattr(self.options, "name", None) or title
        self.refresh(notes)

    def use_font(self, path):
        made = []
        problem, worked = self.guarded(lambda: made.append(ts.font_face(path)))
        if not worked:
            return self.tell(problem, "bad")
        title, images = made[0]
        folder = self.state["folder"] or (ts.own_folder() if not self.desktop else os.path.dirname(path))
        self.use(folder, ts.face_name(title), ts.match_images(images, ts.DIGITS + ts.EXTRAS), keep=True)

    def open_project(self, path):
        found = []
        problem, worked = self.guarded(lambda: found.append(ts.open_project_file(path)))
        if not worked:
            return self.tell(problem, "bad")
        state = self.state
        settings, images, edits = found[0]
        size = settings.get("size")
        tint, colors = settings.get("tint"), settings.get("colors")
        weather = settings.get("weather") is True or (ts.SLIDES if settings.get("slides") is True else False)
        title = settings.get("name")
        self.use(os.path.dirname(path), title if isinstance(title, str) else "", images, weather)
        state["edits"][weather] = edits
        state["own"][weather] = ts.clean_own(settings.get("own"), self.digits_only(images))
        state["effects"][weather] = ts.clean_effects(settings.get("effects"))
        state["size"][weather] = size if type(size) is int and ts.SIZES[0] <= size <= ts.SIZES[1] else 100
        state["colors"][weather] = colors if type(colors) is int and 2 <= colors <= 256 else None
        state["finished"][weather] = settings.get("finished") is True
        with contextlib.suppress(ValueError, AttributeError):
            state["tint"] = ts.tint_list(tint)[0] if tint else None
        self.enlarge = settings.get("enlarge") is not False
        state["unsaved"] = False
        self.refresh(say("Opened {}.", os.path.basename(path)))

    # ---- The fields ----

    def do_swap(self, one, two):
        """Swap two fields, one of them can be empty."""
        weather = self.state["weather"]
        self.remember()
        for entries in (self.state["paths"][weather], self.state["edits"][weather], self.state["own"][weather]):
            first, second = entries.pop(one, None), entries.pop(two, None)
            entries.update({key: value for key, value in ((one, second), (two, first)) if value is not None})
        self.refresh()

    def do_forget(self, key, image=True):
        """Remove an image, or only its changes."""
        self.remember()
        for entries in (self.state["edits"], self.state["own"]):
            entries[self.state["weather"]].pop(key, None)
        if image:
            self.state["paths"][self.state["weather"]].pop(key, None)
        self.refresh()

    def do_no_paste(self):
        self.tell(say("There is no image in the clipboard."), "bad")

    def do_paste(self, paths):
        """An image from the clipboard goes into the first empty field."""
        weather = self.state["weather"]
        slot = next((key for key in self.names_of(weather) if key not in self.state["paths"][weather]), None)
        if not slot:
            return self.tell(say("All fields are full. Remove an image first."), "bad")
        self.put_images({slot: paths[0]}, None, "my_weather" if weather else "my_face")

    def do_remove_backgrounds(self):
        """Remove the background of all images, or bring it back."""
        weather = self.state["weather"]
        chosen, edits = self.digits_only(self.state["paths"][weather]), self.state["edits"][weather]
        remove = not all(edits.get(key, ts.NO_EDIT)["remove"] for key in chosen)
        self.remember()
        for key in chosen:
            edits[key] = dict(edits.get(key, ts.NO_EDIT), remove=remove, inside=not weather)
        self.refresh(say("Click an image to correct its background.") if remove else say("The background is back."))

    # ---- Name, color, size ----

    def do_name(self, value):
        self.name = str(value)

    def do_tint(self, tint):
        """Color the face. Every click on the colorful field makes a new mix."""
        self.remember()
        self.state["tint"] = ts.random_tint() if tint == "colored" else tint
        self.refresh(say("Click again for other colors.") if tint == "colored" else "")

    def do_colors(self, number):
        self.remember()
        self.state["colors"][self.state["weather"]] = number
        self.refresh()

    def do_enlarge(self):
        self.remember()
        self.enlarge = not self.enlarge
        self.refresh()

    def do_size(self, value, begin=False):
        """Change the size of all images."""
        if begin:
            self.remember()
        self.state["size"][self.state["weather"]] = min(max(int(value), ts.SIZES[0]), ts.SIZES[1])
        self.refresh()

    # ---- Saving ----

    def do_create(self, all_colors=False):
        """Make the finished .tar.gz, one or one in every color."""
        state = self.state
        weather = state["weather"]
        if not self.ready:
            return
        wanted = self.name.strip() or self.folder_name(state["folder"])
        tints = None
        if all_colors and weather is False:
            tint = state["tint"]
            tints = [*ts.TINTS, tint if tint and tint.startswith("random:") else "colored"]
        made = []

        def action():
            folder = self.target_folder() if self.desktop else ts.temporary_folder()
            for tint in tints or [state["tint"] if weather is False else None]:
                images = state["images"] if weather is not False else ts.tint_images(state["images"], tint)
                made.append(ts.make_face(folder, images, ts.tinted_name(wanted, tint), state["used"], self.enlarge,
                                         *self.extra_values(), least=self.least_bits()))

        message, worked = self.guarded(action)
        if not worked:
            return self.tell(message, "bad")
        state.update(target=made[0], unsaved=False)
        if tints:
            result = say("Saved {} files, one per color.", len(made))
        else:
            result = say("Saved {}, {:.1f} KB.", os.path.basename(made[0]), os.path.getsize(made[0]) / 1024)
        if not self.desktop:
            for path in made:
                with open(path, "rb") as file:
                    self.save_file(os.path.basename(path), file.read())
        advice = say("Upload it in the web interface of the clock as weather icons." if weather else
                     "Upload it in the web interface of the clock as a slide show." if weather is ts.SLIDES else
                     "Upload them in the web interface of the clock as clock faces." if tints else
                     "Upload it in the web interface of the clock as a clock face.")
        self.tell(result + "\n" + advice, "good")

    def do_save_project(self):
        state = self.state
        weather = state["weather"]
        if not state["paths"][weather]:
            return
        settings = {"weather": weather is True, "slides": weather is ts.SLIDES, "effects": state["effects"][weather],
                    "own": state["own"][weather], "name": self.name, "tint": state["tint"],
                    "colors": state["colors"][weather], "enlarge": self.enlarge,
                    "finished": state["finished"][weather], "size": state["size"][weather]}
        path = os.path.join(ts.temporary_folder(), self.wanted_name() + ts.PROJECT)
        ts.save_project(path, settings, state["paths"][weather], state["edits"][weather])
        with open(path, "rb") as file:
            saved = self.save_file(os.path.basename(path), file.read(), ask=True)
        if saved:
            state["unsaved"] = False
            self.tell(say("Saved {} in full quality. Open or drop it here to continue later.",
                          os.path.basename(saved)), "good")
        return bool(saved)

    def do_save_images(self):
        """Every image as PNG the way it is shown, but with all colors. In the browser as one .zip."""
        state = self.state
        weather = state["weather"]
        images = state["images"] if weather is not False else ts.tint_images(state["images"], state["tint"])
        composed = ts.compose(images, self.enlarge, *self.extra_values())
        title = self.wanted_name() + "_images"
        if self.desktop:
            folder = target = os.path.join(self.target_folder(), title)
            number = 2
            while os.path.exists(target):
                target, number = f"{folder}_{number}", number + 1
            os.makedirs(target)
            for key, image in composed.items():
                image.save(os.path.join(target, key + ".png"))
            state["target"] = os.path.join(target, "0.png")
            title = os.path.basename(target)
        else:
            packed = io.BytesIO()
            with ts.zipfile.ZipFile(packed, "w") as archive:
                for key, image in composed.items():
                    data = io.BytesIO()
                    image.save(data, "PNG")
                    archive.writestr(f"{title}/{key}.png", data.getvalue())
            self.save_file(title + ".zip", packed.getvalue())
        self.tell(say("Saved {} images as PNG in the folder {}, with all colors.", len(composed), title), "good")

    def do_open_folder(self):
        if not (self.desktop and self.state["target"]):
            return
        folder = os.path.dirname(self.state["target"])
        if os.name == "nt":
            os.startfile(folder)
        else:
            ts.subprocess.Popen(["open" if ts.sys.platform == "darwin" else "xdg-open", folder],
                                stdout=ts.subprocess.DEVNULL, stderr=ts.subprocess.DEVNULL)

    def do_open_link(self, url):
        """Show a web page in the browser of the computer."""
        if self.desktop and url.startswith("https://"):
            import webbrowser
            webbrowser.open(url)

    def do_close(self):
        """Close the window of the program, after the page has asked."""
        if getattr(self, "close_window", None):
            self.close_window()

    def do_unsaved(self):
        """True if closing would lose changes that are not saved in a project."""
        changed = any(any(self.state[part].values()) for part in ("edits", "effects", "own"))
        return bool(self.wishes["ask"] and self.state["unsaved"] and changed)

    # ---- What the page shows ----

    def do_boot(self):
        self.sent_language = None

    def slots(self):
        """The fields of the overview, row by row."""
        state = self.state
        weather = state["weather"]
        chosen, edits, own = state["paths"][weather], state["edits"][weather], state["own"][weather]
        if weather is ts.SLIDES:
            rows = [[(digit, say("picture {}", number)) for number, digit in enumerate(ts.DIGITS, 1)]]
        else:
            if weather:
                rows = [[(code + "d", say(title)) for code, title in ts.WEATHER] + [("unknown", say("unknown"))],
                        [(code + "n", say("night")) for code, _ in ts.WEATHER]]
            else:
                rows = [[(digit, say(digit)) for digit in ts.DIGITS], [(extra, say(extra)) for extra in ts.EXTRAS]]
            # Backgrounds are chosen in the effects. Only a set that brought its own image has a field for it
            if ts.BACKGROUND in chosen:
                rows[1] += [None] * (9 - len(rows[1])) + [(ts.BACKGROUND, say("background"))]
        needed = ts.missing_images(chosen, weather) if weather is not ts.SLIDES else ()
        result = []
        for row in rows:
            entries = []
            for entry in row:
                if not entry:
                    entries.append(None)
                    continue
                key, title = entry
                image = state["shown"].get(key)
                if key == ts.BACKGROUND:
                    image = state["background"] if key in chosen else None
                entries.append({
                    "key": key, "title": title, "name": self.title_of(key), "has": key in chosen,
                    "image": self.url(image) if image else None,
                    "borrowed": bool(image and key not in chosen and (image.mode == "RGBA" or weather is ts.SLIDES)),
                    "needed": key in needed, "changed": key in edits or key in own})
            result.append(entries)
        return result

    def view(self):
        state, wishes = self.state, self.wishes
        weather = state["weather"]
        tint = state["tint"]
        kind = "own" if (tint or "").startswith("#") else "colored" if (tint or "").startswith("random:") else tint

        def rgb(color):
            return "#%02x%02x%02x" % tuple(color)

        paints = [{"tint": name, "colors": [rgb(ts.TINTS[name])] if name in ts.TINTS else
                   [rgb(ts.MIXED[key]) for key in "164253"]} for name in ts.ALL_TINTS]
        if kind == "colored":
            mixed = ts.mixed_colors(tint)
            paints = [dict(paint, colors=[rgb(mixed[key]) for key in "164253"]) if paint["tint"] == "colored" else paint
                      for paint in paints]
        chosen_colors = state["used"] if state["shown"] else None
        automatic = state["colors"][weather] is None
        described = dict(ts.COLOR_CHOICES)
        about = say(described[chosen_colors]) if chosen_colors in described else say("{} colors", chosen_colors)
        effects = state["effects"][weather]
        look = next((title for title, values in ts.LOOKS.items() if ts.clean_effects(values) == effects), None)
        listed = ", ".join(say(ts.EFFECTS[effect].title) for effect in effects)
        parts = [say(look) if look else listed if len(listed) < 60 else listed[:56] + " ..."] if effects else []
        if state["own"][weather]:
            parts.append(say("{} with own effects", len(state["own"][weather])))
        hint = say("Click an image to edit it, drag it to another field to swap, right-click for more.")
        if weather:
            hint += " " + say("Night icons are optional.")
        elif weather is ts.SLIDES:
            hint = say("Photos fill the whole tube. Click one to choose the part you see, drag it to change the order.")
        result = {
            "version": ts.VERSION, "desktop": self.desktop,
            "kind": "weather" if weather else "slides" if weather is ts.SLIDES else "face",
            "showSlides": wishes["slides"] or weather is ts.SLIDES, "settings": wishes,
            "theme": ts.THEMES[wishes["theme"]], "name": self.name, "maxName": ts.MAX_NAME,
            "tint": kind, "tintValue": tint, "tintPaints": paints, "slots": self.slots(), "hint": hint,
            "tubes": {key: self.url(image) for key, image in state["shown"].items()},
            "weatherNames": [key for key in ts.WEATHER_NAMES if key in state["shown"]],
            "colorChoices": [number for number, _ in ts.COLOR_CHOICES],
            "colors": None if automatic else chosen_colors, "used": chosen_colors,
            "quality": say("picks the best value for your images") if not chosen_colors else
            say("picked {}: {}", chosen_colors, about) if automatic else about,
            "effects": ", ".join(parts), "enlarge": self.enlarge,
            "canEnlarge": state["small"] and weather is not ts.SLIDES,
            "size": state["size"][weather], "sizes": ts.SIZES,
            "canSize": bool(state["shown"]) and weather is not ts.SLIDES,
            "ready": self.ready, "hasImages": bool(state["shown"]),
            "canSave": bool(state["paths"][weather]), "canUndo": bool(self.history),
            "markCheck": self.marked_check, "message": self.message, "level": self.level,
            "canOpenFolder": bool(self.desktop and state["target"]), "size_of_tube": [ts.WIDTH, ts.HEIGHT],
            "weatherBox": ts.WEATHER_BOX,
        }
        if self.sent_language != wishes["language"]:
            self.sent_language = wishes["language"]
            result["texts"] = dict(ts.TEXTS)
        return result
