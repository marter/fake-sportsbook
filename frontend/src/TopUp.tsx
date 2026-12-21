import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { claimTopUp, fetchTopUp } from "./api/wallet";
import { extractErrorMessage } from "./api/client";
import { useAuth } from "./auth/AuthContext";
import { formatDateTime, formatMoney } from "./format";

/** The top-up status; refetched whenever the balance changes (bets, payouts, claims). */
function useTopUp() {
  const { me } = useAuth();
  return useQuery({
    queryKey: ["topup", me?.balance_cents],
    queryFn: fetchTopUp,
    enabled: !!me?.email_verified,
  });
}

/** Shown on every page while a player who has run low can claim the daily top-up. */
export function TopUpBanner() {
  const { refreshMe } = useAuth();
  const queryClient = useQueryClient();
  const { data: status } = useTopUp();
  const [claiming, setClaiming] = useState(false);
  const [claimed, setClaimed] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (claimed !== null) {
    return (
      <div className="topup-banner" role="status">
        <p>
          <strong>{formatMoney(claimed)} added.</strong> Good luck!
        </p>
        <button type="button" className="btn-secondary" onClick={() => setClaimed(null)}>
          Dismiss
        </button>
      </div>
    );
  }
  if (!status?.available) return null;

  async function claim() {
    setError(null);
    setClaiming(true);
    try {
      const entry = await claimTopUp();
      setClaimed(entry.amount_cents);
      await refreshMe();
      queryClient.invalidateQueries({ queryKey: ["topup"] });
      queryClient.invalidateQueries({ queryKey: ["ledger"] });
    } catch (err) {
      setError(extractErrorMessage(err, "Couldn't claim the top-up."));
      queryClient.invalidateQueries({ queryKey: ["topup"] });
    } finally {
      setClaiming(false);
    }
  }

  return (
    <div className="topup-banner" role="status">
      <p>
        <strong>Running low?</strong> Claim a free top-up back to{" "}
        {formatMoney(status.target_cents)}. One per day.
      </p>
      <button type="button" onClick={claim} disabled={claiming}>
        {claiming ? "Claiming…" : `Claim ${formatMoney(status.amount_cents)}`}
      </button>
      {error && <p className="form-error">{error}</p>}
    </div>
  );
}

/** One line on the account page explaining the top-up rule, or when the next one opens. */
export function TopUpHint() {
  const { data: status } = useTopUp();
  if (!status || status.available) return null; // the banner covers it
  const target = formatMoney(status.target_cents);
  return (
    <p className="hint">
      {status.next_available_at
        ? `Daily top-up claimed. The next one opens ${formatDateTime(status.next_available_at)}.`
        : `Daily top-up: if you drop below ${target} (counting open bets), you can top back up to ${target} once a day.`}
    </p>
  );
}
