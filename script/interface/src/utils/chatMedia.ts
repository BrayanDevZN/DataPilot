import type { Attachment } from "../types";

export const MAX_IMAGES = 4;
const MAX_IMAGE_FILE = 15 * 1024 * 1024;
const MAX_IMAGE_CHARS = 550_000; // the backend refuses a data URL above 600k characters
const SIDES = [1024, 800, 600];

export function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Não foi possível ler o arquivo."));
    reader.onload = () => resolve(String(reader.result));
    reader.readAsDataURL(blob);
  });
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onerror = () => reject(new Error("Não foi possível abrir a imagem."));
    image.onload = () => resolve(image);
    image.src = url;
  });
}

/** A picture for the chat: a JPEG (data URL) no bigger than 1024 px, made smaller when it is still too heavy. */
export async function fileToChatImage(file: File): Promise<Attachment> {
  if (!file.type.startsWith("image/")) throw new Error("Escolha um arquivo de imagem.");
  if (file.size > MAX_IMAGE_FILE) throw new Error("A imagem deve ter no máximo 15 MB.");

  const image = await loadImage(await blobToDataUrl(file));
  for (const side of SIDES) {
    const scale = Math.min(1, side / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.width * scale));
    canvas.height = Math.max(1, Math.round(image.height * scale));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Não foi possível processar a imagem.");
    context.fillStyle = "#fff"; // a transparent PNG would turn black as a JPEG
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const data = canvas.toDataURL("image/jpeg", 0.8);
    if (data.length <= MAX_IMAGE_CHARS) return { kind: "image", data, name: file.name };
  }
  throw new Error("Não foi possível reduzir essa imagem. Tente uma menor.");
}

export const formatDuration = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
