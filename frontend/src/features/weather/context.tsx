import { createContext, useContext, useEffect, useState } from "react";
import type { ReactElement, ReactNode } from "react";

import { readStoredToken, writeStoredToken } from "@/lib/api-client";

import { initialPlace } from "./data";
import type { Place, UserProfile } from "./data";
import { fetchCurrentUser, patchUserPreferences } from "./weather.functions";

export type ThemeMode = "dark" | "light";
export type BotLanguage = "en" | "hi" | "mr";

type WeatherContext = Readonly<{
  place: Place;
  selectPlace: (place: Place) => void;
  fahrenheit: boolean;
  setFahrenheit: (value: boolean) => void;
  theme: ThemeMode;
  setTheme: (value: ThemeMode) => void;
  language: BotLanguage;
  setLanguage: (value: BotLanguage) => void;
  user: UserProfile | null;
  setSession: (user: UserProfile | null, token: string | null) => void;
  logout: () => void;
}>;

const Context = createContext<WeatherContext | null>(null);

export function WeatherProvider({ children }: Readonly<{ children: ReactNode }>): ReactElement {
  const [place, selectPlace] = useState<Place>(initialPlace);
  const [fahrenheit, setFahrenheitState] = useState(false);
  const [theme, setThemeState] = useState<ThemeMode>("dark");
  const [language, setLanguageState] = useState<BotLanguage>("en");
  const [user, setUser] = useState<UserProfile | null>(null);

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("climateiq_theme");
    if (savedTheme === "light" || savedTheme === "dark") {
      setThemeState(savedTheme);
    }
    const savedLang = window.localStorage.getItem("climateiq_lang");
    if (savedLang === "en" || savedLang === "hi" || savedLang === "mr") {
      setLanguageState(savedLang);
    }
    const token = readStoredToken();
    async function restoreUser(storedToken: string): Promise<void> {
      try {
        const profile = await fetchCurrentUser(storedToken);
        setUser(profile);
        setFahrenheitState(profile.preferences.preferred_unit === "fahrenheit");
        setThemeState(profile.preferences.theme);
        setLanguageState(profile.preferences.preferred_language);
      } catch {
        writeStoredToken(null);
      }
    }
    if (token !== null && token.length > 0) {
      void restoreUser(token);
    }
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "light") {
      root.classList.add("light");
    } else {
      root.classList.remove("light");
    }
    window.localStorage.setItem("climateiq_theme", theme);
  }, [theme]);

  async function syncPreference(
    patch: Readonly<{
      preferred_unit?: "celsius" | "fahrenheit";
      theme?: ThemeMode;
      preferred_language?: BotLanguage;
    }>,
  ): Promise<void> {
    try {
      await patchUserPreferences(patch);
    } catch {
      // Best-effort sync for signed-in workspace preferences.
    }
  }

  function setFahrenheit(value: boolean): void {
    setFahrenheitState(value);
    if (user !== null) {
      void syncPreference({ preferred_unit: value ? "fahrenheit" : "celsius" });
    }
  }

  function setTheme(value: ThemeMode): void {
    setThemeState(value);
    if (user !== null) {
      void syncPreference({ theme: value });
    }
  }

  function setLanguage(value: BotLanguage): void {
    setLanguageState(value);
    window.localStorage.setItem("climateiq_lang", value);
    if (user !== null) {
      void syncPreference({ preferred_language: value });
    }
  }

  function setSession(nextUser: UserProfile | null, token: string | null): void {
    setUser(nextUser);
    writeStoredToken(token);
    if (nextUser !== null) {
      setFahrenheitState(nextUser.preferences.preferred_unit === "fahrenheit");
      setThemeState(nextUser.preferences.theme);
      setLanguageState(nextUser.preferences.preferred_language);
    }
  }

  function logout(): void {
    setUser(null);
    writeStoredToken(null);
  }

  return (
    <Context.Provider
      value={{
        place,
        selectPlace,
        fahrenheit,
        setFahrenheit,
        theme,
        setTheme,
        language,
        setLanguage,
        user,
        setSession,
        logout,
      }}
    >
      {children}
    </Context.Provider>
  );
}

export function useWeatherContext(): WeatherContext {
  const context = useContext(Context);
  if (context === null) {
    throw new Error("Weather context is missing.");
  }
  return context;
}

export function displayTemp(value: number, fahrenheit: boolean): string {
  return `${Math.round(fahrenheit ? (value * 9) / 5 + 32 : value)}°`;
}
