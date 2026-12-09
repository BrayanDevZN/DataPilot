import { motion } from "motion/react";
import { BarChart3, BrainCircuit, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import Aurora from "@/components/brand/Aurora";
import Cube3D from "@/components/brand/Cube3D";
import Logo from "@/components/brand/Logo";
import Tilt from "@/components/motion/Tilt";
import ThemeToggle from "@/components/ThemeToggle";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}

const FEATURES = [
  { icon: BarChart3, title: "Dashboards em segundos", text: "Envie uma planilha e a IA monta gráficos e análises." },
  { icon: BrainCircuit, title: "Copiloto de dados", text: "Converse com seus números e receba insights práticos." },
  { icon: ShieldCheck, title: "Acesso protegido", text: "Sessão segura e verificação em duas etapas opcional." },
];

export default function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <main className="relative grid min-h-svh lg:grid-cols-[1.1fr_1fr]">
      <Aurora />

      <div className="absolute top-4 right-4 z-10">
        <ThemeToggle />
      </div>

      <section className="relative hidden flex-col justify-between gap-10 overflow-hidden p-12 lg:flex">
        <Logo />

        <div className="flex flex-col gap-8">
          <motion.div initial={{ opacity: 0, x: -24 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.7 }} className="flex flex-col gap-4">
            <h2 className="max-w-lg text-5xl leading-[1.05] font-bold tracking-tight">
              Seus dados, <span className="text-gradient">pilotados por IA</span>
            </h2>
            <p className="text-muted-foreground max-w-md text-lg">Transforme planilhas em decisões com dashboards inteligentes e um copiloto que entende o seu negócio.</p>
          </motion.div>

          <div className="relative flex h-56 items-center justify-center">
            <Cube3D size={150} className="animate-float" />
          </div>

          <ul className="grid gap-3">
            {FEATURES.map(({ icon: Icon, title: featureTitle, text }, index) => (
              <motion.li key={featureTitle} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 + index * 0.12 }}>
                <Tilt max={5} className="glass flex items-center gap-4 rounded-2xl p-4">
                  <span className="bg-brand text-primary-foreground grid size-11 shrink-0 place-items-center rounded-xl shadow-lg shadow-primary/20">
                    <Icon className="size-5" />
                  </span>
                  <span className="flex flex-col">
                    <strong className="text-sm font-semibold">{featureTitle}</strong>
                    <span className="text-muted-foreground text-sm">{text}</span>
                  </span>
                </Tilt>
              </motion.li>
            ))}
          </ul>
        </div>
      </section>

      <section className="flex flex-col items-center justify-center gap-6 p-4 sm:p-8">
        <Logo className="lg:hidden" />

        <motion.div initial={{ opacity: 0, y: 24, rotateX: 8 }} animate={{ opacity: 1, y: 0, rotateX: 0 }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }} className="scene w-full max-w-md">
          <Card className="glass gradient-border shadow-primary/10 shadow-2xl">
            <CardHeader>
              <CardTitle className="text-2xl">{title}</CardTitle>
              <CardDescription>{subtitle}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">{children}</CardContent>
          </Card>
        </motion.div>

        {footer}
      </section>
    </main>
  );
}
