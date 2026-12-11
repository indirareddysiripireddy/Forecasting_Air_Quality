"use client";
export default function ErrorBoundary({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <section className="state" role="alert">
      <h2>This view could not be rendered.</h2>
      <p>
        Please try again. If the issue continues, check the application logs.
      </p>
      <button className="button secondary mt" onClick={reset}>
        Try again
      </button>
    </section>
  );
}
