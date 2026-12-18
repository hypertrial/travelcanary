declare module "airport-timezone" {
  const airports: ReadonlyArray<{
    code: string;
    timezone: string;
    countryCode: string;
  }>;
  export default airports;
}
