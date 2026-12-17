import type { Metadata } from "next";
import { readV2 } from "@/lib/v2";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const study = await readV2().catch(() => null);
  const indexable =
    process.env.TRAVELCANARY_INDEXABLE === "true" && study?.mode === "official";
  return {
    metadataBase: new URL("https://travelcanary.org"),
    title: {
      default: "TravelCanary | Airline Data, Examined",
      template: "%s | TravelCanary",
    },
    description:
      "Explore independent checks of airline reliability statistics and the evidence behind each finding.",
    robots: { index: indexable, follow: indexable },
    openGraph: {
      type: "website",
      title: "TravelCanary | Airline Data, Examined",
      description: "Explore airline statistics and their supporting evidence.",
      url: "https://travelcanary.org",
    },
  };
}
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
