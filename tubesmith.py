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
The images are scaled to fit the display and packed as <name>.tar.gz, ready to upload in
the web interface of the clock. Your images are not changed.

Clock face:    0 to 9, optional am, pm, colon and space (png, bmp, jpg, gif, webp or tif).
Weather icons: 01d 02d 03d 04d 09d 10d 11d 13d 50d, the same with n for the night, and unknown.
               These are the icon names of OpenWeatherMap. A missing night icon is replaced by
               the day icon. Transparent parts show the empty tube of the clock face.
Which of the two it is depends on the names of the images.
Needs Python 3.8 or newer and Pillow. The window needs tkinter, the terminal does not.

Options:
  tubesmith.py [paths ...] [--font FONT] [--name NAME] [--tint COLOR] [--colors N]
               [--enlarge | --no-enlarge] [--yes] [--gui] [--version]
    paths         folders or *.tar.gz files (one face or icon pack each) or the images of one,
                  default is the folder this file is in
    --font FONT   draw a face with a font: a font file (ttf, otf) or the name of an installed font
    --tint COLOR  make the face in one color: white, red, green, yellow, blue or #rrggbb, colored
                  for a different color per digit, all for one file each. Also a list: red,blue
    --name NAME   name of the face or icon pack, default is the name of the folder
    --colors N    colors per image, 2 to 256 (fewer = smaller file)
    --enlarge     also enlarge small images (default), --no-enlarge only shrinks
    --yes         do not ask, use the suggested value for everything not given
    --gui         open a window instead of asking in the terminal
"""
import argparse
import atexit
import contextlib
import io
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zlib

try:
    from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont, ImageOps
except ImportError:
    Image = None

VERSION = "1.0.0"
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
    (4, "plain shapes, one color per image"),
    (16, "several colors, smooth edges"),
    (32, "colorful images"),
    (64, "photos and gradients"),
    (256, "best quality, largest file"),
]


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
            print(f"  Note: several images for '{stem}', using {os.path.basename(candidates[0][1])}")
    return images


def has_weather_names(paths):
    """True for weather icons, False for a clock face."""
    stems = {os.path.splitext(os.path.basename(path).lower())[0] for path in paths}
    return bool(stems.intersection(WEATHER_NAMES)) and not stems.issuperset(DIGITS)


def missing_images(images, weather):
    """The names that are needed, but not there."""
    if weather:
        return [code + "d" for code, _ in WEATHER if code + "d" not in images and code + "n" not in images]
    return [digit for digit in DIGITS if digit not in images]


def check_images(images, weather):
    missing = missing_images(images, weather)
    if missing:
        raise FaceError(f"Missing images: {', '.join(missing)}\n" + (
            "Weather icons need one image per weather, named like on OpenWeatherMap (for example 01d.png)."
            if weather else
            "A face needs one image per digit, named 0 to 9 (for example 0.png).\n"
            "Weather icons are named 01d, 01n, 02d and so on."))
    if weather:
        same = [name for name in WEATHER_NAMES[:-1] if name not in images]
        if same:
            print(f"  Note: no image for {', '.join(same)}, using the one for the other time of day")
        if "unknown" not in images:
            print("  Note: no image for unknown, the clock shows no icon if the weather is not known")
        return
    missing = [name for name in EXTRAS if name not in images]
    if missing:
        print(f"  Note: no image for {', '.join(missing)}, the clock shows black there")


def fill_weather(images):
    """Use the day icon for a missing night icon and the other way round."""
    images = dict(images)
    for code, _ in WEATHER:
        for name, other in ((code + "d", code + "n"), (code + "n", code + "d")):
            if name not in images and other in images:
                images[name] = images[other]
    return images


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
        raise FaceError(f"Cannot read {os.path.basename(path)}: {error}")
    return image if weather else on_black(image)


def on_black(image):
    background = Image.new("RGBA", image.size, BLACK + (255,))
    return Image.alpha_composite(background, image).convert("RGB")


def content_box(image):
    """The part of the image that is not (almost) black, or None."""
    red, green, blue = (band.point(lambda v: 255 if v > 10 else 0) for band in image.split())
    return Image.merge("RGB", (red, green, blue)).getbbox()


def crop_borders(images):
    """Cut off black borders.

    Images of the same size are cut the same way, so a digit stays where it was drawn.
    """
    boxes = {}
    for image in images.values():
        box = content_box(image)
        if box:
            old = boxes.get(image.size, box)
            boxes[image.size] = (min(old[0], box[0]), min(old[1], box[1]),
                                 max(old[2], box[2]), max(old[3], box[3]))
    return {name: image.crop(boxes.get(image.size, (0, 0, 1, 1))) for name, image in images.items()}


def crop_icon(image):
    """Cut off the transparent or black borders of a weather icon."""
    alpha = image.getchannel("A")
    box = alpha.point(lambda v: 255 if v > 10 else 0).getbbox()
    if alpha.getextrema()[0] == 255:
        box = content_box(image.convert("RGB"))
    return image.crop(box or (0, 0, 1, 1))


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
    flat = few_colors(image, 4)
    # Flat artwork keeps its few colors, that makes the file a lot smaller
    return nearest_colors(result, flat) if flat else result


def scale_all(images, enlarge):
    """Scale all digits by the same factor, so they keep their relative size."""
    common = min(fit(images[name]) for name in [d for d in DIGITS if d in images] or images)
    if 1 < common and (common < 1.05 or not enlarge):
        common = 1      # (nearly) full size already, scaling would only blur it
    return {name: scale(image, min(common, fit(image))) for name, image in images.items()}


def can_enlarge(images):
    if is_weather(images):
        return min(WEATHER_BOX / max(image.size) for image in images.values()) >= 1.05
    return min(fit(images[digit]) for digit in DIGITS) >= 1.05


def scale_icons(images, enlarge):
    """Scale all weather icons by the same factor."""
    common = min(WEATHER_BOX / max(image.size) for image in images.values())
    if 1 < common and (common < 1.05 or not enlarge):
        common = 1
    method = Image.Resampling.LANCZOS
    if common >= 2 and all(max(image.size) <= 64 and image.getcolors(32) for image in images.values()):
        common, method = int(common), Image.Resampling.NEAREST      # pixel art stays sharp
    return {name: image if common == 1 else image.resize(
        tuple(min(WEATHER_BOX, max(1, round(side * common))) for side in image.size), method)
        for name, image in images.items()}


def to_display_color(color):
    """The color as the display shows it (RGB565)."""
    red, green, blue = color
    return (red & 0xF8, green & 0xFC, blue & 0xF8)


def reduce_colors(image, limit):
    image = image.point([v & 0xF8 for v in range(256)] + [v & 0xFC for v in range(256)]
                        + [v & 0xF8 for v in range(256)])
    if few_colors(image, limit):
        return image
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


def tint_images(images, tint):
    """Color a face. The brightness of the images stays, so it works best with plain digits."""
    if not tint:
        return images
    levels = {name: ImageChops.lighter(ImageChops.lighter(*image.split()[:2]), image.split()[2])
              for name, image in images.items()}
    brightest = max(max(level.getextrema()[1] for level in levels.values()), 1)
    result = {}
    for name, level in levels.items():
        color = MIXED.get(name, TINTS["white"]) if tint == "colored" else \
            TINTS.get(tint) or ImageColor.getrgb(tint)
        result[name] = Image.merge("RGB", [level.point([min(255, round(v * part / brightest)) for v in range(256)])
                                           for part in color])
    return result


def tint_list(text):
    """Read the value of --tint."""
    tints = []
    for tint in text.lower().split(","):
        tint = tint.strip()
        if tint != "all" and tint not in ALL_TINTS and not re.fullmatch("#[0-9a-f]{6}", tint):
            raise ValueError(f"unknown color '{tint}', use {', '.join(ALL_TINTS)}, all or #rrggbb")
        tints += [t for t in (ALL_TINTS if tint == "all" else [tint]) if t not in tints]
    return tints


def tinted_name(name, tint):
    """Add the color to the name, short enough for the clock."""
    ending = "_" + tint.strip("#") if tint else ""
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


def encode_bmp(image):
    """Write an uncompressed BMP with the smallest palette and bit depth the clock can read."""
    width, height = image.size
    data = image.tobytes()
    pixels = [to_display_color(data[i:i + 3]) for i in range(0, len(data), 3)]
    palette = sorted(set(pixels), key=lambda c: (c[0] * 3 + c[1] * 6 + c[2], c))
    index = {color: number for number, color in enumerate(palette)}
    # No 1 bit: the firmware can replace the color of those images
    bits = 2 if len(palette) <= 4 else 4 if len(palette) <= 16 else 8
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


def encode_icon(image):
    """Write a BMP with 16 bits per pixel and transparency, the clock face shows through."""
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return encode_bmp(image.convert("RGB"))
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
        print(f"  Note: the name is too long for the clock, using {name}")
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
        if name not in EXTRAS + ["unknown"] and not content_box(on_black(image) if weather else image) \
                and not (weather and image.getchannel("A").getextrema()[1]):
            raise FaceError(f"The image for {name} is completely black or empty.")


def is_weather(images):
    return any(name in images for name in WEATHER_NAMES)


def finish(images, colors, enlarge):
    """Scale the images and reduce their colors, the result is what the clock shows."""
    if is_weather(images):
        return {name: reduce_icon(image, colors) for name, image in scale_icons(images, enlarge).items()}
    return {name: reduce_colors(image, colors) for name, image in scale_all(images, enlarge).items()}


def encode(images):
    return {name: (encode_icon if image.mode == "RGBA" else encode_bmp)(image)
            for name, image in images.items()}


def clock_size(packed):
    """The space a file needs on the clock in KB."""
    return -(-len(packed) // BLOCK) * BLOCK // 1024


def make_face(folder, images, name, colors, enlarge):
    """Build one face or icon pack and write it to the folder. Returns the path of the file."""
    images = finish(images, colors, enlarge)
    measured = [image for key, image in images.items() if key not in EXTRAS]
    print(f"  {'Icons' if is_weather(images) else 'Digits'} are up to {max(i.width for i in measured)} x "
          f"{max(i.height for i in measured)} pixels, {colors} colors per image")
    name = face_name(name)
    tar = make_tar(encode(images))
    packed = min(filter(None, (gzip_builtin(tar, name + ".tar"), gzip_7zip(tar, name + ".tar"))), key=len)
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
        raise FaceError(f"Cannot open {os.path.basename(path)}: {error}")
    return images


def stored_colors(images):
    """How many colors per image are needed to keep all of them, for faces that are finished already."""
    most = max(len(few_colors(image.convert("RGB"), 256) or range(256)) for image in images.values())
    return next(number for number, _ in COLOR_CHOICES if number >= most)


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
    raise FaceError(f"Font not found: {text}" + (f"\nDid you mean: {', '.join(similar)}" if similar else ""))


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
        raise FaceError(f"Cannot use the font {os.path.basename(path)}: {error}")
    if len({images[digit].tobytes() for digit in DIGITS}) < 10:
        raise FaceError(f"The font {os.path.basename(path)} has no digits.")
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
            name = re.sub(f"_({'|'.join(ALL_TINTS)})$", "", name)
            faces.append((os.path.dirname(path), name[:MAX_NAME - 4] + "_new", unpack(path)))
        elif os.path.isfile(path):
            files.append(path)
        else:
            raise FaceError(f"Not found: {path}")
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
    failed = False
    for (folder, default, candidates), finished in zip(faces, archives):
        print(f"Folder: {folder}")
        try:
            images = load_face(candidates)
            name, colors, enlarge = options.name, options.colors, options.enlarge
            tints = options.tint or [None]
            if is_weather(images) and options.tint:
                raise FaceError("--tint works with clock faces only.")
            if finished:        # keep it as it is, unless something else is wanted
                enlarge = bool(enlarge)
            suggested = colors or (stored_colors(images) if finished else max(
                suggest_colors(tint_images(images, tint)) for tint in tints))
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
                          colors or suggested, enlarge is not False)
        except (FaceError, OSError) as error:
            print(f"Error: {error}")
            failed = True
        print()
    return int(failed)


FILE_KINDS = {"files": ("Images and finished faces", EXTENSIONS + list(ARCHIVES)), "image": ("Images", EXTENSIONS),
              "font": ("Fonts", FONT_EXTENSIONS)}


def patterns_for(extensions):
    return " ".join("*" + e for ext in extensions for e in (ext, ext.upper()))


def pick_on_linux(folder, kind):
    """Use the file dialog of the desktop. Returns the command, or None if there is none."""
    directory, (title, extensions) = kind == "folder", FILE_KINDS.get(kind, ("", ()))
    patterns = patterns_for(extensions)
    kde = shutil.which("kdialog")
    if kde and ("KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() or not shutil.which("zenity")):
        if directory:
            return [kde, "--getexistingdirectory", folder]
        return [kde, "--multiple", "--separate-output", "--getopenfilename", folder, f"{title} ({patterns})"]
    if shutil.which("zenity"):
        command = ["zenity", "--file-selection", "--separator=\n", "--filename=" + os.path.join(folder, "")]
        return command + (["--directory"] if directory else ["--multiple", f"--file-filter={title} | {patterns}"])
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

    back, card, field, line = "#12141a", "#1b1e27", "#262a36", "#3a4052"
    text, muted, accent, dark = "#eef0f6", "#989fb3", "#ff9f43", "#24160a"
    good, bad = "#5fd08a", "#ff7b72"

    root = tk.Tk()
    root.withdraw()
    root.title("Tubesmith")
    root.configure(bg=back)
    root.resizable(False, False)
    zoom = min(max(1, root.winfo_fpixels("1i") / 96), max(0.8, root.winfo_screenheight() / 880))

    def px(value):
        return round(value * zoom)

    pictures = {}       # tkinter forgets images nobody holds on to

    def photo(image):
        return tk.PhotoImage(data=b"P6 %d %d 255\n" % image.size + image.convert("RGB").tobytes(), format="ppm")

    icons = [photo(draw_logo(size, back)) for size in (64, 32, 16)]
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
            ImageDraw.Draw(mask).rounded_rectangle(
                (edge, edge, width * 4 - 1 - edge, height * 4 - 1 - edge), px(6) * 4, 255)
            big.paste(inner, (0, 0), mask)
            pictures[key] = photo(big.resize((width, height), Image.Resampling.LANCZOS))
        return pictures[key]

    class Button(tk.Label):
        """A flat round button for mouse and keyboard."""

        def __init__(self, parent, label, command, width, height=34, primary=False, size=13):
            super().__init__(parent, text=label, compound="center", bd=0, highlightthickness=0, padx=0, pady=0,
                             bg=parent["bg"], font=style(size, primary), takefocus=1, cursor="hand2")
            self.command, self.area, self.primary = command, (px(width), px(height)), primary
            self.enabled, self.chosen, self.hover, self.paint = True, False, False, None
            for event, hover in (("<Enter>", True), ("<Leave>", False)):
                self.bind(event, lambda _, hover=hover: self.show(hover=hover))
            for event in ("<FocusIn>", "<FocusOut>"):
                self.bind(event, lambda _: self.after_idle(self.show))
            for event in ("<ButtonRelease-1>", "<Return>", "<space>"):
                self.bind(event, self.press)
            self.show()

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
            fill = accent if strong else field
            if not self.enabled:
                fill = field
            elif self.hover:
                fill = "#ffb56b" if strong else line
            focus = self.focused()
            if self.paint:
                self.configure(image=swatch(self.paint, *self.area, self["bg"], text if self.chosen else
                                            muted if self.hover or focus else None))
                return
            color = "#6b7183" if not self.enabled else dark if strong else text
            self.configure(image=rounded(*self.area, fill, self["bg"], text if focus else None),
                           fg=color, cursor="hand2" if self.enabled else "arrow")

    titles = dict(WEATHER)
    state = {"weather": False, "busy": False, "folder": None, "shown": {}, "target": None, "timer": None,
             "step": 0, "paths": {False: {}, True: {}}, "names": {False: "", True: ""},
             "colors": {False: options.colors, True: options.colors}, "images": {},
             "finished": {False: False, True: False}, "tint": options.tint[0] if options.tint else None}
    name = tk.StringVar()
    enlarge = tk.BooleanVar(value=options.enlarge is not False)

    # ---- What the window does ----

    def tell(message, color=muted):
        status.configure(text=message, fg=color)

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

    def refresh(message="", color=muted):
        """Load the images again and show them the way the clock will."""
        weather = state["weather"]
        chosen = state["paths"][weather]
        state.update(images={}, shown={}, target=None)
        ready = False

        def action():
            for key, path in list(chosen.items()):
                try:
                    load(path)
                except FaceError:
                    del chosen[key]     # keep the other images
                    raise
            if chosen:
                images = load_images(chosen, weather)
                state["images"] = fill_weather(images) if weather else images
                shown = state["images"] if weather else tint_images(images, state["tint"])
                if state["colors"][weather] is None:
                    colors = stored_colors(images) if state["finished"][weather] else suggest_colors(shown)
                else:
                    colors = state["colors"][weather]
                state["used"] = colors
                state["shown"] = finish(shown, colors, enlarge.get())
                check_content(images, weather)

        problem, worked = guarded(action)
        missing = missing_images(chosen, weather)
        if not worked:
            message, color = problem, bad
        elif not chosen:
            message = "Choose a folder, or click a field to pick a single image."
        elif missing:
            wanted = ", ".join(titles.get(key[:2], key) for key in missing)
            message, color = f"{message}\nStill missing: {wanted}".strip(), accent
        else:
            ready = True
            size = clock_size(gzip_builtin(make_tar(encode(state["shown"])), "face.tar"))
            message = f"{message}\nReady, needs about {size} KB on the clock.".strip()
            color = good if color == muted else color
        create.show(enabled=ready)
        create_all.show(enabled=ready)
        reveal.grid_remove()
        tell(message, color)
        draw_all()

    def switch(weather):
        state["names"][state["weather"]] = name.get()
        state["weather"] = weather
        name.set(state["names"][weather])
        refresh()

    def open_paths(chosen, quiet=False):
        found = []
        problem, worked = guarded(lambda: found.extend(collect(chosen)))
        if not worked:
            return tell(problem, bad)
        folder, title, candidates = found[0]
        weather = has_weather_names(candidates)
        matched = {}
        notes, _ = guarded(lambda: matched.update(
            match_images(candidates, WEATHER_NAMES if weather else DIGITS + EXTRAS)))
        if not matched:
            refresh()
            if not quiet:
                tell("No fitting images found. Name them 0 to 9, am, pm, colon and space, or 01d, 01n, "
                     "02d ... for weather icons.", bad)
            return None
        finished = is_archive(chosen[0])
        return use(folder, title, matched, weather, notes, finished)

    def use(folder, title, matched, weather=False, notes="", finished=False):
        """Show a new set of images."""
        state["names"][state["weather"]] = name.get()
        state.update(folder=folder, weather=weather)
        state["paths"][weather] = matched
        state["colors"][weather] = options.colors
        state["finished"][weather] = finished
        state["tint"] = options.tint[0] if options.tint else None
        enlarge.set(options.enlarge is not False and not finished)      # a finished face stays as it is
        name.set(options.name or title)
        refresh(notes)

    def use_font(path):
        made = []
        problem, worked = guarded(lambda: made.append(font_face(path)))
        if not worked:
            return tell(problem, bad)
        title, images = made[0]
        folder = state["folder"] or own_folder()
        return use(folder, face_name(title), match_images(images, DIGITS + EXTRAS))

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
            initialdir=start, parent=parent, filetypes=[(title, patterns_for(extensions)), ("All files", "*")]))

    def choose_and_open(kind):
        chosen = choose(kind)
        if chosen:
            open_paths(chosen)

    def choose_slot(key):
        chosen = choose("image")
        if chosen:
            state["folder"] = state["folder"] or os.path.dirname(chosen[0])
            state["paths"][state["weather"]][key] = chosen[0]
            state["finished"][state["weather"]] = False
            if not name.get():
                name.set("my_weather" if state["weather"] else "my_face")
            refresh()

    def set_tint(tint):
        state["tint"] = tint
        refresh()

    def own_color():
        start = "#%02x%02x%02x" % TINTS.get(state["tint"], TINTS["white"])
        kde = shutil.which("kdialog") if sys.platform.startswith("linux") else None
        chosen = ask_desktop([kde, "--getcolor", "--default", start]) if kde else None
        if chosen is None:
            chosen = [colorchooser.askcolor(start, parent=root)[1]]
        if chosen and chosen[0]:
            set_tint(chosen[0].lower()[:7])

    def choose_font():
        """A list of all installed fonts with a preview."""
        tell("Looking for fonts ...")
        root.update_idletasks()
        fonts = state.setdefault("fonts", None) or installed_fonts()
        state["fonts"] = fonts
        refresh()
        window = tk.Toplevel(root, bg=back)
        window.title("Choose a font")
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

        tk.Label(window, text="Choose a font", bg=back, fg=text, font=style(20, True)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=px(20), pady=(px(16), px(8)))
        field_box = tk.Frame(window, bg=field)
        field_box.grid(row=1, column=0, sticky="ew", padx=(px(20), px(12)))
        find = tk.Entry(field_box, textvariable=search, bg=field, fg=text, insertbackground=text, relief="flat",
                        bd=0, highlightthickness=0, font=style(14), width=26)
        find.pack(fill="x", padx=px(10), pady=px(8))
        names = tk.Listbox(window, bg=card, fg=text, font=style(13), bd=0, highlightthickness=0, relief="flat",
                           selectbackground=accent, selectforeground=dark, activestyle="none", height=14,
                           exportselection=False)
        names.grid(row=2, column=0, sticky="nsew", padx=(px(20), px(12)), pady=(px(8), 0))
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
        window.geometry(f"+{root.winfo_rootx() + px(60)}+{root.winfo_rooty() + px(60)}")
        find.focus_set()

    def set_colors(number):
        state["colors"][state["weather"]] = number
        refresh()

    def toggle_enlarge():
        enlarge.set(not enlarge.get())
        refresh()

    def create_face(tints=None):
        tell("Working ...")
        root.update_idletasks()
        made, weather = [], state["weather"]
        wanted = name.get().strip() or os.path.basename(state["folder"])

        def action():
            for tint in tints or [None if weather else state["tint"]]:
                images = state["images"] if weather else tint_images(state["images"], tint)
                made.append(make_face(state["folder"], images, tinted_name(wanted, tint), state["used"], enlarge.get()))

        message, worked = guarded(action)
        if not worked:
            return tell(message, bad)
        state["target"] = made[0]
        if tints:
            result = f"Saved {len(made)} files, one per color."
        else:
            result = f"Saved {os.path.basename(made[0])}, {os.path.getsize(made[0]) / 1024:.1f} KB."
        kind = "weather icons" if weather else "a clock face"
        tell(f"{result}\nUpload it in the web interface of the clock as {kind}.", good)
        return reveal.grid()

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
        else:
            keys = time.strftime("%H%M%S")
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
                stage.create_text(x + tube[0] // 2, y + px(112), text="21\u00b0", fill=text, font=style(26, True))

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
        back_image = Image.new("RGB", (slot_size[0] * 4, slot_size[1] * 4), card)
        ImageDraw.Draw(back_image).rounded_rectangle(
            (0, 0, slot_size[0] * 4 - 1, slot_size[1] * 4 - 1), px(10) * 4,
            line if hover else BLACK if image else field)
        back_image = back_image.resize(slot_size, Image.Resampling.LANCZOS)
        if image:
            factor = min((slot_size[0] - px(14)) / image.width, (slot_size[1] - px(14)) / image.height)
            small = image.resize((max(1, round(image.width * factor)), max(1, round(image.height * factor))),
                                 Image.Resampling.LANCZOS)
            corner = ((slot_size[0] - small.width) // 2, (slot_size[1] - small.height) // 2)
            mask = small.getchannel("A") if small.mode == "RGBA" else None
            if missing:         # borrowed from the other time of day
                mask = mask.point(lambda v: v * 2 // 5)
            back_image.paste(small.convert("RGB"), corner, mask)
        pictures["slot", key] = photo(back_image)
        label.configure(image=pictures["slot", key], text="" if image else "+")
        needed = missing_images(state["paths"][state["weather"]], state["weather"])
        caption.configure(fg=accent if key in needed else muted)

    slots = {}

    def build_slots():
        for child in grid.winfo_children():
            child.destroy()
        slots.clear()
        weather = state["weather"]
        if weather:
            rows = [[(code + "d", title) for code, title in WEATHER] + [("unknown", "unknown")],
                    [(code + "n", "night") for code, _ in WEATHER]]
        else:
            rows = [[(digit, digit) for digit in DIGITS], [(extra, extra) for extra in EXTRAS]]
        for row, entries in enumerate(rows):
            for column, (key, title) in enumerate(entries):
                label = tk.Label(grid, compound="center", bg=card, fg=muted, bd=0, padx=0, pady=0, cursor="hand2",
                                 font=style(24), highlightthickness=0)
                label.grid(row=row * 2, column=column, padx=px(3), pady=(px(6), 0))
                caption = tk.Label(grid, text=title, bg=card, fg=muted, font=style(11), bd=0, pady=0)
                caption.grid(row=row * 2 + 1, column=column, pady=(px(2), 0))
                slots[key] = (label, caption)
                label.bind("<Enter>", lambda _, key=key: draw_slot(key, True))
                label.bind("<Leave>", lambda _, key=key: draw_slot(key))
                label.bind("<ButtonRelease-1>", lambda _, key=key: None if state["busy"] else choose_slot(key))
        grid.columnconfigure(list(range(10)), minsize=px(82), uniform="slot")
        hint = "Click a field to pick or replace an image."
        if weather:
            hint += " Night icons are optional."
        tk.Label(grid, text=hint, bg=card, fg=muted, font=style(12)).grid(
            row=4, column=0, columnspan=10, sticky="w", padx=px(4), pady=(px(8), 0))

    def draw_all():
        weather = state["weather"]
        if ("01d" in slots) != weather or not slots:
            build_slots()
        for key in slots:
            draw_slot(key)
        for kind, button in kinds.items():
            button.show(chosen=kind == weather)
        for tint, button in tints.items():
            own = state["tint"] and state["tint"].startswith("#")
            button.show(chosen=tint == state["tint"] or tint == "own" and bool(own))
        for part in (color_title, color_row, create_all, font_button):
            part.grid_remove() if weather else part.grid()
        chosen = state["used"] if state["shown"] else None
        for number, button in chips.items():
            button.show(chosen=number == chosen)
        quality.configure(text=dict(COLOR_CHOICES).get(chosen, f"{chosen} colors" if chosen else
                                                       "suggested after you choose images"))
        size_switch.show(chosen=enlarge.get())
        size_switch.configure(text="On" if enlarge.get() else "Off")
        create.configure(text="Create weather icons" if weather else "Create clock face")
        draw_tubes()

    def make_card(row, height):
        frame = tk.Frame(root, bg=card, width=px(860), height=px(height))
        frame.grid(row=row, column=0, padx=px(24), pady=(0, px(12)))
        frame.grid_propagate(False)
        tk.Label(frame, image=rounded(px(860), px(height), card, back, radius=16), bd=0).place(x=0, y=0)
        return frame

    header = tk.Frame(root, bg=back)
    header.grid(row=0, column=0, sticky="ew", padx=px(24), pady=(px(16), px(12)))
    header.columnconfigure(0, weight=1)
    pictures["logo"] = photo(draw_logo(px(34), back))
    heading = tk.Label(header, text="  Tubesmith", image=pictures["logo"], compound="left", bg=back, fg=text,
                       font=style(24, True))
    heading.grid(row=0, column=0, sticky="w")
    kinds = {False: Button(header, "Clock face", lambda: switch(False), 118),
             True: Button(header, "Weather icons", lambda: switch(True), 136)}
    kinds[False].grid(row=0, column=1, padx=px(8))
    kinds[True].grid(row=0, column=2)

    stage = tk.Canvas(root, width=px(860), height=px(178), bg=back, bd=0, highlightthickness=0)
    stage.grid(row=1, column=0, padx=px(24), pady=(0, px(12)))

    overview = make_card(2, 288)
    overview.columnconfigure(0, weight=1)
    tk.Label(overview, text="Images", bg=card, fg=text, font=style(15, True)).grid(
        row=0, column=0, sticky="w", padx=px(20), pady=(px(12), 0))
    Button(overview, "Choose folder", lambda: choose_and_open("folder"), 130).grid(row=0, column=2, pady=(px(12), 0))
    font_button = Button(overview, "Use a font", choose_font, 110)
    font_button.grid(row=0, column=1, padx=px(8), pady=(px(12), 0))
    Button(overview, "Choose files", lambda: choose_and_open("files"), 120).grid(
        row=0, column=3, padx=(px(8), px(16)), pady=(px(12), 0))
    grid = tk.Frame(overview, bg=card)
    grid.grid(row=1, column=0, columnspan=4, sticky="w", padx=px(16))

    settings = make_card(3, 144)
    settings.columnconfigure(2, weight=1)
    titles_of_rows = []
    for row, title in enumerate(("Name", "Color", "Quality")):
        titles_of_rows.append(tk.Label(settings, text=title, bg=card, fg=muted, font=style(13)))
        titles_of_rows[-1].grid(row=row, column=0, sticky="w", padx=(px(20), px(16)),
                                pady=(px(12) if row == 0 else px(6), 0))
    color_title = titles_of_rows[1]
    color_row = tk.Frame(settings, bg=card)
    color_row.grid(row=1, column=1, columnspan=2, sticky="w", pady=(px(6), 0))
    tints = {None: Button(color_row, "Original", lambda: set_tint(None), 84, 32)}
    for tint in ALL_TINTS:
        tints[tint] = Button(color_row, "", lambda tint=tint: set_tint(tint), 38, 32)
        tints[tint].paint = [TINTS[tint]] if tint in TINTS else [MIXED[key] for key in "164253"]
    tints["own"] = Button(color_row, "Other ...", own_color, 84, 32)
    for button in tints.values():
        button.pack(side="left", padx=(0, px(7)))
    box = tk.Label(settings, image=rounded(px(348), px(34), field, card), bg=card, bd=0)
    box.grid(row=0, column=1, sticky="w", pady=(px(12), 0))
    entry = tk.Entry(settings, textvariable=name, bg=field, fg=text, insertbackground=text, relief="flat", bd=0,
                     highlightthickness=0, font=style(14), selectbackground=accent, selectforeground=dark)
    entry.place(in_=box, x=px(12), rely=0.5, anchor="w", width=px(324))
    for event, border in (("<FocusIn>", accent), ("<FocusOut>", None)):
        entry.bind(event, lambda _, border=border: box.configure(
            image=rounded(px(348), px(34), field, card, border)))
    row_of_chips = tk.Frame(settings, bg=card)
    row_of_chips.grid(row=2, column=1, sticky="w", pady=(px(6), 0))
    chips = {}
    for number, _ in COLOR_CHOICES:
        chips[number] = Button(row_of_chips, str(number), lambda number=number: set_colors(number), 64, 32)
        chips[number].pack(side="left", padx=(0, px(7)))
    quality = tk.Label(settings, bg=card, fg=muted, font=style(12))
    quality.grid(row=2, column=2, sticky="w", padx=px(8), pady=(px(6), 0))
    size_row = tk.Frame(settings, bg=card)
    size_row.grid(row=0, column=2, sticky="e", padx=px(16), pady=(px(12), 0))
    tk.Label(size_row, text="Enlarge small images", bg=card, fg=muted, font=style(13)).pack(side="left", padx=px(10))
    size_switch = Button(size_row, "On", toggle_enlarge, 64, 32)
    size_switch.pack(side="left")

    footer = tk.Frame(root, bg=back)
    footer.grid(row=4, column=0, sticky="ew", padx=px(24), pady=(px(2), px(16)))
    footer.columnconfigure(0, weight=1)
    status = tk.Label(footer, bg=back, fg=muted, font=style(12), justify="left", anchor="w", height=3,
                      wraplength=px(350))
    status.grid(row=0, column=0, sticky="w")
    reveal = Button(footer, "Open folder", open_target, 116, 44)
    reveal.grid(row=0, column=1, padx=px(8))
    create_all = Button(footer, "All 6 colors", lambda: create_face(ALL_TINTS), 116, 44)
    create_all.grid(row=0, column=2, padx=(0, px(8)))
    create = Button(footer, "Create clock face", create_face, 230, 44, primary=True, size=15)
    create.grid(row=0, column=3)

    state["used"] = None
    refresh()
    if options.font:
        use_font(find_font(options.font))
    else:
        open_paths(paths, quiet=not options.paths)
    tick()
    root.update_idletasks()
    left = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    top = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
    root.geometry(f"+{max(0, left)}+{max(0, top)}")
    root.deiconify()
    root.mainloop()
    return 0


def draw_logo(size, around=None):
    """A glowing 8 in a tube, for the window and the program file."""
    big = Image.new("RGBA", (256, 256), around or (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle((36, 4, 220, 252), 60, "#ff9f43")
    draw.rounded_rectangle((52, 20, 204, 236), 46, "#24160a")
    for box in ((92, 48, 164, 68), (92, 118, 164, 138), (92, 188, 164, 208),
                (76, 62, 96, 124), (160, 62, 180, 124), (76, 132, 96, 194), (160, 132, 180, 194)):
        draw.rounded_rectangle(box, 9, "#ff9f43")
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
                                                        "#rrggbb, colored or all, also a list like red,blue")
    parser.add_argument("--colors", type=int, metavar="N", help="colors per image, 2 to 256")
    parser.add_argument("--enlarge", action="store_true", default=None, help="also enlarge small images (default)")
    parser.add_argument("--no-enlarge", dest="enlarge", action="store_false", help="only shrink images")
    parser.add_argument("--yes", action="store_true", help="do not ask, use the suggested values")
    parser.add_argument("--gui", action="store_true", help="open a window")
    parser.add_argument("--version", action="version", version=f"Tubesmith {VERSION}")
    options = parser.parse_args()
    if is_program() and not options.yes and not (sys.stdin and sys.stdin.isatty()):
        options.gui = True      # started with the mouse, there is no terminal to ask in
    if options.colors is not None and not 2 <= options.colors <= 256:
        parser.error("--colors must be between 2 and 256")
    if options.tint is not None:
        try:
            options.tint = tint_list(options.tint)
        except ValueError as error:
            parser.error(f"--tint: {error}")
    mouse = started_by_mouse()
    paths = options.paths or [own_folder()]
    try:
        if Image is None or not hasattr(Image, "Resampling"):
            command = "py -m pip install --upgrade pillow" if os.name == "nt" else \
                "sudo apt install python3-pil   (or: python3 -m pip install --upgrade pillow)"
            raise FaceError(f"Pillow 9.1 or newer is missing. Install it with:\n  {command}")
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
