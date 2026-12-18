# 报关单

**主进程 v1.0.1** · 修订于 2026-12-18 23:42（北京时间）

[查看主进程和用法](主进程.md) · [打开主进程 Skill](customs-workflow/SKILL.md) · [查看 GitHub 全部提交](https://github.com/fangjoto/AMZ-TT/commits/main/报关单)

向 AI 提供这组技能文件，或在支持技能的环境中安装本目录的 4 个技能。可以直接说「按报关单主进程处理这批资料，复核后列出差异和待补项」。也可以单独制表、算运费或提取 PDF。

## 各技能的更新时间

下表记录 v1.0.1 整理时的时间，均为北京时间。点击「历史」可以查看对应技能的每次提交。点击一条提交的标题，就能看到具体改了哪些行。

| 技能 | 本版收录的最近改动 | 查看改动 |
| --- | --- | --- |
| [报关单主进程](customs-workflow/SKILL.md) | 2026-12-18 23:42 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/报关单/customs-workflow) |
| [发货单整理与报关汇总](shipment-customs-workbook/SKILL.md) | 2026-12-08 22:03 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/报关单/shipment-customs-workbook) |
| [国际段运费计算](customs-freight-calculation/SKILL.md) | 2026-12-08 22:07 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/报关单/customs-freight-calculation) |
| [报关单与放行通知书提取](customs-declaration-extraction/SKILL.md) | 2026-12-08 22:07 | [历史](https://github.com/fangjoto/AMZ-TT/commits/main/报关单/customs-declaration-extraction) |

## 更新记录

### 2026-12-18 23:42 · 主进程 v1.0.1

- 使用说明和示例改为通用 AI 表述，并说明如何直接提供技能文件。三个报关子技能及计算口径不变。

### 2026-12-18 22:55 · 主进程 v1.0.0

- 新增统一入口，按用户要求和已有资料选择三个报关技能。支持单项办理、多项复核和分次补录。
- 合并报关时按独立运单计费，同一票对应多个商品时只计一次。无法匹配的资料单列，缺价的运单不计入可核算小计。
- 新增本页和[使用示例](主进程.md)。沿用三个原技能的业务规则和计算公式。

### 2026-12-08 · 目录整理

- 22:07　将报关单提取和运费计算移入「报关单」目录。[查看提交 a5f112f](https://github.com/fangjoto/AMZ-TT/commit/a5f112f4b0356855b9148e05de39baa6595ff6c2)
- 22:03　将发货单整理与报关汇总移入本目录。[查看提交 922ad77](https://github.com/fangjoto/AMZ-TT/commit/922ad7721dede7e4cc76150763e33bf69e8705bf)

## 以后怎么更新

GitHub 会自动记录提交时间、提交人和文件差异。上面的中文说明随版本手动维护。修改技能时，在顶部补一条北京时间、涉及技能、改动内容和对结果的影响，同时更新表中对应时间。主进程规则变更时，一并更新其 `SKILL.md` 中的 `version` 和 `updated_at`。

本机安装的是副本。仓库更新后，可以说「对比 GitHub 的 fangjoto/AMZ-TT 报关单目录和本机四个技能，列出差异并同步，保留有冲突的本机改动」。
