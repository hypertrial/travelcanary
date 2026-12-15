import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TravelCanary | Airline data, examined",
  description:
    "An independent examination of published airline reliability data.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
