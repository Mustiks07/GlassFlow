# H05 quota repair, development protocol

Starting point `ac91516fb760b2dc8ff09f562dad422909255e2d`. This register precedes new measurements. The motivating quota geometry and the C2 team's warm 1-second zero-area baseline and H02 7,876 mm² are already known. Those observations are discovery data.

## H05

An ordinary greedy pass has positive coverage but can touch more original pieces than the free-stock quota permits. On a complete coordinate witness that passes all commitments with **only** the quota relaxed to zero, replace entire groups on releasable originals with NEW rows. Each such group buys exactly one free original. Drop the deficit number of groups of least total covered part area. Use stock ID for deterministic ties. Keep every other coordinate. Strictly compare the independently revalidated result to the best valid incumbent by (covered area, complete orders). Preserve the incumbent on ties. This addresses a manager's short solve on a reserved-stock snapshot. No decisions are written back to the application.

Test the first greedy pass of quota geometry 1709 with solver seed 17 and permutation 8811. If this pass is quota-only invalid and the projection returns no independently valid nonzero area, the narrow mechanism prediction fails. The independent organiser geometry checker and full application checker must agree on all output placements. Exhaustively compare all whole-group deletion subsets on a small witness. This establishes a conditional area property only. Reject safety claims on any missing/duplicate row, broken lock, additional use of occupied stock, premium on a defect, illegal tempered match, invented free original or displaced better incumbent. An impossible projection or a time limit means no new witness. With no verified incumbent the experiment cannot publish an answer.

## Alternative H05-R

Freezing the selected free stock during a fresh, single deterministic greedy pass may rehome dropped parts. Evaluate only the mask from H05, exactly once on the same snapshot, with material, premium, non-original and occupied restrictions intact. Compare H05 and H05-R on the identical first-pass input. In a tiny two-original witness deliberately leave reusable capacity on the retained piece, then measure whether re-packing can recover more area. Retain H05 if the refit fails or ties.

## Bounds on interpretation

Single pinned CPU, warm functional only, at most one second of search per diagnostic, serial. Exclude cold-start from this mechanism diagnostic and record observed time. No 20/600-second run, sealed judge material, promotion, contest score or production changes. The original same-budget promotion and held-out gates in the C2 protocol still apply. A positive development witness justifies a scheduled equal-time paired trial, not replacement of a release solution. Obtain a new frozen source and nonauthor evaluator for promotion. Any failed safety check closes promotion regardless of positive area.
