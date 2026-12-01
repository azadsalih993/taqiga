import { generateFloors } from "../calc";
import type { Tables, Unit } from "../types";

/** Demo dataset, dated relative to today so dashboards always look current. */
export function buildSeed() {
  let seq = 0;
  const id = (p: string) => `${p}-${(++seq).toString(36).padStart(4, "0")}`;
  let s = 42;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const today = new Date();
  const day = (offset: number) => { const d = new Date(today); d.setDate(d.getDate() + offset); return d.toISOString().slice(0, 10); };
  const ts = new Date().toISOString();

  const db: { [K in keyof Tables]: (Tables[K] & { created_at?: string; company_id?: string })[] } = {
    companies: [], contractors: [], disciplines: [], projects: [], towers: [], floors: [], zones: [], activities: [],
    contracts: [], contract_variations: [], payments: [], boq_items: [], progress_entries: [], materials: [],
    material_transactions: [], documents: [],
  };

  const company = { id: id("co"), name: "Zagros Construction Group", code: "ZCG", address: "Erbil, Kurdistan Region", phone: "+964 750 000 0000", currency: "USD", created_at: ts };
  db.companies.push(company);
  const C = company.id;

  const disc = ["Structural", "Architectural", "Mechanical", "Electrical", "Plumbing", "Finishing"].map((name, i) => ({ id: id("di"), company_id: C, name, code: name.slice(0, 3).toUpperCase(), created_at: ts + i }));
  db.disciplines.push(...disc);

  const cons = [
    ["Kurdistan Concrete Co.", "Concrete & formwork"], ["Hawler Steel Works", "Reinforcement steel"],
    ["Nishtiman MEP", "Mechanical / electrical"], ["Sulaymani Finishes", "Finishing works"], ["Erbil Blockwork LLC", "Masonry"],
  ].map(([name, specialty], i) => ({ id: id("ct"), company_id: C, name, specialty, phone: `+964 750 ${100 + i}0 ${2000 + i}`, email: "", notes: "", created_at: ts + i }));
  db.contractors.push(...cons);

  const projects = [
    { name: "Empire Heights Residential", code: "EHR", location: "Erbil – 100m Road", client: "Empire Real Estate", status: "active" as const, budget: 48_000_000, start_date: day(-210), end_date: day(520), towers: [["Tower A", 3, 18], ["Tower B", 2, 14]] as const },
    { name: "Gulan Business Center", code: "GBC", location: "Erbil – Gulan Street", client: "Gulan Investment", status: "active" as const, budget: 22_000_000, start_date: day(-120), end_date: day(400), towers: [["Main Block", 2, 10]] as const },
    { name: "Azadi Villas Phase 2", code: "AVP", location: "Sulaymaniyah", client: "Azadi Housing", status: "planning" as const, budget: 9_500_000, start_date: day(45), end_date: day(600), towers: [] as const },
  ];

  const boqTemplate: [string, string, Unit, number, number, number][] = [
    // code, description, unit, qty per floor, rate, discipline index
    ["STR-01", "Reinforced concrete C35 for slabs", "m3", 180, 115, 0],
    ["STR-02", "Reinforcement steel Grade 60", "ton", 22, 890, 0],
    ["STR-03", "Formwork for slabs and beams", "m2", 900, 14, 0],
    ["ARC-01", "200mm hollow concrete blockwork", "m2", 650, 19, 1],
    ["ARC-02", "Internal cement plaster", "m2", 1300, 7.5, 1],
    ["MEP-01", "PPR water supply piping", "m", 420, 6.2, 4],
    ["ELE-01", "Electrical conduits & wiring", "ls", 1, 18_500, 3],
    ["FIN-01", "Porcelain floor tiles 60x60", "m2", 520, 21, 5],
  ];

  projects.forEach((p, pi) => {
    const P = id("pr");
    db.projects.push({ id: P, company_id: C, name: p.name, code: p.code, location: p.location, client: p.client, status: p.status, budget: p.budget, start_date: p.start_date, end_date: p.end_date, description: "", created_at: ts + pi });

    // contracts: one per contractor for active projects
    const contracts = p.status === "planning" ? [] : cons.map((c, ci) => {
      const row = { id: id("cn"), company_id: C, project_id: P, tower_id: null, contractor_id: c.id, contract_no: `${p.code}-SC-${String(ci + 1).padStart(3, "0")}`, scope: c.specialty, contract_date: day(-200 + ci * 5 + pi * 60), start_date: day(-190 + ci * 10 + pi * 60), end_date: p.end_date, original_value: 0, retention_pct: 5, advance_pct: 10, status: "active" as const, notes: "", created_at: ts + ci };
      db.contracts.push(row);
      return row;
    });
    const contractFor = (discIdx: number) => contracts[discIdx === 0 ? (rnd() > 0.5 ? 0 : 1) : discIdx === 1 ? 4 : discIdx >= 2 && discIdx <= 4 ? 2 : 3];

    p.towers.forEach(([tname, basements, typical], ti) => {
      const T = id("tw");
      db.towers.push({ id: T, company_id: C, project_id: P, name: tname, code: tname.replace(/\s/g, "").slice(0, 6).toUpperCase(), basements, typical_floors: typical, floor_height: 3.2, status: "active", created_at: ts + ti });
      const floors = generateFloors(basements, typical, 3.2).map((f, fi) => {
        const row = { id: id("fl"), company_id: C, project_id: P, tower_id: T, ...f, created_at: ts + String(fi).padStart(3, "0") };
        db.floors.push(row);
        return row;
      });
      // structure progresses floor by floor; finishing lags
      const startOffset = -200 + pi * 80 + ti * 30;
      floors.forEach((f, fi) => {
        for (const zn of ["Zone 1", "Zone 2"]) db.zones.push({ id: id("zn"), company_id: C, project_id: P, tower_id: T, floor_id: f.id, name: zn, created_at: ts });
        const phases: [number, string, number, number][] = [[0, "Structure", 0, 14], [1, "Blockwork", 50, 12], [4, "Plumbing first fix", 70, 10], [5, "Finishing", 110, 18]];
        for (const [discIdx, label, lag, dur] of phases) {
          const ps = startOffset + fi * 9 + lag, pe = ps + dur;
          const plannedPct = Math.max(0, Math.min(100, ((0 - ps) / (pe - ps + 1)) * 100));
          const progress = Math.max(0, Math.min(100, Math.round(plannedPct - rnd() * 18 + (rnd() > 0.7 ? 6 : 0))));
          const contract = contractFor(discIdx);
          const A = id("ac");
          db.activities.push({
            id: A, company_id: C, project_id: P, tower_id: T, floor_id: f.id, zone_id: null, discipline_id: disc[discIdx].id,
            contractor_id: contract?.contractor_id ?? null, predecessor_id: null, code: `${p.code}-${tname.slice(-1)}-${f.name}-${discIdx}`,
            name: `${f.name} ${label}`, planned_start: day(ps), planned_end: day(pe),
            actual_start: progress > 0 ? day(ps + Math.round(rnd() * 4)) : null, actual_end: progress >= 100 ? day(pe + Math.round(rnd() * 5)) : null,
            weight: discIdx === 0 ? 3 : 1, progress, status: progress >= 100 ? "completed" : progress > 0 ? "in_progress" : "not_started", created_at: ts,
          });
          for (const [code, desc, unit, qty, rate, di] of boqTemplate.filter((b) => b[5] === discIdx || (discIdx === 5 && b[5] === 3) || (discIdx === 1 && b[5] === 1))) {
            if (f.level_type === "roof" && di !== 0) continue;
            const q = Math.round(qty * (f.level_type === "basement" ? 1.3 : 1) * (0.9 + rnd() * 0.2));
            const approved = Math.round(q * (1 + (rnd() - 0.4) * 0.06));
            const B = id("bq");
            const executedTarget = +(approved * (progress / 100)).toFixed(2);
            db.boq_items.push({
              id: B, company_id: C, project_id: P, tower_id: T, floor_id: f.id, zone_id: null, discipline_id: disc[di].id, activity_id: A,
              contract_id: contract?.id ?? null, contractor_id: contract?.contractor_id ?? null,
              item_code: `${code}-${tname.slice(-1)}${f.name}`, description: `${desc} – ${tname} ${f.name}`, unit, contract_qty: q, approved_qty: approved,
              executed_qty: 0, unit_rate: rate, start_date: day(ps), completion_date: day(pe),
              status: progress >= 100 ? "completed" : progress > 0 ? "in_progress" : "not_started", created_at: ts + code,
            });
            // split executed qty into progress entries across the activity period
            if (executedTarget > 0) {
              const parts = 3;
              for (let k = 0; k < parts; k++) {
                const qtyPart = +(executedTarget / parts).toFixed(3);
                const dd = Math.min(-1, ps + Math.round(((k + 1) / parts) * dur));
                db.progress_entries.push({ id: id("pe"), company_id: C, project_id: P, boq_item_id: B, date: day(dd), quantity: qtyPart, note: "Site measurement", created_at: ts });
                const item = db.boq_items[db.boq_items.length - 1];
                item.executed_qty = +(item.executed_qty + qtyPart).toFixed(3);
              }
            }
          }
        }
      });
    });

    // contract values = sum of linked BOQ; payments & variations
    for (const c of contracts) {
      const items = db.boq_items.filter((b) => b.contract_id === c.id);
      c.original_value = Math.round(items.reduce((s, b) => s + b.contract_qty * b.unit_rate, 0));
      if (!c.original_value) continue;
      const advance = Math.round(c.original_value * 0.1);
      db.payments.push({ id: id("py"), company_id: C, project_id: P, contract_id: c.id, ref: `${c.contract_no}-ADV`, type: "advance", date: c.start_date ?? day(-180), gross_amount: advance, retention_amount: 0, advance_recovery: 0, net_amount: advance, status: "paid", created_at: ts } as never);
      const executed = items.reduce((s, b) => s + b.executed_qty * b.unit_rate, 0);
      let certified = 0, recovered = 0;
      for (let m = 5; m >= 1; m--) {
        const target = executed * ((6 - m) / 5) * 0.92;
        const gross = Math.round(target - certified);
        if (gross <= 0) continue;
        certified += gross;
        const retention = Math.round(gross * 0.05), recovery = Math.round(Math.min(advance - recovered, gross * 0.1));
        recovered += recovery;
        db.payments.push({ id: id("py"), company_id: C, project_id: P, contract_id: c.id, ref: `${c.contract_no}-IPC${6 - m}`, type: "progress", date: day(-m * 30), gross_amount: gross, retention_amount: retention, advance_recovery: recovery, net_amount: gross - retention - recovery, status: m === 1 ? "certified" : "paid", created_at: ts } as never);
      }
      if (rnd() > 0.4) db.contract_variations.push({ id: id("vo"), company_id: C, project_id: P, contract_id: c.id, ref: `${c.contract_no}-VO1`, description: "Additional works per revised drawings", amount: Math.round(c.original_value * (0.02 + rnd() * 0.05)), date: day(-60), status: "approved", created_at: ts } as never);
      if (rnd() > 0.6) db.contract_variations.push({ id: id("vo"), company_id: C, project_id: P, contract_id: c.id, ref: `${c.contract_no}-VO2`, description: "Design change – façade openings", amount: Math.round(c.original_value * 0.015), date: day(-10), status: "pending", created_at: ts } as never);
    }

    if (p.status !== "planning") {
      const mats: [string, string, number, number, number][] = [["Cement OPC 42.5", "ton", 95, 120, 60], ["Rebar Grade 60", "ton", 880, 80, 30], ["Ready-mix concrete C35", "m3", 110, 600, 0], ["Hollow blocks 20cm", "pcs", 0.55, 40000, 8000], ["Porcelain tiles 60x60", "m2", 18, 3000, 500]];
      for (const [name, unit, cost, monthlyIn, min] of mats) {
        const M = id("mt");
        db.materials.push({ id: M, company_id: C, project_id: P, name, code: name.slice(0, 3).toUpperCase(), unit, unit_cost: cost, min_stock: min, created_at: ts + name });
        for (let m = 6; m >= 0; m--) {
          const q = Math.round(monthlyIn * (0.8 + rnd() * 0.4));
          db.material_transactions.push({ id: id("mx"), company_id: C, project_id: P, material_id: M, tower_id: null, type: "in", quantity: q, date: day(-m * 30 - 3), ref: `GRN-${m}`, note: "", created_at: ts });
          db.material_transactions.push({ id: id("mx"), company_id: C, project_id: P, material_id: M, tower_id: null, type: "out", quantity: Math.round(q * (0.75 + rnd() * 0.3)), date: day(-m * 30 + 5 > -1 ? -1 : -m * 30 + 5), ref: `MIV-${m}`, note: "", created_at: ts });
        }
      }
    }
  });

  return db;
}
