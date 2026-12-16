# AI-use statement

The team used an AI coding assistant for significant parts of this project:

- generating the first version of the backend, frontend, tests and documentation from the course
  requirements and our chosen topic (Topic 26, Board Game Meetup Planner);
- drafting the ER diagram and the README;
- suggesting the row-locking approach (`SELECT … FOR UPDATE`) for capacity checks.

What the team did:

- chose the business rules and checked them against the assignment specification;
- ran every automated test and the manual browser checklist ourselves, and confirmed that the
  concurrency test **fails** when the row lock is removed;
- studied the problems found during testing with the AI assistant until each of us could explain
  the cause and the fix (a race on the last seat, demo e-mails on the reserved `.test` domain
  rejected by validation, settings read from the wrong `.env`, a JavaScript temporal-dead-zone
  error in the form page);
- reviewed each other's pull requests. Each member can explain their part and the full request flow.

No secrets, real credentials or personal data were shared with the AI tool.
