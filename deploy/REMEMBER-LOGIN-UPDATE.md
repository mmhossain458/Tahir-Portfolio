# Remembered login + reliable contact form update

The latest release preserves the six global leaderboards, Firebase Google and verified email/password login, guest play, nickname requirement, portfolio theme/video, and the durable FormSubmit contact queue. Passwords are managed by Firebase (legacy accounts use scrypt password hashes in PostgreSQL). The portfolio never stores plaintext passwords. Returning players with a confirmed nickname enter the portfolio directly.

The login page now offers an explicit "Keep me signed in for 7 days on this device" checkbox. Checked: persistent Secure/HttpOnly/SameSite cookie, and a matching seven-day hashed session in PostgreSQL. Unchecked: a browser-session cookie with a maximum server lifetime of one day. Closing the browser generally ends the session cookie, but some browsers restore sessions. Sign-out deletes the server's session. Password-manager autofill is supported; any decision to save passwords in a browser remains the player's choice. Firebase password recovery uses the registered email. Firebase password resets do not immediately revoke existing portfolio sessions, so only remember trusted personal devices; existing server sessions expire according to the selected duration.

## Deploy the complete update

Follow CONTACT-QUEUE-UPDATE.md. In your actual existing production directory, back up files/database and copy the ZIP's backend/ and site/ (and deploy/ for the instructions). Preserve the real .env, Compose project, database volume, and Firebase settings. Then rebuild only your existing API service. Standard Nginx deployment example:

    cd /srv/tahir-vf-accounts
    docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --no-deps api
    curl -fsS https://tahirportfolio.com/api/health

Hard-refresh the browser. Test signing in with an existing Firebase account, selecting a nickname if required, reopening the browser with remember checked, then signing out. A normal sign-in with the same email retains existing ranks. Test a single real contact message and verify delivery in Gmail. No existing accounts, scores, passwords or contact queue records are reset. Live authentication and FormSubmit acceptance require the owner's VPS/Firebase configuration and testing.
