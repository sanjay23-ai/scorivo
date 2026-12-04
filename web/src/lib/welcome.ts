import nodemailer from "nodemailer";

import { sql } from "@/lib/db";

/**
 * The welcome email: sent once per account, the first time it opens its profile (Google sign-in lands there).
 * Off unless SMTP_USER and SMTP_PASSWORD are set. SMTP_HOST defaults to Gmail, where the password is an app password;
 * SMTP_PORT defaults to 465 (TLS from the start; other ports upgrade with STARTTLS when the server offers it).
 */
const { SMTP_HOST = "smtp.gmail.com", SMTP_PORT = "465", SMTP_USER, SMTP_PASSWORD, MAIL_FROM } = process.env;
const mailer = SMTP_USER && SMTP_PASSWORD
  ? nodemailer.createTransport({ host: SMTP_HOST, port: Number(SMTP_PORT), secure: SMTP_PORT === "465",
                                 auth: { user: SMTP_USER, pass: SMTP_PASSWORD } })
  : null;

type Recipient = { id: string; email: string; name?: string | null };

export async function sendWelcomeOnce(user: Recipient, site: string) {
  if (!mailer || !sql) return;
  try {
    const claimed = await sql`insert into welcome_emails (user_id) values (${user.id}) on conflict do nothing returning user_id`;
    if (claimed.length === 0) return; // already welcomed
    try {
      await mailer.sendMail({ from: MAIL_FROM || `Scorivo <${SMTP_USER}>`, to: user.email, subject: "Welcome to Scorivo",
                              ...welcome(user.name?.trim().split(/\s+/)[0] || "there", site) });
    } catch (e) {
      await sql`delete from welcome_emails where user_id = ${user.id}`; // try again on their next visit
      throw e;
    }
  } catch (e) {
    console.error("welcome email not sent:", e instanceof Error ? e.message : e);
  }
}

function welcome(name: string, site: string) {
  const text = `Hi ${name},

Thanks for joining Scorivo. Your account is ready.

- Follow your teams: press the star next to a team on a league table or match page. Their matches come first on the day view.
- See the model's chances for every match in 22 leagues, with live scores on match day.
- Check the track record: how the model did on every match it predicted before kick-off.

Open Scorivo: ${site}
Your profile: ${site}/account

Scorivo shows probabilities, not tips. No model can tell you the result of a football match. 18+. If gambling stops being fun, get free, confidential help at https://www.begambleaware.org.

You're getting this one-off email because you created a Scorivo account with this address. Scorivo doesn't send newsletters.`;

  const p = 'style="margin:0 0 16px;font-size:16px;line-height:1.5"';
  const html = `<!doctype html><html><body style="margin:0;background:#f6f3ec;color:#141414;font-family:Arial,Helvetica,sans-serif">
<div style="max-width:560px;margin:0 auto;padding:32px 24px">
<p style="margin:0 0 24px;font-size:22px;font-weight:bold"><span style="color:#ff4d1f">&#9679;</span> Scorivo</p>
<p ${p}>Hi ${escape(name)},</p>
<p ${p}>Thanks for joining Scorivo. Your account is ready.</p>
<ul style="margin:0 0 16px;padding-left:20px;font-size:16px;line-height:1.5">
<li style="margin-bottom:8px"><b>Follow your teams.</b> Press the star next to a team on a league table or match page. Their matches come first on the day view.</li>
<li style="margin-bottom:8px"><b>See every match.</b> The model's chances in 22 leagues, with live scores on match day.</li>
<li><b>Check the track record.</b> How the model did on every match it predicted before kick-off.</li>
</ul>
<p style="margin:24px 0"><a href="${escape(site)}" style="display:inline-block;background:#141414;color:#f6f3ec;text-decoration:none;font-weight:bold;padding:12px 24px;border-radius:999px">Open Scorivo</a></p>
<p ${p}><a href="${escape(site)}/account" style="color:#141414">Your profile</a></p>
<p style="margin:32px 0 8px;font-size:13px;line-height:1.5;color:#5c574d">Scorivo shows probabilities, not tips. No model can tell you the result of a football match. 18+. If gambling stops being fun, get free, confidential help at <a href="https://www.begambleaware.org" style="color:#5c574d">BeGambleAware.org</a>.</p>
<p style="margin:0;font-size:13px;line-height:1.5;color:#5c574d">You're getting this one-off email because you created a Scorivo account with this address. Scorivo doesn't send newsletters.</p>
</div></body></html>`;
  return { text, html };
}

function escape(s: string) {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}
