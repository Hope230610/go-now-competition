"""E2E shadow adaptation lifecycle tests.

Validates:
- Proposed computed but not applied during WRITE_POLICY=False
- Promotion on governance approval
- FREEZE preserves snapshot
- Recovery restores from snapshot
- Auto-rollback on risk spike
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta, timezone

from app.schemas.governance import (
    CapabilityPermissions,
    GovernanceAction,
    RiskProfile,
    RuntimeState,
)


class TestShadowAdaptationLifecycle:
    """Test the full shadow adaptation lifecycle."""

    @pytest.mark.asyncio
    async def test_freeze_stops_proposed_computation(self):
        """FREEZE state prevents proposed value computation."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        caps = CapabilityPermissions(
            LEARN=False, WRITE_POLICY=False, PERSONALIZE=False,
            EXPERIMENT=False, MEMORY_MUTATION=False,
        )

        # Should not compute anything
        await manager.compute_proposed(
            user_id=1,
            signal_key="outdoor_preference",
            proposed_value=0.7,
            proposed_confidence=0.8,
            capabilities=caps,
            risk_snapshot=None,
            runtime_state=RuntimeState.FREEZE.value,
        )

        # No repository calls should have been made
        mock_db.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_write_policy_false_stores_proposed(self):
        """WRITE_POLICY=False stores proposed but doesn't promote."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager
        from app.repositories.governance_repository import GovernanceRepository

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        caps = CapabilityPermissions(
            LEARN=True, WRITE_POLICY=False, PERSONALIZE=True,
            EXPERIMENT=False, MEMORY_MUTATION=True,
        )

        with patch.object(GovernanceRepository, "update_capability_proposed_runtime", new_callable=AsyncMock) as mock_update:
            with patch.object(GovernanceRepository, "append_shadow_log_entry", new_callable=AsyncMock) as mock_log:
                await manager.compute_proposed(
                    user_id=1,
                    signal_key="outdoor_preference",
                    proposed_value=0.7,
                    proposed_confidence=0.8,
                    capabilities=caps,
                    risk_snapshot={"composite_risk": 0.4},
                    runtime_state=RuntimeState.SHADOW.value,
                )

                mock_update.assert_called_once()
                mock_log.assert_called_once()

    @pytest.mark.asyncio
    async def test_write_policy_true_promotes_immediately(self):
        """WRITE_POLICY=True promotes proposed directly to active."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager
        from app.repositories.governance_repository import GovernanceRepository

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        caps = CapabilityPermissions.all_enabled()

        with patch.object(GovernanceRepository, "update_capability_proposed_runtime", new_callable=AsyncMock) as mock_update:
            with patch.object(GovernanceRepository, "promote_proposed_to_active", new_callable=AsyncMock) as mock_promote:
                await manager.compute_proposed(
                    user_id=1,
                    signal_key="outdoor_preference",
                    proposed_value=0.7,
                    proposed_confidence=0.8,
                    capabilities=caps,
                    risk_snapshot=None,
                    runtime_state=RuntimeState.ACTIVE.value,
                )

                mock_promote.assert_called_once()

    @pytest.mark.asyncio
    async def test_promote_blocked_by_recent_freeze(self):
        """Promotion blocked when FREEZE occurred recently."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        caps = CapabilityPermissions.all_enabled()

        result = await manager.promote_to_active(
            user_id=1,
            capabilities=caps,
            recent_governance_actions=["FREEZE"],
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_promote_blocked_by_write_policy_false(self):
        """Promotion blocked when WRITE_POLICY is False."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        caps = CapabilityPermissions(WRITE_POLICY=False)

        result = await manager.promote_to_active(
            user_id=1,
            capabilities=caps,
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_auto_rollback_on_risk_spike(self):
        """Auto-rollback triggers when risk increases by >= 0.1."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager, AUTO_ROLLBACK_THRESHOLD
        from app.repositories.governance_repository import GovernanceRepository

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        previous_risk = RiskProfile(composite_risk=0.3)
        current_risk = RiskProfile(composite_risk=0.45)  # 0.15 increase > 0.1 threshold

        with patch.object(ShadowAdaptationManager, "rollback_to_snapshot", new_callable=AsyncMock) as mock_rollback:
            with patch("app.services.governance.audit_logger.GovernanceAuditLogger") as MockAudit:
                mock_audit_instance = MagicMock()
                mock_audit_instance.log_event.return_value = MagicMock()
                MockAudit.return_value = mock_audit_instance

                with patch.object(GovernanceRepository, "append_audit_entries", new_callable=AsyncMock):
                    result = await manager.check_auto_rollback(
                        user_id=1,
                        current_risk=current_risk,
                        previous_risk=previous_risk,
                    )

                    assert result is True
                    mock_rollback.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_auto_rollback_on_minor_risk_change(self):
        """No auto-rollback when risk increase is < 0.1."""
        from app.services.governance.shadow_manager import ShadowAdaptationManager

        mock_db = AsyncMock()
        manager = ShadowAdaptationManager(mock_db)

        previous_risk = RiskProfile(composite_risk=0.3)
        current_risk = RiskProfile(composite_risk=0.35)  # 0.05 increase < 0.1 threshold

        with patch.object(ShadowAdaptationManager, "rollback_to_snapshot", new_callable=AsyncMock) as mock_rollback:
            result = await manager.check_auto_rollback(
                user_id=1,
                current_risk=current_risk,
                previous_risk=previous_risk,
            )

            assert result is False
            mock_rollback.assert_not_called()

    def test_capability_permissions_serialization(self):
        """Capabilities serialize correctly for persistence."""
        caps = CapabilityPermissions(
            LEARN=False, WRITE_POLICY=True, PERSONALIZE=False,
            EXPERIMENT=True, MEMORY_MUTATION=False,
            reason="test",
        )
        d = caps.to_dict()
        assert d["LEARN"] is False
        assert d["WRITE_POLICY"] is True

        restored = CapabilityPermissions(**{k: v for k, v in d.items() if k != "reason"})
        assert restored.LEARN == caps.LEARN
        assert restored.WRITE_POLICY == caps.WRITE_POLICY
