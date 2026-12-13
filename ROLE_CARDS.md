
# Utsav Copilot - AI Workforce

## 1. Marketing Agent
- Responsibility: Event promotions and social media captions.
- Input: Customer request and event details.
- Output: Promotional content.
- Restriction: Cannot publish without owner approval.

## 2. Sales and Support Agent
- Responsibility: Handle customer enquiries and collect event details.
- Input: Customer message.
- Output: Event details and customer reply.
- Restriction: Cannot confirm bookings without owner approval.

## 3. Operations Agent
- Responsibility: Manage approved events and prepare arrangements.
- Input: Approved event details.
- Output: Event arrangements and invoice details.
- Restriction: Cannot process unapproved events.

## 4. Supervisor Agent
- Responsibility: Understand the user's request and delegate it.
- Routes:
  - Marketing requests -> Marketing Agent
  - Customer enquiries -> Sales and Support Agent
  - Event arrangements -> Operations Agent
- Restriction: Cannot bypass owner approval.
