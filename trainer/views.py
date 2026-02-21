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
