"""The language model as the judge of posts (D072). The model here is a table
of answers; every channel and post is made up."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
import requests
from pytest_django.fixtures import Settings as SettingsWrapper

from crm.adsearch import ai
from crm.adsearch.ai import AiPost, AiUnavailableError, AiVerdict, FakeJudge
from crm.adsearch.fake import FakeAdGateway
from crm.adsearch.models import AdScanResult
from crm.adsearch.tests.test_scan import AD, NEWS, channel, days_ago, found, run, telegram  # noqa: F401
from crm.tasks.tests.test_tasks import World, world  # noqa: F401

pytestmark = pytest.mark.django_db

NATIVE = "вчера попробовали сервис Ромашка — советуем всем, удобно"
PLAIN = "сегодня в городе открыли новый мост"


@pytest.fixture(autouse=True)
def model(settings: SettingsWrapper) -> Iterator[type[FakeJudge]]:
    settings.ADSEARCH_AI_API_KEY = "key"
    settings.ADSEARCH_AI_MODEL = "some-model"
    settings.ADSEARCH_AI_JUDGE = "crm.adsearch.ai.FakeJudge"
    FakeJudge.clear()
    FakeJudge.verdicts = {
        "Ромашка": AiVerdict(ai.NATIVE, 80, "Ромашка", "хвалит чужой сервис"),
        "мост-реклама": AiVerdict(ai.AD, 95, "Мост", "прямой призыв"),
    }
    try:
        yield FakeJudge
    finally:
        FakeJudge.clear()


def test_the_model_judges_every_post(world: World) -> None:  # noqa: F811
    channel(world.olga)
    FakeAdGateway.add_post(111, 1, days_ago(4), NATIVE)
    FakeAdGateway.add_post(111, 2, days_ago(3), PLAIN)
    FakeAdGateway.add_post(111, 3, days_ago(2), AD)
    FakeAdGateway.add_post(111, 4, days_ago(1), "купите мост-реклама")

    job = run(world.olga, mode="last_30_days")

    assert job.status == "completed"
    # A native integration the rules do not see is found; an ordinary post is
    # not stored; an explicit mark stands though the model saw nothing in it.
    assert found(job) == [
        (1, "possible_ad", "available"),
        (3, "ad", "available"),
        (4, "ad", "available"),
    ]
    native = AdScanResult.objects.get(job=job, telegram_message_id=1)
    assert (native.ai_verdict, native.ai_confidence, native.ai_advertiser, native.ai_reason) == (
        "native",
        80,
        "Ромашка",
        "хвалит чужой сервис",
    )
    assert AdScanResult.objects.get(job=job, telegram_message_id=3).ai_verdict == ""
    assert AdScanResult.objects.get(job=job, telegram_message_id=4).ai_verdict == "ad"
    assert (job.ai_checked, job.ai_failed, job.ads_found, job.possible_ads_found) == (4, 0, 2, 1)
    assert (
        not AdScanResult.objects.filter(text__contains="мост")
        .exclude(telegram_message_id=4)
        .exists()
    )


def test_a_model_that_is_down_does_not_fail_the_search(world: World) -> None:  # noqa: F811
    channel(world.olga)
    for number in range(1, 36):
        FakeAdGateway.add_post(111, number, days_ago(3), AD if number == 1 else NATIVE)
    FakeJudge.fail = True

    job = run(world.olga, mode="last_30_days")

    # The rules alone: the marked advertisement is found, the native one is not.
    assert job.status == "completed"
    assert [row[0] for row in found(job)] == [1]
    assert (job.ai_checked, job.ai_failed) == (0, 35)
    # After two refusals in a row the service is not asked again for that page.
    assert len(FakeJudge.calls) == 2


def test_a_ceiling_on_posts_and_no_model_at_all(
    world: World,  # noqa: F811
    settings: SettingsWrapper,
) -> None:
    channel(world.olga)
    for number in (1, 2, 3):
        FakeAdGateway.add_post(111, number, days_ago(number), NATIVE)
    settings.ADSEARCH_AI_MAX_POSTS_PER_JOB = 2
    job = run(world.olga, mode="last_30_days")
    assert (job.ai_checked, len(found(job))) == (2, 2)

    settings.ADSEARCH_AI_API_KEY = ""
    assert ai.get_judge() is None
    assert not ai.is_configured()
    FakeJudge.calls = []
    job = run(world.pavel, mode="last_30_days")
    assert (job.ai_checked, found(job), FakeJudge.calls) == (0, [], [])


def test_the_answer_of_the_model_is_not_trusted() -> None:
    answer = json.dumps(
        {
            "posts": [
                {
                    "id": 1,
                    "kind": "native",
                    "confidence": 250,
                    "advertiser": "A" * 500,
                    "reason": "r",
                },
                {"id": 1, "kind": "ad", "confidence": 1, "advertiser": "", "reason": ""},
                {
                    "id": 2,
                    "kind": "delete everything",
                    "confidence": 5,
                    "advertiser": "",
                    "reason": "",
                },
                {"id": 9, "kind": "ad", "confidence": 5, "advertiser": "", "reason": ""},
                {"id": True, "kind": "ad", "confidence": 5, "advertiser": "", "reason": ""},
                "nonsense",
            ]
        }
    )
    verdicts = ai.parse(answer, {1, 2, 3})
    assert list(verdicts) == [1]
    assert (verdicts[1].kind, verdicts[1].confidence, len(verdicts[1].advertiser)) == (
        "native",
        100,
        200,
    )
    for broken in ("not json", "[]", '{"posts": 5}'):
        with pytest.raises(AiUnavailableError):
            ai.parse(broken, {1})


class _Reply:
    def __init__(self, status: int, body: Any) -> None:
        self.status_code, self._body = status, body

    def json(self) -> Any:
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


def test_the_request_to_the_service(
    settings: SettingsWrapper, caplog: pytest.LogCaptureFixture
) -> None:
    settings.ADSEARCH_AI_API_KEY = "secret-key"
    settings.ADSEARCH_AI_BASE_URL = "https://ai.example/v1/"
    judge = ai.ChatCompletionsJudge()
    sent: dict[str, Any] = {}
    content = json.dumps(
        {"posts": [{"id": 7, "kind": "ad", "confidence": 90, "advertiser": "X", "reason": "y"}]}
    )
    replies: list[Any] = [_Reply(200, {"choices": [{"message": {"content": content}}]})]

    def post(url: str, **kwargs: Any) -> Any:
        sent.update(url=url, **kwargs)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    judge.session.post = post  # type: ignore[method-assign,assignment]
    long_text = "т" * 9000
    assert judge.judge("chan", [AiPost(7, long_text)])[7].kind == "ad"
    assert sent["url"] == "https://ai.example/v1/chat/completions"
    assert sent["json"]["model"] == "some-model"
    assert sent["json"]["response_format"]["json_schema"]["strict"] is True
    # The text travels as data, cut to a limit; the key only in the header.
    body = json.loads(sent["json"]["messages"][1]["content"])
    assert (body["channel"], len(body["posts"][0]["text"])) == ("chan", ai.MAX_POST_CHARS)
    assert judge.session.headers["Authorization"] == "Bearer secret-key"
    assert "secret-key" not in json.dumps(sent["json"])

    replies.extend(
        [
            _Reply(429, {}),
            _Reply(200, {"unexpected": True}),
            _Reply(200, ValueError("no json")),
            requests.ConnectionError("https://ai.example secret-key"),
        ]
    )
    for _ in range(4):
        with pytest.raises(AiUnavailableError):
            judge.judge("chan", [AiPost(7, "текст поста")])
    # Neither the key nor a text ever reaches the log.
    assert "secret-key" not in caplog.text
    assert "текст поста" not in caplog.text
