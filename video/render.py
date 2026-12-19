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
import shutil
import tempfile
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


def checkloops():
    """A hero loop is seamless when the wrap looks like any other frame step.

    Not "first frame equals last": an identical pair would show the same picture twice and
    stutter. What matters is that the step from the last frame back to the first is no
    bigger than a step in the middle of the loop.
    """
    from PIL import Image, ImageChops

    def grab(mp4, t, out):
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", str(t),
                        "-i", str(mp4), "-frames:v", "1", str(out)], check=True)

    def diff(a, b):
        A, B = Image.open(a).convert("L"), Image.open(b).convert("L")
        h = ImageChops.difference(A, B).histogram()
        return sum(i * c for i, c in enumerate(h)) / (A.size[0] * A.size[1])

    bad = 0
    for mp4 in sorted((HERE / "loops").glob("*.mp4")):
        dur = float(subprocess.run(["/opt/homebrew/bin/ffprobe", "-v", "error", "-show_entries",
                                    "format=duration", "-of", "csv=p=0", str(mp4)],
                                   capture_output=True, text=True).stdout)
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            for name, t in (("a", 0), ("z", dur - 1 / FPS), ("m", dur / 2), ("n", dur / 2 + 1 / FPS)):
                grab(mp4, t, td / f"{name}.png")
            wrap, step = diff(td / "z.png", td / "a.png"), diff(td / "m.png", td / "n.png")
        ok = wrap <= max(step * 2.5, 0.6)
        bad += not ok
        print(f"{mp4.name:14s} {dur:5.2f}s  wrap {wrap:6.3f}  mid-step {step:6.3f}  "
              f"{'seamless' if ok else 'VISIBLE JUMP AT THE WRAP'}")
    if bad:
        raise SystemExit(f"{bad} loop(s) do not wrap cleanly")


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
    p.add_argument("--checkloops", action="store_true", help="check every loop wraps cleanly")
    args = p.parse_args()
    if args.checkloops:
        return checkloops()
    srv, port = serve()
    mode = f"&loop={args.loop}" if args.loop else "&pitch=1" if args.pitch else ""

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
    out = HERE / (f"loops/{args.loop}.mp4" if args.loop else args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # crf 20 for the hero loops: they sit under a dark overlay behind type, and the budget
    # is 4 MB each. faststart so the site can start playing before the file has arrived.
    subprocess.run([FFMPEG, "-y", "-framerate", str(FPS), "-pattern_type", "glob",
                    "-i", str(FRAMES / "*.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "20" if args.loop else "17", "-preset", "slow",
                    "-movflags", "+faststart", "-an", str(out)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB, {n / FPS:.1f}s)")
    if args.loop:                       # a poster for the <video> tag, from the first frame
        poster = out.with_suffix(".jpg")
        subprocess.run([FFMPEG, "-y", "-i", str(out), "-frames:v", "1", "-q:v", "4", str(poster)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"{poster}  ({poster.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
