"""Check the language files of Tubesmith: python3 languages/check.py

Every text of the window has to be in every file, with the same number of values in {}, and nothing else.
With --template it prints all texts as the start of a new file.
"""
import ast
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
import tubesmith  # noqa: E402

PROGRAM = os.path.dirname(HERE)
# A text in the scripts of the page: say("..."), always written out at the place where it is used
IN_PAGE = re.compile(r"""\bsay\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")


def strings(node):
    """All texts a value can have, also with "one if this else another"."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.IfExp):
        return strings(node.body) + strings(node.orelse)
    if isinstance(node, ast.BoolOp):
        return [text for value in node.values for text in strings(value)]
    if isinstance(node, ast.Call) and node.args and getattr(node.func, "id", "") == "str":
        return strings(node.args[0])
    return []


def all_texts():
    """The texts in the order of the program."""
    found = []
    for path in [tubesmith.__file__, *sorted(glob.glob(os.path.join(PROGRAM, "studio", "*.py")))]:
        with open(path, encoding="utf-8") as file:
            calls = [node for node in ast.walk(ast.parse(file.read())) if isinstance(node, ast.Call)]
        for call in sorted(calls, key=lambda node: (node.lineno, node.col_offset)):
            if getattr(call.func, "id", getattr(call.func, "attr", "")) == "say" and call.args:
                found += strings(call.args[0])
    for path in sorted(glob.glob(os.path.join(PROGRAM, "web", "js", "*.js"))):
        with open(path, encoding="utf-8") as file:
            found += [ast.literal_eval(text) for text in IN_PAGE.findall(file.read())]
    found += [title for _, title in tubesmith.WEATHER] + ["unknown weather", "unknown", "night", "background"]
    found += ["colon", "space", "Problem", "Warning", "Tip", "Weather icons", "Slide show", "Clock face"]
    found += ["Columns", "Rows", "Name", "Color", "Effects", "Quality"]
    found += [about for _, about in tubesmith.COLOR_CHOICES] + list(tubesmith.LOOKS)
    found += [title for title, _ in tubesmith.FILE_KINDS.values()] + list(tubesmith.SAVE_KINDS.values())
    for effect in tubesmith.EFFECTS.values():
        found += [effect.title, *(values[0] for values in [*effect.sliders.values(), *effect.colors.values()])]
    found += [group + "|effects" for group in tubesmith.EFFECT_GROUPS]
    return [text for text in dict.fromkeys(found) if re.search("[A-Za-z]{2}", text)]


def main():
    texts = all_texts()
    if "--template" in sys.argv:
        print(json.dumps({tubesmith.OWN_NAME: "", **dict.fromkeys(texts, "")}, indent=1, ensure_ascii=False))
        return 0
    wrong = 0
    for path in sorted(glob.glob(os.path.join(HERE, "*.json"))):
        with open(path, encoding="utf-8") as file:
            there = json.load(file)
        problems = [f"missing: {text}" for text in [tubesmith.OWN_NAME] + texts if not there.get(text)]
        problems += [f"not used: {text}" for text in there if text not in texts and text != tubesmith.OWN_NAME]
        for text, translated in there.items():
            if sorted(re.findall(r"{(?!\d)[^}]*}", text)) != sorted(
                    re.sub(r"{\d+", "{", value) for value in re.findall("{[^}]*}", translated)):
                problems.append(f"other values in {{}}: {text}")
            # Some texts are looked up twice, so a translation must not be another text of the program
            if there.get(translated, translated) != translated:
                problems.append(f"is translated twice: {text}")
        print(f"{os.path.basename(path)}: {'complete' if not problems else ''}", *problems, sep="\n  ")
        wrong += len(problems)
    return int(wrong > 0)


if __name__ == "__main__":
    sys.exit(main())
