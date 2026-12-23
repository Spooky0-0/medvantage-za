export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8010/api/v1";

let activeTenantId: string | null = null;

export function setActiveTenantId(id: string | null) {
  activeTenantId = id;
}

export function getActiveTenantId(): string | null {
  return activeTenantId;
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (activeTenantId) {
    headers["X-Tenant-Id"] = activeTenantId;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail =
        typeof err.detail === "string"
          ? err.detail
          : err.detail?.message || JSON.stringify(err.detail || err);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json();
}

export function formatZAR(val: number | null | undefined): string {
  const n = Number(val || 0);
  return (
    "R " +
    n.toLocaleString("en-ZA", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })
  );
}

export function formatZARCompact(val: number | null | undefined): string {
  const n = Number(val || 0);
  if (Math.abs(n) >= 1_000_000) return `R ${(n / 1_000_000).toFixed(2)}m`;
  if (Math.abs(n) >= 1_000) return `R ${(n / 1_000).toFixed(1)}k`;
  return formatZAR(n);
}

export function downloadExport(
  dataset: string,
  dimension: string,
  fmt: "xlsx" | "csv" = "xlsx"
) {
  const url = `${API_BASE}/intelligence/reports/export?dataset=${encodeURIComponent(
    dataset
  )}&dimension=${encodeURIComponent(dimension)}&fmt=${fmt}`;
  window.open(url, "_blank");
}
