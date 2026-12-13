import { CricketIntelligencePlatform } from "./components/CricketIntelligencePlatform";
import { CloudWorkspace } from "./CloudWorkspace";

function App() {
  if (import.meta.env.VITE_CRICKET_CLOUD === "true") return <CloudWorkspace />;
  return <CricketIntelligencePlatform />;
}

export default App;
