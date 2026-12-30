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
Needs Python 3.8 or newer and Pillow. The window shows the page in the folder web, its actions are in the
folder studio. It is made by pywebview, without it a browser shows the page. The terminal needs neither.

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

VERSION = "2.0.0"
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
                sys.modules.setdefault("tubesmith", sys.modules[__name__])      # the window uses this one
                from studio import desktop
                return desktop.run(options, paths)
            except (ImportError, RuntimeError) as error:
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
