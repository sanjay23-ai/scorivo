import { auth } from "@/lib/auth/server";

// Proxies the browser's sign-in requests to Neon Auth. Without the env variables, sign-in is off: 404.
const off = () => new Response("Sign-in isn't set up", { status: 404 });
const handlers = auth?.handler();

export const GET = handlers?.GET ?? off;
export const POST = handlers?.POST ?? off;
export const PUT = handlers?.PUT ?? off;
export const PATCH = handlers?.PATCH ?? off;
export const DELETE = handlers?.DELETE ?? off;
