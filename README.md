# Daily Greek lesson bot

Every morning at 8:00 (Istanbul time) the bot sends you on Telegram:

1. **Verb of the day** with its present tense, etymology and a tip
2. **Word of the day** (noun or adjective) with article, plural and etymology
3. **Two sentences about Greece** using both words, with hidden translations
4. **Quiz:** pick the right verb ending in a sentence (εγώ / εσύ / … / αυτοί)
5. **Quiz:** pick the right article (ο / η / το), the plural, or the adjective ending
6. **Review quiz:** a word from a few days ago, so old words come back

Every evening at about 18:00 it also sends a **test of the day: 50 quiz questions** on the words of
lessons 1-6 (`quiz_words.json`, 792 words) and the song «Ψυχεδέλεια» (46 words, marked `"focus": true`):
20 song questions, 20 new lesson words and 10 lesson words for review, half "what does this Greek
word mean?" and half "how do you say this in Greek?". The wrong answers come from the same topic, so it is
not too easy. All 792 lesson words go round in about 40 days, then it starts again in a new order of questions.
**Wrong answers come back:** every 20 minutes (08:00-23:40 Istanbul) the bot checks your answers and sends
again, marked 🔁, every quiz you answered wrong, until you answer it right. This works for the morning lesson too.
To get a test right now: *Actions → Daily Greek lesson → Run workflow*, action `quiz`.

All the words of the morning lesson come from *Ταξίδι στην Ελλάδα 1*, units 1-5. See `VOCABULARY.md` for the full list.
To add or fix words, edit `vocab.json`.

## Files

| File | What it is |
|---|---|
| `bot.py` | The bot. Plain Python, no extra packages needed. |
| `vocab.json` | All verbs and words with etymology, examples and quiz sentences. |
| `VOCABULARY.md` | The same list, easy to read. |
| `quiz_words.json` | The 792 words of lessons 1-6 (Greek, pronunciation, Russian, lesson, topic) for the daily test. |
| `.github/workflows/daily-lesson.yml` | The alarm clock: runs the bot every day at 05:00 UTC = 08:00 Istanbul. |

## Setup (about 15 minutes, free)

You need a free GitHub account. GitHub runs the bot for you once a day; your computer can stay off.

1. **Make a private repository** on GitHub (for example `greek-bot`) and upload all the files in this folder,
   including the `.github` folder.
2. **Save your bot token as a secret** (never paste it in a chat or a file):
   in the repository go to *Settings → Secrets and variables → Actions → New repository secret*.
   Name: `TELEGRAM_BOT_TOKEN`, value: the token BotFather gave you.
3. **Find your chat id:** open your bot in Telegram and press *Start* (or send it "hi").
   Then in GitHub open *Actions → Daily Greek lesson → Run workflow*, choose action `chatid`, and run it.
   Open the finished run: the log shows `chat id: 123456789`.
4. **Save the chat id as a second secret:** name `TELEGRAM_CHAT_ID`, value the number from step 3.
5. *(Optional)* Under *Settings → Secrets and variables → Actions → Variables* add
   `STUDENT_NAME` (used in the greeting) and `START_DATE` (the date of lesson 1, like `2026-11-30`).
6. **Test it:** *Actions → Daily Greek lesson → Run workflow* with action `send`. The lesson arrives in Telegram within a minute.

That's it. From now on it runs by itself every morning.

## Good to know

- GitHub sometimes starts scheduled jobs 5-15 minutes late, so the lesson may come at 8:05-8:15.
- There are 61 verbs and 77 words. When the list ends, it starts again from the beginning, so you keep repeating.
- Every Greek word, verb form and sentence comes with a Russian-letter pronunciation in [brackets] (see `translit.py`).
- To try a lesson on your computer without sending it: `python bot.py preview 10`.
