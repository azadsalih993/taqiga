export type ID = string;

export interface Company { id: ID; name: string; code?: string; address?: string; phone?: string; currency: string; created_at?: string }
export interface Contractor { id: ID; company_id: ID; name: string; specialty?: string; phone?: string; email?: string; notes?: string }
export interface Discipline { id: ID; company_id: ID; name: string; code?: string }
export type ProjectStatus = "planning" | "active" | "on_hold" | "completed";
export interface Project {
  id: ID; company_id: ID; name: string; code?: string; location?: string; client?: string; status: ProjectStatus;
  budget: number; start_date?: string | null; end_date?: string | null; description?: string;
}
export interface Tower { id: ID; company_id?: ID; project_id: ID; name: string; code?: string; basements: number; typical_floors: number; floor_height: number; status?: string }
export type LevelType = "basement" | "ground" | "typical" | "roof";
export interface Floor { id: ID; company_id?: ID; project_id: ID; tower_id: ID; name: string; level_type: LevelType; level_no: number; elevation: number }
export interface Zone { id: ID; company_id?: ID; project_id: ID; tower_id?: ID | null; floor_id?: ID | null; name: string }
export type WorkStatus = "not_started" | "in_progress" | "completed" | "on_hold";
export interface Activity {
  id: ID; company_id?: ID; project_id: ID; tower_id?: ID | null; floor_id?: ID | null; zone_id?: ID | null;
  discipline_id?: ID | null; contractor_id?: ID | null; predecessor_id?: ID | null; code?: string; name: string;
  planned_start?: string | null; planned_end?: string | null; actual_start?: string | null; actual_end?: string | null;
  weight: number; progress: number; status: WorkStatus;
}
export interface Contract {
  id: ID; company_id?: ID; project_id: ID; tower_id?: ID | null; contractor_id?: ID | null; contract_no: string; scope?: string;
  contract_date?: string | null; start_date?: string | null; end_date?: string | null; original_value: number;
  retention_pct: number; advance_pct: number; status: "draft" | "active" | "completed" | "terminated"; notes?: string;
}
export interface Variation { id: ID; project_id: ID; contract_id: ID; ref?: string; description?: string; amount: number; date?: string | null; status: "pending" | "approved" | "rejected" }
export interface Payment {
  id: ID; project_id: ID; contract_id: ID; ref?: string; type: "advance" | "progress" | "final"; date?: string | null;
  gross_amount: number; retention_amount: number; advance_recovery: number; net_amount: number; status: "certified" | "paid";
}
export type Unit = "m" | "m2" | "m3" | "kg" | "ton" | "pcs" | "ls";
export const UNITS: Unit[] = ["m", "m2", "m3", "kg", "ton", "pcs", "ls"];
export interface BoqItem {
  id: ID; company_id?: ID; project_id: ID; tower_id?: ID | null; floor_id?: ID | null; zone_id?: ID | null;
  discipline_id?: ID | null; activity_id?: ID | null; contract_id?: ID | null; contractor_id?: ID | null;
  item_code: string; description: string; unit: Unit; contract_qty: number; approved_qty: number; executed_qty: number;
  unit_rate: number; start_date?: string | null; completion_date?: string | null; status: WorkStatus;
}
export interface ProgressEntry { id: ID; project_id: ID; boq_item_id: ID; date: string; quantity: number; note?: string }
export interface Material { id: ID; project_id: ID; name: string; code?: string; unit: string; unit_cost: number; min_stock: number }
export interface MaterialTx { id: ID; project_id: ID; material_id: ID; tower_id?: ID | null; type: "in" | "out"; quantity: number; date: string; ref?: string; note?: string }
export interface DocumentRow {
  id: ID; project_id: ID; tower_id?: ID | null; contract_id?: ID | null; category: "drawing" | "specification" | "contract" | "report" | "other";
  title: string; file_path: string; file_name?: string; size?: number; mime?: string; created_at?: string;
}

export interface Tables {
  companies: Company; contractors: Contractor; disciplines: Discipline; projects: Project; towers: Tower; floors: Floor;
  zones: Zone; activities: Activity; contracts: Contract; contract_variations: Variation; payments: Payment;
  boq_items: BoqItem; progress_entries: ProgressEntry; materials: Material; material_transactions: MaterialTx; documents: DocumentRow;
}
export type TableName = keyof Tables;

/** Tables whose company_id is derived from project_id */
export const PROJECT_CHILD_TABLES: TableName[] = [
  "towers", "floors", "zones", "activities", "contracts", "contract_variations", "payments",
  "boq_items", "progress_entries", "materials", "material_transactions", "documents",
];
