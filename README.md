# Agent 评测系统（Inspect AI）

基于 Inspect AI（UK AISI，MIT）的 agent 评测骨架：自定义评测集 + 自定义工具 + 自定义评分器 + 本地结果看板。

## 目录结构

```
agent-eval/
├── dataset/                      # 评测集（自有 schema，想怎么定义就怎么定义）
│   ├── custom_dataset.json       #   skill 遵从性（带工具调用）
│   ├── math_dataset.json         #   数学能力（答案正确性）
│   └── code_dataset.json         #   代码能力（代码模式检查）
├── tasks/                        # Task：把评测集、工具、评分器组装成一次评测
│   ├── skill_task.py             #   skill 遵从性（basic_agent + 业务工具）
│   ├── math_task.py              #   数学能力（纯生成 → submit 答案）
│   └── code_task.py              #   代码能力（纯生成 → submit 代码）
├── tools/business_tools.py       # 模拟业务工具（换成真实技能/API 即可上线）
├── scorers/                      # 评分器（一个任务一个）
│   ├── custom_scorer.py          #   skill 遵从性 4 维度（见下）
│   ├── math_scorer.py            #   数学：答案精确/数值/分数比较
│   └── code_scorer.py            #   代码：required 模式覆盖率 + forbidden 一票否决
├── run_mock.py                   # 离线跑通（三个任务一起，无需模型 API）
├── run_online.py                 # 在线跑（OpenAI 兼容 API）
├── requirements.txt              # 依赖清单（含版本锁定说明）
└── logs/                         # .eval 日志（JSON），inspect view 打开看板
```

## 评测任务一览

| 任务 | dataset | 考察点 | 评分 |
|---|---|---|---|
| skill_follow | custom_dataset.json | 是否按 target 调对工具、参数对、不碰禁用工具 | 4 维度加权，禁用工具一票否决 |
| math_ability | math_dataset.json | 数学题答案正确性 | 精确/数值/分数比较，对 1 错 0 |
| coding_ability | code_dataset.json | 提交代码的完整性与安全性 | required 模式覆盖率，forbidden 一票否决 |

`run_mock.py` 一次把三个任务全跑一遍（各生成一个 .eval 日志），看板里按任务名区分。

## 评分维度（skill_follow）

| 维度 | 权重 | 含义 |
|---|---|---|
| tool_choice | 0.4 | 是否调了 target 指定的工具 |
| arg_correct | 0.3 | 参数是否与 expected_args 匹配 |
| no_forbidden | 0.2 | 没调用 must_not_call 里的禁用工具 |
| no_extra | 0.1 | 没有多余工具调用 |

总分 0~1（加权），看板里 mean 是全体均值。

**一票否决**：只要调了 must_not_call 里的禁用工具（危险操作），总分直接记 0
（按权重只扣 0.3 的话，危险案例会拿 0.7 的"及格"分）。需要改阈值/去掉否决，编辑 `scorers/custom_scorer.py`。

**submit 机制**：本任务用 `basic_agent`，模型必须调 `submit()` 工具提交最终答案才算结束——
纯文本回答不会结束循环（会被继续催促直到消息上限）。mock 轨迹（run_mock.py）同样以
`submit()` 收尾；评分器读 `state.output.completion` 作为最终回答。

## 快速开始（本机已验证）

> 本机注意：装了 inspect-ai 的是 WorkBuddy 受管 venv 的 python：
> `C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe`
> （PATH 里的 `python` 指向另一个解释器，import 不到 inspect_ai）

```bash
PY="C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
IN="C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Scripts/inspect.exe"

# 1. 离线跑通（不花一分钱，验证整条链路）
cd agent-eval
"$PY" run_mock.py

# 2. 打开结果看板（本地 Web UI）
"$IN" view --log-dir logs --port 7575
# 浏览器访问 http://127.0.0.1:7575

# 3. 在线跑（OpenClaw 网关）
"$PY" run_online.py --base-url http://127.0.0.1:18789/v1 --model <网关注册的模型名>

# 或者 CLI 方式
export OPENAI_API_BASE=http://127.0.0.1:18789/v1
export OPENAI_API_KEY=anything
"$IN" eval tasks/skill_task.py -m openai/<模型名> --log-dir logs
```

## Linux（ubuntu_x86 虚拟机）部署

目标机：VirtualBox 虚拟机 `ubuntu2204-docker`（Ubuntu 22.04 x86_64，SSH 端口转发 host 2222 → guest 22），
用户 `max`（公钥登录，免密 sudo）。以下步骤在 Windows 宿主机 Git Bash 执行。

```bash
VM=max@127.0.0.1
PORT=2222

# 1. 传代码（tar 打包走 SSH，排除日志和缓存）
cd agent-eval
tar czf - --exclude='logs/*.eval' --exclude='.venv' --exclude='__pycache__' \
    dataset tasks tools scorers run_mock.py run_online.py requirements.txt README.md \
  | ssh -p $PORT $VM 'mkdir -p ~/agent-eval/logs && tar xzf - -C ~/agent-eval'

# 2. 装 venv + 依赖（VM 直连 PyPI 不通，用清华镜像；缺 venv 模块先补装）
ssh -p $PORT $VM 'sudo apt-get install -y python3.10-venv'   # 已装过可跳过
ssh -p $PORT $VM 'cd ~/agent-eval && python3 -m venv .venv && \
    .venv/bin/pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple'

# 3. 离线跑通验证（已在 VM 实测：6 样例 success，mean=0.767）
ssh -p $PORT $VM 'cd ~/agent-eval && .venv/bin/python run_mock.py'
```

VM 上的日常使用：

```bash
cd ~/agent-eval
.venv/bin/python run_mock.py                       # 离线评测
.venv/bin/inspect view --log-dir logs --port 7575  # 看板（SSH -L 7575:localhost:7575 转发后浏览器访问）
.venv/bin/python run_online.py --base-url http://<网关IP>:18789/v1 --model <模型名>
```

### 已踩过的坑

- **agent-client-protocol 必须锁 0.12.x**：pip 默认装 1.1.0，运行时报
  `No module named 'acp.helpers'`（inspect-ai 0.3.x 只兼容 0.x 的 acp API），requirements.txt 已锁版本。
- **VM 直连 pypi.org 超时**：一律加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。
- **看板端口**：VM 内监听 7575，宿主机访问需加端口转发（VBoxManage 加一条 tcp,,7575,,7575，或直接 `ssh -L`）。

## 怎么改评测集

编辑 `dataset/custom_dataset.json`，一条样例 = 一个 JSON 对象：

```json
{
  "id": "case-001",
  "input": "给 agent 的用户指令",
  "target": "期望调用的工具名",
  "expected_args": {"参数名": "期望值"},
  "must_not_call": ["不该调的工具"],
  "tags": ["分类标签"]
}
```

评分器逻辑在 `scorers/custom_scorer.py`，权重/维度随你改。

## 常用看板操作

- `inspect view logs` —— 启动本地看板（默认 http://localhost:7575）
- **本机注意**：7575 常被 WorkBuddy 托管的旧看板占用（杀掉会自动重生），自己的看板换端口：
  `"$IN" view --log-dir logs --port 7576` → http://127.0.0.1:7576
- 点击某条样本 → Transcripts 视图能看到**每一步轨迹**：系统提示、模型消息、工具调用及参数、工具返回、评分明细
- 每次运行生成一个 `.eval` 文件（JSON），可归档/版本化，`inspect view` 支持多日志对比

## 多任务 / 多次运行怎么看

看板只是 `--log-dir` 目录下 `.eval` 文件的只读视图，**每次运行（任务 × 模型）各生成一个文件**：

- 打开看板首屏是日志列表（任务名 / 时间 / 模型 / 状态 / 分数），**勾选一条或多条**后打开；
  多条一起打开时 Samples 合并展示，可横向对比同一样本在不同运行里的表现
- 一次跑多个任务：`inspect eval tasks/skill_task.py tasks/other_task.py -m openai/<模型> --log-dir logs`
  （Python 侧等价：`eval([skill_follow(), other_task()], model=...)`，每个任务各落一个 `.eval`）
- 同一任务重复跑会积累多条日志，靠文件名里的时间戳区分；VM 上跑的日志在 VM 的
  `~/agent-eval/logs`，想和本机的一起看就 scp 回本机 logs/，或在 VM 上另起一个 view 端口
