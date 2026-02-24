import json
import random

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from .models import VocabularyPair, ReadingStory, GrammarExercise, Section

# Cache to avoid repeated database queries
_VOCAB_CACHE = {}
_READING_STORIES_CACHE = None
_GRAMMAR_EXERCISES_CACHE = None
_UNIQUE_VOCAB_CACHE = {}


def _get_vocab(section_id=None):
    """Get vocabulary from database, optionally filtered by section"""
    global _VOCAB_CACHE
    
    cache_key = section_id if section_id else 'all'
    
    if cache_key in _VOCAB_CACHE:
        return _VOCAB_CACHE[cache_key]
    
    queryset = VocabularyPair.objects.all()
    if section_id:
        queryset = queryset.filter(section_id=section_id)
    
    _VOCAB_CACHE[cache_key] = list(queryset.values('italian', 'dutch'))
    return _VOCAB_CACHE[cache_key]


def _get_reading_stories():
    """Get reading stories from database"""
    global _READING_STORIES_CACHE
    
    if _READING_STORIES_CACHE is not None:
        return _READING_STORIES_CACHE
    
    stories_from_db = list(ReadingStory.objects.prefetch_related('questions').all())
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


def _get_grammar_exercises():
    """Get grammar exercises from database"""
    global _GRAMMAR_EXERCISES_CACHE
    
    if _GRAMMAR_EXERCISES_CACHE is not None:
        return _GRAMMAR_EXERCISES_CACHE
    
    _GRAMMAR_EXERCISES_CACHE = list(GrammarExercise.objects.all().values('prompt', 'options', 'answer', 'verb', 'tense'))
    return _GRAMMAR_EXERCISES_CACHE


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


def get_unique_vocab(section_id=None):
    global _UNIQUE_VOCAB_CACHE
    cache_key = section_id if section_id else 'all'
    
    if cache_key in _UNIQUE_VOCAB_CACHE:
        return _UNIQUE_VOCAB_CACHE[cache_key]
    
    _UNIQUE_VOCAB_CACHE[cache_key] = _unique_vocab(_get_vocab(section_id))
    return _UNIQUE_VOCAB_CACHE[cache_key]


_LAST_PROMPTS = {}
_LAST_READING_INDEX = None
_LAST_GRAMMAR_INDEX = None


def _random_prompt_item(mode, direction, section_id=None):
    key = f"{mode}:{direction}:{section_id if section_id else 'all'}"
    previous = _LAST_PROMPTS.get(key)
    unique = get_unique_vocab(section_id)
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
    sections = list(Section.objects.all().values('id', 'name'))
    all_vocab_count = len(get_unique_vocab())
    all_entries_count = len(_get_vocab())
    
    return render(
        request,
        "trainer/home.html",
        {
            "sections": sections,
            "total_words": all_vocab_count,
            "total_entries": all_entries_count,
            "reading_exams_count": len(_get_reading_stories()),
        },
    )


def vocabulary_page(request):
    sections = list(Section.objects.all().values('id', 'name'))
    all_vocab_count = len(get_unique_vocab())
    all_entries_count = len(_get_vocab())
    
    return render(
        request,
        "trainer/vocabulary.html",
        {
            "sections": sections,
            "total_words": all_vocab_count,
            "total_entries": all_entries_count,
        },
    )


def reading_page(request):
    return render(
        request,
        "trainer/reading.html",
        {
            "reading_exams_count": len(_get_reading_stories()),
        },
    )


def grammar_page(request):
    return render(
        request,
        "trainer/grammar.html",
        {},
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
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    item = _random_prompt_item("question", direction, section_id)
    return JsonResponse(_build_prompt(item, direction))


def multiple_choice_question(request):
    direction = request.GET.get("direction", "it_to_nl")
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    item = _random_prompt_item("multiple_choice", direction, section_id)
    prompt_data = _build_prompt(item, direction)

    answer_key = "italian" if direction == "nl_to_it" else "dutch"
    unique_vocab = get_unique_vocab(section_id)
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
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    unique_vocab = get_unique_vocab(section_id)
    sample_size = min(5, len(unique_vocab))
    pairs = random.sample(unique_vocab, sample_size)
    italian_words = [p["italian"] for p in pairs]
    dutch_words = [p["dutch"] for p in pairs]
    random.shuffle(dutch_words)
    return JsonResponse({"italian": italian_words, "dutch": dutch_words, "pairs": pairs})


def listening_challenge(request):
    direction = request.GET.get("direction", "it_to_nl")
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    item = _random_prompt_item("listening", direction, section_id)
    prompt_data = _build_prompt(item, direction)

    # For listening challenge: prompt is what we hear (Italian), answer is the translation
    if direction == "nl_to_it":
        # User hears Dutch, selects Italian
        answer_key = "italian"
        hear_text = prompt_data["prompt"]  # Dutch word (what they hear)
        hear_lang = "nl"
    else:
        # User hears Italian, selects Dutch (default)
        answer_key = "dutch"
        hear_text = item["italian"]  # Italian word (what they hear)
        hear_lang = "it"

    unique_vocab = get_unique_vocab(section_id)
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
            "hearText": hear_text,
            "hearLang": hear_lang,
            "answer": prompt_data["answer"],
            "label": prompt_data["label"],
            "options": options,
        }
    )


def reading_exam(request):
    global _LAST_READING_INDEX

    reading_stories = _get_reading_stories()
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

    grammar_exercises = _get_grammar_exercises()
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


def exam_questions(request):
    """Get 25 (or fewer) random questions for exam mode with mixed question types"""
    direction = request.GET.get("direction", "it_to_nl")
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    
    unique_vocab = get_unique_vocab(section_id)
    
    # Get max 25 questions
    max_questions = min(25, len(unique_vocab))
    if max_questions == 0:
        return JsonResponse({"error": "No vocabulary available"}, status=400)
    
    # Randomly sample questions
    selected_vocab = random.sample(unique_vocab, max_questions)
    
    # Define question types
    question_types = ['typing', 'multiple_choice', 'match']
    
    questions = []
    answer_key = "italian" if direction == "nl_to_it" else "dutch"
    
    for index, item in enumerate(selected_vocab):
        if direction == "nl_to_it":
            prompt = item["dutch"]
            answer = item["italian"]
        else:
            prompt = item["italian"]
            answer = item["dutch"]
        
        # Cycle through question types
        q_type = question_types[index % len(question_types)]
        
        question = {
            "prompt": prompt,
            "answer": answer,
            "type": q_type
        }
        
        # Add extra data for specific question types
        if q_type == 'multiple_choice':
            # Generate 3 distractors
            pool = list({
                entry[answer_key]
                for entry in unique_vocab
                if entry[answer_key] != answer
            })
            if len(pool) >= 3:
                distractors = random.sample(pool, 3)
            else:
                distractors = pool
            options = distractors + [answer]
            random.shuffle(options)
            question['options'] = options
            
        elif q_type == 'match':
            # For match type, provide 4 pairs to match (including the correct one)
            other_vocab = [v for v in unique_vocab if v != item]
            if len(other_vocab) >= 3:
                match_items = random.sample(other_vocab, 3) + [item]
            else:
                match_items = other_vocab + [item]
            random.shuffle(match_items)
            
            if direction == "nl_to_it":
                left_items = [v["dutch"] for v in match_items]
                right_items = [v["italian"] for v in match_items]
            else:
                left_items = [v["italian"] for v in match_items]
                right_items = [v["dutch"] for v in match_items]
            
            # Shuffle right items
            shuffled_right = right_items.copy()
            random.shuffle(shuffled_right)
            
            question['matchData'] = {
                'left': left_items,
                'right': shuffled_right,
                'correctPairs': dict(zip(left_items, right_items))
            }
        
        questions.append(question)
    
    return JsonResponse({
        "questions": questions,
        "direction": direction,
        "total": len(questions)
    })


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
    import traceback
    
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
        tts = gTTS(text=text, lang=lang_code, slow=False)
        fp = io.BytesIO()
        tts.write_to_fp(fp)
        fp.seek(0)
        return FileResponse(fp, content_type='audio/mpeg', as_attachment=False)
    except Exception as e:
        print(f"Error generating speech: {e}")
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)


def word_adder(request):
    """Render the word addition page"""
    sections = list(Section.objects.all().values('id', 'name'))
    return render(request, "trainer/word_adder.html", {"sections": sections})


@csrf_exempt
def add_vocabulary(request):
    """API endpoint to add a Dutch word and automatically translate it to Italian"""
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    dutch_word = (body.get("dutch") or "").strip()
    section_id = body.get("section")
    
    if not dutch_word:
        return JsonResponse({"error": "Dutch word is required"}, status=400)

    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        return JsonResponse({"error": "Translation library not installed"}, status=500)

    try:
        translator = GoogleTranslator(source='nl', target='it')
        # Translate Dutch to Italian
        italian_word = translator.translate(dutch_word).strip()
        
        if not italian_word:
            return JsonResponse({"error": "Translation failed"}, status=500)

        # Check if this pair already exists
        existing = VocabularyPair.objects.filter(
            italian=italian_word,
            dutch=dutch_word
        ).first()
        
        if existing:
            return JsonResponse({
                "success": True,
                "message": "Word pair already exists",
                "italian": italian_word,
                "dutch": dutch_word,
                "id": existing.id
            })
        
        # Get the section if provided
        section = None
        if section_id:
            try:
                section = Section.objects.get(id=section_id)
            except Section.DoesNotExist:
                return JsonResponse({"error": "Invalid section ID"}, status=400)
        
        # Create new vocabulary pair
        vocab_pair = VocabularyPair.objects.create(
            italian=italian_word,
            dutch=dutch_word,
            section=section
        )
        
        # Clear the cache to update the word list
        global _VOCAB_CACHE, _UNIQUE_VOCAB_CACHE
        _VOCAB_CACHE = {}
        _UNIQUE_VOCAB_CACHE = {}
        
        return JsonResponse({
            "success": True,
            "message": "Word added successfully",
            "italian": italian_word,
            "dutch": dutch_word,
            "id": vocab_pair.id
        })
        
    except Exception as e:
        import traceback
        print(f"Error adding vocabulary: {e}")
        print(traceback.format_exc())
        return JsonResponse({"error": str(e)}, status=500)

def micro_reading(request):
    """Generate a short reading passage with vocabulary words and a multiple choice question"""
    direction = request.GET.get("direction", "it_to_nl")
    section_id = request.GET.get("section")
    section_id = int(section_id) if section_id else None
    
    unique_vocab = get_unique_vocab(section_id)
    
    if len(unique_vocab) < 4:
        return JsonResponse({"error": "Not enough vocabulary available for micro reading"}, status=400)
    
    # Select 4 random words to include in the passage
    selected_words = random.sample(unique_vocab, min(4, len(unique_vocab)))
    
    # Pick one word to ask about
    target_word = random.choice(selected_words)
    
    if direction == "nl_to_it":
        # Reading text in Italian, question about Dutch translation
        words_to_use = [w["italian"] for w in selected_words]
        question_word = target_word["italian"]
        correct_answer = target_word["dutch"]
        
        # Generate distractors from Dutch words
        distractor_pool = [w["dutch"] for w in unique_vocab if w["dutch"] != correct_answer]
    else:
        # Reading text in Dutch, question about Italian translation  
        words_to_use = [w["dutch"] for w in selected_words]
        question_word = target_word["dutch"]
        correct_answer = target_word["italian"]
        
        # Generate distractors from Italian words
        distractor_pool = [w["italian"] for w in unique_vocab if w["italian"] != correct_answer]
    
    # Simple text templates
    if direction == "nl_to_it":
        # Italian text templates
        templates = [
            f"In de klas leren we nieuwe woorden. Vandaag zijn we bezig met: {', '.join(words_to_use[:-1])} en {words_to_use[-1]}. Het is belangrijk om elke dag te oefenen.",
            f"Mijn favoriete woorden deze week zijn {', '.join(words_to_use[:-1])} en {words_to_use[-1]}. Ik gebruik ze vaak in gesprekken.",
            f"Bij het begin van de les schrijft de leraar deze woorden op het bord: {', '.join(words_to_use)}. We moeten ze allemaal onthouden.",
            f"In mijn woordenboek staan veel interessante woorden, zoals {', '.join(words_to_use[:-1])} en {words_to_use[-1]}. Elk woord heeft een speciale betekenis."
        ]
    else:
        # Dutch text templates
        templates = [
            f"Nella classe impariamo nuove parole. Oggi stiamo studiando: {', '.join(words_to_use[:-1])} e {words_to_use[-1]}. È importante esercitarsi ogni giorno.",
            f"Le mie parole preferite questa settimana sono {', '.join(words_to_use[:-1])} e {words_to_use[-1]}. Le uso spesso nelle conversazioni.",
            f"All'inizio della lezione l'insegnante scrive queste parole sulla lavagna: {', '.join(words_to_use)}. Dobbiamo ricordarle tutte.",
            f"Nel mio dizionario ci sono molte parole interessanti, come {', '.join(words_to_use[:-1])} e {words_to_use[-1]}. Ogni parola ha un significato speciale."
        ]
    
    text = random.choice(templates)
    
    # Generate question
    if direction == "nl_to_it":
        question = f"Wat betekent '{question_word}' in het Nederlands?"
    else:
        question = f"Cosa significa '{question_word}' in italiano?"
    
    # Generate 3 distractors
    if len(distractor_pool) >= 3:
        distractors = random.sample(distractor_pool, 3)
    else:
        distractors = distractor_pool + [correct_answer] * (3 - len(distractor_pool))
    
    options = distractors + [correct_answer]
    random.shuffle(options)
    
    return JsonResponse({
        "text": text,
        "question": question,
        "options": options,
        "answer": correct_answer
    })
