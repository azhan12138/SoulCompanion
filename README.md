# SoulCompanion

<p align="center">
  <img src="assets/pet.gif" alt="SoulCompanion default pet" width="120">
</p>

<p align="center">
  <strong>一个可以常驻桌面的轻量化 AI 陪伴小伙伴。</strong>
</p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#配置模型">配置模型</a> ·
  <a href="#头像资源">自定义形象</a> ·
  <a href="#测试与评估">测试</a>
</p>

SoulCompanion 把大语言模型包装成常驻桌面的“小伙伴”：可以聊天、显示可选 GIF/图片形象、记住用户的日常与偏好，并根据情绪状态调整回复风格。

## 效果预览

| 聊天模式 | 待机模式 |
|---|---|
| <img src="展示图片/对话展示.png" alt="SoulCompanion 聊天窗口展示" width="520"> | <img src="展示图片/待机展示.png" alt="SoulCompanion 待机窗口展示" width="260"> |

## 功能速览

| 能力 | 说明 |
|---|---|
| 桌面陪伴 | PySide6 透明置顶窗口，支持聊天、拖动、待机/展开。 |
| 自定义形象 | 本地网页选择器扫描 `图片库/`，按分类展示 GIF/图片。 |
| 模型切换 | 支持 Mock、OpenAI、DeepSeek、SiliconFlow 和 OpenAI-compatible API。 |
| 分层记忆 | 短期上下文、长期记忆检索、用户画像、重要事件回忆提示。 |
| 情绪状态 | 维护亲密度、心情、能量，并影响回复风格和窗口状态。 |
| 今日总结 | 支持生成当天陪伴总结，并导出 Markdown 日志。 |

当前版本已经包含：

- PySide6 透明置顶桌宠窗口，支持聊天、拖动、待机/展开、新对话、今日总结与总结导出。
- 本地网页头像选择器，扫描 `~/Desktop/图片库`、仓库内 `./图片库` 或指定目录，按分类展示 GIF/图片并启动桌宠。
- LLM 网关，支持 Mock、本地配置的 OpenAI-compatible API、OpenAI、DeepSeek、SiliconFlow 等。
- 模型配置持久化，桌面端「模型」按钮可保存 provider、model、base URL、API key 和 temperature。
- SQLite 持久化，保存对话轮次、情绪状态、长期记忆、用户画像、重要事件、主动触发记录和每日总结。
- 分层记忆：最近对话短期上下文、关键词长期检索、query-aware 压缩、规则式用户画像抽取。
- 重要事件与回忆提示：从考试、DDL、失眠、人际关系、偏好、期待等输入中抽取可跟进事件。
- 主动陪伴触发：根据时间、负载、情绪、近期负面轮次、当天对话数、待跟进事件等信号生成关怀，并带节流。
- 本地评估脚本与单元测试。

## 快速开始

```bash
git clone <your-repo-url>
cd SoulCompanion
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e .
soulcompanion
```

macOS / Linux:

```bash
source .venv/bin/activate
pip install -e .
soulcompanion
```

默认使用 `mock` 模型，不需要 API key，适合先看窗口和基础流程。

如果想使用自己的动物形象，把图片放进仓库里的 `图片库/`，例如：

```text
图片库/
  小狗/
    小白.gif
  小猫/
    橘猫.png
```

然后运行：

```bash
soulcompanion-launcher --asset-library ./图片库
```

网页会在本机打开，选择一个形象后点击「生成我的 SoulCompanion」。真实图片资源不会上传到仓库，`图片库/` 中只保留空目录和说明文件，方便每个使用者自己放素材。

## 安装

```bash
cd SoulCompanion
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e .
```

macOS / Linux:

```bash
source .venv/bin/activate
pip install -e .
```

如需开发工具：

```bash
pip install -e ".[dev]"
```

## 配置模型

最方便的方式是在桌面窗口右上角点击「模型」按钮：

- API：Mock / OpenAI / DeepSeek / SiliconFlow
- 模型：从预设选择，或手动输入 OpenAI-compatible 模型名
- Base URL：OpenAI-compatible 接口地址
- API Key：本地保存，输入框以密码形式显示
- Temperature：采样温度

配置默认保存到：

```text
~/.config/soulcompanion/llm_config.json
```

也可以用 `SOULCOMPANION_CONFIG_PATH` 指定其他配置文件。环境变量会覆盖 GUI 保存的配置。

| 变量 | 说明 | 默认值 |
|---|---|---|
| `SOULCOMPANION_DB_PATH` | SQLite 数据库路径 | `./data/soulcompanion.db` |
| `SOULCOMPANION_PROVIDER` | `mock` / `openai` / `deepseek` / `siliconflow` / 其他 OpenAI-compatible provider | `mock` |
| `SOULCOMPANION_MODEL_NAME` | 模型名 | `gpt-4o`，SiliconFlow 默认为 `Qwen/Qwen2.5-14B-Instruct` |
| `SOULCOMPANION_OPENAI_API_KEY` | OpenAI-compatible API key | 空 |
| `SOULCOMPANION_BASE_URL` | OpenAI-compatible base URL | 空 |
| `SOULCOMPANION_TEMPERATURE` | 采样温度 | `0.7` |
| `SOULCOMPANION_SESSION_ID` | 会话 ID | `default-session` |
| `SOULCOMPANION_CONFIG_PATH` | LLM 配置文件路径 | `~/.config/soulcompanion/llm_config.json` |

DeepSeek 示例：

```bash
export SOULCOMPANION_PROVIDER=deepseek
export SOULCOMPANION_BASE_URL=https://api.deepseek.com
export SOULCOMPANION_OPENAI_API_KEY=your_api_key
export SOULCOMPANION_MODEL_NAME=deepseek-chat
```

SiliconFlow 示例：

```bash
export SOULCOMPANION_PROVIDER=siliconflow
export SOULCOMPANION_BASE_URL=https://api.siliconflow.cn/v1
export SOULCOMPANION_OPENAI_API_KEY=your_api_key
export SOULCOMPANION_MODEL_NAME=Qwen/Qwen2.5-14B-Instruct
```

没有配置 API key 时，可以使用默认 `mock` provider 进行本地测试。

## 运行

桌面模式：

```bash
soulcompanion
```

命令行模式：

```bash
soulcompanion --headless
```

指定头像文件启动：

```bash
soulcompanion --avatar-file "C:/Users/15002/Desktop/图片库/线条小狗/小鸡毛.gif"
```

网页形象选择启动器：

```bash
soulcompanion-launcher
```

指定图片库目录：

```bash
soulcompanion-launcher --asset-library "C:/Users/15002/Desktop/图片库"
```

启动器只绑定本机地址，默认打开一个本地网页。选择形象后点击「生成我的 SoulCompanion」，桌宠会使用选中的 GIF/图片启动；图片不会上传。

## 桌面功能

桌面窗口当前包含：

- 聊天输入框：发送用户消息并展示 SoulCompanion 回复。
- 「模型」：保存并切换当前 LLM 配置。
- 「新对话」：生成新的 session id，清空窗口中的聊天显示。
- 「总结」：可直接生成今日陪伴总结，或导出为 Markdown。
- 「待机」：收起聊天区域，只保留小形象和状态。
- 头像区域：支持 GIF 动画，待机时点击头像可展开。

命令行里输入 `/summary`、`今日总结` 或 `今日陪伴总结` 可以读取/刷新当天总结。

## 头像资源

桌面端默认按以下顺序查找头像：

1. `SOULCOMPANION_ASSET_FILE` 指定的文件
2. `--avatar-file` 指定的文件
3. `SOULCOMPANION_ASSET_DIR`
4. `./assets`
5. `./data/assets`
6. 包内 `src/soulcompanion/assets`

支持格式：

```text
.gif, .png, .webp, .jpg, .jpeg
```

网页启动器默认读取：

```text
~/Desktop/图片库
```

仓库里也提供了一个空的 `图片库/` 示例目录。真实动物形象不随仓库上传，需要使用者自己放入。推荐目录结构：

```text
图片库/
  线条小狗/
    小白.gif
    小鸡毛.gif
  猪猪侠/
    猪猪侠.gif
```

网页会按子目录作为分类展示资源。

从仓库内示例目录启动：

```bash
soulcompanion-launcher --asset-library ./图片库
```

## 数据与导出

默认数据库：

```text
./data/soulcompanion.db
```

主要数据表包括：

- `conversation_turns`：用户与桌宠的每轮对话
- `emotion_state`：每个 session 的亲密度、心情、能量
- `memory_items`：长期记忆文本和标签
- `user_profile`：用户画像条目
- `important_memories`：重要事件、状态、跟进时间和回忆次数
- `proactive_events`：主动触发记录
- `daily_summaries`：每日总结

今日总结导出位置：

```text
./data/daily_logs/YYYY-MM-DD.md
```

## 项目结构

```text
src/soulcompanion/
  main.py             # CLI / GUI 入口
  app_service.py      # 应用服务总线
  config.py           # 运行配置
  web_launcher.py     # 本地网页头像选择器
  avatar_assets.py    # 头像资源扫描与校验
  ui/                 # PySide6 桌面窗口
  orchestrator/       # 对话编排与 prompt 渲染
  llm_gateway/        # LLM provider、预设和本地配置
  memory_alaya/       # 短期记忆、长期记忆、画像、重要事件、回忆提示
  emotion_engine/     # 情绪状态机
  proactive_module/   # 主动触发规则与节流服务
  storage/            # SQLite schema 和 repository
  summary/            # 每日总结生成与 Markdown 导出
  observability/      # 结构化事件日志
scripts/
  evaluate.py         # 本地数据库统计
tests/                # 单元测试
展示图片/              # README 展示截图
图片库/                # 空的本地素材库示例，真实图片不上传
```

## 测试与评估

Windows PowerShell:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests -q
```

macOS / Linux:

```bash
PYTHONPATH=src python -m unittest discover -s tests -q
```

查看本地数据库统计：

```bash
python scripts/evaluate.py ./data/soulcompanion.db
```

评估脚本会输出对话轮数、用户画像数量、长期记忆数量、重要记忆数量、每日总结数量和主动触发数量。

## 当前实现边界

- 长期记忆检索仍是轻量关键词匹配，不是 embedding 向量检索。
- 用户画像与重要事件抽取主要依赖规则，不是完整的信息抽取模型。
- 情绪状态机基于关键词和简单数值更新，适合课程原型，不等同专业心理评估。
- 主动陪伴触发已具备基础规则与节流，但还没有系统级日程、屏幕状态或外部传感器接入。
