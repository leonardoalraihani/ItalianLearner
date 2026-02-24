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
        from deep_translator import GoogleTranslator
        
        prisma_dutch_words = ['Kunt', 'Tramhalte']
        translator = GoogleTranslator(source='nl', target='it')

        for dutch_word in prisma_dutch_words:
            try:
                # Translate Dutch to Italian
                italian_word = translator.translate(dutch_word).strip()
                
                # Check if word pair already exists
                word = VocabularyPair.objects.filter(
                    dutch=dutch_word
                ).first()
                
                if word:
                    # Update existing word
                    word.italian = italian_word
                    word.section = prisma_section
                    word.save()
                    self.stdout.write(self.style.SUCCESS(f'Updated word: {italian_word} → {dutch_word} in Prisma section'))
                else:
                    # Create new word
                    word = VocabularyPair.objects.create(
                        italian=italian_word,
                        dutch=dutch_word,
                        section=prisma_section
                    )
                    self.stdout.write(self.style.SUCCESS(f'Created word: {italian_word} → {dutch_word} in Prisma section'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Failed to translate {dutch_word}: {str(e)}'))

        self.stdout.write(self.style.SUCCESS('Section setup complete!'))
