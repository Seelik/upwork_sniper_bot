import logging
import re
import threading
import time
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)


def _safe_err(exc: BaseException) -> str:
    return str(exc).encode("ascii", errors="replace").decode("ascii")


async def _launch_browser(playwright):
    launch_args = {
        "headless": True,
    }
    last_error = None
    for channel in (None, "msedge", "chrome"):
        try:
            if channel is None:
                return await playwright.chromium.launch(**launch_args)
            return await playwright.chromium.launch(channel=channel, **launch_args)
        except (PlaywrightError, OSError) as exc:
            last_error = exc
            logger.warning("Browser launch failed (%s): %s", channel or "bundled", _safe_err(exc))
    raise RuntimeError(f"Could not launch browser: {_safe_err(last_error)}")


class SearchUnavailable(Exception):
    """The source did not return a readable result page."""


def check_page(status: int, title: str, url: str) -> None:
    if status in (401, 403, 429) or "/login" in url or any(
        term in title.lower() for term in ("just a moment", "cloudflare", "access denied", "log in")
    ):
        raise SearchUnavailable("access")
    if status >= 400:
        raise SearchUnavailable("network")


async def parse_upwork_rss(rss_url: str) -> list[dict[str, str]]:
    """Надежный парсер Upwork через HTML-страницу поиска с эмуляцией реального браузера."""
    jobs = []
    # Превращаем RSS-ссылку в обычный URL поиска
    search_url = rss_url.replace("/nx/search/jobs/rss", "/nx/search/jobs/")

    try:
        async with async_playwright() as p:
            browser = await _launch_browser(p)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800}
            )
            page = await context.new_page()

            try:
                response = await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
                check_page(response.status if response else 0, await page.title(), page.url)
                try:
                    await page.wait_for_selector(
                        "a[href*='/jobs/~'], a[href*='/freelance-jobs/apply/'], "
                        "a[data-test='job-title'], [data-test='no-results']",
                        timeout=12000,
                    )
                except PlaywrightError:
                    check_page(0, await page.title(), page.url)
                html_content = await page.content()
            finally:
                await browser.close()

            soup = BeautifulSoup(html_content, "html.parser")

            for anchor in soup.select("a[href]"):
                href = anchor["href"].strip()
                if href.startswith("/") and not href.startswith("//"):
                    href = "https://www.upwork.com" + href
                parts = urlsplit(href)
                if parts.scheme != "https" or parts.netloc not in {"www.upwork.com", "upwork.com"}:
                    continue
                if not parts.path.startswith(("/jobs/~", "/freelance-jobs/apply/", "/nx/jobs/~")):
                    continue
                title = anchor.get_text(" ", strip=True)
                if len(title) < 4:
                    continue
                card = anchor.find_parent(["article", "section"]) or anchor.find_parent(
                    attrs={"data-test": "JobTile"}
                )
                desc = card.select_one(
                    "[data-test='job-description-text'], [data-test='JobTileDescription'], "
                    "div.job-description, p.mb-0"
                ) if card else None
                link = "https://www.upwork.com" + parts.path
                jobs.append({"id": link, "link": link, "title": title, "published_at": "",
                                 "description": desc.get_text(" ", strip=True) if desc else title})
            if not jobs and not soup.select_one("[data-test='no-results']") and not re.search(
                r"no (jobs|results) found|we couldn't find any jobs", soup.get_text(" ", strip=True), re.IGNORECASE
            ):
                raise SearchUnavailable("layout")
    except (PlaywrightError, OSError, RuntimeError, ValueError) as exc:
        raise SearchUnavailable("network") from exc
    return list({job["link"]: job for job in jobs}.values())


_feed_lock = threading.Lock()
_feed = []
_refresh = 0.0


def remote_jobs(query: str) -> list[dict]:
    """Fetch a public feed at most once per six hours and match terms locally."""
    global _refresh
    with _feed_lock:
        if time.monotonic() >= _refresh:
            _refresh = time.monotonic() + 120
            try:
                response = requests.get("https://remotive.com/api/remote-jobs", timeout=12)
                response.raise_for_status()
                jobs = response.json()["jobs"]
                if not isinstance(jobs, list):
                    raise TypeError("Invalid feed")
                _feed[:] = [j for j in jobs if isinstance(j, dict) and
                            str(j.get("url")).startswith("https://remotive.com/remote-jobs/")]
                _refresh = time.monotonic() + 21600
            except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
                _refresh = time.monotonic() + 120
                _feed.clear()
                raise SearchUnavailable("feed") from exc
        if not _feed:
            raise SearchUnavailable("feed")
        rows = _feed.copy()
    groups = [[term.strip(' "') for term in part.split(" and ") if term.strip(' "')]
              for part in query.casefold().split(" or ")]
    results = []
    for job in rows:
        body = BeautifulSoup(str(job.get("description", "")), "html.parser").get_text(" ", strip=True)
        text = f"{job.get('title')} {job.get('tags')} {body}".casefold()
        if any(group and all(word in text for word in group) for group in groups):
            results.append(job)
    return results[:5]
