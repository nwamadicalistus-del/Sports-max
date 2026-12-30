import React, { useEffect, useState } from "react";
import { View, Text, TextInput, TouchableOpacity, StyleSheet, FlatList, Alert } from "react-native";
import { useRouter } from "expo-router";
import { api, Player } from "../../lib/api";

export default function NewGameScreen() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [venue, setVenue] = useState("");
  const [players, setPlayers] = useState<Player[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  useEffect(() => {
    api.listPlayers().then(setPlayers).catch(console.warn);
  }, []);

  const toggleSelected = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleCreate = async () => {
    if (!title.trim()) {
      Alert.alert("Missing title", "Give the game a title.");
      return;
    }
    try {
      const game = await api.createGame({
        title: title.trim(),
        venue: venue.trim() || undefined,
        player_ids: Array.from(selectedIds),
      });
      router.replace(`/game/${game.id}/record`);
    } catch (e) {
      Alert.alert("Error", "Could not create game. Is the backend running?");
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.title}>New Game</Text>

      <TextInput
        style={styles.input}
        placeholder="Game title (e.g. Eagles vs Hawks)"
        placeholderTextColor="#6B7280"
        value={title}
        onChangeText={setTitle}
      />
      <TextInput
        style={styles.input}
        placeholder="Venue (optional)"
        placeholderTextColor="#6B7280"
        value={venue}
        onChangeText={setVenue}
      />

      <Text style={styles.sectionHeader}>Select Players ({selectedIds.size} selected)</Text>
      <FlatList
        data={players}
        keyExtractor={(p) => p.id}
        ListEmptyComponent={
          <Text style={styles.emptyText}>No players in roster yet — add players first.</Text>
        }
        renderItem={({ item }) => {
          const selected = selectedIds.has(item.id);
          return (
            <TouchableOpacity
              style={[styles.playerRow, selected && styles.playerRowSelected]}
              onPress={() => toggleSelected(item.id)}
            >
              <Text style={styles.playerJersey}>#{item.jersey_number}</Text>
              <Text style={styles.playerName}>{item.full_name}</Text>
              {selected && <Text style={styles.checkmark}>✓</Text>}
            </TouchableOpacity>
          );
        }}
      />

      <TouchableOpacity style={styles.createButton} onPress={handleCreate}>
        <Text style={styles.createButtonText}>Create & Start Recording</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20 },
  title: { color: "#fff", fontSize: 24, fontWeight: "800", marginBottom: 20 },
  input: {
    backgroundColor: "#151A23",
    borderRadius: 10,
    padding: 14,
    color: "#fff",
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "#1F2937",
  },
  sectionHeader: { color: "#9CA3AF", fontSize: 13, fontWeight: "700", marginVertical: 12, textTransform: "uppercase" },
  emptyText: { color: "#6B7280" },
  playerRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: "#151A23",
    padding: 12,
    borderRadius: 10,
    marginBottom: 8,
    borderWidth: 1,
    borderColor: "#1F2937",
  },
  playerRowSelected: { borderColor: "#22C55E" },
  playerJersey: { color: "#22C55E", fontWeight: "800", width: 36 },
  playerName: { color: "#fff", flex: 1, fontWeight: "600" },
  checkmark: { color: "#22C55E", fontWeight: "800", fontSize: 16 },
  createButton: { backgroundColor: "#22C55E", padding: 16, borderRadius: 12, alignItems: "center", marginTop: 16 },
  createButtonText: { color: "#0B0E14", fontWeight: "800", fontSize: 15 },
});
