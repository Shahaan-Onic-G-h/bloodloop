from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from django.utils import timezone
from django.db.models import Count

from apps.bloodbanks.models import BloodBank
from apps.blood_requests.models import RequestMatch
from apps.compatibility.rules import compatible
from apps.forecasting.models import DemandPrediction
from apps.inventory.choices import BloodGroup, Component, Status
from apps.inventory.models import BloodUnit

ROAD_SPEED_KMH = 40
TRANSPORT_COST_PER_KM = 15.0
TRANSFER_BUFFER_DAYS = 1


def distance_km(a_lat, a_lon, b_lat, b_lon):
    p1, p2 = radians(float(a_lat)), radians(float(b_lat))
    dlat, dlon = p2 - p1, radians(float(b_lon) - float(a_lon))
    h = sin(dlat / 2) ** 2 + cos(p1) * cos(p2) * sin(dlon / 2) ** 2
    return 6371 * 2 * asin(sqrt(h))


def _segment_demand(bank, group, component, window_days=28, include_demo=False):
    today = timezone.localdate()
    forecasts = DemandPrediction.objects.filter(bank=bank, blood_group=group, component=component,
        week_start__gte=today, week_start__lt=today + timedelta(days=window_days), uses_demo_data=include_demo).exclude(predicted_units__isnull=True)
    values = list(forecasts.values_list("predicted_units", flat=True))
    if values:
        return sum(values) * window_days / max(7, len(values) * 7), "model forecast"
    # A historical, explicitly measured baseline from matched units. Do not
    # report a synthetic forecast when no matching request history exists.
    start = today - timedelta(days=84)
    if include_demo:
        from apps.blood_requests.models import BloodRequest
        requests = BloodRequest.objects.filter(is_demo=True, hospital__is_demo=True,
            hospital__city=bank.city, blood_group=group, component=component,
            notes="Historical simulation demand record; no live patient or stock movement.",
            created_at__date__gte=start)
        if requests.exists():
            weekly_rate = sum(requests.values_list("units_requested", flat=True)) / 12
            return weekly_rate * window_days / 7, "flagged simulation request history"
        return None, "insufficient history"
    matches = RequestMatch.objects.filter(bank=bank, request__blood_group=group,
        request__component=component, request__created_at__date__gte=start, is_demo=include_demo, request__is_demo=include_demo)
    weekly_rate = matches.count() / 12
    if matches.exists():
        return weekly_rate * window_days / 7, "matched history baseline"
    return None, "insufficient history"


def expiry_risk(units, today=None, include_demo=False):
    """Score available units 0-100 using remaining shelf life, FEFO and demand."""
    today = today or timezone.localdate()
    rows = list(units.select_related("bank").filter(is_demo=include_demo, bank__is_demo=include_demo, status=Status.AVAILABLE, expiry_date__gte=today)
        .order_by("bank_id", "blood_group", "component", "expiry_date", "pk"))
    ranks = {}
    totals = {}
    unit_positions = {}
    for unit in rows:
        key = (unit.bank_id, unit.blood_group, unit.component)
        ranks[key] = ranks.get(key, 0) + 1
        totals[key] = totals.get(key, 0) + 1
        unit_positions[unit.pk] = ranks[key]
    results = []
    for unit in rows:
        key = (unit.bank_id, unit.blood_group, unit.component)
        days_left = max(0, (unit.expiry_date - today).days)
        demand, source = _segment_demand(unit.bank, unit.blood_group, unit.component, include_demo=include_demo)
        position = unit_positions[unit.pk]
        remaining = totals[key] - position + 1
        if demand is None:
            risk = min(100, max(0, 100 - days_left * 3))
            evidence = "No segment demand history; shelf-life-only advisory score."
        else:
            daily = demand / 28
            projected_before_expiry = daily * days_left
            oversupply = max(0, remaining - projected_before_expiry)
            oversupply_ratio = oversupply / max(1, remaining)
            shelf_pressure = max(0, 1 - days_left / 35)
            risk = round(100 * min(1, 0.6 * shelf_pressure + 0.4 * oversupply_ratio))
            evidence = f"FEFO position {position} of {totals[key]}; projected demand {projected_before_expiry:.1f} units before expiry."
        results.append({"unit": unit, "risk": int(risk), "days_left": days_left,
            "fefo_position": position, "fefo_total": totals[key], "demand_source": source, "evidence": evidence})
    return sorted(results, key=lambda row: (row["unit"].bank_id, row["unit"].blood_group,
        row["unit"].component, row["fefo_position"]))


def redistribution_recommendations(include_demo=False):
    """Read-only proposals; banks must create/approve transfers themselves."""
    today = timezone.localdate()
    banks = list(BloodBank.objects.filter(is_demo=include_demo, user__is_demo=include_demo, user__is_verified=True, user__is_active=True).select_related("user"))
    stock = {}
    stock_rows = (BloodUnit.objects.filter(is_demo=include_demo, status=Status.AVAILABLE, expiry_date__gte=today, bank__in=banks)
        .values("bank_id", "blood_group", "component").annotate(units=Count("pk")))
    for row in stock_rows:
        stock[(row["bank_id"], row["blood_group"], row["component"])] = row["units"]
    needs = {(b.pk, g, c): _segment_demand(b, g, c, include_demo=include_demo)[0] for b in banks for g in BloodGroup.values for c in Component.values}
    surplus, shortage = [], []
    for bank in banks:
        for group in BloodGroup.values:
            for component in Component.values:
                demand = needs[(bank.pk, group, component)]
                if demand is None:
                    continue
                amount = stock.get((bank.pk, group, component), 0)
                delta = amount - demand
                if delta >= 2:
                    surplus.append((bank, group, component, int(delta)))
                elif delta <= -1:
                    shortage.append((bank, group, component, int(abs(delta))))
    proposals = []
    for recipient, wanted_group, component, deficit in shortage:
        for donor, offered_group, offered_component, excess in surplus:
            if donor.pk == recipient.pk or offered_component != component:
                continue
            if not compatible(offered_group, wanted_group, component):
                continue
            if any(value is None for value in (donor.latitude, donor.longitude, recipient.latitude, recipient.longitude)):
                continue
            km = distance_km(donor.latitude, donor.longitude, recipient.latitude, recipient.longitude)
            travel = round(km / ROAD_SPEED_KMH * 60)
            travel_days = (travel + 1439) // 1440
            shelf_cutoff = today + timedelta(days=travel_days + TRANSFER_BUFFER_DAYS)
            eligible_units = donor.units.filter(is_demo=include_demo, status=Status.AVAILABLE, blood_group=offered_group,
                component=component, expiry_date__gte=shelf_cutoff)
            shelf = eligible_units.order_by("expiry_date").first()
            if shelf is None:
                continue
            quantity = min(deficit, excess, eligible_units.count())
            proposals.append({"from_bank": donor, "to_bank": recipient, "donor_group": offered_group,
                "recipient_group": wanted_group, "component": component, "units": quantity,
                "distance_km": round(km, 1), "travel_minutes": travel,
                "transport_cost": round(round(km, 1) * TRANSPORT_COST_PER_KM, 2),
                "expires": shelf.expiry_date, "remaining_shelf_days": (shelf.expiry_date - today).days,
                "compatibility_basis": "conservative planning rules"})
    return sorted(proposals, key=lambda p: (p["transport_cost"], p["expires"]))[:50]


def donation_camp_recommendations(include_demo=False):
    """Rank cities with modeled blood-group/component deficits."""
    today = timezone.localdate()
    banks = list(BloodBank.objects.filter(is_demo=include_demo, user__is_demo=include_demo, user__is_verified=True, user__is_active=True).exclude(city=""))
    grouped = {}
    for bank in banks:
        for group in BloodGroup.values:
            for component in Component.values:
                demand, source = _segment_demand(bank, group, component, include_demo=include_demo)
                if demand is None:
                    continue
                stock = bank.units.filter(is_demo=include_demo, status=Status.AVAILABLE, expiry_date__gte=today,
                    blood_group=group, component=component).count()
                deficit = max(0, int(round(demand - stock)))
                if deficit:
                    key = (bank.city, group, component)
                    item = grouped.setdefault(key, {"city": bank.city, "group": group, "component": component,
                        "deficit": 0, "banks": [], "evidence": source})
                    item["deficit"] += deficit
                    item["banks"].append(bank.name)
    return sorted(grouped.values(), key=lambda x: (-x["deficit"], x["city"], x["group"]))[:30]

