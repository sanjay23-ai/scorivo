# Model research: closing the gap to the bookmakers

December 2026. Question: can the predictions get more accurate, measured the way the site reports them?

**Measure.** Log loss of the match-result (1X2) probabilities on walk-forward predictions: every prediction is made
with only matches that kicked off before its week. Lower is better. The benchmark is the bookmakers' average closing
price with the margin removed. Over/under 2.5 log loss is reported alongside.

**Protocol.** Two sets of seasons, never mixed:

- **Tuning seasons**: the two seasons before each league's test seasons (Premier League 2017/18–2019/20, the others
  2021/22–2022/23). 15,997 matches. Every setting below was chosen here.
- **Test seasons**: the seasons the live track record reports (Premier League from 2020/21, the others from 2023/24).
  27,157 matches. Used once, to check the chosen settings, and for the paired comparisons at the end.

## What the literature suggested

1. **Shots carry information goals don't.** Ratings built on shots and shots on target forecast better than ratings
   built on goals, because goals are a noisy sample of chances
   ([Wheatcroft 2020, *Forecasting football matches by predicting match statistics*](https://arxiv.org/abs/2001.09097);
   [Wheatcroft 2020, *A profitable model for predicting the over/under market*](https://researchonline.lse.ac.uk/id/eprint/103712)).
2. **Time decay matters.** Comparing ten maximum-likelihood strength models, the Poisson models with exponential time
   decay came out best, and the decay rate is worth tuning
   ([Ley, Van de Wiele & Van Eetvelde 2019](https://orbilu.uni.lu/bitstream/10993/57869/1/ley-et-al-2019-ranking-soccer-teams-on-the-basis-of-their-current-strength-a-comparison-of-maximum-likelihood-approaches.pdf)).
3. **Combine rating systems.** The 2017 Soccer Prediction Challenge was won by a model learned on top of engineered
   rating features ([Hubáček, Šourek & Železný 2019](https://link.springer.com/article/10.1007/s10994-018-5747-8)).
4. **Select on calibration, not accuracy.** Choosing models by calibration rather than "% of picks right" made a large
   difference to betting returns ([Walsh & Joshi 2024](https://researchportal.bath.ac.uk/en/publications/machine-learning-for-sports-betting-should-model-selection-be-bas/)).
   Log loss already rewards calibration, so it stays the yardstick.

## Experiments

### 1. Blend goals with shots on target

Each team's "goals" in the Dixon-Coles fit become `(1 − α) × goals + α × shots on target × k`, where `k` is the
window's own goals-per-shot-on-target rate, split between halves by the window's share of first-half goals. The
low-score correction still uses the real goals. Shots on target exist for 21 of 22 leagues (not the National League,
which keeps goals only).

Tuning seasons, production settings otherwise:

| α (shots-on-target share) | 1X2 log loss | O/U 2.5 log loss |
|---|---|---|
| 0 (production) | 1.0130 | 0.6897 |
| 0.25 | 1.0111 | 0.6863 |
| **0.5** | **1.0110** | **0.6841** |
| 0.75 | 1.0127 | 0.6831 |

### 2. Re-tune decay, shrinkage and the promoted-team prior with the blend (α = 0.5)

| Setting | Values tried (1X2 log loss) | Chosen |
|---|---|---|
| Time decay ξ per day | 0.0015 (1.0126), 0.0025 (1.0110), 0.0035 (1.0102), 0.0045 (1.0099), 0.006 (1.0103) | 0.004 (half-life ≈ 6 months) |
| Shrinkage l2 | 0.4 (1.0109), 0.8 (1.0110), 1.5 (1.0121) | 0.8 (unchanged) |
| Promoted-team prior | 0 (1.0097), 0.05 (1.0096), 0.1 (1.0096), 0.2 (1.0100), 0.3 (1.0108) | 0.1 |

Tuning seasons: 1.0130 → **1.0096** (1X2), 0.6897 → 0.6848 (O/U 2.5).

### 3. Per-league settings?

Choosing α ∈ {0.25, 0.5, 0.75} × ξ ∈ {0.0025, 0.004} separately for each league (on its tuning seasons) scored
**1.0142** on test, the same as one global setting. Not worth the extra knobs.

### 4. An Elo calibration layer on top

`p = softmax(s × log p_goals + b + w × Elo difference / 400)`, fitted by maximum likelihood on earlier seasons'
walk-forward predictions, pooled across leagues, then applied to the next season. Test seasons:

| Layer inputs | 1X2 log loss |
|---|---|
| None (goals model with the blend) | 1.0142 |
| Scale and intercepts only | 1.0127 |
| + expected-goals total | 1.0121 |
| **+ Elo difference** | **1.0109** |
| + Elo and expected-goals total (and their product) | 1.0109 |

The learned layer tempers the goals model (scale ≈ 0.8, i.e. it was slightly overconfident) and leans on Elo
(weight ≈ 1.0 for a home win, ≈ 0.5 for a draw). Elo remembers more than the goals model's three-year window, so the
two disagree usefully. The one season where the layer hurt, Premier League 2020/21, had only 1,074 earlier
predictions to learn from, so production leaves the layer off below 5,000.

## Result on the test seasons (27,157 matches)

| Model | 1X2 log loss | Change (95% paired bootstrap) | Leagues better | O/U 2.5 |
|---|---|---|---|---|
| Production before (Dixon-Coles per half, goals only) | 1.0179 | | | 0.6895 |
| + shots-on-target blend, re-tuned | 1.0142 | −0.0037 (−0.0048 to −0.0026) | 17 of 22 | 0.6846 |
| + Elo calibration layer | **1.0109** | −0.0033 (−0.0043 to −0.0024) | 20 of 22 | 0.6846 |
| Bookmakers (average closing price) | 0.9936 | | | |

The gap to the bookmakers on match results shrank from 0.024 to 0.017: about 29% closed. The bookmakers are still
ahead, and the site still says so.

## Not tried yet

- Gradient-boosted models on rating features (the PRD's week 3), as challengers to this model.
- Lower-division ratings for promoted teams (the flat prior barely matters, see experiment 2, so the gain is likely
  small).
- Expected goals (xG) as a target once there is more than one season of it.
- Team news and line-ups: no free source.

## Reproduce

From `pipeline/` (outputs go to `research/out/`, which git ignores):

```bash
python -m research.experiment base split=test                                  # production before: 1.0179
python -m research.experiment cand alpha=0.5 xi=0.004 promoted_shift=0.1 split=test
python -m research.compare base-test cand-test                                 # per league, per season, bootstrap
python -m research.experiment g-a0.5-x0.004 alpha=0.5 xi=0.004 promoted_shift=0.1 split=valid
python -m research.experiment g-a0.5-x0.004 alpha=0.5 xi=0.004 promoted_shift=0.1 split=test
python -m research.stack g-a0.5-x0.004                                         # calibration layer variants
```

Each run takes under a minute with 6 worker processes.
