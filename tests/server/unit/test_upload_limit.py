"""
version: 1
path: tests/server/unit/test_upload_limit.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-460, TR-FUN-170
Description: the upload limit enforced while the bytes arrive, also when the size is not
             announced (chunked upload): the application stops reading and answers 413.
"""

from typing import Any

import pytest

from app.server.api.jobs import UploadLimit

pytestmark = pytest.mark.unit


async def _send_through(limit: int, chunks: list[bytes], headers: list[Any]) -> list[Any]:
    read: list[int] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        while True:
            message = await receive()
            read.append(len(message["body"]))
            if not message.get("more_body"):
                break
        await send({"type": "http.response.start", "status": 201, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    messages = iter(
        [
            {"type": "http.request", "body": c, "more_body": i < len(chunks) - 1}
            for i, c in enumerate(chunks)
        ]
    )
    sent: list[Any] = []

    async def receive() -> Any:
        return next(messages)

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {"type": "http", "method": "POST", "path": "/api/jobs", "headers": headers}
    await UploadLimit(app, lambda: limit)(scope, receive, send)
    return [m.get("status") for m in sent if m["type"] == "http.response.start"] + [read]


@pytest.mark.req("TR-TEC-460.2", "TR-FUN-170.3")
async def test_a_chunked_upload_above_the_limit_is_stopped_while_it_arrives() -> None:
    chunk = b"x" * (64 * 1024)
    status, read = await _send_through(10, [chunk] * 10, headers=[])
    assert status == 413
    assert sum(read) <= 2 * len(chunk)  # stopped early, not after the whole file


@pytest.mark.req("TR-TEC-460.2", "TR-FUN-170.3")
async def test_an_announced_size_above_the_limit_is_refused_before_reading() -> None:
    status, read = await _send_through(10, [b"x"], headers=[(b"content-length", b"999999999")])
    assert (status, read) == (413, [])


@pytest.mark.req("TR-FUN-170.3")
async def test_an_upload_within_the_limit_goes_through() -> None:
    status, read = await _send_through(10, [b"abc", b"def"], headers=[])
    assert (status, read) == (201, [3, 3])
