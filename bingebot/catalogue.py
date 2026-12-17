"""A small hand-made catalogue of real shows.

Runtimes are typical episode lengths in minutes, rounded. `platform` is SAMPLE data
for teaching: streaming availability in India changes often, so do not treat it as truth.
"""
import json
import os
import re

from . import config

# (title, language, year, episode_minutes, genres, moods, platform, synopsis)
_RAW = [
    # ---- Hindi ----
    ("Panchayat", "Hindi", 2020, 35, "comedy, drama", "light, wholesome, comforting, funny, slow-burn",
     "Prime Video", "An engineering graduate takes a job as a village panchayat secretary in rural Uttar Pradesh and slowly learns to belong."),
    ("Kota Factory", "Hindi", 2019, 40, "drama", "relatable, stressful, hopeful, motivating, exam-stress",
     "Netflix", "Students in Kota grind through IIT-JEE coaching while a mentor teaches them what the exam can't."),
    ("Gullak", "Hindi", 2019, 25, "comedy, family", "light, nostalgic, wholesome, comforting, funny, short-episodes",
     "SonyLIV", "Everyday chaos and love in a middle-class Mishra family in a small North Indian town."),
    ("Scam 1992", "Hindi", 2020, 50, "drama, biography", "gripping, inspiring, intense, thought-provoking",
     "SonyLIV", "The rise and fall of stockbroker Harshad Mehta during the 1992 Indian securities scam."),
    ("Sacred Games", "Hindi", 2018, 50, "crime, thriller", "dark, intense, gripping, violent",
     "Netflix", "A police officer has 25 days to stop a catastrophe, guided by a gangster's cryptic calls."),
    ("Mirzapur", "Hindi", 2018, 50, "crime, action", "violent, intense, gritty, binge",
     "Prime Video", "A power struggle over the carpet-trade and opium empire of a mafia family in Mirzapur."),
    ("The Family Man", "Hindi", 2019, 45, "action, thriller, comedy", "funny, thrilling, binge, relatable",
     "Prime Video", "A middle-class intelligence officer juggles secret missions and ordinary family life."),
    ("Delhi Crime", "Hindi", 2019, 50, "crime, drama", "dark, serious, intense, thought-provoking",
     "Netflix", "Delhi police investigate the 2012 gang rape case and the manhunt that followed."),
    ("TVF Pitchers", "Hindi", 2015, 35, "comedy, drama", "relatable, hopeful, funny, friendship, motivating",
     "TVF Play", "Four friends quit their jobs to launch a startup and find out how hard that really is."),
    ("Permanent Roommates", "Hindi", 2014, 25, "romance, comedy", "light, romantic, funny, short-episodes, cute",
     "TVF Play", "A long-distance couple moves toward marriage while navigating family and career pressure."),
    ("Made in Heaven", "Hindi", 2019, 50, "drama", "glamorous, emotional, thought-provoking, stylish",
     "Prime Video", "Two Delhi wedding planners handle big weddings and their own secrets."),
    ("Little Things", "Hindi", 2016, 25, "romance, comedy", "light, romantic, cozy, cute, short-episodes",
     "Netflix", "A young couple living together in Mumbai figures out love, work and the small moments in between."),
    ("Jamtara: Sabka Number Ayega", "Hindi", 2020, 35, "crime, drama", "gripping, edgy, binge, thought-provoking",
     "Netflix", "Village youngsters run a phishing racket from Jamtara until a politician and a cop interfere."),
    ("Aspirants", "Hindi", 2021, 40, "drama", "nostalgic, emotional, motivating, exam-stress, friendship, sad-but-hopeful",
     "Prime Video", "Three friends prepare for the UPSC exam and years later reckon with the choices they made."),
    ("College Romance", "Hindi", 2018, 25, "comedy, romance", "light, funny, relatable, youthful, short-episodes",
     "SonyLIV", "Three college friends deal with relationships, heartbreak and growing up in Delhi."),
    ("Paatal Lok", "Hindi", 2020, 45, "crime, thriller", "dark, gripping, gritty, thought-provoking",
     "Prime Video", "A burnt-out policeman investigates a plot to kill a famous journalist and uncovers India's underbelly."),
    ("Rocket Boys", "Hindi", 2022, 45, "drama, biography", "inspiring, hopeful, nostalgic, thought-provoking, friendship",
     "SonyLIV", "Vikram Sarabhai and Homi Bhabha build India's space and nuclear programmes."),
    ("Bandish Bandits", "Hindi", 2020, 40, "music, romance, drama", "soulful, romantic, emotional, musical, calming",
     "Prime Video", "A young pop singer and a classical musician's grandson clash and fall in love in Jodhpur."),
    ("Criminal Justice", "Hindi", 2019, 45, "legal, thriller", "gripping, tense, serious",
     "Hotstar", "A young cab driver is accused of murder and a struggling lawyer takes up his case."),
    ("Dahaad", "Hindi", 2023, 45, "crime, thriller", "dark, gripping, serious, binge",
     "Prime Video", "A Rajasthan police officer hunts a serial killer while confronting caste and prejudice."),
    ("The Railway Men", "Hindi", 2023, 50, "drama, history", "emotional, inspiring, tense, sad-but-hopeful",
     "Netflix", "Railway workers act selflessly during the 1984 Bhopal gas tragedy."),
    ("Mind the Malhotras", "Hindi", 2019, 30, "comedy, family", "light, funny, relatable, short-episodes",
     "Prime Video", "A modern Delhi couple and their kids deal with marriage counselling and everyday mess."),
    ("Yeh Meri Family", "Hindi", 2018, 30, "comedy, family", "nostalgic, light, wholesome, funny, short-episodes",
     "TVF Play", "A boy in 1998 Indore grows up with his family, cricket and a first crush."),
    ("Tripling", "Hindi", 2016, 30, "comedy, drama", "light, funny, family, travel, short-episodes",
     "TVF Play", "Three estranged siblings go on a road trip together and slowly reconnect."),
    # ---- English ----
    ("Ted Lasso", "English", 2020, 30, "comedy, sport", "uplifting, wholesome, hopeful, funny, comforting, light",
     "Apple TV+", "An American football coach with endless optimism is hired to coach an English football club."),
    ("Brooklyn Nine-Nine", "English", 2013, 22, "comedy, crime", "light, funny, comforting, short-episodes, binge",
     "Netflix", "A goofy detective and his deadpan captain work in a New York police precinct."),
    ("Schitt's Creek", "English", 2015, 22, "comedy", "light, heartwarming, funny, comforting, short-episodes",
     "Netflix", "A rich family loses everything and must live in a small town motel."),
    ("The Good Place", "English", 2016, 22, "comedy, fantasy", "funny, clever, light, thought-provoking, short-episodes",
     "Netflix", "A woman wakes up in the afterlife and realises she was sent there by mistake."),
    ("Parks and Recreation", "English", 2009, 22, "comedy", "light, funny, hopeful, comforting, short-episodes",
     "Prime Video", "An endlessly enthusiastic civil servant tries to improve her town of Pawnee."),
    ("Friends", "English", 1994, 22, "comedy, romance", "nostalgic, light, comforting, funny, short-episodes",
     "Netflix", "Six friends navigate life and love in New York City."),
    ("Abbott Elementary", "English", 2021, 22, "comedy", "light, heartwarming, funny, hopeful, short-episodes",
     "Hotstar", "Teachers at an underfunded Philadelphia public school try to make a difference."),
    ("Fleabag", "English", 2016, 27, "comedy, drama", "witty, dark-comedy, emotional, sad-but-hopeful, short-episodes",
     "Prime Video", "A sharp, messy young woman in London talks straight to the camera about grief and love."),
    ("Chernobyl", "English", 2019, 60, "drama, history", "intense, serious, haunting, gripping, thought-provoking",
     "Hotstar", "The 1986 nuclear disaster and the people who tried to contain it."),
    ("Breaking Bad", "English", 2008, 47, "crime, drama", "intense, dark, gripping, binge",
     "Netflix", "A chemistry teacher with cancer starts making methamphetamine to support his family."),
    ("Black Mirror", "English", 2011, 60, "sci-fi, anthology", "dark, thought-provoking, unsettling, standalone-episodes",
     "Netflix", "Standalone stories about how technology can twist human behaviour."),
    ("The Bear", "English", 2022, 35, "drama, comedy", "stressful, intense, emotional, gripping, short-episodes",
     "Hotstar", "A fine-dining chef returns to Chicago to run his family's sandwich shop."),
    ("Heartstopper", "English", 2022, 45, "romance, drama", "sweet, cozy, hopeful, romantic, heartwarming",
     "Netflix", "Two British schoolboys become friends and then more."),
    ("Never Have I Ever", "English", 2020, 30, "comedy, drama", "relatable, funny, emotional, desi, youthful, short-episodes",
     "Netflix", "An Indian-American teen in California deals with grief, school and dating."),
    ("Derry Girls", "English", 2018, 25, "comedy", "funny, light, nostalgic, youthful, short-episodes",
     "Netflix", "Teenage girls and one English cousin get into trouble in Northern Ireland during the Troubles."),
    ("Normal People", "English", 2020, 30, "romance, drama", "sad, tender, emotional, sad-but-hopeful",
     "Hotstar", "Two Irish teenagers circle each other through school and university for years."),
    ("After Life", "English", 2019, 28, "comedy, drama", "sad-but-hopeful, grief, dark-comedy, healing, short-episodes",
     "Netflix", "A widower decides to be rude to everyone until he slowly rediscovers reasons to live."),
    ("Arcane", "English", 2021, 40, "animation, fantasy", "gripping, stylish, emotional, binge",
     "Netflix", "Two sisters end up on opposite sides of a conflict between rich Piltover and poor Zaun."),
    ("Avatar: The Last Airbender", "English", 2005, 23, "animation, adventure", "comforting, hopeful, adventurous, nostalgic, short-episodes",
     "Netflix", "A boy who can control all four elements tries to end a century-long war."),
    ("The Queen's Gambit", "English", 2020, 55, "drama", "gripping, stylish, inspiring, binge",
     "Netflix", "An orphan chess prodigy fights addiction and rivals on her way to the top."),
    ("Dark", "German", 2017, 55, "sci-fi, mystery", "intense, mind-bending, dark, thought-provoking, binge",
     "Netflix", "A missing child in a German town unravels a time-travel mystery across generations."),
    ("Sex Education", "English", 2019, 50, "comedy, drama", "funny, heartfelt, youthful, relatable",
     "Netflix", "A shy teenager and his sex-therapist mother run an underground advice clinic at school."),
    ("Only Murders in the Building", "English", 2021, 35, "comedy, mystery", "light, funny, cozy, short-episodes",
     "Hotstar", "Three neighbours who love true crime podcasts investigate a death in their building."),
    ("Succession", "English", 2018, 60, "drama", "sharp, dark-comedy, intense, gripping",
     "Hotstar", "A media dynasty's children fight over who will inherit the empire."),
    ("Severance", "English", 2022, 50, "sci-fi, thriller", "mind-bending, unsettling, gripping, thought-provoking",
     "Apple TV+", "Office workers have their memories surgically split between work and personal life."),
]

FIELDS = ("title", "language", "year", "episode_minutes", "genres", "moods", "platform", "synopsis")
BUILTIN_SHOWS = [dict(zip(FIELDS, row)) for row in _RAW]
TMDB_FILE = config.DATA_DIR / "netflix_catalogue.json"


def _load():
    """Local catalogue: the TMDB snapshot if it exists, else the hand-made list.
    With TMDB_API_KEY set, searches go to TMDB live and this is only the fallback.
    Set BINGEBOT_CATALOGUE=builtin to force the hand-made list (the offline tests do this).
    """
    if os.environ.get("BINGEBOT_CATALOGUE", "").lower() != "builtin" and TMDB_FILE.exists():
        try:
            shows = json.loads(TMDB_FILE.read_text())
            if shows and all(all(s.get(f) for f in FIELDS) for s in shows):
                return shows
        except (OSError, ValueError):
            pass
    return BUILTIN_SHOWS


SHOWS = _load()

_BY_KEY = {}


def _key(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower().replace("'", "")).strip()


for _s in SHOWS:
    _BY_KEY[_key(_s["title"])] = _s


def find(title):
    """Case- and punctuation-insensitive exact lookup among known shows. Returns the show dict or None.
    Known = the local catalogue plus every title a live TMDB search has returned in this process.
    """
    return _BY_KEY.get(_key(title or ""))


def remember(shows):
    """Register live TMDB results so find() accepts them (keeps the 'no invented titles' check)."""
    for s in shows:
        _BY_KEY[_key(s["title"])] = s


def lookup(title):
    """find(), then an exact-title live lookup on TMDB when live mode is on. Returns the show or None."""
    show = find(title)
    if show or not config.live_tmdb() or not (title or "").strip():
        return show
    from . import tmdb  # local import: tmdb is optional
    try:
        show = tmdb.lookup_title(title, _key)
    except tmdb.TMDBError:
        return None
    if show:
        remember([show])
    return show


_KIND_ALIASES = {"tv": "tv", "show": "tv", "shows": "tv", "series": "tv", "movie": "movie", "movies": "movie", "film": "movie", "films": "movie"}
def normalize_kind(value):
    """'tv' or 'movie' for the common spellings, None for 'no preference' (None, '', 'any', 'both')."""
    v = str(value or "").strip().lower()
    if v in ("", "any", "both", "all"):
        return None
    if v not in _KIND_ALIASES:
        raise ValueError("kind must be 'tv', 'movie' or 'any'")
    return _KIND_ALIASES[v]
def kind_of(show):
    """The hand-made catalogue is all series, so a row without a `kind` is a TV show."""
    return show.get("kind") or "tv"
LANGUAGE_CHOICES = ("Hindi", "English")
def normalize_languages(value):
    """List like ['Hindi'] or ['Hindi', 'English'] from a string or list (case-insensitive).
    None for no preference (None, '', 'any', 'both'). Any other language raises ValueError."""
    if value is None:
        return None
    items = [value] if isinstance(value, str) else list(value)
    out = []
    for item in items:
        v = str(item).strip().lower()
        if v in ("", "any", "both", "all"):
            return None
        match = next((name for name in LANGUAGE_CHOICES if name.lower() == v), None)
        if match is None:
            raise ValueError("language must be 'hindi', 'english' or 'any'")
        if match not in out:
            out.append(match)
    return out or None
def lang_arg(text):
    """argparse `type=` for --lang: case-insensitive Hindi/English."""
    try:
        return normalize_languages(text)[0]
    except (ValueError, TypeError):
        import argparse
        raise argparse.ArgumentTypeError("choose hindi or english")
def noun(kind, languages=None, plural=True):
    """'Hindi movies', 'TV shows', 'English or Hindi shows and movies'... for prompts and messages."""
    base = {"movie": "movies" if plural else "movie", "tv": "TV shows" if plural else "TV show"}.get(
        kind, "shows and movies" if plural else "show or movie")
    return (" or ".join(languages) + " " if languages else "") + base
def document(show):
    """The text we embed and retrieve for a show."""
    minutes = show.get("episode_minutes")
    if not minutes:
        length = ""
    elif show.get("kind") == "movie":
        length = f"The film runs about {minutes} minutes."
    else:
        length = f"Episodes run about {minutes} minutes."
    return (
        f"{show['title']} ({show['year']}, {show['language']}). "
        f"Genres: {show['genres']}. Mood: {show['moods']}. "
        f"About: {show['synopsis']} {length}"
    ).strip()
