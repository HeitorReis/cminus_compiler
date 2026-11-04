from pathlib import Path
import json
from renderizar import render

ROOT = Path(__file__).resolve().parent
slides = json.loads((ROOT / "slides-principais.json").read_text(encoding="utf-8"))
css = (ROOT / "tema.css").read_text(encoding="utf-8")
render(slides, css)
