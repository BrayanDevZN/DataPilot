import { UserRound } from "lucide-react";

interface ProfileAvatarProps {
  image?: string | null;
  name?: string;
  size?: "small" | "medium" | "large" | "xlarge";
  className?: string;
}

export default function ProfileAvatar({ image, name = "Usuário", size = "medium", className = "" }: ProfileAvatarProps) {
  return (
    <div className={`profile-avatar profile-avatar-${size} ${className}`.trim()}>
      {image ? <img src={image} alt={`Foto de perfil de ${name}`} /> : <UserRound aria-hidden="true" />}
    </div>
  );
}
