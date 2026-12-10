// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { Container } from "@/components/marks";
import { ReviewForm, ReviewFormFromUrl } from "@/components/review-form";
import { submitReview } from "./actions";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "review" });
  return { title: t("title"), description: t("lede") };
}

export default async function ReviewPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("review");
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <div className="mt-10 max-w-2xl">
        <Suspense fallback={<ReviewForm action={submitReview} />}>
          <ReviewFormFromUrl action={submitReview} />
        </Suspense>
      </div>
    </Container>
  );
}
