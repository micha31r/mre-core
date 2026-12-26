import { Button, Modal } from "@heroui/react";
import type { KeyboardEvent, ReactNode } from "react";

import { ErrorAlert, FailureCountContext, useFormSubmit } from "./form_helpers";


type DialogProps = {
  // The button that opens the dialog.
  trigger: ReactNode;
  children: (close: () => void) => ReactNode;
};

/**
 * What the dialog shows is removed when it closes, so it opens empty again.
 */
export function Dialog({ trigger, children }: DialogProps) {
  return (
    <Modal>
      {trigger}
      <Modal.Backdrop className="gray-accent" isDismissable={false}>
        <Modal.Container>
          <Modal.Dialog>{({ close }) => children(close)}</Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>
    </Modal>
  );
}

type DialogFormProps = {
  title: string;
  description?: ReactNode;
  submitLabel: string;
  submitVariant?: "primary" | "danger";
  onSubmit: (fields: FormData) => Promise<void>;
  children?: ReactNode;
};

/**
 * Fills a Dialog with a form. The dialog stays open until onSubmit closes it, and
 * cannot be closed while onSubmit runs, so its result or error is always seen.
 */
export function DialogForm({
  title,
  description,
  submitLabel,
  submitVariant = "primary",
  onSubmit,
  children,
}: DialogFormProps) {
  const { isPending, error, failureCount, handleSubmit } = useFormSubmit(onSubmit);

  function keepOpenWhilePending(event: KeyboardEvent) {
    if (isPending && event.key === "Escape") {
      event.stopPropagation();
    }
  }

  return (
    <form className="contents" onSubmit={handleSubmit} onKeyDown={keepOpenWhilePending}>
      <Modal.CloseTrigger isDisabled={isPending} />
      <Modal.Header>
        <Modal.Heading>{title}</Modal.Heading>
      </Modal.Header>
      <Modal.Body className="flex flex-col gap-4">
        {description === undefined ? null : <p className="text-pretty">{description}</p>}
        <FailureCountContext value={failureCount}>{children}</FailureCountContext>
        <ErrorAlert error={error} />
      </Modal.Body>
      <Modal.Footer>
        <Button slot="close" variant="tertiary" isDisabled={isPending}>
          Cancel
        </Button>
        <Button type="submit" variant={submitVariant} isPending={isPending}>
          {submitLabel}
        </Button>
      </Modal.Footer>
    </form>
  );
}

type FormDialogProps = DialogFormProps & {
  trigger: ReactNode;
};

/**
 * A Dialog with one form, which closes when onSubmit succeeds.
 */
export function FormDialog({ trigger, onSubmit, ...formProps }: FormDialogProps) {
  return (
    <Dialog trigger={trigger}>
      {(close) => (
        <DialogForm
          {...formProps}
          onSubmit={async (fields) => {
            await onSubmit(fields);
            close();
          }}
        />
      )}
    </Dialog>
  );
}
