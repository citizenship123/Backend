import { AnimatedLogo } from '@/components/logo';

const CHIPS = [
  { label: 'Cited answers', pos: 'left-0 top-12', delay: '0s' },
  { label: 'Adaptive quizzes', pos: 'right-0 top-24', delay: '1.1s' },
  { label: 'Study plans', pos: 'bottom-20 left-6', delay: '2s' },
  { label: 'Gap reports', pos: 'bottom-10 right-8', delay: '2.9s' },
];

/**
 * Decorative landing-hero visual: the mascot logo as an animated centrepiece
 * with ambient colour glow, slow orbit rings, and floating glass accent chips.
 * Purely visual — no data, all motion respects prefers-reduced-motion.
 */
export function HeroVisual() {
  return (
    <div className="relative flex min-h-[420px] items-center justify-center overflow-hidden lg:min-h-[520px]">
      <style>{`
        @keyframes hvBlobA { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(26px,-22px) scale(1.12); } }
        @keyframes hvBlobB { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(-28px,20px) scale(1.1); } }
        @keyframes hvOrbit { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes hvChip  { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
        .hv-a { animation: hvBlobA 15s ease-in-out infinite; }
        .hv-b { animation: hvBlobB 18s ease-in-out infinite; }
        .hv-orbit { animation: hvOrbit 30s linear infinite; }
        .hv-chip { animation: hvChip 6s ease-in-out infinite; }
        @media (prefers-reduced-motion: reduce) {
          .hv-a, .hv-b, .hv-orbit, .hv-chip { animation: none; }
        }
      `}</style>

      {/* Ambient colour */}
      <div className="hv-a absolute left-[8%] top-[6%] h-64 w-64 rounded-full bg-primary/25 blur-3xl" aria-hidden="true" />
      <div className="hv-b absolute bottom-[6%] right-[6%] h-72 w-72 rounded-full bg-teal-500/20 blur-3xl" aria-hidden="true" />

      {/* Orbit rings */}
      <div className="hv-orbit absolute h-[360px] w-[360px] rounded-full border border-dashed border-border/70" aria-hidden="true" />
      <div className="absolute h-[250px] w-[250px] rounded-full border border-border/50" aria-hidden="true" />

      {/* Floating glass accent chips */}
      {CHIPS.map((c) => (
        <span
          key={c.label}
          className={`hv-chip absolute ${c.pos} rounded-full border bg-card/80 px-3 py-1.5 text-xs font-medium text-foreground shadow-sm backdrop-blur`}
          style={{ animationDelay: c.delay }}
        >
          {c.label}
        </span>
      ))}

      {/* Mascot centrepiece */}
      <AnimatedLogo size={196} />
    </div>
  );
}
