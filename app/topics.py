"""Offline "understanding" of a reel: which topics it's probably about.

This runs with no AI and no network call, so topic tagging always works
even when DHOONDO_AI_API_KEY is empty. ai.py can refine these tags later
when AI is turned on.
"""

from __future__ import annotations

import re
from functools import lru_cache

# name -> (emoji, signal words/phrases). A word ending in "*" matches as a
# prefix; otherwise it must match as a whole word or phrase. Keep this list
# in sync with the test fixtures in tests/test_core.py.
TOPICS: dict[str, tuple[str, list[str]]] = {
    "Weight loss": (
        "🔥",
        [
            "weight loss", "lose weight", "fat loss", "fat-loss", "burn fat",
            "belly fat", "calorie*", "deficit", "metabolism", "slim*", "lean",
            "cutting", "vajan", "10k steps", "fat burn*", "inches", "weight",
            "fat", "burns fat", "kg", "belly",
        ],
    ),
    "Workouts": (
        "🏋️",
        [
            "workout*", "exercise*", "hiit", "gym", "cardio", "squat*",
            "push-up*", "pushup*", "abs", "core", "dumbbell*", "yoga",
            "stretch*", "steps", "walk*", "run", "running", "plank",
            "mobility", "pilates", "strength",
        ],
    ),
    "Healthy eating": (
        "🥗",
        [
            "protein", "diet", "meal prep", "healthy", "nutrition", "salad",
            "macros", "breakfast", "high protein", "sugar", "oats",
            "smoothie", "fiber", "snack*",
        ],
    ),
    "Recipes": (
        "🍳",
        [
            "recipe*", "cook*", "bake*", "paneer", "dal", "curry", "biryani",
            "chai", "pasta", "dessert*", "kitchen", "ingredient*", "khana",
            "tiffin", "street food", "maggi", "sandwich", "pizza", "air fryer",
        ],
    ),
    "Sleep & wellness": (
        "😴",
        [
            "sleep", "insomnia", "rest", "recovery", "hydrat*", "water",
            "morning routine", "skin", "wellness", "habit*", "detox", "gut",
            "stress", "anxiety", "mental health", "meditat*", "breath*",
        ],
    ),
    "Travel": (
        "✈️",
        [
            "travel*", "trip", "itinerary", "flight*", "visa", "hotel*",
            "hostels", "budget trip", "goa", "manali", "ladakh", "bali",
            "thailand", "bangkok", "europe", "backpack*", "beach*",
            "mountain*", "trek*", "road trip", "hidden gem*", "cafe*",
        ],
    ),
    "Money & investing": (
        "💰",
        [
            "money", "invest*", "stock*", "mutual fund*", "sip", "saving*",
            "budget*", "tax*", "credit card*", "finance", "salary", "crypto",
            "loan*", "paisa", "passive income", "side hustle*", "fd", "retire*",
        ],
    ),
    "Career & jobs": (
        "💼",
        [
            "job*", "career", "resume", "cv", "interview*", "linkedin",
            "internship*", "hiring", "hr", "salary negotiation", "placement*",
            "offer letter", "naukri", "portfolio", "freelanc*", "remote work",
        ],
    ),
    "Coding & tech": (
        "💻",
        [
            "coding", "code", "python", "javascript", "react", "dsa",
            "leetcode", "github", "developer", "programming", "sql", "api",
            "web dev*", "app", "linux", "laptop", "data science",
            "machine learning", "tech",
        ],
    ),
    "AI tools": (
        "🤖",
        [
            "ai", "chatgpt", "claude", "gemini", "prompt*", "midjourney",
            "llm", "automation", "ai tool*", "agent*", "copilot", "n8n",
        ],
    ),
    "Study & productivity": (
        "📚",
        [
            "study", "studying", "exam*", "notes", "productiv*", "focus",
            "pomodoro", "time management", "notion", "upsc", "jee", "neet",
            "college", "learn*", "book*", "read*", "discipline", "procrastinat*",
        ],
    ),
    "Fashion & style": (
        "👗",
        [
            "outfit*", "fashion", "style", "styling", "ootd", "saree", "kurta",
            "sneaker*", "wardrobe", "aesthetic", "thrift*", "lehenga", "ethnic wear",
        ],
    ),
    "Skincare & grooming": (
        "🧴",
        [
            "skincare", "skin care", "sunscreen", "spf", "serum", "acne",
            "pimple*", "glow*", "hair*", "moisturi*", "face wash", "grooming",
            "beard", "skincare routine",
        ],
    ),
    "Home & DIY": (
        "🏠",
        [
            "room makeover", "decor", "diy", "home decor", "organi*",
            "cleaning", "plant*", "storage", "storage hack*", "rent",
            "apartment", "interior*", "makeover",
        ],
    ),
    "Business & startups": (
        "🚀",
        [
            "startup*", "business", "founder*", "saas", "marketing", "brand*",
            "sales", "business idea*", "saas idea*", "entrepreneur*", "d2c",
            "growth", "instagram growth", "content creator*",
        ],
    ),
    "Fun & memes": (
        "😂",
        ["meme*", "funny", "comedy", "lol", "relatable", "prank*", "joke*", "roast"],
    ),
    "Music & dance": (
        "🎵",
        [
            "song*", "music", "dance", "choreo*", "guitar", "singing",
            "playlist", "cover", "bollywood", "beat*",
        ],
    ),
}

TOPIC_EMOJI: dict[str, str] = {name: emoji for name, (emoji, _words) in TOPICS.items()}

# Searching one topic also pulls in these, at half strength.
RELATED: dict[str, list[str]] = {
    "Weight loss": ["Workouts", "Healthy eating"],
    "Workouts": ["Weight loss"],
    "Healthy eating": ["Weight loss", "Recipes"],
    "Recipes": ["Healthy eating"],
    "Money & investing": ["Career & jobs"],
    "AI tools": ["Coding & tech"],
    "Coding & tech": ["AI tools"],
    "Skincare & grooming": ["Sleep & wellness"],
}

# Query word -> words that are more likely to appear in captions.
SYNONYMS: dict[str, list[str]] = {
    "thailand": ["bangkok", "phuket"],
    "cheap": ["budget", "under", "₹"],
    "budget": ["cheap", "under"],
    "diet": ["meal", "nutrition", "calorie"],
    "abroad": ["visa", "europe", "international"],
    "job": ["interview", "resume", "hiring", "offer"],
    "food": ["recipe", "snack", "khana"],
    "exercise": ["workout", "hiit"],
    "chatgpt": ["ai", "prompt"],
    "money": ["finance", "invest", "saving"],
    "skin": ["skincare", "sunscreen", "acne"],
    "fat": ["weight", "calorie"],
    "fit": ["workout", "fitness"],
}


@lru_cache(maxsize=None)
def _compiled_patterns() -> dict[str, tuple[re.Pattern, ...]]:
    compiled: dict[str, tuple[re.Pattern, ...]] = {}
    for topic, (_emoji, words) in TOPICS.items():
        signals = list(words) + [topic.lower()]
        patterns = []
        for word in signals:
            word = word.lower()
            if word.endswith("*"):
                patterns.append(re.compile(r"\b" + re.escape(word[:-1]) + r"\w*", re.IGNORECASE))
            else:
                patterns.append(re.compile(r"\b" + re.escape(word) + r"\b", re.IGNORECASE))
        compiled[topic] = tuple(patterns)
    return compiled


def topic_scores(text: str) -> dict[str, int]:
    """Count, per topic, how many distinct signal patterns matched."""
    text = text or ""
    scores: dict[str, int] = {}
    for topic, patterns in _compiled_patterns().items():
        count = sum(1 for pattern in patterns if pattern.search(text))
        if count:
            scores[topic] = count
    return scores


def detect_topics(text: str, max_topics: int = 3) -> list[str]:
    scores = topic_scores(text)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [name for name, _count in ranked[:max_topics]]
