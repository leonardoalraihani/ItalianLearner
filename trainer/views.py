import json
import random
from pathlib import Path

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

VOCAB_FILE = Path(__file__).with_name("vocab_data.txt")
READING_FILE = Path(__file__).with_name("reading_stories.json")


def _load_vocab(file_path):
    items = []
    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        separator = " – " if " – " in line else " - "
        if separator not in line:
            continue

        italian, dutch = (part.strip() for part in line.split(separator, maxsplit=1))
        if italian and dutch:
            items.append({"italian": italian, "dutch": dutch})
    return items


VOCAB = _load_vocab(VOCAB_FILE)


def _load_reading_stories(file_path):
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return []


READING_STORIES = _load_reading_stories(READING_FILE)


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


UNIQUE_VOCAB = _unique_vocab(VOCAB)
_LAST_PROMPTS = {}
_LAST_READING_INDEX = None


def _random_prompt_item(mode, direction):
    key = f"{mode}:{direction}"
    previous = _LAST_PROMPTS.get(key)
    if len(UNIQUE_VOCAB) <= 1:
        item = UNIQUE_VOCAB[0]
    else:
        while True:
            item = random.choice(UNIQUE_VOCAB)
            if previous is None or item != previous:
                break
    _LAST_PROMPTS[key] = item
    return item


def index(request):
    return render(
        request,
        "trainer/index.html",
        {
            "total_words": len(UNIQUE_VOCAB),
            "total_entries": len(VOCAB),
            "reading_exams_count": len(READING_STORIES),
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
    pool = list(
        {
            entry[answer_key]
            for entry in UNIQUE_VOCAB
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
    sample_size = min(5, len(UNIQUE_VOCAB))
    pairs = random.sample(UNIQUE_VOCAB, sample_size)
    italian_words = [p["italian"] for p in pairs]
    dutch_words = [p["dutch"] for p in pairs]
    random.shuffle(dutch_words)
    return JsonResponse({"italian": italian_words, "dutch": dutch_words, "pairs": pairs})


def reading_exam(request):
    global _LAST_READING_INDEX

    if not READING_STORIES:
        return JsonResponse({"detail": "No reading stories available"}, status=503)

    if len(READING_STORIES) == 1:
        index = 0
    else:
        while True:
            index = random.randrange(len(READING_STORIES))
            if index != _LAST_READING_INDEX:
                break

    _LAST_READING_INDEX = index
    story = READING_STORIES[index]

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
