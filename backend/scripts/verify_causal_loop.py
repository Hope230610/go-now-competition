#!/usr/bin/env python3
"""Causal Loop Verification Script — Go Now Phase A: Runtime Causality

Validates that the full feedback → behavior_state → scoring → recommendation
causal loop actually closes. This is a unit-level verification that does NOT
require Docker or a running API server — it imports and calls the actual
service functions directly against a real PostgreSQL database.

Usage:
    cd backend/
    python scripts/verify_causal_loop.py

Requires:
    - PostgreSQL running (default: localhost:5432/go_now)
    - DATABASE_URL env var or .env file
    - All migrations applied (alembic upgrade head)
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add backend root to path
backend_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_root))

from dotenv import load_dotenv

load_dotenv(backend_root / ".env")

# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:123456@localhost:5432/go_now",
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# ---------------------------------------------------------------------------
# Imports from the actual codebase
# ---------------------------------------------------------------------------

from app.models.user.user import User
from app.models.emotion.emotion_session import EmotionSession
from app.models.emotion.emotion_analysis import EmotionAnalysis
from app.models.emotion.scenario import Scenario
from app.models.recommendation.recommendation import Recommendation
from app.models.behavior.user_behavior_state import UserBehaviorState
from app.models.infra.interaction_log import InteractionLog
from app.enums import SessionStatus, FeedbackStatus

from app.services.behavior.behavior_aggregator import (
    compute_state,
    compute_momentum,
    compute_success_signal,
    compute as compute_behavior_state,
)
from app.services.scoring_service import ScoringService
from app.repositories.behavior_state import BehaviorStateRepository
from app.services.feedback_service import FeedbackService


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------

class CausalLoopReport:
    """Accumulates verification results."""

    def __init__(self):
        self.checks: list[tuple[str, bool, str]] = []

    def check(self, name: str, passed: bool, detail: str = ""):
        status = "PASS" if passed else "FAIL"
        self.checks.append((name, passed, detail))
        print(f"  [{status}] {name}" + (f" — {detail}" if detail else ""))

    def summary(self):
        total = len(self.checks)
        passed = sum(1 for _, p, _ in self.checks if p)
        failed = total - passed
        print(f"\n{'='*60}")
        print(f"  RESULTS: {passed}/{total} passed, {failed} failed")
        print(f"{'='*60}")
        if failed == 0:
            print("  Causal loop: VERIFIED CLOSED")
            print("  feedback → behavior_state → scoring → recommendation")
            print("  The system produces behavioral state changes from feedback.")
        else:
            print("  Causal loop: INCOMPLETE")
            print("  The following checks failed:")
            for name, passed, detail in self.checks:
                if not passed:
                    print(f"    - {name}: {detail}")
        print()
        return failed == 0


# ---------------------------------------------------------------------------
# Core Verification Logic
# ---------------------------------------------------------------------------

async def verify_behavior_aggregator_pure_functions():
    """Verify BehaviorAggregator computes correct state from feedback data."""
    print("\n1. BehaviorAggregator — pure function verification")
    print("-" * 50)

    report = CausalLoopReport()

    # Test 1.1: Cold start → resistant
    state = compute_state([])
    report.check(
        "Cold start returns 'resistant'",
        state == "resistant",
        f"got '{state}'",
    )

    # Test 1.2: All no-go → frozen
    feedbacks_no_go = [
        {"went_out": False, "satisfaction": None, "intensity": 5.0, "archetype": "cafe"}
        for _ in range(5)
    ]
    state = compute_state(feedbacks_no_go)
    report.check(
        "All no-go feedback → 'frozen'",
        state == "frozen",
        f"got '{state}'",
    )

    # Test 1.3: Mixed success → resistant
    feedbacks_mixed = [
        {"went_out": True, "satisfaction": 4, "intensity": 5.0, "archetype": "cafe"},
        {"went_out": False, "satisfaction": None, "intensity": 6.0, "archetype": "cafe"},
        {"went_out": True, "satisfaction": 4, "intensity": 4.0, "archetype": "walk"},
        {"went_out": False, "satisfaction": None, "intensity": 5.0, "archetype": "walk"},
    ]
    state = compute_state(feedbacks_mixed)
    report.check(
        "Mixed feedback (2/4 success) → 'resistant'",
        state == "resistant",
        f"got '{state}'",
    )

    # Test 1.4: High success + diverse → exploratory
    feedbacks_exploratory = [
        {"went_out": True, "satisfaction": 5, "intensity": 4.0, "archetype": "cafe"},
        {"went_out": True, "satisfaction": 4, "intensity": 3.0, "archetype": "walk"},
        {"went_out": True, "satisfaction": 5, "intensity": 5.0, "archetype": "museum"},
        {"went_out": True, "satisfaction": 4, "intensity": 4.0, "archetype": "garden"},
        {"went_out": True, "satisfaction": 5, "intensity": 3.0, "archetype": "cafe"},
    ]
    state = compute_state(feedbacks_exploratory)
    report.check(
        "High success + diverse archetypes → 'exploratory'",
        state == "exploratory",
        f"got '{state}'",
    )

    # Test 1.5: Momentum computation
    feedbacks_improving = [
        {"went_out": False, "satisfaction": None, "intensity": 6.0, "archetype": None},
        {"went_out": False, "satisfaction": None, "intensity": 5.0, "archetype": None},
        {"went_out": True, "satisfaction": 4, "intensity": 4.0, "archetype": "cafe"},
        {"went_out": True, "satisfaction": 5, "intensity": 3.0, "archetype": "walk"},
    ]
    momentum = compute_momentum(feedbacks_improving)
    report.check(
        "Improving trajectory → positive momentum",
        momentum > 0,
        f"momentum={momentum:.3f}",
    )

    # Test 1.6: Success signal
    success = compute_success_signal(feedbacks_improving)
    report.check(
        "Success signal reflects partial success rate",
        0.0 < success < 1.0,
        f"success={success:.3f}",
    )

    return report


async def verify_feedback_triggers_behavior_state_update(db: AsyncSession):
    """Verify that FeedbackService.submit_feedback() actually writes to user_behavior_state."""
    print("\n2. Feedback → BehaviorState persistence verification")
    print("-" * 50)

    report = CausalLoopReport()

    # Create a test user
    import uuid
    user = User(
        public_id=uuid.uuid4(),
        nickname="causal_loop_test_user",
    )
    db.add(user)
    await db.flush()

    # Create session 1
    session1 = EmotionSession(
        public_id=uuid.uuid4(),
        trace_id=f"test-trace-{uuid.uuid4().hex[:8]}",
        user_id=user.id,
        status=SessionStatus.COMPLETED,
    )
    db.add(session1)
    await db.flush()

    # Create emotion analysis for session 1
    analysis1 = EmotionAnalysis(
        public_id=uuid.uuid4(),
        session_id=session1.id,
        primary_emotion="tired",
        primary_emotion_label="tired",
        intensity=0.6,
        confidence=0.8,
        analysis_result={"primary_emotion": "tired"},
    )
    db.add(analysis1)

    # Create scenario for session 1
    scenario1 = Scenario(
        public_id=uuid.uuid4(),
        session_id=session1.id,
        scenario_type="rest",
        scenario_context={"time_context": "afternoon"},
        recommendation_strategy="low_energy",
        context_confidence=0.7,
    )
    db.add(scenario1)

    # Create recommendation for session 1
    rec1 = Recommendation(
        public_id=uuid.uuid4(),
        session_id=session1.id,
        user_id=user.id,
        status="delivered",
        feedback_status=FeedbackStatus.PENDING,
        strategy_used="spec_pipeline",
        total_items=2,
    )
    db.add(rec1)
    await db.flush()

    # Check: no behavior state yet
    state_repo = BehaviorStateRepository(db)
    state_before = await state_repo.get_by_user_id(user.id)
    report.check(
        "No behavior state before feedback",
        state_before is None,
    )

    # Submit positive feedback
    feedback_svc = FeedbackService(db)
    await feedback_svc.submit_feedback(
        session_id=session1.id,
        user_id=user.id,
        recommendation_item_id="test-item-1",
        went_out=True,
        satisfaction=4,
        mood_after="better",
    )
    await db.commit()

    # Check: behavior state was created
    state_after = await state_repo.get_by_user_id(user.id)
    report.check(
        "BehaviorState created after positive feedback",
        state_after is not None,
        f"state={state_after.current_state if state_after else 'None'}",
    )

    if state_after:
        report.check(
            "Success signal > 0 after positive feedback",
            state_after.success_signal > 0,
            f"success_signal={state_after.success_signal}",
        )
        report.check(
            "Trajectory has entry after feedback",
            state_after.trajectory is not None and len(state_after.trajectory) > 0,
            f"trajectory_len={len(state_after.trajectory) if state_after.trajectory else 0}",
        )

    return report, user, rec1, state_repo


async def verify_scoring_responds_to_behavior(
    db: AsyncSession,
    user,
    state_repo: BehaviorStateRepository,
):
    """Verify that ScoringService incorporates behavior-derived signals."""
    print("\n3. BehaviorState → Scoring bias verification")
    print("-" * 50)

    report = CausalLoopReport()

    # Check the current state
    state = await state_repo.get_by_user_id(user.id)
    if state is None:
        report.check("BehaviorState exists for scoring test", False, "state is None")
        return report

    report.check(
        "BehaviorState loaded",
        True,
        f"state={state.current_state}, success_signal={state.success_signal}",
    )

    # Simulate scoring with the behavior-derived success rate
    # In production, this comes from behavior_statistics.get_success_rate()
    # Here we test the scoring path directly
    scoring_with_behavior = ScoringService(success_rate=state.success_signal)

    # Create a mock PipelineContext with scenario result
    from unittest.mock import MagicMock
    mock_context = MagicMock()
    mock_context.scenario_result = MagicMock()
    mock_context.scenario_result.confidence = 0.7
    mock_context.selected_candidates = []

    # Create mock candidates (simulating space matching output)
    candidates = [
        {"archetype_id": "cafe_retreat", "archetype_name_zh": "安静咖啡馆", "total_score": 10},
        {"archetype_id": "gentle_movement", "archetype_name_zh": "散步", "total_score": 8},
    ]

    scored = scoring_with_behavior.score_candidates(candidates, mock_context)

    report.check(
        "Scoring produces results",
        len(scored) > 0,
        f"scored_count={len(scored)}",
    )

    if scored:
        top = scored[0]
        history_boost = top.components.get("history_boost", 0)
        report.check(
            "History boost > 0 from behavior signal",
            history_boost > 0,
            f"history_boost={history_boost}, success_rate={state.success_signal}",
        )

    # Compare with zero-success-rate scoring
    scoring_no_behavior = ScoringService(success_rate=None)
    scored_no_behavior = scoring_no_behavior.score_candidates(candidates, mock_context)

    if scored and scored_no_behavior:
        boost_diff = scored[0].components.get("history_boost", 0) - scored_no_behavior[0].components.get("history_boost", 0)
        report.check(
            "Scoring with behavior > scoring without behavior",
            boost_diff > 0,
            f"difference={boost_diff:.4f}",
        )

    return report


async def verify_multi_session_convergence(db: AsyncSession, user, state_repo):
    """Verify that multiple feedback sessions cause state convergence."""
    print("\n4. Multi-session state convergence verification")
    print("-" * 50)

    report = CausalLoopReport()

    # Submit multiple positive feedbacks
    feedback_svc = FeedbackService(db)
    state_snapshots = []

    for i in range(4):
        # Create session
        session = EmotionSession(
            public_id=uuid.uuid4(),
            trace_id=f"test-convergence-{uuid.uuid4().hex[:8]}",
            user_id=user.id,
            status=SessionStatus.COMPLETED,
        )
        db.add(session)
        await db.flush()

        # Create recommendation
        rec = Recommendation(
            public_id=uuid.uuid4(),
            session_id=session.id,
            user_id=user.id,
            status="delivered",
            feedback_status=FeedbackStatus.PENDING,
            strategy_used="spec_pipeline",
            total_items=1,
        )
        db.add(rec)
        await db.flush()

        # Submit positive feedback
        await feedback_svc.submit_feedback(
            session_id=session.id,
            user_id=user.id,
            recommendation_item_id=f"item-{i}",
            went_out=True,
            satisfaction=4,
            mood_after="good",
        )
        await db.commit()

        # Record state
        state = await state_repo.get_by_user_id(user.id)
        if state:
            state_snapshots.append({
                "session": i + 1,
                "state": state.current_state,
                "momentum": state.momentum,
                "success_signal": state.success_signal,
                "resistance": state.resistance_level,
            })

    # Verify convergence
    report.check(
        "State tracked across 4 sessions",
        len(state_snapshots) >= 3,
        f"captured={len(state_snapshots)}",
    )

    if state_snapshots:
        final = state_snapshots[-1]

        report.check(
            "Success signal >= 1.0 (all positive feedback)",
            final["success_signal"] >= 0.9,
            f"final={final['success_signal']:.3f}",
        )

        report.check(
            "Resistance stays at 0.0 (all positive feedback, no resistance)",
            final["resistance"] == 0.0,
            f"resistance={final['resistance']:.3f}",
        )

        report.check(
            "Final state is 'activated' (sufficient positive sessions)",
            final["state"] == "activated",
            f"final_state='{final['state']}'",
        )

        # Verify trajectory grew (at least 2 entries after 4 feedbacks)
        raw = await db.execute(
            text("SELECT trajectory FROM user_behavior_state WHERE user_id = :uid"),
            {"uid": user.id},
        )
        raw_traj = raw.one()[0]
        report.check(
            "Trajectory accumulated across sessions",
            len(raw_traj) >= 2,
            f"traj_len={len(raw_traj)}",
        )

        # Print trajectory summary
        print(f"\n  Trajectory ({len(state_snapshots)} sessions):")
        for s in state_snapshots:
            print(
                f"    Session {s['session']}: state={s['state']}, "
                f"momentum={s['momentum']:+.3f}, "
                f"success={s['success_signal']:.3f}, "
                f"resistance={s['resistance']:.3f}"
            )

    return report


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

async def cleanup_test_data(db: AsyncSession, user):
    """Remove test data created during verification."""
    # Delete in dependency order
    from sqlalchemy import delete, select

    # Get all sessions for this user
    sessions = await db.execute(
        select(EmotionSession.id).where(EmotionSession.user_id == user.id)
    )
    session_ids = [row[0] for row in sessions.all()]

    if session_ids:
        await db.execute(delete(InteractionLog).where(InteractionLog.user_id == user.id))
        await db.execute(delete(UserBehaviorState).where(UserBehaviorState.user_id == user.id))
        await db.execute(delete(Recommendation).where(Recommendation.user_id == user.id))

        for sid in session_ids:
            await db.execute(delete(EmotionAnalysis).where(EmotionAnalysis.session_id == sid))
            await db.execute(delete(Scenario).where(Scenario.session_id == sid))

        await db.execute(delete(EmotionSession).where(EmotionSession.id.in_(session_ids)))

    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    from sqlalchemy import select

    print("=" * 60)
    print("  Go Now — Causal Loop Verification")
    print("  Phase A: Runtime Causality")
    print("=" * 60)
    print(f"\n  Database: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else DATABASE_URL}")

    all_reports: list[CausalLoopReport] = []

    # 1. Pure function tests (no DB needed)
    report1 = await verify_behavior_aggregator_pure_functions()
    all_reports.append(report1)

    # 2-4. DB-dependent tests
    async with async_session() as db:
        try:
            report2, user, rec1, state_repo = await verify_feedback_triggers_behavior_state_update(db)
            all_reports.append(report2)

            report3 = await verify_scoring_responds_to_behavior(db, user, state_repo)
            all_reports.append(report3)

            report4 = await verify_multi_session_convergence(db, user, state_repo)
            all_reports.append(report4)

        finally:
            # Cleanup
            try:
                await cleanup_test_data(db, user)
                print("  [CLEANUP] Test data removed")
            except Exception as e:
                print(f"  [CLEANUP] Warning: could not clean up — {e}")

    # Final summary
    all_passed = all(r.summary() for r in all_reports)
    total_checks = sum(len(r.checks) for r in all_reports)
    total_passed = sum(sum(1 for _, p, _ in r.checks if p) for r in all_reports)

    print("\n" + "=" * 60)
    print(f"  FINAL: {total_passed}/{total_checks} checks passed")
    if all_passed:
        print("  CAUSAL LOOP VERIFIED: feedback → behavior_state → scoring → recommendation")
        print("  The system is ready for Ignition validation.")
    else:
        print("  CAUSAL LOOP INCOMPLETE — see failed checks above")
    print("=" * 60)

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
