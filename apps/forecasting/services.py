from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.blood_requests.models import RequestMatch
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import BloodGroup, Component
from .models import DemandPrediction


def _weekly_actuals(bank, group, component, include_demo=False):
    today = timezone.localdate()
    if include_demo:
        from apps.blood_requests.models import BloodRequest
        requests = BloodRequest.objects.filter(is_demo=True, hospital__is_demo=True,
            hospital__city=bank.city, blood_group=group, component=component,
            notes="Historical simulation demand record; no live patient or stock movement.")
        grouped = defaultdict(float)
        for created, units in requests.values_list("created_at", "units_requested"):
            start = timezone.localtime(created).date()
            week = start - timedelta(days=start.weekday())
            grouped[week] += float(units)
        if not grouped:
            return []
        first = min(grouped)
        last = today - timedelta(days=today.weekday())
        weeks, cursor = [], first
        while cursor <= last:
            weeks.append((cursor, grouped.get(cursor, 0.0)))
            cursor += timedelta(weeks=1)
        return weeks
    qs = RequestMatch.objects.filter(bank=bank, request__blood_group=group,
        request__component=component).exclude(status__in=["cancelled", "rejected", "damaged"])
    qs = qs.filter(is_demo=include_demo, request__is_demo=include_demo)
    grouped = defaultdict(float)
    for created, units in qs.values_list("request__created_at", "unit_id"):
        start = timezone.localtime(created).date()
        week = start - timedelta(days=start.weekday())
        grouped[week] += 1.0
    if not grouped:
        return []
    first = min(grouped)
    last = today - timedelta(days=today.weekday())
    weeks, cursor = [], first
    while cursor <= last:
        weeks.append((cursor, grouped.get(cursor, 0.0)))
        cursor += timedelta(weeks=1)
    return weeks


@transaction.atomic
def retrain_forecasts(include_demo=False):
    """Train per-bank/group/component models and compare with a mean baseline.

    Holdout MAE is measured on the latest 20% of weeks (minimum two weeks).
    Forecasts stay unavailable until at least eight weekly observations exist.
    """
    from sklearn.linear_model import LinearRegression
    import joblib

    today = timezone.localdate()
    model_dir = Path(settings.BASE_DIR) / "ml_models"
    model_dir.mkdir(exist_ok=True)
    summaries = {}
    bank_qs = BloodBank.objects.filter(is_demo=include_demo, user__is_demo=include_demo,
        user__is_verified=True, user__is_active=True)
    for bank in bank_qs:
        for group in BloodGroup.values:
            for component in Component.values:
                history = _weekly_actuals(bank, group, component, include_demo=include_demo)
                key = f"{bank.pk}:{group}:{component}"
                observed_weeks = sum(1 for _, value in history if value > 0)
                sufficient = observed_weeks >= 8
                model_mae = baseline_mae = None
                model = None
                if sufficient:
                    cut = max(6, int(len(history) * 0.8))
                    train, holdout = history[:cut], history[cut:]
                    if len(holdout) < 2:
                        train, holdout = history[:-2], history[-2:]
                    base_week = history[0][0]
                    x_train = [[(week - base_week).days // 7] for week, _ in train]
                    y_train = [value for _, value in train]
                    x_hold = [[(week - base_week).days // 7] for week, _ in holdout]
                    y_hold = [value for _, value in holdout]
                    evaluation_model = LinearRegression().fit(x_train, y_train)
                    hold_predictions = [max(0.0, float(value)) for value in evaluation_model.predict(x_hold)]
                    baseline = sum(y_train) / len(y_train) if y_train else 0.0
                    model_mae = sum(abs(a - b) for a, b in zip(y_hold, hold_predictions)) / len(y_hold)
                    baseline_mae = sum(abs(a - baseline) for a in y_hold) / len(y_hold)
                    x_all = [[(week - base_week).days // 7] for week, _ in history]
                    y_all = [value for _, value in history]
                    model = LinearRegression().fit(x_all, y_all)
                    slug = f"{bank.pk}_{group.replace('+','pos').replace('-','neg')}_{component}"
                    joblib.dump({"model": model, "bank_id": bank.pk, "blood_group": group,
                        "component": component, "trained_at": timezone.now().isoformat(),
                        "holdout_model_mae": model_mae, "holdout_baseline_mae": baseline_mae},
                        model_dir / f"demand_{slug}.joblib")
                last = history[-1][0] if history else today - timedelta(days=today.weekday())
                for offset in range(1, 5):
                    week_start = last + timedelta(weeks=offset)
                    prediction = max(0.0, float(model.predict([[(week_start - history[0][0]).days // 7]])[0])) if sufficient else None
                    baseline_prediction = sum(value for _, value in history) / len(history) if sufficient else None
                    DemandPrediction.objects.update_or_create(bank=bank, blood_group=group,
                        component=component, week_start=week_start,
                        defaults={"predicted_units": prediction, "baseline_units": baseline_prediction,
                            "model_mae": model_mae, "baseline_mae": baseline_mae,
                            "uses_demo_data": include_demo,
                            "insufficient_data": not sufficient})
                summaries[key] = {"bank": bank.name, "group": group, "component": component,
                    "sufficient": sufficient, "weeks": observed_weeks, "model_mae": model_mae,
                    "baseline_mae": baseline_mae, "includes_demo": include_demo}
    return summaries
