(function () {
  const palette = [
    "#ff7a18", "#2f6ea7", "#168275", "#6654a3", "#d85a5a", "#a66516",
    "#3d8f5f", "#7b6fd6", "#d79635", "#4a9bb8", "#b55b91", "#7f8b52"
  ];

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function parseSeries(el) {
    const raw = el.getAttribute("data-series");
    if (!raw || raw.includes("{{")) return [];
    try {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
      if (parsed && Array.isArray(parsed.items)) return parsed.items;
      if (parsed && parsed.label) return [parsed];
    } catch (error) {
      return [];
    }
    return [];
  }

  function parseJsonAttribute(el, name) {
    const raw = el.getAttribute(name);
    if (!raw || raw.includes("{{")) return null;
    try {
      return JSON.parse(raw);
    } catch (error) {
      return null;
    }
  }

  function valueOf(item) {
    if (typeof item === "number") return item;
    const value = Number(item && (item.value ?? item.y ?? item.score ?? item.count));
    return Number.isFinite(value) ? value : 0;
  }

  function labelOf(item, index) {
    if (typeof item === "number") return String(index + 1);
    return item.label || item.name || item.keyword || item.brand || item.asin || String(index + 1);
  }

  function displayOf(item) {
    if (typeof item === "number") return item.toLocaleString();
    return item.share || item.percent || item.display || item.valueLabel || item.valueText || valueOf(item).toLocaleString();
  }

  function formatNumber(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return escapeHtml(value);
    return number.toLocaleString();
  }

  function empty(el, fallback) {
    const message = el.getAttribute("data-empty") || fallback || "未采集可视化所需字段。";
    el.innerHTML = `<div class="empty-state">${escapeHtml(message)}</div>`;
  }

  function colorOf(item, index) {
    return item && item.color ? item.color : palette[index % palette.length];
  }

  function tooltipMarkup(title, lines) {
    const body = lines
      .filter((line) => line != null && line !== "")
      .map((line, index) => index === 0 ? `<span>${escapeHtml(line)}</span>` : `<small>${escapeHtml(line)}</small>`)
      .join("");
    return `<strong>${escapeHtml(title)}</strong>${body}`;
  }

  function pointFromEvent(event, fallbackTarget) {
    if (event && Number.isFinite(event.clientX) && Number.isFinite(event.clientY)) {
      return { x: event.clientX, y: event.clientY };
    }
    const rect = fallbackTarget.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  }

  function placeTooltip(tooltip, root, event, target) {
    const rect = root.getBoundingClientRect();
    const point = pointFromEvent(event, target || root);
    const minX = Math.min(92, Math.max(18, rect.width / 2));
    let x = point.x - rect.left;
    let y = point.y - rect.top;
    x = Math.max(minX, Math.min(rect.width - minX, x));
    y = Math.max(16, Math.min(rect.height - 16, y));
    const below = y < 92;
    tooltip.classList.toggle("below", below);
    tooltip.style.left = `${x}px`;
    tooltip.style.top = `${y}px`;
  }

  function bindFloatingTooltip(scope, selector, rootSelector, getMarkup) {
    scope.querySelectorAll(selector).forEach((target) => {
      if (target.dataset.tooltipBound === "true") return;
      target.dataset.tooltipBound = "true";
      const root = target.closest(rootSelector);
      const tooltip = root && root.querySelector(".chart-tooltip");
      if (!tooltip) return;
      const show = function (event) {
        tooltip.innerHTML = getMarkup(target);
        placeTooltip(tooltip, root, event, target);
        tooltip.setAttribute("aria-hidden", "false");
      };
      const move = function (event) {
        if (tooltip.getAttribute("aria-hidden") !== "true") {
          placeTooltip(tooltip, root, event, target);
        }
      };
      const hide = function () {
        tooltip.setAttribute("aria-hidden", "true");
      };
      target.addEventListener("mouseenter", show);
      target.addEventListener("pointerenter", show);
      target.addEventListener("focus", show);
      target.addEventListener("mousemove", show);
      target.addEventListener("pointermove", show);
      target.addEventListener("mouseleave", hide);
      target.addEventListener("pointerleave", hide);
      target.addEventListener("blur", hide);
    });
  }

  function renderBar(el, series) {
    if (!series.length) return empty(el, "未采集排名字段。");
    const max = Math.max(...series.map(valueOf), 1);
    const rows = series.map((item, index) => {
      const value = valueOf(item);
      const width = Math.max(3, Math.min(100, (value / max) * 100));
      const muted = item && item.muted ? " muted" : "";
      const color = colorOf(item, index);
      const denominator = item.denominator_label || item.denominator || item.shareBase || "";
      const note = denominator ? `占${denominator} ${displayOf(item)}` : (item.note || item.detail || item.source || "");
      const raw = item.raw_display || item.rawDisplay || item.display || formatNumber(value);
      return `
        <div class="bar-row chart-hover-row${muted}" tabindex="0" role="listitem"
          data-label="${escapeHtml(labelOf(item, index))}"
          data-value="${escapeHtml(displayOf(item))}"
          data-note="${escapeHtml(note)}"
          data-raw="${escapeHtml(raw)}"
          data-denominator="${escapeHtml(denominator)}">
          <div class="bar-label">${escapeHtml(labelOf(item, index))}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${width}%;background:${color}"></div></div>
          <div class="bar-value">${escapeHtml(displayOf(item))}</div>
        </div>
      `;
    }).join("");
    el.innerHTML = `<div class="bar-chart-wrap"><div class="bar-chart" role="list">${rows}</div><div class="chart-tooltip" role="status" aria-hidden="true"></div></div>`;
  }

  function polarToCartesian(cx, cy, radius, angle) {
    const radians = (angle - 90) * Math.PI / 180;
    return {
      x: cx + radius * Math.cos(radians),
      y: cy + radius * Math.sin(radians)
    };
  }

  function describeDonutSlice(cx, cy, outerRadius, innerRadius, startAngle, endAngle) {
    const outerStart = polarToCartesian(cx, cy, outerRadius, endAngle);
    const outerEnd = polarToCartesian(cx, cy, outerRadius, startAngle);
    const innerStart = polarToCartesian(cx, cy, innerRadius, startAngle);
    const innerEnd = polarToCartesian(cx, cy, innerRadius, endAngle);
    const largeArc = endAngle - startAngle <= 180 ? "0" : "1";
    return [
      "M", outerStart.x, outerStart.y,
      "A", outerRadius, outerRadius, 0, largeArc, 0, outerEnd.x, outerEnd.y,
      "L", innerStart.x, innerStart.y,
      "A", innerRadius, innerRadius, 0, largeArc, 1, innerEnd.x, innerEnd.y,
      "Z"
    ].join(" ");
  }

  function renderDonut(el, series) {
    const data = series.filter((item) => valueOf(item) > 0);
    if (!data.length) return empty(el, "缺少占比字段。");
    const total = data.reduce((sum, item) => sum + valueOf(item), 0);
    let cursor = 0;
    const slices = data.map((item, index) => {
      const start = cursor * 360;
      cursor += valueOf(item) / total;
      const end = cursor * 360;
      const pct = `${((valueOf(item) / total) * 100).toFixed(1)}%`;
      const color = colorOf(item, index);
      const note = item.note || item.detail || "";
      const denominator = item.denominator_label || item.denominator || "当前图表分母";
      return `
        <path class="donut-slice" d="${describeDonutSlice(60, 60, 52, 31, start, end)}"
          fill="${color}"
          data-label="${escapeHtml(labelOf(item, index))}"
          data-value="${escapeHtml(item.share || item.percent || pct)}"
          data-detail="${escapeHtml(`占${denominator}`)}"
          data-note="${escapeHtml(note)}"></path>
      `;
    }).join("");
    const legend = data.map((item, index) => {
      const pct = `${((valueOf(item) / total) * 100).toFixed(1)}%`;
      const color = colorOf(item, index);
      return `
        <button class="legend-item donut-legend" type="button"
          data-label="${escapeHtml(labelOf(item, index))}"
          data-value="${escapeHtml(item.share || item.percent || pct)}"
          data-detail="${escapeHtml(`占${item.denominator_label || item.denominator || "当前图表分母"}`)}"
          data-note="${escapeHtml(item.note || item.detail || "")}">
            <span class="legend-swatch" style="background:${color}"></span>
            <span class="legend-copy">
              <span class="legend-label">${escapeHtml(labelOf(item, index))}</span>
            <strong class="legend-value">${escapeHtml(item.share || item.percent || pct)}</strong>
            <small>占${escapeHtml(item.denominator_label || item.denominator || "当前图表分母")}</small>
          </span>
        </button>
      `;
    }).join("");
    el.innerHTML = `
      <div class="donut-layout">
        <div class="donut-plot">
          <svg class="donut-svg" viewBox="0 0 120 120" role="img" aria-label="占比环形图">
            ${slices}
            <circle class="donut-hole" cx="60" cy="60" r="29"></circle>
            <text class="donut-total-label" x="60" y="58">Total</text>
            <text class="donut-total-value" x="60" y="72">${escapeHtml(formatNumber(total))}</text>
          </svg>
          <div class="chart-tooltip donut-tooltip" role="status" aria-hidden="true"></div>
        </div>
        <div class="legend">${legend}</div>
      </div>
    `;
  }

  function renderTree(el, series) {
    const roots = Array.isArray(series) ? series : [series];
    if (!roots.length) return empty(el, "缺少层级结构字段。");

    function node(item, depth, index) {
      if (!item) return "";
      const children = Array.isArray(item.children) ? item.children : [];
      const meta = item.meta || item.value || item.count || item.note || "";
      const title = escapeHtml(item.label || item.name || "未命名节点");
      const leafNumber = !children.length ? `<span class="tree-index">${index + 1}</span>` : "";
      const content = `
        <span class="tree-title">${leafNumber}<strong>${title}</strong></span>
        ${meta ? `<small>${escapeHtml(meta)}</small>` : ""}
      `;
      if (!children.length) {
        return `<li class="tree-item depth-${depth}"><div class="tree-node tree-leaf">${content}</div></li>`;
      }
      const open = item.open === false ? "" : " open";
      return `
        <li class="tree-item depth-${depth}">
          <details class="tree-branch"${open}>
            <summary class="tree-node tree-summary">${content}</summary>
            <ul>${children.map((child, childIndex) => node(child, depth + 1, childIndex)).join("")}</ul>
          </details>
        </li>
      `;
    }

    el.innerHTML = `<ul class="tree-list">${roots.map((item, index) => node(item, 0, index)).join("")}</ul>`;
  }

  function normalizePointValue(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return 50;
    if (number >= 0 && number <= 1) return number * 100;
    return Math.max(0, Math.min(100, number));
  }

  function renderMatrix(el, series) {
    if (!series.length) return empty(el, "缺少矩阵坐标字段。");
    const points = series.map((item, index) => {
      const x = normalizePointValue(item.x ?? item.opportunity ?? item.search ?? item.value);
      const y = normalizePointValue(item.y ?? item.risk ?? item.competition ?? item.score);
      const sizeValue = Number(item.size || item.volume || 18);
      const size = Math.max(14, Math.min(42, sizeValue));
      const labelX = Math.max(8, Math.min(78, x + (x > 68 ? -24 : 4)));
      const labelY = Math.max(10, Math.min(86, y + (y > 72 ? -15 : 5)));
      const detail = item.detail || item.display || item.valueLabel || item.valueText || "";
      const note = item.note || item.source || "";
      return `
        <button class="matrix-point" style="--x:${x}%;--y:${y}%;--size:${size}px;background:${colorOf(item, index)}"
          type="button"
          data-label="${escapeHtml(labelOf(item, index))}"
          data-value="${escapeHtml(detail)}"
          data-note="${escapeHtml(note)}"
          aria-label="${escapeHtml(`${labelOf(item, index)} ${detail}`)}"></button>
        <span class="matrix-label" style="--label-x:${labelX}%;--label-y:${labelY}%">${escapeHtml(labelOf(item, index))}</span>
      `;
    }).join("");
    el.innerHTML = `
      <div class="matrix" aria-label="机会矩阵">
        <span class="matrix-axis matrix-axis-x">机会强度</span>
        <span class="matrix-axis matrix-axis-y">竞争/风险</span>
        ${points}
        <div class="chart-tooltip matrix-tooltip" role="status" aria-hidden="true"></div>
      </div>
    `;
  }

  function renderTrendCombo(el, series) {
    const items = series
      .map((item, index) => ({
        label: labelOf(item, index),
        value: Number(item.value ?? item.searchVolume ?? item.search),
        rank: Number(item.rank ?? item.searchRank),
        cpc: Number(item.cpc ?? item.bid),
        note: item.note || ""
      }))
      .filter((item) => Number.isFinite(item.value));
    if (items.length < 2) return empty(el, "趋势点不足，无法绘制市场趋势。");
    const values = items.map((item) => item.value);
    const ranks = items.map((item) => item.rank).filter(Number.isFinite);
    const minValue = Math.min(...values);
    const maxValue = Math.max(...values);
    const valueSpan = maxValue - minValue || 1;
    const minRank = ranks.length ? Math.min(...ranks) : 0;
    const maxRank = ranks.length ? Math.max(...ranks) : 1;
    const rankSpan = maxRank - minRank || 1;
    const points = items.map((item, index) => {
      const x = items.length === 1 ? 50 : 6 + (index / (items.length - 1)) * 88;
      const y = 56 - ((item.value - minValue) / valueSpan) * 42;
      const rankY = Number.isFinite(item.rank) ? 56 - ((maxRank - item.rank) / rankSpan) * 42 : null;
      return { ...item, x, y, rankY };
    });
    const valuePath = points.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x.toFixed(2)} ${point.y.toFixed(2)}`).join(" ");
    const areaPath = `${valuePath} L ${points[points.length - 1].x.toFixed(2)} 58 L ${points[0].x.toFixed(2)} 58 Z`;
    const rankPoints = points.filter((point) => Number.isFinite(point.rankY));
    const rankPath = rankPoints.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x.toFixed(2)} ${point.rankY.toFixed(2)}`).join(" ");
    const dots = points.map((point) => `<circle class="trend-value-dot" cx="${point.x.toFixed(2)}" cy="${point.y.toFixed(2)}" r="1.05"></circle>`).join("");
    const rankDots = rankPoints.map((point) => `<circle class="trend-rank-dot" cx="${point.x.toFixed(2)}" cy="${point.rankY.toFixed(2)}" r="0.95"></circle>`).join("");
    const hotspots = points.map((point) => `
      <button class="trend-hotspot" style="--x:${point.x}%;--y:${point.y}%"
        type="button"
        data-label="${escapeHtml(point.label)}"
        data-value="${escapeHtml(formatNumber(point.value))}"
        data-rank="${escapeHtml(Number.isFinite(point.rank) ? formatNumber(point.rank) : "未返回")}"
        data-cpc="${escapeHtml(Number.isFinite(point.cpc) ? `$${point.cpc.toFixed(2)}` : "未返回")}"
        data-note="${escapeHtml(point.note)}"
        aria-label="${escapeHtml(`${point.label} 搜索量 ${formatNumber(point.value)} 排名 ${Number.isFinite(point.rank) ? formatNumber(point.rank) : "未返回"} CPC ${Number.isFinite(point.cpc) ? `$${point.cpc.toFixed(2)}` : "未返回"} ${point.note}`)}"></button>
    `).join("");
    const tickIndexes = Array.from(new Set([0, Math.floor((points.length - 1) / 4), Math.floor((points.length - 1) / 2), Math.floor((points.length - 1) * 3 / 4), points.length - 1]));
    const ticks = tickIndexes.map((index) => `<span style="left:${points[index].x}%">${escapeHtml(points[index].label)}</span>`).join("");
    const yTicks = [
      { label: formatNumber(maxValue), top: 14 },
      { label: formatNumber(Math.round((maxValue + minValue) / 2)), top: 35 },
      { label: formatNumber(minValue), top: 56 }
    ].map((tick) => `<span style="top:${tick.top}%">${escapeHtml(tick.label)}</span>`).join("");
    const high = points.reduce((best, item) => (item.value > best.value ? item : best), points[0]);
    const low = points.reduce((best, item) => (item.value < best.value ? item : best), points[0]);
    el.innerHTML = `
      <div class="trend-combo">
        <div class="trend-legend">
          <span><i class="legend-line search"></i>搜索量</span>
          <span><i class="legend-line rank"></i>搜索排名/ABA近似</span>
          <span>Hover 显示月份、搜索量、排名、CPC</span>
        </div>
        <div class="trend-y-axis">${yTicks}</div>
        <svg viewBox="0 0 100 64" role="img" aria-label="关键词搜索趋势">
          <path class="trend-grid" d="M6 14 H94 M6 28 H94 M6 42 H94 M6 56 H94"></path>
          <path class="trend-area" d="${areaPath}"></path>
          <path class="trend-search-line" d="${valuePath}"></path>
          ${rankPath ? `<path class="trend-rank-line" d="${rankPath}"></path>` : ""}
          ${dots}
          ${rankDots}
        </svg>
        <div class="trend-axis">${ticks}</div>
        <div class="trend-points">${hotspots}</div>
        <div class="chart-tooltip trend-tooltip" role="status" aria-hidden="true"></div>
        <div class="sparkline-summary">
          <span>搜索量高点：${escapeHtml(high.label)} / ${escapeHtml(formatNumber(high.value))}</span>
          <span>搜索量低点：${escapeHtml(low.label)} / ${escapeHtml(formatNumber(low.value))}</span>
        </div>
      </div>
    `;
  }

  function renderSparkline(el, series) {
    const sourceLabel = el.dataset.source || el.dataset.sourceLabel || "来源见图表/表格";
    const seriesLabel = el.dataset.seriesLabel || el.dataset.title || "月度趋势";
    const items = series
      .map((item, index) => ({
        label: labelOf(item, index),
        value: valueOf(item),
        display: displayOf(item),
        note: typeof item === "number" ? "" : (item.note || item.insight || item.comment || "")
      }))
      .filter((item) => Number.isFinite(item.value));
    const values = items.map((item) => item.value);
    if (items.length < 2) return empty(el, "趋势点不足，无法绘制趋势。");
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const points = items.map((item, index) => {
      const x = items.length === 1 ? 50 : 6 + (index / (items.length - 1)) * 88;
      const y = 52 - ((item.value - min) / span) * 42;
      const previous = index > 0 ? items[index - 1].value : null;
      const change = previous ? `环比 ${((item.value - previous) / previous * 100).toFixed(1)}%` : "基期";
      return { ...item, x, y, change };
    });
    const path = points.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x.toFixed(2)} ${point.y.toFixed(2)}`).join(" ");
    const areaPath = `${path} L ${points[points.length - 1].x.toFixed(2)} 56 L ${points[0].x.toFixed(2)} 56 Z`;
    const circles = points.map((point) => `
      <button class="sparkline-hotspot" style="--x:${point.x}%;--y:${point.y}%"
        type="button"
        data-label="${escapeHtml(point.label)}"
        data-value="${escapeHtml(point.display || formatNumber(point.value))}"
        data-change="${escapeHtml(point.change)}"
        data-series="${escapeHtml(seriesLabel)}"
        data-source="${escapeHtml(sourceLabel)}"
        data-note="${escapeHtml(point.note)}"
        aria-label="${escapeHtml(`${point.label} ${point.display || formatNumber(point.value)} ${point.note}`)}">
      </button>
    `).join("");
    const dots = points.map((point) => `<circle cx="${point.x.toFixed(2)}" cy="${point.y.toFixed(2)}" r="1.3"></circle>`).join("");
    const tickIndexes = Array.from(new Set([0, Math.floor((points.length - 1) / 2), points.length - 1]));
    const ticks = tickIndexes.map((index) => {
      const point = points[index];
      return `<span style="left:${point.x}%">${escapeHtml(point.label)}</span>`;
    }).join("");
    const high = points.reduce((best, item) => (item.value > best.value ? item : best), points[0]);
    const low = points.reduce((best, item) => (item.value < best.value ? item : best), points[0]);
    el.innerHTML = `
      <div class="sparkline">
        <svg viewBox="0 0 100 60" role="img" aria-label="趋势图">
          <path class="sparkline-area" d="${areaPath}"></path>
          <path d="${path}"></path>
          ${dots}
        </svg>
        <div class="sparkline-axis">${ticks}</div>
        <div class="sparkline-points">${circles}</div>
        <div class="chart-tooltip" role="status" aria-hidden="true"></div>
        <div class="sparkline-summary">
          <span>高点：${escapeHtml(high.label)} / ${escapeHtml(high.display || formatNumber(high.value))}</span>
          <span>低点：${escapeHtml(low.label)} / ${escapeHtml(low.display || formatNumber(low.value))}</span>
        </div>
        <div class="trend-readout" aria-live="polite">
          <b>${escapeHtml(seriesLabel)}</b>
          <span>点击或悬停月份点查看具体数据</span>
          <small>来源：${escapeHtml(sourceLabel)}</small>
        </div>
      </div>
    `;
  }

  function renderWordCloud(el, series) {
    const data = series
      .map((item, index) => ({
        label: labelOf(item, index),
        value: valueOf(item),
        display: displayOf(item),
        raw: item.raw_display || item.rawDisplay || item.count_display || formatNumber(valueOf(item)),
        share: item.share || item.percent || item.share_display || item.display || displayOf(item),
        denominator: item.denominator_label || item.denominator || item.shareBase || "当前词频分母",
        theme: item.theme_hint || item.theme || item.group || item.sentiment || item.type || "未归类高频词",
        sentiment: item.sentiment || item.type || "neutral",
        note: item.note || item.detail || ""
      }))
      .filter((item) => item.value > 0);
    if (!data.length) return empty(el, "未采集可用于词频分析的 Review 词项。");
    const values = data.map((item) => item.value);
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const tokens = data.map((item, index) => {
      const weight = (item.value - min) / span;
      const size = 13 + weight * 21;
      const active = index === 0 ? " active" : "";
      return `
        <button class="word-token ${escapeHtml(item.sentiment)}${active}" type="button"
          style="--word-size:${size.toFixed(1)}px;--word-delay:${((index % 7) * 0.16).toFixed(2)}s"
          data-label="${escapeHtml(item.label)}"
          data-value="${escapeHtml(item.share)}"
          data-count="${escapeHtml(item.raw)}"
          data-share="${escapeHtml(item.share)}"
          data-denominator="${escapeHtml(item.denominator)}"
          data-theme="${escapeHtml(item.theme)}"
          data-note="${escapeHtml(item.note)}">
          <strong>${escapeHtml(item.label)}</strong>
          <span>${escapeHtml(item.share)}</span>
        </button>
      `;
    }).join("");
    const top = data.reduce((best, item) => item.value > best.value ? item : best, data[0]);
    el.innerHTML = `
      <div class="wordcloud-wrap">
        <div class="wordcloud-summary">
          <strong>最高频：${escapeHtml(top.label)}</strong>
          <span>${escapeHtml(top.raw)}；占${escapeHtml(top.denominator)} ${escapeHtml(top.share)}；完整版本需用原始 review 去重分词复核。</span>
        </div>
        <div class="wordcloud-readout" role="status">
          <strong>${escapeHtml(top.label)}</strong>
          <span>命中 ${escapeHtml(top.raw)}，占${escapeHtml(top.denominator)} ${escapeHtml(top.share)}</span>
          <small>归属建议：${escapeHtml(top.theme)}${top.note ? `；${escapeHtml(top.note)}` : ""}</small>
        </div>
        <div class="wordcloud" aria-label="评价词频">${tokens}</div>
        <div class="chart-tooltip" role="status" aria-hidden="true"></div>
      </div>
    `;
    bindWordCloudReadouts(el);
  }

  function renderWordBar(el, series) {
    const data = series
      .map((item, index) => ({
        label: labelOf(item, index),
        value: valueOf(item),
        raw: item.raw_display || item.rawDisplay || item.count_display || formatNumber(valueOf(item)),
        share: item.share || item.percent || item.share_display || item.display || displayOf(item),
        denominator: item.denominator_label || item.denominator || item.shareBase || "当前词频分母",
        theme: item.theme_hint || item.theme || item.group || "未归类高频词"
      }))
      .filter((item) => item.value > 0)
      .sort((left, right) => right.value - left.value)
      .slice(0, 5);
    if (!data.length) return empty(el, "未采集可用于Top5词频柱状图的字段。");
    const max = Math.max(...data.map((item) => item.value), 1);
    const axis = [
      ["100%", formatNumber(max)],
      ["50%", formatNumber(max / 2)],
      ["0", "0"]
    ].map(([label, value]) => `<span><b>${escapeHtml(label)}</b><small>${escapeHtml(value)}</small></span>`).join("");
    const bars = data.map((item, index) => {
      const height = Math.max(7, (item.value / max) * 100);
      return `
        <button class="wordbar-col" type="button"
          data-label="${escapeHtml(item.label)}"
          data-value="${escapeHtml(item.raw)}"
          data-share="${escapeHtml(item.share)}"
          data-denominator="${escapeHtml(item.denominator)}"
          data-theme="${escapeHtml(item.theme)}">
          <b>${escapeHtml(item.raw)}<small>${escapeHtml(item.share)}</small></b>
          <span class="wordbar-track"><i class="tone-${(index % 5) + 1}" style="height:${height.toFixed(1)}%"></i></span>
          <span class="wordbar-word">${escapeHtml(item.label)}</span>
          <em>${escapeHtml(item.theme)}</em>
        </button>
      `;
    }).join("");
    el.innerHTML = `<div class="wordbar-chart"><div class="wordbar-axis">${axis}</div><div class="wordbar-plot">${bars}</div><div class="chart-tooltip" role="status" aria-hidden="true"></div></div>`;
  }

  function renderPersona(el, series) {
    if (!series.length) return empty(el, "未采集可用于客户人群画像的场景、价格带或 VOC 字段。");
    const cards = series.map((item, index) => {
      const score = Math.max(0, Math.min(100, Number(item.score || item.value || 50)));
      return `
        <article class="persona-card" tabindex="0"
          data-label="${escapeHtml(labelOf(item, index))}"
          data-value="${escapeHtml(item.evidence || item.note || "")}"
          data-note="${escapeHtml("画像为定性推断，不输出无证据的人口统计精确值。")}">
          <div class="persona-card-head">
            <span>${String(index + 1).padStart(2, "0")}</span>
            <strong>${escapeHtml(labelOf(item, index))}</strong>
          </div>
          <div class="persona-score"><i style="width:${score}%"></i><b>${score}</b></div>
          <dl>
            <dt>人口统计属性</dt><dd>${escapeHtml(item.demographic || "缺少可靠字段，仅做定性判断。")}</dd>
            <dt>消费与购买力</dt><dd>${escapeHtml(item.purchasing || "缺少客单价或频次字段，需补抓。")}</dd>
            <dt>行为与心理特征</dt><dd>${escapeHtml(item.behavior || "缺少浏览/加购/退换货字段，需补抓。")}</dd>
          </dl>
          ${item.evidence ? `<p>${escapeHtml(item.evidence)}</p>` : ""}
        </article>
      `;
    }).join("");
    el.innerHTML = `
      <div class="persona-chart">
        <div class="persona-note">人群画像只基于评论场景、价格带、搜索词和痛点做归纳；性别、年龄、地域、职业、学历等字段缺失时不得硬编。</div>
        <div class="persona-grid">${cards}</div>
        <div class="chart-tooltip" role="status" aria-hidden="true"></div>
      </div>
    `;
  }

  function render(el) {
    const type = el.getAttribute("data-chart");
    const series = parseSeries(el);
    if (type === "bar") return renderBar(el, series);
    if (type === "donut") return renderDonut(el, series);
    if (type === "tree") return renderTree(el, series);
    if (type === "matrix") return renderMatrix(el, series);
    if (type === "sparkline") return renderSparkline(el, series);
    if (type === "trend-combo") return renderTrendCombo(el, series);
    if (type === "wordcloud") return renderWordCloud(el, series);
    if (type === "wordbar") return renderWordBar(el, series);
    if (type === "persona") return renderPersona(el, series);
  }

  function bindTooltips(scope = document) {
    bindFloatingTooltip(scope, ".chart-hover-row", ".bar-chart-wrap", (target) => {
      return tooltipMarkup(target.dataset.label, [target.dataset.value, target.dataset.note]);
    });
    bindFloatingTooltip(scope, ".donut-slice, .donut-legend", ".donut-layout", (target) => {
      return tooltipMarkup(target.dataset.label, [target.dataset.value, target.dataset.detail, target.dataset.note]);
    });
    bindFloatingTooltip(scope, ".sparkline-hotspot", ".sparkline", (target) => {
      return tooltipMarkup(target.dataset.label, [
        target.dataset.value,
        target.dataset.change,
        target.dataset.source,
        target.dataset.note
      ]);
    });
    bindFloatingTooltip(scope, ".matrix-point", ".matrix", (target) => {
      return tooltipMarkup(target.dataset.label, [target.dataset.value, target.dataset.note]);
    });
    bindFloatingTooltip(scope, ".trend-hotspot", ".trend-combo", (target) => {
      return tooltipMarkup(target.dataset.label, [
        `搜索量：${target.dataset.value}`,
        `搜索排名/ABA近似：${target.dataset.rank}`,
        `CPC：${target.dataset.cpc}`,
        target.dataset.note
      ]);
    });
    bindFloatingTooltip(scope, ".word-token", ".wordcloud-wrap", (target) => {
      return tooltipMarkup(target.dataset.label, [
        `命中：${target.dataset.count || target.dataset.value}`,
        `占${target.dataset.denominator || "当前分母"} ${target.dataset.share || target.dataset.value}`,
        `归属建议：${target.dataset.theme || "未归类高频词"}`,
        target.dataset.note
      ]);
    });
    bindFloatingTooltip(scope, ".wordbar-col", ".wordbar-chart", (target) => {
      return tooltipMarkup(target.dataset.label, [
        `出现次数：${target.dataset.value}`,
        `占${target.dataset.denominator || "当前分母"} ${target.dataset.share || ""}`,
        `分类：${target.dataset.theme || "未归类高频词"}`
      ]);
    });
    bindFloatingTooltip(scope, ".persona-card", ".persona-chart", (target) => {
      return tooltipMarkup(target.dataset.label, [target.dataset.value, target.dataset.note]);
    });
  }

  function bindWordCloudReadouts(scope = document) {
    scope.querySelectorAll(".word-token").forEach((target) => {
      if (target.dataset.wordReadoutBound === "true") return;
      target.dataset.wordReadoutBound = "true";
      const update = function () {
        const root = target.closest(".wordcloud-wrap");
        const readout = root && root.querySelector(".wordcloud-readout");
        if (!readout) return;
        root.querySelectorAll(".word-token.active").forEach((item) => item.classList.remove("active"));
        target.classList.add("active");
        readout.innerHTML = `
          <strong>${escapeHtml(target.dataset.label || "")}</strong>
          <span>命中 ${escapeHtml(target.dataset.count || target.dataset.value || "未返回")}，占${escapeHtml(target.dataset.denominator || "当前词频分母")} ${escapeHtml(target.dataset.share || target.dataset.value || "未返回")}</span>
          <small>归属建议：${escapeHtml(target.dataset.theme || "未归类高频词")}${target.dataset.note ? `；${escapeHtml(target.dataset.note)}` : ""}</small>
        `;
      };
      target.addEventListener("click", update);
      target.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          update();
        }
      });
    });
  }

  function bindTrendReadouts(scope = document) {
    scope.querySelectorAll(".sparkline-hotspot").forEach((target) => {
      if (target.dataset.trendReadoutBound === "true") return;
      target.dataset.trendReadoutBound = "true";
      const update = function () {
        const root = target.closest(".sparkline");
        const readout = root && root.querySelector(".trend-readout");
        if (!readout) return;
        root.querySelectorAll(".sparkline-hotspot.active").forEach((item) => item.classList.remove("active"));
        target.classList.add("active");
        readout.innerHTML = `
          <b>${escapeHtml(target.dataset.series || "月度趋势")} · ${escapeHtml(target.dataset.label || "")}</b>
          <span>当前值：${escapeHtml(target.dataset.value || "未返回")}；${escapeHtml(target.dataset.change || "环比未返回")}</span>
          <small>数据来源：${escapeHtml(target.dataset.source || "来源见图表/表格")}</small>
        `;
      };
      target.addEventListener("mouseenter", update);
      target.addEventListener("focus", update);
      target.addEventListener("click", update);
    });
  }

  function bindDragTables(scope = document) {
    scope.querySelectorAll(".table-wrap").forEach((wrap) => {
      if (!wrap.querySelector(".scroll-hint")) {
        const hint = document.createElement("div");
        hint.className = "scroll-hint";
        hint.textContent = wrap.dataset.scrollHint || "横向拖动查看更多";
        wrap.prepend(hint);
      }
      wrap.classList.add("drag-table");
      const refresh = () => {
        wrap.classList.toggle("is-scrollable", wrap.scrollWidth > wrap.clientWidth + 4);
      };
      refresh();
      window.addEventListener("resize", refresh);
      if (wrap.dataset.dragBound === "true") return;
      wrap.dataset.dragBound = "true";
      let dragging = false;
      let startX = 0;
      let startLeft = 0;
      wrap.addEventListener("pointerdown", (event) => {
        if (event.target.closest("a, button, summary, input, textarea, select")) return;
        if (wrap.scrollWidth <= wrap.clientWidth) return;
        dragging = true;
        startX = event.clientX;
        startLeft = wrap.scrollLeft;
        wrap.classList.add("is-dragging");
        wrap.setPointerCapture(event.pointerId);
      });
      wrap.addEventListener("pointermove", (event) => {
        if (!dragging) return;
        wrap.scrollLeft = startLeft - (event.clientX - startX);
        event.preventDefault();
      });
      const stop = (event) => {
        if (!dragging) return;
        dragging = false;
        wrap.classList.remove("is-dragging");
        try {
          wrap.releasePointerCapture(event.pointerId);
        } catch (error) {
          // Pointer may already be released by the browser.
        }
      };
      wrap.addEventListener("pointerup", stop);
      wrap.addEventListener("pointercancel", stop);
      wrap.addEventListener("mouseleave", () => {
        dragging = false;
        wrap.classList.remove("is-dragging");
      });
    });
  }

  function dynamicChartCard(config, fallbackTitle, extraClass) {
    const series = JSON.stringify(config.series || []);
    const note = config.note ? `<p>${escapeHtml(config.note)}</p>` : "";
    const chartType = config.type || "bar";
    const frameClass = chartType === "tree" ? " compact-chart tree-frame" : " compact-chart";
    return `
      <article class="chart-card dynamic-chart-card${extraClass || ""}">
        <h3>${escapeHtml(config.title || fallbackTitle || "指标图")}</h3>
        ${note}
        <div class="chart-frame${frameClass}" data-chart="${escapeHtml(chartType)}" data-series='${escapeHtml(series)}'></div>
      </article>
    `;
  }

  function renderDashboardSelection(board) {
    const target = board.querySelector("[data-dashboard-target]");
    if (!target) return;
    let selected = Array.from(board.querySelectorAll(".board-card[aria-pressed='true']"));
    if (!selected.length) {
      selected = Array.from(board.querySelectorAll(".board-card[data-default='true']")).slice(0, 2);
      selected.forEach((card) => card.setAttribute("aria-pressed", "true"));
    }
    selected = selected.slice(0, 3);
    const panels = selected.map((card) => {
      const config = parseJsonAttribute(card, "data-dashboard");
      if (!config) return "";
      return dynamicChartCard(config, card.querySelector("span")?.textContent || "指标图");
    }).join("");
    target.className = `overview-dynamic ${selected.length === 1 ? "single" : ""}`;
    target.innerHTML = panels || `<div class="empty-state">点击上方指标卡查看对应图表。</div>`;
    target.querySelectorAll("[data-chart]").forEach(render);
    bindTooltips(target);
  }

  function bindOverviewDashboards() {
    document.querySelectorAll(".overview-board").forEach((board) => {
      const cards = Array.from(board.querySelectorAll(".board-card[data-dashboard]"));
      if (!cards.length) return;
      cards.forEach((card) => {
        if (card.dataset.dashboardBound === "true") return;
        card.dataset.dashboardBound = "true";
        card.setAttribute("aria-pressed", card.getAttribute("aria-pressed") || "false");
        card.addEventListener("click", function () {
          const active = card.getAttribute("aria-pressed") === "true";
          card.setAttribute("aria-pressed", active ? "false" : "true");
          const selected = cards.filter((item) => item.getAttribute("aria-pressed") === "true");
          if (selected.length > 3) {
            selected[0].setAttribute("aria-pressed", "false");
          }
          renderDashboardSelection(board);
        });
      });
      renderDashboardSelection(board);
    });
  }

  function renderVocSelection(board) {
    const target = board.querySelector("[data-voc-target]");
    if (!target) return;
    const cards = Array.from(board.querySelectorAll(".voc-topic-card[data-voc]"));
    let selected = cards.filter((card) => card.getAttribute("aria-pressed") === "true");
    if (selected.length > 2) {
      selected.slice(0, selected.length - 2).forEach((card) => card.setAttribute("aria-pressed", "false"));
      selected = cards.filter((card) => card.getAttribute("aria-pressed") === "true");
    }
    const panels = selected.slice(0, 2).map((card) => {
      const config = parseJsonAttribute(card, "data-voc");
      if (!config) return "";
      const fallbackTitle = card.querySelector("strong")?.textContent || "VOC 图表";
      return dynamicChartCard(config, fallbackTitle, " voc-chart-card");
    }).join("");
    target.className = `voc-dynamic ${selected.length === 1 ? "single" : ""}`;
    target.innerHTML = panels || `
      <div class="empty-state voc-empty-state">
        <strong>点击左侧任意主题</strong>
        <span>右侧会生成 1 张对应图表；再点第二个主题会变成左右双图对比。</span>
      </div>
    `;
    target.querySelectorAll("[data-chart]").forEach(render);
    bindTooltips(target);
  }

  function bindVocBoards() {
    document.querySelectorAll(".voc-board").forEach((board) => {
      const cards = Array.from(board.querySelectorAll(".voc-topic-card[data-voc]"));
      if (!cards.length) return;
      cards.forEach((card) => {
        if (card.dataset.vocBound === "true") return;
        card.dataset.vocBound = "true";
        card.setAttribute("aria-pressed", card.getAttribute("aria-pressed") || "false");
        card.setAttribute("aria-expanded", card.getAttribute("aria-pressed") === "true" ? "true" : "false");
        card.addEventListener("click", function () {
          const active = card.getAttribute("aria-pressed") === "true";
          const nextState = active ? "false" : "true";
          card.setAttribute("aria-pressed", nextState);
          card.setAttribute("aria-expanded", nextState);
          const selected = cards.filter((item) => item.getAttribute("aria-pressed") === "true");
          if (selected.length > 2) {
            const firstOther = selected.find((item) => item !== card) || selected[0];
            firstOther.setAttribute("aria-pressed", "false");
            firstOther.setAttribute("aria-expanded", "false");
          }
          renderVocSelection(board);
        });
      });
      renderVocSelection(board);
    });
  }

  function bindCarousels() {
    document.querySelectorAll(".asin-carousel").forEach((carousel) => {
      const track = carousel.querySelector(".carousel-track");
      const prev = carousel.querySelector("[data-carousel='prev']");
      const next = carousel.querySelector("[data-carousel='next']");
      if (!track || !prev || !next || carousel.dataset.carouselBound === "true") return;
      carousel.dataset.carouselBound = "true";
      const scrollByCard = function (direction) {
        const card = track.querySelector(".asin-card");
        const amount = card ? card.getBoundingClientRect().width + 12 : 260;
        track.scrollBy({ left: direction * amount, behavior: "smooth" });
      };
      prev.addEventListener("click", () => scrollByCard(-1));
      next.addEventListener("click", () => scrollByCard(1));
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-chart]").forEach(render);
    bindTooltips();
    bindWordCloudReadouts();
    bindTrendReadouts();
    bindDragTables();
    bindOverviewDashboards();
    bindVocBoards();
    bindCarousels();
  });
}());
