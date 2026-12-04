import { useEffect, useRef, useState } from "react";
import type { ReactElement, SubmitEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "@tanstack/react-router";
import {
  ArrowUpRight,
  LoaderCircle,
  MessageSquare,
  Mic,
  MicOff,
  Plus,
  Send,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import { z } from "zod";

import { Button } from "@/components/ui/button";

import { useWeatherContext } from "../weather/context";
import {
  createChatConversation,
  deleteChatConversation,
  fetchChatConversation,
  fetchChatConversations,
  sendChatMessage,
} from "./chat.functions";
import type { ChatTurn, StructuredChatBlock } from "./chat.functions";

const metricCardItemsSchema = z.array(z.object({ label: z.string(), value: z.string() }));
const comparisonCardItemsSchema = z.array(
  z.object({
    location_name: z.string(),
    temperature_c: z.number(),
    rain_probability_today: z.number(),
    humidity_percent: z.number(),
  }),
);
const tableDataSchema = z.object({
  columns: z.array(z.string()),
  rows: z.array(z.array(z.string())),
});
const riskBadgeItemsSchema = z.array(
  z.object({
    name: z.string(),
    level: z.string(),
    detail: z.string(),
  }),
);

function renderStructuredBlock(block: StructuredChatBlock, index: number): ReactElement | null {
  if (block.block_type === "metric_cards") {
    const parsed = metricCardItemsSchema.safeParse(block.data);
    if (!parsed.success) {
      return null;
    }
    return (
      <div className="chat-block" key={`${block.title}-${String(index)}`}>
        <div className="chat-block-title">{block.title}</div>
        <div className="chat-mini-grid">
          {parsed.data.map((item) => (
            <div className="chat-mini-card" key={item.label}>
              <span>{item.label}</span>
              <strong>{item.value}</strong>
            </div>
          ))}
        </div>
      </div>
    );
  }
  if (block.block_type === "comparison_cards") {
    const parsed = comparisonCardItemsSchema.safeParse(block.data);
    if (!parsed.success) {
      return null;
    }
    return (
      <div className="chat-block" key={`${block.title}-${String(index)}`}>
        <div className="chat-block-title">{block.title}</div>
        <div className="chat-mini-grid">
          {parsed.data.map((city) => (
            <div className="chat-mini-card" key={city.location_name}>
              <span>{city.location_name}</span>
              <strong>{city.temperature_c}°C</strong>
              <small>
                Rain: {city.rain_probability_today}% · Hum: {city.humidity_percent}%
              </small>
            </div>
          ))}
        </div>
      </div>
    );
  }
  if (block.block_type === "table") {
    const parsed = tableDataSchema.safeParse(block.data);
    if (!parsed.success) {
      return null;
    }
    return (
      <div className="chat-block" key={`${block.title}-${String(index)}`}>
        <div className="chat-block-title">{block.title}</div>
        <div className="chat-mini-table">
          <table>
            <thead>
              <tr>
                {parsed.data.columns.map((col) => (
                  <th key={col}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {parsed.data.rows.map((row, rIdx) => (
                <tr key={`row-${String(rIdx)}`}>
                  {row.map((cell, cIdx) => (
                    <td key={`cell-${String(rIdx)}-${String(cIdx)}`}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  if (block.block_type === "risk_badges") {
    const parsed = riskBadgeItemsSchema.safeParse(block.data);
    if (!parsed.success) {
      return null;
    }
    return (
      <div className="chat-block" key={`${block.title}-${String(index)}`}>
        <div className="chat-block-title">{block.title}</div>
        <div className="chat-risk-list">
          {parsed.data.map((item) => (
            <div className="chat-risk-item" key={item.name}>
              <span className={`risk-badge ${item.level.toLowerCase()}`}>{item.level}</span>
              <div>
                <strong>{item.name}</strong>
                <small>{item.detail}</small>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }
  return null;
}

const speechResultSchema = z.object({
  results: z.array(z.array(z.object({ transcript: z.string() }))),
});

interface SpeechRecognitionInstance extends EventTarget {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
}

type SpeechCtor = new () => SpeechRecognitionInstance;

const speechWindowSchema = z.object({
  SpeechRecognition: z.unknown().optional(),
  webkitSpeechRecognition: z.unknown().optional(),
});

function isSpeechCtor(val: unknown): val is SpeechCtor {
  return typeof val === "function";
}

export function Chat({
  compact = false,
  onClose,
}: Readonly<{ compact?: boolean; onClose?: () => void }>): ReactElement {
  const { place, language, setLanguage } = useWeatherContext();
  const location = useLocation();
  const client = useQueryClient();

  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ReadonlyArray<ChatTurn>>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  const { data: conversations } = useQuery({
    queryKey: ["chat-conversations"],
    queryFn: fetchChatConversations,
    staleTime: 30_000,
    enabled: !compact,
  });

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [messages, busy]);

  async function ensureConversationId(initialTitle: string): Promise<string> {
    if (conversationId !== null) {
      return conversationId;
    }
    const created = await createChatConversation(initialTitle.slice(0, 60));
    setConversationId(created.id);
    await client.invalidateQueries({ queryKey: ["chat-conversations"] });
    return created.id;
  }

  async function selectConversation(id: string): Promise<void> {
    const detail = await fetchChatConversation(id);
    setConversationId(detail.id);
    setMessages(detail.messages);
  }

  async function removeConversation(id: string): Promise<void> {
    await deleteChatConversation(id);
    if (conversationId === id) {
      setConversationId(null);
      setMessages([]);
    }
    await client.invalidateQueries({ queryKey: ["chat-conversations"] });
  }

  async function send(text: string): Promise<void> {
    const trimmed = text.trim();
    if (busy || trimmed.length === 0) {
      return;
    }
    const tempUserTurn: ChatTurn = {
      id: `local-${String(Date.now())}`,
      conversation_id: conversationId ?? "pending",
      role: "user",
      content: trimmed,
      message_type: "text",
      structured_blocks: [],
      tool_calls: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserTurn]);
    setQuestion("");
    setBusy(true);
    try {
      const convId = await ensureConversationId(trimmed);
      const reply = await sendChatMessage({
        conversationId: convId,
        content: trimmed,
        page: location.pathname,
        locationName: place.name,
        latitude: place.latitude,
        longitude: place.longitude,
        language,
      });
      setMessages((prev) => [...prev, reply]);
      await client.invalidateQueries({ queryKey: ["chat-conversations"] });
    } catch {
      setQuestion(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${String(Date.now())}`,
          conversation_id: conversationId ?? "error",
          role: "assistant",
          content: "Could not reach ClimateBot backend. Ensure FastAPI is running on port 8000.",
          message_type: "text",
          structured_blocks: [],
          tool_calls: [],
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    void send(question);
  }

  function toggleVoice(): void {
    if (typeof window === "undefined") {
      return;
    }
    const parsedWin = speechWindowSchema.safeParse(window);
    if (!parsedWin.success) {
      return;
    }
    const candidate = parsedWin.data.SpeechRecognition ?? parsedWin.data.webkitSpeechRecognition;
    if (!isSpeechCtor(candidate)) {
      return;
    }
    const recognition = new candidate();
    recognition.lang = language === "hi" ? "hi-IN" : language === "mr" ? "mr-IN" : "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setListening(true);
    recognition.addEventListener("result", (event: Event) => {
      const parsed = speechResultSchema.safeParse(event);
      const transcript = parsed.success ? parsed.data.results[0]?.[0]?.transcript : undefined;
      if (transcript !== undefined && transcript.length > 0) {
        setQuestion(transcript);
      }
      setListening(false);
    });
    recognition.addEventListener("error", () => {
      setListening(false);
    });
    recognition.addEventListener("end", () => {
      setListening(false);
    });
    recognition.start();
  }

  const chatBody = (
    <section className={compact ? "chat-window" : "chat-full panel"}>
      <div className="chat-heading">
        <div className="bot-avatar">
          <Sparkles size={20} />
        </div>
        <div>
          <h2>
            ClimateBot <span className="ai-tag">AI</span>
          </h2>
          <p>
            {place.name} · Context: {location.pathname}
          </p>
        </div>
        <select
          aria-label="Chat language"
          className="chat-lang-select"
          value={language}
          onChange={(event) => {
            const val = event.target.value;
            if (val === "en" || val === "hi" || val === "mr") {
              setLanguage(val);
            }
          }}
        >
          <option value="en">EN</option>
          <option value="hi">हिं</option>
          <option value="mr">म</option>
        </select>
        <Button
          size="icon"
          variant="ghost"
          title="New conversation"
          aria-label="New conversation"
          onClick={() => {
            setConversationId(null);
            setMessages([]);
          }}
          disabled={busy}
        >
          <Plus />
        </Button>
        {compact && (
          <>
            <Button size="icon" variant="ghost" asChild title="Open full chat">
              <Link to="/climatebot" onClick={onClose}>
                <ArrowUpRight />
              </Link>
            </Button>
            <Button size="icon" variant="ghost" onClick={onClose} aria-label="Close chat">
              <X />
            </Button>
          </>
        )}
      </div>
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-welcome">
            <div className="welcome-icon">
              <Sparkles size={32} />
            </div>
            <h2>Tool-grounded climate intelligence.</h2>
            <p>Ask in English, हिन्दी, or मराठी about {place.name} or your current view.</p>
            <div className="suggestions">
              {[
                `Will it rain in ${place.name} tomorrow?`,
                "Compare Pune and Mumbai",
                "Explain the ML prediction accuracy",
                "Explain this graph",
                "Agriculture advisory for today",
              ].map((text) => (
                <Button
                  key={text}
                  variant="outline"
                  onClick={() => {
                    void send(text);
                  }}
                >
                  {text}
                  <ArrowUpRight size={14} />
                </Button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message, index) => (
            <div key={`${message.id}-${String(index)}`} className={`chat-message ${message.role}`}>
              <span className="message-author">
                {message.role === "assistant" ? "ClimateBot" : "You"}
              </span>
              <p>{message.content}</p>
              {message.structured_blocks.map((block, bIdx) =>
                renderStructuredBlock(block, bIdx),
              )}
              {message.tool_calls.length > 0 && (
                <div className="chat-tools-trace">
                  <Wrench size={12} />
                  <span>
                    Tools:{" "}
                    {message.tool_calls
                      .map((tc) => `${tc.tool_name} (${Math.round(tc.duration_ms)}ms)`)
                      .join(" · ")}
                  </span>
                </div>
              )}
            </div>
          ))
        )}
        {busy && (
          <div className="thinking">
            <LoaderCircle className="spin" size={16} />
            Calling weather & ML tools…
          </div>
        )}
        <div ref={end} />
      </div>
      <form onSubmit={submit} className="chat-form">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          onClick={toggleVoice}
          aria-label="Voice input"
          title="Speak question"
        >
          {listening ? <MicOff size={16} className="text-destructive" /> : <Mic size={16} />}
        </Button>
        <input
          aria-label="Ask ClimateBot"
          placeholder={`Ask about ${place.name} (EN / हिन्दी / मराठी)…`}
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
          }}
          maxLength={2000}
        />
        <Button
          type="submit"
          size="icon"
          disabled={busy || question.trim().length === 0}
          aria-label="Send message"
        >
          <Send />
        </Button>
      </form>
      <p className="chat-disclaimer">
        Answers execute live ClimateIQ backend tools. Verify emergency guidance with official IMD
        sources.
      </p>
    </section>
  );

  if (compact) {
    return chatBody;
  }

  return (
    <div className="chat-workspace">
      <aside className="chat-history-sidebar panel">
        <div className="panel-heading">
          <h2>History</h2>
          <Button
            size="icon"
            variant="ghost"
            onClick={() => {
              setConversationId(null);
              setMessages([]);
            }}
            aria-label="Start fresh chat"
          >
            <Plus size={16} />
          </Button>
        </div>
        <div className="chat-history-list">
          {(conversations ?? []).length === 0 ? (
            <p className="text-muted-foreground chat-empty-history">
              Saved conversations appear here.
            </p>
          ) : (
            (conversations ?? []).map((conv) => (
              <div
                key={conv.id}
                className={
                  conversationId === conv.id ? "chat-history-item active" : "chat-history-item"
                }
              >
                <button
                  type="button"
                  onClick={() => {
                    void selectConversation(conv.id);
                  }}
                >
                  <strong>{conv.title}</strong>
                  <small>{conv.message_count} messages</small>
                </button>
                <button
                  type="button"
                  aria-label="Delete conversation"
                  onClick={() => {
                    void removeConversation(conv.id);
                  }}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))
          )}
        </div>
      </aside>
      {chatBody}
    </div>
  );
}

export function FloatingBot(): ReactElement {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  if (location.pathname === "/climatebot") {
    return <></>;
  }
  return (
    <div className="floating-bot">
      {open && (
        <Chat
          compact
          onClose={() => {
            setOpen(false);
          }}
        />
      )}
      <Button
        className="bot-launcher"
        onClick={() => {
          setOpen(!open);
        }}
      >
        <Sparkles size={18} />
        Ask ClimateBot
        <span className="bot-launcher-indicator">
          <MessageSquare size={14} />
        </span>
      </Button>
    </div>
  );
}
