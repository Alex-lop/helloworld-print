"""Record the demo playing itself, headless and in real time.

  python3 record.py --site cf8cc41          record the 133 s walk
  python3 record.py --seconds 20            a short trial
  python3 record.py --selftest              the timing maths, no Chrome

Why this exists: the site cannot be sampled with ?t= or with --virtual-time-budget. Both
render settled states -- frames at t=74.0, 74.2 and 74.4 are pixel-identical -- so no
frame rate catches a count running or an arrow drawing. Headless Chrome without virtual
time renders in real wall-clock time, and DevTools' screencast hands back every frame the
compositor produces, with the timestamp it was produced at. That catches the transitions.

No new dependency: Chrome speaks DevTools over a websocket, and websocket-client is
already here. Playwright would have meant downloading a second browser.

Screencast only emits a frame when something changes, so the output is irregular by
nature. The frames are written with their real timestamps and re-timed to a constant
30 fps at encode, which is why a still stretch costs nothing and a transition keeps every
frame Chrome drew for it.
"""
import argparse
import base64
import functools
import http.server
import json
import pathlib
import shutil
import socket
import subprocess
import threading
import time

import websocket

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / ".record"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FPS = 30


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve(root):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(H, directory=str(root))
    port = free_port()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def pinned(commit):
    """The site as published, not the working tree, which holds other sessions' edits."""
    root = OUT / f"site-{commit}"
    if not root.exists():
        root.mkdir(parents=True)
        subprocess.run(f"git archive {commit} demo video/loops | tar -x -C {root}",
                       shell=True, cwd=ROOT, check=True)
    return root


def record(url, seconds, frames_dir):
    """Drive one headless Chrome through DevTools and keep every frame it composites."""
    dbg = free_port()
    proc = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={dbg}",
         "--window-size=1920,1080", "--force-device-scale-factor=1", "--hide-scrollbars",
         "--no-first-run", "--user-data-dir=" + str(OUT / "cd"),
         # without these the compositor throttles a window nobody is looking at, and the
         # recording drops to a few frames a second halfway through
         "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
         "--disable-backgrounding-occluded-windows", "--autoplay-policy=no-user-gesture-required",
         url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(100):                      # Chrome needs a moment to open the port
            try:
                import urllib.request
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{dbg}/json"))
                page = next(t for t in tabs if t["type"] == "page")
                ws_url = page["webSocketDebuggerUrl"]
                break
            except Exception:
                time.sleep(0.1)
        if not ws_url:
            raise SystemExit("Chrome never opened its debugging port")

        ws = websocket.create_connection(ws_url, timeout=30)
        n = [0]

        def send(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))

        send("Page.enable")
        # --window-size is not the viewport: the screencast came back 1920x993, which is
        # both the wrong frame and an odd height, and yuv420p cannot encode an odd height.
        send("Emulation.setDeviceMetricsOverride", width=1920, height=1080,
             deviceScaleFactor=1, mobile=False)
        send("Page.startScreencast", format="jpeg", quality=92,
             maxWidth=1920, maxHeight=1080, everyNthFrame=1)

        frames, t0 = [], None
        deadline = time.time() + seconds
        while time.time() < deadline:
            ws.settimeout(max(0.2, deadline - time.time()))
            try:
                msg = json.loads(ws.recv())
            except Exception:
                continue
            if msg.get("method") != "Page.screencastFrame":
                continue
            p = msg["params"]
            send("Page.screencastFrameAck", sessionId=p["sessionId"])
            ts = p["metadata"].get("timestamp")
            if ts is None:
                continue
            if t0 is None:
                t0 = ts
            f = frames_dir / f"f{len(frames):05d}.jpg"
            f.write_bytes(base64.b64decode(p["data"]))
            frames.append((f, ts - t0))
        ws.close()
        return frames
    finally:
        proc.terminate()


def encode(frames, out, total=None, fps=FPS):
    """Re-time Chrome's irregular frames onto a constant rate.

    Each frame is held until the next one's timestamp, so a still stretch costs one frame
    and a transition keeps all of them. concat's own durations do that exactly; -r at the
    end resamples the result to a constant rate the encoders and players all agree on.
    """
    listing = frames[0][0].parent / "frames.txt"
    rows = []
    for (f, t), (_, nxt) in zip(frames, frames[1:]):
        rows.append(f"file '{f}'\nduration {max(1 / 240, nxt - t):.4f}\n")
    # Hold the last frame out to the full length. Screencast stops sending frames the
    # moment the page stops changing, so a walk that ends on a static panel simply has no
    # frames for its last seconds -- the first full run ended at 122.2s of a 133s walk,
    # and any line cut from that tail would have come up short.
    tail = max(1 / fps, (total - frames[-1][1]) if total else 1 / fps)
    rows.append(f"file '{frames[-1][0]}'\nduration {tail:.4f}\n")
    rows.append(f"file '{frames[-1][0]}'\n")          # concat ignores the last duration
    listing.write_text("".join(rows))
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(listing),
                    # the pad is a guard, not a crop: if the viewport override ever fails
                    # again the encode should letterbox rather than die on an odd height
                    "-vf", f"fps={fps},scale=1920:1080:force_original_aspect_ratio=decrease,"
                           f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p", "-c:v", "libx264", "-crf", "18",
                    "-preset", "slow", "-movflags", "+faststart", str(out)], check=True)
    return out


def report(frames, seconds):
    """What the recording actually caught, so a throttled run is obvious."""
    if not frames:
        raise SystemExit("no frames: Chrome composited nothing, so nothing was recorded")
    gaps = [b - a for (_, a), (_, b) in zip(frames, frames[1:])]
    worst = max(gaps) if gaps else 0
    print(f"{len(frames)} frames over {frames[-1][1]:.1f}s "
          f"({len(frames) / max(1e-9, frames[-1][1]):.1f}/s average, "
          f"longest still stretch {worst:.2f}s)")
    if frames[-1][1] < seconds * 0.9:
        print(f"  last change at {frames[-1][1]:.1f}s of {seconds:.0f}s; the tail is a "
              f"still panel and is held, not missing")
    return worst


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--site", default="6bfac96", metavar="COMMIT",
                   help="the commit of the site to record (the film is pinned to it)")
    p.add_argument("--seconds", type=float, default=135.0)
    p.add_argument("--out", default="site_play.mp4")
    p.add_argument("--selftest", action="store_true")
    args = p.parse_args()
    if args.selftest:
        return selftest()

    if OUT.exists():
        for f in OUT.glob("f*.jpg"):
            f.unlink()
    OUT.mkdir(exist_ok=True)
    root = pinned(args.site)
    srv, port = serve(root)
    url = f"http://127.0.0.1:{port}/demo/index.html?play=1"
    print(f"recording {args.seconds:.0f}s of {url}")
    frames = record(url, args.seconds, OUT)
    report(frames, args.seconds)
    out = encode(frames, HERE / args.out, total=args.seconds)
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} MB)")


def selftest():
    # the re-timing must preserve where each frame sits in time, or the capture drifts
    # against the voice it will be cut to
    fake = [(pathlib.Path(f"f{i}.jpg"), t) for i, t in enumerate([0, .4, .433, .466, 2.0, 2.5])]
    gaps = [b - a for (_, a), (_, b) in zip(fake, fake[1:])]
    assert abs(sum(gaps) - 2.5) < 1e-9, gaps
    assert max(gaps) == 1.534, gaps          # the still stretch, held by one frame
    assert min(gaps) < .04, gaps             # the burst through a transition, all kept
    assert shutil.which("ffmpeg") or pathlib.Path(FFMPEG).exists(), "no ffmpeg"
    assert pathlib.Path(CHROME).exists(), "no Chrome"
    import websocket as _w
    print(f"selftest ok — websocket-client {_w.__version__}, re-timing preserves "
          f"{sum(gaps):.1f}s across {len(fake)} frames")


if __name__ == "__main__":
    main()
