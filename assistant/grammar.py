from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Set, Tuple


QUESTION_GRAMMAR_QUADRUPLE = (
    "Vn={SENT,Q,DEF_Q,EXPL_Q,WH,COP,TERM,DEF_N,CALL_V,EXPL_V,PUNC,DE,MEAN_N,PLEASE,LIGHT};"
    "Vt={什么,是,叫,解释,说明,定义,含义,意思,的,请,一下,？,?,<TERM>};"
    "P={"
    "SENT->Q PUNC|Q,"
    "Q->DEF_Q|EXPL_Q,"
    "DEF_Q->WH COP TERM|TERM COP WH|WH CALL_V TERM|TERM DE DEF_N COP WH|TERM COP WH MEAN_N,"
    "EXPL_Q->PLEASE EXPL_V TERM|EXPL_V TERM|EXPL_V LIGHT TERM|PLEASE EXPL_V LIGHT TERM,"
    "WH->什么,"
    "COP->是,"
    "CALL_V->叫,"
    "EXPL_V->解释|说明,"
    "DEF_N->定义|含义,"
    "MEAN_N->意思,"
    "DE->的,"
    "PLEASE->请,"
    "LIGHT->一下,"
    "PUNC->？|?,"
    "TERM-><TERM>"
    "};"
    "S=SENT"
)


@dataclass(frozen=True)
class Grammar:
    non_terminals: Set[str]
    terminals: Set[str]
    productions: Dict[str, List[List[str]]]
    start_symbol: str

    @classmethod
    def from_quadruple(cls, quadruple_text: str) -> "Grammar":
        parts = [part.strip() for part in quadruple_text.split(";") if part.strip()]
        mapping: Dict[str, str] = {}
        for part in parts:
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            mapping[k.strip()] = v.strip()

        vn = _parse_set(mapping.get("Vn", "{}"))
        vt = _parse_set(mapping.get("Vt", "{}"))
        productions = _parse_productions(mapping.get("P", "{}"))
        start_symbol = mapping.get("S", "").strip()

        if not start_symbol:
            raise ValueError("Grammar start symbol S is required.")
        if start_symbol not in vn:
            raise ValueError("Start symbol must be in Vn.")

        return cls(non_terminals=vn, terminals=vt, productions=productions, start_symbol=start_symbol)

    def symbol_type(self, symbol: str) -> str:
        if symbol in self.non_terminals:
            return "NON_TERMINAL"
        if symbol in self.terminals:
            return "TERMINAL"
        return "UNKNOWN"


@dataclass
class ParseNode:
    symbol: str
    children: List["ParseNode"]
    token: Optional[str] = None


@dataclass
class ParseResult:
    success: bool
    root: Optional[ParseNode]
    tokens: List[str]

    def contains_non_terminal(self, target: str) -> bool:
        if not self.root:
            return False
        return _contains_label(self.root, target)


class CFGParser:
    def __init__(self, grammar: Grammar):
        self.grammar = grammar
        self._memo: Dict[Tuple[str, int], List[Tuple[ParseNode, int]]] = {}
        self._tokens: List[str] = []

    def parse(self, tokens: List[str]) -> ParseResult:
        self._tokens = tokens
        self._memo.clear()

        candidates = self._parse_non_terminal(self.grammar.start_symbol, 0)
        for node, end_pos in candidates:
            if end_pos == len(tokens):
                return ParseResult(success=True, root=node, tokens=tokens)
        return ParseResult(success=False, root=None, tokens=tokens)

    def _parse_non_terminal(self, symbol: str, pos: int) -> List[Tuple[ParseNode, int]]:
        key = (symbol, pos)
        if key in self._memo:
            return self._memo[key]

        results: List[Tuple[ParseNode, int]] = []
        for rhs in self.grammar.productions.get(symbol, []):
            states: List[Tuple[List[ParseNode], int]] = [([], pos)]
            for part in rhs:
                next_states: List[Tuple[List[ParseNode], int]] = []
                for built_children, cur_pos in states:
                    for child, new_pos in self._parse_symbol(part, cur_pos):
                        next_states.append((built_children + [child], new_pos))
                states = next_states
                if not states:
                    break

            for built_children, end_pos in states:
                results.append((ParseNode(symbol=symbol, children=built_children), end_pos))

        self._memo[key] = results
        return results

    def _parse_symbol(self, symbol: str, pos: int) -> List[Tuple[ParseNode, int]]:
        if symbol in self.grammar.non_terminals:
            return self._parse_non_terminal(symbol, pos)

        if pos < len(self._tokens) and self._tokens[pos] == symbol:
            return [(ParseNode(symbol=symbol, children=[], token=self._tokens[pos]), pos + 1)]
        return []


@dataclass
class QuestionAnalysis:
    is_match: bool
    question_type: str
    term: Optional[str]
    tokens: List[str]


class QuestionSyntaxAnalyzer:
    """Internal syntax module for question-pattern recognition and slot extraction."""

    TERMINAL_LEXEMES = [
        "<TERM>",
        "解释",
        "说明",
        "一下",
        "定义",
        "含义",
        "意思",
        "什么",
        "请",
        "叫",
        "是",
        "的",
        "？",
        "?",
    ]

    def __init__(self, grammar: Optional[Grammar] = None):
        self.grammar = grammar or Grammar.from_quadruple(QUESTION_GRAMMAR_QUADRUPLE)
        self.parser = CFGParser(self.grammar)

    def analyze(self, question: str, term_lexicon: Iterable[str]) -> QuestionAnalysis:
        normalized = normalize_text(question)
        term = _extract_term(normalized, term_lexicon)
        if not term:
            term = _infer_term_by_template(normalized)

        parse_text = normalized
        if term:
            parse_text = parse_text.replace(term, "<TERM>", 1)

        tokens = _tokenize(parse_text, self.TERMINAL_LEXEMES)
        parse_result = self.parser.parse(tokens)

        question_type = "unknown"
        if parse_result.success:
            if parse_result.contains_non_terminal("EXPL_Q"):
                question_type = "explanation"
            else:
                question_type = "definition"

        return QuestionAnalysis(
            is_match=parse_result.success,
            question_type=question_type,
            term=term,
            tokens=tokens,
        )


def normalize_text(text: str) -> str:
    normalized = text.strip().replace("\u3000", "")
    normalized = normalized.replace(" ", "")
    return normalized


def _parse_set(text: str) -> Set[str]:
    core = text.strip()
    if core.startswith("{") and core.endswith("}"):
        core = core[1:-1]
    if not core:
        return set()
    return {item.strip() for item in core.split(",") if item.strip()}


def _parse_productions(text: str) -> Dict[str, List[List[str]]]:
    core = text.strip()
    if core.startswith("{") and core.endswith("}"):
        core = core[1:-1]

    productions: Dict[str, List[List[str]]] = {}
    for raw_rule in _split_rules(core):
        if "->" not in raw_rule:
            continue
        lhs, rhs = raw_rule.split("->", 1)
        lhs = lhs.strip()
        alternatives = [alt.strip() for alt in rhs.split("|") if alt.strip()]

        rhs_items: List[List[str]] = []
        for alt in alternatives:
            if alt == "ε":
                rhs_items.append([])
            else:
                rhs_items.append([part for part in alt.split() if part])

        productions[lhs] = rhs_items

    return productions


def _split_rules(core: str) -> List[str]:
    rules = []
    current = []
    depth = 0
    for ch in core:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1

        if ch == "," and depth == 0:
            rule = "".join(current).strip()
            if rule:
                rules.append(rule)
            current = []
        else:
            current.append(ch)

    tail = "".join(current).strip()
    if tail:
        rules.append(tail)
    return rules


def _contains_label(node: ParseNode, target: str) -> bool:
    if node.symbol == target:
        return True
    for child in node.children:
        if _contains_label(child, target):
            return True
    return False


def _extract_term(text: str, lexicon: Iterable[str]) -> Optional[str]:
    candidates: List[Tuple[int, int, str]] = []
    for term in lexicon:
        if not term:
            continue
        idx = text.find(term)
        if idx >= 0:
            candidates.append((idx, -len(term), term))

    if not candidates:
        return None

    candidates.sort()
    return candidates[0][2]


def _infer_term_by_template(text: str) -> Optional[str]:
    core = text.strip().rstrip("？?")
    if not core:
        return None

    templates = [
        ("什么是", ""),
        ("什么叫", ""),
        ("请解释一下", ""),
        ("请解释", ""),
        ("解释一下", ""),
        ("解释", ""),
        ("说明", ""),
    ]
    for prefix, _ in templates:
        if core.startswith(prefix):
            tail = core[len(prefix) :].strip()
            if tail:
                return tail

    suffix_templates = [
        ("是什么", ""),
        ("的定义是什么", ""),
        ("是什么意思", ""),
    ]
    for suffix, _ in suffix_templates:
        if core.endswith(suffix):
            head = core[: -len(suffix)].strip()
            if head:
                return head

    return None


def _tokenize(text: str, lexemes: List[str]) -> List[str]:
    sorted_lexemes = sorted(lexemes, key=len, reverse=True)
    tokens: List[str] = []

    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue

        matched = None
        for lex in sorted_lexemes:
            if text.startswith(lex, i):
                matched = lex
                break

        if matched:
            tokens.append(matched)
            i += len(matched)
            continue

        j = i + 1
        while j < len(text):
            if any(text.startswith(lex, j) for lex in sorted_lexemes):
                break
            if text[j].isspace():
                break
            j += 1

        tokens.append(text[i:j])
        i = j

    return tokens
