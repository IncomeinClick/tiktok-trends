"""
TikTok Creative Center Scraper using Playwright route interception.

Strategy: Intercept the internal API requests that the page makes naturally,
modify the country_code and limit parameters on-the-fly, then capture the response.
"""

import asyncio
import json
import logging
import random
from datetime import datetime
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from playwright.async_api import async_playwright

from backend.config import SCRAPE_DELAY_MAX, SCRAPE_DELAY_MIN
from backend.database import (
    create_scrape_run,
    init_db,
    save_creators,
    save_hashtags,
    save_music,
    update_scrape_run,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("/root/tiktok-trends/logs/scraper.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

PAGES = {
    "hashtag": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en",
    "music": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/music/pc/en",
    "creator": "https://ads.tiktok.com/business/creativecenter/inspiration/popular/creator/pc/en",
}

# API URL patterns and their country parameter names
API_PATTERNS = {
    "hashtag": {"match": "hashtag/list", "country_param": "country_code"},
    "music": {"match": "sound/rank_list", "country_param": "country_code", "exclude": "filters"},
    "creator": {"match": "creator/list", "country_param": "creator_country"},
}

LIMITS = {
    "hashtag": 50,
    "music": 10,  # Music API has lower max limit
    "creator": 50,
}

# Where the items live in the API response
DATA_KEYS = {
    "hashtag": "list",
    "music": "sound_list",
    "creator": "creators",
}


async def scrape_category(context, category, country_code):
    """Scrape a single category for a single country using route interception."""
    page = await context.new_page()
    pattern = API_PATTERNS[category]
    limit = LIMITS[category]
    data_key = DATA_KEYS[category]
    captured_items = []
    seen = False  # Only capture once (avoid duplicates from double API calls)

    async def handle_route(route):
        nonlocal seen
        url = route.request.url
        if "creative_radar_api" in url and pattern["match"] in url:
            # Modify the request parameters
            parsed = urlparse(url)
            params = parse_qs(parsed.query)
            if country_code:
                params[pattern["country_param"]] = [country_code]
            else:
                # Global: remove country param to get worldwide data
                params.pop(pattern["country_param"], None)
            params["limit"] = [str(limit)]
            new_query = urlencode(params, doseq=True)
            new_url = urlunparse(parsed._replace(query=new_query))

            log.info(f"Intercepted {category} API -> country={country_code}, limit={limit}")

            try:
                response = await route.fetch(url=new_url)
                body = await response.body()
                data = json.loads(body)

                if not seen:
                    items = data.get("data", {}).get(data_key, [])
                    if items:
                        captured_items.extend(items)
                        log.info(f"Got {len(items)} {category} items")
                        seen = True

                await route.fulfill(response=response, body=body)
            except Exception as e:
                log.warning(f"Route fetch error: {e}")
                await route.continue_()
        else:
            await route.continue_()

    await page.route("**/*", handle_route)

    try:
        # Add country param to URL to hint at the page (even if page ignores it)
        page_url = PAGES[category]
        if country_code:
            page_url += f"?countryCode={country_code}"
        await page.goto(page_url, wait_until="networkidle", timeout=45000)
        await asyncio.sleep(random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX))

        # If no items captured via API interception, try SSR fallback
        if not captured_items:
            log.info(f"No {category} items from API, trying SSR __NEXT_DATA__...")
            ssr_items = await extract_ssr_data(page, category)
            if ssr_items:
                captured_items.extend(ssr_items)
                log.info(f"Got {len(ssr_items)} {category} items from SSR")
    except Exception as e:
        log.error(f"Page load error for {category}: {e}")

    await page.close()
    return captured_items


async def extract_ssr_data(page, category):
    """Extract data from __NEXT_DATA__ as fallback when API interception fails."""
    try:
        items = await page.evaluate("""(category) => {
            const el = document.querySelector('#__NEXT_DATA__');
            if (!el) return [];
            const data = JSON.parse(el.textContent);
            const pp = data.props?.pageProps;
            if (!pp) return [];

            // Path 1: Direct data (music page uses this)
            const direct = pp.data;
            if (direct) {
                for (const key of ['soundList', 'sound_list', 'list', 'creators']) {
                    if (direct[key] && direct[key].length > 0) return direct[key];
                }
            }

            // Path 2: Dehydrated state (hashtag/creator pages)
            const queries = pp.dehydratedState?.queries || [];
            for (const q of queries) {
                const d = q.state?.data;
                if (!d) continue;

                // Infinite query pattern: data.pages[].list
                if (d.pages && d.pages.length > 0) {
                    const allItems = [];
                    for (const page of d.pages) {
                        if (page.list) allItems.push(...page.list);
                    }
                    if (allItems.length > 0) return allItems;
                }

                // Direct list pattern
                for (const key of ['list', 'sound_list', 'soundList', 'creators']) {
                    if (d[key] && d[key].length > 0) return d[key];
                }
            }

            return [];
        }""", category)

        return items if items else []
    except Exception as e:
        log.warning(f"SSR extraction error: {e}")
        return []


def normalize_hashtags(raw_items):
    items = []
    for i, item in enumerate(raw_items):
        rank_diff_type = item.get("rank_diff_type", item.get("rankDiffType", "same"))
        # Convert numeric types: 1=new, 2=up, 3=down, 4=same
        type_map = {"1": "new", "2": "up", "3": "down", "4": "same"}
        if str(rank_diff_type) in type_map:
            rank_diff_type = type_map[str(rank_diff_type)]

        items.append({
            "rank": item.get("rank", i + 1),
            "name": item.get("hashtag_name", item.get("hashtagName", "")),
            "publish_count": item.get("publish_cnt", item.get("publishCnt", 0)),
            "video_views": item.get("video_views", item.get("videoViews", 0)),
            "trend_values": item.get("trend", []),
            "industry": item.get("industry_value", item.get("industryValue", "")),
            "rank_diff": item.get("rank_diff", item.get("rankDiff", 0)) or 0,
            "rank_diff_type": rank_diff_type,
        })
    return items


def normalize_music(raw_items):
    items = []
    for i, item in enumerate(raw_items):
        items.append({
            "rank": item.get("rank", i + 1),
            "name": item.get("title", item.get("song_name", "")),
            "artist": item.get("author", ""),
            "duration": item.get("duration", 0),
            "trend_values": item.get("trend", []),
            "rank_diff": item.get("rank_diff", item.get("rankDiff", 0)) or 0,
        })
    return items


def normalize_creators(raw_items):
    items = []
    for i, item in enumerate(raw_items):
        items.append({
            "rank": i + 1,
            "name": item.get("nick_name", item.get("nickname", "")),
            "follower_count": item.get("follower_cnt", 0),
            "liked_count": item.get("liked_cnt", 0),
            "avatar_url": item.get("avatar_url", ""),
        })
    return items


NORMALIZERS = {
    "hashtag": normalize_hashtags,
    "music": normalize_music,
    "creator": normalize_creators,
}

SAVERS = {
    "hashtag": save_hashtags,
    "music": save_music,
    "creator": save_creators,
}


async def run_scraper():
    """Main scraper entry point."""
    init_db()
    log.info("=" * 60)
    log.info(f"Starting scrape at {datetime.now().isoformat()}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        regions = [("TH", "Thailand"), ("", "Global")]

        for region_code, region_name in regions:
            log.info(f"\n--- Region: {region_name} ---")
            cc = region_code if region_code else ""

            # Fresh context per region to avoid stale page cache
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            )

            for category in ["hashtag", "music", "creator"]:
                db_region = region_code or "GLOBAL"
                run_id = create_scrape_run(db_region, category)

                try:
                    raw_items = await scrape_category(context, category, cc)
                    items = NORMALIZERS[category](raw_items)

                    if items:
                        SAVERS[category](items, db_region, run_id)
                        update_scrape_run(run_id, "success", len(items))
                        log.info(f"Saved {len(items)} {category} for {region_name}")
                    else:
                        update_scrape_run(run_id, "empty", 0)
                        log.warning(f"No {category} for {region_name}")
                except Exception as e:
                    update_scrape_run(run_id, "error", 0)
                    log.error(f"{category} error for {region_name}: {e}")

                await asyncio.sleep(random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX))

            await context.close()

        await browser.close()

    log.info(f"\nScrape completed at {datetime.now().isoformat()}")
    log.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_scraper())
