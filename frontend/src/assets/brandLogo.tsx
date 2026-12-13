export function BrandMark({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="ec-red-grad" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#ef4444" />
          <stop offset="100%" stopColor="#be123c" />
        </linearGradient>
      </defs>
      <rect width="36" height="36" rx="10" fill="url(#ec-red-grad)" />
      <rect x="7" y="9" width="10" height="18" rx="2" className="fill-white/95" />
      <rect x="19" y="9" width="10" height="18" rx="2" className="fill-rose-100/90" />
      <path d="M10 14H14M10 18H14M10 22H14" stroke="#dc2626" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M22 14H26M22 18H26" stroke="#dc2626" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="24" cy="22" r="1.6" fill="#18181b" />
    </svg>
  );
}
