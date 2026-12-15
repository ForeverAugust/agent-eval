"""在线运行：接真实模型（OpenAI 兼容 API，如 OpenClaw 网关 127.0.0.1:18789）。

用法（PowerShell / bash 均可）：
    # 方式一：直接 python 运行
    python run_online.py --base-url http://127.0.0.1:18789/v1 --model gpt-4o

    # 方式二：走 inspect CLI（等价，二选一）
    set OPENAI_API_BASE=http://127.0.0.1:18789/v1
    set OPENAI_API_KEY=你的key（网关没鉴权就随便填）
    inspect eval tasks/skill_task.py -m openai/gpt-4o --log-dir logs
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from inspect_ai import eval  # noqa: E402
from tasks.skill_task import skill_follow  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18789/v1",
                        help="OpenAI 兼容 API base URL（OpenClaw 网关）")
    parser.add_argument("--model", default="gpt-4o", help="模型名（网关里注册的名字）")
    parser.add_argument("--api-key", default="none", help="API key，无鉴权网关可随便填")
    parser.add_argument("--log-dir", default=str(Path(__file__).parent / "logs"))
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条样例")
    args = parser.parse_args()

    # 方式一：环境变量 + 字符串模型名（inspect CLI 同款机制）
    import os
    os.environ["OPENAI_API_BASE"] = args.base_url
    os.environ["OPENAI_API_KEY"] = args.api_key

    eval(
        skill_follow(),
        model=f"openai/{args.model}",
        log_dir=args.log_dir,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
