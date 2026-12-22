# 主进程与文件

## 整套项目入口

命令中的 scripts 指 Skill 的脚本目录，实际执行时使用绝对路径。项目放在当前工作区。先建项目，再由当前助手按顺序完成分析、写作、核对和打包。

```text
python scripts/main.py start 任务表.xlsx 关键词表.xlsx 产品表.xlsx --project work/item
python scripts/main.py plan --project work/item
python scripts/main.py finish --project work/item --summary work/item/analysis.md
```

1. start 要求新路径。读取 input/state.json、prepared.json 和各表，检查 runs/001 的初排结果。根目录已有 drafts.json 工作稿，按下文「写作与数据交接」填写，保留 input 下的原始快照。项目内的 project.json 记录源文件位置。源文件或词库改变时在新目录重新接收并对照复核原稿。
2. 录入标题、尺寸、词形组等后执行 plan。查看本轮的 highlights.json 和 combinations.json，选好亮点后完成其余文案与分析摘要。仅重跑终检时可跳过 plan。plan 与 finish 均可用 --drafts 另选现有草稿，不会改写项目工作稿。
3. finish 按草稿重算，不复用旧候选。--summary 可选，仅传已审阅、可交付的 UTF-8 文本或 Markdown。每轮结果保存在 runs 下的新编号目录。检查当前轮次的 state.json 和审计明细。状态码 1 表示文案或结构未通过，2 表示输入或路径错误。修正后重跑，禁止用旧轮次充当新结果。
4. 通过机械检查才生成 delivery.zip，包含 Listing.html、listing.csv、drafts.txt、有词库时的 coverage.csv 和指定的摘要。HTML 和 CSV 含商品与关键词数据，交付前检查范围。不要外发工作目录或把项目放入公开源码仓库。

## 分步命令与旧项目

以下为独立调用 scripts/run.py 的方法。已用 main.py 创建项目时，无需再次 prepare、复制模板或另跑 finalize。

## 资料接收

```text
python scripts/run.py prepare 任务表.xlsx 关键词表.xlsx 产品表.xlsx --out work/amazon-listing/项目名/v1
```

可传多份 XLSX、XLSM 或 UTF-8 CSV。不要传空白模板。脚本根据表头识别角色，按顺序给文件编号（从 0 开始），保留重复表头与行号。输出 prepared.json、sheets.json、variants.json、draft-template.json 和 state.json。检查 issues、各表数量、隐藏行和未识别字段。发现漏识别时按 [接收规则](intake.md) 从原表补足工作副本并注明更正来源。若只有对话资料，按上述规则手工归一化，可直接用单项模块，不要求补交文件。

## 规划亮点

复制本次生成的 draft-template.json 为工作区 drafts.json。写好标题、确认尺寸及必要的未收录补判后执行：

```text
python scripts/run.py plan work/项目/input/prepared.json --drafts work/项目/drafts.json --out work/项目/plan
```

省略 --drafts 时先以空标题计算。结果 combinations.json 逐条给出关键词和对应词根 ID，highlights.json 保留各子体的尺寸、锚点、四组候选、评分及选定文案。按 [尺寸与亮点](highlights.md) 复核并选择。只做亮点可在此交付。整套运行 finalize 时按最新标题和参数重算，不依赖旧缓存。旧版本的 prepared.json 须从原表重新 prepare。

## 写作与数据交接

当前助手完成分析、十行提纲、选词和实际文案，保留书面分析依据。把 draft-template.json 复制为 drafts.json，填写全部必要字段。可以批量编排确定性重复内容，但不同材质、数量与规格须分别复核。不要把本说明或样例写进结果。

- shared 中放真实共用的 highlights、points（10 个带表情的完整字符串）、pick（按重要性选择五个 1 至 10 的不重复编号）、qas（10 组 question、answer、status、source、note）、scenarios（5 组 title、text）、must。不同子体可在各自对象里用同名字段完整覆盖。
- must 中的每条为 {"fact":"已确认限制的含义","points":"十点中的原文片段","description":"长描述中的原文片段"}。填写实际逐字摘录，保留否定词。源码核对出现位置，助手核查语义、遗漏和矛盾。无要求时留空。
- variants 按模板保留 variant_id、parent_sku 和 msku，每个子体填写 title、description。无变体资料时 single 只作内部标识，不能冒充真实 SKU。不得从旧款补入品牌。
- 以 [原始分级](keyword-authority.md) 管理 policy 和子体层的 review、conflicts、families。不要填写二次准入白名单。已标级词自动参与。按需给每个子体填 dimension、size_position、anchors、highlight_mode。亮点使用自动生成模式时让 highlights 为空。
- 将任务表自由文本里识别的禁词放入 policy.forbidden 数组，品牌放入 brands，额外重点短语放入 priority。limit 为 ST 字符上限。不要把所有英文都当关键词，不要忽略未被脚本自动抽取的限制。
- 仅在用户已明确确认词库命中的是当前子体准确色名并同意按该色名使用时，可以在该子体对象内填写 confirmed_color_source，写明原始确认来源。仅允许与表中颜色轴一致的完整属性原文出现在该子体标题和描述中，由 color_records 留痕。项目额外禁词、竞品品牌和 ST 不豁免。不得自行填写理由来绕过限制。
- 关键词复查在内部保存每个原词及词根的字段、精确出现、同根变化、语义适配或排除理由。audit.json 中 coverage 单列 P0、指定和 priority 短语。primary_count 只统计当前选用的正文，不能把选中五点再算一次。

## 终检

```text
python scripts/run.py finalize work/amazon-listing/项目名/v1/prepared.json work/amazon-listing/项目名/v1/drafts.json --out work/amazon-listing/项目名/检查1
```

- 状态 0 表示机械流程完成，仍需检查 warnings、未映射信息和全部文案语义。状态 1 表示有格式或结构问题，查看 audit.json、state.json 和 drafts.txt。状态 2 表示输入或路径错误。不得覆盖原文件，修复后使用新的结果目录。核对全部父体SKU 和 MSKU，包括多父体。只把最终确认的文案、统计摘要、CSV 或用户指定格式放到 outputs 下的新目录。审核失败时也应交付可用部分并列出缺口。
- 自动输出的 coverage.csv 保留原等级、词频占比、语境、各分区连续命中、亮点和前台的四种状态、词根缺口、AI 补判标记和 ST 处理依据。正式正文合计只叠加主标题、亮点、优选五点和长描述。源词库为空时不生成该表。audit.json 中 missing_primary 为未完整命中的一级关键词。检查并补齐合理可用的原型，无法安排则说明具体原因。
- drafts.txt 保留逐条中间文案和问答状态。listing.csv 为运营对照表，前两列固定父体SKU、MSKU，另含选用正文、搜索词和十条选稿，不是官方上传模板。CSV 为防止表格误执行表达式会对以 =、+、@、- 开头的单元格加文本保护符，原始编码以 JSON 为准。复制到其他格式时仍须保留原始编码。
- 正文里未验证的性能、绝对化或时效表述、竞争攻击、跨变体错误须人工纠正。某条 QA 标记 inferred 或 unconfirmed 不阻塞生成 ST。保存输入版本、事实来源、用户更正、处理范围、输出路径与审阅状态，未核实内容不可宣称已通过。
- 只做 ST 见 [单项输入](st.md)。只做变体可用 python scripts/normalize_variants.py 输入.json variants.json，位置表样式见 [变体模板](../assets/variant-input-template.json)。仅做单字段时应用相同规则，不调用要求整套成稿的 finalize。
- 机械检查通过后，Listing.html 可离线切换 MSKU、编辑字段、选择亮点和五点、调整尺寸位置、实时查看覆盖与一级缺口、重算 ST、导出 CSV 和保存独立 HTML。人工分级只读。候选来自生成时的输入。前台变动后重新计算 ST，切换尺寸前核对标题空间。改稿后需要完整禁词和结构复核时，以更新后的 drafts.json 运行 finalize。不会自动上传。
- 开发者回归测试从技能根运行 python -B -m unittest discover -s tests，测试不用客户文件。
