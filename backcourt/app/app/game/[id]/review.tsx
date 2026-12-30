import React, { useCallback, useEffect, useState } from "react";
import {
  View, Text, StyleSheet, FlatList, TouchableOpacity, RefreshControl,
} from "react-native";
import { useLocalSearchParams } from "expo-router";
import { Video, ResizeMode } from "expo-av";
import {
  api, Game, StatEvent, FlaggedEvent, PlayerClip,
} from "../../../lib/api";
import { useAppStore } from "../../../lib/store";

type Tab = "stats" | "review" | "clips";

export default function GameReviewScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const reviewerName = useAppStore((s) => s.reviewerName);

  const [tab, setTab] = useState<Tab>("stats");
  const [game, setGame] = useState<Game | null>(null);
  const [stats, setStats] = useState<StatEvent[]>([]);
  const [flags, setFlags] = useState<FlaggedEvent[]>([]);
  const [clips, setClips] = useState<PlayerClip[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    const [g, s, f, c] = await Promise.all([
      api.getGame(id),
      api.getGameStats(id).catch(() => []),
      api.getGameFlags(id, "pending").catch(() => []),
      api.getGameClips(id).catch(() => []),
    ]);
    setGame(g);
    setStats(s);
    setFlags(f);
    setClips(c);
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  const handleReview = async (flagId: string, decision: "confirmed" | "rejected") => {
    if (!id) return;
    await api.reviewFlag(id, flagId, decision, reviewerName);
    setFlags((prev) => prev.filter((f) => f.id !== flagId));
  };

  if (!game) {
    return (
      <View style={styles.center}>
        <Text style={styles.dim}>Loading...</Text>
      </View>
    );
  }

  if (game.status === "processing") {
    return (
      <View style={styles.center}>
        <Text style={styles.dim}>
          Still processing this recording — detection, tracking, and clip generation take a
          few minutes depending on video length. Pull to refresh.
        </Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>{game.title}</Text>

      <View style={styles.tabRow}>
        {(["stats", "review", "clips"] as Tab[]).map((t) => (
          <TouchableOpacity key={t} style={[styles.tab, tab === t && styles.tabActive]} onPress={() => setTab(t)}>
            <Text style={[styles.tabText, tab === t && styles.tabTextActive]}>
              {t === "review" ? `Review (${flags.length})` : t[0].toUpperCase() + t.slice(1)}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {tab === "stats" && (
        <FlatList
          data={stats}
          keyExtractor={(s) => s.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
          ListEmptyComponent={<Text style={styles.dim}>No stat events recorded yet.</Text>}
          renderItem={({ item }) => (
            <View style={styles.row}>
              <Text style={styles.rowTitle}>{item.event_type.replace("_", " ")}</Text>
              <Text style={styles.rowMeta}>
                @{item.timestamp_sec.toFixed(1)}s · confidence {(item.confidence * 100).toFixed(0)}%
              </Text>
            </View>
          )}
        />
      )}

      {tab === "review" && (
        <FlatList
          data={flags}
          keyExtractor={(f) => f.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
          ListEmptyComponent={
            <Text style={styles.dim}>
              No pending candidate events. Traveling/foul flags will appear here for confirmation
              as the CV pipeline detects them — none of these are automatically counted as official calls.
            </Text>
          }
          renderItem={({ item }) => (
            <View style={styles.flagCard}>
              <Text style={styles.flagType}>{item.event_type.replace(/_/g, " ")}</Text>
              <Text style={styles.flagReason}>{item.reason}</Text>
              <Text style={styles.rowMeta}>@{item.timestamp_sec.toFixed(1)}s</Text>
              <View style={styles.flagActions}>
                <TouchableOpacity style={styles.rejectButton} onPress={() => handleReview(item.id, "rejected")}>
                  <Text style={styles.rejectText}>Reject</Text>
                </TouchableOpacity>
                <TouchableOpacity style={styles.confirmButton} onPress={() => handleReview(item.id, "confirmed")}>
                  <Text style={styles.confirmText}>Confirm</Text>
                </TouchableOpacity>
              </View>
            </View>
          )}
        />
      )}

      {tab === "clips" && (
        <FlatList
          data={clips}
          keyExtractor={(c) => c.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
          ListEmptyComponent={<Text style={styles.dim}>No clips generated yet.</Text>}
          renderItem={({ item }) => (
            <View style={styles.clipCard}>
              <Video
                source={{ uri: `${api.baseUrl}${item.clip_url.startsWith("/") ? item.clip_url : `/${item.clip_url}`}` }}
                style={styles.clipVideo}
                useNativeControls
                resizeMode={ResizeMode.CONTAIN}
              />
              <Text style={styles.rowMeta}>
                {item.start_sec.toFixed(0)}s – {item.end_sec.toFixed(0)}s · {item.clip_type}
              </Text>
            </View>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24 },
  dim: { color: "#6B7280", fontSize: 14, textAlign: "center", lineHeight: 20 },
  title: { color: "#fff", fontSize: 22, fontWeight: "800", marginBottom: 16 },
  tabRow: { flexDirection: "row", gap: 8, marginBottom: 16 },
  tab: { paddingVertical: 8, paddingHorizontal: 14, borderRadius: 999, backgroundColor: "#151A23" },
  tabActive: { backgroundColor: "#22C55E" },
  tabText: { color: "#9CA3AF", fontWeight: "600", fontSize: 13 },
  tabTextActive: { color: "#0B0E14" },
  row: {
    backgroundColor: "#151A23", borderRadius: 10, padding: 12, marginBottom: 8,
  },
  rowTitle: { color: "#fff", fontWeight: "700", textTransform: "capitalize" },
  rowMeta: { color: "#6B7280", fontSize: 12, marginTop: 4 },
  flagCard: {
    backgroundColor: "#151A23", borderRadius: 10, padding: 14, marginBottom: 10,
    borderColor: "#F97316", borderWidth: 1,
  },
  flagType: { color: "#F97316", fontWeight: "800", textTransform: "capitalize", marginBottom: 4 },
  flagReason: { color: "#D1D5DB", fontSize: 13, lineHeight: 18, marginBottom: 6 },
  flagActions: { flexDirection: "row", gap: 10, marginTop: 8 },
  rejectButton: {
    flex: 1, paddingVertical: 10, borderRadius: 8, alignItems: "center",
    borderWidth: 1, borderColor: "#374151",
  },
  rejectText: { color: "#9CA3AF", fontWeight: "700" },
  confirmButton: { flex: 1, paddingVertical: 10, borderRadius: 8, alignItems: "center", backgroundColor: "#22C55E" },
  confirmText: { color: "#0B0E14", fontWeight: "700" },
  clipCard: { marginBottom: 20 },
  clipVideo: { width: "100%", height: 220, backgroundColor: "#000", borderRadius: 10 },
});
