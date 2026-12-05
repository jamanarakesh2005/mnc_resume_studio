import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MNC Resume Studio",
  description: "Create truthful, job-specific, ATS-friendly fresher resumes.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
