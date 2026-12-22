import type { ApiRequest, Json } from "./types";

export async function matchdayResult(request: ApiRequest, payload: Json, onPending = () => {},
  sleep = (ms: number) => new Promise<void>(resolve => setTimeout(resolve, ms))): Promise<Json> {
  for (let attempt = 0; attempt < 5; attempt++) {
    const result = await request("model/matchday", payload);
    if (result.specialist_runtime?.status !== "worker_pending") {
      if (!Array.isArray(result.players) || result.players.length !== 22) throw new Error("No complete player simulation was returned.");
      return result;
    }
    if (attempt < 4) {
      onPending();
      const delay = Number(result.retry_after_seconds);
      await sleep(1000 * (Number.isFinite(delay) ? Math.max(1, Math.min(5, delay)) : 2));
    }
  }
  throw new Error("Trained model worker is still processing. Retry analysis.");
}
