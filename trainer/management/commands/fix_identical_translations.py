from django.core.management.base import BaseCommand
from django.db.models import F

from trainer.models import VocabularyPair
from trainer.translation import resolve_vocabulary_pair


class Command(BaseCommand):
    help = (
        "Re-resolve vocabulary pairs where Dutch and Italian are identical "
        "(often Italian pasted into the Dutch word adder)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would change without writing to the database.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        identical = VocabularyPair.objects.filter(dutch=F("italian")).order_by("id")
        total = identical.count()
        updated = 0
        unchanged = 0
        failed = 0

        self.stdout.write(f"Found {total} identical Dutch/Italian pairs")

        for pair in identical:
            try:
                resolved = resolve_vocabulary_pair(pair.dutch)
            except Exception as exc:
                failed += 1
                self.stdout.write(
                    self.style.ERROR(f"[{pair.id}] {pair.dutch!r} failed: {exc}")
                )
                continue

            if (
                resolved.dutch == pair.dutch
                and resolved.italian == pair.italian
            ):
                unchanged += 1
                self.stdout.write(
                    f"[{pair.id}] cognate kept: {pair.dutch!r} → {pair.italian!r}"
                )
                continue

            self.stdout.write(
                self.style.WARNING(
                    f"[{pair.id}] {pair.dutch!r} → {pair.italian!r}  =>  "
                    f"{resolved.dutch!r} → {resolved.italian!r}"
                )
            )

            if dry_run:
                updated += 1
                continue

            # Avoid unique_together conflicts if the corrected pair already exists.
            conflict = (
                VocabularyPair.objects.filter(
                    dutch=resolved.dutch,
                    italian=resolved.italian,
                )
                .exclude(pk=pair.pk)
                .first()
            )
            if conflict:
                pair.delete()
                self.stdout.write(
                    self.style.NOTICE(
                        f"[{pair.id}] deleted duplicate; kept existing id={conflict.id}"
                    )
                )
            else:
                pair.dutch = resolved.dutch
                pair.italian = resolved.italian
                pair.save(update_fields=["dutch", "italian"])
            updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. updated={updated} unchanged={unchanged} failed={failed} dry_run={dry_run}"
            )
        )
