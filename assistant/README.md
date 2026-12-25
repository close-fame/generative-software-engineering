# 会成长的个人助手（生成式软件工程 Lab1–Lab4）

一个**真实可跑、可持续迭代**的个人助手系统，围绕四个实验（Lab1–Lab4）逐层构建：
从"会记事的个人数据库"，到"算力换智力的深度研究"，再到"蒸馏出你自己的思维方式"，
最后做到"从使用轨迹中递归地自我改进"。

它最核心的能力是一个**真正的 Agent**：你只给一个目标，它会自主决定「查记忆？记笔记？办事务？
还是停下来问你？」——全程自主规划、逐步推进、看结果再行动。这里沉淀的不只是代码，
更是你的 **Agent Trajectory（人与 AI 协作轨迹）**，是 AI 取代不了的部分。

---

## 一、它实现了什么（对应四个实验）

| 实验 | 能力 | 对应模块 |
|---|---|---|
| **Lab1** | 个人数据库（索引/检索/定位原文） | `db/personal_db.py` |
| **Lab1** | 持续关联邮箱（QQ 邮箱收信/拟草稿/确认后发信） | `mail/mail_client.py` |
| **Lab1** | 事务办理（材料准备→提交前确认，保守原则） | `agent/transactions.py` |
| **Lab1** | 手机联动（Web 面板，局域网手机可访问） | `web/app.py` |
| **Lab1** | 能力组合（收信→检索资料→拟草稿→确认→归档） | `agent/assistant.py` |
| **Lab2** | 算力换智力（effort 选项，广度+深度搜索） | `labs/lab2_research.py` |
| **Lab3** | 蒸馏你自己（评测集+系统化优化提示词） | `labs/lab3_distill.py` |
| **Lab4** | 递归自改进（从轨迹找改进点→落地 skill） | `labs/lab4_selfimprove.py` |
| **Agent 核心** | 自主规划 + 工具调用循环（function calling） | `agent/agent.py` + `agent/tools.py` |

---

## 一·五、Agent 模式（核心升级）

普通 `ask` 是"你点哪它动哪"，而 **`run` 是真正的 Agent**：你只给一个目标，它自己决定
「查记忆？记笔记？办事务？还是停下来问你？」——全程自主规划、逐步推进、看结果再行动。

```bash
# 给一个复合目标，看它自主拆解执行
python assistant/cli.py run "帮我记一下我在打启智杯比赛，然后按我的作息安排明天的学习" --effort high
```

执行时它会打印每一步：调用了哪个工具、传了什么参数、结果如何，最后给出最终答复。

**它拥有的工具**：`search_db`（查个人库）、`add_note`（记笔记）、`prepare_transaction`（办事务）、
`web_search`（联网搜索外部信息）、`final_answer`（收尾/询问确认）。行为准则：
先检索再回答、办事务前必须停下确认、每轮只推进一步。

> 联网搜索基于 Bing HTML 端点，免费无需额外 key，但只返回标题+摘要（不含正文），
> 适合查实时资讯、事实、名词解释等，不适合需要阅读整篇正文的深度研究。

---

## 二、安装

```bash
# 1. 安装依赖
pip install -r assistant/requirements.txt

# 2. 配置密钥
cp assistant/.env.example assistant/.env
# 然后编辑 assistant/.env，填入：
#   DEEPSEEK_API_KEY=你的key
#   QQMAIL_ACCOUNT=你的qq号@qq.com
#   QQMAIL_AUTH_CODE=你的QQ邮箱授权码
```

### 怎么拿到 QQ 邮箱授权码
1. 登录网页版 QQ 邮箱 → 设置 → 账户。
2. 找到「POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务」，开启 **IMAP/SMTP 服务**。
3. 按提示发短信验证，会得到一个 16 位**授权码**（不是 QQ 密码）。
4. 把授权码填到 `.env` 的 `QQMAIL_AUTH_CODE`。

### DeepSeek key
到 platform.deepseek.com 注册并创建 API key 即可。

---

## 三、使用

```bash
# 启动 Web 面板（手机在同一局域网访问 http://你的电脑IP:5000）
python assistant/cli.py web

# Agent 模式（自主规划 + 工具调用，真正的 agent）
python assistant/cli.py run "帮我规划明天的学习" --effort high

# 提问（--effort 控制算力换智力：low / normal / high）
python assistant/cli.py ask "什么是事件溯源" --effort high

# 添加个人资料（喂给它你的偏好、习惯、知识）
python assistant/cli.py add-note "作息习惯" "我习惯早睡早起，晚上11点睡早上7点起"

# 检索个人资料
python assistant/cli.py search "早睡"

# 检查新邮件并拟回复草稿（不会自动发送，需你确认）
python assistant/cli.py inbox

# Lab3：蒸馏你自己（先往 eval 目录加评测条目）
python assistant/cli.py lab3 --iterations 2

# Lab4：递归自改进（从工作轨迹中找改进点）
python assistant/cli.py lab4
```

---

## 四、按顺序怎么"通关"

这是**通关式**玩法（一次做一件事，做完看结果）：

1. **第一关**：`add-note` 喂入几条你的真实信息（作息习惯、学习偏好、正在做的项目），然后 `search` 验证能检索到原文。
2. **第二关**：配好邮箱后跑 `inbox`，看它能不能拉新邮件、结合你的资料拟出草稿。**先别急着发**，检查草稿质量。
3. **第三关**：跑 `lab3` 之前，先往 `data/eval/` 目录加几条评测（见下方模板），让它蒸馏出一个更懂你的 system prompt。
4. **第四关**：多用几天，积累 trajectory，然后跑 `lab4`，看它能不能从你的真实使用里找出"值得改进的地方"。

> 关键认知：**这一整套的意义不在功能多，而在"你纠正它→它下次做对"这个闭环**。你的 Agent Trajectory 才是 AI 取代不了的东西。

---

## 五、评测集模板（Lab3 用）

在 `assistant/data/eval/` 目录新建 `xxx.md`：

```markdown
# 评测条目

## 任务
帮我规划明天的时间安排，我要复习线代、写实验报告、还要早睡。

## 你期望的对齐点
我希望它优先保证我晚上11点前能睡，把最重要的任务排在精力最好的上午，
而不是把日程塞满。回答要简洁，直接给方案，不要一堆客套话。
```

多加几条"工作/学习/作息习惯"的评测，再跑 `lab3`，它会据此优化 system prompt。

---

## 六、目录结构

```
assistant/
├── config.yaml            # 非敏感配置
├── .env                   # 敏感配置（key/授权码，不提交）
├── requirements.txt
├── cli.py                 # 命令行入口
├── core/                  # 配置 + LLM 调用层（含 function calling）
├── db/                    # 个人数据库
├── mail/                  # 邮箱
├── agent/                 # 编排中枢 + Agent 引擎 + 工具注册表 + 事务 + 轨迹
├── labs/                  # Lab2/Lab3/Lab4
├── web/                   # Web 面板（手机联动）
└── data/                  # 你的数据（notes/eval/trajectory/memory）
```

---

## 七、安全提醒

- `.env` 里的 key 和授权码**不要提交到 Git**（已配 `.gitignore`）。
- 发邮件、提交事务前**都会要求你确认**，这是贯穿整个系统的"保守"原则。
- 邮箱授权码泄漏等同账号被盗，请妥善保管。
