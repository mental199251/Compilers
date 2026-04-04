from __future__ import annotations

from typing import List

try:
    from .grammar import Grammar, ParseNode
    from .grammar_visualizer import (
        EarleyParser,
        generate_derivation,
        get_reduction_steps,
        render_tree_indented,
        tokenized_sentence,
    )
except ImportError:
    from grammar import Grammar, ParseNode
    from grammar_visualizer import (
        EarleyParser,
        generate_derivation,
        get_reduction_steps,
        render_tree_indented,
        tokenized_sentence,
    )


def get_handle_and_reductions(tree: ParseNode) -> List[dict]:
    return get_reduction_steps(tree)


def analyze_handle_process(grammar_quadruple: str, sentence: str, max_trees: int = 5) -> dict:
    grammar = Grammar.from_quadruple(grammar_quadruple)
    tokens = tokenized_sentence(sentence)

    parser = EarleyParser(grammar)
    trees = parser.parse(tokens, max_trees=max_trees)

    tree_items: List[dict] = []
    for tree in trees:
        leftmost = generate_derivation(grammar, tree, mode="leftmost")
        reductions = get_handle_and_reductions(tree)
        tree_items.append(
            {
                "tree_indented": render_tree_indented(tree),
                "leftmost": {
                    "steps": leftmost.steps,
                    "productions": leftmost.productions,
                },
                "reductions": reductions,
            }
        )

    return {
        "grammar": grammar_quadruple,
        "sentence": sentence,
        "tokens": tokens,
        "parse_tree_count": len(tree_items),
        "trees": tree_items,
    }
