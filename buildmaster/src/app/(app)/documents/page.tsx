"use client";
import { useI18n } from "@/lib/i18n";
import { Card, PageHeader } from "@/components/ui";
import { DocumentsPanel } from "@/components/documents-panel";

export default function DocumentsPage() {
  const { t } = useI18n();
  return (<div><PageHeader title={t("nav_documents")} /><Card><DocumentsPanel /></Card></div>);
}
