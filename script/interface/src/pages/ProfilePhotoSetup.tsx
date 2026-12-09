import { useState, type ChangeEvent } from "react";
import { Camera, Check, Pencil, Sparkles } from "lucide-react";
import { motion } from "motion/react";
import { useNavigate } from "react-router-dom";

import Aurora from "@/components/brand/Aurora";
import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import Tilt from "@/components/motion/Tilt";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

import { updateMe } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { fileToProfileImage } from "../utils/profileImage";
import { errorMessage } from "../utils/errors";

export default function ProfilePhotoSetup() {
  const navigate = useNavigate();
  const { setUser, user } = useAuth();

  const [profileImage, setProfileImage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleImageChange(event: ChangeEvent<HTMLInputElement>) {
    try {
      setError("");
      setProfileImage(await fileToProfileImage(event.target.files?.[0]));
    } catch (err) {
      setError(errorMessage(err, "Erro ao carregar imagem."));
    }
  }

  async function handleContinue() {
    try {
      setLoading(true);
      setError("");

      if (profileImage) setUser(await updateMe({ profile_image: profileImage }));
      navigate("/home");
    } catch (err) {
      setError(errorMessage(err, "Erro ao salvar foto."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="relative grid min-h-svh place-items-center p-4">
      <Aurora />

      <motion.div initial={{ opacity: 0, y: 30, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.6 }} className="w-full max-w-md">
        <Tilt max={4}>
          <Card className="glass text-center shadow-2xl">
            <CardHeader className="items-center">
              <Badge variant="secondary" className="gap-1.5">
                <Sparkles /> Perfil criado
              </Badge>
              <CardTitle className="text-2xl">Quer adicionar uma foto?</CardTitle>
              <CardDescription>Essa etapa é opcional e você poderá alterar a foto depois nas configurações.</CardDescription>
            </CardHeader>

            <CardContent className="flex flex-col items-center gap-6">
              <label className="group relative cursor-pointer" title="Escolher foto" style={{ transform: "translateZ(40px)" }}>
                <ProfileAvatar image={profileImage} name={user?.name} size="xlarge" className="size-36 transition-transform group-hover:scale-105" />
                <span className="bg-primary text-primary-foreground absolute right-1 bottom-1 grid size-9 place-items-center rounded-full shadow-lg">
                  <Pencil className="size-4" />
                </span>
                <input type="file" accept="image/*" onChange={handleImageChange} className="sr-only" />
              </label>

              <FormMessage error={error} />

              <div className="flex w-full flex-col-reverse gap-3 sm:flex-row sm:justify-center">
                <Button variant="ghost" onClick={() => navigate("/home")} disabled={loading}>
                  Agora não
                </Button>

                <Button onClick={handleContinue} loading={loading}>
                  {!loading && (profileImage ? <Check data-icon="inline-start" /> : <Camera data-icon="inline-start" />)}
                  {loading ? "Salvando..." : profileImage ? "Salvar e continuar" : "Continuar sem foto"}
                </Button>
              </div>
            </CardContent>
          </Card>
        </Tilt>
      </motion.div>
    </main>
  );
}
