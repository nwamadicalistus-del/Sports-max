/**
 * useLiveTracking: owns the WebSocket connection to the backend's live
 * tracking endpoint and the frame-sampling loop during a recording session.
 *
 * Design note on frame rate: we deliberately sample at ~4-6 fps (not full
 * camera frame rate) before sending to the server. Server-side detection
 * (YOLO on CPU/modest GPU) cannot keep up with 30-60fps camera input for
 * multiple concurrent games, and the live overlay doesn't need it — a
 * player's on-screen box lagging by ~150-250ms is imperceptible for stat
 * tracking purposes, unlike say a first-person game HUD. If you have
 * GPU capacity to spare server-side, raise LIVE_SAMPLE_FPS.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../lib/api";

const LIVE_SAMPLE_FPS = 5;
const SAMPLE_INTERVAL_MS = 1000 / LIVE_SAMPLE_FPS;

export type LiveTrackedObject = {
  tracker_id: number;
  kind: "player" | "ball";
  bbox: [number, number, number, number]; // normalized x1,y1,x2,y2
  player_id: string | null;
  velocity: [number, number];
};

export type LiveFrameResult = {
  frame_index: number;
  timestamp_sec: number;
  objects: LiveTrackedObject[];
  new_stats: { event_type: string; tracker_id: number | null; value: number; confidence: number }[];
  new_flags: { event_type: string; tracker_id: number | null; reason: string; confidence: number }[];
};

export function useLiveTracking(gameId: string | null) {
  const [connected, setConnected] = useState(false);
  const [latestResult, setLatestResult] = useState<LiveFrameResult | null>(null);
  const [runningStats, setRunningStats] = useState<Record<string, number>>({});
  const [pendingFlags, setPendingFlags] = useState<LiveFrameResult["new_flags"]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const frameIndexRef = useRef(0);

  useEffect(() => {
    if (!gameId) return;

    const ws = new WebSocket(api.liveWsUrl(gameId));
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);

    ws.onmessage = (event) => {
      const data: LiveFrameResult = JSON.parse(event.data);
      setLatestResult(data);

      if (data.new_stats?.length) {
        setRunningStats((prev) => {
          const next = { ...prev };
          for (const s of data.new_stats) {
            next[s.event_type] = (next[s.event_type] || 0) + s.value;
          }
          return next;
        });
      }
      if (data.new_flags?.length) {
        setPendingFlags((prev) => [...prev, ...data.new_flags]);
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [gameId]);

  /**
   * Call this with a base64 JPEG string on each sampled camera frame.
   * The caller (camera screen) is responsible for throttling capture
   * to roughly SAMPLE_INTERVAL_MS — see CameraRecorder component.
   */
  const sendFrame = useCallback((jpegBase64: string) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;

    const frameIndex = frameIndexRef.current++;
    ws.send(
      JSON.stringify({
        frame_index: frameIndex,
        timestamp_sec: (frameIndex * SAMPLE_INTERVAL_MS) / 1000,
        jpeg_base64: jpegBase64,
      })
    );
  }, []);

  return {
    connected,
    latestResult,
    runningStats,
    pendingFlags,
    clearPendingFlags: () => setPendingFlags([]),
    sendFrame,
    sampleIntervalMs: SAMPLE_INTERVAL_MS,
  };
}
