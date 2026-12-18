// Static reference data only. Never send a visitor's flight or location to a geocoder.
import airports from "airport-timezone";
export const dynamic = "force-static";
export function GET() {
  const zones = new Map<string, string | null>();
  for (const { code, timezone, countryCode } of airports) {
    if (
      !/^[A-Z]{3}$/.test(code) ||
      !["US", "PR", "VI", "GU", "AS", "MP"].includes(countryCode) ||
      !timezone
    )
      continue;
    const prior = zones.get(code);
    zones.set(
      code,
      prior === undefined || prior === timezone ? timezone : null,
    );
  }
  return Response.json(Object.fromEntries(zones), {
    headers: { "Cache-Control": "public, max-age=86400" },
  });
}
