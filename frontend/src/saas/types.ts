export type Json = Record<string, any>;
export type View = "overview" | "fixtures" | "analysis" | "lineups" | "evidence";
export type ApiRequest = (path: string, body?: unknown) => Promise<Json>;

export interface Readiness {
  status: string;
  modelArtifactsAvailable: number;
  qualified: boolean;
  fantasyCalibrated: boolean;
  rankCalibrated: boolean;
  workerOnline: boolean | null;
  specialistCohorts: number | null;
}

export function readinessFrom(value: Json): Readiness {
  return {
    status: String(value.status || "UNAVAILABLE"),
    modelArtifactsAvailable: Object.values(value.model_artifacts || {}).filter((item: any) => item?.available === true).length,
    qualified: value.qualified_production_model === true,
    fantasyCalibrated: value.full_fantasy_calibrated === true,
    rankCalibrated: value.contest_rank_calibration?.actual_calibration_established === true,
    workerOnline: typeof value.specialist_worker?.worker_online === "boolean" ? value.specialist_worker.worker_online : null,
    specialistCohorts: value.specialist_worker?.cohorts ? Object.values(value.specialist_worker.cohorts).filter((cohort: any) => cohort?.status === "verified_bundle").length : null,
  };
}

export function parseJsonObject(text: string): Json {
  const value = JSON.parse(text);
  if (!value || Array.isArray(value) || typeof value !== "object") throw new Error("A JSON object is required.");
  return value;
}
