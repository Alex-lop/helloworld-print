-- Run Lean's formally verified LRAT checker (Std.Tactic.BVDecide.LRAT.check, soundness theorem
-- Std.Tactic.BVDecide.LRAT.check_sound : check p cnf → cnf.Unsat) natively on a DIMACS file.
-- Trusted here: this DIMACS parser, the Lean compiler/runtime. The LRAT parser is NOT trusted
-- (check_sound holds for any action array). usage: lean --run LeanCheck.lean file.cnf proof.lrat
import Std.Tactic.BVDecide.LRAT.Checker
import Std.Tactic.BVDecide.LRAT.Parser
open Std.Sat Std.Tactic.BVDecide

def parseDimacs (bytes : ByteArray) : Except String (Nat × Nat × CNF Nat) := Id.run do
  let mut clauses : Array (CNF.Clause Nat) := #[]
  let mut cur : Array (Nat × Bool) := #[]
  let mut nvars := 0
  let mut ncls := 0
  let mut sawP := false
  let mut i := 0
  let n := bytes.size
  while i < n do
    let c := bytes[i]!
    if c == 32 || c == 10 || c == 9 || c == 13 then
      i := i + 1
    else if c == 'c'.toUInt8 && !sawP then
      while i < n && bytes[i]! != 10 do i := i + 1
    else if c == 'p'.toUInt8 && !sawP then
      -- "p cnf V C"
      let mut j := i + 1
      let mut nums : Array Nat := #[]
      let mut acc := 0
      let mut inNum := false
      while j < n && bytes[j]! != 10 do
        let d := bytes[j]!
        if d >= 48 && d <= 57 then acc := acc * 10 + (d - 48).toNat; inNum := true
        else if inNum then nums := nums.push acc; acc := 0; inNum := false
        j := j + 1
      if inNum then nums := nums.push acc
      if nums.size != 2 then return .error "bad header"
      nvars := nums[0]!; ncls := nums[1]!; sawP := true; i := j
    else if (c == '-'.toUInt8 || (c >= 48 && c <= 57)) && sawP then
      let neg := c == '-'.toUInt8
      let mut j := if neg then i + 1 else i
      let mut acc := 0
      let mut nd := 0
      while j < n && bytes[j]! >= 48 && bytes[j]! <= 57 do
        acc := acc * 10 + (bytes[j]! - 48).toNat; j := j + 1; nd := nd + 1
      if nd == 0 then return .error s!"bad token at {i}"
      if j < n && !(bytes[j]! == 32 || bytes[j]! == 10 || bytes[j]! == 9 || bytes[j]! == 13) then
        return .error s!"bad token end at {j}"
      if acc == 0 then
        if neg then return .error "-0"
        clauses := clauses.push (CNF.Clause.ofLiterals cur.toList); cur := #[]
      else
        if acc > nvars then return .error s!"literal out of range {acc}"
        cur := cur.push (acc - 1, !neg)
      i := j
    else
      return .error s!"unexpected byte {c} at {i}"
  if cur.size != 0 then return .error "unterminated clause"
  if clauses.size != ncls then return .error s!"clause count {clauses.size} != header {ncls}"
  return .ok (nvars, ncls, ⟨clauses⟩)

def main (args : List String) : IO UInt32 := do
  let [cnfPath, lratPath] := args | do IO.println "usage: cnf lrat"; return 2
  let t0 ← IO.monoMsNow
  let bytes ← IO.FS.readBinFile cnfPath
  let (nv, nc, cnf) ← match parseDimacs bytes with
    | .ok r => pure r
    | .error e => do IO.println s!"CNF parse error: {e}"; return 1
  let t1 ← IO.monoMsNow
  IO.println s!"cnf: {nv} vars, {nc} clauses (parsed in {t1 - t0} ms)"
  let proof ← LRAT.loadLRATProof lratPath
  let t2 ← IO.monoMsNow
  IO.println s!"lrat: {proof.size} actions (parsed in {t2 - t1} ms)"
  let ok := LRAT.check proof cnf
  let t3 ← IO.monoMsNow
  IO.println s!"Std.Tactic.BVDecide.LRAT.check = {ok} (checked in {t3 - t2} ms)"
  return if ok then 0 else 1
