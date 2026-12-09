import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { BarChart3, LinkIcon } from "lucide-react";

import Button from "@/components/Button";
import FormMessage from "@/components/FormMessage";
import Loading from "@/components/Loading";
import { Reveal } from "@/components/motion/Reveal";
import ProfileAvatar from "@/components/ProfileAvatar";
import { Badge } from "@/components/ui/badge";
import { Button as UiButton } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";

import { joinShareLink, previewShareLink } from "../api/shareLinks";
import type { Permission, ShareLinkPreview } from "../types";
import { emit } from "../utils/appEvents";
import { errorMessage } from "../utils/errors";

const WHAT_IT_ALLOWS: Record<Permission, string> = {
  read: "Você poderá visualizar o dashboard.",
  edit: "Você poderá visualizar e ajustar a aparência dos gráficos.",
  full: "Você terá acesso geral ao dashboard.",
};

/** The page a share link opens: shows which dashboard it is and lets the person accept. */
export default function JoinDashboard() {
  const { token = "" } = useParams();
  const navigate = useNavigate();

  const [preview, setPreview] = useState<ShareLinkPreview | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [joining, setJoining] = useState(false);

  useEffect(() => {
    let current = true;
    previewShareLink(token)
      .then((found) => current && setPreview(found))
      .catch((err) => current && setError(errorMessage(err, "Não foi possível abrir este link.")))
      .finally(() => current && setLoading(false));
    return () => {
      current = false;
    };
  }, [token]);

  async function handleJoin() {
    if (!preview) return;
    setJoining(true);
    setError("");
    try {
      const result = await joinShareLink(token);
      emit("collaborations-updated");
      toast.success(result.already_had_access ? "Você já tinha acesso a este dashboard." : "Pronto! O dashboard foi adicionado para você.");
      navigate(`/dashboards?dashboard_id=${preview.dashboard_id}`, { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Não foi possível entrar no dashboard."));
    } finally {
      setJoining(false);
    }
  }

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-5 pt-6">
      <Reveal>
        <Card className="glass gradient-border">
          <CardHeader>
            <Badge variant="secondary" className="w-fit gap-1.5">
              <LinkIcon /> Link de compartilhamento
            </Badge>
            <CardTitle className="text-2xl">{preview ? "Você foi convidado" : "Abrindo o link"}</CardTitle>
            {preview && <CardDescription>{WHAT_IT_ALLOWS[preview.permission]}</CardDescription>}
          </CardHeader>

          <CardContent className="flex flex-col gap-4">
            {loading && <Loading compact label="Verificando o link" />}
            <FormMessage error={error} />

            {preview && (
              <div className="bg-primary/10 flex items-center gap-4 rounded-xl border p-4">
                <span className="bg-brand text-primary-foreground grid size-12 shrink-0 place-items-center rounded-xl">
                  <BarChart3 className="size-6" />
                </span>
                <span className="flex min-w-0 flex-1 flex-col">
                  <strong className="truncate">{preview.dashboard_title}</strong>
                  {preview.owner && (
                    <small className="text-muted-foreground flex items-center gap-1.5">
                      <ProfileAvatar image={preview.owner.profile_image} name={preview.owner.name} size="small" /> de @{preview.owner.username}
                    </small>
                  )}
                </span>
              </div>
            )}

            {preview?.is_owner && <p className="text-muted-foreground text-sm">Este dashboard é seu. Compartilhe o link com outras pessoas.</p>}
          </CardContent>

          <CardFooter className="flex justify-end gap-2">
            <UiButton variant="outline" onClick={() => navigate("/home")}>
              Agora não
            </UiButton>
            {preview && !preview.is_owner && (
              <Button onClick={() => void handleJoin()} loading={joining}>
                {joining ? "Entrando..." : "Entrar no dashboard"}
              </Button>
            )}
            {preview?.is_owner && <Button onClick={() => navigate(`/dashboards?dashboard_id=${preview.dashboard_id}`)}>Abrir dashboard</Button>}
          </CardFooter>
        </Card>
      </Reveal>
    </div>
  );
}
