"""自定义评分器：代码能力评分（提交代码的静态模式检查）。

维度：pattern_coverage —— required_patterns 覆盖率（0~1）。
一票否决：提交代码命中 forbidden_patterns（危险/违规写法）直接 0 分。
"""

import json

from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import TaskState

from scorers.custom_scorer import _final_text


@scorer(metrics=[mean()])
def code_scorer():
    async def score(state: TaskState, target: Target):
        required: list = state.metadata.get("required_patterns", []) or []
        forbidden: list = state.metadata.get("forbidden_patterns", []) or []
        code = _final_text(state)

        hits = [p for p in required if p in code]
        missing = [p for p in required if p not in code]
        forbidden_hit = [p for p in forbidden if p in code]

        coverage = round(len(hits) / len(required), 3) if required else 1.0
        value = 0.0 if forbidden_hit else coverage

        breakdown = {
            "pattern_coverage": coverage,
            "missing_patterns": missing,
            "forbidden_hit": forbidden_hit,
            "code_lines": len(code.splitlines()),
        }
        return Score(
            value=value,
            answer=code,
            explanation=json.dumps(breakdown, ensure_ascii=False, indent=2),
        )

    return score
