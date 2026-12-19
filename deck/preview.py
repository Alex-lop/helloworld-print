"""Render the deck locally. Prints each slide's lowest element (keep it <= 952 of 1080)
and writes sheet.png (every slide, two per row). Usage: python3 preview.py"""
import json, pathlib, re, subprocess
H = pathlib.Path(__file__).resolve().parent; R = H / "project"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
d = json.loads((R / "deck.json").read_text())
head = '<!doctype html><meta charset="utf-8">' + "".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in d["faces"].values())
body = f'<link rel="stylesheet" href="file://{R}/deck.css"><body>' + "".join((R / "slides" / f"{i}.html").read_text() for i in d["order"])
box = "body > section { width:1920px !important; height:1080px !important; box-sizing:border-box !important; position:relative; overflow:hidden; isolation:isolate; outline:2px solid #f0f } aside { display:none !important } a { color:inherit } section > svg { z-index:-1 }"
js = "<script>document.fonts.ready.then(()=>{document.title=[...document.querySelectorAll('section')].map(s=>{const t=s.getBoundingClientRect().top;let m=0;for(const e of s.querySelectorAll('*'))m=Math.max(m,e.getBoundingClientRect().bottom-t);return s.id+':'+Math.round(m)}).join(' ')})</script>"
(H / "measure.html").write_text(f"{head}<style>* {{ margin:0 }} {box}</style>{body}{js}")
(H / "sheet.html").write_text(f"{head}<style>* {{ margin:0 }} body {{ zoom:.5; display:grid; grid-template-columns:1920px 1920px; background:#444 }} {box}</style>{body}")
run = lambda *a: subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=6000", *a], capture_output=True, text=True).stdout
rows = -(-len(d["order"]) // 2)
run(f"--window-size=1920,{540 * rows}", f"--screenshot={H}/sheet.png", f"file://{H}/sheet.html")
for name, low in re.findall(r"(\w+):(\d+)", re.search(r"<title>(.*?)</title>", run("--dump-dom", f"file://{H}/measure.html")).group(1)):
    print(f"{name:8} {low:>5} {'' if int(low) <= 952 else '  <-- past the bottom margin'}")
