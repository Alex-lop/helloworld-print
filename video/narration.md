# Narration — HelloWorld("print") × LabLoop (2:34)

For Alex to record. Timecodes are where each line's caption appears on screen in
`film.mp4`; the film is silent, so a line can run a little long or short without breaking
anything. Lines marked **—** are the same words as the burnt-in caption.

## 1 · The zero — 0:00

| At | Line |
|---|---|
| 0:01 | Three hundred papers on how a flower is built. |
| 0:07 | Put their claims together and they fit zero possible gene networks. |
| 0:10 | This is how we caught that, proved it, and planned the next experiment. |

## 2 · The loop — 0:13

| At | Line |
|---|---|
| 0:13 | Two tools, one loop. |
| 0:18 | HelloWorld print reads the papers and proves what they already settle. LabLoop plans the next experiment and keeps the record. |
| 0:23 | Every step leaves something you can check. |

## 3 · Read — 0:26

| At | Line |
|---|---|
| 0:26 | An agent reads each abstract and keeps a fact only if its sentence is there word for word, and a second model agrees. |
| 0:32 | Three hundred abstracts. |
| 0:35 | One hundred twenty-eight facts kept, thirty-seven thrown out, each with its reason. |

## 4 · Prove — 0:41

| At | Line |
|---|---|
| 0:41 | Every dot is one possible wiring of eleven genes. Keep only the arrows the papers claim, and nothing fits: four results clash. |
| 0:47 | A certificate for that, and Lean replays it. |
| 0:53 | The solver finds the six single arrows that would each repair it. |
| 0:59 | One of them, AG switching on AP3, is in the published 2004 model, though no abstract we read says so. |
| 1:02 | Allow the six, and eighty-eight thousand four hundred and four networks are left, out of nineteen million. |
| 1:09 | Seven arrows are in every one of them. |
| 1:11 | Each comes with a proof that Lean's checker replays. |
| 1:14 | Hand it the wrong proof and it says false. |

## 5 · Plan, the handoff — 1:17

| At | Line |
|---|---|
| 1:17 | Which experiment next? The papers say LFY switches on AP1 — but to the solver that is a claim, not yet a result. |
| 1:23 | So it asks for the experiment: knock out LFY, read AP1 in whorl one. |
| 1:28 | Half the surviving networks say on, half say off. |
| 1:33 | LabLoop turns that line into a bench plan: the sample, a blank, a reference, and a record waiting for the result. |

## 6 · Run and learn — 1:42

| At | Line |
|---|---|
| 1:42 | The result comes back through one sealed door. |
| 1:46 | It becomes a new fact, with its well and its time. |
| 1:51 | Forty-four thousand two hundred and two networks go dark. |
| 1:55 | A claim went in. A proof came out. Then around again. |

## 7 · Same loop, other question — 1:58

| At | Line |
|---|---|
| 1:58 | Change the question from which explanation is true to which conditions are best, and the same loop runs LabLoop's other mode. |
| 2:03 | Three thousand nine hundred fifty-five possible reactions. |
| 2:08 | A median of forty-eight experiments to get within five percent of the best, in nineteen of twenty runs. |
| 2:13 | It also shows where it fails: with noisy plates, the best measured well overstates. |

## 8 · The receipts — 2:20

| At | Line |
|---|---|
| 2:20 | Nothing here has been run in a wet lab yet, and the proved interactions are textbook. |
| 2:25 | What is new is the loop: read, prove, plan, run, learn — |
| 2:29 | with a receipt at every step. |

## If a judge asks

- **The result in scene 6 is simulated.** A hidden surviving network answered; the tag says so
  in the frame. What is not simulated: the pick, the plate, the record, the recount, and the
  Lean certificate for the arrow that recount proved (`loop/lap1.json`, `loop/cert/LFY_AP1.*`).
- **Why not replay the published result?** The paper says "the onset of AP1 expression is
  delayed" (PMID 10368173). An on/off steady-state model cannot hold "delayed", so coding it as
  "off" would be our interpretation, not the paper's result.
- **AG → AP3 is a rediscovery**, not a discovery: it is in the 2004 published model.
- **One lap, not many.** Several laps against LabLoop's random picker were not run, so the film
  says nothing about them.
