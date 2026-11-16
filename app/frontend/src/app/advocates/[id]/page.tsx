"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { use } from "react";
import { Award, CalendarClock, GraduationCap, Mail, MapPin, Phone } from "lucide-react";

import type { AdvocateCaseLink, AdvocateDirectoryItem } from "@/lib/api/client";
import { getAdvocate, listAdvocateCases } from "@/lib/api/client";
import { userHasPermission } from "@/lib/auth/permissions";
import { useAuthStore } from "@/lib/auth/store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";

function formatInr(value: number): string {
  return `₹${value.toLocaleString("en-IN")}`;
}

export default function AdvocateDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [advocate, setAdvocate] = useState<AdvocateDirectoryItem | null>(null);
  const [cases, setCases] = useState<AdvocateCaseLink[]>([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const user = useAuthStore((s) => s.user);
  // Linked cases are case data; only show them to users who can read cases.
  const canReadCases = Boolean(user) && userHasPermission(user, "case_read");

  useEffect(() => {
    setLoading(true);
    Promise.all([getAdvocate(id), canReadCases ? listAdvocateCases(id) : Promise.resolve(null)])
      .then(([advocateResult, casesResult]) => {
        if (advocateResult.ok) setAdvocate(advocateResult.data);
        else setNotFound(true);
        if (casesResult?.ok) setCases(casesResult.data.items);
      })
      .finally(() => setLoading(false));
  }, [id, canReadCases]);

  if (loading) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 py-8">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (notFound || !advocate) {
    return (
      <div className="mx-auto max-w-2xl py-16 text-center">
        <p className="text-lg font-medium">Advocate not found</p>
        <p className="mt-2 text-sm text-muted-foreground">
          This profile may not exist or is not yet verified.
        </p>
        <Button asChild variant="outline" className="mt-4">
          <Link href="/advocates">Back to directory</Link>
        </Button>
      </div>
    );
  }

  const p = advocate.profile;
  // The API only returns the contact channels the advocate chose to publish.
  const hasContact = Boolean(advocate.email || advocate.phone || p.office_address);
  const hasAvailability =
    p.availability.days_of_week.length > 0 || p.availability.time_slots.length > 0;

  return (
    <div className="mx-auto max-w-2xl space-y-6 py-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{advocate.full_name ?? advocate.email}</h1>
          <p className="text-sm text-muted-foreground font-mono mt-0.5">{p.bar_council_id}</p>
        </div>
        {p.ratings_count > 0 && (
          <Badge variant="secondary" className="text-sm">
            ★ {p.ratings_avg?.toFixed(1)} ({p.ratings_count})
          </Badge>
        )}
      </div>

      {p.bio && (
        <Card>
          <CardContent className="pt-6 text-sm leading-relaxed text-muted-foreground">
            {p.bio}
          </CardContent>
        </Card>
      )}

      {hasContact && (
        <Card>
          <CardHeader>
            <CardTitle>Contact</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm">
            {advocate.email && (
              <a
                href={`mailto:${advocate.email}`}
                className="flex items-center gap-3 hover:text-primary"
              >
                <Mail className="h-4 w-4 shrink-0 text-muted-foreground" />
                <span className="break-all">{advocate.email}</span>
              </a>
            )}
            {advocate.phone && (
              <a
                href={`tel:${advocate.phone.replace(/\s+/g, "")}`}
                className="flex items-center gap-3 hover:text-primary"
              >
                <Phone className="h-4 w-4 shrink-0 text-muted-foreground" />
                <span>{advocate.phone}</span>
              </a>
            )}
            {p.office_address && (
              <div className="flex items-start gap-3">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                <span>{p.office_address}</span>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Details</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 text-sm">
          {p.years_of_experience !== null && (
            <div className="flex justify-between">
              <span className="text-muted-foreground">Experience</span>
              <span>{p.years_of_experience} years</span>
            </div>
          )}

          {p.specializations.length > 0 && (
            <>
              <Separator />
              <div>
                <p className="text-muted-foreground mb-2">Specializations</p>
                <div className="flex flex-wrap gap-1.5">
                  {p.specializations.map((s) => (
                    <Badge key={s} variant="secondary" className="capitalize">
                      {s}
                    </Badge>
                  ))}
                </div>
              </div>
            </>
          )}

          {p.languages.length > 0 && (
            <>
              <Separator />
              <div className="flex justify-between">
                <span className="text-muted-foreground">Languages</span>
                <span>{p.languages.join(", ").toUpperCase()}</span>
              </div>
            </>
          )}

          {p.jurisdictions.length > 0 && (
            <>
              <Separator />
              <div>
                <p className="text-muted-foreground mb-2">Jurisdictions</p>
                <div className="flex flex-col gap-1">
                  {p.jurisdictions.map((j, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <Badge variant="outline" className="capitalize text-xs">
                        {j.level.replaceAll("_", " ")}
                      </Badge>
                      <span>
                        {j.name}
                        {j.state ? `, ${j.state}` : ""}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {(p.consultation_fee_min_inr !== null || p.consultation_fee_max_inr !== null) && (
            <>
              <Separator />
              <div className="flex justify-between">
                <span className="text-muted-foreground">Consultation fee</span>
                <span>
                  {p.consultation_fee_min_inr !== null
                    ? formatInr(p.consultation_fee_min_inr)
                    : "—"}
                  {p.consultation_fee_max_inr !== null
                    ? ` – ${formatInr(p.consultation_fee_max_inr)}`
                    : ""}
                </span>
              </div>
            </>
          )}

          {hasAvailability && (
            <>
              <Separator />
              <div>
                <p className="mb-2 flex items-center gap-2 text-muted-foreground">
                  <CalendarClock className="h-4 w-4" />
                  Availability
                </p>
                <div className="flex flex-col gap-1">
                  {p.availability.days_of_week.length > 0 && (
                    <span>{p.availability.days_of_week.join(", ")}</span>
                  )}
                  {p.availability.time_slots.length > 0 && (
                    <span className="text-muted-foreground">
                      {p.availability.time_slots.join(" · ")}
                    </span>
                  )}
                  {p.availability.lead_time_days ? (
                    <span className="text-xs text-muted-foreground">
                      Book at least {p.availability.lead_time_days} day
                      {p.availability.lead_time_days === 1 ? "" : "s"} ahead
                    </span>
                  ) : null}
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {p.education.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4" />
              Education
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2 text-sm">
            {p.education.map((e, i) => (
              <div key={i} className="flex justify-between gap-4">
                <span>
                  <span className="font-medium">{e.degree}</span>
                  <span className="text-muted-foreground"> · {e.institution}</span>
                </span>
                {e.year ? <span className="text-muted-foreground">{e.year}</span> : null}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {p.notable_cases.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Award className="h-4 w-4" />
              Notable work
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm">
            {p.notable_cases.map((item, i) => (
              <div key={i} className="rounded-md border border-border bg-muted/30 px-3 py-2">
                <p className="font-medium">{item.title ?? "Untitled matter"}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {[item.court, item.year].filter(Boolean).join(" · ")}
                </p>
                {item.outcome && <p className="mt-1 text-muted-foreground">{item.outcome}</p>}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {canReadCases && (
        <Card>
          <CardHeader>
            <CardTitle>Cases</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2 text-sm">
            {cases.length === 0 ? (
              <p className="text-muted-foreground">No linked cases yet.</p>
            ) : (
              cases.map((item) => (
                <Link
                  key={item.id}
                  href={`/document-summary?document_id=${encodeURIComponent(item.document_id)}`}
                  className="rounded-md border border-border bg-muted/30 px-3 py-2 transition-colors hover:bg-muted/50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-foreground">
                      {item.document_title ?? "Untitled case document"}
                    </span>
                    <Badge variant={item.status === "verified" ? "good" : "warn"}>
                      {item.status}
                    </Badge>
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    {item.court_name ?? "Court unknown"}
                    {item.order_date ? ` · ${item.order_date}` : ""}
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      )}

      <Button asChild variant="outline">
        <Link href="/advocates">Back to directory</Link>
      </Button>
    </div>
  );
}
