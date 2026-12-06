from django.core.management.base import BaseCommand, CommandError

from apps.audit.services import verify_chain


class Command(BaseCommand):
    help = "Verify the append-only audit hash chain."

    def handle(self, *args, **options):
        result = verify_chain()
        if result["valid"]:
            self.stdout.write(self.style.SUCCESS(f"Audit chain valid: {result['checked']} record(s)."))
            return
        raise CommandError(f"Audit chain verification failed after {result['checked']} record(s): {result['reason']} (id={result['failed_id']}).")
