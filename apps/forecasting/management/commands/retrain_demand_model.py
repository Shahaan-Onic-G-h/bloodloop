from django.core.management.base import BaseCommand
from apps.forecasting.services import retrain_forecasts


class Command(BaseCommand):
    help = "Retrain weekly bank/group/component forecasts and compare them with a mean baseline."

    def add_arguments(self, parser):
        parser.add_argument("--include-demo", action="store_true", help="Include clearly flagged demo matches in training.")

    def handle(self, *args, **options):
        results = retrain_forecasts(include_demo=options["include_demo"])
        for segment, result in results.items():
            state = f"trained on {result['weeks']} weeks" if result["sufficient"] else f"insufficient data ({result['weeks']}/8 weeks)"
            comparison = f"; model MAE {result['model_mae']:.2f} vs baseline MAE {result['baseline_mae']:.2f}" if result["sufficient"] else ""
            source = "; includes fictional demo records" if result["includes_demo"] else "; excludes demo records"
            self.stdout.write(f"{result['bank']} · {result['group']} · {result['component']}: {state}{comparison}{source}")
