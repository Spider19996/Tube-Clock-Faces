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
<a href="#ready-made-faces">Ready-made faces</a> •
<a href="#licenses">Licenses</a>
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

## Ready-made faces
No time to make your own? Download a finished face with the link below it and upload the `*.tar.gz` in the web interface of the clock. All fonts are from [Google Fonts](https://fonts.google.com/).

### Better Defaults
Improved versions of default watch faces, most of them supplied with the judge2005 firmware. In most cases am/pm/colon/space images have been added and the watch face has been cleaned up. Except for `h401`, these versions are now part of the judge2005 firmware (checked with 2.2.2): `flip_clock`, `original` and `ribbon_blue` are installed by default, the others can be found in its [more_faces](https://github.com/judge2005/EleksTubeIPS/tree/main/more_faces) folder (`building_bricks` has a different name there).

The downloads here show exactly the same images, but the files are smaller and leave more space on the clock.

`h401` is not from the judge2005 firmware. It is the default face of the IPSTube H401, thanks to [impeeza](https://github.com/impeeza) for [sharing it](https://github.com/Spider19996/Tubesmith-Clock-Faces/issues/1). AM, PM, the colon and the empty tube did not match, so they have been rebuilt from its digits.

<p align="center">
<kbd><img src="Better_Defaults/building_bricks/preview.gif" alt="building_bricks" height="105"><br>&nbsp;building_&nbsp;&nbsp;&nbsp;<br>&nbsp;bricks&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/building_bricks/building_bricks.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/dots_yellow/preview.gif" alt="dots_yellow" height="105"><br>&nbsp;dots_yellow&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/dots_yellow/dots_yellow.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/flip_clock/preview.gif" alt="flip_clock" height="105"><br>&nbsp;flip_clock&nbsp;&nbsp;<br>(<a href="https://fonts.google.com/specimen/Bebas+Neue">Bebas Neue</a>)&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/flip_clock/flip_clock.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/h401/preview.gif" alt="h401" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;h401&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/h401/h401.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/original/preview.gif" alt="original" height="105"><br>&nbsp;&nbsp;original&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/original/original.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/ribbon_blue/preview.gif" alt="ribbon_blue" height="105"><br>&nbsp;ribbon_blue&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/ribbon_blue/ribbon_blue.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/rounded_pink/preview.gif" alt="rounded_pink" height="105"><br>rounded_pink&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/rounded_pink/rounded_pink.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
<kbd><img src="Better_Defaults/seven_segment_red/preview.gif" alt="seven_segment_red" height="105"><br>&nbsp;&nbsp;&nbsp;seven_&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;segment_red&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Better_Defaults/seven_segment_red/seven_segment_red.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
</p>

### Segmented Style Faces
Ideas from [michieldb.nl](http://www.michieldb.nl/other/segments/) - Big thanks!

Every face here and in [Simple Font Faces](#simple-font-faces) is available in these colors, click a symbol to download: ⬜ white, 🟥 red, 🟩 green, 🟨 yellow, 🟦 blue, 🌈 colored (every digit has its own random color).

The images in the segment and Texturina downloads (except Texturina colored) use 2 bits per pixel to save space on the clock. This needs a firmware from February 2024 or newer.

<p align="center">
<kbd><img src="Segment_Style_Faces/14/preview.gif" alt="14" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;14&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/white/14_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/red/14_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/green/14_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/yellow/14_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/blue/14_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/14/colored/14_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/3x5_Matrix_1/preview.gif" alt="3x5_Matrix_1" height="105"><br>3x5_Matrix_1&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/white/3x5_Matrix_1_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/red/3x5_Matrix_1_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/green/3x5_Matrix_1_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/yellow/3x5_Matrix_1_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/blue/3x5_Matrix_1_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_1/colored/3x5_Matrix_1_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/3x5_Matrix_2/preview.gif" alt="3x5_Matrix_2" height="105"><br>3x5_Matrix_2&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/white/3x5_Matrix_2_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/red/3x5_Matrix_2_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/green/3x5_Matrix_2_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/yellow/3x5_Matrix_2_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/blue/3x5_Matrix_2_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/3x5_Matrix_2/colored/3x5_Matrix_2_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/9/preview.gif" alt="9" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;9&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/white/9_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/red/9_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/green/9_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/yellow/9_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/blue/9_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/9/colored/9_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Classic/preview.gif" alt="Classic" height="105"><br>&nbsp;&nbsp;&nbsp;Classic&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/white/Classic_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/red/Classic_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/green/Classic_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/yellow/Classic_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/blue/Classic_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Classic/colored/Classic_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Double_Bubble/preview.gif" alt="Double_Bubble" height="105"><br>&nbsp;&nbsp;&nbsp;Double_&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;Bubble&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/white/Double_Bubble_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/red/Double_Bubble_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/green/Double_Bubble_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/yellow/Double_Bubble_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/blue/Double_Bubble_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Double_Bubble/colored/Double_Bubble_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Half_Bubble_17/preview.gif" alt="Half_Bubble_17" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;Half_&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;Bubble_17&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/white/Half_Bubble_17_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/red/Half_Bubble_17_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/green/Half_Bubble_17_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/yellow/Half_Bubble_17_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/blue/Half_Bubble_17_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Half_Bubble_17/colored/Half_Bubble_17_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/No_Compromise/preview.gif" alt="No_Compromise" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;No_&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;Compromise&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/white/No_Compromise_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/red/No_Compromise_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/green/No_Compromise_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/yellow/No_Compromise_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/blue/No_Compromise_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/No_Compromise/colored/No_Compromise_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Seamless_Regular/preview.gif" alt="Seamless_Regular" height="105"><br>&nbsp;&nbsp;Seamless_&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;Regular&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/white/Seamless_Regular_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/red/Seamless_Regular_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/green/Seamless_Regular_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/yellow/Seamless_Regular_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/blue/Seamless_Regular_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Regular/colored/Seamless_Regular_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Seamless_Round/preview.gif" alt="Seamless_Round" height="105"><br>&nbsp;&nbsp;Seamless_&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;Round&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/white/Seamless_Round_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/red/Seamless_Round_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/green/Seamless_Round_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/yellow/Seamless_Round_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/blue/Seamless_Round_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Round/colored/Seamless_Round_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Seamless_Tangram/preview.gif" alt="Seamless_Tangram" height="105"><br>&nbsp;&nbsp;Seamless_&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;Tangram&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/white/Seamless_Tangram_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/red/Seamless_Tangram_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/green/Seamless_Tangram_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/yellow/Seamless_Tangram_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/blue/Seamless_Tangram_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Seamless_Tangram/colored/Seamless_Tangram_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Solid_11/preview.gif" alt="Solid_11" height="105"><br>&nbsp;&nbsp;Solid_11&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/white/Solid_11_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/red/Solid_11_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/green/Solid_11_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/yellow/Solid_11_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/blue/Solid_11_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Solid_11/colored/Solid_11_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Sports/preview.gif" alt="Sports" height="105"><br>&nbsp;&nbsp;&nbsp;Sports&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/white/Sports_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/red/Sports_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/green/Sports_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/yellow/Sports_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/blue/Sports_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports/colored/Sports_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Sports_9/preview.gif" alt="Sports_9" height="105"><br>&nbsp;&nbsp;Sports_9&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/white/Sports_9_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/red/Sports_9_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/green/Sports_9_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/yellow/Sports_9_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/blue/Sports_9_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Sports_9/colored/Sports_9_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Ugly/preview.gif" alt="Ugly" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;Ugly&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/white/Ugly_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/red/Ugly_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/green/Ugly_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/yellow/Ugly_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/blue/Ugly_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Ugly/colored/Ugly_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Vert_Prio_Asym/preview.gif" alt="Vert_Prio_Asym" height="105"><br>&nbsp;Vert_Prio_&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;Asym&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/white/Vert_Prio_Asym_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/red/Vert_Prio_Asym_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/green/Vert_Prio_Asym_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/yellow/Vert_Prio_Asym_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/blue/Vert_Prio_Asym_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Asym/colored/Vert_Prio_Asym_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/Vert_Prio_Sym/preview.gif" alt="Vert_Prio_Sym" height="105"><br>&nbsp;Vert_Prio_&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sym&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/white/Vert_Prio_Sym_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/red/Vert_Prio_Sym_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/green/Vert_Prio_Sym_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/yellow/Vert_Prio_Sym_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/blue/Vert_Prio_Sym_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/Vert_Prio_Sym/colored/Vert_Prio_Sym_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/X_13/preview.gif" alt="X_13" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;X_13&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/white/X_13_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/red/X_13_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/green/X_13_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/yellow/X_13_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/blue/X_13_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_13/colored/X_13_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Segment_Style_Faces/X_Light_15/preview.gif" alt="X_Light_15" height="105"><br>&nbsp;X_Light_15&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/white/X_Light_15_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/red/X_Light_15_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/green/X_Light_15_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/yellow/X_Light_15_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/blue/X_Light_15_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Segment_Style_Faces/X_Light_15/colored/X_Light_15_colored.tar.gz">🌈</a></kbd>
</p>

### Selfmade Faces
<p align="center">
<kbd><img src="Selfmade_Faces/Ice/preview.gif" alt="Ice" height="105"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Ice&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;(<a href="https://fonts.google.com/specimen/Kode+Mono">Code Mono</a>)&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Selfmade_Faces/Ice/Ice.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
</p>

### Simple Font Faces
<p align="center">
<kbd><img src="Simple_Font_Faces/Quantico/preview.gif" alt="Quantico" height="105"><br>&nbsp;&nbsp;<a href="https://fonts.google.com/specimen/Quantico">Quantico</a>&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/white/Quantico_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/red/Quantico_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/green/Quantico_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/yellow/Quantico_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/blue/Quantico_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Quantico/colored/Quantico_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Simple_Font_Faces/Texturina/preview.gif" alt="Texturina" height="105"><br>&nbsp;&nbsp;<a href="https://fonts.google.com/specimen/Texturina">Texturina</a>&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/white/Texturina_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/red/Texturina_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/green/Texturina_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/yellow/Texturina_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/blue/Texturina_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Texturina/colored/Texturina_colored.tar.gz">🌈</a></kbd>
<kbd><img src="Simple_Font_Faces/Warnes/preview.gif" alt="Warnes" height="105"><br>&nbsp;&nbsp;&nbsp;<a href="https://fonts.google.com/specimen/Warnes">Warnes</a>&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br><br><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/white/Warnes_white.tar.gz">⬜</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/red/Warnes_red.tar.gz">🟥</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/green/Warnes_green.tar.gz">🟩</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/yellow/Warnes_yellow.tar.gz">🟨</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/blue/Warnes_blue.tar.gz">🟦</a><a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Simple_Font_Faces/Warnes/colored/Warnes_colored.tar.gz">🌈</a></kbd>
</p>

### Weather Icons
Icons for the weather forecast of the clock. Upload the *.tar.gz as weather icons, not as a clock face.

`Pixel_Weather` is made from the [Weather Icons Pack](https://bobkingg.itch.io/weather-icons-pack) by [bobkingg](https://bobkingg.itch.io/), released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/) - Big thanks! The sun, the moon and the icons for broken clouds, cloudy nights and unknown weather are not from the original pack, they have been added in the same style. The background is transparent, so the empty tube of your clock face stays visible behind them.

<p align="center">
<kbd><img src="Weather_Faces/Pixel_Weather/preview.gif" alt="Pixel Weather" height="105"><br>&nbsp;Pixel&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;Weather&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>&nbsp;&nbsp;<a href="https://github.com/Spider19996/Tubesmith-Clock-Faces/raw/main/Weather_Faces/Pixel_Weather/Pixel_Weather.tar.gz">Download</a>&nbsp;&nbsp;&nbsp;</kbd>
</p>

### Folder structure
Every face has its own folder with the images and the `*.tar.gz`. Faces with several colors have one subfolder per color, such as `white` or `colored`. Templates and uncropped originals are in the `source` folder of a face.

## Licenses
The license is always in the folder, as `LICENSE.md`. Where there is none, such as in [Better Defaults](Better_Defaults/README.md), the license is not known. [LICENSE.md](LICENSE.md) has an overview. [Tubesmith](tubesmith.py) is free software under the [GPL-3.0](LICENSES/GPL-3.0.txt), what you make with it is yours. Please note that the [Segmented Style Faces](#segmented-style-faces) are only free for **non-commercial** use.

Is something here yours and you want to be credited, or want it removed? Please open an [issue](https://github.com/Spider19996/Tubesmith-Clock-Faces/issues).
