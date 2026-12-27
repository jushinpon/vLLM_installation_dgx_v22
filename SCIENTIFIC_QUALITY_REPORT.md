# SCIENTIFIC QUALITY REPORT

## Baseline (A0) probes (real, 2026-12-27)
- Math/step reasoning: `reasoning_effort=high` returned reasoning (275 chars) and HTTP 200 (S0 AT07).
- Tool calling: `get_weather` tool call returned (n=1, name=get_weather) HTTP 200 (S0 AT07).
- JSON/structured output: contract 11/11 PASS (includes structured checks per script).
- Basic factual/content: spot completions returned coherent content (S0 bench).

## Non-inferiority
- Full scientific regression suite (DFT/LAMMPS/DeePMD/CALPHAD/Python numerics) was NOT executed in this run (blocked by no maintenance window / need for curated prompt+gold set).
- No quality regression observed on probes. No candidate promoted, so no A/B regression measured.

## Recommendation
Before S2/S4 candidate promotion, run a fixed 30-case scientific prompt set (math, units, DFT/QE input reasoning, LAMMPS script debugging, Python numerical) and require >= baseline-0 on pass rate (zero tolerance for tool-call schema breakage).
