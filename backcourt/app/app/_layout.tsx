import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { View } from "react-native";

export default function RootLayout() {
  return (
    <View style={{ flex: 1, backgroundColor: "#0B0E14" }}>
      <StatusBar style="light" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: "#0B0E14" },
          headerTintColor: "#fff",
          contentStyle: { backgroundColor: "#0B0E14" },
        }}
      >
        <Stack.Screen name="index" options={{ title: "Backcourt" }} />
        <Stack.Screen name="roster" options={{ title: "Roster" }} />
        <Stack.Screen name="player/[id]" options={{ title: "Player" }} />
        <Stack.Screen name="game/new" options={{ title: "New Game" }} />
        <Stack.Screen name="game/[id]/record" options={{ title: "Recording" }} />
        <Stack.Screen name="game/[id]/review" options={{ title: "Game Review" }} />
      </Stack>
    </View>
  );
}
