from django.core.management.base import BaseCommand
from apps.forecasting.services import retrain_forecasts


class Command(BaseCommand):
    help = "Retrain weekly blood-group demand models from recorded blood requests."

    def handle(self, *args, **options):
        results = retrain_forecasts()
        for group, result in results.items():
            state = f"trained on {result['weeks']} weeks" if result["sufficient"] else f"insufficient data ({result['weeks']}/8 weeks)"
            self.stdout.write(f"{group}: {state}")
