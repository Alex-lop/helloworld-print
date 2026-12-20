"""Build the pitch cut, picture and voice, from pitch/script.md.

  python3 pitch.py              scratch voice, the whole cut
  python3 pitch.py --stills     just re-shoot the pictures
  python3 pitch.py --selftest   the timing and mapping checks, no audio, no Chrome

Writes video/pitch_scratch.mp4, NOT video/pitch.mp4. package/build.py copies
video/pitch.mp4 into docs/pitch.mp4, which is the scored deliverable, so a cut with a
macOS `say` voice sitting at that path would ship to the judges at the right length, in
the right place, with nothing to flag it. pitch.mp4 is written only from Alex's real
takes, by --takes, once they are in ~/Desktop/pitch-takes/.

The picture for every line is one of three things: a slate for the parts they film
themselves, a clip of the film's own opening, or a still of the live site seeked with
?play=1&t=. Nobody records clicks.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

import assemble
import render

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / ".pitch"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FPS = 30
GAP = 0.28                      # silence between lines, as a real reader would pause
# Extra silence after one line, where the script asks the picture to hold. It is added to
# the voice and to the picture from the same number, because when the two were worked out
# separately the opening ran 0.92 s long and every line after it sat late.
HOLD = {5: 1.0}                 # "No network fits … Zero."  Hold.
PUSH = 0.045                    # how far a still pushes in over its own line
XFADE = 0.42
XF = 0.5                        # the dissolve into and out of the voice-over
CEILING = 180.0                 # the judges stop at three minutes
TRIGGER = 175.0                 # start trimming here, so a long read never reaches it
TIGHT = 0.25                    # the voice-over gap to fall back to
# Dropped only if tightening the gaps is not enough, in this order. Line 12 is
# jargon-heavy and the one the coordinator picked; the limits line stays whatever
# happens, because Execution is scored on real limits being handled.
DROPPABLE = [12]                    # seconds each picture takes to dissolve in from the last

# Which lines they film and which we draw. Rows 0-3 and 26-31 are on camera.
PART1, PART2, PART3 = range(0, 4), range(4, 26), range(26, 32)

# Which frame of the site's own walk each spoken line looks at, and how far into that
# frame's dwell. Named rather than timed on purpose: the page's dwell table has already
# been retimed twice this evening, and a list of absolute seconds goes quietly wrong when
# it moves again. The seconds are computed from the page's own PLAY array at capture time.
# A negative fraction means "start this many seconds BEFORE that frame's dwell", so the
# line opens on the page changing into the state it is about. The page's motion is real
# but sparse -- about fifteen transitions in 133 s, each well under a second -- so a
# window placed a fraction into a dwell lands on a still picture almost every time. Of
# twenty instants sampled across the first cut from the recording, three were moving.
# Every line that introduces a step now enters on its transition; lines that share a step
# with the line before hold, because there is no second transition to show them.
ENTER = -0.6
SITE = {
    # Not ENTER: step 1 is preceded by s-close, the dark "Don't trust the model" section
    # that ends the video, and entering across that boundary put the ending card on
    # screen under the demo's first line. A fraction inside step 1 still catches the
    # panel's own entry animation.
    6: (1, .02),       # step 1, READ: the abstracts
    7: (1, .55),       # the kept sentence, highlighted inside the abstract
    8: (1, .90),       # 128 facts
    9: (2, ENTER),       # step 2, the solver holds every network
    10: (2, .80),      # 0 — the papers contradict each other
    11: (3, ENTER),      # step 3, six links that would repair it
    12: (3, .60),      # AG → AP3, in the 2004 model, claimed by no abstract
    13: (3, .90),      # 88,404
    14: (4, ENTER),      # step 4, seven links hold in every case
    15: (4, .60),      # check = true
    16: (4, .88),      # check = false
    17: (5, ENTER),      # step 5, the pick
    18: (5, .50),      # knock out LFY, read AP1
    19: (5, .85),      # 44,202 / 44,202
    20: (6, ENTER),      # step 6, the plate
    21: (7, ENTER),      # step 7, the sealed door
    22: ("run", ENTER),  # AP1 off
    23: ("run", .85),  # the eighth link, Lean-checked
    24: ("replay", ENTER),
    25: ("replay", .70),   # a median of 11.5 against 19
    # the page's own closing words are the video's last words, so it plays itself out
    31: ("s-close", ENTER),
}
# How far the recording's clock runs ahead of the walk's: the page composites its first
# frame a moment before PLAY's first setTimeout lands. Measured off the s-hero to
# s-problem change, which the walk puts at t=8 and the recording caught at 8.3.
REC_OFFSET = 0.3
RECORDING = HERE / "site_play.mp4"
# The site as it appears in the film, fixed. The page has since been rebuilt as one page
# and the walkthrough moved, so the video stays pinned here rather than chasing it.
SITE_COMMIT = "6bfac96"
SLATE = {i: ("PART 1 · ON CAMERA", "Alex and teammate, to camera") for i in PART1}
SLATE.update({i: ("PART 3 · ON CAMERA", "Alex and teammate, to camera")
              for i in PART3 if i not in SITE})


def pinned_root(commit=None):
    """The site as published at one commit, exported once and reused.

    The video is locked to SITE_COMMIT. The working tree is not a safe source: the demo
    has already been rebuilt as one page there, and reading PLAY out of it now fails
    outright -- which is the good failure. Reading a half-changed one silently would not.
    """
    commit = commit or SITE_COMMIT
    root = OUT / f"site-{commit}"
    if not root.exists():
        root.mkdir(parents=True)
        subprocess.run(f"git archive {commit} demo video/loops | tar -x -C {root}",
                       shell=True, cwd=ROOT, check=True)
    return root


def play_table(root=None):
    """The site's own frame/dwell list, read from the pinned demo so the two cannot drift."""
    page = (root or pinned_root()) / "demo" / "index.html"
    m = re.search(r"const PLAY = \[(.*?)\];", page.read_text(), re.S)
    if not m:
        raise SystemExit(f"{page} has no PLAY table — it is not the site the video was "
                         f"cut against (pinned commit {SITE_COMMIT})")
    block = m.group(1)
    out, t = {}, 0.0
    for m in re.finditer(r"\[\s*(?:'([^']+)'|(\d+))\s*,\s*([\d.]+)\s*\]", block):
        key = m.group(1) if m.group(1) else int(m.group(2))
        hold = float(m.group(3))
        out[key] = (t, hold)
        t += hold
    return out, t


def site_seconds(root=None):
    """line -> the second of the walk to seek to."""
    play, total = play_table(root)
    at = {}
    for i, (frame, frac) in SITE.items():
        if frame not in play:
            raise SystemExit(f"line {i} wants the site frame {frame!r}, which ?play no "
                             f"longer has. The page's frames are now: {list(play)}")
        t0, hold = play[frame]
        at[i] = t0 + frac if frac < 0 else t0 + hold * frac
    return at, total


TAKES = pathlib.Path.home() / "Desktop" / "pitch-takes"


def newest_take(where=None):
    """Alex's camera file, chosen out loud rather than silently.

    Not just "the newest": the folder already holds TEST_RUN_edit.mp4, an edit of an
    older script from another session, and a take copied off a phone keeps the phone's
    timestamp and can be older than anything beside it. So test material is excluded by
    name, what was chosen is printed with its length, and take_spans refuses a file whose
    first line is not the first line of the script we are cutting to.
    """
    d = pathlib.Path(where) if where else TAKES
    cand = [f for f in d.glob("*")
            if f.suffix.lower() in (".mov", ".mp4", ".m4v")
            and not f.name.upper().startswith(("TEST_RUN", "TRIAL"))]
    if not cand:
        raise SystemExit(f"no camera file in {d} yet (test material is ignored)")
    pick = max(cand, key=lambda f: f.stat().st_mtime)
    if len(cand) > 1:
        print(f"{len(cand)} camera files; taking the newest:")
        for f in sorted(cand, key=lambda f: -f.stat().st_mtime):
            print(f"  {'->' if f == pick else '  '} {f.name}  {dur(f) / 60:.0f}m"
                  f"{dur(f) % 60:04.1f}s")
    return pick


def take_spans(lines, take):
    """Where every script line sits in the recording: {line: (start, end)}.

    Alex films continuously, so one file holds all three parts. The matcher in
    assemble.py already knows how to find a line in a read: it groups the speech
    segments by the script line each one reads, handles a line said twice, and handles a
    line split by a pause in the middle.
    """
    wav = OUT / "take.wav"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(take),
                    "-vn", "-ar", "16000", "-ac", "1", str(wav)], check=True)
    print(f"take: {take.name}  {mmss(dur(take))}")
    segs, total = assemble.silences(wav)
    texts = assemble.transcribe(wav, segs, OUT)
    # Check the opening before anything else: a file of the wrong script matches almost
    # nothing, and the useful message is "this is the wrong recording", not a list of
    # thirty missing lines.
    first = assemble.keywords(lines[0][1])
    opening = assemble.keywords(" ".join(texts[:3]))
    if first and len(first & opening) / len(first) < 0.4:
        raise SystemExit(
            f"{take.name} does not open with the script's first line.\n"
            f"  script: {lines[0][1]}\n"
            f"  take:   {' '.join(texts[:3])[:90]}\n"
            f"This is probably not the take -- an older edit, or a different script.")
    groups, unmatched = assemble.match(texts, lines)
    missing = [i for i in range(len(lines)) if i not in groups]
    if missing:
        raise SystemExit("these script lines were not found in the take, so the cut would "
                         "silently skip them:\n" +
                         "\n".join(f"  {i:2d}  {lines[i][1][:70]}" for i in missing))
    spans = {j: (segs[g[0]][0], segs[g[-1]][1]) for j, g in groups.items()}
    print(f"take {take.name}: {total:.0f}s, all {len(lines)} lines found"
          + (f", {len(unmatched)} segments unused" if unmatched else ""))
    return spans


def camera(take, a, b, out, lift=0.0):
    """One continuous stretch of the camera, levelled and framed to 1920x1080.

    Taken whole rather than cut line by line: the words have to stay on the lips, and a
    gap inserted between two lines of a continuous read would freeze the picture mid
    sentence.
    """
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{max(0, a - lift):.3f}", "-to", f"{b:.3f}", "-i", str(take),
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,"
                           "crop=1920:1080,fps=30,format=yuv420p",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
                    "-c:v", "libx264", "-crf", "18", "-preset", "slow",
                    "-c:a", "aac", "-b:a", "160k", str(out)], check=True)
    return dur(out)


def say(text, wav):
    """One line in a synthetic voice. Only ever a stand-in for Alex's own read."""
    aiff = wav.with_suffix(".aiff")
    spoken = re.sub(r"[`*]", "", text).replace("[teammate]", "teammate")
    subprocess.run(["say", "-v", "Daniel", "-o", str(aiff), spoken], check=True)
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(aiff),
                    "-ar", "48000", "-ac", "1", str(wav)], check=True)
    aiff.unlink()
    return dur(wav)


def dur(path):
    return float(subprocess.run(["/opt/homebrew/bin/ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True).stdout)


GAP_NOW = [GAP]                 # lowered by the trim chain when a read runs long


def mmss(t):
    """m:ss.s. Not f"{t/60:.0f}", which rounds: that printed 176 seconds as 3:56.0,
    overstating by a minute the one number that decides whether we are disqualified."""
    return f"{int(t // 60)}:{t % 60:04.1f}"


def gap_after(i):
    return GAP_NOW[0] + HOLD.get(i, 0.0)


def plan_length(durs, spans, dropped=()):
    """How long the finished cut would be, before building any of it.

    Parts 1 and 3 are continuous camera and cannot be tightened, so the only lever is
    the voice-over: its gaps, and in the last resort a line.
    """
    cam1 = (spans[3][1] + .4) - (spans[0][0] - .4)
    cam3 = (spans[31][1] + .8) - (spans[26][0] - .4)
    body = sum(durs[i] + gap_after(i) for i in PART2 if i not in dropped)
    return cam1 + body + cam3 - 2 * XF, cam1, body, cam3


def fit(durs, spans):
    """Bring a long read under the ceiling, by the agreed order of sacrifices."""
    dropped = []
    total = plan_length(durs, spans, dropped)[0]
    if total <= TRIGGER:
        return dropped, total
    print(f"the read comes to {mmss(total)} — trimming")
    GAP_NOW[0] = TIGHT
    total = plan_length(durs, spans, dropped)[0]
    print(f"  voice-over gaps to {TIGHT}s: {mmss(total)}")
    for i in DROPPABLE:
        if total <= TRIGGER:
            break
        dropped.append(i)
        total = plan_length(durs, spans, dropped)[0]
        print(f"  dropped line {i} ({LINES_CACHE[i][1][:44]}…): "
              f"{mmss(total)}")
    if total > CEILING:
        print(f"  STILL {total - CEILING:.0f}s OVER THREE MINUTES after every trim — "
              f"the read itself is too long; Alex needs to re-record shorter or cut a line")
    return dropped, total


LINES_CACHE = []


def times(lines, durs):
    """Absolute start of every line, and the length of the whole read."""
    t, out = 0.0, []
    for i, d in enumerate(durs):
        out.append(t)
        t += d + gap_after(i)
    return out, t


def write_times(lines, starts, durs):
    """pitch_times.js, which film.html reads so the opening moves with the voice."""
    data = {"lines": [{"i": i, "t": round(s, 3), "d": round(d, 3)}
                      for i, (s, d) in enumerate(zip(starts, durs))]}
    (HERE / "pitch_times.js").write_text("window.PITCH_TIMES = " + json.dumps(data) + ";\n")
    return data


def slate_png(port, i, head, sub, caption, out):
    q = f"head={head}&sub={sub}&cap={caption}"
    render.chrome(f"http://127.0.0.1:{port}/slate.html?{q}",
                  extra=[f"--screenshot={out}", "--virtual-time-budget=4000"]).wait()


def serve_root(root=None):
    """A second server rooted at the repo, for the site.

    render.serve() is rooted at video/, and the demo lives beside it. Asking that server
    for /../demo/index.html does not reach it: SimpleHTTPRequestHandler refuses the
    traversal and answers 404, which Chrome screenshots happily, so the whole demo section
    of the cut came out as error pages that looked like blank slides.
    """
    import functools
    import http.server
    import socket
    import threading
    # not render.Handler: it hardcodes directory=video/ in its own __init__, so passing
    # another one raises inside the request thread and Chrome gets no answer at all
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(H, directory=str(root or ROOT))
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def site_png(port, t, out):
    render.chrome(f"http://127.0.0.1:{port}/demo/index.html?play=1&t={t}",
                  extra=[f"--screenshot={out}", "--virtual-time-budget=6000"]).wait()
    # a 404 page is a valid screenshot and silently became 21 blank frames once
    if out.stat().st_size < 20000:
        raise SystemExit(f"{out.name} is {out.stat().st_size} bytes — the site did not render")


def rec_clip(start, seconds, out):
    """A piece of the recording of the page playing itself.

    Preferred over a still wherever it exists: the recording holds the transitions that
    no seek can reach, and it is also the only way the landing sections appear at all --
    under ?t= every one but the hero renders blank, while in real playback they are
    there. No push-in here; the picture is already moving.
    """
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{start + REC_OFFSET:.3f}", "-i", str(RECORDING),
                    "-t", f"{seconds:.3f}", "-vf", f"fps={FPS},format=yuv420p",
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                    "-an", str(out)], check=True)
    got = dur(out)
    if got < seconds - 0.15:
        raise SystemExit(f"the recording runs out {seconds - got:.1f}s short at "
                         f"{start:.1f}s — record more than the walk's full length")


def clip(png, seconds, out, prev=None, push=PUSH):
    """One line's picture: the still held, pushing in slowly, dissolving in from the last.

    The dissolve is the cut's only real motion in the demo, and it is not decoration. The
    site cannot be filmed playing: under &t= it renders one settled state per seek (frames
    at t=74.0, 74.2 and 74.4 are pixel-identical, then it jumps), and under virtual time
    every transition completes inside the budget, so no frame rate catches one mid-way.
    Dissolving between the states the page does show puts that movement back.

    Built per clip rather than with a chain of xfades so each piece keeps exactly the
    length its line needs; an xfade chain shortens the timeline at every join, and the
    voice would walk away from the picture.
    """
    n = max(2, round(seconds * FPS))
    zoom = (f"scale=3840:-2,zoompan=z='1+{push}*on/{n}':d=1:s=1920x1080:fps={FPS}"
            f",setsar=1,format=yuv420p")
    if prev is None:
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
                        "-i", str(png), "-frames:v", str(n), "-vf", zoom,
                        "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                        str(out)], check=True)
        return
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-loop", "1", "-i", str(prev), "-loop", "1", "-i", str(png),
                    "-filter_complex",
                    f"[1:v]format=rgba,fade=in:st=0:d={XFADE}:alpha=1[top];"
                    f"[0:v][top]overlay=shortest=0,{zoom}[v]",
                    "-map", "[v]", "-frames:v", str(n),
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                    str(out)], check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--stills", action="store_true", help="re-shoot the pictures only")
    p.add_argument("--takes", action="store_true",
                   help="build the real video/pitch.mp4 from ~/Desktop/pitch-takes/")
    p.add_argument("--takes-dir", default=None,
                   help="read the camera file from here instead (for testing the path)")
    p.add_argument("--site", default=SITE_COMMIT, metavar="COMMIT",
                   help=f"the commit of the site to capture (default {SITE_COMMIT})")
    args = p.parse_args()

    lines = assemble.script_lines()
    if args.selftest:
        return selftest(lines)

    OUT.mkdir(exist_ok=True)
    print(f"{len(lines)} lines: {len(PART1)} on camera, {len(PART2)} voice-over, "
          f"{len(PART3)} on camera")

    if args.takes:
        take = newest_take(args.takes_dir)
        spans = take_spans(lines, take)
        durs = [spans[i][1] - spans[i][0] for i in range(len(lines))]
        LINES_CACHE[:] = lines
        dropped, planned = fit(durs, spans)
        for i in range(len(lines)):              # each line's own audio, from his read
            a, b = spans[i]
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                            "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(take), "-vn",
                            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                            "-ar", "48000", "-ac", "1", str(OUT / f"v{i:02d}.wav")],
                           check=True)
    else:
        dropped = []
        durs = [say(s, OUT / f"v{i:02d}.wav") for i, (_, s) in enumerate(lines)]
    starts, total = times(lines, durs)
    write_times(lines, starts, durs)
    print(f"{'read' if args.takes else 'scratch voice'}: "
          f"{mmss(total)}")

    srv, port = render.serve()
    root = pinned_root(args.site)
    print(f"site pinned to {args.site}")
    rsrv, rport = serve_root(root)
    at, total_walk = site_seconds(root)
    print(f"site walk is {total_walk:.0f}s; capturing {len(at)} frames of it")

    # the film's opening, rendered to the two lines it now carries
    open_len = sum(durs[i] + gap_after(i) for i in (4, 5))
    subprocess.run([sys.executable, str(HERE / "render.py"), "--pitch",
                    "--from", "0", "--to", f"{open_len:.2f}",
                    "--out", str(OUT / "open.mp4")], check=True)

    use_rec = RECORDING.exists() and not args.stills
    print(f"demo pictures from {'the recording of the page playing itself'
                                if use_rec else 'held stills (no site_play.mp4)'}")
    parts, prev_png = [], None
    for i, (_, said) in enumerate(lines):
        if i in (4, 5):
            continue                                  # covered by the opening clip
        if args.takes and i not in PART2:
            continue                                  # Alex's own footage covers these
        if i in dropped:
            continue                                  # trimmed to fit three minutes
        png, mp4 = OUT / f"p{i:02d}.png", OUT / f"c{i:02d}.mp4"
        if i in SITE and use_rec:
            rec_clip(at[i], durs[i] + gap_after(i), mp4)
            prev_png = None                           # a moving shot needs no dissolve
            parts.append((i, mp4))
            continue
        if args.stills or not png.exists():
            if i in SLATE:
                head, sub = SLATE[i]
                slate_png(port, i, head, sub, said, png)
            else:
                site_png(rport, at[i], png)
        clip(png, durs[i] + gap_after(i), mp4, prev=prev_png)
        prev_png = png
        parts.append((i, mp4))

    if args.stills:
        return print(f"pictures in {OUT}")

    order = []
    for i, mp4 in parts:
        if i == 6:
            order.append(OUT / "open.mp4")            # the opening sits before line 6
        order.append(mp4)
    listing = OUT / "parts.txt"
    listing.write_text("".join(f"file '{m}'\n" for m in order))

    # the voice: every line in order, each followed by its own gap of silence.
    # With --takes only Part 2 is voice over pictures; Parts 1 and 3 carry their own.
    want = [i for i in range(len(lines))
            if (not args.takes or i in PART2) and i not in dropped]
    voice = OUT / "voice.wav"
    for g in sorted({gap_after(i) for i in want}):
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=48000:cl=mono", "-t", f"{g:.3f}",
                        str(OUT / f"sil{g:.2f}.wav")], check=True)
    vlist, rows = OUT / "voice.txt", []
    for i in want:
        rows.append(f"file '{OUT}/v{i:02d}.wav'\n")
        rows.append(f"file '{OUT}/sil{gap_after(i):.2f}.wav'\n")
    vlist.write_text("".join(rows))
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", str(vlist), "-c", "copy", str(voice)], check=True)

    # picture and voice are built from the same numbers; if they ever disagree the cut
    # drifts a little further out of sync with every line, so check before encoding
    pic = sum(dur(m) for _, m in parts) + dur(OUT / "open.mp4")
    if abs(pic - dur(voice)) > 0.25:
        raise SystemExit(f"picture is {pic:.2f}s but the voice is {dur(voice):.2f}s — "
                         f"the cut would drift; check HOLD and gap_after")

    body = OUT / "body.mp4" if args.takes else HERE / "pitch_scratch.mp4"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(voice),
                    "-c:v", "libx264", "-crf", "19", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", str(body)], check=True)

    out = body
    if args.takes:
        # His footage either side of the voice-over, each taken as one continuous stretch
        # so the words stay on the lips, joined with a short dissolve.
        one = camera(take, spans[0][0] - .4, spans[3][1] + .4, OUT / "cam1.mp4")
        three = camera(take, spans[26][0] - .4, spans[31][1] + .8, OUT / "cam3.mp4")
        mid = dur(body)
        # A trial of this path must never land on the shipping name: package/build.py
        # copies video/pitch.mp4 into docs/pitch.mp4, and the first run of --takes against
        # a stand-in file produced a complete, plausible 2:30 video of a blank card read
        # by a synthetic voice, sitting exactly where the judges' copy is taken from.
        out = HERE / ("pitch_trial.mp4" if args.takes_dir else "pitch.mp4")
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                        "-i", str(OUT / "cam1.mp4"), "-i", str(body), "-i", str(OUT / "cam3.mp4"),
                        "-filter_complex",
                        f"[0:v][1:v]xfade=transition=fade:duration={XF}:"
                        f"offset={one - XF:.3f}[a];"
                        f"[a][2:v]xfade=transition=fade:duration={XF}:"
                        f"offset={one + mid - 2 * XF:.3f}[v];"
                        f"[0:a][1:a]acrossfade=d={XF}[b];[b][2:a]acrossfade=d={XF}[aout]",
                        "-map", "[v]", "-map", "[aout]",
                        "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                        str(out)], check=True)
        print(f"camera {one:.1f}s + voice-over {mid:.1f}s + camera {three:.1f}s")

    d = dur(out)
    print(f"{out}  {mmss(d)}  ({out.stat().st_size / 1e6:.1f} MB)")
    if d > 180:
        print(f"OVER THREE MINUTES by {d - 180:.1f}s — the judges stop watching at 3:00")
    elif args.takes:
        print(f"{180 - d:.0f}s under the three-minute limit")


def selftest(lines):
    assert len(lines) == 32, f"expected 32 script lines, got {len(lines)}"
    # every line gets a picture, and no line gets two
    drawn = set(SITE) | set(SLATE) | {4, 5}
    missing = [i for i in range(len(lines)) if i not in drawn]
    assert not missing, f"no picture for line(s) {missing}: {[lines[i][1][:40] for i in missing]}"
    assert not (set(SITE) & set(SLATE)), "a line has both a slate and a site frame"
    # every frame the cut asks for still exists in the page, and the demo lines walk
    # forwards through it rather than jumping about
    at, total_walk = site_seconds()
    demo = [at[i] for i in sorted(SITE) if i in PART2]
    assert demo == sorted(demo), f"the demo lines walk backwards through the site: {demo}"
    # an ENTER line must still sit inside the recording, not before it starts
    assert min(at.values()) >= 0, f"a clip starts before the walk does: {min(at.values())}"
    assert all(0 <= v < total_walk for v in at.values()), "a seek is off the site's timeline"
    # nominal timing should land near three minutes, so a bad script is caught before a render
    starts, total = times(lines, [max(1.2, len(s.split()) / 2.6) for _, s in lines])
    assert 120 < total < 210, f"nominal read is {total:.0f}s, nowhere near 2:45"
    # the trim chain, which only ever runs against a long read and so would otherwise
    # first be exercised on the night, with the real take and no time to check it
    LINES_CACHE[:] = lines
    spans = {0: (0, 6), 3: (19, 25), 26: (45, 50), 31: (85, 90)}
    GAP_NOW[0] = GAP
    # derive a per-line length that lands just over the trigger, rather than hardcoding
    # one that stops testing anything the first time a constant moves
    fixed = plan_length([0.0] * len(lines), spans)[0]
    d = (TRIGGER + 1.0 - fixed) / len(PART2)
    long = [d] * len(lines)
    before = plan_length(long, spans)[0]
    assert TRIGGER < before < CEILING, f"the long-read case is not long enough: {before}"
    dropped, after = fit(long, spans)
    assert GAP_NOW[0] == TIGHT, "the gaps were not tightened first"
    assert dropped == [12], f"wrong line dropped: {dropped}"
    assert after <= TRIGGER, f"still {after:.1f}s after trimming"
    # and Parts 1 and 3 are never touched, being continuous on camera
    assert plan_length(long, spans, dropped)[1] == plan_length(long, spans)[1], \
        "the camera parts were trimmed"
    GAP_NOW[0] = GAP
    print(f"trim chain: {before:.1f}s -> {after:.1f}s by tightening gaps and dropping "
          f"line {dropped[0]}")

    print(f"selftest ok — 32 lines, {len(SITE)} site frames, {len(SLATE)} slates, "
          f"nominal {mmss(total)}")


if __name__ == "__main__":
    main()
