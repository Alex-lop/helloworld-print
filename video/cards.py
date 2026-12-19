"""Shoot the pitch's closing cards to cards/NN.png, one PNG per spoken line.

Run:  python3 cards.py          writes cards/00.png .. cards/15.png

Each card is a still: assemble.py holds it for as long as its line takes in Alex's read, so
the card's own caption cannot drift out of sync. Re-run after gen.py whenever a number moves.
"""
import json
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


FIRST_LINE = 25       # card 0 is the 1:40 line; the sixteen cards are script lines 25..40


def check_captions(port, n):
    """Each card's burned-in caption must be the script line it is shown under.

    The caption cannot be re-timed later the way a subtitle can, so a card whose wording
    drifts from the script puts words on screen that Alex does not say. The replay line
    was reworded twice on 19 Dec; this is what notices the third time.
    """
    from assemble import caption_text, script_lines
    proc = chrome(f"http://127.0.0.1:{port}/cards.html?captions=1",
                  ["--dump-dom", "--virtual-time-budget=3000"], capture=True)
    out, _ = proc.communicate(timeout=60)
    m = re.search(r"\[&quot;.*?\]|\[\".*?\"\]", out.decode(), re.S)
    if not m:
        sys.exit("cards.py: could not read the captions back out of cards.html")
    caps = json.loads(m.group(0).replace("&quot;", '"').replace("&amp;", "&"))
    lines = script_lines()
    bad = []
    for i, cap in enumerate(caps):
        j = FIRST_LINE + i
        if j >= len(lines):
            bad.append((i, cap, "(no such script line)"))
        elif caption_text(lines[j][1]) != cap:
            bad.append((i, cap, caption_text(lines[j][1])))
    if bad:
        print("\nCAPTIONS THAT DO NOT MATCH pitch/script.md:")
        for i, cap, want in bad:
            print(f"  card {i:2d} (line {FIRST_LINE + i})\n    card:   {cap}\n    script: {want}")
        sys.exit("cards.py: fix the wording in cards.html or in the script, then re-run")
    print(f"captions match script lines {FIRST_LINE}-{FIRST_LINE + n - 1}")


def main():
    OUT.mkdir(exist_ok=True)
    n = card_count()
    srv, port = serve()
    check_captions(port, n)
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
