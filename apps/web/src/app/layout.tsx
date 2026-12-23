import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MedVantage ZA — South African Medical Practice ERP & Revenue Intelligence",
  description:
    "Multi-niche South African Medical Practice Management ERP, Pluggable EDI Switching, Revenue Leakage Auditor & Practice Intelligence Platform.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
