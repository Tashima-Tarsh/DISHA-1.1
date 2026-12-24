import "./index.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ClerkProvider } from "@clerk/clerk-react";
import App from "./App";
import { resolveClerkPublishableKey } from "./saas/clerkConfig";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ClerkProvider publishableKey={resolveClerkPublishableKey()}>
      <App />
    </ClerkProvider>
  </StrictMode>
);
