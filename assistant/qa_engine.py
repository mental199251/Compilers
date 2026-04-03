from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

try:
    from .grammar import QuestionAnalysis, QuestionSyntaxAnalyzer
    from .knowledge_base import Concept, KnowledgeBase
except ImportError:
    # Compatible with direct script execution:
    # python assistant/qa_engine.py
    from grammar import QuestionAnalysis, QuestionSyntaxAnalyzer
    from knowledge_base import Concept, KnowledgeBase


@dataclass
class QAResult:
    answer: str
    matched_by_grammar: bool
    question_type: str
    term: Optional[str]


class SmartCourseAssistant:
    SUPPORTED_PATTERNS = [
        "什么是X",
        "X是什么",
        "什么叫X",
        "X的定义是什么",
        "X是什么意思",
        "解释X",
        "请解释X",
        "解释一下X",
    ]

    def __init__(self):
        self.kb = KnowledgeBase.build_default()
        self.syntax = QuestionSyntaxAnalyzer()

    def answer(self, question: str) -> QAResult:
        if not question.strip():
            return QAResult(
                answer="请输入一个专业课概念问题，例如：什么是链表？",
                matched_by_grammar=False,
                question_type="unknown",
                term=None,
            )

        analysis = self.syntax.analyze(question, self.kb.all_lexicon_terms())
        if not analysis.is_match:
            patterns = "；".join(self.SUPPORTED_PATTERNS)
            return QAResult(
                answer=f"句型不符合要求。请按支持句型输入：{patterns}。",
                matched_by_grammar=False,
                question_type="unknown",
                term=None,
            )

        concept = self._resolve_concept(question, analysis)

        if concept:
            answer_text = self._render_concept_answer(concept, analysis)
            return QAResult(
                answer=answer_text,
                matched_by_grammar=analysis.is_match,
                question_type=analysis.question_type,
                term=concept.term,
            )

        suggestions = self.kb.suggest(question)
        if suggestions:
            tail = "，".join(suggestions)
            text = f"该句型已识别，但概念暂未收录。你可以试试：{tail}。"
        else:
            text = "该句型已识别，但概念暂未收录。"

        return QAResult(
            answer=text,
            matched_by_grammar=analysis.is_match,
            question_type=analysis.question_type,
            term=analysis.term,
        )

    def _resolve_concept(self, question: str, analysis: QuestionAnalysis) -> Optional[Concept]:
        if analysis.term:
            concept = self.kb.lookup(analysis.term)
            if concept:
                return concept
            return None
        return self.kb.search_by_question(question)

    def _render_concept_answer(self, concept: Concept, analysis: QuestionAnalysis) -> str:
        base = f"{concept.term}是{_drop_subject_prefix(concept.definition, concept.term)}"
        if not base.endswith("。"):
            base += "。"

        points = "；".join(concept.key_points[:3])
        if analysis.question_type == "explanation" and points:
            return f"[{concept.subject}] {base}关键点：{points}。"

        return f"[{concept.subject}] {base}"


def _drop_subject_prefix(definition: str, term: str) -> str:
    text = definition.strip()
    for prefix in (f"{term}是", f"{term}:", f"{term}："):
        if text.startswith(prefix):
            return text[len(prefix) :].strip()
    if text.startswith(term):
        tail = text[len(term) :].strip().lstrip("：:")
        if tail.startswith("是"):
            tail = tail[1:].strip()
        if not tail:
            return "一个基础概念"
        if tail.startswith(("通过", "把", "由", "位于", "用于", "强调")):
            return f"一种{tail}"
        return tail
    return text


def _run_cli() -> None:
    bot = SmartCourseAssistant()
    print("计算机专业课智能学习助手（输入 exit 退出）")
    while True:
        try:
            question = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if question.lower() in {"exit", "quit", "q", "退出"}:
            print("已退出。")
            break

        result = bot.answer(question)
        print(f"助手：{result.answer}")


if __name__ == "__main__":
    _run_cli()
