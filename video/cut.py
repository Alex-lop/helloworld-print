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

CEILING = 180.0                            # the judges stop at three minutes
TARGET = 177.0                             # what we aim the submission at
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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true", help="every line, for YouTube")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--retranscribe", action="store_true")
    args = p.parse_args()
    if args.retranscribe:
        words(force=True)
    if args.selftest:
        return selftest()
    lines = script_lines()
    ws = words()
    spans = choose(lines, ws)
    dropped = []
    if not args.full:
        dropped, spans, _ = fit(lines, spans)
    out = HERE / ("pitch_full.mp4" if args.full else "pitch.mp4")
    total = build(lines, spans, dropped, out, "full" if args.full else "submission")
    if not args.full and total > CEILING:
        raise SystemExit(f"{mmss(total)} is over three minutes")




# ================================================================= the render
# Everything below turns the 30 chosen spans into a film.

PAUSE = 0.22          # what a pause inside a line is tightened to
SIL_DB, SIL_MIN = "-34dB", 0.30
CAP_FONT = "Helvetica Neue"   # Inter and SF Pro are not on this machine
CAP_SIZE, CAP_CHARS, CAP_LINES = 46, 42, 2
BLUE, WHITE = "&H00F6823B&", "&H00FFFFFF&"     # #3b82f6 and white, ASS is BGR
LOWER = {"ALEX": 'Alex Lopez · HelloWorld("print")', "TEAMMATE": "Victor Nguyen · LabLoop"}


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
            if y - x > PAUSE:
                out.append((t, x + PAUSE / 2, i))
                t = y - PAUSE / 2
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


def out_time(ranges):
    """src seconds -> cut seconds, and the cut's length."""
    marks, t = [], 0.0
    for a, b, _ in ranges:
        marks.append((a, b, t))
        t += b - a

    def f(s):
        for a, b, o in marks:
            if s < a:
                return o
            if s <= b:
                return o + (s - a)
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
    return [(a, max(b, a + .08), w) for a, b, w in out]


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
    return groups


def _ass_time_unused(t):
    return f"{int(t // 3600)}:{int(t // 60) % 60:02d}:{t % 60:05.2f}"


STRIP_H, STRIP_Y = 360, 720          # the band the captions and lower third live in
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
BLUE_RGB, PILL = (59, 130, 246), (0, 0, 0, 165)


def _font(size, bold=True):
    from PIL import ImageFont
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def strip_png(rows, lit, third, path):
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
        d.rounded_rectangle([96, 6, 96 + tw + 52, 6 + 58], 10, fill=(15, 23, 42, 220))
        d.text((122, 35), third, font=ft, fill=(255, 255, 255, 255), anchor="lm")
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


def strip_track(groups, thirds, where):
    """[(start, end, png)] for every caption state, blanks included."""
    where.mkdir(parents=True, exist_ok=True)
    for f in where.glob("*.png"):
        f.unlink()
    states, n = [], 0
    for words_, rows in groups:
        for a, b, w in words_:
            states.append((a, b, rows, w))
    out, t, blank = [], 0.0, where / "blank.png"
    strip_png([], None, None, blank)
    for a, b, rows, w in states:
        if a > t + .04:
            out.append((t, a, blank))
        third = next((who for ta, tb, who in thirds if ta <= a < tb), None)
        png = where / f"s{n:05d}.png"
        n += 1
        strip_png(rows, w, LOWER[third] if third else None, png)
        out.append((max(a, t), b, png))
        t = b
    return out


def srt(groups):
    out = []
    for n, (words_, rows) in enumerate(groups, 1):
        a, b = words_[0][0], words_[-1][1]
        def t(x):
            return f"{int(x // 3600):02d}:{int(x // 60) % 60:02d}:{x % 60:06.3f}".replace(".", ",")
        out.append(f"{n}\n{t(a)} --> {t(b)}\n" + "\n".join(rows) + "\n")
    return "\n".join(out)


# ----------------------------------------------------------------- assembly

def build(lines, spans, dropped, out_path, label):
    """One pass: keep the chosen pieces, upscale, clean the sound, burn the captions."""
    ranges = keep_ranges(lines, spans, dropped)
    to_out, total = out_time(ranges)
    ws = words()

    groups, thirds, seen = [], [], set()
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
        groups += caption_groups(timed)
        if speaker not in seen:
            seen.add(speaker)
            thirds.append((timed[0][0] + .25, timed[0][0] + 4.6, speaker))

    (HERE / f"{out_path.stem}.srt").write_text(srt(groups))
    track = strip_track(groups, thirds, OUT / f"caps_{out_path.stem}")

    # The pieces go in through the concat demuxer rather than a select expression:
    # with ~145 of them the filtergraph parser refuses the expression outright, and
    # inpoint/outpoint is what concat is for. It also keeps picture and sound together,
    # which two parallel select chains do not guarantee.
    lst = OUT / f"{out_path.stem}.concat"
    lst.write_text("".join(f"file '{TAKE}'\ninpoint {a:.3f}\noutpoint {b:.3f}\n"
                           for a, b, _ in ranges))
    caps = OUT / f"{out_path.stem}.caps"
    caps.write_text("".join(f"file '{png}'\nduration {b - a:.3f}\n"
                            for a, b, png in track)
                    + f"file '{track[-1][2]}'\n")
    print(f"{label}: {len(ranges)} pieces, {len(track)} caption states, "
          f"{mmss(total)}")

    # Three stages. The camera is upscaled once into a 1080p intermediate; the cutaways
    # are spliced into that by stream copy, which is why they have to match its format;
    # then the captions and the sound go on. Done in one pass the cutaways would have to
    # be twelve more overlay inputs, each needing frames at times it does not have.
    base = OUT / f"{out_path.stem}_base.mp4"
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", str(lst),
         "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.7:5:5:0.0,format=yuv420p",
         "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
         str(base)])
    print(f"  camera upscaled: {mmss(dur(base))}")

    pic, used = splice(base, ranges, lines, dropped, OUT / f"{out_path.stem}_cut.mp4")
    if used:
        print(f"  {len(used)} cutaways on lines {used}")

    wav = OUT / f"{out_path.stem}.wav"
    asec = cut_audio(ranges, wav)
    # The picture comes out a frame or two short of the sound over 144 joins. Rather
    # than let that drift to a fifth of a second by the last line, the sound is pulled
    # to the picture's own length: a tenth of a percent, which is not audible.
    rate = asec / dur(pic)
    af = "highpass=f=80,afftdn=nf=-24"
    if abs(rate - 1) > 1e-4:
        af += f",atempo={rate:.6f}"
        print(f"  sound stretched {(rate - 1) * 100:+.3f}% to match the picture")
    af += ",loudnorm=I=-14:TP=-1.5:LRA=11"
    run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(pic), "-i", str(wav),
         "-f", "concat", "-safe", "0", "-i", str(caps),
         "-filter_complex",
         f"[2:v]fps={FPS},format=rgba[cap];"
         f"[0:v][cap]overlay=0:{STRIP_Y}:eof_action=pass,format=yuv420p[v]",
         "-map", "[v]", "-map", "1:a", "-af", af,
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
             "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", str(held)])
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
         "-i", str(lst), "-c:v", "copy", str(out_path)])
    return out_path, sorted(use)


if __name__ == "__main__":
    main()
