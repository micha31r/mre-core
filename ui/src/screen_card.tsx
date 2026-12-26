import { Card, Typography } from "@heroui/react";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

import { Logo } from "./logo";


type ScreenCardProps = {
  title: string;
  description?: string;

  // The last line of the card, such as a link to another screen.
  footer?: ReactNode;
  children?: ReactNode;
};

export function ScreenCard({ title, description, footer, children }: ScreenCardProps) {
  const cardRef = useRef<HTMLElement>(null);

  // The link that led here is gone, and a screen reader would say nothing.
  useEffect(() => {
    if (document.activeElement === document.body) {
      cardRef.current?.focus();
    }
  }, []);

  return (
    <main
      ref={cardRef}
      className="gray-accent flex min-h-dvh items-center justify-center p-4 outline-none"
      tabIndex={-1}
    >
      <Card className="w-full max-w-sm gap-6 p-6">
        <Card.Header className="items-center gap-1 text-center">
          <Logo isAnimated className="mb-4 size-12" />
          <Typography type="h1" align="center" className="text-lg">
            {title}
          </Typography>
          {description === undefined ? null : (
            <Card.Description className="max-w-full text-balance wrap-break-word">
              {description}
            </Card.Description>
          )}
        </Card.Header>
        {children === undefined ? null : (
          <Card.Content className="gap-6">{children}</Card.Content>
        )}
        {footer === undefined ? null : (
          <Card.Footer className="justify-center gap-1 text-sm text-muted">{footer}</Card.Footer>
        )}
      </Card>
    </main>
  );
}
