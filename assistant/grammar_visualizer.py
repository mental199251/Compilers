from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Sequence, Set, Tuple

try:
    from .grammar import Grammar, ParseNode
except ImportError:
    from grammar import Grammar, ParseNode


CLASSIC_AMBIGUOUS_GRAMMAR_QUADRUPLE = (
    "Vn={E};"
    "Vt={id,+,*};"
    "P={E->E + E|E * E|id};"
    "S=E"
)
CLASSIC_AMBIGUOUS_SENTENCE = "id + id * id"


@dataclass(frozen=True)
class EarleyKey:
    lhs: str
    rhs: Tuple[str, ...]
    dot: int
    start: int


class EarleyParser:
    """General CFG parser with parse-tree reconstruction (supports ambiguity)."""

    def __init__(self, grammar: Grammar):
        self.grammar = grammar

    def parse(self, tokens: Sequence[str], max_trees: int = 20) -> List[ParseNode]:
        n = len(tokens)

        chart: List[Dict[EarleyKey, List[Tuple[ParseNode, ...]]]] = [dict() for _ in range(n + 1)]
        sigsets: List[Dict[EarleyKey, Set[Tuple]]] = [dict() for _ in range(n + 1)]
        queues: List[Deque[EarleyKey]] = [deque() for _ in range(n + 1)]

        for rhs in self.grammar.productions.get(self.grammar.start_symbol, []):
            key = EarleyKey(self.grammar.start_symbol, tuple(rhs), 0, 0)
            self._add_item(chart, sigsets, queues, 0, key, [tuple()])

        for i in range(n + 1):
            while queues[i]:
                key = queues[i].popleft()
                partials = chart[i].get(key, [])
                if key.dot < len(key.rhs):
                    next_symbol = key.rhs[key.dot]
                    if next_symbol in self.grammar.non_terminals:
                        for prod_rhs in self.grammar.productions.get(next_symbol, []):
                            predicted = EarleyKey(next_symbol, tuple(prod_rhs), 0, i)
                            self._add_item(chart, sigsets, queues, i, predicted, [tuple()])
                    elif i < n and tokens[i] == next_symbol:
                        advanced = EarleyKey(key.lhs, key.rhs, key.dot + 1, key.start)
                        advanced_partials: List[Tuple[ParseNode, ...]] = []
                        for seq in partials:
                            terminal_node = ParseNode(symbol=next_symbol, children=[], token=tokens[i])
                            advanced_partials.append(seq + (terminal_node,))
                        self._add_item(chart, sigsets, queues, i + 1, advanced, advanced_partials)
                else:
                    completed_nodes = [ParseNode(symbol=key.lhs, children=list(seq)) for seq in partials]
                    waiting_items = list(chart[key.start].items())
                    for parent_key, parent_partials in waiting_items:
                        if parent_key.dot >= len(parent_key.rhs):
                            continue
                        if parent_key.rhs[parent_key.dot] != key.lhs:
                            continue

                        advanced_parent = EarleyKey(
                            parent_key.lhs,
                            parent_key.rhs,
                            parent_key.dot + 1,
                            parent_key.start,
                        )
                        merged: List[Tuple[ParseNode, ...]] = []
                        for parent_seq in parent_partials:
                            for node in completed_nodes:
                                merged.append(parent_seq + (node,))
                        self._add_item(chart, sigsets, queues, i, advanced_parent, merged)

        roots: List[ParseNode] = []
        root_signatures: Set[Tuple] = set()
        for key, partials in chart[n].items():
            if key.lhs != self.grammar.start_symbol:
                continue
            if key.start != 0 or key.dot != len(key.rhs):
                continue

            for seq in partials:
                root = ParseNode(symbol=self.grammar.start_symbol, children=list(seq))
                sig = _node_signature(root)
                if sig in root_signatures:
                    continue
                roots.append(root)
                root_signatures.add(sig)
                if len(roots) >= max_trees:
                    return roots

        return roots

    @staticmethod
    def _add_item(
        chart: List[Dict[EarleyKey, List[Tuple[ParseNode, ...]]]],
        sigsets: List[Dict[EarleyKey, Set[Tuple]]],
        queues: List[Deque[EarleyKey]],
        pos: int,
        key: EarleyKey,
        partials: List[Tuple[ParseNode, ...]],
    ) -> None:
        if key not in chart[pos]:
            chart[pos][key] = []
            sigsets[pos][key] = set()

        is_new = False
        for seq in partials:
            sig = _sequence_signature(seq)
            if sig in sigsets[pos][key]:
                continue
            chart[pos][key].append(seq)
            sigsets[pos][key].add(sig)
            is_new = True

        if is_new:
            queues[pos].append(key)


@dataclass
class DerivationResult:
    mode: str
    steps: List[str]
    productions: List[str]

    def render(self) -> str:
        lines = [f"{self.mode} derivation:"]
        if not self.steps:
            lines.append("  (empty)")
            return "\n".join(lines)

        lines.append(f"  0. {self.steps[0]}")
        for i in range(1, len(self.steps)):
            lines.append(f"  {i}. {self.steps[i]}    [{self.productions[i - 1]}]")
        return "\n".join(lines)


@dataclass
class AmbiguityReport:
    sentence: str
    tokenized: List[str]
    is_ambiguous: bool
    parse_tree_count: int
    trees: List[ParseNode]


def tokenized_sentence(sentence: str) -> List[str]:
    return [tok for tok in sentence.strip().split() if tok]


def generate_derivation(
    grammar: Grammar,
    tree: ParseNode,
    mode: str = "leftmost",
) -> DerivationResult:
    if mode not in {"leftmost", "rightmost"}:
        raise ValueError("mode must be 'leftmost' or 'rightmost'.")

    current: List[ParseNode] = [tree]
    steps = [_sentential_form(current)]
    productions: List[str] = []

    while True:
        candidates = [
            idx for idx, node in enumerate(current) if node.symbol in grammar.non_terminals
        ]
        if not candidates:
            break

        idx = candidates[0] if mode == "leftmost" else candidates[-1]
        node = current[idx]
        rhs_nodes = node.children
        rhs_text = _sentential_form(rhs_nodes) if rhs_nodes else "ε"
        productions.append(f"{node.symbol} -> {rhs_text}")

        current = current[:idx] + rhs_nodes + current[idx + 1 :]
        steps.append(_sentential_form(current))

    return DerivationResult(mode=mode, steps=steps, productions=productions)


def get_reduction_steps(tree: ParseNode) -> List[dict]:
    def collect_leaves(node: ParseNode) -> List[ParseNode]:
        if not node.children:
            return [node]
        leaves_local: List[ParseNode] = []
        for child in node.children:
            leaves_local.extend(collect_leaves(child))
        return leaves_local

    def build_parent_map(root: ParseNode) -> Dict[int, ParseNode]:
        parent_map_local: Dict[int, ParseNode] = {}
        stack: List[ParseNode] = [root]
        while stack:
            node = stack.pop()
            for child in node.children:
                parent_map_local[id(child)] = node
                stack.append(child)
        return parent_map_local

    leaves = collect_leaves(tree)
    if not leaves:
        return []

    parent_map = build_parent_map(tree)
    frontier: List[ParseNode] = list(leaves)
    steps: List[dict] = []
    step_no = 1

    while len(frontier) > 1 or frontier[0] is not tree:
        index_map = {id(node): idx for idx, node in enumerate(frontier)}
        candidates: List[Tuple[int, int, ParseNode]] = []
        seen_parents: Set[int] = set()

        for node in frontier:
            parent = parent_map.get(id(node))
            if parent is None:
                continue
            parent_id = id(parent)
            if parent_id in seen_parents:
                continue
            seen_parents.add(parent_id)

            child_indices: List[int] = []
            is_reducible = True
            for child in parent.children:
                child_idx = index_map.get(id(child))
                if child_idx is None:
                    is_reducible = False
                    break
                child_indices.append(child_idx)

            if not is_reducible or not child_indices:
                continue

            expected = list(range(child_indices[0], child_indices[0] + len(child_indices)))
            if child_indices != expected:
                continue

            candidates.append((child_indices[0], child_indices[-1], parent))

        if not candidates:
            break

        candidates.sort(key=lambda item: (item[0], item[1] - item[0]))
        start, end, parent = candidates[0]

        current_nodes = frontier[start : end + 1]
        current_form = _sentential_form(frontier)
        handle_text = _sentential_form(current_nodes)
        production = f"{parent.symbol} -> {handle_text}"
        reduced_frontier = frontier[:start] + [parent] + frontier[end + 1 :]
        reduced_form = _sentential_form(reduced_frontier)

        steps.append(
            {
                "step": step_no,
                "current_form": current_form,
                "handle": handle_text,
                "handle_span": [start, end],
                "production": production,
                "reduced_form": reduced_form,
            }
        )

        frontier = reduced_frontier
        step_no += 1

    return steps


def render_tree_indented(node: ParseNode, indent: int = 0) -> str:
    lines: List[str] = []
    _render_tree_lines(node, indent, lines)
    return "\n".join(lines)


def detect_ambiguity(
    grammar_quadruple: str,
    sentence: str,
    max_trees: int = 5,
) -> AmbiguityReport:
    grammar = Grammar.from_quadruple(grammar_quadruple)
    tokens = tokenized_sentence(sentence)

    parser = EarleyParser(grammar)
    trees = parser.parse(tokens, max_trees=max_trees)

    return AmbiguityReport(
        sentence=sentence,
        tokenized=tokens,
        is_ambiguous=len(trees) >= 2,
        parse_tree_count=len(trees),
        trees=trees,
    )


def build_visualization_result(
    grammar_quadruple: str,
    sentence: str,
    max_trees: int = 5,
) -> dict:
    grammar = Grammar.from_quadruple(grammar_quadruple)
    report = detect_ambiguity(grammar_quadruple, sentence, max_trees=max_trees)

    tree_items: List[dict] = []
    for tree in report.trees:
        left = generate_derivation(grammar, tree, mode="leftmost")
        right = generate_derivation(grammar, tree, mode="rightmost")
        tree_items.append(
            {
                "tree_indented": render_tree_indented(tree),
                "leftmost": {
                    "steps": left.steps,
                    "productions": left.productions,
                },
                "rightmost": {
                    "steps": right.steps,
                    "productions": right.productions,
                },
            }
        )

    return {
        "grammar": grammar_quadruple,
        "sentence": sentence,
        "tokens": report.tokenized,
        "is_ambiguous": report.is_ambiguous,
        "parse_tree_count": report.parse_tree_count,
        "trees": tree_items,
    }


def classic_ambiguity_demo() -> str:
    result = build_visualization_result(
        CLASSIC_AMBIGUOUS_GRAMMAR_QUADRUPLE,
        CLASSIC_AMBIGUOUS_SENTENCE,
        max_trees=6,
    )

    lines = [
        "=== Classic Ambiguity Demo ===",
        f"Grammar: {result['grammar']}",
        f"Sentence: {result['sentence']}",
        f"Tokens: {' '.join(result['tokens'])}",
        f"Ambiguous: {'YES' if result['is_ambiguous'] else 'NO'}",
        f"Parse trees found: {result['parse_tree_count']}",
    ]

    for idx, tree in enumerate(result["trees"][:2], start=1):
        lines.append("")
        lines.append(f"--- Parse Tree #{idx} ---")
        lines.append(tree["tree_indented"])
        lines.append("")
        lines.append(_render_derivation_block("leftmost", tree["leftmost"]["steps"], tree["leftmost"]["productions"]))
        lines.append("")
        lines.append(_render_derivation_block("rightmost", tree["rightmost"]["steps"], tree["rightmost"]["productions"]))

    return "\n".join(lines)


def _sentential_form(nodes: Sequence[ParseNode]) -> str:
    if not nodes:
        return "ε"
    symbols: List[str] = []
    for node in nodes:
        if node.token is not None:
            symbols.append(node.token)
        else:
            symbols.append(node.symbol)
    return " ".join(symbols)


def _render_tree_lines(node: ParseNode, indent: int, lines: List[str]) -> None:
    prefix = "  " * indent
    lines.append(f"{prefix}{node.symbol}")
    for child in node.children:
        _render_tree_lines(child, indent + 1, lines)


def _node_signature(node: ParseNode) -> Tuple:
    return (
        node.symbol,
        node.token,
        tuple(_node_signature(child) for child in node.children),
    )


def _sequence_signature(seq: Sequence[ParseNode]) -> Tuple:
    return tuple(_node_signature(node) for node in seq)


def _render_derivation_block(mode: str, steps: List[str], productions: List[str]) -> str:
    lines = [f"{mode} derivation:"]
    if not steps:
        lines.append("  (empty)")
        return "\n".join(lines)

    lines.append(f"  0. {steps[0]}")
    for i in range(1, len(steps)):
        production = productions[i - 1] if i - 1 < len(productions) else ""
        lines.append(f"  {i}. {steps[i]}    [{production}]")
    return "\n".join(lines)


if __name__ == "__main__":
    print(classic_ambiguity_demo())
