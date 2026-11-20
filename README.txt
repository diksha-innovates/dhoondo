================================================================================
DHOONDO - Find any Instagram reel you saved or reposted
================================================================================

Dhoondo (ढूँढो) is Hindi for "go find it!"

Search your saved and reposted Instagram reels in your own words - typos
and synonyms forgiven, no login, no AI required.

Live demo: add your Render link here
Docs: see the docs/ folder in this repository
Licence: MIT (see LICENSE)

Screenshots and demo GIF: see the docs/images/ folder.

================================================================================
1. WHAT IS THIS? (no coding knowledge needed)
================================================================================

You save reels on Instagram. You repost some of them too. Six months
later you remember "there was a reel about a cheap trip to Thailand" and
you have no way to find it - Instagram's Saved tab has no search box at
all, and your reposts aren't even grouped together anywhere.

Dhoondo is like a personal Google, but just for the reels you saved or
reposted. You give it your Instagram data (never your password), and it
lets you type what you remember, in plain words.

    you type                        Dhoondo shows
    -----------------------------    -------------------------------------
    weight loss                      HIIT workout, fat-loss meal prep,
                                      10k steps routine, sleep & fat loss...
    cheap thailand trip               Bangkok on a budget: 5 days, flights,
                                      hostels and street food...
    protien brekfast (typo!)          Protein breakfast ideas
    weight loss + Reposted tab        only the weight-loss reels you
                                       reposted, not the ones you just saved

================================================================================
2. WHAT IT CAN DO
================================================================================

  - Search in your own words - it doesn't need the exact caption text.
  - Understands topics (fitness, recipes, travel, money, AI tools, and
    more) without needing any AI configured.
  - Forgives typos and uses synonyms ("cheap" also matches "budget").
  - Filters: All / Saved / Reposted, plus topic chips.
  - Lets you add your own notes to any reel (handy since Instagram's
    export has no captions at all).
  - Imports everything at once from your Instagram data export, and
    works out which reels were saved vs. reposted - a reel that's both
    shows up once, not twice.
  - Private library per browser, no login, no tracking.
  - Optional AI enrichment (off by default; everything above works
    without it).
  - Works on a phone or a laptop.

================================================================================
3. HOW TO USE IT
================================================================================

WHAT YOU NEED
  - A phone or computer with a browser.
  - An Instagram account.
  - No app to install. Dhoondo NEVER asks for your Instagram password.

TRY IT FIRST
  Dhoondo opens on "Sample reels" - 61 made-up example reels. Try typing
  "weight loss", or "cheap thailand trip", or a typo like "protien
  brekfast". Try the Saved/Reposted tabs and the topic chips. Nothing
  here is your real data.

USE YOUR OWN REELS

  Step A - ask Instagram for your data
    1. Open Instagram, go to your profile, then the menu.
    2. Tap Accounts Center -> Your information and permissions ->
       Download your information.
    3. Choose "Some of your information".
    4. Tick "Saved" (and your reposts, if Instagram lists them
       separately for your account).
    5. Choose "Download to device".
    6. Format: JSON. Date range: All time.
    7. Submit the request.
    (If these buttons have moved, search "Download your information"
    inside Instagram's Settings - Instagram changes this menu often.)

  Step B - wait for the email
    Instagram emails you when the download is ready. This can take a
    few minutes or several hours, sometimes longer. The download link
    only lasts a few days, so don't wait too long. Don't unzip the file
    - Dhoondo reads the ZIP directly.

  Step C - put it into Dhoondo
    1. Switch to "My reels".
    2. Drop the ZIP file onto the drop zone (or click it to choose the
       file).
    3. Leave "Work it out for me" selected unless you know you're
       uploading a saved-only or reposts-only file.
    4. You'll see a message like "Added 240 reels (210 saved, 30
       reposted)".

  Step D - search
    Type it the way you'd describe it to a friend, not like a search
    engine. Use the Saved/Reposted tabs and topic chips to narrow it
    down. Tap a reel to see more, or to open it in Instagram.

MAKE YOUR SEARCHES BETTER: ADD NOTES
  Instagram's export does not include captions, so a freshly imported
  reel can only be found by its creator's name until you add a note.
  Tap a reel and write a short note - for example "paneer recipe mom
  liked" or "abs workout, 10 min, no equipment" - and it becomes
  searchable by those words.

ADD ONE REEL AT A TIME
  On Instagram, tap Share -> Copy link on any reel. In Dhoondo, tap
  "Add a reel link", paste it, choose "I saved it" or "I reposted it",
  and optionally add a caption or notes.

================================================================================
4. WHERE IT WORKS
================================================================================

  - Phones, tablets and laptops.
  - Android, iPhone, Windows, Mac and Linux, in Chrome, Safari, Edge,
    Firefox or Samsung Internet.
  - Both reels and posts (instagram.com/reel/, /p/, /reels/, /tv/).
  - Saved reels, including ones organised into Instagram collections.
  - Reposted reels, whether they came from the export or were added by
    hand.
  - A reel that's both saved and reposted shows up once, tagged as both.
  - English and Hinglish words (paneer, chai, naukri, vajan, paisa, ...).
  - Spelling mistakes in your search.
  - Re-importing the same export twice - duplicates are skipped, and a
    later reposts file merges into reels you already have.
  - Up to 10,000 reels per library.

================================================================================
5. WHERE IT DOES NOT WORK (YET)
================================================================================

  - It never logs into Instagram and never asks for your password.
  - No automatic captions - Instagram's export doesn't include them,
    so freshly imported reels need your notes to become fully
    searchable.
  - It doesn't watch or listen to the video itself.
  - No stories, highlights, DMs, liked reels, or your own posts.
  - No automatic syncing - you re-import when you want fresh data.
  - Your library lives in one browser's local storage: it won't follow
    you to another device or browser, and clearing site data erases it.
  - Uploads over 25 MB are rejected - request just "Saved" instead of
    your whole account export, or upload the saved_posts.json file on
    its own.
  - The HTML version of the export only partly works - choose JSON.
  - Hindi written in Devanagari script only partly works in search.
  - The in-app video preview only works for reels that are still public.
  - It needs an internet connection.

================================================================================
6. PROBLEMS AND FIXES
================================================================================

  "That JSON file looks broken. Re-download it from Instagram."
    The file got corrupted or edited. Request a fresh export.

  "That ZIP file can't be opened. Try downloading it again."
    Same as above - re-download rather than trying to repair it.

  "No saved or reposted reels found in that file."
    Make sure your export included "Saved" (and reposts, if separate),
    and that you chose JSON, not HTML.

  "Upload the Instagram export (.zip or .json), a .csv, or a .txt list
  of links."
    You uploaded a file type Dhoondo doesn't recognise.

  "File is over 25 MB."
    Request just "Saved" instead of your whole account, or upload
    saved_posts.json by itself rather than the full ZIP.

  Reposts are missing from my download
    Instagram doesn't list reposts separately for every account. Add
    them by hand with "Add a reel link" -> "I reposted it", or upload a
    text file of links and choose "Reels I reposted" from the dropdown.

  "My reels" is empty
    You're on a different browser or device than the one you imported
    into, or you cleared this browser's site data. Import again here.

  Search finds nothing
    Try fewer or more common words. If a reel has no caption yet, add a
    note to it - that's usually why it isn't showing up.

  A reel won't play in the preview
    The embed only works for reels that are still public on Instagram.

================================================================================
7. YOUR PRIVACY
================================================================================

  - Dhoondo only reads the saved/reposts parts of whatever you upload -
    it ignores messages, stories, and everything else in an export.
  - No login, no tracking scripts, no ads.
  - Each browser gets a private, randomly generated library that no one
    else can see or guess.
  - "Delete my library" removes your data from Dhoondo. It does not
    touch anything on Instagram.

================================================================================
8. QUICK QUESTIONS
================================================================================

  Is it free?
    Yes.

  Is it made by Instagram / Meta?
    No. Dhoondo is an independent project. It only uses the official
    "Download your information" export Instagram already provides.

  Will I get banned for using this?
    No - Dhoondo never logs into your account or automates Instagram.
    It only reads a file you downloaded yourself.

  Can it change anything on my Instagram?
    No. Dhoondo is read-only with respect to Instagram; it can't post,
    delete, or edit anything there.

  Does it use AI?
    Only if you choose to turn it on (see FOR DEVELOPERS below). Topic
    tagging, typo tolerance and synonyms all work with AI switched off.

================================================================================
9. FOR DEVELOPERS
================================================================================

RUN LOCALLY
    git clone https://github.com/diksha-innovates/dhoondo.git
    cd dhoondo
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements-dev.txt
    uvicorn app.main:app --reload
    # open http://localhost:8000      (the app)
    # open http://localhost:8000/docs (interactive API docs)

RUN WITH DOCKER
    docker compose up --build

RUN THE TESTS
    pytest -q
    ruff check app tests

DEPLOYING
    platform              how
    ---------------------  -------------------------------------------
    Render                 render.yaml is detected automatically by
                           Render's Blueprint deploy.
    Railway / Fly.io       build the Dockerfile and attach a volume at
                           /data so DHOONDO_DB_PATH survives redeploys.
    Any VPS                docker compose up -d, with Caddy or Nginx
                           in front for HTTPS.

TURNING ON AI
    Set these environment variables (see .env.example):
      DHOONDO_AI_API_KEY        your API key
      DHOONDO_AI_BASE_URL       any OpenAI-compatible base URL
      DHOONDO_AI_CHAT_MODEL     a chat model for topic/keyword tagging
      DHOONDO_AI_EMBED_MODEL    an embedding model for semantic search
    Leave DHOONDO_AI_API_KEY empty to run with no AI at all - search,
    topic tagging and typo tolerance all still work.

ARCHITECTURE (see docs/ARCHITECTURE.txt for the full version)

   Browser (HTML/CSS/JS)
        |  X-Workspace header
        v
   FastAPI routes (app/main.py)  -- thin, no logic
        |
        v
   Dhoondo service (app/service.py)
     |-- importers.py   ZIP / JSON / CSV / links, saved vs reposted
     |-- topics.py      offline topic tagger, related topics, synonyms
     |-- ai.py          OPTIONAL tags + embeddings (OpenAI-compatible)
     |-- search.py      hybrid ranking, per-user index cache
     '-- store.py       ReelStore interface -> SQLite now, Postgres later

SEARCH SIGNALS (see docs/ARCHITECTURE.txt for the full formula)

    signal    what it catches                      example
    --------  ------------------------------------  -----------------------
    word      shared words/bigrams, weighted by      "weight loss" matches
              how much of the query is covered        a caption saying
                                                       "lose weight"
    char      character 3-5 grams, forgiving typos    "protien" matches
                                                       "protein"
    topic     offline topic tags, plus related        "fitness" also
              topics at half strength                 surfaces "Healthy
                                                        eating" reels
    meaning   AI embedding similarity (only when       a caption and a
              AI is configured)                        query that mean the
                                                        same thing, phrased
                                                        differently

PROJECT STRUCTURE

    dhoondo/
      app/
        config.py      settings from environment variables
        models.py       Reel and SearchHit data classes
        store.py        ReelStore interface + SQLite implementation
        importers.py    ZIP/JSON/CSV/text -> Reel objects
        topics.py       offline topic tagger
        ai.py           optional AI tagging + embeddings
        search.py       hybrid search + per-workspace cache
        service.py      the Dhoondo class tying it all together
        main.py         FastAPI routes
        static/         the frontend (HTML/CSS/JS, no build step)
      tests/            pytest suite (core logic + API)
      docs/             this project's own documentation, as .txt files

API

    method  path                  what it does
    ------  --------------------  -------------------------------------
    GET     /api/health            {"ok": true, "ai_enabled": bool}
    GET     /api/stats             counts, topics, read-only flag
    GET     /api/search            q, topic, source, limit
    GET     /api/reels              offset, limit (newest first)
    POST    /api/reels              add one reel by link
    PATCH   /api/reels/{id}         edit caption/notes/creator/collection
    DELETE  /api/reels/{id}         remove one reel
    POST    /api/import             upload a file (multipart)
    DELETE  /api/workspace          wipe the whole library
    Every /api route except /api/health requires an X-Workspace header.

ROADMAP
    [x] reposts, alongside saved reels
    [ ] a browser extension to read captions Instagram's export omits
    [ ] Whisper transcripts of the video audio
    [ ] a PWA share target (share a reel straight into Dhoondo)
    [ ] Google sign-in, so a library follows you across devices
    [ ] Postgres + pgvector for search at a larger scale

Further reading: docs/IDEA.txt, docs/ARCHITECTURE.txt,
docs/SCALING.txt, docs/INTERVIEW_NOTES.txt.

================================================================================
Built by Diksha - https://github.com/diksha-innovates - MIT License
================================================================================
