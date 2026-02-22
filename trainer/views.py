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
_LAST_GRAMMAR_INDEX = None

GRAMMAR_EXERCISES = [
    {
        "prompt": "Completa: Dopo la riunione, loro ____ di cambiare piano.",
        "options": ["hanno deciso", "decidono", "decidevano", "decideranno"],
        "answer": "hanno deciso",
        "verb": "decidere",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Tu ____ la soluzione piu semplice.",
        "options": ["scegli", "sceglie", "sceglierai", "hai scelto"],
        "answer": "scegli",
        "verb": "scegliere",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Ieri noi ____ a finire in tempo.",
        "options": ["siamo riusciti", "riusciamo", "riuscivamo", "riusciremo"],
        "answer": "siamo riusciti",
        "verb": "riuscire",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Il docente ____ di usare il dizionario.",
        "options": ["permette", "permetteva", "ha permesso", "permettera"],
        "answer": "permette",
        "verb": "permettere",
        "tense": "presente",
    },
    {
        "prompt": "Completa: L'azienda ____ i prezzi stabili.",
        "options": ["mantiene", "manteneva", "ha mantenuto", "manterra"],
        "answer": "mantiene",
        "verb": "mantenere",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Negli ultimi mesi, lui ____ molto.",
        "options": ["e migliorato", "migliora", "migliorava", "migliorera"],
        "answer": "e migliorato",
        "verb": "migliorare",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Domani noi ____ l'obiettivo.",
        "options": ["raggiungeremo", "raggiungiamo", "abbiamo raggiunto", "raggiungevamo"],
        "answer": "raggiungeremo",
        "verb": "raggiungere",
        "tense": "futuro semplice",
    },
    {
        "prompt": "Completa: Tutto ____ dal tempo.",
        "options": ["dipende", "dipendeva", "e dipeso", "dipendera"],
        "answer": "dipende",
        "verb": "dipendere",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Loro ____ una nuova idea.",
        "options": ["hanno proposto", "propongono", "proponevano", "proporranno"],
        "answer": "hanno proposto",
        "verb": "proporre",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Finalmente abbiamo ____ il problema.",
        "options": ["risolto", "risolviamo", "risolvevamo", "risolveremo"],
        "answer": "risolto",
        "verb": "risolvere",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Io ____ di fare rumore.",
        "options": ["evito", "evitavo", "ho evitato", "evitero"],
        "answer": "evito",
        "verb": "evitare",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Ti ____ di chiudere la porta?",
        "options": ["ricordi", "ricordavi", "ti sei ricordato", "ricorderai"],
        "answer": "ricordi",
        "verb": "ricordarsi",
        "tense": "presente",
    },
    {
        "prompt": "Completa: L'ufficio ____ un corso.",
        "options": ["organizza", "organizzava", "ha organizzato", "organizzera"],
        "answer": "organizza",
        "verb": "organizzare",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Noi ____ il volo ieri.",
        "options": ["abbiamo prenotato", "prenotiamo", "prenotavamo", "prenoteremo"],
        "answer": "abbiamo prenotato",
        "verb": "prenotare",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Lei ____ alla conferenza domani.",
        "options": ["partecipera", "partecipa", "ha partecipato", "partecipava"],
        "answer": "partecipera",
        "verb": "partecipare",
        "tense": "futuro semplice",
    },
    {
        "prompt": "Completa: Questa scelta ____ i costi.",
        "options": ["riduce", "riduceva", "ha ridotto", "ridurra"],
        "answer": "riduce",
        "verb": "ridurre",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Domani noi ____ il progetto.",
        "options": ["svilupperemo", "sviluppiamo", "abbiamo sviluppato", "sviluppavamo"],
        "answer": "svilupperemo",
        "verb": "sviluppare",
        "tense": "futuro semplice",
    },
    {
        "prompt": "Completa: Lui ____ la proposta senza esitazioni.",
        "options": ["ha accettato", "accetta", "accettava", "accettera"],
        "answer": "ha accettato",
        "verb": "accettare",
        "tense": "passato prossimo",
    },
    {
        "prompt": "Completa: Noi ____ i cambiamenti necessari.",
        "options": ["affrontiamo", "affrontavamo", "abbiamo affrontato", "affronteremo"],
        "answer": "affrontiamo",
        "verb": "affrontare",
        "tense": "presente",
    },
    {
        "prompt": "Completa: Loro ____ i documenti richiesti.",
        "options": ["hanno consegnato", "consegnano", "consegnavano", "consegneranno"],
        "answer": "hanno consegnato",
        "verb": "consegnare",
        "tense": "passato prossimo",
    },
]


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


def grammar_exercise(request):
    global _LAST_GRAMMAR_INDEX

    if not GRAMMAR_EXERCISES:
        return JsonResponse({"detail": "No grammar exercises available"}, status=503)

    if len(GRAMMAR_EXERCISES) == 1:
        index = 0
    else:
        while True:
            index = random.randrange(len(GRAMMAR_EXERCISES))
            if index != _LAST_GRAMMAR_INDEX:
                break

    _LAST_GRAMMAR_INDEX = index
    item = GRAMMAR_EXERCISES[index]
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
