"""Conservative ABO/Rh planning rules; never a transfusion authorization."""

from apps.inventory.choices import BloodGroup, Component

_ABO = {group.value: group.value.rstrip("+-") for group in BloodGroup}
_RH = {group.value: group.value[-1] for group in BloodGroup}


def compatible(donor_group, recipient_group, component):
    """Return a conservative planning match for a donor unit and recipient group.

    Red cells use the published ABO/RhD compatibility matrix. Plasma uses
    conservative ABO compatibility with RhD ignored. Whole blood and platelets
    are exact-group only because additional clinical/product factors apply.
    """
    if donor_group not in _ABO or recipient_group not in _ABO or component not in Component.values:
        return False
    donor_abo, recipient_abo = _ABO[donor_group], _ABO[recipient_group]
    if component == Component.RBC:
        abo_ok = donor_abo == "O" or recipient_abo == "AB" or donor_abo == recipient_abo
        rh_ok = _RH[donor_group] == "-" or _RH[recipient_group] == "+"
        return abo_ok and rh_ok
    if component == Component.PLASMA:
        compatible_plasma = {"O": {"O"}, "A": {"O", "A"},
                             "B": {"O", "B"}, "AB": {"O", "A", "B", "AB"}}
        return recipient_abo in compatible_plasma[donor_abo]
    return donor_group == recipient_group

