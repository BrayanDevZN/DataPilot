import { useState } from "react";
import { Mic } from "lucide-react";

import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

import type { Attachment } from "../types";

/** The pictures and voice notes of a message; a picture opens larger on click. */
export default function AttachmentList({ attachments, className }: { attachments: Attachment[]; className?: string }) {
  const [open, setOpen] = useState<string | null>(null);
  if (attachments.length === 0) return null;

  const images = attachments.filter((item) => item.kind === "image");
  const audios = attachments.filter((item) => item.kind === "audio");

  return (
    <div className={cn("flex flex-col gap-2", className)}>
      {images.length > 0 && (
        <div className={cn("grid gap-2", images.length === 1 ? "grid-cols-1" : "grid-cols-2")}>
          {images.map((image, index) => (
            <button key={index} type="button" onClick={() => setOpen(image.data)} className="group overflow-hidden rounded-xl border" aria-label="Ampliar imagem">
              <img src={image.data} alt={image.name || "Imagem enviada"} className="max-h-56 w-full object-cover transition-transform duration-300 group-hover:scale-105" />
            </button>
          ))}
        </div>
      )}

      {audios.map((audio, index) => (
        <div key={index} className="bg-background/60 flex items-center gap-2 rounded-xl border p-2">
          <span className="bg-brand text-primary-foreground grid size-8 shrink-0 place-items-center rounded-full">
            <Mic className="size-4" />
          </span>
          <audio controls preload="metadata" src={audio.data} className="h-9 w-full min-w-40 max-w-64" />
        </div>
      ))}

      <Dialog open={open !== null} onOpenChange={(next) => !next && setOpen(null)}>
        <DialogContent className="max-w-3xl p-2">
          <DialogTitle className="sr-only">Imagem ampliada</DialogTitle>
          <DialogDescription className="sr-only">Imagem enviada na conversa.</DialogDescription>
          {open && <img src={open} alt="Imagem ampliada" className="max-h-[80svh] w-full rounded-lg object-contain" />}
        </DialogContent>
      </Dialog>
    </div>
  );
}
