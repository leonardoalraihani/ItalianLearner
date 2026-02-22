from django.contrib import admin
from .models import VocabularyPair, ReadingStory, ReadingQuestion, GrammarExercise


@admin.register(VocabularyPair)
class VocabularyPairAdmin(admin.ModelAdmin):
    list_display = ('italian', 'dutch', 'created_at')
    search_fields = ('italian', 'dutch')
    list_filter = ('created_at',)


@admin.register(ReadingStory)
class ReadingStoryAdmin(admin.ModelAdmin):
    list_display = ('title', 'level', 'created_at')
    search_fields = ('title',)
    list_filter = ('level', 'created_at')


@admin.register(ReadingQuestion)
class ReadingQuestionAdmin(admin.ModelAdmin):
    list_display = ('question', 'story', 'order')
    list_filter = ('story', 'order')
    search_fields = ('question',)


@admin.register(GrammarExercise)
class GrammarExerciseAdmin(admin.ModelAdmin):
    list_display = ('verb', 'tense', 'prompt', 'created_at')
    search_fields = ('verb', 'tense', 'prompt')
    list_filter = ('verb', 'tense', 'created_at')
