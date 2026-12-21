import { apiClient } from "./client";
import type { LedgerEntry, TopUpStatus } from "../types";

export async function fetchTopUp(): Promise<TopUpStatus> {
  const { data } = await apiClient.get<TopUpStatus>("/api/wallet/topup");
  return data;
}

export async function claimTopUp(): Promise<LedgerEntry> {
  const { data } = await apiClient.post<LedgerEntry>("/api/wallet/topup");
  return data;
}
