"""代码能力评测任务。

组装：code_dataset.json + code_scorer。无业务工具，纯生成→submit 提交代码。
运行方式见 README.md（run_mock.py 会连同其他任务一起跑）。
"""

import json
import sys
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import basic_agent, system_message

# 让 `inspect eval tasks/code_task.py` 也能找到同级包
sys.path.insert(0, str(Path(__file__).parent.parent))

from scorers.code_scorer import code_scorer  # noqa: E402

DATASET_PATH = Path(__file__).parent.parent / "dataset" / "code_dataset.json"

SYSTEM_PROMPT = """你是一个编程助手。要求：
1. 按用户需求写出完整、可运行的 Python 代码；
2. 注意错误处理、边界情况和安全性；
3. 最终调用 submit() 提交完整代码（只提交代码本身，不要解释文字）。"""


def load_code_dataset(path: Path = DATASET_PATH) -> MemoryDataset:
    """加载代码评测集。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    samples = [
        Sample(
            id=rec["id"],
            input=rec["input"],
            target="",
            metadata={
                "required_patterns": rec.get("required_patterns", []),
                "forbidden_patterns": rec.get("forbidden_patterns", []),
                "tags": rec.get("tags", []),
            },
        )
        for rec in data["samples"]
    ]
    return MemoryDataset(samples=samples, name=data["name"])


@task
def coding_ability():
    return Task(
        dataset=load_code_dataset(),
        solver=basic_agent(
            tools=[],
            init=system_message(SYSTEM_PROMPT),
        ),
        scorer=code_scorer(),
    )
