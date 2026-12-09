import { post } from "./client";
import type { MessageRole } from "../types";

export interface HistoryMessage {
  role: MessageRole;
  content: string;
}

/** The answer of the chat agent. The caller keeps the history and saves the messages. */
export async function sendChatMessage(question: string, history: HistoryMessage[]): Promise<string> {
  return (await post<{ output: string }>("/agents/chat", { json: { question, history } })).output;
}
