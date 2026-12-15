import type { Metadata } from "next";
import { Suspense } from "react";

import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Sign in · DeskFlow" };

export default function LoginPage() {
  return (
    <main className="flex flex-1 items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-sm rounded-xl border border-gray-200 bg-white p-8 shadow-sm">
        <h1 className="mb-1 text-2xl font-semibold">DeskFlow</h1>
        <p className="mb-6 text-sm text-gray-500">Sign in to your company&apos;s service desk.</p>
        {/* The form reads ?next= from the URL, which is only known at request time, so it sits
            behind a Suspense boundary; the rest of this page is prerendered. */}
        <Suspense>
          <LoginForm />
        </Suspense>
      </div>
    </main>
  );
}
