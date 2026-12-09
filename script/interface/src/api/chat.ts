import { post } from "./client";
import type { MessageRole } from "../types";

export interface HistoryMessage {
  role: MessageRole;
  content: string;
}

/** The answer of the chat agent. The caller keeps the history and saves the messages. */
export async function sendChatMessage(question: string, history: HistoryMessage[], images: string[] = []): Promise<string> {
  // the stored messages carry ids and dates; the backend accepts only role and content
  const clean = history.map(({ role, content }) => ({ role, content }));
  return (await post<{ output: string }>("/agents/chat", { json: { question, history: clean, images } })).output;
}
