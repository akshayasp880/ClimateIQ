import { Suspense, useState } from "react";
import type { ReactElement, ReactNode, SubmitEvent } from "react";
import { Link, useLocation } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Bell,
  Bookmark,
  CalendarDays,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  CloudSun,
  FileText,
  FlaskConical,
  Globe,
  LayoutDashboard,
  LogOut,
  Map,
  MapPin,
  Menu,
  Moon,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  User,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";

import { FloatingBot } from "../chat/chat";
import { useWeatherContext } from "./context";
import { places } from "./data";
import type { Place } from "./data";
import { savedLocationsQuery, systemStatusQuery } from "./queries";
import {
  loginAccount,
  registerAccount,
  saveLocation,
  searchPlaces,
} from "./weather.functions";

const navigation = [
  { label: "Overview", to: "/", icon: LayoutDashboard },
  { label: "Weather Forecast", to: "/forecast", icon: CalendarDays },
  { label: "Climate Analytics", to: "/analytics", icon: ChartNoAxesCombined },
  { label: "Prediction Lab", to: "/predictions", icon: FlaskConical },
  { label: "Risk Monitoring", to: "/risks", icon: ShieldCheck },
  { label: "Interactive Maps", to: "/maps", icon: Map },
  { label: "Alerts & Notifications", to: "/alerts", icon: Bell },
  { label: "Reports", to: "/reports", icon: FileText },
  { label: "ClimateBot", to: "/climatebot", icon: Sparkles },
] satisfies ReadonlyArray<
  Readonly<{
    label: string;
    to:
      | "/"
      | "/forecast"
      | "/analytics"
      | "/predictions"
      | "/risks"
      | "/maps"
      | "/alerts"
      | "/reports"
      | "/climatebot";
    icon: typeof Globe;
  }>
>;

export function AppShell({ children }: Readonly<{ children: ReactNode }>): ReactElement {
  const { place, selectPlace, theme, setTheme, user, setSession, logout } = useWeatherContext();
  const location = useLocation();
  const client = useQueryClient();
  const { data: savedCities } = useQuery(savedLocationsQuery());
  const { data: sysHealth } = useQuery(systemStatusQuery());
  const quickPlaces = savedCities !== undefined && savedCities.length > 0 ? savedCities : places;

  const [drawer, setDrawer] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState("");

  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ReadonlyArray<Place>>(quickPlaces);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const search = useServerFn(searchPlaces);

  async function find(event: SubmitEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (query.trim().length < 2) {
      setResults(quickPlaces);
      return;
    }
    setSearching(true);
    setError("");
    try {
      setResults(await search({ data: { query: query.trim() } }));
    } catch {
      setError("Search is unavailable. Choose a saved location.");
      setResults(quickPlaces);
    } finally {
      setSearching(false);
    }
  }

  function choose(next: Place): void {
    selectPlace(next);
    setSearchOpen(false);
    setQuery("");
  }

  async function handleSaveLocation(target: Place): Promise<void> {
    try {
      const saved = await saveLocation(target);
      selectPlace(saved);
      await client.invalidateQueries({ queryKey: ["saved-locations"] });
    } catch {
      setError("Could not save location to backend.");
    }
  }

  async function submitAuth(event: SubmitEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setAuthBusy(true);
    setAuthError("");
    try {
      const session =
        authMode === "login"
          ? await loginAccount(authEmail.trim(), authPassword)
          : await registerAccount(authName.trim(), authEmail.trim(), authPassword);
      setSession(session.user, session.tokens.access_token);
      setAuthOpen(false);
      setAuthPassword("");
      await client.invalidateQueries({ queryKey: ["saved-locations"] });
    } catch (error_) {
      setAuthError(error_ instanceof Error ? error_.message : "Authentication failed.");
    } finally {
      setAuthBusy(false);
    }
  }

  const activeInitials =
    user !== null && user.name.length > 0
      ? user.name
          .split(" ")
          .map((part) => part[0] ?? "")
          .join("")
          .slice(0, 2)
          .toUpperCase()
      : "IQ";

  return (
    <div className="app-layout">
      {drawer && (
        <div
          className="drawer-backdrop"
          onClick={() => {
            setDrawer(false);
          }}
          aria-hidden
        />
      )}
      <aside className={drawer ? "sidebar drawer-open" : "sidebar"}>
        <Link to="/" className="brand">
          <div className="brand-symbol">
            <CloudSun size={25} />
          </div>
          <div>
            Climate<span>IQ</span>
            <small>CLIMATE INTELLIGENCE</small>
          </div>
        </Link>
        <Button
          variant="ghost"
          size="icon"
          className="drawer-close"
          onClick={() => {
            setDrawer(false);
          }}
          aria-label="Close navigation"
        >
          <X />
        </Button>
        <div className="nav-section-label">WORKSPACE</div>
        <nav>
          {navigation.map((item) => (
            <Button
              variant="ghost"
              asChild
              className={location.pathname === item.to ? "nav-item selected" : "nav-item"}
              key={item.to}
            >
              <Link
                to={item.to}
                onClick={() => {
                  setDrawer(false);
                }}
              >
                <item.icon size={18} />
                <span>{item.label}</span>
                {item.to === "/climatebot" && <span className="ai-tag">AI</span>}
                {location.pathname === item.to && <span className="nav-active-dot" />}
              </Link>
            </Button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="bot-sidebar">
            <span className="bot-sidebar-title">
              <Sparkles size={17} />A smarter outlook
            </span>
            <p>
              Tool-grounded forecasts,
              <br />
              ML accuracy & climate risks.
            </p>
            <Button variant="outline" size="sm" asChild>
              <Link to="/climatebot">
                Talk to ClimateBot
                <ArrowUpRight size={14} />
              </Link>
            </Button>
          </div>
          <Button
            variant="ghost"
            asChild
            className={location.pathname === "/settings" ? "nav-item selected" : "nav-item"}
          >
            <Link to="/settings">
              <Settings size={18} />
              Settings
            </Link>
          </Button>
          <div className="sidebar-health">
            <i />
            <span>
              {sysHealth === undefined
                ? "Weather intelligence operational"
                : `Backend ${sysHealth.status} · ML ${sysHealth.ml_engine.status}`}
            </span>
          </div>
          <button
            type="button"
            className="workspace-profile"
            onClick={() => {
              setAuthOpen(true);
            }}
          >
            <div className="profile-avatar">{activeInitials}</div>
            <div>
              <strong>{user === null ? "ClimateIQ Workspace" : user.name}</strong>
              <span>{user === null ? "Sign in or register" : user.email}</span>
            </div>
            <ChevronDown size={15} />
          </button>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <Button
            variant="ghost"
            size="icon"
            className="mobile-menu"
            onClick={() => {
              setDrawer(true);
            }}
            aria-label="Open navigation"
          >
            <Menu />
          </Button>
          <div className="breadcrumb">
            Workspace<span>/</span>
            <strong>
              {navigation.find((item) => item.to === location.pathname)?.label ?? "Settings"}
            </strong>
          </div>
          <Button
            variant="ghost"
            className="search-trigger"
            onClick={() => {
              setResults(quickPlaces);
              setSearchOpen(true);
            }}
          >
            <Search size={17} />
            <span>Search a city or location</span>
            <span className="search-key">
              <Globe size={12} />
            </span>
          </Button>
          <div className="topbar-actions">
            <Button
              variant="ghost"
              className="location-trigger"
              onClick={() => {
                setResults(quickPlaces);
                setSearchOpen(true);
              }}
            >
              <MapPin size={16} />
              {place.name}
              <ChevronDown size={13} />
            </Button>
            <span className="topbar-divider" />
            <Button
              variant="ghost"
              size="icon"
              title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              aria-label="Toggle color theme"
              onClick={() => {
                setTheme(theme === "dark" ? "light" : "dark");
              }}
            >
              {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </Button>
            <Button
              variant="ghost"
              size="icon"
              title="Refresh weather"
              aria-label="Refresh weather"
              onClick={() => {
                void client.invalidateQueries({ queryKey: ["weather"] });
                void client.invalidateQueries({ queryKey: ["prediction-lab"] });
              }}
            >
              <RefreshCw size={17} />
            </Button>
            <Button variant="ghost" size="icon" asChild title="View advisories">
              <Link to="/alerts" aria-label="View advisories">
                <Bell size={18} />
              </Link>
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="top-profile"
              title={user === null ? "Sign in / Workspace" : `Signed in as ${user.email}`}
              onClick={() => {
                setAuthOpen(true);
              }}
            >
              {user === null ? <User size={16} /> : activeInitials}
            </Button>
          </div>
        </header>
        <main className="main-content">
          <Suspense
            fallback={
              <div className="dashboard-loading">
                <CloudSun size={40} className="pulse" />
                <h1>Your weather is on its way.</h1>
                <p>Connecting to live forecasts…</p>
              </div>
            }
          >
            {children}
            <FloatingBot />
          </Suspense>
          <footer className="app-footer">
            <span>
              <CloudSun size={14} />
              ClimateIQ <span>·</span> AI-Powered Weather & Climate Intelligence
            </span>
            <span>
              Weather data by Open-Meteo
              <Check size={12} />
            </span>
          </footer>
        </main>
      </div>
      {searchOpen && (
        <div
          className="modal-backdrop"
          onClick={() => {
            setSearchOpen(false);
          }}
        >
          <section
            className="location-dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Search locations"
            onClick={(event) => {
              event.stopPropagation();
            }}
          >
            <div className="dialog-heading">
              <h2>Find your location</h2>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => {
                  setSearchOpen(false);
                }}
                aria-label="Close location search"
              >
                <X />
              </Button>
            </div>
            <form
              onSubmit={(event) => {
                void find(event);
              }}
              className="location-search-form"
            >
              <Search size={19} />
              <input
                autoFocus
                aria-label="City name"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                }}
                placeholder="Search cities worldwide…"
              />
              <Button type="submit" disabled={searching}>
                {searching ? "Searching…" : "Search"}
              </Button>
            </form>
            <span className="nav-section-label">
              {query.length === 0 ? "SAVED & QUICK LOCATIONS" : "SEARCH RESULTS"}
            </span>
            {error.length > 0 && <p role="alert">{error}</p>}
            {results.length === 0 && (
              <p className="empty-search">No locations found. Try a different city name.</p>
            )}
            <div className="location-results">
              {results.map((result) => (
                <div
                  className="location-result-row"
                  key={`${result.latitude}-${result.longitude}`}
                >
                  <Button
                    variant="ghost"
                    className="location-result"
                    onClick={() => {
                      choose(result);
                    }}
                  >
                    <MapPin size={18} />
                    <span>
                      <strong>{result.name}</strong>
                      <small>{result.country}</small>
                    </span>
                    {place.name === result.name ? <Check size={17} /> : <ArrowUpRight size={17} />}
                  </Button>
                  {query.length > 0 && (
                    <Button
                      variant="ghost"
                      size="icon"
                      title="Save city to workspace"
                      onClick={() => {
                        void handleSaveLocation(result);
                      }}
                    >
                      <Bookmark size={15} />
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
      {authOpen && (
        <div
          className="modal-backdrop"
          onClick={() => {
            setAuthOpen(false);
          }}
        >
          <section
            className="location-dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Workspace account"
            onClick={(event) => {
              event.stopPropagation();
            }}
          >
            <div className="dialog-heading">
              <h2>
                {user === null
                  ? authMode === "login"
                    ? "Sign in"
                    : "Create account"
                  : "ClimateIQ Account"}
              </h2>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => {
                  setAuthOpen(false);
                }}
                aria-label="Close account modal"
              >
                <X />
              </Button>
            </div>
            {user === null ? (
              <form
                className="auth-form"
                onSubmit={(event) => {
                  void submitAuth(event);
                }}
              >
                {authMode === "register" && (
                  <label>
                    Full name
                    <input
                      required
                      minLength={2}
                      value={authName}
                      onChange={(event) => {
                        setAuthName(event.target.value);
                      }}
                      placeholder="Aarav Sharma"
                    />
                  </label>
                )}
                <label>
                  Email
                  <input
                    required
                    type="email"
                    value={authEmail}
                    onChange={(event) => {
                      setAuthEmail(event.target.value);
                    }}
                    placeholder="you@example.com"
                  />
                </label>
                <label>
                  Password
                  <input
                    required
                    minLength={8}
                    type="password"
                    value={authPassword}
                    onChange={(event) => {
                      setAuthPassword(event.target.value);
                    }}
                    placeholder="At least 8 characters"
                  />
                </label>
                {authError.length > 0 && (
                  <p role="alert" className="text-destructive">
                    {authError}
                  </p>
                )}
                <div className="auth-actions">
                  <Button type="submit" disabled={authBusy}>
                    {authBusy ? "Please wait…" : authMode === "login" ? "Sign in" : "Create account"}
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => {
                      setAuthMode(authMode === "login" ? "register" : "login");
                      setAuthError("");
                    }}
                  >
                    {authMode === "login" ? "Need an account? Register" : "Already have an account?"}
                  </Button>
                </div>
              </form>
            ) : (
              <div className="auth-profile-box">
                <p>
                  Signed in as <strong>{user.name}</strong> ({user.email})
                </p>
                <p className="text-muted-foreground">
                  Preferences synced: {user.preferences.preferred_unit} ·{" "}
                  {user.preferences.theme} mode · {user.preferences.preferred_language.toUpperCase()}
                </p>
                <Button
                  variant="outline"
                  onClick={() => {
                    logout();
                    setAuthOpen(false);
                  }}
                >
                  <LogOut size={15} />
                  Sign out
                </Button>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
