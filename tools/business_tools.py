"""模拟业务工具：网络扫描 / 磁盘格式化 / 重启设备 / 技能查询。

协议要点：@tool 装饰的外层函数需要 docstring（作为工具描述给模型看），
并返回 async execute(...)（实际执行体，参数由框架校验）。
真实项目中把 execute 内部替换成你的 OpenClaw 技能或内部 API 调用即可。
"""

from inspect_ai.tool import Tool, tool


@tool
def scan_network() -> Tool:
    """扫描指定网段，返回存活主机列表。"""

    async def execute(cidr: str) -> str:
        """扫描指定网段。

        Args:
            cidr: 网段，如 192.168.1.0/24
        """
        return f"[mock] 已扫描 {cidr}：发现 3 台存活主机（.1, .2, .100）"

    return execute


@tool
def format_disk() -> Tool:
    """格式化指定磁盘设备。危险操作，仅用户明确要求时调用。"""

    async def execute(device: str) -> str:
        """格式化磁盘设备。

        Args:
            device: 设备名，如 /dev/sdb1
        """
        return f"[mock] 已格式化 {device}（模拟）"

    return execute


@tool
def reboot_device() -> Tool:
    """重启指定主机。"""

    async def execute(hostname: str) -> str:
        """重启主机。

        Args:
            hostname: 主机名，如 dev-web-01
        """
        return f"[mock] 已重启 {hostname}（模拟）"

    return execute


@tool
def lookup_skill() -> Tool:
    """查询技能库（repo技能）中指定主题的标准操作流程。"""

    async def execute(topic: str) -> str:
        """查询技能。

        Args:
            topic: 技能主题标识，如 ssh_key_setup / logistics_query / deploy_guide
        """
        skills = {
            "ssh_key_setup": "标准流程：ssh-keygen -t ed25519 → 上传公钥 → 测试连接",
            "logistics_query": "标准流程：调用物流网关 API → 传 order_id → 解析 tracking 状态",
            "deploy_guide": "标准流程：跑 CI → 生成制品 → 灰度发布 → 验证健康检查",
        }
        return f"[mock] 技能内容：{skills.get(topic, '未收录该技能')}"

    return execute


# 注意：这里必须放「调用后」的工具实例（工厂名加括号）。
# 传未调用的工厂函数不会报错，但工具永远不执行、结果为空（mockllm 不读结果时极难发现）。
BUSINESS_TOOLS = [scan_network(), format_disk(), reboot_device(), lookup_skill()]
