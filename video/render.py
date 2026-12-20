"""Render film.html to PNG frames and an mp4.

  python3 render.py                      the whole film
  python3 render.py --from 77 --to 118   one stretch (seconds of the film clock)
  python3 render.py --still 83.5         one frame, to stills/

The page draws each frame on a canvas and PUTs it back here, so one page load renders
everything and every frame is deterministic: film.html?t=N draws exactly that instant.
"""
import argparse
import http.server
import pathlib
import re
import shutil
import socket
import subprocess
import threading

HERE = pathlib.Path(__file__).resolve().parent
FRAMES = HERE / ".frames"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FPS = 30
done = threading.Event()
count = [0]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(HERE), **kw)

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/done":
            count[0] = int(body)
            done.set()
        else:
            name = pathlib.Path(self.path).name          # never trust the path, just the name
            (FRAMES / name).write_bytes(body)
            if len(body) < 1000:
                print(f"  warning: {name} is only {len(body)} bytes")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


def serve():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def chrome(url, extra=(), capture=False):
    """capture=True keeps stdout, for --dump-dom; otherwise Chrome's noise is discarded."""
    return subprocess.Popen(
        [CHROME, "--headless=new", "--window-size=1920,1080", "--force-device-scale-factor=1",
         "--hide-scrollbars", "--disable-gpu", "--no-first-run", "--user-data-dir=" + str(HERE / ".chrome"),
         *extra, url],
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def loop_durations(table="LOOPS"):
    """name -> seconds, from film.html's own table, so the two cannot drift apart."""
    block = re.search(rf"const {table} = \{{(.*?)\n\}};", (HERE / "film.html").read_text(), re.S)
    return {m[1]: float(m[2]) for m in re.finditer(r"(\w+): \{ dur: ([\d.]+)", block.group(1))}


def checkloops(port):
    """A hero loop is seamless when draw(0) and draw(duration) are the same picture.

    Measured on the drawing, not on the encoded mp4. Comparing decoded video frames looks
    like the same test and is not: between an I-frame and a distant P-frame the codec alone
    differs by about one grey level, which swamps a loop like `field` where only a few dots
    move per frame, and reports a jump that is not in the animation.

    Note this is draw(0) vs draw(P), not first rendered frame vs last. The last frame drawn
    is at P - 1/30, one step short of the wrap; it is the frame *after* it that has to land
    back on the start, and that frame is the loop's own frame 0.
    """
    from PIL import Image, ImageChops
    bad = 0
    jobs = [(n, d, "", "loops") for n, d in loop_durations("LOOPS").items()]
    jobs += [(n, d, "&light=1", "loops/light") for n, d in loop_durations("LIGHT").items()]
    for name, dur, flag, where in jobs:
        shots = []
        for i, t in enumerate((0.0, dur)):
            out = HERE / f".chrome/seam{i}.png"
            chrome(f"http://127.0.0.1:{port}/film.html?t={t}&loop={name}{flag}&render=1",
                   extra=[f"--screenshot={out}", "--virtual-time-budget=4000"]).wait()
            shots.append(out)
        # crop the bottom strip: the page's #hud is a DOM div, so it lands in a Chrome
        # screenshot but never in the mp4, which is built from the canvas alone
        A, B = (Image.open(s).convert("L").crop((0, 0, 1920, 1040)) for s in shots)
        h = ImageChops.difference(A, B).histogram()
        d = sum(i * c for i, c in enumerate(h)) / (A.size[0] * A.size[1])
        bad += d > 0.002
        print(f"{where.split('/')[-1]:6s} {name:9s} {dur:5.2f}s  draw(0) vs draw(P): {d:.4f}  "
              f"{'seamless' if d <= 0.002 else 'DOES NOT RETURN TO ITS START'}")
    for mp4 in sorted((HERE / "loops").glob("**/*.mp4")):
        mb = mp4.stat().st_size / 1e6
        if mb > 4:
            bad += 1
            print(f"{mp4.name} is {mb:.1f} MB, over the 4 MB budget")
    if bad:
        raise SystemExit(f"{bad} loop problem(s)")


def poster(mp4):
    """The still a <video> shows before it plays, taken 40% in rather than at frame 0.

    Frame 0 is the dullest moment of every one of these: the arrows have not lit, the
    receipts have not arrived, the hero's quote is not yet swept. The first thing anyone
    sees of the loop should not be the one frame with nothing in it.
    """
    jpg = mp4.with_suffix(".jpg")
    d = float(subprocess.run(["/opt/homebrew/bin/ffprobe", "-v", "error", "-show_entries",
                              "format=duration", "-of", "csv=p=0", str(mp4)],
                             capture_output=True, text=True).stdout)
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{d * .4:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "4",
                    str(jpg)], check=True)
    return f"{jpg.name:14s} {jpg.stat().st_size / 1e3:4.0f} kB  (at {d * .4:.1f}s)"


def posters():
    for mp4 in sorted((HERE / "loops").glob("**/*.mp4")):
        print(poster(mp4))


def gifs(budget=5.0):
    """A GIF of each hero loop, for the README and the site.

    From the loops rather than from the film: they are already seamless, so a GIF of one
    repeats without a visible join, which is the whole point of a GIF on a page.
    Two passes with a per-clip palette -- a GIF has 256 colours, and the default web
    palette turns the dark forest ground into visible banding.
    """
    out = HERE / "gifs"
    out.mkdir(exist_ok=True)
    made = []
    for mp4 in sorted((HERE / "loops").glob("*.mp4")):
        gif, pal = out / f"{mp4.stem}.gif", HERE / ".chrome" / "pal.png"
        # Step down until it fits. A page will not autoplay a GIF it is still fetching,
        # and the frame-heavy ones (papers is 34 rows of moving type) come out at 13 MB
        # on the settings that suit the sparse ones.
        for width, fps in ((720, 12), (640, 12), (560, 10), (480, 10), (420, 8)):
            vf = f"fps={fps},scale={width}:-1:flags=lanczos"
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4),
                            "-vf", f"{vf},palettegen=stats_mode=diff", str(pal)], check=True)
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4),
                            "-i", str(pal), "-lavfi",
                            f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3",
                            "-loop", "0", str(gif)], check=True)
            mb = gif.stat().st_size / 1e6
            if mb <= budget:
                break
        made.append((gif, mb))
        print(f"{gif.name:14s} {mb:4.1f} MB  {width}px {fps}fps"
              + ("   STILL OVER BUDGET" if mb > budget else ""))
    return made


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="a", type=float, default=None)
    p.add_argument("--to", dest="b", type=float, default=None)
    p.add_argument("--still", type=float, default=None)
    p.add_argument("--name", default=None)
    p.add_argument("--out", default="film.mp4")
    p.add_argument("--pitch", action="store_true",
                   help="draw the pitch's opening instead of the film")
    p.add_argument("--loop", default=None,
                   help="render one hero loop (papers, field, arrows, receipt)")
    p.add_argument("--shot", default=None, help="render one pitch cutaway into shots/")
    p.add_argument("--light", action="store_true",
                   help="the light-theme loop of that name, into loops/light/")
    p.add_argument("--checkloops", action="store_true", help="check every loop wraps cleanly")
    p.add_argument("--gifs", action="store_true", help="a GIF of each loop, for the README")
    p.add_argument("--posters", action="store_true", help="re-make every loop poster")
    args = p.parse_args()
    if args.gifs:
        return gifs()
    if args.posters:
        return posters()
    srv, port = serve()
    if args.checkloops:
        return checkloops(port)
    mode = f"&shot={args.shot}" if args.shot \
        else (f"&loop={args.loop}" + ("&light=1" if args.light else "")) if args.loop \
        else "&pitch=1" if args.pitch else ""

    if args.still is not None:
        stills = HERE / "stills"
        stills.mkdir(exist_ok=True)
        name = args.name or f"t{args.still:g}"
        shot = stills / f"{name}.png"
        proc = chrome(f"http://127.0.0.1:{port}/film.html?t={args.still}{mode}",
                      ["--screenshot=" + str(shot), "--virtual-time-budget=4000"])
        proc.wait(timeout=120)
        print(f"{shot}  ({shot.stat().st_size:,} bytes)" if shot.exists() else "no screenshot written")
        return

    if FRAMES.exists():
        shutil.rmtree(FRAMES)
    FRAMES.mkdir()
    url = f"http://127.0.0.1:{port}/film.html?render=1{mode}"
    if args.a is not None:
        url += f"&from={args.a}"
    if args.b is not None:
        url += f"&to={args.b}"
    proc = chrome(url)
    print(f"rendering {url}")
    if not done.wait(timeout=3600):
        proc.kill()
        raise SystemExit("render timed out")
    proc.kill()
    n = len(list(FRAMES.glob("*.png")))
    print(f"{n} frames ({count[0]} reported)")
    assert n == count[0], "frames went missing"
    out = HERE / (f"shots/{args.shot}.mp4" if args.shot else
                  (f"loops/light/{args.loop}.mp4" if args.light else f"loops/{args.loop}.mp4")
                  if args.loop else args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # crf 20 for the hero loops: they sit under a dark overlay behind type, and the budget
    # is 4 MB each. faststart so the site can start playing before the file has arrived.
    subprocess.run([FFMPEG, "-y", "-framerate", str(FPS), "-pattern_type", "glob",
                    "-i", str(FRAMES / "*.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "25" if args.loop else "17", "-preset", "slow",
                    "-movflags", "+faststart", "-an", str(out)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB, {n / FPS:.1f}s)")
    if args.loop:
        print(f"{poster(out)}")


if __name__ == "__main__":
    main()
