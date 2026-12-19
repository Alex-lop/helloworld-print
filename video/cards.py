"""Shoot the pitch's closing cards to cards/NN.png, one PNG per spoken line.

Run:  python3 cards.py          writes cards/00.png .. cards/15.png

Each card is a still: assemble.py holds it for as long as its line takes in Alex's read, so
the card's own caption cannot drift out of sync. Re-run after gen.py whenever a number moves.
"""
import pathlib
import re
import subprocess
import sys
import time

from render import chrome, serve          # same local server and headless Chrome as the film

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "cards"


def card_count():
    """However many cards cards.html defines — counted from the file, not hardcoded here."""
    html = (HERE / "cards.html").read_text()
    body = html[html.index("const CARDS = ["):html.index("\n];", html.index("const CARDS = ["))]
    return len(re.findall(r"^  \{ mark:", body, re.M))


def main():
    OUT.mkdir(exist_ok=True)
    n = card_count()
    srv, port = serve()
    for i in range(n):
        shot = OUT / f"{i:02d}.png"
        shot.unlink(missing_ok=True)
        proc = chrome(f"http://127.0.0.1:{port}/cards.html?card={i}",
                      ["--screenshot=" + str(shot), "--virtual-time-budget=4000"])
        proc.wait(timeout=60)
        if not shot.exists():
            sys.exit(f"cards.py: card {i} wrote no screenshot")
        print(f"{shot.name}  ({shot.stat().st_size:,} bytes)")
        time.sleep(.05)
    srv.shutdown()
    sizes = {subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(p)],
                            capture_output=True, text=True).stdout.split("pixelWidth: ")[1].split("\n")[0]
             + "x" + subprocess.run(["sips", "-g", "pixelHeight", str(p)],
                                    capture_output=True, text=True).stdout.strip().split(": ")[-1]
             for p in sorted(OUT.glob("*.png"))}
    print(f"{n} cards -> {OUT}  ({', '.join(sorted(sizes))})")


if __name__ == "__main__":
    main()
