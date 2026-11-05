<h1 align="center">石油工程设计大赛方案编写 Skill</h1>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white">
  <img alt="python-docx" src="https://img.shields.io/badge/python--docx-1.1-2E5E8C">
  <img alt="matplotlib" src="https://img.shields.io/badge/matplotlib-3.7-11557C?logo=matplotlib&logoColor=white">
  <img alt="NumPy" src="https://img.shields.io/badge/NumPy-1.24-013243?logo=numpy&logoColor=white">
  <img alt="Pillow" src="https://img.shields.io/badge/Pillow-10.x-8A2BE2">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%2B%20Word-0078D4?logo=windows&logoColor=white">
  <img alt="Qoder Skill" src="https://img.shields.io/badge/Qoder-Skill-6B5B95">
  <img alt="Last commit" src="https://img.shields.io/github/last-commit/etocs/petro-design-proposal-skill">
</p>

<p align="center">给赛题数据和组别，产出可编辑的 Word 方案：章节、图、表、编号、排版、质检。</p>

## 这套东西解决什么

大赛方案真正耗时间的不是"写一段话"，而是下面这些对不上的地方：

- 综合组四个专业参数打架：油藏写 12 口井，钻井按 10 口设计，地面又按 20 口算规模；
- 图表编号重复、缺号，正文引用的"图 3.19"根本不存在；
- 每章排版各写一套，目录页码和正文对不上；
- 正文写成"本节依据……采用……方法"，评委翻两页就能看出来是套的。

这个 skill 把流程拆成：数据卡 → 章节蓝图 → 图表 → Word → 质检。每一步都有脚本或清单，不靠临场发挥。

## 能做什么

- **综合组 / 单项组**：综合组按 6 章 + 附录组织；单项组覆盖油藏、钻完井、采油气、地面四个方向。
- **官方格式**：大赛封面、作品说明、自动目录、每章独立页眉、1.25 倍行距、三线表、图表公式分章编号。
- **工程配图**：24 类 Origin 风格图，包括井网、井身结构、三压力、井眼轨迹、相渗、管网、现金流。
- **仿真图件**：15 类数值模拟风格图，包括三维地质模型、压力场、裂缝网络、分段酸压、井周应力、微地震、历史拟合。
- **结构生成**：`fullbook.py` 铺出 6 章、100+ 节、300+ 图表的骨架，正文按赛题资料补写。
- **编号与引用质检**：`check_docx.py` 查图表重复/缺号、正文引用不存在、标题跳级、图表密度、图片超版心。
- **文风检查**：`check_style.py` 查"本节依据……""综上……""从全生命周期看……"这类模板句，要求 AI 腔计数 ≤10、重复段落为 0。

## 技术栈

| 模块 | 选型 | 用途 |
|---|---|---|
| 运行环境 | Python 3.8+ | 脚本与蓝图处理 |
| 文档装配 | `python-docx` + OOXML | 封面、分节页眉、自动目录、三线表、图表编号 |
| 绘图 | `matplotlib` + `NumPy` | Origin 风格图、压力/饱和度场、裂缝网络、经济曲线 |
| 图像处理 | `Pillow` | 标题字号适配、图片尺寸与像素检查 |
| 文档导出 | `pywin32` + Microsoft Word | 更新域、导出 PDF、页面截图（可选） |
| 技能协议 | Qoder Skill | `SKILL.md` + `references/` + `scripts/` + `assets/` |

## 安装

把 `petro-design-proposal` 整个目录放进 Qoder 的 skills 目录：

```text
用户级（Windows）   C:\Users\<用户名>\.qoder-cn\skills\
用户级（macOS/Linux） ~/.qoder/skills/
项目级               <项目根>/.qoder/skills/
```

重启会话，或执行 `/skills reload`，然后用 `/petro-design-proposal` 调用。

## 快速开始

```bash
# 1. 生成蓝图骨架
python petro-design-proposal/scripts/fullbook.py -o blueprint.json

# 2. 按 references/writing-style.md 补写各节正文

# 3. 装配 Word，缺失的图会自动生成
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 方案.docx

# 4. 编号与引用质检
python petro-design-proposal/scripts/check_docx.py 方案.docx

# 5. 文风质检
python petro-design-proposal/scripts/check_style.py 方案.docx

# 6. 更新目录、导出 PDF、渲染页面（Windows + Word）
python petro-design-proposal/scripts/render_check.py 方案.docx --pages 1-12
```

最小可运行示例：`assets/blueprint.example.json`。

## 目录结构

```text
petro-design-proposal/
├── SKILL.md                     # 触发条件与工作流
├── references/
│   ├── structure-comprehensive.md   # 综合组章节树与图表配额
│   ├── structure-single.md          # 四个单项方向的章节树
│   ├── writing-style.md             # 工程报告语体、AI 腔清单、改写示例
│   ├── writing-patterns.md          # 比选矩阵、经济公式、风险表
│   ├── figure-catalog.md            # 图型清单与章节配置
│   ├── formatting-spec.md           # 官方排版规范
│   ├── blueprint-schema.md          # blueprint.json 格式
│   └── qa-checklist.md              # 自动化 + 目视 + 数字/内容审计
├── scripts/
│   ├── figkit.py                # Origin 风格图库
│   ├── simkit.py                # 仿真风格图库
│   ├── fullbook.py              # 结构蓝图生成器
│   ├── build_docx.py            # Word 装配器
│   ├── check_docx.py            # 编号/引用/密度质检
│   ├── check_style.py           # AI 腔与重复段落检查
│   └── render_check.py          # Word → PDF → 页面 PNG
└── assets/
    └── blueprint.example.json   # 最小可运行示例
```

## 环境要求

```bash
pip install python-docx matplotlib numpy pillow pywin32
```

- 字体：宋体、黑体、Times New Roman。Windows 自带；macOS/Linux 需要自行安装同名或替代字体。
- `render_check.py` 需要 Windows + Microsoft Word；没有 Word 就跳过这一步，手动导出 PDF 检查。
- 生成 300 张 300 dpi 图大约需要 2–3 分钟，500 页 Word 的 PDF 导出约 1–2 分钟。

## 已知限制

- `fullbook.py` 只铺结构和图表，不替你写 500 页正文。正文要按 `writing-style.md` 写，`check_style.py` 会拦住模板腔。
- 图是 matplotlib 按计算结果重绘的，不是 Petrel / CMG / Meyer / PipePhase 的原始截图。正式提交前用软件导图替换，并在图注里写清软件、版本和关键参数。
- 仓库不含赛题原始数据、参赛成稿、队伍信息；示例蓝图为合成数据。
- 页面截图与 PDF 导出依赖 Word，Linux 服务器上跑不了这一步。

## 许可

未附加开源许可证。需要复用、修改或再分发，请先补一份 LICENSE。
