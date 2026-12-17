import { renderToStaticMarkup } from "react-dom/server";
import { DiagnosticsPanel } from "../components/DiagnosticsPanel";

export function diagnosticsPanelRegression() {
  const markup = renderToStaticMarkup(<DiagnosticsPanel request={async () => ({})} />);
  if (!markup.includes("Model & Data Diagnostics")) throw new Error("Diagnostics title missing");
  if (!markup.includes("not predictive accuracy")) throw new Error("Research disclaimer missing");
  return "diagnostics panel contract verified";
}
