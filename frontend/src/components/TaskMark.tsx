
interface TaskMarkProps {
  size?: number;
}

export function TaskMark({ size = 32 }: TaskMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      focusable="false"
      style={{ display: "block" }}
    >
      {/* Outer amber outline */}
      <rect
        x="9"
        y="10"
        width="46"
        height="44"
        rx="11"
        stroke="#C9A900"
        strokeWidth="2.8"
      />

      {/* Task lines */}
      <path
        d="M20 23H25 M31 23H44"
        stroke="#F1F1F1"
        strokeWidth="3"
        strokeLinecap="round"
      />

      <path
        d="M20 33H25 M31 33H44"
        stroke="#F1F1F1"
        strokeWidth="3"
        strokeLinecap="round"
      />

      <path
        d="M20 43H25 M31 43H39"
        stroke="#F1F1F1"
        strokeWidth="3"
        strokeLinecap="round"
      />

      {/* Amber completion tick */}
      <path
        d="M43 40L46.5 43.5L53 36.5"
        stroke="#C9A900"
        strokeWidth="2.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
