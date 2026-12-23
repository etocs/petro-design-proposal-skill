<h1 align="center">石油工程设计大赛方案编写 Skill</h1>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white">
  <img alt="python-docx" src="https://img.shields.io/badge/python--docx-1.1-2E5E8C">
  <img alt="matplotlib" src="https://img.shields.io/badge/matplotlib-3.7-11557C?logo=matplotlib&logoColor=white">
  <img alt="NumPy" src="https://img.shields.io/badge/NumPy-1.24-013243?logo=numpy&logoColor=white">
  <img alt="Pillow" src="https://img.shields.io/badge/Pillow-10.x-8A2BE2">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%2B%20Word-0078D4?logo=windows&logoColor=white">
  <img alt="License" src="https://img.shields.io/github/license/etocs/petro-design-proposal-skill">
  <img alt="Last commit" src="https://img.shields.io/github/last-commit/etocs/petro-design-proposal-skill">
</p>

<p align="center">面向中国石油工程设计大赛综合组 / 单项组的方案编制技能包。</p>

## 项目介绍 📚

这个 skill 把方案设计文档的编制过程拆成五段：数据卡、章节蓝图、图表、Word 装配、质检。每段对应一个脚本或一份清单，覆盖从赛题资料整理到成稿导出的完整流程。

适用于综合组（油气藏、钻完井、采油气、地面、HSE、经济评价）和单项组（四项中任选一项）的方案设计。

## 功能 ⚙️

- **组别适配**：综合组按 6 章 + 附录组织；单项组覆盖油藏、钻完井、采油气、地面四个方向。
- **内置竞赛格式（须核对本届官方要求）**：生成大赛封面、作品说明、自动目录、每章独立页眉、1.25 倍行距、三线表，以及图表公式的分章编号。
- **工程配图**：提供 24 类 Origin 风格图，包括井网、井身结构、三压力、井眼轨迹、相渗、管网、现金流等。
- **演示仿真图件**（不得冒充真实数模结果）：提供 15 类数值模拟风格图，包括三维地质模型、压力场、饱和度场、裂缝网络、分段酸压、井周应力、微地震、历史拟合等。
- **结构生成**：`fullbook.py` 按五种比赛组别生成无虚构结论的骨架，支持数据卡、分章状态与版本保护。
- **编号与引用质检**：`check_docx.py` 检查图表重复/缺号、正文引用不存在、标题跳级、图表密度、图片超版心、表格列数。
- **文风检查**：`check_style.py` 检查“本节依据……”“综上……”“从全生命周期看……”等模板句，统计 AI 腔与重复段落。
- **PDF 与页面检查**：`render_check.py` 在 Windows + Word 环境下更新目录、导出 PDF，并渲染指定页面为 PNG。

## 技术栈 🧰

| 模块 | 选型 | 用途 |
|---|---|---|
| 运行环境 | Python 3.8+ | 脚本与蓝图处理 |
| 文档装配 | `python-docx` + OOXML | 封面、分节页眉、自动目录、三线表、图表编号 |
| 绘图 | `matplotlib` + `NumPy` | Origin 风格图、压力/饱和度场、裂缝网络、经济曲线 |
| 图像处理 | `Pillow` | 标题字号适配、图片尺寸与像素检查 |
| 文档导出 | `pywin32` + Microsoft Word | 更新域、导出 PDF、页面截图 |
| 技能协议 | Qoder Skill | `SKILL.md` + `references/` + `scripts/` + `assets/` |

## 安装 🛠️

把 `petro-design-proposal` 整个目录放进 Qoder 的 skills 目录：

```text
用户级（Windows）     C:\Users\<用户名>\.qoder-cn\skills\
用户级（macOS/Linux） ~/.qoder/skills/
项目级                <项目根>/.qoder/skills/
```

重启会话，或执行 `/skills reload`，然后用 `/petro-design-proposal` 调用。

## 快速开始 🚀

使用 Python 3.8+，建议先安装依赖：

```bash
python -m pip install python-docx matplotlib numpy pillow
```

Windows 安装 Microsoft Word 并运行渲染检查时另装 `pywin32`。

```bash
# 1. 生成数据卡模板，填入实际资料，缺失值保持 null
python petro-design-proposal/scripts/fullbook.py --write-card -o data_card.json
# 2. 选择综合组或 reservoir / drilling / production / surface
python petro-design-proposal/scripts/fullbook.py --group comprehensive --title "真实参赛题目" --data-card data_card.json -o blueprint.json

# 3. 逐节编辑 blueprint.json，填充内容、真实图表和来源；经审核将节 status 设置 ready
python petro-design-proposal/scripts/build_docx.py blueprint.json --validate
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 方案草稿.docx

# 4. 提交级预检与成稿
python petro-design-proposal/scripts/build_docx.py blueprint.json --validate --submission
python petro-design-proposal/scripts/build_docx.py blueprint.json --submission -o 方案.docx
python petro-design-proposal/scripts/check_docx.py 方案.docx --submission
python petro-design-proposal/scripts/check_style.py 方案.docx

# 5. Windows + Word 更新目录、导出 PDF、渲染页面
python petro-design-proposal/scripts/render_check.py 方案.docx --pages 1-12
```

详见 [项目模式与数据卡](petro-design-proposal/references/project-workflow.md)。旧 MX 虚构数据只用于演示，可用 `fullbook.py --demo -o demo.json` 或 `assets/blueprint.example.json`。默认骨架不会填入这些数值，提交模式不会接受演示蓝图。

测试：`python -m unittest discover -s tests -v`。程序自动检查不是工程安全认证或本届比赛合规证明，需核实实际资料和官方规则。

## 目录结构 📁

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
│   ├── fullbook.py              # 项目蓝图、空数据卡生成器
│   ├── demo_book.py             # 历史示例，非工程结论
│   ├── project_workflow.py      # 数据解析、装配前预检
│   ├── build_docx.py            # Word 装配器
│   ├── check_docx.py            # 编号/引用/密度质检
│   ├── check_style.py           # AI 腔与重复段落检查
│   └── render_check.py          # Word → PDF → 页面 PNG
└── assets/
    └── blueprint.example.json   # 最小可运行示例
```

## 环境依赖 🔧

```bash
pip install python-docx matplotlib numpy pillow
# 仅 Windows + Microsoft Word 导出 PDF 需要：pip install pywin32
```

字体使用宋体、黑体、Times New Roman。图件由 `matplotlib` 按计算结果生成，也可以在蓝图里用 `path` 引用 Petrel、CMG、Meyer、PipePhase 等软件导出的图片。

## 许可 📄

本项目采用 [MIT License](LICENSE)。

Copyright (c) 2026 etocs

### 装配前检查：图、表、公式引用

`--check-refs` 不生成 Word 或图片，输出 JSON：`targets` 列出每个对象的类型、key、位置和被引用次数，`references` 是引用总次数，`errors` 指出未定义、同类型重名或语法错误的位置。支持向后引用以及章末、附录中的对象；覆盖正文、引用段、列表、图表标题与注、表头与表体、提示框。不检查图片文件、数值正确性或版式。退出码 0 表示该项通过、1 表示引用或结构有误、2 表示文件无法读取或解析。
