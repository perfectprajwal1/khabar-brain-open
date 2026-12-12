"""Today's news, pulled from free RSS feeds, as the chain's story supply.

pk 2026-12-12 via main: "why is still planet story coming up" - the fact reserve is evergreen trivia and this is a
news channel. The chain has to pick today's news itself, with no manual topic and no fact reserve, so this module
is the supply: it polls the outlets' own RSS, and the story it returns is what the writer writes.

Free tier only, no key, no account: these are public RSS feeds. The article pages are public too, and they carry
the body text a claim's quote has to come from.

The rules this module keeps:
- a story is only offered when the SAME event appears on at least two independent publishers, because every claim
  needs a quote from each of two sources. A single-outlet story is returned flagged single_source and the caller
  must not use it.
- nothing is invented here: titles, summaries and links are the feed's own, and the body is the page's own text.
- one request per URL, no retry, a short timeout, and a User-Agent that says who is asking.
"""
from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request

FEEDS: tuple[tuple[str, str, str], ...] = (
    ("BBC Nepali", "https://feeds.bbci.co.uk/nepali/rss.xml", "bbc.com"),
    ("Onlinekhabar", "https://www.onlinekhabar.com/feed", "onlinekhabar.com"),
    ("Kathmandu Post", "https://kathmandupost.com/rss", "kathmandupost.com"),
    # 2026-12-12: a fourth independent publisher, because on the first poll NO Nepal story had a second source and
    # the two-publisher rule therefore dropped to a foreign weather story. Setopati is free and needs no key; it is
    # what turned today's automatic pick into a Nepal story. Ekantipur, Nepal Press and Annapurna Post answer 403 or
    # a redirect to a bot, so they are not listed: a feed that cannot be read is not a source.
    ("Setopati", "https://www.setopati.com/feed", "setopati.com"),
    # 2026-12-12 (main's yes): a fifth outlet. The four above carried exactly ONE two-publisher story between them
    # today and it yielded three propositions against a four-proposition floor; Ratopati's feed adds two more real
    # pairs on the same day. Free, no key, 30 items.
    ("Ratopati", "https://ratopati.com/feed", "ratopati.com"),
)
UA = "khabar-brain/1.0 (+news supply; one request per URL)"
TIMEOUT = 20


def get(url: str, timeout: int = TIMEOUT) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def _clean(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def parse_feed(raw: str, publisher: str) -> list[dict]:
    """The items of one RSS document. Only the feed's own fields; nothing is added or inferred."""
    items = []
    for block in re.findall(r"<item>(.*?)</item>", raw or "", re.S):
        def field(tag):
            m = re.search(r"<%s>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</%s>" % (tag, tag), block, re.S)
            return _clean(m.group(1)) if m else ""
        title, link = field("title"), field("link")
        if not title or not link:
            continue
        items.append({"publisher": publisher, "title": title, "summary": field("description"),
                      "url": link.strip(), "published": field("pubDate")})
    return items


# What this channel is for, in the words the outlets actually use. A story about Nepal, or one that touches a
# viewer's own money, health, travel, prices or rights, outranks a world story; recency only breaks ties inside
# that (main 2026-12-12: "newest two-publisher item" kept handing a Nepali audience world news).
TOPIC_WEIGHTS: tuple[tuple[int, tuple[str, ...]], ...] = (
    # Only tokens that can only mean Nepal. A generic "मन्त्रालय" (ministry) made a Maldives cyclone story rank
    # as Nepal news, because the Maldives has ministries too.
    (10, ("नेपाल", "नेपाली", "काठमाडौं", "काठमाडौ", "ललितपुर", "भक्तपुर", "पोखरा", "विराटनगर", "बुटवल",
          "धरान", "जनकपुर", "नेपालगन्ज", "राष्ट्र बैंक", "हिमाल", "तराई", "मधेस", "गण्डकी", "कोशी",
          "कर्णाली", "बागमती", "लुम्बिनी", "सुदूरपश्चिम", "सिंहदरबार", "राष्ट्रपति भवन")),
    (2, ("रुपैयाँ", "पैसा", "मूल्य", "महँगी", "तलब", "कर", "बैंक", "खाता", "बीमा", "ऋण", "स्वास्थ्य",
         "अस्पताल", "औषधि", "यातायात", "उडान", "बस", "टिकट", "अधिकार", "कानुन", "उपभोक्ता", "शिक्षा",
         "परीक्षा", "विद्यालय", "विश्वविद्यालय", "रोजगार", "विदेश", "नागरिकता", "राहदानी", "इन्धन",
         "पेट्रोल", "बिजुली", "खानेपानी", "महसुल", "सेवा", "अनुदान", "भत्ता")),
)


def rank_score(item: dict) -> tuple[int, int]:
    """How much this story is this channel's business, as (is_about_nepal, life_words).

    A story about Nepal outranks any story that is not, always: a foreign weather story that happens to use the
    words "citizen" and "disaster" was ranking above Nepali money stories, which is the opposite of what this
    channel is for. Inside a tier, the words that touch a viewer's own money, health, travel, prices or rights
    decide, and recency only breaks a tie after that.
    """
    text = (item.get("title") or "") + " " + (item.get("summary") or "")
    nepal = 1 if any(w in text for w in TOPIC_WEIGHTS[0][1]) else 0
    life = sum(1 for w in TOPIC_WEIGHTS[1][1] if w in text)
    return (nepal, life)


def _published_key(item: dict) -> float:
    """Recency as a tie-break only. An unparseable date sorts oldest; it never disqualifies a story."""
    import email.utils
    try:
        return email.utils.parsedate_to_datetime(item.get("published") or "").timestamp()
    except Exception:
        return 0.0


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[\u0900-\u097F]{3,}|[A-Za-z]{4,}", text or "")}


def same_story(a: dict, b: dict, floor: float = 0.34) -> bool:
    """Whether two items from different publishers describe the same event.

    Deliberately crude and explainable: the overlap of content words in the two titles, divided by the smaller
    title's word count. Two outlets wording the same event share the names and the nouns that carry it; two
    different stories do not. It never decides truth, only whether a second publisher exists to quote.
    """
    wa, wb = _words(a.get("title")), _words(b.get("title"))
    if not wa or not wb:
        return False
    return len(wa & wb) / min(len(wa), len(wb)) >= floor


def _ranked(items: list[dict], skip_titles: tuple[str, ...] = ()) -> list[dict]:
    live = [i for i in items if i.get("title") and i["title"] not in skip_titles]
    return sorted(live, key=lambda i: (rank_score(i), _published_key(i)), reverse=True)


def candidates(items: list[dict], skip_titles: tuple[str, ...] = ()) -> list[dict]:
    """Every ranked story that a second, independent publisher also carries, best first.

    2026-12-12: a caller that wants to try several stories needs the same walk pick() does, not the raw feed items -
    a raw item has no `second`, so a caller filtering on it silently treats every story as single-source.
    """
    ranked = _ranked(items, skip_titles)
    out, paired = [], set()
    for item in ranked:
        other = next((o for o in ranked if o["publisher"] != item["publisher"] and same_story(item, o)), None)
        if not other:
            continue
        # one story, one candidate: without this the same pair comes back twice, once from each publisher's side,
        # and a caller that walks the list builds the same story again.
        key = frozenset((item.get("url"), other.get("url")))
        if key in paired:
            continue
        paired.add(key)
        out.append({**item, "second": other, "single_source": False, "rank": rank_score(item)})
    return out


def pick(items: list[dict], skip_titles: tuple[str, ...] = ()) -> dict | None:
    """The story to build: the highest-ranked item that a second, independent publisher also carries.

    Ranked by what the channel is for (Nepal, then a viewer's money, health, travel, prices or rights), with
    recency only breaking ties inside a rank. The two-publisher rule is not negotiable: if the top-ranked story has
    no second source the next one is tried, and only when nothing has one is the top-ranked item returned flagged
    single_source=True so the caller can say why it will not build it.
    """
    ranked = _ranked(items, skip_titles)
    for item in candidates(items, skip_titles):
        return item
    if ranked:
        return {**ranked[0], "second": None, "single_source": True, "rank": rank_score(ranked[0])}
    return None


def poll(feeds: tuple[tuple[str, str, str], ...] = FEEDS) -> tuple[list[dict], list[dict]]:
    """Every item from every feed, plus one report row per feed. A feed that fails is reported, not fatal."""
    items, report = [], []
    for publisher, url, _domain in feeds:
        try:
            got = parse_feed(get(url), publisher)
            items.extend(got)
            report.append({"publisher": publisher, "url": url, "status": "ok", "count": len(got)})
        except Exception as exc:  # one dead feed must not stop the others
            report.append({"publisher": publisher, "url": url, "status": "error",
                           "error": type(exc).__name__ + ": " + str(exc)[:160], "count": 0})
    return items, report


def body_text(page: str, min_run: int = 80) -> str:
    """The article's own body: the longest Devanagari runs of the page, navigation stripped.

    The feed gives 120 characters of summary, which is not enough to quote. This is the page's text with the
    scripts and styles removed, split into runs, keeping the runs long enough to be sentences. It never rewrites
    anything: a quote has to be findable in here verbatim, which is what the evidence gate checks.
    """
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page or "")
    text = _clean(re.sub(r"<[^>]+>", " ", page))
    runs = re.findall(r"[\u0900-\u097F][\u0900-\u097F\s,।\.\'\"“”\-–—()%०-९]{40,}", text)
    return "\n".join(r.strip() for r in runs if len(r.strip()) >= min_run)


def fetch_story_text(story: dict) -> dict:
    """The body text of the story's own page and of the second publisher's page, when there is one."""
    out = {"first": {"publisher": story.get("publisher"), "url": story.get("url"), "text": ""},
           "second": None}
    try:
        out["first"]["text"] = body_text(get(story["url"]))
    except Exception as exc:
        out["first"]["error"] = type(exc).__name__ + ": " + str(exc)[:160]
    second = story.get("second")
    if second:
        out["second"] = {"publisher": second.get("publisher"), "url": second.get("url"), "text": ""}
        try:
            out["second"]["text"] = body_text(get(second["url"]))
        except Exception as exc:
            out["second"]["error"] = type(exc).__name__ + ": " + str(exc)[:160]
    return out


if __name__ == "__main__":
    import json
    import sys
    items, report = poll()
    story = pick(items)
    print(json.dumps({"feeds": report, "items": len(items),
                      "story": {k: v for k, v in (story or {}).items() if k != "second"},
                      "second": (story or {}).get("second")}, ensure_ascii=False, indent=1))
    if story and not story["single_source"]:
        texts = fetch_story_text(story)
        print(json.dumps({k: (v or {}).get("publisher") for k, v in texts.items()}, ensure_ascii=False))
        print("first body chars:", len(texts["first"]["text"]),
              "second body chars:", len((texts.get("second") or {}).get("text") or ""))
