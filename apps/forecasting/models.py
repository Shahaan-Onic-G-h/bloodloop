from django.db import models


class DemandPrediction(models.Model):
    bank = models.ForeignKey("bloodbanks.BloodBank", null=True, blank=True, on_delete=models.CASCADE, related_name="demand_predictions")
    blood_group = models.CharField(max_length=3)
    component = models.CharField(max_length=20, default="rbc")
    week_start = models.DateField()
    predicted_units = models.FloatField(null=True, blank=True)
    baseline_units = models.FloatField(null=True, blank=True)
    model_mae = models.FloatField(null=True, blank=True)
    baseline_mae = models.FloatField(null=True, blank=True)
    uses_demo_data = models.BooleanField(default=False)
    insufficient_data = models.BooleanField(default=False)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "demand_predictions"
        constraints = [models.UniqueConstraint(fields=["bank", "blood_group", "component", "week_start"], name="unique_segment_prediction_week")]
        ordering = ["week_start", "blood_group"]
