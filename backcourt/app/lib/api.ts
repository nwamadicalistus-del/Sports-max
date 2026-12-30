/**
 * Typed client for the Backcourt backend. Centralizing every fetch call
 * here means the rest of the app never constructs a URL or parses a
 * response shape by hand.
 */
import Constants from "expo-constants";

const API_BASE_URL: string =
  (Constants.expoConfig?.extra?.apiBaseUrl as string) || "http://localhost:8000";

export type Team = {
  id: string;
  name: string;
};

export type Player = {
  id: string;
  full_name: string;
  jersey_number: number;
  team_id: string | null;
  position: string | null;
  height_cm: number | null;
  reference_photo_url: string | null;
};

export type Game = {
  id: string;
  title: string;
  venue: string | null;
  status: "scheduled" | "recording" | "processing" | "completed";
  raw_video_url: string | null;
  raw_video_duration_sec: number | null;
};

export type StatEvent = {
  id: string;
  player_id: string | null;
  event_type: string;
  value: number;
  timestamp_sec: number;
  confidence: number;
};

export type FlaggedEvent = {
  id: string;
  player_id: string | null;
  event_type: string;
  timestamp_sec: number;
  confidence: number;
  reason: string | null;
  review_status: "pending" | "confirmed" | "rejected";
};

export type PlayerClip = {
  id: string;
  player_id: string;
  clip_url: string;
  start_sec: number;
  end_sec: number;
  clip_type: string;
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${path} failed: ${res.status} ${text}`);
  }
  return res.json();
}

export const api = {
  baseUrl: API_BASE_URL,

  // --- Teams ---
  listTeams: () => request<Team[]>("/api/teams"),
  createTeam: (name: string) =>
    request<Team>("/api/teams", { method: "POST", body: JSON.stringify({ name }) }),

  // --- Players ---
  listPlayers: (teamId?: string) =>
    request<Player[]>(`/api/players${teamId ? `?team_id=${teamId}` : ""}`),
  createPlayer: (payload: {
    full_name: string;
    jersey_number: number;
    team_id?: string | null;
    position?: string | null;
    height_cm?: number | null;
  }) => request<Player>("/api/players", { method: "POST", body: JSON.stringify(payload) }),
  getPlayer: (id: string) => request<Player>(`/api/players/${id}`),
  deletePlayer: (id: string) => request<{ ok: true }>(`/api/players/${id}`, { method: "DELETE" }),

  uploadPlayerPhoto: async (playerId: string, fileUri: string, fileName: string) => {
    const form = new FormData();
    // @ts-ignore - React Native's FormData file shape differs from the DOM lib types
    form.append("file", { uri: fileUri, name: fileName, type: "image/jpeg" });
    const res = await fetch(`${API_BASE_URL}/api/players/${playerId}/photo`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(`Photo upload failed: ${res.status}`);
    return res.json() as Promise<Player>;
  },

  // --- Games ---
  listGames: () => request<Game[]>("/api/games"),
  createGame: (payload: { title: string; venue?: string; player_ids: string[] }) =>
    request<Game>("/api/games", { method: "POST", body: JSON.stringify(payload) }),
  getGame: (id: string) => request<Game>(`/api/games/${id}`),

  uploadGameVideo: async (gameId: string, fileUri: string, fileName: string) => {
    const form = new FormData();
    // @ts-ignore
    form.append("file", { uri: fileUri, name: fileName, type: "video/mp4" });
    const res = await fetch(`${API_BASE_URL}/api/games/${gameId}/upload`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(`Video upload failed: ${res.status}`);
    return res.json() as Promise<Game>;
  },

  getGameStats: (gameId: string) => request<StatEvent[]>(`/api/games/${gameId}/stats`),
  getGameFlags: (gameId: string, status?: string) =>
    request<FlaggedEvent[]>(`/api/games/${gameId}/flags${status ? `?status=${status}` : ""}`),
  reviewFlag: (gameId: string, flagId: string, reviewStatus: "confirmed" | "rejected", reviewedBy: string) =>
    request<FlaggedEvent>(`/api/games/${gameId}/flags/${flagId}`, {
      method: "PATCH",
      body: JSON.stringify({ review_status: reviewStatus, reviewed_by: reviewedBy }),
    }),
  getGameClips: (gameId: string, playerId?: string) =>
    request<PlayerClip[]>(`/api/games/${gameId}/clips${playerId ? `?player_id=${playerId}` : ""}`),

  // --- Live tracking WebSocket URL builder ---
  liveWsUrl: (gameId: string) =>
    `${API_BASE_URL.replace(/^http/, "ws")}/ws/live/${gameId}`,
};
