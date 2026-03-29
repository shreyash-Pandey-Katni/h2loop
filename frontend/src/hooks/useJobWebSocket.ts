import { useEffect, useRef } from "react";
import type { WsMessage } from "../types";

export function useJobWebSocket(
  jobId: string | null,
  onMessage: (msg: WsMessage) => void,
) {
  const cbRef = useRef(onMessage);
  cbRef.current = onMessage;

  useEffect(() => {
    if (!jobId) return;

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/${jobId}`);

    ws.onmessage = (e) => {
      try {
        cbRef.current(JSON.parse(e.data));
      } catch {
        // ignore malformed messages
      }
    };

    return () => ws.close();
  }, [jobId]);
}
