"use strict";

const number = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const signed = new Intl.NumberFormat("ko-KR", { signDisplay: "exceptZero", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const axisNumber = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 1 });
const byId = (id) => document.getElementById(id);
const billions = (dollars) => dollars / 1_000_000_000;
const amount = (dollars) => number.format(billions(dollars));
const percent = (value) => value === null ? "—" : `${number.format(value)}%`;
const change = (current, previous) => previous ? 100 * (current - previous) / Math.abs(previous) : null;
const delta = (value, unit = "%") => value === null ? "—" : `${signed.format(value)}${unit}`;

const series = {
  revenue: [{ key: "revenue", name: "매출", color: "#147351", type: "bar" }],
  margin: [
    { key: "operating_margin_pct", name: "영업이익률", color: "#147351", type: "line" },
    { key: "net_margin_pct", name: "순이익률", color: "#a35e23", type: "line" },
  ],
  cashFlow: [
    { key: "operating_cash_flow", name: "영업현금", color: "#147351", type: "bar" },
    { key: "capital_expenditures", name: "설비투자", color: "#b76a2c", type: "bar" },
    { key: "free_cash_flow", name: "FCF", color: "#345f97", type: "line" },
  ],
  position: [
    { key: "assets", name: "자산", color: "#147351", type: "line" },
    { key: "liabilities", name: "부채", color: "#345f97", type: "line" },
    { key: "equity", name: "총자본", color: "#a35e23", type: "line" },
  ],
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function plotScale(values) {
  const lowest = Math.min(0, ...values);
  const highest = Math.max(0, ...values);
  const guess = (highest - lowest || 1) / 4;
  const power = 10 ** Math.floor(Math.log10(guess));
  const step = [1, 2, 2.5, 5, 10].find((factor) => factor * power >= guess) * power;
  return { step, first: Math.floor(lowest / step), last: Math.ceil(highest / step) || 1 };
}

function drawPlot(canvas, rows, items, selectedYear, asRatio) {
  const { width, height } = canvas.getBoundingClientRect();
  const ctx = canvas.getContext("2d");
  if (!ctx || width < 70 || height < 70) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  ctx.setTransform(scale, 0, 0, scale, 0, 0);

  const datasets = items.map((item) => rows.map((row) => asRatio ? row[item.key] : billions(row[item.key])));
  const { first, last, step } = plotScale(datasets.flat());
  const origin = 39;
  const right = width - 12;
  const top = 11;
  const bottom = height - 28;
  const band = (right - origin) / rows.length;
  const xAt = (index) => origin + (index + 0.5) * band;
  const yAt = (value) => bottom - (bottom - top) * (value - first * step) / ((last - first) * step);
  const active = rows.findIndex(({ fiscal_year }) => fiscal_year === selectedYear);
  if (active >= 0) {
    ctx.fillStyle = "#edf6ef";
    ctx.fillRect(origin + active * band, top, band, bottom - top);
  }

  ctx.font = '12px system-ui, "Malgun Gothic", sans-serif';
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let tick = first; tick <= last; tick++) {
    const y = yAt(tick * step);
    ctx.beginPath();
    ctx.strokeStyle = tick === 0 ? "#a2b9ae" : "#dce7e0";
    ctx.lineWidth = 1;
    ctx.moveTo(origin, y);
    ctx.lineTo(right, y);
    ctx.stroke();
    ctx.fillStyle = "#4e655a";
    ctx.fillText(axisNumber.format(tick * step), origin - 6, y);
  }

  const bars = items.filter((item) => item.type === "bar");
  const barWidth = Math.min(25, band * 0.66 / Math.max(bars.length, 1));
  items.forEach((item, index) => {
    const values = datasets[index];
    ctx.fillStyle = item.color;
    ctx.strokeStyle = item.color;
    if (item.type === "bar") {
      const offset = (bars.indexOf(item) - bars.length / 2) * barWidth;
      values.forEach((value, yearIndex) => {
        const zero = yAt(0), y = yAt(value);
        ctx.fillRect(xAt(yearIndex) + offset, Math.min(zero, y), barWidth * 0.88, Math.abs(zero - y));
      });
      return;
    }
    ctx.lineWidth = 2.35;
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(xAt(0), yAt(values[0]));
    values.slice(1).forEach((value, yearIndex) => ctx.lineTo(xAt(yearIndex + 1), yAt(value)));
    ctx.stroke();
    values.forEach((value, yearIndex) => {
      ctx.beginPath();
      ctx.arc(xAt(yearIndex), yAt(value), yearIndex === active ? 4.8 : 2.7, 0, Math.PI * 2);
      ctx.fillStyle = yearIndex === active ? "#fff" : item.color;
      ctx.fill();
      if (yearIndex === active) ctx.stroke();
    });
  });

  ctx.fillStyle = "#4e655a";
  ctx.textAlign = "center";
  const interval = Math.max(1, Math.ceil(38 / band));
  rows.forEach(({ fiscal_year }, index) => {
    const lastIndex = rows.length - 1;
    if (index === lastIndex || index % interval === 0 && lastIndex - index >= interval) {
      ctx.fillText(String(fiscal_year), xAt(index), bottom + 15);
    }
  });
}

function showMetrics(rows, filings) {
  const latest = rows.at(-1);
  const previous = rows.at(-2);
  byId("coverage").textContent = `FY${rows[0].fiscal_year}–FY${latest.fiscal_year} · SEC 10-K 연결재무제표 · 미국 달러`;
  byId("overview-title").textContent = `FY${latest.fiscal_year} 주요 지표`;
  const filing = byId("latest-filing");
  filing.href = filings[latest.accession].filing_url;
  filing.textContent = `SEC 10-K · 결산일 ${latest.fiscal_year_end}`;
  const cardData = [
    ["매출", amount(latest.revenue), "십억 달러", delta(latest.revenue_yoy_pct)],
    ["영업이익", amount(latest.operating_income), "십억 달러", delta(change(latest.operating_income, previous.operating_income))],
    ["영업이익률", number.format(latest.operating_margin_pct), "%", delta(latest.operating_margin_pct - previous.operating_margin_pct, "%p")],
    ["잉여현금흐름 (FCF)", amount(latest.free_cash_flow), "십억 달러", delta(change(latest.free_cash_flow, previous.free_cash_flow))],
  ];
  byId("metrics").replaceChildren(...cardData.map(([label, value, unit, growth]) => {
    const item = element("div");
    const metric = element("dd", value, "metric-number");
    metric.append(element("small", unit));
    item.append(element("dt", label), metric, element("dd", `전년 대비 ${growth}`, "metric-change"));
    return item;
  }));
  const comparison = [
    `매출은 ${amount(latest.revenue)}십억 달러로 전년 대비 ${delta(latest.revenue_yoy_pct)}, 영업이익률은 ${percent(previous.operating_margin_pct)}에서 ${percent(latest.operating_margin_pct)}로 변했습니다.`,
    `영업현금흐름은 ${amount(previous.operating_cash_flow)}에서 ${amount(latest.operating_cash_flow)}십억 달러로, 설비투자는 ${amount(previous.capital_expenditures)}에서 ${amount(latest.capital_expenditures)}십억 달러로 변했습니다. 잉여현금흐름은 ${amount(latest.free_cash_flow)}십억 달러입니다.`,
    `기말 자산은 ${amount(latest.assets)}십억 달러, 부채는 ${amount(latest.liabilities)}십억 달러, 총자본은 ${amount(latest.equity)}십억 달러입니다. 유동비율은 ${percent(latest.current_ratio_pct)}입니다.`,
  ];
  byId("findings").replaceChildren(...comparison.map((line) => element("li", line)));
}

function showTable(rows, filings, selectedYear) {
  byId("table-caption").textContent = `FY${rows[0].fiscal_year}–FY${rows.at(-1).fiscal_year} · 금액은 십억 달러 · 증가율과 이익률은 %`;
  const body = [...rows].reverse().map((row) => {
    const line = element("tr");
    line.dataset.selected = String(row.fiscal_year === selectedYear);
    const year = element("th", `FY${row.fiscal_year}`);
    year.scope = "row";
    const fields = [amount(row.revenue), delta(row.revenue_yoy_pct), amount(row.operating_income), percent(row.operating_margin_pct),
      amount(row.net_income), amount(row.operating_cash_flow), amount(row.capital_expenditures), amount(row.free_cash_flow), amount(row.equity)];
    const sourceCell = element("td");
    const link = element("a", "10-K");
    link.href = filings[row.accession].filing_url;
    link.setAttribute("aria-label", `FY${row.fiscal_year} 수치 출처 SEC 10-K`);
    sourceCell.append(link);
    line.append(year, ...fields.map((text) => element("td", text)), sourceCell);
    return line;
  });
  byId("annual-rows").replaceChildren(...body);
}

function showDashboard({ records, filings }) {
  if (records.length < 2) throw new Error("Incomplete fiscal years");
  const range = byId("range");
  const year = byId("year");
  const figures = [...document.querySelectorAll("[data-figure]")].map((figure) => {
    const key = figure.dataset.figure;
    const items = series[key];
    const legend = figure.querySelector(".legend");
    legend.replaceChildren(...items.map((item) => {
      const entry = element("li");
      const swatch = element("span", undefined, `swatch ${item.type}`);
      swatch.style.setProperty("--series", item.color);
      swatch.setAttribute("aria-hidden", "true");
      entry.append(swatch, element("span", item.name));
      return entry;
    }));
    return { key, items, canvas: figure.querySelector("canvas"), caption: figure.querySelector("figcaption") };
  });

  let visibleRows = records;
  const redraw = () => {
    const selectedYear = Number(year.value);
    const focus = visibleRows.find((row) => row.fiscal_year === selectedYear);
    for (const figure of figures) {
      const asRatio = figure.key === "margin";
      const points = figure.items.map(({ key, name }) => `${name} ${asRatio ? percent(focus[key]) : `${amount(focus[key])}십억 달러`}`);
      figure.caption.textContent = `FY${selectedYear} · ${points.join(" · ")}`;
      figure.canvas.setAttribute("aria-label", `${figure.items.map((item) => item.name).join(", ")} 시계열. ${figure.caption.textContent}`);
      drawPlot(figure.canvas, visibleRows, figure.items, selectedYear, asRatio);
    }
  };
  const showSelection = () => {
    redraw();
    showTable(visibleRows, filings, Number(year.value));
  };
  const setRange = () => {
    const selected = year.value;
    visibleRows = range.value === "all" ? records : records.slice(-Number(range.value));
    year.replaceChildren(...[...visibleRows].reverse().map(({ fiscal_year }) => {
      const option = element("option", `FY${fiscal_year}`);
      option.value = String(fiscal_year);
      return option;
    }));
    year.value = visibleRows.some((row) => String(row.fiscal_year) === selected) ? selected : String(visibleRows.at(-1).fiscal_year);
    showSelection();
  };

  showMetrics(records, filings);
  byId("dashboard").hidden = false;
  range.addEventListener("change", setRange);
  year.addEventListener("change", showSelection);
  window.addEventListener("resize", redraw);
  setRange();
}

async function start() {
  const status = byId("load-status");
  try {
    const response = await fetch("./financials.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    showDashboard(await response.json());
    status.hidden = true;
  } catch (error) {
    byId("dashboard").hidden = true;
    status.textContent = "재무 데이터를 표시하지 못했습니다. 새로고침하거나 하단의 JSON 파일을 내려받으세요.";
    console.error(error);
  }
}

start();
