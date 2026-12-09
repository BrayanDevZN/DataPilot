import { UserRound } from "lucide-react";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";

interface ProfileAvatarProps {
  image?: string | null;
  name?: string;
  size?: "small" | "medium" | "large" | "xlarge";
  className?: string;
}

const SIZES = { small: "size-7", medium: "size-9", large: "size-14", xlarge: "size-28" };

export default function ProfileAvatar({ image, name = "Usuário", size = "medium", className }: ProfileAvatarProps) {
  const initial = name.trim().charAt(0).toUpperCase();

  return (
    <Avatar className={cn(SIZES[size], "ring-primary/30 ring-2", className)}>
      {image && <AvatarImage src={image} alt={`Foto de perfil de ${name}`} />}
      <AvatarFallback className="bg-primary/15 text-primary font-semibold">{initial || <UserRound />}</AvatarFallback>
    </Avatar>
  );
}
