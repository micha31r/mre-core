import { Alert, Description, FieldError, Input, Label, TextField } from "@heroui/react";
import { useState } from "react";


export function useFormSubmission() {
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

export function NewPasswordField() {
  return (
    <FormTextField
      name="new_password"
      label="New password"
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
