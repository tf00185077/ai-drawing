import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";
import { releaseFetch, releaseId, staleEvent } from "./api/release";

if (releaseId) {
  const send = window.fetch.bind(window);
  window.fetch = releaseFetch(releaseId, send, () => window.dispatchEvent(new Event(staleEvent)),
    (build, epoch) => {
      void send("/__release/workbench", { cache: "no-store", redirect: "error",
        headers: { "X-AI-Drawing-Commit": build, "X-AI-Drawing-Epoch": epoch },
      }).catch(() => undefined);
    });
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
