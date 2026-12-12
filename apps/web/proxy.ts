import { NextResponse, type NextRequest } from "next/server";
import { SLUGS } from "@/lib/slugs";

/**
 * An unknown incident should be a real 404. Left to the page, the not-found UI streams after a
 * 200 has already been sent, which search engines and monitors read as a working page.
 */
export function proxy(request: NextRequest) {
  const slug = request.nextUrl.pathname.split("/")[2];
  if (!(SLUGS as readonly string[]).includes(slug)) {
    return NextResponse.rewrite(new URL("/__missing", request.url));
  }
  return NextResponse.next();
}

export const config = { matcher: "/incidents/:slug/:path*" };
