"""The rules of the advertisement classifier (D069): patterns, weights, profiles.

Carried over from the Ads Parser Mini App's `config/classifier.yaml`, as data in
code. Scores are a heuristic estimate, not a probability; a weight counts once
per publication. The rules are tuned for Russian-language posts.
"""

from typing import Any

# The patterns are long regular expressions: one per line reads best.
# ruff: noqa: E501
RULES: dict[str, Any] = {
    "version": 1,
    "thresholds": {"ad": 70, "possible": 35},
    "weights": {
        "ad_label": 100,
        "erid": 100,
        "promo_code": 35,
        "referral_link": 30,
        "commercial_button": 25,
        "commercial_cta": 20,
        "price": 15,
        "discount": 15,
        "known_date": 15,
        "external_channel": 10,
        "bot_link": 10,
        "recommendation": 10,
        "subscriber_offer": 10,
        "native_combo": 15,
        "news_source": -20,
        "ad_topic_news": -20,
    },
    "strong_signals": ["ad_label", "erid", "promo_code", "referral_link"],
    "profiles": {
        "native": {
            "signals": [
                "ad_label",
                "erid",
                "promo_code",
                "referral_link",
                "commercial_button",
                "commercial_cta",
                "price",
                "discount",
                "known_date",
                "external_channel",
                "bot_link",
                "recommendation",
                "subscriber_offer",
                "native_combo",
                "news_source",
                "ad_topic_news",
            ],
            "require_strong": False,
        },
        "strict": {
            "signals": [
                "ad_label",
                "erid",
                "promo_code",
                "referral_link",
                "commercial_button",
                "commercial_cta",
                "price",
                "discount",
                "known_date",
                "news_source",
                "ad_topic_news",
            ],
            "require_strong": True,
        },
    },
    "known_date_requires_other_signal": True,
    "patterns": {
        "ad_label": [
            "(?im)^\\W{0,3}реклама\\s*[.:!|•—–-]",
            "(?im)^\\W{0,3}реклама\\W{0,3}$",
            "(?i)#реклама\\b",
            "(?i)#(?:ad|ads|promo|sponsored|промо|партн[её]рскийпост|партн[её]рский_пост)\\b",
            "(?i)на\\s+правах\\s+рекламы",
            "(?i)рекламодатель\\s*[:—–-]",
            "(?i)реклама[.,:]?\\s+(?:ооо|ао|пао|зао|ип|нко|инн)\\b",
            '(?i)(?:ооо|ао|пао|ип)\\s+[«"]?[^\\n]{2,60}?[»"]?,?\\s*инн\\s*:?\\s*\\d{10,12}',
            "(?i)партн[её]рский\\s+(?:пост|материал)",
            "(?i)рекламн(?:ый|ая|ое)\\s+(?:пост|публикация|размещение|интеграция)\\b(?!\\s+(?:стоит|стоимость|обойд))",
            "(?i)спонсор\\s+(?:поста|выпуска|рубрики|публикации)",
            "(?i)\\bsponsored\\s+(?:post|by)\\b",
        ],
        "erid": ["(?i)\\berid\\s*[:=]?\\s*([A-Za-z0-9]{8,64})\\b"],
        "promo_code": [
            '(?i)промо-?код(?:у|ом|а|е)?\\s*[:—–-]?\\s*[«"“]?[A-Za-zА-Яа-яЁё0-9_-]{3,}',
            '(?i)по\\s+(?:кодовому\\s+слову|коду)\\s+[«"“]?[A-ZА-ЯЁ0-9_-]{3,}',
            "(?i)\\bpromo\\s?code\\b",
        ],
        "commercial_cta": [
            "(?i)\\b(?:купи(?:те|ть)?|покупай(?:те)?|закаж(?:и|ите)|заказывай(?:те)?|заказать|оформ(?:и|ите|ляй|ляйте|ить)|приобрет(?:и|ите|айте))\\b",
            "(?i)\\b(?:регистрируй(?:ся|тесь)|зарегистрируй(?:ся|тесь)|зарегистрироваться|записывай(?:ся|тесь)|запиш(?:ись|итесь)|записаться)\\b",
            "(?i)\\b(?:подпис(?:ывайся|ывайтесь|аться|ывайте)|подпиш(?:ись|итесь))\\b",
            "(?i)\\b(?:переход(?:и|ите)|жми(?:те)?|кликай(?:те)?|забирай(?:те)?|забрать|скачай(?:те)?|скачать|установ(?:и|ите)|попробуй(?:те)?|успей(?:те)?|получ(?:и|ите)|оставь(?:те)?\\s+заявку|участвуй(?:те)?)\\b",
            "(?i)\\b(?:buy\\s+now|order\\s+now|sign\\s+up|subscribe|get\\s+started|join\\s+now)\\b",
        ],
        "price": [
            "(?i)\\d[\\d\\s.,]*\\s?(?:₽|руб(?:\\.|лей|ля|ль)?|р\\.|\\$|€|usd|eur|usdt)(?!\\w)",
            "(?i)(?:\\$|€)\\s?\\d",
            "(?i)\\b(?:цена|стоимость|тариф(?:ы|а|ов)?|прайс|подписка\\s+за)\\b",
            "(?i)\\bбесплатн(?:о|ый|ая|ое|ую)\\s+(?:доступ|период|урок|вебинар|консультаци|пробн)",
        ],
        "discount": [
            "(?i)\\bскидк(?:а|и|у|ой|ам|ами)\\b",
            "(?i)[-−–]\\s?\\d{1,2}\\s?%",
            "(?i)\\b(?:акци(?:я|и|ю|ей)|распродаж(?:а|и|у)|кэшб[эе]к|кешб[эе]к|бонус(?:ы|ов|ом)?|в\\s+подарок|спецпредложение|специальное\\s+предложение)\\b",
            "(?i)\\b(?:только\\s+до|до\\s+конца\\s+(?:недели|месяца|дня)|осталось\\s+\\d+|ограниченн(?:ое|ая)\\s+(?:предложение|количество)|последни[йе]\\s+(?:день|места))\\b",
        ],
        "recommendation": [
            "(?i)\\b(?:рекомендую|советую|рекомендуем|советуем|сам(?:а)?\\s+пользуюсь|пользуюсь\\s+сам(?:а)?|давно\\s+пользу(?:юсь|емся)|обратите\\s+внимание\\s+на|нашёл\\s+крутой|нашел\\s+крутой|отличный\\s+(?:сервис|канал|инструмент)|лучший\\s+(?:сервис|канал))\\b"
        ],
        "subscriber_offer": [
            "(?i)\\b(?:для\\s+(?:наших\\s+|моих\\s+)?подписчиков|специально\\s+для\\s+вас|только\\s+для\\s+читателей|для\\s+читателей\\s+канала)\\b"
        ],
        "news_source": [
            "(?i)\\b(?:источник|source)\\s*[:—–-]",
            "(?i)\\b(?:сообща(?:ет|ют)|пиш(?:ет|ут)|заявил(?:а|и)?|по\\s+данным|со\\s+ссылкой\\s+на|как\\s+передаёт|как\\s+передает)\\b",
        ],
        "ad_topic_news": [
            "(?i)\\b(?:рынок\\s+рекламы|рекламн(?:ый|ого)\\s+рын(?:ок|ка)|закон(?:а|е)?\\s+о\\s+рекламе|маркировк(?:а|и|у|е)\\s+рекламы|запрет(?:а|е|ил|или)?\\s+реклам|реклам(?:а|ы|у)\\s+в\\s+(?:telegram|телеграм)|доход(?:ы|ов)?\\s+от\\s+рекламы|фас\\b|роскомнадзор)"
        ],
    },
    "links": {
        "referral_params": [
            "ref",
            "ref_id",
            "refid",
            "referral",
            "referrer",
            "referal",
            "aff",
            "aff_id",
            "affiliate",
            "partner",
            "partner_id",
            "pid",
            "clickid",
            "click_id",
            "subid",
            "sub_id",
            "sub1",
            "erid",
            "invite",
            "promo",
            "r",
        ],
        "tracking_params": ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"],
        "bot_start_params": ["start", "startapp"],
        "news_domains": [
            "tass.ru",
            "ria.ru",
            "rbc.ru",
            "interfax.ru",
            "kommersant.ru",
            "vedomosti.ru",
            "lenta.ru",
            "iz.ru",
            "gazeta.ru",
            "rg.ru",
            "forbes.ru",
            "meduza.io",
            "bbc.com",
            "reuters.com",
            "bloomberg.com",
            "apnews.com",
            "nytimes.com",
            "theguardian.com",
            "cnn.com",
            "wsj.com",
            "ft.com",
            "wikipedia.org",
            "kremlin.ru",
            "government.ru",
            "consultant.ru",
            "garant.ru",
        ],
    },
    "buttons": {
        "cta": "(?i)(?:купить|заказать|оформить|перейти|подробнее|узнать|получить|регистрац|зарегистр|подпис|скачать|установить|открыть|попробовать|забрать|начать|участвовать|записаться|buy|order|get|join|subscribe|open|learn\\s+more|sign\\s+up|start)"
    },
}
