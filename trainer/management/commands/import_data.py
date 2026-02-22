import json
from pathlib import Path

from django.core.management.base import BaseCommand

from trainer.models import VocabularyPair, ReadingStory, ReadingQuestion, GrammarExercise


class Command(BaseCommand):
    help = 'Imports vocabulary, reading stories, and grammar exercises from JSON/TXT files to PostgreSQL'

    def handle(self, *args, **options):
        self.import_vocabulary()
        self.import_reading_stories()
        self.import_grammar_exercises()
        self.stdout.write(self.style.SUCCESS('Successfully imported all data to PostgreSQL'))

    def import_vocabulary(self):
        """Import vocabulary pairs from vocab_data.txt"""
        vocab_file = Path(__file__).resolve().parent.parent.parent / 'vocab_data.txt'
        
        if not vocab_file.exists():
            self.stdout.write(self.style.WARNING(f'Vocab file not found: {vocab_file}'))
            return
        
        count = 0
        for raw_line in vocab_file.read_text(encoding='utf-8').splitlines():
            line = raw_line.strip()
            if not line:
                continue
            
            separator = ' – ' if ' – ' in line else ' - '
            if separator not in line:
                continue
            
            italian, dutch = (part.strip() for part in line.split(separator, maxsplit=1))
            if italian and dutch:
                obj, created = VocabularyPair.objects.get_or_create(
                    italian=italian,
                    dutch=dutch
                )
                if created:
                    count += 1
        
        self.stdout.write(self.style.SUCCESS(f'Imported {count} vocabulary pairs'))

    def import_reading_stories(self):
        """Import reading stories from reading_stories.json"""
        reading_file = Path(__file__).resolve().parent.parent.parent / 'reading_stories.json'
        
        if not reading_file.exists():
            self.stdout.write(self.style.WARNING(f'Reading file not found: {reading_file}'))
            return
        
        try:
            data = json.loads(reading_file.read_text(encoding='utf-8'))
            if not isinstance(data, list):
                self.stdout.write(self.style.WARNING('Reading stories file is not a list'))
                return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR('Invalid JSON in reading stories file'))
            return
        
        count = 0
        for story_data in data:
            story, created = ReadingStory.objects.get_or_create(
                title=story_data.get('title', 'Unknown'),
                defaults={
                    'level': story_data.get('level', 'B1'),
                    'text': story_data.get('text', ''),
                }
            )
            
            if created:
                count += 1
            
            # Import questions
            for idx, question_data in enumerate(story_data.get('questions', [])):
                ReadingQuestion.objects.get_or_create(
                    story=story,
                    question=question_data.get('question', ''),
                    defaults={
                        'options': question_data.get('options', []),
                        'answer': question_data.get('answer', ''),
                        'order': idx,
                    }
                )
        
        self.stdout.write(self.style.SUCCESS(f'Imported {count} reading stories'))

    def import_grammar_exercises(self):
        """Import grammar exercises (from views.py GRAMMAR_EXERCISES)"""
        # We'll import the grammar exercises that are hardcoded in views.py
        # For now, this is a placeholder that will import from a potential JSON file
        
        grammar_file = Path(__file__).resolve().parent.parent.parent / 'grammar_exercises.json'
        
        if not grammar_file.exists():
            self.stdout.write(self.style.WARNING(f'Grammar file not found: {grammar_file}. Grammar exercises will need to be added manually or hardcoded.'))
            return
        
        try:
            data = json.loads(grammar_file.read_text(encoding='utf-8'))
            if not isinstance(data, list):
                self.stdout.write(self.style.WARNING('Grammar file is not a list'))
                return
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR('Invalid JSON in grammar file'))
            return
        
        count = 0
        for exercise_data in data:
            obj, created = GrammarExercise.objects.get_or_create(
                prompt=exercise_data.get('prompt', ''),
                defaults={
                    'verb': exercise_data.get('verb', ''),
                    'tense': exercise_data.get('tense', ''),
                    'options': exercise_data.get('options', []),
                    'answer': exercise_data.get('answer', ''),
                }
            )
            if created:
                count += 1
        
        self.stdout.write(self.style.SUCCESS(f'Imported {count} grammar exercises'))
