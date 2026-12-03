# Incident response: data breaches, cyber incidents, legal orders

Who does what, and by when, when something goes wrong. It covers India's legal deadlines. Have counsel confirm the contacts and templates before production.
Every incident is opened in **Admin → Incidents**, and its timeline is the record. Write each step there with a time.

## Roles

| Role | Default person | Does |
|---|---|---|
| Incident lead | Owner (or `security_admin`) | Opens the incident, decides severity, runs this page |
| Tech lead | Infra/on-call engineer | Contain, collect evidence, fix, restore |
| Privacy lead | `privacy` role holder | DPDP notices, user notices, Privacy Desk |
| Grievance Officer | Named on the `grievance-officer` page | Legal orders, regulator contact, IT Rules timelines |

## Deadlines that start the moment we know

| Event | Who to tell | Deadline | Law |
|---|---|---|---|
| Cyber incident of a reportable type (data breach or leak, unauthorised access, compromise of systems, attack on servers or apps, malicious code, identity theft, etc.) | CERT-In (incident@cert-in.org.in, form on cert-in.org.in) | **6 hours** from noticing it | CERT-In Directions, 28 Apr 2022 |
| Personal data breach | Data Protection Board of India: intimation without delay, then a detailed report | Intimation **without delay**; detailed report within **72 hours** | DPDP Act 2023 s8(6) + DPDP Rules |
| Personal data breach | Every affected user (in-app notice + email) | Without delay | DPDP Act s8(6) |
| Court or government takedown order | Act on it, then reply to the authority | **36 hours** | IT Rules 2021, Rule 3(1)(d) |
| Information request from a lawful agency | Respond as ordered | **72 hours** | IT Rules 2021, Rule 3(1)(j) |
| User grievance | Acknowledge / resolve | 24 h / 15 days (72 h removal, 24 h intimate imagery) | IT Rules 2021, Rule 3(2) |

## Steps (personal data breach or security incident)

1. **Open** an incident in Admin → Incidents with severity and a first note. The clock starts at the time it was noticed.
2. **Contain.** Rotate the leaked keys (`JWT_SECRET` signs everyone out; `MASTER_KEY` needs every Plugs key re-entered). Block the attacker IPs or accounts, switch off the affected module in Switchboard, and take the bad build out of service.
3. **Preserve evidence.** Keep the API and access logs, the database snapshot and the Paper Trail export, and don't delete anything. CERT-In requires ICT logs to be kept for **180 days**, stored in India.
4. **Assess.** What data, how many users, which time window, is it still happening. Write the answers in the incident timeline.
5. **Notify** within the deadlines above. Use the templates below. Note the time each notice was sent.
6. **Fix and restore.** Patch, and restore from backup if needed (docs/RUNBOOK.md backup/restore, vlq #95). Verify on staging first.
7. **Close.** Resolve the incident with a root cause, what changed, and a follow-up task in vlq.

## Legal or government orders

Record the order in **Admin → Speak Up → "Record a legal / government order"**. Enter the authority, reference, date and target.
That creates an urgent `legal_order` ticket with a 36-hour clock. Act on it with the ticket actions (remove content or suspend). The removed content stays preserved, hidden but not deleted, for 180 days. The Grievance Officer then replies to the authority.

## Log retention (CERT-In)

- Keep API request logs (`vibeloop.request`, which include the request id, path, status and user id), the Paper Trail audit log and the security events for at least **180 days**, on storage in India (AWS ap-south-1).
- Server clocks sync to NIC/NPL NTP (samay1/samay2.nic.in, time.nplindia.org) via chrony, set in provision_aws.py user data; Amazon Time Sync is only the last fallback.
- Production app logs (caddy, web, api, worker) ship to CloudWatch Logs group `vibeloop-prod-app` in ap-south-1 with a 180-day retention policy (provision_aws.py + docker-compose `x-logging`). RDS and S3 stay in ap-south-1.
- CERT-In point of contact: the Grievance Officer until the owner names one; register the PoC with CERT-In before launch (owner).

## Templates (fill in the brackets)

**User notice — personal data breach**
> On [date] we found that [what happened]. It affected [what data: e.g. email address, profile details] for your account. [Passwords / messages / payment details were / were not affected.] We have [what we did]. We recommend you [steps]. Questions: Speak Up → Grievance, or [grievance officer email]. — VibeLoop, a product of Dendo

**Data Protection Board — intimation**
> Data fiduciary: Dendo (VibeLoop). Breach noticed: [date time IST]. Nature and extent: [description]. Personal data and data principals affected: [types, approximate number]. Timing: [window]. Likely impact: [impact]. Measures taken / proposed: [containment, mitigation]. Contact: [name, email, phone].

**CERT-In**
> Use the incident reporting form on cert-in.org.in. Attach the incident timeline from Admin → Incidents and the relevant logs.
