import { create } from "zustand";
import { Player, Game } from "./api";

type AppState = {
  players: Player[];
  setPlayers: (players: Player[]) => void;

  activeGame: Game | null;
  setActiveGame: (game: Game | null) => void;

  reviewerName: string;
  setReviewerName: (name: string) => void;
};

export const useAppStore = create<AppState>((set) => ({
  players: [],
  setPlayers: (players) => set({ players }),

  activeGame: null,
  setActiveGame: (game) => set({ activeGame: game }),

  reviewerName: "Scorekeeper",
  setReviewerName: (name) => set({ reviewerName: name }),
}));
