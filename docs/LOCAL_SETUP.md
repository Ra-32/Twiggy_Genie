# Local database and testing

Run from the repository root:

```powershell
docker compose up -d
docker compose ps
```

Open <http://127.0.0.1:5050> to view pgAdmin. Sign in with the email in `.env` (`PGADMIN_DEFAULT_EMAIL`) and the local password in `.env` (`PGADMIN_DEFAULT_PASSWORD`). This file is ignored by Git. The server **Twiggy Genie local** is already registered.

To connect to the registered server, enter `POSTGRES_PASSWORD` from `.env` when pgAdmin prompts for its database password. Then open **Databases → twiggy_genie → Schemas → public → Tables**. Tables will appear after migrations run. To inspect rows, right-click a table and choose **View/Edit Data → All Rows**.

You can check PostgreSQL without pgAdmin:

```powershell
docker compose exec postgres psql -U twiggy -d twiggy_genie -c "SELECT current_database(), current_user;"
```

Later milestones will add `backend` test commands and the intent evaluation command here. The browser URL, test results, and table counts will be reported after each milestone.
