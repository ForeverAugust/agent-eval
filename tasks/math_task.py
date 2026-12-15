"""数学能力评测任务。

组装：math_dataset.json + math_scorer。无业务工具，纯生成→submit 提交答案。
运行方式见 README.md（run_mock.py 会连同其他任务一起跑）。
"""

import json
import sys
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import basic_agent, system_message

# 让 `inspect eval tasks/math_task.py` 也能找到同级包
sys.path.insert(0, str(Path(__file__).parent.parent))

from scorers.math_scorer import math_scorer  # noqa: E402

DATASET_PATH = Path(__file__).parent.parent / "dataset" / "math_dataset.json"

SYSTEM_PROMPT = """你是一个数学解题助手。要求：
1. 仔细审题，可以先在心里逐步推理；
2. 最终调用 submit() 提交答案，只提交最终结果本身（如 408、11/12），不要带推导过程。"""


def load_math_dataset(path: Path = DATASET_PATH) -> MemoryDataset:
    """加载数学评测集。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    samples = [
        Sample(
            id=rec["id"],
            input=rec["input"],
            target=rec.get("expected_answer", ""),
            metadata={
                "expected_answer": rec.get("expected_answer", ""),
                "tags": rec.get("tags", []),
            },
        )
        for rec in data["samples"]
    ]
    return MemoryDataset(samples=samples, name=data["name"])


@task
def math_ability():
    return Task(
        dataset=load_math_dataset(),
        solver=basic_agent(
            tools=[],
            init=system_message(SYSTEM_PROMPT),
        ),
        scorer=math_scorer(),
    )
