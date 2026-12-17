import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";
import { releaseFetch, releaseId, staleEvent } from "./api/release";

if (releaseId) {
  window.fetch = releaseFetch(releaseId, window.fetch.bind(window), () =>
    window.dispatchEvent(new Event(staleEvent)));
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
