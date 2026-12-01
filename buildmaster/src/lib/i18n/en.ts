const en = {
  appName: "BuildMaster AI", tagline: "Construction Project Management",
  // nav
  nav_dashboard: "Dashboard", nav_companies: "Companies", nav_projects: "Projects", nav_boq: "BOQ & Quantities",
  nav_contracts: "Contracts", nav_schedule: "Schedule & Progress", nav_materials: "Materials", nav_documents: "Documents",
  nav_ai: "AI Assistant", nav_settings: "Settings", nav_contractors: "Contractors",
  // common
  add: "Add", edit: "Edit", delete: "Delete", save: "Save", cancel: "Cancel", close: "Close", search: "Search…",
  actions: "Actions", all: "All", none: "—", yes: "Yes", no: "No", loading: "Loading…", noData: "No records yet",
  confirmDelete: "Delete this record? Linked records may also be removed.", details: "Details", back: "Back",
  exportExcel: "Export Excel", importExcel: "Import Excel", downloadTemplate: "Template", total: "Total", filters: "Filters",
  clearFilters: "Clear", from: "From", to: "To", rows: "rows", page: "Page", of: "of", required: "Required",
  name: "Name", code: "Code", status: "Status", date: "Date", notes: "Notes", description: "Description", type: "Type",
  amount: "Amount", reference: "Reference", phone: "Phone", email: "Email", address: "Address", currency: "Currency",
  open: "Open", upload: "Upload", file: "File", category: "Category", generate: "Generate", selectProjectFirst: "Select a project first",
  imported: "Imported {n} rows", importErrors: "{n} rows skipped", saved: "Saved", deleted: "Deleted",
  // auth
  signIn: "Sign in", signUp: "Create account", signOut: "Sign out", password: "Password", noAccount: "No account?",
  haveAccount: "Already have an account?", demoMode: "Demo mode", demoHint: "Running without Supabase — data is stored in this browser. Any email/password signs you in.",
  checkEmail: "Account created. Check your email to confirm, then sign in.",
  // hierarchy
  company: "Company", project: "Project", tower: "Tower", floor: "Floor", zone: "Zone", discipline: "Discipline",
  activity: "Activity", contractor: "Contractor", contract: "Contract", allCompanies: "All companies", allProjects: "All projects", allTowers: "All towers",
  companies: "Companies", projects: "Projects", towers: "Towers", floors: "Floors", zones: "Zones", disciplines: "Disciplines", contractors: "Contractors",
  // project
  location: "Location", client: "Client", budget: "Budget", startDate: "Start Date", endDate: "End Date", specialty: "Specialty",
  st_planning: "Planning", st_active: "Active", st_on_hold: "On hold", st_completed: "Completed", st_not_started: "Not started",
  st_in_progress: "In progress", st_draft: "Draft", st_terminated: "Terminated", st_pending: "Pending", st_approved: "Approved",
  st_rejected: "Rejected", st_certified: "Certified", st_paid: "Paid",
  basements: "Basements", typicalFloors: "Typical floors", floorHeight: "Floor height (m)", elevation: "Elevation (m)",
  levelType: "Level type", lt_basement: "Basement", lt_ground: "Ground", lt_typical: "Typical", lt_roof: "Roof", levelNo: "Level no.",
  generateFloors: "Generate floors", generateFloorsHint: "Creates basement, ground, typical and roof floors with elevations. Existing floors of this tower are kept.",
  structure: "Project structure", overview: "Overview",
  // dashboard
  totalProjects: "Total Projects", activeProjects: "Active Projects", totalTowers: "Total Towers", overallProgress: "Overall Progress",
  plannedProgress: "Planned Progress", actualProgress: "Actual Progress", totalContractValue: "Total Contract Value",
  totalPayments: "Total Payments", remainingBudget: "Remaining Budget", delayedActivities: "Delayed Activities",
  upcomingActivities: "Upcoming Activities (14 days)", materialStock: "Material Stock Summary", monthlyProgress: "Monthly construction progress (executed value)",
  plannedVsActual: "Planned vs actual progress", financialPerformance: "Project financial performance", materialConsumption: "Material consumption (value)",
  contractorPerformance: "Contractor performance", planned: "Planned", actual: "Actual", executedValue: "Executed Value",
  paid: "Paid", contractValue: "Contract Value", lowStock: "Low stock", variance: "Variance",
  // boq
  itemCode: "Item Code", unit: "Unit", contractQty: "Contract Qty", approvedQty: "Approved Qty", executedQty: "Executed Qty",
  remainingQty: "Remaining Qty", unitRate: "Unit Rate", totalContractValue_short: "Contract Value", remainingValue: "Remaining Value",
  progress: "Progress", completionDate: "Completion Date", contractRef: "Contract Ref.", progressEntries: "Progress entries (executed quantities)",
  addProgress: "Record executed qty", quantity: "Quantity", boqItem: "BOQ Item", boqItems: "BOQ items",
  u_m: "m", u_m2: "m²", u_m3: "m³", u_kg: "kg", u_ton: "ton", u_pcs: "piece", u_ls: "lump sum",
  // contracts
  contractNo: "Contract No.", scope: "Scope of Work", contractDate: "Contract Date", originalValue: "Original Contract Value",
  originalValueHint: "Leave 0 to use the total of linked BOQ items", approvedVariations: "Approved Variations", revisedValue: "Revised Contract Value",
  advancePayments: "Advance Payments", progressPayments: "Progress Payments", retention: "Retention", retentionPct: "Retention %",
  advancePct: "Advance recovery %", outstanding: "Outstanding Balance", variations: "Variations", payments: "Payments",
  grossAmount: "Gross Amount", retentionAmount: "Retention", advanceRecovery: "Advance Recovery", netAmount: "Net Amount",
  pt_advance: "Advance", pt_progress: "Progress (IPC)", pt_final: "Final", contractItems: "Contract items (linked BOQ)",
  contractDocuments: "Contract documents", netPaid: "Net Paid", advanceOutstanding: "Advance not yet recovered", autoCalc: "Auto-calculate deductions",
  // schedule
  activities: "Activities", plannedStart: "Planned Start", plannedEnd: "Planned End", actualStart: "Actual Start", actualEnd: "Actual End",
  weight: "Weight", predecessor: "Predecessor", delayed: "Delayed", onTrack: "On track", gantt: "Gantt", table: "Table", today: "Today",
  onlyDelayed: "Only delayed",
  // materials
  materials: "Materials", unitCost: "Unit Cost", minStock: "Min. Stock", stockIn: "Received", stockOut: "Consumed", balance: "Balance",
  stockValue: "Stock Value", transactions: "Transactions", tx_in: "Receipt (in)", tx_out: "Issue (out)", addTransaction: "Add transaction",
  // documents
  documents: "Documents", title: "Title", size: "Size", uploaded: "Uploaded", dc_drawing: "Drawing", dc_specification: "Specification",
  dc_contract: "Contract", dc_report: "Report", dc_other: "Other",
  // ai
  aiTitle: "AI Construction Assistant", aiHint: "Ask about progress, delays, cash flow, BOQ quantities or contractor performance. The assistant reads a summary of the selected project.",
  aiPlaceholder: "e.g. Which activities are delayed and what is the cost impact?", send: "Send", aiNotConfigured: "AI is not configured: set OPENAI_API_KEY on the server.",
  aiSuggest1: "Summarize project status for a weekly report", aiSuggest2: "Which contractors are behind schedule?", aiSuggest3: "Forecast remaining cost and cash flow risks",
  // settings
  language: "Language", dataSource: "Data source", resetDemo: "Reset demo data", resetDemoConfirm: "Replace all demo data with the original sample?",
  supabaseConnected: "Connected to Supabase", collapse: "Collapse",
};
export type Dict = typeof en;
export type DictKey = keyof Dict;
export default en;
