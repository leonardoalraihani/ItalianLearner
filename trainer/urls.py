from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("word-adder", views.word_adder, name="word_adder"),
    path("api/question", views.question, name="question"),
    path("api/question/mc", views.multiple_choice_question, name="question_mc"),
    path("api/question/match", views.match_pairs, name="question_match"),
    path("api/question/listening", views.listening_challenge, name="question_listening"),
    path("api/reading", views.reading_exam, name="reading_exam"),
    path("api/grammar", views.grammar_exercise, name="grammar_exercise"),
    path("api/check", views.check_answer, name="check"),
    path("api/pronounce", views.pronounce, name="pronounce"),
    path("api/add-vocabulary", views.add_vocabulary, name="add_vocabulary"),
]
