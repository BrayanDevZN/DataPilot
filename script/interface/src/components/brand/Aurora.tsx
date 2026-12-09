/** The glowing background behind every screen. */
export default function Aurora() {
  return (
    <>
      <div className="aurora" aria-hidden />
      <div className="grid-bg pointer-events-none fixed inset-0 -z-10 opacity-60" aria-hidden />
    </>
  );
}
