"""Statistical comparison utilities for AB testing."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class TTestResult:
    """Result of a paired t-test."""

    t_statistic: float
    p_value: float
    significant: bool
    ci_lower: float
    ci_upper: float


def paired_t_test(
    baseline: list[float],
    treatment: list[float],
    alpha: float = 0.05,
) -> TTestResult:
    """Perform a paired t-test on two sets of scores.

    Returns t-statistic, p-value, significance flag, and 95% CI of the mean difference.
    """
    n = len(baseline)
    if n != len(treatment) or n < 2:
        return TTestResult(0.0, 1.0, False, 0.0, 0.0)

    diffs = [t - b for b, t in zip(baseline, treatment)]
    mean_diff = sum(diffs) / n
    var_diff = sum((d - mean_diff) ** 2 for d in diffs) / (n - 1)
    se = math.sqrt(var_diff / n) if var_diff > 0 else 0.0

    t_stat = mean_diff / se if se > 0 else 0.0

    # Approximate p-value using normal distribution for large n
    # For small n, use conservative estimate
    if n >= 30:
        p_value = 2 * (1 - _normal_cdf(abs(t_stat)))
    else:
        # Conservative: use t-distribution approximation
        df = n - 1
        p_value = _t_dist_p_value(abs(t_stat), df)

    # 95% CI
    if n >= 30:
        z = 1.96
    else:
        z = _t_critical(df, alpha / 2)

    ci_lower = mean_diff - z * se
    ci_upper = mean_diff + z * se

    return TTestResult(
        t_statistic=round(t_stat, 4),
        p_value=round(p_value, 4),
        significant=p_value < alpha,
        ci_lower=round(ci_lower, 4),
        ci_upper=round(ci_upper, 4),
    )


def compute_win_tie_loss(
    baseline: list[float],
    treatment: list[float],
    tie_threshold: float = 0.01,
) -> dict[str, int]:
    """Count wins, ties, and losses for treatment vs baseline."""
    wins = ties = losses = 0
    for b, t in zip(baseline, treatment):
        diff = t - b
        if diff > tie_threshold:
            wins += 1
        elif diff < -tie_threshold:
            losses += 1
        else:
            ties += 1
    return {"wins": wins, "ties": ties, "losses": losses}


def _normal_cdf(x: float) -> float:
    """Approximate standard normal CDF."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _t_dist_p_value(t: float, df: int) -> float:
    """Very rough p-value approximation for t-distribution."""
    # For df >= 30, normal approximation is fine
    if df >= 30:
        return 2 * (1 - _normal_cdf(abs(t)))
    # For small df, be conservative
    x = df / (df + t * t)
    # Regularized incomplete beta approximation
    return min(1.0, x * (1 + 0.5 * t * t / df))


def _t_critical(df: int, alpha: float) -> float:
    """Very rough t-critical value approximation."""
    # Use normal approximation with correction
    z = 1.96 if alpha <= 0.025 else 1.645
    correction = 1 + 2 / (df + 1) if df > 0 else 2
    return z * correction
