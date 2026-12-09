import { useCallback, useEffect, useRef, useState } from "react";

import type { Attachment } from "../types";
import { blobToDataUrl } from "../utils/chatMedia";

export const MAX_RECORDING_SECONDS = 120;
const AUDIO_BITS = 24_000; // speech does not need more; two minutes stay near 360 KB
const MIME_TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

interface RecognitionResult {
  isFinal: boolean;
  0: { transcript: string };
}
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: { resultIndex: number; results: ArrayLike<RecognitionResult> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
type RecognitionConstructor = new () => Recognition;

const recognitionConstructor = (): RecognitionConstructor | null => {
  const scope = window as unknown as { SpeechRecognition?: RecognitionConstructor; webkitSpeechRecognition?: RecognitionConstructor };
  return scope.SpeechRecognition ?? scope.webkitSpeechRecognition ?? null;
};

export interface Recorded {
  attachment: Attachment;
  /** What the browser understood from the speech; empty when it cannot transcribe. */
  transcript: string;
  seconds: number;
}

function microphoneError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") return "Permita o uso do microfone no navegador para gravar.";
  if (name === "NotFoundError") return "Nenhum microfone foi encontrado.";
  return "Não foi possível iniciar a gravação.";
}

/** Records the microphone and, when the browser can, writes down what is said (live). */
export function useVoiceRecorder() {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [live, setLive] = useState("");
  const [error, setError] = useState("");

  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const recognition = useRef<Recognition | null>(null);
  const chunks = useRef<Blob[]>([]);
  const finalText = useRef("");
  const timer = useRef<number | null>(null);
  const startedAt = useRef(0);
  const finish = useRef<((recorded: Recorded | null) => void) | null>(null);

  const supported = typeof window !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";
  const canTranscribe = typeof window !== "undefined" && recognitionConstructor() !== null;

  const release = useCallback(() => {
    if (timer.current !== null) window.clearInterval(timer.current);
    timer.current = null;
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    try {
      recognition.current?.stop();
    } catch {
      /* already stopped */
    }
    recognition.current = null;
    setRecording(false);
  }, []);

  const start = useCallback(async () => {
    if (!supported || recorder.current) return;
    setError("");
    setLive("");
    setSeconds(0);
    finalText.current = "";
    chunks.current = [];

    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      setError(microphoneError(err));
      return;
    }

    const mimeType = MIME_TYPES.find((type) => MediaRecorder.isTypeSupported(type));
    const media = new MediaRecorder(stream.current, { ...(mimeType ? { mimeType } : {}), audioBitsPerSecond: AUDIO_BITS });
    recorder.current = media;
    media.ondataavailable = (event) => event.data.size > 0 && chunks.current.push(event.data);
    media.onstop = async () => {
      const elapsed = Math.max(1, Math.round((Date.now() - startedAt.current) / 1000));
      const blob = new Blob(chunks.current, { type: media.mimeType || "audio/webm" });
      recorder.current = null;
      release();
      const callback = finish.current;
      finish.current = null;
      if (!callback) return;
      try {
        const data = await blobToDataUrl(blob);
        callback({ attachment: { kind: "audio", data, name: "Áudio" }, transcript: finalText.current.trim(), seconds: elapsed });
      } catch {
        setError("Não foi possível guardar o áudio.");
        callback(null);
      }
    };

    const Recognizer = recognitionConstructor();
    if (Recognizer) {
      const listener = new Recognizer();
      listener.lang = "pt-BR";
      listener.continuous = true;
      listener.interimResults = true;
      listener.onresult = (event) => {
        let interim = "";
        for (let index = event.resultIndex; index < event.results.length; index++) {
          const piece = event.results[index][0].transcript;
          if (event.results[index].isFinal) finalText.current += `${piece} `;
          else interim += piece;
        }
        setLive(`${finalText.current}${interim}`.trim());
      };
      listener.onerror = () => undefined; // no speech or no network: the audio is still recorded
      listener.onend = () => {
        // the browser ends the recognition by itself after a pause; keep listening while recording
        if (recognition.current === listener && recorder.current) {
          try {
            listener.start();
          } catch {
            /* already running */
          }
        }
      };
      recognition.current = listener;
      try {
        listener.start();
      } catch {
        recognition.current = null;
      }
    }

    startedAt.current = Date.now();
    media.start(250);
    setRecording(true);
    timer.current = window.setInterval(() => {
      const elapsed = Math.round((Date.now() - startedAt.current) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_RECORDING_SECONDS && media.state === "recording") media.stop();
    }, 250);
  }, [release, supported]);

  /** Ends the recording and gives the audio. */
  const stop = useCallback(
    () =>
      new Promise<Recorded | null>((resolve) => {
        const media = recorder.current;
        if (!media || media.state === "inactive") return resolve(null);
        finish.current = resolve;
        media.stop();
      }),
    [],
  );

  /** Ends the recording and throws the audio away. */
  const cancel = useCallback(() => {
    finish.current = null;
    const media = recorder.current;
    if (media && media.state !== "inactive") media.stop();
    else release();
    setLive("");
  }, [release]);

  useEffect(() => () => cancel(), [cancel]);

  return { supported, canTranscribe, recording, seconds, live, error, start, stop, cancel };
}
