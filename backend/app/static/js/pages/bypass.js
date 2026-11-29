// 旁路匣辅助
export function bypassReasonOk(reason) {
  return Boolean(String(reason || "").trim());
}
// kiln-06：匣行原因须能读出色差超阈入匣
export function isColorOverReason(reason) {
  return String(reason || "").includes("色差超阈");
}
export async function render_bypass(root, api) {
  // 旁路簿与色差快照簿分册读，禁同次联查
  const [rows, 快照集] = await Promise.all([
    api("/api/旁路"),
    api("/api/色差扫描"),
  ]);
  root.innerHTML = "";
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML = "<tr><th>编号</th><th>入窑</th><th>原因</th><th>状态</th><th>入匣于</th></tr>" +
    rows.map((r) => `<tr><td>${r.编号}</td><td>${r.入窑编号}</td><td>${r.原因}</td><td>${r.状态}</td><td>${r.入匣于}</td></tr>`).join("");
  root.appendChild(table);
  const snap = document.createElement("table");
  snap.className = "table";
  snap.innerHTML = "<tr><th>入窑</th><th>实测色差</th><th>色差上限</th><th>入匣原因</th><th>匣编号</th></tr>" +
    快照集.map((s) => `<tr><td>${s.入窑编号}</td><td>${s.色差}</td><td>${s.色差上限}</td><td>${s.原因}</td><td>${s.匣编号}</td></tr>`).join("");
  root.appendChild(snap);
}
export function meta_bypass() {
  return { key: "bypass", title: "旁路", product: "窑火台" };
}
