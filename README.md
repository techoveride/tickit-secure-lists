# Tickit: a to-do list web app with user accounts

Tickit is my ATF warmup project. It is a simple to-do list app. Each person signs up, keeps their own lists and ticks items off. The lists are saved on the server, so they show up on any browser or device.

- **Live app:** https://tickit-secure-lists.onrender.com
- **Source:** this repository

## What I built

**Accounts**
- You sign up with a username and a password. After sign-up you are logged in.
- You can log in and log out. Logout is a POST form, so another site can't log you out with a link.
- Your session stays when you refresh the page or close the browser. It lasts 14 days or until you log out.
- If you are signed out and open a list page, the app sends you to the login page.
- The forms show clear errors. This covers empty fields, a wrong username or password, a username that is already taken (any letter case), weak passwords and passwords that don't match.

**Lists**
- You can create, rename and delete a list. Before a list is deleted, a separate page asks you to confirm.
- The home page shows only your own lists. Each list shows how many items are still open.

**Items**
- You can add, edit and delete items.
- You can mark an item as done and mark it as open again.
- Done items are struck through, greyed out and moved to the bottom.
- Each list shows its number of open items.

**Data**
- All lists and items are stored on the server in PostgreSQL. You see the same data on any device.
- Every database query for a list or an item is filtered by the logged-in user. If you try another user's list or item, you get "404 Not found". This holds when you change the URL and when you send a request by hand.

**Stretch goals I added**
- Filter a list by All, Open and Done. A "Clear completed" button removes done items.
- GitHub Actions runs the tests on every push (`.github/workflows/ci.yml`).
- Accessibility. The app works with the keyboard alone and without JavaScript. It has a skip link, clear focus rings, screen-reader labels on every button and 44px touch targets.
- Dark mode. It follows the device setting, and a switch in the header lets you pick light or dark. The choice is saved in the browser.

**Extra touches for first-time users**
- A welcome guide on the lists page shows three steps: create a list, add items, tick them off. Each step gets a tick as you finish it. The guide goes away after your first done item, or when you press "Hide guide". The **?** button in the header brings it back.
- Hover tips explain each button, such as "Mark as done" or "Delete this list and all its items". They also show when you reach a button with the keyboard.
- A pop-up message (snackbar) confirms when you tick off an item, reopen one, or finish a whole list. It closes by itself after a few seconds.
- Each list shows a progress bar of done items.
- Buttons, cards and checkboxes react on hover and on click.
- The app still works with JavaScript turned off. The script only adds the theme switch, closes pop-ups and asks before clearing done items.

## Stack and hosting

| Part | Choice | Why |
| --- | --- | --- |
| Language and framework | Python 3.13, Django 5.2 LTS | Django has tested login, sessions, CSRF protection and an ORM built in. 5.2 is supported until 2028 |
| Pages | Django templates, plain CSS and a little plain JavaScript | Works without JavaScript. Fast on phones. Less to attack |
| Database | PostgreSQL on Render, SQLite for local work | Picked by `DATABASE_URL` |
| Password hashing | Argon2id (`argon2-cffi`) | OWASP's first choice for storing passwords |
| Web server | Gunicorn, with WhiteNoise for static files | The usual production setup for Django |
| Hosting | Render free web service and free Postgres, set up by `render.yaml` | Free HTTPS on `onrender.com`. Deploys on every push |
| CI | GitHub Actions | Runs the deploy checks and all tests on every push |

## Security choices

- **Passwords:** hashed with Argon2id. They are never stored in plain text. Django's password rules block passwords that are short, common, all numbers or too close to the username.
- **Login throttling:** after 5 failed logins for one username, that username is blocked for 15 minutes. The app doesn't check the password while it is blocked. The counts live in the database, so all server workers share them.
- **Access control:** every list and item lookup includes `owner = current user` (see `todos/views.py`). Items are also checked through their list's owner. So your own list id with someone else's item id still fails. The owner always comes from the session, never from the form.
- **CSRF:** every form that changes data carries Django's CSRF token. Changes need POST. A GET request returns 405.
- **Sessions:** the session id changes at login. Cookies are `HttpOnly` and `SameSite=Lax`, and `Secure` in production.
- **HTTPS:** HTTP redirects to HTTPS. HSTS is set for one year.
- **Security headers:** a strict Content-Security-Policy (`'self'` only, no inline scripts or styles), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`, `Cross-Origin-Opener-Policy` and `Permissions-Policy`. Logged-in pages are sent with `Cache-Control: no-store`.
- **Output escaping:** list and item text is always HTML-escaped. Text like `<script>` shows as plain text.
- **Input limits:** list names can be up to 100 characters and items up to 500. Blank values and values with only spaces are rejected.
- **Secrets:** they come from environment variables. Render generates `DJANGO_SECRET_KEY`. The app won't start in production without one. `.env` is in `.gitignore`.
- **Less to attack:** the Django admin is not installed. Passwords are hidden from error reports.
- CI runs `python manage.py check --deploy --fail-level WARNING`. If a security setting gets weaker, the build fails.

## Run it locally

You need Python 3.10 or newer and Git.

```bash
git clone https://github.com/techoveride/tickit-secure-lists.git
cd tickit-secure-lists
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows (PowerShell):
#   .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
python manage.py migrate
python manage.py createcachetable
python manage.py runserver
```

Open http://127.0.0.1:8000, sign up and create a list.

`.env.example` turns on debug mode and uses a local SQLite file. You don't need a database server. To use Postgres, set `DATABASE_URL` in `.env`.

### Run the tests

```bash
python manage.py test
```

There are 45 tests. They cover sign-up, login, logout, session persistence, error messages and login throttling. They also cover every list and item action, filters, the welcome guide, the pop-up messages, HTML escaping, CSRF rejection and security headers. One group of tests has a second user try to read or change the first user's lists and items.

## Deploy on Render

1. Push this repository to GitHub.
2. In the Render dashboard, choose **New > Blueprint**. Pick the repository and approve the plan. `render.yaml` creates the free Postgres database and the free web service. It also generates `DJANGO_SECRET_KEY`.
3. Wait for the first deploy to finish. `build.sh` installs the packages, collects static files and runs the migrations.
4. Open the `onrender.com` address that Render shows.

Each later push to the main branch deploys again.

5. Optional: to stop the app from sleeping, add a repository variable on GitHub called `APP_URL` with the live address (Settings > Secrets and variables > Actions > Variables). The keep-warm job then asks GitHub to visit the app every 10 minutes, though GitHub may run it less often.

### Environment variables

| Name | Needed | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes in production | Generated by `render.yaml` |
| `DATABASE_URL` | Yes in production | Set from the Render database |
| `DJANGO_DEBUG` | No | `1` only for local work |
| `DJANGO_ALLOWED_HOSTS` | No | Extra host names, separated by commas. Render's own host name is added for you |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | No | Only for a custom domain, for example `https://todo.example.com` |
| `LOGIN_MAX_FAILURES`, `LOGIN_LOCKOUT_SECONDS` | No | Throttle settings. Defaults are 5 and 900 |

## Project layout

```
accounts/   sign-up, login (with throttling), logout and their tests
todos/      list and item models, views, forms, URLs and their tests
config/     settings, URLs and the security-header middleware
templates/  HTML pages
static/     CSS and favicon
render.yaml, build.sh      Render deployment
.github/workflows/ci.yml   tests on every push
```

## Known issues and limits

- **Sleep time on the free plan:** Render's free web service goes to sleep after 15 minutes with no visits. The next visit wakes it up, and that first page can take about a minute to load. The pages after it load fast. To help, `.github/workflows/keep-warm.yml` asks GitHub to visit `/healthz` every 10 minutes once the `APP_URL` repository variable is set. In practice GitHub ran it much less often, sometimes hours apart, so a slow first load can still happen. Render's paid plan removes the sleep.
- **Database lifetime:** Render's free Postgres expires 30 days after it is created. To keep the app longer, upgrade the database or point `DATABASE_URL` at another Postgres host, such as Neon. Then redeploy.
- **Throttle by username:** someone who knows a username can fail logins on purpose and block that account for 15 minutes. Throttling by IP address too needs care behind Render's proxy, so I left it out of this warmup.
- **No password reset or email:** accounts use only a username and a password. A forgotten password can't be recovered yet.
- Items have no due dates and no drag-and-drop ordering. Lists can't be shared with other users.
