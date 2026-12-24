const LIVE_CLERK_KEY = "pk_live_Y2xlcmsuYXV0aC50aGVuaXRpc2hrci5pbiQ";
const DEV_CLERK_KEY = "pk_test_YW1wbGUtc3RpbmtidWctOTA4Mi5jbGVyay5hY2NvdW50cy5kZXYk";

export function resolveClerkPublishableKey(): string {
  const envKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;
  if (typeof envKey === "string" && envKey.startsWith("pk_")) return envKey;
  if (typeof window !== "undefined" && window.location.hostname.endsWith("thenitishkr.in")) {
    return LIVE_CLERK_KEY;
  }
  return DEV_CLERK_KEY;
}
