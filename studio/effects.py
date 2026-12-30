"""The dialog for the effects, for all images together and for single ones."""
import time

import tubesmith as ts
from tubesmith import say

SMALL = (90, 160), (116, 116)       # the pictures of the looks, twice their size on the page for sharp screens


class Effects:
    """Everything is tried on a copy. Nothing changes in the window before a click on Done.

    The effects in work are always the ones that are being edited: those of all images, or of the visible one.
    """
    effects_work = None

    # ---- Opening and closing ----

    def do_effects_open(self, only=None):
        """Start with the effects of the window. With only it is for this single image."""
        state = self.state
        weather = state["weather"]
        everything, own = dict(state["effects"][weather]), dict(state["own"][weather])
        self.effects_work = work = {
            "all": everything, "own": own, "effects": everything, "chosen": next(iter(everything), None),
            "single": only is not None, "key": None, "undo": [], "rooms": {}, "source": {}, "clear": None,
            "edits": state["edits"][weather], "sent": None,
            "pictures": {None: (state["images"], state["edits"][weather])}}     # the images for every choice
        self.effects_load_images()
        source, paths = work["source"], state["paths"][weather]
        work["keys"] = keys = [key for key in self.names_of(weather) if key in paths and (
            key == only or ts.visible_box(source[key]))] or [key for key in source if key in paths]
        work["key"] = only or next(
            (key for key in ("8", "01d") if key in keys and weather is not ts.SLIDES), keys[0])
        self.effects_choose()
        return dict(self.effects_reply(), weather=bool(weather),
                    looks=[{"name": "None", "title": say("None")}] + [
                        {"name": name, "title": say(name)} for name in ts.LOOKS],
                    groups=[{"title": say(group + "|effects"), "effects": [
                        {"name": name, "title": say(effect.title)} for name, effect in ts.EFFECTS.items()
                        if effect.group == group]} for group in ts.EFFECT_GROUPS])

    def do_effects_close(self, keep=False):
        """Done or Cancel."""
        work, state = self.effects_work, self.state
        if not work:
            return
        weather = state["weather"]
        if keep and (work["all"] != state["effects"][weather] or work["own"] != state["own"][weather]):
            self.effects_load_images()          # they know which backgrounds have to go
            self.remember()
            state["effects"][weather], state["own"][weather] = work["all"], work["own"]
            state["edits"][weather] = dict(work["edits"])
            state["finished"][weather] = False
            self.refresh(say("Effects applied.") if work["all"] or work["own"] else say("Effects removed."))
        self.effects_work = None

    # ---- Pictures ----

    def effects_load_images(self):
        """Images with a background have to be transparent. That changes with the effects."""
        work, state = self.effects_work, self.state
        weather = state["weather"]
        names = self.digits_only(state["paths"][weather])
        clear = frozenset(key for key in names if self.covered(key, work["all"], work["own"]))
        clear = None if clear == {key for key in names if self.covered(key)} else clear
        if clear not in work["pictures"]:
            edits = self.cleared(state["edits"][weather], clear)
            work["pictures"][clear] = self.prepare_all(edits, clear)[0], edits
        if work["source"] and clear == work["clear"]:
            return
        images, work["edits"] = work["pictures"][clear]
        work["clear"] = clear
        work["source"] = dict(images if weather is not False else ts.tint_images(images, state["tint"]))

    def effects_picture(self, key, effects, together=False):
        """One image with effects, before its colors are reduced. This is fast enough while a slider moves.

        With together it gets the size that fits the effects of all images, like on the clock.
        """
        work, state = self.effects_work, self.state
        weather = state["weather"]
        slides = weather is ts.SLIDES
        display = (ts.WEATHER_BOX, ts.WEATHER_BOX) if weather else (ts.WIDTH, ts.HEIGHT)
        every = [self.effects_of(other) for other in work["keys"]] if together and not slides else [effects]
        tightest = min(every, key=lambda found: ts.effect_room(found, slides))
        self.effects_load_images()
        room = ts.effect_room(tightest, slides), work["clear"]
        if room not in work["rooms"]:
            if len(work["rooms"]) > 40:
                work["rooms"].clear()
            work["rooms"][room] = ts.arrange(work["source"], self.enlarge, state["fixed"],
                                             state["size"][weather] / 100,
                                             dict.fromkeys(work["source"], tightest), slides)
        image = ts.with_effects(work["rooms"][room][key], effects, display, state["background"], slides)
        return ts.on_screen(image, display)

    def do_effects_looks(self, start=0):
        """Small pictures of the looks with an own image, as many as fit in a moment. The page asks for the rest."""
        work = self.effects_work
        if not work:
            return None
        names, pictures, begin = ["None", *ts.LOOKS], {}, time.monotonic()
        size = SMALL[1 if self.state["weather"] else 0]
        while start < len(names) and (not pictures or time.monotonic() - begin < 0.08):
            name = names[start]
            small = self.effects_picture(work["key"], ts.clean_effects(ts.LOOKS.get(name, {})))
            small.thumbnail(size, ts.Image.Resampling.LANCZOS)
            pictures[name] = self.url(small)
            start += 1
        return {"pictures": pictures, "next": start if start < len(names) else None}

    # ---- What is edited ----

    def effects_of(self, key):
        """All effects of an image together."""
        work = self.effects_work
        return ts.effects_for(work["own"][key], work["all"]) if key in work["own"] else work["all"]

    def effects_choose(self):
        """Get the effects that are edited now."""
        work = self.effects_work
        own = work["own"].get(work["key"], {"effects": {}})
        work["effects"] = own["effects"] if work["single"] else work["all"]
        if work["chosen"] not in work["effects"]:
            work["chosen"] = next(iter(work["effects"]), None)

    def effects_with_all(self):
        """True if the visible image has the effects of all images as well."""
        work = self.effects_work
        return work["own"].get(work["key"], {"all": True})["all"]

    def effects_begin(self):
        """Keep everything that Undo brings back."""
        work = self.effects_work
        work["undo"] = work["undo"][-99:] + [
            {key: dict(work[key]) if key == "own" else work[key] for key in ("all", "own", "single", "key", "chosen")}]

    def effects_keep(self, effects, with_all=None):
        """Put changed effects where they belong. An image without own ones is like all the others."""
        work = self.effects_work
        work["effects"] = effects = ts.clean_effects(effects)
        if not work["single"]:
            work["all"] = effects
            return
        if with_all is None:
            with_all = self.effects_with_all()
        work["own"].pop(work["key"], None)
        if effects or not with_all:
            work["own"][work["key"]] = {"effects": effects, "all": with_all}

    def effects_change(self, effects, chosen):
        """Use other effects, as one step for Undo."""
        self.effects_begin()
        self.effects_keep(effects)
        self.effects_work["chosen"] = chosen
        return self.effects_reply()

    # ---- What the page shows ----

    def effects_settings(self):
        """The sliders and colors of the chosen effect."""
        name = self.effects_work["chosen"]
        if not name:
            return None
        effect, values = ts.EFFECTS[name], self.effects_work["effects"][name]
        # The sliders of the background are for its picture
        sliders = effect.sliders.items() if values.get("picture", True) else ()
        return {
            "name": name, "title": say(effect.title), "picture": values.get("picture"),
            "sliders": [{"key": key, "label": say(label), "low": low, "high": high, "start": start,
                         "value": values[key], "unit": "\u00b0" if key == "angle" else ""}
                        for key, (label, low, high, start) in sliders],
            "colors": [{"key": key, "label": say(label), "own": own, "like": values[key] == ts.OWN,
                        "start": values[key] if values[key] != ts.OWN else "#ffffff" if start == ts.OWN else start,
                        "paint": [values[key]] if values[key] != ts.OWN else [
                            "#%02x%02x%02x" % ts.TINTS[tint] for tint in ("red", "yellow", "green", "blue")]}
                       for key, (label, start, own) in effect.colors.items()]}

    def effects_reply(self):
        """The whole dialog. The picture is only there if it is a new one."""
        work = self.effects_work
        key = work["key"]
        # The other images matter as well, all get the same room
        now = key, work["all"], dict(work["own"])
        picture = None
        if now != work["sent"]:
            picture = self.url(self.effects_picture(key, self.effects_of(key), True))
            work["sent"] = now
        return {
            "picture": picture, "key": key, "title": self.title_of(key), "single": work["single"],
            "hasOwn": key in work["own"] and not work["single"], "withAll": self.effects_with_all(),
            "look": next((name for name in ["None", *ts.LOOKS]
                          if work["effects"] == ts.clean_effects(ts.LOOKS.get(name, {}))), None),
            "effects": list(work["effects"]), "chosen": work["chosen"], "settings": self.effects_settings(),
            "canUndo": bool(work["undo"])}

    # ---- Clicks ----

    def do_effects_scope(self, single):
        """Edit the effects of all images, or only of the visible one."""
        self.effects_work["single"] = bool(single)
        self.effects_choose()
        return self.effects_reply()

    def do_effects_with_all(self):
        """Show the effects of all images on this one as well, or only its own."""
        self.effects_begin()
        self.effects_keep(self.effects_work["effects"], not self.effects_with_all())
        return self.effects_reply()

    def do_effects_look(self, name):
        """A ready-made look, "None" for no effects."""
        effects = ts.clean_effects(ts.LOOKS.get(name, {}))
        return self.effects_change(effects, next(iter(effects), None))

    def do_effects_surprise(self):
        effects = ts.random_effects()
        return self.effects_change(effects, next(iter(effects)))

    def do_effects_click(self, name):
        """The first click adds an effect, later ones show its settings."""
        work = self.effects_work
        if name in work["effects"]:
            work["chosen"] = name
            return self.effects_reply()
        return self.effects_change(dict(work["effects"], **{name: {}}), name)

    def do_effects_remove(self):
        work = self.effects_work
        effects = {name: values for name, values in work["effects"].items() if name != work["chosen"]}
        return self.effects_change(effects, next(iter(effects), None))

    def do_effects_set(self, name, values, begin=False):
        """New values for sliders or colors of an effect. All of a slider's way is one step for Undo."""
        work = self.effects_work
        if name in work["effects"]:         # it can be gone if the slider was still moving
            if begin:
                self.effects_begin()
            self.effects_keep(dict(work["effects"], **{name: dict(work["effects"][name], **values)}))
        return self.effects_reply()

    def do_effects_behind(self, path=""):
        """A picture for the background, or only the color again."""
        if path:
            problem, worked = self.guarded(lambda: ts.open_source(path))
            if not worked:
                return dict(self.effects_reply(), problem=problem)
        return self.do_effects_set("background", {"picture": path}, True)

    def do_effects_undo(self):
        work = self.effects_work
        if work["undo"]:
            work.update(work["undo"].pop())
            self.effects_choose()
        return self.effects_reply()

    def do_effects_step(self, by):
        """Show the next or the previous image."""
        work = self.effects_work
        keys = work["keys"]
        work["key"] = keys[(keys.index(work["key"]) + by) % len(keys)]
        self.effects_choose()
        return self.effects_reply()
