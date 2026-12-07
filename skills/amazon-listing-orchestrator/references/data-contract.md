# 数据契约 v0.1

首次真实数据到达后扩展字段别名，不强制用户重排原表。所有结构化输出均可用 JSON，分析性表格也可用 Markdown。保留原文字段，不将清洗值覆盖原始值。

## 共享对象

- project: project_id, marketplace, category, language, sku, brand, tone, forbidden_claims。
- source: source_id, file, sheet, row 或 URL, collected_at, version；不明字段为 null。
- fact: fact_id, attribute, value, unit, variant, source_id, status（confirmed/unverified/conflict）, limitations。confirmed 表示有用户明确确认或可追溯本品资料，非助手推断。
- keyword: keyword_id, raw, normalized, kind（phrase/root）, source_id, locale, volume, period, relevance, intent, risk, priority, rationale。
- competitor: competitor_id, asin, marketplace, variant, source_id, bullets（原文）, title, description。缺失不补造。
- ads: term, term_type（search_term/targeting_keyword/unknown）, product_id, period, attribution_window, currency, impressions, clicks, spend, orders, sales, source_id。
- insight: insight_id, category, competitor_ids, evidence, mention_count, product_count, denominator, pain_point, persona, confidence, mapped_fact_ids。
- placement: keyword_id, target_field, target_item, reason, fact_ids。

## 生成与校验对象 draft.json

必需键 bullets、description、customer_content、qas；均为实际待交付文本，不含 Markdown 标记和外部编号。

- bullets: 10 个 {emoji, heading, body, fact_ids, keyword_ids}。最终渲染恒为 emoji + "【" + heading + "】" + body；heading 内无空格，各段相接无空格，正文保留英语空格。
- description: 单段字符串。
- description_fact_ids: 长描述涉及的 fact_id 数组。
- customer_content: 5 个 {kind, emoji, title, body, source_ids, fact_ids}。装饰标题恒为 emoji + "【" + title + "】"，最多 50 字符；内部 kind 为 real_feedback_summary 或 internal_scenario。客户可见用途标签分别固定为 Source based summary 或 Internal scenario，禁止将内部字段名直接渲染成文案。前者是内部研究摘要，后者是内部营销场景文案，两者均不是待发布买家评价。
- qas: 10 个 {question, answer, fact_ids, gap}。gap 说明比 Listing 多解决了什么疑问。
- roots: 可选 [{term, exclusion_reason}]，含词根分表全部去重后的原词；不接受空词。

事实/来源 ID 必须在项目记录中存在。使用者可补充字段，但不得改变上述计数字段的含义。

## 计数与覆盖

按 Python len 的 Unicode 码点计数，包含空格、标题、分隔符和标点，不含外部列表编号。正文不使用换行或 Markdown 加粗；有标题的描述使用 emoji，装饰后的标题和整点均按实际渲染文本计数。适用 ../amazon-sensitive-language/references/output-policy.md 的当前格式（相对于主控技能目录）；缺 emoji 属于格式错误。

词根覆盖只统计这 10 点与长描述，FAQ/内部文案单列，不用于冒充 Listing 埋词完成。大小写、Unicode NFKC 与连续空白归一化可用于匹配，但不得改写展示文本或字符计数。拉丁词使用词边界，词形变化/语义覆盖单独人工记录；中日韩无空格语言的自动子串匹配只作候选，须人工核对。

输出精确命中位置、仅词形/语义覆盖、未埋原因。总覆盖率与适用词覆盖率均注明分母；不能删除未埋词来提升覆盖率。覆盖只是本地文本统计，不等于 Amazon 已索引。
