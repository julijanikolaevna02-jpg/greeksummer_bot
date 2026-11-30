"""Greek -> Russian (Cyrillic) pronunciation transcription.

Rules of thumb used:
  θ and δ are kept as θ and δ (they sound like English "th" in think / this).
  γ before е/и sounds like й; elsewhere it is a soft, breathy г.
  Stress is shown with an accent mark (́ ).
"""
import re
import unicodedata

ACUTE = "́"
STRESSED = {"ά": "α", "έ": "ε", "ή": "η", "ί": "ι", "ό": "ο", "ύ": "υ", "ώ": "ω", "ΐ": "ϊ", "ΰ": "ϋ"}
VOWELS = set("αεηιουωϊϋ")
VOICED = set("βγδζλμνρ")
CONS = {"β": "в", "γ": "г", "δ": "δ", "ζ": "з", "θ": "θ", "κ": "к", "λ": "л", "μ": "м", "ν": "н",
        "ξ": "кс", "π": "п", "ρ": "р", "σ": "с", "ς": "с", "τ": "т", "φ": "ф", "χ": "х", "ψ": "пс"}
FRONT = ("ε", "ι", "η", "υ", "ει", "οι", "αι", "υι")
IOT = {"а": "я", "э": "е", "у": "ю", "о": "о"}
OVERRIDES = {"μπαμπάς": "баба́с", "μπαμπά": "баба́", "ντ": "д"}


def _letters(word):
    """Split into (base letter, stressed?) pairs."""
    out = []
    for ch in word:
        if ch in STRESSED:
            out.append((STRESSED[ch], True))
        else:
            out.append((ch, False))
    return out


def word(w):
    low = w.lower()
    if low in OVERRIDES:
        res = OVERRIDES[low]
    else:
        res = _word(low)
    if w[:1].isupper():
        res = res[:1].upper() + res[1:]
    return res


def _word(w):
    L = _letters(w)
    n = len(L)
    seq = []  # list of [text, kind, stressed]; kind: "v" vowel, "i" i-vowel, "c" consonant, "y" й-sound
    i = 0

    def b(k):
        return L[k][0] if 0 <= k < n else ""

    while i < n:
        c, s = L[i]
        nxt, s2 = (L[i + 1] if i + 1 < n else ("", False))
        pair = c + nxt
        # vowel digraphs
        if pair in ("αι", "ει", "οι", "υι", "ου") and nxt not in "ϊϋ":
            sound = {"αι": "э", "ου": "у"}.get(pair, "и")
            seq.append([sound, "i" if sound == "и" else "v", s or s2])
            i += 2
            continue
        if c in "αεη" and nxt == "υ":
            v = {"α": "а", "ε": "э", "η": "и"}[c]
            after = b(i + 2)
            cons = "в" if (after in VOWELS or after in VOICED or after in STRESSED.values()) and after else "ф"
            seq.append([v, "v", s or s2])
            seq.append([cons, "c", False])
            i += 2
            continue
        if c in VOWELS:
            v = {"α": "а", "ε": "э", "η": "и", "ι": "и", "ο": "о", "υ": "и", "ω": "о", "ϊ": "и", "ϋ": "и"}[c]
            seq.append([v, "i" if v == "и" and c not in "ϊϋ" else "v", s])
            i += 1
            continue
        # consonant clusters
        start = (i == 0)
        if pair == "μπ":
            seq.append(["б" if start else "мб", "c", False]); i += 2; continue
        if pair == "ντ":
            seq.append(["д" if start else "нд", "c", False]); i += 2; continue
        if pair == "γκ":
            seq.append(["г" if start else "нг", "c", False]); i += 2; continue
        if pair == "γγ":
            seq.append(["нг", "c", False]); i += 2; continue
        if pair == "γχ":
            seq.append(["нх", "c", False]); i += 2; continue
        if pair == "τσ":
            seq.append(["ц", "c", False]); i += 2; continue
        if pair == "τζ":
            seq.append(["дз", "c", False]); i += 2; continue
        if c == nxt and c in CONS:  # double consonant
            i += 1
            continue
        if c == "γ":
            rest = "".join(x for x, _ in L[i + 1:i + 3])
            if any(rest.startswith(f) for f in FRONT):
                seq.append(["й", "y", False]); i += 1; continue
            seq.append(["г", "c", False]); i += 1; continue
        if c in "σς":
            seq.append(["з" if nxt in VOICED and nxt else "с", "c", False]); i += 1; continue
        if c in CONS:
            seq.append([CONS[c], "c", False]); i += 1; continue
        seq.append([c, "x", False]); i += 1

    # glides: unstressed и between (consonant or й) and a vowel becomes ь / й + iotated vowel
    out = []
    k = 0
    while k < len(seq):
        t, kind, st = seq[k]
        if kind == "i" and not st and k + 1 < len(seq) and seq[k + 1][1] in ("v", "i") and seq[k + 1][0] != "и" and k > 0:
            prev = out[-1] if out else None
            v, _, vst = seq[k + 1]
            if prev and prev[1] == "y":  # γι + vowel -> я / йо / ю / е
                prev[0] = ""
                text = {"а": "я", "э": "е", "у": "ю", "о": "йо"}[v]
            elif prev and prev[1] == "c":
                text = "ь" + IOT[v] if v != "о" else "ьо"
            else:
                out.append([t, kind, st]); k += 1; continue
            out.append([text, "v", vst])
            k += 2
            continue
        if kind == "y" and k + 1 < len(seq) and seq[k + 1][1] == "i":
            # γι / γη + consonant: й + и -> "йи"
            out.append([t, kind, st]); k += 1; continue
        out.append([t, kind, st])
        k += 1
    return "".join(t + (ACUTE if st else "") for t, _, st in out)


GREEK_WORD = re.compile(r"[Ͱ-Ͽἀ-῿]+")


def text(s):
    s = unicodedata.normalize("NFC", s)
    return GREEK_WORD.sub(lambda m: word(m.group(0)), s)
