"""Render the Mermaid diagrams in docs/SDS.md to docs/diagrams/*.png.

Only needed after a diagram is changed, because the images are kept in the
repository. It needs Node.js and the Mermaid command line:
    npm install -g @mermaid-js/mermaid-cli
Set MMDC to the program if it is not on the PATH, and PUPPETEER_CONFIG to a
Puppeteer configuration file if Chrome needs special options.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "diagrams"
BLOCK = re.compile(r"```mermaid\n%% name: ([\w-]+) \| .*?\n(.*?)```", re.DOTALL)
THEME = {
    "theme": "base",
    "themeVariables": {
        "fontFamily": "Arial, sans-serif", "fontSize": "15px", "primaryColor": "#E6EEF7",
        "primaryBorderColor": "#5B7899", "primaryTextColor": "#152642", "lineColor": "#56657B",
        "secondaryColor": "#D9EFEA", "tertiaryColor": "#F6F8FB", "clusterBkg": "#F6F8FB",
        "clusterBorder": "#B7C4D4", "edgeLabelBackground": "#FFFFFF", "noteBkgColor": "#FFF4DB",
        "noteBorderColor": "#D9A441", "actorBkg": "#E6EEF7", "actorTextColor": "#152642",
        "actorBorder": "#152642", "labelTextColor": "#152642", "loopTextColor": "#152642",
        "labelBoxBkgColor": "#D9EFEA", "labelBoxBorderColor": "#0E8074",
    },
    "flowchart": {"curve": "linear", "wrappingWidth": 420, "rankSpacing": 38},
}


def render(name: str, source: str, folder: str) -> str:
    code, config = Path(folder, f"{name}.mmd"), Path(folder, "theme.json")
    code.write_text(source, encoding="utf-8")
    command = [os.getenv("MMDC", "mmdc"), "-i", str(code), "-o", str(OUTPUT / f"{name}.png"),
               "-c", str(config), "-b", "white", "-s", "3"]
    if os.getenv("PUPPETEER_CONFIG"):
        command += ["-p", os.environ["PUPPETEER_CONFIG"]]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return name


def main() -> None:
    blocks = BLOCK.findall((ROOT / "docs" / "SDS.md").read_text(encoding="utf-8"))
    wanted = [b for b in blocks if len(sys.argv) == 1 or b[0] in sys.argv[1:]]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "theme.json").write_text(json.dumps(THEME), encoding="utf-8")
        with ThreadPoolExecutor(3) as pool:
            for name in pool.map(lambda b: render(*b, folder), wanted):
                print(f"docs/diagrams/{name}.png")


if __name__ == "__main__":
    main()
