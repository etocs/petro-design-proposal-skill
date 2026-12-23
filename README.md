# 石油工程设计大赛方案编写 Skill

面向中国石油工程设计大赛综合组及油气藏、钻完井、采油气、地面工程四种单项组。提供数据先行的项目工作流、章节结构、工程图表工具、Word 装配与自动质检。

**本项目是文档编制、论证和检查助手，不是工程计算或专业数值模拟软件。合成示意图、示例数据和参考章节不是实际赛题结果或官方要求。施工、安全和重大工程决策须另行复核。**

## 安装

Python 3.8+。初始化和预检只使用 Python 标准库；Word 装配及绘图需要：

```bash
python -m pip install -r requirements.txt
```

将 `petro-design-proposal` 目录放入支持 Skills 协议的工具对应的技能目录。例如 Qoder 可使用用户级 `~/.qoder/skills/` 或 Windows `%USERPROFILE%\.qoder-cn\skills\`；项目级为 `.qoder/skills/`。请以所用客户端的当前技能发现规则为准。CLI 亦可单独使用，无需 Qoder。

## 新项目（推荐）

```bash
# 1. 创建不含任何假定工程数值的项目
python petro-design-proposal/scripts/project.py init report --category comprehensive --title "实际赛题标题"

# 2. 填写 report/data-card.json 与 report/blueprint.json 后预检
python petro-design-proposal/scripts/project.py validate report

# 3. 输出明显标注的草稿，查看排版及未完成内容
python petro-design-proposal/scripts/project.py build report --draft

# 4. 清除缺项、校验引用、确认来源并生成待人工核验稿
python petro-design-proposal/scripts/project.py validate report --strict
python petro-design-proposal/scripts/project.py build report
```

`--category` 支持 `comprehensive`（综合组）、`reservoir`（油气藏）、`drilling`（钻完井）、`production`（采油气）、`surface`（地面）。

严格构建将从数据卡解析事实引用、预检字段、表格、图件及交叉引用，生成 Word，运行编号/引用与文风检查。自动质量检查失败时不发布 Word。输出 `report/proposal.docx` 或 `report/draft.docx` 与 `*.qa.json`。通过自动门禁不等于通过工程内容、版式目视或参赛合规审查；报告中明确人工复核仍未完成。

详见 [项目工作流](petro-design-proposal/references/project-workflow.md)。

## 已有蓝图及演示

```bash
# 老蓝图交叉引用预检/装配，与以往兼容；
# 这一路径不执行新项目的事实来源检查。
python petro-design-proposal/scripts/build_docx.py blueprint.json --check-refs
python petro-design-proposal/scripts/build_docx.py blueprint.json -o proposal.docx

# 合成演示明确选择，不可直接参赛提交。
python petro-design-proposal/scripts/fullbook.py --demo -o blueprint.demo.json
python petro-design-proposal/scripts/build_docx.py blueprint.demo.json -o demo.docx

# 单独质检
python petro-design-proposal/scripts/check_docx.py proposal.docx
python petro-design-proposal/scripts/check_style.py proposal.docx
```

`assets/blueprint.example.json` 是含演示数据的旧版最小案例，不能代表真实资料。

Windows + Microsoft Word 用户可安装 `pywin32`（已在依赖清单中按平台声明），然后：
```bash
python petro-design-proposal/scripts/render_check.py proposal.docx --pages 1-12
```

此命令更新 Word 域、导出 PDF、渲染页面用于目视检查。其他系统可直接构建 DOCX（需合适的中文字体），不声明已经验证最终 PDF 分页。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖组别初始化、缺失数据拦截、事实与图表交叉引用、草稿标记、实际 Word 装配、生成配图、图表参数校验与既有引用测试。

## 主要资源

- `petro-design-proposal/SKILL.md`：给技能调用者的核心工作流
- `references/project-workflow.md`：数据卡、蓝图、预检与构建说明
- `references/structure-*.md`：建议章节，不应无条件套用
- `references/blueprint-schema.md`：既有蓝图格式
- `references/figure-catalog.md`：工程配图及合成示意图
- `references/formatting-spec.md` 与 `references/qa-checklist.md`：版式及复核建议
- `scripts/project.py`：推荐项目流程
- `scripts/fullbook.py`：合成演示（显式 `--demo`）
- `scripts/build_docx.py`、`check_docx.py`、`check_style.py`、`render_check.py`：装配及 QA
- `scripts/figkit.py`、`simkit.py`：工程图表及合成示意

## 许可证

[MIT License](LICENSE) © 2026 etocs.
