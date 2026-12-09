import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { useLocation, useParams } from "react-router-dom";

import { Bot, ArrowUp, MessageSquarePlus } from "lucide-react";
import { motion } from "motion/react";
import ReactMarkdown from "react-markdown";

import Cube3D from "@/components/brand/Cube3D";
import FormMessage from "@/components/FormMessage";
import Loading from "@/components/Loading";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Button } from "@/components/ui/button";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupTextarea } from "@/components/ui/input-group";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Message, MessageAvatar, MessageContent } from "@/components/ui/message";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@/components/ui/message-scroller";
import { useAuth } from "../auth/AuthContext";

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
  const { user } = useAuth();
  const id = Number(conversationId);
  const hasConversation = Number.isInteger(id) && id > 0;

  const chatTitle = (location.state as { title?: string } | null)?.title || `Conversa #${conversationId}`;

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // a new conversation starts empty; an answer that arrives after the user moved to another chat is dropped
  useEffect(() => {
    setMessages([]);
    setError("");
    if (!hasConversation) return;

    let current = true;
    getConversationMessages(id)
      .then((loaded) => current && setMessages(loaded.filter((message) => message.content && message.content !== PLACEHOLDER_MESSAGE)))
      .catch((err) => console.error("Erro ao carregar mensagens:", err));
    return () => {
      current = false;
    };
  }, [hasConversation, id]);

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
      <Empty className="glass mx-auto max-w-lg">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <MessageSquarePlus />
          </EmptyMedia>
          <EmptyTitle>Escolha uma conversa</EmptyTitle>
          <EmptyDescription>Abra um chat na barra lateral ou comece um novo.</EmptyDescription>
        </EmptyHeader>
        <Button onClick={() => emit("open-chat-modal")}>Novo chat</Button>
      </Empty>
    );
  }

  return (
    <section className="glass mx-auto flex h-[calc(100svh-6.5rem)] max-w-4xl flex-col overflow-hidden rounded-2xl sm:h-[calc(100svh-7.5rem)]">
      <header className="flex items-center gap-3 border-b px-4 py-3">
        <span className="bg-primary/15 text-primary grid size-9 place-items-center rounded-xl">
          <Bot className="size-5" />
        </span>
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold">{chatTitle}</h2>
          <p className="text-muted-foreground text-xs">DataPilot AI</p>
        </div>
      </header>

      {messages.length === 0 && !loading ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-4 p-6 text-center">
          <Cube3D size={90} className="animate-float" />
          <div>
            <h3 className="text-lg font-semibold">Comece uma conversa</h3>
            <p className="text-muted-foreground text-sm">Faça perguntas, peça explicações ou continue o contexto do chat.</p>
          </div>
        </div>
      ) : (
        <MessageScrollerProvider autoScroll>
          <MessageScroller className="min-h-0 flex-1">
            <MessageScrollerViewport>
              <MessageScrollerContent className="gap-4 p-4">
                {messages.map((message, index) => {
                  const mine = message.role === "user";
                  return (
                    <MessageScrollerItem key={index} messageId={`m${index}`} scrollAnchor={mine}>
                      <motion.div initial={{ opacity: 0, y: 12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.3 }}>
                        <Message align={mine ? "end" : "start"}>
                          <MessageAvatar>
                            {mine ? <ProfileAvatar image={user?.profile_image} name={user?.name} size="small" /> : <span className="bg-primary text-primary-foreground grid size-7 place-items-center"><Bot className="size-4" /></span>}
                          </MessageAvatar>
                          <MessageContent>
                            <Bubble variant={mine ? "default" : "secondary"} align={mine ? "end" : "start"} className="max-w-[92%] sm:max-w-[80%]">
                              <BubbleContent className="rounded-2xl px-4 py-2.5">
                                {mine ? <p className="whitespace-pre-wrap">{message.content}</p> : <div className="prose-ai"><ReactMarkdown>{message.content}</ReactMarkdown></div>}
                              </BubbleContent>
                            </Bubble>
                          </MessageContent>
                        </Message>
                      </motion.div>
                    </MessageScrollerItem>
                  );
                })}

                {loading && (
                  <MessageScrollerItem messageId="loading">
                    <Loading compact label="Analisando sua mensagem" description="A IA está preparando uma resposta." />
                  </MessageScrollerItem>
                )}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>
      )}

      <form onSubmit={handleSend} className="flex flex-col gap-2 border-t p-3">
        <FormMessage error={error} />
        <InputGroup>
          <InputGroupTextarea value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={handleKeyDown} placeholder="Digite sua mensagem..." rows={1} className="max-h-40 min-h-10" />
          <InputGroupAddon align="inline-end">
            <InputGroupButton type="submit" variant="default" size="icon-sm" className="rounded-full" disabled={loading || !question.trim()} aria-label="Enviar mensagem">
              <ArrowUp />
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      </form>
    </section>
  );
}
