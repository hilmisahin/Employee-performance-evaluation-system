# Employee Performance Evaluation System

CMPE341 Database Design and Management project (2026–2027 Fall). The application uses PostgreSQL, Flask, server-rendered HTML, and Docker Compose.

## Repository

Expected public repository name: employee-performance-evaluation-system-group-number (replace group-number with the assigned group number). Repository URL: https://github.com/ORG/employee-performance-evaluation-system-group-number (replace after publishing). Add all four team members as collaborators in GitHub repository Settings > Collaborators.

## Run locally

Requirements: Docker Engine with the Compose plugin.

1. Clone the public repository and enter its directory.
2. Optionally copy .env.example to .env and set strong DB_PASSWORD, SECRET_KEY, and APP_PORT values. Compose has local development defaults if you skip this step.
3. Run docker compose up. Compose builds the web image automatically if it is not already available.
4. Open http://localhost:8080.

On first startup, PostgreSQL initializes from db/init.sql, including tables, constraints, and sample data. The database volume preserves data. To reset the local database and re-run initialization, use docker compose down -v followed by docker compose up --build; this deletes the local database volume.

For DBeaver on the same computer, create a PostgreSQL connection with Host `localhost`, Port `5433`, Database `performance_db`, Username `performance_app`, and Password `local_dev_password` unless `DB_PASSWORD` is set in `.env`. PostgreSQL is bound to `127.0.0.1`, so it is available locally but not to other machines. Port 5433 avoids conflicts with a local PostgreSQL server using 5432.

## Demonstration accounts

| Role | Username | Password |
|---|---|---|
| Admin | hilmi (Hilmi Şahin) | adminhilmi123 |
| Admin | ozlem (Özlem Çakır) | adminözlem123 |
| Admin | duygu (Duygu Yıldız) | adminduygu123 |
| Admin | ata (Ata İlkem Taşpınar) | adminata123 |
| HR manager | hr_demo | hrDemo2026! |
| Reviewer / manager | reviewer_demo | reviewerDemo2026! |
| Standard employee | employee_demo | employeeDemo2026! |

The application implements four roles with different permissions. Admins manage all supported entities. HR managers manage departments, employees, periods, and criteria, and can view evaluations and goals. Reviewers can view their direct reports and reference records, and create or update evaluations and goals for direct reports; they cannot delete those records. Standard employees can view only their own profile, evaluation summaries, and goals. Evaluation score editing and account management are not included in the web interface.

The sample password hashes are stored in PostgreSQL, not plaintext. All listed passwords are coursework demo credentials; replace them and the fallback secrets before any public deployment that contains real information.

For an existing database volume, start the Compose stack and run this once from the project root to add the three role demo accounts without deleting existing records:

```sh
docker compose exec -T db psql -U performance_app -d performance_db < db/add_four_roles.sql
```

## Project structure

- db/init.sql — schema, constraints, sample records, and demo accounts for all four roles on a fresh database.
- db/add_four_roles.sql — adds the HR, reviewer, and standard demo accounts to an already initialized database without resetting its volume.
- db/update_admin_accounts.sql — applies the account and employee-name changes to an existing database without resetting its volume.
- db/change_admin_passwords.sql — updates the four admin passwords in an existing database without resetting its volume.
- db/change_demo_passwords.sql — updates the HR, reviewer, and standard demo passwords in an existing database without resetting its volume.
- db/queries.sql — three required multi-table, grouped, and subquery examples.
- app/app.py — authentication, authorization, profile view, and allowlisted admin CRUD.
- app/templates/ and app/static/ — responsive interface assets.
- docker-compose.yml — PostgreSQL and web services; PostgreSQL is published on localhost:5433 only for DBeaver access.

## Cloud deployment guide

This is a reproducible deployment recipe; it does not create a cloud account or publish the repository. Choose a Linux VM on a provider available to the team (for example, a student/free-tier offer), then:

1. Create an Ubuntu LTS VM and record its public IPv4 address. In the provider firewall/security group, allow inbound TCP 22 from the team's current IP and TCP 80 from 0.0.0.0/0. Prefer limiting SSH to a trusted source IP.
2. Connect using the provider's SSH key:
   ssh -i path/to/key.pem ubuntu@PUBLIC_IP
3. Install Docker Engine and Compose from Docker's official Ubuntu apt repository:
   
       sudo apt update
       sudo apt install ca-certificates curl
       sudo install -m 0755 -d /etc/apt/keyrings
       sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
       sudo chmod a+r /etc/apt/keyrings/docker.asc
       sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
       Types: deb
       URIs: https://download.docker.com/linux/ubuntu
       Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
       Components: stable
       Architectures: $(dpkg --print-architecture)
       Signed-By: /etc/apt/keyrings/docker.asc
       EOF
       sudo apt update
       sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
       sudo systemctl status docker
       docker compose version

   These commands follow [Docker's Ubuntu installation guide](https://docs.docker.com/engine/install/ubuntu/).
4. Clone the repository:
   git clone https://github.com/ORG/employee-performance-evaluation-system-group-number.git
   cd employee-performance-evaluation-system-group-number
5. Create deployment secrets and set the public port: copy .env.example to .env, edit .env to use unique strong values, and set APP_PORT=80.
6. Start the stack: docker compose up -d
   Check startup with docker compose ps and docker compose logs --tail=100 web db.
7. Visit http://PUBLIC_IP. Only ports 22 and 80 need public ingress; PostgreSQL port 5432 stays private on the Compose network. Port 5000 is internal to the web container. If choosing an alternate public port such as 8080, allow it in the provider firewall and visit http://PUBLIC_IP:8080.
8. For updates, run git pull and docker compose up -d. Keep .env out of Git, configure backups, and use HTTPS before handling real employee records.

## Optional domain setup

First check local registrars for a domain whose final price, including tax and renewal terms, is at most 50 TL; promotional prices can exclude renewal fees. In the registrar DNS panel, add an A record for the root (@) pointing to the VM public IPv4 address; optionally add www as a CNAME to the root. Allow DNS propagation, then configure a reverse proxy and HTTPS certificate before using the domain for real users.

## Security and data notes

This instructional sample has a basic session login and role check. It uses hashed passwords and parameterized SQL, but it is not production-hardened: add HTTPS, secret rotation, rate limiting, audit logging, backups, and privacy controls before real deployment. The included forms validate a session token for state-changing requests. Do not load real employee evaluations into a public demo.
