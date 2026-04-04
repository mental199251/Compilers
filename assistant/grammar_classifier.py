from __future__ import annotations

from typing import Dict, List, Sequence, Tuple


EPSILON_SET = {"ε", "epsilon", "eps", "EPSILON", "EPS"}


class GrammarClassifier:
    def classify(self, quadruple: str) -> dict:
        data = _parse_quadruple(quadruple)
        vn: set[str] = data["Vn"]
        vt: set[str] = data["Vt"]
        productions: List[Tuple[List[str], List[str]]] = data["P"]
        start_symbol: str = data["S"]

        rhs_all = [symbol for _, rhs in productions for symbol in rhs]
        epsilon_special_ok = all(symbol != start_symbol for symbol in rhs_all)

        type0_errors = _check_type0(productions, vn)
        is_type0 = len(type0_errors) == 0

        type1_errors = _check_type1(productions, start_symbol, epsilon_special_ok)
        is_type1 = is_type0 and len(type1_errors) == 0

        type2_errors = _check_type2(productions, vn)
        is_type2 = is_type0 and len(type2_errors) == 0

        type3_errors, linear_direction = _check_type3(
            productions,
            vn,
            vt,
            start_symbol,
            epsilon_special_ok,
            is_type2,
        )
        is_type3 = is_type2 and len(type3_errors) == 0

        if is_type3:
            grammar_type = "3型文法"
            reason = "所有产生式满足正规文法的线性形式（方向一致）。"
        elif is_type2:
            grammar_type = "2型文法"
            reason = "所有产生式左部都是单个非终结符，但不满足3型线性限制。"
        elif is_type1:
            grammar_type = "1型文法"
            reason = "满足非收缩条件（含开始符号到ε的特例），但不满足2型条件。"
        elif is_type0:
            grammar_type = "0型文法"
            reason = "仅满足0型约束（左部至少含一个非终结符）。"
        else:
            grammar_type = "非乔姆斯基层次文法"
            reason = "存在产生式左部不含非终结符，无法归入0/1/2/3型。"

        details = {
            "start_symbol": start_symbol,
            "production_count": len(productions),
            "non_terminal_count": len(vn),
            "terminal_count": len(vt),
            "is_type_0": is_type0,
            "is_type_1": is_type1,
            "is_type_2": is_type2,
            "is_type_3": is_type3,
            "linear_direction": linear_direction,
            "violations": {
                "type_0": type0_errors,
                "type_1": type1_errors,
                "type_2": type2_errors,
                "type_3": type3_errors,
            },
            "features": [
                "0型：左部至少包含一个非终结符。",
                "1型：除S->ε特例，满足 |α| <= |β|（非收缩）。",
                "2型：每条产生式形如 A->γ（A为单个非终结符）。",
                "3型：每条产生式形如 A->aB 或 A->a（方向一致，可含S->ε特例）。",
            ],
        }

        return {
            "type": grammar_type,
            "reason": reason,
            "details": details,
        }


def _parse_quadruple(quadruple: str) -> Dict[str, object]:
    parts = [part.strip() for part in str(quadruple).split(";") if part.strip()]
    mapping: Dict[str, str] = {}
    for part in parts:
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        mapping[key.strip()] = value.strip()

    vn = _parse_set(mapping.get("Vn", ""))
    vt = _parse_set(mapping.get("Vt", ""))
    start_symbol = mapping.get("S", "").strip()
    raw_p = _strip_braces(mapping.get("P", ""))

    if not vn:
        raise ValueError("Vn 不能为空")
    if not start_symbol:
        raise ValueError("S 不能为空")

    symbol_order = sorted(vn | vt, key=len, reverse=True)
    productions: List[Tuple[List[str], List[str]]] = []
    for rule in _split_rules(raw_p):
        if "->" not in rule:
            continue
        lhs_text, rhs_text = rule.split("->", 1)
        lhs = _tokenize_side(lhs_text, symbol_order, is_rhs=False)
        alternatives = [item.strip() for item in rhs_text.split("|") if item.strip()]
        for alt in alternatives:
            rhs = _tokenize_side(alt, symbol_order, is_rhs=True)
            productions.append((lhs, rhs))

    if not productions:
        raise ValueError("P 不能为空，且至少要有一条产生式")

    return {
        "Vn": vn,
        "Vt": vt,
        "S": start_symbol,
        "P": productions,
    }


def _parse_set(text: str) -> set[str]:
    content = _strip_braces(text)
    if not content:
        return set()
    return {item.strip() for item in content.split(",") if item.strip()}


def _strip_braces(text: str) -> str:
    content = text.strip()
    if content.startswith("{") and content.endswith("}"):
        return content[1:-1]
    return content


def _split_rules(text: str) -> List[str]:
    rules: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            rule = "".join(buf).strip()
            if rule:
                rules.append(rule)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        rules.append(tail)
    return rules


def _tokenize_side(text: str, symbols: Sequence[str], is_rhs: bool) -> List[str]:
    raw = text.strip()
    if not raw:
        return []
    if is_rhs and raw in EPSILON_SET:
        return []

    if " " in raw:
        items = [item for item in raw.split() if item]
        if is_rhs and len(items) == 1 and items[0] in EPSILON_SET:
            return []
        return items

    tokens: List[str] = []
    i = 0
    while i < len(raw):
        if raw[i].isspace():
            i += 1
            continue
        matched = None
        for symbol in symbols:
            if raw.startswith(symbol, i):
                matched = symbol
                break
        if matched is not None:
            tokens.append(matched)
            i += len(matched)
            continue
        j = i + 1
        while j < len(raw):
            if any(raw.startswith(symbol, j) for symbol in symbols):
                break
            if raw[j].isspace():
                break
            j += 1
        tokens.append(raw[i:j])
        i = j
    if is_rhs and len(tokens) == 1 and tokens[0] in EPSILON_SET:
        return []
    return tokens


def _check_type0(productions: Sequence[Tuple[List[str], List[str]]], vn: set[str]) -> List[str]:
    errors: List[str] = []
    for lhs, rhs in productions:
        if not lhs:
            errors.append(f"左部为空：{_rule_text(lhs, rhs)}")
            continue
        if not any(symbol in vn for symbol in lhs):
            errors.append(f"左部不含非终结符：{_rule_text(lhs, rhs)}")
    return errors


def _check_type1(
    productions: Sequence[Tuple[List[str], List[str]]],
    start_symbol: str,
    epsilon_special_ok: bool,
) -> List[str]:
    errors: List[str] = []
    for lhs, rhs in productions:
        if len(rhs) >= len(lhs):
            continue
        is_start_to_epsilon = len(rhs) == 0 and lhs == [start_symbol]
        if is_start_to_epsilon and epsilon_special_ok:
            continue
        errors.append(f"不满足非收缩：{_rule_text(lhs, rhs)}")
    return errors


def _check_type2(productions: Sequence[Tuple[List[str], List[str]]], vn: set[str]) -> List[str]:
    errors: List[str] = []
    for lhs, rhs in productions:
        if len(lhs) == 1 and lhs[0] in vn:
            continue
        errors.append(f"左部不是单个非终结符：{_rule_text(lhs, rhs)}")
    return errors


def _check_type3(
    productions: Sequence[Tuple[List[str], List[str]]],
    vn: set[str],
    vt: set[str],
    start_symbol: str,
    epsilon_special_ok: bool,
    is_type2: bool,
) -> Tuple[List[str], str]:
    if not is_type2:
        return (["不满足2型文法前提"], "none")

    errors: List[str] = []
    directions: set[str] = set()

    for lhs, rhs in productions:
        if len(rhs) == 0:
            if lhs == [start_symbol] and epsilon_special_ok:
                continue
            errors.append(f"ε产生式非法：{_rule_text(lhs, rhs)}")
            continue

        if len(rhs) == 1:
            if rhs[0] in vt:
                continue
            errors.append(f"3型长度1右部必须为终结符：{_rule_text(lhs, rhs)}")
            continue

        if len(rhs) == 2:
            first, second = rhs
            if first in vt and second in vn:
                directions.add("right")
                continue
            if first in vn and second in vt:
                directions.add("left")
                continue
            errors.append(f"3型长度2右部不满足线性形式：{_rule_text(lhs, rhs)}")
            continue

        errors.append(f"3型右部长度不能超过2：{_rule_text(lhs, rhs)}")

    if len(directions) > 1:
        errors.append("同时出现左线性与右线性规则，方向不一致")

    direction = "none" if not directions else sorted(directions)[0]
    return errors, direction


def _rule_text(lhs: Sequence[str], rhs: Sequence[str]) -> str:
    left = " ".join(lhs) if lhs else "ε"
    right = " ".join(rhs) if rhs else "ε"
    return f"{left} -> {right}"
