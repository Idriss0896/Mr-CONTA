type LogoProps = {
  size?: number;
  className?: string;
};

/**
 * Emblème officiel MR CONTA : le « C » vert du logo, sur pastille claire.
 * L'image source est déclinée dans `public/mr-conta-emblem.png` afin de
 * rester nette à toutes les tailles (header, avatar de l'agent, footer).
 */
export function Logo({ size = 44, className }: LogoProps) {
  return (
    <img
      className={className ? `logo-mrconta ${className}` : "logo-mrconta"}
      src="/mr-conta-emblem.png"
      width={size}
      height={size}
      alt="Logo MR CONTA"
      draggable={false}
    />
  );
}
