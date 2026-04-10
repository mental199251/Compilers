"""
DFA-based lexical analyzer.

DFA States
----------
START        : initial / between tokens
IN_ID        : accumulating identifier or keyword (letter | _)
IN_INT       : accumulating integer digits
IN_FLOAT_DOT : consumed "digit(s)." -- waiting for first fractional digit
IN_FLOAT_FRAC: accumulating fractional digits after the decimal point
IN_FLOAT_ERR : malformed number (second dot, trailing dot, etc.)
IN_OP1       : consumed one operator character, peek next for double-char op

Character classes used in transitions
--------------------------------------
  id_start  : [a-zA-Z_]
  id_part   : [a-zA-Z0-9_]
  digit     : [0-9]
  dot       : '.'
  op_char   : one of  + - * / % < > ! & | =
  delimiter : one of  ( ) { } [ ] , ; :
  space     : whitespace
  other     : anything else → ERROR token
"""
from __future__ import annotations

from enum import Enum, auto
from typing import List, Optional


# ─────────────────────────── vocabulary sets ──────────────────────────────

KEYWORDS: frozenset[str] = frozenset(
    {
        "if", "else", "while", "for", "return",
        "int", "float", "double", "char", "void",
        "break", "continue", "struct",
    }
)

_DOUBLE_OPS: frozenset[str] = frozenset(
    {"==", "!=", "<=", ">=", "&&", "||", "++", "--", "+=", "-=", "*=", "/="}
)

# Characters that may appear as the first char of a double-char operator
# (also used as single-char operators when not followed by a valid second char)
_OP_CHARS: frozenset[str] = frozenset("+-*/%<>!&|=")

_DELIMITERS: frozenset[str] = frozenset("(){}[],;:")


# ─────────────────────────── DFA state enum ───────────────────────────────

class _S(Enum):
    """Explicit DFA states for the lexer automaton."""
    START        = auto()
    IN_ID        = auto()
    IN_INT       = auto()
    IN_FLOAT_DOT = auto()
    IN_FLOAT_FRAC= auto()
    IN_FLOAT_ERR = auto()
    IN_OP1       = auto()


# ─────────────────────────── character helpers ────────────────────────────

def _is_id_start(ch: str) -> bool:
    return ch.isalpha() or ch == "_"


def _is_id_part(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


# ─────────────────────────── DFA transition ───────────────────────────────

def _extend(state: _S, ch: str) -> Optional[_S]:
    """
    DFA extension function.

    Returns the next state if *ch* can extend the current lexeme while in
    *state*, or ``None`` to signal "back up: emit current buffer, do not
    consume *ch*".

    This encodes the DFA transition table for the non-START states:

        IN_ID        × id_part   → IN_ID
        IN_ID        × other     → None  (accept ID/KEYWORD)

        IN_INT       × digit     → IN_INT
        IN_INT       × '.'       → IN_FLOAT_DOT
        IN_INT       × other     → None  (accept INT)

        IN_FLOAT_DOT × digit     → IN_FLOAT_FRAC
        IN_FLOAT_DOT × other     → None  (accept ERROR: trailing dot)

        IN_FLOAT_FRAC× digit     → IN_FLOAT_FRAC
        IN_FLOAT_FRAC× '.'       → IN_FLOAT_ERR  (second dot)
        IN_FLOAT_FRAC× other     → None  (accept FLOAT)

        IN_FLOAT_ERR × digit|'.' → IN_FLOAT_ERR  (keep consuming bad chars)
        IN_FLOAT_ERR × other     → None  (accept ERROR: bad number)
    """
    if state is _S.IN_ID:
        return _S.IN_ID if _is_id_part(ch) else None

    if state is _S.IN_INT:
        if ch.isdigit():
            return _S.IN_INT
        if ch == ".":
            return _S.IN_FLOAT_DOT
        return None

    if state is _S.IN_FLOAT_DOT:
        # "3." – next char MUST be a digit
        return _S.IN_FLOAT_FRAC if ch.isdigit() else None

    if state is _S.IN_FLOAT_FRAC:
        if ch.isdigit():
            return _S.IN_FLOAT_FRAC
        if ch == ".":
            return _S.IN_FLOAT_ERR   # second dot → malformed
        return None

    if state is _S.IN_FLOAT_ERR:
        # Greedily absorb remaining bad numeric chars for a clear error span
        return _S.IN_FLOAT_ERR if (ch.isdigit() or ch == ".") else None

    return None


# ─────────────────────────── token builder ────────────────────────────────

def _make_token(
    state: _S,
    value: str,
    start: int,
    end: int,
) -> dict:
    """Convert a completed DFA state + accumulated string into a token dict."""
    if state is _S.IN_ID:
        tok_type = "KEYWORD" if value in KEYWORDS else "ID"
        return {"type": tok_type, "value": value, "start": start, "end": end, "error": ""}

    if state is _S.IN_INT:
        return {"type": "INT", "value": value, "start": start, "end": end, "error": ""}

    if state is _S.IN_FLOAT_FRAC:
        return {"type": "FLOAT", "value": value, "start": start, "end": end, "error": ""}

    if state is _S.IN_FLOAT_DOT:
        # "3." with nothing after – illegal
        return {
            "type": "ERROR",
            "value": value,
            "start": start,
            "end": end,
            "error": f"非法数字 '{value}'：小数点后缺少数字",
        }

    if state is _S.IN_FLOAT_ERR:
        return {
            "type": "ERROR",
            "value": value,
            "start": start,
            "end": end,
            "error": f"非法数字 '{value}'：包含多个小数点",
        }

    return {"type": "ERROR", "value": value, "start": start, "end": end, "error": f"非法字符 '{value}'"}


# ─────────────────────────── public tokenize API ──────────────────────────

def tokenize(source: str) -> List[dict]:
    """
    Tokenize *source* using an explicit DFA.

    Returns a list of token dicts, each with keys:
        type   : str  – KEYWORD | ID | INT | FLOAT | OPERATOR | ASSIGN |
                        DELIMITER | ERROR
        value  : str  – the matched lexeme
        start  : int  – inclusive start position in *source*
        end    : int  – exclusive end position
        error  : str  – non-empty only for ERROR tokens
    """
    tokens: List[dict] = []
    text = source
    n = len(text)
    i = 0

    state: _S = _S.START
    buf: List[str] = []
    tok_start: int = 0

    def _flush() -> None:
        """Emit the token accumulated in *buf* and reset to START."""
        nonlocal state
        if buf:
            value = "".join(buf)
            tokens.append(_make_token(state, value, tok_start, tok_start + len(value)))
            buf.clear()
        state = _S.START

    while i < n:
        ch = text[i]

        # ── State: START ──────────────────────────────────────────────────
        if state is _S.START:
            if ch.isspace():
                i += 1
                continue

            tok_start = i

            # Begin identifier
            if _is_id_start(ch):
                state = _S.IN_ID
                buf.append(ch)
                i += 1
                continue

            # Begin number
            if ch.isdigit():
                state = _S.IN_INT
                buf.append(ch)
                i += 1
                continue

            # Potential double-char operator (or single-char op)
            if ch in _OP_CHARS:
                state = _S.IN_OP1
                # Peek: check if two-char op
                op2 = text[i: i + 2]
                if op2 in _DOUBLE_OPS:
                    tok_type = "OPERATOR"
                    tokens.append({"type": tok_type, "value": op2, "start": i, "end": i + 2, "error": ""})
                    i += 2
                else:
                    # Single-char op or plain assignment
                    if ch == "=":
                        tokens.append({"type": "ASSIGN", "value": ch, "start": i, "end": i + 1, "error": ""})
                    else:
                        tokens.append({"type": "OPERATOR", "value": ch, "start": i, "end": i + 1, "error": ""})
                    i += 1
                state = _S.START
                continue

            # Delimiter
            if ch in _DELIMITERS:
                tokens.append({"type": "DELIMITER", "value": ch, "start": i, "end": i + 1, "error": ""})
                i += 1
                continue

            # Illegal character
            tokens.append({
                "type": "ERROR",
                "value": ch,
                "start": i,
                "end": i + 1,
                "error": f"非法字符 '{ch}'",
            })
            i += 1
            continue

        # ── Non-START states: try to extend current lexeme ─────────────────
        next_state = _extend(state, ch)
        if next_state is not None:
            state = next_state
            buf.append(ch)
            i += 1
        else:
            # ch does not extend the current lexeme → emit and retry ch
            _flush()
            # Do NOT advance i; the same ch will be processed in START next iteration

    # End of input: flush any remaining buffer
    _flush()

    return tokens
