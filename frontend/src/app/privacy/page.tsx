import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Privacy | Ilm AI",
  description: "How Ilm AI handles account and password reset information.",
};

export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-12 text-sm leading-7">
      <h1 className="mb-6 text-3xl font-semibold">Ilm AI privacy notice</h1>
      <p className="mb-6">Last updated: 4 October 2026</p>

      <h2 className="mt-8 text-xl font-semibold">Account and learning data</h2>
      <p>
        Ilm AI processes the account details, study content, documents, and
        messages you choose to provide so it can operate your account and the
        learning features you use. The service stores account and application
        data in its database and document storage. AI features send the content
        needed for your request to the configured AI provider.
      </p>

      <h2 className="mt-8 text-xl font-semibold">Password reset email</h2>
      <p>
        When you request a password reset, Ilm AI uses your email address to
        check for an account and, if one exists, sends a short-lived reset link.
        The link expires after 30 minutes. Reset messages are sent through the
        Gmail API from the Ilm AI sender mailbox and may remain in that mailbox’s
        Sent folder. The mail integration requests only permission to send
        messages; it does not request permission to read your Gmail inbox.
      </p>

      <h2 className="mt-8 text-xl font-semibold">Your choices and contact</h2>
      <p>
        You can choose not to upload documents or use AI features. For questions
        about your information, access, or deletion, email{" "}
        <a
          className="underline"
          href="mailto:samadjonsayfullayev3106@gmail.com"
        >
          samadjonsayfullayev3106@gmail.com
        </a>
        .
      </p>
      <p className="mt-8">
        <Link className="underline" href="/login">
          Return to Ilm AI
        </Link>
      </p>
    </main>
  );
}
