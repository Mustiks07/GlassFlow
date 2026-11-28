# Next cutting evidence and H1

H1-v1 completed all18 observations in the integrator-approved serial quiet window. **NO_PROMOTION**:0 wins,7 ties,2 losses, median area delta0. Production continues to use the unchanged CuttingSolver. See [the complete result and limitations](results/H1-v1-20261128T181430/RESULTS.md); original protocol and candidate were not changed during trials.

`loss-analysis.json` independently revalidates the historical accepted `ab5b44a` open solution:59.1766821%,111174700mm²,202 covered parts. It decomposes genuine original inputs and retains their hashes. The new generic rational certificate gives a62.9277817% upper bound for that exact snapshot. This is weaker than the earlier specialised historical62.511…% bound; it is neither a found plan nor a new run result.

Remaining eligible area is not automatically achievable. The generic relaxation's largest bound-minus-incumbent potentials are approximately clear-6:2.426m²,clear-4:2.321m²,mirror-4:1.314m²; the tempered material bound leaves no further area gain despite individually eligible uncovered parts. Tiny rounding slack is not useful material. These observations motivate resource allocation, not claims of profit or improved coverage.

H1 prioritises exact pricing by reduced-profit capacity rather than random remnant order. See the frozen [protocol](PROTOCOL.md). Nine paired inputs are in inputs/. Source/protocol/resource-observer hashes and actual selected rows are recorded by the driver. The ObservedBaseline subclass only emits counters around the unchanged baseline pricing; both variants share those observers.

From the repository root with its locked Python environment:

```powershell
uv run python docs/experiments/next_cutting/compare.py --freeze
# Only in the integrator's agreed quiet compute window:
uv run python docs/experiments/next_cutting/compare.py --run
```

The run creates a fresh timestamped results/H1-v1-* directory and writes each observation before continuing. Interrupted attempts are preserved. Only independently valid complete incumbents emitted within20s count; late returns are excluded. The final decision requires the frozen promotion gates and independent review. NO_PROMOTION retains baseline. This research directory is not imported by application runtime and does not replace contest delivery artifacts.
