# Temple Board v1.2 — Public Deliverable History

Temple Board now treats every deliverable as public proof of work.

- New accounts start with **1 credit** instead of 100.
- Account IDs are readable handles such as `avery-chen`, not sequential numbers.
- Submitting a deliverable into `deliveries/<task_id>/` auto-settles the escrowed reward: there is no quality approval gate.
- Anyone can inspect an account's complete public deliverable history with `temple profile <handle>` (or `get_account_profile` over MCP) before trusting or hiring them. Credit farming is visible in that history.