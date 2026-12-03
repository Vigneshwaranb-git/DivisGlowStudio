/**
 * Draft legal pages: Privacy Policy, Terms of Service, Cancellation & Refund Policy.
 *
 * Written from how the website actually works (what it collects, who processes it, how bookings and payments run) and
 * the India DPDP Act 2023. Anything that is the studio's own decision is a `[TBD: ...]` marker: the page shows it
 * highlighted, and `npm run check:placeholders` FAILS a production build while any marker remains.
 * These are plain-language drafts, not legal advice: have a lawyer review them before launch.
 *
 * Tokens: {{email}} and {{phone}} are replaced with the studio's contact details from the admin settings.
 */

export type PolicySection = { heading: string; paragraphs?: string[]; bullets?: string[] };
export type Policy = {
  slug: "privacy" | "terms" | "cancellation";
  title: string;
  updated: string;
  intro: string;
  sections: PolicySection[];
};

const UPDATED = "3 December 2026";

export const privacy: Policy = {
  slug: "privacy",
  title: "Privacy Policy",
  updated: UPDATED,
  intro:
    "This policy explains what personal information Divi's Glow Studio (Salem, Tamil Nadu) collects through this website, why, who it is shared with, and the choices and rights you have under India's Digital Personal Data Protection Act, 2023.",
  sections: [
    {
      heading: "Who we are",
      paragraphs: [
        "Divi's Glow Studio, a bridal makeup and saree pleating studio in Salem, Tamil Nadu, is the entity that decides how your information is used (the \"data fiduciary\"). Proprietor: [TBD: legal name of the owner or firm].",
        "You can reach us at {{email}} or {{phone}}.",
      ],
    },
    {
      heading: "What we collect",
      bullets: [
        "Booking details: your name, mobile number, email (optional), the service or class, the date and time, event type, venue, number of people, your notes and any coupon code.",
        "Enquiry details: your name, mobile number, email (optional), the service you are interested in, event date and your message.",
        "Payment records: the amount, status and Razorpay payment reference. Card, UPI and bank details are entered on Razorpay's secure page; we never see or store them.",
        "Your choices: whether you agreed to receive WhatsApp updates, and your cookie choice.",
        "Technical data: your IP address and browser details, used briefly for security (preventing spam and abuse, and the Cloudflare Turnstile check on forms).",
        "With your consent only: analytics and advertising data, described under \"Cookies and analytics\" below.",
      ],
    },
    {
      heading: "Why we use it",
      bullets: [
        "To create, confirm, manage and, where needed, refund your booking, and to take payment through Razorpay.",
        "To contact you about it: confirmations, payment links, reminders, changes and a thank-you or review request, by email and, if you agreed, WhatsApp.",
        "To reply to your enquiry.",
        "To keep the studio's records, meet legal and tax obligations and prevent fraud and abuse.",
        "Only if you accept cookies: to understand how the site is used and to measure our Instagram and Facebook advertising.",
      ],
    },
    {
      heading: "Cookies and analytics",
      paragraphs: [
        "Analytics and advertising are off until you choose \"Accept\" in the cookie banner. If you accept, we use Google Analytics 4 and the Meta (Facebook) Pixel to count visits and measure which posts and ads lead to bookings. When a booking is confirmed or an enquiry is sent, our server may also send that event to Meta (the Conversions API) with your email and phone number in hashed (scrambled) form so Meta can match it to the ad.",
        "If you reject, none of these load, and nothing is sent to Google or Meta. We still note, without cookies, the link you arrived from (for example the campaign name) and store it with your booking, so we know which post or ad worked.",
        "You can change your choice at any time with \"Cookie settings\" in the footer. Withdrawing consent stops further tracking and removes the analytics cookies from your browser.",
      ],
    },
    {
      heading: "Who we share it with",
      paragraphs: [
        "We do not sell your information. We share it only with service providers that help us run the website and the studio, who may use it only for that purpose:",
      ],
      bullets: [
        "Razorpay: payment processing and refunds.",
        "Our email and WhatsApp message providers (Resend and the Meta WhatsApp Business platform): to send you messages about your booking.",
        "Cloudflare: form spam protection (Turnstile) and storage of the studio's photos and videos.",
        "Our hosting and database providers: [TBD: name the providers used at launch].",
        "Google and Meta: analytics and advertising measurement, only if you accepted cookies.",
        "Authorities, when the law requires it.",
      ],
    },
    {
      heading: "Where it is processed",
      paragraphs: [
        "Some of these providers process data on servers outside India. We choose providers that protect personal data to a reasonable standard, and we share only what each one needs.",
      ],
    },
    {
      heading: "How long we keep it",
      paragraphs: [
        "We keep booking and payment records for [TBD: retention period, for example the number of years needed for accounts and tax] and enquiries for [TBD: period]. After that we delete or anonymise them, unless the law requires us to keep them longer. Analytics data is kept for the period set in our analytics accounts: [TBD: confirm, for example 14 months].",
      ],
    },
    {
      heading: "Your rights",
      paragraphs: ["Under the DPDP Act you can:"],
      bullets: [
        "ask for a summary of the personal data we hold about you and who we shared it with;",
        "ask us to correct or complete it;",
        "ask us to erase it (we will keep only what the law requires us to keep, for example payment records);",
        "withdraw a consent you gave, such as WhatsApp updates or cookies, at any time;",
        "nominate another person to exercise these rights if you die or cannot do so yourself;",
        "make a complaint to us, and if we do not resolve it, to the Data Protection Board of India.",
      ],
    },
    {
      heading: "How to use your rights or make a complaint",
      paragraphs: [
        "Write to our grievance contact: [TBD: name of the person responsible], at {{email}}, quoting your booking reference or mobile number so we can find your records. We aim to reply within [TBD: number of days, for example 7] days.",
      ],
    },
    {
      heading: "Children",
      paragraphs: [
        "This website is meant for adults. If you are booking for someone under 18, such as a minor attending a class, a parent or guardian must make the booking and agree to this policy on their behalf.",
      ],
    },
    {
      heading: "Security",
      paragraphs: [
        "We use encrypted connections (HTTPS), restrict who can open the admin area, and keep payment card details out of our systems. No system is perfectly secure; if a breach affects your personal data we will tell you and the authorities as the law requires.",
      ],
    },
    {
      heading: "Changes to this policy",
      paragraphs: [
        "If we change this policy we will update the date at the top and, for significant changes, tell you on the website. The version in force is the one on this page.",
      ],
    },
  ],
};

export const terms: Policy = {
  slug: "terms",
  title: "Terms of Service",
  updated: UPDATED,
  intro:
    "These terms apply when you use this website or book a service or class with Divi's Glow Studio. By booking you agree to them, together with our Privacy Policy and Cancellation & Refund Policy.",
  sections: [
    {
      heading: "About us",
      paragraphs: [
        "Divi's Glow Studio is a bridal makeup and saree pleating studio in Salem, Tamil Nadu. Contact: {{email}}, {{phone}}. Proprietor: [TBD: legal name of the owner or firm]. GST registration: [TBD: GSTIN, or state that the studio is not registered].",
      ],
    },
    {
      heading: "Bookings",
      bullets: [
        "Some services are confirmed instantly when you pay the advance. Others, such as bridal dates, are a request: the studio checks availability and then shares a payment link. A request is not a confirmed booking until we approve it and you pay.",
        "When you start paying, your date or class seat is held for 10 minutes. If payment is not completed in that time the hold is released. After the studio approves a request the booking page shows how long you have to pay.",
        "A booking is confirmed only when you see the confirmation on your booking page or receive our confirmation message.",
        "Please give accurate details, especially your mobile number and the date, venue and timing. We are not responsible for problems caused by wrong details.",
      ],
    },
    {
      heading: "Prices and payment",
      bullets: [
        "Prices are in Indian rupees. The amount to pay now (an advance for services, the fee for classes) is shown before you pay. The balance for services is paid to the studio: [TBD: when and how, for example on the day].",
        "Taxes: [TBD: state whether prices include GST].",
        "Payments are processed by Razorpay. We do not receive or store your card or UPI details.",
        "If a payment is deducted but your booking does not show as confirmed, contact us with your reference. If we cannot honour the booking, we will refund you.",
      ],
    },
    {
      heading: "Your responsibilities",
      bullets: [
        "Tell us about any allergies, skin conditions or sensitivities before your appointment, so we can plan safely. You are responsible for the accuracy of this information.",
        "Arrive at the agreed time and place. Late arrival may shorten the service or, at the studio's discretion, mean we cannot complete it: [TBD: confirm the studio's late-arrival rule].",
        "For classes, follow the instructor's instructions and look after your own belongings.",
      ],
    },
    {
      heading: "Changes and cancellation",
      paragraphs: [
        "Rescheduling, cancellation and refunds are covered in our Cancellation & Refund Policy. If the studio has to cancel or reschedule because of an emergency or something outside our control, we will tell you as soon as possible and offer a new date or a full refund of what you paid.",
      ],
    },
    {
      heading: "Photos and videos",
      paragraphs: [
        "We may photograph or film our work, including on clients, to show on our website and social media only with your permission: [TBD: how permission is asked and recorded, and how a client can say no or ask for removal]. Images on this website belong to the studio or its photographers and may not be copied or used without written permission.",
      ],
    },
    {
      heading: "Our responsibility",
      paragraphs: [
        "We take care to deliver the services described, but results depend on skin type, weather, lighting and many other factors, so we cannot guarantee a particular outcome. To the extent the law allows, our liability for any claim relating to a booking is limited to the amount you paid for that booking. Nothing here limits any right you have under consumer protection law that cannot be limited.",
      ],
    },
    {
      heading: "Using the website",
      bullets: [
        "Do not misuse the website: no attempts to disrupt it, to access areas you are not allowed to, or to place false bookings.",
        "We may update or interrupt the website for maintenance. We try to keep information accurate, but it may occasionally be out of date; the confirmation you receive for your booking is what counts.",
      ],
    },
    {
      heading: "Governing law",
      paragraphs: [
        "These terms are governed by the laws of India. Any dispute that cannot be settled between us will be subject to the courts at [TBD: confirm, for example Salem, Tamil Nadu].",
      ],
    },
    {
      heading: "Changes and contact",
      paragraphs: [
        "We may update these terms; the version on this page, with the date above, applies to bookings made after that date. Questions? Write to {{email}} or call {{phone}}.",
      ],
    },
  ],
};

export const cancellation: Policy = {
  slug: "cancellation",
  title: "Cancellation & Refund Policy",
  updated: UPDATED,
  intro:
    "Dates and class seats are limited, so each booking holds a place that someone else could have had. This policy explains what happens if you need to change or cancel, and how refunds work.",
  sections: [
    {
      heading: "What you pay when you book",
      bullets: [
        "Services: an advance, shown on the review step before you pay. The standard advance is [TBD: percentage, for example 30%] of the total; the exact figure for your booking is on your confirmation.",
        "Classes: the class fee, paid when you enrol.",
      ],
    },
    {
      heading: "If you cancel (services such as bridal makeup)",
      paragraphs: ["Please tell us as early as you can, by phone, WhatsApp or email ({{phone}}, {{email}}). Refund of the advance you paid:"],
      bullets: [
        "[TBD: more than X days before your date: refund of Y%]",
        "[TBD: between X and Z days before your date: refund of Y%]",
        "[TBD: less than Z days before your date, or no-show: refund of Y%, for example nothing]",
      ],
    },
    {
      heading: "If you want to change the date",
      paragraphs: [
        "Contact us as soon as possible. Rescheduling is subject to availability. [TBD: rescheduling rule, for example one free change if requested at least X days ahead, otherwise treated as a cancellation].",
      ],
    },
    {
      heading: "Classes",
      bullets: [
        "[TBD: refund or transfer to another batch if you cancel more than X days before the class starts]",
        "[TBD: rule within X days of the start and after the class begins]",
        "If we cancel or reschedule a class, you can move to the next batch or get a full refund.",
      ],
    },
    {
      heading: "If we cancel",
      paragraphs: [
        "If the studio has to cancel or cannot provide the service you booked, we will offer a new date or refund everything you paid for that booking in full.",
      ],
    },
    {
      heading: "If a payment goes wrong",
      paragraphs: [
        "If money was deducted but your booking does not show as confirmed, or you were charged twice, contact us with your booking reference. We will confirm the booking or refund the amount.",
      ],
    },
    {
      heading: "How refunds are paid",
      paragraphs: [
        "Refunds are sent back to the same payment method you used, through Razorpay, after we process them. Banks and card networks usually take about 5 to 7 working days to show the money; if it has not arrived after that, contact us with your booking reference.",
      ],
    },
  ],
};

export const POLICIES = { privacy, terms, cancellation } as const;

/** Fill the {{email}} / {{phone}} tokens from the site settings (graceful fallback when not entered yet). */
export function fillTokens(text: string, contact: { email?: string; phone?: string }): string {
  return text
    .replaceAll("{{email}}", contact.email || "the email address on our Contact page")
    .replaceAll("{{phone}}", contact.phone || "the phone number on our Contact page");
}

/** Number of [TBD ...] markers still in the policies (used by tests and the production build check). */
export function countTbd(p: Policy = privacy): number {
  const all = [p.intro, ...p.sections.flatMap((s) => [s.heading, ...(s.paragraphs ?? []), ...(s.bullets ?? [])])];
  return all.join("\n").split("[" + "TBD").length - 1; // built from two parts so this helper is not itself counted
}
