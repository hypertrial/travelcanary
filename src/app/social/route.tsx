import { ImageResponse } from "next/og";
import { approved, summaryForPage } from "@/lib/metadata";
export const dynamic = "force-dynamic";
export async function GET() {
  if (!approved(await summaryForPage().catch(() => null)))
    return new Response(null, { status: 404 });
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        background: "#07121b",
        color: "#edf6fb",
        padding: "84px",
        justifyContent: "space-between",
      }}
    >
      <div style={{ fontSize: 42, color: "#ffda60" }}>
        TravelCanary by Hypertrial Labs
      </div>
      <div style={{ fontSize: 84 }}>Where Did the Delay Go?</div>
      <div style={{ fontSize: 36, color: "#a4bac8" }}>
        Explore the evidence behind U.S. flight delays
      </div>
    </div>,
    { width: 1200, height: 630 },
  );
}
