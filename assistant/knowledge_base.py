from __future__ import annotations

from dataclasses import dataclass
from difflib import get_close_matches
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class Concept:
    term: str
    subject: str
    definition: str
    key_points: List[str]
    aliases: List[str]


class KnowledgeBase:
    def __init__(self, concepts: Iterable[Concept]):
        self._concepts: Dict[str, Concept] = {concept.term: concept for concept in concepts}
        self._alias_to_term: Dict[str, str] = {}

        for concept in concepts:
            self._alias_to_term[_norm(concept.term)] = concept.term
            for alias in concept.aliases:
                self._alias_to_term[_norm(alias)] = concept.term

    @classmethod
    def build_default(cls) -> "KnowledgeBase":
        return cls(_default_concepts())

    def all_lexicon_terms(self) -> List[str]:
        raw_aliases: List[str] = []
        for concept in self._concepts.values():
            raw_aliases.append(concept.term)
            raw_aliases.extend(concept.aliases)
        return sorted(set(raw_aliases), key=len, reverse=True)

    def lookup(self, raw_term: str) -> Optional[Concept]:
        term = self._alias_to_term.get(_norm(raw_term))
        if not term:
            return None
        return self._concepts.get(term)

    def search_by_question(self, question: str) -> Optional[Concept]:
        q = _norm(question)
        if not q:
            return None

        scored: List[tuple[int, Concept]] = []
        for concept in self._concepts.values():
            score = 0
            keys = [concept.term] + concept.aliases + concept.key_points
            for key in keys:
                if _norm(key) and _norm(key) in q:
                    score += max(len(_norm(key)), 1)
            if score > 0:
                scored.append((score, concept))

        if not scored:
            return None

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]

    def suggest(self, question: str, limit: int = 3) -> List[str]:
        candidates = list(self._alias_to_term.keys())
        guessed = get_close_matches(_norm(question), candidates, n=limit, cutoff=0.3)

        out: List[str] = []
        for alias in guessed:
            term = self._alias_to_term[alias]
            if term not in out:
                out.append(term)
        return out[:limit]

    def subjects(self) -> List[str]:
        return sorted({concept.subject for concept in self._concepts.values()})

    def quick_reference(self, max_per_subject: int = 8) -> Dict[str, List[dict]]:
        grouped: Dict[str, List[Concept]] = {}
        for concept in self._concepts.values():
            grouped.setdefault(concept.subject, []).append(concept)

        output: Dict[str, List[dict]] = {}
        for subject in sorted(grouped.keys()):
            concepts = sorted(grouped[subject], key=lambda c: c.term)[:max_per_subject]
            output[subject] = [self._concept_to_quick_item(concept) for concept in concepts]
        return output

    @staticmethod
    def _concept_to_quick_item(concept: Concept) -> dict:
        return {
            "term": concept.term,
            "subject": concept.subject,
            "definition": concept.definition,
            "key_points": concept.key_points[:4],
        }


def _norm(text: str) -> str:
    return text.strip().replace(" ", "").replace("\u3000", "").lower()


def _default_concepts() -> List[Concept]:
    return [
        Concept(
            term="链表",
            subject="数据结构",
            definition="链表是一种线性数据结构，由若干节点通过指针连接而成，节点在内存中不要求连续存放。",
            key_points=["节点", "指针", "非连续存储", "插入删除高效"],
            aliases=["单链表", "linkedlist"],
        ),
        Concept(
            term="栈",
            subject="数据结构",
            definition="栈是一种后进先出（LIFO）的线性结构，插入和删除都在栈顶进行。",
            key_points=["后进先出", "栈顶", "压栈", "出栈"],
            aliases=["stack"],
        ),
        Concept(
            term="队列",
            subject="数据结构",
            definition="队列是一种先进先出（FIFO）的线性结构，入队在队尾，出队在队头。",
            key_points=["先进先出", "队头", "队尾", "入队", "出队"],
            aliases=["queue"],
        ),
        Concept(
            term="哈希表",
            subject="数据结构",
            definition="哈希表通过哈希函数把键映射到数组位置，实现平均常数时间的查找和更新。",
            key_points=["哈希函数", "冲突处理", "装载因子", "平均O(1)"],
            aliases=["散列表", "hash表", "hashtable"],
        ),
        Concept(
            term="二叉树",
            subject="数据结构",
            definition="二叉树是每个节点最多有两个孩子节点的树形结构，常用于分层组织数据。",
            key_points=["根节点", "左右子树", "递归定义", "遍历"],
            aliases=["binarytree"],
        ),
        Concept(
            term="图",
            subject="数据结构",
            definition="图由顶点和边构成，用于描述对象之间的任意关系，可分为有向图和无向图。",
            key_points=["顶点", "边", "有向图", "无向图", "邻接关系"],
            aliases=["graph"],
        ),
        Concept(
            term="时间复杂度",
            subject="数据结构",
            definition="时间复杂度用于描述算法执行时间随输入规模增长的变化趋势，常用大O记号表示。",
            key_points=["大O", "渐进分析", "最坏情况", "平均情况"],
            aliases=["复杂度", "timecomplexity"],
        ),
        Concept(
            term="词法分析",
            subject="编译原理",
            definition="词法分析是编译前端的阶段之一，负责把字符流切分为记号序列（Token序列）。",
            key_points=["Token", "正则", "自动机", "扫描器"],
            aliases=["lexicalanalysis", "词法"],
        ),
        Concept(
            term="语法分析",
            subject="编译原理",
            definition="语法分析根据文法规则检查Token序列结构是否合法，并构建语法树。",
            key_points=["上下文无关文法", "语法树", "LL", "LR"],
            aliases=["parsing", "syntaxanalysis"],
        ),
        Concept(
            term="上下文无关文法",
            subject="编译原理",
            definition="上下文无关文法是形式化描述语言语法的工具，产生式左侧通常是单个非终结符。",
            key_points=["产生式", "非终结符", "终结符", "开始符号"],
            aliases=["cfg", "文法"],
        ),
        Concept(
            term="终结符",
            subject="编译原理",
            definition="终结符是文法中不能继续被替换的符号，通常对应词法单元或具体字符。",
            key_points=["不可再推导", "词法单元", "叶子节点"],
            aliases=["terminal"],
        ),
        Concept(
            term="非终结符",
            subject="编译原理",
            definition="非终结符是可以继续通过产生式展开的符号，用于表示语法结构类别。",
            key_points=["可继续推导", "语法类别", "中间节点"],
            aliases=["nonterminal"],
        ),
        Concept(
            term="句型",
            subject="编译原理",
            definition="句型是从开始符号出发经过若干步推导得到的符号串，可以同时包含终结符和非终结符。",
            key_points=["推导", "符号串", "可含非终结符"],
            aliases=["sententialform"],
        ),
        Concept(
            term="句子",
            subject="编译原理",
            definition="句子是从开始符号推导得到且只包含终结符的符号串。",
            key_points=["终结符串", "可由开始符号推导", "语言成员"],
            aliases=["sentence"],
        ),
        Concept(
            term="LL(1)",
            subject="编译原理",
            definition="LL(1)是一类自顶向下分析方法，按从左到右扫描并构造最左推导，使用1个向前看符号。",
            key_points=["自顶向下", "最左推导", "预测分析表", "无回溯"],
            aliases=["ll1", "预测分析"],
        ),
        Concept(
            term="指令周期",
            subject="计算机组成原理",
            definition="指令周期是CPU完成一条指令所经历的完整过程，通常包含取指、译码、执行等阶段。",
            key_points=["取指", "译码", "执行", "访存", "写回"],
            aliases=["instructioncycle"],
        ),
        Concept(
            term="流水线",
            subject="计算机组成原理",
            definition="流水线把指令执行划分为多个阶段并行处理，以提高处理器吞吐率。",
            key_points=["阶段并行", "吞吐率", "冒险", "气泡"],
            aliases=["pipeline"],
        ),
        Concept(
            term="CPI",
            subject="计算机组成原理",
            definition="CPI是每条指令平均需要的时钟周期数，常用于衡量处理器执行效率。",
            key_points=["每条指令周期数", "性能指标", "与时钟频率相关"],
            aliases=["每条指令周期", "cyclesperinstruction"],
        ),
        Concept(
            term="Cache",
            subject="计算机组成原理",
            definition="Cache是位于CPU与主存之间的小容量高速存储器，用于利用局部性原理降低平均访存时间。",
            key_points=["局部性", "命中率", "替换策略", "高速缓存"],
            aliases=["高速缓存", "cache"],
        ),
        Concept(
            term="冯诺依曼结构",
            subject="计算机组成原理",
            definition="冯诺依曼结构强调存储程序思想，数据和指令统一存放在存储器中并由CPU顺序取用。",
            key_points=["存储程序", "统一存储", "顺序执行", "五大部件"],
            aliases=["vonneumann", "冯诺依曼体系"],
        ),
        Concept(
            term="句柄",
            subject="编译原理",
            definition="句柄是某个句型中最左可归约短语，是自底向上分析一次归约对应的那段短语。",
            key_points=["最左可归约短语", "归约步骤", "自底向上分析", "推导逆过程"],
            aliases=["handle", "可归约短语"],
        ),
        Concept(
            term="0型文法",
            subject="编译原理",
            definition="0型文法是无限制文法，产生式左部只要求至少含有一个非终结符。",
            key_points=["无限制文法", "表达能力最强", "左部含非终结符", "乔姆斯基层次"],
            aliases=["type-0", "短语结构文法", "无限制文法"],
        ),
        Concept(
            term="1型文法",
            subject="编译原理",
            definition="1型文法是上下文有关文法，通常满足产生式长度非收缩（可含开始符号到ε的特例）。",
            key_points=["上下文有关", "非收缩产生式", "线性有界自动机", "包含2型文法"],
            aliases=["type-1", "上下文有关文法", "csg"],
        ),
        Concept(
            term="2型文法",
            subject="编译原理",
            definition="2型文法是上下文无关文法，产生式左部是单个非终结符。",
            key_points=["上下文无关", "左部单非终结符", "CFG", "语法树"],
            aliases=["type-2", "上下文无关文法", "cfg"],
        ),
        Concept(
            term="3型文法",
            subject="编译原理",
            definition="3型文法是正规文法，产生式通常形如A->aB或A->a，可由有限自动机识别。",
            key_points=["正规文法", "线性产生式", "有限自动机", "词法分析基础"],
            aliases=["type-3", "正规文法", "regulargrammar"],
        ),
        Concept(
            term="词法分析器",
            subject="编译原理",
            definition="词法分析器把输入字符流切分成Token序列，为语法分析器提供输入。",
            key_points=["扫描器", "Token切分", "正则模式", "编译前端"],
            aliases=["lexer", "scanner", "扫描器"],
        ),
    ]
