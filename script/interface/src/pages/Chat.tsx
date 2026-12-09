import { useCallback, useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { useLocation, useParams } from "react-router-dom";

import AppLayout from "../components/AppLayout";
import Loading from "../components/Loading";

import { sendChatMessage } from "../api/chat";
import { getConversationMessages, saveMessage } from "../api/conversations";
import type { MessageRole } from "../types";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

interface ChatMessage {
  role: MessageRole;
  content: string;
}

const PLACEHOLDER_MESSAGE = "Nova conversa criada.";

export default function Chat() {
  const { conversationId } = useParams();
  const location = useLocation();
  const id = Number(conversationId);
  const hasConversation = Number.isInteger(id) && id > 0;

  const chatTitle = (location.state as { title?: string } | null)?.title || `Conversa #${conversationId}`;

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const loadMessages = useCallback(async () => {
    try {
      const loaded = await getConversationMessages(id);
      setMessages(loaded.filter((message) => message.content && message.content !== PLACEHOLDER_MESSAGE));
    } catch (err) {
      console.error("Erro ao carregar mensagens:", err);
      setMessages([]);
    }
  }, [id]);

  useEffect(() => {
    if (hasConversation) void loadMessages();
    else setMessages([]);
  }, [hasConversation, loadMessages]);

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const userText = question.trim();
    if (!userText || loading) return;

    setError("");
    setLoading(true);

    try {
      const history = messages;
      setMessages((prev) => [...prev, { role: "user", content: userText }]);
      setQuestion("");

      await saveMessage(id, "user", userText);

      const answer = (await sendChatMessage(userText, history)) || "A IA não retornou resposta.";
      setMessages((prev) => [...prev, { role: "assistant", content: answer }]);

      await saveMessage(id, "assistant", answer);
    } catch (err) {
      console.error("Erro real:", err);
      setError(errorMessage(err, "Erro ao enviar mensagem."));
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  if (!hasConversation) {
    return (
      <AppLayout>
        <section className="chatgpt-page">
          <div className="chatgpt-empty">
            <h2>Escolha uma conversa</h2>
            <p>Abra um chat na barra lateral ou comece um novo.</p>
            <button type="button" className="topbar-cta" onClick={() => emit("open-chat-modal")}>
              Novo chat
            </button>
          </div>
        </section>
      </AppLayout>
    );
  }

  return (
    <AppLayout>
      <section className="chatgpt-page">
        <header className="chatgpt-header">
          <h1>DataPilot AI</h1>
          <p>{chatTitle}</p>
        </header>

        <div className="chatgpt-messages">
          {messages.length === 0 ? (
            <div className="chatgpt-empty">
              <h2>Comece uma conversa</h2>
              <p>Faça perguntas, peça explicações ou continue o contexto do chat.</p>
            </div>
          ) : (
            messages.map((message, index) => (
              <div key={index} className={`chat-message ${message.role === "user" ? "chat-message-user" : "chat-message-ai"}`}>
                <strong>{message.role === "user" ? "Você" : "IA"}</strong>
                <p>{message.content}</p>
              </div>
            ))
          )}

          {loading && <Loading compact label="Analisando sua mensagem" description="A IA está preparando uma resposta." />}
        </div>

        {error && <p className="error-message">{error}</p>}

        <form className="chatgpt-input-area" onSubmit={handleSend}>
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Digite sua mensagem..."
            rows={1}
          />

          <button type="submit" className="chat-send-button" disabled={loading || !question.trim()} aria-label="Enviar mensagem">
            ↑
          </button>
        </form>
      </section>
    </AppLayout>
  );
}
