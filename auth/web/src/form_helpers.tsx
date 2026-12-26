import {
  Alert,
  Button,
  Description,
  FieldError,
  Form,
  Input,
  InputOTP,
  Label,
  REGEXP_ONLY_DIGITS_AND_CHARS,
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

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }

  return "Something went wrong. Try again.";
}

export function ErrorAlert({ error }: { error: unknown }) {
  if (error === null) {
    return null;
  }

  return (
    <Alert status="danger" role="alert">
      <Alert.Indicator />
      <Alert.Content>
        <Alert.Title>{getErrorMessage(error)}</Alert.Title>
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

const PLACEHOLDERS = {
  text: undefined,
  email: "jane@example.com",
  password: "Password",
};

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
      <Input placeholder={PLACEHOLDERS[type]} />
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

type CodeFieldProps = {
  label: string;
  autoFocus?: boolean;
};

export function SixDigitCodeField(props: CodeFieldProps) {
  return (
    <CodeField {...props} length={6} inputMode="numeric">
      <CodeSlots firstIndex={0} count={3} />
      <InputOTP.Separator />
      <CodeSlots firstIndex={3} count={3} />
    </CodeField>
  );
}

/**
 * Takes a reset or recovery code, such as "k7mq-x2pa-4hdt-w3rv".
 */
export function LongCodeField(props: CodeFieldProps) {
  return (
    <CodeField {...props} length={16} inputMode="text" className="grid grid-cols-2 gap-x-4">
      <CodeSlots firstIndex={0} count={4} />
      <CodeSlots firstIndex={4} count={4} />
      <CodeSlots firstIndex={8} count={4} />
      <CodeSlots firstIndex={12} count={4} />
    </CodeField>
  );
}

type CodeFieldLayoutProps = CodeFieldProps & {
  length: number;
  inputMode: "numeric" | "text";
  className?: string;
  children: ReactNode;
};

function CodeField({
  label,
  autoFocus = false,
  length,
  inputMode,
  className,
  children,
}: CodeFieldLayoutProps) {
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
        className={className}
        maxLength={length}
        minLength={length}
        inputMode={inputMode}
        pattern={REGEXP_ONLY_DIGITS_AND_CHARS}
        pasteTransformer={(pasted) => pasted.replace(/[^a-z0-9]/gi, "")}
        autoComplete="one-time-code"
      >
        {children}
      </InputOTP>
    </div>
  );
}

function CodeSlots({ firstIndex, count }: { firstIndex: number; count: number }) {
  return (
    <InputOTP.Group className="flex-1">
      {Array.from({ length: count }, (_, position) => (
        <InputOTP.Slot key={position} index={firstIndex + position} />
      ))}
    </InputOTP.Group>
  );
}
