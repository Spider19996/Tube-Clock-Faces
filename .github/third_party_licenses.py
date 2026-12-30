"""Write the license texts of everything the built program contains: python3 third_party_licenses.py <file>."""
import os
import sys
import sysconfig
from importlib import metadata

# Installed to build the program, but not part of it
NOT_INCLUDED = {"pip", "setuptools", "wheel", "altgraph", "packaging", "pefile", "pywin32-ctypes",
                "pyinstaller-hooks-contrib", "macholib"}


def main():
    parts = []
    python = next((path for path in (os.path.join(sysconfig.get_path("stdlib"), "LICENSE.txt"),
                                     os.path.join(sys.base_prefix, "LICENSE.txt")) if os.path.isfile(path)), None)
    if python:
        with open(python, encoding="utf-8", errors="replace") as file:
            parts.append(("Python " + sys.version.split()[0], file.read()))
    for package in sorted(metadata.distributions(), key=lambda found: found.metadata["Name"].lower()):
        name = package.metadata["Name"]
        if name.lower() in NOT_INCLUDED:
            continue
        texts = [path.locate().read_text(encoding="utf-8", errors="replace") for path in package.files or []
                 if path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE"))
                 and path.suffix != ".py" and path.locate().is_file()]
        license_name = package.metadata.get("License-Expression") or package.metadata.get("License") or ""
        parts.append((f"{name} {package.version}", "\n\n".join(texts) or f"License: {license_name}"))
    with open(sys.argv[1], "w", encoding="utf-8") as file:
        for title, text in parts:
            file.write(f"{'=' * 80}\n{title}\n{'=' * 80}\n\n{text.strip()}\n\n\n")


if __name__ == "__main__":
    main()
