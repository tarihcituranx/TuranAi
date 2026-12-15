"""`/api/...` uç noktalarının kayıt tablosu.

Her uç nokta `@router.post("/api/...")` ile kaydedilir. Böylece yeni bir uç nokta
eklemek için uzun bir `if` zincirine dokunmak gerekmez.
"""
from __future__ import annotations

from typing import Any, Callable

Response = tuple[int, dict]
Handler = Callable[[Any, dict], Response]


class Router:
    def __init__(self) -> None:
        self._post: dict[str, Handler] = {}

    def post(self, path: str) -> Callable[[Handler], Handler]:
        def register(handler: Handler) -> Handler:
            if path in self._post:
                raise ValueError(f"{path} iki kez kaydedildi.")
            self._post[path] = handler
            return handler

        return register

    def dispatch(self, server: Any, path: str, payload: dict) -> Response:
        handler = self._post.get(path)
        if handler is None:
            return 404, {"status": "error", "message": "Bu istek tanınmadı."}
        return handler(server, payload)

    @property
    def paths(self) -> list[str]:
        return sorted(self._post)


router = Router()


def error(message: str) -> Response:
    return 200, {"status": "error", "message": message}
