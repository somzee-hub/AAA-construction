![Ochre](static/src/img/ochre-logo.png)

# Road Works Site Cost by Ochre: AAA Construction and Builders demo (Odoo 20)

Module `ochre_aaa_construction`, version 20.0.1.0.0, licence OPL-1, author Ochre Tech and Marketing Pvt Ltd (ochre.digital).

## 1. What it is

An Odoo 20 module built for AAA Construction and Builders (also listed as Triple A Construction and Builders), a road and bridge contractor based at Majalta, Udhampur, Jammu and Kashmir. They win PMGSY, PW (R&B) and PWD tenders, run about 22 sites at a time, keep 15 to 20 staff of their own and put 5 to 10 subcontractors (parties) on every site. Books are on Busy today; everything else is on paper.

The module gives one record per site, work orders per party per stretch, the daily diesel and machine log, labour muster, measurement book, material sent to site, advances and payments, and subcontractor RA bills checked against all of these before they are passed. A Site Cost Desk shows cost and margin per site and money with each party.

It depends on `mail`, `product`, `account`, `analytic` and `hr` only, so the same zip installs on Community and Enterprise. Reusable for any road, bridge or civil contractor that works through subcontractors; client names and data live only in the demo loader.

## 2. The two questions the demo answers

1. What is each site costing us, today and to date, and is it still making money?
2. Are we paying each party only for what was agreed and done, after taking back advances, material and diesel?

## 3. Requirements mapped

| From the call | Where it lives |
|---|---|
| Tender, then a project of 20 to 30 km | Tenders register; Record Award opens the site with value, scheme and department |
| Work split by party, earthwork to one, walls to another, in 2 km stretches | Site stretches by chainage; one work order per party per stretch with agreed items, rates and quantities |
| Material and diesel to each site, per party, sometimes party brings own | Material to Site and Diesel log, each tagged to site and party; work order says who supplies and whether it is recovered |
| Track per party, per site: material, payments, advance | Party account tab on every work order; Party Statement PDF; party table on the Site Cost Desk |
| Diesel quantity, price and machine hours to get daily running cost | Diesel and Machine Log: hour meter, litres, rate, hire cost, litres per hour against norm, flagged when above norm |
| Labour hours compared with what the subcontractor bills | Labour Muster by party; RA bill compares billed man-hours with the muster |
| Catch bills above the negotiated terms | RA bill checks rate against agreed, quantity against measurement book less earlier bills, hours against muster; cannot be passed as billed when above records |
| Small store, shuttering, rarely moves | Kept out of scope; shuttering is a material item if they want it |
| Busy subscription expiring, would rather look at Odoo | Each site gets an analytic account; a passed bill creates a draft vendor bill in Odoo Accounting tagged to the site |
| No single view of cost per site or party | Site Cost Desk |

Gates (each refuses with the open points listed):

- Site cannot start without engineer, contract value, stretches and start date. Cannot complete with bills unpassed, passed bills unpaid or advances unrecovered. Director can override both with a reason.
- Work order: raised by a site engineer or the Project Head, approved by someone else; above ₹50 L only by a Director.
- Material or diesel to a party needs an approved work order for that party on that site; refused if the work order says the party brings its own.
- Diesel log refuses meter end below start, and more than 24 hours a day. Labour muster refuses more than 16 hours a head.
- RA bill: entered by Accounts, checked at site by that site's engineer (needs a measurement up to the period end), passed by the Accounts Head (above ₹2 Cr a Director). Whoever entered it cannot pass it. Above records, it can be passed only at the verified amount, or by a Director override at the billed amount.
- Advances and payments posted only by Accounts. Advance outstanding above 10% of the work order, cash above ₹10,000 to a party in a day, missing UTR, or payment above the bill balance are refused; Director can override with a reason.
- Every override is logged in the chatter and in Director Overrides, and counted on the Site Cost Desk.

Process line: Tender, Award, Site in mobilisation, Running, Work orders per stretch, Daily logs, Measurement, RA bill, Site check, Pass, Pay, Complete, Defect liability, Closed.

## 4. Access levels and users

| Level | Who | What |
|---|---|---|
| L1 | `ochre` (Ochre Admin) | Odoo Settings and user management. Never given to the customer. |
| L2 | Director | Everything in Road Works, approvals above limits, overrides, Give Access, Settings, Demo Data. Accounting manager. No Odoo admin rights. |
| L3 | Project Head, Accounts Head | Project Head: all sites, work orders up to ₹50 L, start and complete sites. Accounts Head: passes bills up to ₹2 Cr, cancels entries. |
| L4 | Site Engineer, Accounts Executive, Store Keeper | Site engineers see only their own sites, server-side, and no company totals. Accounts enters bills, advances and payments. Store issues material and diesel to all sites. |
| Support | View only | Reads every record and the Site Cost Desk, changes nothing. For IT, auditors, Ochre support. |

Password for every user: `1234`.

| Login | Name | Role | Level |
|---|---|---|---|
| ochre | Ochre Admin | Odoo administrator | L1 |
| ashok | Ashok Sharma | Director | L2 |
| vikas | Vikas Gupta | Accounts Head | L3 |
| rakesh | Rakesh Manhas | Project Head | L3 |
| neha | Neha Kotwal | Accounts Executive | L4 |
| sunil | Sunil Thakur | Site Engineer: S-001, S-003, S-009 | L4 |
| imran | Imran Bhat | Site Engineer: S-002, S-006, S-014 | L4 |
| rohit | Rohit Slathia | Site Engineer: S-010, S-015, S-019, S-022 | L4 |
| ajay | Ajay Rana | Site Engineer: S-005, S-007, S-016 | L4 |
| ashraf | Mohd Ashraf Wani | Site Engineer: S-012, S-013, S-018, S-020 | L4 |
| deepak | Deepak Bhagat | Site Engineer: S-008, S-011, S-017, S-021 | L4 |
| kuldeep | Kuldeep Singh Jamwal | Store Keeper | L4 |
| anil | Anil Raina | Support, view only | |

Licensed users in the demo: 12 internal users for the customer, plus the Ochre admin. Names are invented. Each user has an employee record in Management, Accounts, Projects or Store with the department heads set. Subcontractors are contacts, not users, so they need no licence.

Give Access (Road Works, Configuration, Give Access, Director only): existing or new user, one role, the sites a site engineer covers, Access allowed switch, and a live preview of what the role sees. Directors and the Ochre admin cannot be changed there. Users and Roles lists every user with a Change access button.

## 5. Install

1. The database must have country India before Accounting installs, so GST taxes load. Create it with India, or set the company country first.
2. Odoo.sh: put the `ochre_aaa_construction` folder at the root of the branch and push. Development builds run Odoo's tests; the module detects the test run and stays standard (no user changes, no demo). Use a staging branch for the client demo.
3. Self-hosted: copy the folder into the addons path, restart, then `odoo-bin -c odoo.conf -d <db> -i ochre_aaa_construction --stop-after-init`.
4. Odoo Online cannot install modules with Python code. Use Odoo.sh or a self-hosted server.

On a normal install the module renames `admin` to `ochre` with password `1234`, sets the company identity, creates the 12 users and employees, 12 construction materials and 13 work types, and loads the demo (about 20 seconds).

## 6. Dummy identity, no outgoing mail

Company name and town are the prospect's. Address line, email, phone and GSTIN are placeholders (`info@example.com`, `+91 00000 00000`, a GSTIN with state code 01 and a valid check digit that belongs to no one). Every user, party and department email is on example.com, every phone a `+91 00000` number. Users get notifications inside Odoo only, and queued mail is deleted after install and every load. Parties are invented with Jammu division town names. Departments carry public names (PMGSY PIU Udhampur, Ramban, Doda; PW (R&B) divisions) with dummy contact details.

## 7. Demo data

Road Works, Configuration, Demo Data (Director and Ochre admin):

- Load: builds the data below in about 20 seconds.
- Reload: removes and loads again, dated from today. Use it the evening before or the morning of the demo, so "this month" and "last day" read true.
- Remove: deletes every site, tender, work order, log, bill, advance, machine, party, department, override and draft vendor bill the demo created, and anything raised against them during the demo. Users, employees, work types, materials and settings stay.

What it holds: 22 sites worth ₹248 Cr (19 running worth ₹231 Cr, 1 in mobilisation, 2 in defect liability), 15 parties, 54 machines, 63 work orders, 60 days of logs (2,800 diesel and machine lines, 2,009 labour muster lines, 510 measurement entries, 498 material issues), 110 RA bills in two rounds, 125 advances and payments, 11 tenders. Cost before go-live sits on each site as "Cost brought forward" (as it would come from Busy), so margin to date reads true. Rates are indicative.

Seven sites carry work names from public tender trackers: S-002 Karol Kumate to Notan (JK19-4295, waste plastic), S-003 span bridge on Bandhole to Parla Chapper road (JK14-536), S-004 Bhargran to Behota Part-I to Barkorte (JK04-4028), and the S-005 to S-008 link roads (Kukstay to Lalung, Maloti to Ondhi Thrown, Kalchanda to Khaloru, Pannasa Gandali to Blada). Their values, dates and engineers are placeholders. All other sites are invented.

| Record | Login | State | Shows |
|---|---|---|---|
| S-001 Ramnagar to Dudu, RAB/2026/0002 Patnitop | vikas | Checked by site | ₹32 L above records: rate ₹210 against ₹185, quantity above measurement |
| S-010 Chenani to Sudhmahadev, RAB/2026/0056 Sudhar Labour | rohit, vikas | Waiting site check | 5,924 man-hours billed, 4,896 in the muster |
| S-010, advance to Batote Infra Works | vikas, ashok | Draft | Above 10% of the work order |
| Kud Hill Builders, cash payment ₹45,000 | neha | Draft | Above the cash limit |
| S-003 bridge, work order Udhampur Bridge Works ₹1.80 Cr | rakesh, ashok | Waiting approval | Raised by rakesh, above his limit |
| S-004 Bhargran to Behota | rakesh | Mobilisation | No site engineer, cannot start |
| S-013, material to Birma Nallah Builders | kuldeep | Draft | No work order for that party there |
| S-002 Karol Kumate to Notan | imran | Running | Excavator about 30% above diesel norm daily; site above planned cost |
| S-009 Majalta to Battal | sunil | Running | Margin 4%, above planned cost; Patnitop bill above records waiting check |
| S-012 Gool to Sangaldan | ashraf | Running | Gool Retaining Walls holds a 112-day advance with no work done |
| S-021, S-022 | | Defect liability | Completed, work orders closed |

Waiting for the presenter (each usable once; the Demo Data window lists the document numbers):

1. vikas: RAB/2026/0002 (Patnitop, S-001). Pass Bill is refused. Pass at Verified Amount. Held back this month on the Site Cost Desk moves from about ₹4 L to about ₹36 L.
2. rohit then vikas: Sudhar Labour bill on S-010. rohit checks at site; vikas passes at the muster hours.
3. vikas then ashok: Batote advance refused; ashok overrides with a reason. Director overrides goes from 1 to 2.
4. neha: cash payment to Kud Hill Builders refused.
5. rakesh then ashok: Udhampur Bridge Works work order. rakesh cannot approve his own; ashok approves.
6. rakesh: S-004 Start Work refused; assign ajay; Start Work.
7. kuldeep: cement to Birma Nallah Builders at S-013 refused.
8. imran: Diesel and Machine Log, filter Above diesel norm.

Written into the history:

- Every Patnitop Earthmovers bill was above the measurement book, 8 to 14% on quantity; about 9% of what they billed has been held back.
- The hired excavator at S-002 burns about 30% above norm every day; the site is above planned cost.
- S-009 Majalta to Battal runs at 4% margin against 12% planned.
- Tawi Hill Constructions got a second advance at S-009 above the limit on a Director override 40 days ago.
- Gool Retaining Walls Co. took an advance 112 days ago and has billed nothing.

## 8. Site Cost Desk

Road Works opens on it. Rows: Sites (running, mobilisation, contract value, cost to date, margin, sites above planned cost), At site on the last day (diesel, machine hours, diesel and hire cost, machines above norm in 7 days, labour man-hours), Subcontractor bills (waiting check, waiting pass, open bills above records, passed and held back this month, Director overrides), Money with parties (advances outstanding, advances older than 90 days, due on passed bills, recovered this month, retention held), Tenders. Then running sites by cost and parties by what they hold. Every tile and row opens the records behind it. Money shows only to the Director, Project Head, Accounts and Support; a site engineer sees his own sites and their counts. Amounts in lakh and crore. Checked at phone width.

## 9. Settings worth knowing

Road Works, Configuration, Settings (Director). Stored as system parameters `ochre_aaa.*`.

| Setting | Default |
|---|---|
| Project Head approves work orders up to | ₹50,00,000 |
| Accounts Head passes bills up to | ₹2,00,00,000 |
| Bill variance ignored up to | ₹1,000 |
| Advance limit, % of work order | 10% |
| Advance recovered per bill, % of passed amount | 25% |
| Retention | 5% |
| TDS on works contracts | 1% |
| Cash payment limit per party per day | ₹10,000 |
| Diesel rate per litre | ₹89.50 |
| Diesel above norm tolerance | 20% |
| Labour hours tolerance | 5% |

Advance limit, retention and TDS are copied onto each work order and can differ by party. Machine norms and hire rates sit on each machine.

## 10. How the figures are worked out

- Diesel cost: litres x rate. Hire cost: hours x hire rate for hired machines. Litres per hour against the machine's norm; above norm by more than the tolerance, or diesel with no hours, is flagged.
- Bill line supported quantity: measured up to the period end, less passed in earlier bills, capped at billed. Verified amount: supported quantity x the lower of billed and agreed rate.
- Labour: billed hours capped at muster hours plus tolerance, at the lower of billed and agreed rate.
- On passing: recover chargeable material and diesel issued to the party up to the period end and not yet recovered; recover advance at the set share of the passed amount, up to what is outstanding; deduct retention and TDS. Net payable is what is left.
- Site cost to date: cost brought forward + material + diesel + hire + own labour + passed subcontract bills, less material and diesel recovered from parties.
- Margin to date: billed to department less cost to date. Planned cost to date: contract value x (1 less planned margin) x billed share of contract. A site is above planned cost when cost to date is more than 5% over that.

Values to confirm with AAA:

1. Agreed rates per item per party, and how rates are revised.
2. Who supplies cement, steel, bitumen and diesel to each kind of party, and what is recovered at what rate.
3. Advance limit and recovery per bill; retention and its release.
4. TDS rate by party type (1% individuals and HUF, 2% others) and GST on works contracts, for the vendor bill.
5. Approval limits for work orders and bills.
6. Diesel norms per machine and the hire rates in force.
7. Whether own labour is paid by the hour or the day, and the rates.
8. Cost brought forward per site from Busy at go-live, and amounts billed to departments to date.
9. Site list, engineers and stretches for the 22 running sites.

## 11. Demo run sheet (about 45 minutes)

Two browsers: one as `ashok` (Director), one switching between the other logins.

1. (ashok, 5 min) Site Cost Desk. Read the two questions. Margin to date, Sites above planned cost (S-002 and S-009), Above diesel norm, Open bills above records, Advances older than 90 days. Click a site row: the Cost to date tab.
2. (imran, 5 min) Daily at Site: Diesel and Machine Log, filter Above diesel norm. The S-002 excavator line by line. Add today's line for a machine. Labour Muster.
3. (sunil, vikas, 10 min) RAB/2026/0002 Patnitop. What the checks found. vikas: Pass Bill refused; Pass at Verified Amount; Deductions tab; Verification Sheet PDF; Create Vendor Bill (draft in Accounting with the site's analytic account). Back to the desk: Held back this month has moved.
4. (rohit, vikas, 5 min) Sudhar Labour bill: rohit checks at site, vikas passes at muster hours.
5. (vikas, ashok, neha, 7 min) Batote advance refused, ashok overrides with a reason (counted). neha's cash payment to Kud Hill refused. Party Statement PDF for Patnitop at S-001.
6. (rakesh, ashok, kuldeep, 7 min) Udhampur Bridge Works work order: rakesh cannot approve his own, ashok approves. S-004: Start Work refused, assign ajay, start. kuldeep: material to Birma Nallah at S-013 refused.
7. (ashok, 6 min) Give Access: make a site engineer for two sites and show the preview; log in as sunil to show he sees three sites and no money. Site Cost Statement PDF for S-009. Close on the Site Cost Desk.

## 12. Tested

Odoo 20.0 Community, source of 17 Dec 2026 (33c21e0d), Python 3.13, PostgreSQL 16.

- Fresh install on a database with country India: no errors or warnings from the module; demo loads in the install.
- 94 checks as the real users, all pass: every hero both ways, maker and checker on work orders and bills, approval limits, Accounts-only money, site engineer scope (own sites only, cannot create on other sites, cannot see other sites' bills), store and support limits, meter, labour and party gates, measurement needed before site check, payment above balance, vendor bill with analytic, Give Access (new engineer sees one site, Directors protected), Settings and Demo Data Director-only, no customer user with admin rights, cockpit for every role with money hidden from engineers and store.
- Three PDF reports render: RA Bill Verification Sheet, Party Statement, Site Cost Statement.
- Remove, Load and Reload as the Director: every demo record goes, counts identical after reload, no mail queued.
- Browser sweep of every menu and first record as ochre, ashok, vikas, rakesh, neha, sunil, kuldeep and anil: no errors on the menus each role sees. Site Cost Desk checked at phone width.

Not tested: Enterprise and Odoo.sh builds, multi-company, real mail server. The test box had no internet and an unpatched wkhtmltopdf, so reports showed no company header and footer there.

## 13. Checklist before a client demo

1. Staging database on the edition AAA will buy, country India.
2. Install the module and check the log.
3. Upload AAA's logo on the company.
4. Reload demo data the evening before or the morning of the demo.
5. Copy the database and rehearse on the copy.
6. Open the Site Cost Desk and print one Verification Sheet to check the header.
7. Two browsers, logged in as ashok and as the next user in the run sheet.

## 14. On Enterprise

The module feeds Enterprise apps without depending on them: Accounting with analytic reports per site (replacing Busy), Documents for measurement sheets and bills scanned at site, Sign for work orders with parties, Fleet for own machines, Planning for engineers across sites, Spreadsheet dashboards on the same data, and the Odoo mobile app for site engineers entering diesel and labour.

## 15. Not in this version

- Store and inventory (shuttering and stock moves), kept offline as asked.
- Billing to departments by BOQ; "Billed to department" is one figure per site.
- Party portal or mobile app for parties to submit bills.
- Hour meter photos and GPS on diesel entries.
- Automatic accounting of advances, retention and TDS (the vendor bill carries work, material and diesel; the accountant posts the rest).

Made by Ochre Digital, ochre.digital.
