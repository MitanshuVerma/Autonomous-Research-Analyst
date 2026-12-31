import { motion, useReducedMotion, useScroll, useSpring, useTransform } from 'motion/react';
import { useEffect, useRef, useState } from 'react';
import { BlurText } from '@/components/reactbits';
import { EASE_OUT } from '@/lib/motion';
import { HeroSketchAnimation } from './HeroSketchAnimation';

export interface LandingHeroMorphProps {
  sidebarOpen: boolean;
  onSettledChange?: (settled: boolean) => void;
}

const CAPABILITIES = [
  'arXiv · Semantic Scholar · Web',
  'Claim-level verification',
  'Passage-linked citations',
];

/**
 * Full-viewport opening screen over the live WebGL Galaxy:
 * - Left: Crisp editorial "Veritas Research" lockup + tagline + supporting description + metadata line.
 * - Right: Enlarged animated pencil drafting an evidence verification sheet.
 * On scroll, "Veritas Research" smoothly shrinks and glides straight to the top-left slot.
 */
export function LandingHeroMorph({ sidebarOpen, onSettledChange }: LandingHeroMorphProps) {
  const prefersReduced = useReducedMotion();
  const anchorRef = useRef<HTMLDivElement | null>(null);
  const [viewport, setViewport] = useState(() => ({
    width: typeof window !== 'undefined' ? window.innerWidth : 1280,
    height: typeof window !== 'undefined' ? window.innerHeight : 800,
  }));
  const [anchorPos, setAnchorPos] = useState({ left: 100, top: 280 });

  useEffect(() => {
    const measure = () => {
      setViewport({ width: window.innerWidth, height: window.innerHeight });
      const rect = anchorRef.current?.getBoundingClientRect();
      if (rect) {
        setAnchorPos({ left: rect.left, top: rect.top + window.scrollY });
      }
    };
    measure();
    window.addEventListener('resize', measure);

    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (observer && anchorRef.current?.parentElement) {
      observer.observe(anchorRef.current.parentElement);
    }

    const id = window.setTimeout(measure, 300);
    return () => {
      window.removeEventListener('resize', measure);
      observer?.disconnect();
      window.clearTimeout(id);
    };
  }, [sidebarOpen]);

  const { scrollY } = useScroll();
  const scrollRange = Math.max(300, viewport.height * 0.58);
  const rawProgress = useTransform(scrollY, [0, scrollRange], [0, 1]);
  const progress = useSpring(rawProgress, { stiffness: 260, damping: 32, mass: 0.35 });

  useEffect(() => {
    const emit = (val: number) => onSettledChange?.(val >= 0.94);
    emit(rawProgress.get());
    const unsub = rawProgress.on('change', emit);
    return () => unsub();
  }, [rawProgress, onSettledChange]);

  const isDesktop = viewport.width >= 1024;
  const sidebarWidth = isDesktop ? (sidebarOpen ? 268 : 52) : 0;
  const targetLeft = isDesktop ? (sidebarOpen ? 14 : 76) : 62;
  const targetTop = isDesktop ? (sidebarOpen ? 17 : 18) : 18;

  const heroFontSize = Math.max(44, Math.min(82, (viewport.width - sidebarWidth) * 0.068));
  const targetFontSize = isDesktop && sidebarOpen ? 17 : 16;
  const endScale = targetFontSize / heroFontSize;

  const x = useTransform(progress, [0, 1], [anchorPos.left, targetLeft]);
  const y = useTransform(progress, [0, 1], [anchorPos.top, targetTop]);
  const scale = useTransform(progress, [0, 1], [1, endScale]);
  const wordOpacity = useTransform(progress, [0, 0.9, 1], [1, 1, 0]);

  const secondaryOpacity = useTransform(progress, [0, 0.35], [1, 0]);
  const secondaryY = useTransform(progress, [0, 0.35], [0, -18]);
  const sketchOpacity = useTransform(progress, [0, 0.55], [1, 0]);
  const sketchY = useTransform(progress, [0, 0.55], [0, -28]);

  return (
    <>
      {!prefersReduced && (
        <motion.div
          style={{
            x,
            y,
            scale,
            opacity: wordOpacity,
            transformOrigin: '0% 0%',
          }}
          className="pointer-events-none fixed top-0 left-0 z-50 whitespace-nowrap"
          aria-hidden="true"
        >
          <span
            style={{ fontSize: `${heroFontSize}px` }}
            className="inline-block font-serif font-medium leading-[1.03] tracking-[-0.025em] text-ink"
          >
            <BlurText
              text="Veritas Research"
              animateBy="words"
              direction="top"
              effect="blur"
              delay={90}
              stepDuration={0.42}
              blur={12}
              distance={26}
              trigger="load"
              className="font-serif font-medium leading-[1.03] tracking-[-0.025em] text-ink"
            />
          </span>
        </motion.div>
      )}

      <section
        aria-label="Welcome to Veritas Research"
        className="relative mx-auto flex min-h-[100svh] w-full max-w-6xl flex-col justify-center px-6 py-16 sm:px-10 lg:flex-row lg:items-center lg:justify-between lg:gap-14"
      >
        {/* Left column: shared left edge for title, tagline, context copy, and capabilities */}
        <div className="relative z-10 min-w-0 max-w-xl text-left">
          <h1
            className={
              prefersReduced
                ? 'font-serif text-5xl font-medium tracking-[-0.025em] text-ink sm:text-7xl'
                : 'sr-only'
            }
          >
            Veritas Research
          </h1>

          {/* Invisible anchor matching exact starting coords of the fixed morphing wordmark */}
          {!prefersReduced && (
            <div
              ref={anchorRef}
              style={{ height: `${heroFontSize * 1.05}px` }}
              aria-hidden="true"
            />
          )}

          <motion.p
            style={prefersReduced ? undefined : { opacity: secondaryOpacity, y: secondaryY }}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.34, ease: EASE_OUT }}
            className="mt-4 text-[1.15rem] font-normal leading-snug text-ink sm:text-[1.3rem]"
          >
            Your personal AI-powered researcher
          </motion.p>

          <motion.p
            style={prefersReduced ? undefined : { opacity: secondaryOpacity, y: secondaryY }}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.46, ease: EASE_OUT }}
            className="mt-4 max-w-[46ch] text-[0.95rem] leading-relaxed text-ink-secondary"
          >
            Plan your investigation, gather academic and web sources, and inspect the exact passage
            behind every factual claim — with disagreements and evidence gaps left visible.
          </motion.p>

          <motion.div
            style={prefersReduced ? undefined : { opacity: secondaryOpacity, y: secondaryY }}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.6, ease: EASE_OUT }}
            className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-white/[0.12] pt-5 text-xs tracking-wide text-ink-muted"
          >
            {CAPABILITIES.map((item, idx) => (
              <span key={item} className="inline-flex items-center gap-4">
                <span>{item}</span>
                {idx < CAPABILITIES.length - 1 && (
                  <span className="h-3 w-px bg-white/[0.14]" aria-hidden="true" />
                )}
              </span>
            ))}
          </motion.div>
        </div>

        {/* Right side: enriched animated pencil drafting an evidence sheet */}
        <motion.div
          style={prefersReduced ? undefined : { opacity: sketchOpacity, y: sketchY }}
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.72, delay: 0.25, ease: EASE_OUT }}
          className="mt-14 flex shrink-0 justify-center lg:mt-0 lg:justify-end"
        >
          <HeroSketchAnimation />
        </motion.div>
      </section>
    </>
  );
}
