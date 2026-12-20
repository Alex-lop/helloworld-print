#!/usr/bin/env python3
"""Cut the pitch from one continuous on-camera recording of SCRIPT_V3.

    python3 cut.py                 the submission: video/pitch.mp4, 3:00 at most
    python3 cut.py --full          every line, no trimming: video/pitch_full.mp4
    python3 cut.py --selftest      the checks, no rendering

The recording is a single 7:28 take with retakes and pauses in it, so the job is to
find the best reading of each of the 30 script lines and put them end to end with the
gaps tightened. Everything downstream -- captions, lower thirds, cutaways -- hangs off
those 30 spans.

Why the matcher is not the one in assemble.py: that one walks the transcript forwards
once, which is right for a clean read and wrong here. A line read three times appears
three times, and a single-pass matcher takes the first attempt -- usually the worst, and
often the one that breaks off halfway. This scores every window of the transcript
against every line, then picks one window per line in increasing time order, so a
retake wins over the attempt it was correcting.
"""
import argparse, json, pathlib, re, shutil, subprocess, sys

import assemble

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / ".v3"
TAKE = pathlib.Path.home() / "Desktop/FINAL VERSION_DONE.mov"
SCRIPT = pathlib.Path.home() / "Desktop/pitch-takes/SCRIPT_V3.txt"
MODEL = pathlib.Path.home() / ".cache/whisper.cpp/ggml-base.en.bin"
FFMPEG, FFPROBE = "/opt/homebrew/bin/ffmpeg", "/opt/homebrew/bin/ffprobe"
ANIM = HERE / "anim"                       # the site session's clips; it alone writes here
SHOTS = HERE / "shots"                     # the ones built here, from film.html
MINE = {11: "s11.mp4", 13: "s13.mp4", 15: "s15.mp4", 17: "s17.mp4",
        19: "s19.mp4", 21: "s21.mp4", 22: "s22.mp4"}
# Measured, not guessed: with the picture and the sound both compared against the
# recording, the sound came out about 1.8 frames behind the picture -- a quarter of it
# the latency of afftdn and loudnorm, the rest the segment cutting. A control proved
# both measurements read exactly 0 on the recording itself before this was applied.
SOUND_LEAD = 0.060

CEILING = 300.0                            # the organisers lifted the cap to five minutes
TARGET = 290.0
GAP = 0.22                                 # between lines, inside a turn
TURN_GAP = 0.34                            # between speakers, where a breath reads right
LEAD, TAIL = 0.14, 0.18                    # kept either side of a line's own words

# Dropped, in this order, only if tightening is not enough: the coordinator's order,
# by parsed line index rather than by the script's rough timestamps.
#   23 "And the AI only reads..."      (repeats line 27)
#   26 "Lean ... functional programming language ..."
#    4 "So when scientists plan ..."
#   12 "One of those six ... 2004 ..."
#   18 first sentence only (see below)
DROPPABLE = [23, 26, 4, 12, 18]
# Line 18 is "LabLoop writes the lab instructions, ready for a robot. For the demo, we
# simulate the result: off." Only the first sentence may go. The disclosure always
# stays: without it a simulated result is shown as a real one, which would be the one
# dishonest frame in the film.
HALF_DROP = {18: "For the demo"}

W, H, FPS = 1920, 1080, 30


def mmss(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def dur(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip())


# ----------------------------------------------------------------- the script

def script_lines(path=SCRIPT):
    """[(index, speaker, said, anim)] in script order, from the file Alex read from."""
    lines, speaker = [], None
    for raw in path.read_text().splitlines():
        turn = re.match(r"-+ PART \d+ · (\w+) ·", raw)
        if turn:
            speaker = turn.group(1)
            continue
        m = re.match(r"(\d+:\d\d)\s+(.*)", raw.strip())
        if not m or speaker is None:
            continue
        body = m.group(2)
        anim = None
        a = re.search(r"\[ANIM:\s*(.*?)\]\s*$", body)
        if a:
            anim, body = a.group(1), body[:a.start()]
        lines.append((len(lines), speaker, body.strip(), anim))
    return lines


# ----------------------------------------------------------------- the transcript

def words(force=False):
    """[(start, end, word)] for the whole recording, transcribed once and cached."""
    js = OUT / "words.json"
    if force or not js.exists():
        OUT.mkdir(exist_ok=True)
        wav = OUT / "take.wav"
        if not wav.exists():
            run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(TAKE),
                 "-vn", "-ar", "16000", "-ac", "1", str(wav)])
        run(["/opt/homebrew/bin/whisper-cli", "-m", str(MODEL), "-f", str(wav),
             "-ml", "1", "-oj", "-of", str(OUT / "words"), "--no-prints"],
            stdout=subprocess.DEVNULL)
    out = []
    for w in json.load(js.open())["transcription"]:
        t = w["text"].strip()
        if t:
            out.append((w["offsets"]["from"] / 1000, w["offsets"]["to"] / 1000, t))
    return out


# ----------------------------------------------------------------- matching

NUMS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
        "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
        "eleven": "11", "twelve": "12", "nineteen": "19", "twenty": "20",
        "hundred": "100", "thousand": "1000", "million": "1000000",
        "billion": "1000000000"}


def kw(s):
    """Matchable stems. Not assemble.keywords: this recording needs more forgiveness.

    base.en writes "Does it save time" as "The it says tab", "replayed" as "replace",
    "seven" as "7" and "thousands of dollars" as "1000 upload er". Exact tokens found
    one line in thirty not at all. So numbers are written one way whichever way they
    were said, and a word is matched on its first five letters, which is enough to put
    proved with proves and experiment with experiments without merging unrelated words.
    """
    out = set()
    for t in re.findall(r"[a-z0-9']+", s.lower()):
        t = NUMS.get(t.rstrip("s"), t)
        if t.isdigit():
            out.add(t)
        elif len(t) > 2 and t not in assemble.STOP and t not in assemble.MANGLED:
            out.add(t[:5])
    return out

def candidates(line, ws, per_line=6):
    """The best few places in the recording where this line was read.

    Scores every window whose length is near the line's own, keeps the local maxima.
    """
    want = kw(line)
    if not want:
        return []
    n = max(3, len(line.split()))
    best = []
    for lo in range(len(ws)):
        for size in (int(n * .7), n, int(n * 1.35)):
            hi = min(len(ws), lo + max(3, size))
            got = kw(" ".join(w[2] for w in ws[lo:hi]))
            score = len(want & got) / len(want)
            if score >= .5:
                best.append((score, lo, hi))
    best.sort(key=lambda b: (-b[0], b[1]))
    picked = []
    for score, lo, hi in best:                      # keep non-overlapping local maxima
        if all(hi <= p[1] or lo >= p[2] for p in picked):
            picked.append((score, lo, hi))
        if len(picked) >= per_line:
            break
    return sorted(picked, key=lambda p: p[1])


def choose(lines, ws):
    """One window per line, in increasing time order: the readings that form the take.

    A later candidate of equal score beats an earlier one, which is what makes a retake
    win over the attempt it was correcting.
    """
    cands = [candidates(s, ws) for _, _, s, _ in lines]
    missing = [i for i, c in enumerate(cands) if not c]
    if missing:
        for i in missing:
            print(f"  line {i} not found: {lines[i][2][:70]}")
        raise SystemExit(f"{len(missing)} script lines are not in the recording")
    # best[i][j] = (total score, back-pointer) for line i taking its j'th candidate
    NEG = -1e9
    best = [[(NEG, None)] * len(c) for c in cands]
    for j, (sc, lo, hi) in enumerate(cands[0]):
        best[0][j] = (sc + lo * 1e-6, None)         # the nudge prefers a later reading
    for i in range(1, len(lines)):
        for j, (sc, lo, hi) in enumerate(cands[i]):
            for k, (_, plo, phi) in enumerate(cands[i - 1]):
                # the start must advance, but the windows may overlap: they are sized
                # from the line's word count, so a long line regularly runs a word or
                # two into the next. The overlap is clipped below, not forbidden here.
                if plo < lo and best[i - 1][k][0] > NEG:
                    cand = best[i - 1][k][0] + sc + lo * 1e-6
                    if cand > best[i][j][0]:
                        best[i][j] = (cand, k)
    end = max(range(len(cands[-1])), key=lambda j: best[-1][j][0])
    if best[-1][end][0] <= NEG:
        raise SystemExit("no ordering of the matches covers every line in sequence")
    order, i = [], len(lines) - 1
    while i >= 0:
        order.append(end)
        end = best[i][end][1]
        i -= 1
    order.reverse()
    picks = []
    for i, j in enumerate(order):
        sc, lo, hi = cands[i][j]
        # A window is sized from the line's word count, so it overshoots at both ends.
        # What it swallows is not silence but speech: the tail of the attempt before it,
        # which on a retake is the same words again. Line 19's window opened on "again,
        # proves" -- the end of the attempt Alex broke off -- and dropping tokens that
        # carry no keyword left it there, because those ARE the line's keywords.
        # So shrink to the smallest window holding the same matched words: a duplicated
        # prefix goes, because every word in it occurs again further in.
        want = kw(lines[i][2])
        covered = kw(" ".join(w[2] for w in ws[lo:hi])) & want
        while lo < hi - 1 and kw(" ".join(w[2] for w in ws[lo + 1:hi])) & want >= covered:
            lo += 1
        while hi - 1 > lo and kw(" ".join(w[2] for w in ws[lo:hi - 1])) & want >= covered:
            hi -= 1
        picks.append((sc, lo, hi))
    spans = []
    for i, (sc, lo, hi) in enumerate(picks):
        if i + 1 < len(picks):
            hi = min(hi, picks[i + 1][1])          # never speak a word twice
        if hi <= lo:
            raise SystemExit(f"line {i} is wholly inside line {i + 1}'s match")
        end = ws[hi - 1][1] + TAIL
        if i + 1 < len(picks):                     # and never run into the next line
            end = min(end, ws[picks[i + 1][1]][0] - 0.02)
        spans.append((ws[lo][0] - LEAD, end, sc))
    return spans


# ----------------------------------------------------------------- planning

def half_span(line, span, ws):
    """The span of a line from its kept sentence onwards, for a half drop."""
    head = kw(HALF_DROP[line[0]])
    inside = [k for k, w in enumerate(ws) if span[0] <= w[0] <= span[1]]
    for k in inside:
        if kw(" ".join(w[2] for w in ws[k:k + len(head) + 2])) >= head:
            return (ws[k][0] - LEAD, span[1], span[2])
    raise SystemExit(f"line {line[0]}: cannot find \"{HALF_DROP[line[0]]}\" to cut back to")


def plan(lines, spans, dropped=()):
    """[(index, t_in_cut, length)] and the total, for the lines we are keeping.

    A line in both dropped and HALF_DROP is not removed: it is shortened to the part
    that must stay.
    """
    out, t = [], 0.0
    prev_speaker = None
    for i, (_, speaker, _, _) in enumerate(lines):
        if i in dropped and i not in HALF_DROP:
            continue
        a, b, _ = spans[i]
        if out:
            t += TURN_GAP if speaker != prev_speaker else GAP
        out.append((i, t, b - a))
        t += b - a
        prev_speaker = speaker
    return out, t


def tight_total(lines, spans, dropped=()):
    """What the cut will actually run to, pauses tightened. plan() measures the raw
    spans, which are a third longer: every length decision has to use this one."""
    return sum(b - a for a, b, _ in keep_ranges(lines, spans, dropped))


def fit(lines, spans):
    """Drop lines, in the agreed order, until the cut is under the ceiling."""
    dropped, spans = [], list(spans)
    total = tight_total(lines, spans)
    print(f"every line, as read: {mmss(total)}")
    for i in DROPPABLE:
        if total <= TARGET:
            break
        dropped.append(i)
        if i in HALF_DROP:
            spans[i] = half_span(lines[i], spans[i], words())
        total = tight_total(lines, spans, dropped)
        half = " (first sentence only)" if i in HALF_DROP else ""
        print(f"  dropped line {i}{half}: {mmss(total)}  — {lines[i][2][:52]}…")
    if total > CEILING:
        raise SystemExit(
            f"still {total - CEILING:.1f}s over three minutes with every allowed cut "
            f"made. The reading is too long; ask for another line to drop.")
    return dropped, spans, total


# ----------------------------------------------------------------- selftest

def selftest():
    lines = script_lines()
    assert len(lines) == 30, f"expected 30 script lines, got {len(lines)}"
    speakers = [s for _, s, _, _ in lines]
    assert speakers[0] == "ALEX" and speakers[8] == "TEAMMATE", speakers[:9]
    assert len({tuple(speakers)}) == 1
    turns = [s for i, s in enumerate(speakers) if i == 0 or s != speakers[i - 1]]
    assert turns == ["ALEX", "TEAMMATE", "ALEX", "TEAMMATE", "ALEX"], turns
    assert sum(1 for _, _, _, a in lines if a) == 23, "ANIM notes miscounted"

    # The simulation disclosure must survive every cut we are allowed to make: shown
    # without it, a simulated result reads as a real one -- the one dishonest frame the
    # film could contain. Asserted against the script as parsed, so a renumbering cannot
    # quietly point the half-drop at the wrong line, which is what it did first time.
    sim = [i for i, (_, _, t, _) in enumerate(lines) if "simulate the result" in t]
    assert sim == [18], f"the simulation line moved to {sim}"
    assert 18 in HALF_DROP and "simulate" not in HALF_DROP[18]
    assert lines[18][2].index(HALF_DROP[18]) > 0, "nothing would be cut from line 18"
    for i in DROPPABLE:
        assert "simulate the result" not in lines[i][2] or i in HALF_DROP, \
            f"line {i} carries the disclosure and would be dropped whole"

    ws = words()
    assert len(ws) > 800, f"only {len(ws)} words transcribed"
    spans = choose(lines, ws)
    assert all(spans[i][1] <= spans[i + 1][0] + .5 for i in range(len(spans) - 1)), \
        "the chosen readings are not in script order"
    weak = [(i, round(s[2], 2)) for i, s in enumerate(spans) if s[2] < .7]
    _, total = plan(lines, spans)
    print(f"selftest ok — 30 lines, {len(ws)} words, every line matched "
          f"(weakest {min(s[2] for s in spans):.2f}), as read {mmss(total)}")
    if weak:
        print(f"  lines to listen to: {weak}")


def src_at(t, ranges):
    """cut seconds -> the instant of the recording they came from."""
    acc = 0.0
    for a, b, _ in ranges:
        if t < acc + (b - a):
            return a + (t - acc)
        acc += b - a
    return ranges[-1][1]


def _grey(path, box=None):
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("L")
    if box:
        im = im.crop(box)
    return np.asarray(im, dtype=float)


def _ssim(a, b):
    """Global SSIM of two same-size greyscale arrays."""
    import numpy as np
    mu_a, mu_b = a.mean(), b.mean()
    va, vb = a.var(), b.var()
    cov = ((a - mu_a) * (b - mu_b)).mean()
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return ((2 * mu_a * mu_b + c1) * (2 * cov + c2) /
            ((mu_a ** 2 + mu_b ** 2 + c1) * (va + vb + c2)))


def sync_check(out_path, at_lines=None, window=10, control=5):
    """Prove the picture sits on its own sound, span by span.

    A total duration cannot catch a per-cut offset, and neither can a frame count: both
    were in agreement while the cut was still wrong. This takes a frame from the middle
    of each span, scans the recording ten frames either side of where that frame should
    have come from, and insists the best match is the frame we asked for. The control
    repeats one span with a deliberate five-frame error, so a pass means something.
    """
    import tempfile
    lines = script_lines()
    ws = words()
    spans = choose(lines, ws)
    ranges = keep_ranges(lines, spans, [])
    wins = line_windows(ranges)
    if at_lines is None:
        # Only lines still on camera: over a cutaway the picture is an animation, and
        # comparing that with the recording measures nothing. The first run of this
        # check sampled four lines that had become cutaways and called the cut broken.
        # Long lines only, and only ones still on camera. A short line gives the sound
        # correlation less than a second of speech and a window that crosses a join,
        # and a line where nobody moves gives the picture scan nothing to lock onto;
        # both produced nonsense readings before this.
        covered = set(clips_by_line(lines))
        cand = [i for i in sorted(wins)
                if i not in covered and wins[i][1] - wins[i][0] >= 4.0]
        at_lines = cand[::max(1, len(cand) // 6)][:6]
    tmp = pathlib.Path(tempfile.mkdtemp())
    # the speakers' faces, in source pixels; the picture is this upscaled
    BOX = (180, 120, 1120, 700)

    def frame(src, t, out, size):
        run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.4f}",
             "-i", str(src), "-frames:v", "1", "-vf", f"scale={size}", str(out)])
        return _grey(out, BOX)

    def audio_lag(t, want, half=1.6):
        """Where the cut's sound sits in the recording, to the nearest few samples.

        This is the half the picture test cannot see. The picture can be a few frames
        from where the arithmetic says and still be in perfect sync with its own sound;
        what would look wrong to Alex is the picture and the sound disagreeing with
        EACH OTHER, so both are measured against the same source and compared.
        """
        import numpy as np, wave
        sr = 16000
        for src, at, out, dur_ in ((out_path, t, "a.wav", 1.4),
                                   (TAKE, want - half, "b.wav", 1.4 + 2 * half)):
            run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.4f}",
                 "-i", str(src), "-t", f"{dur_:.3f}", "-vn", "-ar", str(sr), "-ac", "1",
                 "-c:a", "pcm_s16le", str(tmp / out)])
        def rd(f):
            with wave.open(str(tmp / f), "rb") as w:
                return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
        a_, b_ = rd("a.wav"), rd("b.wav")
        if len(a_) < sr // 4 or len(b_) <= len(a_):
            return None
        a_ -= a_.mean()
        best, bl = -2, 0
        for off in range(0, len(b_) - len(a_), 16):
            seg = b_[off:off + len(a_)]
            den = np.linalg.norm(a_) * np.linalg.norm(seg - seg.mean())
            if den:
                c = float(np.dot(a_, seg - seg.mean()) / den)
                if c > best:
                    best, bl = c, off
        return (bl / sr - half) * FPS, best      # frames; + means the sound is late

    rows, worst = [], 0.0
    for li in at_lines:
        if li not in wins:
            continue
        a, b = wins[li]
        t = min((a + b) / 2, b - 1.6)                # keep the sound window inside
        want = src_at(t, ranges)
        got = frame(out_path, t, tmp / "o.png", "1280:720")
        best, scores = None, {}
        for k in range(-window, window + 1):
            ref = frame(TAKE, want + k / FPS, tmp / "r.png", "1280:720")
            scores[k] = _ssim(got, ref)
        best = max(scores, key=scores.get)
        lag, conf = audio_lag(t, want)
        if conf < .35:               # loudnorm and afftdn reshape the waveform, so the
            # peak is never 1.0; below this it is not a peak worth reading
            lag = None
        rows.append((li, t, want, best, scores[best], lag))
        if lag is not None and scores[best] < .99:
            worst = max(worst, abs(best - lag))
    print(f"\n  line   cut t    source t   picture   sound    lip sync   SSIM")
    for li, t, want, best, sb, lag in rows:
        if lag is None:          # say so, rather than print a zero we did not measure
            print(f"  {li:4d} {mmss(t):>8}  {want:8.2f}s   {best:+3d}f      —         —"
                  f"      {sb:.4f}   (sound not measurable here)")
            continue
        drift = best - lag
        # An SSIM this high means neighbouring frames are indistinguishable: nobody
        # moved, so the picture scan has nothing to lock onto and its answer is noise.
        note = "(picture too still to read)" if sb > .99 else \
            ("ok" if abs(drift) <= 1.5 else "OFF")
        print(f"  {li:4d} {mmss(t):>8}  {want:8.2f}s   {best:+3d}f    {lag:+5.1f}f   "
              f"{drift:+5.1f}f    {sb:.4f}   {note}")
    li, t, want, _, _, _ = rows[0]
    got = frame(out_path, t, tmp / "o.png", "1280:720")
    scores = {k: _ssim(got, frame(TAKE, want + control / FPS + k / FPS,
                                  tmp / "r.png", "1280:720"))
              for k in range(-window, window + 1)}
    cbest = max(scores, key=scores.get)
    base = rows[0][3]
    ok = cbest == base - control
    print(f"  control: that line's frame, sought {control} frames late -> "
          f"{cbest:+d} (expected {base - control:+d}) "
          f"{'— the check can fail, as it should' if ok else '— CHECK IS BLIND'}")
    return worst <= 1.5 and ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true", help="every line, for YouTube")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--retranscribe", action="store_true")
    p.add_argument("--sync", action="store_true", help="prove the cut is in sync")
    args = p.parse_args()
    if args.retranscribe:
        words(force=True)
    if args.selftest:
        return selftest()
    if args.sync:
        ok = sync_check(HERE / ("pitch_full.mp4" if args.full else "pitch.mp4"))
        return None if ok else sys.exit("the cut is not in sync")
    lines = script_lines()
    ws = words()
    spans = choose(lines, ws)
    # Nothing is dropped now: the cap is five minutes, and every line earns its place.
    dropped = []
    out = HERE / ("pitch_full.mp4" if args.full else "pitch.mp4")
    total = build(lines, spans, dropped, out, "full" if args.full else "submission")
    if not args.full and total > CEILING:
        raise SystemExit(f"{mmss(total)} is over three minutes")




# ================================================================= the render
# Everything below turns the 30 chosen spans into a film.

# Only dead air comes out. Tightening every pause to 0.22s cut 144 times, most of them
# mid-sentence on a face, and Alex read the result as bad lip sync -- which is what a
# jump cut on a talking mouth looks like. A pause has to be long enough to be a gap in
# the delivery, not part of it, before it is touched.
PAUSE_MIN, PAUSE_TO = 1.0, 0.55
SIL_DB, SIL_MIN = "-34dB", 0.30
CAP_FONT = "Helvetica Neue"   # Inter and SF Pro are not on this machine
CAP_SIZE, CAP_CHARS, CAP_LINES = 46, 42, 2
BLUE, WHITE = "&H00F6823B&", "&H00FFFFFF&"     # #3b82f6 and white, ASS is BGR
LOWER = {"ALEX": 'Alex Lopez · HelloWorld("print")', "TEAMMATE": "Victor Nguyen · LabLoop"}
# Alex is the one on the right of frame, holding the mic on the hook; Victor is on the
# left. The first cut put Alex's name under Victor's face.
SIDE = {"ALEX": "right", "TEAMMATE": "left"}


def src_fps():
    """The recording's own frame rate. It is 100000/3333, not 30: snapping 144 segment
    boundaries to a flat 30 left the picture 0.27s shorter than the sound."""
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=r_frame_rate", "-of", "csv=p=0", str(TAKE)],
                       capture_output=True, text=True).stdout.strip()
    n, d = r.split("/")
    return float(n) / float(d)


def silences():
    """[(start, end)] of every pause in the recording, cached."""
    import pickle
    pk = OUT / "sil.pkl"
    if pk.exists():
        return pickle.load(pk.open("rb"))
    p = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(OUT / "take.wav"),
                        "-af", f"silencedetect=noise={SIL_DB}:d={SIL_MIN}", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    out, cur = [], None
    for line in p.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            cur = float(m.group(1))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and cur is not None:
            out.append((cur, float(m.group(1))))
            cur = None
    pickle.dump(out, pk.open("wb"))
    return out


def keep_ranges(lines, spans, dropped=()):
    """[(src_a, src_b, line)] — the pieces of the recording the cut is made of.

    A pause longer than PAUSE inside a line is cut down to PAUSE rather than removed:
    half of it is kept at each end, so the room tone never stops dead. The gap between
    lines is each span's own LEAD and TAIL, which is real air rather than inserted
    silence.
    """
    sil, out = silences(), []
    for i, (_, _, _, _) in enumerate(lines):
        if i in dropped and i not in HALF_DROP:
            continue
        a, b, _ = spans[i]
        t = a
        for x, y in sil:
            x, y = max(x, a), min(y, b)
            if y - x > PAUSE_MIN and x > t:
                out.append((t, x + PAUSE_TO / 2, i))
                t = y - PAUSE_TO / 2
        out.append((t, b, i))
    # Snap to whole frames. The segments are cut from an H.264 file, so each one is
    # rounded to a frame anyway; doing it here means the audio is cut at the same
    # instants rather than 0 to 33ms away from them, 144 times over.
    f = src_fps()
    out = [(round(a * f) / f, round(b * f) / f, i) for a, b, i in out]
    return [r for r in out if r[1] - r[0] > 0.02]


def cut_audio(ranges, path):
    """The soundtrack, cut sample by sample in Python.

    Not the concat demuxer: every segment it cuts from the AAC track carries its own
    decoder priming, and across 144 segments that added 1.7 seconds of audio that the
    picture did not have. Cutting PCM by sample index cannot drift.
    """
    import wave
    src = OUT / "edit.wav"
    if not src.exists():
        run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(TAKE),
             "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(src)])
    with wave.open(str(src), "rb") as r:
        rate, n = r.getframerate(), r.getnframes()
        pcm = r.readframes(n)
        sw, ch = r.getsampwidth(), r.getnchannels()
    frame = sw * ch
    parts = []
    for a, b, _ in ranges:
        i, j = min(n, int(round(a * rate))), min(n, int(round(b * rate)))
        parts.append(pcm[i * frame:j * frame])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(sw)
        w.setframerate(rate)
        w.writeframes(b"".join(parts))
    return sum(len(p) for p in parts) / frame / rate


def out_time(ranges, real=None):
    """src seconds -> cut seconds, and the cut's length.

    `real` is each piece's measured length once cut. ffmpeg does not hand back exactly
    the window you asked for -- rounding at both ends leaves a frame here and there --
    and over 59 pieces that put the captions about four frames out. Measuring beats
    assuming.
    """
    marks, t = [], 0.0
    for k, (a, b, _) in enumerate(ranges):
        d = (b - a) if real is None else real[k]
        marks.append((a, b, t))
        t += d

    def f(s):
        for k, (a, b, o) in enumerate(marks):
            if s < a:
                return o
            if s <= b:
                d = (b - a) if real is None else real[k]
                return o + (s - a) * (d / max(1e-6, b - a))
        return t
    return f, t


# ----------------------------------------------------------------- captions

def align(said, toks):
    """Script words with timings: spelling from the script, clock from the recording.

    Captions must read HelloWorld("print"), LabLoop and Lean exactly, and base.en hears
    those as "hello world print", "lab loop" and "lean"/"clean". So the words come from
    the script and only their timing comes from the transcript: content words are
    anchored where their stem matches, and the rest are spread between the anchors.
    """
    sw = said.split()
    anchors, j = {}, 0
    for i, w in enumerate(sw):
        stem = kw(w)
        if not stem:
            continue
        for k in range(j, min(len(toks), j + 6)):
            if kw(toks[k][2]) & stem:
                anchors[i] = (toks[k][0], toks[k][1])
                j = k + 1
                break
    if not anchors:
        anchors = {0: (toks[0][0], toks[0][1]), len(sw) - 1: (toks[-1][0], toks[-1][1])}
    first, last = min(anchors), max(anchors)
    anchors.setdefault(0, (toks[0][0], anchors[first][0]))
    anchors.setdefault(len(sw) - 1, (anchors[last][1], toks[-1][1]))
    out, known = [], sorted(anchors)
    for i, w in enumerate(sw):
        if i in anchors:
            out.append([anchors[i][0], anchors[i][1], w])
            continue
        lo = max(k for k in known if k <= i)
        hi = min(k for k in known if k >= i)
        a, b = anchors[lo][1], anchors[hi][0]
        step = (b - a) / max(1, hi - lo)
        out.append([a + step * (i - lo), a + step * (i - lo + 1), w])
    for i in range(len(out) - 1):                      # never overlap
        out[i][1] = min(out[i][1], out[i + 1][0])
    # A word cannot be held across a pause. Interpolated words used to stretch to fill
    # whatever gap they sat in, which is how one caption came to stand for 18 seconds
    # and another flashed for 80 milliseconds.
    return [(a, min(max(b, a + .12), a + .9), w) for a, b, w in out]


def caption_groups(timed):
    """Words grouped into what sits on screen at once: <=2 lines, <=42 characters."""
    groups, cur, rows, row = [], [], [], ""
    for a, b, w in timed:
        if len(row) + len(w) + 1 > CAP_CHARS:
            rows.append(row)
            row = ""
            if len(rows) == CAP_LINES:
                groups.append((cur, rows))
                cur, rows = [], []
        row = f"{row} {w}".strip()
        cur.append((a, b, w))
    if row:
        rows.append(row)
    if cur:
        groups.append((cur, rows))
    # Each block stands for as long as its words last and then goes: never under 0.7s,
    # never over 5s, and never into the next block.
    out = []
    for k, (ws_, rows_) in enumerate(groups):
        a, b = ws_[0][0], ws_[-1][1]
        b = min(max(b + .12, a + .7), a + 5.0)
        if k + 1 < len(groups):
            b = min(b, groups[k + 1][0][0][0] - .04)
        if b > a + .25:
            out.append((ws_, rows_, a, b))
    return [(w, r) for w, r, _, _ in out], [(a, b) for _, _, a, b in out]


def _ass_time_unused(t):
    return f"{int(t // 3600)}:{int(t // 60) % 60:02d}:{t % 60:05.2f}"


STRIP_H, STRIP_Y = 360, 720          # the band the captions and lower third live in
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
BLUE_RGB, PILL = (59, 130, 246), (0, 0, 0, 165)


def _font(size, bold=True):
    from PIL import ImageFont
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def strip_png(rows, lit, third, path, side="left", badge=None):
    """One caption state, drawn as a transparent band to lay over the picture.

    This ffmpeg has neither libass nor drawtext -- only overlay -- so the captions are
    drawn here and composited as images. Only the band is drawn, not the whole frame.
    """
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, ft = _font(CAP_SIZE), _font(34)
    if third:
        tw = d.textlength(third, font=ft)
        x0 = 96 if side == "left" else W - 96 - tw - 52
        d.rounded_rectangle([x0, 6, x0 + tw + 52, 6 + 58], 10, fill=(15, 23, 42, 220))
        d.text((x0 + 26, 35), third, font=ft, fill=(255, 255, 255, 255), anchor="lm")
    if badge:
        bw = d.textlength(badge, font=ft)
        d.rounded_rectangle([W - 96 - bw - 52, 76, W - 96, 76 + 58], 10,
                            fill=(180, 35, 24, 235))
        d.text((W - 96 - bw - 26, 105), badge, font=ft, fill=(255, 255, 255, 255),
               anchor="lm")
    y = STRIP_H - 34 - len(rows) * (CAP_SIZE + 22)
    for row in rows:
        rw = d.textlength(row, font=f)
        x0 = (W - rw) / 2
        d.rounded_rectangle([x0 - 26, y - 10, x0 + rw + 26, y + CAP_SIZE + 14], 14,
                            fill=PILL)
        x = x0
        for tok in row.split(" "):
            wpx = d.textlength(tok + " ", font=f)
            d.text((x, y), tok, font=f,
                   fill=BLUE_RGB + (255,) if tok == lit else (255, 255, 255, 255))
            x += wpx
        y += CAP_SIZE + 22
    im.save(path)


BADGE = []        # windows where the SIMULATED badge must be on screen


def strip_track(groups, gtimes, thirds, where):
    """[(start, end, png)] for every caption state, blanks included."""
    where.mkdir(parents=True, exist_ok=True)
    for f in where.glob("*.png"):
        f.unlink()
    states, n = [], 0
    for (words_, rows), (ga, gb) in zip(groups, gtimes):
        for k, (a, b, w) in enumerate(words_):
            a = max(a, ga)
            b = gb if k == len(words_) - 1 else min(b, gb)
            if b > a:
                states.append((a, b, rows, w))
    out, t, blank = [], 0.0, where / "blank.png"
    strip_png([], None, None, blank)
    for a, b, rows, w in states:
        if a > t + .04:
            out.append((t, a, blank))
        third = next((who for ta, tb, who in thirds if ta <= a < tb), None)
        badge = "SIMULATED" if any(ba <= a < bb for ba, bb in BADGE) else None
        png = where / f"s{n:05d}.png"
        n += 1
        strip_png(rows, w, LOWER[third] if third else None, png,
                  SIDE.get(third, "left"), badge)
        out.append((max(a, t), b, png))
        t = b
    return out


def srt(groups, times):
    out = []
    for n, ((words_, rows), (a, b)) in enumerate(zip(groups, times), 1):
        def t(x):
            return f"{int(x // 3600):02d}:{int(x // 60) % 60:02d}:{x % 60:06.3f}".replace(".", ",")
        out.append(f"{n}\n{t(a)} --> {t(b)}\n" + "\n".join(rows) + "\n")
    return "\n".join(out)


# ----------------------------------------------------------------- assembly

def build(lines, spans, dropped, out_path, label):
    """One pass: keep the chosen pieces, upscale, clean the sound, burn the captions."""
    ranges = keep_ranges(lines, spans, dropped)
    ws = words()

    # Every piece is cut with its own picture AND its own sound, in one ffmpeg call
    # from one source window, re-encoded. Nothing is stream-copied: a copy snaps the
    # picture to the nearest keyframe while the sound is cut where asked, which puts
    # the two a few frames apart at every join. The sound is never rebuilt separately
    # afterwards, so there is nothing left to drift.
    segs = OUT / f"seg_{out_path.stem}"
    segs.mkdir(exist_ok=True)
    stamp = segs / "ranges.txt"
    want_stamp = "".join(f"{a:.3f}-{b:.3f}\n" for a, b, _ in ranges)
    reuse = (stamp.exists() and stamp.read_text() == want_stamp
             and len(list(segs.glob("[0-9]*.mp4"))) == len(ranges))
    if not reuse:
        for f in segs.glob("*.mp4"):
            f.unlink()
    print(f"{label}: {len(ranges)} pieces — {'reusing' if reuse else 'cutting'}")
    files, real = [], []
    for k, (a0, b0, _) in enumerate(ranges):
        f = segs / f"{k:04d}.mp4"
        if reuse:
            files.append(f)
            real.append(dur(f))
            continue
        # Fast seek to a few seconds early, then an accurate seek the rest of the way.
        # -ss before -i alone starts the picture at the next whole frame while the
        # sound starts exactly where asked, so the picture ran about two frames ahead
        # of its own sound in every segment. After -i, both are cut at the same instant.
        pre = max(0.0, a0 - 4.0)
        run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-ss", f"{pre:.3f}", "-i", str(TAKE),
             "-ss", f"{a0 - pre:.3f}", "-t", f"{b0 - a0:.3f}",
             "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.7:5:5:0.0,"
                    f"fps={FPS},format=yuv420p",
             "-af", "aresample=async=1:first_pts=0",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
             "-video_track_timescale", "30000", str(f)])
        files.append(f)
        real.append(dur(f))
    stamp.write_text(want_stamp)
    to_out, total = out_time(ranges, real)
    print(f"  asked for {mmss(sum(b - a for a, b, _ in ranges))}, "
          f"cut gives {mmss(total)}")

    # The SIMULATED badge is on screen for the whole line that discloses it, not just
    # the word: the robot cutaway carries its own stamp, but only from 4.4s in, and a
    # shorter window than that would show the result without ever saying it is made up.
    wins = line_windows(ranges)
    BADGE[:] = [wins[i] for i, (_, _, t, _) in enumerate(lines)
                if "simulate the result" in t and i in wins]

    groups, gtimes, thirds, seen = [], [], [], set()
    for i, (_, speaker, said, _) in enumerate(lines):
        if i in dropped and i not in HALF_DROP:
            continue
        a, b, _ = spans[i]
        toks = [w for w in ws if a <= w[0] <= b]
        if not toks:
            continue
        text = said
        if i in dropped and i in HALF_DROP:                 # the half kept
            text = said[said.index(HALF_DROP[i]):]
        timed = [(to_out(x), to_out(y), w) for x, y, w in align(text, toks)]
        g, tms = caption_groups(timed)
        groups += g
        gtimes += tms
        if speaker not in seen:
            seen.add(speaker)
            thirds.append((timed[0][0] + .25, timed[0][0] + 4.6, speaker))

    # Blocks from different lines meet at a join, where neither line knows about the
    # other: without this pass one caption could still start before the last had gone.
    for k in range(len(gtimes) - 1):
        (ga, gb), (na, _) = gtimes[k], gtimes[k + 1]
        if gb > na - .05:
            gtimes[k] = (ga, na - .05)       # a short block beats an overlapping one
    for k in range(len(gtimes) - 1):         # and a block too brief to read borrows
        ga, gb = gtimes[k]                   # a moment from the one after it
        na, nb = gtimes[k + 1]
        if gb - ga < .4 and nb - na > .6:
            take = min(.4 - (gb - ga), nb - na - .6)
            gtimes[k] = (ga, gb + take)
            gtimes[k + 1] = (na + take, nb)
    (HERE / f"{out_path.stem}.srt").write_text(srt(groups, gtimes))
    track = strip_track(groups, gtimes, thirds, OUT / f"caps_{out_path.stem}")
    caps = OUT / f"{out_path.stem}.caps"
    caps.write_text("".join(f"file '{png}'\nduration {b - a:.3f}\n"
                            for a, b, png in track)
                    + f"file '{track[-1][2]}'\n")

    av = OUT / f"{out_path.stem}_av.mp4"
    lst = OUT / f"{out_path.stem}.concat"
    lst.write_text("".join(f"file '{f}'\n" for f in files))
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", str(av)])
    print(f"  camera cut: {mmss(dur(av))}")

    pic, used = splice(av, ranges, lines, dropped, OUT / f"{out_path.stem}_pic.mp4")
    if used:
        print(f"  {len(used)} cutaways on lines {used}")

    # The SOUND is held back, not the picture. The measurement says the picture shows
    # an earlier instant than the sound does -- the mouth trails the voice -- so the
    # sound has to wait for it. Offsetting the picture instead doubled the error, which
    # is how the sign was settled. It is done at the muxer: an atrim ahead of loudnorm
    # left the track two seconds long.
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(pic), "-itsoffset", f"{SOUND_LEAD}", "-i", str(av),
         "-f", "concat", "-safe", "0", "-i", str(caps),
         "-filter_complex",
         f"[2:v]fps={FPS},format=rgba[cap];"
         f"[0:v][cap]overlay=0:{STRIP_Y}:eof_action=pass,format=yuv420p[v]",
         "-map", "[v]", "-map", "1:a",
         "-af", "highpass=f=80,afftdn=nf=-24,loudnorm=I=-14:TP=-1.5:LRA=11",
         "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", str(out_path)])
    v = float(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=duration", "-of", "csv=p=0",
                              str(out_path)], capture_output=True, text=True).stdout)
    a = float(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a:0",
                              "-show_entries", "stream=duration", "-of", "csv=p=0",
                              str(out_path)], capture_output=True, text=True).stdout)
    if abs(v - a) > 0.25:
        raise SystemExit(f"picture {v:.2f}s and sound {a:.2f}s have come apart")
    print(f"{out_path.name}  {mmss(dur(out_path))}  "
          f"({out_path.stat().st_size / 1e6:.1f} MB)  picture/sound agree to {abs(v - a):.2f}s")
    return total




# ----------------------------------------------------------------- cutaways

FACE_LINES = {0, 8, 14, 20, 24}      # the hook and each turn's first line stay on camera


def clips_by_line(lines):
    """{line index: (clip path, its length)} from the site session's index.json."""
    idx = ANIM / "index.json"
    if not idx.exists():
        return {}
    by_text = {said: i for i, (_, _, said, _) in enumerate(lines)}
    out = {}
    for c in json.load(idx.open()):
        if c["file"].endswith("endtitle.mp4"):
            continue
        i = by_text.get(c["line"].strip())
        if i is None:
            print(f"  cutaway {c['file']} matches no script line; skipped")
            continue
        out[i] = (ANIM / c["file"], float(c["duration"]))
    for i, f in MINE.items():                       # the ones built here win a tie
        if (SHOTS / f).exists():
            out[i] = (SHOTS / f, dur(SHOTS / f))
    return out


def line_windows(ranges):
    """{line index: (start, end)} in cut time."""
    out, t = {}, 0.0
    for a, b, i in ranges:
        s = out.get(i, (t, t))
        out[i] = (s[0], t + (b - a))
        t += b - a
    return out


def splice(base, ranges, lines, dropped, out_path):
    """Put the cutaways over the camera, holding each one's last frame to the line's end.

    The clips replace the picture only: the sound is the continuous camera track, which
    is what keeps a cut away from a face from feeling like a different film.
    """
    have = clips_by_line(lines)
    use = {i: v for i, v in have.items()
           if i not in FACE_LINES and not (i in dropped and i not in HALF_DROP)}
    if not use:
        return base, []
    wins = line_windows(ranges)
    prepared, pieces, t = OUT / "cutaways", [], 0.0
    prepared.mkdir(exist_ok=True)
    for i in sorted(use):
        a, b = wins[i]
        if a < t:                                   # a line already covered; skip it
            continue
        src, _ = use[i]
        held = prepared / f"{i:02d}.mp4"
        run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
             "-vf", f"tpad=stop_mode=clone:stop_duration={max(0.1, b - a):.3f},"
                    f"trim=0:{b - a:.3f},setpts=PTS-STARTPTS,fps={FPS}",
             "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-pix_fmt", "yuv420p", "-video_track_timescale", "30000", str(held)])
        if a > t + .04:
            pieces.append((base, t, a))
        pieces.append((held, 0.0, b - a))
        t = b
    vdur = dur(base)
    if t < vdur - .04:
        pieces.append((base, t, vdur))
    lst = OUT / "splice.concat"
    lst.write_text("".join(f"file '{f}'\ninpoint {s:.3f}\noutpoint {e:.3f}\n"
                           for f, s, e in pieces))
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-map", "0:v", "-c:v", "copy", str(out_path)])
    return out_path, sorted(use)


if __name__ == "__main__":
    main()
