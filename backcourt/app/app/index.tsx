import React, { useEffect, useState } from "react";
import { View, Text, FlatList, TouchableOpacity, StyleSheet, RefreshControl } from "react-native";
import { useRouter } from "expo-router";
import { api, Game } from "../lib/api";

export default function HomeScreen() {
  const router = useRouter();
  const [games, setGames] = useState<Game[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
    try {
      const data = await api.listGames();
      setGames(data);
    } catch (e) {
      console.warn("Failed to load games", e);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  const statusColor: Record<Game["status"], string> = {
    scheduled: "#6B7280",
    recording: "#EF4444",
    processing: "#F59E0B",
    completed: "#22C55E",
  };

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Backcourt</Text>
      <Text style={styles.subtitle}>Record games, track stats, manage your roster.</Text>

      <View style={styles.actionsRow}>
        <TouchableOpacity style={styles.primaryButton} onPress={() => router.push("/game/new")}>
          <Text style={styles.primaryButtonText}>+ New Game</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.secondaryButton} onPress={() => router.push("/roster")}>
          <Text style={styles.secondaryButtonText}>Manage Roster</Text>
        </TouchableOpacity>
      </View>

      <Text style={styles.sectionHeader}>Games</Text>
      <FlatList
        data={games}
        keyExtractor={(g) => g.id}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
        ListEmptyComponent={<Text style={styles.emptyText}>No games yet — create one to get started.</Text>}
        renderItem={({ item }) => (
          <TouchableOpacity
            style={styles.gameCard}
            onPress={() =>
              router.push(
                item.status === "completed" ? `/game/${item.id}/review` : `/game/${item.id}/record`
              )
            }
          >
            <View style={{ flex: 1 }}>
              <Text style={styles.gameTitle}>{item.title}</Text>
              {item.venue ? <Text style={styles.gameVenue}>{item.venue}</Text> : null}
            </View>
            <View style={[styles.statusPill, { backgroundColor: statusColor[item.status] }]}>
              <Text style={styles.statusText}>{item.status}</Text>
            </View>
          </TouchableOpacity>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, paddingTop: 60 },
  title: { color: "#fff", fontSize: 32, fontWeight: "800" },
  subtitle: { color: "#9CA3AF", fontSize: 14, marginTop: 4, marginBottom: 20 },
  actionsRow: { flexDirection: "row", gap: 12, marginBottom: 24 },
  primaryButton: { backgroundColor: "#22C55E", paddingVertical: 12, paddingHorizontal: 16, borderRadius: 10 },
  primaryButtonText: { color: "#0B0E14", fontWeight: "700" },
  secondaryButton: {
    borderColor: "#374151",
    borderWidth: 1,
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderRadius: 10,
  },
  secondaryButtonText: { color: "#fff", fontWeight: "600" },
  sectionHeader: { color: "#9CA3AF", fontSize: 13, fontWeight: "700", marginBottom: 10, textTransform: "uppercase" },
  emptyText: { color: "#6B7280", fontSize: 14 },
  gameCard: {
    backgroundColor: "#151A23",
    borderRadius: 12,
    padding: 16,
    marginBottom: 10,
    flexDirection: "row",
    alignItems: "center",
  },
  gameTitle: { color: "#fff", fontSize: 16, fontWeight: "700" },
  gameVenue: { color: "#9CA3AF", fontSize: 13, marginTop: 2 },
  statusPill: { paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999 },
  statusText: { color: "#0B0E14", fontSize: 11, fontWeight: "700", textTransform: "uppercase" },
});
