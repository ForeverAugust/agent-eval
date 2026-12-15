"""自定义评分器：数学能力评分（答案正确性）。

维度：answer_correct —— submit() 提交的答案与 expected_answer 是否一致。
比较规则：先精确匹配（去空白/逗号），再尝试数值比较（含分数转小数），
最后从提交文本里抽取最后一个数字兜底（容忍在线模型的啰嗦回答）。
"""

import json
import re

from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import TaskState

from scorers.custom_scorer import _final_text


def _norm(s: str) -> str:
    return s.strip().replace(" ", "").replace(",", "")


def _to_float(s: str) -> float | None:
    """支持 '408'、'3.14'、'11/12'（分数转小数）。"""
    s = _norm(s)
    if "/" in s:
        try:
            num, den = s.split("/", 1)
            return float(num) / float(den)
        except (ValueError, ZeroDivisionError):
            return None
    try:
        return float(s)
    except ValueError:
        return None


def _answer_correct(expected: str, submitted: str) -> bool:
    e, s = _norm(expected), _norm(submitted)
    if e == s:
        return True
    fe, fs = _to_float(e), _to_float(s)
    if fe is not None and fs is not None:
        return abs(fe - fs) < 1e-9
    # 兜底：提交文本里取最后一个数字（在线模型常带推导过程）
    nums = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", submitted)
    if nums:
        fn = _to_float(nums[-1])
        return fe is not None and fn is not None and abs(fe - fn) < 1e-9
    return False


@scorer(metrics=[mean()])
def math_scorer():
    async def score(state: TaskState, target: Target):
        expected = state.metadata.get("expected_answer", "") or target.text
        submitted = _final_text(state)
        correct = _answer_correct(expected, submitted)

        breakdown = {
            "answer_correct": int(correct),
            "expected": expected,
            "submitted": submitted[:200],
        }
        return Score(
            value=1.0 if correct else 0.0,
            answer=submitted,
            explanation=json.dumps(breakdown, ensure_ascii=False, indent=2),
        )

    return score
