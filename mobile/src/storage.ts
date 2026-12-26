import AsyncStorage from "@react-native-async-storage/async-storage";
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

const TOKEN_KEY = "qps.tracer.token";
const CACHE_KEY = "qps.tracer.cache";
const THEME_KEY = "qps.tracer.theme";

async function setSecure(key: string, value: string) {
  if (Platform.OS === "web") {
    await AsyncStorage.setItem(key, value);
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

async function getSecure(key: string) {
  if (Platform.OS === "web") {
    return AsyncStorage.getItem(key);
  }
  return SecureStore.getItemAsync(key);
}

async function deleteSecure(key: string) {
  if (Platform.OS === "web") {
    await AsyncStorage.removeItem(key);
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

export const storage = {
  getToken: () => getSecure(TOKEN_KEY),
  setToken: (token: string) => setSecure(TOKEN_KEY, token),
  clearToken: () => deleteSecure(TOKEN_KEY),
  async getCache<T>(): Promise<T | null> {
    const raw = await AsyncStorage.getItem(CACHE_KEY);
    return raw ? (JSON.parse(raw) as T) : null;
  },
  async setCache(value: unknown) {
    await AsyncStorage.setItem(CACHE_KEY, JSON.stringify(value));
  },
  async clearCache() {
    await AsyncStorage.removeItem(CACHE_KEY);
  },
  async getTheme(): Promise<"dark" | "light" | null> {
    const value = await AsyncStorage.getItem(THEME_KEY);
    return value === "light" || value === "dark" ? value : null;
  },
  async setTheme(mode: "dark" | "light") {
    await AsyncStorage.setItem(THEME_KEY, mode);
  },
};
