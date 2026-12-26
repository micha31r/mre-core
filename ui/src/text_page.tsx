import { Card, Typography } from "@heroui/react";
import Markdown from "react-markdown";

import { SiteLayout } from "./site_layout";
import type { SiteLayoutProps } from "./site_layout";


export type SiteProps = Omit<SiteLayoutProps, "children">;

type TextPageProps = SiteProps & {
  // Written in Markdown. A quote is shown as a card.
  children: string;
};

/**
 * A page for visitors that is mostly text.
 */
export function TextPage({ children, ...site }: TextPageProps) {
  return (
    <SiteLayout {...site}>
      <Typography.Prose className="mx-auto max-w-2xl pt-10 text-pretty sm:pt-14 [&_h1]:mb-6 [&_h1]:text-5xl [&_h1]:leading-none [&_h1]:font-medium [&_h1]:tracking-tighter [&_h2]:mt-10 [&_h2]:mb-3 [&_h2]:text-xl [&_p+p]:mt-4">
        <Markdown
          components={{
            blockquote: ({ children: quote }) => (
              <Card className="mt-10 p-6 text-balance text-muted">{quote}</Card>
            ),
          }}
        >
          {children}
        </Markdown>
      </Typography.Prose>
    </SiteLayout>
  );
}

type HelpPageProps = SiteProps & {
  email: string;

  // The questions and answers, written in Markdown.
  children: string;
};

/**
 * Answers common questions, and says where to ask others.
 */
export function HelpPage({ email, children, ...site }: HelpPageProps) {
  const emailLink = `[${email}](mailto:${email})`;
  const contact =
    site.repositoryUrl === undefined
      ? `email ${emailLink}`
      : `[report a problem](${site.repositoryUrl}/issues) on GitHub or email ${emailLink}`;

  return (
    <TextPage {...site}>
      {`# Help\n\n${children}\n\n> For any other questions, please ${contact}.`}
    </TextPage>
  );
}
