import sqlite3
import json
from backend.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS scrape_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    region TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT DEFAULT 'success',
    items_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS trending_hashtags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scrape_run_id INTEGER REFERENCES scrape_runs(id),
    rank INTEGER NOT NULL,
    hashtag_name TEXT NOT NULL,
    publish_count INTEGER,
    video_views INTEGER,
    trend_values TEXT,
    industry TEXT,
    rank_diff INTEGER DEFAULT 0,
    rank_diff_type TEXT DEFAULT 'same',
    region TEXT NOT NULL,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trending_music (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scrape_run_id INTEGER REFERENCES scrape_runs(id),
    rank INTEGER NOT NULL,
    song_name TEXT NOT NULL,
    artist TEXT,
    duration INTEGER,
    trend_values TEXT,
    rank_diff INTEGER DEFAULT 0,
    region TEXT NOT NULL,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trending_creators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scrape_run_id INTEGER REFERENCES scrape_runs(id),
    rank INTEGER NOT NULL,
    nickname TEXT NOT NULL,
    follower_count INTEGER,
    liked_count INTEGER,
    avatar_url TEXT,
    region TEXT NOT NULL,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_hashtags_region_date ON trending_hashtags(region, scraped_at);
CREATE INDEX IF NOT EXISTS idx_hashtags_name ON trending_hashtags(hashtag_name);
CREATE INDEX IF NOT EXISTS idx_music_region_date ON trending_music(region, scraped_at);
CREATE INDEX IF NOT EXISTS idx_creators_region_date ON trending_creators(region, scraped_at);
"""


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def save_hashtags(items, region, scrape_run_id):
    conn = get_db()
    for item in items:
        conn.execute(
            """INSERT INTO trending_hashtags
            (scrape_run_id, rank, hashtag_name, publish_count, video_views,
             trend_values, industry, rank_diff, rank_diff_type, region)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scrape_run_id,
                item.get("rank", 0),
                item.get("name", ""),
                item.get("publish_count", 0),
                item.get("video_views", 0),
                json.dumps(item.get("trend_values", [])),
                item.get("industry", ""),
                item.get("rank_diff", 0),
                item.get("rank_diff_type", "same"),
                region,
            ),
        )
    conn.commit()
    conn.close()


def save_music(items, region, scrape_run_id):
    conn = get_db()
    for item in items:
        conn.execute(
            """INSERT INTO trending_music
            (scrape_run_id, rank, song_name, artist, duration,
             trend_values, rank_diff, region)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scrape_run_id,
                item.get("rank", 0),
                item.get("name", ""),
                item.get("artist", ""),
                item.get("duration", 0),
                json.dumps(item.get("trend_values", [])),
                item.get("rank_diff", 0),
                region,
            ),
        )
    conn.commit()
    conn.close()


def save_creators(items, region, scrape_run_id):
    conn = get_db()
    for item in items:
        conn.execute(
            """INSERT INTO trending_creators
            (scrape_run_id, rank, nickname, follower_count, liked_count,
             avatar_url, region)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                scrape_run_id,
                item.get("rank", 0),
                item.get("name", ""),
                item.get("follower_count", 0),
                item.get("liked_count", 0),
                item.get("avatar_url", ""),
                region,
            ),
        )
    conn.commit()
    conn.close()


def create_scrape_run(region, category):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO scrape_runs (region, category) VALUES (?, ?)",
        (region, category),
    )
    run_id = cur.lastrowid
    conn.commit()
    conn.close()
    return run_id


def update_scrape_run(run_id, status, items_count):
    conn = get_db()
    conn.execute(
        "UPDATE scrape_runs SET status=?, items_count=? WHERE id=?",
        (status, items_count, run_id),
    )
    conn.commit()
    conn.close()


def get_latest_hashtags(region="TH", limit=50):
    conn = get_db()
    rows = conn.execute(
        """SELECT * FROM trending_hashtags
        WHERE region=? AND scraped_at = (
            SELECT MAX(scraped_at) FROM trending_hashtags WHERE region=?
        )
        ORDER BY rank ASC LIMIT ?""",
        (region, region, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_latest_music(region="TH", limit=50):
    conn = get_db()
    rows = conn.execute(
        """SELECT * FROM trending_music
        WHERE region=? AND scraped_at = (
            SELECT MAX(scraped_at) FROM trending_music WHERE region=?
        )
        ORDER BY rank ASC LIMIT ?""",
        (region, region, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_latest_creators(region="TH", limit=50):
    conn = get_db()
    rows = conn.execute(
        """SELECT * FROM trending_creators
        WHERE region=? AND scraped_at = (
            SELECT MAX(scraped_at) FROM trending_creators WHERE region=?
        )
        ORDER BY rank ASC LIMIT ?""",
        (region, region, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_hashtag_history(name, days=30):
    conn = get_db()
    rows = conn.execute(
        """SELECT rank, video_views, scraped_at, region FROM trending_hashtags
        WHERE hashtag_name=? AND scraped_at >= datetime('now', ?)
        ORDER BY scraped_at ASC""",
        (name, f"-{days} days"),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    conn = get_db()
    last_scrape = conn.execute(
        "SELECT MAX(scraped_at) as last FROM scrape_runs WHERE status='success'"
    ).fetchone()
    total_hashtags = conn.execute("SELECT COUNT(*) as c FROM trending_hashtags").fetchone()
    total_music = conn.execute("SELECT COUNT(*) as c FROM trending_music").fetchone()
    total_creators = conn.execute("SELECT COUNT(*) as c FROM trending_creators").fetchone()
    conn.close()
    return {
        "last_scrape": last_scrape["last"] if last_scrape else None,
        "total_hashtags": total_hashtags["c"],
        "total_music": total_music["c"],
        "total_creators": total_creators["c"],
    }
