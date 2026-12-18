import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://travelcanary.org"),
  title: {
    default: "TravelCanary by Hypertrial",
    template: "%s | TravelCanary by Hypertrial",
  },
  description:
    "Explore independent checks of airline reliability statistics and the evidence behind each finding.",
  robots: { index: false, follow: false },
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
