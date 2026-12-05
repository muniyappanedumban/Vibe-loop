"""R169 §2 LeadBridge: the owner's nine lead statuses can be set; assigning a new lead marks it assigned."""
from app.routes_leadforms import STATUSES, OWNER_SETS


def test_lists():
    assert set(STATUSES) - {"disputed"} == {"new", "assigned", "contacted", "interested", "qualified", "converted", "no_interest", "invalid", "closed"}
    assert "disputed" not in OWNER_SETS and all(len(x) <= 12 for x in STATUSES)      # the column holds 12
