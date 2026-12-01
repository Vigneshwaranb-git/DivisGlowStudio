import { NextResponse, type NextRequest } from "next/server";

/**
 * Cheap gate: send visitors without the session cookie to the login page. This is NOT the security
 * boundary: every admin API call is authorised by the API itself (JWT + role check).
 */
export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  if (pathname === "/admin/login") return NextResponse.next();
  if (!req.cookies.get("dgs_access") && !req.cookies.get("dgs_session")) {
    const url = req.nextUrl.clone();
    url.pathname = "/admin/login";
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }
  const res = NextResponse.next();
  res.headers.set("X-Robots-Tag", "noindex, nofollow");
  return res;
}

export const config = { matcher: ["/admin/:path*"] };
