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
        <linearGradient id="ec-pearl-sage-grad" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#A8BBAE" />
          <stop offset="52%" stopColor="#60796A" />
          <stop offset="100%" stopColor="#303638" />
        </linearGradient>
      </defs>
      <rect width="36" height="36" rx="10" fill="url(#ec-pearl-sage-grad)" />
      <rect x="0.75" y="0.75" width="34.5" height="34.5" rx="9.25" stroke="#C6AD83" strokeOpacity="0.45" />
      <rect x="7" y="9" width="10" height="18" rx="2" fill="#F0EEE8" fillOpacity="0.97" />
      <rect x="19" y="9" width="10" height="18" rx="2" fill="#D9DDE0" fillOpacity="0.9" />
      <path d="M10 14H14M10 18H14M10 22H14" stroke="#303638" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M22 14H26M22 18H26" stroke="#303638" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="24" cy="22" r="1.75" fill="#C6AD83" />
    </svg>
  );
}
