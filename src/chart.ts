import { BarChart, CustomChart, HeatmapChart, LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent, LegendComponent, MarkPointComponent, TitleComponent, TooltipComponent, VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";

echarts.use([
  BarChart, CustomChart, HeatmapChart, LineChart, ScatterChart, GridComponent, LegendComponent,
  MarkPointComponent, TitleComponent, TooltipComponent, VisualMapComponent, SVGRenderer,
]);

export const FONT = '"Times New Roman", Times, Tinos, "Noto Serif Bengali", serif';
export const printing = new URLSearchParams(location.search).has("print");
export const C = {
  blue: "#257de0", orange: "#f47230", violet: "#6a4ce2", red: "#ec4647", grey: "#a9b5c4", ink: "#17243a", soft: "#55637a",
  grid: "#e3e9f0", axis: "#b9c5d2", card: "#ffffff",
};

export type Option = Record<string, any>;
export interface Table { head: string[]; rows: (string | number)[][] }

const live: { chart: echarts.ECharts; build: (narrow: boolean) => Option; plot: HTMLElement; narrow: boolean }[] = [];
const isNarrow = (plot: HTMLElement) => plot.clientWidth < 560;

function base(option: Option): Option {
  return {
    animation: !printing && !matchMedia("(prefers-reduced-motion: reduce)").matches,
    animationDuration: 500,
    textStyle: { fontFamily: FONT, fontSize: 15, color: C.ink },
    ...option,
    tooltip: {
      backgroundColor: "#fff", borderColor: C.axis, borderWidth: 1, padding: [8, 12], confine: true,
      textStyle: { fontFamily: FONT, fontSize: 15, color: C.ink },
      axisPointer: { lineStyle: { color: "#7d8ca0", type: "solid" }, shadowStyle: { color: "rgba(37,125,224,.08)" } },
      ...option.tooltip,
    },
  };
}

/** Draw into the figure with this id. The builder runs again when the layout turns narrow or wide. */
export function draw(id: string, build: (narrow: boolean) => Option, table: Table, label?: string) {
  const figure = document.getElementById(id)!;
  const plot = figure.querySelector<HTMLElement>(".plot")!;
  const known = live.find((item) => item.plot === plot);
  if (known) {
    known.build = build;
    known.chart.setOption(base(build(known.narrow)), true);
  } else {
    const chart = echarts.init(plot, undefined, { renderer: "svg" });
    const narrow = isNarrow(plot);
    chart.setOption(base(build(narrow)));
    live.push({ chart, build, plot, narrow });
  }
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", label ?? figure.querySelector("figcaption")!.textContent!.trim());

  figure.querySelector("details")?.remove();
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Show the numbers";
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  wrap.tabIndex = 0;
  wrap.append(makeTable(table));
  details.append(summary, wrap);
  figure.append(details);
}

function makeTable({ head, rows }: Table) {
  const table = document.createElement("table");
  const top = table.createTHead().insertRow();
  head.forEach((text, i) => {
    const cell = document.createElement("th");
    cell.textContent = text;
    if (i) cell.className = "n";
    top.append(cell);
  });
  fillRows(table.createTBody(), rows, (i) => i > 0);
  return table;
}

export function fillRows(body: HTMLTableSectionElement, rows: (string | number)[][], numeric: (i: number) => boolean) {
  body.replaceChildren(...rows.map((row) => {
    const line = document.createElement("tr");
    row.forEach((value, i) => {
      const cell = line.insertCell();
      cell.textContent = typeof value === "number" ? value.toLocaleString("en-US") : value;
      if (numeric(i)) cell.className = "n";
    });
    return line;
  }));
}

let timer = 0;
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = window.setTimeout(() => {
    for (const item of live) {
      item.chart.resize();
      const narrow = isNarrow(item.plot);
      if (narrow !== item.narrow) {
        item.narrow = narrow;
        item.chart.setOption(base(item.build(narrow)), true);
      }
    }
  }, 120);
});

const escape = (text: string) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
/** Tooltip body: a title, then value first and name second, keyed with a short stroke. */
export function tip(title: string, rows: [string, string, string?][]) {
  const lines = rows.map(([value, name, color]) =>
    `<div>${color ? `<span style="display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:7px;vertical-align:middle;background:${color}"></span>` : ""}<b>${escape(value)}</b> <span style="color:${C.soft}">${escape(name)}</span></div>`);
  return `<div style="color:${C.soft};margin-bottom:3px">${escape(title)}</div>${lines.join("")}`;
}

export const valueAxis = (extra: Option = {}): Option => ({
  type: "value", axisLine: { show: false }, axisTick: { show: false },
  splitLine: { lineStyle: { color: C.grid } }, ...extra,
  axisLabel: { color: C.soft, fontFamily: FONT, fontSize: 14, ...extra.axisLabel },
});
export const bandAxis = (data: string[], extra: Option = {}): Option => ({
  type: "category", data, axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } }, ...extra,
  axisLabel: { color: C.soft, fontFamily: FONT, fontSize: 14, ...extra.axisLabel },
});
/** Label each January with its year, so 71 months stay readable. */
export const yearAxis = (months: string[], extra: Option = {}) => bandAxis(months, {
  ...extra,
  axisLabel: {
    interval: (_: number, value: string) => value.endsWith("-01"),
    formatter: (value: string) => value.slice(0, 4), ...extra.axisLabel,
  },
});
export const legend = (extra: Option = {}): Option => ({
  top: 0, left: 0, itemWidth: 18, itemHeight: 10, itemGap: 20, icon: "roundRect",
  textStyle: { fontFamily: FONT, fontSize: 15, color: C.ink }, ...extra,
});
