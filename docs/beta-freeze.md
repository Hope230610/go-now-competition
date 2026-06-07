# Beta Freeze Policy

**Effective**: 2026-06-04
**Status**: ACTIVE

## Scope

Go Now enters Beta Validation phase. Feature development is frozen.

## Prohibited

- New pages or navigation tabs
- New recommendation strategies
- New prompt templates or prompt system changes
- New AI pipeline stages
- New external dependencies
- New database models or schema migrations

## Allowed

- Bug fixes (known issues from verification reports)
- Telemetry and metrics improvements
- Performance optimizations
- UX polish on existing features
- Data quality improvements

## Unfreeze Criteria

ALL of the following must be met:

1. **User data**: 100+ real users have generated behavior data
2. **Learning verified**: BehaviorAggregator correctly processes ARRIVED and ABANDONED signals (see behavior-learning-verification.md)
3. **Funnel baseline**: Recommendation→Arrival conversion rate has baseline data from /api/v1/metrics/beta
4. **Zero criticals**: No CRITICAL issues from verification reports

## Key Metrics to Monitor

| Metric | Target | Source |
|--------|--------|--------|
| Recommendation → Navigation | > 30% | /api/v1/metrics/beta |
| Navigation → Arrival | > 40% | /api/v1/metrics/beta |
| 7-day Return Rate | > 20% | /api/v1/metrics/beta |
| Abandonment Rate | < 50% | /api/v1/metrics/beta |

## Review Cadence

- Weekly review of beta funnel metrics
- Bi-weekly review of behavior learning effectiveness
- Monthly decision on unfreeze readiness
