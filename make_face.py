#!/usr/bin/env python3
"""Turn images into a small clock face for IPS tube clocks.

Works on Linux and Windows, in one of these ways:
  - put this file into the folder with your images and start it
  - drag the images, or whole folders, onto this file
  - run it in a terminal with the images or folders as arguments
The images are scaled to fit the 135x240 display and packed as <name>.tar.gz, ready to
upload in the web interface of the clock. Your images are not changed.

Images: 0 to 9, optional am, pm, colon and space (png, bmp, jpg, gif, webp or tif).
Needs Python 3.8 or newer and Pillow. The window needs tkinter, the terminal does not.

Options:
  make_face.py [paths ...] [--name NAME] [--colors N] [--enlarge | --no-enlarge] [--yes] [--gui]
    paths         folders (one face each) or the images of one face,
                  default is the folder this file is in
    --name NAME   name of the face, default is the name of the folder
    --colors N    colors per image, 2 to 256 (fewer = smaller file)
    --enlarge     also enlarge small images (default), --no-enlarge only shrinks
    --yes         do not ask, use the suggested value for everything not given
    --gui         open a window instead of asking in the terminal
"""
import argparse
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
    from PIL import Image, ImageOps
except ImportError:
    Image = None

WIDTH, HEIGHT = 135, 240
DIGITS = [str(n) for n in range(10)]
EXTRAS = ["am", "pm", "colon", "space"]
# Similar pictures next to each other compress a little better
PACK_ORDER = "1 7 4 0 8 6 5 9 3 2 am pm colon space".split()
EXTENSIONS = [".png", ".bmp", ".tif", ".tiff", ".webp", ".gif", ".jpg", ".jpeg"]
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


def find_images(paths):
    found = {}
    for path in sorted(paths):
        stem, ext = os.path.splitext(os.path.basename(path).lower())
        if stem in DIGITS + EXTRAS and ext in EXTENSIONS and os.path.isfile(path):
            found.setdefault(stem, []).append((EXTENSIONS.index(ext), path))
    images = {}
    for stem, candidates in found.items():
        candidates.sort()
        images[stem] = candidates[0][1]
        if len(candidates) > 1:
            print(f"  Note: several images for '{stem}', using {os.path.basename(candidates[0][1])}")
    missing = [d for d in DIGITS if d not in images]
    if missing:
        raise FaceError(f"Missing images: {', '.join(missing)}\n"
                        "A face needs one image per digit, named 0 to 9 (for example 0.png).")
    missing = [e for e in EXTRAS if e not in images]
    if missing:
        print(f"  Note: no image for {', '.join(missing)}, the clock shows black there")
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


def load(path):
    """Open an image as RGB, with transparent parts on black."""
    try:
        image = read_palette_bmp(path)
        if image:
            return image
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise FaceError(f"Cannot read {os.path.basename(path)}: {error}")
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
    common = min(fit(images[digit]) for digit in DIGITS)
    if 1 < common and (common < 1.05 or not enlarge):
        common = 1      # (nearly) full size already, scaling would only blur it
    return {name: scale(image, min(common, fit(image))) for name, image in images.items()}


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


def suggest_colors(images):
    """Few colors for plain shapes, more for colorful images."""
    needed = 0
    for image in images.values():
        small = image.point(lambda v: v & 0xE0)     # similar shades count as one color
        counts = sorted((n for n, _ in small.getcolors(512)), reverse=True)
        covered = 0
        for number, count in enumerate(counts, 1):
            covered += count
            if covered >= 0.93 * image.width * image.height:
                needed = max(needed, number)
                break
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


def make_tar(files):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in PACK_ORDER:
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
                           stderr=subprocess.DEVNULL)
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


def load_face(candidates):
    paths = find_images(candidates)
    images = {key: load(path) for key, path in paths.items()}
    if not all(content_box(images[digit]) for digit in DIGITS):
        raise FaceError("At least one digit is completely black.")
    return crop_borders(images)


def make_face(folder, images, name, colors, enlarge):
    """Build one face and write it to the folder. Returns the finished images."""
    images = {key: reduce_colors(image, colors) for key, image in scale_all(images, enlarge).items()}
    files = {key: encode_bmp(image) for key, image in images.items()}
    widths = [images[digit].width for digit in DIGITS]
    heights = [images[digit].height for digit in DIGITS]
    print(f"  Digits are up to {max(widths)} x {max(heights)} pixels, {colors} colors per image")
    name = face_name(name)
    tar = make_tar(files)
    packed = min(filter(None, (gzip_builtin(tar, name + ".tar"), gzip_7zip(tar, name + ".tar"))), key=len)
    target = os.path.join(folder, name + ".tar.gz")
    with open(target, "wb") as file:
        file.write(packed)
    blocks = -(-len(packed) // BLOCK)
    print(f"Done: {target}\n  {len(packed)} bytes, uses {blocks * BLOCK // 1024} KB on the clock")
    return images


def collect(paths):
    """Sort the paths into faces: every folder is one, all single images together are one."""
    faces, files = [], []
    for path in map(os.path.abspath, paths):
        if os.path.isdir(path):
            faces.append((path, [os.path.join(path, entry) for entry in os.listdir(path)]))
        elif os.path.isfile(path):
            files.append(path)
        else:
            raise FaceError(f"Not found: {path}")
    if files:
        faces.append((os.path.dirname(files[0]), files))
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
    faces = collect(paths)
    if options.name and len(faces) > 1:
        raise FaceError("--name works with one face at a time only.")
    asking = sys.stdin is not None and sys.stdin.isatty() and not options.yes
    failed = False
    for folder, candidates in faces:
        print(f"Folder: {folder}")
        try:
            images = load_face(candidates)
            name, colors, enlarge = options.name, options.colors, options.enlarge
            suggested = colors or suggest_colors(images)
            if asking and name is None:
                name = ask("Name of the face", os.path.basename(folder), str)
            if asking and colors is None:
                print("Colors per image, fewer make a smaller file:")
                for number, text in COLOR_CHOICES:
                    print(f"  {number:3}  {text}")
                colors = ask("Number of colors", str(suggested), color_count)
            if asking and enlarge is None and min(fit(images[digit]) for digit in DIGITS) >= 1.05:
                enlarge = ask("The images are smaller than the display. Enlarge them? (y/n)", "y", yes_or_no)
            make_face(folder, images, name or os.path.basename(folder), colors or suggested, enlarge is not False)
        except (FaceError, OSError) as error:
            print(f"Error: {error}")
            failed = True
        print()
    return int(failed)


def run_window(options, paths):
    """The optional window. Raises ImportError or tkinter.TclError if there is no way to show one."""
    import tkinter as tk
    from tkinter import filedialog, ttk

    root = tk.Tk()
    root.title("Make a clock face")
    root.columnconfigure(1, weight=1)
    state = {"folder": None, "images": None, "previews": []}
    source, name = tk.StringVar(value="Choose a folder or the images of a face."), tk.StringVar()
    colors, enlarge = tk.StringVar(), tk.BooleanVar(value=options.enlarge is not False)

    def show(text):
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.insert("end", text)
        log.configure(state="disabled")

    def run(action):
        """Run something that prints, and show the text in the window."""
        show("Working ...")
        root.update()
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            try:
                action()
            except (FaceError, OSError) as error:
                print(f"Error: {error}")
        show(text.getvalue())

    def preview(images):
        state["previews"] = []
        for child in strip.winfo_children():
            child.destroy()
        for key in DIGITS + EXTRAS:
            if key in images:
                small = images[key].resize((max(1, images[key].width // 2), max(1, images[key].height // 2)))
                data = b"P6 %d %d 255\n" % small.size + small.tobytes()
                state["previews"].append(tk.PhotoImage(data=data, format="ppm"))
                tk.Label(strip, image=state["previews"][-1], bg="black", bd=0).pack(side="left", padx=2)

    def open_paths(chosen):
        def action():
            state["images"] = None
            create.configure(state="disabled")
            preview({})
            folder, candidates = collect(chosen)[0]
            source.set(folder)
            images = load_face(candidates)
            state.update(folder=folder, images=images)
            name.set(options.name or os.path.basename(folder))
            colors.set(str(options.colors or suggest_colors(images)))
            preview(scale_all(images, enlarge.get()))
            create.configure(state="normal")
            print("Ready. Check the settings and create the face.")
        run(action)

    def choose_folder():
        chosen = filedialog.askdirectory(initialdir=state["folder"] or os.getcwd())
        if chosen:
            open_paths([chosen])

    def choose_images():
        pattern = " ".join("*" + e for ext in EXTENSIONS for e in (ext, ext.upper()))
        chosen = filedialog.askopenfilenames(initialdir=state["folder"] or os.getcwd(),
                                             filetypes=[("Images", pattern), ("All files", "*")])
        if chosen:
            open_paths(list(chosen))

    def create_face():
        def action():
            try:
                number = color_count(colors.get().split(" ")[0])
            except ValueError as error:
                raise FaceError(str(error))
            preview(make_face(state["folder"], state["images"], name.get(), number, enlarge.get()))
        run(action)

    pad = {"padx": 8, "pady": 4}
    ttk.Label(root, textvariable=source, wraplength=640).grid(row=0, column=0, columnspan=2, sticky="w", **pad)
    buttons = ttk.Frame(root)
    buttons.grid(row=1, column=0, columnspan=2, sticky="w", **pad)
    ttk.Button(buttons, text="Choose folder ...", command=choose_folder).pack(side="left")
    ttk.Button(buttons, text="Choose images ...", command=choose_images).pack(side="left", padx=8)
    ttk.Label(root, text="Name").grid(row=2, column=0, sticky="w", **pad)
    ttk.Entry(root, textvariable=name).grid(row=2, column=1, sticky="ew", **pad)
    ttk.Label(root, text="Colors per image").grid(row=3, column=0, sticky="w", **pad)
    ttk.Combobox(root, textvariable=colors, values=[f"{number} - {text}" for number, text in COLOR_CHOICES]
                 ).grid(row=3, column=1, sticky="ew", **pad)
    ttk.Checkbutton(root, text="Enlarge images that are smaller than the display", variable=enlarge
                    ).grid(row=4, column=1, sticky="w", **pad)
    create = ttk.Button(root, text="Create face", command=create_face, state="disabled")
    create.grid(row=5, column=1, sticky="w", **pad)
    strip = tk.Frame(root, height=120)
    strip.grid(row=6, column=0, columnspan=2, sticky="w", **pad)
    log = tk.Text(root, height=7, width=100, state="disabled", wrap="word")
    log.grid(row=7, column=0, columnspan=2, sticky="nsew", **pad)
    root.rowconfigure(7, weight=1)
    if paths:
        root.after(50, open_paths, paths)
    root.mainloop()
    return 0


def started_by_mouse():
    """True after a double click or drag and drop, False in a terminal or script."""
    if os.name == "nt":
        return sys.stdin is None or sys.stdin.isatty() and "PROMPT" not in os.environ \
            and all(os.path.isabs(arg) for arg in sys.argv[1:])
    return len(sys.argv) == 1 and not (sys.stdin and sys.stdin.isatty())


def main():
    parser = argparse.ArgumentParser(description="Turn images into a clock face (.tar.gz).")
    parser.add_argument("paths", nargs="*", help="folders (one face each) or the images of one face, "
                                                 "default is the folder this file is in")
    parser.add_argument("--name", help="name of the face, default is the name of the folder")
    parser.add_argument("--colors", type=int, metavar="N", help="colors per image, 2 to 256")
    parser.add_argument("--enlarge", action="store_true", default=None, help="also enlarge small images (default)")
    parser.add_argument("--no-enlarge", dest="enlarge", action="store_false", help="only shrink images")
    parser.add_argument("--yes", action="store_true", help="do not ask, use the suggested values")
    parser.add_argument("--gui", action="store_true", help="open a window")
    options = parser.parse_args()
    if options.colors is not None and not 2 <= options.colors <= 256:
        parser.error("--colors must be between 2 and 256")
    mouse = started_by_mouse()
    paths = options.paths or [os.path.dirname(os.path.abspath(__file__))]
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
