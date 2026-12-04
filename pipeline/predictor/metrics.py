"""Scoring rules. Log loss and Brier are primary; accuracy is reported but never the headline."""
import numpy as np

EPS = 1e-12


def implied(prices) -> np.ndarray:
    """Bookmaker prices -> probabilities with the margin removed proportionally."""
    inv = 1.0 / np.asarray(prices, dtype=float)
    return inv / inv.sum(axis=-1, keepdims=True)


def _as_multi(p, y):
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=int)
    if p.ndim == 1:  # binary: P(yes) -> [P(no), P(yes)]
        p = np.stack([1 - p, p], axis=1)
    return np.clip(p, EPS, 1), y


def log_loss(p, y) -> float:
    p, y = _as_multi(p, y)
    return float(-np.mean(np.log(p[np.arange(len(y)), y])))


def brier(p, y) -> float:
    p, y = _as_multi(p, y)
    onehot = np.eye(p.shape[1])[y]
    if p.shape[1] == 2:  # conventional binary Brier: (p - y)^2 on the "yes" side
        return float(np.mean((p[:, 1] - y) ** 2))
    return float(np.mean(np.sum((p - onehot) ** 2, axis=1)))


def rps(p, y) -> float:
    """Ranked probability score for ordered outcomes (home, draw, away)."""
    p, y = _as_multi(p, y)
    onehot = np.eye(p.shape[1])[y]
    cum = np.cumsum(p, axis=1)[:, :-1] - np.cumsum(onehot, axis=1)[:, :-1]
    return float(np.mean(np.sum(cum ** 2, axis=1) / (p.shape[1] - 1)))


def accuracy(p, y) -> float:
    p, y = _as_multi(p, y)
    return float(np.mean(p.argmax(axis=1) == y))


def calibration(p, y, bins: int = 10) -> list[dict]:
    """Predicted vs observed frequency in equal-width buckets. For 1x2 pass one outcome's column."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    out = []
    for b in range(bins):
        m = idx == b
        if m.sum():
            out.append({"lo": float(edges[b]), "hi": float(edges[b + 1]), "n": int(m.sum()),
                        "predicted": float(p[m].mean()), "observed": float(y[m].mean())})
    return out


def summary(p, y) -> dict:
    p_arr = np.asarray(p, dtype=float)
    out = {"n": int(len(y)), "log_loss": log_loss(p, y), "brier": brier(p, y), "accuracy": accuracy(p, y)}
    if p_arr.ndim == 2:
        out["rps"] = rps(p, y)
    return out
