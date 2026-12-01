from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.inventory.choices import BloodGroup
from apps.blood_requests.models import BloodRequest
from .models import DemandPrediction


@transaction.atomic
def retrain_forecasts():
    from sklearn.linear_model import LinearRegression
    import joblib
    today = timezone.localdate()
    model_dir = Path(settings.BASE_DIR) / "ml_models"
    model_dir.mkdir(exist_ok=True)
    summaries = {}
    for group in BloodGroup.values:
        weekly = {}
        for created, units in BloodRequest.objects.filter(blood_group=group).values_list("created_at", "units_requested"):
            day = timezone.localtime(created).date()
            start = day - timedelta(days=day.weekday())
            weekly[start] = weekly.get(start, 0) + units
        history = sorted(weekly.items())
        if len(history) < 8:
            sufficient = False
            model = None
        else:
            base = history[0][0]
            x = [[(week - base).days // 7] for week, _ in history]
            y = [demand for _, demand in history]
            model = LinearRegression().fit(x, y)
            joblib.dump({"model": model, "blood_group": group, "history_start": base.isoformat(),
                         "history_weeks": len(history), "trained_at": timezone.now().isoformat()}, model_dir / f"demand_{group.replace('+','pos').replace('-','neg')}.joblib")
            sufficient = True
        last = history[-1][0] if history else today - timedelta(days=today.weekday())
        for offset in range(1, 5):
            week_start = last + timedelta(weeks=offset)
            if sufficient:
                index = (week_start - history[0][0]).days // 7
                forecast = max(0.0, float(model.predict([[index]])[0]))
            else:
                forecast = None
            DemandPrediction.objects.update_or_create(blood_group=group, week_start=week_start,
                defaults={"predicted_units": forecast, "insufficient_data": not sufficient})
        summaries[group] = {"sufficient": sufficient, "weeks": len(history)}
    return summaries
