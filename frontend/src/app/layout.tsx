import type { Metadata } from "next";
import "../styles/globals.css";

export const metadata: Metadata = {
  title: "Semantic Video Search",
  description: "Find any moment in your video archive with natural language.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
