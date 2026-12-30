<p align="center">
<a href="README.md">🏠 Start</a> &nbsp;•&nbsp; <b>🛠️ Tubesmith</b> &nbsp;•&nbsp; <a href="FACES.md">🕒 Ready-made faces</a>
</p>

<p align="center">
<img src="docs/tubesmith.png" alt="The Tubesmith logo: three tubes with the digits 1, 2 and 3" width="128">
</p>

<h1 align="center">Tubesmith</h1>

<p align="center">
<b>Make your own faces for IPS tube clocks.</b><br>
Turn your images, or just a font, into a finished <code>*.tar.gz</code> for your clock.<br>
Free for Windows and Linux, nothing to install.
</p>

<p align="center">
<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/releases/latest/download/Tubesmith-Windows.exe"><b>⬇ Download for Windows</b></a>
&nbsp;&nbsp;•&nbsp;&nbsp;
<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/releases/latest/download/Tubesmith-Linux"><b>⬇ Download for Linux</b></a>
</p>

<p align="center">
<a href="#features">Features</a> •
<a href="#getting-started">Getting started</a> •
<a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
<img src="docs/tubesmith.gif" alt="The window of Tubesmith: photos of digits, the same without background and in front of a picture, an image being dragged, the image editor, random colors, the effects, a finished face, weather icons and the light theme" width="700">
</p>

The clock needs the [firmware of judge2005](https://github.com/judge2005/EleksTubeIPS). Faces and program are made for and tested with a NovelLife watch.

## Features
| | |
| --- | --- |
| 🖱️ **Drag and drop** | Drop images, a folder, a font or a finished face into the window. Tubesmith finds out which image is which, or you drag them to the right field. |
| ✂️ **Image editor** | Move, zoom, rotate, mirror and crop, erase parts and correct brightness, contrast and saturation. Every step can be undone. |
| 🪄 **Remove backgrounds** | For all images with one click, fine-tune with tolerance and eraser, or click a color to remove it. Works best with plain backgrounds. |
| 🌄 **Backgrounds** | Put a picture or a color behind all images, or another one behind a single image. Tubesmith cuts out the digits and combines them with it. |
| 🔢 **Split an image** | One large image with all digits is cut into single ones automatically. |
| 📂 **Open and continue** | Open a finished `*.tar.gz` to change it, or save your work as a project and continue later. |
| 🕒 **Live preview** | See your face on six tubes with the current time, exactly as the clock will show it. |
| 🔤 **Any font** | Pick a font of your computer and get a complete face with AM, PM and colon. |
| 🎨 **Any color** | ⬜ 🟥 🟩 🟨 🟦 🌈 or your own color. Every click on 🌈 mixes new random colors. All six at once are in the menu next to *Create clock face*. |
| ✨ **Effects** | Neon, gold, fire, ice, comic, old screen and more: 16 ready-made looks and 30 single effects that you can combine and adjust, for all images or only for one. Or let *Surprise* mix something new. |
| ⛅ **Weather icons** | Build your own icon pack, with transparent background and night icons. |
| 🖼️ **Slide shows** | Up to ten photos for the slide show of the clock, cut to the size of the tubes. |
| 🎞️ **Preview as GIF or PNG** | Save a moving preview that works in a README on GitHub. You choose which images are in it. |
| 🩺 **Check a file** | Find out if the clock can use a `*.tar.gz` and if it could be smaller. One click saves an improved copy that looks the same. |
| 🪶 **Small files** | Scales, crops and picks the number of colors by itself, so more faces fit on your clock. You see the size before you save. |
| 🌍 **12 languages** | English, German, Spanish, French, Italian, Polish, Portuguese, Turkish, Russian, Chinese, Japanese and Korean. Tubesmith starts in the language of your system. |
| ⚙️ **Settings** | Language, dark, light or OLED theme, 12 or 24 hours, a fixed folder for finished files and more. |

## Getting started
### Start
Nothing to install, just download and start it.

- **Windows:** double-click `Tubesmith-Windows.exe`, or drag your images or a folder onto it. Windows may warn about an unknown publisher, because the program is not signed. Choose *More info* and *Run anyway* to start it.
- **Linux:** make the file executable (`chmod +x Tubesmith-Linux`) and start it.

If you put the program into the folder with your images, it opens them right away.

### Edit your images
1. Drag your images into the window. The names do not matter, but good names save you the sorting.
2. Click *Remove backgrounds* if they have one.
3. Click an image to edit it. The bright area is what the tube shows: drag to move, turn the mouse wheel to zoom. Each tool shows its own settings.
4. If you like, click the *background* field and choose a picture or a color for all images. Click it again to move or zoom the picture. *Size of all* leaves more room around the digits.
5. *Choose effects* gives your images a new look. Click a ready-made one or combine single effects, each has its own settings. *Only this image* changes just the image you see, together with the effects of all images or without them. One of the effects is a *Background* with a color or a picture, it goes before the one in the *background* field.
6. Click *Create clock face* and upload the `*.tar.gz` in the web interface of the clock.

To change a finished face, open its `*.tar.gz` with *Open .tar.gz* or drop it into the window. The result is saved with a new name, so the old file stays. *Save project* keeps the images in full quality and every change in one `*.tubesmith` file, only the finished `*.tar.gz` is made as small as possible. A project is a normal ZIP archive.

If you need the finished images for another program, *Save the images as PNG* in the menu next to *Create clock face* saves them with all colors.

### Save a preview
*Save GIF* next to the tubes saves your face as a moving GIF or as one PNG with all images. Choose which images are in it, one after the other or all six tubes with a running clock, as shown or in all six colors. You see the result and its size before you save.

### Slide shows
Choose *Slide show* and add your photos. They fill the whole tube, click one to choose the part you see. The clock always needs ten pictures, so Tubesmith repeats yours if there are fewer. Upload the `*.tar.gz` in the web interface of the clock as a slide show. If you do not need this, hide it in the settings.

### Check a file
Every `*.tar.gz` you open is checked right away. The page with the check mark at the top shows the details or checks any other file. Tubesmith looks for everything the firmware needs, such as names, sizes and image formats, and tries if the same images fit in a smaller file. *Save improved copy* repairs what can be repaired and writes a new file next to the old one, which stays as it is.

<details>
<summary><b>Keys and mouse</b></summary>

| | |
| --- | --- |
| Drag an image to another field | Swap the two images |
| Drop a picture on the *background* field | Use it behind all images, a file named `background` goes there by itself |
| Right-click an image | Replace or remove it, give it own effects, undo its changes |
| `Ctrl` + `V` | Paste an image from the clipboard |
| `Ctrl` + `Z` | Undo |
| Editor: arrow keys | Move by one pixel, with `Shift` by ten |
| Editor: right mouse button | Move the image while another tool is active |
| Editor: `Page Up`, `Page Down` | Previous and next image |
| Editor: double-click a slider | Back to the start value |

</details>

### Names of the images
With these names (png, bmp, jpg, gif, webp or tif) every image goes to the right field by itself. In the terminal they are required:

| | Needed | Optional |
| --- | --- | --- |
| **Clock face** | `0` to `9` | `am`, `pm`, `colon`, `space` |
| **Weather icons** | `01d` `02d` `03d` `04d` `09d` `10d` `11d` `13d` `50d` | the same with `n` for the night, `unknown` |

The names of the weather icons are the [icon names of OpenWeatherMap](https://openweathermap.org/weather-conditions).

<details>
<summary><b>Terminal and Python</b></summary>

[tubesmith.py](tubesmith.py) is the whole program. The files in [languages](languages) and the logo in `docs` belong to it, without them it works in English. It needs [Python](https://www.python.org/) 3.8 or newer with [Pillow](https://pypi.org/project/pillow/): `python3 -m pip install pillow tkinterdnd2`, on Windows `py -m pip install pillow tkinterdnd2`. The second one is only for drag and drop into the window. The options also work with the downloaded program, on Windows only together with `--yes`.

| Command | Result |
| --- | --- |
| `python3 tubesmith.py --gui` | Opens the window |
| `python3 tubesmith.py path/to/images` | Asks for everything it needs, add `--yes` to skip the questions |
| `python3 tubesmith.py --font "Quantico"` | A face from an installed font, a font file works too |
| `python3 tubesmith.py path/to/images --tint red` | The face in red |
| `python3 tubesmith.py path/to/images --tint all` | One file for each of the six colors |
| `python3 tubesmith.py path/to/images --tint random` | A new mix of random colors every time |
| `python3 tubesmith.py path/to/images --tint "#ff8800"` | The face in your own color |
| `python3 tubesmith.py path/to/images --effect neon` | The face with an effect or a ready-made look, several with commas: `--effect outline,shadow` |
| `python3 tubesmith.py face.tar.gz --colors 16` | A finished face with fewer colors |
| `python3 tubesmith.py --check face.tar.gz` | Tells if the clock can use the file and if it could be smaller, changes nothing |
| `python3 tubesmith.py --help` | All options |

</details>

<details>
<summary><b>Add or improve a translation</b></summary>

Every language is one file in [languages](languages), with the English text on the left and the translation on the right. `python3 languages/check.py --template > languages/xx.json` starts a new one, `_language` is the name of the language in itself. It is then in the settings by itself. `python3 languages/check.py` tells what is missing in the files.

</details>

Your images are not changed. Changing the color works best with plain digits. If [7-Zip](https://www.7-zip.org/) is installed, the files get a little smaller. Please check the license of a font before you share a face made with it.
