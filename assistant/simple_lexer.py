from __future__ import annotations

from typing import List


KEYWORDS = {
    "if",
    "else",
    "while",
    "for",
    "return",
    "int",
    "float",
    "double",
    "char",
}
DOUBLE_OPERATORS = {"==", "!=", "<=", ">=", "&&", "||", "++", "--", "+=", "-=", "*=", "/="}
SINGLE_OPERATORS = {"+", "-", "*", "/", "%", "<", ">", "!"}
DELIMITERS = {"(", ")", "{", "}", "[", "]", ",", ";", ":"}


def tokenize(expression: str) -> List[dict]:
    text = str(expression)
    tokens: List[dict] = []
    i = 0

    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue

        start = i
        if _is_identifier_start(ch):
            i += 1
            while i < len(text) and _is_identifier_part(text[i]):
                i += 1
            value = text[start:i]
            token_type = "KEYWORD" if value in KEYWORDS else "ID"
            tokens.append(_build_token(token_type, value, start, i))
            continue

        if ch.isdigit():
            i += 1
            has_dot = False
            while i < len(text):
                cur = text[i]
                if cur.isdigit():
                    i += 1
                    continue
                if cur == "." and not has_dot:
                    has_dot = True
                    i += 1
                    continue
                break
            tokens.append(_build_token("NUMBER", text[start:i], start, i))
            continue

        if i + 1 < len(text):
            op2 = text[i : i + 2]
            if op2 in DOUBLE_OPERATORS:
                i += 2
                tokens.append(_build_token("OPERATOR", op2, start, i))
                continue

        if ch == "=":
            i += 1
            tokens.append(_build_token("ASSIGN", ch, start, i))
            continue

        if ch in SINGLE_OPERATORS:
            i += 1
            tokens.append(_build_token("OPERATOR", ch, start, i))
            continue

        if ch in DELIMITERS:
            i += 1
            tokens.append(_build_token("DELIMITER", ch, start, i))
            continue

        i += 1
        tokens.append(_build_token("UNKNOWN", ch, start, i))

    return tokens


def _build_token(token_type: str, value: str, start: int, end: int) -> dict:
    return {
        "type": token_type,
        "value": value,
        "start": start,
        "end": end,
    }


def _is_identifier_start(ch: str) -> bool:
    return ch == "_" or ch.isalpha()


def _is_identifier_part(ch: str) -> bool:
    return ch == "_" or ch.isalnum()
