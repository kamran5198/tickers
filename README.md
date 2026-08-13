# Quant AI Pro X — v6.0

Cross-sectional equity alpha, risk model and portfolio construction for the
Pakistan Stock Exchange.

## What changed from v5.0

v5.0 forecast a **price level for one ticker** using gradient-boosted trees.
That design cannot work, for reasons that are structural rather than
tuneable:

| Problem in v5.0 | Consequence |
|---|---|
| `y = Close` (a price level) fed to XGBoost / RandomForest | Trees are piecewise-constant and cannot predict outside the training target range. A stock at a 52-week high is impossible to forecast upward. |
| Breadth = 1 (single ticker) | `IR = TC × IC × √BR`. With BR = 1 there is no achievable information ratio, regardless of model quality. |
| Multi-day forecast copied the last feature row | RSI/MACD/ATR/BB froze at day 0, so days 2..N returned the same prediction. The forecast curve was drift, not a model. |
| `DA = mean(sign(diff(actual)) == sign(diff(pred)))` | Compares the shape of two level series. Never asks "did we call the move from today's close?" |
| 560 feature columns on ~200 training rows | p ≫ n. Optuna then selected the most efficient memoriser. |
| `TimeSeriesSplit` on 20-day overlapping windows | Consecutive samples shared 19/20 rows. Every CV number leaked. |
| US FRED series + `^VIX` + English NewsAPI | Wrong market; monthly series forward-filled into trees act as a date stamp. |
| Kelly sizing from the invalid DA | Position sizes derived from a metric that was not measuring skill. |

v6.0 replaces the whole chain.

## Architecture

```
panel (date × ticker)
  └─ hygiene            mask untraded days, flag unadjusted corporate actions
  └─ signals            factor → cross-sectional z-score → sector-demeaned
  └─ purged walk-fwd    expanding window, 1.5×h embargo, thinned samples
  └─ evaluation         rank IC · ICIR · t-stat · decile spread net of cost
                        · Deflated Sharpe · vs 12-1 momentum benchmark
  └─ alpha conversion   α = IC × σᵢ × zᵢ            (Grinold)
  └─ risk model         Ledoit-Wolf ⊕ Barra-style B F B' + D
  └─ cost model         spread + √participation impact vs 20-day ADV
  └─ optimiser          max α'w − (λ/2)w'Σw − κ'|w−w₀| s.t. caps
  └─ accounting         transfer coefficient, turnover, MCTR, factor exposures
```

## Run

```bash
pip install -r requirements.txt
streamlit run qapx_v6.py
```

Verify the quant core without a data feed or a browser:

```bash
python smoke_test.py
```

## Data

| Input | Required | Columns |
|---|---|---|
| Panel CSV (upload) | one of these | `date,ticker,close,volume[,open,high,low]` |
| PSX fetch (`dps.psx.com.pk`) | one of these | — |
| Fundamentals CSV | optional | `date,ticker,pb,pe,roe,mcap` — **point-in-time** |
| NCCPL FIPI/LIPI CSV | optional | `date,fipi_net,lipi_net` |

Upload mode is preferred: it is reproducible, and the PSX endpoints are
rate-limited.

## Known limitations — state these in any submission

1. `UNIVERSE` is a current snapshot, **not** point-in-time membership.
   Backtests carry survivorship bias until historical constituents are supplied.
2. Corporate actions are **detected and masked, not adjusted**. Production use
   needs an adjustment-factor series.
3. Without a fundamentals feed the signal set is price/volume only. The hooks
   are wired; the data is not bundled.
4. `Configurations tried` in the sidebar feeds the Deflated Sharpe. Report it
   honestly — under-reporting inflates the statistic that exists to catch
   exactly that.

## Reading

- Grinold & Kahn, *Active Portfolio Management* — fundamental law, α = IC·σ·z
- Ledoit & Wolf (2004) — shrinkage covariance
- López de Prado, *Advances in Financial Machine Learning* — purging, embargo
- Bailey & López de Prado (2014) — Deflated Sharpe Ratio

## Companion app: Panel Builder

`panel_builder.py` is a separate Streamlit app that builds the input CSV.
Non-technical users pick companies from a searchable ticker/company/sector
table instead of hand-editing a spreadsheet.

```bash
streamlit run panel_builder.py
```

Three steps: **choose companies → fetch & validate → export**.

It emits two files, and both are required:

| File | Goes where |
|---|---|
| `panel.csv` | upload in Quant AI Pro X → *Data Source → Panel CSV* |
| `sectors.py` | paste over the `UNIVERSE` dict at the top of `qapx_v6.py` |

Built-in registries: PSX (~97 names), US (70), India NSE (40) — each with
company name and sector. Custom tickers can be added, but a sector is
mandatory for them.

**The validator blocks export-and-pray.** It flags: fewer than 30 names
(cross-sectional ranking becomes noise), under 2 years of history (12-1
momentum needs 252 days before it produces a value), thin date coverage,
unadjusted corporate actions, sectors with fewer than 3 names, missing
sector mappings, and duplicate rows. It also reports mean pairwise
correlation so you can see your diversification headroom before you model.
