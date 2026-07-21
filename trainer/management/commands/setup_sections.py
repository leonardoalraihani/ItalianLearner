from django.core.management.base import BaseCommand
from trainer.models import Section, VocabularyPair


class Command(BaseCommand):
    help = 'Setup sections and assign words'

    def handle(self, *args, **options):
        # Create sections
        base_section, created = Section.objects.get_or_create(name='Base')
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created section: Base'))
        else:
            self.stdout.write(f'Section already exists: Base')
            
        prisma_section, created = Section.objects.get_or_create(name='Prisma')
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created section: Prisma'))
        else:
            self.stdout.write(f'Section already exists: Prisma')

        # Assign all existing words without a section to Base
        words_without_section = VocabularyPair.objects.filter(section__isnull=True)
        count = words_without_section.count()
        words_without_section.update(section=base_section)
        self.stdout.write(self.style.SUCCESS(f'Assigned {count} words to Base section'))

        # Add Prisma words with proper translation
        from trainer.translation import resolve_vocabulary_pair

        prisma_dutch_words = ['Kunt', 'Tramhalte']

        for dutch_word in prisma_dutch_words:
            try:
                resolved = resolve_vocabulary_pair(dutch_word)

                word = VocabularyPair.objects.filter(
                    dutch=resolved.dutch
                ).first()

                if word:
                    word.italian = resolved.italian
                    word.section = prisma_section
                    word.save()
                    self.stdout.write(self.style.SUCCESS(
                        f'Updated word: {resolved.italian} → {resolved.dutch} in Prisma section'
                    ))
                else:
                    VocabularyPair.objects.create(
                        italian=resolved.italian,
                        dutch=resolved.dutch,
                        section=prisma_section,
                    )
                    self.stdout.write(self.style.SUCCESS(
                        f'Created word: {resolved.italian} → {resolved.dutch} in Prisma section'
                    ))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Failed to translate {dutch_word}: {str(e)}'))

        self.stdout.write(self.style.SUCCESS('Section setup complete!'))
