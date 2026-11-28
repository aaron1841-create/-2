"""URL shortening backed by custom hash tables."""

from urllib.parse import urlsplit

from base62 import decode, encode
from hash_table import HashTable
from linear_probing_hash_table import LinearProbingHashTable


class Shortener:
    def __init__(self, strategy="chaining"):
        if strategy == "chaining":
            table_class = HashTable
        elif strategy == "linear_probing":
            table_class = LinearProbingHashTable
        else:
            raise ValueError(
                "strategy는 'chaining' 또는 'linear_probing'이어야 합니다"
            )

        self._url_to_code = table_class()
        self._code_to_url = table_class()
        self._next_id = 1

    @staticmethod
    def _validate_url(url):
        if not isinstance(url, str) or not url:
            raise ValueError("URL은 비어 있지 않은 문자열이어야 합니다")
        if any(
            char.isspace() or ord(char) < 32 or 127 <= ord(char) <= 159
            for char in url
        ):
            raise ValueError("URL에는 공백이나 제어 문자를 포함할 수 없습니다")

        try:
            parsed = urlsplit(url)
            parsed.port
        except ValueError as error:
            raise ValueError("잘못된 URL입니다") from error

        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("URL은 HTTP 또는 HTTPS 스킴과 호스트명을 가져야 합니다")

    def shorten(self, url):
        self._validate_url(url)

        existing_code = self._url_to_code.get(url)
        if existing_code is not None:
            return existing_code

        code = encode(self._next_id)
        self._url_to_code.put(url, code)
        self._code_to_url.put(code, url)
        self._next_id += 1
        return code

    def expand(self, code):
        decode(code)
        url = self._code_to_url.get(code)
        if url is None:
            raise ValueError("등록되지 않은 단축 코드입니다")
        return url
