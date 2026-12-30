/* Runs the Python of Tubesmith in the browser, so that the window stays usable while it works. */
"use strict";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/";
const LANGUAGES = ["de", "es", "fr", "it", "ja", "ko", "pl", "pt", "ru", "tr", "zh"];
const STUDIO = ["__init__.py", "base.py", "editor.py", "effects.py", "dialogs.py"];

importScripts(PYODIDE + "pyodide.js");

let studio = null;

async function load() {
  postMessage({ progress: "Loading Python …" });
  const pyodide = await loadPyodide({ indexURL: PYODIDE });
  postMessage({ progress: "Loading the image library …" });
  await pyodide.loadPackage("pillow");
  postMessage({ progress: "Starting Tubesmith …" });
  pyodide.FS.mkdirTree("/app/studio");
  pyodide.FS.mkdirTree("/app/languages");
  pyodide.FS.mkdirTree("/app/docs");
  const files = ["tubesmith.py", ...STUDIO.map((name) => "studio/" + name),
    ...LANGUAGES.map((code) => `languages/${code}.json`)];
  await Promise.all(files.map(async (name) => {
    const response = await fetch("../" + name, { cache: "no-cache" });
    if (!response.ok) throw new Error(`${name}: ${response.status}`);
    pyodide.FS.writeFile("/app/" + name, await response.text());
  }));
  pyodide.runPython("import sys\nsys.path.insert(0, '/app')");
  return pyodide;
}

const python = load();

onmessage = async ({ data: { id, action, args } }) => {
  try {
    const pyodide = await python;
    let result = null;
    if (action === "start") {
      pyodide.globals.set("given", JSON.stringify(args));
      studio = pyodide.runPython(`
import json, os
_given = json.loads(given)
os.environ["LANGUAGE"] = str(_given.get("language") or "en").replace("-", "_")
from studio import Studio
_studio = Studio(settings=_given.get("settings"))
lambda name, values: json.dumps(_studio.call(name, json.loads(values)))
`);
    } else {
      result = JSON.parse(studio(action, JSON.stringify(args || {})));
    }
    postMessage({ id, result });
  } catch (error) {
    postMessage({ id, failed: String(error.message || error) });
  }
};
