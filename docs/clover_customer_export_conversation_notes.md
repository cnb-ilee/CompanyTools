# Clover Customer Export — Conversation Log & Technical Notes

## Context & Goal
- **Platform:** Clover POS / Merchant Web Dashboard / Clover REST API
- **Objective:** Export a customer list of approximately **110,000 customers**
- **User Role:** Admin access on the target Clover merchant account (not the account owner); no Clover developer account yet
- **Next Step:** Moving to Antigravity to develop a customer export app/script

---

## Conversation Summary

### 1. Initial Export Attempt & Clover Dashboard Limitations
- Exporting the full customer list cannot be done directly on a Clover POS terminal; it must be done from the **Clover web dashboard** under **Customers** > **Customers list** > **Options** > **Download** (CSV).
- Common blockers include browser pop-up/download restrictions, employee role permissions, and large dataset limits.

### 2. Challenges with a 110,000-Customer List
- A 110k customer list is much larger than Clover's standard web dashboard CSV export is designed to handle smoothly, frequently causing browser hangs, request timeouts, or incomplete/truncated downloads.
- Standard Clover dashboard CSV exports also omit certain customer fields (such as customer notes, business name, and date of birth).

### 3. Why Browser Downloads Hang or Time Out
- Triggering a single-click dashboard download attempts to compile and return a large dataset in a single browser/HTTP request, which often times out or stalls.
- Recommended approaches for large volumes:
  - Check `Downloads` to see if a partial `.csv` file was created before timeout.
  - Use a Clover App Market export utility that handles large/batched exports.
  - Use the Clover REST API to pull records in paginated chunks.
  - If output arrives in multiple files/batches, merge them and deduplicate by customer ID or email.

### 4. Moving to the Clover API
- Pulling via Clover's REST API allows controlled, paginated requests rather than a single massive download.
- Clover list endpoints cap results at **1,000 records per request** using `limit` and `offset` (meaning ~110 pages for 110,000 customers).
- Key implementation practices discussed:
  - Authenticate using `Authorization: Bearer <TOKEN>`.
  - Increment `offset` by `1000` (`0`, `1000`, `2000`, ...) until a page returns empty or fewer items than `limit`.
  - Pace requests and handle HTTP `429` rate limiting with backoff/retries.
  - Persist data incrementally (append rows to CSV or save batches to disk) and verify final counts against Clover's directory.

### 5. Developer Account Costs & Admin Permissions
- **Developer Account Cost:** Creating a Clover developer account is **free** (though pulling live merchant data involves approval/installation workflows, and third-party App Market tools or add-ons may have separate fees).
- **Admin Access:** Having **Admin** access (without being the owner) may allow checking **Settings** / **Setup** for **API Tokens** (and locating the Merchant ID in the dashboard URL) to create a token with **Customers** read permission—subject to role permissions, 2FA, or owner approval if restricted.

---

## Quick Handoff Checklist for Development
- [ ] Confirm whether **API Tokens** is accessible under your Admin login (or coordinate with the account owner if restricted).
- [ ] Note your **Merchant ID** (`mId`) and store your API token securely (never hardcode secrets in source code).
- [ ] Build pagination (`limit=1000`, incrementing `offset`) against the Clover customers endpoint with `429` retry handling.
- [ ] Stream/append output to disk as pages arrive and deduplicate/verify the final row count.