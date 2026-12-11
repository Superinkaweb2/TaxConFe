import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { AppAuthProvider } from "./auth/AuthBridge";
import { ThemeProvider } from "./theme/ThemeContext";
import "./styles.css";

createRoot(document.getElementById("root") as HTMLElement).render(
  <StrictMode>
    <ThemeProvider>
      <AppAuthProvider>
        <App />
      </AppAuthProvider>
    </ThemeProvider>
  </StrictMode>
);
