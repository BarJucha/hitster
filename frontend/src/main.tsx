import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "@/App";
import "@/styles/theme.css";

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Brak elementu #root w dokumencie HTML.");
}

createRoot(rootElement).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
