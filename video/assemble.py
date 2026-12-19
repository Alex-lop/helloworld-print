"""Cut Alex's recorded read, and write the timing every visual in the pitch is built against.

  python3 assemble.py --voice ~/Desktop/pitch-takes/voice.wav

Reads pitch/script.md for the 41 spoken lines, finds where each one actually falls in his
recording, and writes:

  pitch_voice.wav   the read with its pauses tightened to GAP seconds
  pitch_times.js    {lines:[{i, t, d, text}]} — each line's start and length in that cut
  pitch.ass         burned-in captions, from the script's own words at his measured times

Nothing downstream guesses at timing: film.html's opening reads pitch_times.js, the cards are
held for the line each one belongs to, and the captions come from the same file. Change the
read and everything moves together.

Why the transcript step: a line's position cannot be trusted to its order alone, because a
retake or a false start shifts every line after it. Each segment is transcribed and matched
to the script by its words, so an extra segment is identified rather than silently absorbed.
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parent / "pitch" / "script.md"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
WHISPER = "/opt/homebrew/bin/whisper-cli"
MODEL = pathlib.Path.home() / ".cache/whisper.cpp/ggml-base.en.bin"

GAP = 0.2            # seconds of silence kept between lines in the cut
NOISE = "-32dB"      # silencedetect threshold; raise toward -24 for a noisier room
MINSIL = 0.22        # a gap shorter than this is speech rhythm, not a line break
CAP = 180.0          # the organisers' hard cap, in seconds

# Words that whisper will mangle (gene names read aloud) or that carry no signal for matching.
STOP = set("a an the of to in on at it its is are was were and or but that this these those "
           "you your we our they their he she his her i me my for from with as by be been "
           "so then than there here what which who whom when where how why not no yes".split())
MANGLED = set("lfy ag ap1 ap2 ap3 pi sup lug leafy agamous apetala pistillata superman "
              "leunig whorl whorls lean lrat pmid labloop helloworld".split())


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def die(msg):
    sys.exit(f"assemble.py: {msg}")


# --------------------------------------------------------------------- the script's 41 lines
def script_lines():
    """Every spoken line of pitch/script.md, in order: (nominal_seconds, said)."""
    if not SCRIPT.exists():
        die(f"{SCRIPT} is missing — the pitch session writes it")
    out = []
    for row in SCRIPT.read_text().splitlines():
        m = re.match(r"\|\s*(\d+):(\d\d)\s*\|\s*(.+?)\s*\|", row)
        if not m:
            continue
        said = m.group(3).strip()
        if not said or said.startswith("**"):      # the "| **B** | |" speaker marker
            continue
        out.append((int(m.group(1)) * 60 + int(m.group(2)), said))
    return out


def keywords(s):
    """The words worth matching on: no stopwords, and none whisper will have mangled."""
    w = {t for t in re.findall(r"[a-z0-9']+", s.lower()) if t not in STOP and t not in MANGLED}
    return {t for t in w if len(t) > 2}


# ------------------------------------------------------------------------- the voice, cut
def silences(wav):
    """Speech segments, from ffmpeg's silencedetect: [(start, end), ...]."""
    r = run(FFMPEG, "-hide_banner", "-i", wav, "-af",
            f"silencedetect=noise={NOISE}:d={MINSIL}", "-f", "null", "-")
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    dur = float(re.search(r"Duration: (\d+):(\d\d):([\d.]+)", r.stderr).group(1)) * 3600 \
        + float(re.search(r"Duration: (\d+):(\d\d):([\d.]+)", r.stderr).group(2)) * 60 \
        + float(re.search(r"Duration: (\d+):(\d\d):([\d.]+)", r.stderr).group(3))
    # speech runs from each silence_end to the next silence_start
    edges = sorted([(0.0, "end")] + [(s, "start") for s in starts] + [(e, "end") for e in ends]
                   + [(dur, "start")])
    segs, open_at = [], None
    for t, kind in edges:
        if kind == "end" and open_at is None:
            open_at = t
        elif kind == "start" and open_at is not None:
            if t - open_at > .12:                  # ignore a click or a breath
                segs.append((open_at, t))
            open_at = None
    return segs, dur


def transcribe(wav, segs, tmp):
    """One short wav per segment, transcribed on its own: word times drift on a long file."""
    if not MODEL.exists():
        die(f"whisper model missing at {MODEL}")
    texts = []
    for i, (a, b) in enumerate(segs):
        piece = tmp / f"seg{i:03d}.wav"
        run(FFMPEG, "-y", "-hide_banner", "-ss", a, "-to", b, "-i", wav,
            "-ar", 16000, "-ac", 1, piece)
        r = run(WHISPER, "-m", MODEL, "-f", piece, "-nt", "--no-prints")
        texts.append(" ".join(r.stdout.split()))
    return texts


THRESH = .34          # keyword overlap at which a segment is taken to be that line


def match(texts, lines):
    """Group the segments by the script line each one reads.

    A line does not reliably come out as one segment: anyone reading "Zero. Nothing warns
    you." pauses at the full stop, and silencedetect splits there. So segments accumulate
    into a line until one clearly starts the next, and a line's start is its FIRST fragment.
    A segment that repeats a line already well covered is a retake, and restarts the group.
    """
    want = [keywords(s) for _, s in lines]
    groups, unmatched = {}, []
    cur, acc, cursor = None, set(), 0
    for i, text in enumerate(texts):
        got = keywords(text)
        best, score = None, 0.0
        for j in range(max(0, cursor - 1), min(len(lines), cursor + 6)):
            if want[j]:
                s = len(got & want[j]) / len(want[j])
                if s > score:
                    best, score = j, s
        if best is not None and score >= THRESH and best != cur:
            groups[best] = [i]                      # a later read of a line replaces the earlier
            cur, acc, cursor = best, got, best + 1
            continue
        if cur is None:
            unmatched.append((i, text))
            continue
        cov = len(acc & want[cur]) / len(want[cur]) if want[cur] else 1.0
        own = len(got & want[cur]) / len(want[cur]) if want[cur] else 0.0
        if got and cov >= .6 and own >= .5:
            groups[cur] = [i]                       # the whole line again: a retake
            acc = got
            continue
        # A continuation supplies words the line in progress is still missing. One that
        # supplies none is the start of the next line read too quietly to clear THRESH —
        # "Zero." is one word of a three-word line, and scored 0.33 against a 0.34 bar.
        if got and not (got - acc) & want[cur]:
            # The next line is where a fragment that adds nothing to the line in progress
            # almost always belongs, so one shared word is enough to move there. Skipping
            # a line needs a real match: picking the best raw overlap within the next few
            # lines instead sent "Half say off" (heard as "Half payoff") from line 19 to
            # line 22 on the strength of the single word "half", and because the cursor
            # only moves forward, lines 20 and 21 could never match anything again.
            nxt = None
            if cur + 1 < len(lines) and got & want[cur + 1]:
                nxt = cur + 1
            else:
                for j in range(cur + 2, min(len(lines), cur + 4)):
                    if want[j] and len(got & want[j]) / len(want[j]) >= THRESH:
                        nxt = j
                        break
            if nxt is not None:
                groups[nxt] = [i]
                cur, acc, cursor = nxt, got, nxt + 1
                continue
        groups[cur].append(i)                       # the rest of a sentence he paused inside
        acc |= got
    return groups, unmatched


INNER = .12           # pause kept inside a line the reader broke in two


def cut(wav, segs, groups, lines, out):
    """Concatenate the kept fragments: INNER inside a line, GAP between lines, each edge
    faded by 12ms so a trim cannot click."""
    order = sorted(groups)                          # line indices, in script order
    chunks, times, t = [], [], 0.0
    for n, j in enumerate(order):
        start = t
        for k, si in enumerate(groups[j]):
            a, b = segs[si]
            d = b - a
            chunks.append((a, b))
            t += d + (INNER if k < len(groups[j]) - 1 else 0)
        times.append({"i": j, "t": round(start, 3), "d": round(t - start, 3),
                      "text": lines[j][1], "parts": len(groups[j])})
        if n < len(order) - 1:
            t += GAP
    # one filter chain: trim each fragment, then concat with the right silence between them
    parts, seq, gaps, g = [], "", [], 0
    for n, j in enumerate(order):
        for k, si in enumerate(groups[j]):
            a, b = segs[si]
            idx = len(parts)
            parts.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=N/SR/TB,"
                         f"afade=t=in:st=0:d=0.012,"
                         f"afade=t=out:st={max(0, b - a - .012):.3f}:d=0.012[s{idx}]")
            seq += f"[s{idx}]"
            last_line = n == len(order) - 1 and k == len(groups[j]) - 1
            if not last_line:
                d = INNER if k < len(groups[j]) - 1 else GAP
                gaps.append(f"anullsrc=r=48000:cl=mono:d={d}[g{g}]")
                seq += f"[g{g}]"
                g += 1
    n_in = len(parts) + len(gaps)
    graph = ";".join(parts + gaps) + f";{seq}concat=n={n_in}:v=0:a=1[out]" if n_in > 1 \
        else ";".join(parts) + ";[s0]anull[out]"
    r = run(FFMPEG, "-y", "-hide_banner", "-i", wav, "-filter_complex", graph,
            "-map", "[out]", "-ar", 48000, "-ac", 1, out)
    if not pathlib.Path(out).exists():
        die("ffmpeg wrote no cut audio:\n" + r.stderr[-1500:])
    return times, t


SLOT = re.compile(r"\[[A-Z][A-Z: ]+\]")


def caption_text(s):
    """The script's words as they should appear: markdown stripped, newlines flattened."""
    return s.replace("`", "").replace("**", "").replace("\n", " ").strip()


def ass(times, path):
    """Captions, from the script's own words at the measured times. Matches the cards' band."""
    def ts(s):
        h, rem = divmod(max(0.0, s), 3600)
        m, sec = divmod(rem, 60)
        return f"{int(h)}:{int(m):02d}:{sec:05.2f}"
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: cap,Space Grotesk,29,&H00ECEBE6,&H00000000,&H64000000,0,0,3,0,0,1,60,100,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, Effect, Text
"""
    rows = [f"Dialogue: 0,{ts(l['t'])},{ts(l['t'] + l['d'] + GAP * .8)},cap,,0,0,0,,"
            + caption_text(l["text"]) for l in times]
    pathlib.Path(path).write_text(head + "\n".join(rows) + "\n")


def selftest():
    """The matcher, on transcripts that reproduce what a real read does to it.

    Checked against a `say` take on 19 Dec: 13 silencedetect segments from 9 lines, one of
    them read twice. No audio here — this is the grouping logic alone, so it runs instantly.
    """
    lines = script_lines()
    say = lambda i: lines[i][1].replace("`", "")

    # 1. clean read, one segment a line
    g, u = match([say(i) for i in range(5)], lines)
    assert sorted(g) == [0, 1, 2, 3, 4] and not u, (g, u)
    assert all(len(v) == 1 for v in g.values()), g

    # 2. a line read with a pause inside it keeps both halves, and starts at the first.
    #    The case is taken from whatever line the script currently breaks mid-sentence,
    #    so rewording the script cannot quietly stop this from being tested.
    split = next((i for i in range(1, len(lines))
                  if ". " in say(i)[:-1] and len(keywords(say(i).split(". ")[1])) >= 1), None)
    assert split, "no line in the script has a sentence break inside it to test with"
    head, tail = say(split).split(". ", 1)
    g, u = match([say(split - 1), head, tail], lines)
    assert g[split] == [1, 2], f"line {split} read with a pause was not grouped: {g}"
    assert not u, u

    # 3. a fragment that shares one ordinary word with a line further ahead must not
    #    jump the cursor there: the lines it skipped could never match again, because the
    #    cursor only moves forward. Taken from a real read, where "Half say off" came
    #    back as "Half payoff" and the single word "half" sent it three lines on.
    here = next((i for i, (_, t) in enumerate(lines)
                 if t.startswith("Half the networks say on")), None)
    if here is not None and here + 3 < len(lines):
        # fed from the top, because the matcher only looks a few lines either side of
        # where it has got to, which is exactly why a wrong jump is unrecoverable
        feed = [say(i) for i in range(here)] + ["Half the network, say on.", "Half payoff."]
        feed += [say(j) for j in range(here + 1, here + 4)]
        g, u = match(feed, lines)
        assert g[here] == [here, here + 1], f"the split line lost its second half: {g}"
        for j in (here + 1, here + 2, here + 3):
            assert j in g, f"line {j} was skipped over and can never be matched: {g}"
        assert not u, u

    # 4. a retake replaces the earlier read rather than doubling the line
    g, u = match([say(0), say(1), say(1), say(2)], lines)
    assert g[1] == [2], f"retake did not replace the first read: {g}"
    assert not u, u

    # 4. a stray noise before any line is reported, not silently attached
    g, u = match(["erm", say(0)], lines)
    assert u and u[0][0] == 0, (g, u)

    # 5. every line of the script is distinguishable from its neighbours by keyword alone
    kw = [keywords(s) for _, s in lines]
    thin = [i for i, k in enumerate(kw) if len(k) < 2]
    assert not thin, f"lines with too few matchable words: {thin}"
    print(f"selftest ok — {len(lines)} script lines, 6 cases")


def main():
    global GAP
    p = argparse.ArgumentParser()
    p.add_argument("--voice", help="Alex's recorded read")
    p.add_argument("--selftest", action="store_true", help="check the matcher, no audio needed")
    p.add_argument("--gap", type=float, default=None, help=f"seconds between lines (default {GAP})")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if not a.voice:
        die("give --voice <take.wav>, or --selftest")
    if a.gap is not None:
        GAP = a.gap
    wav = pathlib.Path(a.voice).expanduser()
    if not wav.exists():
        die(f"{wav} not found")
    lines = script_lines()
    print(f"script: {len(lines)} spoken lines")

    segs, dur = silences(wav)
    print(f"take:   {dur:.1f}s, {len(segs)} speech segments at noise={NOISE} d={MINSIL}")
    if not segs:
        die("no speech segments found — try a higher --noise threshold")

    with tempfile.TemporaryDirectory() as td:
        texts = transcribe(wav, segs, pathlib.Path(td))
    groups, unmatched = match(texts, lines)
    split = {j: len(v) for j, v in groups.items() if len(v) > 1}
    print(f"matched {len(groups)} of {len(lines)} lines"
          + (f" ({len(split)} read with a pause inside)" if split else ""))

    missing = [i for i in range(len(lines)) if i not in groups]
    if missing:
        print("\nNOT FOUND in the take — these lines have no segment:")
        for i in missing:
            print(f"  line {i:2d} ({lines[i][0] // 60}:{lines[i][0] % 60:02d})  {lines[i][1][:70]}")
    if unmatched:
        print("\nSegments that matched no line (a retake, a false start, or a stray noise):")
        for i, t in unmatched:
            print(f"  segment {i:2d} @{segs[i][0]:6.1f}s  {t[:70] or '(silent)'}")

    times, total = cut(wav, segs, groups, lines, HERE / "pitch_voice.wav")
    (HERE / "pitch_times.js").write_text(
        "// Written by assemble.py from Alex's recorded read. Do not edit by hand.\n"
        "window.PITCH_TIMES = " + json.dumps({"lines": times}, indent=1) + ";\n")
    ass(times, HERE / "pitch.ass")

    slots = [l for l in times if SLOT.search(l["text"])]
    if slots:
        print("\nUNFILLED SLOTS — these would be burned into the caption as written:")
        for l in slots:
            print(f"  line {l['i']:2d}  {caption_text(l['text'])}")
        print("  Fill them in pitch/script.md and re-run, or cut the line.")

    print(f"\npitch_voice.wav  {total:.1f}s with {GAP}s between lines")
    print(f"pitch_times.js   {len(times)} lines")
    print(f"pitch.ass        captions at the measured times")
    if total > CAP:
        over = total - CAP
        print(f"\nOVER THE 3:00 CAP by {over:.1f}s. Tighten with --gap "
              f"{max(0.05, GAP - over / max(1, len(times) - 1)):.2f}, or cut the 0:04 cost line "
              f"and then the 2:35 limits line, as the script says.")
    elif total > 175:
        print(f"\n{CAP - total:.1f}s under the cap — close. Target is 165 to 175.")


if __name__ == "__main__":
    main()
