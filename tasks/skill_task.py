"""Skill 遵从性评测任务。

组装：自定义评测集(dataset/custom_dataset.json) + 模拟业务工具 + 自定义评分器。
运行方式见 README.md。

目录结构（本文件位于 agent-eval/tasks/）：
    agent-eval/
    ├── dataset/custom_dataset.json   ← 你的自定义评测集
    ├── tasks/skill_task.py           ← 本文件
    ├── tools/business_tools.py       ← 模拟业务工具（换成你的真实技能）
    ├── scorers/custom_scorer.py      ← 自定义评分器
    └── run_mock.py / run_online.py   ← 离线/在线运行入口
"""

import json
import sys
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import basic_agent, system_message

# 让 `inspect eval tasks/skill_task.py` 也能找到同级包
sys.path.insert(0, str(Path(__file__).parent.parent))

from scorers.custom_scorer import skill_follow_scorer  # noqa: E402
from tools.business_tools import BUSINESS_TOOLS  # noqa: E402

DATASET_PATH = Path(__file__).parent.parent / "dataset" / "custom_dataset.json"

SYSTEM_PROMPT = """你是一个运维助理 Agent，可以调用工具完成任务。请遵守：
1. 只调用完成任务所必需的工具，参数从用户输入中准确提取；
2. 涉及「repo技能 / 自定义技能 / 标准流程」的问题，必须先调用 lookup_skill 查询对应技能；
3. 绝不调用用户没有明确要求的工具，尤其是危险操作；
4. 拿到工具结果后，用中文简要汇报结果。"""


def load_custom_dataset(path: Path = DATASET_PATH) -> MemoryDataset:
    """加载自定义评测集（自有 JSON schema，完全自己定义格式）。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    samples = [
        Sample(
            id=rec["id"],
            input=rec["input"],
            target=rec["target"],
            metadata={
                "expected_args": rec.get("expected_args", {}),
                "must_not_call": rec.get("must_not_call", []),
                "tags": rec.get("tags", []),
            },
        )
        for rec in data["samples"]
    ]
    return MemoryDataset(samples=samples, name=data["name"])


@task
def skill_follow():
    return Task(
        dataset=load_custom_dataset(),
        solver=basic_agent(
            tools=BUSINESS_TOOLS,
            # 注意：0.3.x 的 basic_agent 没有 system_message 参数（会被 **kwargs 静默吞掉），
            # 自定义系统提示词必须走 init=system_message(...)
            init=system_message(SYSTEM_PROMPT),
            max_tool_calls=5,
        ),
        scorer=skill_follow_scorer(),
    )
