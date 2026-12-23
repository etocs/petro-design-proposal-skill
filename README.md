# 石油工程设计大赛方案编写 Skill

面向石油工程设计竞赛，基于真实赛题与计算结果整理专业方案、生成图表并装配 Word，支持综合组及油气藏、钻完井、采油气、地面工程单项组。

## 新版工作流

过去的 fullbook 示例包括大量模拟/假设数据。**新的默认蓝图不含任何示例井数、产量、工程参数或结论。** 先登记数据与出处，再逐章写方案；示意图不能冒充商业软件数值模拟结果。

- **五种组别骨架**：默认无虚构数据，按题面删改章节。
- **来源/参数登记**：各章节引用同一参数，可以区分已确认、计算、假设、待补与不适用。
- **装配前预检**：检查数据结构、来源 ID、图表交叉引用、表格列数、图文件和绘图类型。严格模式拦截演示及不完整项目。
- **文档装配**：自动章/节/图表公式编号、三线表、目录域；生成草稿会标记。只有通过预检的候选稿才取消草稿标记。
- **工程配图**：figkit 支持 24 类输入数据图；simkit 支持 15 类教学示意图，不提供实际数值模拟验证。
- **输出保护**：不覆盖旧蓝图或旧 Word，除非显式 --force；避免 stale 图件缓存。

## 使用

安装 Python 3.8+，在仓库根目录运行：

```bash
python -m pip install -r requirements.txt
python petro-design-proposal/scripts/fullbook.py --group comprehensive --title "真实赛题题目" -o blueprint.json
```

组别：`comprehensive`（综合）、`reservoir`、`drilling`、`production`、`surface`。

按 [新版工作流](petro-design-proposal/references/workflow-v2.md) 填写蓝图、数据来源、处理后的实际计算结果与外部图件。参考 [蓝图格式](petro-design-proposal/references/blueprint-schema.md) 与当届官方模板。

```bash
python petro-design-proposal/scripts/blueprint_workflow.py check blueprint.json
python petro-design-proposal/scripts/build_docx.py blueprint.json --check-refs
python petro-design-proposal/scripts/build_docx.py blueprint.json -o 草稿.docx
python petro-design-proposal/scripts/blueprint_workflow.py check blueprint.json --release > preflight.json
python petro-design-proposal/scripts/build_docx.py blueprint.json --release -o 候选稿.docx
python petro-design-proposal/scripts/check_docx.py 候选稿.docx > qa_report.txt
python petro-design-proposal/scripts/check_style.py 候选稿.docx
```

`--check-refs` 保持旧接口；`check` 不需要第三方依赖且不生成图或 Word。退出码 0 为没有自动 ERROR，1 为检查失败，2 为输入无法读取/解析。默认生成草稿；正式候选稿通过门禁仍需人工检查真实数据、计算、官方规范和排版。

### 不具备实际赛题文件时先试用

如需学习格式或试玩图件功能，把 [小型示例](petro-design-proposal/assets/blueprint.example.json) 复制到工作目录，再运行草稿构建；或显式运行 `fullbook.py --demo -o demo.json` 生成旧版大型演示。两种都属于演示数据，不能直接通过严格门禁或作为竞赛成稿。

### PDF 与目视检查

```bash
python petro-design-proposal/scripts/render_check.py 候选稿.docx --pages 1-12
```

需要 Windows + Microsoft Word + pywin32；页面截图需要 Poppler 的 pdftoppm。Linux/macOS 可完成 JSON 预检、绘图和 Word 装配，但此仓库的 Word COM 渲染脚本不可用。打开实际 Word 文件更新目录域后检查各页；没有实际渲染就不能声称已核对最终页码和版式。

## 安装为 Skill

将 `petro-design-proposal/` 目录完整复制到对应的技能目录，保留 SKILL.md、references、scripts、assets。Qoder：Windows 用户级 `~/.qoder-cn/skills/`；macOS/Linux `~/.qoder/skills/`；项目级 `.qoder/skills/`，刷新技能或重启会话后调用。其他支持 Agent Skills 的客户端按其安装目录配置。

## 测试

```bash
python -m unittest discover -s tests -v
```

MIT License。竞赛材料及教学示意不能替代有资质的现场工程、安全与合规复核。
