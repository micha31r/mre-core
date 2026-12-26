/** Shows enough of an email address to recognize it, such as jan*****@example.com. */
export function maskEmail(email: string) {
  const nameLength = email.lastIndexOf("@");
  const shownLength = Math.max(Math.min(3, nameLength - 1), 0);
  return `${email.slice(0, shownLength)}*****${email.slice(nameLength)}`;
}
