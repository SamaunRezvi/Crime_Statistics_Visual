import "./style.css";
import { bandAxis, C, draw, fillRows, FONT, legend, type Option, printing, tip, valueAxis, yearAxis } from "./chart";
import { type Analysis, count, crimeName, loadAnalysis, monthLabel, monthNames, percent, unitName } from "./data";

const TOTAL = 16;
const RECOVERY = 15;
const label = (extra: Option = {}): Option => ({ fontFamily: FONT, fontSize: 15, color: C.ink, ...extra });
const at = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

function hero(d: Analysis) {
  const totals = d.national.map((row) => row[TOTAL]);
  const quiet = d.months.indexOf("2024-08");
  const peak = totals.indexOf(Math.max(...totals));
  draw("c-hero", (narrow) => ({
    grid: { left: 0, right: 0, top: 34, bottom: 28 },
    tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: ([p]: Option[]) => tip(monthLabel(p.name), [[count(p.value), "cases"]]) },
    xAxis: yearAxis(d.months, { axisLine: { lineStyle: { color: "#3b5478" } }, axisLabel: { color: "#c5d6ea", align: "left" } }),
    yAxis: { type: "value", show: false, max: 20000 },
    series: [{
      type: "bar", barCategoryGap: narrow ? "22%" : "26%", barMaxWidth: 24,
      emphasis: { itemStyle: { color: "#cce3fd" } },
      data: totals.map((value, i) => ({
        value,
        itemStyle: { color: i === quiet ? C.orange : "#6aabf1", borderRadius: [narrow ? 1 : 3, narrow ? 1 : 3, 0, 0] },
        label: i === quiet || i === peak
          ? label({ show: true, position: "top", color: "#fff", fontWeight: "bold", align: narrow && i === peak ? "right" : "center", lineHeight: 20,
              // The quiet month's label floats above its taller neighbours instead of covering them.
              distance: i === quiet ? 118 : 5, fontSize: 16, formatter: i === quiet ? `${count(value)}\nAug 2024` : count(value) }) : undefined,
      })),
    }],
  }), { head: ["Month", "Cases"], rows: d.tags.map((tag, i) => [tag, totals[i]]) });
}

function ledgers(d: Analysis) {
  const recovery = d.national.map((r, i) => r[RECOVERY] / d.days[i]);
  const other = d.national.map((r, i) => (r[TOTAL] - r[RECOVERY]) / d.days[i]);
  const line = (name: string, data: number[], color: string) => ({
    name, type: "line", data, symbol: "none", lineStyle: { width: 2, color }, itemStyle: { color },
  });
  draw("c-ledgers", () => ({
    grid: { left: 42, right: 12, top: 44, bottom: 28 },
    legend: legend(),
    tooltip: { trigger: "axis", formatter: (p: Option[]) => tip(monthLabel(p[0].name), p.map((s) => [`${Math.round(s.value)} a day`, s.seriesName, s.color])) },
    xAxis: yearAxis(d.months, { boundaryGap: false }),
    yAxis: valueAxis(),
    series: [line("All other cases", other, C.blue), line("Recovery cases", recovery, C.orange)],
  }), { head: ["Month", "Other cases a day", "Recovery cases a day"], rows: d.tags.map((t, i) => [t, other[i].toFixed(1), recovery[i].toFixed(1)]) });
}

function gap(d: Analysis) {
  const cf = d.counterfactual.total_cases;
  const start = d.months.indexOf("2024-01");
  const months = d.months.slice(start, start + 12);
  const actual = months.map((_, i) => d.national[start + i][TOTAL]);
  const pad = (values: number[]) => [...Array(6).fill(null), ...values];
  draw("c-gap", () => ({
    grid: { left: 56, right: 16, top: 44, bottom: 28 },
    legend: legend({ data: ["Registered", "Expected"] }),
    tooltip: {
      trigger: "axis",
      formatter: (p: Option[]) => {
        const i = p[0].dataIndex;
        const rows: [string, string, string?][] = [[count(actual[i]), "registered", C.orange]];
        if (i >= 6) rows.push([count(cf.expected[i - 6]), "expected", C.blue], [`${count(cf.low[i - 6])} to ${count(cf.high[i - 6])}`, "95 percent range"]);
        return tip(monthLabel(months[i]), rows);
      },
    },
    xAxis: bandAxis(months.map((m) => monthNames[Number(m.slice(5)) - 1]), { boundaryGap: false }),
    yAxis: valueAxis({ min: 0, max: 20000, interval: 5000, axisLabel: { formatter: (v: number) => count(v) } }),
    series: [
      { type: "line", stack: "band", data: pad(cf.low), symbol: "none", lineStyle: { opacity: 0 }, silent: true },
      { type: "line", stack: "band", data: pad(cf.high.map((h, i) => h - cf.low[i])), symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: C.blue, opacity: 0.13 }, silent: true },
      { name: "Expected", type: "line", data: pad(cf.expected), symbol: "none", lineStyle: { width: 2, color: C.blue }, itemStyle: { color: C.blue } },
      {
        name: "Registered", type: "line", symbol: "circle", symbolSize: 8, lineStyle: { width: 2, color: C.orange }, itemStyle: { color: C.orange },
        data: actual.map((value, i) => ({ value, label: i === 7 ? label({ show: true, position: "bottom", fontWeight: "bold", formatter: count(value) }) : undefined })),
      },
    ],
  }), { head: ["Month", "Registered", "Expected", "Low", "High"], rows: months.map((m, i) => [monthLabel(m), actual[i], ...(i < 6 ? ["", "", ""] : [cf.expected, cf.low, cf.high].map((v) => Math.round(v[i - 6])))]) });
}

/** A horizontal line from one value to another, used for ranges and dumbbells. */
const span = (color: string, width: number) => (_: Option, api: Option) => {
  const a = api.coord([api.value(0), api.value(2)]);
  const b = api.coord([api.value(1), api.value(2)]);
  return { type: "line", shape: { x1: a[0], y1: a[1], x2: b[0], y2: b[1] }, style: { stroke: color, lineWidth: width } };
};

function gapByCrime(d: Analysis) {
  const rows = Object.entries(d.counterfactual).filter(([k]) => k !== "total_cases").map(([key, cf]) => {
    const expected = cf.expected.reduce((a, b) => a + b, 0);
    return { key, share: cf.gap_share, low: cf.gap_low / expected, high: cf.gap_high / expected, expected, actual: cf.actual.reduce((a, b) => a + b, 0) };
  }).sort((a, b) => b.share - a.share);
  draw("c-gapcrime", (narrow) => ({
    grid: { left: narrow ? 118 : 200, right: 24, top: 8, bottom: 28 },
    tooltip: { trigger: "item", formatter: (p: Option) => { const r = rows[p.dataIndex]; return tip(crimeName(r.key), [[percent(r.share), "against expected"], [`${percent(r.low)} to ${percent(r.high)}`, "95 percent range"], [count(r.actual), "registered"], [count(r.expected), "expected"]]); } },
    xAxis: valueAxis({ min: -0.8, max: 0.8, interval: 0.4, axisLabel: { formatter: (v: number) => percent(v) } }),
    yAxis: bandAxis(rows.map((r) => crimeName(r.key)), { inverse: true, axisLine: { show: false }, axisLabel: { color: C.ink, fontSize: 15, width: narrow ? 112 : 192, overflow: "break" } }),
    series: [
      { type: "bar", barMaxWidth: 20, data: rows.map((r) => ({ value: r.share, itemStyle: { color: r.share < 0 ? C.blue : C.red, borderRadius: r.share < 0 ? [4, 0, 0, 4] : [0, 4, 4, 0] } })) },
      { type: "custom", renderItem: span(C.ink, 1.5), encode: { x: [0, 1], y: 2 }, silent: true, z: 5, data: rows.map((r, i) => [r.low, r.high, i]) },
    ],
  }), { head: ["Crime", "Registered", "Expected", "Difference", "Low", "High"], rows: rows.map((r) => [crimeName(r.key), r.actual, Math.round(r.expected), percent(r.share, 1), percent(r.low, 1), percent(r.high, 1)]) });
}

function steps(d: Analysis) {
  const keys = ["robbery", "kidnapping", "dacoity"];
  const daily = keys.map((k) => d.national.map((r, i) => r[d.columns.indexOf(k)] / d.days[i]));
  const level = keys.map((k) => d.months.map((m) => d.change_points[k].find((s) => m >= s.from && m <= s.to)!.daily));
  draw("c-steps", () => ({
    title: keys.map((k, i) => ({ text: crimeName(k), left: 0, top: `${i * 33.3}%`, textStyle: { fontFamily: FONT, fontSize: 17, color: C.ink } })),
    grid: keys.map((_, i) => ({ left: 34, right: 40, top: `${i * 33.3 + 6.5}%`, height: "20.5%" })),
    tooltip: {
      trigger: "axis",
      formatter: (p: Option[]) => tip(monthLabel(p[0].name), p.map((s) => [`${s.value.toFixed(1)} a day`, s.seriesName, s.color])),
    },
    xAxis: keys.map((_, i) => yearAxis(d.months, { gridIndex: i, boundaryGap: false })),
    yAxis: keys.map((_, i) => valueAxis({ gridIndex: i, splitNumber: 2, max: [8, 4, 4][i], interval: [4, 2, 2][i] })),
    series: keys.flatMap((k, i) => [
      { name: "this month", type: "line", xAxisIndex: i, yAxisIndex: i, data: daily[i], symbol: "none", lineStyle: { width: 1.5, color: C.grey }, itemStyle: { color: C.grey } },
      { name: "level", type: "line", step: "middle", xAxisIndex: i, yAxisIndex: i, data: level[i], symbol: "none", lineStyle: { width: 3, color: C.blue }, itemStyle: { color: C.blue },
        endLabel: label({ show: true, fontWeight: "bold", formatter: d.change_points[k].at(-1)!.daily.toFixed(1) }) },
    ]),
  }), { head: ["Crime", "From", "To", "Cases a day"], rows: keys.flatMap((k) => d.change_points[k].map((s) => [crimeName(k), monthLabel(s.from), monthLabel(s.to), s.daily.toFixed(2)])) });
}

function murder(d: Analysis) {
  const start = d.months.indexOf("2024-01");
  const months = d.months.slice(start);
  const now = d.murder.same_period.slice(start);
  const old = d.murder.earlier.slice(start);
  const top = months.indexOf("2024-08");
  const gapLine = { borderColor: C.card, borderWidth: 1 };
  draw("c-murder", () => ({
    grid: { left: 42, right: 8, top: 52, bottom: 28 },
    legend: legend(),
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p: Option[]) => tip(monthLabel(p[0].name), [[count(now[p[0].dataIndex] + old[p[0].dataIndex]), "registered"], ...(old[p[0].dataIndex] ? [[count(old[p[0].dataIndex]), "noted as older", C.orange] as [string, string, string]] : [])]) },
    xAxis: yearAxis(months),
    yAxis: valueAxis({ max: 800, interval: 200 }),
    series: [
      { name: "No note", type: "bar", stack: "m", barMaxWidth: 20, data: now, itemStyle: { color: C.blue, ...gapLine } },
      { name: "Noted as older cases", type: "bar", stack: "m", barMaxWidth: 20, itemStyle: { color: C.orange, ...gapLine }, data: old.map((value, i) => ({ value: value || null, label: i === top ? label({ show: true, position: "top", fontWeight: "bold", formatter: "626" }) : undefined })) },
    ],
  }), { head: ["Month", "Registered", "Noted as older", "Remaining"], rows: months.map((m, i) => [monthLabel(m), now[i] + old[i], old[i], now[i]]) });
}

function rise(d: Analysis) {
  const rows = d.compare_2025_2026.map((r) => ({ ...r, diff: r.after - r.before })).sort((a, b) => b.diff - a.diff);
  draw("c-rise", (narrow) => ({
    grid: { left: narrow ? 118 : 200, right: narrow ? 58 : 70, top: 4, bottom: 28 },
    tooltip: { trigger: "item", formatter: (p: Option) => { const r = rows[p.dataIndex]; return tip(crimeName(r.crime), [[percent(r.change), "change"], [count(r.before), "in 2025"], [count(r.after), "in 2026"]]); } },
    xAxis: valueAxis({ min: narrow ? -10000 : -5000, max: 20000, interval: narrow ? 10000 : 5000, axisLabel: { formatter: (v: number) => count(v) } }),
    yAxis: bandAxis(rows.map((r) => crimeName(r.crime)), { inverse: true, axisLine: { show: false }, axisLabel: { color: C.ink, fontSize: 15, interval: 0, width: narrow ? 112 : 192, overflow: "break" } }),
    series: [{
      type: "bar", barMaxWidth: 18, barMinHeight: 2,
      data: rows.map((r) => ({
        value: r.diff, itemStyle: { color: r.diff < 0 ? C.blue : C.red, borderRadius: r.diff < 0 ? [4, 0, 0, 4] : [0, 4, 4, 0] },
        label: label({ show: true, position: r.diff < 0 ? "left" : "right", formatter: `${r.diff > 0 ? "+" : ""}${count(r.diff)}` }),
      })),
    }],
  }), { head: ["Crime", "Jan-Nov 2025", "Jan-Nov 2026", "Difference", "Change"], rows: rows.map((r) => [crimeName(r.crime), r.before, r.after, r.diff, percent(r.change, 1)]) });
}

function units(d: Analysis) {
  const rows = d.units.map((u, i) => ({ u, a: d.unit_share["2021"][i], b: d.unit_share["2026"][i] })).sort((x, y) => y.b - x.b);
  const dots = (name: string, pick: "a" | "b", color: string) => ({
    name, type: "scatter", symbolSize: 12, z: 5, itemStyle: { color, borderColor: C.card, borderWidth: 2, opacity: 1 }, data: rows.map((r, i) => [r[pick], i]),
  });
  draw("c-units", (narrow) => ({
    grid: { left: narrow ? 124 : 185, right: 20, top: 40, bottom: 28 },
    legend: legend({ icon: "circle", data: ["2021", "2026"] }),
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", axis: "y" }, formatter: (p: Option[]) => { const r = rows[p[0].value[1]]; return tip(unitName(r.u), [[percent(r.b, 1).slice(1), "in 2026", C.blue], [percent(r.a, 1).slice(1), "in 2021", C.grey]]); } },
    xAxis: valueAxis({ min: 0, max: 0.2, interval: 0.05, axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%` } }),
    yAxis: bandAxis(rows.map((r) => (narrow ? unitName(r.u).replace(/ \(.*/, "") : unitName(r.u))), { inverse: true, axisLine: { show: false }, axisLabel: { color: C.ink, fontSize: 15, interval: 0, width: narrow ? 118 : 178, overflow: "break" } }),
    series: [
      { type: "custom", renderItem: span(C.axis, 3), encode: { x: [0, 1], y: 2 }, silent: true, data: rows.map((r, i) => [r.a, r.b, i]) },
      dots("2021", "a", "#8796a9"), dots("2026", "b", C.blue),
    ],
  }), { head: ["Unit", "2021", "2026"], rows: rows.map((r) => [unitName(r.u), `${(r.a * 100).toFixed(1)}%`, `${(r.b * 100).toFixed(1)}%`]) });
}

const DIVERGING = ["#1757ac", "#519ced", "#b6d5f8", "#efefef", "#f9c4c0", "#ec4647", "#a51f22"];
const heatText = (strength: number) => (Math.abs(strength) > 0.6 ? "#ffffff" : C.ink);

function mix(d: Analysis) {
  const cells = d.clusters.quotient.flatMap((row, u) => row.map((q, c) => {
    const power = Math.max(-2, Math.min(2, Math.log2(Math.max(q, 0.05))));
    return { value: [c, u, power], label: { color: heatText(power / 2) } };
  }));
  const figure = (p: Option) => d.clusters.quotient[p.value[1]][p.value[0]];
  draw("c-mix", () => ({
    grid: { left: 170, right: printing ? 30 : 4, top: printing ? 128 : 74, bottom: 44 },
    tooltip: { trigger: "item", formatter: (p: Option) => tip(`${unitName(d.units[p.value[1]])}, ${crimeName(d.crimes[p.value[0]])}`, [[`${figure(p).toFixed(2)} times`, "the national share"]]) },
    xAxis: bandAxis(d.crimes.map(crimeName), { position: "top", axisLine: { show: false }, axisLabel: { interval: 0, fontSize: 13, color: C.ink, ...(printing ? { rotate: 55 } : { width: 62, overflow: "break" }) } }),
    yAxis: bandAxis(d.units.map(unitName), { inverse: true, axisLine: { show: false }, axisLabel: { interval: 0, color: C.ink } }),
    visualMap: { min: -2, max: 2, calculable: false, orient: "horizontal", left: 170, bottom: 0, itemWidth: 12, itemHeight: 160, text: ["4 times or more", "a quarter or less"], textStyle: { fontFamily: FONT, fontSize: 14, color: C.soft }, inRange: { color: DIVERGING } },
    series: [{ type: "heatmap", data: cells, itemStyle: { borderColor: C.card, borderWidth: 2, borderRadius: 3 }, label: { show: true, fontFamily: FONT, fontSize: 13, formatter: (p: Option) => figure(p).toFixed(1) } }],
  }), { head: ["Unit", ...d.crimes.map(crimeName)], rows: d.units.map((u, i) => [unitName(u), ...d.clusters.quotient[i].map((q) => q.toFixed(2))]) });
}

function season(d: Analysis) {
  const keys = ["murder", "robbery", "burglary", "theft", "woman_child_repression", "speedy_trial", "other_cases", "narcotics", "smuggling", "arms_act", "total_cases"];
  draw("c-season", () => ({
    grid: { left: 190, right: 4, top: 28, bottom: 44 },
    tooltip: { trigger: "item", formatter: (p: Option) => tip(`${crimeName(keys[p.value[1]])}, ${monthNames[p.value[0]]}`, [[percent(p.value[2] / 100), "against the yearly norm"]]) },
    xAxis: bandAxis(monthNames, { position: "top", axisLine: { show: false }, axisLabel: { color: C.ink } }),
    yAxis: bandAxis(keys.map(crimeName), { inverse: true, axisLine: { show: false }, axisLabel: { interval: 0, color: C.ink } }),
    visualMap: { min: -25, max: 25, calculable: false, orient: "horizontal", left: 190, bottom: 0, itemWidth: 12, itemHeight: 160, text: ["25% above", "25% below"], textStyle: { fontFamily: FONT, fontSize: 14, color: C.soft }, inRange: { color: DIVERGING } },
    series: [{
      type: "heatmap", itemStyle: { borderColor: C.card, borderWidth: 2, borderRadius: 3 },
      label: { show: true, fontFamily: FONT, fontSize: 14, formatter: (p: Option) => (Math.round(p.value[2]) > 0 ? "+" : "") + Math.round(p.value[2]) },
      data: keys.flatMap((k, y) => d.season[k].map((v, x) => ({ value: [x, y, v * 100], label: { color: heatText(v / 0.25) } }))),
    }],
  }), { head: ["Crime", ...monthNames], rows: keys.map((k) => [crimeName(k), ...d.season[k].map((v) => percent(v))]) });
}

function forecast(d: Analysis, key: string) {
  const f = d.forecast[key];
  const col = d.columns.indexOf(key);
  const start = d.months.length - 24;
  const past = d.national.slice(start).map((r) => r[col]);
  const months = [...d.months.slice(start), ...f.months];
  const blank = (n: number) => Array(n).fill(null);
  const last = past.at(-1)!;
  at("fc-title").textContent = `${crimeName(key)}: ${count(f.point[0])} expected in ${monthLabel(f.months[0])}`;
  at("fc-sub").textContent = `Cases per month. Band: 80 percent range. Model: ${f.winner}`;
  draw("c-forecast", () => ({
    grid: { left: 56, right: 14, top: 44, bottom: 28 },
    legend: legend({ data: ["Registered", "Forecast"] }),
    tooltip: { trigger: "axis", formatter: (p: Option[]) => { const i = p[0].dataIndex; const h = i - 24; return tip(monthLabel(months[i]), h < 0 ? [[count(past[i]), "registered", C.blue]] : [[count(f.point[h]), "forecast", C.orange], [`${count(f.low[h])} to ${count(f.high[h])}`, "80 percent range"]]); } },
    xAxis: bandAxis(months, { boundaryGap: false, axisLabel: { interval: (_: number, v: string) => ["01", "07"].includes(v.slice(5)), formatter: (v: string) => monthLabel(v) } }),
    yAxis: valueAxis({ min: 0, splitNumber: 4, axisLabel: { formatter: (v: number) => count(v) } }),
    series: [
      { type: "line", stack: "b", data: [...blank(23), last, ...f.low], symbol: "none", lineStyle: { opacity: 0 }, silent: true },
      { type: "line", stack: "b", data: [...blank(23), 0, ...f.high.map((h, i) => h - f.low[i])], symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: C.orange, opacity: 0.15 }, silent: true },
      { name: "Registered", type: "line", data: past, symbol: "none", lineStyle: { width: 2, color: C.blue }, itemStyle: { color: C.blue } },
      { name: "Forecast", type: "line", data: [...blank(23), last, ...f.point], symbol: "circle", symbolSize: 8, showSymbol: true, lineStyle: { width: 2, color: C.orange }, itemStyle: { color: C.orange, borderColor: C.card, borderWidth: 1 } },
    ],
  }), { head: ["Month", "Forecast", "Low", "High"], rows: f.months.map((m, i) => [monthLabel(m), f.point[i], f.low[i], f.high[i]]) }, `Forecast for ${crimeName(key)}`);
  const scores = Object.entries(f.scores).sort((a, b) => a[1] - b[1]);
  fillRows(at<HTMLTableElement>("t-models").tBodies[0], scores.map(([m, s], i) => [i ? m : `${m} (used)`, `${(s * 100).toFixed(1)}%`]), (i) => i > 0);
}

function options(select: HTMLSelectElement, items: [string, string][]) {
  select.replaceChildren(...items.map(([value, text]) => new Option_(text, value)));
}
const Option_ = window.Option;

function explorer(d: Analysis) {
  const period = at<HTMLSelectElement>("ex-period");
  const unit = at<HTMLSelectElement>("ex-unit");
  const crime = at<HTMLSelectElement>("ex-crime");
  options(unit, [["all", "All units"], ...d.units.map((u, i) => [String(i), unitName(u)] as [string, string])]);
  options(crime, [TOTAL, RECOVERY, ...d.crimes.map((c) => d.columns.indexOf(c))].map((i) => [String(i), crimeName(d.columns[i])]));
  const update = () => {
    const size = Number(period.value) || d.months.length;
    const col = Number(crime.value);
    const start = d.months.length - size;
    const months = d.months.slice(start);
    const values = months.map((_, i) => (unit.value === "all" ? d.national[start + i][col] : d.cube[start + i][Number(unit.value)][col]));
    const sum = values.reduce((a, b) => a + b, 0);
    const high = values.indexOf(Math.max(...values));
    const low = values.indexOf(Math.min(...values));
    const place = unit.value === "all" ? "all units" : unitName(d.units[Number(unit.value)]);
    at("ex-title").textContent = `${crimeName(d.columns[col])}, ${place}`;
    at("ex-stats").replaceChildren(...[
      ["Cases in the period", count(sum)], ["Monthly average", (sum / size).toLocaleString("en-US", { maximumFractionDigits: sum / size < 20 ? 1 : 0 })],
      [`Highest, ${monthLabel(months[high])}`, count(values[high])], [`Lowest, ${monthLabel(months[low])}`, count(values[low])],
    ].map(([name, value]) => {
      const box = document.createElement("div");
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = name;
      dd.textContent = value;
      box.append(dt, dd);
      return box;
    }));
    draw("c-explore", (narrow) => ({
      grid: { left: 56, right: 12, top: 14, bottom: 28 },
      tooltip: { trigger: "axis", formatter: ([p]: Option[]) => tip(monthLabel(p.name), [[count(p.value), "cases", C.blue]]) },
      xAxis: size > 24 ? yearAxis(months, { boundaryGap: false }) : bandAxis(months, { boundaryGap: false, axisLabel: { interval: size > 12 || narrow ? 3 : 0, formatter: monthLabel, hideOverlap: true } }),
      yAxis: valueAxis({ min: 0, minInterval: 1, splitNumber: 4, axisLabel: { formatter: (v: number) => count(v) } }),
      series: [{ type: "line", data: values, symbol: "none", lineStyle: { width: 2, color: C.blue }, itemStyle: { color: C.blue }, areaStyle: { color: C.blue, opacity: 0.1 } }],
    }), { head: ["Month", "Cases"], rows: months.map((m, i) => [d.tags[start + i] ?? m, values[i]]) });
  };
  [period, unit, crime].forEach((s) => s.addEventListener("change", update));
  update();
}

function tables(d: Analysis) {
  fillRows(at<HTMLTableElement>("t-odd").tBodies[0], d.anomalies.slice(0, 14).map((a) => [monthLabel(a.month), unitName(a.unit), crimeName(a.crime), a.cases, a.usual]), (i) => i > 2);
  const sorted = [...d.trend_tests].sort((a, b) => b.yearly - a.yearly);
  fillRows(at<HTMLTableElement>("t-trend").tBodies[0], sorted.map((t) => [
    crimeName(t.crime), percent(t.yearly, 1), t.q < 0.001 ? "below 0.001" : t.q.toFixed(3),
    t.q < 0.05 ? (t.yearly > 0 ? "Rising" : "Falling") : "No clear trend",
  ]), (i) => i === 1 || i === 2);
}

async function start() {
  if (printing) document.body.classList.add("print");
  try {
    const [d] = await Promise.all([loadAnalysis(), document.fonts.ready]);
    [hero, ledgers, gap, gapByCrime, steps, murder, rise, units, mix, season, tables].forEach((f) => f(d));
    const pick = at<HTMLSelectElement>("fc-crime");
    options(pick, Object.keys(d.forecast).map((k) => [k, crimeName(k)]));
    pick.addEventListener("change", () => forecast(d, pick.value));
    forecast(d, "total_cases");
    if (!printing) explorer(d);
  } catch (error) {
    const note = document.createElement("p");
    note.className = "failed";
    note.textContent = `The charts could not load. ${(error as Error).message} Reload the page to try again.`;
    at("story").prepend(note);
  }
}
start();
