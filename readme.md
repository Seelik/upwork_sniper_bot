# Upwork Sniper Bot

A Telegram bot for freelancers who want to review a shortlist of jobs in English or Russian. Start a search, read the reason for each match and request an English proposal draft. You decide what to send. Marking a job as applied only updates SQLite.

[![Four screenshots of the Telegram bot](Upwork-Sniper-Bot.png)](Upwork-Sniper-Bot.png)

[Main menu](01-menu.png) · [Search settings](02-settings.png) · [Saved job](03-job.png) · [Draft proposal](04-draft.png)

The screenshots show a previously saved listing. The applied status is a local tracking label.

## Search options

- Use `/query`, `/filter` and `/settings` to configure the current session.
- **Start Search** checks Upwork. If access is restricted, open the search link in your browser. The bot does not bypass access controls.
- Send `/review` and a job description in one message for a one-off AI assessment. Omit confidential details. This sends the text to Groq and does not change saved jobs.
- `/remote` shows up to five keyword matches from [Remotive](https://remotive.com/). Its public feed is delayed by 24 hours and cached locally for six hours. This separate search does not use AI or save listings. Check location and eligibility on the original posting.

**Python 3.11+** / aiogram / Playwright / BeautifulSoup / SQLite / Groq API

## Try it offline

The demo uses four synthetic listings and fixed model replies. It runs the actual keyword filter, verdict parser, duplicate check and status updates against a temporary SQLite database. No tokens, browser installation or external services are needed after installing dependencies.

```sh
python -m pip install -r requirements.txt
python demo.py
```

```text
Offline demo | Looking for paid Python work
Python invoice bot     matched (Verdict: MATCHED)
Python internship      rejected (keyword filter)
Mobile app             rejected (Verdict: REJECTED)
Python invoice bot     duplicate skipped
Manual action simulated: marked #101 as applied. Nothing sent.
```

## How the bot works

1. Set a query in Telegram and describe the jobs you want in plain language.
2. Start a search. Playwright opens the search page and BeautifulSoup extracts titles, descriptions and links.
3. The bot checks SQLite for known links and skips excluded keywords before calling Groq.
4. Review matches, dismiss a listing or request a draft. The bot keeps a local record of your decisions.

## Run a private instance

Use a virtual environment and install the dependencies above. Run `python -m playwright install chromium`. Copy `.env.example` to `.env` and set `BOT_TOKEN` and `GROQ_API_KEY` locally. Run `python bot.py` and send `/start` in Telegram.

This is a personal project built with AI coding assistance. Search settings and job records are shared across chats. There is no user access control. Use only in a trusted environment. Job details and filter criteria are sent to Groq. Keep credentials and the local database out of Git.

Search runs on demand. Live results depend on page access, markup and model availability. Use only where automated access is permitted. The offline demo does not verify live integrations.

## Local checks

```sh
python -m pip install -r requirements-dev.txt
ruff check .
python -m unittest discover -s tests -v
python demo.py
```
