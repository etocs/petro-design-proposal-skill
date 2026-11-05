# 石油工程设计大赛方案编写 Skill

面向中国石油工程设计大赛（综合组 / 单项组）的方案编制技能包。输入赛题基础信息与组别，输出章节蓝图、计算与工程配图、排版规整的 Word 成稿，并附带编号、引用与文风质检。

## 功能

- **组别适配**：综合组 6 章 + 附录；单项组覆盖油藏、钻完井、采油气、地面四个方向。
- **官方格式**：大赛封面、作品说明、自动目录、每章独立页眉、1.25 倍行距、三线表、图表公式分章编号。
- **工程配图**：24 类 Origin 风格图（井网、井身结构、三压力、轨迹、相渗、管网、现金流等）。
- **仿真图件**：15 类数值模拟风格图（三维地质模型、压力场、裂缝网络、分段酸压、井周应力、微地震、历史拟合等）。
- **结构生成**：`fullbook.py` 生成 6 章、100+ 节、300+ 图表的蓝图骨架；正文按赛题资料逐节补写。
- **自动质检**：图表编号重复/缺号、正文引用不存在、标题跳级、图表密度、图片超版心、表格列数。
- **文风检查**：识别“本节依据……”“综上……”“从全生命周期看……”等模板腔，要求 AI 腔计数 ≤10、重复段落为 0。

## 安装

把 `petro-design-proposal` 整个目录放到 Qoder 的 skills 目录：

- 用户级（Windows）：`C:\Users\<用户名>\.qoder-cn\skills\`
- 用户级（macOS / Linux）：`~/.qoder/skills/`
- 项目级：项目根目录 `.qoder/skills/`

重启会话或运行 `/skills reload`，然后用 `/petro-design-proposal` 调用。

## 快速开始

```bash
# 1. 生成完整蓝图骨架
python petro-design-proposal/scripts/fullbook.py -o blueprint.json

# 2. 按 references/writing-style.md 补写各节正文，补齐蓝图中的 facts/段落

# 3. 装配 Word（同时自动生成缺失的图）
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 方案.docx

# 4. 编号与引用质检
python petro-design-proposal/scripts/check_docx.py 方案.docx

# 5. 文风质检
python petro-design-proposal/scripts/check_style.py 方案.docx

# 6. 更新目录、导出 PDF、渲染页面目视检查（Windows + Word）
python petro-design-proposal/scripts/render_check.py 方案.docx --pages 1-12
```

最小示例见 `assets/blueprint.example.json`。

## 目录结构

```
petro-design-proposal/
├── SKILL.md                     # 触发条件与工作流
├── references/
│   ├── structure-comprehensive.md   # 综合组章节树与图表配额
│   ├── structure-single.md          # 四个单项方向章节树
│   ├── writing-style.md             # 工程报告语体、AI 腔清单、改写示例
│   ├── writing-patterns.md          # 比选矩阵、经济公式、风险表
│   ├── figure-catalog.md            # 图型清单与配置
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

## 依赖

- Python 3.8+
- `python-docx`、`matplotlib`、`numpy`、`Pillow`
- 可选：`pywin32` + Microsoft Word（用于更新目录、导出 PDF、页面目视检查）
- 字体：宋体、黑体、Times New Roman（Windows 自带）

```bash
pip install python-docx matplotlib numpy pillow pywin32
```

## 说明

- 仓库不包含任何赛题原始数据、参赛成稿或队伍信息；示例蓝图为合成数据。
- 图件为计算结果或示意图，正式提交时优先使用 Petrel / CMG / Meyer / PipePhase 等软件导出图，并在图注中注明软件与关键参数。
- 页数要求（综合组 450–550 页）应通过逐井、逐段、计算附录等实质内容达到，不要用重复段落填充；`check_style.py` 会检查重复段落。
- `render_check.py` 依赖 Windows + Word；其他平台可跳过，直接用 Word/LibreOffice 导出 PDF 目视检查。

## 许可

未附加开源许可证。如需复用、修改或再分发，请先补充 LICENSE。
