import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";

import { cn } from "@/lib/utils";

interface StreamTextProps {
  text: string;
  /** false shows the whole text at once (history, or people who asked for less motion). */
  animate?: boolean;
  /** How long a long answer may take to appear, in seconds. */
  maxSeconds?: number;
  className?: string;
  onDone?: () => void;
}

const reducedMotion = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Markdown that appears word by word, like an answer being written, with a caret at the end. */
export default function StreamText({ text, animate = true, maxSeconds = 4, className, onDone }: StreamTextProps) {
  const instant = !animate || reducedMotion();
  const [shown, setShown] = useState(instant ? text.length : 0);
  const done = useRef(onDone);
  done.current = onDone;

  useEffect(() => {
    if (instant) {
      setShown(text.length);
      return;
    }
    setShown(0);
    // characters per frame: short answers read like typing, long ones still finish within maxSeconds
    const perFrame = Math.max(2, Math.ceil(text.length / (60 * maxSeconds)));
    let position = 0;
    let frame = 0;
    const tick = () => {
      position = Math.min(text.length, position + perFrame);
      // never stop in the middle of a word
      while (position < text.length && !/\s/.test(text[position])) position += 1;
      setShown(position);
      if (position < text.length) frame = requestAnimationFrame(tick);
      else done.current?.();
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [text, instant, maxSeconds]);

  const streaming = shown < text.length;

  return (
    <div className={cn("prose-ai", streaming && "stream-caret", className)} aria-busy={streaming}>
      <ReactMarkdown>{text.slice(0, shown)}</ReactMarkdown>
    </div>
  );
}
