# Security

Report a problem privately through **Security → Report a vulnerability** on this repository. Please
do not open a public issue. You will hear back within a week.

What is in place:

* **Downloads.** Source files come over HTTPS from one pinned commit and are refused unless their
  SHA-256 matches. Nothing downloaded is executed.
* **Server.** `masar serve` listens on this computer only unless told otherwise. It serves files read
  once at start-up, so no request can name a path on disk; it limits how long a question may be, and
  it does not record who asked for which trip.
* **Page.** A content policy that allows only the page's own files. No cookies, no analytics, no
  outside requests. The chosen language is the only thing kept in the browser.
* **Container.** An ordinary user, no capabilities, a read-only file system.
* **Supply chain.** Three runtime dependencies. Workflow actions are pinned to commits, tokens are
  read-only except where a release attaches files, and dependencies are scanned weekly.
