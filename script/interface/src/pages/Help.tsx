import { AlertTriangle, BarChart3, Bell, Bot, Database, FileDown, FileSpreadsheet, MessageCircle, Palette, RefreshCcw, Share2, Sparkles, Upload, type LucideIcon } from "lucide-react";

import Tilt from "@/components/motion/Tilt";
import { Reveal, stagger } from "@/components/motion/Reveal";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface Section {
  icon: LucideIcon;
  title: string;
  text: string;
  bullets: string[];
}

const STEPS = [
  { icon: FileSpreadsheet, title: "1. Dados", text: "Uma planilha ou arquivo." },
  { icon: Upload, title: "2. Fonte", text: "Salva e reutilizável." },
  { icon: BarChart3, title: "3. Dashboard", text: "Gráficos e análise por IA." },
  { icon: Share2, title: "4. Compartilhar", text: "Convide, exporte ou atualize." },
];

const SECTIONS: Section[] = [
  {
    icon: Database,
    title: "Fontes de dados",
    text: "A fonte é o conjunto de dados que alimenta dashboards e análises.",
    bullets: ["Formatos aceitos: CSV, XLSX, XLS, JSON e Parquet (até 25 MB).", "Troque o arquivo quando os dados mudarem: os dashboards ligados podem ser refeitos.", "O intervalo de atualização é um lembrete: defina em dias ou deixe manual."],
  },
  {
    icon: BarChart3,
    title: "Dashboards",
    text: "Dashboards transformam uma fonte em gráficos e análise textual. Cada um fica ligado a uma fonte para poder ser atualizado.",
    bullets: ["Escolha uma fonte cadastrada.", "Escreva o que você quer descobrir (ou deixe vazio para uma análise geral).", "A IA monta gráficos, métricas e uma leitura dos principais sinais."],
  },
  {
    icon: RefreshCcw,
    title: "Atualizar e refazer",
    text: "Quando os dados mudarem, atualize o dashboard: os gráficos são recalculados a partir da fonte atual.",
    bullets: ["“Atualizar” refaz com o mesmo prompt.", "“Atualizar prompt” refaz com um novo pedido.", "Só o dono do dashboard pode atualizar."],
  },
  {
    icon: Bot,
    title: "IA e prompts",
    text: "A IA interpreta seu pedido, escolhe operações, gera gráficos e escreve uma análise.",
    bullets: ["Seja específico sobre objetivo, período, categorias e métricas.", "Evite pedidos vagos como “analise isso”.", "Revise os resultados antes de usar em decisões importantes."],
  },
  {
    icon: Share2,
    title: "Colaborações",
    text: "Compartilhe dashboards pelo nome de usuário e controle o que cada pessoa pode fazer.",
    bullets: ["Leitura: só visualiza. Edição: também ajusta a aparência dos gráficos.", "Convites aparecem nas notificações de quem recebe.", "Quem recebeu pode remover o próprio acesso."],
  },
  {
    icon: Bell,
    title: "Notificações",
    text: "O sino mostra convites e respostas de colaboração.",
    bullets: ["As não lidas aparecem no contador.", "Ao abrir o painel, elas são marcadas como lidas.", "Clique para ir direto à área relacionada."],
  },
  {
    icon: Palette,
    title: "Ajustes visuais",
    text: "Os gráficos aceitam cores, fundo, textos de eixo, grade, estilo de barras e paleta de pizza.",
    bullets: ["Salve para manter o visual ao reabrir.", "Use cores com contraste em apresentações.", "Alterne entre tema claro e escuro no topo."],
  },
  {
    icon: FileDown,
    title: "Exportação",
    text: "A exportação gera um PDF com os gráficos e a análise da IA.",
    bullets: ["Confira o dashboard antes de exportar.", "Use títulos claros nos gráficos.", "Atualize a fonte antes de gerar relatórios recorrentes."],
  },
  {
    icon: MessageCircle,
    title: "Chats da IA",
    text: "O chat serve para tirar dúvidas, pedir explicações e discutir ideias sobre dados.",
    bullets: ["Use o chat para perguntas abertas.", "Use dashboards para análise visual estruturada.", "As conversas ficam no menu lateral."],
  },
];

export default function Help() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <Reveal>
        <Card className="glass overflow-hidden">
          <CardHeader className="gap-3">
            <Badge variant="secondary" className="w-fit gap-1.5">
              <Sparkles /> Central de ajuda
            </Badge>
            <CardTitle className="text-3xl tracking-tight sm:text-4xl">
              Guia do <span className="text-gradient">DataPilot AI</span>
            </CardTitle>
            <p className="text-muted-foreground max-w-2xl">Aprenda a cadastrar dados, criar dashboards com IA, manter fontes atualizadas e colaborar com outras pessoas.</p>
          </CardHeader>
        </Card>
      </Reveal>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((step, index) => (
          <Reveal key={step.title} delay={stagger(index) + 0.1}>
            <Tilt max={9}>
              <div className="glass flex flex-col gap-1 rounded-2xl p-4">
                <step.icon className="text-primary mb-2 size-6" style={{ transform: "translateZ(28px)" }} />
                <strong>{step.title}</strong>
                <span className="text-muted-foreground text-sm">{step.text}</span>
              </div>
            </Tilt>
          </Reveal>
        ))}
      </section>

      <Reveal delay={0.3}>
        <Card className="glass">
          <CardContent className="pt-2">
            <Accordion type="single" collapsible defaultValue={SECTIONS[0].title}>
              {SECTIONS.map((section) => (
                <AccordionItem key={section.title} value={section.title}>
                  <AccordionTrigger className="gap-3 text-base">
                    <span className="flex items-center gap-3">
                      <span className="bg-primary/12 text-primary grid size-9 place-items-center rounded-lg">
                        <section.icon className="size-4" />
                      </span>
                      {section.title}
                    </span>
                  </AccordionTrigger>
                  <AccordionContent className="flex flex-col gap-3 pl-12">
                    <p className="text-muted-foreground">{section.text}</p>
                    <ul className="text-muted-foreground flex list-disc flex-col gap-1.5 pl-5 text-sm">
                      {section.bullets.map((bullet) => (
                        <li key={bullet}>{bullet}</li>
                      ))}
                    </ul>
                  </AccordionContent>
                </AccordionItem>
              ))}
            </Accordion>
          </CardContent>
        </Card>
      </Reveal>

      <Alert>
        <AlertTriangle />
        <AlertTitle>Limites e cuidados</AlertTitle>
        <AlertDescription>A qualidade da análise depende da qualidade da fonte: colunas mal nomeadas e dados incompletos reduzem a precisão. Revise os resultados da IA antes de decisões críticas.</AlertDescription>
      </Alert>
    </div>
  );
}
