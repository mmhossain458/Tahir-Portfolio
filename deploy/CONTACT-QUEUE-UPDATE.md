# Contact form reliability upgrade — existing VPS

The old page timed out while waiting for a synchronous FormSubmit request. This release saves new contact messages in an isolated PostgreSQL outbox first and immediately returns a receipt. The background worker in the API delivers to FormSubmit, using the same destination (muhammadtahirhossain@gmail.com). No new SMTP credentials, sender service, or Firebase changes are required. A successful save is not a guarantee of arrival in Gmail: only a FormSubmit acceptance is shown as accepted, and the inbox is the final check.

## Deploy without replacing accounts or leaderboards

1. Back up the existing app and PostgreSQL volume. Keep your current .env, existing database, domain, and Compose project. Do not run down -v.
2. Copy the ZIP's backend/ and site/ into the **actual existing live deployment directory**. The new backend includes a non-destructive CREATE TABLE migration; it preserves existing messages, accounts and rankings. If using a different deployment directory/project, substitute the real values.
3. On the standard existing Nginx setup:

       cd /srv/tahir-vf-accounts
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --no-deps api
       curl -fsS https://tahirportfolio.com/api/health

   The API starts the queue automatically and the gateway bind-mounts site/. Hard-refresh Chrome to load the new contact form. No new worker container is needed.
4. Send ONE real test message from the portfolio yourself. Within a few seconds the page should say message saved. Later it will show whether FormSubmit accepted it. Check Gmail inbox and Spam for the message. The exact email arrival time is controlled by FormSubmit and Gmail. Do not submit a second test if the first status is uncertain.

## Owner-only recovery
If FormSubmit times out after a request may have been sent, the queue records "unconfirmed" instead of retrying blindly. It retries explicit rate limits and pre-request DNS/refused-connection failures (up to 5 attempts). If FormSubmit requires activation, activate its email in the destination inbox and then retry the stored message. No message content is publicly accessible; the browser receipt endpoint reports status only.

List recent message references and states from the VPS:

    docker compose -p tahir-accounts-prod -f compose.nginx.yaml exec api python contact_outbox_admin.py list

Read a saved message (replace REFERENCE with the UUID from the list):

    docker compose -p tahir-accounts-prod -f compose.nginx.yaml exec api python contact_outbox_admin.py show REFERENCE

Only AFTER confirming the message did not arrive in Gmail (and activating FormSubmit if necessary), retry an unconfirmed/rejected/activation message:

    docker compose -p tahir-accounts-prod -f compose.nginx.yaml exec api python contact_outbox_admin.py retry REFERENCE --checked-inbox

If the provider repeatedly fails, the VPS owner still has the full stored message. Consider configuring an independent SMTP provider for actual delivery in a future release; this release continues using FormSubmit as requested. Actual third-party inbox delivery has not been verified from the development environment. Existing saved/queued messages are not automatically purged; review data retention with the site owner.
