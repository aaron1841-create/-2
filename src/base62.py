"""Encode and decode non-negative integers using the base62 alphabet."""

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = len(ALPHABET)


def encode(n):
    """Return the base62 representation of a non-negative integer."""
    if not isinstance(n, int) or isinstance(n, bool):
        raise TypeError("정수만 인코딩할 수 있습니다")
    if n < 0:
        raise ValueError("음수는 인코딩할 수 없습니다")
    if n == 0:
        return ALPHABET[0]

    digits = []
    while n > 0:
        n, remainder = divmod(n, BASE)
        digits.append(ALPHABET[remainder])
    return "".join(reversed(digits))


def decode(s):
    """Return the integer represented by a non-empty base62 string."""
    if not isinstance(s, str) or s == "":
        raise ValueError("빈 코드는 디코딩할 수 없습니다")

    value = 0
    for char in s:
        digit = ALPHABET.find(char)
        if digit < 0:
            raise ValueError(f"base62 글자가 아닙니다: {char!r}")
        value = value * BASE + digit
    return value
