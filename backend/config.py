import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "trends.db")
LOG_PATH = os.path.join(BASE_DIR, "logs", "scraper.log")

REGIONS = [
    {"code": "TH", "name": "Thailand 🇹🇭"},
    {"code": "", "name": "Global 🌍"},
]

CATEGORIES = ["hashtag", "music", "creator"]

CREATIVE_CENTER_URLS = {
    "hashtag": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en",
    "music": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/music/pc/en",
    "creator": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/creator/pc/en",
}

SCRAPE_PAGES = 3  # 20 items per page = 60 items per category
SCRAPE_DELAY_MIN = 2
SCRAPE_DELAY_MAX = 5

API_PORT = 8888
