"""The advertisement classifier of «Поиск рекламы» (D069), carried over from the
Ads Parser Mini App.

Local and deterministic: no network access, no AI or ML model — only regular
expressions, word lists and weights from the rules module. Links are read as
text and never followed.
"""

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from crm.adsearch.rules import RULES

SIGNAL_TITLES = {
    "ad_label": "Рекламная маркировка",
    "erid": "ERID",
    "promo_code": "Промокод",
    "referral_link": "Реферальная ссылка",
    "commercial_button": "Коммерческая кнопка",
    "commercial_cta": "Коммерческий призыв",
    "price": "Цена или тариф",
    "discount": "Скидка или акция",
    "known_date": "Совпадение с известной датой",
    "external_channel": "Ссылка на сторонний канал",
    "bot_link": "Ссылка на Telegram-бота",
    "recommendation": "Рекомендация сервиса",
    "subscriber_offer": "Предложение для подписчиков",
    "native_combo": "Сочетание признаков нативной рекламы",
    "news_source": "Ссылка на источник новости",
    "ad_topic_news": "Реклама как тема новости",
}

URL_RE = re.compile(r"(?i)\b(?:https?://|www\.|t\.me/)[^\s<>\"'()\[\]]+")
MENTION_RE = re.compile(r"(?<![\w/@.])@([A-Za-z][A-Za-z0-9_]{3,31})\b")
_TG_HOSTS = {"t.me", "telegram.me", "telegram.dog"}
_TG_SERVICE_PATHS = {
    "s",
    "c",
    "share",
    "boost",
    "proxy",
    "socks",
    "addstickers",
    "addemoji",
    "iv",
    "login",
    "setlanguage",
    "addtheme",
    "bg",
    "confirmphone",
    "invoice",
    "giftcode",
    "m",
}


@dataclass
class PostContent:
    text: str = ""
    links: list[str] = field(default_factory=list)  # plain + hidden entity links
    buttons: list[tuple[str, str]] = field(default_factory=list)  # (button text, url)
    channel_username: str | None = None
    extra_text: str = ""  # text recognised from media, if enabled


@dataclass
class ClassificationResult:
    score: int
    classification: str  # ad / possible_ad / not_ad
    signals: list[dict[str, Any]]


class ClassifierConfig:
    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.weights: dict[str, int] = {k: int(v) for k, v in raw["weights"].items()}
        self.thresholds = raw["thresholds"]
        self.strong = set(raw.get("strong_signals", []))
        self.profiles = raw["profiles"]
        self.known_date_requires_other = bool(raw.get("known_date_requires_other_signal", True))
        self.patterns: dict[str, list[re.Pattern[str]]] = {
            name: [re.compile(p) for p in pats] for name, pats in raw["patterns"].items()
        }
        links = raw.get("links", {})
        self.referral_params = {p.lower() for p in links.get("referral_params", [])}
        self.tracking_params = {p.lower() for p in links.get("tracking_params", [])}
        self.bot_start_params = {p.lower() for p in links.get("bot_start_params", [])}
        self.news_domains = {d.lower() for d in links.get("news_domains", [])}
        self.button_cta = re.compile(raw.get("buttons", {}).get("cta", r"$^"))


DEFAULT_CONFIG = ClassifierConfig(RULES)


def _normalize_url(url: str) -> str:
    url = url.strip().rstrip(".,;:!?»”")
    if not re.match(r"(?i)^[a-z][a-z0-9+.-]*://", url):
        url = "https://" + url
    return url


def _host(netloc: str) -> str:
    host = netloc.lower().split("@")[-1].split(":")[0]
    return host.removeprefix("www.")


def _match(patterns: list[re.Pattern[str]], text: str) -> str | None:
    for p in patterns:
        m = p.search(text)
        if m:
            return m.group(0).strip()[:80]
    return None


def _valid_erid(token: str) -> bool:
    return (
        8 <= len(token) <= 64
        and any(c.isdigit() for c in token)
        and any(c.isalpha() for c in token)
    )


def classify(
    post: PostContent,
    cfg: ClassifierConfig,
    *,
    native: bool = True,
    known_date_match: bool = False,
    ad_threshold: int | None = None,
    possible_threshold: int | None = None,
) -> ClassificationResult:
    profile = cfg.profiles["native" if native else "strict"]
    enabled = set(profile["signals"])
    text = post.text or ""
    full_text = f"{text}\n{post.extra_text}" if post.extra_text else text
    found: dict[str, str] = {}

    def hit(code: str, evidence: str) -> None:
        if code in enabled and code not in found:
            found[code] = evidence

    # --- text patterns -----------------------------------------------------------------
    for code in (
        "ad_label",
        "promo_code",
        "commercial_cta",
        "price",
        "discount",
        "recommendation",
        "subscriber_offer",
        "news_source",
        "ad_topic_news",
    ):
        ev = _match(cfg.patterns.get(code, []), full_text)
        if ev:
            hit(code, ev)
    for p in cfg.patterns.get("erid", []):
        for m in p.finditer(full_text):
            if _valid_erid(m.group(1)):
                hit("erid", f"erid: {m.group(1)[:6]}…")
                break

    # --- links ---------------------------------------------------------------------------
    own = (post.channel_username or "").lower()
    urls = list(
        dict.fromkeys(
            [_normalize_url(u) for u in post.links if u]
            + [_normalize_url(u) for u in URL_RE.findall(full_text)]
        )
    )
    button_urls = [_normalize_url(u) for _, u in post.buttons if u]
    tracking_seen: str | None = None
    has_commercial_link = False
    button_is_commercial = False

    for url in urls + button_urls:
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        host = _host(parts.netloc)
        if not host:
            continue
        params = {k.lower(): v for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
        from_button = url in button_urls
        if "erid" in params and any(_valid_erid(v) for v in params["erid"]):
            hit("erid", "erid в ссылке")
        if host in _TG_HOSTS:
            seg = [s for s in parts.path.split("/") if s]
            if not seg:
                continue
            first = seg[0].lower()
            if first.startswith("+") or first in ("joinchat", "addlist"):
                hit("external_channel", "пригласительная ссылка t.me")
                has_commercial_link = True
            elif first in _TG_SERVICE_PATHS:
                continue
            elif first.endswith("bot"):
                hit("bot_link", f"t.me/{seg[0]}")
                has_commercial_link = True
                if cfg.bot_start_params & params.keys():
                    hit("referral_link", f"t.me/{seg[0]}?start=…")
                    button_is_commercial = button_is_commercial or from_button
            elif first != own:
                hit("external_channel", f"t.me/{seg[0]}")
                has_commercial_link = True
            continue
        if any(host == d or host.endswith("." + d) for d in cfg.news_domains):
            hit("news_source", host)
            continue
        has_commercial_link = True
        ref = cfg.referral_params & params.keys()
        if ref:
            hit("referral_link", f"{host} ?{sorted(ref)[0]}=…")
            button_is_commercial = button_is_commercial or from_button
        elif cfg.tracking_params & params.keys():
            tracking_seen = tracking_seen or host

    # --- buttons -------------------------------------------------------------------------
    for btn_text, btn_url in post.buttons:
        if btn_url and (cfg.button_cta.search(btn_text or "") or button_is_commercial):
            hit("commercial_button", (btn_text or "кнопка")[:60])
            break

    # --- mentions of other channels count only next to a call to action -------------------
    if "external_channel" not in found and ("commercial_cta" in found or "recommendation" in found):
        for m in MENTION_RE.finditer(text):
            name = m.group(1).lower()
            if name != own and not name.endswith("bot"):
                hit("external_channel", "@" + m.group(1))
                break

    commercial_context = bool(
        found.keys()
        & {
            "commercial_cta",
            "price",
            "discount",
            "promo_code",
            "commercial_button",
            "ad_label",
            "erid",
        }
    )
    if tracking_seen and commercial_context:
        hit("referral_link", f"{tracking_seen} ?utm…")

    # --- native advertising combinations (spec section 20) --------------------------------
    f = found.keys()
    combos = (
        "recommendation" in f and ("referral_link" in f or has_commercial_link),
        "promo_code" in f and "commercial_cta" in f,
        ("price" in f or "discount" in f) and has_commercial_link and "commercial_cta" in f,
        "external_channel" in f and "commercial_cta" in f,
        "subscriber_offer" in f and has_commercial_link,
    )
    if any(combos):
        hit("native_combo", "сочетание рекламных признаков")

    positive = [c for c in found if cfg.weights.get(c, 0) > 0]
    if known_date_match and (positive or not cfg.known_date_requires_other):
        hit("known_date", "дата публикации совпадает с известной датой")

    # --- scoring -------------------------------------------------------------------------
    explicit = bool(found.keys() & {"ad_label", "erid"})
    total = sum(cfg.weights.get(c, 0) for c in found)
    if explicit:
        score = 100  # confirmed explicit marking outranks ordinary negative signals
    else:
        score = max(0, min(100, total))
        if profile.get("require_strong") and not (found.keys() & cfg.strong):
            score = min(score, int(possible_threshold or cfg.thresholds["possible"]) - 1)

    ad_t = int(ad_threshold if ad_threshold is not None else cfg.thresholds["ad"])
    pos_t = int(
        possible_threshold if possible_threshold is not None else cfg.thresholds["possible"]
    )
    classification = "ad" if score >= ad_t else "possible_ad" if score >= pos_t else "not_ad"
    signals = [
        {
            "code": c,
            "title": SIGNAL_TITLES.get(c, c),
            "weight": cfg.weights.get(c, 0),
            "evidence": ev,
        }
        for c, ev in found.items()
    ]
    signals.sort(key=lambda s: -cfg.weights.get(str(s["code"]), 0))
    return ClassificationResult(score=score, classification=classification, signals=signals)


_LABEL_PREFIX = re.compile(r"(?i)^\W*(?:#?реклама|на правах рекламы|#ad)\W*")
_LEGAL = re.compile(
    r"(?i)^(?:ооо|ао|пао|зао|ип|нко)\s+[^\n]{0,80}?инн\s*:?\s*\d{10,12}[\s.,]*(?:erid\s*[:=]?\s*\w+)?[\s.,]*$"
)


def short_description(text: str, media_type: str | None = None, limit: int = 70) -> str:
    """Neutral short title built from the post text (no advertiser detection)."""
    for line in (text or "").splitlines():
        line = _LABEL_PREFIX.sub("", line.strip()).strip(" .:—–-")
        line = URL_RE.sub("", line).strip()
        if _LEGAL.match(line):
            continue  # advertiser requisites are not used as a title
        if len(line) >= 3 and not line.lower().startswith("erid"):
            return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"
    return {
        "photo": "Публикация с изображением",
        "video": "Публикация с видео",
        "album": "Альбом без текста",
    }.get(media_type or "", "Публикация без текста")
