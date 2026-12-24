import { Button, Card, Form, Tabs } from "@heroui/react";
import { startAuthentication } from "@simplewebauthn/browser";
import type { PublicKeyCredentialRequestOptionsJSON } from "@simplewebauthn/browser";
import { useState } from "react";
import type { ReactNode, SyntheticEvent } from "react";

import { ApiError, apiRequest } from "./api";
import {
  EmailCodeField,
  ErrorAlert,
  FormTextField,
  NewPasswordField,
  SuccessAlert,
  readField,
  useFormSubmission,
} from "./form_helpers";


type Screen =
  | { name: "log_in"; notice: string | null }
  | { name: "sign_up" }
  | { name: "confirm_email"; email: string }
  | { name: "second_step"; twoFactorToken: string; methods: string[] }
  | { name: "forgot_password" }
  | { name: "reset_password"; email: string };

type ShowScreen = (screen: Screen) => void;

type LogInResult = {
  session_token: string | null;
  two_factor_token: string | null;
  two_factor_methods: string[];
};

const cookieNotKeptMessage =
  "You logged in, but this browser did not keep the login cookie. " +
  "Open the site over https, or use another browser.";

const logInScreen: Screen = {
  name: "log_in",
  notice: null,
};

export function AuthScreens({ onLoggedIn }: { onLoggedIn: () => Promise<void> }) {
  const [screen, setScreen] = useState<Screen>(logInScreen);

  // Check that the login cookie works, so a browser that drops it, such as Safari
  // on http://localhost, shows a message instead of the log in screen again.
  async function finishLogIn() {
    try {
      await apiRequest("GET", "/v1/account");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        throw new Error(cookieNotKeptMessage);
      }

      throw error;
    }

    await onLoggedIn();
  }

  if (screen.name === "sign_up") {
    return <SignUpScreen showScreen={setScreen} />;
  }

  if (screen.name === "confirm_email") {
    return <ConfirmEmailScreen email={screen.email} showScreen={setScreen} />;
  }

  if (screen.name === "second_step") {
    return (
      <SecondStepScreen
        twoFactorToken={screen.twoFactorToken}
        methods={screen.methods}
        showScreen={setScreen}
        onLoggedIn={finishLogIn}
      />
    );
  }

  if (screen.name === "forgot_password") {
    return <ForgotPasswordScreen showScreen={setScreen} />;
  }

  if (screen.name === "reset_password") {
    return <ResetPasswordScreen email={screen.email} showScreen={setScreen} />;
  }

  return <LogInScreen notice={screen.notice} showScreen={setScreen} onLoggedIn={finishLogIn} />;
}

type ScreenCardProps = {
  title: string;
  description?: string;
  children: ReactNode;
};

function ScreenCard({ title, description, children }: ScreenCardProps) {
  return (
    <div className="flex justify-center p-4">
      <Card className="w-full max-w-md">
        <Card.Header>
          <Card.Title>{title}</Card.Title>
          {description === undefined ? null : <Card.Description>{description}</Card.Description>}
        </Card.Header>
        <Card.Content className="flex flex-col gap-4">{children}</Card.Content>
      </Card>
    </div>
  );
}

function BackToLogInButton({ showScreen }: { showScreen: ShowScreen }) {
  return (
    <Button variant="ghost" onPress={() => showScreen(logInScreen)}>
      Back to log in
    </Button>
  );
}

type LogInScreenProps = {
  notice: string | null;
  showScreen: ShowScreen;
  onLoggedIn: () => Promise<void>;
};

function LogInScreen({ notice, showScreen, onLoggedIn }: LogInScreenProps) {
  const submission = useFormSubmission();
  const [submittedEmail, setSubmittedEmail] = useState("");
  const logInError = submission.error;
  const isEmailUnconfirmed = logInError instanceof ApiError && logInError.status === 403;

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = readField(fields, "email");
    const password = readField(fields, "password");
    setSubmittedEmail(email);

    submission.run(async () => {
      const result = await apiRequest<LogInResult>("POST", "/v1/login", {
        email,
        password,
      });

      if (result.two_factor_token !== null) {
        showScreen({
          name: "second_step",
          twoFactorToken: result.two_factor_token,
          methods: result.two_factor_methods,
        });
        return;
      }

      await onLoggedIn();
    });
  }

  return (
    <ScreenCard title="Log in">
      <SuccessAlert message={notice} />
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <FormTextField
          name="password"
          label="Password"
          type="password"
          autoComplete="current-password"
        />
        <ErrorAlert error={submission.error} />
        {isEmailUnconfirmed ? (
          <Button
            variant="secondary"
            onPress={() => showScreen({ name: "confirm_email", email: submittedEmail })}
          >
            Enter the code from the email
          </Button>
        ) : null}
        <Button type="submit" isPending={submission.isPending}>
          Log in
        </Button>
      </Form>
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" onPress={() => showScreen({ name: "sign_up" })}>
          Create an account
        </Button>
        <Button variant="ghost" onPress={() => showScreen({ name: "forgot_password" })}>
          Forgot password?
        </Button>
      </div>
    </ScreenCard>
  );
}

function SignUpScreen({ showScreen }: { showScreen: ShowScreen }) {
  const submission = useFormSubmission();

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = readField(fields, "email");
    const password = readField(fields, "password");

    submission.run(async () => {
      await apiRequest("POST", "/v1/signup", {
        email,
        password,
      });
      showScreen({ name: "confirm_email", email });
    });
  }

  return (
    <ScreenCard title="Create an account">
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <FormTextField
          name="password"
          label="Password"
          type="password"
          autoComplete="new-password"
          minLength={12}
          description="At least 12 characters."
        />
        <ErrorAlert error={submission.error} />
        <Button type="submit" isPending={submission.isPending}>
          Create account
        </Button>
      </Form>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}

type ConfirmEmailScreenProps = {
  email: string;
  showScreen: ShowScreen;
};

function ConfirmEmailScreen({ email, showScreen }: ConfirmEmailScreenProps) {
  const submission = useFormSubmission();
  const resendSubmission = useFormSubmission();
  const [resendNotice, setResendNotice] = useState<string | null>(null);

  function sendNewCode() {
    setResendNotice(null);

    resendSubmission.run(async () => {
      await apiRequest("POST", "/v1/email/resend", { email });
      setResendNotice(
        "If a new code can be sent, it is on its way. " +
          "Codes go out at most once a minute and 5 times a day.",
      );
    });
  }

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const code = readField(fields, "code");

    submission.run(async () => {
      await apiRequest("POST", "/v1/email/confirm", {
        email,
        code,
      });
      showScreen({ name: "log_in", notice: "Your email is confirmed. Log in to continue." });
    });
  }

  return (
    <ScreenCard title="Confirm your email" description={`We sent a six-digit code to ${email}.`}>
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <EmailCodeField />
        <ErrorAlert error={submission.error} />
        <Button type="submit" isPending={submission.isPending}>
          Confirm email
        </Button>
      </Form>
      <ErrorAlert error={resendSubmission.error} />
      <SuccessAlert message={resendNotice} />
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" isPending={resendSubmission.isPending} onPress={sendNewCode}>
          Send a new code
        </Button>
        <BackToLogInButton showScreen={showScreen} />
      </div>
    </ScreenCard>
  );
}

type SecondStepScreenProps = {
  twoFactorToken: string;
  methods: string[];
  showScreen: ShowScreen;
  onLoggedIn: () => Promise<void>;
};

function SecondStepScreen({
  twoFactorToken,
  methods,
  showScreen,
  onLoggedIn,
}: SecondStepScreenProps) {
  const hasPasskey = methods.includes("passkey");
  const hasTotp = methods.includes("totp");

  return (
    <ScreenCard title="Second step" description="Finish logging in with one of these.">
      <Tabs>
        <Tabs.ListContainer>
          <Tabs.List aria-label="Second step">
            {hasPasskey ? (
              <Tabs.Tab id="passkey">
                Passkey
                <Tabs.Indicator />
              </Tabs.Tab>
            ) : null}
            {hasTotp ? (
              <Tabs.Tab id="totp">
                Authenticator app
                <Tabs.Indicator />
              </Tabs.Tab>
            ) : null}
            <Tabs.Tab id="recovery_code">
              Recovery code
              <Tabs.Indicator />
            </Tabs.Tab>
          </Tabs.List>
        </Tabs.ListContainer>
        {hasPasskey ? (
          <Tabs.Panel className="pt-4" id="passkey">
            <PasskeyLogIn twoFactorToken={twoFactorToken} onLoggedIn={onLoggedIn} />
          </Tabs.Panel>
        ) : null}
        {hasTotp ? (
          <Tabs.Panel className="pt-4" id="totp">
            <CodeLogIn
              path="/v1/login/totp"
              label="Code from your authenticator app"
              twoFactorToken={twoFactorToken}
              onLoggedIn={onLoggedIn}
            />
          </Tabs.Panel>
        ) : null}
        <Tabs.Panel className="pt-4" id="recovery_code">
          <CodeLogIn
            path="/v1/login/recovery_code"
            label="One of your saved recovery codes"
            twoFactorToken={twoFactorToken}
            onLoggedIn={onLoggedIn}
          />
        </Tabs.Panel>
      </Tabs>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}

type PasskeyLogInProps = {
  twoFactorToken: string;
  onLoggedIn: () => Promise<void>;
};

function PasskeyLogIn({ twoFactorToken, onLoggedIn }: PasskeyLogInProps) {
  const submission = useFormSubmission();

  function logInWithPasskey() {
    submission.run(async () => {
      const optionsJSON = await apiRequest<PublicKeyCredentialRequestOptionsJSON>(
        "POST",
        "/v1/login/passkey/start",
        { two_factor_token: twoFactorToken },
      );
      const credential = await startAuthentication({ optionsJSON });
      await apiRequest("POST", "/v1/login/passkey/finish", {
        two_factor_token: twoFactorToken,
        credential,
      });
      await onLoggedIn();
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <ErrorAlert error={submission.error} />
      <Button isPending={submission.isPending} onPress={logInWithPasskey}>
        Use your passkey
      </Button>
    </div>
  );
}

type CodeLogInProps = {
  path: string;
  label: string;
  twoFactorToken: string;
  onLoggedIn: () => Promise<void>;
};

function CodeLogIn({ path, label, twoFactorToken, onLoggedIn }: CodeLogInProps) {
  const submission = useFormSubmission();

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const code = readField(fields, "code");

    submission.run(async () => {
      await apiRequest("POST", path, {
        two_factor_token: twoFactorToken,
        code,
      });
      await onLoggedIn();
    });
  }

  return (
    <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
      <FormTextField name="code" label={label} autoComplete="one-time-code" />
      <ErrorAlert error={submission.error} />
      <Button type="submit" isPending={submission.isPending}>
        Log in
      </Button>
    </Form>
  );
}

function ForgotPasswordScreen({ showScreen }: { showScreen: ShowScreen }) {
  const submission = useFormSubmission();

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = readField(fields, "email");

    submission.run(async () => {
      await apiRequest("POST", "/v1/password/forgot", { email });
      showScreen({ name: "reset_password", email });
    });
  }

  return (
    <ScreenCard
      title="Reset your password"
      description="We will email you a six-digit code to set a new password."
    >
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <ErrorAlert error={submission.error} />
        <Button type="submit" isPending={submission.isPending}>
          Send code
        </Button>
      </Form>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}

type ResetPasswordScreenProps = {
  email: string;
  showScreen: ShowScreen;
};

function ResetPasswordScreen({ email, showScreen }: ResetPasswordScreenProps) {
  const submission = useFormSubmission();

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const code = readField(fields, "code");
    const newPassword = readField(fields, "new_password");

    submission.run(async () => {
      await apiRequest("POST", "/v1/password/reset", {
        email,
        code,
        new_password: newPassword,
      });
      showScreen({ name: "log_in", notice: "Your password is changed. Log in with it." });
    });
  }

  return (
    <ScreenCard
      title="Set a new password"
      description={`If ${email} has an account, we sent it a six-digit code.`}
    >
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <EmailCodeField />
        <NewPasswordField />
        <ErrorAlert error={submission.error} />
        <Button type="submit" isPending={submission.isPending}>
          Set password
        </Button>
      </Form>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}
