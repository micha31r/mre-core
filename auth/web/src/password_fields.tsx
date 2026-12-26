import { FormTextField } from "../../../ui/src";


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
