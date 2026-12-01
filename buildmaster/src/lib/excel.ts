"use client";

export interface SheetCol { header: string; key: string; width?: number }

export async function exportExcel(filename: string, sheets: { name: string; columns: SheetCol[]; rows: Record<string, unknown>[] }[]) {
  const ExcelJS = (await import("exceljs")).default;
  const wb = new ExcelJS.Workbook();
  wb.creator = "BuildMaster AI";
  for (const s of sheets) {
    const ws = wb.addWorksheet(s.name.slice(0, 31));
    ws.columns = s.columns.map((c) => ({ header: c.header, key: c.key, width: c.width ?? Math.max(12, c.header.length + 2) }));
    ws.addRows(s.rows);
    const h = ws.getRow(1);
    h.font = { bold: true, color: { argb: "FFFFFFFF" } };
    h.fill = { type: "pattern", pattern: "solid", fgColor: { argb: "FF0F1D3A" } };
    ws.views = [{ state: "frozen", ySplit: 1 }];
  }
  const buf = await wb.xlsx.writeBuffer();
  const url = URL.createObjectURL(new Blob([buf], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }));
  const a = document.createElement("a");
  a.href = url; a.download = filename.endsWith(".xlsx") ? filename : `${filename}.xlsx`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Reads the first worksheet into objects keyed by (trimmed, lower-cased) header text. */
export async function readExcel(file: File): Promise<Record<string, unknown>[]> {
  const ExcelJS = (await import("exceljs")).default;
  const wb = new ExcelJS.Workbook();
  await wb.xlsx.load(await file.arrayBuffer());
  const ws = wb.worksheets[0];
  if (!ws) return [];
  const headers: string[] = [];
  ws.getRow(1).eachCell((c, i) => { headers[i] = String(c.text ?? "").trim().toLowerCase(); });
  const out: Record<string, unknown>[] = [];
  ws.eachRow((row, n) => {
    if (n === 1) return;
    const o: Record<string, unknown> = {};
    let any = false;
    row.eachCell((c, i) => {
      if (!headers[i]) return;
      let v: unknown = c.value;
      if (v && typeof v === "object") {
        if (v instanceof Date) v = v.toISOString().slice(0, 10);
        else if ("result" in v) v = (v as { result: unknown }).result;
        else if ("text" in v) v = (v as { text: unknown }).text;
        else if ("richText" in v) v = c.text;
      }
      if (v !== null && v !== "") any = true;
      o[headers[i]] = v;
    });
    if (any) out.push(o);
  });
  return out;
}
