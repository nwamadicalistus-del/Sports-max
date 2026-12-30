import React, { useEffect, useState } from "react";
import {
  View, Text, FlatList, TouchableOpacity, StyleSheet, TextInput, Modal, Alert,
} from "react-native";
import { useRouter } from "expo-router";
import { api, Player } from "../lib/api";

export default function RosterScreen() {
  const router = useRouter();
  const [players, setPlayers] = useState<Player[]>([]);
  const [modalVisible, setModalVisible] = useState(false);

  const [name, setName] = useState("");
  const [jersey, setJersey] = useState("");
  const [position, setPosition] = useState("");

  const load = async () => {
    try {
      const data = await api.listPlayers();
      setPlayers(data);
    } catch (e) {
      console.warn("Failed to load players", e);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleAddPlayer = async () => {
    if (!name.trim() || !jersey.trim()) {
      Alert.alert("Missing info", "Name and jersey number are required.");
      return;
    }
    try {
      await api.createPlayer({
        full_name: name.trim(),
        jersey_number: parseInt(jersey, 10),
        position: position.trim() || null,
      });
      setName("");
      setJersey("");
      setPosition("");
      setModalVisible(false);
      load();
    } catch (e) {
      Alert.alert("Error", "Could not create player. Is the backend running?");
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.headerRow}>
        <Text style={styles.title}>Roster</Text>
        <TouchableOpacity style={styles.addButton} onPress={() => setModalVisible(true)}>
          <Text style={styles.addButtonText}>+ Add Player</Text>
        </TouchableOpacity>
      </View>

      <FlatList
        data={players}
        keyExtractor={(p) => p.id}
        ListEmptyComponent={<Text style={styles.emptyText}>No players yet. Add your first player.</Text>}
        renderItem={({ item }) => (
          <TouchableOpacity style={styles.playerCard} onPress={() => router.push(`/player/${item.id}`)}>
            <View style={styles.jerseyBadge}>
              <Text style={styles.jerseyNumber}>{item.jersey_number}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.playerName}>{item.full_name}</Text>
              {item.position ? <Text style={styles.playerMeta}>{item.position}</Text> : null}
            </View>
          </TouchableOpacity>
        )}
      />

      <Modal visible={modalVisible} animationType="slide" transparent>
        <View style={styles.modalOverlay}>
          <View style={styles.modalCard}>
            <Text style={styles.modalTitle}>Add Player</Text>
            <TextInput
              style={styles.input}
              placeholder="Full name"
              placeholderTextColor="#6B7280"
              value={name}
              onChangeText={setName}
            />
            <TextInput
              style={styles.input}
              placeholder="Jersey number"
              placeholderTextColor="#6B7280"
              value={jersey}
              onChangeText={setJersey}
              keyboardType="number-pad"
            />
            <TextInput
              style={styles.input}
              placeholder="Position (optional, e.g. PG)"
              placeholderTextColor="#6B7280"
              value={position}
              onChangeText={setPosition}
            />
            <View style={styles.modalActions}>
              <TouchableOpacity style={styles.cancelButton} onPress={() => setModalVisible(false)}>
                <Text style={styles.cancelButtonText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity style={styles.saveButton} onPress={handleAddPlayer}>
                <Text style={styles.saveButtonText}>Save</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, paddingTop: 20 },
  headerRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 20 },
  title: { color: "#fff", fontSize: 24, fontWeight: "800" },
  addButton: { backgroundColor: "#22C55E", paddingVertical: 10, paddingHorizontal: 14, borderRadius: 10 },
  addButtonText: { color: "#0B0E14", fontWeight: "700" },
  emptyText: { color: "#6B7280", fontSize: 14, marginTop: 20 },
  playerCard: {
    backgroundColor: "#151A23",
    borderRadius: 12,
    padding: 14,
    marginBottom: 10,
    flexDirection: "row",
    alignItems: "center",
    gap: 14,
  },
  jerseyBadge: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: "#1F2937",
    alignItems: "center",
    justifyContent: "center",
  },
  jerseyNumber: { color: "#22C55E", fontWeight: "800", fontSize: 16 },
  playerName: { color: "#fff", fontSize: 16, fontWeight: "700" },
  playerMeta: { color: "#9CA3AF", fontSize: 13, marginTop: 2 },
  modalOverlay: { flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" },
  modalCard: { backgroundColor: "#151A23", borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: 24 },
  modalTitle: { color: "#fff", fontSize: 18, fontWeight: "700", marginBottom: 16 },
  input: {
    backgroundColor: "#0B0E14",
    borderRadius: 10,
    padding: 12,
    color: "#fff",
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "#1F2937",
  },
  modalActions: { flexDirection: "row", justifyContent: "flex-end", gap: 12, marginTop: 8 },
  cancelButton: { paddingVertical: 10, paddingHorizontal: 16 },
  cancelButtonText: { color: "#9CA3AF", fontWeight: "600" },
  saveButton: { backgroundColor: "#22C55E", paddingVertical: 10, paddingHorizontal: 20, borderRadius: 10 },
  saveButtonText: { color: "#0B0E14", fontWeight: "700" },
});
