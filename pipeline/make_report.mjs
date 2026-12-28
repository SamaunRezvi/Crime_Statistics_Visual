// Step 6. Print the finished story to public/report.pdf with the installed Chrome.
// Run "npm run build" and "npm run preview" first, then: node pipeline/make_report.mjs [url]
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const url = `${process.argv[2] ?? "http://localhost:4173"}/?print=1`;
const chrome = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const port = 9377;
const profile = mkdtempSync(join(tmpdir(), "report-"));
const browser = spawn(chrome, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  const list = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).catch(() => []);
  target = list.find((item) => item.type === "page");
}
const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((done) => (socket.onopen = done));
let id = 0;
const waiting = new Map();
socket.onmessage = ({ data }) => {
  const message = JSON.parse(data);
  waiting.get(message.id)?.(message.result);
};
const send = (method, params = {}) => new Promise((done) => {
  waiting.set(++id, done);
  socket.send(JSON.stringify({ id, method, params }));
});

// 688 px is the text width of A4 with 14 mm margins, so charts are drawn at their printed size.
await send("Emulation.setDeviceMetricsOverride", { width: 688, height: 1000, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url });
await sleep(4000);
const { data } = await send("Page.printToPDF", { printBackground: true, preferCSSPageSize: true });
writeFileSync("public/report.pdf", Buffer.from(data, "base64"));
await send("Browser.close");
console.log("public/report.pdf written");
process.exit(0);
