"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type AdvocateDirectoryItem, updateAdvocateMe } from "@/lib/api/client";

/**
 * Lets an advocate choose what citizens see on their public profile:
 * office address, and whether their email / phone are shown.
 */
export function AdvocatePublicContactCard({
  advocate,
  onSaved,
}: {
  advocate: AdvocateDirectoryItem;
  onSaved: (updated: AdvocateDirectoryItem) => void;
}) {
  const prefs = advocate.profile.contact_preferences;
  const [officeAddress, setOfficeAddress] = useState(advocate.profile.office_address ?? "");
  const [showEmail, setShowEmail] = useState(prefs.email);
  const [showPhone, setShowPhone] = useState(prefs.phone);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const result = await updateAdvocateMe({
        office_address: officeAddress.trim(),
        contact_preferences: { email: showEmail, phone: showPhone, in_app: prefs.in_app },
      });
      if (!result.ok) {
        setError(result.error.message || "Could not save contact settings.");
        return;
      }
      setSaved(true);
      onSaved(result.data);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Public contact</CardTitle>
        <CardDescription>
          What citizens see on your directory profile once you are verified.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSave} className="flex flex-col gap-4 text-sm">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="office-address">Office address</Label>
            <Textarea
              id="office-address"
              rows={3}
              maxLength={500}
              value={officeAddress}
              onChange={(e) => setOfficeAddress(e.target.value)}
              placeholder="Chamber number, building, street, city, PIN code"
            />
          </div>

          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              className="h-4 w-4 accent-primary"
              checked={showEmail}
              onChange={(e) => setShowEmail(e.target.checked)}
            />
            Show my email ({advocate.email || "not set"})
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              className="h-4 w-4 accent-primary"
              checked={showPhone}
              onChange={(e) => setShowPhone(e.target.checked)}
            />
            Show my phone ({advocate.phone || "add one under Account details"})
          </label>

          {error && <p className="text-destructive">{error}</p>}
          {saved && <p className="text-good">Contact settings saved.</p>}

          <div>
            <Button type="submit" disabled={saving}>
              {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Save contact settings
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
