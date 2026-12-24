# UniSphere · Software Engineering Project 4

University of Engineering and Technology Lahore, New Campus  
Ammar Bin Yasir · Haider Ali · Muhammad Gulraiz

## Start on Windows

For a local demonstration without a certificate prompt, double-click **Local Demo.cmd** and open [http://127.0.0.1:5080](http://127.0.0.1:5080). This optional mode binds to loopback only and uses unencrypted HTTP with a separate session cookie. It shares the same accounts and database. Use demonstration data only. Never expose this port through a tunnel or proxy. The normal HTTPS launcher remains available below.

1. Extract the complete RAR to a writable directory. If you already have the source folder, use that copy.
2. Install 64-bit Python 3.12–3.14 with the Windows Python launcher and pip. Double-click **Start UniSphere.cmd**. The first setup downloads the pinned packages. Bootstrap and the campus illustration are bundled locally.
3. On first launch, enter an administrator email and choose a password of 12–128 characters. The terminal hides password input. Store the credentials securely. Setup preserves the existing administrator on later launches.
4. Type **y** for a fictional demonstration campus, or press Enter for an empty campus. The demo creates Tech Club, Literary Society, five events and two sample students. Copy the two randomly generated passwords when shown. Ali (2025-CS-017) has organizer access to both societies. Ayesha (2025-CS-029) has student access. Never use real payment details in a demonstration.
5. Keep the terminal open and visit [UniSphere on localhost](https://localhost:5443). The local server generates a temporary self-signed certificate. A browser trust warning is expected for this local address. For real use configure a trusted certificate. Stop the server with Ctrl+C.

The demonstration option is available only during initial setup. For a clean submission, distribute source and documentation only. Keep the entire generated **instance** directory private, including the SQLite database, signing secret, payment images and any SQLite journal files. Back up this directory together with the service stopped.

## Manual startup

From inside this folder, using Python 3.12 or newer on Windows, macOS or Linux, create and activate a virtual environment, then run the following commands with its Python interpreter.

```sh
python -m pip install -r requirements.txt
python run.py
```

Use a recent browser with JavaScript enabled. For a managed university installation, run `python run.py --setup-only` first and serve `waitress-serve --listen=127.0.0.1:8080 run:app` behind an HTTPS reverse proxy on the same host. Forward the original host, restrict direct access to the loopback server and enforce HTTPS at the proxy. Do not serve the project directory as static files. The built-in server is for local demonstrations.

## Campus configuration

Set environment variables before startup if university policy differs. These defaults are examples chosen for this implementation. The report specifies configurable validation and no external identity check.

| Setting | Default |
| --- | --- |
| UNISPHERE_DOMAIN | student.uet.edu.pk |
| UNISPHERE_ROLL | [0-9]{4}-[A-Z]{2,8}-[0-9]{1,5} |
| Event time | Pakistan Standard Time, UTC+5 |
| Audit and payment timestamps | UTC |
| Currency | PKR, stored as integer paisa |

Email addresses are trimmed and lowercased. Roll numbers are trimmed and uppercased before matching the full regular expression. Student passwords are 8–128 characters. Account sessions last eight hours. Use separate browser profiles to keep different accounts signed in concurrently.

## From an empty campus

- Students create accounts using university email and roll number. Both identifiers work at sign-in. Profile changes affect the display name only.
- The administrator verifies representatives outside the app, creates a society, then finds a student under **Organizer access** and confirms the assignment. An assigned student's next page load includes **Organizer dashboard**.
- An organizer selects a society, creates an event and reviews its details. Blank capacity means unlimited. Enter zero for free places. Paid events need external transfer instructions. The administrator publishes or rejects each submission under **Event approvals**.
- Students discover upcoming events. Open events need no registration. Standard and category events show the total before confirmation. External transfers need one PNG or JPEG up to 5 MiB and 16 megapixels. Cash requires the receiving organizer to authorize in person. Enter passwords only on trusted devices.
- Assigned organizers open participant records, filter by status or category, review pending evidence or record direct cash. Students see decisions under **My registrations**. Rejected students may reapply while registration is available.

See [Implementation map](IMPLEMENTATION.md) for design decisions and source locations. Project 3 test cases and results are outside this deliverable.
