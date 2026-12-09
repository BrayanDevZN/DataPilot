import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Check, Copy, Link2, Plus, Trash2 } from "lucide-react";

import Button from "@/components/Button";
import { Badge } from "@/components/ui/badge";
import { Button as UiButton } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

import { createShareLink, getShareLinks, isLinkActive, revokeShareLink, shareLinkUrl, type LinkLifetime } from "../api/shareLinks";
import type { Permission, ShareLink } from "../types";
import { errorMessage } from "../utils/errors";

const PERMISSIONS: { value: Permission; label: string }[] = [
  { value: "read", label: "Leitura" },
  { value: "edit", label: "Edição" },
  { value: "full", label: "Total" },
];

const LIFETIMES: { value: string; label: string; days: LinkLifetime }[] = [
  { value: "1", label: "1 dia", days: 1 },
  { value: "7", label: "7 dias", days: 7 },
  { value: "30", label: "30 dias", days: 30 },
  { value: "never", label: "Nunca expira", days: null },
];

const permissionLabel = (permission: Permission) => PERMISSIONS.find((item) => item.value === permission)?.label ?? permission;

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // an address that is not https/localhost has no clipboard API: select a hidden field and copy
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    return copied;
  }
}

function expiryText(link: ShareLink): string {
  if (link.expires_at === null) return "Não expira";
  const date = new Date(`${link.expires_at}Z`);
  return isLinkActive(link) ? `Expira em ${date.toLocaleDateString("pt-BR")} às ${date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : "Expirado";
}

/** Makes links that give access to a dashboard to whoever opens them (after logging in), and lists the ones that exist. */
export default function ShareLinkCard({ dashboardId }: { dashboardId: number | null }) {
  const [links, setLinks] = useState<ShareLink[]>([]);
  const [permission, setPermission] = useState<Permission>("read");
  const [lifetime, setLifetime] = useState("7");
  const [creating, setCreating] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  const load = useCallback(async () => {
    if (dashboardId === null) return setLinks([]);
    try {
      setLinks(await getShareLinks(dashboardId));
    } catch (err) {
      toast.error(errorMessage(err, "Erro ao carregar os links."));
    }
  }, [dashboardId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function copy(link: ShareLink) {
    if (await copyText(shareLinkUrl(link.token))) {
      setCopiedId(link.id);
      toast.success("Link copiado.");
      window.setTimeout(() => setCopiedId((current) => (current === link.id ? null : current)), 2000);
    } else {
      toast.error("Não foi possível copiar. Selecione o link e copie manualmente.");
    }
  }

  async function handleCreate() {
    if (dashboardId === null) return;
    setCreating(true);
    try {
      const days = LIFETIMES.find((item) => item.value === lifetime)?.days ?? 7;
      const link = await createShareLink(dashboardId, permission, days);
      setLinks((current) => [link, ...current]);
      await copy(link);
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível criar o link."));
    } finally {
      setCreating(false);
    }
  }

  async function handleRevoke(link: ShareLink) {
    try {
      await revokeShareLink(link.id);
      setLinks((current) => current.filter((item) => item.id !== link.id));
      toast.success("Link revogado. Quem já entrou continua com acesso.");
    } catch (err) {
      toast.error(errorMessage(err, "Não foi possível revogar o link."));
    }
  }

  return (
    <Card className="glass">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Link2 className="text-primary size-5" /> Compartilhar por link
        </CardTitle>
        <CardDescription>Quem abrir o link, depois de entrar na conta, ganha acesso ao dashboard selecionado acima.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <div className="flex flex-wrap items-end gap-4">
          <Field className="w-fit">
            <FieldLabel>Permissão do link</FieldLabel>
            <ToggleGroup type="single" variant="outline" value={permission} onValueChange={(value) => value && setPermission(value as Permission)}>
              {PERMISSIONS.map((item) => (
                <ToggleGroupItem key={item.value} value={item.value}>
                  {item.label}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </Field>

          <Field className="w-44">
            <FieldLabel>Validade</FieldLabel>
            <Select value={lifetime} onValueChange={setLifetime}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {LIFETIMES.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </Field>

          <Button onClick={() => void handleCreate()} loading={creating} disabled={dashboardId === null}>
            {!creating && <Plus data-icon="inline-start" />}
            {creating ? "Criando..." : "Criar e copiar link"}
          </Button>
        </div>

        {links.length === 0 ? (
          <p className="text-muted-foreground text-sm">Nenhum link criado para este dashboard.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {links.map((link) => {
              const active = isLinkActive(link);
              return (
                <div key={link.id} className="flex flex-col gap-2 rounded-xl border p-3">
                  <InputGroup>
                    <InputGroupInput readOnly value={shareLinkUrl(link.token)} onFocus={(event) => event.target.select()} aria-label="Link de compartilhamento" disabled={!active} />
                    <InputGroupAddon align="inline-end">
                      <InputGroupButton onClick={() => void copy(link)} disabled={!active} aria-label="Copiar link">
                        {copiedId === link.id ? <Check /> : <Copy />}
                        {copiedId === link.id ? "Copiado" : "Copiar"}
                      </InputGroupButton>
                    </InputGroupAddon>
                  </InputGroup>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <Badge variant={active ? "default" : "outline"}>{permissionLabel(link.permission)}</Badge>
                    <span className="text-muted-foreground">{expiryText(link)}</span>
                    <span className="text-muted-foreground">· {link.uses} {link.uses === 1 ? "entrada" : "entradas"}</span>
                    <UiButton variant="ghost" size="sm" className="text-destructive ml-auto" onClick={() => void handleRevoke(link)}>
                      <Trash2 data-icon="inline-start" /> Revogar
                    </UiButton>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
