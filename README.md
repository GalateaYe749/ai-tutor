# AI Tutor Skill (`ai-tutor`)

专为**大学生**打造的开源 AI 教学与教辅讲义生成 Skill——融合**教育心理学实证研究**、**热门大学教辅排版（Head First / 王道 408 / 武忠祥 / 宋浩 / 蜂考 / 图解系列）**、**零容忍 AI 腔 + 趣味/实用双分区人设库**、**多模态课本原图保留**以及**自动化输出质检（QA Gate）**。

采用**单科切片 + 严格延迟加载**架构，常规启动仅需 **~3,500–4,500 tokens**（比整包加载直省 ~70% Token），零平台耦合，支持直接接入 **Antigravity、Claude Code、Cursor、Codex、Gemini CLI** 等主流 Agent Harness，也提供单文件版本供 **ChatGPT / Claude / Gemini / DeepSeek** 网页端使用。

> 👶 **第一次使用？** 30 秒上手保姆级向导：[`docs/USER_GUIDE.md`](./docs/USER_GUIDE.md) ｜ 📖 **全功能与脚本参数完整手册**：[`docs/FULL_MANUAL.md`](./docs/FULL_MANUAL.md)

---

## 核心特性（v3.9 去虚胖写实版：防跳步详解 + PDF免翻页小抄与薄弱急救 + 三源对账 + Harness播讲）

1. **四模式 + 讲义“先亮菜单、再个性化点菜” + 透明 S/A/B/C 分级（绝不黑箱乱删！）**
   - **`1` 突击考试互动** / **`2` 平时深学** / **`3` 直出个性化定制讲义** / **`4` 可视化互动课本（100% 离线单文件 + 公式互跳 + 三态防冗余 + 间隔重复）**；
   - **保留并强化「课本 × 老师 PPT × 往年真题」三源对账**：一起上传材料自动标清 `📍PPT+真题共识 / 🔥真题独有 / ⚡师讲独有 / 📖仅教材拓展` 与注意力三区预算；
   - **Harness 原生边讲边画（借鉴 `vibe-learning`）**：在 Antigravity / Claude Code / Cursor / 网页端等主对话里按 `▶ 继续 / ⏸ 暂停` 一步一图推进、随时打断追问当场改图（不强求离线 HTML 搭本地服务器）；
   - **可视化互动课本工作台（`render_interactive_tutor.py` v3.9）**：零网络依赖单文件 HTML，自带 **`📖 精学 / ⚡ 突击 / 🔁 复盘`** 三态切换、4 列分枝 SVG 知识树地图、**分步白板 `▶ 播讲 / ⏸ 暂停`（`Space` + `💬 一键复制上下文问主对话`）**、可折叠双侧栏（`◧ 目录` / `◨ 笔记`默认收起 / `🧘 专注`）、**公式悬停预览/双向跳转返回(`↩ B`)/角落钉住(`📌`)**、行内 2 秒刮刮乐与 3 阶防剧透习题、**遮罩自测(`M`) + 离线艾宾浩斯回炉队列 + 跨节随机辨模型抽测 + ⚡ 题眼雷达**、存档导出恢复，以及 **`--export-pdf --pdf-preset L1|L2|L3` + `--from-save` 静默一键直出薄弱急救 PDF（每节内置免翻页公式小抄 + `↑ 回目录`）** 与 **CourseHub 多章总导航（`build_course_hub.py`）**！
   - **每轮末尾强制状态锚点行** + **跨会话 `user-profile.md` 偏好持久化**。
2. **超低 Token 架构（按需单科切片，省 ~70% Token）**
   - 十二大大学学科（电气电子、数学、物理力学、计算机 408+DB+ML、**能源与环境工程、机械工程、化工与材料工程、土木建筑水利**、经管商科、法学、思政人文、英语论文）独立切片为 ~350–450 token 小文件，今天学哪科只读哪 1 个切片；风格、习题、讲义规范均严格延迟加载。
3. **形容词式讲课风格库 + 语气浓度自适应 + 零 AI 腔**
   - 用风格形容词自由选择或混搭：`松弛坦诚` / `温柔耐心` / `硬核简练` / `轻松幽默` / `俏皮萌系` / `热血干脆` / `严厉督促` / 任意自定义；
   - **安全与浓度铁律**：语气词绝不污染公式/代码/法条；破冰与便利贴风格鲜明，密集算题冲刺自动降浓度不抢戏。
4. **例题引入 + 课后习题归类分层 + 存在逻辑**
   - 讲透“现实原型 + 老办法卡死点 + 前后三向连结”；支持直接拿强相关例题引入；课后习题按考点归类做 🟢基础 / 🟡方法母题 / 🔴综合难题三级分层解析，并完全服从用户实时需求。
5. **教辅级 PDF 讲义（零网络离线数学排版 + 大 PDF 查目录防爆）**
   - 融合 Mayer 空间邻近（左原图右锚点）+ 蜂考荧光高亮 + 王道题眼归类 + Head First 人设便利贴 & 30 秒自检框；
   - `extract_pdf_figures.py` 支持 `--toc` 查目录与 `--extract-text` 按页抽文本（防 400 页大课本塞爆上下文）；
   - `render_handout_pdf.py` 内置**零网络依赖 LaTeX 数学排版引擎**（离线/沙盒也能优雅排版分式、上下标、希腊字母与相量，另支持 `--katex-cdn`）。
6. **双层输出自检查机制（内置自动 QA 门禁）**
   - **对话层**：回复前强制 6 项熔断自检 + 理工科复杂计算强制 Python 验算防算错；
   - **讲义层**：`render_interactive_tutor.py`、`render_handout_pdf.py`、`build_course_hub.py` **默认自动调用 `qa_check_handout.run_auto_qa()`**——自动查 AI 腔、公式污染、未渲染 LaTeX、断图/本地断链、JS 语法(`node --check`)、DOM `getElementById`、重复 ID、`<div>` 配平、公式锚点、打印漏显、文字墙与 PDF 完整页数，失败当场阻断退出！

---

## 目录结构

```text
ai-tutor/
├── SKILL.md                          # 精简主控（新手向导 + 延迟加载路由 + 6 条红线 + 双层自检）
├── PROMPT_SINGLE_FILE.md             # 单文件整合版（网页版大模型直接粘贴使用）
├── README.md / LICENSE               # 项目说明与 MIT 协议
├── docs/
│   ├── USER_GUIDE.md                 # 30 秒上手保姆级新手向导
│   └── FULL_MANUAL.md                # 全功能、点菜机制、暗号与脚本参数完整手册
├── examples/
│   └── before-vs-after.md            # 实测效果对比（裸模型 vs ai-tutor 学长/猫娘腔）
├── references/
│   ├── sprint-mode.md                # 突击考试模式手册
│   ├── deep-mode.md                  # 平时深学模式手册
│   ├── personas.md                   # 双分区人设库（同题七写 + 浓度自适应，按需加载）
│   ├── plain-language-spec.md        # 零容忍 AI 腔黑名单 + 降维协议 + Few-Shot（按需加载）
│   ├── logic-and-origins.md          # 存在三问 + 三向连结 + 整章演化链（按需加载）
│   ├── exercises-and-examples.md     # 例题引入 + 课后习题归类与三级分层解析（按需加载）
│   ├── multimodal-guide.md           # 大 PDF 查目录防爆 + 原图分诊与指路（按需加载）
│   ├── slide-reconcile.md            # 课本×老师PPT×往年真题三源对账 + 注意力三区预算
│   ├── handout-export.md             # 个性化需求引导 + 教辅级 PDF 排版 + QA 闸门（按需加载）
│   ├── visual-interactive.md         # 可视化互动课本规范（分步白板/滑块仿真/实时问答，按需加载）
│   ├── live-visual-tutoring.md       # 模式1/2可视化分步播讲（▶继续/⏸暂停+断点追问，按需加载）
│   └── subjects/                     # 大学生十二大单科轻量切片（每次只读当前 1 科！）
│       ├── ee.md / math.md / physics.md / cs.md
│       ├── energy_env.md / mechanical.md / chem_mat.md / civil.md
│       └── econ.md / law.md / humanities.md / english.md
└── scripts/
    ├── extract_pdf_figures.py        # PDF 查目录(--toc) + 按页抽文本 + 高清原图裁剪
    ├── render_handout_pdf.py         # 教辅级 PDF/HTML 渲染（内置零网络 LaTeX 引擎 + 自动 QA）
    ├── render_interactive_tutor.py   # 可视化互动课本编译器（离线工作台 + L1/L3/薄弱急救PDF单源三出）
    ├── build_course_hub.py           # 多章节课程总导航与全书薄弱项汇总工作台（+ 自动 QA）
    └── qa_check_handout.py           # 自动化输出质检门禁（查 JS/DOM/锚点/LaTeX/AI腔/PDF）
```

---

## 快速接入指南（跨 Harness & 跨模型）

### 1. 安装（10 秒克隆）
* **Antigravity**：`git clone https://github.com/GalateaYe749/ai-tutor.git ~/.gemini/config/skills/ai-tutor`
* **Claude Code**：`git clone https://github.com/GalateaYe749/ai-tutor.git ~/.claude/skills/ai-tutor`（或项目级 `.claude/skills/ai-tutor`）
* **Cursor**：`git clone https://github.com/GalateaYe749/ai-tutor.git .cursor/skills/ai-tutor`
* **Codex / Gemini CLI / 其他 Harness**：将 `ai-tutor/` 放到对应 `skills/` 目录即可自动发现 `SKILL.md`
* **网页版大模型（ChatGPT / Claude / Gemini / DeepSeek / Qwen）**：直接复制 [`PROMPT_SINGLE_FILE.md`](./PROMPT_SINGLE_FILE.md) 分隔线后的内容粘贴为系统指令即可。

### 2. 30 秒选模式 + 一句话开场示范（显式点名激活，平时不打扰其他对话）
> 💡 **防串台机制**：默认仅在你明确说出 **`用 ai-tutor`**（或“开启私教模式 / 可视化互动课本模式”）的对话里才会激活，日常写代码、聊问题或读普通 PDF 完全静默不打扰。

把课本 PDF / 拍照截图 / PPT / 往年真题直接发给 AI，按你的场景抄下面任意一句就行（也可以只发一句“用 ai-tutor 教我一下”让它弹出编号引导卡）：

| 模式 | 最适合谁 | 一句话开场示范 |
| :---: | :--- | :--- |
| **`1` 突击考试** | 临考抱佛脚、几小时稳拿分 | “用 ai-tutor 模式 1 突击这章，我剩 2 小时考试，最后整理成 PDF 讲义。” |
| **`2` 平时深学** | 想彻底吃透原理并能迁移做难题 | “用 ai-tutor 模式 2 带我把这节学透，零基础，中间可以随时让我停下来问。” |
| **`3` 直出讲义** | 不想逐题问答，先拿定制 PDF 自己看 | “用 ai-tutor 模式 3 先按课本原序亮菜单，我点完精讲/概览/跳过再出 PDF。” |
| **`4` 可视化课本** | 想边看知识树、滑块实验、公式互跳边自学 | “用 ai-tutor 模式 4 把这章做成可视化互动课本，顺便出 L1 全解和 L3 突击两版 PDF。” |

### 3. 进阶高频玩法速查
* **课本 × 老师 PPT × 往年真题三源对账**：把三份材料一起发给 AI，说一句“按 PPT 和真题对账标出核心死磕区和考前略过区”，会自动对齐老师讲课重点并压缩复习时间。
* **Harness 原生边讲边画（`▶ 继续 / ⏸ 暂停`）**：在 Antigravity / Claude Code / Cursor / 网页端直接说“开启可视化分步播讲，每次只讲 1 步”，每步出图并停住等你追问，懂了回“继续”。
* **单源三出 PDF（L1 全解 / L3 突击 / `--from-save` 薄弱急救包）& 多章总导航**：
  ```bash
  python3 scripts/render_interactive_tutor.py --spec ch16_interactive_data.json --export-pdf 第16章_L1全解.pdf --pdf-preset L1
  python3 scripts/render_interactive_tutor.py --spec ch16_interactive_data.json --export-pdf 第16章_L3突击.pdf --pdf-preset L3
  python3 scripts/render_interactive_tutor.py --spec ch16_interactive_data.json --from-save 你的存档.json --export-pdf 第16章_薄弱急救包.pdf
  python3 scripts/build_course_hub.py --dir ./你的讲义目录 --output ./你的讲义目录/课程总导航_CourseHub.html --course "大学物理"
  ```
* **互动课本常用快捷键**：`Space` 白板播讲/暂停 ｜ `B` 公式跳转后一键返回原阅读处 ｜ `M` 开关遮罩自测（PDF 阅读器返回快捷键：Mac 预览 `Cmd+[` / Win `Alt+←`）。

> 更多新手分步截图级说明见 [`docs/USER_GUIDE.md`](./docs/USER_GUIDE.md)，全部脚本参数与原理见 [`docs/FULL_MANUAL.md`](./docs/FULL_MANUAL.md)。

## 理论与教辅设计参考

Lepper & Woolverton (`INSPIRE` 私教模型)、Rosenshine (教学十原则)、Richard Mayer (多媒体学习空间邻近/信号提示原则)、Sweller (认知负荷)、Chi & Wylie (`ICAP`)、Kapur (建设性失败)、Harvard Physics AI Tutor RCT (*Scientific Reports*, 2025)、Google LearnLM；以及 3Blue1Brown、费曼、*Head First*、王道 408、武忠祥、宋浩、蜂考与《图解》系列教辅实践。

## License

MIT License.
