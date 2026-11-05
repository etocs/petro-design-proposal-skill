## 项目介绍 📚

做这个的起因很简单：综合组方案最容易出问题的不是算不出来，而是四个专业各写各的——油藏说 12 口井，钻井按 10 口设计，地面又按 20 口算规模；图号重复、正文引用一张根本不存在的图；每章排版不一样，目录页码对不上。网上能找到的模板大多只给大纲，真到排版、编号和交叉引用还是得手工改。

所以我把流程拆成五段：数据卡 → 章节蓝图 → 图表 → Word 装配 → 质检。能脚本化的都写成脚本，需要工程判断的部分留给人。

这个 skill 主要做这些事：

- **综合组 / 单项组**：综合组按 6 章 + 附录组织；单项组覆盖油藏、钻完井、采油气、地面四个方向。
- **官方格式**：大赛封面、作品说明、自动目录、每章独立页眉、1.25 倍行距、三线表、图表公式分章编号。
- **工程配图**：24 类 Origin 风格图，井网、井身结构、三压力、井眼轨迹、相渗、管网、现金流都在里面。
- **仿真图件**：15 类数值模拟风格图，包括三维地质模型、压力场、裂缝网络、分段酸压、井周应力、微地震、历史拟合。
- **结构骨架**：`fullbook.py` 铺出 6 章、100+ 节、300+ 图表的蓝图，正文按赛题资料补写。
- **编号与引用质检**：`check_docx.py` 查图表重复/缺号、正文引用不存在、标题跳级、图表密度、图片超版心。
- **文风检查**：`check_style.py` 查“本节依据……”“综上……”“从全生命周期看……”这类模板句，要求 AI 腔计数 ≤10、重复段落为 0。

## 安装 🛠️

把 `petro-design-proposal` 整个目录放进 Qoder 的 skills 目录：

```text
用户级（Windows）     C:\Users\<用户名>\.qoder-cn\skills\
用户级（macOS/Linux） ~/.qoder/skills/
项目级                <项目根>/.qoder/skills/
```

重启会话，或执行 `/skills reload`，然后用 `/petro-design-proposal` 调用。

## 快速开始 🚀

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
│   ├── fullbook.py              # 结构蓝图生成器
│   ├── build_docx.py            # Word 装配器
│   ├── check_docx.py            # 编号/引用/密度质检
│   ├── check_style.py           # AI 腔与重复段落检查
│   └── render_check.py          # Word → PDF → 页面 PNG
└── assets/
    └── blueprint.example.json   # 最小可运行示例
```

## 技术栈 🧰

| 模块 | 选型 | 用途 |
|---|---|---|
| 运行环境 | Python 3.8+ | 脚本与蓝图处理 |
| 文档装配 | `python-docx` + OOXML | 封面、分节页眉、自动目录、三线表、图表编号 |
| 绘图 | `matplotlib` + `NumPy` | Origin 风格图、压力/饱和度场、裂缝网络、经济曲线 |
| 图像处理 | `Pillow` | 标题字号适配、图片尺寸与像素检查 |
| 文档导出 | `pywin32` + Microsoft Word | 更新域、导出 PDF、页面截图（可选） |
| 技能协议 | Qoder Skill | `SKILL.md` + `references/` + `scripts/` + `assets/` |

安装依赖：

```bash
pip install python-docx matplotlib numpy pillow pywin32
```

字体用宋体、黑体、Times New Roman。Windows 自带；macOS/Linux 需要自己装同名或替代字体。

## 几个注意点 📢

1. **`fullbook.py` 只铺结构**，不替你写 500 页正文。正文得按 `references/writing-style.md` 写，`check_style.py` 会拦住模板腔。
2. **图是 matplotlib 重绘的**，不是 Petrel / CMG / Meyer / PipePhase 的原始截图。正式提交前用软件导图替换，并在图注里写清软件、版本和关键参数。
3. **`render_check.py` 依赖 Windows + Word**。没有 Word 就跳过这一步，手动导出 PDF 检查。
4. **页数靠附录数据撑**。综合组 450–550 页应该是逐井、逐段、计算附录，不是把同一段话复制一百遍。
5. **仓库不含赛题数据、参赛成稿和队伍信息**，示例蓝图是合成数据。赛题 PDF、附表、成稿都留在本地。

## 许可 📄

没加开源许可证。需要复用、修改或再分发，先补一份 LICENSE。
