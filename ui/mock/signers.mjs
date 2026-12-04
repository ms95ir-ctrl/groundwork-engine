// Required sign-off person per tool, read by hand from each spec's "Human sign-off points".
// Options are listed only where the spec names its own choices; otherwise the default three apply.
const sp = (d, t) => `specs/${d}/${t}.md`;
const e = (dept, slug, by, options) => [`${dept}.${slug}`, { by, source: sp(dept, slug), options }];
export const SIGNERS = Object.fromEntries([
  e('planner', 'monthly-update-review', 'Planner'),
  e('planner', 'programme-quality-check', 'Reviewer'),
  e('planner', 'three-week-look-ahead', 'Site manager'),
  e('meeting-room', 'decision-trail', 'Director'),
  e('meeting-room', 'handover-pack', 'Outgoing manager'),
  e('meeting-room', 'minutes-action-tracker', 'Chair'),
  e('qs-office', 'monthly-valuation-check', 'Quantity surveyor'),
  e('qs-office', 'budget-against-forecast', 'Commercial manager'),
  e('qs-office', 'quantity-reconciliation', 'Quantity surveyor'),
  e('buyer', 'quote-levelling', 'Buyer'),
  e('buyer', 'procurement-schedule', 'Procurement lead'),
  e('buyer', 'po-invoice-matching', 'Accounts'),
  e('contracts', 'change-register', 'Commercial manager', ['pursue', 'do_not_pursue', 'need more information']),
  e('contracts', 'notice-deadline-tracking', 'Director', ['send', 'do not send', 'take advice']),
  e('contracts', 'delay-claim-build-up', 'Claims lead', ['ready to issue', 'needs more records', 'do not issue']),
  e('site-gate', 'daily-site-report', 'Site manager'),
  e('site-gate', 'weekly-progress-report', 'Project manager'),
  e('site-gate', 'labour-and-plant-records', 'Site manager'),
]);
