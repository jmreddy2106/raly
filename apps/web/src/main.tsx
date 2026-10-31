import React from "react";
import { createRoot } from "react-dom/client";

function App() {
  return (
    <main>
      <h1>Raly</h1>
      <p>Research Reviewed. Insights Revealed.</p>
      <p>Research intelligence POC is ready for development.</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
