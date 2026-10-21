# Lattice — resume here (2026-10-04 end of session)

## Repo state: CLEAN and GREEN

`C:\Users\Sanju\lattice` — working tree clean except untracked `README.md`.
Last commit: **`8b451fe`** "Stop reporting unknown algorithms as broken, and stop
claiming the proxy negotiated TLS".

```
213 passed in 44.27s
```

Verified just before closing. Nothing is half-committed.

## Unfinished work is preserved, not lost

`C:\Users\Sanju\Projects\lattice-handoff\shor-oracle-wip.patch` (26 KB) holds the
in-progress Shor work described below. To pick it up:

```powershell
cd C:\Users\Sanju\lattice
git apply --check "C:\Users\Sanju\Projects\lattice-handoff\shor-oracle-wip.patch"
git apply "C:\Users\Sanju\Projects\lattice-handoff\shor-oracle-wip.patch"
```

Do not commit it as-is — it fails 9 tests. Read the findings first.

---

## THE IMPORTANT DISCOVERY

**The Shor implementation never ran. Every "Shor factored N" claim in this project
until tonight was false.** It passed 213 tests the whole time.

`shor_factor()` began with:

```python
for base in range(2, number):
    if number % base == 0:
        return {..., "method": "trivial divisibility", "circuit_executed": False}
```

For 15 it returned `3 × 5` on the **first iteration**, by trial division. All six
demo numbers (15, 21, 33, 35, 39, 55) behaved this way. The circuit never
executed. Nobody checked, because the existing test only asserted
`math.prod(factors) == n` — which trial division satisfies perfectly.

### Two more defects behind it

1. **The oracle never entangled the registers.** In `_period_finding_circuit`, the
   value-register X gates were applied *unconditionally*, and the control pattern
   was toggled one bit at a time instead of around the whole block. Every shot
   measured `00000000`. Verified: 1 distinct outcome, count 256/256.

2. **The measurement was bit-swapped.** `int(bits[::-1], 2)` reversed a Qiskit
   counts key that is *already* MSB-first. With the oracle fixed, true peaks at
   0/4/8/12 were being read as 0/1/2/3, so `gcd(2**n, measured)` produced
   candidates ≥ the modulus and every one was discarded.

Grover was **not** affected — `_success_probability` already used
`format(target, "0Nb")` without reversal. Its 6.7% calibration error is genuine.

---

## What the WIP patch does, and why it is not committable yet

Fixed and verified in the patch:

- Circuit-first: trial division demoted to an explicit fallback, with `method`
  and `circuit_executed` always stating which actually happened.
- `mcx`-controlled oracle instead of unconditional X.
- `int(bits, 2)` decoding.
- Result: **`shor_factor` genuinely factors 15/15 odd composites via the circuit**
  (15, 21, 33, 35, 39, 55, 65, 85, 91, 93, 51, 69, 87, 95, 111 — all correct).

Still broken — these are the 9 failures:

### (a) `mcx` oracle is inexact for some moduli

| base | N | exponent bits | result |
|---|---|---|---|
| 2 | 15 | 3, 4, 5 | correct |
| 3 | 35 | 3, 4 | **wrong** |
| 7 | 105 | 4 | **wrong** |

Not a control-count problem — N=15 passes at 5 controls, N=35 fails at 3.
Symptom: the value register's **bit 0 is never set**, so every result comes back
even (34, 46, 33, 52 …) when `pow(3, x, 35)` is odd (1, 3, 9, 27 …).

Leading hypothesis, untested: it is not the modulus per se but values needing the
value register's **most significant bit** (N=35 → width 6, values like 33 =
`100001`). N=15 tops out at 8 = `1000` in 4 bits and passes.

### (b) The reported `period` is not verified to be a genuine period

For N=15 the patch reports `period=2` with a correct factor 3. But
`pow(2, 2, 15) == 4`, not 1 — so **2 is not a period**. The factor is right; the
metadata attached to it is not.

Fix: before returning, require `pow(base, period, N) == 1`; otherwise discard the
candidate. Do this regardless of how the oracle issue resolves.

### (c) `test_period_finding_distribution_is_peaked_not_uniform` still fails

My assumed peak positions were wrong for the fixed decoding. Re-derive expected
positions from `2**exponent_bits // order(base mod N)` before asserting.

### The dead end I hit

Replacing the `mcx` network with a single `UnitaryGate` permutation matrix
(transposition of `|x>|0>` ↔ `|x>|a^x mod N>`) is the obvious robust fix and is
exact by construction. **Unresolved:** `UnitaryGate` rejected the matrix as
non-unitary, and my own `np.allclose(U.conj().T @ U, np.eye(d))` also said False —
but that check is *itself* wrong, because rows outside the matrix's 32-row support
are zero and therefore differ from the identity. `np.count_nonzero(U) == 32` with
no duplicates, and row/column placement verified by hand for x=0..5, all look like
a valid permutation matrix. **Re-check whether the matrix is actually fine and
`UnitaryGate`'s complaint was about something else** (e.g. dtype, or passing a
matrix larger than its declared `num_qubits`) before discarding this approach.

---

## Also pending

- `README.md` is written and untracked. **Its Grover table is verified against real
  `calibrate_grover(shots=4096)` output.** Its Shor table currently repeats the
  false claim — it says "Qiskit-Aer runs Shor's algorithm and factors small
  composites". That sentence is correct *only* after the WIP patch is fixed and
  committed. **Do not publish the README or the deck until then.**
- Deck (pitch asset): `C:\Users\Sanju\lattice\demo\lattice-pitch-deck.pptx`, ≤10 slides.
- `C:\Users\Sanju\lattice\AGENTS.md` is stale — claims no git, 41 routes, "LIVE".
  Actual: 61 routes, 5 commits, 213 tests.
- Native `liboqs-python` still cannot load on this machine (WinError 2). Pure
  Python is the working path; this is documented in the README.

## House rules that mattered tonight

Every one of these bugs was the same mistake: **a field carried a stronger claim
than the evidence behind it.** The three that shipped and were fixed (unknown
algorithm = 0 bits → existential; curve aliases unrecognised; proxy reporting a
configured kex as a negotiated one) plus Shor above. When adding a field, ask what
would have to be true for it to be a lie, then assert that it isn't.