import React, { useState } from "react";
import { View, Text, StyleSheet, ActivityIndicator, Alert } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { CameraRecorder } from "../../../components/CameraRecorder";
import { api } from "../../../lib/api";

export default function RecordGameScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [uploading, setUploading] = useState(false);

  const handleRecordingSaved = async (localUri: string) => {
    if (!id) return;
    setUploading(true);
    try {
      await api.uploadGameVideo(id, localUri, "game-recording.mp4");
      Alert.alert(
        "Recording uploaded",
        "The full stat-tracking pipeline is now processing the video in the background. This can take a while depending on game length — check back on the review screen.",
        [{ text: "View Review", onPress: () => router.replace(`/game/${id}/review`) }]
      );
    } catch (e) {
      Alert.alert("Upload failed", "Could not upload the recording. It's still saved on your device.");
    } finally {
      setUploading(false);
    }
  };

  if (uploading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#22C55E" />
        <Text style={styles.uploadingText}>Uploading recording...</Text>
      </View>
    );
  }

  if (!id) return null;

  return (
    <View style={styles.container}>
      <CameraRecorder gameId={id} onRecordingSaved={handleRecordingSaved} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  uploadingText: { color: "#9CA3AF", marginTop: 12 },
});
