export type ThemeMode = "dark" | "light";

export const palettes = {
  dark: {
    bg: "#0B1020",
    card: "#151C30",
    text: "#F4F7FB",
    muted: "#9AA6BF",
    accent: "#F4BC4F",
    good: "#2EA44F",
    danger: "#E35D6A",
    border: "#2A3550",
    inferred: "#C084FC",
  },
  light: {
    bg: "#F5F7FB",
    card: "#FFFFFF",
    text: "#121826",
    muted: "#5B6780",
    accent: "#7A4F00",
    good: "#1F7A38",
    danger: "#B42318",
    border: "#D5DCEC",
    inferred: "#6D28D9",
  },
} as const;

export type Palette = (typeof palettes)[ThemeMode];
