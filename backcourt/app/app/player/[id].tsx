import React, { useEffect, useState } from "react";
import { View, Text, StyleSheet, TouchableOpacity, Image, Alert } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { api, Player } from "../../lib/api";

export default function PlayerDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [player, setPlayer] = useState<Player | null>(null);

  useEffect(() => {
    if (id) api.getPlayer(id).then(setPlayer).catch(console.warn);
  }, [id]);

  const handleUploadPhoto = async () => {
    // NOTE: full image-picker integration (expo-image-picker) is a one-line
    // addition; kept minimal here to avoid pulling in a permissions flow
    // that isn't the focus of this screen. Swap in expo-image-picker's
    // launchImageLibraryAsync() to let the user choose a photo, then pass
    // the resulting uri here.
    Alert.alert(
      "Add expo-image-picker",
      "Wire this button to expo-image-picker's launchImageLibraryAsync(), then call api.uploadPlayerPhoto(player.id, uri, fileName)."
    );
  };

  if (!player) {
    return (
      <View style={styles.container}>
        <Text style={styles.loading}>Loading...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        {player.reference_photo_url ? (
          <Image source={{ uri: player.reference_photo_url }} style={styles.photo} />
        ) : (
          <View style={[styles.photo, styles.photoPlaceholder]}>
            <Text style={styles.jerseyLarge}>{player.jersey_number}</Text>
          </View>
        )}
        <Text style={styles.name}>{player.full_name}</Text>
        <Text style={styles.meta}>
          #{player.jersey_number} {player.position ? `· ${player.position}` : ""}
        </Text>
      </View>

      <TouchableOpacity style={styles.button} onPress={handleUploadPhoto}>
        <Text style={styles.buttonText}>Upload Reference Photo</Text>
      </TouchableOpacity>

      <Text style={styles.helpText}>
        The reference photo helps with roster management. Player identification during
        games is primarily done by reading jersey numbers from the video — make sure
        this player's jersey number stays accurate above.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20 },
  loading: { color: "#9CA3AF" },
  header: { alignItems: "center", marginTop: 20, marginBottom: 24 },
  photo: { width: 120, height: 120, borderRadius: 60, marginBottom: 16 },
  photoPlaceholder: { backgroundColor: "#1F2937", alignItems: "center", justifyContent: "center" },
  jerseyLarge: { color: "#22C55E", fontSize: 36, fontWeight: "800" },
  name: { color: "#fff", fontSize: 22, fontWeight: "800" },
  meta: { color: "#9CA3AF", fontSize: 14, marginTop: 4 },
  button: {
    backgroundColor: "#151A23",
    borderColor: "#374151",
    borderWidth: 1,
    padding: 14,
    borderRadius: 10,
    alignItems: "center",
    marginBottom: 16,
  },
  buttonText: { color: "#fff", fontWeight: "600" },
  helpText: { color: "#6B7280", fontSize: 12, lineHeight: 18 },
});
