import { buttonVariants } from "@heroui/react";
import type { ButtonProps } from "@heroui/react";
import type { ReactNode } from "react";
import { Link } from "react-aria-components";


type LinkButtonProps = Pick<ButtonProps, "size" | "variant"> & {
  href: string;

  // Runs as the link opens, such as to count downloads.
  onPress?: () => void;
  children: ReactNode;
};

/**
 * A link that looks like a button.
 */
export function LinkButton({ href, onPress, size, variant, children }: LinkButtonProps) {
  return (
    <Link href={href} onPress={onPress} className={buttonVariants({ size, variant })}>
      {children}
    </Link>
  );
}
