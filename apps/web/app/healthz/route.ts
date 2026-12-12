// Liveness for the web container. Deliberately independent of the API and database.
export function GET() {
  return Response.json({ status: "ok", service: "rootline-web" });
}
