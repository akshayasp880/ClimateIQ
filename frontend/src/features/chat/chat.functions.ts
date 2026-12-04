import { z } from "zod";

import { apiRequest } from "@/lib/api-client";

export const toolTraceSchema = z.object({
  tool_name: z.string(),
  arguments: z.record(z.string(), z.unknown()),
  status: z.string(),
  result_summary: z.string(),
  duration_ms: z.number(),
});
export type ToolTrace = Readonly<z.infer<typeof toolTraceSchema>>;

export const structuredBlockSchema = z.object({
  block_type: z.enum([
    "comparison_cards",
    "metric_cards",
    "table",
    "chart",
    "risk_badges",
    "sources",
  ]),
  title: z.string(),
  data: z.unknown(),
});
export type StructuredChatBlock = Readonly<z.infer<typeof structuredBlockSchema>>;

export const chatMessageSchema = z.object({
  id: z.string(),
  conversation_id: z.string(),
  role: z.enum(["user", "assistant"]),
  content: z.string(),
  message_type: z.string(),
  structured_blocks: z.array(structuredBlockSchema),
  tool_calls: z.array(toolTraceSchema),
  created_at: z.string(),
});
export type ChatTurn = Readonly<z.infer<typeof chatMessageSchema>>;

export const conversationSummarySchema = z.object({
  id: z.string(),
  title: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  message_count: z.number(),
});
export type ConversationSummary = Readonly<z.infer<typeof conversationSummarySchema>>;

export const conversationDetailSchema = z.object({
  id: z.string(),
  title: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  messages: z.array(chatMessageSchema),
});

export function createChatConversation(title: string): Promise<ConversationSummary> {
  return apiRequest("/chat/conversations", conversationSummarySchema, {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export function fetchChatConversations(): Promise<Array<ConversationSummary>> {
  return apiRequest("/chat/conversations", z.array(conversationSummarySchema));
}

export function fetchChatConversation(
  conversationId: string,
): Promise<z.infer<typeof conversationDetailSchema>> {
  return apiRequest(
    `/chat/conversations/${encodeURIComponent(conversationId)}`,
    conversationDetailSchema,
  );
}

export async function deleteChatConversation(conversationId: string): Promise<void> {
  await apiRequest(
    `/chat/conversations/${encodeURIComponent(conversationId)}`,
    z.object({ deleted: z.boolean() }),
    { method: "DELETE" },
  );
}

export function sendChatMessage(
  input: Readonly<{
    conversationId: string;
    content: string;
    page: string;
    locationName: string;
    latitude: number;
    longitude: number;
    language: "en" | "hi" | "mr";
  }>,
): Promise<ChatTurn> {
  return apiRequest(
    `/chat/conversations/${encodeURIComponent(input.conversationId)}/messages`,
    chatMessageSchema,
    {
      method: "POST",
      body: JSON.stringify({
        content: input.content,
        context: {
          page: input.page,
          location_name: input.locationName,
          latitude: input.latitude,
          longitude: input.longitude,
          year: 2025,
          language: input.language,
        },
      }),
      timeoutMs: 45_000,
    },
  );
}
