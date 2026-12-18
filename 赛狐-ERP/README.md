# 赛狐 ERP 选品

**主进程 v1.0.1** · 修订于 2026-12-18 23:42（北京时间）

[使用方法与示例](主进程.md) · [主进程执行规则](erp-data-selection/SKILL.md) · [GitHub 全部提交](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP)

向 AI 提供这组技能文件，或在支持技能的环境中安装本目录的 7 个技能。赛狐 ERP 选品主进程负责协调六个环节，各环节也可以单独使用。

> 按赛狐 ERP 选品主进程分析美国站近期经营表现，先给我可复制的新品方向和理由，等我确认目标数量后再分配名额。

## 各技能的更新时间

下表是 v1.0.1 整理时的记录，时间均为北京时间。点击「历史」查看每个目录的提交，再点提交标题查看具体修改。业务分析采用的销售期间、库存快照和取数时间会在分析结果中另行注明。

| 技能 | 本版收录的最近改动 | 查看改动 |
| --- | --- | --- |
| [选品主进程](erp-data-selection/SKILL.md) | 2026-12-18 23:42 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-data-selection) |
| [数据接收](erp-data-intake/SKILL.md) | 2026-12-08 21:26 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-data-intake) |
| [SKU 经营分析](erp-sku-performance/SKILL.md) | 2026-12-08 21:59 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-sku-performance) |
| [选品排除与状态](erp-selection-filter/SKILL.md) | 2026-12-08 21:59 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-selection-filter) |
| [标题与西柚关键词](erp-keyword-research/SKILL.md) | 2026-12-08 21:59 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-keyword-research) |
| [新品优先级规划](erp-selection-priority/SKILL.md) | 2026-12-08 21:59 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-selection-priority) |
| [选品数据库](erp-selection-database/SKILL.md) | 2026-12-08 21:22 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/赛狐-ERP/erp-selection-database) |

## 更新记录

### 2026-12-18 23:42 · 主进程 v1.0.1

- 使用说明和示例改为通用 AI 表述，补充直接提供技能文件和导出表的用法。六个子技能及项目排除规则不变。

### 2026-12-18 23:23 · 主进程 v1.0.0

- 将已有的 `erp-data-selection` 标为「赛狐 ERP 选品主进程」，保留原调用名称和六个子技能。新增可查询的版本号和修订时间。
- 明确新项目与续做项目的区别。可按需单独分析、补查关键词或更新已有选品表，保留用户填写的候选商品和供应商信息。
- 增加[主进程说明](主进程.md)、各技能的更新时间及历史链接。六个子技能的业务规则和[共享数据契约](erp-data-selection/references/data-contract.md)保持原样。

### 2026-12-08 · 目录整理

- 21:59　迁入经营分析、选品排除、关键词研究、优先级规划，以及主进程的界面配置和共享数据契约。[查看提交 a083c61](https://github.com/fangjoto/AMZ-TT/commit/a083c61deac98990b9abf4ec2f0b886862afbeb9)
- 21:27　迁入 ERP 数据选品主流程。[查看提交 06cc736](https://github.com/fangjoto/AMZ-TT/commit/06cc736a6afcc725753b6b2f298b2f9b982bb44b)
- 21:26　迁入 ERP 数据接收。[查看提交 39e1da7](https://github.com/fangjoto/AMZ-TT/commit/39e1da7ad4a013ef8f39f2904ae493602efb46bd)
- 21:22　迁入选品数据库。[查看提交 47a2039](https://github.com/fangjoto/AMZ-TT/commit/47a2039859e2b8b591aa57f92c5df44a3dbdcdbe)

## 以后怎么更新

GitHub 自动保存每次提交的时间、提交人和文件差异。中文记录按版本维护。修改时在最新记录上方补充北京时间、涉及的技能、改动和影响，更新对应的表格行。主进程规则变化时，同时更新 `erp-data-selection/SKILL.md` 的 `version` 和 `updated_at`。

本机安装的是副本。需要更新时可以说「比较 GitHub 的 fangjoto/AMZ-TT 赛狐-ERP 目录与本机 7 个技能，同步新版本，保留有冲突的本机改动」。
