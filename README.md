# ai-tutor

面向大学课程的开源 Agent Skill，将教材 PDF、课堂 PPT、笔记截图与往年真题转化为分步互动辅导、单文件离线互动课本或 A4 PDF 讲义。

支持 **macOS / Windows / Linux**，适用于 **Antigravity、Claude Code、Cursor、Codex、Gemini CLI** 等 Agent Harness，并提供单文件提示词 [`PROMPT_SINGLE_FILE.md`](./PROMPT_SINGLE_FILE.md) 供网页版大模型使用。

详细教程：[`docs/USER_GUIDE.md`](./docs/USER_GUIDE.md) ｜ 完整手册与参数：[`docs/FULL_MANUAL.md`](./docs/FULL_MANUAL.md)

---

## 核心内容

1. **五种模式**：
   - `1` 突击考试互动（树状考点地图 + 轻量图示 + 紧凑分步与间隔快问回捞）
   - `2` 平时深学（树状知识梳理 + Harness 轻量可视化 + “为什么来/怎么来/怎么用/连后面”加粗深讲 + 间隔复现与迁移题）
   - `3` 直出定制讲义（先按课本原序展示重要度菜单，自选每节 `精讲 / 概览 / 跳过` 后生成 PDF/HTML/Markdown）
   - `4` 可视化互动课本（单文件离线 HTML：精学/突击/复盘三态切换、知识树、公式悬停与双向跳转、分步白板、划词笔记、存档导入导出，并可单源导出 A4 PDF）
   - `5` 公式速查表（复习专用：按课本原序一节一张表，公式 + 读法 + 成立条件 + 什么时候用，可直接印 A4）
2. **教学与排版约束**：
   - 严格按课本原始章节顺序排布，不擅自合并或暗箱删减基础推导
   - 课本 × 老师 PPT × 往年真题三源对账与注意力分级
   - 零基础防跳步规则、公式符号读音词典、形容词式讲课风格自由选择
   - 支持在当前 Harness 对话中以 `▶ 继续 / ⏸ 暂停` 方式一步一图推进
3. **内置工程脚本与自动质检**：
   - 大 PDF 目录查询与按页裁剪原图
   - 零网络依赖离线 LaTeX 数学排版与 A4 PDF 导出（每节内置免翻页公式小抄与 `↑ 回目录` 锚点，支持 `L1` 全解、`L3` 突击及基于存档的薄弱急救 PDF）
   - 生成时自动执行 `qa_check_handout.py` 质检（查 JS 语法、DOM ID、公式锚点、未渲染公式、断链与 PDF 完整性）
4. **12 大学科按需切片**（每次仅加载当前 1 科）：
   电气电子、数学、物理力学、计算机、能源与环境工程、机械工程、化工与材料工程、土木建筑水利、经管商科、法学、思政人文、英语论文。

---

## 安装与触发

```bash
# Antigravity
git clone https://github.com/GalateaYe749/ai-tutor.git ~/.gemini/config/skills/ai-tutor

# Claude Code
git clone https://github.com/GalateaYe749/ai-tutor.git ~/.claude/skills/ai-tutor

# Cursor
git clone https://github.com/GalateaYe749/ai-tutor.git .cursor/skills/ai-tutor
```

* 其他 Harness：克隆至对应 `skills/ai-tutor` 目录即可自动识别 `SKILL.md`。
* 网页版大模型（ChatGPT / Claude / Gemini / DeepSeek / Qwen）：复制 [`PROMPT_SINGLE_FILE.md`](./PROMPT_SINGLE_FILE.md) 分隔线后的内容作为系统指令。
* **触发规则**：默认仅在明确提到 **`ai-tutor`**（如 `用 ai-tutor ...`）或要求进入“私教模式 / 可视化互动课本模式”时激活，日常对话不自动触发。

### 快速开场示例

| 模式 | 发送示例（附上教材 / PPT / 真题） |
| :---: | :--- |
| `1` | `用 ai-tutor 模式 1 突击这章，剩 2 小时考试，最后整理成 PDF。` |
| `2` | `用 ai-tutor 模式 2 带我把这一节学透，零基础。` |
| `3` | `用 ai-tutor 模式 3 先按课本原序亮菜单，我选完精讲/概览/跳过再出 PDF。` |
| `4` | `用 ai-tutor 模式 4 生成可视化互动课本，并导出 L1 全解和 L3 突击 PDF。` |
| `5` | `用 ai-tutor 模式 5 把这一章的公式做成速查表，一节一张表。` |

---

## 常用脚本

```bash
# 1. 大教材查目录与按页裁图（可选安装 pymupdf）
python3 scripts/extract_pdf_figures.py --pdf textbook.pdf --toc

# 2. 编译互动课本 HTML / 单源导出 L1、L3 或基于存档的薄弱急救 PDF（Windows 将 python3 换为 python）
python3 scripts/render_interactive_tutor.py --spec ch16.json --output 第16章_互动课本.html
python3 scripts/render_interactive_tutor.py --spec ch16.json --export-pdf 第16章_L1.pdf --pdf-preset L1
python3 scripts/render_interactive_tutor.py --spec ch16.json --export-pdf 第16章_L3.pdf --pdf-preset L3
python3 scripts/render_interactive_tutor.py --spec ch16.json --from-save 存档.json --export-pdf 薄弱急救.pdf

# 3. 汇总多章生成课程总导航
python3 scripts/build_course_hub.py --dir ./handouts --output ./handouts/课程总导航.html --course "大学物理"

# 4. 独立运行输出质检
python3 scripts/qa_check_handout.py --file 讲义.html --pdf 讲义.pdf
```

---

## 目录结构

```text
ai-tutor/
├── SKILL.md                    # 主控路由、红线与自检清单
├── PROMPT_SINGLE_FILE.md       # 网页端单文件提示词
├── docs/                       # USER_GUIDE.md / FULL_MANUAL.md
├── examples/                   # before-vs-after.md 效果对比
├── references/
│   ├── sprint-mode.md          # 模式 1：突击考试
│   ├── deep-mode.md            # 模式 2：平时深学
│   ├── handout-export.md       # 模式 3：点菜式讲义导出
│   ├── visual-interactive.md   # 模式 4：离线互动课本
│   ├── formula-sheet.md        # 模式 5：公式速查表
│   ├── live-visual-tutoring.md # Harness 原生分步播讲（▶继续/⏸暂停）
│   ├── slide-reconcile.md      # 课本 × PPT × 真题三源对账
│   ├── personas.md             # 形容词式讲课风格库
│   ├── plain-language-spec.md  # 防跳步与反 AI 腔规范
│   ├── logic-and-origins.md    # 演化链与前置逻辑
│   ├── exercises-and-examples.md # 例题引入与课后题分层
│   ├── multimodal-guide.md     # 大 PDF 处理与原图分诊
│   └── subjects/               # 12 学科独立轻量切片
└── scripts/
    ├── extract_pdf_figures.py  # PDF 目录、抽文本与裁图
    ├── render_handout_pdf.py   # 静态 HTML/PDF 渲染（离线数学引擎）
    ├── render_interactive_tutor.py # 互动课本编译与 L1/L3/急救 PDF 导出
    ├── build_course_hub.py     # 多章课程总导航生成
    └── qa_check_handout.py     # 自动化输出质检门禁
```

## License

MIT License.
