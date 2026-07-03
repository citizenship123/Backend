import { BookOpenCheck, Brain, CalendarDays, MessageSquareText } from 'lucide-react';
import { AnimatedLogo } from '@/components/logo';

const CHIPS = [
  { label: 'Cited answers', Icon: MessageSquareText, pos: 'left-1 top-10', delay: '0s' },
  { label: 'Adaptive quizzes', Icon: BookOpenCheck, pos: 'right-0 top-24', delay: '1.1s' },
  { label: 'Knowledge gaps', Icon: Brain, pos: 'bottom-24 left-0', delay: '2s' },
  { label: 'Study plans', Icon: CalendarDays, pos: 'bottom-10 right-6', delay: '2.9s' },
];

const TWINKLES = [
  'left-[20%] top-[28%] h-1.5 w-1.5 bg-primary/60',
  'right-[22%] top-[40%] h-1 w-1 bg-teal-400/70',
  'left-[30%] bottom-[26%] h-1 w-1 bg-primary/50',
  'right-[28%] bottom-[34%] h-1.5 w-1.5 bg-teal-400/60',
];

/**
 * Decorative landing-hero visual — the mascot as an animated centrepiece over a
 * rich, layered backdrop: dot-grid texture, drifting colour glows, concentric
 * orbit rings with travelling dots, a halo, floating icon chips, and twinkles.
 * Purely visual; all motion respects prefers-reduced-motion.
 */
export function HeroVisual() {
  return (
    <div className="relative flex min-h-[460px] items-center justify-center overflow-hidden lg:min-h-[560px]">
      <style>{`
        @keyframes hvA { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(28px,-24px) scale(1.15); } }
        @keyframes hvB { 0%,100% { transform: translate(0,0) scale(1); } 50% { transform: translate(-30px,22px) scale(1.12); } }
        @keyframes hvSpin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes hvSpinR { from { transform: rotate(0deg); } to { transform: rotate(-360deg); } }
        @keyframes hvChip { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-9px); } }
        @keyframes hvTwinkle { 0%,100% { opacity: .25; transform: scale(.8); } 50% { opacity: 1; transform: scale(1.2); } }
        @keyframes hvHalo { 0%,100% { opacity: .5; transform: scale(.95); } 50% { opacity: .85; transform: scale(1.08); } }
        .hv-a { animation: hvA 15s ease-in-out infinite; }
        .hv-b { animation: hvB 18s ease-in-out infinite; }
        .hv-cw { animation: hvSpin 24s linear infinite; }
        .hv-ccw { animation: hvSpinR 32s linear infinite; }
        .hv-chip { animation: hvChip 6s ease-in-out infinite; }
        .hv-tw { animation: hvTwinkle 3.5s ease-in-out infinite; }
        .hv-halo { animation: hvHalo 6s ease-in-out infinite; }
        .hv-grid {
          background-image: radial-gradient(circle at center, hsl(var(--border)) 1px, transparent 1.4px);
          background-size: 26px 26px;
          -webkit-mask-image: radial-gradient(ellipse at center, #000 28%, transparent 72%);
          mask-image: radial-gradient(ellipse at center, #000 28%, transparent 72%);
          opacity: .55;
        }
        @media (prefers-reduced-motion: reduce) {
          .hv-a,.hv-b,.hv-cw,.hv-ccw,.hv-chip,.hv-tw,.hv-halo { animation: none; }
        }
      `}</style>

      {/* Textured dot grid + drifting colour glows */}
      <div className="hv-grid absolute inset-0" aria-hidden="true" />
      <div className="absolute h-[420px] w-[420px] rounded-full bg-primary/15 blur-[110px]" aria-hidden="true" />
      <div className="hv-a absolute left-[8%] top-[8%] h-56 w-56 rounded-full bg-primary/30 blur-3xl" aria-hidden="true" />
      <div className="hv-b absolute bottom-[8%] right-[6%] h-64 w-64 rounded-full bg-teal-500/25 blur-3xl" aria-hidden="true" />

      {/* Concentric rings + travelling dots */}
      <div className="absolute h-[420px] w-[420px] rounded-full border border-border/40" aria-hidden="true" />
      <div className="hv-cw absolute h-[420px] w-[420px]" aria-hidden="true">
        <span className="absolute left-1/2 top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-primary shadow-[0_0_14px_2px] shadow-primary/70" />
      </div>
      <div className="absolute h-[300px] w-[300px] rounded-full border border-dashed border-border/60" aria-hidden="true" />
      <div className="hv-ccw absolute h-[300px] w-[300px]" aria-hidden="true">
        <span className="absolute left-1/2 top-0 h-2 w-2 -translate-x-1/2 rounded-full bg-teal-400 shadow-[0_0_12px_2px] shadow-teal-400/70" />
      </div>
      <div className="absolute h-[210px] w-[210px] rounded-full border border-border/50" aria-hidden="true" />

      {/* Twinkling accents */}
      {TWINKLES.map((t, i) => (
        <span key={i} className={`hv-tw absolute rounded-full ${t}`} style={{ animationDelay: `${i * 0.8}s` }} aria-hidden="true" />
      ))}

      {/* Mascot halo + centrepiece */}
      <div className="hv-halo absolute h-[200px] w-[200px] rounded-[2.5rem] bg-primary/25 blur-2xl" aria-hidden="true" />
      <AnimatedLogo size={168} />

      {/* Floating icon chips */}
      {CHIPS.map(({ label, Icon, pos, delay }) => (
        <span
          key={label}
          className={`hv-chip absolute ${pos} inline-flex items-center gap-1.5 rounded-full border bg-card/85 px-3 py-1.5 text-xs font-medium text-foreground shadow-lg shadow-black/10 backdrop-blur`}
          style={{ animationDelay: delay }}
        >
          <Icon className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          {label}
        </span>
      ))}
    </div>
  );
}
