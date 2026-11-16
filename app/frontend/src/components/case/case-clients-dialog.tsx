"use client";

import { useCallback, useEffect, useState } from "react";
import { KeyRound, Loader2, Trash2, UserPlus, Users } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  type CaseClient,
  addCaseClient,
  listCaseClients,
  removeCaseClient,
} from "@/lib/api/client";

type CreatedAccount = { email: string; temporaryPassword: string };

/**
 * Lets the advocate who created a case share it with their citizen clients.
 * Unregistered emails get a new citizen account with a one-time password.
 */
export function CaseClientsDialog({ documentId }: { documentId: string }) {
  const [open, setOpen] = useState(false);
  const [clients, setClients] = useState<CaseClient[]>([]);
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [needsName, setNeedsName] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [createdAccount, setCreatedAccount] = useState<CreatedAccount | null>(null);

  const loadClients = useCallback(async () => {
    setLoading(true);
    const result = await listCaseClients(documentId);
    if (result.ok) {
      setClients(result.data.items);
    } else {
      setError(result.error.message || "Could not load clients.");
    }
    setLoading(false);
  }, [documentId]);

  useEffect(() => {
    if (open) void loadClients();
  }, [open, loadClients]);

  function resetForm() {
    setEmail("");
    setFullName("");
    setPhone("");
    setNeedsName(false);
  }

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setCreatedAccount(null);
    setSubmitting(true);
    try {
      const result = await addCaseClient(documentId, {
        email: email.trim(),
        ...(needsName ? { full_name: fullName.trim(), phone: phone.trim() || undefined } : {}),
      });
      if (!result.ok) {
        if (result.error.code === "full_name_required") {
          setNeedsName(true);
          return;
        }
        setError(result.error.message || "Could not add client.");
        return;
      }
      if (result.data.temporary_password) {
        setCreatedAccount({
          email: result.data.item.email,
          temporaryPassword: result.data.temporary_password,
        });
      }
      resetForm();
      await loadClients();
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRemove(client: CaseClient) {
    setError(null);
    setRemovingId(client.citizen_user_id);
    try {
      const result = await removeCaseClient(documentId, client.citizen_user_id);
      if (!result.ok) {
        setError(result.error.message || "Could not remove client.");
        return;
      }
      setClients((prev) => prev.filter((c) => c.citizen_user_id !== client.citizen_user_id));
    } finally {
      setRemovingId(null);
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)} className="shrink-0">
        <Users className="mr-1 h-4 w-4" />
        Clients
      </Button>

      <Dialog
        open={open}
        onOpenChange={(next) => {
          setOpen(next);
          if (!next) {
            setError(null);
            setCreatedAccount(null);
            resetForm();
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Case clients</DialogTitle>
            <DialogDescription>
              Clients can view this case (documents, summary, action plan and dashboard) but cannot
              change it.
            </DialogDescription>
          </DialogHeader>

          {createdAccount && (
            <Alert>
              <KeyRound className="h-4 w-4" />
              <AlertTitle>Account created — share these login details</AlertTitle>
              <AlertDescription>
                <div className="mt-1 flex flex-col gap-1 font-mono text-xs">
                  <span>Email: {createdAccount.email}</span>
                  <span>Temporary password: {createdAccount.temporaryPassword}</span>
                </div>
                <p className="mt-2 text-xs">This password is shown only once.</p>
              </AlertDescription>
            </Alert>
          )}

          <div className="flex flex-col gap-2">
            {loading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading clients...
              </div>
            ) : clients.length === 0 ? (
              <p className="text-sm text-muted-foreground">No clients added yet.</p>
            ) : (
              <ul className="flex flex-col divide-y divide-border rounded-md border border-border">
                {clients.map((client) => (
                  <li
                    key={client.citizen_user_id}
                    className="flex items-center justify-between gap-3 px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{client.full_name}</p>
                      <p className="truncate text-xs text-muted-foreground">{client.email}</p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={removingId === client.citizen_user_id}
                      onClick={() => void handleRemove(client)}
                      className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                      aria-label={`Remove ${client.full_name}`}
                    >
                      {removingId === client.citizen_user_id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Trash2 className="h-4 w-4" />
                      )}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form onSubmit={handleAdd} className="flex flex-col gap-3 border-t border-border pt-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="case-client-email">Client email</Label>
              <Input
                id="case-client-email"
                type="email"
                required
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setNeedsName(false);
                }}
                placeholder="client@example.com"
              />
            </div>

            {needsName && (
              <>
                <p className="text-xs text-muted-foreground">
                  No account uses this email yet. Enter your client&apos;s details to create a
                  citizen account for them.
                </p>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="case-client-name">Full name</Label>
                  <Input
                    id="case-client-name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="case-client-phone">Phone (optional)</Label>
                  <Input
                    id="case-client-phone"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                  />
                </div>
              </>
            )}

            {error && <p className="text-sm text-destructive">{error}</p>}

            <div className="flex justify-end">
              <Button type="submit" size="sm" disabled={submitting || !email.trim()}>
                {submitting ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <UserPlus className="mr-2 h-4 w-4" />
                )}
                {needsName ? "Create account and add" : "Add client"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
