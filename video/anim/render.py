"""Render the pitch cutaways drawn in anim.html to <time>_<slug>.mp4 in this folder.

  python3 render.py                      every scene
  python3 render.py 0-11_cost 0-17_28billion
  python3 render.py --check 0-11_cost    3 frames side by side, to .check/<slug>.png

Same trick as ../render.py: the page draws each frame on a canvas and PUTs it back here,
so anim.html?scene=X&t=N always draws exactly that instant. index.json is rebuilt from the
scene table inside anim.html, so the two cannot drift apart.
"""
import concurrent.futures
import http.server
import json
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent                     # serve video/, so anim.html can reach ../fonts
FRAMES = HERE / ".frames"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FPS = 30
done = {}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        parts = self.path.strip("/").split("/")
        if parts[0] == "done":
            done[parts[1]] = json.loads(body)
        else:                                            # /put/<scene>/<nnnn>.png
            d = FRAMES / pathlib.Path(parts[1]).name
            d.mkdir(parents=True, exist_ok=True)
            (d / pathlib.Path(parts[2]).name).write_bytes(body)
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
    return port


def scenes():
    return re.findall(r"'(\d-\d\d_\w+)'(?:\]\s*=|:)\s*\{", (HERE / "anim.html").read_text())


def render(name, port):
    shutil.rmtree(FRAMES / name, ignore_errors=True)
    prof = HERE / ".chrome" / name                        # one profile each, so scenes run in parallel
    prof.mkdir(parents=True, exist_ok=True)
    log = open(prof / "console.log", "w")
    proc = subprocess.Popen(
        [CHROME, "--headless=new", "--window-size=1920,1080", "--force-device-scale-factor=1",
         "--hide-scrollbars", "--disable-gpu", "--no-first-run", "--enable-logging=stderr",
         "--user-data-dir=" + str(prof),
         f"http://127.0.0.1:{port}/anim/anim.html?scene={name}&render=1"],
        stdout=subprocess.DEVNULL, stderr=log)
    t0 = time.time()
    while name not in done:
        if time.time() - t0 > 600:
            proc.kill()
            raise SystemExit(f"{name}: timed out, see {prof / 'console.log'}")
        time.sleep(0.3)
    proc.kill()
    meta = done[name]
    n = len(list((FRAMES / name).glob("*.png")))
    assert n == meta["n"], f"{name}: {n} frames, page reported {meta['n']}"
    out = HERE / f"{name}.mp4"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", str(FRAMES / name / "%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "16", "-preset", "medium", "-movflags", "+faststart", "-an", str(out)],
                   check=True)
    shutil.rmtree(FRAMES / name)
    print(f"{out.name:28s} {n / FPS:4.1f}s  {out.stat().st_size / 1e6:4.1f} MB  ({time.time() - t0:.0f}s)")
    return name, meta


def index(metas):
    path = HERE / "index.json"
    rows = {r["file"]: r for r in (json.loads(path.read_text()) if path.exists() else [])}
    for name, m in metas:
        rows[f"{name}.mp4"] = {"file": f"{name}.mp4", "time": m["time"], "line": m["line"],
                               "duration": round(m["n"] / FPS, 2)}
    live = {f"{s}.mp4" for s in scenes()}
    keep = [rows[k] for k in sorted(rows) if k in live and (HERE / k).exists()]
    path.write_text(json.dumps(keep, indent=2, ensure_ascii=False) + "\n")


def check(name):
    """Frames at 25%, 60% and the last one, side by side, for a quick look."""
    mp4 = HERE / f"{name}.mp4"
    n = int(subprocess.run(["/opt/homebrew/bin/ffprobe", "-v", "error", "-count_frames",
                            "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                            "-of", "csv=p=0", str(mp4)], capture_output=True, text=True).stdout)
    a, b, c = round(n * .25), round(n * .6), n - 1
    out = HERE / ".check" / f"{name}.png"
    out.parent.mkdir(exist_ok=True)
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4), "-vf",
                    f"select='eq(n\\,{a})+eq(n\\,{b})+eq(n\\,{c})',scale=960:-1,tile=3x1:padding=8:color=gray",
                    "-fps_mode", "vfr", "-frames:v", "1", str(out)], check=True)
    print(out)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--check"]:
        for name in args[1:] or scenes():
            check(name)
        return
    names = args or scenes()
    unknown = set(names) - set(scenes())
    if unknown:
        raise SystemExit(f"no such scene: {', '.join(sorted(unknown))}")
    port = serve()
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        metas = list(pool.map(lambda n: render(n, port), names))
    index(metas)


if __name__ == "__main__":
    main()
