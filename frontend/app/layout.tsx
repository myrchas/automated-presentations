import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ReportGen — Automated Business Reports",
  description:
    "Upload a CSV + write a prompt. Get a polished PowerPoint or PDF report in seconds.",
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
