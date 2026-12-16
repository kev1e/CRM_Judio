"""The advertisement classifier (D069): tests carried over from the Ads Parser Mini App.
Every text here is made up."""

import pytest

from crm.adsearch.classifier import (
    DEFAULT_CONFIG,
    ClassificationResult,
    ClassifierConfig,
    PostContent,
    classify,
    short_description,
)


@pytest.fixture(scope="module")
def cfg() -> ClassifierConfig:
    return DEFAULT_CONFIG


def codes(r: ClassificationResult) -> set[str]:
    return {s["code"] for s in r.signals}


def test_explicit_label(cfg: ClassifierConfig) -> None:
    r = classify(PostContent("Реклама. ООО «Ромашка», ИНН 7701234567\nЛучший VPN-сервис"), cfg)
    assert r.classification == "ad"
    assert r.score == 100
    assert "ad_label" in codes(r)
    assert (
        classify(PostContent("Новый курс дизайна уже открыт #реклама"), cfg).classification == "ad"
    )


def test_valid_erid_in_text_and_link(cfg: ClassifierConfig) -> None:
    assert classify(PostContent("Курс по Python. erid: 2VtzqwE4xYzAb"), cfg).score == 100
    r = classify(
        PostContent("Курс по Python", links=["https://school.example/?erid=LjN8KQ7xw9"]), cfg
    )
    assert r.classification == "ad"
    assert "erid" in codes(r)
    assert "erid" not in codes(classify(PostContent("Что такое erid и зачем он нужен"), cfg))


def test_label_outranks_negative_signals(cfg: ClassifierConfig) -> None:
    r = classify(
        PostContent("#реклама Как сообщает РБК, сервис дарит скидку", links=["https://rbc.ru/a"]),
        cfg,
    )
    assert r.score == 100
    assert r.classification == "ad"


def test_promo_code_and_referral(cfg: ClassifierConfig) -> None:
    r = classify(
        PostContent(
            "По промокоду CHANNEL20 скидка 20%, переходите", links=["https://shop.example/?ref=ch1"]
        ),
        cfg,
    )
    assert {"promo_code", "referral_link", "discount", "commercial_cta"} <= codes(r)
    assert r.classification == "ad"


def test_hidden_link_and_button(cfg: ClassifierConfig) -> None:
    r = classify(
        PostContent(
            "Новая коллекция уже в продаже",
            links=["https://shop.example/item?partner=77"],
            buttons=[("Купить", "https://shop.example/buy")],
        ),
        cfg,
    )
    assert {"referral_link", "commercial_button"} <= codes(r)
    assert r.classification == "possible_ad"


def test_plain_news_is_not_ad(cfg: ClassifierConfig) -> None:
    for text, links in [
        ("Президент подписал указ. Источник: ТАСС", ["https://tass.ru/politika/1"]),
        ("Курс доллара вырос до 95 рублей, сообщает ЦБ", []),
        ("Как пишет @other_channel, ставки выросли", []),
        ("Мне не нравится реклама на ТВ, она надоела", []),
    ]:
        r = classify(PostContent(text, links=links), cfg)
        assert r.classification == "not_ad", (text, r)


def test_news_about_advertising_is_not_ad(cfg: ClassifierConfig) -> None:
    r = classify(
        PostContent(
            "Рынок рекламы в Telegram вырос на 30%, сообщает РБК. Закон о рекламе изменят",
            links=["https://rbc.ru/x"],
        ),
        cfg,
    )
    assert r.classification == "not_ad"
    assert "ad_label" not in codes(r)


def test_external_link_alone_is_not_ad(cfg: ClassifierConfig) -> None:
    assert (
        classify(
            PostContent("Интересная статья", links=["https://example.org/post"]), cfg
        ).classification
        == "not_ad"
    )


def test_native_ad_vs_strict_profile(cfg: ClassifierConfig) -> None:
    post = PostContent(
        "Отличный канал про финансы, советую — подписывайтесь", links=["https://t.me/finance_ch"]
    )
    native = classify(post, cfg, native=True)
    strict = classify(post, cfg, native=False)
    assert native.classification == "possible_ad"
    assert "native_combo" in codes(native)
    assert strict.classification == "not_ad"


def test_known_date_alone_never_confirms(cfg: ClassifierConfig) -> None:
    assert classify(PostContent("Доброе утро!"), cfg, known_date_match=True).score == 0
    with_date = classify(PostContent("Успейте купить билеты"), cfg, known_date_match=True)
    without = classify(PostContent("Успейте купить билеты"), cfg, known_date_match=False)
    assert with_date.score == without.score + 15
    assert with_date.classification != "ad"


def test_each_signal_counts_once_and_score_bounded(cfg: ClassifierConfig) -> None:
    text = " ".join(["скидка акция распродажа купите закажите"] * 20)
    r = classify(PostContent(text, links=[f"https://a{i}.example/?ref=1" for i in range(30)]), cfg)
    assert 0 <= r.score <= 100
    assert len(r.signals) == len(codes(r))


def test_custom_thresholds(cfg: ClassifierConfig) -> None:
    post = PostContent("Успейте купить билеты со скидкой")
    assert classify(post, cfg).classification == "possible_ad"
    assert classify(post, cfg, ad_threshold=30, possible_threshold=10).classification == "ad"


def test_own_channel_link_is_not_external(cfg: ClassifierConfig) -> None:
    r = classify(
        PostContent(
            "Читайте наш прошлый пост",
            links=["https://t.me/mychannel/15"],
            channel_username="MyChannel",
        ),
        cfg,
    )
    assert "external_channel" not in codes(r)


def test_short_description() -> None:
    assert (
        short_description("Реклама. \nЛучший VPN — подключайся https://x.example")
        == "Лучший VPN — подключайся"
    )
    assert short_description("", "photo") == "Публикация с изображением"
    assert len(short_description("а" * 500)) <= 70
