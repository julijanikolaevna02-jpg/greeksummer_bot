#!/usr/bin/env python3
"""Daily Greek vocabulary bot for Telegram.

Every run sends one "lesson" to one chat:
  1. Verb of the day (meaning, present tense, etymology, tip)
  2. Word of the day (article, plural, etymology, tip)
  3. Two example sentences about Greece, with hidden translations
  4. Quiz: pick the right verb ending in a sentence
  5. Quiz: pick the right article / plural / adjective ending
  6. Quiz: review a word from a few days ago

No database is needed: the lesson number is the number of days since START_DATE,
so every day automatically moves on to the next verb and word, and the list
starts again from the beginning when it runs out.

Usage:
  python bot.py send            send today's lesson (used by the daily schedule)
  python bot.py send 5          send lesson number 5 (for testing)
  python bot.py preview [N]     print a lesson in the terminal, sends nothing
  python bot.py quiz [N]        send the daily 50-question test on the lessons 1-6 words
  python bot.py quizpreview [N] print that test in the terminal, sends nothing
  python bot.py song            send the song words and a test on all of them
  python bot.py recheck         send again every quiz answered wrong since the last check
  python bot.py chatid          show the chat id of whoever wrote to the bot

Settings (environment variables / GitHub secrets):
  TELEGRAM_BOT_TOKEN   the token from BotFather (keep it secret!)
  TELEGRAM_CHAT_ID     your chat id (run `python bot.py chatid` to find it)
  START_DATE           first lesson date, YYYY-MM-DD (optional, default 2026-11-29)
  STUDENT_NAME         name used in the greeting (optional)
  QUIZ_START_DATE      first day of the 50-question test, YYYY-MM-DD (optional, default 2026-12-06)
"""
import datetime as dt
import html
import json
import os
import random
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from translit import text as ru  # noqa: E402

HERE = Path(__file__).resolve().parent
TZ = ZoneInfo("Europe/Istanbul")
PRONOUNS = ["εγώ", "εσύ", "αυτός / αυτή / αυτό", "εμείς", "εσείς", "αυτοί / αυτές / αυτά"]
GENDER_NAME = {"m": "masculine (ο)", "f": "feminine (η)", "n": "neuter (το)", "mf": "masculine or feminine (ο / η)"}

VOCAB = json.loads((HERE / "vocab.json").read_text(encoding="utf-8"))
VERBS, WORDS = VOCAB["verbs"], VOCAB["words"]
NUMBERS = VOCAB.get("numbers", [])
TEXTS = VOCAB.get("texts", [])
TEXT_WORDS = [w for t in TEXTS for g in t["groups"] for w in g["words"]]
QUIZ_FILE = HERE / "quiz_words.json"
QUIZ_WORDS = json.loads(QUIZ_FILE.read_text(encoding="utf-8"))["words"] if QUIZ_FILE.exists() else []


def e(text):
    return html.escape(text, quote=False)


def tr(greek):
    """Greek text with its Russian transcription: 'μένω [мэ́но]'."""
    return f"{greek} [{ru(greek)}]"


def meaning(item):
    return item["english"]


def cut(text, limit):
    return text if len(text) <= limit else text[: limit - 1] + "…"


def lesson_number(today=None, var="START_DATE", default="2026-11-29"):
    start = dt.date.fromisoformat(os.environ.get(var) or default)
    today = today or dt.datetime.now(TZ).date()
    return max(0, (today - start).days)


# ---------- message builders ----------

def verb_card(v, n):
    name = os.environ.get("STUDENT_NAME", "").strip()
    hello = f"☀️ <b>Καλημέρα{', ' + e(name) if name else ''}!</b>  Lesson {n + 1}"
    table = "\n".join(f"{p:<20} {f:<13} [{ru(f)}]" for p, f in zip(PRONOUNS, v["forms"]))
    return (
        f"{hello}\n\n"
        f"🔤 <b>VERB OF THE DAY</b>\n"
        f"<b>{e(v['lemma'])}</b> [{e(ru(v['lemma']))}] — {e(meaning(v))}\n"
        f"<i>{e(v['type'])} · unit {v['unit']}</i>\n\n"
        f"<pre>{e(table)}</pre>\n"
        f"📜 <b>Etymology:</b> {e(v['etymology'])}\n\n"
        f"💡 {e(v['explanation'])}\n\n"
        f"<i>Транскрипция: θ и δ — как английское th (think / this), ударение: а́</i>"
    )


def word_title(w):
    if w["kind"] == "noun":
        return (f"<b>{e(w['singular'])}</b> [{e(ru(w['singular']))}]\n"
                f"plural: {e(w['plural'])} [{e(ru(w['plural']))}]\n"
                f"— {e(meaning(w))}")
    f = w["forms"]
    forms = "\n".join(f"{g}: {e(tr(f[k]))}" for g, k in (("♂", "m"), ("♀", "f"), ("⚪", "n")))
    return f"<b>{e(f['m'])}, {e(f['f'])}, {e(f['n'])}</b> — {e(meaning(w))}\n{forms}"


def word_card(w):
    kind = "NOUN" if w["kind"] == "noun" else "ADJECTIVE"
    return (
        f"📖 <b>WORD OF THE DAY</b> · {kind}\n"
        f"{word_title(w)}\n"
        f"<i>unit {w['unit']}</i>\n\n"
        f"📜 <b>Etymology:</b> {e(w['etymology'])}\n\n"
        f"💡 {e(w['explanation'])}"
    )


def sentences_card(v, w):
    return (
        "🇬🇷 <b>IN CONTEXT</b>  (tap the grey text to see the translation)\n\n"
        f"🔹 {e(v['example']['el'])}\n<i>[{e(ru(v['example']['el']))}]</i>\n<tg-spoiler>{e(v['example']['en'])}</tg-spoiler>\n\n"
        f"🔹 {e(w['example']['el'])}\n<i>[{e(ru(w['example']['el']))}]</i>\n<tg-spoiler>{e(w['example']['en'])}</tg-spoiler>"
    )


# ---------- quiz builders: (question, options, correct_index, explanation) ----------

def shuffled(rng, correct, wrong, k=3, show=tr):
    wrong = [x for x in dict.fromkeys(wrong) if x != correct]
    opts = [correct] + rng.sample(wrong, min(k, len(wrong)))
    rng.shuffle(opts)
    return [show(o) for o in opts], opts.index(correct)


def verb_quiz(v, rng):
    q = v["quiz"]
    opts, idx = shuffled(rng, q["answer"], v["forms"])
    question = f"✍️ Pick the right form of «{tr(v['lemma'])}»:\n\n{q['el']}\n[{ru(q['el'])}]"
    expl = f"{PRONOUNS[q['person']]} → {tr(q['answer'])}. {q['en']}"
    return question, opts, idx, expl


def word_quiz(w, n, rng):
    if w["kind"] == "adjective":
        q = w["quiz"]
        opts, idx = shuffled(rng, q["answer"], list(w["forms"].values()))
        question = f"🧩 Pick the right ending of «{tr(w['forms']['m'])}»:\n\n{q['el']}\n[{ru(q['el'])}]"
        expl = f"The noun is {GENDER_NAME[q['gender']]} → {tr(q['answer'])}. {q['en']}"
        return question, opts, idx, expl
    bare = w["singular"].split()[-1]
    if n % 2 == 0:  # gender day
        opts = ["ο [о]", "η [и]", "το [то]"] + (["ο / η (both)"] if w["gender"] == "mf" else [])
        correct = {"m": "ο [о]", "f": "η [и]", "n": "το [то]", "mf": "ο / η (both)"}[w["gender"]]
        question = f"🧩 Masculine, feminine or neuter?\nWhich article goes with «{tr(bare)}» ({meaning(w)})?"
        expl = f"{w['singular']} is {GENDER_NAME[w['gender']]}. Plural: {w['plural']}."
        return question, opts, opts.index(correct), expl
    opts, idx = shuffled(rng, w["plural"], w["wrong_plurals"])
    question = f"🧩 Singular → plural\nWhat is the plural of «{tr(w['singular'])}» ({meaning(w)})?"
    expl = f"{w['singular']} → {tr(w['plural'])}. {w['explanation']}"
    return question, opts, idx, expl


def review_quiz(n, rng):
    """Every day: review the verb from 3 days ago or the word from 7 days ago."""
    if n % 2 == 0 and n >= 3:
        item, pool, label = VERBS[(n - 3) % len(VERBS)], VERBS, "lemma"
    elif n >= 7:
        item, pool, label = WORDS[(n - 7) % len(WORDS)], WORDS, None
    elif n >= 3:
        item, pool, label = VERBS[(n - 3) % len(VERBS)], VERBS, "lemma"
    else:
        return None
    shown = item["lemma"] if label else (item["singular"] if item["kind"] == "noun" else item["forms"]["m"])
    others = [meaning(x) for x in pool if x is not item]
    opts, idx = shuffled(rng, meaning(item), others, show=lambda o: o)
    question = f"🔁 Review: what does «{tr(shown)}» mean?"
    expl = f"{tr(shown)} = {meaning(item)}. {item['example']['el']}"
    return question, opts, idx, expl


def numbers_card():
    rows = []
    for num, word, alt in NUMBERS:
        extra = f"  (или {alt} [{ru(alt)}])" if alt else ""
        rows.append(f"<b>{num}</b>  {e(word)} [{e(ru(word))}]{e(extra)}")
    return (
        "🔢 <b>NUMBERS 11–20</b>\n\n" + "\n".join(rows) + "\n\n"
        "💡 11 and 12 are special words. From 13 to 19 it's simply δέκα (10) + the number: "
        "δεκα-τρία (10+3), δεκα-πέντε (10+5), δεκα-οχτώ (10+8)…\n\n"
        "🇬🇷 Το λεωφορείο 15 πάει στο Σύνταγμα.\n"
        f"<i>[{e(ru('Το λεωφορείο δεκαπέντε πάει στο Σύνταγμα.'))}]</i>\n"
        "<tg-spoiler>Bus 15 goes to Syntagma.</tg-spoiler>"
    )


def number_quiz(rng, kind=None):
    num, word, _ = rng.choice(NUMBERS)
    kind = kind or rng.choice(["read", "say"])
    if kind == "read":
        opts, idx = shuffled(rng, str(num), [str(x[0]) for x in NUMBERS], show=lambda o: o)
        return f"🔢 Which number is «{tr(word)}»?", opts, idx, f"{tr(word)} = {num}"
    opts, idx = shuffled(rng, word, [x[1] for x in NUMBERS])
    return f"🔢 How do you say {num} in Greek?", opts, idx, f"{num} = {tr(word)}"


def numbers_lesson(seed):
    rng = random.Random(seed)
    return [numbers_card()], [number_quiz(rng, "read"), number_quiz(rng, "say"), number_quiz(rng, "read")]


def text_cards(t):
    lines = [f"📚 <b>NEW WORDS: {e(t['title'])}</b>"]
    for g in t["groups"]:
        lines.append(f"\n<b>{e(g['name'])}</b>")
        lines += [f"• {e(el)} [{e(ru(el))}] — {e(en)}" for el, en in g["words"]]
    story = (f"📖 <b>THE TEXT</b>\n\n{e(t['el'])}\n\n<i>[{e(ru(t['el']))}]</i>\n\n"
             f"<tg-spoiler>{e(t['en'])}</tg-spoiler>")
    return ["\n".join(lines), story]


def text_word_quiz(rng):
    el, en = rng.choice(TEXT_WORDS)
    opts, idx = shuffled(rng, en, [x[1] for x in TEXT_WORDS], show=lambda o: o)
    return f"📚 What does «{tr(el)}» mean?", opts, idx, f"{tr(el)} = {en}"


def text_test(seed, per_kind=8):
    """A big mixed test on one text: Greek → meaning, meaning → Greek, and fill in the blank."""
    rng = random.Random(seed)
    t = TEXTS[-1]
    words = t_words = [w for g in t["groups"] for w in g["words"]]
    picks = rng.sample(t_words, min(len(t_words), per_kind * 2))
    to_meaning, to_greek = picks[:per_kind], picks[per_kind:]
    quizzes = []
    for el, en in to_meaning:
        opts, idx = shuffled(rng, en, [x[1] for x in words], show=lambda o: o)
        quizzes.append((f"📚 What does «{tr(el)}» mean?", opts, idx, f"{tr(el)} = {en}"))
    for el, en in to_greek:
        opts, idx = shuffled(rng, el, [x[0] for x in words])
        quizzes.append((f"🇬🇷 How do you say «{en}» in Greek?", opts, idx, f"{en} = {tr(el)}"))
    for sent, en, ans, wrong in t.get("cloze", []):
        opts, idx = shuffled(rng, ans, wrong)
        quizzes.append((f"✍️ Fill in the gap:\n\n{sent}\n({en})", opts, idx,
                        f"{sent.replace('___', ans)} [{ru(sent.replace('___', ans))}]"))
    rng.shuffle(quizzes)
    head = (f"🧠 <b>BIG TEST: {e(t['title'])}</b>\n{len(quizzes)} questions: meanings, Greek words, "
            "and gaps from the text. Καλή επιτυχία! 🍀")
    return [head], quizzes


# ---------- daily 50-question test on the lessons 1-6 words ----------

def quiz_word_label(w):
    full = f"{w['el']} [{w['pron']}]"
    return full if len(full) <= 100 else w["el"]  # Telegram answers are at most 100 characters


def quiz_word_question(w, rng, to_greek):
    """One question on a lessons 1-6 word; wrong answers come from the same topic."""
    pool = [x for x in QUIZ_WORDS if x["topic"] == w["topic"] and x["ru"] != w["ru"] and x["el"] != w["el"]]
    if len(pool) < 3:
        pool = [x for x in QUIZ_WORDS if x["ru"] != w["ru"] and x["el"] != w["el"]]
    wrong = rng.sample(pool, 3)
    opts = [w] + wrong
    rng.shuffle(opts)
    idx = opts.index(w)
    where = f"урок {w['lesson']}" if w.get("lesson") else w["topic"]
    expl = f"{quiz_word_label(w)} = {w['ru']} · {where}"
    if to_greek:
        return (f"🇬🇷 Как по-гречески «{w['ru']}»?", [quiz_word_label(x) for x in opts], idx, expl)
    return (f"📚 Что значит «{w['el']}» [{w['pron']}]?", [x["ru"] for x in opts], idx, expl)


def song_words():
    return [w for w in QUIZ_WORDS if w.get("focus")]


def daily_quiz(n, total=50, new=20, focus_count=20):
    """Day n: `focus_count` questions on the words in focus (the song), then the next `new` words of
    lessons 1-6 in a fixed order (they all go round), plus review words from the ones already covered.
    Half the questions are Greek→Russian, half Russian→Greek."""
    rng = random.Random(n * 7919)
    focus = song_words()
    focus_picks = rng.sample(focus, min(focus_count, len(focus)))
    order = [w for w in QUIZ_WORDS if not w.get("focus")]
    random.Random(2026).shuffle(order)  # same fixed order every day
    count = len(order)
    new = min(new, total - len(focus_picks))
    start = (n * new) % count
    fresh = [order[(start + i) % count] for i in range(new)]
    seen = order[:start] if n * new < count else [w for w in order if w not in fresh]
    if len(seen) < total - new - len(focus_picks):  # first days: not much to review yet
        seen = [w for w in order if w not in fresh]
    review = rng.sample(seen, total - new - len(focus_picks))
    words = focus_picks + fresh + review
    rng.shuffle(words)
    quizzes = [quiz_word_question(w, rng, to_greek=i % 2 == 1) for i, w in enumerate(words)]
    covered = min(count, n * new + new)
    song = f"{len(focus_picks)} из песни «Ψυχεδέλεια», " if focus_picks else ""
    head = (f"🧠 <b>ТЕСТ ДНЯ: {len(quizzes)} вопросов</b>\n"
            f"{song}{new} новых слов уроков 1–6 и {len(review)} на повторение.\n"
            f"Пройдено слов уроков 1–6: {covered} из {count}. Καλή επιτυχία! 🍀")
    return [head], quizzes


def song_lesson(seed):
    """All the song words as a list, then a quiz on every one of them."""
    rng = random.Random(seed)
    words = song_words()
    lines = [f"🎵 <b>СЛОВА ИЗ ПЕСНИ «Ψυχεδέλεια»</b>\n"]
    lines += [f"• <b>{e(w['el'])}</b> [{e(w['pron'])}] — {e(w['ru'])}" for w in words]
    picks = words[:]
    rng.shuffle(picks)
    quizzes = [quiz_word_question(w, rng, to_greek=i % 2 == 1) for i, w in enumerate(picks)]
    return ["\n".join(lines)], quizzes


def quiz_day():
    """Day number of the 50-question test, counted from QUIZ_START_DATE (day 1 = 6 December 2026)."""
    return lesson_number(var="QUIZ_START_DATE", default="2026-12-06")


def text_lesson(seed):
    rng = random.Random(seed)
    return text_cards(TEXTS[-1]), [text_word_quiz(rng) for _ in range(4)]


def build_lesson(n):
    rng = random.Random(n)
    v, w = VERBS[n % len(VERBS)], WORDS[n % len(WORDS)]
    messages = [verb_card(v, n), word_card(w), sentences_card(v, w)]
    quizzes = [verb_quiz(v, rng), word_quiz(w, n, rng)]
    r = review_quiz(n, rng)
    if r:
        quizzes.append(r)
    if NUMBERS and n % 3 == 0:  # every third day: a numbers review
        quizzes.append(number_quiz(rng))
    if TEXT_WORDS and n % 3 != 0:  # other days: a word from the textbook texts
        quizzes.append(text_word_quiz(rng))
    return messages, quizzes


# ---------- Telegram ----------

def api(method, **params):
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip().strip('"').removeprefix("bot")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set.")
    data = urllib.parse.urlencode(
        {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in params.items()}
    ).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    import time
    for attempt in range(5):  # a long test sends many messages: retry short network hiccups
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as err:
            body = err.read().decode()
            if err.code == 429 and attempt < 4:  # too many messages: wait as Telegram asks
                time.sleep(json.loads(body).get("parameters", {}).get("retry_after", 5) + 1)
                continue
            sys.exit(f"Telegram error in {method}: {body}")
        except (urllib.error.URLError, ConnectionError, TimeoutError) as err:
            if attempt == 4:
                raise
            print(f"Network problem in {method} ({err}), retrying…")
            time.sleep(3 * (attempt + 1))


# ---------- voice (Greek text-to-speech) ----------

def make_voice(greek, slow=False):
    """Return MP3 bytes of Greek speech (Google text-to-speech via gTTS)."""
    import io
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(greek, lang="el", slow=slow).write_to_fp(buf)
    return buf.getvalue()


def send_voice(chat, greek, caption, slow=False):
    try:
        audio = make_voice(greek, slow)
    except Exception as err:  # never let audio problems stop the lesson
        print("Voice skipped:", repr(err))
        return
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip().strip('"').removeprefix("bot")
    boundary = "----greekbot" + str(random.randint(10**8, 10**9))
    parts = []
    for k, v in (("chat_id", str(chat)), ("caption", cut(caption, 1024))):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="voice"; filename="voice.mp3"\r\n'
                 f"Content-Type: audio/mpeg\r\n\r\n".encode() + audio + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendVoice", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        urllib.request.urlopen(req, timeout=60).read()
    except urllib.error.HTTPError as err:
        print("Voice not sent:", err.read().decode())


def lesson_voice_text(n):
    v, w = VERBS[n % len(VERBS)], WORDS[n % len(WORDS)]
    head = w["singular"] if w["kind"] == "noun" else ", ".join(w["forms"].values())
    return f"{v['lemma']}. {head}. {v['example']['el']} {w['example']['el']}"


def send(n, lesson=None, voice=None):
    chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not chat:
        sys.exit("TELEGRAM_CHAT_ID is not set. Run `python bot.py chatid` first.")
    messages, quizzes = lesson or build_lesson(n)
    for text in messages:
        api("sendMessage", chat_id=chat, text=text, parse_mode="HTML")
    if voice is None and lesson is None:
        voice = [(lesson_voice_text(n), "🔊 Listen: the verb, the word and both sentences", False)]
    for greek, caption, slow in voice or []:
        send_voice(chat, greek, caption, slow)
    import time
    for question, opts, idx, expl in quizzes:
        if len(quizzes) > 5:
            time.sleep(1.2)
        api("sendPoll", chat_id=chat, question=cut(question, 300),
            options=[{"text": cut(o, 100)} for o in opts],
            type="quiz", correct_option_id=idx, explanation=cut(expl, 200))
    print(f"Sent lesson {n + 1}: {VERBS[n % len(VERBS)]['lemma']} / {WORDS[n % len(WORDS)].get('singular', '')}")


RETRY_MARK = "🔁 Ещё раз: "


def recheck():
    """Send again every quiz question answered wrong since the last check.

    Telegram tells the bot the state of each quiz it sent (which answer got the vote) through
    getUpdates, so no database is needed. A question sent again is a new quiz, so if it is answered
    wrong again it comes back at the next check, until the answer is right."""
    chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    res = api("getUpdates", allowed_updates=["message", "poll"], timeout=0)
    updates = res.get("result", [])
    wrong, seen = [], set()
    for u in updates:
        poll = u.get("poll")
        if not poll or poll.get("type") != "quiz" or poll["id"] in seen or poll.get("total_voter_count", 0) == 0:
            continue
        seen.add(poll["id"])
        correct = poll.get("correct_option_id")
        if correct is not None and poll["options"][correct]["voter_count"] == 0:
            wrong.append(poll)
            chosen = [o["text"] for o in poll["options"] if o["voter_count"]]
            print("WRONG:", poll["question"].replace("\n", " "), "| chose:", ", ".join(chosen),
                  "| right:", poll["options"][correct]["text"])
    import time
    for poll in wrong:
        question = poll["question"]
        question = question if question.startswith(RETRY_MARK) else RETRY_MARK + question
        texts = [o["text"] for o in poll["options"]]
        answer = texts[poll["correct_option_id"]]
        random.shuffle(texts)  # new order, so the place of the answer can't be remembered
        params = dict(chat_id=chat, question=cut(question, 300), options=[{"text": t} for t in texts],
                      type="quiz", correct_option_id=texts.index(answer))
        if poll.get("explanation"):
            params["explanation"] = cut(poll["explanation"], 200)
        api("sendPoll", **params)
        time.sleep(1.2)
    if updates:  # mark these updates as handled, so they are not checked twice
        api("getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)
    print(f"Checked {len(seen)} answered quizzes, sent again {len(wrong)} answered wrong")


def preview(n):
    import re
    messages, quizzes = build_lesson(n)
    for text in messages:
        print(re.sub(r"</?[a-z-]+>", "", html.unescape(text)), "\n" + "-" * 60)
    for question, opts, idx, expl in quizzes:
        print("[QUIZ]", question)
        for i, o in enumerate(opts):
            print("   ", "✅" if i == idx else "▫️", o)
        print("    explanation:", expl, "\n" + "-" * 60)


def chatid():
    res = api("getUpdates")
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "")
             for u in res.get("result", []) if "message" in u}
    if not chats:
        print("No messages found. Open your bot in Telegram, press Start (or send 'hi'), then run this again.")
    for cid, name in chats.items():
        print(f"chat id: {cid}   ({name})")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "send"
    arg = int(sys.argv[2]) - 1 if len(sys.argv) > 2 else None
    if cmd == "send":
        send(arg if arg is not None else lesson_number())
    elif cmd == "preview":
        preview(arg if arg is not None else lesson_number())
    elif cmd == "numbers":
        send(0, numbers_lesson(lesson_number()))
        print("Sent the numbers lesson")
    elif cmd == "text":
        t = TEXTS[-1]
        send(0, text_lesson(lesson_number()), voice=[(t["el"], "🔊 " + t["title"], False),
                                                      (t["el"], "🐢 Slowly / медленно", True)])
        print("Sent the text lesson")
    elif cmd == "textaudio":
        chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
        t = TEXTS[-1]
        send_voice(chat, t["el"], "🔊 " + t["title"])
        send_voice(chat, t["el"], "🐢 Slowly / медленно", slow=True)
        print("Sent the text audio")
    elif cmd == "texttest":
        import time
        send(0, text_test(int(time.time())), voice=[])
        print("Sent the text test")
    elif cmd == "quiz":
        n = arg if arg is not None else quiz_day()
        send(n, daily_quiz(n), voice=[])
        print(f"Sent the daily test, day {n + 1}")
    elif cmd == "quizpreview":
        for question, opts, idx, expl in daily_quiz(arg if arg is not None else quiz_day())[1]:
            print(question, "|", " / ".join(("✅" if i == idx else "") + o for i, o in enumerate(opts)))
    elif cmd == "song":
        send(0, song_lesson(int(dt.datetime.now().timestamp())), voice=[])
        print("Sent the song words and test")
    elif cmd == "recheck":
        recheck()
    elif cmd == "chatid":
        chatid()
    else:
        sys.exit(__doc__)
