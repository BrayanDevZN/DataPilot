import { useEffect, useRef, useState, type ClipboardEvent, type DragEvent, type FormEvent, type KeyboardEvent } from "react";
import { useLocation, useParams } from "react-router-dom";

import { ArrowUp, Bot, ImagePlus, MessageSquarePlus, Mic, Square, Trash2, X } from "lucide-react";
import { motion } from "motion/react";

import AttachmentList from "@/components/AttachmentList";
import Cube3D from "@/components/brand/Cube3D";
import FormMessage from "@/components/FormMessage";
import StreamText from "@/components/motion/StreamText";
import TypingDots from "@/components/motion/TypingDots";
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
import { attachmentsOf, getConversationMessages, saveMessage } from "../api/conversations";
import { useVoiceRecorder, MAX_RECORDING_SECONDS } from "../hooks/use-voice-recorder";
import type { Attachment, MessageRole } from "../types";
import { fileToChatImage, formatDuration, MAX_IMAGES } from "../utils/chatMedia";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

interface ChatMessage {
  role: MessageRole;
  content: string;
  attachments?: Attachment[];
  /** An answer that just arrived is written out word by word; the history is shown at once. */
  fresh?: boolean;
}

const PLACEHOLDER_MESSAGE = "Nova conversa criada.";
const DEFAULT_IMAGE_QUESTION = "Descreva e analise esta imagem.";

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
  const [images, setImages] = useState<Attachment[]>([]);
  const [audio, setAudio] = useState<{ attachment: Attachment; seconds: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const voice = useVoiceRecorder();

  // a new conversation starts empty; an answer that arrives after the user moved to another chat is dropped
  useEffect(() => {
    setMessages([]);
    setError("");
    setImages([]);
    setAudio(null);
    voice.cancel();
    if (!hasConversation) return;

    let current = true;
    getConversationMessages(id)
      .then(
        (loaded) =>
          current &&
          setMessages(
            loaded
              .filter((message) => message.content && message.content !== PLACEHOLDER_MESSAGE)
              .map((message) => ({ role: message.role, content: message.content, attachments: attachmentsOf(message) })),
          ),
      )
      .catch((err) => console.error("Erro ao carregar mensagens:", err));
    return () => {
      current = false;
    };
  }, [hasConversation, id]);

  async function addImages(files: File[]) {
    const pictures = files.filter((file) => file.type.startsWith("image/"));
    if (pictures.length === 0) return;
    const room = MAX_IMAGES - images.length;
    if (room <= 0) return setError(`Você pode enviar até ${MAX_IMAGES} imagens por mensagem.`);

    setError("");
    try {
      const prepared = await Promise.all(pictures.slice(0, room).map(fileToChatImage));
      setImages((current) => [...current, ...prepared].slice(0, MAX_IMAGES));
      if (pictures.length > room) setError(`Só cabem ${MAX_IMAGES} imagens por mensagem; as extras foram ignoradas.`);
    } catch (err) {
      setError(errorMessage(err, "Não foi possível anexar a imagem."));
    }
  }

  function handlePaste(event: ClipboardEvent<HTMLTextAreaElement>) {
    const files = Array.from(event.clipboardData.files);
    if (files.some((file) => file.type.startsWith("image/"))) {
      event.preventDefault();
      void addImages(files);
    }
  }

  function handleDrop(event: DragEvent<HTMLElement>) {
    event.preventDefault();
    setDragging(false);
    void addImages(Array.from(event.dataTransfer.files));
  }

  async function startRecording() {
    setError("");
    setAudio(null);
    await voice.start();
  }

  /** Ends the recording: the voice note becomes an attachment and what was understood goes into the message box. */
  async function finishRecording() {
    const recorded = await voice.stop();
    if (!recorded) return;
    setAudio({ attachment: recorded.attachment, seconds: recorded.seconds });
    if (recorded.transcript) setQuestion((current) => [current.trim(), recorded.transcript].filter(Boolean).join(" "));
  }

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (voice.recording) return setError("Termine a gravação antes de enviar.");
    const typed = question.trim();
    const attachments = [...images, ...(audio ? [audio.attachment] : [])];
    if ((!typed && attachments.length === 0) || loading) return;
    if (!typed && images.length === 0) return setError("Escreva uma mensagem junto com o áudio: este navegador não consegue transcrever a fala.");
    const userText = typed || DEFAULT_IMAGE_QUESTION;

    setError("");
    setLoading(true);

    try {
      const history = messages;
      setMessages((prev) => [...prev, { role: "user", content: userText, attachments }]);
      setQuestion("");
      setImages([]);
      setAudio(null);

      await saveMessage(id, "user", userText, attachments);

      const answer = (await sendChatMessage(userText, history, images.map((image) => image.data))) || "A IA não retornou resposta.";
      setMessages((prev) => [...prev, { role: "assistant", content: answer, fresh: true }]);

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
    <section
      className="glass relative mx-auto flex h-[calc(100svh-6.5rem)] max-w-4xl flex-col overflow-hidden rounded-2xl sm:h-[calc(100svh-7.5rem)]"
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) {
          event.preventDefault();
          setDragging(true);
        }
      }}
      onDragLeave={(event) => event.currentTarget === event.target && setDragging(false)}
      onDrop={handleDrop}
    >
      {dragging && (
        <div className="bg-background/80 border-primary text-primary pointer-events-none absolute inset-2 z-20 grid place-items-center rounded-2xl border-2 border-dashed backdrop-blur-sm">
          <span className="flex items-center gap-2 text-sm font-medium">
            <ImagePlus className="size-5" /> Solte a imagem para anexar
          </span>
        </div>
      )}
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
                      <motion.div initial={{ opacity: 0, y: 14, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: "spring", stiffness: 380, damping: 30 }}>
                        <Message align={mine ? "end" : "start"}>
                          <MessageAvatar>
                            {mine ? <ProfileAvatar image={user?.profile_image} name={user?.name} size="small" /> : <span className="bg-brand text-primary-foreground grid size-7 place-items-center"><Bot className="size-4" /></span>}
                          </MessageAvatar>
                          <MessageContent>
                            <Bubble variant={mine ? "default" : "secondary"} align={mine ? "end" : "start"} className="max-w-[92%] sm:max-w-[80%]">
                              <BubbleContent className="rounded-2xl px-4 py-2.5">
                                {mine ? (
                                  <div className="flex flex-col gap-2">
                                    <AttachmentList attachments={message.attachments ?? []} />
                                    <p className="whitespace-pre-wrap">{message.content}</p>
                                  </div>
                                ) : (
                                  <StreamText text={message.content} animate={!!message.fresh} />
                                )}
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
                    <Message align="start">
                      <MessageAvatar>
                        <span className="bg-brand text-primary-foreground grid size-7 place-items-center">
                          <Bot className="size-4" />
                        </span>
                      </MessageAvatar>
                      <MessageContent>
                        <Bubble variant="secondary" align="start">
                          <BubbleContent className="rounded-2xl px-4 py-2.5">
                            <TypingDots />
                          </BubbleContent>
                        </Bubble>
                      </MessageContent>
                    </Message>
                  </MessageScrollerItem>
                )}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>
      )}

      <form onSubmit={handleSend} className="flex flex-col gap-2 border-t p-3">
        <FormMessage error={error || voice.error} />

        {(images.length > 0 || audio) && (
          <div className="flex flex-wrap items-center gap-2">
            {images.map((image, index) => (
              <div key={index} className="group animate-pop relative size-16 overflow-hidden rounded-xl border">
                <img src={image.data} alt={image.name || "Imagem anexada"} className="size-full object-cover" />
                <button
                  type="button"
                  onClick={() => setImages((current) => current.filter((_, position) => position !== index))}
                  className="bg-background/90 absolute top-0.5 right-0.5 grid size-5 place-items-center rounded-full border opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
                  aria-label="Remover imagem"
                >
                  <X className="size-3" />
                </button>
              </div>
            ))}

            {audio && (
              <div className="animate-pop bg-muted/60 flex items-center gap-2 rounded-xl border p-1.5 pr-2">
                <span className="bg-brand text-primary-foreground grid size-8 shrink-0 place-items-center rounded-full">
                  <Mic className="size-4" />
                </span>
                <audio controls preload="metadata" src={audio.attachment.data} className="h-8 w-52" />
                <span className="text-muted-foreground text-xs tabular-nums">{formatDuration(audio.seconds)}</span>
                <Button type="button" variant="ghost" size="icon-sm" onClick={() => setAudio(null)} aria-label="Remover áudio">
                  <X />
                </Button>
              </div>
            )}
          </div>
        )}

        {voice.recording ? (
          <div className="animate-pop bg-destructive/10 border-destructive/30 flex items-center gap-3 rounded-2xl border px-3 py-2" role="status" aria-live="polite">
            <span className="relative grid size-8 shrink-0 place-items-center">
              <span className="bg-destructive/40 animate-ring absolute inset-0 rounded-full" />
              <span className="bg-destructive relative size-3 rounded-full" />
            </span>
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="text-sm font-medium tabular-nums">
                Gravando {formatDuration(voice.seconds)} <span className="text-muted-foreground font-normal">/ {formatDuration(MAX_RECORDING_SECONDS)}</span>
              </span>
              <span className="text-muted-foreground truncate text-xs">
                {voice.canTranscribe ? voice.live || "Pode falar, estou ouvindo..." : "Seu navegador não transcreve a fala: escreva a mensagem junto com o áudio."}
              </span>
            </div>
            <Button type="button" variant="ghost" size="icon-sm" onClick={voice.cancel} aria-label="Descartar gravação">
              <Trash2 />
            </Button>
            <Button type="button" size="icon-sm" className="rounded-full" onClick={() => void finishRecording()} aria-label="Parar gravação">
              <Square />
            </Button>
          </div>
        ) : (
          <InputGroup>
            <InputGroupAddon align="inline-start">
              <InputGroupButton type="button" size="icon-sm" className="rounded-full" onClick={() => fileInput.current?.click()} disabled={loading || images.length >= MAX_IMAGES} aria-label="Anexar imagem" title="Anexar imagem">
                <ImagePlus />
              </InputGroupButton>
              {voice.supported && (
                <InputGroupButton type="button" size="icon-sm" className="rounded-full" onClick={() => void startRecording()} disabled={loading} aria-label="Gravar áudio" title="Gravar áudio">
                  <Mic />
                </InputGroupButton>
              )}
            </InputGroupAddon>
            <InputGroupTextarea value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={handleKeyDown} onPaste={handlePaste} placeholder={images.length > 0 ? "Pergunte algo sobre a imagem..." : "Digite sua mensagem..."} rows={1} className="max-h-40 min-h-10" />
            <InputGroupAddon align="inline-end">
              <InputGroupButton type="submit" variant="default" size="icon-sm" className="rounded-full" disabled={loading || (!question.trim() && images.length === 0 && !audio)} aria-label="Enviar mensagem">
                <ArrowUp />
              </InputGroupButton>
            </InputGroupAddon>
          </InputGroup>
        )}

        <input
          ref={fileInput}
          type="file"
          accept="image/*"
          multiple
          className="sr-only"
          onChange={(event) => {
            void addImages(Array.from(event.target.files ?? []));
            event.target.value = "";
          }}
        />
      </form>
    </section>
  );
}
