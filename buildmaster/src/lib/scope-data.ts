"use client";
import { useMemo } from "react";
import { useScope } from "@/components/providers";
import { useRows, byId } from "./hooks";
import type { TableName } from "./types";

/** Rows of a table filtered by the global company/project(/tower) scope. */
export function useScoped<T extends TableName>(table: T, opts: { tower?: boolean; eq?: Record<string, string | undefined> } = {}) {
  const s = useScope();
  const eq: Record<string, string | undefined> = {
    company_id: s.companyId || undefined,
    ...(table === "projects" ? { id: s.projectId || undefined } : { project_id: s.projectId || undefined }),
    ...(opts.tower && s.towerId ? { tower_id: s.towerId } : {}),
    ...opts.eq,
  };
  return useRows(table, { eq });
}

/** Lookup maps for the reference tables used across modules. */
export function useLookups() {
  const s = useScope();
  const projects = useRows("projects", { eq: { company_id: s.companyId || undefined } });
  const companies = useRows("companies");
  const towers = useScoped("towers");
  const floors = useScoped("floors");
  const zones = useScoped("zones");
  const disciplines = useRows("disciplines", { eq: { company_id: s.companyId || undefined } });
  const contractors = useRows("contractors", { eq: { company_id: s.companyId || undefined } });
  const contracts = useScoped("contracts");
  const activities = useScoped("activities");
  return useMemo(() => ({
    projects: projects.rows, companies: companies.rows, towers: towers.rows, floors: floors.rows, zones: zones.rows,
    disciplines: disciplines.rows, contractors: contractors.rows, contracts: contracts.rows, activities: activities.rows,
    project: byId(projects.rows), company: byId(companies.rows), tower: byId(towers.rows), floor: byId(floors.rows), zone: byId(zones.rows),
    discipline: byId(disciplines.rows), contractor: byId(contractors.rows), contract: byId(contracts.rows), activity: byId(activities.rows),
  }), [projects.rows, companies.rows, towers.rows, floors.rows, zones.rows, disciplines.rows, contractors.rows, contracts.rows, activities.rows]);
}
export type Lookups = ReturnType<typeof useLookups>;

export const opts = <T extends { id: string }>(rows: T[], label: (r: T) => string) => rows.map((r) => ({ value: r.id, label: label(r) }));
