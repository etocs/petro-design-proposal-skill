# 石油工程设计大赛方案编写 Skill

面向中国石油工程设计大赛及类似油气田开发方案竞赛。支持综合组、油气藏、钻完井、采油气、地面工程四个单项方向。本工具帮助整理证据、编排章节、绘制已知数据、装配 Word 和检查文档；**不会自动取得赛题资料，也不是油藏数值模拟软件或专业工程验证器。**

## 一分钟开始

1. 安装 Python 3.9+ 和依赖；Windows Word 的 PDF 导出能力属于可选功能。

   ```bash
   python -m pip install -r petro-design-proposal/requirements.txt
   ```

2. 生成一个独立方案项目（不含假数值）：

   ```bash
   python petro-design-proposal/scripts/proposal.py init ./my-proposal --profile comprehensive --title "某区块开发方案"
   ```

   单项组将 `--profile` 改为 `reservoir`、`drilling`、`production` 或 `surface`。

3. 将赛题材料、表格、真实软件结果图片放入 `my-proposal/sources/`，填写 `data_card.json` 的来源和数值，并按实际要求编辑 `blueprint.json`。共享参数可写作 `[[data:well_count]]`，脚本统一替换显示值和单位。

4. 随时构建草稿；来源缺失和占位问题作为警告，结构错误和缺失图片依然阻止构建。

   ```bash
   python petro-design-proposal/scripts/proposal.py validate ./my-proposal --mode draft
   python petro-design-proposal/scripts/proposal.py build ./my-proposal --mode draft
   ```

5. 完成资料和人工论证后，进行更严格的提交前预检并留存另一版本：

   ```bash
   python petro-design-proposal/scripts/proposal.py validate ./my-proposal --mode submission
   python petro-design-proposal/scripts/proposal.py build ./my-proposal --mode submission --output ./my-proposal/review-v1
   ```

   自动检查并不代表赛事合规、设计安全、计算正确或可直接提交；仍需核实当届格式要求、逐章审校、复核工程计算、更新 Word 域与目录。

## 项目文件与输出

| 组成 | 用途 |
|---|---|
| `my-proposal/data_card.json` | 数据键、统一口径、单位、值、状态、可核查来源 |
| `my-proposal/blueprint.json` | 作品信息、摘要、章节、图表公式、引用、论证内容 |
| `my-proposal/sources/` | 原始资料、核查后的计算或仿真输出 |
| `my-proposal/output/` 或指定新目录 | 各次构建结果，防止误覆盖 |
| `方案-草稿.docx` / `方案-待复核.docx` | 自动装配的带阶段标识的 Word |
| `figs/` | 本次构建的图片，避免使用失效缓存 |
| `preflight.json` | 蓝图和数据预检查的结构化结果 |
| `qa_report.txt`、`style_report.txt` | 编号、引用、段落启发式检查报告 |
| `manifest.json` | 输入文件和输出文档 SHA256、检查退出码、人工复核事项 |

更多关于数据卡、来源、数据引用、提交前门禁的规则见 [项目工作流](petro-design-proposal/references/project-workflow.md) 与 [蓝图格式](petro-design-proposal/references/blueprint-schema.md)。

## Skill 安装 / 调用

将整个 `petro-design-proposal` 目录放入所用代理客户端的技能目录；依客户端版本不同，也可使用技能安装器。Qoder 历史惯用目录与指令如下（若版本不符，请以客户端实际设置为准）：

```text
用户级（Windows）     C:\Users\<用户名>\.qoder-cn\skills\
用户级（macOS/Linux） ~/.qoder/skills/
项目级                <项目根>/.qoder/skills/
```

重启会话或重新加载技能，在任务中指出赛题、组别、资料和所需交付物，例如：

> 按我上传的赛题和 PVT/地层信息，创建油气藏单项组项目；缺失资料列成清单，先输出分析框架及可核实的数据卡，不生成假模拟结果。

## 旧脚本仍可单独使用

```bash
# 无真实数据时只生成章节和待办，不再默认输出 MX 的假数据
python petro-design-proposal/scripts/fullbook.py -o blueprint.json
# 明确需要合成演示时才使用（演示稿标记为不可提交）
python petro-design-proposal/scripts/fullbook.py --demo -o demo-full.json

# 最小演示项目：只验证工作流和装配效果
python petro-design-proposal/scripts/proposal.py demo ./example-project
python petro-design-proposal/scripts/proposal.py build ./example-project

# 已有旧蓝图兼容装配与引用检查（不执行项目数据来源门禁）
python petro-design-proposal/scripts/build_docx.py blueprint.json --check-refs
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 方案.docx
python petro-design-proposal/scripts/check_docx.py 方案.docx
python petro-design-proposal/scripts/check_style.py 方案.docx
# Windows + Word + pywin32；页面 PNG 还需 pdftoppm
python petro-design-proposal/scripts/render_check.py 方案.docx --pages 1-12
```

`figkit.py` 支持 24 类数据图；`simkit.py` 的 15 类图是合成示意图，不能作为实际软件模拟结果。正式方案使用已复核的 Petrel、CMG、Meyer、PipePhase 等软件输出文件或真实数据驱动图。视情况安装宋体、黑体或可用中文字体，也可用环境变量 `PETRO_PLOT_FONT_PATH` 指定真实中文字体文件；出稿后检查 PDF 中的汉字和图中文字。

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

更多资源见 [SKILL.md](petro-design-proposal/SKILL.md)。项目采用 [MIT License](LICENSE)。
