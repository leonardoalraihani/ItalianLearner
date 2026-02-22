import json
import random
from pathlib import Path

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

VOCAB_FILE = Path(__file__).with_name("vocab_data.txt")
READING_FILE = Path(__file__).with_name("reading_stories.json")

# Lazy loading - don't import models at top level to avoid circular import
_VOCAB_CACHE = None
_READING_STORIES_CACHE = None
_GRAMMAR_EXERCISES_CACHE = None
_UNIQUE_VOCAB_CACHE = None


def _get_vocab():
    """Get vocabulary from database, fallback to file if database is empty"""
    global _VOCAB_CACHE
    
    if _VOCAB_CACHE is not None:
        return _VOCAB_CACHE
    
    try:
        from .models import VocabularyPair
        vocab_from_db = list(VocabularyPair.objects.all().values('italian', 'dutch'))
        if vocab_from_db:
            _VOCAB_CACHE = vocab_from_db
            return vocab_from_db
    except Exception:
        # Database might not exist yet during startup
        pass
    
    # Fallback to file if database is empty
    items = []
    if VOCAB_FILE.exists():
        for raw_line in VOCAB_FILE.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            separator = " – " if " – " in line else " - "
            if separator not in line:
                continue
            italian, dutch = (part.strip() for part in line.split(separator, maxsplit=1))
            if italian and dutch:
                items.append({"italian": italian, "dutch": dutch})
    
    _VOCAB_CACHE = items
    return items


def _get_reading_stories():
    """Get reading stories from database, fallback to file if database is empty"""
    global _READING_STORIES_CACHE
    
    if _READING_STORIES_CACHE is not None:
        return _READING_STORIES_CACHE
    
    try:
        from .models import ReadingStory
        stories_from_db = list(ReadingStory.objects.prefetch_related('questions').all())
        
        if stories_from_db:
            result = []
            for story in stories_from_db:
                questions = []
                for q in story.questions.all():
                    questions.append({
                        "question": q.question,
                        "options": q.options,
                        "answer": q.answer,
                    })
                result.append({
                    "title": story.title,
                    "level": story.level,
                    "text": story.text,
                    "questions": questions,
                })
            _READING_STORIES_CACHE = result
            return result
    except Exception:
        # Database might not exist yet during startup
        pass
    
    # Fallback to file if database is empty
    try:
        if READING_FILE.exists():
            data = json.loads(READING_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                _READING_STORIES_CACHE = data
                return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    
    _READING_STORIES_CACHE = []
    return []


def _get_grammar_exercises():
    """Get grammar exercises from database"""
    global _GRAMMAR_EXERCISES_CACHE
    
    if _GRAMMAR_EXERCISES_CACHE is not None:
        return _GRAMMAR_EXERCISES_CACHE
    
    try:
        from .models import GrammarExercise
        exercises = list(GrammarExercise.objects.all().values('prompt', 'options', 'answer', 'verb', 'tense'))
        _GRAMMAR_EXERCISES_CACHE = exercises if exercises else []
    except Exception:
        _GRAMMAR_EXERCISES_CACHE = []
    
    return _GRAMMAR_EXERCISES_CACHE


def get_vocab():
    """Public accessor for vocabulary"""
    return _get_vocab()


def get_reading_stories():
    """Public accessor for reading stories"""
    return _get_reading_stories()


def get_grammar_exercises():
    """Public accessor for grammar exercises"""
    return _get_grammar_exercises()


def _unique_vocab(items):
    seen = set()
    unique_items = []
    for entry in items:
        key = (entry["italian"], entry["dutch"])
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(entry)
    return unique_items


def get_unique_vocab():
    global _UNIQUE_VOCAB_CACHE
    if _UNIQUE_VOCAB_CACHE is not None:
        return _UNIQUE_VOCAB_CACHE
    _UNIQUE_VOCAB_CACHE = _unique_vocab(get_vocab())
    return _UNIQUE_VOCAB_CACHE


def _unique_vocab(items):
    seen = set()
    unique_items = []
    for entry in items:
        key = (entry["italian"], entry["dutch"])
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(entry)
    return unique_items


UNIQUE_VOCAB = None
_LAST_PROMPTS = {}
_LAST_READING_INDEX = None
_LAST_GRAMMAR_INDEX = None


def _random_prompt_item(mode, direction):
    key = f"{mode}:{direction}"
    previous = _LAST_PROMPTS.get(key)
    unique = get_unique_vocab()
    if len(unique) <= 1:
        item = unique[0] if unique else {}
    else:
        while True:
            item = random.choice(unique)
            if previous is None or item != previous:
                break
    _LAST_PROMPTS[key] = item
    return item


def index(request):
    return render(
        request,
        "trainer/index.html",
        {
            "total_words": len(get_unique_vocab()),
            "total_entries": len(get_vocab()),
            "reading_exams_count": len(get_reading_stories()),
        },
    )


def _build_prompt(item, direction):
    if direction == "nl_to_it":
        return {
            "prompt": item["dutch"],
            "answer": item["italian"],
            "direction": direction,
            "label": "Dutch → Italian",
        }

    return {
        "prompt": item["italian"],
        "answer": item["dutch"],
        "direction": "it_to_nl",
        "label": "Italian → Dutch",
    }


def question(request):
    direction = request.GET.get("direction", "it_to_nl")
    item = _random_prompt_item("question", direction)
    return JsonResponse(_build_prompt(item, direction))


def multiple_choice_question(request):
    direction = request.GET.get("direction", "it_to_nl")
    item = _random_prompt_item("multiple_choice", direction)
    prompt_data = _build_prompt(item, direction)

    answer_key = "italian" if direction == "nl_to_it" else "dutch"
    unique_vocab = get_unique_vocab()
    pool = list(
        {
            entry[answer_key]
            for entry in unique_vocab
            if entry[answer_key] != prompt_data["answer"]
        }
    )
    distractors = random.sample(pool, k=min(3, len(pool)))
    options = distractors + [prompt_data["answer"]]
    random.shuffle(options)

    return JsonResponse(
        {
            "prompt": prompt_data["prompt"],
            "answer": prompt_data["answer"],
            "label": prompt_data["label"],
            "options": options,
        }
    )


def match_pairs(request):
    unique_vocab = get_unique_vocab()
    sample_size = min(5, len(unique_vocab))
    pairs = random.sample(unique_vocab, sample_size)
    italian_words = [p["italian"] for p in pairs]
    dutch_words = [p["dutch"] for p in pairs]
    random.shuffle(dutch_words)
    return JsonResponse({"italian": italian_words, "dutch": dutch_words, "pairs": pairs})


def reading_exam(request):
    global _LAST_READING_INDEX

    reading_stories = get_reading_stories()
    if not reading_stories:
        return JsonResponse({"detail": "No reading stories available"}, status=503)

    if len(reading_stories) == 1:
        index = 0
    else:
        while True:
            index = random.randrange(len(reading_stories))
            if index != _LAST_READING_INDEX:
                break

    _LAST_READING_INDEX = index
    story = reading_stories[index]

    questions = []
    for question in story.get("questions", []):
        options = list(question.get("options", []))
        random.shuffle(options)
        questions.append(
            {
                "question": question.get("question", ""),
                "options": options,
                "answer": question.get("answer", ""),
            }
        )

    return JsonResponse(
        {
            "title": story.get("title", "Brano B1"),
            "text": story.get("text", ""),
            "questions": questions,
            "level": "B1",
        }
    )


def grammar_exercise(request):
    global _LAST_GRAMMAR_INDEX

    grammar_exercises = get_grammar_exercises()
    if not grammar_exercises:
        return JsonResponse({"detail": "No grammar exercises available"}, status=503)

    if len(grammar_exercises) == 1:
        index = 0
    else:
        while True:
            index = random.randrange(len(grammar_exercises))
            if index != _LAST_GRAMMAR_INDEX:
                break

    _LAST_GRAMMAR_INDEX = index
    item = grammar_exercises[index]
    return JsonResponse(item)


@csrf_exempt
def check_answer(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        body = {}

    expected = (body.get("expected") or "").strip().casefold()
    given = (body.get("given") or "").strip().casefold()
    return JsonResponse({"correct": expected == given})

def pronounce(request):
    """Generate pronunciation audio using Google Text-to-Speech"""
    from django.http import FileResponse
    import io
    
    try:
        from gtts import gTTS
    except ImportError:
        return JsonResponse({"error": "gTTS library not installed"}, status=500)
    
    text = request.GET.get('text', '').strip()
    language = request.GET.get('lang', 'it').strip()
    
    if not text:
        return JsonResponse({"error": "No text provided"}, status=400)
    
    # Map language codes
    lang_map = {
        'it': 'it',      # Italian
        'nl': 'nl',      # Dutch
        'italian': 'it',
        'dutch': 'nl'
    }
    
    lang_code = lang_map.get(language, 'it')
    
    try:
        tts = gTTS(text=text, lang=lang_code, slow=True)
        fp = io.BytesIO()
        tts.write_to_fp(fp)
        fp.seek(0)
        return FileResponse(fp, content_type='audio/mpeg', as_attachment=False)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)