from django.db import models


class DemandPrediction(models.Model):
    blood_group = models.CharField(max_length=3)
    week_start = models.DateField()
    predicted_units = models.FloatField(null=True, blank=True)
    insufficient_data = models.BooleanField(default=False)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "demand_predictions"
        constraints = [models.UniqueConstraint(fields=["blood_group", "week_start"], name="unique_group_prediction_week")]
        ordering = ["week_start", "blood_group"]
