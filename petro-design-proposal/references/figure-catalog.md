# 图表目录与配图规范

> simkit 的图是演示/示意，不是实际模型或实测结果。正式候选稿中仅可用明确标注的示意图或有来源的真实图件；见 [新版工作流](workflow-v2.md)。

## 一、硬性规则

1. **每 2–3 页至少 1 幅图**；每章至少 8 幅、12 张表（综合组）。
2. 图题在下、表题在上；编号由 `build_docx.py` 自动生成，禁止手写。
3. 正文必须先引用后出现：`……如图[[fig:pattern]]所示`。
4. 每幅图后必须有一句解读：趋势、拐点、最优值、误差或对比结论。
5. 图宽默认 14 cm（版心 15 cm），不小于 8 cm；同章同类图宽度一致。
6. 白底、无外框、无阴影；字体宋体，实际印刷字号不小于 7 pt。
7. 坐标轴必须有量和单位，图例不遮挡曲线，趋势线注明模型与 R²。
8. 软件截图必须裁掉菜单栏，只保留结果区，并重绘坐标轴；不直接用彩色三维渲染图充数。
9. 所有图的数据必须能追溯到赛题、计算或数模结果；示意图要标出关键参数。

## 二、Origin 风格

所有图统一为 Origin 出版风格：白底、四边框、刻度朝内、主次刻度、无网格、无阴影、图例无边框；线宽 1.6–1.9 pt，符号实心带白边；配色按黑/红/蓝/绿/品红/橄榄循环；300 dpi；中文宋体、西文 Times New Roman。多子图用 (a)(b)(c) 标注，图内字号印刷后不小于 7 pt。

## 三、figkit 图型

调用方式：蓝图里写 `{"type":"fig","key":"...","caption":"...","params":{"type":"<类型>", ...}}`，构建时自动出图。

| 类型 | 用途 | 关键参数 |
|---|---|---|
| `flowchart` | 技术路线、决策链、设计流程 | `nodes`（id,label,row,col）, `edges`（可加 `"feedback"` 走底部回线） |
| `process_flow` | 集输/处理/排水工艺流程 | `steps` 列表 |
| `strat_column` | 地层综合柱状图 | `layers`（name, top, bottom, lith, desc） |
| `crossplot` | 孔渗关系、测井交会图 | `x`, `y`, `xlabel`, `ylabel`, `logy`, `fit` |
| `relative_perm` | 气水/油水相渗曲线 | `sw`, `krw`, `kro` |
| `pressure_window` | 三压力剖面 + 安全密度窗口 | `depth`, `pore`, `frac`, `collapse`, `mud`, `shoes` |
| `casing_schematic` | 井身结构示意 | `program`（name, hole, casing, top, bottom） |
| `well_trajectory` | 井眼轨迹垂直/水平投影 | `survey`（md, inc, azi）, `target` |
| `well_trajectory_3d` | 三维轨迹（单独成图） | `survey` |
| `well_pattern` | 井网部署、井位图 | `wells`（name,x,y,type）, `boundary`, `pads` |
| `network_topology` | 集输管网拓扑 | `nodes`（x,y,label,kind）, `pipes`（a,b,DN） |
| `profile_plot` | 管线压力/温度沿线 | `distance`, `pressure`, `temperature` |
| `sensitivity` | 单参数/多方案敏感性 | `x`, `series`, `best_x` |
| `bar_compare` | 方案指标对比 | `categories`, `series` |
| `production_forecast` | 产量/产水预测 | `years`, `gas`, `water`, `plateau_end` |
| `ipr` | 产能曲线与工作点 | `pwf`, `q`, `operating`, `aof` |
| `gantt` | 钻井进度 | `tasks`（name,start,duration） |
| `cashflow` | 现金流与累计现金流 | `years`, `net`, `cumulative` |
| `tornado` | 经济敏感性龙卷风图 | `labels`, `low`, `high` |
| `risk_matrix` | 风险矩阵 | `items`（name,p,i） |
| `radar` | 多方案多指标对比 | `categories`, `series` |
| `histogram` | 孔渗/厚度分布 | `values`, `xlabel` |
| `contour_map` | 属性平面图、剩余气分布 | `x`, `y`, `z`, `wells` |
| `pie_breakdown` | 投资/成本构成 | `labels`, `values` |

## 四、simkit 仿真图型

方案里必须有"软件模拟/数值计算"类图，不能只有折线柱状图。`simkit.py` 提供：

| 类型 | 用途 | 关键参数 |
|---|---|---|
| `reservoir_model_3d` | 三维地质模型（顶面+侧剖面 block） | `wells` |
| `property_section` | 属性剖面、断层、井 | `layers`, `faults`, `wells` |
| `pressure_field` | 压力场 + 流线（类 CMG） | `wells` |
| `saturation_field` | 含气饱和度/驱替前缘 | `wells` |
| `dfn` | 离散裂缝网络 + 玫瑰图 | `n` |
| `fracture_geometry` | 分段酸压裂缝宽度/铺砂场（类 Meyer） | `stages`, `half_len`, `height` |
| `fracture_3d` | 三维裂缝面 | `stages` |
| `stress_borehole` | 井周应力场（Kirsch 解） | `shmax`, `shmin`, `pw` |
| `microseismic` | 微地震事件云 | `events` |
| `history_match` | 历史拟合四联图 | `years` |
| `flow_regime` | 多相流流型图 | `points` |
| `temperature_profile` | 井筒温度剖面 | `rates` |
| `response_surface` | 参数响应面 | 无 |
| `pvt_envelope` | 相包络线 | 无 |
| `network_pressure` | 管网压力分布 | `nodes`, `pipes` |

仿真图必须在图注或表注中写“模拟结果示意”；有 Petrel/CMG/Meyer 原始导出图时，优先用真实导图替换，并保留软件名称、版本与关键参数。

需要 figkit/simkit 未覆盖的图（地震剖面、压裂裂缝网格等），直接用 matplotlib 生成 PNG，在蓝图里用 `path` 引用，并遵守同一套字号、配色、白色背景。

## 五、按章节的图型配置（综合组）

| 章节 | 必配图型 | 数量 |
|---|---|---|
| 总论 | flowchart、核心指标 bar/radar | 3–5 |
| 油气藏 | 柱状图、孔渗交会、相渗、构造/属性/裂缝模型、历史拟合、井网、敏感性、产量预测、剩余气 | 30–40 |
| 钻完井 | 三压力、井身结构、轨迹二/三视图、防碰、钻具、摩阻扭矩、密度窗口、固井、井口装置、甘特图 | 25–32 |
| 采油气 | 完井管柱、射孔敏感性、裂缝形态、导流能力、节点分析、临界携液、井筒压力温度、水合物包络线 | 20–28 |
| 地面 | 管网拓扑、水力热力沿线、站场流程、处理厂平面、脱硫/脱水流程、污水流程、自控架构、总平面 | 15–20 |
| HSE/经济 | 风险矩阵、现金流、敏感性、盈亏平衡、投资构成 | 5–8 |

## 六、按章节的图型配置（单项组）

- 油气藏单项 25–35 幅；钻完井单项 22–30 幅；采油气单项 20–28 幅；地面单项 18–25 幅。
- 单项组第一幅图应是"输入—输出边界图"，最后一幅图应是"推荐方案实施图"或"投资构成图"。

## 七、常见错误

- 图题写成"图1 井网"（缺章号），或全章从 1 重新编号。
- 一张图里塞 6 条曲线、字号 6 pt，打印后不可读；应拆图或改表格。
- 用 Excel 默认样式直接截图：彩底、粗边框、图例压线。
- 示意图没有参数：井网图不标井距，井身结构图不标套管尺寸和下深。
- 图与正文结论矛盾：图上最优 1000 m，正文写 1200 m。
