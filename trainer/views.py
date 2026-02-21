import json
import random
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

BASE_VOCAB = [
    {"italian": "accettare", "dutch": "accepteren"},
    {"italian": "accompagnare", "dutch": "begeleiden"},
    {"italian": "accordo", "dutch": "overeenkomst"},
    {"italian": "attività", "dutch": "activiteit"},
    {"italian": "aggiungere", "dutch": "toevoegen"},
    {"italian": "aiutare", "dutch": "helpen"},
    {"italian": "albero", "dutch": "boom"},
    {"italian": "alloggio", "dutch": "accommodatie"},
    {"italian": "allora", "dutch": "toen / dus"},
    {"italian": "altezza", "dutch": "hoogte"},
]

VOCAB = BASE_VOCAB * 50


def index(request):
    return render(request, "trainer/index.html", {"total_words": len(VOCAB)})


def _build_prompt(item, direction):
    if direction == "nl_to_it":
        return {
def question(request):
    item = random.choice(VOCAB)
    direction = request.GET.get("direction", "it_to_nl")

    if direction == "nl_to_it":
        payload = {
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
    item = random.choice(VOCAB)
    direction = request.GET.get("direction", "it_to_nl")
    return JsonResponse(_build_prompt(item, direction))


def multiple_choice_question(request):
    direction = request.GET.get("direction", "it_to_nl")
    item = random.choice(VOCAB)
    prompt_data = _build_prompt(item, direction)

    answer_key = "italian" if direction == "nl_to_it" else "dutch"
    pool = list({entry[answer_key] for entry in BASE_VOCAB if entry[answer_key] != prompt_data["answer"]})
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
    sample_size = min(5, len(BASE_VOCAB))
    pairs = random.sample(BASE_VOCAB, sample_size)
    italian_words = [p["italian"] for p in pairs]
    dutch_words = [p["dutch"] for p in pairs]
    random.shuffle(dutch_words)
    return JsonResponse({"italian": italian_words, "dutch": dutch_words, "pairs": pairs})
    else:
        payload = {
            "prompt": item["italian"],
            "answer": item["dutch"],
            "direction": "it_to_nl",
            "label": "Italian → Dutch",
        }

    return JsonResponse(payload)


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
