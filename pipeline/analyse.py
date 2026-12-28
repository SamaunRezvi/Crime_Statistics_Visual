"""Step 4. Statistics, time series and forecasting. Writes public/data/analysis.json.

Everything is computed on cases per day, because February is 10 percent shorter than January.
"""

import calendar
import json

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize

from extract import COLUMNS, DATA, UNITS
from merge import CRIMES, PUBLIC, load, month_tag

RNG = np.random.default_rng(2021)
KEYS, CUBE = load()
N = len(KEYS)
YEAR = np.array([int(k[:4]) for k in KEYS])
MONTH = np.array([int(k[5:]) for k in KEYS])
DAYS = np.array([calendar.monthrange(y, m)[1] for y, m in zip(YEAR, MONTH)])
COL = {name: i for i, name in enumerate(COLUMNS)}
NATION = CUBE.sum(1)
SHOCK = KEYS.index("2024-07")


def daily(name):
    return NATION[:, COL[name]] / DAYS


def benjamini_hochberg(p):
    p = np.asarray(p, float)
    order = np.argsort(p)[::-1]
    ranked = np.minimum.accumulate(p[order] * len(p) / np.arange(len(p), 0, -1))
    out = np.empty(len(p))
    out[order] = ranked.clip(max=1)
    return out


# ---------- Trend, season and remainder ----------
def loess(y, weights, span):
    x = np.arange(len(y))
    out = np.empty(len(y))
    for i in x:
        distance = np.abs(x - i)
        reach = np.sort(distance)[span - 1] + 1e-9
        w = weights * (1 - np.minimum(distance / reach, 1) ** 3) ** 3
        design = np.c_[np.ones(len(y)), x - i]
        out[i] = np.linalg.lstsq(design * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0][0]
    return out


def decompose(series, span=13):
    """Robust seasonal-trend split of log values, so August 2024 cannot bend the season."""
    y = np.log(series)
    season, weights = np.zeros(N), np.ones(N)
    for _ in range(12):
        trend = loess(y - season, weights, span)
        detrended = y - trend
        factors = np.array([np.average(detrended[MONTH == m], weights=weights[MONTH == m] + 1e-6)
                            for m in range(1, 13)])
        factors -= factors.mean()
        season = factors[MONTH - 1]
        rest = y - trend - season
        scale = 6 * np.median(np.abs(rest))
        weights = (1 - np.minimum(np.abs(rest) / scale, 1) ** 2) ** 2
    return trend, factors, rest


def change_points(y, smallest=3):
    """Exact optimal partition for shifts in the mean, with a BIC style penalty."""
    noise = (np.median(np.abs(np.diff(y))) / 0.6745) ** 2 / 2
    penalty = 3 * np.log(len(y)) * noise
    total, square = np.r_[0, np.cumsum(y)], np.r_[0, np.cumsum(y**2)]
    best, last = np.full(len(y) + 1, np.inf), np.zeros(len(y) + 1, int)
    best[0] = -penalty
    for end in range(smallest, len(y) + 1):
        starts = np.arange(0, end - smallest + 1)
        size = end - starts
        cost = square[end] - square[starts] - (total[end] - total[starts]) ** 2 / size
        value = best[starts] + cost + penalty
        k = int(np.argmin(value))
        best[end], last[end] = value[k], starts[k]
    cuts, end = [], len(y)
    while end > 0:
        cuts.append(end)
        end = last[end]
    return sorted(cuts)


# ---------- What the old pattern would have produced ----------
def seasonal_design(index, month):
    dummies = (month[:, None] == np.arange(2, 13)).astype(float)
    return np.c_[np.ones(len(index)), index / 12, dummies]


def counterfactual(name, horizon=6):
    y = np.log(daily(name))
    index = np.arange(N)
    fit, ahead = index < SHOCK, (index >= SHOCK) & (index < SHOCK + horizon)
    x = seasonal_design(index[fit], MONTH[fit])
    beta, *_ = np.linalg.lstsq(x, y[fit], rcond=None)
    rest = y[fit] - x @ beta
    freedom = fit.sum() - x.shape[1]
    sigma = np.sqrt((rest**2).sum() / freedom)
    new = seasonal_design(index[ahead], MONTH[ahead])
    inverse = np.linalg.inv(x.T @ x)
    draws = 4000
    betas = beta + (
        RNG.multivariate_normal(np.zeros(len(beta)), inverse, draws) * sigma
        * np.sqrt(freedom / RNG.chisquare(freedom, (draws, 1)))
    )
    paths = np.exp(betas @ new.T + sigma * RNG.standard_normal((draws, ahead.sum()))) * DAYS[ahead]
    expected = np.exp(new @ beta) * DAYS[ahead]
    actual = NATION[ahead, COL[name]]
    gap = actual.sum() - paths.sum(1)
    return {
        "months": [KEYS[i] for i in index[ahead]],
        "actual": actual.tolist(),
        "expected": expected.round(1).tolist(),
        "low": np.quantile(paths, 0.025, 0).round(1).tolist(),
        "high": np.quantile(paths, 0.975, 0).round(1).tolist(),
        "gap": int(round(actual.sum() - expected.sum())),
        "gap_share": round(float(actual.sum() / expected.sum() - 1), 4),
        "gap_low": int(np.quantile(gap, 0.025)),
        "gap_high": int(np.quantile(gap, 0.975)),
    }


# ---------- Forecast models ----------
def seasonal_naive(y, month, steps):
    return np.array([y[len(y) - 12 + h % 12] for h in range(steps)])


def drift_season(y, month, steps):
    """Same month last year, scaled by how the last six months compare with a year ago."""
    lift = np.mean(y[-6:] - y[-18:-12])
    return seasonal_naive(y, month, steps) + lift


def holt_winters(y, month, steps):
    def run(params, full=False):
        a, g, phi = 1 / (1 + np.exp(-np.clip(params, -30, 30)))
        season = np.array([np.mean([y[i] for i in range(m, 24, 12)]) for m in range(12)])
        season -= season.mean()
        level, slope, error = y[:12].mean(), 0.0, 0.0
        for t in range(len(y)):
            guess = level + phi * slope + season[t % 12]
            miss = np.clip(y[t] - guess, -0.25, 0.25)
            error += miss**2
            new = level + phi * slope + a * miss
            slope = phi * slope + a * 0.1 * miss
            level = new
            season[t % 12] += g * (1 - a) * miss
        if full:
            return level, slope, season, phi
        return error

    best = minimize(run, np.array([0.0, -2.0, 1.0]), method="Nelder-Mead",
                    options={"maxiter": 160, "xatol": 0.02, "fatol": 1e-5})
    level, slope, season, phi = run(best.x, True)
    out, damp = [], 0.0
    for h in range(1, steps + 1):
        damp += phi**h
        out.append(level + damp * slope + season[(len(y) + h - 1) % 12])
    return np.array(out)


def lag_features(y, month, t):
    past = y[:t]
    return np.r_[past[-1], past[-2], past[-3], past[-12], past[-3:].mean(), past[-6:].mean(),
                 np.sin(2 * np.pi * month / 12), np.cos(2 * np.pi * month / 12)]


def lag_table(y, month):
    rows = [lag_features(y, month[t], t) - np.r_[np.full(6, y[t - 1]), 0, 0] for t in range(12, len(y))]
    target = [y[t] - y[t - 1] for t in range(12, len(y))]
    return np.array(rows)[:, 1:], np.array(target)


def roll_forward(y, month, steps, predict):
    y = list(y)
    m = month[-1]
    for _ in range(steps):
        m = m % 12 + 1
        row = (lag_features(np.array(y), m, len(y)) - np.r_[np.full(6, y[-1]), 0, 0])[1:]
        y.append(y[-1] + predict(row))
    return np.array(y[-steps:])


def ridge(y, month, steps, strength=0.05):
    x, target = lag_table(y, month)
    target = target.clip(-0.25, 0.25)
    mean = x.mean(0)
    beta = np.linalg.solve((x - mean).T @ (x - mean) + strength * np.eye(x.shape[1]),
                           (x - mean).T @ (target - target.mean()))
    return roll_forward(y, month, steps, lambda row: target.mean() + (row - mean) @ beta)


def grow(x, target, depth, smallest=5):
    if depth == 0 or len(target) < 2 * smallest:
        return target.mean()
    best = (np.inf, None)
    for f in range(x.shape[1]):
        order = np.argsort(x[:, f])
        sums, squares = np.cumsum(target[order]), np.cumsum(target[order] ** 2)
        left = np.arange(1, len(target))
        cost = (squares[:-1] - sums[:-1] ** 2 / left) + (
            squares[-1] - squares[:-1] - (sums[-1] - sums[:-1]) ** 2 / (len(target) - left))
        cost[: smallest - 1] = cost[len(target) - smallest :] = np.inf
        k = int(np.argmin(cost))
        if cost[k] < best[0]:
            best = (cost[k], (f, (x[order[k], f] + x[order[k + 1], f]) / 2))
    if best[1] is None:
        return target.mean()
    f, cut = best[1]
    side = x[:, f] <= cut
    if side.all() or not side.any():
        return target.mean()
    return f, cut, grow(x[side], target[side], depth - 1), grow(x[~side], target[~side], depth - 1)


def walk(tree, row):
    while isinstance(tree, tuple):
        tree = tree[2] if row[tree[0]] <= tree[1] else tree[3]
    return tree


def boosted_trees(y, month, steps, rounds=60, rate=0.08):
    x, target = lag_table(y, month)
    target = target.clip(-0.25, 0.25)
    base, trees = target.mean(), []
    fitted = np.full(len(target), base)
    for _ in range(rounds):
        tree = grow(x, target - fitted, 2)
        trees.append(tree)
        fitted += rate * np.array([walk(tree, row) for row in x])
    return roll_forward(y, month, steps, lambda row: base + rate * sum(walk(t, row) for t in trees))


MODELS = {
    "Same month last year": seasonal_naive,
    "Last year plus recent drift": drift_season,
    "Damped Holt-Winters": holt_winters,
    "Ridge regression on lags": ridge,
    "Gradient boosted trees": boosted_trees,
}


def forecast(name, steps=6, folds=18):
    """Rolling origin test: refit at each past month, predict ahead, compare with what came."""
    y = np.log(daily(name))
    errors = {m: [] for m in MODELS}
    signed = {m: [[] for _ in range(steps)] for m in MODELS}
    for end in range(N - folds, N):
        reach = min(steps, N - end)
        guesses = {m: f(y[:end], MONTH[:end], steps)[:reach] for m, f in MODELS.items()}
        guesses["Average of all five"] = np.mean(list(guesses.values()), axis=0)
        for m, guess in guesses.items():
            errors.setdefault(m, []).extend(np.abs(np.exp(guess - y[end : end + reach]) - 1))
            store = signed.setdefault(m, [[] for _ in range(steps)])
            for h in range(reach):
                store[h].append(y[end + h] - guess[h])
    scores = {m: round(float(np.mean(v)), 4) for m, v in errors.items()}
    winner = min(scores, key=scores.get)
    ahead = {m: f(y, MONTH, steps) for m, f in MODELS.items()}
    ahead["Average of all five"] = np.mean(list(ahead.values()), axis=0)
    centre = ahead[winner]
    # Spread grows with the horizon, estimated from the winner's own past misses.
    spread = np.array([np.sqrt(np.mean(np.square(signed[winner][h]))) for h in range(steps)])
    spread = np.maximum.accumulate(spread)
    last_year, last_month = YEAR[-1], MONTH[-1]
    labels, days = [], []
    for h in range(1, steps + 1):
        m = (last_month + h - 1) % 12 + 1
        yr = last_year + (last_month + h - 1) // 12
        labels.append(f"{yr}-{m:02d}")
        days.append(calendar.monthrange(yr, m)[1])
    days = np.array(days)
    return {
        "months": labels, "winner": winner, "scores": scores,
        "point": (np.exp(centre) * days).round().astype(int).tolist(),
        "low": (np.exp(centre - 1.282 * spread) * days).round().astype(int).tolist(),
        "high": (np.exp(centre + 1.282 * spread) * days).round().astype(int).tolist(),
        "tests": len(errors[winner]),
    }


# ---------- Trend tests and comparisons ----------
def mann_kendall(rest):
    n = len(rest)
    pairs = np.sign(rest[None, :] - rest[:, None])[np.triu_indices(n, 1)]
    s = pairs.sum()
    # Hamed and Rao correction, because neighbouring months resemble each other.
    slope = np.median([(rest[j] - rest[i]) / (j - i) for i in range(n) for j in range(i + 1, n)])
    ranks = stats.rankdata(rest - slope * np.arange(n))
    ranks -= ranks.mean()
    acf = np.array([np.sum(ranks[k:] * ranks[: n - k]) / np.sum(ranks**2) for k in range(1, 13)])
    acf[np.abs(acf) < 1.96 / np.sqrt(n)] = 0
    lag = np.arange(1, 13)
    inflate = 1 + 2 / (n * (n - 1) * (n - 2)) * np.sum((n - lag) * (n - lag - 1) * (n - lag - 2) * acf)
    variance = n * (n - 1) * (2 * n + 5) / 18 * max(inflate, 0.1)
    z = (s - np.sign(s)) / np.sqrt(variance)
    return slope, 2 * stats.norm.sf(abs(z))


def compare(before, after):
    """Jan-Nov ratio of two years with an interval from the month by month spread."""
    rows = []
    for name in CRIMES:
        a = NATION[(YEAR == before) & (MONTH < 12), COL[name]]
        b = NATION[(YEAR == after) & (MONTH < 12), COL[name]]
        ratio = b.sum() / a.sum()
        expected = np.r_[a, b].reshape(2, -1).sum(0)
        share = b.sum() / (a.sum() + b.sum())
        chi = ((b - expected * share) ** 2 / (expected * share * (1 - share) + 1e-9)).sum() / 10
        error = np.sqrt(max(chi, 1) * (1 / a.sum() + 1 / b.sum()))
        rows.append({"crime": name, "before": int(a.sum()), "after": int(b.sum()),
                     "change": round(float(ratio - 1), 4),
                     "low": round(float(ratio * np.exp(-1.96 * error) - 1), 4),
                     "high": round(float(ratio * np.exp(1.96 * error) - 1), 4)})
    return rows


# ---------- Unusual unit-months ----------
def anomalies(limit=40):
    out = []
    for u, unit in enumerate(UNITS):
        for name in CRIMES:
            x = CUBE[:, u, COL[name]].astype(float)
            root = 2 * np.sqrt(x + 0.375)
            rows = []
            for t in range(12, N):
                rows.append(root[t] - np.median(root[t - 12 : t]))
            rows = np.array(rows)
            spread = max(1.0, np.median(np.abs(rows - np.median(rows))) / 0.6745)
            for k, value in enumerate(rows):
                t = k + 12
                normal = float(np.median(x[t - 12 : t]))
                if abs(value / spread) > 6 and abs(x[t] - normal) >= 25:
                    out.append({"month": KEYS[t], "unit": unit, "crime": name, "cases": int(x[t]),
                                "usual": round(normal, 1), "score": round(float(value / spread), 1)})
    out.sort(key=lambda r: -abs(r["score"]))
    return out[:limit], len(out)


# ---------- Which units resemble each other ----------
def clusters(first):
    mix = CUBE[first:, :, :][:, :, [COL[c] for c in CRIMES]].sum(0).astype(float)
    share = mix / mix.sum(1, keepdims=True)
    x = np.sqrt(share)
    x = x - x.mean(0)
    _, s, vt = np.linalg.svd(x, full_matrices=False)
    points = x @ vt[:2].T
    explained = (s**2 / (s**2).sum())[:2]
    distance = np.sqrt(((x[:, None] - x[None]) ** 2).sum(-1))
    best = None
    tried = {}
    for k in range(2, 6):
        top = None
        for _ in range(200):
            centre = x[RNG.choice(len(x), k, replace=False)]
            for _ in range(30):
                label = ((x[:, None] - centre) ** 2).sum(-1).argmin(1)
                centre = np.array([x[label == j].mean(0) if (label == j).any() else centre[j] for j in range(k)])
            inertia = ((x - centre[label]) ** 2).sum()
            if top is None or inertia < top[0]:
                top = (inertia, label.copy())
        label = top[1]
        widths = []
        for i in range(len(x)):
            same = label == label[i]
            if same.sum() == 1:
                widths.append(0)
                continue
            a = distance[i, same].sum() / (same.sum() - 1)
            b = min(distance[i, label == j].mean() for j in set(label) if j != label[i])
            widths.append((b - a) / max(a, b))
        tried[k] = round(float(np.mean(widths)), 3)
        if best is None or tried[k] > best[0]:
            best = (tried[k], k, label)
    national = mix.sum(0) / mix.sum()
    return {
        "points": [{"unit": UNITS[i], "x": round(float(points[i, 0]), 4), "y": round(float(points[i, 1]), 4),
                    "group": int(best[2][i]), "cases": int(mix[i].sum())} for i in range(len(x))],
        "explained": [round(float(e), 3) for e in explained], "silhouette": tried, "k": best[1],
        "loadings": {c: [round(float(v), 3) for v in vt[:2, j]] for j, c in enumerate(CRIMES)},
        "quotient": [[round(float(v), 2) for v in row] for row in share / national],
        "share": [[round(float(v), 4) for v in row] for row in share],
    }


def correlations(rests):
    pairs = []
    names = [c for c in CRIMES if c in rests]
    matrix = np.eye(len(names))
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            r, p = stats.spearmanr(rests[names[i]], rests[names[j]])
            matrix[i, j] = matrix[j, i] = r
            pairs.append([names[i], names[j], float(r), float(p)])
    for pair, q in zip(pairs, benjamini_hochberg([p[3] for p in pairs])):
        pair[3] = float(q)
    return names, matrix.round(2).tolist(), sorted(pairs, key=lambda p: -abs(p[2]))


def main():
    result = {"months": KEYS, "tags": [month_tag(k) for k in KEYS], "days": DAYS.tolist(),
              "units": UNITS, "crimes": CRIMES, "columns": COLUMNS,
              "national": NATION.tolist(), "cube": CUBE.tolist()}
    crimes_and_total = [*[c for c in CRIMES if c != "riot"], "total_cases", "recovery_total"]

    seasons, trends, rests, tests = {}, {}, {}, []
    for name in crimes_and_total:
        trend, factors, rest = decompose(daily(name))
        seasons[name] = (np.exp(factors) - 1).round(4).tolist()
        trends[name] = np.exp(trend).round(3).tolist()
        rests[name] = rest
        slope, p = mann_kendall(np.log(daily(name)) - factors[MONTH - 1])
        tests.append({"crime": name, "yearly": round(float(np.exp(slope * 12) - 1), 4), "p": float(p)})
    for row, q in zip(tests, benjamini_hochberg([t["p"] for t in tests])):
        row["q"] = float(f"{q:.2g}")
        row["p"] = float(f"{row['p']:.2g}")
    result.update(season=seasons, trend=trends, trend_tests=tests)

    cuts = {}
    for name in ("total_cases", "narcotics", "robbery", "kidnapping", "woman_child_repression",
                 "arms_act", "dacoity", "speedy_trial"):
        y = np.log(daily(name)) - np.log1p(seasons[name])[MONTH - 1]
        ends = change_points(y)
        starts = [0, *ends[:-1]]
        cuts[name] = [{"from": KEYS[a], "to": KEYS[b - 1], "daily": round(float(np.exp(y[a:b].mean())), 2)}
                      for a, b in zip(starts, ends)]
    result["change_points"] = cuts

    result["counterfactual"] = {n: counterfactual(n) for n in
                                ("total_cases", "narcotics", "theft", "burglary", "robbery", "kidnapping",
                                 "woman_child_repression", "murder", "other_cases")}

    notes = pd.read_csv(DATA / "murder_notes.csv")
    tags = result["tags"]
    earlier = np.zeros(N, int)
    for _, row in notes.iterrows():
        earlier[tags.index(row["month"])] = row["earlier_cases"]
    murder = NATION[:, COL["murder"]]
    result["murder"] = {"earlier": earlier.tolist(), "same_period": (murder - earlier).tolist(),
                        "notes": notes.to_dict("records")}

    result["compare_2023_2026"] = compare(2023, 2026)
    result["compare_2025_2026"] = compare(2025, 2026)
    found, count = anomalies()
    result["anomalies"], result["anomaly_count"] = found, count
    result["clusters"] = clusters(KEYS.index("2025-01"))
    names, matrix, pairs = correlations({k: v for k, v in rests.items() if k in CRIMES})
    result["correlation"] = {"names": names, "matrix": matrix, "pairs": pairs[:20]}

    shares = {}
    for y in range(2021, 2027):
        pick = (YEAR == y) & (MONTH < 12)
        units = CUBE[pick][:, :, COL["total_cases"]].sum(0)
        shares[y] = (units / units.sum()).round(4).tolist()
    result["unit_share"] = shares
    unit_change = []
    for u, unit in enumerate(UNITS):
        a = CUBE[(YEAR == 2023) & (MONTH < 12), u].sum(0)
        b = CUBE[(YEAR == 2026) & (MONTH < 12), u].sum(0)
        unit_change.append({"unit": unit, "before": int(a[16]), "after": int(b[16]),
                            "recovery": int(b[15] - a[15]), "other": int((b[16] - b[15]) - (a[16] - a[15]))})
    result["unit_change"] = unit_change

    result["forecast"] = {n: forecast(n) for n in
                          ("total_cases", "narcotics", "woman_child_repression", "theft", "robbery",
                           "murder", "kidnapping", "burglary")}
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "analysis.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    return result


if __name__ == "__main__":
    main()
    print("analysis.json written")
