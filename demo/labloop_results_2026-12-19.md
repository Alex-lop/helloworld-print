<!-- LabLoop results, copied 19 Dec 2026 from victornguyen7/LabLoop README.md at commit 52f3f78.
     This is the source demo/gen.py asserts against. Do not edit the section below; replace the
     whole file with a fresh copy (and a new date) when his numbers move. -->

## Results

Every policy runs through the identical loop against the identical sealed oracle;
only how the batch is chosen differs. 20 seeds, 80 experiments, batch 8.

**Dreher-Doyle Buchwald-Hartwig**, 3,955 conditions:

| policy | best yield | reached within 5% of optimum | median experiments to target |
| --- | --- | --- | --- |
| **labloop** | **99.3 +/- 1.4** | **20/20** | 28 |
| greedy | 97.9 +/- 3.4 | 16/20 | **26** |
| random | 92.9 +/- 5.4 | 9/20 | >80 |

A full factorial screen of this space is 3,955 reactions, so 28 experiments is a
99.3% reduction.

**Read those two columns together.** Greedy's median is two experiments faster, and
it fails outright on 4 seeds in 20 while labloop clears the bar on all 20. A median
is only over the seeds that arrived plus the censored ones; a policy that is quick
when it works and simply does not work a fifth of the time is not the faster policy.
Reliability is the column that matters at a bench, where you get one campaign, not
twenty.

On the Pfizer Suzuki-Miyaura screen (5,760 conditions) the median is 25 experiments,
20/20 seeds -- but there **greedy ties labloop** (99.10 vs 99.07, both 20/20) and only
random trails. That problem is easy enough that exploration buys nothing.

### Assay quality, not raw signal

Yield is the wrong objective for an assay: the loudest condition is not the most
usable one. `--objective zprime` optimises the Z-prime factor,
`1 - 3(sd_pos + sd_neg) / |mean_pos - mean_neg|`, computed from four replicate
positive and negative control wells per condition -- which is what makes the controls
on the bench plan load-bearing rather than decorative.

| policy | best Z-prime | reached within 5% of optimum | median experiments to target |
| --- | --- | --- | --- |
| labloop | 0.873 +/- 0.029 | 18/20 | **17** |
| **greedy** | **0.876 +/- 0.025** | **19/20** | 20 |
| random | 0.850 +/- 0.056 | 16/20 | 22 |

**Greedy wins this one**, narrowly and on both columns that matter. Stated rather
than buried: on a surface where high signal and low variability are independent, the
posterior mean already carries most of the information, and the exploration bonus
mostly buys variance. The loop gets to a usable assay sooner (median 17 against 20)
and arrives slightly less often (18/20 against 19/20).

**Stated plainly: this readout is simulated.** Every published HTE table here measures
each condition exactly once, so there is no real-data Z-prime to replay. The condition
space is real, the control replicates are not. The yield benchmark above is the one
that rests on published measurements.

Two independent hidden surfaces drive it -- a signal window and a variability surface
-- so the best assay is deliberately not the loudest condition: on the full pool the
Z-prime optimum is 0.91 at a mid-signal condition, while the highest-signal condition
scores 0.72. An optimiser chasing raw signal walks straight past it.

Curves here are scored against the true control distributions, not the measured
Z-prime. A Z-prime estimated from four replicates overstates itself the same way a
noisy yield does -- measured, the mean best reads 0.956 against a true optimum of
0.912, which is impossible. Only the truth-scored curve is quoted.

### Repeatability

`--repeat 8` re-measures the best condition and reports the spread, which is the
measurement uncertainty a round-to-round gain has to beat:

```
Repeatability of the best condition (index 813, seed 0):
8 repeats, 0.883 +/- 0.023 zprime, range 0.075
```

On a noiseless dataset replay the spread is exactly zero, because the published table
holds one measurement per condition and there is nothing to re-measure. That is
reported rather than hidden -- it is why the noise study below injects a readout model.

Reporting note: experiments-to-target is a median over *all* seeds, with seeds that
never arrived counted as censored rather than dropped. Taking it over the arrivals
alone ranks random fastest, because its few lucky runs get credited and its failures
disappear.

### The failure mode

Measured, not asserted. The loop re-run against a noisy readout, scoring the
condition it would hand the scientist against ground truth:

| noise sd | reported | actual | overstated | campaigns claiming >100% |
| --- | --- | --- | --- | --- |
| 0 | 99.3 | 99.3 | 0.0 | 0/20 |
| 2 | 99.8 | 97.8 | 2.0 | **9/20** |
| 5 | 103.3 | 96.1 | 7.2 | 18/20 |
| 10 | 111.3 | 94.6 | 16.7 | 19/20 |
| 20 | 127.2 | 84.2 | 43.0 | 20/20 |

Keeping the best *measured* well selects for lucky error as well as genuine quality,
so at a plate noise of sd 2, 9 of 20 campaigns report a physically impossible yield
while the condition they found is genuinely good. The loop overstates itself more
than random does, because it deliberately samples where values are high (+43.0 points
at sd 20 against random's +33.5), and its real advantage decays from **+6.4 at sd 0 to
-2.3 at sd 20** -- it crosses over between sd 10 and sd 20 and ends up worse than
random sampling. That is the failure mode, and it is the honest one to lead with.

A second known limitation: in the one-hot categorical feature space the GP posterior
standard deviation is near-saturated at 8-40 points (`median(sd) ~ max(sd)`), so
expected improvement ranks conditions almost identically to the predicted mean until
the model has ~50 points. That is why labloop and greedy stay close. Per-dimension
length scales (ARD) were tested and did not fix it.

A third, found while adding the above: ranking in a one-hot space is tie-dominated --
among the top 200 predicted means only ~77 values are distinct, because conditions the
kernel cannot tell apart get the same posterior. Ties are now broken by a seeded coin
toss in one shared `rank()`, so the benchmark reproduces run to run. Breaking them by
index instead looks tidier and is a silent cheat: the condition table is sorted by aryl
halide then ligand, and preferring the lower index moved the headline from a median of
48 experiments to 37 -- a gain bought from row order, not from the model. The 28 above
is from the unbiased tie-break.

Two fixed, both found by feeding the model a small hand-entered run rather than a
dataset. The GP was free to explain any run as pure noise, and on 8 points it did:
`normalize_y` scales the variance to 1 and the `WhiteKernel` could reach 1.0, so the
marginal likelihood preferred a flat posterior by a hair (-11.35 against -11.38) and
the surrogate stopped fitting even its own training points -- it predicted 43.1 for a
measured 2.1 and for a measured 66.5, every candidate scored identically, and the
acquisition function ranked on nothing. Noise is now capped at half the variance, and
the Matern length scale is bounded below by the observed spacing rather than a fixed
1e-2 (it had been settling 70x below the closest pair of conditions, which asserts that
no condition informs any other; that happened in 7 of 45 rounds on real data). Together
these moved the headline from 19/20 seeds at a median of 34 to **20/20 at 28**.

