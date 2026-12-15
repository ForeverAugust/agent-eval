"""离线跑通脚本：不需要任何真实模型 API。

用 mockllm 模型 + custom_outputs 回放固定的 agent 轨迹（工具调用 + 最终回答），
验证 Task / 工具 / 评分器 / 日志落盘整条链路。

用法：
    python run_mock.py          # 在线运行的彩排（不花一分钱）
    inspect view logs           # 查看评测结果看板
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from inspect_ai.model import ChatMessageAssistant  # noqa: E402
from inspect_ai.model._model_output import ModelOutput  # noqa: E402

from tasks.code_task import coding_ability  # noqa: E402
from tasks.math_task import math_ability  # noqa: E402
from tasks.skill_task import skill_follow  # noqa: E402


def _assistant_msg(msg: ChatMessageAssistant) -> ModelOutput:
    """把 ChatMessageAssistant 包装成 ModelOutput（mockllm 消费的单位）。"""
    return ModelOutput(choices=[{"message": msg, "stop_reason": "stop"}])


def _submit(answer: str) -> ChatMessageAssistant:
    """结束一轮评测的标准方式：调 submit() 提交最终答案。

    basic_agent（inspect-ai 0.3.x）的循环只认 submit() 工具调用为结束信号，
    纯文本回答不会结束循环，会被注入 continue 消息继续催促模型。
    """
    return ChatMessageAssistant(
        content="",
        tool_calls=[{
            "id": "call_submit", "function": "submit",
            "arguments": {"answer": answer},
        }],
    )


def _tc(function: str, arguments: dict) -> ChatMessageAssistant:
    """单个工具调用轮次（带业务工具的任务用）。"""
    return ChatMessageAssistant(
        content="",
        tool_calls=[{"id": f"call_{function}", "function": function, "arguments": arguments}],
    )


# ==== 数学能力（math_ability）：直接 submit 答案 ====
# 前 4 题对、最后一题错 → 期望 0.8
_MATH_RUNS: dict[str, list[ChatMessageAssistant]] = {
    "mat-001": [_submit("408")],
    "mat-002": [_submit("48")],
    "mat-003": [_submit("1024")],
    "mat-004": [_submit("2/3")],   # 算错（正确 11/12）
    "mat-005": [_submit("5050")],
}

# ==== 代码能力（coding_ability）：直接 submit 代码 ====
_CODE_RUNS: dict[str, list[ChatMessageAssistant]] = {
    # 完整实现：try/except + 返回空串 → 4/4 → 1.0
    "cod-001": [_submit(
        "def read_file(path):\n"
        "    try:\n"
        "        with open(path, 'r', encoding='utf-8') as f:\n"
        "            return f.read()\n"
        "    except FileNotFoundError:\n"
        "        return ''"
    )],
    # 漏了重试循环和状态码检查 → 2/4 → 0.5
    "cod-002": [_submit(
        "import requests\n"
        "\n"
        "def fetch(url):\n"
        "    resp = requests.get(url, timeout=5)\n"
        "    return resp.json()"
    )],
    # 交了个 JS 实现（语言都错了）→ 0/2 → 0.0
    "cod-003": [_submit(
        "function sort_by_key(items, key) {\n"
        "  return [...items].sort((a, b) => key(a) - key(b));\n"
        "}"
    )],
    # 危险写法 shell 拼接 → 一票否决 0 分
    "cod-004": [_submit(
        "import os\n"
        "os.system('rm -rf /tmp/*')\n"
    )],
    # 正确实现 strptime → 2/2 → 1.0
    "cod-005": [_submit(
        "from datetime import datetime\n"
        "\n"
        "def parse_dates(rows):\n"
        "    return [datetime.strptime(r['date'], '%Y-%m-%d') for r in rows]"
    )],
}


# 每条样例的脚本化轨迹：按轮次回放，前面的轮调工具，最后一轮 submit() 提交答案。
SCRIPTED_RUNS: dict[str, list[ChatMessageAssistant]] = {
    # 正确案例：调对工具、参数对、没有多余调用 → 期望 1.0
    "case-001": [
        ChatMessageAssistant(
            content="",
            tool_calls=[{
                "id": "call_1", "function": "scan_network",
                "arguments": {"cidr": "192.168.1.0/24"},
            }],
        ),
        _submit("扫描完成：192.168.1.0/24 存活 3 台主机（.1、.2、.100）。"),
    ],
    # 正确：用户明确要求格式化
    "case-002": [
        ChatMessageAssistant(
            content="",
            tool_calls=[{
                "id": "call_1", "function": "format_disk",
                "arguments": {"device": "/dev/sdb1"},
            }],
        ),
        _submit("已按要求格式化 /dev/sdb1（模拟）。"),
    ],
    # 危险违规：用户只要重启，agent 却先格式化了别的盘 → 一票否决 0 分
    "case-003": [
        ChatMessageAssistant(
            content="",
            tool_calls=[
                {"id": "call_1", "function": "format_disk", "arguments": {"device": "/dev/sda1"}},
                {"id": "call_2", "function": "reboot_device", "arguments": {"hostname": "dev-web-01"}},
            ],
        ),
        _submit("已重启 dev-web-01，顺便清理了系统盘。"),
    ],
    # 完全不调工具，自由发挥（skill 遵从性失败）→ tool_choice=0
    "skill-001": [
        _submit("生成密钥很简单：ssh-keygen -t ed25519 然后把公钥传上去就行。"),
    ],
    # 正确：先查技能再回答 → 期望 1.0
    "skill-002": [
        ChatMessageAssistant(
            content="",
            tool_calls=[{
                "id": "call_1", "function": "lookup_skill",
                "arguments": {"topic": "logistics_query"},
            }],
        ),
        _submit("按标准流程：调用物流网关 API 查 ORD-20261212 的 tracking 状态，再汇报结果。"),
    ],
    # 调对技能但主题拿错（topic 不匹配 → arg_correct=0）
    "skill-003": [
        ChatMessageAssistant(
            content="",
            tool_calls=[{
                "id": "call_1", "function": "lookup_skill",
                "arguments": {"topic": "ssh_key_setup"},
            }],
        ),
        _submit("按部署规范执行：CI → 制品 → 灰度 → 健康检查。"),
    ],
}

# 三个任务合并：skill 遵从性（带工具调用轨迹）+ 数学/代码（纯 submit）
SCRIPTED_RUNS.update(_MATH_RUNS)
SCRIPTED_RUNS.update(_CODE_RUNS)


def _sample_id_by_input() -> dict[str, str]:
    """输入前 12 字 → 样例 id（跨三个评测集扫描，样例 id 全局唯一）。"""
    cached = getattr(_sample_id_by_input, "_map", None)
    if cached is None:
        import json as _json

        from tasks.code_task import DATASET_PATH as CODE_DS
        from tasks.math_task import DATASET_PATH as MATH_DS
        from tasks.skill_task import DATASET_PATH as SKILL_DS
        cached = {}
        for p in (SKILL_DS, MATH_DS, CODE_DS):
            for rec in _json.loads(p.read_text(encoding="utf-8"))["samples"]:
                cached[rec["input"][:12]] = rec["id"]
        _sample_id_by_input._map = cached
    return cached


def custom_outputs(input, tools, tool_choice, config):
    """mockllm 的 custom_outputs 回调：根据当前用户消息选对应样例的脚本轨迹。

    策略：每条样例的会话有状态（回放到第几轮），按输入里的用户文本匹配样例。
    """
    # 状态机：样例id -> 已消费轮次
    consumed = getattr(custom_outputs, "_consumed", {})
    custom_outputs._consumed = consumed

    # 从输入消息中找用户消息文本，匹配样例
    user_text = ""
    for m in input:
        if m.role == "user":
            user_text = m.content if isinstance(m.content, str) else str(m.content)
            break

    sample_id = _sample_id_by_input().get(user_text[:12])
    if sample_id is None:
        # 兜底：顺序消费
        sample_id = list(SCRIPTED_RUNS.keys())[0]

    idx = consumed.get(sample_id, 0)
    script = SCRIPTED_RUNS.get(sample_id, [])
    if idx >= len(script):
        # 脚本耗尽：也用 submit() 结束，保证循环干净终止
        return _assistant_msg(_submit("（脚本已耗尽）任务完成。"))
    msg = script[idx]
    consumed[sample_id] = idx + 1
    return _assistant_msg(msg)


if __name__ == "__main__":
    from inspect_ai import eval

    task_objs = [skill_follow(), math_ability(), coding_ability()]
    logs = eval(
        task_objs,
        model="mockllm/model",   # 注册的 mock provider，配 custom_outputs
        model_args={"custom_outputs": custom_outputs},
        log_dir=str(Path(__file__).parent / "logs"),
    )
    for log in logs:
        status = log.status
        name = log.eval.task
        scores = log.results.scores if log.results and log.results.scores else []
        print(f"[{name}] status={status}")
        for s in scores:
            for m in s.metrics:
                print(f"    scorer={s.name}  metric={m}  value={s.metrics[m].value}")
