export interface Counterfactual {
  months: string[]; actual: number[]; expected: number[]; low: number[]; high: number[];
  gap: number; gap_share: number; gap_low: number; gap_high: number;
}
export interface Forecast {
  months: string[]; winner: string; scores: Record<string, number>;
  point: number[]; low: number[]; high: number[]; tests: number;
}
export interface Analysis {
  months: string[]; tags: string[]; days: number[]; units: string[]; crimes: string[]; columns: string[];
  national: number[][]; cube: number[][][];
  season: Record<string, number[]>;
  trend_tests: { crime: string; yearly: number; p: number; q: number }[];
  change_points: Record<string, { from: string; to: string; daily: number }[]>;
  counterfactual: Record<string, Counterfactual>;
  murder: { earlier: number[]; same_period: number[] };
  compare_2025_2026: { crime: string; before: number; after: number; change: number; low: number; high: number }[];
  anomalies: { month: string; unit: string; crime: string; cases: number; usual: number; score: number }[];
  clusters: { quotient: number[][] };
  unit_share: Record<string, number[]>;
  forecast: Record<string, Forecast>;
}

const NAMES: Record<string, string> = {
  dacoity: "Dacoity", robbery: "Robbery", murder: "Murder", speedy_trial: "Speedy trial",
  riot: "Riot", woman_child_repression: "Woman and child repression", kidnapping: "Kidnapping",
  police_assault: "Police assault", burglary: "Burglary", theft: "Theft", other_cases: "Other cases",
  arms_act: "Arms Act", explosive_act: "Explosive Act", narcotics: "Narcotics", smuggling: "Smuggling",
  recovery_total: "All recovery cases", total_cases: "All cases",
};
export const crimeName = (key: string) => NAMES[key] ?? key;

const CITIES: Record<string, string> = {
  DMP: "Dhaka city (DMP)", CMP: "Chittagong city (CMP)", KMP: "Khulna city (KMP)",
  RMP: "Rajshahi city (RMP)", BMP: "Barishal city (BMP)", SMP: "Sylhet city (SMP)",
  RPMP: "Rangpur city (RPMP)", GMP: "Gazipur city (GMP)", "Railway Range": "Railway police",
};
export const unitName = (key: string) => CITIES[key] ?? key;

const SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const monthNames = SHORT;
export const monthLabel = (key: string) => `${SHORT[Number(key.slice(5)) - 1]} ${key.slice(0, 4)}`;
export const count = (value: number) => Math.round(value).toLocaleString("en-US");
export const percent = (value: number, digits = 0) =>
  `${value > 0 ? "+" : value < 0 ? "-" : ""}${Math.abs(value * 100).toFixed(digits)}%`;

export async function loadAnalysis(): Promise<Analysis> {
  const response = await fetch("/data/analysis.json");
  if (!response.ok) throw new Error(`The data file did not load (${response.status}).`);
  return response.json();
}
