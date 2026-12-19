"""Reader: PubMed abstracts -> experiments and claimed interactions, each with the exact sentence and PMID.

  python reader.py fetch          search PubMed, save abstracts.json
  python reader.py read [model]   a model reads the abstracts -> findings.json. A finding is
                                  dropped unless its sentence is in the title or abstract word for word.
  python reader.py verify [model] a second model re-reads each finding against its sentence;
                                  rejected ones move to rejected.json
  python reader.py spec           findings.json -> flower_read.json for kernel.py (all genes;
                                  CORE genes are regulated, the rest are inputs; steady-state mode)
  python reader.py spec4          findings.json -> abc_read.json (the four CORE genes, path mode)
                                  and a check of abc_seed.json (typed from memory) against the abstracts

Assumptions the spec steps add (not from any abstract):
  ORGAN  the ABC code: which gene activities an organ type implies. B activity = AP3 and PI.
         Not applied to plants with SEP perturbed (without SEP the code does not hold).
  spec   an input gene has one value per whorl, the same in every genotype unless clamped.
  spec4  a mutant starts from the wild-type early pattern of that whorl (minus clamped genes).
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).parent
CORE = ["AP1", "AP3", "PI", "AG"]
GENES = {"AP1": "APETALA1", "AP3": "APETALA3", "PI": "PISTILLATA", "AG": "AGAMOUS",
         "AP2": "APETALA2", "LFY": "LEAFY", "UFO": "UNUSUAL FLORAL ORGANS", "SUP": "SUPERMAN",
         "LUG": "LEUNIG", "WUS": "WUSCHEL", "SEP": "SEPALLATA"}
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
QUERY = ("(" + " OR ".join(f'"{n}"' for n in GENES.values()) + ") AND Arabidopsis "
         "AND (mutant OR mutants OR ectopic OR expression)")
ORGAN = {  # organ -> (gene values it implies, groups that are not all on)
    "sepal": ({"AP1": 1, "AG": 0}, [["AP3", "PI"]]),
    "petal": ({"AP1": 1, "AP3": 1, "PI": 1, "AG": 0}, []),
    "stamen": ({"AP3": 1, "PI": 1, "AG": 1}, []),
    "carpel": ({"AG": 1}, [["AP3", "PI"]]),
}
SYSTEM = "You extract experimental findings from abstracts. You output JSON only."
PROMPT = """Genes of interest in Arabidopsis flowers (use these symbols): AP1 (APETALA1), AP2 (APETALA2),
AP3 (APETALA3), PI (PISTILLATA), AG (AGAMOUS), LFY (LEAFY), UFO (UNUSUAL FLORAL ORGANS), SUP (SUPERMAN, FLO10),
LUG (LEUNIG), WUS (WUSCHEL), SEP (SEPALLATA1/2/3, AGL2/4/9).

From the abstracts below, list every finding of these three kinds:
 (a) expression: whether one of these genes is expressed (RNA or protein) in particular floral whorls
     of a wild-type or perturbed plant;
 (b) organ: which organ type develops in particular floral whorls of a wild-type or perturbed plant;
 (c) claim: the sentence says that one of these genes activates or represses the expression of another
     of these genes, or of itself.

Rules
- "sentence": ONE sentence copied character for character from the abstract. Never paraphrase or trim.
- (a) and (b) need "ko", "oe", "whorls", "stage":
  "ko": listed genes carrying a loss-of-function mutation. "oe": listed genes expressed constitutively
  or ectopically (e.g. 35S). Wild type: both empty. Two genes in "ko" ONLY for one plant carrying both
  mutations; if a sentence lists several mutants that each show the phenotype, give one finding per mutant.
  SKIP any finding in a plant with a mutation or transgene in a gene that is not listed.
  "whorls": numbers from 1-4 by wild-type position (1 sepals, 2 petals, 3 stamens, 4 carpels).
  "X are replaced by Y" means organ Y in the whorl where X normally forms. "all whorls" = [1,2,3,4].
  SKIP the finding if the sentence does not say where.
  "stage": "early" if the sentence is about initial expression in young primordia, "late" if about
  later, maintained or mature expression, else "unspecified".
- (a) adds "gene" and "value": 1 = expressed, 0 = not expressed, absent or not maintained. Give 0 for
  other whorls only if the sentence says so (only, specifically, restricted to, confined to).
- (b) adds "organ": sepal, petal, stamen or carpel. SKIP mosaic or intermediate organs.
- (c) has "regulator", "target" and "sign": "+" activates / is required for its expression,
  "-" represses / negatively regulates its expression. Only regulation of expression, not of function.
- Only what the sentence itself states. No background knowledge. If unsure, skip.

Output ONLY a JSON array, one object per finding, e.g.
[{"pmid": "123", "sentence": "...", "ko": ["AP2"], "oe": [], "whorls": [1, 2], "stage": "late", "gene": "AG", "value": 1},
 {"pmid": "123", "sentence": "...", "ko": [], "oe": ["AG"], "whorls": [1], "stage": "unspecified", "organ": "carpel"},
 {"pmid": "123", "sentence": "...", "regulator": "AP2", "target": "AG", "sign": "-"}]

"""


def post(path, **params):
    return urllib.request.urlopen(EUTILS + path, urllib.parse.urlencode(params).encode(), timeout=90).read()


def fetch(search=600, keep=300):
    ids = json.loads(post("esearch.fcgi", db="pubmed", retmode="json", retmax=search, sort="relevance",
                          term=QUERY, mindate=1989, maxdate=2004, datetype="pdat"))["esearchresult"]["idlist"]
    arts = []
    for a in ET.fromstring(post("efetch.fcgi", db="pubmed", retmode="xml", id=",".join(ids))).iter("PubmedArticle"):
        text = " ".join("".join(t.itertext()) for t in a.iter("AbstractText"))
        named = sum(bool(re.search(rf"\b({g}|{full})", text, re.I)) for g, full in GENES.items())
        if named and re.search("arabidopsis", ET.tostring(a, encoding="unicode"), re.I):
            arts.append((named, {"pmid": a.findtext(".//PMID"), "year": a.findtext(".//PubDate/Year"),
                                 "journal": a.findtext(".//ISOAbbreviation"),
                                 "title": "".join(a.find(".//ArticleTitle").itertext()), "abstract": text}))
    # ponytail: "names the most listed genes" is the whole relevance filter
    arts = [a for _, a in sorted(arts, key=lambda p: -p[0])[:keep]]
    json.dump({a["pmid"]: a for a in arts}, open(HERE / "abstracts.json", "w"), indent=1)
    print(f"{len(ids)} hits, kept {len(arts)} abstracts")


def norm(t):
    return " ".join(t.split())


def ask(model, batch):
    body = "\n\n".join(f"### PMID {a['pmid']}\n{a['title']}\n{a['abstract']}" for a in batch)
    cmd = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources",
           "project", "--no-session-persistence", "--disable-slash-commands",
           "--system-prompt", SYSTEM, PROMPT + body]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=tempfile.gettempdir()).stdout
    try:
        return json.loads(out[out.index("["):out.rindex("]") + 1])
    except ValueError:
        print("unparseable reply for", [a["pmid"] for a in batch], file=sys.stderr)
        return []


def why_bad(f, abstracts):
    a = abstracts.get(str(f.get("pmid")))
    s = norm(str(f.get("sentence", "")))
    if not a or len(s) < 40 or s not in norm(a["title"] + " " + a["abstract"]):
        return "sentence not in the title or abstract word for word"
    if "regulator" in f:
        ok = f["regulator"] in GENES and f.get("target") in GENES and f.get("sign") in ("+", "-")
    else:
        ok = (set(f.get("ko", []) + f.get("oe", [])) <= set(GENES) and f.get("whorls")
              and set(f["whorls"]) <= {1, 2, 3, 4} and f.get("stage") in ("early", "late", "unspecified")
              and ((f.get("gene") in GENES and f.get("value") in (0, 1)) or f.get("organ") in ORGAN))
    return None if ok else "bad fields"


def read(model="haiku", size=6):
    abstracts = json.load(open(HERE / "abstracts.json"))
    arts = list(abstracts.values())
    batches = [arts[i:i + size] for i in range(0, len(arts), size)]
    with ThreadPoolExecutor(8) as pool:
        raw = [f for fs in pool.map(lambda b: ask(model, b), batches) for f in fs if isinstance(f, dict)]
    bad = defaultdict(int)
    good = []
    for f in raw:
        reason = why_bad(f, abstracts)
        if reason:
            bad[reason] += 1
        else:
            good.append({**f, "pmid": str(f["pmid"])})
    json.dump(good, open(HERE / "findings.json", "w"), indent=1)
    print(f"{model}: {len(raw)} findings from {len(arts)} abstracts, kept {len(good)}; dropped {dict(bad)}")


CHECK = """Each item below is a finding that was extracted from ONE sentence of an abstract about Arabidopsis
flower genes. Decide whether the sentence, read on its own, states exactly that finding.

Reject (keep = false) when any of these holds:
- the plant is not a plain loss-of-function mutant or a constitutive (35S-type) expression line of exactly
  the genes given: weak or partial alleles, antisense or cosuppression lines with partial phenotypes,
  promoter swaps, reporter constructs, rescue lines, other species, or plants with further mutations;
- the sentence does not itself say in which whorls;
- the value or organ is not what the sentence says (expressed vs not, which organ);
- the sentence is about what a gene does in general, not an observation in that plant;
- for a claim: the sentence does not say that the regulator controls the EXPRESSION of the target with that sign.

Output ONLY a JSON array with one object per item: [{"i": 0, "keep": true}, {"i": 1, "keep": false, "why": "..."}]

"""


def show(f):
    if "regulator" in f:
        return f"claim: {f['regulator']} {'activates' if f['sign'] == '+' else 'represses'} expression of {f['target']}"
    plant = ", ".join([g + " loss of function" for g in f.get("ko", [])] +
                      [g + " constitutively expressed" for g in f.get("oe", [])]) or "wild type"
    what = f"organ is {f['organ']}" if f.get("gene") not in GENES else \
        f"{f['gene']} is {'expressed' if f['value'] else 'not expressed'} ({f['stage']} stage)"
    return f"plant: {plant}; whorls {f['whorls']}; {what}"


def verify(model="sonnet", size=40):
    found = json.load(open(HERE / "findings.json"))

    def judge(start):
        body = "\n".join(f"[{i}] {show(f)}\n    sentence: {f['sentence']}"
                         for i, f in enumerate(found[start:start + size], start))
        cmd = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources",
               "project", "--no-session-persistence", "--disable-slash-commands",
               "--system-prompt", "You check extracted findings against their source sentence. JSON only.",
               CHECK + body]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=tempfile.gettempdir()).stdout
        return json.loads(out[out.index("["):out.rindex("]") + 1])

    with ThreadPoolExecutor(6) as pool:
        verdicts = {v["i"]: v for vs in pool.map(judge, range(0, len(found), size)) for v in vs}
    keep = [f for i, f in enumerate(found) if verdicts.get(i, {}).get("keep") is True]  # no verdict = rejected
    out = [{**f, "why": verdicts.get(i, {}).get("why", "no verdict")} for i, f in enumerate(found)
           if verdicts.get(i, {}).get("keep") is not True]
    json.dump(keep, open(HERE / "findings.json", "w"), indent=1)
    json.dump(out, open(HERE / "rejected.json", "w"), indent=1)
    print(f"{model}: kept {len(keep)} of {len(found)} findings")


def tables(genes):
    """Findings about `genes` only, grouped by (ko, oe, whorl): late/unspecified expression,
    early expression, organ type. Each maps a statement to the quotes behind it."""
    expr, early, organ = (defaultdict(lambda: defaultdict(list)) for _ in range(3))
    for f in json.load(open(HERE / "findings.json")):
        if "regulator" in f or not set(f.get("ko", []) + f.get("oe", [])) <= set(genes):
            continue
        q = {"pmid": f["pmid"], "sentence": f["sentence"]}
        for w in f["whorls"]:
            key = (tuple(sorted(f.get("ko", []))), tuple(sorted(f.get("oe", []))), w)
            if f.get("gene") not in GENES:
                organ[key][f["organ"]].append({**q, "says": f["organ"]})
            elif f["gene"] in genes and f["gene"] not in key[0] + key[1]:
                table = early if f["stage"] == "early" else expr
                table[key][f["gene"], f["value"]].append({**q, "says": f"{f['gene']}={f['value']}"})
    return expr, early, organ


def one(table, key, gene):  # the value every quote agrees on, else None
    vals = [v for (g, v) in table[key] if g == gene]
    return vals[0] if len(vals) == 1 else None


def experiments(expr, organ, genes, extra):
    """One experiment per (genotype, whorl): agreed expression values plus the organ code."""
    out, clashes = [], []
    for key in sorted(set(expr) | set(organ)):
        ko, oe, w = key
        final, not_all, src = {}, [], []
        for g in genes:
            both = [q for v in (0, 1) for q in expr[key].get((g, v), [])]
            if one(expr, key, g) is not None:
                final[g] = one(expr, key, g)
                src += both
            elif both:
                clashes.append((key, g, both))
        if "SEP" in ko + oe:
            pass
        elif len(organ[key]) == 1:
            (o, quotes), = organ[key].items()
            vals, groups = ORGAN[o]
            if all(final.get(g, v) == v for g, v in vals.items()):
                final.update({g: v for g, v in vals.items() if g not in ko + oe})
                not_all, src = groups, src + quotes
            else:
                clashes.append((key, o, quotes + src))
        elif organ[key]:
            clashes.append((key, "organ", [q for qs in organ[key].values() for q in qs]))
        if final or not_all:
            name = " ".join([g.lower() for g in ko] + ["35S::" + g for g in oe] or ["WT"]) + f" w{w}"
            out.append({"name": name, "ko": list(ko), "oe": list(oe), "final": final,
                        "final_not_all": not_all, "src": src, **extra(w)})
    for key, what, quotes in clashes:
        print(f"CLASH {key} {what}:", *[f"\n    PMID {q['pmid']} says {q['says']}: {q['sentence']}" for q in quotes])
    return out


def spec():
    inputs = [g for g in GENES if g not in CORE]
    expr, early, organ = tables(list(GENES))
    for key in list(early):  # an input gene is taken as constant, so its early pattern counts too
        for (g, v), qs in list(early[key].items()):
            if g in inputs:
                expr[key][g, v] += qs
    wt = lambda w: ((), (), w)
    contexts = {f"w{w}": {g: one(expr, wt(w), g) for g in inputs if one(expr, wt(w), g) is not None}
                for w in (1, 2, 3, 4)}
    claims = defaultdict(list)
    for f in json.load(open(HERE / "findings.json")):
        if "regulator" in f:
            claims[f["regulator"], f["target"], f["sign"]].append({"pmid": f["pmid"], "sentence": f["sentence"]})
    for key in expr:  # values of input genes are context, not readouts
        for gv in [gv for gv in expr[key] if gv[0] in inputs]:
            del expr[key][gv]
    exps = experiments(expr, organ, CORE, lambda w: {"where": f"w{w}"})
    json.dump({"note": "Built by reader.py from PubMed abstracts. Every sentence is verbatim. "
                       "Candidate interactions are the regulation claims found in the same abstracts.",
               "genes": list(GENES), "inputs": inputs, "contexts": contexts,
               "interactions": [[a, b, sg, "optional", qs] for (a, b, sg), qs in claims.items() if b in CORE],
               "claims_into_inputs": [[a, b, sg, qs] for (a, b, sg), qs in claims.items() if b not in CORE],
               "experiments": exps}, open(HERE / "flower_read.json", "w"), indent=1)
    print(f"flower_read.json: {len(exps)} experiments, {sum(b in CORE for _, b, _ in claims)} candidate "
          f"interactions, {sum(b not in CORE for _, b, _ in claims)} claims into input genes set aside")
    print("input patterns found:", contexts)


def spec4():
    seed = json.load(open(HERE / "abc_seed.json"))
    expr, early, organ = tables(CORE)
    wt = lambda w: ((), (), w)
    contexts = {f"w{w}": {g: one(early, wt(w), g) for g in CORE if one(early, wt(w), g) is not None}
                for w in (1, 2, 3, 4)}
    exps = experiments(expr, organ, CORE, lambda w: {"start": f"w{w}"} if contexts[f"w{w}"] else {})
    json.dump({"note": "Built by reader.py from PubMed abstracts. Every src sentence is verbatim.",
               "genes": seed["genes"], "contexts": contexts, "interactions": seed["interactions"],
               "experiments": exps}, open(HERE / "abc_read.json", "w"), indent=1)
    print(f"abc_read.json: {len(exps)} experiments, start patterns {contexts}")

    print("\nMemory seed against the abstracts (value: E = expression sentence, O = organ sentence "
          "+ ABC code, X = contradicted, - = nothing found)")
    total = [0, 0]
    for x in seed["experiments"]:
        key = (tuple(sorted(x.get("ko", []))), tuple(sorted(x.get("oe", []))), int(x["start"][1]))
        o = next(iter(organ[key])) if len(organ[key]) == 1 else None
        marks = []
        for g, v in x["final"].items():
            e = one(expr, key, g)
            implied = ORGAN[o][0].get(g) if o else None
            marks.append(f"{g}={v}:" + ("E" if e == v else "O" if e is None and implied == v else
                                         "X" if 1 - v in (e, implied) else "-"))
        got = sum(m[-1] in "EO" for m in marks)
        total = [total[0] + got, total[1] + len(marks)]
        pmids = sorted({q["pmid"] for qs in list(expr[key].values()) + list(organ[key].values()) for q in qs})
        print(f"  {got}/{len(marks)}  {x['name']:24} {' '.join(marks):36} PMID {', '.join(pmids) or 'none'}")
    print(f"  {total[0]}/{total[1]} values supported")
    for w, ctx in seed["contexts"].items():
        print(f"  start {w}: " + " ".join(f"{g}={v}:" + {v: "E", 1 - v: "X", None: "-"}[contexts[w].get(g)]
                                        for g, v in ctx.items()))


if __name__ == "__main__":
    {"fetch": fetch, "read": read, "verify": verify, "spec": spec, "spec4": spec4}[sys.argv[1]](*sys.argv[2:])
