// The 6 departments x 3 tools (names from docs/plans/engine.md). Shared by the UI and mock/catalog.mjs.
// The third element (true = starred) is only a fallback for the mock; the UI takes `starred` from the API alone.
export const DEPARTMENTS = [
  { id: 'planner', name: 'Planner', tools: [
    ['monthly-update-review', 'Monthly update review'],
    ['programme-quality-check', 'Programme quality check', true],
    ['three-week-look-ahead', 'Three-week look-ahead'] ] },
  { id: 'meeting-room', name: 'Meeting room', tools: [
    ['decision-trail', 'Decision trail'],
    ['handover-pack', 'Handover pack'],
    ['minutes-action-tracker', 'Minutes and action tracker', true] ] },
  { id: 'qs-office', name: 'QS office', tools: [
    ['monthly-valuation-check', 'Monthly valuation check', true],
    ['budget-against-forecast', 'Budget against forecast'],
    ['quantity-reconciliation', 'Quantity reconciliation'] ] },
  { id: 'buyer', name: 'Buyer', tools: [
    ['quote-levelling', 'Quote levelling', true],
    ['procurement-schedule', 'Procurement schedule'],
    ['po-invoice-matching', 'PO and invoice matching'] ] },
  { id: 'contracts', name: 'Contracts', tools: [
    ['change-register', 'Change register'],
    ['notice-deadline-tracking', 'Notice and deadline tracking', true],
    ['delay-claim-build-up', 'Delay claim build-up'] ] },
  { id: 'site-gate', name: 'Site gate', tools: [
    ['daily-site-report', 'Daily site report', true],
    ['weekly-progress-report', 'Weekly progress report'],
    ['labour-and-plant-records', 'Labour and plant records'] ] },
];
