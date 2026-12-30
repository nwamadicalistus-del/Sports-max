/**
 * CameraRecorder: the core recording screen component.
 *
 * Two things happen concurrently while recording:
 *  1. expo-camera records the full-quality video to disk (for later upload
 *     and full-pipeline processing — see games.py upload endpoint).
 *  2. A lower-frequency sampling loop grabs still frames, downsizes/compresses
 *     them, and streams them to the backend's live WebSocket for the
 *     real-time overlay (see useLiveTracking).
 *
 * These are intentionally decoupled: the live overlay is a best-effort,
 * lower-fidelity preview. The authoritative stats come from processing
 * the saved full-quality recording afterward.
 */
import React, { useEffect, useRef, useState } from "react";
import { View, StyleSheet, Text, TouchableOpacity, useWindowDimensions } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import * as FileSystem from "expo-file-system";

import { TrackingOverlay } from "./TrackingOverlay";
import { useLiveTracking } from "../hooks/useLiveTracking";
import { api } from "../lib/api";

type Props = {
  gameId: string;
  playerNamesById?: Record<string, string>;
  onRecordingSaved: (localUri: string) => void;
};

export function CameraRecorder({ gameId, playerNamesById, onRecordingSaved }: Props) {
  const [permission, requestPermission] = useCameraPermissions();
  const [isRecording, setIsRecording] = useState(false);
  const cameraRef = useRef<CameraView | null>(null);
  const sampleTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const { width } = useWindowDimensions();
  const height = Math.round((width * 16) / 9);

  const { connected, latestResult, runningStats, pendingFlags, clearPendingFlags, sendFrame, sampleIntervalMs } =
    useLiveTracking(gameId);

  useEffect(() => {
    if (!permission?.granted) {
      requestPermission();
    }
  }, [permission]);

  const startSamplingLoop = () => {
    sampleTimerRef.current = setInterval(async () => {
      if (!cameraRef.current) return;
      try {
        const photo = await cameraRef.current.takePictureAsync({
          quality: 0.3,
          base64: true,
          skipProcessing: true,
        });
        if (photo?.base64) {
          sendFrame(photo.base64);
        }
      } catch {
        // Dropped frame is fine — the next tick will try again.
      }
    }, sampleIntervalMs);
  };

  const stopSamplingLoop = () => {
    if (sampleTimerRef.current) {
      clearInterval(sampleTimerRef.current);
      sampleTimerRef.current = null;
    }
  };

  const handleStartRecording = async () => {
    if (!cameraRef.current) return;
    setIsRecording(true);
    startSamplingLoop();

    try {
      const video = await cameraRef.current.recordAsync({ maxDuration: 60 * 60 });
      if (video?.uri) {
        onRecordingSaved(video.uri);
      }
    } finally {
      setIsRecording(false);
      stopSamplingLoop();
    }
  };

  const handleStopRecording = () => {
    cameraRef.current?.stopRecording();
  };

  useEffect(() => stopSamplingLoop, []);

  if (!permission) return <View />;
  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text style={styles.permissionText}>Camera access is needed to record games.</Text>
        <TouchableOpacity style={styles.button} onPress={requestPermission}>
          <Text style={styles.buttonText}>Grant permission</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <View style={{ width, height }}>
      <CameraView ref={cameraRef} style={StyleSheet.absoluteFill} mode="video" facing="back" />

      {latestResult && (
        <TrackingOverlay
          objects={latestResult.objects}
          width={width}
          height={height}
          playerNamesById={playerNamesById}
        />
      )}

      <View style={styles.statBar}>
        <Text style={styles.statText}>
          {connected ? "🟢 Live tracking" : "🔴 Connecting..."}
        </Text>
        {Object.entries(runningStats).map(([type, value]) => (
          <Text key={type} style={styles.statText}>
            {type.replace("_", " ")}: {value}
          </Text>
        ))}
      </View>

      {pendingFlags.length > 0 && (
        <View style={styles.flagBanner}>
          <Text style={styles.flagText}>
            ⚠ {pendingFlags.length} candidate event(s) flagged for review — confirm in game summary after recording.
          </Text>
          <TouchableOpacity onPress={clearPendingFlags}>
            <Text style={styles.flagDismiss}>Dismiss</Text>
          </TouchableOpacity>
        </View>
      )}

      <View style={styles.controls}>
        {!isRecording ? (
          <TouchableOpacity style={styles.recordButton} onPress={handleStartRecording}>
            <Text style={styles.buttonText}>Start Recording</Text>
          </TouchableOpacity>
        ) : (
          <TouchableOpacity style={styles.stopButton} onPress={handleStopRecording}>
            <Text style={styles.buttonText}>Stop</Text>
          </TouchableOpacity>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24 },
  permissionText: { color: "#fff", marginBottom: 12, textAlign: "center" },
  button: { backgroundColor: "#22C55E", padding: 12, borderRadius: 8 },
  buttonText: { color: "#fff", fontWeight: "600" },
  statBar: {
    position: "absolute",
    top: 12,
    left: 12,
    right: 12,
    backgroundColor: "rgba(0,0,0,0.55)",
    borderRadius: 8,
    padding: 8,
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 12,
  },
  statText: { color: "#fff", fontSize: 13, fontWeight: "600" },
  flagBanner: {
    position: "absolute",
    top: 60,
    left: 12,
    right: 12,
    backgroundColor: "rgba(249,115,22,0.9)",
    borderRadius: 8,
    padding: 8,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  flagText: { color: "#111", fontSize: 12, flex: 1 },
  flagDismiss: { color: "#111", fontWeight: "700", marginLeft: 8 },
  controls: {
    position: "absolute",
    bottom: 24,
    left: 0,
    right: 0,
    alignItems: "center",
  },
  recordButton: {
    backgroundColor: "#EF4444",
    paddingVertical: 14,
    paddingHorizontal: 32,
    borderRadius: 999,
  },
  stopButton: {
    backgroundColor: "#374151",
    paddingVertical: 14,
    paddingHorizontal: 32,
    borderRadius: 999,
  },
});
