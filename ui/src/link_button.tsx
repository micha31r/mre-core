import { buttonVariants } from "@heroui/react";
import type { ButtonProps } from "@heroui/react";
import type { ReactNode } from "react";
import { Link } from "react-aria-components";


type LinkButtonProps = Pick<ButtonProps, "size" | "variant"> & {
  href: string;
  children: ReactNode;
};

/**
 * A link that looks like a button.
 */
export function LinkButton({ href, size, variant, children }: LinkButtonProps) {
  return (
    <Link href={href} className={buttonVariants({ size, variant })}>
      {children}
    </Link>
  );
}
