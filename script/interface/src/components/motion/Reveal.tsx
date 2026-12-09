import { motion, type HTMLMotionProps } from "motion/react";

/** Fades and rises into place; `delay` staggers siblings. */
export function Reveal({ delay = 0, ...props }: HTMLMotionProps<"div"> & { delay?: number }) {
  return <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay, ease: [0.22, 1, 0.36, 1] }} {...props} />;
}

export const stagger = (index: number, step = 0.06) => index * step;
