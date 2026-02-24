from django.db import models


class Section(models.Model):
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = "Sections"

    def __str__(self):
        return self.name


class VocabularyPair(models.Model):
    italian = models.CharField(max_length=255)
    dutch = models.CharField(max_length=255)
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='vocabulary_pairs', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('italian', 'dutch')
        verbose_name_plural = "Vocabulary Pairs"

    def __str__(self):
        return f"{self.italian} → {self.dutch}"


class ReadingStory(models.Model):
    LEVEL_CHOICES = [
        ('B1', 'B1'),
        ('B2', 'B2'),
    ]
    
    title = models.CharField(max_length=255)
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Reading Stories"

    def __str__(self):
        return f"{self.title} ({self.level})"


class ReadingQuestion(models.Model):
    story = models.ForeignKey(ReadingStory, on_delete=models.CASCADE, related_name='questions')
    question = models.TextField()
    options = models.JSONField()  # List of options
    answer = models.CharField(max_length=255)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"Q{self.order} - {self.story.title}"


class GrammarExercise(models.Model):
    prompt = models.TextField()
    verb = models.CharField(max_length=100)
    tense = models.CharField(max_length=50)
    options = models.JSONField()  # List of options
    answer = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.verb} ({self.tense})"
