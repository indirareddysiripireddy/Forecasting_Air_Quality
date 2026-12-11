import Link from "next/link";
export default function NotFound() {
  return (
    <section className="state">
      <h1>That view isn’t here.</h1>
      <p>Return to the environmental workspace.</p>
      <Link href="/dashboard" className="button mt">
        Open dashboard
      </Link>
    </section>
  );
}
