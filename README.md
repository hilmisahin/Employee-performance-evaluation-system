# Employee Performance Evaluation System

CMPE341 Database Design and Management project for Fall 2026. The application is built with Flask, PostgreSQL, HTML, CSS, and Docker Compose.

## Repository

- Repository name: `Employee-performance-evaluation-system-group-13`
- GitHub: [hilmisahin/Employee-performance-evaluation-system-group-13](https://github.com/hilmisahin/Employee-performance-evaluation-system-group-13)
- Visibility: Public
- Team members are added as collaborators in the repository settings.

## Features

- User authentication with hashed passwords
- Four roles with different permissions: Admin, HR Manager, Reviewer, and Standard Employee
- Department, employee, evaluation period, criterion, evaluation, and goal management
- Separate employee overview, profile, evaluation, goal, and leave-request screens
- Leave requests can be reviewed by authorized managers; decisions appear in the employee notification inbox
- Persistent light/dark theme preference and unread notification count
- PostgreSQL schema with constraints and sample data
- Docker Compose setup for the web application and database

## Roles

| Role | Permissions |
|---|---|
| Admin | Manage all supported records |
| HR Manager | Manage departments, employees, periods, and criteria; view evaluations and goals |
| Reviewer | View direct reports and reference records; create or update evaluations and goals for direct reports |
| Standard Employee | View their own profile, evaluation summaries, and goals; request leave and see decisions in notifications |

The interface does not include evaluation score editing or account management.

## Run locally

Requirements: Docker Engine and the Docker Compose plugin.

```sh
git clone https://github.com/hilmisahin/Employee-performance-evaluation-system-group-13.git
cd Employee-performance-evaluation-system-group-13
docker compose up
```

Open [http://localhost:8080](http://localhost:8080). On first startup, PostgreSQL creates the schema and loads sample data from `db/init.sql`.

To use custom local secrets, copy `.env.example` to `.env` and set `DB_PASSWORD` and `SECRET_KEY`. The default web port is `8080`.

Docker stores database data in a volume. To remove the volume and recreate the sample database, run `docker compose down -v` followed by `docker compose up --build`. Removing the volume permanently deletes its database records.

## Demo accounts

| Role | Name | Username | Password |
|---|---|---|---|
| Admin | Hilmi Şahin | `hilmi` | `adminhilmi123` |
| Admin | Özlem Çakır | `ozlem` | `adminözlem123` |
| Admin | Duygu Yıldız | `duygu` | `adminduygu123` |
| Admin | Ata İlkem Taşpınar | `ata` | `adminata123` |
| HR Manager | HR Coordinator | `hr_demo` | `hrDemo2026!` |
| Reviewer | Aylin Demir | `reviewer_demo` | `reviewerDemo2026!` |
| Standard Employee | Mert Yılmaz | `employee_demo` | `employeeDemo2026!` |

These are sample credentials for the coursework application. Passwords are stored as hashes in PostgreSQL. Do not use these accounts or sample records for real employee data.

## Database tools

For a local DBeaver connection, use Host `localhost`, Port `5433`, Database `performance_db`, Username `performance_app`, and the password configured by `DB_PASSWORD`. PostgreSQL is bound to `127.0.0.1:5433` for local access and should not be exposed publicly.

For an existing database volume created by an earlier project version, the migration scripts in `db/` add the role accounts and update demo password hashes without deleting records. `db/init.sql` is used automatically for a new, empty database volume.

The application also creates its notification and leave-request tables automatically when an existing database is first used after upgrading. New database volumes create them from `db/init.sql`.

## Cloud deployment

The following steps deploy the application to an Ubuntu virtual machine.

1. Create an Ubuntu LTS VM and note its public IP address.
2. Allow inbound TCP port `22` for SSH, preferably from a trusted IP address, and TCP port `8080` for the website. Keep PostgreSQL port `5433` private.
3. Connect to the VM with its SSH key:

   ```sh
   ssh -i path/to/key.pem azureuser@PUBLIC_IP
   ```

4. Install Docker Engine and the Compose plugin using [Docker's official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/).
5. Clone the repository on the VM:

   ```sh
   git clone https://github.com/hilmisahin/Employee-performance-evaluation-system-group-13.git
   cd Employee-performance-evaluation-system-group-13
   ```

6. Create a `.env` file with unique, strong `DB_PASSWORD` and `SECRET_KEY` values. Keep `.env` out of Git and set `APP_PORT=8080`.
7. Build and start the application:

   ```sh
   sudo docker compose up --build -d
   sudo docker compose ps
   ```

8. Open `http://PUBLIC_IP:8080` in a browser.
9. To deploy code updates, run `git pull` and then `sudo docker compose up --build -d` from the project directory.

## Project structure

- `app/app.py` — authentication, role authorization, and application routes
- `app/templates/` and `app/static/` — HTML templates and styles
- `db/init.sql` — schema, constraints, sample data, and demo accounts
- `db/queries.sql` — sample multi-table, grouped, and subquery examples
- `docker-compose.yml` — PostgreSQL and web application services

## Security

This project is an instructional demo and is not hardened for production use. Do not store real employee evaluations in a public deployment. A production system requires HTTPS, strong secrets, access monitoring, backups, and privacy controls.
