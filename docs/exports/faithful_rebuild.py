#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Faithful IT -> EN rebuild of "La protezione internazionale dei diritti umani".

The Italian tesseract OCR is treated as the source of truth for page
structure: it is cleaned, split into real blocks (running header, chapter
number/title, Sommario, section headings, body paragraphs, footnotes),
translated block by block and re-laid out 1:1 over 290 pages.
"""

import os
import re
import json
import time
import html
import difflib
import shutil
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from reportlab.lib.units import cm
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import Color
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, PageBreak, KeepInFrame, Table, TableStyle,
                                HRFlowable)

WORK = "/root/interrights-work"
OCRDIR = os.path.join(WORK, "ocr")
IMGDIR = os.path.join(WORK, "extract/interrights")
NPAGES = 290
CACHE_PATH = os.path.join(WORK, "translation_cache.json")

T0 = time.time()


def log(msg):
    print("[%7.1fs] %s" % (time.time() - T0, msg), flush=True)


# --------------------------------------------------------------------------
# 1. Cleaning of the Italian OCR
# --------------------------------------------------------------------------

JUNK_LINE_RE = re.compile(r"(somenew|sovene|szoneled|GoliMus|giappichetl|p1cx)", re.I)
WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]{3,}")

IT_FIXES = [
    (r"\bIntem+n?azional", "Internazional"),
    (r"\bintem+n?azional", "internazional"),
    (r"\bintenazional", "internazional"),
    (r"\bIntenazional", "Internazional"),
    (r"\bgovem+n?ativ", "governativ"),
    (r"\bconll?itt", "conflitt"),
    (r"\bpattzio\b", "pattizio"),
    (r"\baflidat", "affidat"),
    (r"\bolîre\b", "oltre"),
    (r"\bfia essi\b", "fra essi"),
    (r"\bcocsistite\b", "coesistite"),
    (r"\b[sf]reaty bodies\b", "treaty bodies"),
    (r"\bcuropea\b", "europea"),
    (r"\bcuropeo\b", "europeo"),
    (r"\bcuropee\b", "europee"),
    (r"\bCuropea\b", "Europea"),
    (r"\bdelieta\b", "delicta"),
    (r"\bTrulf\b", "Truth"),
    (r"\blAmmesty\b", "Amnesty"),
    (r"\bAmmesty\b", "Amnesty"),
    (r"\bcft\.", "cfr."),
    (r"\bSî\b", "Si"),
    (r"\bcra\b", "era"),
    (r"\bclementi\b", "elementi"),
    (r"\bindie\s+tro\b", "indietro"),
    (r"\bJevanti\b", "rilevanti"),
    (r"\biroika\b", "troika"),
    (r"\bpeer-fo-peer\b", "peer-to-peer"),
    (r"\bîra pari\b", "tra pari"),
    (r"\b7ransirional\b", "Transitional"),
    (r"\bJa\b", "la"),
    (r"\bdiritt i\b", "diritti"),
    (r"\bIldiritto\b", "Il diritto"),
    (r"\bIlsistema\b", "Il sistema"),
    (r"\bIdiritti\b", "I diritti"),
    (r"\bDirii\b", "Diritti"),
    (r"\bs['’]inseriscono\b", "s’inseriscono"),
    (r"\[ira pari", "tra pari"),
    (r"\bîn\b", "in"),
    (r"\bcurop", "europ"),
    (r"\bdiriti\b", "diritti"),
]
IT_FIXES = [(re.compile(p), r) for p, r in IT_FIXES]


def looks_like_garbage(line):
    s = line.strip()
    if not s:
        return False
    if re.match(r"^(\d{1,2}|[IVXL]{1,5})$", s):   # chapter number standing alone
        return False
    # the scans include a Windows taskbar strip at the foot of every page
    if "#" in s and (len(s.split()) < 3 or len(WORD_RE.findall(s)) < 2):
        return True
    if JUNK_LINE_RE.search(s):
        return True
    if not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]", s):
        return True
    if len(s) <= 4 and not re.match(r"^(\d{1,2}|[IVXLivxl]{1,5})$", s):
        return True
    words = WORD_RE.findall(s)
    letters_in_words = sum(len(w) for w in words)
    if letters_in_words / max(len(s), 1) < 0.45:
        return True
    return False


def strip_garbage(lines):
    kept = [l for l in lines if not looks_like_garbage(l)]
    # the taskbar strip OCRs differently on every page ("zozenew?ddovrsdeen",
    # "sm Queen e oc e ceo", ...); what it always is, is a short, lowercase,
    # unterminated last line
    while len(kept) > 8:
        last = kept[-1].strip()
        if (len(last) < 40 and not re.match(r"^[A-ZÀ-Þ0-9]", last)
                and not re.search(r"[.!?)”\"'\-–—:;,]$", last)):
            kept.pop()
            continue
        break
    return kept


def fix_italian(text):
    text = re.sub(r"(?m)^\s*©\)", "c)", text)
    text = re.sub(r"(?m)^\s*[@4]\)", "a)", text)
    text = re.sub(r"(?m)^\s*[»%]\)", "b)", text)
    text = re.sub(r"(?m)^\s*Db\)", "b)", text)
    text = re.sub(r"(?m)^\s*î\)_?", "f) ", text)
    text = re.sub(r"(?m)^\s*\)\s+", "c) ", text)
    text = re.sub(r"(?m)^\s*([a-z])\)\.\s*", r"\1) ", text)
    # roman section numbers at the head of a line are read as words
    text = re.sub(r"(?m)^IL(?=\s+[A-ZÀ-Þ])", "II.", text)
    text = re.sub(r"(?m)^IIl(?=\s+[A-ZÀ-Þ])", "III.", text)
    text = re.sub(r"(?m)^TI(?=\s+[A-ZÀ-Þ])", "II.", text)
    text = re.sub(r"(?m)^L(?=\s+I\s+\S)", "I.", text)
    text = re.sub(r"(?m)^LI(?=\s+[a-zà-ÿ])", "I. I", text)
    text = re.sub(r"(?m)^Il(?=\s+I\s+[a-zà-ÿ])", "II.", text)
    text = re.sub(r"(?m)^(\d{1,2})\.([1I])\s+(?=[a-zà-ÿ])", r"\1. I ", text)
    text = re.sub(r"(?m)^(\d{1,2})\.(?=[A-ZÀ-Þ][a-zà-ÿ])", r"\1. ", text)
    # footnote reference glued to the first word of the note
    text = re.sub(r"(?m)^(\d{1,3})(?=[A-ZÀ-Þ][a-zà-ÿ])", r"\1 ", text)
    # a lone "c" / "©" is the conjunction "e"; a lone "0" is "o"
    text = re.sub(r"(?<=\s)[c©](?=\s)", "e", text)
    text = re.sub(r"(?<=\s)0(?=\s)", "o", text)
    for pat, rep in IT_FIXES:
        text = pat.sub(rep, text)
    text = re.sub(r"(?m)^[‘'`]+(?=[A-Za-zÀ-ÿ])", "", text)
    # loose glyphs left behind by superscript footnote references
    text = re.sub(r"[ \t]+[*°‘’'`](?=[\s.,;:]|$)", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text


def dehyphenate(lines):
    """Join words split across OCR lines, even across intervening blanks."""
    out = []
    i = 0
    lines = list(lines)
    while i < len(lines):
        cur = lines[i]
        if re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]-$", cur):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            # across a blank line only a lowercase continuation is a real
            # word break; anything else starts a new block (e.g. a footnote)
            pat = r"^[a-zà-öø-ÿ]" if j > i + 1 else r"^[A-Za-zÀ-ÖØ-öø-ÿ]"
            if j < len(lines) and re.match(pat, lines[j].strip()):
                lines = lines[:i] + [cur[:-1] + lines[j].strip()] + lines[j + 1:]
                continue
        out.append(cur)
        i += 1
    return out


# --------------------------------------------------------------------------
# 2. Running headers
# --------------------------------------------------------------------------

def norm_key(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())


ROMAN_TOK = re.compile(r"^[IVXLivxl]{1,6}$")


def to_roman(n):
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
            (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
            (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def split_header_candidate(line):
    """(title, number-token, side) when the line looks like a running header."""
    s = line.strip()
    toks = s.split()
    if len(toks) < 2:
        return None

    def ok(title):
        return len(title) >= 5 and re.search(r"[A-Za-zÀ-ÿ]{3}", title)

    if re.match(r"^\d{1,3}$", toks[-1]) and ok(" ".join(toks[:-1])):
        return " ".join(toks[:-1]), toks[-1], "right"
    if re.match(r"^\d{1,3}$", toks[0]) and ok(" ".join(toks[1:])):
        return " ".join(toks[1:]), toks[0], "left"
    lowered = re.match(r"^[A-Za-z]{1,5}$", toks[0]) and toks[0] != toks[0].capitalize()
    if (lowered or ROMAN_TOK.match(toks[0])) and ok(" ".join(toks[1:])):
        return " ".join(toks[1:]), toks[0].upper(), "left"
    if ROMAN_TOK.match(toks[-1]) and ok(" ".join(toks[:-1])):
        return " ".join(toks[:-1]), toks[-1].upper(), "right"
    return None


def detect_header(line, header_titles):
    """Match the first line of a page against the learned running headers.

    The folio itself is frequently mangled ("%6", "u0", "Fs"), so the title
    carries the decision and the number is rebuilt afterwards.
    """
    s = line.strip()
    toks = s.split()
    if len(toks) < 2:
        return None
    cands = []
    if len(toks[-1]) <= 5:
        cands.append((" ".join(toks[:-1]), toks[-1]))
    if len(toks[0]) <= 5:
        cands.append((" ".join(toks[1:]), toks[0]))
    cands.append((s, ""))
    best = None
    for title, tok in cands:
        if len(title) < 5:
            continue
        key = norm_key(title)
        if key in header_titles:
            ratio, canon = 1.0, header_titles[key]
        else:
            m = difflib.get_close_matches(key, list(header_titles), 1, 0.82)
            if not m:
                continue
            ratio = difflib.SequenceMatcher(None, key, m[0]).ratio()
            canon = header_titles[m[0]]
        if best is None or ratio > best[0]:
            best = (ratio, canon, tok)
    if best is None:
        return None
    _, canon, tok = best
    return {"title": canon, "num": tok, "numeric": bool(re.match(r"^\d{1,3}$", tok)),
            "side": "left"}


# --------------------------------------------------------------------------
# 3. Structure detection
# --------------------------------------------------------------------------

H_NUM = re.compile(r"^(\d{1,2})\.\s+(\S.{1,84})$")
H_ROMAN = re.compile(r"^([IVX]{1,5})\.?\s+(\S.{1,68})$")
H_LET = re.compile(r"^([a-z])\)\s+(\S.{1,84})$")
BAD_TAIL = re.compile(r"[,;:\-–—]$")
FN_START = re.compile(r"^(\d{1,3}|[#*?†‡§|!]{1,2}|[#*?]\d{1,2})\s+[A-ZÀ-Þ«“\(]")
FN_MARK = re.compile(r"^(\d{1,3}|[#*?†‡§|!]{1,2}|[#*?]\d{1,2})\s+")
CITE_CUE = re.compile(r"(\bcit\.|\bcfr\.|\bCfr|\bSi veda\b|\bsi veda\b|\bIvi\b|\bIbid|"
                      r",\s*p{1,2}\.\s*\d|\bop\. cit\.|\bvedi\b)")


def is_heading(line, prev_line, next_line, is_last):
    s = line.strip()
    if len(s) > 90 or BAD_TAIL.search(s) or s.endswith("."):
        return None
    quiet_after = (next_line == "") or is_last
    m = H_NUM.match(s)
    if m and (quiet_after or len(s) < 70):
        return ("heading", m.group(1) + ".", m.group(2))
    m = H_LET.match(s)
    if m and (quiet_after or len(s) < 70):
        return ("subheading", m.group(1) + ")", m.group(2))
    m = H_ROMAN.match(s)
    if m and (prev_line == "" or prev_line.endswith(".")) and (
            quiet_after or len(s) <= 45 or looks_like_section_start(next_line)):
        return ("heading", m.group(1) + ".", m.group(2))
    return None


def looks_like_section_start(s):
    if len(s) > 90 or s.endswith(".") or BAD_TAIL.search(s):
        return False
    return bool(H_NUM.match(s) or H_LET.match(s))


def assemble_paragraphs(lines):
    """Merge OCR visual lines into real paragraphs (no sentence shredding)."""
    paras = []
    cur = []
    for ln in lines:
        s = ln.strip()
        if not s:
            if cur and cur[-1] != "\x00":
                cur.append("\x00")
            continue
        if cur and cur[-1] == "\x00":
            cur.pop()
            if re.match(r"^[A-ZÀ-Þ0-9“\"«*#†‡§]", s):
                paras.append(" ".join(cur))
                cur = [s]
                continue
        cur.append(s)
    while cur and cur[-1] == "\x00":
        cur.pop()
    if cur:
        paras.append(" ".join(cur))
    return [re.sub(r"\s{2,}", " ", p).strip() for p in paras if p.strip()]


def split_footnotes(paras):
    if len(paras) < 2:
        return paras, []
    start = None
    for i, p in enumerate(paras):
        if i == 0:
            continue
        if not FN_START.match(p):
            continue
        # notes live at the foot of the page; short ones must be near the end
        if len(p) > 60 or i >= len(paras) - 3:
            start = i
            break
    if start is None:
        return paras, []
    while start > 1:
        prev = paras[start - 1]
        if len(prev) < 420 and prev.endswith(".") and CITE_CUE.search(prev):
            start -= 1
        else:
            break
    return paras[:start], paras[start:]


TOC_ENTRY = re.compile(r"^(.*[A-Za-zÀ-ÿ”\)].*?)\s+(\d{1,3})$")
TOC_TAIL = re.compile(r"^(.*[A-Za-zÀ-ÿ”\)].*?)\s+([0-9lIiìí!|oOSsBgqZz]{1,3})$")
DIGITISE = str.maketrans({"l": "1", "I": "1", "i": "1", "ì": "1", "í": "1",
                          "!": "1", "|": "1", "o": "0", "O": "0", "S": "5",
                          "s": "5", "B": "8", "g": "9", "q": "9", "Z": "2",
                          "z": "2"})
SHORT_WORDS = {"di", "la", "il", "le", "e", "o", "a", "in", "su", "un", "i",
               "un", "al", "da", "de", "del", "dei", "non", "per", "con", "si"}


NEXT_ENTRY = re.compile(r"\s+(?=(?:\d{1,2}\.|[a-z]\))\s+[A-ZÀ-Þ“])")
FOLIO_TOK = re.compile(r"^[0-9lIioOSsBg]{1,3}$")


ENTRY_MARK = re.compile(r"^(?:\d{1,2}\.|[a-z]\)|[IVX]{1,4}\.)\s+\S")


def normalise_toc_line(s):
    """A trailing folio may be OCR'd with letter/digit confusions (41 -> '4l')."""
    s = re.sub(r"^([IVX]{1,4})\s+(?=[A-ZÀ-Þ])", r"\1. ", s)
    s = re.sub(r"[\(\[]([0-9lIiìoOSsBg]{1,3})[\)\]]$", r"\1", s)
    if TOC_ENTRY.match(s):
        return s
    m = TOC_TAIL.match(s)
    if m:
        return "%s %s" % (m.group(1), m.group(2).translate(DIGITISE))
    # folio beyond repair: drop the stray glyph, the number is interpolated
    toks = s.split()
    if len(toks) > 2 and len(toks[-1]) <= 2 and toks[-1].lower() not in SHORT_WORDS \
            and not re.match(r"^[A-Za-zÀ-ÿ]{2}$", toks[-1]):
        return " ".join(toks[:-1])
    return s


def split_toc_line(s):
    """Two contents entries can end up on one line when the folio is garbled."""
    s = re.sub(r"(?<=\s)[0©]\)(?=\s)", "c)", s)
    pieces = []
    start = 0
    for m in NEXT_ENTRY.finditer(s):
        head = s[start:m.start()]
        if len(head.split()) > 2:
            pieces.append(head)
            start = m.end()
    pieces.append(s[start:])
    return [normalise_toc_line(p.strip()) for p in pieces if p.strip()]


def parse_toc_page(lines):
    blocks = []
    buf = []

    def flush(num=None):
        if buf:
            blocks.append({"type": "toc", "text": " ".join(buf).strip(),
                           "num": num or ""})
            del buf[:]

    def flush_as_title():
        if buf:
            blocks.append({"type": "tocchaptitle", "text": " ".join(buf).strip()})
            del buf[:]

    expanded = []
    for ln in lines:
        if ln.strip():
            expanded.extend(split_toc_line(ln.strip()))
        else:
            expanded.append("")
    for s in expanded:
        if not s:
            if blocks and blocks[-1]["type"] == "tocchapnum":
                flush_as_title()
            continue
        if ENTRY_MARK.match(s) and buf:
            # the previous line lost its folio to the OCR: close it off
            if blocks and blocks[-1]["type"] == "tocchapnum":
                flush_as_title()
            else:
                flush()
        if re.match(r"^(indice|sommario)\s*$", s, re.I):
            flush()
            blocks.append({"type": "toctitle", "text": s})
            continue
        if s.lower().rstrip(".") == "pag":
            flush()
            blocks.append({"type": "pag"})
            continue
        if re.match(r"^\d{1,2}$", s):
            flush()
            blocks.append({"type": "tocchapnum", "text": s})
            continue
        m = TOC_ENTRY.match(s)
        if m:
            if blocks and blocks[-1]["type"] == "tocchapnum" and buf:
                flush_as_title()
            buf.append(m.group(1))
            flush(m.group(2))
            continue
        buf.append(s)
    if blocks and blocks[-1]["type"] == "tocchapnum":
        flush_as_title()
    flush()
    return blocks


def parse_page(n, raw, header_titles):
    lines = [l.rstrip() for l in raw.split("\n")]
    lines = strip_garbage(lines)
    lines = fix_italian("\n".join(lines)).split("\n")
    lines = dehyphenate(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    page = {"n": n, "header": None, "blocks": [], "kind": "body"}
    if not lines:
        page["kind"] = "blank"
        return page

    hdr = detect_header(lines[0], header_titles)
    if hdr:
        page["header"] = hdr
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines.pop(0)

    nonblank = [l.strip() for l in lines if l.strip()]
    if not nonblank:
        page["kind"] = "blank" if page["header"] is None else "body"
        return page

    numbered = sum(1 for l in nonblank if TOC_ENTRY.match(l))
    has_pag = any(l.lower().rstrip(".") == "pag" for l in nonblank)
    if (numbered >= 5 and numbered >= 0.45 * len(nonblank)) or (has_pag and numbered >= 2):
        page["kind"] = "toc"
        page["blocks"] = parse_toc_page(lines)
        return page

    if len(nonblank) <= 8 and sum(len(l) for l in nonblank) < 340:
        if len(WORD_RE.findall(" ".join(nonblank))) < 3:
            page["kind"] = "blank"
            return page
        page["kind"] = "display"
        page["blocks"] = [{"type": "center", "text": l} for l in nonblank]
        return page

    blocks = []
    idx = 0

    somm_line = None
    for k, l in enumerate(lines):
        if not l.strip():
            continue
        if len([x for x in lines[:k] if x.strip()]) > 5:
            break
        if re.match(r"^Sommario\b", l.strip(), re.I):
            somm_line = k
            break

    if somm_line is not None:
        head = [l.strip() for l in lines[:somm_line] if l.strip()]
        if head and re.match(r"^\d{1,2}$", head[0]):
            blocks.append({"type": "chapnum", "text": head[0]})
            head = head[1:]
        if head:
            blocks.append({"type": "chaptitle", "text": " ".join(head)})
        somm = []
        idx = somm_line
        while idx < len(lines):
            s = lines[idx].strip()
            if not s:
                idx += 1
                continue
            if somm and looks_like_section_start(s) and " ".join(somm).rstrip().endswith("."):
                break
            somm.append(s)
            idx += 1
        blocks.append({"type": "sommario", "text": " ".join(somm)})

    if somm_line is None and page["header"] is None:
        # a bare, short opening line on a page without a running header is a
        # section title of its own ("Premessa", "Bibliografia", ...)
        first = lines[0].strip()
        follow = lines[1].strip() if len(lines) > 1 else ""
        if 3 <= len(first) <= 52 and not first.endswith(".") and follow == "":
            blocks.append({"type": "chaptitle", "text": first})
            idx = 1

    rest = lines[idx:]
    seq = []
    run = []
    prev_was_head = False
    i = 0
    while i < len(rest):
        s = rest[i].strip()
        prev = rest[i - 1].strip() if i > 0 else ""
        nxt = rest[i + 1].strip() if i + 1 < len(rest) else ""
        h = is_heading(s, prev, nxt, i + 1 >= len(rest)) if s else None
        ok_before = (i == 0 or prev == "" or prev.endswith(".")
                     or prev.endswith("”") or prev_was_head)
        if h and ok_before:
            title = h[2]
            # a long heading wraps onto a second, short line
            j = i + 1
            while j < len(rest) and not rest[j].strip():
                j += 1
            cont = rest[j].strip() if j < len(rest) else ""
            after = rest[j + 1].strip() if j + 1 < len(rest) else ""
            if (cont and re.match(r"^[a-zà-ÿ]", cont) and len(cont) < 60
                    and after == "" and not cont.endswith(".")):
                title = title + " " + cont
                i = j
            if run:
                seq.append(("lines", run))
                run = []
            seq.append(("head", (h[0], h[1], title)))
            prev_was_head = True
        else:
            run.append(rest[i])
            if s:
                prev_was_head = False
        i += 1
    if run:
        seq.append(("lines", run))

    for kind, payload in seq:
        if kind == "head":
            blocks.append({"type": payload[0], "prefix": payload[1], "text": payload[2]})
        else:
            body, notes = split_footnotes(assemble_paragraphs(payload))
            for p in body:
                blocks.append({"type": "body", "text": p,
                               "indent": not re.match(r"^[a-zà-ÿ]", p)})
            for p in notes:
                m = FN_MARK.match(p)
                blocks.append({"type": "footnote",
                               "mark": m.group(1) if m else "",
                               "text": p[m.end():] if m else p})

    body_blocks = [b for b in blocks if b["type"] != "footnote"]
    note_blocks = [b for b in blocks if b["type"] == "footnote"]
    page["blocks"] = body_blocks + note_blocks
    return page


# --------------------------------------------------------------------------
# 4. Translation
# --------------------------------------------------------------------------

from deep_translator import GoogleTranslator

_cache = {}
if os.path.exists(CACHE_PATH):
    try:
        _cache = json.load(open(CACHE_PATH, encoding="utf-8"))
    except Exception:
        _cache = {}


def _translate_one(text):
    if text in _cache:
        return _cache[text]
    if not text.strip() or not re.search(r"[A-Za-zÀ-ÿ]", text):
        return text
    last = None
    for attempt in range(4):
        try:
            out = GoogleTranslator(source="it", target="en").translate(text)
            if out:
                return out
        except Exception as e:
            last = e
            time.sleep(1.0 * (attempt + 1))
    log("  !! translate failed (%s): %.70s" % (last, text))
    return text


def translate_batch(texts):
    todo = sorted({t for t in texts if t and t not in _cache})
    if not todo:
        return
    log("translating %d new strings" % len(todo))
    done = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i in range(0, len(todo), 60):
            chunk = todo[i:i + 60]
            for src, out in zip(chunk, ex.map(_translate_one, chunk)):
                _cache[src] = out
            done += len(chunk)
            if i % 600 == 0:
                log("  %d/%d" % (done, len(todo)))
                json.dump(_cache, open(CACHE_PATH, "w", encoding="utf-8"),
                          ensure_ascii=False)
    json.dump(_cache, open(CACHE_PATH, "w", encoding="utf-8"), ensure_ascii=False)
    log("translation done (%d cached)" % len(_cache))


CAMEL = re.compile(r"\b([a-zà-ÿ]{2,})([A-ZÀ-Þ][a-zà-ÿ]{2,})\b")
POST_MAP = {
    "Comitate": "Committee",
    "Orinternational": "or international",
    "IfAccording": "If according",
    "Ifthe": "If the",
    "ofthe": "of the",
    "andthe": "and the",
    "tothe": "to the",
    "inthe": "in the",
    "onthe": "on the",
}


def curl_quotes(text):
    """Straight quotes come back from the translator; the book sets curly."""
    out = []
    opening = True
    for ch in text:
        if ch == '"':
            out.append("\u201c" if opening else "\u201d")
            opening = not opening
        else:
            out.append(ch)
    text = "".join(out)
    text = re.sub(r"(?<=[A-Za-zÀ-ÿ])'(?=[A-Za-zÀ-ÿ])", "\u2019", text)
    return text


def post_fix(text):
    for k, v in POST_MAP.items():
        text = re.sub(r"\b%s\b" % k, v, text)
    text = CAMEL.sub(lambda m: m.group(1) + " " + m.group(2), text)
    text = re.sub(r"\S*#\S*", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return curl_quotes(text.strip())


def tr(text):
    if not text:
        return text
    return post_fix(_cache.get(text, text))


def summary_segments(text):
    """Split a Sommario into its en-dash separated segments (prefix, rest)."""
    body = re.sub(r"^Sommario\s*[:.]?\s*", "", text, flags=re.I)
    parts = re.split(r"\s+[—–]\s+|\s+-\s+(?=\d{1,2}\.|[a-z]\)|[IVX]{1,4}\.)", body)
    segs = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        m = re.match(r"^((?:\d{1,2}\.|[a-z]\)|[IVX]{1,4}\.)\s*)(.*)$", p)
        if m and m.group(2).strip():
            segs.append((m.group(1).strip(), m.group(2).strip()))
        else:
            segs.append(("", p))
    return segs


# --------------------------------------------------------------------------
# 5. PDF construction
# --------------------------------------------------------------------------

PW, PH = 17.0 * cm, 24.0 * cm
ML, MR = 2.30 * cm, 2.30 * cm
MT, MB = 2.40 * cm, 2.10 * cm
FW = PW - ML - MR
FH = PH - MT - MB

CREAM = Color(0.980, 0.964, 0.925)
INK = Color(0.102, 0.094, 0.086)
MUTED = Color(0.372, 0.353, 0.325)

SER, SERI = "Times-Roman", "Times-Italic"

try:
    import pyphen  # noqa: F401  (reportlab picks it up for hyphenation)
    HYPHEN = {"hyphenationLang": "en_GB", "embeddedHyphenation": 1,
              "uriWasteReduce": 0.3}
except ImportError:
    HYPHEN = {}

S = {}
S["body"] = ParagraphStyle("body", fontName=SER, fontSize=10.0, leading=12.7,
                           alignment=TA_JUSTIFY, firstLineIndent=17, textColor=INK,
                           **HYPHEN)
S["body0"] = ParagraphStyle("body0", parent=S["body"], firstLineIndent=0)
S["chapnum"] = ParagraphStyle("chapnum", fontName=SER, fontSize=17, leading=22,
                              alignment=TA_CENTER, textColor=INK, spaceAfter=14)
S["chaptitle"] = ParagraphStyle("chaptitle", fontName=SERI, fontSize=15, leading=20,
                                alignment=TA_CENTER, textColor=INK, spaceAfter=26)
S["sommario"] = ParagraphStyle("sommario", fontName=SER, fontSize=8.4, leading=10.8,
                               alignment=TA_JUSTIFY, textColor=INK, leftIndent=11,
                               firstLineIndent=-11, spaceAfter=26, **HYPHEN)
S["heading"] = ParagraphStyle("heading", fontName=SER, fontSize=10.5, leading=13.5,
                              alignment=TA_LEFT, textColor=INK,
                              spaceBefore=14, spaceAfter=6)
S["subheading"] = ParagraphStyle("subheading", parent=S["heading"])
S["footnote"] = ParagraphStyle("footnote", fontName=SER, fontSize=7.7, leading=9.4,
                               alignment=TA_JUSTIFY, firstLineIndent=11, textColor=INK,
                               **HYPHEN)
S["center"] = ParagraphStyle("center", fontName=SER, fontSize=13, leading=19,
                             alignment=TA_CENTER, textColor=INK, spaceAfter=6)
S["toc"] = ParagraphStyle("toc", fontName=SER, fontSize=8.8, leading=11.4,
                          alignment=TA_LEFT, textColor=INK, leftIndent=11,
                          firstLineIndent=-11)
S["tocnum"] = ParagraphStyle("tocnum", fontName=SER, fontSize=8.8, leading=11.4,
                             alignment=TA_RIGHT, textColor=INK)
S["pag"] = ParagraphStyle("pag", fontName=SERI, fontSize=8.4, leading=11,
                          alignment=TA_RIGHT, textColor=MUTED, spaceAfter=4)
S["toctitle"] = ParagraphStyle("toctitle", fontName=SER, fontSize=14, leading=19,
                               alignment=TA_CENTER, textColor=INK, spaceAfter=10)
S["tocchapnum"] = ParagraphStyle("tocchapnum", fontName=SER, fontSize=11.5, leading=15,
                                 alignment=TA_CENTER, textColor=INK, spaceBefore=12)
S["tocchaptitle"] = ParagraphStyle("tocchaptitle", fontName=SERI, fontSize=10.5,
                                   leading=13.5, alignment=TA_CENTER, textColor=INK,
                                   spaceAfter=8)

_REPL = {"\u00a0": " ", "\u02bc": "\u2019", "\u2032": "\u2019",
         "\u201e": "\u201c", "\u00ad": "", "\u2010": "-", "\u2011": "-"}


def sanitize(t):
    out = []
    for ch in t:
        ch = _REPL.get(ch, ch)
        if not ch:
            continue
        try:
            ch.encode("cp1252")
            out.append(ch)
        except UnicodeEncodeError:
            d = unicodedata.normalize("NFKD", ch)
            d = "".join(c for c in d if not unicodedata.combining(c))
            try:
                d.encode("cp1252")
                out.append(d)
            except UnicodeEncodeError:
                pass
    return "".join(out)


def esc(t):
    return html.escape(t, quote=False)


def P(text, style):
    return Paragraph(sanitize(esc(text)), style)


def PM(markup, style):
    return Paragraph(sanitize(markup), style)


def build_page_flowables(page):
    kind = page["kind"]
    if kind == "blank":
        return [Spacer(1, 2)]
    fl = []
    if kind == "display":
        fl.append(Spacer(1, FH * 0.22))
        for b in page["blocks"]:
            fl.append(P(b["_en"], S["center"]))
        return fl
    if kind == "toc":
        for b in page["blocks"]:
            t = b["type"]
            if t == "pag":
                fl.append(P("page", S["pag"]))
            elif t == "toctitle":
                fl.append(P(b["_en"], S["toctitle"]))
            elif t == "tocchapnum":
                fl.append(P(b["text"], S["tocchapnum"]))
            elif t == "tocchaptitle":
                fl.append(P(b["_en"], S["tocchaptitle"]))
            else:
                tbl = Table([[P(b["_en"], S["toc"]), P(b.get("num", ""), S["tocnum"])]],
                            colWidths=[FW - 28, 28])
                tbl.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ]))
                fl.append(tbl)
        return fl

    notes = []
    seen_note = False
    for b in page["blocks"]:
        t = b["type"]
        if t == "chapnum":
            fl.append(Spacer(1, FH * 0.10))
            fl.append(P(b["text"], S["chapnum"]))
        elif t == "chaptitle":
            fl.append(P(b["_en"], S["chaptitle"]))
        elif t == "sommario":
            inner = " \u2013 ".join(
                esc(("%s %s" % (pre, en)).strip()) for pre, en in b["_segs"])
            fl.append(PM("<i>Summary</i>: " + inner, S["sommario"]))
        elif t in ("heading", "subheading"):
            fl.append(PM("%s <i>%s</i>" % (esc(b["prefix"]), esc(b["_en"])), S[t]))
        elif t == "footnote":
            if not seen_note:
                notes.append(HRFlowable(width=FW * 0.30, thickness=0.5, color=MUTED,
                                        spaceBefore=0, spaceAfter=6, hAlign="LEFT"))
                seen_note = True
            mk = ("<super>%s</super> " % esc(b["no"])) if b.get("no") else ""
            notes.append(PM(mk + esc(b["_en"]), S["footnote"]))
        else:
            fl.append(P(b["_en"], S["body"] if b.get("indent", True) else S["body0"]))

    if notes:
        # the original anchors the note block to the foot of the text area
        gap = FH - measure(fl) - measure(notes) - 4
        fl.append(Spacer(1, gap if gap > 12 else 12))
        fl.extend(notes)
    return fl


def measure(flowables):
    total = 0.0
    for f in flowables:
        try:
            total += f.wrap(FW, FH)[1]
            total += f.getSpaceBefore() + f.getSpaceAfter()
        except Exception:
            total += 12
    return total


def make_on_page(headers):
    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(CREAM)
        canvas.rect(0, 0, PW, PH, stroke=0, fill=1)
        h = headers.get(canvas.getPageNumber())
        if h:
            y = PH - MT + 13
            canvas.setFillColor(MUTED)
            canvas.setFont(SERI, 8.7)
            canvas.drawCentredString(ML + FW / 2.0, y, sanitize(h["title"]))
            canvas.setFont(SER, 9.0)
            if h["side"] == "right":
                canvas.drawRightString(ML + FW, y, h["num"])
            else:
                canvas.drawString(ML, y, h["num"])
        canvas.restoreState()
    return on_page


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def load_ocr():
    raw_pages = {}
    for n in range(1, NPAGES + 1):
        p = os.path.join(OCRDIR, "page_%04d.txt" % n)
        if not os.path.exists(p):
            log("MISSING OCR for page %d -- running tesseract" % n)
            os.system("tesseract %s/interrights_%d.jpg %s -l ita 2>/dev/null"
                      % (IMGDIR, n, p[:-4]))
        raw_pages[n] = open(p, encoding="utf-8", errors="replace").read()
    return raw_pages


def learn_headers(raw_pages):
    """Titles that recur as the first line of many pages are running headers."""
    counts = Counter()
    variants = defaultdict(Counter)
    for n, raw in raw_pages.items():
        lines = [l for l in strip_garbage([l.rstrip() for l in raw.split("\n")]) if l.strip()]
        if not lines:
            continue
        c = split_header_candidate(fix_italian(lines[0]))
        if not c or len(c[0]) < 5:
            continue
        counts[norm_key(c[0])] += 1
        variants[norm_key(c[0])][c[0]] += 1

    groups = []
    for k in sorted([k for k, v in counts.items() if v >= 2], key=lambda x: -counts[x]):
        for g in groups:
            if difflib.SequenceMatcher(None, k, g[0]).ratio() >= 0.86:
                g[1].append(k)
                break
        else:
            groups.append((k, [k]))
    header_titles = {}
    for root, members in groups:
        if sum(counts[m] for m in members) < 3:
            continue
        allv = Counter()
        for m in members:
            allv.update(variants[m])
        best = fix_italian(allv.most_common(1)[0][0]).strip()
        for m in members:
            header_titles[m] = best
    return header_titles


def main():
    log("loading OCR")
    raw_pages = load_ocr()
    header_titles = learn_headers(raw_pages)
    log("running headers: %d variants -> %d canonical titles"
        % (len(header_titles), len(set(header_titles.values()))))
    for t in sorted(set(header_titles.values())):
        log("   HDR | %s" % t)

    pages = [parse_page(n, raw_pages[n], header_titles) for n in range(1, NPAGES + 1)]
    log("parsed: %s" % dict(Counter(p["kind"] for p in pages)))

    # folios sit at a near-constant offset from the scan index: repair gross
    # OCR slips only, so genuine discontinuities in the scans survive
    offs = Counter()
    for pg in pages:
        h = pg["header"]
        if h and h["numeric"]:
            offs[pg["n"] - int(h["num"])] += 1
    off = offs.most_common(1)[0][0] if offs else 15
    first_arabic = min([pg["n"] for pg in pages
                        if pg["header"] and pg["header"]["numeric"]
                        and abs(int(pg["header"]["num"]) - (pg["n"] - off)) <= 2]
                       or [16])
    rebuilt = 0
    for pg in pages:
        h = pg["header"]
        if not h:
            continue
        if pg["n"] < first_arabic:
            folio = pg["n"] - 1              # front matter is folioed in roman
            h["num"] = to_roman(folio)
        else:
            folio = pg["n"] - off
            if h["numeric"] and abs(int(h["num"]) - folio) <= 2:
                folio = int(h["num"])        # keep genuine discontinuities
            else:
                rebuilt += 1
            h["num"] = str(folio)
        h["side"] = "right" if folio % 2 else "left"
    log("folio offset %d (%d unreadable folios rebuilt)" % (off, rebuilt))

    # chapter numbers: the running-header titles appear in chapter order
    chap_order = []
    for pg in pages:
        h = pg["header"]
        if h and h["title"] not in chap_order:
            chap_order.append(h["title"])
    book_title = Counter(pg["header"]["title"] for pg in pages
                         if pg["header"]).most_common(1)[0][0]
    chap_order = [t for t in chap_order if t != book_title and t.lower() != "indice"]
    chap_no = {norm_key(t): i + 1 for i, t in enumerate(chap_order)}
    for pg in pages:
        titles = [b for b in pg["blocks"] if b["type"] == "chaptitle"]
        nums = [b for b in pg["blocks"] if b["type"] == "chapnum"]
        if not titles:
            continue
        key = norm_key(titles[0]["text"])
        n = chap_no.get(key)
        if n is None:
            close = difflib.get_close_matches(key, list(chap_no), 1, 0.78)
            n = chap_no[close[0]] if close else None
        if n is None:
            continue
        if nums:
            nums[0]["text"] = str(n)
        else:
            pg["blocks"].insert(pg["blocks"].index(titles[0]),
                                {"type": "chapnum", "text": str(n)})
    log("chapters: %s" % ", ".join("%d=%s" % (i + 1, t) for i, t in enumerate(chap_order)))

    # footnote numbering, restarted at every chapter opener
    fn = 0
    for pg in pages:
        if any(b["type"] == "chapnum" for b in pg["blocks"]):
            fn = 0
        for b in pg["blocks"]:
            if b["type"] != "footnote":
                continue
            mark = b.get("mark", "")
            if mark.isdigit() and fn < int(mark) <= fn + 8:
                fn = int(mark)
                b["no"] = str(fn)
            elif mark:
                fn += 1
                b["no"] = str(fn)
            else:
                b["no"] = ""

    # TOC folios must not go backwards; interpolate over OCR damage
    toc_entries = [b for pg in pages if pg["kind"] == "toc"
                   for b in pg["blocks"] if b["type"] == "toc"]
    vals = []
    for b in toc_entries:
        v = int(b["num"]) if b.get("num", "").isdigit() else None
        vals.append(v)
    for i, v in enumerate(vals):
        if v is None:
            continue
        prev = next((x for x in reversed(vals[:i]) if x is not None), None)
        nxt = next((x for x in vals[i + 1:] if x is not None), None)
        if prev is not None and v < prev and (nxt is None or v < nxt - 1):
            vals[i] = None
    for i, v in enumerate(vals):
        if v is not None:
            continue
        pi = next((j for j in range(i - 1, -1, -1) if vals[j] is not None), None)
        ni = next((j for j in range(i + 1, len(vals)) if vals[j] is not None), None)
        if pi is None and ni is None:
            continue
        if pi is None:
            vals[i] = vals[ni]
        elif ni is None:
            vals[i] = vals[pi]
        else:
            span = ni - pi
            vals[i] = int(round(vals[pi] + (vals[ni] - vals[pi]) * (i - pi) / span))
    for b, v in zip(toc_entries, vals):
        b["num"] = "" if v is None else str(v)

    strings = set(header_titles.values())
    for pg in pages:
        for b in pg["blocks"]:
            if b["type"] == "sommario":
                b["_segs_it"] = summary_segments(b["text"])
                strings.update(r for _, r in b["_segs_it"])
            elif b["type"] in ("chapnum", "pag", "tocchapnum"):
                continue
            else:
                strings.add(b["text"])
    translate_batch(strings)

    hdr_en = {t: tr(t) for t in set(header_titles.values())}
    for pg in pages:
        for b in pg["blocks"]:
            if b["type"] == "sommario":
                b["_segs"] = [(pre, tr(rest)) for pre, rest in b["_segs_it"]]
            elif b["type"] in ("chapnum", "pag", "tocchapnum"):
                continue
            else:
                b["_en"] = tr(b["text"])

    with open(os.path.join(WORK, "interrights_src.txt"), "w", encoding="utf-8") as f:
        for pg in pages:
            f.write("===== PAGE %d =====\n" % pg["n"])
            if pg["header"]:
                f.write("[header] %s | %s\n" % (pg["header"]["title"], pg["header"]["num"]))
            for b in pg["blocks"]:
                f.write("<%s> %s\n" % (b["type"], b.get("text", "")))
            f.write("\n")

    with open(os.path.join(WORK, "interrights_en.txt"), "w", encoding="utf-8") as f:
        for pg in pages:
            f.write("===== PAGE %d =====\n" % pg["n"])
            if pg["header"]:
                f.write("[header] %s | %s\n"
                        % (hdr_en[pg["header"]["title"]], pg["header"]["num"]))
            for b in pg["blocks"]:
                t = b["type"]
                if t == "sommario":
                    f.write("<summary> Summary: %s\n" % " \u2013 ".join(
                        ("%s %s" % (p, e)).strip() for p, e in b["_segs"]))
                elif t in ("chapnum", "tocchapnum"):
                    f.write("<%s> %s\n" % (t, b["text"]))
                elif t == "pag":
                    f.write("<pag> page\n")
                elif t in ("heading", "subheading"):
                    f.write("<%s> %s %s\n" % (t, b["prefix"], b["_en"]))
                elif t == "footnote":
                    f.write("<footnote> [%s] %s\n" % (b.get("no", ""), b["_en"]))
                elif t == "toc":
                    f.write("<toc> %s .... %s\n" % (b["_en"], b.get("num", "")))
                else:
                    f.write("<%s> %s\n" % (t, b["_en"]))
            f.write("\n")
    log("text dumps written")

    headers = {}
    for i, pg in enumerate(pages, start=1):
        if pg["header"]:
            headers[i] = {"title": hdr_en[pg["header"]["title"]],
                          "num": pg["header"]["num"], "side": pg["header"]["side"]}

    out = os.path.join(WORK, "interrights_en.pdf")
    doc = BaseDocTemplate(out, pagesize=(PW, PH), leftMargin=ML, rightMargin=MR,
                          topMargin=MT, bottomMargin=MB,
                          title="The International Protection of Human Rights",
                          author="Antonio Marchesi")
    frame = Frame(ML, MB, FW, FH, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0, id="main")
    doc.addPageTemplates([PageTemplate(id="pg", frames=[frame],
                                       onPage=make_on_page(headers))])

    story = []
    for i, pg in enumerate(pages):
        story.append(KeepInFrame(FW, FH, build_page_flowables(pg), mode="shrink"))
        if i != len(pages) - 1:
            story.append(PageBreak())
    log("building pdf")
    doc.build(story)
    shutil.copyfile(out, "/root/interrights_en.pdf")
    log("pdf written -> %s and /root/interrights_en.pdf" % out)


if __name__ == "__main__":
    main()
