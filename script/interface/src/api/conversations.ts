import { del, get, patch, post } from "./client";
import type { Conversation, ItemList, Message, MessageRole } from "../types";

const LIMIT = 1000;

export async function getConversations(): Promise<Conversation[]> {
  return (await get<ItemList<Conversation>>("/conversations/", { query: { limit: LIMIT } })).items;
}

export const createConversation = (title: string) => post<Conversation>("/conversations/", { json: { title } });

export const renameConversation = (id: number, title: string) =>
  patch<Conversation>("/conversations/", { query: { conversation_id: id }, json: { title } });

export const deleteConversation = (id: number) => del<{ deleted: boolean }>("/conversations/", { query: { conversation_id: id } });

export async function getConversationMessages(conversationId: number): Promise<Message[]> {
  const list = await get<ItemList<Message>>("/messages/", { query: { conversation_id: conversationId, limit: LIMIT } });
  return list.items;
}

export const saveMessage = (conversationId: number, role: MessageRole, content: string) =>
  post<Message>("/messages/", { json: { conversation_id: conversationId, role, content } });
