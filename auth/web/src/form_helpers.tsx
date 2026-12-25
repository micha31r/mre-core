import {
  Alert,
  Button,
  Description,
  FieldError,
  Form,
  Input,
  InputOTP,
  Label,
  TextField,
} from "@heroui/react";
import { createContext, useContext, useId, useState } from "react";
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
    <Alert status="danger" role="alert">
      <Alert.Indicator />
      <Alert.Content>
        <Alert.Title>{message}</Alert.Title>
      </Alert.Content>
    </Alert>
  );
}

/**
 * How often the form around a field has failed.
 */
export const FailureCountContext = createContext(0);

export function useFormSubmit(onSubmit: (fields: FormData) => Promise<void>) {
  const submission = useAction();
  const [failureCount, setFailureCount] = useState(0);

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);

    submission.run(async () => {
      try {
        await onSubmit(fields);
      } catch (error) {
        setFailureCount((count) => count + 1);
        throw error;
      }
    });
  }

  return {
    isPending: submission.isPending,
    error: submission.error,
    failureCount,
    handleSubmit,
  };
}

type SubmitFormProps = {
  submitLabel: string;
  onSubmit: (fields: FormData) => Promise<void>;
  children: ReactNode;
};

export function SubmitForm({ submitLabel, onSubmit, children }: SubmitFormProps) {
  const { isPending, error, failureCount, handleSubmit } = useFormSubmit(onSubmit);

  return (
    <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
      <FailureCountContext value={failureCount}>{children}</FailureCountContext>
      <ErrorAlert error={error} />
      <Button fullWidth type="submit" isPending={isPending}>
        {submitLabel}
      </Button>
    </Form>
  );
}

type FormTextFieldProps = {
  name: string;
  label: string;
  type?: "text" | "email" | "password";
  autoComplete?: string;
  minLength?: number;
  description?: string;
};

export function FormTextField({
  name,
  label,
  type = "text",
  autoComplete,
  minLength,
  description,
}: FormTextFieldProps) {
  return (
    <TextField
      isRequired
      variant="secondary"
      name={name}
      type={type}
      autoComplete={autoComplete}
      minLength={minLength}
    >
      {/* Every one of these fields is required, so none needs a star. */}
      <Label className="after:content-none">{label}</Label>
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

const CODE_LENGTH = 6;

type SixDigitCodeFieldProps = {
  label: string;
  autoFocus?: boolean;
};

export function SixDigitCodeField({ label, autoFocus = false }: SixDigitCodeFieldProps) {
  const inputId = useId();
  const failureCount = useContext(FailureCountContext);

  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={inputId}>{label}</Label>
      {/* A full field cannot take a new code, so the key empties it after a wrong one. */}
      <InputOTP
        key={failureCount}
        autoFocus={autoFocus || failureCount > 0}
        required
        id={inputId}
        name="code"
        variant="secondary"
        maxLength={CODE_LENGTH}
        minLength={CODE_LENGTH}
        autoComplete="one-time-code"
      >
        <InputOTP.Group className="flex-1">
          <InputOTP.Slot index={0} />
          <InputOTP.Slot index={1} />
          <InputOTP.Slot index={2} />
        </InputOTP.Group>
        <InputOTP.Separator />
        <InputOTP.Group className="flex-1">
          <InputOTP.Slot index={3} />
          <InputOTP.Slot index={4} />
          <InputOTP.Slot index={5} />
        </InputOTP.Group>
      </InputOTP>
    </div>
  );
}
