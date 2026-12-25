import {
  Alert,
  Button,
  Description,
  FieldError,
  Form,
  Input,
  Label,
  TextField,
} from "@heroui/react";
import { useState } from "react";
import type { ReactNode, SyntheticEvent } from "react";


export function useAction() {
  const [isPending, setIsPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<void>) {
    setIsPending(true);
    setError(null);

    try {
      await action();
    } catch (caughtError) {
      setError(caughtError);
    } finally {
      setIsPending(false);
    }
  }

  return {
    isPending,
    error,
    run,
    clearError: () => setError(null),
  };
}

export function readField(fields: FormData, name: string): string {
  const value = fields.get(name);

  if (typeof value === "string") {
    return value;
  }

  return "";
}

export function ErrorAlert({ error }: { error: unknown }) {
  if (error === null) {
    return null;
  }

  let message = "Something went wrong. Try again.";

  if (error instanceof Error) {
    message = error.message;
  }

  return (
    <Alert status="danger">
      <Alert.Indicator />
      <Alert.Content>
        <Alert.Title>{message}</Alert.Title>
      </Alert.Content>
    </Alert>
  );
}

export function SuccessAlert({ message }: { message: string | null }) {
  if (message === null) {
    return null;
  }

  return (
    <Alert status="success">
      <Alert.Indicator />
      <Alert.Content>
        <Alert.Title>{message}</Alert.Title>
      </Alert.Content>
    </Alert>
  );
}

type SubmitFormProps = {
  submitLabel: string;
  submitVariant?: "primary" | "secondary" | "danger";
  onSubmit: (fields: FormData) => Promise<void>;
  onCancel?: () => void;
  children: ReactNode;
};

/**
 * Shows the error when onSubmit fails, and empties the fields when it succeeds.
 */
export function SubmitForm({
  submitLabel,
  submitVariant = "primary",
  onSubmit,
  onCancel,
  children,
}: SubmitFormProps) {
  const submission = useAction();

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);

    submission.run(async () => {
      await onSubmit(fields);
      form.reset();
    });
  }

  return (
    <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
      {children}
      <ErrorAlert error={submission.error} />
      <div className="flex gap-2">
        <Button type="submit" variant={submitVariant} isPending={submission.isPending}>
          {submitLabel}
        </Button>
        {onCancel === undefined ? null : (
          <Button variant="ghost" onPress={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </Form>
  );
}

type FormTextFieldProps = {
  name: string;
  label: string;
  type?: "text" | "email" | "password";
  autoComplete?: string;
  inputMode?: "text" | "numeric";
  minLength?: number;
  description?: string;
};

export function FormTextField({
  name,
  label,
  type = "text",
  autoComplete,
  inputMode,
  minLength,
  description,
}: FormTextFieldProps) {
  return (
    <TextField
      isRequired
      name={name}
      type={type}
      autoComplete={autoComplete}
      inputMode={inputMode}
      minLength={minLength}
    >
      <Label>{label}</Label>
      <Input />
      {description === undefined ? null : <Description>{description}</Description>}
      <FieldError />
    </TextField>
  );
}

export function CurrentPasswordField() {
  return (
    <FormTextField
      name="password"
      label="Current password"
      type="password"
      autoComplete="current-password"
    />
  );
}

export function NewPasswordField({ label = "New password" }: { label?: string }) {
  return (
    <FormTextField
      name="new_password"
      label={label}
      type="password"
      autoComplete="new-password"
      minLength={12}
      description="At least 12 characters."
    />
  );
}

export function EmailCodeField() {
  return (
    <FormTextField
      name="code"
      label="Six-digit code"
      autoComplete="one-time-code"
      inputMode="numeric"
    />
  );
}
