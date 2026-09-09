import Image from 'next/image';

/**
 * Small brand tile — the Ilm AI logo in a rounded, app-icon-style container.
 * The source art has a white background, so we frame it as a tile that reads
 * cleanly on both the light (paper) and dark themes.
 */
export function AppLogo({ size = 36, className = '' }: { size?: number; className?: string }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[10px] bg-white shadow-sm ring-1 ring-black/5 ${className}`}
      style={{ width: size, height: size }}
    >
      <Image
        src="/logo.webp"
        unoptimized
        alt="Ilm AI"
        width={size}
        height={size}
        className="h-full w-full object-cover"
        priority
      />
    </span>
  );
}

/**
 * Large, 3D-animated logo: a gentle vertical float, a subtle Y-axis rotation
 * (perspective), and a pulsing glow behind it. All motion is disabled under
 * prefers-reduced-motion.
 */
export function AnimatedLogo({ size = 148, className = '' }: { size?: number; className?: string }) {
  return (
    <div className={className} style={{ perspective: 900 }}>
      <style>{`
        @keyframes alFloat { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-12px); } }
        @keyframes alSpin  { 0% { transform: rotateY(-9deg); } 50% { transform: rotateY(9deg); } 100% { transform: rotateY(-9deg); } }
        @keyframes alGlow  { 0%,100% { opacity:.28; transform: scale(.9); } 50% { opacity:.55; transform: scale(1.06); } }
        .al-float { animation: alFloat 5s ease-in-out infinite; }
        .al-spin  { animation: alSpin 8s ease-in-out infinite; transform-style: preserve-3d; will-change: transform; }
        .al-glow  { animation: alGlow 5s ease-in-out infinite; }
        @media (prefers-reduced-motion: reduce) {
          .al-float, .al-spin, .al-glow { animation: none; }
        }
      `}</style>
      <div className="al-float relative" style={{ width: size, height: size }}>
        <div className="al-glow absolute inset-2 rounded-full bg-primary/40 blur-2xl" aria-hidden="true" />
        <div className="al-spin relative">
          <Image
            src="/logo.webp"
            unoptimized
            alt="Ilm AI"
            width={size}
            height={size}
            className="rounded-3xl shadow-2xl shadow-primary/20 ring-1 ring-black/5"
            priority
          />
        </div>
      </div>
    </div>
  );
}
