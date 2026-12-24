import { api } from "../api/platform";
import { formatAmount } from "../format";
import { useAsync } from "./useAsync";
import { usePolling } from "./usePolling";

/** Qualité mesurée du contrôle automatique. Le backend la calcule une fois, en arrière-plan. */
export function usePerformance() {
  const { data, error, reload } = useAsync(() => api.performance());
  usePolling(reload, 3000, data?.state === "computing");
  const perf = data?.state === "ready" && data.tested > 0 ? data : null;
  const frauds = perf ? perf.truePositive + perf.falseNegative : 0;
  const alerts = perf ? perf.truePositive + perf.falsePositive : 0;
  return {
    perf,
    error: error ?? (data?.state === "failed" ? "La mesure a échoué. Regardez le terminal du backend." : null),
    reload,
    detection: perf && frauds ? perf.truePositive / frauds : null,
    precision: perf && alerts ? perf.truePositive / alerts : null,
    accuracy: perf ? (perf.truePositive + perf.trueNegative) / perf.tested : null,
    note: perf
      ? `test sur ${formatAmount(perf.tested)} transactions connues`
      : error || data?.state === "failed"
        ? "Mesure indisponible"
        : data?.state === "ready"
          ? "Aucune transaction connue à tester"
          : "Calcul en cours…",
  };
}
