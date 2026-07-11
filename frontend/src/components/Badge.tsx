export function Badge({ status }: { status: string }) {
  const variant =
    status === "SUCCEEDED" || status === "indexed"
      ? "success"
      : status === "FAILED"
      ? "danger"
      : status === "NEEDS_REVIEW" || status === "created"
      ? "warning"
      : "muted";
  return <span className={`badge ${variant}`}>{status}</span>;
}
