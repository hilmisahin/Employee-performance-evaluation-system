-- Apply once to an existing database to add HR, reviewer, and standard demo accounts.
BEGIN;

ALTER TABLE user_account DROP CONSTRAINT IF EXISTS user_account_app_role_check;
ALTER TABLE user_account ADD CONSTRAINT user_account_app_role_check
  CHECK (app_role IN ('admin','hr','reviewer','standard'));

INSERT INTO employee (employee_id,department_id,manager_id,first_name,last_name,email,job_title,hire_date,employment_status)
VALUES (8,2,NULL,'HR','Coordinator','hr.coordinator@example.edu','HR Coordinator','2024-01-15','active')
ON CONFLICT (employee_id) DO UPDATE SET
  department_id=EXCLUDED.department_id, manager_id=EXCLUDED.manager_id,
  first_name=EXCLUDED.first_name, last_name=EXCLUDED.last_name,
  email=EXCLUDED.email, job_title=EXCLUDED.job_title,
  hire_date=EXCLUDED.hire_date, employment_status=EXCLUDED.employment_status;

INSERT INTO user_account (employee_id,username,password_hash,app_role,is_active) VALUES
(1,'reviewer_demo','pbkdf2:sha256:600000$IzWpghsgLDjYyzad$1a19358cefb0e10ca642b9443d2d64ea7663e7598238843300b4e28bcbea90ea','reviewer',TRUE),
(2,'employee_demo','pbkdf2:sha256:600000$6kZ6Q2x9yoUUSV6O$033547983a0f7b0512e737c31178a19043bbb49c59ff02a2156a6ddd994f192c','standard',TRUE),
(8,'hr_demo','pbkdf2:sha256:600000$r2X6BzGNjTRXjk0b$109be6f57193f017aaa8653ab906d9c0b3c1de4f5e7da10f85753512db76d20d','hr',TRUE)
ON CONFLICT (username) DO UPDATE SET
  employee_id=EXCLUDED.employee_id,
  password_hash=EXCLUDED.password_hash,
  app_role=EXCLUDED.app_role,
  is_active=EXCLUDED.is_active;

SELECT setval(pg_get_serial_sequence('employee','employee_id'), (SELECT MAX(employee_id) FROM employee));
SELECT setval(pg_get_serial_sequence('user_account','user_id'), (SELECT MAX(user_id) FROM user_account));
COMMIT;
