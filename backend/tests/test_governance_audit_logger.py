"""Unit tests for GovernanceAuditLogger — audit event creation."""

import pytest

from app.schemas.governance import EVENT_TYPE_TAXONOMY
from app.services.governance.audit_logger import GovernanceAuditLogger


@pytest.fixture
def logger():
    return GovernanceAuditLogger()


class TestEventCreation:
    def test_valid_event_type(self, logger):
        entry = logger.log_event(
            user_id=1,
            event_type="risk_scored",
            event_payload={"composite_risk": 0.3},
        )
        assert entry.event_type == "risk_scored"
        assert entry.user_id == 1
        assert entry.event_payload == {"composite_risk": 0.3}

    def test_all_event_types_accepted(self, logger):
        for event_type in EVENT_TYPE_TAXONOMY:
            entry = logger.log_event(
                user_id=1,
                event_type=event_type,
                event_payload={"test": True},
            )
            assert entry.event_type == event_type

    def test_unknown_event_type_rejected(self, logger):
        with pytest.raises(ValueError, match="Unknown event_type"):
            logger.log_event(
                user_id=1,
                event_type="weight_adjusted",
                event_payload={},
            )

    def test_risk_snapshot_included(self, logger):
        entry = logger.log_event(
            user_id=1,
            event_type="reward_accepted",
            event_payload={"decision": "ACCEPT"},
            risk_snapshot={"composite_risk": 0.2},
        )
        assert entry.risk_snapshot == {"composite_risk": 0.2}

    def test_decision_trace_included(self, logger):
        entry = logger.log_event(
            user_id=1,
            event_type="reward_rejected",
            event_payload={"decision": "REJECT"},
            decision_trace={"path": ["scorer", "validator"]},
        )
        assert entry.decision_trace == {"path": ["scorer", "validator"]}
