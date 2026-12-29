#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 Spider19996
#
# Tubesmith is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License, version 3, as published by the Free Software Foundation.
# It comes WITHOUT ANY WARRANTY. See https://www.gnu.org/licenses/gpl-3.0.html for details.
"""Tubesmith: turn images into a small clock face or weather icon pack for IPS tube clocks.

Works on Linux and Windows, in one of these ways:
  - put this file into the folder with your images and start it
  - drag the images, or whole folders, onto this file
  - run it in a terminal with the images or folders as arguments
It can also open a finished *.tar.gz to change it, or draw a face with a font.
The window has an editor for the images: move, zoom, rotate, crop, erase, remove the background
and correct the colors. There the names of the images do not matter. It also has effects, slide
shows and pictures or animations of the finished face.
The images are scaled to fit the display and packed as <name>.tar.gz, ready to upload in
the web interface of the clock. Your images are not changed.

Clock face:    0 to 9, optional am, pm, colon and space (png, bmp, jpg, gif, webp or tif).
Weather icons: 01d 02d 03d 04d 09d 10d 11d 13d 50d, the same with n for the night, and unknown.
               These are the icon names of OpenWeatherMap. A missing night icon is replaced by
               the day icon. Transparent parts show the empty tube of the clock face.
Which of the two it is depends on the names of the images.
Needs Python 3.8 or newer and Pillow. The window needs tkinter, the terminal does not.
With tkinterdnd2 images can be dragged into the window, everything else works without it.

Options:
  tubesmith.py [paths ...] [--font FONT] [--name NAME] [--tint COLOR] [--colors N]
               [--effect LIST] [--enlarge | --no-enlarge] [--yes] [--check] [--gui] [--version]
    paths         folders or *.tar.gz files (one face or icon pack each) or the images of one,
                  default is the folder this file is in
    --font FONT   draw a face with a font: a font file (ttf, otf) or the name of an installed font
    --tint COLOR  make the face in one color: white, red, green, yellow, blue or #rrggbb, colored
                  for a different color per digit, random for new ones every time, all for one file
                  each. Also a list: red,blue
    --effect LIST a ready-made look like neon, gold, nixie or comic, or single effects like glow,outline
    --name NAME   name of the face or icon pack, default is the name of the folder
    --colors N    colors per image, 2 to 256 (fewer = smaller file)
    --enlarge     also enlarge small images (default), --no-enlarge only shrinks
    --yes         do not ask, use the suggested value for everything not given
    --check       only check finished *.tar.gz files: can the clock use them, could they be smaller
    --gui         open a window instead of asking in the terminal
"""
import argparse
import atexit
import collections
import colorsys
import contextlib
import copy
import functools
import io
import json
import locale
import math
import operator
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import zlib

try:
    from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
except ImportError:
    Image = None

VERSION = "1.1.0"
WIDTH, HEIGHT = 135, 240
DIGITS = [str(n) for n in range(10)]
EXTRAS = ["am", "pm", "colon", "space"]
# Similar pictures next to each other compress a little better
PACK_ORDER = "1 7 4 0 8 6 5 9 3 2 am pm colon space".split()
EXTENSIONS = [".png", ".bmp", ".tif", ".tiff", ".webp", ".gif", ".jpg", ".jpeg"]
WEATHER_BOX = 128   # weather icons are drawn in a square of this size, the text is below
WEATHER = [("01", "clear sky"), ("02", "few clouds"), ("03", "clouds"), ("04", "overcast"),
           ("09", "showers"), ("10", "rain"), ("11", "thunder"), ("13", "snow"), ("50", "fog")]
WEATHER_NAMES = [code + time for code, _ in WEATHER for time in "dn"] + ["unknown"]
SLIDES = None       # the third kind of images besides True for weather icons and False for a clock face
BACKGROUND = "background"       # a picture behind all images, only in the window
FONT_EXTENSIONS = (".ttf", ".otf")
ARCHIVES = (".tar.gz", ".tgz")
TINTS = {"white": (255, 255, 255), "red": (255, 0, 0), "green": (104, 255, 0),
         "yellow": (255, 210, 0), "blue": (0, 90, 255)}
# The colors of the images for "colored", everything else is white
MIXED = {"0": (0, 31, 255), "1": (255, 0, 0), "2": (0, 193, 7), "3": (163, 0, 237), "4": (255, 191, 0),
         "5": (75, 255, 225), "6": (255, 43, 233), "7": (255, 245, 0), "8": (95, 107, 191),
         "9": (255, 125, 43), "am": (23, 255, 0), "pm": (255, 0, 0)}
ALL_TINTS = list(TINTS) + ["colored"]
MAX_NAME = 25       # longest face name the firmware accepts
BLOCK = 4096        # the clock stores files in blocks of this size
BLACK = (0, 0, 0)
COLOR_CHOICES = [
    (2, "two colors, only for plain shapes"),
    (4, "plain shapes, one color per image"),
    (16, "several colors, smooth edges"),
    (32, "colorful images"),
    (64, "photos and gradients"),
    (256, "best quality, largest file"),
]


# ---- Languages: English is in the program, the others are files next to it ----

# The finished program brings its files along in a folder of its own
HOME = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(HOME, "docs", "tubesmith.png")
LANGUAGES = os.path.join(HOME, "languages")
OWN_NAME = "_language"      # the name of a language in itself, in every file
TEXTS = {}                  # the texts of the chosen language, only the window uses it


def say(message, *values):
    """The text in the chosen language, with the values in place of {}.

    What follows a | only tells texts apart that are the same in English.
    """
    found = TEXTS.get(message) or message.partition("|")[0]
    return found.format(*values) if values else found


def upper_first(message):
    return message[:1].upper() + message[1:]


def read_language(code):
    """The texts of a language. Nothing for English and for files that are missing or broken."""
    if not re.fullmatch("[a-z]{2,3}", code):
        return {}
    try:
        with open(os.path.join(LANGUAGES, code + ".json"), encoding="utf-8") as file:
            texts = json.load(file)
    except (OSError, ValueError):
        return {}
    return {key: value for key, value in texts.items() if isinstance(value, str)} if isinstance(texts, dict) else {}


def list_languages():
    """All languages there are, as code and name."""
    found = {"en": "English"}
    if os.path.isdir(LANGUAGES):
        for entry in sorted(os.listdir(LANGUAGES)):
            code, ext = os.path.splitext(entry)
            name = read_language(code).get(OWN_NAME) if ext == ".json" else None
            if name:
                found[code] = name
    return dict(sorted(found.items(), key=lambda language: language[1].lower()))


def system_language():
    """The language of the computer, English if there is no file for it."""
    codes = []
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        codes += os.environ.get(variable, "").split(":")
    if os.name == "nt":
        with contextlib.suppress(ImportError, AttributeError, OSError):
            import ctypes
            codes.insert(0, locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), ""))
    else:
        with contextlib.suppress(ValueError):
            codes.append(locale.getlocale()[0] or "")
    code = next((re.split("[_.@]", code)[0].lower() for code in codes if code), "en")
    return code if code in list_languages() else "en"


def use_language(code):
    """Show all texts in this language. Without a code it is the one of the computer."""
    TEXTS.clear()
    TEXTS.update(read_language(code or system_language()))


class FaceError(Exception):
    """A problem the user can fix."""


def match_images(paths, names):
    """Find the image for each of the names. Returns a dictionary with the paths."""
    found = {}
    for path in sorted(paths):
        stem, ext = os.path.splitext(os.path.basename(path).lower())
        if stem in names and ext in EXTENSIONS and os.path.isfile(path):
            found.setdefault(stem, []).append((EXTENSIONS.index(ext), path))
    images = {}
    for stem, candidates in found.items():
        candidates.sort()
        images[stem] = candidates[0][1]
        if len(candidates) > 1:
            print("  Note: " + say("several images for '{}', using {}", stem, os.path.basename(candidates[0][1])))
    return images


def has_weather_names(paths):
    """True for weather icons, False for a clock face."""
    stems = {os.path.splitext(os.path.basename(path).lower())[0] for path in paths}
    return bool(stems.intersection(WEATHER_NAMES)) and not stems.issuperset(DIGITS)


def missing_images(images, weather):
    """The names that are needed, but not there."""
    if weather is SLIDES:
        return [] if images else DIGITS     # the others are repeated
    if weather:
        return [code + "d" for code, _ in WEATHER if code + "d" not in images and code + "n" not in images]
    return [digit for digit in DIGITS if digit not in images]


def check_images(images, weather):
    missing = missing_images(images, weather)
    if missing:
        raise FaceError(say("Missing images: {}", ", ".join(missing)) + "\n" + (
            say("Weather icons need one image per weather, named like on OpenWeatherMap (for example 01d.png).")
            if weather else
            say("A face needs one image per digit, named 0 to 9 (for example 0.png).\n"
            "Weather icons are named 01d, 01n, 02d and so on.")))
    if weather:
        same = [name for name in WEATHER_NAMES[:-1] if name not in images]
        if same:
            print("  Note: " + say("no image for {}, using the one for the other time of day", ", ".join(same)))
        if "unknown" not in images:
            print("  Note: " + say("no image for unknown, the clock shows no icon if the weather is not known"))
        return
    missing = [name for name in EXTRAS if name not in images]
    if missing:
        print("  Note: " + say("no image for {}, the clock shows black there", ", ".join(missing)))


def fill_weather(images):
    """Use the day icon for a missing night icon and the other way round."""
    images = dict(images)
    for code, _ in WEATHER:
        for name, other in ((code + "d", code + "n"), (code + "n", code + "d")):
            if name not in images and other in images:
                images[name] = images[other]
    return images


def fill_slides(images):
    """The clock always wants ten pictures. Repeat them if there are fewer."""
    keys = [key for key in DIGITS if key in images]
    return {digit: images.get(digit, images[keys[number % len(keys)]]) for number, digit in enumerate(DIGITS)}


def read_palette_bmp(path):
    """Read an uncompressed BMP with a palette, or return None for any other file.

    Pillow cannot read 2 bits per pixel and gets some black and white BMPs wrong.
    """
    with open(path, "rb") as file:
        data = file.read()
    if data[:2] != b"BM" or len(data) < 54:
        return None
    start, header, width, height, _, bits, compression = struct.unpack_from("<IIiiHHI", data, 10)
    count = struct.unpack_from("<I", data, 46)[0] or 1 << min(bits, 8)
    stride = (width * bits + 31) // 32 * 4
    if (header < 40 or bits not in (1, 2, 4, 8) or compression or count > 1 << bits or width <= 0
            or height == 0 or start + stride * abs(height) > len(data)):
        return None
    colors = [data[i:i + 3][::-1] for i in range(14 + header, 14 + header + 4 * count, 4)]
    colors += [bytes(3)] * ((1 << bits) - count)
    mask = (1 << bits) - 1
    # All pixels of one byte at once
    pixels = [b"".join(colors[byte >> shift & mask] for shift in range(8 - bits, -1, -bits))
              for byte in range(256)]
    rows = [b"".join(pixels[byte] for byte in data[i:i + stride])[:width * 3]
            for i in range(start, start + stride * abs(height), stride)]
    return Image.frombytes("RGB", (width, abs(height)), b"".join(rows if height < 0 else rows[::-1]))


def read_alpha_bmp(path):
    """Read a BMP with 16 bits per pixel and transparency, or return None for any other file.

    This is the format of weather icons on the clock, Pillow cannot read it.
    """
    with open(path, "rb") as file:
        data = file.read()
    if data[:2] != b"BM" or len(data) < 70:
        return None
    start, header, width, height, _, bits, compression = struct.unpack_from("<IIiiHHI", data, 10)
    masks = struct.unpack_from("<4I", data, 54)
    stride = (width * 16 + 31) // 32 * 4
    if (header < 56 or bits != 16 or compression != 3 or not all(0 < mask < 0x10000 for mask in masks)
            or width <= 0 or height == 0 or start + stride * abs(height) > len(data)):
        return None
    lowest = [mask & -mask for mask in masks]
    rows = []
    for i in range(start, start + stride * abs(height), stride):
        rows.append(bytes((pixel & mask) // low * 255 // (mask // low)
                          for pixel in struct.unpack_from(f"<{width}H", data, i)
                          for mask, low in zip(masks, lowest)))
    return Image.frombytes("RGBA", (width, abs(height)), b"".join(rows if height < 0 else rows[::-1]))


def load(path, weather=False):
    """Open an image as RGB with transparent parts on black, or as RGBA for weather icons."""
    try:
        image = read_palette_bmp(path) or read_alpha_bmp(path)
        if not image:
            with Image.open(path) as source:
                image = ImageOps.exif_transpose(source)
        image = image.convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise FaceError(say("Cannot read {}: {}", os.path.basename(path), error))
    return image if weather else on_black(image)


def on_black(image):
    if image.mode == "RGB":
        return image
    background = Image.new("RGBA", image.size, BLACK + (255,))
    return Image.alpha_composite(background, image).convert("RGB")


def content_box(image):
    """The part of the image that is not (almost) black, or None."""
    red, green, blue = (band.point(lambda v: 255 if v > 10 else 0) for band in image.split())
    return Image.merge("RGB", (red, green, blue)).getbbox()


def visible_box(image):
    """The part of the image that is not transparent, or without transparency not black, or None."""
    if image.mode == "RGBA":
        alpha = image.getchannel("A")
        if alpha.getextrema()[0] < 255:
            return alpha.point(lambda v: 255 if v > 10 else 0).getbbox()
    return content_box(image.convert("RGB"))


def crop_borders(images, found=None):
    """Cut off black borders. The content boxes of the images can be given if they are known already.

    Images of the same size are cut the same way, so a digit stays where it was drawn.
    """
    boxes = {}
    for name, image in images.items():
        box = found[name] if found else content_box(image)
        if box:
            old = boxes.get(image.size, box)
            boxes[image.size] = (min(old[0], box[0]), min(old[1], box[1]),
                                 max(old[2], box[2]), max(old[3], box[3]))
    return {name: image.crop(boxes.get(image.size, (0, 0, 1, 1))) for name, image in images.items()}


def crop_icon(image):
    """Cut off the transparent or black borders of a weather icon."""
    return image.crop(visible_box(image) or (0, 0, 1, 1))


def fit(image):
    return min(WIDTH / image.width, HEIGHT / image.height)


def few_colors(image, limit):
    colors = image.getcolors(limit)
    return [color for _, color in colors] if colors else None


def nearest_colors(image, colors):
    """Replace every pixel by the closest one of the given colors."""
    palette = Image.new("P", (1, 1))
    flat = [value for color in colors for value in color]
    palette.putpalette(flat + flat[:3] * (256 - len(colors)))
    return image.quantize(palette=palette, dither=Image.Dither.NONE).convert("RGB")


def scale(image, factor):
    size = (min(WIDTH, max(1, round(image.width * factor))),
            min(HEIGHT, max(1, round(image.height * factor))))
    if size == image.size:
        return image
    result = image.resize(size, Image.Resampling.LANCZOS)
    flat = few_colors(image, 4) if image.mode == "RGB" else None
    # Flat artwork keeps its few colors, that makes the file a lot smaller
    return nearest_colors(result, flat) if flat else result


def common_factor(images, enlarge):
    """How much the digits have to be scaled, the same for all of them."""
    common = min(fit(images[name]) for name in [d for d in DIGITS if d in images] or images)
    if 1 < common and (common < 1.05 or not enlarge):
        common = 1      # (nearly) full size already, scaling would only blur it
    return common


def scale_all(images, enlarge, size=1):
    """Scale all digits by the same factor, so they keep their relative size. A size below 1 leaves a margin."""
    if not images:
        return {}
    common = common_factor(images, enlarge)
    return {name: scale(image, min(common, fit(image)) * size) for name, image in images.items()}


def can_enlarge(images):
    if is_weather(images):
        return min(WEATHER_BOX / max(image.size) for image in images.values()) >= 1.05
    return min(fit(images[digit]) for digit in DIGITS) >= 1.05


def icon_factor(images, enlarge):
    """How much the weather icons have to be scaled and the method for it, the same for all of them."""
    common = min(WEATHER_BOX / max(image.size) for image in images.values())
    if 1 < common and (common < 1.05 or not enlarge):
        common = 1
    method = Image.Resampling.LANCZOS
    if common >= 2 and all(map(is_pixel_art, images.values())):
        common, method = int(common), Image.Resampling.NEAREST      # pixel art stays sharp
    return common, method


def scale_icons(images, enlarge, size=1):
    """Scale all weather icons by the same factor."""
    if not images:
        return {}
    common, method = icon_factor(images, enlarge)
    if size != 1:
        common, method = common * size, Image.Resampling.LANCZOS
    return {name: image if common == 1 else image.resize(
        tuple(min(WEATHER_BOX, max(1, round(side * common))) for side in image.size), method)
        for name, image in images.items()}


def to_display_color(color):
    """The color as the display shows it (RGB565)."""
    red, green, blue = color
    return (red & 0xF8, green & 0xFC, blue & 0xF8)


def two_colors(image):
    """The two colors that show the most of an image. An average would only be a dull mix of all of them."""
    def difference(one, two):
        return max(abs(a - b) for a, b in zip(one, two))

    black = sum(count for count, color in image.getcolors(WIDTH * HEIGHT) if color == BLACK)
    small = image.quantize(16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    colors = small.getcolors()
    first = BLACK if black >= 0.1 * image.width * image.height else max(colors)[1]
    return [first, max(colors, key=lambda entry: math.sqrt(entry[0]) * difference(entry[1], first))[1]]


def reduce_colors(image, limit):
    image = image.point([v & 0xF8 for v in range(256)] + [v & 0xFC for v in range(256)]
                        + [v & 0xF8 for v in range(256)])
    if few_colors(image, limit):
        return image
    if limit == 2:
        return nearest_colors(image, two_colors(image))
    # Pick the colors from the lit pixels only. Black is kept as it is, or the background glows
    # Large areas count less than their size, so small bright details keep their color
    lit = b"".join(bytes(color) * math.ceil(math.sqrt(count))
                   for count, color in sorted(image.getcolors(WIDTH * HEIGHT)) if color != BLACK)
    pixels = Image.frombytes("RGB", (len(lit) // 3, 1), lit)
    pixels = pixels.quantize(limit - 1, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return nearest_colors(image, [BLACK] + few_colors(pixels.convert("RGB"), limit))


def reduce_icon(image, limit):
    """Reduce the colors of a weather icon to what its file format can store."""
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return reduce_colors(image.convert("RGB"), limit).convert("RGBA")
    counts = alpha.histogram()
    soft = sum(counts[16:240]) > 0.02 * sum(counts[16:])
    # Soft edges need 4 bits per color and transparency. Hard edges need one bit, so 5 are left per color
    alpha = alpha.point([(v + 8) // 17 * 17 if soft else v // 128 * 255 for v in range(256)])
    visible = Image.new("RGB", image.size, BLACK)
    visible.paste(image.convert("RGB"), mask=alpha.point(lambda v: 255 if v else 0))
    visible = reduce_colors(visible, limit)
    visible = visible.point([(v + 8) // 17 * 17 if soft else v >> 3 << 3 | v >> 5 for v in range(256)] * 3)
    visible.putalpha(alpha)
    return visible


def random_tint():
    """A new mix of colors. The number in it always leads to the same mix, so it can be saved."""
    return f"random:{random.randrange(10 ** 6)}"


def mixed_colors(tint):
    """The color of every image for a face with several colors, None for a single color."""
    if tint == "colored":
        return MIXED
    if not tint.startswith("random:"):
        return None
    # Hues with the same distance to each other, or some digits would look alike
    source, names = random.Random(int(tint[7:])), DIGITS + EXTRAS[:3]
    start, places = source.random(), source.sample(range(len(names)), len(names))
    return {name: ImageColor.getrgb("hsv({:.0f},{:.0f}%,{:.0f}%)".format(
        (start + place / len(names)) % 1 * 360, source.uniform(60, 100), source.uniform(85, 100)))
        for name, place in zip(names, places)}


def tint_images(images, tint):
    """Color a face. The brightness of the images stays, so it works best with plain digits."""
    if not tint:
        return images
    levels = {name: level_of(image) for name, image in images.items()}
    brightest = max(max(level_of(on_black(image)).getextrema()[1] for image in images.values()), 1)
    result, mixed = {}, mixed_colors(tint)
    for name, level in levels.items():
        color = mixed.get(name, TINTS["white"]) if mixed else TINTS.get(tint) or ImageColor.getrgb(tint)
        result[name] = Image.merge("RGB", [level.point([min(255, round(v * part / brightest)) for v in range(256)])
                                           for part in color])
        if images[name].mode == "RGBA":
            result[name].putalpha(images[name].getchannel("A"))
    return result


def tint_list(text):
    """Read the value of --tint."""
    tints = []
    for tint in text.lower().split(","):
        tint = tint.strip()
        tint = random_tint() if tint == "random" else tint
        if tint != "all" and tint not in ALL_TINTS and not re.fullmatch("#[0-9a-f]{6}|random:[0-9]{1,6}", tint):
            raise ValueError(f"unknown color '{tint}', use {', '.join(ALL_TINTS)}, random, all or #rrggbb")
        tints += [t for t in (ALL_TINTS if tint == "all" else [tint]) if t not in tints]
    return tints


def tinted_name(name, tint):
    """Add the color to the name, short enough for the clock."""
    ending = "_" + tint.split(":")[0].strip("#") if tint else ""
    if not ending or name.lower().endswith(ending):
        return name
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:MAX_NAME - len(ending)].rstrip("_-") + ending


def looks_right(image, limit):
    """False if a larger part of the image changes its color with so few colors."""
    image = image if image.mode == "RGB" else on_black(image)
    image = image.copy()
    image.thumbnail((WIDTH, HEIGHT))
    changes = ImageChops.difference(image, reduce_colors(image, limit)).split()
    changed = ImageChops.lighter(ImageChops.lighter(*changes[:2]), changes[2]).histogram()
    return sum(changed[40:]) <= 0.05 * sum(changed)


def suggest_colors(images):
    """Few colors for plain shapes, more for colorful images."""
    needed = 0
    for image in images.values():
        image = image if image.mode == "RGB" else on_black(image)
        small = image.point(lambda v: v & 0xE0)     # similar shades count as one color
        counts = sorted((n for n, _ in small.getcolors(512)), reverse=True)
        covered = 0
        for number, count in enumerate(counts, 1):
            covered += count
            if covered >= 0.93 * image.width * image.height:
                needed = max(needed, number)
                break
    if needed <= 3 and not all(looks_right(image, 4) for image in images.values()):
        return 16
    return 4 if needed <= 3 else 16 if needed <= 6 else 32 if needed <= 12 else 64


def encode_bmp(image, least=2):
    """Write an uncompressed BMP with the smallest palette and bit depth the clock can read.

    With 4 as the least number of bits other programs can open the images as well, many cannot read 2 bits.
    """
    width, height = image.size
    data = image.tobytes()
    pixels = [to_display_color(data[i:i + 3]) for i in range(0, len(data), 3)]
    palette = sorted(set(pixels), key=lambda c: (c[0] * 3 + c[1] * 6 + c[2], c))
    index = {color: number for number, color in enumerate(palette)}
    # No 1 bit: the firmware can replace the color of those images
    bits = 2 if len(palette) <= 4 and least <= 2 else 4 if len(palette) <= 16 else 8
    per_byte = 8 // bits
    row_size = (bits * width + 31) // 32 * 4
    body = bytearray()
    for y in range(height - 1, -1, -1):
        row = [index[p] for p in pixels[y * width:(y + 1) * width]]
        row += [0] * (-width % per_byte)
        packed = bytearray()
        for i in range(0, len(row), per_byte):
            value = 0
            for number in row[i:i + per_byte]:
                value = value << bits | number
            packed.append(value)
        body += bytes(packed).ljust(row_size, b"\0")
    # Full white instead of the 248,252,248 that is left after rounding
    table = b"".join(struct.pack("4B", b | b >> 5, g | g >> 6, r | r >> 5, 0) for r, g, b in palette)
    offset = 54 + len(table)
    return (b"BM" + struct.pack("<IHHI", offset + len(body), 0, 0, offset)
            + struct.pack("<IiiHHIIiiII", 40, width, height, 1, bits, 0, len(body), 0, 0,
                          len(palette), len(palette))
            + table + bytes(body))


def encode_icon(image, least=2):
    """Write a BMP with 16 bits per pixel and transparency, the clock face shows through."""
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return encode_bmp(image.convert("RGB"), least)
    soft = any(alpha.histogram()[1:255])
    masks = (0x0F00, 0x00F0, 0x000F, 0xF000) if soft else (0x7C00, 0x03E0, 0x001F, 0x8000)
    width, height = image.size
    data = image.tobytes()
    pixels = [0 if not a else (a >> 4) << 12 | (r >> 4) << 8 | (g >> 4) << 4 | b >> 4 if soft else
              0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3
              for r, g, b, a in zip(*(data[i::4] for i in range(4)))]
    body = b"".join(struct.pack(f"<{width}H", *pixels[y * width:(y + 1) * width]) + bytes(width % 2 * 2)
                    for y in range(height - 1, -1, -1))
    return (b"BM" + struct.pack("<IHHI", 70 + len(body), 0, 0, 70)
            + struct.pack("<IiiHHIIiiII", 56, width, height, 1, 16, 3, len(body), 0, 0, 0, 0)
            + struct.pack("<4I", *masks) + body)


def make_tar(files):
    # Equal weather icons next to each other, or gzip does not notice that they are equal
    contents = list(files.values())
    order = PACK_ORDER + sorted(WEATHER_NAMES, key=lambda n: contents.index(files[n]) if n in files else 0)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in order:
            if name in files:
                info = tarfile.TarInfo(name + ".bmp")
                info.size = len(files[name])
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(files[name]))
    return buffer.getvalue()


def gzip_builtin(data, name):
    best = None
    for memory in (8, 9):
        for strategy in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
            packer = zlib.compressobj(9, zlib.DEFLATED, -15, memory, strategy)
            packed = packer.compress(data) + packer.flush()
            if best is None or len(packed) < len(best):
                best = packed
    header = b"\x1f\x8b\x08\x08\0\0\0\0\x02\xff" + name.encode("ascii") + b"\0"
    return header + best + struct.pack("<II", zlib.crc32(data), len(data))


def gzip_7zip(data, name):
    """7-Zip packs tighter. Used if it is installed, None otherwise."""
    program = shutil.which("7z") or shutil.which("7zz") or shutil.which("7za")
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        path = os.path.join(os.environ.get(variable, ""), "7-Zip", "7z.exe")
        if not program and os.name == "nt" and os.path.isfile(path):
            program = path
    if not program:
        return None
    with tempfile.TemporaryDirectory() as folder:
        source, target = os.path.join(folder, name), os.path.join(folder, name + ".gz")
        with open(source, "wb") as file:
            file.write(data)
        try:
            subprocess.run([program, "a", "-tgzip", "-mx=9", "-mfb=258", "-mpass=15", target, source],
                           check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            with open(target, "rb") as file:
                packed = file.read()
            return packed if zlib.decompress(packed, 31) == data else None
        except (OSError, subprocess.CalledProcessError, zlib.error):
            return None


def face_name(name):
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "face"
    if len(name) > MAX_NAME:
        name = name[:MAX_NAME].rstrip("_-")
        print("  Note: " + say("the name is too long for the clock, using {}", name))
    return name


def load_images(paths, weather):
    """Open the images and cut off their borders."""
    images = {name: load(path, weather) for name, path in paths.items()}
    if weather:
        return {name: crop_icon(image) for name, image in images.items()}
    return crop_borders(images)


def load_face(candidates):
    weather = has_weather_names(candidates)
    paths = match_images(candidates, WEATHER_NAMES if weather else DIGITS + EXTRAS)
    check_images(paths, weather)
    images = load_images(paths, weather)
    check_content(images, weather)
    return fill_weather(images) if weather else images


def check_content(images, weather):
    for name, image in images.items():
        if name not in EXTRAS + ["unknown"] and not content_box(on_black(image)) \
                and not (image.mode == "RGBA" and image.getchannel("A").getextrema()[1]):
            raise FaceError(say("The image for {} is completely black or empty.", name))


def is_weather(images):
    return any(name in images for name in WEATHER_NAMES)


def arrange(images, enlarge, fixed=(), size=1, chosen=(), pictures=False):
    """Scale all images that do not have their final size already. Some effects need room around the image.

    There are the effects of every image in chosen. All images get the same room, only photos do not have to match.
    """
    if pictures:
        rooms = {name: effect_room(chosen[name], True) if name in chosen else 1 for name in images}
        return {name: image if rooms[name] == 1 else scale(image, rooms[name]) for name, image in images.items()}
    room = min([effect_room(chosen[name]) for name in images if name in chosen], default=1)
    scaling = scale_icons if is_weather(images) else scale_all
    scaled = scaling({name: image for name, image in images.items() if name not in fixed}, enlarge, size * room)
    return {name: scaled.get(name, image) for name, image in images.items()}


def compose(images, enlarge, fixed=(), background=None, size=1, effects=None, pictures=False, single=None):
    """Scale the images, apply the effects and put them in front of the background, if there is one.

    The images in fixed have their final size already. With pictures it is a slide show, all are fixed then.
    The effects are for all images, except for those in single. They have their own ones there.
    """
    chosen, weather = {name: (single or {}).get(name, effects) or {} for name in images}, is_weather(images)
    result = arrange(images, enlarge, fixed, size, chosen, pictures)
    if not weather and "space" not in images and not pictures and shows_on_empty(effects):
        result["space"], chosen["space"] = Image.new("RGBA", (1, 1)), effects
    display = (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)
    for name, image in result.items():
        if chosen[name]:
            result[name] = crop_centered(with_effects(image, chosen[name], display, background, pictures))
        elif background:
            screen, image = background.convert("RGBA"), image.convert("RGBA")
            screen.alpha_composite(image, ((screen.width - image.width) // 2, (screen.height - image.height) // 2))
            result[name] = screen if weather else screen.convert("RGB")
    return result


def finish(images, colors, enlarge, *extra):
    """Scale the images and reduce their colors, the result is what the clock shows."""
    reducing = reduce_icon if is_weather(images) else reduce_colors
    return {name: reducing(image, colors)
            for name, image in compose(images, enlarge, *extra).items()}


def encode(images, least=2):
    return {name: (encode_icon if image.mode == "RGBA" else encode_bmp)(image, least)
            for name, image in images.items()}


def clock_size(packed):
    """The space a file needs on the clock in KB."""
    return -(-len(packed) // BLOCK) * BLOCK // 1024


def make_face(folder, images, name, colors, enlarge, *extra, least=2):
    """Build one face or icon pack and write it to the folder. Returns the path of the file.

    The extra values are the same as for compose(), least is the smallest number of bits per pixel.
    """
    images = finish(images, colors, enlarge, *extra)
    measured = [image for key, image in images.items() if key not in EXTRAS]
    print(f"  {'Icons' if is_weather(images) else 'Digits'} are up to {max(i.width for i in measured)} x "
          f"{max(i.height for i in measured)} pixels, {colors} colors per image")
    name = face_name(name)
    packed = pack_best(encode(images, least), name)
    target = os.path.join(folder, name + ".tar.gz")
    with open(target, "wb") as file:
        file.write(packed)
    print(f"Done: {target}\n  {len(packed)} bytes, uses {clock_size(packed)} KB on the clock")
    if is_weather(images):
        print("  Upload it as weather icons, not as a clock face")
    return target


def temporary_folder():
    folder = tempfile.mkdtemp(prefix="make_face_")
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return folder


def unpack(path):
    """Unpack the images of a finished face or icon pack. Returns their paths."""
    folder, images = temporary_folder(), []
    try:
        with tarfile.open(path, "r:gz") as tar:
            for member in tar:
                # Only the plain file name is used, so nothing can end up outside of the folder
                file_name = os.path.basename(member.name.replace("\\", "/")).lower()
                stem, ext = os.path.splitext(file_name)
                if (member.isfile() and stem in DIGITS + EXTRAS + WEATHER_NAMES and ext in EXTENSIONS
                        and member.size < 1 << 24):
                    images.append(os.path.join(folder, file_name))
                    with open(images[-1], "wb") as file:
                        shutil.copyfileobj(tar.extractfile(member), file)
    except (tarfile.TarError, EOFError, zlib.error, OSError) as error:
        reason = getattr(error, "strerror", None) or say("the file is damaged or cut off")
        raise FaceError(say("Cannot open {}: {}", os.path.basename(path), reason))
    return images


def stored_colors(images):
    """How many colors per image are needed to keep all of them, for faces that are finished already."""
    def visible(image):
        if image.mode != "RGBA":
            return image.convert("RGB")
        result = Image.new("RGB", image.size, BLACK)        # like reduce_icon()
        result.paste(image.convert("RGB"), mask=image.getchannel("A").point(lambda v: 255 if v else 0))
        return result

    most = max(len(few_colors(visible(image), 256) or range(256)) for image in images.values())
    return next(number for number, _ in COLOR_CHOICES if number >= most)


# ---- Checking finished files ----

BAD, POOR, TIP = "problem", "warning", "tip"
MAX_UNPACKED = 1 << 26      # nothing for the clock is even close to this size


def check_bmp(data):
    """Look at an image like the firmware does. Returns what is wrong and the bits per pixel."""
    if data[:2] == b"CK" and len(data) >= 6:        # the second format of the firmware
        width, height = struct.unpack_from("<HH", data, 2)
        fits = 0 < width <= WIDTH and 0 < height <= HEIGHT and len(data) >= 6 + width * height * 2
        return None if fits else say("damaged or larger than the display"), 16
    if data[:2] != b"BM" or len(data) < 54:
        return say("not a BMP image"), 0
    start, header, width, height, planes, bits, compression = struct.unpack_from("<IIiiHHI", data, 10)
    if header < 40 or planes != 1:
        return say("a kind of BMP that the clock cannot read"), 0
    if not 0 < width <= WIDTH or not 0 < abs(height) <= HEIGHT:
        return say("{} x {} pixels, the display only {} x {}", width, abs(height), WIDTH, HEIGHT), bits
    if bits not in (1, 2, 4, 8, 16, 24):
        return say("{} bits per pixel, the clock can read 1, 2, 4, 8, 16 and 24", bits), bits
    if compression not in ((0, 3) if bits == 16 else (0,)):
        return say("compressed, the clock cannot read that"), bits
    if bits <= 8 and struct.unpack_from("<I", data, 46)[0] > 1 << bits:
        return say("more colors than the format allows"), bits
    if start + (bits * width + 31) // 32 * 4 * abs(height) > len(data):
        return say("cut off"), bits
    return None, bits


def files_size(files):
    """The space the unpacked images need on the clock in KB."""
    return sum(-(-len(data) // BLOCK) * BLOCK for data in files.values()) // 1024


def pack_best(files, name):
    tar = make_tar(files)
    return min(filter(None, (gzip_builtin(tar, name + ".tar"), gzip_7zip(tar, name + ".tar"))), key=len)


def smaller_files(paths, weather, least=2):
    """The same images in the smallest format that looks the same on the clock."""
    images = {}
    for name, path in paths.items():
        image = crop_centered(load(path, weather))      # the clock shows every image in the middle
        if image.width > WIDTH or image.height > HEIGHT:
            image.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        images[name] = reduce_icon(image, 256) if weather else reduce_colors(image, 256)
    return encode(images, least)


def looks_equal(one, two):
    """True if nobody can see a difference between two images on the clock."""
    screens = []
    for image in (one, two):
        screen = Image.new("RGBA", (WIDTH, HEIGHT))
        screen.paste(image, ((WIDTH - image.width) // 2, (HEIGHT - image.height) // 2))
        screens.append([band.point(lambda v: v & 0xF8) for band in on_black(screen).split()])
    return all(ImageChops.difference(*bands).getextrema()[1] <= 8 for bands in zip(*screens))


def check_archive(path, slides=False, least=2):
    """Check a finished file by the rules of the firmware, and if it could be smaller.

    With slides it is a slide show, the file alone does not tell. Least is the smallest number of bits per pixel.

    Returns a dictionary: "notes" is a list with (BAD, POOR or TIP, text), "sizes" and "best" are the
    sizes in KB (as a file and unpacked) now and at best, "better" is the improved file or None.
    """
    notes, title = [], os.path.basename(path)
    result = {"path": path, "notes": notes, "sizes": None, "best": None, "better": None, "kind": "file"}

    def note(level, message):
        notes.append((level, message))

    name = re.sub(r"\.tar\.gz$", "", title)
    if name == title:
        note(BAD, say("The file name has to end with .tar.gz."))
        name = os.path.splitext(title)[0]
    if not re.fullmatch(r'[ !#-.0-\[\]-~]{1,%d}' % MAX_NAME, name):
        note(BAD, say("The clock takes names with up to {} plain characters only, without / \\ and \".", MAX_NAME))
    try:
        with open(path, "rb") as file:
            packed = file.read(MAX_UNPACKED)
        reader = zlib.decompressobj(31)
        tar_data = reader.decompress(packed, MAX_UNPACKED)
        if not reader.eof:
            raise EOFError(say("it is cut off or far too large"))
        with tarfile.open(fileobj=io.BytesIO(tar_data)) as tar:
            members = [(member.name, tar.extractfile(member).read() if member.isfile() else None) for member in tar]
    except (tarfile.TarError, EOFError, zlib.error, OSError) as error:
        note(BAD, say(
            "This is no working .tar.gz file: {}.",
            say("it is damaged or something else") if isinstance(error, zlib.error) else error))
        return result
    if reader.unused_data:
        note(BAD, say("There is something after the end of the file, the clock may refuse it."))

    files, unused, renamed, folders = {}, [], [], False
    for entry, data in members:
        plain = re.sub(r"^(\./)+", "", entry)
        stem, ext = os.path.splitext(os.path.basename(plain))
        if data is None:
            folders = folders or plain not in ("", ".")
        elif stem.lower() not in DIGITS + EXTRAS + WEATHER_NAMES or ext.lower() not in EXTENSIONS:
            unused.append(plain)
        elif "/" in plain:
            folders = True
            files[stem.lower()] = data
        else:
            files[stem.lower()] = data
            if plain != plain.lower() or ext.lower() != ".bmp":
                renamed.append(plain)
    if renamed:
        note(BAD, say("The names have to be in lower case and end with .bmp: {}.", ", ".join(renamed)))
    if folders:
        note(BAD, say("The images are in a folder. They have to be at the top of the file."))
    weather = is_weather(files) and not set(files).issuperset(DIGITS)
    names = WEATHER_NAMES if weather else DIGITS + EXTRAS
    unused += [other for other in files if other not in names]
    files = {key: files[key] for key in names if key in files}
    if not files:
        note(BAD, say("There are no images for a clock face or weather icons in it."))
        return result
    slides = slides and not weather
    result["kind"] = say("weather icons") if weather else say("slide show") if slides else say("clock face")
    if unused:
        listed = ", ".join(unused[:4]) + (" ..." if len(unused) > 4 else "")
        note(POOR, say("The clock does not use {}. That only takes space.", listed))

    missing = [key for key in (WEATHER_NAMES if weather else DIGITS) if key not in files]
    if missing:
        note(POOR if weather else BAD, say("Missing images: {}.", ", ".join(missing)))
    if not weather and not slides and any(key not in files for key in EXTRAS):
        note(TIP, say("There is no image for {}, the clock shows black there.",
                      ", ".join(key for key in EXTRAS if key not in files)))
    depths, folder, paths, problems, unclear = {}, temporary_folder(), {}, {}, []
    for key, data in files.items():
        problem, bits = check_bmp(data)
        if problem:
            problems.setdefault(problem, []).append(key)
        depths.setdefault(bits, []).append(key)
        paths[key] = os.path.join(folder, key + ".bmp")
        with open(paths[key], "wb") as file:
            file.write(data)
        if bits == 16 and data[:2] == b"BM" and not any(data[30:34]):
            unclear.append(key)
    for problem, keys in problems.items():
        note(BAD, f"{', '.join(keys)}: {problem}.")
    if unclear:
        note(POOR, say("{}: the clock may show wrong colors, the kind of 16-bit color is not given.",
                       ", ".join(unclear)))
    if 1 in depths:
        note(TIP, say("The images with 1 bit per pixel can get another color on the clock itself."))
    if 2 in depths:
        note(TIP, say("Images with 2 bits per pixel need a firmware from February 2024 or newer."))

    result["sizes"] = clock_size(packed), files_size(files)
    try:
        empty = [key for key, image_path in paths.items()
                 if key not in EXTRAS + ["unknown"] and not visible_box(load(image_path, True))]
        if empty:
            note(POOR, say("Completely black or empty: {}.", ", ".join(empty)))
        better = smaller_files(paths, weather, least)
        for key, data in better.items():
            if check_bmp(files[key])[0]:
                continue                    # the clock cannot show the original
            with open(os.path.join(folder, "better.bmp"), "wb") as file:
                file.write(data)
            # Small images stay as they are, this also keeps the ones with 1 bit
            if len(files[key]) <= len(data) or not looks_equal(load(paths[key], True), load(file.name, True)):
                better[key] = files[key]
        smaller = pack_best(better, face_name(name[:MAX_NAME]))
    except (FaceError, OSError, ValueError):
        return result                       # only the clock can read these images
    result["best"] = min(clock_size(smaller), clock_size(packed)), files_size(better)
    # A few KB less are not worth a new file
    smaller_file = result["best"][0] < 0.95 * result["sizes"][0]
    smaller_files_there = result["best"][1] < 0.9 * result["sizes"][1]
    if smaller_file:
        note(POOR, say(
            "The same images fit into a file with {} instead of {} KB.", result["best"][0], result["sizes"][0]))
    if smaller_files_there:
        note(POOR, say(
            "Unpacked on the clock the same images need only {} instead of {} KB.",
            result["best"][1], result["sizes"][1]))
    wrong = any(level == BAD for level, _ in notes) and (weather or not missing)
    larger = clock_size(smaller) > clock_size(packed)
    if wrong or (unused or smaller_file or smaller_files_there) and not larger:
        result["better"] = smaller
    return result


def verdict(result):
    """One sentence about a checked file."""
    levels = [level for level, _ in result["notes"]]
    if BAD in levels:
        return say("The clock cannot use this file as it is.")
    if POOR in levels:
        return say("The file works, but it could be better.")
    return say("The file is valid and optimal.")


def save_better(result):
    """Write the improved file next to the checked one. Returns its path."""
    name = face_name(re.sub(r"(\.tar\.gz|\.tgz)$", "", os.path.basename(result["path"]))[:MAX_NAME - 4] + "_opt")
    target = os.path.join(os.path.dirname(result["path"]), name + ".tar.gz")
    with open(target, "wb") as file:
        file.write(result["better"])
    return target


def run_check(paths):
    """Check files in the terminal. Returns 1 if the clock cannot use one of them."""
    failed = False
    for path in paths:
        if not os.path.isfile(path):
            raise FaceError(f"Not found: {path}")
        result = check_archive(path)
        failed = failed or any(level == BAD for level, _ in result["notes"])
        print(f"{path}\n  {verdict(result)}")
        if result["sizes"]:
            print("  {}, {} KB on the clock and {} KB more while in use".format(
                result["kind"].capitalize(), *result["sizes"]))
        for level, message in result["notes"]:
            print(f"  {level.capitalize()}: {message}")
    return int(failed)


# ---- Editing images: cut out, place and correct ----

# Everything the editor can change. The image itself is never touched, so every step can be undone
NO_EDIT = {
    "placed": False,        # False: size and position are automatic, like for an image without changes
    "zoom": 1.0,            # pixels on the display per pixel of the image
    "x": 0.0, "y": 0.0,     # middle of the image, measured from the middle of the display
    "angle": 0.0, "mirror": False,
    "remove": False, "tolerance": 12, "edge": 1, "inside": False,       # the background
    "brightness": 0, "contrast": 0, "saturation": 0, "black": 0, "invert": False,
    "fill": None,           # color behind the image, None is black or transparent
    "paint": None,          # an image: 0 is erased, 128 unchanged, 255 restored
}
ZOOMS = (0.01, 40)
SLIDER_RANGES = {"angle": (-180, 180), "tolerance": (0, 60), "edge": (0, 10), "brightness": (-100, 100),
                 "contrast": (-100, 100), "saturation": (-100, 100), "black": (0, 200)}
MAX_SOURCE = 2000           # larger images are reduced first, or the editor gets slow
PROJECT = ".tubesmith"
SIZES = (30, 100)           # size of all images in percent


def same_edit(one, two):
    """Compare two edits. The painted parts are compared by identity, they are never changed in place."""
    return all(one[key] is two[key] if key == "paint" else one[key] == two[key] for key in NO_EDIT)


def open_source(path):
    """Open an image for the editor, with transparency."""
    image = load(path, True)
    if max(image.size) > MAX_SOURCE:
        image.thumbnail((MAX_SOURCE, MAX_SOURCE), Image.Resampling.LANCZOS)
    return image


def border_colors(image):
    """The main colors at the border of the image, empty if the border is transparent."""
    width, height = image.size
    edge = max(1, min(width, height) // 100)
    data = b"".join(image.crop(box).tobytes() for box in (
        (0, 0, width, edge), (0, height - edge, width, height), (0, 0, edge, height), (width - edge, 0, width, height)))
    strip = Image.frombytes("RGBA", (len(data) // 4, 1), data)
    if sum(strip.getchannel("A").histogram()[128:]) < strip.width / 2:
        return []
    strip = strip.convert("RGB").quantize(8, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return [color for count, color in strip.convert("RGB").getcolors() if count >= strip.width / 10]


def similar_mask(image, colors, tolerance):
    """1 for every pixel that is transparent or close to one of the colors, 0 for the others."""
    result, rgb = image.getchannel("A").point(lambda v: 1 if v < 16 else 0), image.convert("RGB")
    for color in colors:
        parts = ImageChops.difference(rgb, Image.new("RGB", image.size, color)).split()
        distance = ImageChops.lighter(ImageChops.lighter(*parts[:2]), parts[2])
        result = ImageChops.lighter(result, distance.point(lambda v: 1 if v <= tolerance * 2.55 else 0))
    return result


def connected(mask, seeds):
    """The part of the mask that is connected to the seeds, as an image with 0 and 255.

    Works on whole rows of pixels, because looking at every single pixel is too slow in Python.
    """
    width, height = mask.size
    data, todo = bytearray(mask.tobytes()), list(seeds)

    def run_end(start, end):
        for value in (0, 2):
            found = data.find(value, start, end)
            end = end if found < 0 else found
        return end

    while todo:
        position = todo.pop()
        if data[position] != 1:
            continue
        row = position // width * width
        left = max(row, data.rfind(0, row, position) + 1, data.rfind(2, row, position) + 1)
        right = run_end(position, row + width)
        data[left:right] = b"\2" * (right - left)
        for step in (-width, width):
            start, end = left + step, right + step
            if 0 <= start < width * height:
                start = data.find(1, start, end)
                while start >= 0:
                    todo.append(start)
                    start = data.find(1, run_end(start, end), end)
    return Image.frombytes("L", mask.size, bytes(data)).point(lambda v: 255 if v == 2 else 0)


def grow(mask, edge):
    """Make the white parts of a mask a little larger, with a soft edge."""
    size = edge * max(mask.size) / 500
    if size:
        mask = mask.filter(ImageFilter.GaussianBlur(max(0.6, size)))
        mask = mask.point(lambda v: 255 if v > 24 else 0)
    return mask.filter(ImageFilter.GaussianBlur(0.9))


def background_mask(image, tolerance=12, edge=1, inside=False):
    """255 for the background, 0 for the object. The background is what looks like the border of the image.

    Only parts connected to the border count, unless inside is set (like the holes of an 8).
    """
    colors = border_colors(image)
    if not colors:          # transparent already
        return Image.new("L", image.size)
    # On a tube black is always the background. Everything else at the border then belongs to the picture
    colors = [color for color in colors if max(color) <= 24] or colors
    mask, (width, height) = similar_mask(image, colors, tolerance), image.size
    if inside:
        found = mask.point(lambda v: v * 255)
    else:
        last = (height - 1) * width
        found = connected(mask, [*range(width), *range(last, last + width), *range(0, last + 1, width),
                                 *range(width - 1, last + width, width)])
    return grow(found, edge)


def wand_mask(image, point, tolerance):
    """255 for everything around the point that has a similar color."""
    x, y = point
    color = image.getpixel((x, y))[:3]
    return grow(connected(similar_mask(image, [color], tolerance), [y * image.width + x]), 1)


def cut_out(image, edit, cache=None):
    """Remove the background and the erased parts. The cache keeps the background for the next call."""
    paint = edit["paint"]
    if not edit["remove"] and paint is None:
        return image
    original = alpha = image.getchannel("A")
    if edit["remove"]:
        cache = {} if cache is None else cache
        wanted = (id(image), edit["tolerance"], edit["edge"], edit["inside"])
        if cache.get("wanted") != wanted:
            mask = background_mask(image, *wanted[1:])
            cache.update(wanted=wanted, image=image, alpha=ImageChops.multiply(alpha, ImageChops.invert(mask)))
        alpha = cache["alpha"]
    if paint is not None:
        if paint.size != image.size:        # the file was replaced by another one
            paint = paint.resize(image.size)
        alpha = ImageChops.multiply(alpha, paint.point(lambda v: min(255, v * 2)))
        restored = paint.point(lambda v: max(0, v * 2 - 255))
        alpha = ImageChops.lighter(alpha, ImageChops.multiply(original, restored))
    result = image.copy()
    result.putalpha(alpha)
    return result


def adjust(image, edit):
    """Correct the colors of an RGBA image. Black stays black, or the tube would glow."""
    black, light = edit["black"], 1 + edit["brightness"] / 100
    contrast = 1 + edit["contrast"] / 100 * (2 if edit["contrast"] > 0 else 0.9)

    def level(value):
        value = 255 - value if edit["invert"] else value
        value = max(0, value - black) * 255 / (255 - black)
        value = (value - 128) * contrast + 128 if value else 0
        return max(0, min(255, round(value * light)))

    if not any(edit[key] for key in ("black", "brightness", "contrast", "saturation", "invert")):
        return image
    alpha = image.getchannel("A")
    image = image.convert("RGB").point([level(value) for value in range(256)] * 3)
    if edit["saturation"]:
        image = ImageEnhance.Color(image).enhance(
            1 + edit["saturation"] / 100 * (2 if edit["saturation"] > 0 else 1))
    image.putalpha(alpha)
    return image


def source_matrix(edit, size, scale=1):
    """How to get from a point on the display, measured from its middle, to a point in the image."""
    factor, angle = 1 / (edit["zoom"] * scale), math.radians(edit["angle"])
    cos, sin, side = math.cos(angle) * factor, math.sin(angle) * factor, -1 if edit["mirror"] else 1
    x, y = edit["x"] * scale, edit["y"] * scale
    return (side * cos, side * sin, size[0] / 2 - side * (cos * x + sin * y),
            -sin, cos, size[1] / 2 + sin * x - cos * y)


def source_point(edit, size, x, y):
    a, b, c, d, e, f = source_matrix(edit, size)
    return a * x + b * y + c, d * x + e * y + f


def is_pixel_art(image):
    return max(image.size) <= 64 and bool(image.getcolors(32))


def view(image, edit, size, scale=1, quick=False):
    """The image as it is placed on the display. The size is the visible area, scale makes everything larger."""
    zoom, straight = edit["zoom"] * scale, edit["angle"] % 90 == 0
    method = Image.Resampling.BILINEAR if quick else Image.Resampling.BICUBIC
    if straight and (zoom == 1 or zoom > 1 and is_pixel_art(image)):
        method = Image.Resampling.NEAREST
    elif not quick and scale == 1:          # draw it larger first, that gives smooth edges
        large = view(image, edit, (size[0] * 3, size[1] * 3), 3, True)
        return large.resize(size, Image.Resampling.LANCZOS)
    a, b, c, d, e, f = source_matrix(edit, image.size, scale)
    reduce = max(1, int(1 / zoom))
    if reduce > 1:
        image = image.reduce(reduce)
    middle = size[0] / 2, size[1] / 2
    c, f = c - a * middle[0] - b * middle[1], f - d * middle[0] - e * middle[1]
    # The tiny extra decides pixels that are exactly between two others always the same way
    return image.transform(size, Image.Transform.AFFINE,
                           [value / reduce for value in (a, b, c + 1e-6, d, e, f + 1e-6)], method)


def crop_centered(image):
    """Cut off empty borders on both sides alike, so the image stays where it was placed."""
    box = visible_box(image)
    if not box:
        return image.crop((image.width // 2, image.height // 2, image.width // 2 + 1, image.height // 2 + 1))
    x, y = min(box[0], image.width - box[2]), min(box[1], image.height - box[3])
    return image.crop((x, y, image.width - x, image.height - y))


def placed_image(image, edit, weather, clear=False):
    """The finished display for an image with its own size and position, after cut_out().

    With clear a digit stays transparent, because there is a background behind it.
    """
    result = adjust(view(image, edit, (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)), edit)
    if edit["fill"]:
        result = Image.alpha_composite(Image.new("RGBA", result.size, ImageColor.getrgb(edit["fill"]) + (255,)),
                                       result)
    return crop_centered(result if weather or clear else on_black(result))


def background_image(image, edit, weather):
    """The picture behind all images, it covers the whole display."""
    if not edit["placed"]:
        edit = dict(edit, **cover(image, edit, weather))
    return on_black(adjust(view(image, edit, (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)), edit))


def cover(image, edit, weather):
    """Size and position of a background that covers the whole display, whatever is in the picture."""
    left, top, right, bottom = turned_box((0, 0) + image.size, image.size, edit)
    width, height = (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)
    zoom = min(max(width / (right - left), height / (bottom - top), ZOOMS[0]), ZOOMS[1])
    return {"placed": True, "zoom": zoom, "x": 0.0, "y": 0.0}


def free_image(image, edit, weather, clear=False):
    """An edited image without a size and position of its own, after cut_out()."""
    if edit["mirror"]:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if edit["angle"]:
        image = image.rotate(-edit["angle"], Image.Resampling.BICUBIC, expand=True)
    image = adjust(image, edit)
    return image if weather or clear else on_black(image)


def turned_box(box, size, edit):
    """The area of a part of the image after turning it, measured from the middle of the image."""
    angle, side = math.radians(edit["angle"]), -1 if edit["mirror"] else 1
    corners = [((x - size[0] / 2) * side, y - size[1] / 2) for x in box[::2] for y in box[1::2]]
    across = [x * math.cos(angle) - y * math.sin(angle) for x, y in corners]
    down = [x * math.sin(angle) + y * math.cos(angle) for x, y in corners]
    return min(across), min(down), max(across), max(down)


def place(image, edit, weather, fill=False, clear=False):
    """Size and position that show the whole image, or with fill cover the whole display."""
    box = visible_box(image if weather or clear else on_black(image)) or (0, 0) + image.size
    box = turned_box(box, image.size, edit)
    width, height = (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)
    zoom = (max if fill else min)(width / (box[2] - box[0]), height / (box[3] - box[1]))
    zoom = min(max(zoom, ZOOMS[0]), ZOOMS[1])
    return {"placed": True, "zoom": zoom, "x": -(box[0] + box[2]) / 2 * zoom, "y": -(box[1] + box[3]) / 2 * zoom}


# ---- Effects ----

# An image with effects is a pair: the colors in front of black, and how much of what is behind it is hidden
OWN = "own"         # a color value: take the color of the image itself


def level_of(image):
    """The brightness of an image, from its strongest color."""
    red, green, blue = image.split()[:3]
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def lit_part(image):
    """The brightness of an image, stretched so that its main parts are at 255."""
    level = level_of(image)
    counts = level.histogram()
    half, limit = sum(counts[40:]) / 2, 255
    while limit > 40 and half > 0:
        half -= counts[limit]
        limit -= 1
    return level.point([min(255, round(value * 255 / (limit + 1))) for value in range(256)])


def times(image, mask):
    """Darken an image by a mask."""
    return ImageChops.multiply(image, Image.merge("RGB", (mask,) * 3) if image.mode == "RGB" else mask)


def over(front, behind):
    """Put one layer in front of another one."""
    rest = ImageChops.invert(front[1])
    return ImageChops.add(front[0], times(behind[0], rest)), ImageChops.add(front[1], times(behind[1], rest))


def painted(mask, color):
    """A layer in one color, or in the colors of an image."""
    image = color if isinstance(color, Image.Image) else Image.new("RGB", mask.size, color)
    return times(image, mask), mask


def blurred(image, size):
    return image.filter(ImageFilter.GaussianBlur(size)) if size > 0 else image


def moved(image, x, y):
    """Move an image, what comes in from the side is empty."""
    result = Image.new(image.mode, image.size)
    result.paste(image, (round(x), round(y)))
    return result


def resized_mask(mask, by):
    """Let a mask grow by some pixels, or shrink with a negative number. The edges stay smooth."""
    if not by:
        return mask
    # A blurred edge has the value 27 at 1.25 times the size of the blur. It becomes the new, sharp edge
    spread = abs(by) / 1.25
    middle, steep = 27 if by > 0 else 228, max(4.8, 5.5 * spread)
    grown = blurred(mask, spread).point(lambda v: max(0, min(255, round((v - middle) * steep + 128))))
    return ImageChops.lighter(grown, mask) if by > 0 else ImageChops.darker(grown, mask)


def main_color(layer):
    """The average color of the visible part."""
    total = max(1, sum(value * count for value, count in enumerate(level_of(layer[0]).histogram())))
    sums = [sum(value * count for value, count in enumerate(band.histogram())) for band in layer[0].split()]
    return tuple(min(255, round(255 * value / total)) for value in sums)


def effect_color(value, layer):
    return main_color(layer) if value == OWN else ImageColor.getrgb(value)


def mixed_color(one, two, part):
    return tuple(round(a + (b - a) * part) for a, b in zip(one, two))


def ramp(size, angle):
    """A soft run from 0 to 255 over the whole image. Angle 0 is from top to bottom, 90 from left to right."""
    angle = math.radians(angle)
    x, y = math.sin(angle), math.cos(angle)
    length = abs(size[0] * x) + abs(size[1] * y)
    return Image.linear_gradient("L").transform(size, Image.Transform.AFFINE, (
        0, 0, 128, 254 * x / length, 254 * y / length,
        127.5 - 254 * (x * size[0] + y * size[1]) / 2 / length), Image.Resampling.BILINEAR)


def color_run(gray, colors):
    """Replace the values 0 to 255 by a run through some colors."""
    table = []
    for value in range(256):
        place = value / 255 * (len(colors) - 1)
        first = min(int(place), len(colors) - 2)
        table.append(mixed_color(colors[first], colors[first + 1], place - first))
    return Image.merge("RGB", [gray.point([color[band] for color in table]) for band in range(3)])


def recolor(layer, colors):
    """Give a layer new colors and keep its light and dark parts."""
    return times(colors, lit_part(layer[0])), layer[1]


def clouds(size, detail, seed=1):
    """Soft random spots, always the same for the same number."""
    source = random.Random(seed)
    result = None
    for number, strength in ((detail, 1.0), (detail * 2, 0.4)):
        small = max(2, round(size[0] / number)), max(2, round(size[1] / number))
        image = Image.frombytes("L", small, bytes(source.randrange(256) for _ in range(small[0] * small[1])))
        image = image.resize(size, Image.Resampling.BICUBIC)
        result = image if result is None else Image.blend(result, image, strength)
    return ImageOps.autocontrast(result)


def effect_bold(layer, v):
    by = v["width"] / 10
    mask = resized_mask(layer[1], by)
    if by < 0:
        return times(layer[0], mask), mask
    side = 2 * math.ceil(by) + 1
    return over(layer, painted(mask, layer[0].filter(ImageFilter.MaxFilter(side))))


def effect_slant(layer, v):
    lean = math.tan(math.radians(v["angle"]))
    values = 1, lean, -lean * layer[1].height / 2, 0, 1, 0
    return tuple(part.transform(part.size, Image.Transform.AFFINE, values, Image.Resampling.BICUBIC) for part in layer)


def effect_wave(layer, v):
    (width, height), step = layer[1].size, 3
    mesh = []
    for top in range(0, height, step):
        left = [v["size"] / 4 * math.sin(2 * math.pi * y / (v["length"] * 1.5)) for y in (top, top + step)]
        mesh.append(((0, top, width, top + step), (left[0], top, left[1], top + step,
                                                   width + left[1], top + step, width + left[0], top)))
    return tuple(part.transform(part.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC) for part in layer)


def effect_soft(layer, v):
    return tuple(blurred(part, v["size"] / 10) for part in layer)


def effect_gradient(layer, v):
    colors = [ImageColor.getrgb(v[name]) for name in ("first", "second")]
    return recolor(layer, color_run(ramp(layer[1].size, v["angle"]), colors))


def effect_rainbow(layer, v):
    turns, start = v["length"] / 100, v["start"] * 2.55
    hue = ramp(layer[1].size, v["angle"]).point(lambda value: round(value * turns + start) % 256)
    full = Image.new("L", hue.size, 255)
    return recolor(layer, Image.merge("HSV", (hue, full, full)).convert("RGB"))


def effect_metal(layer, v):
    color = ImageColor.getrgb(v["color"])
    dark, light = mixed_color(BLACK, color, 0.35), mixed_color(color, (255, 255, 255), 0.75)
    half = mixed_color(BLACK, color, 0.7)
    return recolor(layer, color_run(ramp(layer[1].size, v["angle"]), [
        half, color, light, color, dark, half, light, color, half]))


def effect_fire(layer, v):
    size = layer[1].size
    flames = clouds((size[0], size[1] // 3), 14, 5).resize(size, Image.Resampling.BICUBIC)
    place = ImageChops.add(ramp(size, 0), flames.point(lambda value: round(value * v["flames"] / 160)), 1,
                           -round(v["flames"] * 0.8))
    return recolor(layer, color_run(place, [(110, 0, 0), (225, 25, 0), (255, 110, 0), (255, 200, 20), (255, 250, 170)]))


def effect_marble(layer, v):
    colors = [ImageColor.getrgb(v[name]) for name in ("first", "second")]
    return recolor(layer, color_run(clouds(layer[1].size, v["size"], 3), [*colors, colors[0]]))


def effect_stripes(layer, v):
    size, width = layer[1].size, v["width"]
    angle = math.radians(v["angle"])
    big = Image.new("L", (size[0] * 3, size[1] * 3))
    draw, reach = ImageDraw.Draw(big), sum(big.size)
    x, y = math.cos(angle), math.sin(angle)
    for number in range(-reach // (6 * width) - 1, reach // (6 * width) + 2):
        middle = big.width / 2 + x * number * width * 6, big.height / 2 + y * number * width * 6
        draw.line((middle[0] - y * reach, middle[1] + x * reach, middle[0] + y * reach, middle[1] - x * reach),
                  255, width * 3)
    stripes = big.resize(size, Image.Resampling.BOX)
    color = painted(lit_part(layer[0]), ImageColor.getrgb(v["color"]))[0]
    return Image.composite(color, layer[0], stripes), layer[1]


def effect_gloss(layer, v):
    inside = resized_mask(layer[1], -2)
    light = ramp(layer[1].size, 0).point(lambda value: max(0, round((130 - value) * 1.5 * v["strength"] / 100))
                                         if value < 118 else 0)
    return ImageChops.screen(layer[0], painted(times(inside, light), (255, 255, 255))[0]), layer[1]


def effect_bevel(layer, v):
    height, by = blurred(layer[1], v["size"] / 2), max(1, v["size"] / 3)
    light, dark = (ImageChops.subtract(moved(height, a, a), moved(height, -a, -a)) for a in (-by, by))
    strength = v["strength"] / 60
    light, dark = (times(part.point(lambda value: min(255, round(value * strength))), layer[1])
                   for part in (light, dark))
    return ImageChops.screen(times(layer[0], ImageChops.invert(dark)), Image.merge("RGB", (light,) * 3)), layer[1]


def effect_inner(layer, v):
    edge = ImageChops.invert(blurred(resized_mask(layer[1], -v["size"] / 2), v["size"] / 2))
    return over(painted(times(edge, layer[1]), ImageColor.getrgb(v["color"])), layer)


def effect_worn(layer, v):
    limit = v["strength"] * 1.5
    holes = clouds(layer[1].size, v["size"], 8).point(lambda value: max(0, min(255, round((value - limit) * 6))))
    return times(layer[0], holes), times(layer[1], holes)


def effect_sparkles(layer, v):
    source, (width, height) = random.Random(v["count"]), layer[1].size
    big = Image.new("L", (width * 3, height * 3))
    draw, places = ImageDraw.Draw(big), layer[1].point(lambda value: 255 if value > 200 else 0)
    done = 0
    for _ in range(4000):
        x, y = source.randrange(width), source.randrange(height)
        if places.getpixel((x, y)):
            x, y, long = x * 3, y * 3, source.uniform(0.5, 1) * v["size"] * 3
            thin = long / 7
            draw.polygon([(x, y - long), (x + thin, y - thin), (x + long, y), (x + thin, y + thin), (x, y + long),
                          (x - thin, y + thin), (x - long, y), (x - thin, y - thin)], 255)
            done += 1
            if done >= v["count"]:
                break
    return over(painted(big.resize((width, height), Image.Resampling.BOX), ImageColor.getrgb(v["color"])), layer)


def effect_fade(layer, v):
    keep = 1 - v["strength"] / 100
    mask = ramp(layer[1].size, v["angle"]).point(lambda value: round(255 - value * (1 - keep)))
    return times(layer[0], mask), times(layer[1], mask)


def effect_hollow(layer, v):
    ring = ImageChops.subtract(layer[1], resized_mask(layer[1], -v["width"] / 2))
    mask = ImageChops.lighter(ring, layer[1].point(lambda value: round(value * v["fill"] / 100)))
    return times(layer[0], mask), mask


def effect_outline(layer, v):
    gap = v["gap"] / 2
    mask = resized_mask(layer[1], gap + v["width"] / 2)
    if gap:
        mask = ImageChops.subtract(mask, resized_mask(layer[1], gap))
    return over(layer, painted(mask, effect_color(v["color"], layer)))


def effect_block(layer, v):
    color = mixed_color(BLACK, effect_color(v["color"], layer), 0.5 if v["color"] == OWN else 1)
    angle, mask = math.radians(v["angle"]), layer[1]
    for step in range(1, v["depth"] + 1):
        mask = ImageChops.lighter(mask, moved(layer[1], step * math.cos(angle), step * math.sin(angle)))
    return over(layer, painted(mask, color))


def in_cells(layer, side):
    """The layer with one pixel per cell, each is on or off, and the area of the display in the larger grid."""
    width, height = layer[1].size
    grid = -(-width // side) * side, -(-height // side) * side
    left, top = (grid[0] - width) // 2, (grid[1] - height) // 2
    parts = []
    for part in layer:
        wide = Image.new(part.mode, grid)
        wide.paste(part, (left, top))
        parts.append(wide.reduce(side))
    # A cell at the edge is as bright as the others
    bright = Image.merge("RGB", [Image.frombytes("L", parts[1].size, bytes(
        min(255, value * 255 // max(1, alpha)) for value, alpha in zip(band.tobytes(), parts[1].tobytes())))
        for band in parts[0].split()])
    lit = parts[1].point(lambda value: 255 if value > 100 else 0)
    return (times(bright, lit), lit), (left, top, left + width, top + height)


def from_cells(layer, side, area):
    return tuple(part.resize((part.width * side, part.height * side), Image.Resampling.NEAREST).crop(area)
                 for part in layer)


def effect_pixels(layer, v):
    cells, area = in_cells(layer, v["size"])
    return from_cells(cells, v["size"], area)


def effect_dots(layer, v):
    side = v["size"]
    (colors, lit), area = in_cells(layer, side)
    dot = Image.new("L", (side * 8, side * 8))
    ImageDraw.Draw(dot).ellipse((side * 0.5, side * 0.5, side * 7.5, side * 7.5), 255)
    dot, dots = dot.resize((side, side), Image.Resampling.BOX), Image.new("L", (lit.width * side, lit.height * side))
    for x in range(lit.width):
        for y in range(lit.height):
            dots.paste(dot, (x * side, y * side))
    if v["unlit"]:
        colors = ImageChops.lighter(colors, Image.new("RGB", lit.size, (round(v["unlit"] * 1.2),) * 3))
        lit = Image.new("L", lit.size, 255)
    return tuple(times(part, dots.crop(area)) for part in from_cells((colors, lit), side, area))


def effect_lines(layer, v):
    width, height = layer[1].size
    dark = 255 - round(v["strength"] * 2.55)
    rows = bytes(dark if y % v["size"] >= v["size"] / 2 else 255 for y in range(height))
    return times(layer[0], Image.frombytes("L", (1, height), rows).resize((width, height))), layer[1]


def effect_shades(layer, v):
    steps = v["count"] - 1
    return layer[0].point([round(round(value / 255 * steps) / steps * 255) for value in range(256)] * 3), layer[1]


def effect_glitch(layer, v):
    source, by, (width, height) = random.Random(7), v["strength"] / 8, layer[1].size
    parts, top = [part.copy() for part in layer], 0
    while top < height:
        bottom = min(height, top + source.randrange(6, 34))
        if source.random() < 0.45:
            shift = round(source.uniform(-1, 1) * by)
            for part in parts:
                row = part.crop((0, top, width, bottom))
                part.paste(0, (0, top, width, bottom))
                part.paste(row, (shift, top))
        top = bottom
    red, green, blue = parts[0].split()
    side = max(1, by / 3)
    alpha = ImageChops.lighter(ImageChops.lighter(moved(parts[1], -side, 0), moved(parts[1], side, 0)), parts[1])
    return Image.merge("RGB", (moved(red, -side, 0), green, moved(blue, side, 0))), alpha


def effect_echo(layer, v):
    result, angle = layer, math.radians(v["angle"])
    for number in range(1, v["count"] + 1):
        x, y = (number * v["distance"] * part(angle) for part in (math.cos, math.sin))
        darker = [round(value * 0.55 ** number) for value in range(256)]
        result = over(result, tuple(moved(part, x, y).point(darker * len(part.getbands())) for part in layer))
    return result


def effect_shadow(layer, v):
    angle = math.radians(v["angle"])
    mask = moved(layer[1], v["distance"] * math.cos(angle), v["distance"] * math.sin(angle))
    return over(layer, painted(blurred(mask, v["soft"] / 2), effect_color(v["color"], layer)))


@functools.lru_cache(maxsize=8)
def soft_border(size):
    """255 in the middle and darker towards the edges, so that light does not end suddenly at the display."""
    mask = Image.new("L", size)
    mask.paste(255, (5, 5, size[0] - 5, size[1] - 5))
    return mask.filter(ImageFilter.GaussianBlur(4))


def effect_glow(layer, v):
    strength, size = v["strength"] / 40, v["size"]
    near, far = blurred(layer[1], size / 4), blurred(layer[1], size)
    border = soft_border(layer[1].size)
    mask = times(ImageChops.add(near, far).point(lambda value: min(255, round(value * strength * 0.6))), border)
    if v["color"] == OWN:
        light = ImageChops.add(blurred(layer[0], size / 4), blurred(layer[0], size))
        light = light.point(lambda value: min(255, round(value * strength * 0.6)))
        return over(layer, (times(light, border), mask))
    return over(layer, painted(mask, ImageColor.getrgb(v["color"])))


def effect_mesh(layer, v):
    """The honeycomb grid in front of the digits of a Nixie tube."""
    size, side = layer[1].size, v["size"] * 3
    big = Image.new("L", (size[0] * 3, size[1] * 3), 255)
    draw, high = ImageDraw.Draw(big), side * math.sqrt(3) / 2
    dark = 255 - round(v["strength"] * 2.55)
    for column in range(-1, round(big.width / (side * 1.5)) + 2):
        for row in range(-1, round(big.height / (2 * high)) + 2):
            x, y = column * side * 1.5, (row * 2 + column % 2) * high
            draw.line([(x + side * math.cos(math.radians(a)), y + side * math.sin(math.radians(a)))
                       for a in (180, 240, 300, 360)], dark, 3)
    return times(layer[0], big.resize(size, Image.Resampling.BOX)), layer[1]


def effect_frame(layer, v):
    size, width = layer[1].size, v["width"] * 4
    big = Image.new("L", (size[0] * 4, size[1] * 4))
    ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), v["corner"] * 4, 255)
    inner = Image.new("L", big.size)
    ImageDraw.Draw(inner).rounded_rectangle((width, width, big.width - 1 - width, big.height - 1 - width),
                                            max(0, v["corner"] * 4 - width), 255)
    outer, inner = (part.resize(size, Image.Resampling.BOX) for part in (big, inner))
    mask = ImageChops.subtract(outer, inner)
    inside = times(layer[0], outer), times(layer[1], outer)
    return over(painted(mask, effect_color(v["color"], layer)), inside)


# All effects in the order they are applied: name, group, title, function, sliders with (title, lowest, highest,
# start) and colors with (title, start, if the color of the image can be used)
@functools.lru_cache(maxsize=8)
def behind_source(path, _):
    """The picture for a background. It is kept in memory, so the sliders are fast."""
    image = open_source(path)
    image.thumbnail((WIDTH * 5, HEIGHT * 5), Image.Resampling.LANCZOS)
    return image


def behind_image(v, size):
    """A color, or a picture in front of it that covers the whole display."""
    screen = Image.new("RGB", size, v["color"])
    with contextlib.suppress(FaceError, OSError):       # a picture that is gone leaves the color
        if v["picture"]:
            image = behind_source(v["picture"], os.stat(v["picture"]).st_mtime_ns)
            zoom = max(size[0] / image.width, size[1] / image.height) * v["zoom"] / 100
            edit = dict(NO_EDIT, zoom=min(max(zoom, ZOOMS[0]), ZOOMS[1]), brightness=v["light"],
                        x=v["across"] / 100 * size[0], y=v["down"] / 100 * size[1])
            image = adjust(view(image, edit, size), edit)
            screen = Image.alpha_composite(screen.convert("RGBA"), image).convert("RGB")
            if v["soft"]:
                screen = screen.filter(ImageFilter.GaussianBlur(v["soft"] / 2))
    return screen


def effect_background(layer, v):
    behind = times(behind_image(v, layer[1].size), ImageChops.invert(layer[1]))
    return ImageChops.add(layer[0], behind), Image.new("L", layer[1].size, 255)


Effect = collections.namedtuple("Effect", "name group title apply sliders colors")
EFFECTS = {effect.name: effect for effect in (
    Effect("bold", "Shape", "Bold / thin", effect_bold, {"width": ("Width", -40, 60, 20)}, {}),
    Effect("slant", "Shape", "Slant", effect_slant, {"angle": ("Angle", -30, 30, 12)}, {}),
    Effect("wave", "Shape", "Wave", effect_wave, {"size": ("Strength", 1, 60, 20), "length": ("Length", 10, 100, 40)},
           {}),
    Effect("soft", "Shape", "Soft focus", effect_soft, {"size": ("Strength", 1, 60, 15)}, {}),
    Effect("gradient", "Color", "Gradient", effect_gradient, {"angle": ("Angle", -180, 180, 0)},
           {"first": ("From", "#ffe14d", False), "second": ("To", "#ff2e93", False)}),
    Effect("rainbow", "Color", "Rainbow", effect_rainbow,
           {"angle": ("Angle", -180, 180, 0), "length": ("Colors", 10, 300, 85), "start": ("Start", 0, 100, 0)}, {}),
    Effect("metal", "Color", "Metal", effect_metal, {"angle": ("Angle", -180, 180, 0)},
           {"color": ("Color", "#ffc83c", False)}),
    Effect("fire", "Color", "Fire", effect_fire, {"flames": ("Flames", 0, 100, 60)}, {}),
    Effect("marble", "Color", "Marble", effect_marble, {"size": ("Size", 8, 60, 26)},
           {"first": ("First", "#eef4ff", False), "second": ("Second", "#5b7fd6", False)}),
    Effect("stripes", "Color", "Stripes", effect_stripes,
           {"width": ("Width", 2, 40, 10), "angle": ("Angle", -90, 90, 45)}, {"color": ("Color", "#ffffff", False)}),
    Effect("gloss", "Light", "Gloss", effect_gloss, {"strength": ("Strength", 10, 100, 60)}, {}),
    Effect("bevel", "Light", "Raised", effect_bevel,
           {"size": ("Size", 1, 16, 6), "strength": ("Strength", 10, 100, 60)}, {}),
    Effect("inner", "Light", "Bright edge", effect_inner, {"size": ("Size", 1, 20, 6)},
           {"color": ("Color", "#ffffff", False)}),
    Effect("worn", "Surface", "Worn", effect_worn,
           {"strength": ("Strength", 5, 100, 45), "size": ("Size", 3, 40, 7)}, {}),
    Effect("sparkles", "Light", "Sparkles", effect_sparkles,
           {"count": ("Number", 1, 40, 8), "size": ("Size", 3, 40, 14)}, {"color": ("Color", "#ffffff", False)}),
    Effect("fade", "Color", "Fade out", effect_fade,
           {"strength": ("Strength", 10, 100, 80), "angle": ("Angle", -180, 180, 0)}, {}),
    Effect("hollow", "Edge", "Hollow", effect_hollow,
           {"width": ("Line width", 2, 24, 8), "fill": ("Filling", 0, 80, 0)}, {}),
    Effect("outline", "Edge", "Outline", effect_outline,
           {"width": ("Line width", 1, 24, 6), "gap": ("Distance", 0, 24, 0)}, {"color": ("Color", "#ffffff", True)}),
    Effect("block", "Edge", "3D block", effect_block,
           {"depth": ("Depth", 1, 30, 10), "angle": ("Angle", -180, 180, 45)}, {"color": ("Color", OWN, True)}),
    Effect("pixels", "Surface", "Pixels", effect_pixels, {"size": ("Size", 2, 24, 8)}, {}),
    Effect("dots", "Surface", "LED dots", effect_dots,
           {"size": ("Size", 4, 24, 9), "unlit": ("Unlit dots", 0, 60, 18)}, {}),
    Effect("lines", "Surface", "Screen lines", effect_lines,
           {"size": ("Distance", 2, 12, 4), "strength": ("Strength", 10, 100, 60)}, {}),
    Effect("shades", "Color", "Few shades", effect_shades, {"count": ("Shades", 2, 12, 4)}, {}),
    Effect("glitch", "Shape", "Glitch", effect_glitch, {"strength": ("Strength", 5, 100, 50)}, {}),
    Effect("echo", "Edge", "Echo", effect_echo,
           {"count": ("Copies", 1, 6, 3), "distance": ("Distance", 2, 30, 9), "angle": ("Angle", -180, 180, 45)}, {}),
    Effect("shadow", "Edge", "Shadow", effect_shadow,
           {"distance": ("Distance", 0, 30, 8), "soft": ("Softness", 0, 20, 4), "angle": ("Angle", -180, 180, 45)},
           {"color": ("Color", "#3d4d8a", True)}),
    Effect("glow", "Light", "Glow", effect_glow,
           {"size": ("Size", 2, 40, 12), "strength": ("Strength", 10, 100, 60)}, {"color": ("Color", OWN, True)}),
    Effect("mesh", "Surface", "Nixie grid", effect_mesh,
           {"size": ("Size", 4, 24, 9), "strength": ("Strength", 10, 100, 55)}, {}),
    Effect("frame", "Edge", "Frame", effect_frame,
           {"width": ("Line width", 1, 12, 3), "corner": ("Corners", 0, 50, 16)}, {"color": ("Color", OWN, True)}),
    # The last one, because it is behind all others. It can have a picture as well, see effect_values()
    Effect("background", "Behind", "Background", effect_background,
           {"zoom": ("Zoom", 20, 400, 100), "across": ("Left / right", -100, 100, 0),
            "down": ("Up / down", -100, 100, 0), "light": ("Brightness", -100, 100, 0),
            "soft": ("Softness", 0, 40, 0)}, {"color": ("Color", "#1a2a6c", False)}),
)}
EFFECT_GROUPS = ("Shape", "Color", "Light", "Edge", "Surface", "Behind")
# Ready-made mixes. What is not given has its start value
LOOKS = {
    "Neon": {"hollow": {"width": 9}, "inner": {"size": 3}, "glow": {"size": 14, "strength": 85}},
    "Nixie": {"bold": {"width": -12}, "gradient": {"first": "#ffb347", "second": "#ff6a00"},
              "glow": {"size": 12, "strength": 80, "color": "#ff4d00"}, "mesh": {}},
    "Gold": {"metal": {}, "bevel": {"size": 5}, "outline": {"width": 3, "color": "#7a4a00"}},
    "Chrome": {"metal": {"color": "#b9c6d8"}, "bevel": {"size": 5}, "outline": {"width": 2, "color": "#5a6b85"}},
    "Fire": {"fire": {}, "glow": {"size": 16, "strength": 60, "color": "#ff3c00"}},
    "Ice": {"marble": {"first": "#e8fbff", "second": "#3aa0ff"}, "gloss": {}, "inner": {"size": 5},
            "glow": {"size": 10, "strength": 45, "color": "#2f8cff"}},
    "LED": {"dots": {}},
    "Old screen": {"glow": {"size": 6, "strength": 50}, "lines": {}, "soft": {"size": 6}},
    "Comic": {"gradient": {"first": "#fff04d", "second": "#ff7a00"}, "outline": {"width": 6, "color": "#ffffff"},
              "block": {"depth": 9, "color": "#d1003f"}},
    "Glitch": {"glitch": {}, "lines": {"size": 3, "strength": 35}},
    "Rainbow": {"rainbow": {}, "gloss": {"strength": 40}},
    "Candy": {"stripes": {}, "gloss": {}, "bevel": {}},
    "Retro game": {"pixels": {}, "block": {"depth": 8, "angle": 90}},
    "Stone": {"marble": {"first": "#b8b4ac", "second": "#5f5a52", "size": 12}, "bevel": {}, "worn": {"strength": 30}},
    "Hologram": {"gradient": {"first": "#7df9ff", "second": "#b14dff"}, "lines": {"size": 3, "strength": 45},
                 "echo": {"count": 2, "distance": 5, "angle": 0}, "glow": {"size": 10, "strength": 50}},
    "Glitter": {"sparkles": {"count": 14}, "glow": {"size": 10, "strength": 40}},
}


def effect_values(name, given=()):
    """All values of an effect, checked. What is missing or wrong gets its start value."""
    effect, given = EFFECTS[name], dict(given)
    values = {}
    for key, (_, low, high, start) in effect.sliders.items():
        value = given.get(key, start)
        right = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        values[key] = min(max(round(value), low), high) if right else start
    for key, (_, start, own) in effect.colors.items():
        value = given.get(key, start)
        right = isinstance(value, str) and (re.fullmatch("#[0-9a-f]{6}", value) or own and value == OWN)
        values[key] = value if right else start
    if name == "background":        # the path of a picture, or nothing for only a color
        values["picture"] = given["picture"] if isinstance(given.get("picture"), str) else ""
    return values


def clean_effects(given):
    """Check the effects from a file or from LOOKS."""
    if not isinstance(given, dict):
        return {}
    return {name: effect_values(name, given[name] if isinstance(given[name], dict) else {})
            for name in EFFECTS if name in given}


def clean_own(given, names):
    """Check the effects of single images from a file."""
    if not isinstance(given, dict):
        return {}
    return {name: {"effects": clean_effects(given[name].get("effects")), "all": given[name].get("all") is not False}
            for name in names if isinstance(given.get(name), dict)}


def effects_for(own, effects):
    """The effects of an image with own ones. They are added to those of all images, or replace them."""
    return {**effects, **own["effects"]} if own["all"] else own["effects"]


def effect_list(text):
    """Read the value of --effect: ready-made looks and single effects."""
    looks = {name.lower().replace(" ", ""): look for name, look in LOOKS.items()}
    chosen = {}
    for word in text.lower().split(","):
        word = re.sub("[ _-]", "", word)
        if word not in looks and word not in EFFECTS:
            raise ValueError(f"unknown effect '{word}', use {', '.join(looks)}, or one of {', '.join(EFFECTS)}")
        chosen.update(looks.get(word) or {word: {}})
    return clean_effects(chosen)


def random_effects():
    """A surprise that usually looks good: one color, one light, one edge and sometimes more."""
    chosen = {}
    groups = {group: [name for name in EFFECTS if EFFECTS[name].group == group] for group in EFFECT_GROUPS}
    for group, chance in (("Color", 0.85), ("Light", 0.7), ("Edge", 0.6), ("Surface", 0.35), ("Shape", 0.25)):
        if random.random() < chance:
            effect = EFFECTS[random.choice(groups[group])]
            values = {}
            for key, (_, low, high, start) in effect.sliders.items():
                values[key] = random.randint(low, high) if key in ("angle", "start") else round(
                    start + random.uniform(-0.4, 0.4) * min(start - low, high - start))
            for key in effect.colors:
                values[key] = "#%02x%02x%02x" % ImageColor.getrgb(
                    f"hsv({random.randrange(360)},{random.randint(50, 100)}%,{random.randint(80, 100)}%)")
            chosen[effect.name] = values
    return clean_effects(chosen or LOOKS[random.choice(list(LOOKS))])


def effect_room(effects, pictures=False):
    """The part of the size that is left for the images, so that a glow or a shadow fits on the display."""
    margin = 0
    for name, v in (effects or {}).items():
        if pictures and name not in ("outline", "glow", "shadow", "block"):
            continue        # a photo reaches to the edges
        margin = max(margin, {
            "outline": lambda: (v["width"] + v["gap"]) / 2 + 1, "glow": lambda: 3 + v["size"] * 0.9,
            "shadow": lambda: v["distance"] * 0.8 + v["soft"] / 2, "block": lambda: v["depth"] * 0.8,
            "echo": lambda: v["distance"] * v["count"] * 0.6, "frame": lambda: v["width"] + 5,
            "bold": lambda: max(0, v["width"] / 10), "wave": lambda: v["size"] / 4 + 1,
            "slant": lambda: math.tan(math.radians(abs(v["angle"]))) * 70,
            "glitch": lambda: v["strength"] / 14}.get(name, lambda: 0)())
    return max(0.55, 1 - 2 * margin / WIDTH)


def shows_on_empty(effects):
    """True if an effect can be seen on a tube without a digit as well."""
    return bool({"frame", "background"} & set(effects or {})) or bool((effects or {}).get("dots", {}).get("unlit"))


def solid_layer(image, size, picture=False):
    """Put an image in the middle of the display. Without transparency black counts as empty."""
    screen = Image.new("RGBA", size)
    screen.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
    colors = on_black(screen)
    clear = image.mode == "RGBA" and image.getchannel("A").getextrema()[0] < 255
    return colors, screen.getchannel("A") if clear or picture else lit_part(colors)


def with_effects(image, effects, size, background=None, picture=False):
    """Apply all effects to an image that has its final size. The result covers the whole display.

    It is transparent only if the image is, or for a weather icon.
    """
    layer = solid_layer(image, size, picture)
    for name in EFFECTS:
        if name in effects:
            layer = EFFECTS[name].apply(layer, effects[name])
    if background:
        return ImageChops.add(layer[0], times(on_black(background), ImageChops.invert(layer[1])))
    if size != (WEATHER_BOX, WEATHER_BOX):
        return layer[0]
    # The colors are in front of black. Without black, soft edges can be put in front of anything
    alpha = layer[1].point([(v + 8) // 17 * 17 for v in range(256)])
    result = layer[0].copy()
    for value in range(17, 255, 17):
        part = alpha.point(lambda v, value=value: 255 if v == value else 0)
        if part.getbbox():
            result.paste(layer[0].point([min(255, v * 255 // value) for v in range(256)] * 3), mask=part)
    result.putalpha(alpha)
    return result


# ---- Finding out which image is which ----

NUMBER_WORDS = {word: str(number % 10) for words in (
    "zero one two three four five six seven eight nine",
    "null eins zwei drei vier fünf sechs sieben acht neun") for number, word in enumerate(words.split())}
NUMBER_WORDS.update({"fuenf": "5", "doppelpunkt": "colon", "blank": "space", "empty": "space", "leer": "space"})


def natural_order(path):
    """Sort 2 before 10."""
    return [(0, int(part), "") if part.isdecimal() else (1, 0, part)
            for part in re.split(r"(\d+)", os.path.basename(path).lower()) if part]


def guess_names(paths, names):
    """Find out from the file names which image is which, like digit-3.png or face_am.jpg.

    Returns a dictionary with the paths and a list with the images that are still unknown.
    """
    paths, words = sorted(paths, key=natural_order), {}
    for path in paths:
        stem = os.path.splitext(os.path.basename(path).lower())[0]
        parts = re.findall(r"\d+[dn](?![^\W\d_])|\d+|[^\W\d_]+", stem)
        parts = [NUMBER_WORDS.get(part, part) for part in parts]
        words[path] = collections.Counter(
            part if part in names else part.lstrip("0") or "0" for part in parts)
    # Words in all names do not help. They are counted, so the second 2 in face2_2.png stays
    common = functools.reduce(operator.and_, words.values()) if len(paths) > 1 else collections.Counter()
    found, unknown = {}, []
    for path in paths:
        stem = os.path.splitext(os.path.basename(path).lower())[0]
        fitting = [stem] if stem in names else [name for name in names if name in words[path] - common]
        if len(fitting) == 1 and fitting[0] not in found:
            found[fitting[0]] = path
        else:
            unknown.append(path)
    return found, unknown


def spans(filled, gap, smallest):
    """The start and end of every filled part of a list. Parts with only a small gap between them are one."""
    result = []
    for position, value in enumerate(filled):
        if value and result and position - result[-1][1] <= gap:
            result[-1][1] = position + 1
        elif value:
            result.append([position, position + 1])
    return [(start, end) for start, end in result if end - start >= smallest]


def find_pieces(image):
    """Find the single pictures in one large image, row by row. Returns their boxes."""
    mask = similar_mask(image, border_colors(image), 12).point(lambda v: 0 if v else 255)
    mask = mask.filter(ImageFilter.MedianFilter(3)) if min(image.size) > 100 else mask      # ignore dust
    width, height = image.size
    data, boxes = mask.tobytes(), []
    rows = spans([255 in data[y * width:(y + 1) * width] for y in range(height)], height // 100, height / 40)
    for top, bottom in rows:
        turned = mask.crop((0, top, width, bottom)).transpose(Image.Transpose.TRANSPOSE)
        data, side = turned.tobytes(), turned.width
        columns = spans([255 in data[x * side:(x + 1) * side] for x in range(width)], side // 50, side / 40)
        boxes += [(left, top, right, bottom) for left, right in columns]
    return boxes


def grid_pieces(size, columns, rows):
    """Cut an image into equal parts. Returns their boxes."""
    return [(size[0] * x // columns, size[1] * y // rows, size[0] * (x + 1) // columns, size[1] * (y + 1) // rows)
            for y in range(rows) for x in range(columns)]


def cut_pieces(image, boxes):
    """Cut the boxes out of the image. All results have the same size, so the digits keep their relative size."""
    colors = border_colors(image)
    empty = colors[0] + (255,) if colors else (0, 0, 0, 0)
    size = max(box[2] - box[0] for box in boxes) + 8, max(box[3] - box[1] for box in boxes) + 8
    result = []
    for box in boxes:
        result.append(Image.new("RGBA", size, empty))
        result[-1].paste(image.crop(box), ((size[0] - box[2] + box[0]) // 2, (size[1] - box[3] + box[1]) // 2))
    return result


# ---- Pictures and animations of the finished face, for example for a README on GitHub ----

GITHUB_LIMIT = 10           # largest image in MB that GitHub shows


def on_screen(image, size):
    """An image in the middle of a black screen."""
    screen = Image.new("RGB", size, BLACK)
    if image:
        screen.paste(image.convert("RGB"), ((size[0] - image.width) // 2, (size[1] - image.height) // 2),
                     image.getchannel("A") if image.mode == "RGBA" else None)
    return screen


def single_pictures(sets, keys):
    """One picture per image, all in the same size. There can be several sets, for example one per color."""
    found = [images[key] for images in sets for key in keys if key in images]
    if not found:
        return []
    size = max(image.width for image in found), max(image.height for image in found)
    if is_weather(sets[0]):
        size = WEATHER_BOX, WEATHER_BOX
    return [on_screen(image, size) for image in found]


def tubes_picture(images):
    """Six tubes next to each other. Every two of them belong together, like on the clock."""
    gap, edge, group = 14, 5, 12
    width = 6 * (WIDTH + 2 * edge) + 7 * gap + 2 * group
    picture = Image.new("RGB", (width, HEIGHT + 2 * edge + 2 * gap), "#12141a")
    draw = ImageDraw.Draw(picture)
    for number, image in enumerate(images):
        x = gap + number * (WIDTH + 2 * edge + gap) + number // 2 * group
        draw.rounded_rectangle((x, gap, x + WIDTH + 2 * edge - 1, gap + HEIGHT + 2 * edge - 1), 8, BLACK, "#3a4052", 2)
        picture.paste(on_screen(image, (WIDTH, HEIGHT)), (x + edge, gap + edge))
    return picture


def tube_pictures(images, keys, weather):
    """The six tubes: ten seconds of the time, or the chosen weather icons or slides one after the other."""
    if weather is False:
        return [tubes_picture([images.get(key) for key in f"12345{second}"]) for second in range(10)]
    if not keys:
        return []
    return [tubes_picture([images.get(keys[(start + number) % len(keys)]) for number in range(6)])
            for start in range(len(keys) if len(keys) > 1 else 1)]


def in_a_row(pictures):
    """All pictures in one, for a file that is not animated."""
    columns = len(pictures) if len(pictures) <= 14 else math.ceil(len(pictures) / math.ceil(len(pictures) / 14))
    width, height = pictures[0].width + 4, pictures[0].height + 4
    result = Image.new("RGB", (columns * width - 4, -(-len(pictures) // columns) * height - 4), BLACK)
    for number, picture in enumerate(pictures):
        result.paste(picture, (number % columns * width, number // columns * height))
    return result


def gif_file(pictures, milliseconds):
    """An animated GIF that runs forever. Up to 256 colors per picture stay exactly as they are."""
    frames = []
    for picture in pictures:
        colors = picture.getcolors(256)
        if colors:
            palette = {color: number for number, (_, color) in enumerate(colors)}
            data = picture.tobytes()
            frame = Image.frombytes("P", picture.size, bytes(
                palette[pixel] for pixel in zip(data[::3], data[1::3], data[2::3])))
            frame.putpalette([value for color in palette for value in color])
        else:
            frame = picture.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        frames.append(frame)
    data = io.BytesIO()
    frames[0].save(data, "GIF", save_all=True, append_images=frames[1:], duration=milliseconds, loop=0)
    return data.getvalue()


# ---- Settings of the window ----

SETTINGS = {
    "language": "",         # a code like de, empty is the language of the computer
    "theme": "dark",        # one of THEMES
    "rainbow": True,        # let the name of the program glow in all colors
    "slides": True,         # show the slide shows
    "folder": "",           # for finished files, empty is the folder of the images
    "quality": None,        # colors per image at the start, None is Auto
    "enlarge": True,
    "small": True,          # allow 2 bits per pixel
    "hours": 24,            # the clock in the preview
    "check": True,          # look at a finished face when it is opened
    "ask": True,            # before closing without saving
    "hints": True,          # explanations below the mouse
}
# Every color of a theme is used only once, so they can be exchanged while the window is open
THEMES = {
    "dark": {"back": "#12141a", "card": "#1b1e27", "field": "#262a36", "line": "#3a4052", "text": "#eef0f6",
             "muted": "#989fb3", "accent": "#ff9f43", "dark": "#24160a", "bright": "#ffb56b", "faint": "#6b7183",
             "good": "#5fd08a", "bad": "#ff7b72"},
    "light": {"back": "#f1f2f6", "card": "#ffffff", "field": "#dfe2eb", "line": "#c6ccda", "text": "#1a1d26",
              "muted": "#596077", "accent": "#c26206", "dark": "#fffdf9", "bright": "#d97a1f", "faint": "#a3a9b9",
              "good": "#157a41", "bad": "#c52f27"},
    "oled": {"back": "#000000", "card": "#0a0b0e", "field": "#191b22", "line": "#31353f", "text": "#f4f5f9",
             "muted": "#9298a9", "accent": "#ff9d3f", "dark": "#211408", "bright": "#ffb368", "faint": "#5b606f",
             "good": "#5ccf87", "bad": "#ff7a70"},
}


def settings_file():
    if os.name == "nt":
        folder = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Tubesmith")
    elif sys.platform == "darwin":
        folder = os.path.expanduser("~/Library/Application Support/Tubesmith")
    else:
        folder = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "tubesmith")
    return os.path.join(folder, "settings.json")


def clean_settings(given):
    """Check the settings from a file, wrong ones get their start value."""
    result = dict(SETTINGS)
    if isinstance(given, dict):
        for key, start in SETTINGS.items():
            value = given.get(key, start)
            if key == "theme":
                right = isinstance(value, str) and value in THEMES
            elif key == "language":
                right = value == "" or value in list_languages()
            elif key == "quality":
                right = value is None or type(value) is int and value in dict(COLOR_CHOICES)
            elif key == "hours":
                right = value in (12, 24)
            else:
                right = type(value) is type(start)
            result[key] = value if right else start
    return result


def load_settings():
    try:
        with open(settings_file(), encoding="utf-8") as file:
            return clean_settings(json.load(file))
    except (OSError, ValueError):
        return dict(SETTINGS)


def save_settings(settings):
    os.makedirs(os.path.dirname(settings_file()), exist_ok=True)
    with open(settings_file(), "w", encoding="utf-8") as file:
        json.dump(settings, file, indent=1)


# ---- Projects: the images with all changes, to continue later ----

def clean_edit(values):
    """Check the values of an edit from a file."""
    edit = dict(NO_EDIT)
    for key, default in NO_EDIT.items():
        value = values.get(key)
        if key == "fill":
            edit[key] = value if isinstance(value, str) and re.fullmatch("#[0-9a-f]{6}", value) else None
        elif isinstance(default, bool):
            edit[key] = value is True
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            low, high = ZOOMS if key == "zoom" else SLIDER_RANGES.get(key, (-1e5, 1e5))
            edit[key] = min(max(value, low), high)
    return edit


def effects_in(settings):
    """All groups of effects in the settings of a project: those of all images and those of single ones."""
    own = settings.get("own")
    groups = [settings.get("effects"), *(
        values.get("effects") for values in (own.values() if isinstance(own, dict) else ())
        if isinstance(values, dict))]
    return [group for group in groups if isinstance(group, dict)]


def save_project(path, settings, paths, edits):
    """Write the images and everything that was changed into one file.

    The images keep every detail, colors are only reduced for the clock. Images from a finished face are saved
    as PNG, because many programs cannot open the BMP files of the clock.
    """
    entries, buffer, behind = {}, io.BytesIO(), {}
    settings = copy.deepcopy(settings)
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for name, source in paths.items():
            ending = os.path.splitext(source)[1].lower()
            entry = entries[name] = {"file": name + (".png" if ending == ".bmp" else ending)}
            if ending == ".bmp":
                data = io.BytesIO()
                load(source, True).save(data, "PNG")
                target.writestr(entry["file"], data.getvalue())
            else:
                target.write(source, entry["file"])
            if name in edits:
                edit = dict(edits[name])
                paint = edit.pop("paint")
                entry["edit"] = edit
                if paint is not None:
                    data = io.BytesIO()
                    paint.save(data, "PNG")
                    target.writestr(name + ".paint.png", data.getvalue())
        for effects in effects_in(settings):        # pictures that are backgrounds
            source = effects.get("background", {}).get("picture")
            if source and os.path.isfile(source):
                if source not in behind:
                    data = io.BytesIO()
                    open_source(source).save(data, "PNG")
                    behind[source] = f"behind-{len(behind)}.png"
                    target.writestr(behind[source], data.getvalue())
                effects["background"]["picture"] = behind[source]
        target.writestr("project.json", json.dumps(dict(settings, version=1, images=entries), indent=1))
    with open(path, "wb") as file:
        file.write(buffer.getvalue())


def open_project_file(path):
    """Read a project. Returns its settings, the paths of the images and the edits."""
    folder, paths, edits = temporary_folder(), {}, {}
    try:
        with zipfile.ZipFile(path) as source:
            def read(name):
                if source.getinfo(name).file_size > 1 << 28:
                    raise ValueError(say("{} is too large", name))
                return source.read(name)

            settings = json.loads(read("project.json"))
            weather = settings.get("weather") is True
            for name in (WEATHER_NAMES if weather else DIGITS + EXTRAS) + [BACKGROUND]:
                entry = settings["images"].get(name)
                if not entry:
                    continue
                ext = os.path.splitext(entry["file"])[1]
                if ext not in EXTENSIONS:
                    raise ValueError(say("unknown image {}", entry["file"]))
                paths[name] = os.path.join(folder, name + ext)
                with open(paths[name], "wb") as file:
                    file.write(read(name + ext))
                if "edit" in entry:
                    edits[name] = clean_edit(entry["edit"])
                    if name + ".paint.png" in source.namelist():
                        with Image.open(io.BytesIO(read(name + ".paint.png"))) as paint:
                            edits[name]["paint"] = paint.convert("L")
            for effects in effects_in(settings):
                values = effects.get("background")
                if isinstance(values, dict) and values.get("picture"):
                    entry = str(values["picture"])
                    values["picture"] = os.path.join(folder, entry) if re.fullmatch(r"behind-\d+\.png", entry) else ""
                    if values["picture"] and not os.path.exists(values["picture"]):
                        with open(values["picture"], "wb") as file:
                            file.write(read(entry))
    except (zipfile.BadZipFile, KeyError, TypeError, AttributeError, ValueError, OSError, zlib.error,
            Image.DecompressionBombError) as error:
        raise FaceError(say("Cannot open {}: {}", os.path.basename(path), error))
    return settings, paths, edits


def font_folders():
    home = os.path.expanduser("~")
    if os.name == "nt":
        return [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                os.path.join(os.environ.get("LOCALAPPDATA", home), "Microsoft", "Windows", "Fonts")]
    return ["/usr/share/fonts", "/usr/local/share/fonts", os.path.join(home, ".local/share/fonts"),
            os.path.join(home, ".fonts"), "/Library/Fonts", "/System/Library/Fonts",
            os.path.join(home, "Library/Fonts")]


def installed_fonts():
    """The fonts of the computer as a dictionary with names and paths."""
    fonts = {}
    for start in font_folders():
        for folder, _, files in os.walk(start):
            for file in files:
                if file.lower().endswith(FONT_EXTENSIONS):
                    path = os.path.join(folder, file)
                    try:
                        family, kind = ImageFont.truetype(path, 10).getname()
                    except (OSError, ValueError):
                        continue
                    if family and not family.startswith("."):
                        fonts.setdefault(family if kind in (None, "Regular") else f"{family} {kind}", path)
    return dict(sorted(fonts.items(), key=lambda item: item[0].lower()))


def find_font(text):
    """The path for a font file or the name of an installed font."""
    if os.path.isfile(text):
        return os.path.abspath(text)
    fonts = installed_fonts()
    for name, path in fonts.items():
        if name.lower() == text.lower():
            return path
    similar = [name for name in fonts if text.lower() in name.lower()][:8]
    raise FaceError(say("Font not found: {}", text) + (
        "\n" + say("Did you mean: {}", ", ".join(similar)) if similar else ""))


def draw_text(font, texts, size):
    """Draw one or more lines in white on black, every line in the middle of its own row."""
    width, height = size
    image = Image.new("L", (width, height * len(texts)))
    draw = ImageDraw.Draw(image)
    for row, text in enumerate(texts):
        left, _, right, _ = font.getbbox(text)
        draw.text(((width - left - right) / 2, height * row), text, font=font, fill=255)
    return image


def draw_font(path):
    """Draw the images of a face with a font, returns a dictionary with images."""
    try:
        font = ImageFont.truetype(path, 400)
        boxes = [font.getbbox(text) for text in DIGITS + [":", "A", "P", "M"]]
        size = (max(box[2] - box[0] for box in boxes) + 40, max(box[3] for box in boxes) + 40)
        images = {digit: draw_text(font, [digit], size) for digit in DIGITS}
        images["colon"] = draw_text(font, [":"], size)
        images.update({text.lower(): draw_text(font, text, size) for text in ("AM", "PM")})
    except (OSError, ValueError) as error:
        raise FaceError(say("Cannot use the font {}: {}", os.path.basename(path), error))
    if len({images[digit].tobytes() for digit in DIGITS}) < 10:
        raise FaceError(say("The font {} has no digits.", os.path.basename(path)))
    return {name: image.convert("RGB") for name, image in images.items()}


def font_face(path):
    """Draw a face with a font and save its images. Returns the name of the font and the paths."""
    folder, paths = temporary_folder(), []
    for name, image in draw_font(path).items():
        paths.append(os.path.join(folder, name + ".png"))
        image.save(paths[-1])
    return " ".join(part for part in ImageFont.truetype(path, 10).getname() if part and part != "Regular"), paths


def is_archive(path):
    return path.lower().endswith(ARCHIVES)


def collect(paths):
    """Sort the paths into faces or icon packs, every one with its folder, name and images.

    Every folder and every *.tar.gz is one, all single images together are one.
    """
    faces, files = [], []
    for path in map(os.path.abspath, paths):
        if os.path.isdir(path):
            faces.append((path, os.path.basename(path), [os.path.join(path, entry) for entry in os.listdir(path)]))
        elif os.path.isfile(path) and is_archive(path):
            # Another name, so the opened file is not overwritten
            name = re.sub(r"(\.tar\.gz|\.tgz)$", "", os.path.basename(path), flags=re.IGNORECASE)
            name = re.sub(f"_({'|'.join(ALL_TINTS)}|random)$", "", name)
            faces.append((os.path.dirname(path), name[:MAX_NAME - 4] + "_new", unpack(path)))
        elif os.path.isfile(path):
            files.append(path)
        else:
            raise FaceError(say("Not found: {}", path))
    if files:
        folder = os.path.dirname(files[0])
        faces.append((folder, os.path.basename(folder), files))
    return faces


def ask(question, default, convert):
    while True:
        answer = input(f"{question} [{default}]: ").strip()
        try:
            return convert(answer or default)
        except ValueError as error:
            print(f"  {error}")


def color_count(text):
    if not str(text).isdigit() or not 2 <= int(text) <= 256:
        raise ValueError("Please enter a number from 2 to 256.")
    return int(text)


def yes_or_no(text):
    if text.lower() not in ("y", "yes", "n", "no"):
        raise ValueError("Please enter y or n.")
    return text.lower().startswith("y")


def run_terminal(options, paths):
    if any(path.lower().endswith(PROJECT) for path in paths):
        raise FaceError("Projects can only be opened in the window, add --gui.")
    faces = collect(paths) if options.paths or not options.font else []
    archives = [is_archive(path) for path in paths]
    archives = archives + [False] * len(faces) if all(archives) else [False] * len(faces)
    if options.font:
        name, images = font_face(find_font(options.font))
        faces.append((os.getcwd(), name, images))
        archives = archives[:len(faces) - 1] + [False]
    if options.name and len(faces) > 1:
        raise FaceError("--name works with one face at a time only.")
    asking = sys.stdin is not None and sys.stdin.isatty() and not options.yes
    failed, extra = False, ((), None, 1, options.effect)
    for (folder, default, candidates), finished in zip(faces, archives):
        print(f"Folder: {folder}")
        try:
            images = load_face(candidates)
            name, colors, enlarge = options.name, options.colors, options.enlarge
            tints = options.tint or [None]

            def preview(images, tint):
                images = tint_images(images, tint)
                return compose(images, enlarge is not False, *extra) if options.effect else images

            if is_weather(images) and options.tint:
                raise FaceError("--tint works with clock faces only.")
            if finished:        # keep it as it is, unless something else is wanted
                enlarge = bool(enlarge)
            suggested = colors or (stored_colors(images) if finished and not options.effect
                                   else max(suggest_colors(preview(images, tint)) for tint in tints))
            if asking and name is None:
                name = ask("Name of the icon pack" if is_weather(images) else "Name of the face", default, str)
            if asking and colors is None:
                print("Colors per image, fewer make a smaller file:")
                for number, text in COLOR_CHOICES:
                    print(f"  {number:3}  {text}")
                colors = ask("Number of colors", str(suggested), color_count)
            if asking and enlarge is None and can_enlarge(images):
                enlarge = ask("The images are smaller than the display. Enlarge them? (y/n)", "y", yes_or_no)
            for tint in tints:
                make_face(folder, tint_images(images, tint), tinted_name(name or default, tint),
                          colors or suggested, enlarge is not False, *extra)
        except (FaceError, OSError) as error:
            print(f"Error: {error}")
            failed = True
        print()
    return int(failed)


FILE_KINDS = {"face": ("Finished faces and projects", ARCHIVES + (PROJECT,)), "image": ("Images", EXTENSIONS),
              "archive": ("Finished faces", ARCHIVES), "font": ("Fonts", FONT_EXTENSIONS)}
SAVE_KINDS = {PROJECT: "Tubesmith project", ".gif": "Animation", ".png": "Picture"}


def patterns_for(extensions):
    return " ".join("*" + e for ext in extensions for e in (ext, ext.upper()))


def pick_on_linux(folder, kind, title=""):
    """Use the file dialog of the desktop. Returns the command, or None if there is none.

    The title is the suggested name of the file, if kind is save.
    """
    suggested = os.path.join(folder, title)
    directory, (label, extensions) = kind == "folder", FILE_KINDS.get(kind, ("", ()))
    label, patterns = say(label), patterns_for(extensions)
    kde = shutil.which("kdialog")
    if kde and ("KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() or not shutil.which("zenity")):
        if kind == "save":
            ending = os.path.splitext(title)[1]
            return [kde, "--getsavefilename", suggested, f"{say(SAVE_KINDS[ending])} (*{ending})"]
        if directory:
            return [kde, "--getexistingdirectory", folder]
        return [kde, "--multiple", "--separate-output", "--getopenfilename", folder, f"{label} ({patterns})"]
    if shutil.which("zenity"):
        if kind == "save":
            return ["zenity", "--file-selection", "--save", "--confirm-overwrite", "--filename=" + suggested]
        command = ["zenity", "--file-selection", "--separator=\n", "--filename=" + os.path.join(folder, "")]
        return command + (["--directory"] if directory else ["--multiple", f"--file-filter={label} | {patterns}"])
    return None


def run_window(options, paths):
    """The optional window. Raises ImportError or tkinter.TclError if there is no way to show one."""
    import time
    import tkinter as tk
    from tkinter import colorchooser, filedialog, font

    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # sharp text on high resolution displays
        except (ImportError, AttributeError, OSError):
            pass

    wishes = load_settings()
    use_language(wishes["language"])
    theme = THEMES[wishes["theme"]]
    back, card, field, line, text, muted = (theme[name] for name in ("back", "card", "field", "line", "text", "muted"))
    accent, dark, bright, faint, good, bad = (
        theme[name] for name in ("accent", "dark", "bright", "faint", "good", "bad"))

    root = tk.Tk()
    root.withdraw()
    if root.tk.call("tk", "windowingsystem") == "x11":
        # Fonts are drawn with the resolution of the desktop settings, but Tk measures with the one of the screen.
        # If they differ, all text gets larger than its field. The settings can only be read as a program "Xft"
        with contextlib.suppress(ValueError, tk.TclError):
            reader = tk.Tk(baseName="xft", className="Xft")
            reader.withdraw()
            resolution = reader.option_get("dpi", "Dpi")
            reader.destroy()
            if 48 <= float(resolution) <= 480:
                root.tk.call("tk", "scaling", float(resolution) / 72)
    try:            # images can be dragged into the window, if the optional tkinterdnd2 is there
        import tkinterdnd2
        tkinterdnd2.TkinterDnD._require(root)
        can_drop = True
    except (ImportError, AttributeError, RuntimeError, tk.TclError):
        can_drop = False
    root.title("Tubesmith")
    root.configure(bg=back)
    root.resizable(False, False)
    zoom = min(max(1, root.winfo_fpixels("1i") / 96), max(0.8, root.winfo_screenheight() / 920))

    def px(value):
        return round(value * zoom)

    pictures = {}       # tkinter forgets images nobody holds on to
    drawn = []          # what has to be drawn again in the colors of another theme

    def photo(image):
        return tk.PhotoImage(data=b"P6 %d %d 255\n" % image.size + image.convert("RGB").tobytes(), format="ppm")

    def logo(size):
        """The logo with its transparent background, None if there is only tubesmith.py without the other files."""
        try:
            with Image.open(LOGO) as image:
                small = image.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        except OSError:
            return None
        data = io.BytesIO()
        small.save(data, "PNG")
        return tk.PhotoImage(data=data.getvalue(), format="png")

    icons = [icon for icon in map(logo, (128, 64, 48, 32, 16)) if icon]
    if icons:
        root.iconphoto(True, *icons)
    installed = set(font.families(root))
    family = next((name for name in ("Segoe UI", "Inter", "Inter Variable", "Noto Sans", "Ubuntu", "Cantarell",
                                     "DejaVu Sans") if name in installed), "TkDefaultFont")

    def style(size, bold=False):
        return (family, -px(size), "bold" if bold else "normal")

    def rounded(width, height, fill, around, border=None, radius=10):
        """A box with smooth round corners."""
        key = (width, height, fill, around, border, radius)
        if key not in pictures:
            big = Image.new("RGB", (width * 4, height * 4), around)
            draw = ImageDraw.Draw(big)
            edge = max(1, px(1.5)) * 4 if border else 0
            draw.rounded_rectangle((0, 0, width * 4 - 1, height * 4 - 1), px(radius) * 4, border or fill)
            if edge:
                draw.rounded_rectangle((edge, edge, width * 4 - 1 - edge, height * 4 - 1 - edge),
                                       max(0, px(radius) * 4 - edge), fill)
            pictures[key] = photo(big.resize((width, height), Image.Resampling.LANCZOS))
        return pictures[key]

    def with_icon(name, width, height, fill, around, border, color):
        """The box of a button with an icon in the middle."""
        key = ("icon", name, width, height, fill, around, border, color)
        if key not in pictures:
            size, box = px(20), rounded(width, height, fill, around, border)
            pictures[key] = both = tk.PhotoImage(width=width, height=height)
            both.tk.call(both, "copy", box)
            shape = draw_icon(name, size)
            image = Image.composite(Image.new("RGB", shape.size, color), Image.new("RGB", shape.size, fill), shape)
            both.tk.call(both, "copy", photo(image), "-to", (width - size) // 2, (height - size) // 2)
        return pictures[key]

    def swatch(colors, width, height, around, ring):
        """A round field with one or more colors, and a ring around it if it is chosen."""
        key = ("swatch", tuple(colors), width, height, ring)
        if key not in pictures:
            big, inner = Image.new("RGB", (width * 4, height * 4), around), Image.new("RGB", (len(colors), 1))
            inner.putdata(colors)
            inner = inner.resize(big.size, Image.Resampling.NEAREST)
            draw, edge = ImageDraw.Draw(big), px(2) * 4
            if ring:
                draw.rounded_rectangle((0, 0, width * 4 - 1, height * 4 - 1), px(10) * 4, ring)
                draw.rounded_rectangle((edge, edge, width * 4 - 1 - edge, height * 4 - 1 - edge), px(8) * 4, around)
            mask = Image.new("L", big.size)
            edge *= 2
            if all(abs(a - b) < 24 for color in colors for a, b in zip(color, ImageColor.getrgb(around))):
                draw.rounded_rectangle((edge - 4, edge - 4, width * 4 + 3 - edge, height * 4 + 3 - edge),
                                       px(7) * 4, muted)
            ImageDraw.Draw(mask).rounded_rectangle(
                (edge, edge, width * 4 - 1 - edge, height * 4 - 1 - edge), px(6) * 4, 255)
            big.paste(inner, (0, 0), mask)
            pictures[key] = photo(big.resize((width, height), Image.Resampling.LANCZOS))
        return pictures[key]

    class Button(tk.Label):
        """A flat round button for mouse and keyboard."""

        def __init__(self, parent, label, command, width, height=34, primary=False, size=13, icon=None,
                     quiet=False):
            super().__init__(parent, compound="center", bd=0, highlightthickness=0, padx=0, pady=0,
                             bg=parent["bg"], font=style(size, primary), takefocus=1, cursor="hand2")
            self.command, self.primary, self.least, self.size = command, primary, (px(width), px(height)), size
            self.write(label)
            self.enabled, self.chosen, self.hover, self.paint, self.marked = True, False, False, None, False
            self.icon, self.quiet = icon, quiet     # quiet: no box until the mouse is there
            for event, hover in (("<Enter>", True), ("<Leave>", False)):
                self.bind(event, lambda _, hover=hover: self.show(hover=hover))
            for event in ("<FocusIn>", "<FocusOut>"):
                self.bind(event, lambda _: self.after_idle(self.show))
            for event in ("<ButtonRelease-1>", "<Return>", "<space>"):
                self.bind(event, self.press)
            self.show()

        def write(self, label):
            """Set the text, in the chosen language. The button gets wider if it has to."""
            self.label = label
            self.configure(text=say(label))
            needed = font.Font(root=root, font=style(self.size, self.primary)).measure(say(label)) + 2 * px(10)
            self.area = max(self.least[0], needed), self.least[1]

        def press(self, event):
            if self.enabled and not state["busy"] and (event.type != tk.EventType.ButtonRelease or self.hover):
                self.command()

        def focused(self):
            try:
                return root.focus_get() is self
            except KeyError:        # the focus is in a system dialog
                return False

        def show(self, **changes):
            if not self.winfo_exists():
                return
            vars(self).update(changes)
            strong = self.primary or self.chosen
            plain = self["bg"] if self.quiet else field
            fill = accent if strong else plain
            if not self.enabled:
                fill = plain
            elif self.hover:
                fill = bright if strong else line
            focus = self.focused()
            if self.paint:
                self.configure(image=swatch(self.paint, *self.area, self["bg"], text if self.chosen else
                                            muted if self.hover or focus else None))
                return
            color = faint if not self.enabled else dark if strong else text
            border = text if focus else accent if self.marked else None
            self.configure(image=with_icon(self.icon, *self.area, fill, self["bg"], border, color) if self.icon else
                           rounded(*self.area, fill, self["bg"], border), fg=color,
                           cursor="hand2" if self.enabled else "arrow")

    class Slider(tk.Canvas):
        """A label, a line with a knob and the value. A double click on it goes back to the start value."""

        def __init__(self, parent, label, low, high, start, changed, unit="", width=300):
            super().__init__(parent, width=px(width), height=px(25), bg=parent["bg"], bd=0, highlightthickness=0,
                             cursor="hand2")
            self.low, self.high, self.start, self.changed, self.unit = low, high, start, changed, unit
            self.left, self.right, self.middle = px(92), px(width - 52), px(12)
            self.value, self.held, self.enabled, self.label = start, False, True, label
            self.words = lambda value: f"{value:.0f}{self.unit}"
            self.bind("<Button-1>", self.hold)
            self.bind("<B1-Motion>", self.move)
            self.bind("<ButtonRelease-1>", self.release)
            self.bind("<Double-Button-1>", self.reset)
            self.show(start)

        def show(self, value, enabled=True):
            self.value, self.enabled = value, enabled
            self.delete("knob")
            needed = font.Font(root=root, font=style(12)).measure(say(self.label)) + px(16)
            self.left = min(max(px(92), needed), self.right - px(60))
            self.create_text(0, self.middle, text=say(self.label), anchor="w", fill=muted, font=style(12), tags="knob")
            x = self.left + (self.right - self.left) * (min(max(value, self.low), self.high) - self.low) / (
                self.high - self.low)
            zero = self.left + (self.right - self.left) * (min(max(0, self.low), self.high) - self.low) / (
                self.high - self.low)
            color, size = accent if enabled else faint, px(8)
            self.create_line(self.left, self.middle, self.right, self.middle, fill=line, width=px(4),
                             capstyle="round", tags="knob")
            self.create_line(zero, self.middle, x, self.middle, fill=color, width=px(4), capstyle="round", tags="knob")
            self.create_image(round(x), self.middle, tags="knob",
                              image=rounded(2 * size + 1, 2 * size + 1, color, self["bg"], self["bg"], 20))
            self.create_text(self.right + px(52), self.middle, text=self.words(value), anchor="e",
                             fill=text if enabled else muted, font=style(12), tags="knob")

        def set(self, value, begin=False):
            if value != self.value or begin:
                self.show(value)
                self.changed(value, begin)

        def at(self, event):
            part = (event.x - self.left) / (self.right - self.left)
            return round(self.low + min(max(part, 0), 1) * (self.high - self.low))

        def hold(self, event):
            self.held = self.enabled and event.x >= self.left - px(8)
            if self.held:
                self.set(self.at(event), True)

        def move(self, event):
            if self.held:
                self.set(self.at(event))

        def release(self, _):
            self.held = False

        def reset(self, _):
            if self.enabled:
                self.held = False
                self.set(self.start, True)

    bubble = {"timer": None, "window": None}        # there is never more than one

    def explain(widget, message, always=False):
        """Show an explanation while the mouse rests on something. An icon always needs one."""

        def show():
            if not (wishes["hints"] or always):
                return
            bubble["window"] = window = tk.Toplevel(root, bg=line)
            window.withdraw()
            window.overrideredirect(True)
            tk.Label(window, text=say(message), bg=field, fg=text, font=style(12), justify="left", wraplength=px(320),
                     padx=px(10), pady=px(7)).pack(padx=1, pady=1)
            window.update_idletasks()
            x = min(widget.winfo_rootx(), root.winfo_screenwidth() - window.winfo_reqwidth())
            y = widget.winfo_rooty() + widget.winfo_height() + px(6)
            if y + window.winfo_reqheight() > root.winfo_screenheight():
                y = widget.winfo_rooty() - window.winfo_reqheight() - px(6)
            window.geometry(f"+{x}+{y}")
            window.deiconify()

        def hide(_=None):
            if bubble["timer"]:
                root.after_cancel(bubble["timer"])
            if bubble["window"]:
                bubble["window"].destroy()
            bubble.update(timer=None, window=None)

        def wait(_):
            hide()
            bubble["timer"] = root.after(600, show)

        widget.bind("<Enter>", wait, add="+")
        for event in ("<Leave>", "<Button>", "<Destroy>"):
            widget.bind(event, hide, add="+")

    titles = dict(WEATHER)
    kinds_there = (False, True, SLIDES)
    start_colors = options.colors or wishes["quality"]
    start_effects = options.effect or {}

    def for_all(value):
        """A value for every kind: clock face, weather icons and slide show."""
        return {kind: value.copy() if isinstance(value, dict) else value for kind in kinds_there}

    state = {"weather": False, "busy": False, "folder": None, "shown": {}, "target": None, "timer": None,
             "step": 0, "paths": for_all({}), "names": for_all(""), "colors": for_all(start_colors), "images": {},
             "finished": for_all(False), "size": for_all(100), "background": None, "edits": for_all({}),
             "effects": for_all(start_effects), "own": for_all({}), "fixed": set(), "archive": for_all(None),
             "small": False, "drag": None, "built": "", "slides": [],
             "unsaved": False, "tint": options.tint[0] if options.tint else None}
    name = tk.StringVar()
    enlarge = tk.BooleanVar(value=wishes["enlarge"] if options.enlarge is None else options.enlarge)
    history = []                            # for Undo
    sources, prepared, cuts = {}, {}, {}    # images that are open or finished already

    # ---- What the window does ----

    def tell(message, color=None):
        """Show a message at the bottom. Long ones get smaller letters, so that nothing is cut off."""
        for size in (12, 11, 10, 9):
            status.configure(text=message, fg=color or muted, font=style(size))
            if status.winfo_reqheight() <= px(60):
                break

    def guarded(action):
        """Run something that prints or fails. Returns the text and if it worked."""
        output, worked = io.StringIO(), True
        with contextlib.redirect_stdout(output):
            try:
                action()
            except (FaceError, OSError) as error:
                print(error)
                worked = False
        return "\n".join(row.strip().replace("Note: ", "") for row in output.getvalue().splitlines()), worked

    def get_source(path):
        """Open an image for editing, or take it from memory if the file did not change."""
        moment = os.stat(path).st_mtime_ns
        if sources.get(path, (None,))[0] != moment:
            sources[path] = moment, open_source(path)
        return sources[path][1]

    def has_background():
        """True if the field for the background is used."""
        return BACKGROUND in state["paths"][state["weather"]]

    def covered(key, effects=None, own=None):
        """True if there is a background behind an image, from the field or from an effect."""
        weather = state["weather"]
        effects, own = (state[part][weather] if given is None else given
                        for part, given in (("effects", effects), ("own", own)))
        return key != BACKGROUND and (has_background() or "background" in (
            effects_for(own[key], effects) if key in own else effects))

    def extra_values():
        """What compose() needs besides the images."""
        weather, effects = state["weather"], state["effects"][state["weather"]]
        own, chosen = state["own"][weather], digits_only(state["paths"][weather])
        single = {key: effects_for(values, effects) for key, values in own.items()}
        order = [key for key in names_of(weather) if key in chosen]
        for number, key in enumerate(names_of(weather)):
            if key not in chosen and weather is not False:      # borrowed from another image, with its effects
                other = order[number % len(order)] if weather is SLIDES else (
                    key[:2] + {"d": "n", "n": "d"}.get(key[2:3], ""))
                if other in single:
                    single[key] = single[other]
        return state["fixed"], state["background"], state["size"][weather] / 100, effects, weather is SLIDES, single

    def wanted_name():
        """The name in the field, or a fitting one."""
        found = []
        guarded(lambda: found.append(face_name(name.get().strip() or os.path.basename(state["folder"] or ""))))
        return found[0]

    def target_folder():
        """Where finished files are saved."""
        return wishes["folder"] if os.path.isdir(wishes["folder"]) else state["folder"] or own_folder()

    def names_of(weather):
        """All images there can be, without the background."""
        return WEATHER_NAMES if weather else DIGITS if weather is SLIDES else DIGITS + EXTRAS

    def title_of(key):
        """How an image is called in the windows."""
        if state["weather"] is SLIDES:
            return say("Picture {}", int(key) + 1)
        if state["weather"]:
            weather = upper_first(say(titles.get(key[:2], "unknown weather")))
            return say("{}, night", weather) if key[2:] == "n" else weather
        return say("Image {}", key)

    def digits_only(entries):
        """Everything except the background."""
        return {key: value for key, value in entries.items() if key != BACKGROUND}

    def clear_for_background(keys=None):
        """With a background, images that are not transparent have to lose their own one, or they would hide it."""
        paths, edits = state["paths"][state["weather"]], state["edits"][state["weather"]]
        edits.update(cleared(edits, [key for key in digits_only(
            paths if keys is None else dict.fromkeys(keys)) if covered(key)]))

    def cleared(edits, keys):
        """The edits with the background removed for all images that are not transparent."""
        weather, edits = state["weather"], dict(edits)
        for key in keys:
            edit = edits.get(key, NO_EDIT)
            with contextlib.suppress(FaceError, OSError):       # refresh() tells about broken images
                image = get_source(state["paths"][weather][key])
                if not edit["remove"] and image.getchannel("A").getextrema()[0] == 255:
                    edits[key] = dict(edit, remove=True, inside=not weather)
        return edits

    def prepare(key, path, edit, weather, clear=None):
        """The image with its changes and the box with its content. Only works if something is new."""
        image = get_source(path)
        clear = covered(key) if clear is None else clear
        old = prepared.get((weather, key, edit["placed"], clear))
        if not old or old[0] is not image or not same_edit(old[1], edit):
            done = cut_out(image, edit, cuts.setdefault((weather, key), {}))
            if key == BACKGROUND:
                done = background_image(done, edit, weather)
            elif weather is SLIDES and not edit["placed"]:      # a photo fills the whole tube
                done = placed_image(done, dict(edit, **cover(done, edit, weather)), weather, clear)
            else:
                done = (placed_image if edit["placed"] else free_image)(done, edit, weather, clear)
            old = prepared[weather, key, edit["placed"], clear] = image, edit, (done, visible_box(done))
        return old[2]

    def prepare_all(edits=None, clear=None):
        """All images with their changes. Returns them and the names of those that have their final size.

        The effects window has other edits, and the images in clear are the ones with a background there.
        """
        weather = state["weather"]
        chosen, edits = state["paths"][weather], state["edits"][weather] if edits is None else edits
        state["background"] = None
        if has_background():
            state["background"] = prepare(BACKGROUND, chosen[BACKGROUND], edits.get(BACKGROUND, NO_EDIT), weather)[0]
        chosen = digits_only(chosen)
        fixed = {key for key in chosen if edits.get(key, NO_EDIT)["placed"] or weather is SLIDES}
        found = {key: prepare(key, path, edits.get(key, NO_EDIT), weather, None if clear is None else key in clear)
                 for key, path in chosen.items()}
        free = {key: done for key, (done, _) in found.items() if key not in fixed}
        if weather:
            free = {key: image.crop(found[key][1] or (0, 0, 1, 1)) for key, image in free.items()}
        else:
            free = crop_borders(free, {key: found[key][1] for key in free})
        images = {key: free.get(key, found[key][0]) for key in chosen}
        if weather:
            images = fill_weather(images)       # a borrowed icon keeps its size as well
            fixed |= {key for key in images if key not in chosen and key[:2] + {"d": "n", "n": "d"}[key[2]] in fixed}
        elif weather is SLIDES:
            images = fill_slides(images)
            fixed |= set(images)
        elif has_background() and "space" not in images:        # the clock shows black without an image
            images["space"] = Image.new("RGBA", (1, 1))
            fixed.add("space")
        return images, fixed

    def remember():
        """Keep everything for Undo."""
        state["names"][state["weather"]] = name.get()
        history.append(dict(
            {key: state[key] for key in ("weather", "folder", "tint")}, enlarge=enlarge.get(), **{
                key: {kind: dict(value) if isinstance(value, dict) else value for kind, value in state[key].items()}
                for key in ("paths", "edits", "names", "colors", "finished", "size", "archive", "effects", "own")}))
        del history[:-50]
        state["unsaved"] = True

    def undo():
        if history:
            old = history.pop()
            enlarge.set(old.pop("enlarge"))
            state.update(old)
            name.set(state["names"][state["weather"]])
            refresh(say("Undone."))

    def refresh(message="", color=None):
        """Load the images again and show them the way the clock will."""
        weather = state["weather"]
        chosen, edits = state["paths"][weather], state["edits"][weather]
        state.update(images={}, shown={}, target=None, small=False)
        ready = False

        def action():
            for key, path in list(chosen.items()):
                try:
                    get_source(path)
                except (FaceError, OSError):
                    del chosen[key]     # keep the other images
                    raise
            if digits_only(chosen):
                images, state["fixed"] = prepare_all()
                state["images"] = images
                loose = {key: image for key, image in images.items() if key not in state["fixed"]}
                needed = loose if weather is not False else {
                    key: image for key, image in loose.items() if key in DIGITS}
                state["small"] = bool(needed) and min(
                    WEATHER_BOX / max(image.size) if weather else fit(image) for image in needed.values()) >= 1.05
                shown = images if weather is not False else tint_images(images, state["tint"])
                extra, effects = extra_values(), state["effects"][weather] or state["own"][weather]
                if state["colors"][weather] is None:
                    keep = state["finished"][weather] and not edits and not effects
                    colors = stored_colors(images) if keep else suggest_colors(
                        compose(shown, enlarge.get(), *extra) if state["background"] or effects else shown)
                else:
                    colors = state["colors"][weather]
                state["used"] = colors
                state["shown"] = finish(shown, colors, enlarge.get(), *extra)
                if weather is not SLIDES:
                    check_content(images, weather)

        problem, worked = guarded(action)
        missing = missing_images(chosen, weather)
        if not worked:
            message, color = problem, bad
        elif not chosen and weather is SLIDES:
            message = message or say("Add up to 10 photos or pictures. The clock shows them as a slide show.")
        elif not chosen:
            message = message or say("Drag your images into this window, or click a field to pick one." if can_drop else
                                     "Add images or a folder, or click a field to pick a single image.\n"
                                     "To drag them into the window, install tkinterdnd2 with pip.")
        elif missing:
            wanted = ", ".join(say(titles.get(key[:2], key)) for key in missing)
            message, color = (message + "\n" + say("Still missing: {}", wanted)).strip(), accent
        else:
            ready = True
            size = clock_size(gzip_builtin(make_tar(encode(state["shown"], least_bits())), "face.tar"))
            message = (message + "\n" + say("Ready, needs about {} KB on the clock.", size)).strip()
            if weather is SLIDES and len(chosen) < len(DIGITS) and not message.count("\n"):
                message += "\n" + say("The clock takes 10 pictures, yours are repeated until there are 10.")
            color = color or good
        create.show(enabled=ready)
        create_more.show(enabled=ready)
        for button in (clear_backgrounds, effect_button):
            button.show(enabled=bool(state["shown"]))
        preview_button.show(enabled=bool(state["shown"]))
        save_button.show(enabled=bool(chosen))
        undo_button.show(enabled=bool(history))
        reveal.grid_remove()
        tell(message, color)
        draw_all()

    def switch(weather):
        state["names"][state["weather"]] = name.get()
        state["weather"] = weather
        name.set(state["names"][weather])
        show_kinds()
        refresh()

    def open_paths(chosen, slot=None, quiet=False):
        """Open whatever was chosen or dropped: images, a folder, a finished face, a project or a font."""
        chosen = [os.path.abspath(path) for path in chosen]
        path, lower = chosen[0], chosen[0].lower()
        if lower.endswith(PROJECT):
            return open_project(path)
        if lower.endswith(FONT_EXTENSIONS):
            return use_font(path)
        if not os.path.isdir(path) and not is_archive(path):
            return add_images(chosen, slot)
        found = []
        problem, worked = guarded(lambda: found.extend(collect([path])))
        if not worked:
            return tell(problem, bad)
        folder, title, candidates = found[0]
        checked, color = "", good
        if is_archive(path) and not os.path.isdir(path):
            tell(say("Checking the file ..."))
            root.update_idletasks()
            if wishes["check"]:
                guarded(lambda: found.append(checked_archive(path)))
            if len(found) > 1:
                checked = verdict(found[1])
                levels = [level for level, _ in found[1]["notes"]]
                if BAD in levels or POOR in levels:
                    checked += " " + say("Click the page with the check mark for details.")
                    color = bad if BAD in levels else accent
        check_button.show(marked=color != good)
        weather = has_weather_names(candidates) or (SLIDES if state["weather"] is SLIDES else False)
        names = names_of(weather)
        matched = {}
        notes, _ = guarded(lambda: matched.update(match_images(candidates, names + [BACKGROUND])))
        pictures_there = [entry for entry in candidates if entry.lower().endswith(tuple(EXTENSIONS))
                          and entry != matched.get(BACKGROUND)]
        if not quiet and missing_images(matched, weather) and len(pictures_there) <= 40:
            matched, sorted_in = sort_in(pictures_there, names, matched)
            notes = sorted_in or notes
        if not matched:
            if not quiet:
                return tell(say("No images found there."), bad)
            return refresh()
        opened = is_archive(path) and not os.path.isdir(path)
        use(folder, title, matched, weather, checked or notes, opened, not opened)
        if opened:
            state["archive"][weather] = path
            if color != good:
                status.configure(fg=color)
        return None

    def sort_in(files, names, taken, slot=None):
        """Find the right field for every image. Unknown ones fill the empty fields in the order of their names."""
        found, unknown = guess_names([path for path in files if path not in taken.values()], names)
        result = dict(taken, **found)
        start = names.index(slot) if slot else 0
        empty = [name for name in names[start:] + names[:start] if name not in result]
        if slot in result and slot not in found and unknown:
            empty.insert(0, slot)
        result.update(zip(empty, unknown))
        if len(unknown) > len(empty):
            return result, say("There was no empty field for {} of the images.", len(unknown) - len(empty))
        return result, say("Please check the order, drag an image to another field to swap them.") if unknown else ""

    def add_images(files, slot=None):
        """Put single images into the fields and keep the others."""
        images = [path for path in files if path.lower().endswith(tuple(EXTENSIONS)) and os.path.isfile(path)]
        if not images:
            return tell(say("This is no image, folder or face that Tubesmith can open."), bad)
        if slot == BACKGROUND and len(images) == 1:
            return set_background(images[0])
        slot = None if slot == BACKGROUND else slot
        behind = match_images(images, [BACKGROUND])
        if behind and len(images) > 1:
            images.remove(behind[BACKGROUND])
        elif behind and not slot:
            return set_background(images[0])
        else:
            behind = {}
        stems = {os.path.splitext(os.path.basename(path).lower())[0] for path in images}
        if slot is None and has_weather_names(images) != bool(state["weather"]) and (
                has_weather_names(images) or stems.issuperset(DIGITS)):
            switch(not state["weather"])
        weather, folder = state["weather"], os.path.dirname(images[0])
        names = names_of(weather)
        if len(images) == 1 and weather is not SLIDES and not guess_names(images, names)[0]:
            try:
                image = open_source(images[0])
            except FaceError as error:
                return tell(str(error), bad)
            # Many parts in one wide image are all digits at once, even if it was dropped on a field
            if len(find_pieces(image)) >= (9 if weather else 10) and (not slot or image.width > image.height * 1.2):
                return split_image(images[0])
        if len(images) == 1 and slot:
            return put_images({slot: images[0]}, folder)
        found, _ = guess_names(images, names)
        if weather is not SLIDES and not missing_images(found, weather):      # a complete set replaces the old one
            matched, notes = sort_in(images, names, {})
            return use(folder, os.path.basename(folder), dict(matched, **behind), weather, notes, keep=True)
        matched, notes = sort_in(images, names, state["paths"][weather], slot)
        return put_images(dict({key: path for key, path in matched.items()
                                if state["paths"][weather].get(key) != path}, **behind), folder, message=notes)

    def put_images(images, folder, title=None, message=""):
        """Replace some of the images."""
        weather = state["weather"]
        remember()
        state["folder"] = state["folder"] or folder or own_folder()
        state["paths"][weather].update(images)
        for key in images:
            state["edits"][weather].pop(key, None)
        state["finished"][weather] = False
        if BACKGROUND in images:
            # A picture needs more colors than plain digits
            state["colors"][weather] = options.colors or wishes["quality"]
            if state["size"][weather] == 100:
                state["size"][weather] = 90                 # a small margin looks better in front of a picture
        clear_for_background(None if BACKGROUND in images else images)
        if not name.get():
            name.set(face_name(title or os.path.basename(state["folder"])))
        refresh(message)

    def set_background(path):
        put_images({BACKGROUND: path}, os.path.dirname(path),
                   message=say("The picture is behind all images now. Click its field to edit it."))

    def color_background():
        """One color behind all images."""
        chosen = pick_color("#1a2a6c")
        if chosen:
            path = os.path.join(temporary_folder(), "color.png")
            Image.new("RGB", (WIDTH, HEIGHT), chosen).save(path)
            put_images({BACKGROUND: path}, state["folder"], "my_weather" if state["weather"] else "my_face",
                       say("The color is behind all images now."))

    def open_project(path):
        found = []
        problem, worked = guarded(lambda: found.append(open_project_file(path)))
        if not worked:
            return tell(problem, bad)
        settings, images, edits = found[0]
        size = settings.get("size")
        tint, colors = settings.get("tint"), settings.get("colors")
        weather = settings.get("weather") is True or (SLIDES if settings.get("slides") is True else False)
        title = settings.get("name")
        use(os.path.dirname(path), title if isinstance(title, str) else "", images, weather)
        state["edits"][weather] = edits
        state["own"][weather] = clean_own(settings.get("own"), digits_only(images))
        state["effects"][weather] = clean_effects(settings.get("effects"))
        state["size"][weather] = size if type(size) is int and SIZES[0] <= size <= SIZES[1] else 100
        state["colors"][weather] = colors if type(colors) is int and 2 <= colors <= 256 else None
        state["finished"][weather] = settings.get("finished") is True
        show_kinds()
        with contextlib.suppress(ValueError, AttributeError):
            state["tint"] = tint_list(tint)[0] if tint else None
        enlarge.set(settings.get("enlarge") is not False)
        state["unsaved"] = False
        return refresh(say("Opened {}.", os.path.basename(path)))

    def store_project():
        weather = state["weather"]
        path = save_as(wanted_name() + PROJECT)
        if not path:
            return
        path += "" if path.lower().endswith(PROJECT) else PROJECT
        settings = {"weather": weather is True, "slides": weather is SLIDES, "effects": state["effects"][weather],
                    "own": state["own"][weather], "name": name.get(), "tint": state["tint"],
                    "colors": state["colors"][weather],
                    "enlarge": enlarge.get(), "finished": state["finished"][weather], "size": state["size"][weather]}
        problem, worked = guarded(lambda: save_project(
            path, settings, state["paths"][weather], state["edits"][weather]))
        if worked:
            state["unsaved"] = False
        tell(problem if not worked else say(
            "Saved {} in full quality. Open or drop it here to continue later.", os.path.basename(path)),
             good if worked else bad)

    def remove_backgrounds():
        """Remove the background of all images, or bring it back."""
        weather = state["weather"]
        chosen, edits = digits_only(state["paths"][weather]), state["edits"][weather]
        remove = not all(edits.get(key, NO_EDIT)["remove"] for key in chosen)
        remember()
        tell(say("Working ..."))
        root.update_idletasks()
        for key in chosen:
            edits[key] = dict(edits.get(key, NO_EDIT), remove=remove, inside=not weather)
        refresh(say("Click an image to correct its background.") if remove else say("The background is back."))

    def swap(one, two):
        """Swap two fields, one of them can be empty."""
        weather = state["weather"]
        remember()
        for entries in (state["paths"][weather], state["edits"][weather], state["own"][weather]):
            first, second = entries.pop(one, None), entries.pop(two, None)
            entries.update({key: value for key, value in ((one, second), (two, first)) if value is not None})
        refresh()

    def forget(key, image=True):
        """Remove an image, or only its changes."""
        remember()
        for entries in (state["edits"], state["own"]):
            entries[state["weather"]].pop(key, None)
        if image:
            state["paths"][state["weather"]].pop(key, None)
        refresh()

    def paste(_=None):
        """Take an image from the clipboard."""
        if root.focus_get() is entry or root.grab_current():
            return
        try:
            from PIL import ImageGrab
            image = ImageGrab.grabclipboard()
        except (ImportError, OSError, ValueError, NotImplementedError, subprocess.SubprocessError):
            image = None
        if isinstance(image, list) and image:
            open_paths(image)
        elif isinstance(image, Image.Image):
            weather = state["weather"]
            names = names_of(weather)
            slot = next((key for key in names if key not in state["paths"][weather]), None)
            path = os.path.join(temporary_folder(), "clipboard.png")
            image.save(path)
            if slot:
                put_images({slot: path}, None, "my_weather" if weather else "my_face")
            else:
                tell(say("All fields are full. Remove an image first."), bad)
        else:
            tell(say("There is no image in the clipboard."), bad)

    def dropped(data, x, y, *_):
        """Something was dropped on the window."""
        files = [path for path in root.tk.splitlist(data) if os.path.exists(path)]

        def act():
            if root.grab_current() or state["busy"]:
                return
            if files:
                open_paths(files, slot_at(int(x), int(y)))
            else:
                tell(say("Only files can be dropped here. Save the image first."), bad)

        root.after(20, act)         # let the other program finish first
        return "copy"

    def slot_at(x, y):
        """The field at a position on the screen."""
        for key, (label, caption) in slots.items():
            left, top = label.winfo_rootx(), label.winfo_rooty()
            if left <= x < left + label.winfo_width() and top <= y < caption.winfo_rooty() + caption.winfo_height():
                return key
        return None

    def close_window():
        if state["busy"]:
            return
        changed = any(any(state[part].values()) for part in ("edits", "effects", "own"))
        if wishes["ask"] and state["unsaved"] and changed:
            answer = root.grab_current() is None and ask(
                root, say("Save your changes as a project before closing?"), (say("Save project"), "save"),
                (say("Close without saving"), "close"), (say("Cancel"), None))
            if answer == "save":
                store_project()
            if not answer or answer == "save" and state["unsaved"]:
                return
        root.destroy()

    def use(folder, title, matched, weather=False, notes="", finished=False, keep=False):
        """Show a new set of images. With keep the background stays, if there is one."""
        remember()
        old, old_edits, size = state["paths"][weather], state["edits"][weather], state["size"][weather]
        keep = keep and BACKGROUND in old and BACKGROUND not in matched
        state["names"][state["weather"]] = name.get()
        state.update(folder=folder, weather=weather)
        state["paths"][weather] = matched
        state["edits"][weather], state["own"][weather] = {}, {}
        state["size"][weather] = 90 if BACKGROUND in matched else 100
        if keep:
            matched[BACKGROUND] = old[BACKGROUND]
            state["size"][weather] = size
            if BACKGROUND in old_edits:
                state["edits"][weather][BACKGROUND] = old_edits[BACKGROUND]
        state["effects"][weather] = start_effects
        clear_for_background()
        state["colors"][weather] = options.colors or wishes["quality"]
        state["finished"][weather] = finished
        state["archive"][weather] = None
        state["tint"] = options.tint[0] if options.tint else None
        # A finished face stays as it is
        enlarge.set(not finished and (wishes["enlarge"] if options.enlarge is None else options.enlarge))
        name.set(options.name or title)
        refresh(notes)

    def use_font(path):
        made = []
        problem, worked = guarded(lambda: made.append(font_face(path)))
        if not worked:
            return tell(problem, bad)
        title, images = made[0]
        folder = state["folder"] or own_folder()
        return use(folder, face_name(title), match_images(images, DIGITS + EXTRAS), keep=True)

    def ask_desktop(command):
        """Run a dialog of the desktop without freezing the window. Returns its lines, None if it fails."""
        state["busy"] = True
        try:
            dialog = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            while dialog.poll() is None:
                root.update()
                time.sleep(0.02)
            return [row for row in os.fsdecode(dialog.stdout.read()).splitlines() if row]
        except OSError:
            return None
        finally:
            state["busy"] = False

    def choose(kind, parent=root):
        """Show a file dialog, returns a list of paths."""
        start = state["folder"] or os.getcwd()
        if kind == "font":
            start = next(filter(os.path.isdir, font_folders()), start)
        command = pick_on_linux(start, kind) if sys.platform.startswith("linux") else None
        chosen = ask_desktop(command) if command else None
        if chosen is not None:
            return chosen
        if kind == "folder":
            chosen = filedialog.askdirectory(initialdir=start, parent=parent)
            return [chosen] if chosen else []
        title, extensions = FILE_KINDS[kind]
        return list(filedialog.askopenfilenames(
            initialdir=start, parent=parent, filetypes=[
                (say(title), patterns_for(extensions)), (say("All files"), "*")]))

    def save_as(title, parent=root):
        """Ask where to save a file, returns its path."""
        start, ending = target_folder(), os.path.splitext(title)[1]
        command = pick_on_linux(start, "save", title) if sys.platform.startswith("linux") else None
        chosen = ask_desktop(command) if command else None
        if chosen is None:
            chosen = [filedialog.asksaveasfilename(initialdir=start, initialfile=title, parent=parent,
                                                   filetypes=[(say(SAVE_KINDS[ending]), "*" + ending)])]
        return chosen[0] if chosen else None

    def settle(window):
        """Some window managers take their border off the size of a new window, so its right and bottom get cut."""
        def check():
            if window.winfo_exists() and window.winfo_ismapped() and (
                    window.winfo_width() < window.winfo_reqwidth() or window.winfo_height() < window.winfo_reqheight()):
                window.geometry("")         # back to the size of what is in it

        for wait in (50, 200, 600):
            window.after(wait, check)

    def new_window(title, close):
        """A window that belongs to the main window, still hidden."""
        window = tk.Toplevel(root, bg=back)
        window.withdraw()
        window.title(title)
        window.transient(root)
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", lambda: None if state["busy"] else close())
        window.bind("<Escape>", lambda _: None if state["busy"] else close())
        return window

    def show_window(window, parent=root):
        """Show a window in front of the main window, or another one, and wait for it."""
        window.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - window.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - window.winfo_reqheight()) // 2
        x = min(x, root.winfo_screenwidth() - window.winfo_reqwidth())
        y = min(y, root.winfo_screenheight() - window.winfo_reqheight() - px(60))
        window.geometry(f"+{max(0, x)}+{max(0, y)}")
        window.deiconify()
        window.wait_visibility()
        window.grab_set()
        settle(window)

    def ask(parent, message, *answers):
        """Ask something in the look of the program. Every answer is (text, result), the first is the large button.

        Returns the result, None if the window was closed.
        """
        found = []

        def close(result=None):
            found.append(result)
            window.grab_release()
            window.destroy()

        window = new_window("Tubesmith", close)
        window.transient(parent)
        tk.Label(window, text=message, bg=back, fg=text, font=style(14), justify="left", wraplength=px(420)).pack(
            anchor="w", padx=px(24), pady=(px(22), px(18)))
        row = tk.Frame(window, bg=back)
        row.pack(fill="x", padx=px(24), pady=(0, px(20)))
        for number, (label, result) in enumerate(answers):
            button = Button(row, label, lambda result=result: close(result), 84, 38, primary=not number)
            button.pack(side="right", padx=(px(8), 0))
        show_window(window, parent)
        window.focus_set()
        window.wait_window()
        if parent is not root and parent.winfo_exists():
            parent.grab_set()
            parent.focus_set()
        return found[0] if found else None

    def choose_and_split():
        chosen = choose("image")
        if chosen:
            split_image(chosen[0])

    def choose_and_open(kind):
        chosen = choose(kind)
        if chosen:
            open_paths(chosen)

    def choose_slot(key):
        chosen = choose("image")
        if chosen:
            add_images(chosen, key)

    def set_tint(tint):
        """Color the face. Every click on the colorful field makes a new mix."""
        remember()
        state["tint"] = random_tint() if tint == "colored" else tint
        refresh(say("Click again for other colors.") if tint == "colored" else "")

    def pick_color(start, parent=root):
        """Ask for a color, returns it as #rrggbb or None."""
        kde = shutil.which("kdialog") if sys.platform.startswith("linux") else None
        chosen = ask_desktop([kde, "--getcolor", "--default", start]) if kde else None
        if chosen is None:
            chosen = [colorchooser.askcolor(start, parent=parent)[1]]
        return chosen[0].lower()[:7] if chosen and chosen[0] else None

    def own_color():
        chosen = pick_color(state["tint"] if state["tint"] and state["tint"].startswith("#") else
                            "#%02x%02x%02x" % TINTS.get(state["tint"], TINTS["white"]))
        if chosen:
            set_tint(chosen)

    def choose_font():
        """A list of all installed fonts with a preview."""
        tell(say("Looking for fonts ..."))
        root.update_idletasks()
        fonts = state.setdefault("fonts", None) or installed_fonts()
        state["fonts"] = fonts
        refresh()
        window = tk.Toplevel(root, bg=back)
        window.withdraw()
        window.title(say("Choose a font"))
        window.transient(root)
        window.resizable(False, False)
        search, matching = tk.StringVar(), []

        def show_list(*_):
            matching[:] = [title for title in fonts if search.get().lower().strip() in title.lower()]
            names.delete(0, "end")
            names.insert("end", *matching)
            if matching:
                names.selection_set(0)
            show_font()

        def selected():
            return fonts[matching[names.curselection()[0]]] if names.curselection() else None

        def show_font(_=None):
            size = (px(400), px(300))
            screen, path, problem = Image.new("RGB", size, BLACK), selected(), ""
            if path:
                try:
                    images = draw_font(path)
                    images = crop_borders({digit: images[digit] for digit in DIGITS})
                    cell = (size[0] // 5, size[1] // 2)
                    for number, image in enumerate(images.values()):
                        factor = min((cell[0] - px(14)) / image.width, (cell[1] - px(20)) / image.height)
                        small = image.resize((max(1, int(image.width * factor)), max(1, int(image.height * factor))),
                                             Image.Resampling.LANCZOS)
                        screen.paste(small, (number % 5 * cell[0] + (cell[0] - small.width) // 2,
                                             number // 5 * cell[1] + (cell[1] - small.height) // 2))
                except FaceError as error:
                    path, problem = None, str(error)
            pictures["font"] = photo(screen)
            sample.configure(image=pictures["font"], text=problem)
            accept.show(enabled=bool(path))

        def done(path):
            window.destroy()
            use_font(path)

        def from_file():
            chosen = choose("font", window)
            if chosen:
                done(chosen[0])

        tk.Label(window, text=say("Choose a font"), bg=back, fg=text, font=style(20, True)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=px(20), pady=(px(16), px(8)))
        field_box = tk.Frame(window, bg=field)
        field_box.grid(row=1, column=0, sticky="ew", padx=(px(20), px(12)))
        tk.Label(field_box, text=say("Search"), bg=field, fg=muted, font=style(13)).pack(side="left", padx=(px(10), 0))
        find = tk.Entry(field_box, textvariable=search, bg=field, fg=text, insertbackground=text, relief="flat",
                        bd=0, highlightthickness=0, font=style(14), width=22)
        find.pack(side="left", fill="x", expand=True, padx=px(10), pady=px(8))
        list_box = tk.Frame(window, bg=card)
        list_box.grid(row=2, column=0, sticky="nsew", padx=(px(20), px(12)), pady=(px(8), 0))
        names = tk.Listbox(list_box, bg=card, fg=text, font=style(13), bd=0, highlightthickness=0, relief="flat",
                           selectbackground=accent, selectforeground=dark, activestyle="none", height=14,
                           exportselection=False)
        names.pack(fill="x", padx=px(8), pady=px(6))
        sample = tk.Label(window, bg="#000000", fg=bad, bd=0, compound="center", font=style(13), wraplength=px(360))
        sample.grid(row=1, column=1, rowspan=2, sticky="n", padx=(0, px(20)))
        row = tk.Frame(window, bg=back)
        row.grid(row=3, column=0, columnspan=2, sticky="e", padx=px(20), pady=px(16))
        Button(row, "Choose a font file", from_file, 160, 40).pack(side="left", padx=px(8))
        accept = Button(row, "Use this font", lambda: done(selected()), 150, 40, primary=True, size=14)
        accept.pack(side="left")
        names.bind("<<ListboxSelect>>", show_font)
        names.bind("<Double-Button-1>", lambda _: accept.enabled and done(selected()))
        for key, step in (("<Down>", 1), ("<Up>", -1)):
            find.bind(key, lambda _, step=step: move(step))
        find.bind("<Return>", lambda _: accept.enabled and done(selected()))
        window.bind("<Escape>", lambda _: window.destroy())

        def move(step):
            if matching:
                position = (names.curselection() or (0,))[0] + step
                position = min(max(position, 0), len(matching) - 1)
                names.selection_clear(0, "end")
                names.selection_set(position)
                names.see(position)
                show_font()

        search.trace_add("write", show_list)
        show_list()
        show_window(window)
        find.focus_set()

    def set_colors(number):
        remember()
        state["colors"][state["weather"]] = number
        refresh()

    def toggle_enlarge():
        remember()
        enlarge.set(not enlarge.get())
        refresh()

    def create_face(tints=None):
        tell(say("Working ..."))
        root.update_idletasks()
        made, weather = [], state["weather"]
        wanted = name.get().strip() or os.path.basename(state["folder"])
        folder = target_folder()

        def action():
            for tint in tints or [state["tint"] if weather is False else None]:
                images = state["images"] if weather is not False else tint_images(state["images"], tint)
                made.append(make_face(folder, images, tinted_name(wanted, tint), state["used"], enlarge.get(),
                                      *extra_values(), least=least_bits()))

        message, worked = guarded(action)
        if not worked:
            return tell(message, bad)
        state.update(target=made[0], unsaved=False)
        if tints:
            result = say("Saved {} files, one per color.", len(made))
        else:
            result = say("Saved {}, {:.1f} KB.", os.path.basename(made[0]), os.path.getsize(made[0]) / 1024)
        advice = say("Upload it in the web interface of the clock as weather icons." if weather else
                     "Upload it in the web interface of the clock as a slide show." if weather is SLIDES else
                     "Upload them in the web interface of the clock as clock faces." if tints else
                     "Upload it in the web interface of the clock as a clock face.")
        tell(result + "\n" + advice, good)
        return reveal.grid()

    def all_tints():
        """The six colors, with the mix that was chosen."""
        mix = state["tint"] if state["tint"] and state["tint"].startswith("random:") else "colored"
        return [*TINTS, mix]

    def choose_create():
        """The menu at the arrow of the large button."""
        menu, weather = make_menu(), state["weather"]
        if weather is False:
            menu.add_command(label=say("Create 1 clock face, as shown"), command=create_face)
            menu.add_command(label=say("Create 6 clock faces, one in every color"),
                             command=lambda: create_face(all_tints()))
            menu.add_separator()
        menu.add_command(label=say("Save the images as PNG, with all colors"), command=save_images)
        menu.add_command(label=say("Save a preview as GIF or PNG"), command=preview_window)
        menu.update_idletasks()
        menu.tk_popup(create_more.winfo_rootx() + create_more.winfo_width() - menu.winfo_reqwidth(),
                      create_more.winfo_rooty() - menu.winfo_reqheight() - px(4))

    def least_bits():
        return 2 if wishes["small"] else 4

    def checked_archive(path):
        return check_archive(path, state["weather"] is SLIDES, least_bits())

    def check_file():
        """Check the opened file, or ask for one."""
        path = state["archive"][state["weather"]]
        chosen = [path] if path and os.path.isfile(path) else choose("archive")
        if chosen:
            check_button.show(marked=False)
            show_report(os.path.abspath(chosen[0]))

    def show_report(path, saved=False):
        """Show if the clock can use a file, and what could be better."""
        before = status.cget("text"), status.cget("fg")
        tell(say("Checking the file ..."))
        root.update_idletasks()
        found = []
        problem, worked = guarded(lambda: found.append(checked_archive(path)))
        if not worked:
            return tell(problem, bad)
        tell(*before)
        result = found[0]
        levels = [level for level, _ in result["notes"]]
        window = tk.Toplevel(root, bg=back)
        window.withdraw()
        window.title(say("Check file"))
        window.transient(root)
        window.resizable(False, False)
        body = tk.Frame(window, bg=back, padx=px(24), pady=px(18))
        body.pack()

        def write(message, size, color, space, strong=False):
            tk.Label(body, text=message, bg=back, fg=color, font=style(size, strong), justify="left",
                     wraplength=px(500)).pack(anchor="w", pady=(px(space), 0))

        write(say("Saved as {}", os.path.basename(path)) if saved else os.path.basename(path), 13, muted, 0)
        write(verdict(result), 18, bad if BAD in levels else accent if POOR in levels else good, 4, True)
        if result["sizes"]:
            write(say("{}, {} KB on the clock and {} KB more while in use", say(upper_first(result["kind"])),
                      *result["sizes"]), 13, text, 4)
        for level, message in result["notes"]:
            row = tk.Frame(body, bg=back)
            row.pack(anchor="w", pady=(px(10), 0))
            tk.Label(row, text=say(upper_first(level)), bg=back, width=9, anchor="nw", font=style(12, True),
                     fg={BAD: bad, POOR: accent, TIP: muted}[level]).pack(side="left", anchor="n")
            tk.Label(row, text=message, bg=back, fg=text if level != TIP else muted, font=style(13), justify="left",
                     wraplength=px(420)).pack(side="left")
        if result["better"]:
            write(say("The improved copy looks the same and is saved next to this file. This file stays as it is."),
                  12, muted, 14)

        def then(action):
            window.grab_release()
            window.destroy()
            action()

        def improve():
            made = []
            message, done = guarded(lambda: made.append(save_better(result)))
            if done:
                show_report(made[0], True)
            else:
                tell(message, bad)

        def another():
            chosen = choose("archive")
            if chosen:
                show_report(os.path.abspath(chosen[0]))

        row = tk.Frame(body, bg=back)
        row.pack(fill="x", pady=(px(20), 0))
        Button(row, "Close", lambda: then(root.focus_set), 76, 38, not result["better"]).pack(side="right")
        if result["better"]:
            Button(row, "Save improved copy", lambda: then(improve), 168, 38, True).pack(side="right", padx=px(8))
        Button(row, "Check another file", lambda: then(another), 150, 38).pack(side="left", padx=(0, px(60)))
        window.bind("<Escape>", lambda _: then(root.focus_set))
        window.protocol("WM_DELETE_WINDOW", lambda: then(root.focus_set))
        show_window(window)
        return window.focus_set()

    def open_target():
        folder = os.path.dirname(state["target"])
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            tell(str(error), bad)

    # ---- The editor for a single image ----

    def edit_image(first):
        """Place, cut out and correct one image after the other. Nothing changes before a click on Done."""
        weather = state["weather"]
        paths = state["paths"][weather]
        keys = [key for key in names_of(weather) + [BACKGROUND] if key in paths]
        size = (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)
        area = (px(520), px(640))
        ratio = min(px(400) / size[0], px(570) / size[1])       # screen pixels per pixel of the display
        corner = (area[0] - round(size[0] * ratio)) // 2, (area[1] - round(size[1] * ratio)) // 2
        frame = corner + (area[0] - corner[0], area[1] - corner[1])
        work = {"key": first, "edits": dict(state["edits"][weather]), "undo": [], "redo": [], "tool": "move",
                "brush": 14, "shape": False, "drag": None, "job": None, "last": None, "quick": False,
                "guides": (False, False)}
        before = dict(work["edits"])
        caches = {}

        def edit():
            return work["edits"].get(work["key"], NO_EDIT)

        def source():
            return get_source(paths[work["key"]])

        def cut(key=None):
            key = key or work["key"]
            return cut_out(get_source(paths[key]), work["edits"].get(key, NO_EDIT), caches.setdefault(key, {}))

        def automatic(key=None):
            """The size and position an image gets if nobody changes it."""
            key = key or work["key"]
            values = work["edits"].get(key, NO_EDIT)
            if key == BACKGROUND or weather is SLIDES:
                return cover(source() if key == BACKGROUND else cut(key), values, weather)
            free = {other: prepare(other, paths[other], work["edits"].get(other, NO_EDIT), weather)
                    for other in keys if other == key or other != BACKGROUND
                    and not work["edits"].get(other, NO_EDIT)["placed"]}
            if values["placed"]:
                free[key] = prepare(key, paths[key], dict(values, placed=False), weather)
            images = {other: found[0] for other, found in free.items()}
            boxes = {other: found[1] for other, found in free.items()}
            image, box = images[key], boxes[key]
            if weather:
                box = box or (0, 0) + image.size
                factor = icon_factor({other: images[other].crop(boxes[other] or (0, 0, 1, 1)) for other in images},
                                     enlarge.get())[0]
            else:
                if not box:
                    return fitted(False)
                cropped = crop_borders(images, boxes)
                same = [boxes[other] for other in images if boxes[other] and images[other].size == image.size]
                box = (min(b[0] for b in same), min(b[1] for b in same), max(b[2] for b in same),
                       max(b[3] for b in same))
                factor = min(common_factor(cropped, enlarge.get()), fit(cropped[key]))
            factor *= state["size"][weather] / 100
            return {"placed": True, "zoom": factor, "x": (image.width - box[0] - box[2]) / 2 * factor,
                    "y": (image.height - box[1] - box[3]) / 2 * factor}

        def fitted(fill):
            """Size and position that show everything, or fill the display."""
            if work["key"] == BACKGROUND and fill:
                return cover(source(), edit(), weather)
            return place(cut(), edit(), weather, fill, covered(work["key"]))

        def placement():
            """The edit with the size and position that are visible right now."""
            values = edit()
            if values["placed"]:
                return values
            if work["last"] is None or work["last"][0] is not values or work["last"][1] != work["key"]:
                work["last"] = values, work["key"], dict(values, **automatic())
            return work["last"][2]

        def snapshot():
            work["undo"] = work["undo"][-99:] + [(work["key"], dict(work["edits"]))]
            work["redo"] = []

        def change(begin=True, **values):
            """Change the edit. With begin it is a new step for Undo."""
            if begin:
                snapshot()
            work["edits"][work["key"]] = dict(edit(), **values)
            draw_soon()

        def move_to(begin=True, **values):
            now = placement()
            change(begin, **dict({key: now[key] for key in ("zoom", "x", "y")}, placed=True, **values))

        def undo(back=True):
            here, there = ("undo", "redo") if back else ("redo", "undo")
            if work[here] and not work["drag"]:
                work[there].append((work["key"], dict(work["edits"])))
                work["key"], work["edits"] = work[here].pop()
                draw_soon()

        # ---- Drawing ----

        def draw_soon(quick=False):
            work["quick"] = quick
            if work["job"] is None:
                work["job"] = window.after(1, draw)

        def draw():
            work["job"] = None
            values = placement()
            image = adjust(view(cut(), values, area, ratio, True), values)
            screen = Image.new("RGBA", area, BLACK + (255,))
            if values["fill"]:
                screen.paste(ImageColor.getrgb(values["fill"]), (0, 0) + area)
            elif weather:
                screen.paste(checker, (0, 0))
            if covered(work["key"]) and not values["fill"]:
                own, effects = state["own"][weather].get(work["key"]), state["effects"][weather]
                effects = effects_for(own, effects) if own else effects
                behind = behind_image(effects["background"], size) if "background" in effects else prepare(
                    BACKGROUND, paths[BACKGROUND], work["edits"].get(BACKGROUND, NO_EDIT), weather)[0]
                screen.paste(behind.resize((frame[2] - frame[0], frame[3] - frame[1])), corner)
            screen.alpha_composite(image)
            screen = screen.convert("RGB")
            shaded = Image.blend(screen, Image.new("RGB", area, back), 0.78)
            shaded.paste(screen.crop(frame), corner)
            pictures["editor"] = photo(shaded)
            board.itemconfigure(picture, image=pictures["editor"])
            for guide, shown in zip(guides, work["guides"]):
                board.itemconfigure(guide, state="normal" if shown else "hidden")
            if not work["quick"]:
                show_values(values)

        def show_values(values):
            title.configure(text=say("Background") if work["key"] == BACKGROUND else title_of(work["key"]))
            for name, slider in sliders.items():
                slider.show(values[name], name != "edge" or values["remove"])
            zoom_slider.show(zoom_to_slider(values["zoom"]))
            zoom_slider.itemconfigure(zoom_slider.find_all()[-1], text=f"{values['zoom'] * 100:.0f}%")
            brush_slider.show(work["brush"])
            free_button.show(chosen=not work["shape"])
            tube_button.show(chosen=work["shape"])
            for button in restore_buttons:
                button.show(enabled=values["paint"] is not None)
            for name, button in tools.items():
                button.show(chosen=name == work["tool"])
            auto_button.show(chosen=not edit()["placed"])
            mirror_button.show(chosen=values["mirror"])
            remove_button.show(chosen=values["remove"], enabled=work["key"] != BACKGROUND)
            inside_button.show(chosen=values["inside"], enabled=values["remove"])
            invert_button.show(chosen=values["invert"])
            fill_button.show(chosen=bool(values["fill"]), enabled=work["key"] != BACKGROUND)
            undo_button.show(enabled=bool(work["undo"]))
            redo_button.show(enabled=bool(work["redo"]))
            hint.configure(text=hints[work["tool"]])

        # ---- Mouse and keyboard ----

        def on_display(event):
            """The mouse position in pixels of the display, measured from its middle."""
            return (event.x - area[0] / 2) / ratio, (event.y - area[1] / 2) / ratio

        def paint_copy():
            paint = edit()["paint"]
            image = source()
            return paint.resize(image.size) if paint else Image.new("L", image.size, 128)

        def press(event, tool=None):
            board.focus_set()
            tool = tool or work["tool"]
            if state["busy"] or work["drag"]:
                return
            now, (x, y) = placement(), on_display(event)
            tool = "move" if tool == "colors" else tool
            if tool == "background":
                point = tuple(math.floor(value) for value in source_point(now, source().size, x, y))
                if all(0 <= value < side for value, side in zip(point, source().size)):
                    current = cut()
                    if current.getpixel(point)[3] >= 16:
                        paint = paint_copy()
                        paint.paste(0, mask=wand_mask(current, point, edit()["tolerance"]))
                        change(paint=paint)
                return
            work["drag"] = {"tool": tool, "start": (event.x, event.y), "from": (now["x"], now["y"]), "moved": False}
            if tool in ("erase", "restore"):
                # The size stays while painting, even if it is automatic
                snapshot()
                work["drag"].update(paint=paint_copy(), last=(x, y))
                drag(event)

        def crop_box(event):
            """The corners of the drawn box. It can have the shape of the tube."""
            left, top = work["drag"]["start"]
            x, y = event.x - left, event.y - top
            if work["shape"]:
                width = max(abs(x), abs(y) * size[0] / size[1])
                x, y = math.copysign(width, x), math.copysign(width * size[1] / size[0], y)
            return left, top, left + x, top + y

        def drag(event):
            now = work["drag"]
            if not now:
                return
            x, y = on_display(event)
            if now["tool"] == "move":
                if not now["moved"]:
                    if max(abs(event.x - now["start"][0]), abs(event.y - now["start"][1])) < 3:
                        return
                    snapshot()
                    now["moved"] = True
                x = now["from"][0] + (event.x - now["start"][0]) / ratio
                y = now["from"][1] + (event.y - now["start"][1]) / ratio
                middle = centered()
                snap = abs(x - middle["x"]) < 3, abs(y - middle["y"]) < 3
                work["guides"] = snap
                move_to(False, x=middle["x"] if snap[0] else x, y=middle["y"] if snap[1] else y)
                draw_soon(True)
            elif now["tool"] == "crop":
                board.coords(selection, *crop_box(event))
                board.itemconfigure(selection, state="normal")
            else:
                values, side = placement(), source().size
                points = [source_point(values, side, *point) for point in (now["last"], (x, y))]
                radius = work["brush"] / 2 / values["zoom"]
                value = 0 if now["tool"] == "erase" else 255
                pen = ImageDraw.Draw(now["paint"])
                pen.line([value for point in points for value in point], value, max(1, round(radius * 2)))
                for point in points:
                    pen.ellipse((point[0] - radius, point[1] - radius, point[0] + radius, point[1] + radius), value)
                now["last"] = x, y
                keep = placement()
                change(False, paint=now["paint"])
                if not edit()["placed"]:
                    work["last"] = edit(), work["key"], dict(keep, paint=now["paint"])
                draw_soon(True)
                hover(event)

        def release(event):
            box = crop_box(event) if work["drag"] else None
            now, work["drag"] = work["drag"], None
            work["guides"] = False, False
            if not now:
                return
            if now["tool"] in ("erase", "restore"):
                change(False, paint=now["paint"].copy())        # from now on it stays as it is
            elif now["tool"] == "crop":
                board.itemconfigure(selection, state="hidden")
                if min(abs(box[2] - box[0]), abs(box[3] - box[1])) >= 4:
                    values, side = placement(), source().size
                    (x1, y1), (x2, y2) = [((x - area[0] / 2) / ratio, (y - area[1] / 2) / ratio)
                                          for x, y in (box[:2], box[2:])]
                    keep = Image.new("L", side)
                    ImageDraw.Draw(keep).polygon([source_point(values, side, *point) for point in (
                        (x1, y1), (x2, y1), (x2, y2), (x1, y2))], 255)
                    paint = Image.new("L", side)
                    paint.paste(paint_copy(), mask=keep)
                    if work["shape"]:           # the part fills the tube
                        factor = size[0] / abs(x2 - x1)
                        change(paint=paint, placed=True, zoom=min(values["zoom"] * factor, ZOOMS[1]),
                               x=(values["x"] - (x1 + x2) / 2) * factor, y=(values["y"] - (y1 + y2) / 2) * factor)
                    else:
                        change(paint=paint)
            work["last"] = None
            draw_soon()

        def hover(event):
            """Show the size of the brush."""
            shown = work["tool"] in ("erase", "restore")
            radius = work["brush"] / 2 * ratio
            board.coords(ring, event.x - radius, event.y - radius, event.x + radius, event.y + radius)
            board.itemconfigure(ring, state="normal" if shown else "hidden")

        def zoom_by(factor, x=0.0, y=0.0, begin=True):
            now = placement()
            wanted = min(max(now["zoom"] * factor, ZOOMS[0]), ZOOMS[1])
            factor = wanted / now["zoom"]
            move_to(begin, zoom=wanted, x=x - (x - now["x"]) * factor, y=y - (y - now["y"]) * factor)

        def wheel(event):
            if state["busy"] or work["drag"]:
                return
            up = event.num == 4 or event.delta > 0
            moment = time.monotonic()
            # Turning the wheel once is a single step for Undo
            zoom_by(1.08 if up else 1 / 1.08, *on_display(event), begin=moment - work.get("wheel", 0) > 0.6)
            work["wheel"] = moment

        def nudge(event, x, y):
            if not work["drag"]:
                step = 10 if event.state & 1 else 1
                now = placement()
                move_to(x=now["x"] + x * step, y=now["y"] + y * step)
            return "break"

        # The zoom slider works in steps that feel even
        def zoom_to_slider(value):
            return 100 * math.log(value / ZOOMS[0]) / math.log(ZOOMS[1] / ZOOMS[0])

        def slide_zoom(value, begin):
            wanted = ZOOMS[0] * (ZOOMS[1] / ZOOMS[0]) ** (value / 100)
            zoom_by(wanted / placement()["zoom"], begin=begin)

        # ---- Buttons ----

        def centered():
            """The position that puts the visible part of the image in the middle."""
            now = placement()
            wanted = (work["key"], now["angle"], now["mirror"], now["remove"], now["tolerance"], now["edge"],
                      now["inside"], id(now["paint"]))
            if work.get("center", (None,))[0] != wanted:
                found = fitted(False)
                work["center"] = wanted, found["x"] / found["zoom"], found["y"] / found["zoom"]
            return {"x": work["center"][1] * now["zoom"], "y": work["center"][2] * now["zoom"]}

        def set_tool(tool):
            work["tool"] = tool
            board.configure(cursor={"crop": "crosshair", "background": "target", "erase": "none",
                                    "restore": "none"}.get(tool, "fleur"))
            board.itemconfigure(ring, state="hidden")
            for page in pages.values():
                page.pack_forget()
            pages[tool].pack(anchor="w", fill="x")
            draw_soon()

        def set_shape(tube_shape):
            work["shape"] = tube_shape
            draw_soon()

        def turn(degrees):
            change(angle=(edit()["angle"] + degrees + 180) % 360 - 180)

        def mirror():
            change(mirror=not edit()["mirror"], angle=-edit()["angle"] or 0.0)      # 0.0 and not -0.0

        def toggle_background():
            """Digits have holes, icons more often have white parts that should stay."""
            remove = not edit()["remove"]
            change(remove=remove, inside=not weather if remove else edit()["inside"])

        def pick_fill():
            if edit()["fill"]:
                return change(fill=None)
            chosen = pick_color("#000000", window)
            return move_to(fill=chosen) if chosen else None

        def reset():
            if work["key"] in work["edits"]:
                snapshot()
                del work["edits"][work["key"]]
                draw_soon()

        def step(by):
            if work["drag"]:
                return
            work["key"] = keys[(keys.index(work["key"]) + by) % len(keys)]
            draw_soon()

        def changed():
            return set(before) != set(work["edits"]) or any(
                not same_edit(before[key], work["edits"][key]) for key in before)

        def close(keep):
            if work["job"]:
                window.after_cancel(work["job"])
            window.grab_release()
            window.destroy()
            if keep and changed():
                remember()
                state["edits"][weather] = {key: value for key, value in work["edits"].items()
                                           if not same_edit(value, NO_EDIT)}
                refresh(say("Changes applied."))

        def ask_close(_=None):
            if state["busy"]:
                return
            answer = ask(window, say("Keep your changes?"), (say("Keep"), True), (say("Discard"), False),
                         (say("Cancel"), None)) if changed() else False
            if answer is not None:
                close(answer)

        # ---- How it looks ----

        window = tk.Toplevel(root, bg=back)
        window.withdraw()
        window.title(say("Edit image"))
        window.transient(root)
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", ask_close)
        checker = Image.new("RGBA", (2, 2), "#20242e")
        checker.putpixel((0, 0), (42, 47, 60, 255))
        checker.putpixel((1, 1), (42, 47, 60, 255))
        checker = checker.resize((px(20), px(20)), Image.Resampling.NEAREST)
        tiles = Image.new("RGBA", area)
        for left in range(0, area[0], checker.width):
            for top in range(0, area[1], checker.height):
                tiles.paste(checker, (left, top))
        checker = tiles

        board = tk.Canvas(window, width=area[0], height=area[1], bg=back, bd=0, highlightthickness=0, cursor="fleur",
                          takefocus=1)
        board.grid(row=0, column=0)
        picture = board.create_image(0, 0, anchor="nw")
        board.create_rectangle(frame[0] - 1, frame[1] - 1, frame[2], frame[3], outline=muted)
        guides = [board.create_line(area[0] // 2, frame[1], area[0] // 2, frame[3], fill=accent, state="hidden"),
                  board.create_line(frame[0], area[1] // 2, frame[2], area[1] // 2, fill=accent, state="hidden")]
        selection = board.create_rectangle(0, 0, 0, 0, outline=accent, dash=(5, 4), width=px(2), state="hidden")
        ring = board.create_oval(0, 0, 0, 0, outline=accent, width=px(1.5), state="hidden")

        panel = tk.Frame(window, bg=card, padx=px(18), pady=px(12))
        panel.grid(row=0, column=1, sticky="ns")

        def section(parent, label):
            tk.Label(parent, text=label, bg=card, fg=text, font=style(13, True)).pack(
                anchor="w", pady=(px(14), px(5)))

        def row_of(parent, *buttons):
            """A row of buttons with (label, command, width)."""
            row = tk.Frame(parent, bg=card)
            row.pack(anchor="w", pady=px(3))
            result = []
            for label, command, width in buttons:
                result.append(Button(row, label, command, width, 29, size=12))
                result[-1].pack(side="left", padx=(0, px(6)))
            return result

        def slider(parent, label, name, unit=""):
            def moved(value, begin):
                change(begin, **{name: value})

            sliders[name] = Slider(parent, label, *SLIDER_RANGES[name], NO_EDIT[name], moved, unit)
            sliders[name].pack(anchor="w", pady=px(2))

        def set_brush(value, _):
            work["brush"] = value

        def restore_all():
            """Bring back what was cut away or erased. After cutting the whole image fits in again."""
            change(paint=None, placed=edit()["placed"] and work["tool"] != "crop")

        sliders, tools, pages = {}, {}, {}
        head = tk.Frame(panel, bg=card)
        head.pack(fill="x")
        title = tk.Label(head, bg=card, fg=text, font=style(18, True))
        title.pack(side="left")
        for label, by in (("\u203a", 1), ("\u2039", -1)):
            Button(head, label, lambda by=by: step(by), 34, 29, size=16).pack(side="right", padx=(px(6), 0))

        # Below the tools are only the settings of the chosen one
        section(panel, say("Tools"))
        for names in ((("move", say("Move")), ("crop", say("Crop")), ("background", say("Background"))),
                      (("erase", say("Eraser")), ("restore", say("Restore")), ("colors", say("Colors")))):
            tools.update(zip((key for key, _ in names), row_of(
                panel, *((label, lambda key=key: set_tool(key), 96) for key, label in names))))
        tk.Frame(panel, bg=line, height=px(1), width=px(300)).pack(fill="x", pady=(px(14), 0))
        for name in ("move", "crop", "background", "erase", "colors"):
            pages[name] = tk.Frame(panel, bg=card)
        pages["restore"] = pages["erase"]
        hints = {"move": say("Drag to move, turn the mouse wheel to zoom. The bright area is what the tube shows."),
                 "crop": say("Draw a box around the part you want to keep."),
                 "background": say("Remove background finds it by itself. Or click a color in the image to remove it."),
                 "erase": say("Paint over the parts you want to remove. Drag with the right mouse button to move."),
                 "restore": say("Paint to bring removed parts back. Drag with the right mouse button to move."),
                 "colors": say("A double click on a slider sets it back.")}

        page = pages["move"]
        section(page, say("Size and position"))
        auto_button = row_of(
            page, (say("Automatic"), lambda: change(placed=False), 78),
            (say("Fit"), lambda: change(**fitted(False)), 48),
            (say("Fill"), lambda: change(**fitted(True)), 48),
            (say("Center"), lambda: move_to(**centered()), 64))[0]
        zoom_slider = Slider(page, say("Zoom"), 0, 100, zoom_to_slider(1), slide_zoom)
        zoom_slider.pack(anchor="w", pady=px(2))
        section(page, say("Turn"))
        slider(page, say("Rotate"), "angle", "\u00b0")
        mirror_button = row_of(page, (say("Left 90\u00b0"), lambda: turn(-90), 78),
                               (say("Right 90\u00b0"), lambda: turn(90), 78), (say("Mirror"), mirror, 78))[2]

        page = pages["crop"]
        section(page, say("Shape of the box"))
        free_button, tube_button = row_of(
            page, (say("Free"), lambda: set_shape(False), 78),
            (say("Square, fills the icon" if weather else "Like the tube, fills it"), lambda: set_shape(True), 160))
        restore_buttons = row_of(page, (say("Show everything again"), restore_all, 160))

        page = pages["background"]
        section(page, say("Background"))
        remove_button, inside_button = row_of(
            page, (say("Remove background"), toggle_background, 150),
            (say("Also in holes"), lambda: change(inside=not edit()["inside"]), 110))
        slider(page, say("Tolerance"), "tolerance", "%")
        slider(page, say("Trim edge"), "edge")
        section(page, say("New background"))
        fill_button, = row_of(page, (say("Background color"), pick_fill, 150))

        page = pages["erase"]
        section(page, say("Brush"))
        brush_slider = Slider(page, say("Brush size"), 1, 80, 14, set_brush)
        brush_slider.pack(anchor="w", pady=px(2))
        restore_buttons += row_of(page, (say("Bring everything back"), restore_all, 160))

        page = pages["colors"]
        section(page, say("Colors"))
        slider(page, say("Brightness"), "brightness")
        slider(page, say("Contrast"), "contrast")
        slider(page, say("Saturation"), "saturation")
        slider(page, say("Darken black"), "black")
        invert_button, = row_of(page, (say("Invert"), lambda: change(invert=not edit()["invert"]), 78))

        bottom = tk.Frame(window, bg=back)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", padx=px(16), pady=px(12))
        undo_button = Button(bottom, "Undo", undo, 64, 38)
        redo_button = Button(bottom, "Redo", lambda: undo(False), 64, 38)
        for button in (undo_button, redo_button, Button(bottom, "Reset", reset, 64, 38)):
            button.pack(side="left", padx=(0, px(6)))
        hint = tk.Label(bottom, bg=back, fg=muted, font=style(12), justify="left", anchor="w", wraplength=px(400))
        hint.pack(side="left", padx=px(8))
        Button(bottom, "Done", lambda: close(True), 96, 38, primary=True, size=14).pack(side="right")
        Button(bottom, "Cancel", lambda: close(False), 76, 38).pack(side="right", padx=px(8))

        board.bind("<Button-1>", press)
        board.bind("<B1-Motion>", drag)
        board.bind("<ButtonRelease-1>", release)
        for number in (2, 3):
            board.bind(f"<Button-{number}>", lambda event: press(event, "move"))
            board.bind(f"<B{number}-Motion>", drag)
            board.bind(f"<ButtonRelease-{number}>", release)
        board.bind("<Motion>", hover)
        board.bind("<Leave>", lambda _: board.itemconfigure(ring, state="hidden"))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            board.bind(event, wheel)
        for event, x, y in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            window.bind(f"<{event}>", lambda event, x=x, y=y: nudge(event, x, y))
        window.bind("<Control-z>", lambda _: undo())
        window.bind("<Control-y>", lambda _: undo(False))
        window.bind("<Control-Z>", lambda _: undo(False))
        window.bind("<Prior>", lambda _: step(-1))
        window.bind("<Next>", lambda _: step(1))
        window.bind("<Escape>", ask_close)
        set_tool("move")
        draw()
        show_window(window)
        board.focus_set()

    # ---- Effects, for all images together and for single ones ----

    def effect_window(only=None):
        """Choose effects and see them at once. Nothing changes before a click on Done.

        With only it opens for this single image. The effects in work are always the ones that are being edited.
        """
        weather = state["weather"]
        work = {"effects": dict(state["effects"][weather]), "chosen": None, "job": None, "rooms": {},
                "undo": [], "key": None, "all": dict(state["effects"][weather]), "own": dict(state["own"][weather]),
                "single": False, "edits": state["edits"][weather], "clear": None}
        pictures_there = {None: (state["images"], state["edits"][weather])}     # the images for every choice
        work["chosen"] = next(iter(work["effects"]), None)
        source = {}

        def load_images():
            """Images with a background have to be transparent. That changes with the effects."""
            clear = frozenset(key for key in digits_only(state["paths"][weather])
                              if covered(key, work["all"], work["own"]))
            before = {key for key in digits_only(state["paths"][weather]) if covered(key)}
            clear = None if clear == before else clear
            if clear not in pictures_there:
                edits = cleared(state["edits"][weather], clear)
                pictures_there[clear] = prepare_all(edits, clear)[0], edits
            if source and clear == work["clear"]:
                return
            images, work["edits"] = pictures_there[clear]
            work["clear"] = clear
            source.clear()
            source.update(images if weather is not False else tint_images(images, state["tint"]))

        load_images()
        keys = [key for key in names_of(weather) if key in state["paths"][weather] and (
            key == only or visible_box(source[key]))] or [key for key in source if key in state["paths"][weather]]
        work["key"] = only or next((key for key in ("8", "01d") if key in keys and weather is not SLIDES), keys[0])
        display = (WEATHER_BOX, WEATHER_BOX) if weather else (WIDTH, HEIGHT)

        def effects_of(key):
            """All effects of an image together."""
            return effects_for(work["own"][key], work["all"]) if key in work["own"] else work["all"]

        def picture_of(key, effects, together=False):
            """One image with effects, before its colors are reduced. This is fast enough while a slider moves.

            With together it gets the size that fits the effects of all images, like on the clock.
            """
            every = [effects_of(other) for other in keys] if together and weather is not SLIDES else [effects]
            tightest = min(every, key=lambda found: effect_room(found, weather is SLIDES))
            load_images()
            room = effect_room(tightest, weather is SLIDES), work["clear"]
            if room not in work["rooms"]:
                if len(work["rooms"]) > 40:
                    work["rooms"].clear()
                work["rooms"][room] = arrange(source, enlarge.get(), state["fixed"], state["size"][weather] / 100,
                                              dict.fromkeys(source, tightest), weather is SLIDES)
            image = with_effects(work["rooms"][room][key], effects, display, state["background"], weather is SLIDES)
            return on_screen(image, display)

        def show():
            work["job"] = None
            image = picture_of(work["key"], effects_of(work["key"]), True)
            factor = min(screen_size[0] / image.width, screen_size[1] / image.height)
            image = image.resize((round(image.width * factor), round(image.height * factor)),
                                 Image.Resampling.LANCZOS)
            pictures["effect"] = photo(on_screen(image, screen_size))
            sample.configure(image=pictures["effect"])
            image_title.configure(text=title_of(work["key"]))
            own_note.configure(text=say("has own effects") if work["key"] in work["own"] and not work["single"] else "")

        def moment():
            """Everything that Undo brings back."""
            return {key: dict(work[key]) if key == "own" else work[key]
                    for key in ("all", "own", "single", "key", "chosen")}

        def begin_step():
            work["undo"] = work["undo"][-99:] + [moment()]

        def load_effects():
            """Get the effects that are edited now: those of all images, or of the visible one."""
            own = work["own"].get(work["key"], {"effects": {}})
            work["effects"] = own["effects"] if work["single"] else work["all"]
            if work["chosen"] not in work["effects"]:
                work["chosen"] = next(iter(work["effects"]), None)

        def keep_effects(effects, with_all=None):
            """Put changed effects where they belong. An image without own ones is like all the others."""
            work["effects"] = effects = clean_effects(effects)
            if not work["single"]:
                work["all"] = effects
                return
            if with_all is None:
                with_all = work["own"].get(work["key"], {"all": True})["all"]
            work["own"].pop(work["key"], None)
            if effects or not with_all:
                work["own"][work["key"]] = {"effects": effects, "all": with_all}

        def choose_scope(single):
            work["single"] = single
            load_effects()
            show_all()
            show_soon()

        def switch_all():
            """Show the effects of all images on this one as well, or only its own."""
            begin_step()
            keep_effects(work["effects"], not work["own"].get(work["key"], {"all": True})["all"])
            show_all()
            show_soon()

        def show_soon():
            if work["job"] is None:
                work["job"] = window.after(1, show)

        def change(effects, chosen, again=True):
            """Use other effects. With again also the settings next to the preview are built again."""
            if again:
                begin_step()
            keep_effects(effects)
            work["chosen"] = chosen
            if again:
                show_all()
            show_soon()

        def undo_step():
            if work["undo"]:
                work.update(work["undo"].pop())
                load_effects()
                show_all()
                show_soon()

        def click_effect(name):
            """The first click adds an effect, later ones show its settings."""
            effects = work["effects"]
            if name in effects:
                work["chosen"] = name
                return show_all()
            return change(dict(effects, **{name: {}}), name)

        def remove_effect():
            effects = {name: values for name, values in work["effects"].items() if name != work["chosen"]}
            change(effects, next(iter(effects), None))

        def set_value(key, value, begin):
            if begin:
                begin_step()
                undo_look.show(enabled=True)
            effects, name = work["effects"], work["chosen"]
            change(dict(effects, **{name: dict(effects[name], **{key: value})}), name, False)
            show_looks()

        def set_color(key, start):
            current = work["effects"][work["chosen"]][key]
            color = pick_color(start if current == OWN else current, window)
            if color:
                set_value(key, color, True)
                show_settings()

        def choose_behind():
            """A picture for the background, or only the color again."""
            chosen = [""] if work["effects"]["background"]["picture"] else choose("image", window)
            if not chosen:
                return
            if chosen[0]:
                problem, worked = guarded(lambda: open_source(chosen[0]))
                if not worked:
                    return note.configure(text=problem, fg=bad)
            set_value("picture", chosen[0], True)
            show_settings()

        def show_looks():
            for name, (label, _) in looks.items():
                same = work["effects"] == clean_effects(LOOKS.get(name, {}))
                label.configure(bg=accent if same else back)

        def show_settings():
            """The sliders and colors of the chosen effect."""
            for child in values_box.winfo_children():
                child.destroy()
            name = work["chosen"]
            if not name:
                tk.Label(values_box, text=say("Choose a look or add an effect.\nYou can combine as many as you like."),
                         bg=card, fg=muted, font=style(13), justify="left").pack(anchor="w", pady=px(8))
                return
            effect, values = EFFECTS[name], work["effects"][name]
            row = tk.Frame(values_box, bg=card)
            row.pack(fill="x", pady=(0, px(6)))
            tk.Label(row, text=say(effect.title), bg=card, fg=text, font=style(15, True)).pack(side="left")
            Button(row, "Remove", remove_effect, 72, 29, size=12).pack(side="right")
            for key, (label, low, high, start) in effect.sliders.items() if values.get("picture", True) else ():
                slider = Slider(values_box, say(label), low, high, start,
                                lambda value, begin, key=key: set_value(key, value, begin),
                                "\u00b0" if key == "angle" else "")
                slider.show(values[key])
                slider.pack(anchor="w", pady=px(2))
            for key, (label, start, own) in effect.colors.items():
                row = tk.Frame(values_box, bg=card, width=px(300), height=px(31))
                row.pack(anchor="w", pady=px(3))
                row.pack_propagate(False)
                tk.Label(row, text=say(label), bg=card, fg=muted, font=style(12)).pack(side="left")
                color = Button(row, "", lambda key=key, start=start: set_color(
                    key, "#ffffff" if start == OWN else start), 52, 29)
                color.paint = [ImageColor.getrgb(values[key])] if values[key] != OWN else [
                    TINTS[tint] for tint in ("red", "yellow", "green", "blue")]
                color.show(chosen=values[key] != OWN)
                color.place(in_=row, x=px(86), rely=0.5, anchor="w")
                if name == "background":
                    chooser = Button(row, "Remove picture" if values["picture"] else "Choose a picture",
                                     choose_behind, 130, 29, size=12)
                    chooser.show(chosen=bool(values["picture"]))
                    chooser.place(in_=row, x=px(146), rely=0.5, anchor="w")
                if own:
                    same = Button(row, "Like the image", lambda key=key: (set_value(key, OWN, True), show_settings()),
                                  110, 29, size=12)
                    same.show(chosen=values[key] == OWN)
                    same.place(in_=row, x=px(146), rely=0.5, anchor="w")

        def show_all():
            for single, button in scopes.items():
                button.show(chosen=single == work["single"])
            with_all.show(chosen=work["own"].get(work["key"], {"all": True})["all"])
            if work["single"]:
                with_all.pack(side="right")
            else:
                with_all.pack_forget()
            show_looks()
            for name, button in buttons.items():
                button.show(chosen=name == work["chosen"], marked=name in work["effects"])
            show_settings()
            undo_look.show(enabled=bool(work["undo"]))

        def draw_looks():
            """A small picture of every look with an own image."""
            for name, (label, _) in looks.items():
                if not window.winfo_exists():
                    return
                small = picture_of(work["key"], clean_effects(LOOKS.get(name, {})))
                factor = min(look_size[0] / small.width, look_size[1] / small.height)
                small = small.resize((round(small.width * factor), round(small.height * factor)),
                                     Image.Resampling.LANCZOS)
                pictures["look", name] = photo(on_screen(small, look_size))
                label.configure(image=pictures["look", name])

        def step(by):
            work["key"] = keys[(keys.index(work["key"]) + by) % len(keys)]
            load_effects()
            show_all()
            show()
            draw_looks()

        def close(keep):
            if work["job"]:
                window.after_cancel(work["job"])
            window.grab_release()
            window.destroy()
            if keep and (work["all"] != state["effects"][weather] or work["own"] != state["own"][weather]):
                remember()
                state["effects"][weather], state["own"][weather] = work["all"], work["own"]
                state["edits"][weather] = dict(work["edits"])
                state["finished"][weather] = False
                refresh(say("Effects applied.") if work["all"] or work["own"] else say("Effects removed."))

        window = new_window(say("Effects"), lambda: close(False))
        left = tk.Frame(window, bg=back)
        left.grid(row=0, column=0, sticky="n", padx=px(20), pady=(px(12), 0))
        scope_row = tk.Frame(left, bg=back, height=px(34))
        scope_row.pack(fill="x", pady=(0, px(10)))
        scopes = {}
        for single, label in ((False, say("All images")), (True, say("Only this image"))):
            scopes[single] = Button(scope_row, label, lambda single=single: choose_scope(single), 110)
            scopes[single].pack(side="left", padx=(0, px(6)))
        with_all = Button(scope_row, "Plus the effects of all images", switch_all, 110, size=12)
        explain(with_all, "On: this image also has the effects of all images. Off: it only has its own ones.")
        tk.Label(left, text=say("Ready-made looks"), bg=back, fg=text, font=style(15, True)).pack(anchor="w")
        box = tk.Frame(left, bg=back)
        box.pack(anchor="w", pady=(px(4), 0))
        looks, look_size = {}, (px(45), px(80)) if not weather else (px(58), px(58))
        for number, name in enumerate([say("None"), *LOOKS]):
            frame = tk.Label(box, bg=back, bd=0, padx=px(2), pady=px(2), cursor="hand2", highlightthickness=0)
            frame.grid(row=number // 9 * 2, column=number % 9, padx=px(3), pady=(px(6), 0))
            caption = tk.Label(box, text=say(name), bg=back, fg=muted, font=style(11), bd=0, pady=0)
            caption.grid(row=number // 9 * 2 + 1, column=number % 9)
            for part in (frame, caption):
                part.bind("<Button-1>", lambda _, name=name: change(
                    LOOKS.get(name, {}), next(iter(clean_effects(LOOKS.get(name, {}))), None)))
            looks[name] = frame, caption
        box.columnconfigure(list(range(9)), minsize=px(68), uniform="look")
        surprise = Button(box, "Surprise", lambda: (lambda found: change(found, next(iter(found))))(random_effects()),
                          60, 34, size=12)
        surprise.grid(row=2, column=8)
        explain(surprise, "A random mix of effects. Every click makes a new one.")
        tk.Label(left, text=say("Single effects"), bg=back, fg=text, font=style(15, True)).pack(
            anchor="w", pady=(px(16), px(2)))
        buttons = {}
        for group in EFFECT_GROUPS:
            row = tk.Frame(left, bg=back)
            row.pack(anchor="w", pady=px(3))
            holder = tk.Frame(row, bg=back, width=px(58), height=px(30))
            holder.pack(side="left")
            holder.pack_propagate(False)
            tk.Label(holder, text=say(group + "|effects"), bg=back, fg=muted, font=style(12)).pack(side="left")
            for name, effect in EFFECTS.items():
                if effect.group == group:
                    buttons[name] = Button(row, say(effect.title), lambda name=name: click_effect(name), 40, 30,
                                           size=12)
                    buttons[name].pack(side="left", padx=(0, px(6)))

        right = tk.Frame(window, bg=card, padx=px(18), pady=px(12))
        right.grid(row=0, column=1, sticky="ns")
        head = tk.Frame(right, bg=card)
        head.pack(fill="x")
        image_title = tk.Label(head, bg=card, fg=text, font=style(15, True))
        image_title.pack(side="left")
        own_note = tk.Label(head, bg=card, fg=muted, font=style(11))
        own_note.pack(side="left", padx=px(6))
        for label, by in (("\u203a", 1), ("\u2039", -1)):
            Button(head, label, lambda by=by: step(by), 34, 29, size=16).pack(side="right", padx=(px(6), 0))
        screen_size = (px(300), px(260))
        sample = tk.Label(right, bg="#000000", bd=0)
        sample.pack(pady=(px(8), px(12)))
        values_box = tk.Frame(right, bg=card, width=px(300), height=px(218))
        values_box.pack()
        values_box.pack_propagate(False)

        bottom = tk.Frame(window, bg=back)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", padx=px(20), pady=px(14))
        undo_look = Button(bottom, "Undo", undo_step, 64, 38)
        undo_look.pack(side="left")
        note = tk.Label(bottom, text=say("Click an effect to add it, click it again for its settings."),
                        bg=back, fg=muted, font=style(12))
        note.pack(side="left", padx=px(12))
        Button(bottom, "Done", lambda: close(True), 96, 38, primary=True, size=14).pack(side="right")
        Button(bottom, "Cancel", lambda: close(False), 76, 38).pack(side="right", padx=px(8))
        window.bind("<Control-z>", lambda _: undo_step())
        window.bind("<Prior>", lambda _: step(-1))
        window.bind("<Next>", lambda _: step(1))
        work["single"] = only is not None
        load_effects()
        show_all()
        show()
        draw_looks()
        show_window(window)
        window.focus_set()

    # ---- Saving a picture or an animation of the preview ----

    def preview_window():
        """Choose what is in the picture and see it running before it is saved."""
        weather = state["weather"]
        titles_of_keys = [key for key in (WEATHER_NAMES if weather else DIGITS + EXTRAS) if key in state["shown"]
                          and (weather or key != "space")]
        if weather is SLIDES:
            titles_of_keys = [key for key in titles_of_keys if key in state["paths"][weather]]
        work = {"tubes": False, "moving": True, "all": False, "height": 100, "time": 7, "keys": set(titles_of_keys),
                "job": None, "run": None, "frames": [], "data": b"", "step": 0, "sets": {}}

        def set_of(tint):
            """The finished images in one color."""
            if weather is not False or tint == state["tint"]:
                return state["shown"]
            if tint not in work["sets"]:
                work["sets"][tint] = finish(tint_images(state["images"], tint), state["used"], enlarge.get(),
                                            *extra_values())
            return work["sets"][tint]

        def build():
            """Make the file in memory, so its size is known and saving takes no time."""
            work["job"] = None
            keys = [key for key in titles_of_keys if key in work["keys"]]
            sets = [set_of(tint) for tint in (all_tints() if work["all"] else [state["tint"]])]
            frames = [picture for images in sets for picture in tube_pictures(images, keys, weather)] \
                if work["tubes"] else single_pictures(sets, keys)
            if frames and not work["moving"]:
                frames = [in_a_row([frames[0]] if work["tubes"] and not work["all"] else
                                   frames[::len(frames) // len(sets)] if work["tubes"] else frames)]
            if frames and work["height"] != 100:
                size = tuple(max(1, round(side * work["height"] / 100)) for side in frames[0].size)
                frames = [frame.resize(size, Image.Resampling.LANCZOS) for frame in frames]
            work.update(frames=frames, step=0)
            if frames and work["moving"]:
                work["data"] = gif_file(frames, work["time"] * 100)
            elif frames:
                data = io.BytesIO()
                frames[0].save(data, "PNG", optimize=True)
                work["data"] = data.getvalue()
            save.show(enabled=bool(frames))
            if frames:
                amount = len(work["data"]) / 1024
                fine = amount < GITHUB_LIMIT * 1024
                about.configure(fg=good if fine else bad, text="{} x {}, {}{}\n{}".format(
                    *frames[0].size, say("{} images", len(frames)) + ", " if len(frames) > 1 else "",
                    f"{amount:.0f} KB" if amount < 1024 else f"{amount / 1024:.1f} MB",
                    say("Works on GitHub, for example in a README.") if fine else
                    say("Too large for GitHub, it shows up to {} MB.", GITHUB_LIMIT)))
            else:
                about.configure(fg=accent, text=say("Choose at least one image.") + "\n")
            if work["run"]:
                window.after_cancel(work["run"])
            run()

        def run():
            """Play the animation in the window."""
            work["run"] = None
            frames, size = work["frames"], screen_size
            picture = Image.new("RGB", size, back)
            if frames:
                frame = frames[work["step"] % len(frames)]
                factor = min(1.5 * zoom, size[0] / frame.width, size[1] / frame.height)
                frame = frame.resize((max(1, round(frame.width * factor)), max(1, round(frame.height * factor))),
                                     Image.Resampling.LANCZOS)
                picture.paste(frame, ((size[0] - frame.width) // 2, (size[1] - frame.height) // 2))
            pictures["export"] = photo(picture)
            sample.configure(image=pictures["export"])
            if len(frames) > 1:
                work["step"] += 1
                work["run"] = window.after(work["time"] * 100, run)

        def change(**values):
            """Show the new choice at once and make the file a moment later."""
            work.update(values)
            if "tubes" in values:
                work["time"] = 10 if values["tubes"] else 7
            show()
            if work["job"]:
                window.after_cancel(work["job"])
            work["job"] = window.after(120, build)

        def toggle(key):
            change(keys=work["keys"] ^ {key})

        def show():
            for value, button in kinds_of.items():
                button.show(chosen=value == work["tubes"])
            for value, button in formats.items():
                button.show(chosen=value == work["moving"])
            for value, button in sizes.items():
                button.show(chosen=value == work["height"])
            for value, button in color_choice.items():
                button.show(chosen=value == work["all"])
            usable = not (work["tubes"] and weather is False)
            for key, button in choices.items():
                button.show(chosen=key in work["keys"] and usable, enabled=usable)
            for button in quick:
                button.show(enabled=usable)
            speed.show(work["time"], work["moving"])
            save.write("Save GIF" if work["moving"] else "Save PNG")
            save.show()

        def store():
            ending = ".gif" if work["moving"] else ".png"
            path = save_as(tinted_name(wanted_name(), None) + "_preview" + ending, window)
            if not path:
                return
            path += "" if path.lower().endswith(ending) else ending

            def action():
                with open(path, "wb") as file:
                    file.write(work["data"])

            problem, worked = guarded(action)
            close()
            if worked:
                state["target"] = path
                reveal.grid()
            tell(say("Saved {}, {:.0f} KB.", os.path.basename(path), len(work["data"]) / 1024) if worked else problem,
                 good if worked else bad)

        def close():
            for job in (work["job"], work["run"]):
                if job:
                    window.after_cancel(job)
            window.grab_release()
            window.destroy()

        window = new_window(say("Save a preview"), close)
        screen_size = (px(400), px(400))
        sample = tk.Label(window, bg=back, bd=0)
        sample.grid(row=0, column=0, padx=px(20), pady=px(16))
        panel = tk.Frame(window, bg=card, padx=px(20), pady=px(14))
        panel.grid(row=0, column=1, sticky="ns")

        def line_of(title, entries, name):
            """A row with a title and buttons, only one of them is chosen."""
            tk.Label(panel, text=title, bg=card, fg=text, font=style(13, True)).pack(anchor="w", pady=(px(10), px(4)))
            row = tk.Frame(panel, bg=card)
            row.pack(anchor="w")
            result = {}
            for value, label in entries:
                result[value] = Button(row, label, lambda value=value: change(**{name: value}), 60, 30, size=12)
                result[value].pack(side="left", padx=(0, px(6)))
            return result

        kinds_of = line_of(say("Show"), ((False, say("One image after the other")),
                                    (True, say("The clock, running" if weather is False else "Six tubes"))), "tubes")
        formats = line_of(say("File"), ((True, say("GIF, moving")), (False, say("PNG, all in one picture"))), "moving")
        color_choice = line_of(say("Color"), ((False, say("As shown")), (True, say("All 6 colors"))), "all") \
            if weather is False else {}
        tk.Label(panel, text=say("Images in it"), bg=card, fg=text, font=style(13, True)).pack(
            anchor="w", pady=(px(10), px(4)))
        box = tk.Frame(panel, bg=card)
        box.pack(anchor="w")
        choices, columns = {}, 7
        for number, key in enumerate(titles_of_keys):
            label = str(int(key) + 1) if weather is SLIDES else key if key != "unknown" else "?"
            choices[key] = Button(box, label, lambda key=key: toggle(key), 48, 30, size=12)
            choices[key].grid(row=number // columns, column=number % columns, padx=(0, px(5)), pady=(0, px(5)))
            if weather:
                explain(choices[key], title_of(key))
        row = tk.Frame(panel, bg=card)
        row.pack(anchor="w", pady=(px(2), 0))
        groups = [(say("All"), titles_of_keys), (say("None"), [])]
        if weather is False:
            groups.insert(1, (say("Only digits"), DIGITS))
        elif weather:
            groups[1:1] = [(say("Day"), [key for key in titles_of_keys if key.endswith("d")]),
                           (say("Night"), [key for key in titles_of_keys if key.endswith("n") and len(key) == 3])]
        quick = []
        for label, group in groups:
            quick.append(Button(row, label, lambda group=group: change(keys=set(group)), 50, 28, size=12))
            quick[-1].pack(side="left", padx=(0, px(6)))
        sizes = line_of(say("Size"), ((50, say("Small")), (100, say("Normal")), (200, say("Large"))), "height")
        speed = Slider(panel, say("Per image"), 1, 30, 7, lambda value, _: change(time=value), "", 330)
        speed.pack(anchor="w", pady=(px(12), 0))
        speed.words = lambda value: f"{value / 10:.1f} s"

        bottom = tk.Frame(window, bg=back)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", padx=px(20), pady=px(14))
        about = tk.Label(bottom, bg=back, fg=muted, font=style(12), justify="left", height=2)
        about.pack(side="left")
        save = Button(bottom, "Save GIF", store, 120, 40, primary=True, size=14)
        save.pack(side="right")
        Button(bottom, "Cancel", close, 84, 40).pack(side="right", padx=px(8))
        show()
        build()
        show_window(window)
        window.focus_set()

    def save_images():
        """Save every image as PNG the way it is shown, but with all colors."""
        weather = state["weather"]
        folder = target = os.path.join(target_folder(), wanted_name() + "_images")
        number = 2
        while os.path.exists(target):
            target, number = f"{folder}_{number}", number + 1

        def action():
            images = state["images"] if weather is not False else tint_images(state["images"], state["tint"])
            os.makedirs(target)
            for key, image in compose(images, enlarge.get(), *extra_values()).items():
                image.save(os.path.join(target, key + ".png"))

        problem, worked = guarded(action)
        if not worked:
            return tell(problem, bad)
        state["target"] = os.path.join(target, "0.png")
        tell(say("Saved {} images as PNG in the folder {}, with all colors.", len(os.listdir(target)),
                 os.path.basename(target)), good)
        return reveal.grid()

    # ---- Settings ----

    def apply_theme():
        """Exchange all colors while the window is open."""
        nonlocal back, card, field, line, text, muted, accent, dark, bright, faint, good, bad
        old = [back, card, field, line, text, muted, accent, dark, bright, faint, good, bad]
        new = [THEMES[wishes["theme"]][name] for name in (
            "back", "card", "field", "line", "text", "muted", "accent", "dark", "bright", "faint", "good", "bad")]
        if old == new:
            return
        back, card, field, line, text, muted, accent, dark, bright, faint, good, bad = new
        exchange = dict(zip(old, new))
        before = dict(pictures)     # they have to stay until the new ones are shown
        pictures.clear()

        def walk(widget):
            for option in ("background", "foreground", "insertbackground", "selectbackground", "selectforeground"):
                with contextlib.suppress(tk.TclError):
                    color = str(widget.cget(option))
                    if color in exchange:
                        widget.configure(**{option: exchange[color]})
            if isinstance(widget, Button):
                widget.show()
            elif isinstance(widget, Slider):
                widget.show(widget.value, widget.enabled)
            for child in widget.winfo_children():
                walk(child)

        walk(root)
        for action in drawn:
            action()
        draw_all()
        before.clear()

    def apply_language():
        """Write all texts of the main window again."""
        use_language(wishes["language"])

        def walk(widget):
            if isinstance(widget, Button):
                widget.write(widget.label)
                widget.show()
            elif isinstance(widget, Slider):
                widget.show(widget.value, widget.enabled)
            for child in widget.winfo_children():
                walk(child)

        walk(root)
        for label, message in fixed_labels.items():
            label.configure(text=say(message))
        fit_sources()
        show_kinds()
        state["built"] = ""
        refresh()

    def settings_window(message=f"Tubesmith {VERSION}"):
        """Everything here works at once and is kept for the next start."""

        def change(**values):
            wishes.update(values)
            problem, worked = guarded(lambda: save_settings(wishes))
            note.configure(text=say("Kept for the next start.") if worked else problem, fg=muted if worked else bad)
            if "quality" in values:
                for kind in state["colors"]:
                    state["colors"][kind] = options.colors or wishes["quality"]
            if "theme" in values:
                apply_theme()
            if "rainbow" in values:
                color_heading()
            if "language" in values:
                apply_language()
            if "slides" in values:
                show_kinds()
            if "quality" in values:
                refresh()
            if "language" in values:        # the texts of this window are only written when it opens
                message = say("Kept for the next start.") if worked else problem
                close()
                return settings_window(message)
            return show()

        def choose_language():
            menu = make_menu()
            for code, title in [("", say("Like the computer")), *list_languages().items()]:
                menu.add_command(label=title, command=lambda code=code: change(language=code))
            menu.tk_popup(language.winfo_rootx(), language.winfo_rooty() + language.winfo_height() + px(4))

        def restore_defaults():
            if ask(window, say("Reset all settings to their defaults? Your images are not changed."),
                   (say("Restore defaults"), True), (say("Cancel"), False)):
                change(**SETTINGS)

        def choose_folder():
            chosen = choose("folder", window)
            if chosen:
                change(folder=os.path.abspath(chosen[0]))

        def show():
            for key, group in groups.items():
                for value, button in group.items():
                    button.show(chosen=bool(wishes[key]) == value if key == "folder" else wishes[key] == value)
            place = wishes["folder"]
            folder_label.configure(text="" if not place else place if len(place) < 58 else "... " + place[-54:])

        def close():
            window.grab_release()
            window.destroy()

        window = new_window(say("Settings"), close)
        body = tk.Frame(window, bg=back, padx=px(24), pady=px(12))
        body.pack(fill="both")
        groups, count, pages, tabs = {}, 0, {}, {}
        tab_row = tk.Frame(body, bg=back)
        tab_row.grid(row=0, column=0, sticky="w", pady=(px(4), px(10)))

        def page_of(title):
            """Start a new page, the next settings are on it."""
            nonlocal count, page
            number, count = len(pages), 0
            page = pages[number] = tk.Frame(body, bg=back)
            page.grid(row=1, column=0, sticky="new")
            page.columnconfigure(0, weight=1, minsize=px(330))
            tabs[number] = Button(tab_row, title, lambda: open_page(number), 80, 34, quiet=True)
            tabs[number].pack(side="left", padx=(0, px(6)))

        def open_page(number):
            state["page"] = number
            for other, frame in pages.items():
                tabs[other].show(chosen=other == number)
                if other == number:
                    frame.grid()
                else:
                    frame.grid_remove()

        def entry_of(key, title, about, entries, action=None):
            """One setting: the title with an explanation, and a button for every choice."""
            nonlocal count
            label = tk.Frame(page, bg=back)
            label.grid(row=count, column=0, sticky="w", pady=px(7))
            tk.Label(label, text=title, bg=back, fg=text, font=style(13), bd=0, pady=0).pack(anchor="w")
            info = tk.Label(label, text=about, bg=back, fg=muted, font=style(11), bd=0, pady=0)
            info.pack(anchor="w")
            row = tk.Frame(page, bg=back)
            row.grid(row=count, column=1, sticky="e", padx=(px(24), 0))
            groups[key] = {}
            for value, name in entries:
                command = action if action and value else lambda value=value: change(
                    **{key: "" if key == "folder" else value})
                groups[key][value] = Button(row, name, command, 48, 30, size=12)
                groups[key][value].pack(side="left", padx=(px(6), 0))
            count += 1
            return info

        switch_on = (True, say("On")), (False, say("Off"))
        page = None
        page_of(say("Appearance"))
        entry_of("theme", say("Theme"), say("OLED has a real black background."),
                 (("dark", say("Dark")), ("light", say("Light")), ("oled", say("OLED"))))
        entry_of("language", say("Language"), say("For everything in this window."), ())
        language = Button(page, (list_languages()[wishes["language"]] if wishes["language"] else
                                 say("Like the computer")) + "  \u25be", choose_language, 120, 30, size=12)
        language.grid(row=count - 1, column=1, sticky="e")
        entry_of("rainbow", say("Rainbow name"), say("The name Tubesmith glows in all colors."), switch_on)
        entry_of("hours", say("Clock in the preview"), say("How the tubes show the time."),
                 ((24, say("24 hours")), (12, say("12 hours"))))
        page_of(say("New images"))
        entry_of("quality", say("Quality"), say("Colors per image to start with."),
                 ((None, say("Auto")), *((number, str(number)) for number, _ in COLOR_CHOICES)))
        entry_of("enlarge", say("Enlarge small images"), say("Scale them up until they fill the tube."), switch_on)
        page_of(say("Saving"))
        entry_of("folder", say("Finished files"), say("Projects and previews start there as well."),
                 ((False, say("Next to the images")), (True, say("Always in ..."))), choose_folder)
        folder_label = tk.Label(page, bg=back, fg=muted, font=style(11), bd=0, pady=0)
        folder_label.grid(row=count, column=0, columnspan=2, sticky="e")
        count += 1
        entry_of("small", say("Images with 2 bits"),
                 say("The smallest files. Off for a firmware from before February 2024."), switch_on)
        page_of(say("Behavior"))
        entry_of("slides", say("Slide shows"), say("Show the tab for the slide shows of the clock."), switch_on)
        entry_of("hints", say("Explanations"), say("Show them when the mouse rests on a button."), switch_on)
        entry_of("check", say("Check opened files"), say("Look at a .tar.gz right away, if the clock can use it."),
                 switch_on)
        entry_of("ask", say("Ask before closing"), say("If there are changes that are not saved in a project."),
                 switch_on)
        body.update_idletasks()         # the window keeps the size of the largest page
        body.columnconfigure(0, minsize=max(frame.winfo_reqwidth() for frame in pages.values()))
        body.rowconfigure(1, minsize=max(frame.winfo_reqheight() for frame in pages.values()))
        open_page(state.get("page", 0))
        bottom = tk.Frame(window, bg=back)
        bottom.pack(fill="x", padx=px(24), pady=(px(4), px(16)))
        Button(bottom, "Done", close, 96, 38, primary=True, size=14).pack(side="right")
        Button(bottom, "Restore defaults", restore_defaults, 104, 38).pack(side="left")
        note = tk.Label(bottom, bg=back, fg=muted, font=style(12), text=message)
        note.pack(side="left", padx=px(12))
        show()
        show_window(window)
        window.focus_set()

    # ---- One large image with all digits ----

    def split_image(path):
        """Cut one large image into the single digits or icons."""
        weather = state["weather"]
        try:
            image = open_source(path)
        except FaceError as error:
            return tell(str(error), bad)
        limit = px(800), px(400)
        ratio = min(limit[0] / image.width, limit[1] / image.height)
        shown = image.resize((max(1, round(image.width * ratio)), max(1, round(image.height * ratio))))
        found = find_pieces(image)
        count = len(found)
        if weather:
            names = [code + "d" for code, _ in WEATHER] + [code + "n" for code, _ in WEATHER] + ["unknown"]
        else:
            names = DIGITS + EXTRAS
        # A row that starts with 1 is as common as one that starts with 0, so the order can be changed
        order = tk.StringVar(value=" ".join(names[:min(max(count, 10), len(names))]))
        cells = {"automatic": 2 <= count <= 40, "columns": 9 if weather else 5, "rows": 2}

        def boxes():
            return found if cells["automatic"] else grid_pieces(image.size, cells["columns"], cells["rows"])

        def wanted():
            return [word if word in names else None for word in order.get().lower().replace(",", " ").split()]

        def show(*_):
            sheet.delete("box")
            labels = wanted()
            for number, box in enumerate(boxes()):
                x1, y1, x2, y2 = (round(value * ratio) for value in box)
                label = labels[number] if number < len(labels) else None
                color = accent if label else muted
                sheet.create_rectangle(x1, y1, x2 - 1, y2 - 1, outline=color, width=px(2), tags="box")
                if label:
                    mark = sheet.create_text(x1 + px(5), y1 + px(3), text=label, anchor="nw", fill=dark,
                                             font=style(13, True), tags="box")
                    left, top, right, bottom = sheet.bbox(mark)
                    sheet.create_rectangle(left - px(3), top, right + px(3), bottom, fill=accent, outline="",
                                           tags="box")
                    sheet.tag_raise(mark)
            by_itself.show(chosen=cells["automatic"], enabled=count > 0)
            size_label.configure(text=say("{} columns, {} rows", cells["columns"], cells["rows"])
                                 if not cells["automatic"] else say("{} found", count))
            accept.show(enabled=any(labels[:len(boxes())]))

        def resize(part, by):
            cells.update({"automatic": False, part: min(max(cells[part] + by, 1), 20)})
            show()

        def done():
            chosen = [(name, box) for name, box in zip(wanted(), boxes()) if name]
            folder, matched = temporary_folder(), {}
            for (name, _), piece in zip(chosen, cut_pieces(image, [box for _, box in chosen])):
                matched[name] = os.path.join(folder, name + ".png")
                piece.save(matched[name])
            window.destroy()
            title = os.path.splitext(os.path.basename(path))[0]
            if missing_images(matched, weather):
                return put_images(matched, os.path.dirname(path), title)
            return use(os.path.dirname(path), face_name(title), matched, weather, keep=True)

        window = tk.Toplevel(root, bg=back)
        window.withdraw()
        window.title(say("Split an image"))
        window.transient(root)
        window.resizable(False, False)
        window.bind("<Escape>", lambda _: window.destroy())
        pictures["sheet"] = photo(on_black(shown))
        sheet = tk.Canvas(window, width=shown.width, height=shown.height, bg="#000000", bd=0, highlightthickness=0)
        sheet.pack(padx=px(20), pady=px(20))
        sheet.create_image(0, 0, image=pictures["sheet"], anchor="nw")
        row = tk.Frame(window, bg=back)
        row.pack(fill="x", padx=px(20))
        by_itself = Button(row, "Automatic", lambda: (cells.update(automatic=True), show()), 90)
        by_itself.pack(side="left", padx=(0, px(16)))
        for part in ("columns", "rows"):
            tk.Label(row, text=say(upper_first(part)), bg=back, fg=muted, font=style(13)).pack(side="left")
            for label, by in (("\u2212", -1), ("+", 1)):
                Button(row, label, lambda part=part, by=by: resize(part, by), 34, size=15).pack(
                    side="left", padx=(px(6), 0))
            tk.Label(row, bg=back, width=1).pack(side="left")
        size_label = tk.Label(row, bg=back, fg=text, font=style(13))
        size_label.pack(side="left")
        row = tk.Frame(window, bg=back)
        row.pack(fill="x", padx=px(20), pady=(px(12), 0))
        tk.Label(row, text=say("Order"), bg=back, fg=muted, font=style(13)).pack(side="left", padx=(0, px(10)))
        holder = tk.Frame(row, bg=field)
        holder.pack(side="left", fill="x", expand=True)
        tk.Entry(holder, textvariable=order, bg=field, fg=text, insertbackground=text, relief="flat", bd=0, width=60,
                 highlightthickness=0, font=style(14)).pack(fill="x", padx=px(10), pady=px(7))
        row = tk.Frame(window, bg=back)
        row.pack(fill="x", padx=px(20), pady=px(16))
        tk.Label(row, text=say("Change the order if the image starts with 1. Use - to skip a part."), bg=back, fg=muted,
                 font=style(12)).pack(side="left")
        accept = Button(row, "Use these images", done, 160, 40, primary=True, size=14)
        accept.pack(side="right", padx=(px(8), 0))
        Button(row, "Cancel", window.destroy, 84, 40).pack(side="right")
        order.trace_add("write", show)
        show()
        return show_window(window)

    # ---- How it looks ----

    tube = (px(WIDTH * 0.62), px(HEIGHT * 0.62))

    def draw_tubes():
        """Six tubes, showing the time or the weather."""
        shown, weather = state["shown"], state["weather"]
        stage.delete("all")
        stage.create_image(0, 0, image=rounded(px(860), px(178), card, back, radius=16), anchor="nw")
        if weather:
            keys = [key for key in WEATHER_NAMES if key in shown]
            keys = [keys[(state["step"] // 2 + i) % len(keys)] for i in range(6)] if keys else [None] * 6
        elif weather is SLIDES:
            keys = state["slides"] = state["slides"] or list("543210")
            if state["step"] % 4 == 0:      # the clock changes one of them every ten seconds
                keys[random.randrange(6)] = random.choice(DIGITS)
        else:
            keys = time.strftime("%H%M%S" if wishes["hours"] == 24 else "%I%M%S")
        gap = px(18)
        left = (px(860) - 6 * tube[0] - 5 * gap - 2 * px(14)) // 2
        for number, key in enumerate(keys):
            x = left + number * (tube[0] + gap) + (0 if weather else number // 2 * px(14)) + (px(14) if weather else 0)
            y = (px(178) - tube[1]) // 2
            screen = Image.new("RGB", (WIDTH, HEIGHT), BLACK)
            image = shown.get(key)
            if image and weather:
                screen.paste(image.convert("RGB"), ((WIDTH - image.width) // 2, (WEATHER_BOX - image.height) // 2),
                             image.getchannel("A"))
            elif image:
                screen.paste(image, ((WIDTH - image.width) // 2, (HEIGHT - image.height) // 2))
            stage.create_image(x - px(5), y - px(5), anchor="nw", image=rounded(
                tube[0] + px(10), tube[1] + px(10), "#000000", card, line, 9))
            pictures["tube", number] = photo(screen.resize(tube, Image.Resampling.LANCZOS))
            stage.create_image(x, y, image=pictures["tube", number], anchor="nw")
            if image and weather:
                stage.create_text(x + tube[0] // 2, y + px(112), text="21\u00b0", fill="#eef0f6", font=style(26, True))

    def tick():
        if not state["busy"]:
            state["step"] += 1
            draw_tubes()
        root.after(1000, tick)

    slot_size = (px(76), px(76))

    def draw_slot(key, hover=False):
        """One field of the image overview."""
        if key not in slots:
            return
        label, caption = slots[key]
        missing = key not in state["paths"][state["weather"]]
        image = state["shown"].get(key)
        if key == BACKGROUND:
            image = None if missing else state["background"]
        drag = state["drag"]
        lifted, target = drag and drag["window"] and key == drag["key"], drag and key == drag["target"]
        if target:
            hover = True
        back_image = Image.new("RGB", (slot_size[0] * 4, slot_size[1] * 4), card)
        ImageDraw.Draw(back_image).rounded_rectangle(
            (0, 0, slot_size[0] * 4 - 1, slot_size[1] * 4 - 1), px(10) * 4,
            line if hover else BLACK if image else field, accent if target else None, px(3) * 4 if target else 0)
        back_image = back_image.resize(slot_size, Image.Resampling.LANCZOS)
        if image:
            factor = min((slot_size[0] - px(14)) / image.width, (slot_size[1] - px(14)) / image.height)
            small = image.resize((max(1, round(image.width * factor)), max(1, round(image.height * factor))),
                                 Image.Resampling.LANCZOS)
            corner = ((slot_size[0] - small.width) // 2, (slot_size[1] - small.height) // 2)
            mask = small.getchannel("A") if small.mode == "RGBA" else None
            # Borrowed from another field, or in the hand of the user
            if missing and (mask or state["weather"] is SLIDES) or lifted:
                mask = (mask or Image.new("L", small.size, 255)).point(lambda v: v // 4 if lifted else v * 2 // 5)
            back_image.paste(small.convert("RGB"), corner, mask)
        pictures["slot", key] = photo(back_image)
        label.configure(image=pictures["slot", key], text="" if image else "+")
        needed = missing_images(state["paths"][state["weather"]], state["weather"]) \
            if state["weather"] is not SLIDES else ()
        caption.configure(fg=accent if key in needed else muted)

    def drag_slot(event, key):
        """Lift an image and show it below the mouse, until it is dropped on another field."""
        if state["busy"] or key == BACKGROUND or key not in state["paths"][state["weather"]]:
            return
        drag = state["drag"]
        if not drag:
            drag = state["drag"] = {"key": key, "from": (event.x_root, event.y_root), "window": None, "target": None}
        if not drag["window"]:
            if max(abs(event.x_root - drag["from"][0]), abs(event.y_root - drag["from"][1])) < px(6):
                return
            drag["window"] = window = tk.Toplevel(root, bg=accent)
            window.withdraw()
            window.overrideredirect(True)
            with contextlib.suppress(tk.TclError):
                window.attributes("-type", "dnd")       # no animation or shadow on Linux
            with contextlib.suppress(tk.TclError):
                window.attributes("-alpha", 0.8, "-topmost", True)
            pictures["ghost"] = pictures["slot", key]
            tk.Label(window, image=pictures["ghost"], bd=0).pack(padx=px(2), pady=px(2))
            event.widget.configure(cursor="fleur")
            draw_slot(key)
        window = drag["window"]
        window.geometry(f"+{event.x_root - slot_size[0] // 2}+{event.y_root - slot_size[1] // 2}")
        window.deiconify()
        old, target = drag["target"], slot_at(event.x_root, event.y_root)
        drag["target"] = target if target not in (key, BACKGROUND) else None
        if drag["target"] != old:
            for changed in filter(None, (old, drag["target"])):
                draw_slot(changed)

    def click_slot(event, key):
        """Open the image, or swap it with another one if it was dragged there."""
        event.widget.configure(cursor="hand2")
        drag, state["drag"] = state["drag"], None
        if drag and drag["window"]:
            drag["window"].destroy()
            if drag["target"]:
                return swap(key, drag["target"])
            return draw_slot(key)
        target, filled = slot_at(event.x_root, event.y_root), key in state["paths"][state["weather"]]
        if state["busy"] or target != key:
            return None
        if filled:
            edit_image(key)
        elif key == BACKGROUND:
            menu = make_menu()
            menu.add_command(label=say("Choose a picture"), command=lambda: choose_slot(key))
            menu.add_command(label=say("Choose a color"), command=color_background)
            menu.tk_popup(event.x_root, event.y_root)
        else:
            choose_slot(key)
        return None

    def make_menu():
        return tk.Menu(root, tearoff=0, bg=field, fg=text, activebackground=accent, activeforeground=dark, bd=0,
                       font=style(13))

    def slot_menu(event, key):
        if state["busy"] or key not in state["paths"][state["weather"]]:
            return
        menu = make_menu()
        menu.add_command(label=say("Edit"), command=lambda: edit_image(key))
        menu.add_command(label=say("Replace"), command=lambda: choose_slot(key))
        if key == BACKGROUND:
            menu.add_command(label=say("Use a color"), command=color_background)
        elif state["shown"]:
            menu.add_command(label=say("Effects for this image"), command=lambda: effect_window(key))
        if key in state["edits"][state["weather"]] or key in state["own"][state["weather"]]:
            menu.add_command(label=say("Undo all changes"), command=lambda: forget(key, False))
        menu.add_command(label=say("Remove"), command=lambda: forget(key))
        menu.tk_popup(event.x_root, event.y_root)

    slots = {}

    def build_slots():
        for child in grid.winfo_children():
            child.destroy()
        slots.clear()
        weather = state["weather"]
        state["built"] = weather
        if weather is SLIDES:
            rows = [[(digit, say("picture {}", number)) for number, digit in enumerate(DIGITS, 1)], []]
        elif weather:
            rows = [[(code + "d", title) for code, title in WEATHER] + [("unknown", "unknown")],
                    [(code + "n", "night") for code, _ in WEATHER]]
        else:
            rows = [[(digit, digit) for digit in DIGITS], [(extra, extra) for extra in EXTRAS]]
        if weather is not SLIDES:
            rows[1] += [None] * (9 - len(rows[1])) + [(BACKGROUND, "background")]
        for row, entries in enumerate(rows):
            for column, entry_there in enumerate(entries):
                if not entry_there:
                    continue
                key, title = entry_there
                label = tk.Label(grid, compound="center", bg=card, fg=muted, bd=0, padx=0, pady=0, cursor="hand2",
                                 font=style(24), highlightthickness=0)
                label.grid(row=row * 2, column=column, padx=px(3), pady=(px(6), 0))
                caption = tk.Label(grid, text=say(title), bg=card, fg=muted, font=style(11), bd=0, padx=0,
                                   pady=0)
                for size in (11, 10, 9, 8):     # a long name must not make its column wider
                    caption.configure(font=style(size))
                    if caption.winfo_reqwidth() <= px(82) + 1:
                        break
                caption.grid(row=row * 2 + 1, column=column, pady=(px(2), 0))
                slots[key] = (label, caption)
                label.bind("<Enter>", lambda _, key=key: draw_slot(key, True))
                label.bind("<Leave>", lambda _, key=key: draw_slot(key))
                label.bind("<ButtonRelease-1>", lambda event, key=key: click_slot(event, key))
                label.bind("<B1-Motion>", lambda event, key=key: drag_slot(event, key))
                # Not on press, or letting go would choose the first entry of the menu at once
                label.bind("<ButtonRelease-3>", lambda event, key=key: slot_menu(event, key))
        grid.columnconfigure(list(range(10)), minsize=px(82), uniform="slot")
        hint = say("Click an image to edit it, drag it to another field to swap, right-click for more.")
        if weather:
            hint += " " + say("Night icons are optional.")
        elif weather is SLIDES:
            hint = say("Photos fill the whole tube. Click one to choose the part you see, drag it to change the order.")
        tk.Label(grid, text=hint, bg=card, fg=muted, font=style(12)).grid(
            row=2 if weather is SLIDES else 4, column=0, columnspan=10, sticky="w", padx=px(4), pady=(px(8), 0))

    def draw_all():
        weather = state["weather"]
        if state["built"] is not weather:
            build_slots()
        for key in slots:
            draw_slot(key)
        for kind, button in kinds.items():
            button.show(chosen=kind == weather)
        for tint, button in tints.items():
            kind = "own" if (state["tint"] or "").startswith("#") else \
                "colored" if (state["tint"] or "").startswith("random:") else state["tint"]
            if tint == "colored" and kind == "colored":
                button.paint = [mixed_colors(state["tint"])[key] for key in "164253"]
            button.show(chosen=tint == kind)
        for part in (color_title, color_row, font_button):
            part.grid() if weather is False else part.grid_remove()
        for part in (split_button, clear_backgrounds):
            part.grid_remove() if weather is SLIDES else part.grid()
        chosen, automatic = state["used"] if state["shown"] else None, state["colors"][weather] is None
        for number, button in chips.items():
            button.show(chosen=number is None if automatic else number == chosen,
                        marked=automatic and number is not None and number == chosen)
        size_slider.show(state["size"][weather], bool(state["shown"]) and weather is not SLIDES)
        about = say(dict(COLOR_CHOICES)[chosen]) if chosen in dict(COLOR_CHOICES) else say("{} colors", chosen)
        quality.configure(text=say("picks the best value for your images") if not chosen else
                          say("picked {}: {}", chosen, about) if automatic else about)
        size_switch.show(chosen=enlarge.get(), enabled=state["small"] and weather is not SLIDES)
        size_switch.write("On" if enlarge.get() else "Off")
        size_switch.show()
        create.write("Create weather icons" if weather else "Create slide show" if weather is SLIDES else
                     "Create clock face")
        create.show()
        effects = state["effects"][weather]
        look = next((title for title, values in LOOKS.items() if clean_effects(values) == effects), None)
        listed = ", ".join(say(EFFECTS[effect].title) for effect in effects)
        parts = [say(look) if look else listed if len(listed) < 60 else listed[:56] + " ..."] if effects else []
        if state["own"][weather]:
            parts.append(say("{} with own effects", len(state["own"][weather])))
        effect_button.show(chosen=bool(parts))
        effect_label.configure(text=", ".join(parts) or say("neon, gold, glow, outline and many more"))
        create_note.configure(text=say("the finished .tar.gz for the clock"))
        draw_tubes()

    def make_card(row, height):
        frame = tk.Frame(root, bg=card, width=px(860), height=px(height))
        frame.grid(row=row, column=0, padx=px(24), pady=(0, px(12)))
        frame.grid_propagate(False)
        shape = tk.Label(frame, bd=0)
        shape.place(x=0, y=0)
        drawn.append(lambda: shape.configure(image=rounded(px(860), px(height), card, back, radius=16)))
        drawn[-1]()
        return frame

    def fixed_label(parent, message, color, size, strong=False):
        """A text of the main window, it follows the chosen language."""
        label = tk.Label(parent, text=say(message), bg=parent["bg"], fg=color, font=style(size, strong))
        fixed_labels[label] = message
        return label

    fixed_labels = {}
    header = tk.Frame(root, bg=back)
    header.grid(row=0, column=0, sticky="ew", padx=px(24), pady=(px(16), px(12)))
    for column in (0, 2):       # the same width on both sides, so the kinds are in the middle
        header.columnconfigure(column, weight=1, uniform="side")
    heading = tk.Frame(header, bg=back)
    emblem = logo(px(40))
    if emblem:
        tk.Label(heading, image=emblem, bg=back, bd=0).pack(side="left", padx=(0, px(10)))
    words = "Tubesmith"
    letters = font.Font(root=root, font=style(20, True))
    lettering = tk.Canvas(heading, width=letters.measure(words) + px(8), height=letters.metrics("linespace") + px(8),
                          bg=back, bd=0, highlightthickness=0)
    lettering.pack(side="left")
    rings = ((3, 0.14), (2, 0.24), (1, 0.42))       # the glow: distance to the letter and how strong it is

    def draw_heading():
        """The name of the program, with room for a glow around every letter."""
        lettering.delete("all")
        lettering.configure(bg=back)
        middle = int(lettering["height"]) // 2
        for ring, _ in (*rings, (0, 1)):
            for number, letter in enumerate(words):
                for angle in range(0, 360, 45) if ring else (0,):
                    lettering.create_text(
                        px(4) + letters.measure(words[:number]) + ring * math.cos(math.radians(angle)),
                        middle + ring * math.sin(math.radians(angle)), text=letter, anchor="w", font=letters,
                        fill=back if ring else text, tags=f"{ring}-{number}")
        color_heading()

    def color_heading():
        """Give every letter its color of the rainbow, or none if the rainbow is off."""
        around = root.winfo_rgb(back)
        light = sum(around) > 3 * 32768
        for number in range(len(words)):
            hue = (number / len(words) - state["rainbow"]) % 1
            color = colorsys.hls_to_rgb(hue, 0.4 if light else 0.66, 0.9 if light else 1)
            for ring, strength in (*rings, (0, 1)):
                shade = "#" + "".join(f"{round(255 * (part * strength + other / 65535 * (1 - strength))):02x}"
                                      for part, other in zip(color, around))
                lettering.itemconfigure(f"{ring}-{number}", fill=shade if wishes["rainbow"] else
                                        back if ring else text)

    def turn_rainbow():
        """Let the colors wander through the name."""
        if wishes["rainbow"]:
            state["rainbow"] = (state["rainbow"] + 0.012) % 1
            color_heading()
        root.after(70, turn_rainbow)

    state["rainbow"] = 0
    drawn.append(draw_heading)
    draw_heading()
    turn_rainbow()
    heading.grid(row=0, column=0, sticky="w")
    kinds_box = tk.Label(header, bg=back, bd=0, highlightthickness=0)
    kinds_box.grid(row=0, column=1)
    kinds_row = tk.Frame(kinds_box, bg=field)
    kinds_row.place(relx=0.5, rely=0.5, anchor="center")
    kinds = {False: Button(kinds_row, "Clock face", lambda: switch(False), 96, 30),
             True: Button(kinds_row, "Weather icons", lambda: switch(True), 114, 30),
             SLIDES: Button(kinds_row, "Slide show", lambda: switch(SLIDES), 96, 30)}
    tools = tk.Frame(header, bg=back)
    tools.grid(row=0, column=2, sticky="e")
    undo_button = Button(tools, "", undo, 36, icon="undo", quiet=True)
    open_button = Button(tools, "Open .tar.gz", lambda: choose_and_open("face"), 104)
    check_button = Button(tools, "", check_file, 36, icon="check", quiet=True)
    gear = Button(tools, "", settings_window, 36, icon="settings", quiet=True)
    for button, gap in ((open_button, 6), (undo_button, 2), (check_button, 2), (gear, 0)):
        button.pack(side="left", padx=(0, px(gap)))
    explain(open_button, "Open a finished clock face or weather icons to change them, or a saved project.")
    explain(undo_button, "Undo (Ctrl + Z)", always=True)
    explain(check_button, "Check a file: find out if the clock can use a .tar.gz and if it could be smaller. "
                          "Takes the file you opened, or asks for one.", always=True)
    explain(gear, "Settings", always=True)

    def show_kinds():
        """The slide shows can be hidden in the settings. An open one is always there."""
        there = [kind for kind in kinds if kind is not SLIDES or wishes["slides"] or state["weather"] is SLIDES]
        for button in kinds.values():
            button.pack_forget()
        for kind in there:
            kinds[kind].pack(side="left", padx=px(1))
        width = sum(kinds[kind].area[0] + 2 * px(1) for kind in there)
        kinds_box.configure(image=rounded(width + 2 * px(3), px(38), field, back, radius=12))

    drawn.append(show_kinds)
    show_kinds()

    stage = tk.Canvas(root, width=px(860), height=px(178), bg=back, bd=0, highlightthickness=0)
    stage.grid(row=1, column=0, padx=px(24), pady=(0, px(12)))
    corner_of_stage = tk.Frame(root, bg=card)
    corner_of_stage.place(in_=stage, relx=1, rely=1, x=-px(12), y=-px(12), anchor="se")
    preview_button = Button(corner_of_stage, "Save GIF", preview_window, 78, 30, size=12)
    preview_button.pack()
    explain(preview_button, "Save a picture or an animation of this, for example for GitHub.")

    overview = make_card(2, 288)
    overview.columnconfigure(0, weight=1)
    overview_title = fixed_label(overview, "Images", text, 15, True)
    overview_title.grid(row=0, column=0, sticky="w", padx=px(20), pady=(px(12), 0))
    row_of_sources = tk.Frame(overview, bg=card)
    row_of_sources.grid(row=0, column=1, sticky="e", padx=px(16), pady=(px(12), 0))
    clear_backgrounds = Button(row_of_sources, "Remove backgrounds", remove_backgrounds, 156)
    split_button = Button(row_of_sources, "Split an image", choose_and_split, 114)
    font_button = Button(row_of_sources, "Use a font", choose_font, 92)
    source_buttons = (clear_backgrounds, split_button, font_button,
                      Button(row_of_sources, "Add folder", lambda: choose_and_open("folder"), 92),
                      Button(row_of_sources, "Add images", lambda: choose_and_open("image"), 100))

    def fit_sources():
        """Some languages need smaller letters to get all buttons into the row."""
        for size in (13, 12, 11):
            for button in source_buttons:
                button.size = size
                button.configure(font=style(size))
                button.write(button.label)
                button.show()
            if sum(button.area[0] + px(8) for button in source_buttons) < px(812) - overview_title.winfo_reqwidth():
                break

    fit_sources()
    for column, button in enumerate(source_buttons):
        button.grid(row=0, column=column, padx=(px(8), 0))
    grid = tk.Frame(overview, bg=card)
    grid.grid(row=1, column=0, columnspan=2, sticky="w", padx=px(16))

    settings = make_card(3, 184)
    settings.columnconfigure(2, weight=1)
    titles_of_rows = []
    for row, title in enumerate(("Name", "Color", "Effects", "Quality")):
        titles_of_rows.append(fixed_label(settings, title, muted, 13))
        titles_of_rows[-1].grid(row=row, column=0, sticky="w", padx=(px(20), px(16)),
                                pady=(px(12) if row == 0 else px(6), 0))
    color_title = titles_of_rows[1]
    color_row = tk.Frame(settings, bg=card)
    color_row.grid(row=1, column=1, sticky="w", pady=(px(6), 0))
    tints = {None: Button(color_row, "Original", lambda: set_tint(None), 84, 32)}
    for tint in ALL_TINTS:
        tints[tint] = Button(color_row, "", lambda tint=tint: set_tint(tint), 38, 32)
        tints[tint].paint = [TINTS[tint]] if tint in TINTS else [MIXED[key] for key in "164253"]
    tints["own"] = Button(color_row, "Other ...", own_color, 84, 32)
    for button in tints.values():
        button.pack(side="left", padx=(0, px(7)))
    box = tk.Label(settings, bg=card, bd=0)
    drawn.append(lambda: box.configure(image=rounded(px(348), px(34), field, card)))
    drawn[-1]()
    box.grid(row=0, column=1, sticky="w", pady=(px(12), 0))
    entry = tk.Entry(settings, textvariable=name, bg=field, fg=text, insertbackground=text, relief="flat", bd=0,
                     highlightthickness=0, font=style(14), selectbackground=accent, selectforeground=dark)
    entry.place(in_=box, x=px(12), rely=0.5, anchor="w", width=px(324))
    for event, border in (("<FocusIn>", accent), ("<FocusOut>", None)):
        entry.bind(event, lambda _, border=border: box.configure(
            image=rounded(px(348), px(34), field, card, border)))
    row_of_effects = tk.Frame(settings, bg=card)
    row_of_effects.grid(row=2, column=1, columnspan=2, sticky="w", pady=(px(6), 0))
    effect_button = Button(row_of_effects, "Choose effects", lambda: effect_window(), 130, 32)
    effect_button.pack(side="left")
    effect_label = tk.Label(row_of_effects, bg=card, fg=muted, font=style(12))
    effect_label.pack(side="left", padx=px(12))
    row_of_chips = tk.Frame(settings, bg=card)
    row_of_chips.grid(row=3, column=1, sticky="w", pady=(px(6), 0))
    chips = {}
    for number in [None] + [number for number, _ in COLOR_CHOICES]:
        chips[number] = Button(row_of_chips, str(number or "Auto"), lambda number=number: set_colors(number),
                               54, 32)
        chips[number].pack(side="left", padx=(0, px(7)))
    quality = tk.Label(settings, bg=card, fg=muted, font=style(12))
    quality.grid(row=3, column=2, sticky="w", padx=px(8), pady=(px(6), 0))
    size_row = tk.Frame(settings, bg=card)
    size_row.grid(row=0, column=2, sticky="e", padx=px(16), pady=(px(12), 0))
    fixed_label(size_row, "Enlarge small images", muted, 13).pack(side="left", padx=px(10))
    size_switch = Button(size_row, "On", toggle_enlarge, 64, 32)
    size_switch.pack(side="left")
    explain(size_row, "On: images that are smaller than the tube are scaled up until they fill it. "
                      "Off: they keep their size, with black around them. "
                      "Without effect if your images are large enough.")
    explain(size_switch, "On: images that are smaller than the tube are scaled up until they fill it. "
                         "Off: they keep their size, with black around them. "
                         "Without effect if your images are large enough.")
    explain(tints["colored"], "Every click gives each digit a new random color.")
    explain(chips[None], "Tubesmith picks as few colors as possible without a visible difference.")

    def slide_size(value, begin):
        """Change the size of all images. The preview follows as soon as the mouse rests."""
        if begin:
            remember()
        state["size"][state["weather"]] = value
        if state["timer"]:
            root.after_cancel(state["timer"])
        state["timer"] = root.after(150, lambda: (state.update(timer=None), refresh()))

    size_slider = Slider(settings, "Size of all", *SIZES, 100, slide_size, "%", 270)
    size_slider.grid(row=1, column=2, sticky="e", padx=px(16), pady=(px(6), 0))

    footer = tk.Frame(root, bg=back)
    footer.grid(row=4, column=0, sticky="ew", padx=px(24), pady=(px(2), px(16)))
    footer.columnconfigure(0, weight=1)
    status = tk.Label(footer, bg=back, fg=muted, font=style(12), justify="left", anchor="w", wraplength=px(350))
    status.grid(row=0, column=0, rowspan=2, sticky="w")
    reveal = Button(footer, "Open folder", open_target, 104, 44)
    reveal.grid(row=0, column=1, padx=px(8))
    save_button = Button(footer, "Save project", store_project, 130, 44)
    save_button.grid(row=0, column=2, padx=(0, px(12)))
    # One large button, with an arrow for the other ways to create a face
    create = Button(footer, "Create clock face", create_face, 210, 44, primary=True, size=15)
    create.grid(row=0, column=3)
    create_more = Button(footer, "\u25be", choose_create, 40, 44, primary=True, size=15)
    create_more.grid(row=0, column=4, padx=(px(2), 0))
    fixed_label(footer, "to continue, full quality", muted, 11).grid(
        row=1, column=2, padx=(0, px(12)))
    create_note = tk.Label(footer, bg=back, fg=muted, font=style(11))
    create_note.grid(row=1, column=3, columnspan=2)
    explain(create_more, "More to save: a face in every color, the images as PNG, a preview as GIF.")

    state["used"] = None
    root.protocol("WM_DELETE_WINDOW", close_window)
    root.bind("<Control-v>", paste)
    root.bind("<Control-z>", lambda _: None if root.focus_get() is entry or root.grab_current() else undo())
    if can_drop:
        root.tk.call("tkdnd::drop_target", "register", root, "DND_Files")
        root.tk.call("bind", root, "<<Drop:DND_Files>>", root.register(dropped) + " %D %X %Y")
    refresh()
    if options.font:
        use_font(find_font(options.font))
    else:
        open_paths(paths, quiet=not options.paths)
    history.clear()
    state["unsaved"] = False
    undo_button.show(enabled=False)
    tick()
    root.update_idletasks()
    left = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    top = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
    root.geometry(f"+{max(0, left)}+{max(0, top)}")
    root.deiconify()
    settle(root)
    root.mainloop()
    return 0


def draw_icon(name, size):
    """The shape of an icon for a button: undo, check or settings."""
    big = Image.new("L", (240, 240))
    draw = ImageDraw.Draw(big)

    def path(points, width=20):
        draw.line(points, 255, width, joint="curve")
        for x, y in (points[0], points[-1]):
            draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), 255)

    def turned(angle, distance):
        return 120 + distance * math.cos(math.radians(angle)), 120 + distance * math.sin(math.radians(angle))

    if name == "undo":
        path([(82, 38), (36, 84), (82, 130)])
        path([(36, 84), (148, 84)] + [(148 + 56 * math.cos(math.radians(angle)), 140 + 56 * math.sin(
            math.radians(angle))) for angle in range(-90, 91, 6)] + [(148, 196), (88, 196)])
    elif name == "check":           # a page with a check mark
        path([(196, 96), (196, 82), (142, 28), (62, 28), (48, 42), (48, 198), (62, 212), (92, 212)])
        path([(138, 32), (138, 86), (192, 86)], 16)
        path([(124, 172), (158, 206), (216, 140)], 24)
    else:
        for angle in range(0, 360, 45):
            draw.polygon([turned(angle - 15, 70), turned(angle - 10, 106), turned(angle + 10, 106),
                          turned(angle + 15, 70)], 255)
        draw.ellipse((42, 42, 198, 198), 255)
        draw.ellipse((84, 84, 156, 156), 0)
    return big.resize((size, size), Image.Resampling.LANCZOS)


def is_program():
    """True in the finished program for Windows or Linux, False if Python runs this file."""
    return getattr(sys, "frozen", False)


def own_folder():
    return os.path.dirname(os.path.abspath(sys.executable if is_program() else __file__))


def restore_libraries():
    """The Linux program brings its own libraries. Other programs, like the file dialog, must not use them."""
    if is_program() and os.name != "nt":
        original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if original:
            os.environ["LD_LIBRARY_PATH"] = original


def started_by_mouse():
    """True after a double click or drag and drop, False in a terminal or script."""
    if os.name == "nt":
        return sys.stdin is None or sys.stdin.isatty() and "PROMPT" not in os.environ \
            and all(os.path.isabs(arg) for arg in sys.argv[1:])
    return len(sys.argv) == 1 and not (sys.stdin and sys.stdin.isatty())


def main():
    restore_libraries()
    parser = argparse.ArgumentParser(
        prog="tubesmith", description="Turn images into a clock face or weather icons (.tar.gz).")
    parser.add_argument("paths", nargs="*", help="folders or *.tar.gz files (one face or icon pack each) "
                                                 "or the images of one, "
                                                 "default is the folder this file is in")
    parser.add_argument("--name", help="name of the face or icon pack, default is the name of the folder")
    parser.add_argument("--font", help="draw a face with this font file or installed font")
    parser.add_argument("--tint", metavar="COLOR", help="color of the face: white, red, green, yellow, blue, "
                                                        "#rrggbb, colored, random or all, also a list like red,blue")
    parser.add_argument("--effect", metavar="LIST", help="a look like neon, gold or nixie, or single effects like "
                                                         "glow,outline. An unknown name shows all of them")
    parser.add_argument("--colors", type=int, metavar="N", help="colors per image, 2 to 256")
    parser.add_argument("--enlarge", action="store_true", default=None, help="also enlarge small images (default)")
    parser.add_argument("--no-enlarge", dest="enlarge", action="store_false", help="only shrink images")
    parser.add_argument("--yes", action="store_true", help="do not ask, use the suggested values")
    parser.add_argument("--check", action="store_true", help="only check finished *.tar.gz files")
    parser.add_argument("--gui", action="store_true", help="open a window")
    parser.add_argument("--version", action="version", version=f"Tubesmith {VERSION}")
    options = parser.parse_args()
    if is_program() and not options.yes and not options.check and not (sys.stdin and sys.stdin.isatty()):
        options.gui = True      # started with the mouse, there is no terminal to ask in
    if options.colors is not None and not 2 <= options.colors <= 256:
        parser.error("--colors must be between 2 and 256")
    if options.check and not options.paths:
        parser.error("--check needs one or more *.tar.gz files")
    if options.tint is not None:
        try:
            options.tint = tint_list(options.tint)
        except ValueError as error:
            parser.error(f"--tint: {error}")
    if options.effect is not None:
        try:
            options.effect = effect_list(options.effect)
        except ValueError as error:
            parser.error(f"--effect: {error}")
    mouse = started_by_mouse()
    paths = options.paths or [own_folder()]
    try:
        if Image is None or not hasattr(Image, "Resampling"):
            command = "py -m pip install --upgrade pillow" if os.name == "nt" else \
                "sudo apt install python3-pil   (or: python3 -m pip install --upgrade pillow)"
            raise FaceError(f"Pillow 9.1 or newer is missing. Install it with:\n  {command}")
        if options.check:
            return run_check(options.paths)
        if options.gui or mouse and len(collect(paths)) == 1:
            try:
                return run_window(options, paths)
            except (ImportError, RuntimeError) as error:
                print(f"No window possible ({error}), using the terminal.")
            except Exception as error:      # tkinter.TclError, only known if tkinter is there
                if type(error).__name__ != "TclError":
                    raise
                print(f"No window possible ({error}), using the terminal.")
        result = run_terminal(options, paths)
    except (FaceError, OSError) as error:
        print(f"Error: {error}")
        result = 1
    except (EOFError, KeyboardInterrupt):
        print("\nCanceled.")
        return 1
    if mouse and os.name == "nt" and sys.stdin:
        input("Press Enter to close.")
    return result


if __name__ == "__main__":
    sys.exit(main())
